"""O áudio do dono vira texto, dentro da franquia de voz do mês.

O áudio fica só na memória deste pedido: nada vai para o disco, para o banco ou para o log (nem o texto falado). O que
fica gravado é quantos segundos de voz a empresa usou no mês (usage_counters, medida voice_seconds). A empresa vem
sempre de quem chama (a sessão).

A franquia é reservada antes de chamar o transcritor, pela duração que o navegador mediu, e acertada depois pela
duração que o transcritor mediu: devolve a sobra ou cobra a diferença (até o teto do plano), ou seja, nunca mais do que
o transcritor cobrou de nós. Se o transcritor falhar, os segundos voltam.

Antes de qualquer coisa (franquia, banco, transcritor), o áudio passa por duas conferências que não custam nada: os
primeiros bytes têm de ser do formato que o navegador disse (sniff_audio) e o tamanho tem de caber na duração declarada
(max_audio_bytes). Recusado ali, o áudio não sai do servidor e não gasta nenhum segundo da franquia.

Um áudio de cada vez por conta (achado R8): a franquia é reservada pela duração declarada e acertada só depois do
transcritor, então vários áudios ao mesmo tempo, cada um mais longo que o declarado, passariam juntos do teto do mês. O
segundo, enquanto o primeiro é transcrito, é recusado na hora (VoiceBusy), sem reserva e sem ir ao transcritor.

A lua do mês (app/services/business/spend.py): o custo de cada áudio no transcritor vai para a parte "Áudios" da
empresa, no mesmo commit do acerto dos segundos (falha soma zero; sem fala e longo demais foram cobrados, então contam),
também no modo demonstração (o áudio vai mesmo para o Deepgram). Com a lua cheia, o áudio nem chega ao transcritor
(VoicePaused). Nada disso vai para ai_usage nem para ai_spend_counters (a conta da Anthropic).
"""

import logging
import math
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.account import Account
from app.models.workspace import Workspace
from app.services.business import quota, spend
from app.services.business import workspace_state as ws
from app.services.voice import deepgram
from app.services.voice.deepgram import DeepgramSpeechToText
from app.services.voice.keyterms import company_keyterms
from app.services.voice.stt import PROVIDER_NAMES, SpeechToText, TranscriptionError, UnreadableAudio, sniff_audio
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

METRIC = "voice_seconds"
# O relógio do navegador e a conta do transcritor nunca batem no décimo de segundo.
TOLERANCE_SECONDS = 2
# Teto de bytes por segundo declarado. O painel grava a 32 kbit/s (4 KB por segundo); 24 KB por segundo (192 kbit/s)
# cobre com folga qualquer navegador, até um que ignore o pedido e grave AAC a 128 kbit/s. Assim quem declara 1 segundo
# não manda um arquivo de 25 minutos em qualidade baixíssima: o transcritor cobra pela duração de verdade, e a
# franquia só descobriria depois.
MAX_BYTES_PER_SECOND = 24_000
CONTAINER_BYTES = 8_000  # o cabeçalho do arquivo (WebM, MP4 ou Ogg), que existe até no áudio mais curto
# Abaixo disto o texto volta para a caixa com "Confira o que eu entendi", em vez de ir direto para a conversa.
# A calibrar no teste dos 60 áudios reais (docs/research/03-voz-e-assistente-flutuante.md, Fase 0).
MIN_CONFIDENCE = 0.6


class VoiceQuotaExhausted(Exception):
    """Os segundos de voz do mês acabaram, ou o que sobrou não cabe este áudio."""

    def __init__(self, remaining: int) -> None:
        super().__init__(remaining)
        self.remaining = remaining


class AudioTooLong(Exception):
    """O transcritor mediu mais que o limite por áudio (o navegador para antes; só um pedido montado à mão chega aqui)."""


class VoiceBusy(Exception):
    """Outro áudio desta conta ainda está sendo transcrito."""


class VoicePaused(TranscriptionError):
    """A lua do mês da empresa encheu: o áudio nem vai para o transcritor. A mensagem já vem pronta, sem dinheiro."""


# As contas com um áudio no transcritor agora. Vale por processo, como os limites por minuto (app/api/limits.py).
_transcribing: set[int] = set()
_transcribing_lock = threading.Lock()


@contextmanager
def _one_at_a_time(account_id: int) -> Iterator[None]:
    with _transcribing_lock:
        if account_id in _transcribing:
            raise VoiceBusy()
        _transcribing.add(account_id)
    try:
        yield
    finally:
        with _transcribing_lock:
            _transcribing.discard(account_id)


class NoSpeech(Exception):
    """O transcritor não ouviu nenhuma fala."""


@dataclass(frozen=True)
class OwnerTranscript:
    text: str
    duration_seconds: float
    language: str
    confident: bool  # False: o texto volta para a caixa para o dono conferir antes de enviar


def make_provider() -> SpeechToText:
    """O transcritor da configuração (STT_PROVIDER). Os testes trocam esta função por um falso, como trocam
    ai_router.make_client."""
    if settings.stt_provider == "deepgram":
        return DeepgramSpeechToText(settings.deepgram_api_key, model=settings.deepgram_model)
    raise ValueError(f"transcritor desconhecido: {settings.stt_provider!r}")


def voice_status() -> dict:
    """O que o painel precisa saber da voz (vai no GET /me): se ela está ligada, o limite por áudio e quem transcreve."""
    enabled = settings.voice_enabled
    return {
        "enabled": enabled,
        "maxSeconds": settings.voice_max_seconds,
        "provider": PROVIDER_NAMES.get(settings.stt_provider) if enabled else None,
    }


def billable_seconds(seconds: float) -> int:
    """Segundos inteiros, arredondados para cima (um áudio de 4,2 s gasta 5), e pelo menos 1."""
    return max(1, math.ceil(round(seconds, 3)))


def max_audio_bytes(declared_seconds: float) -> int:
    """O maior áudio que cabe na duração declarada: a duração (até o limite por áudio, mais a folga do relógio) vezes o
    teto de bytes por segundo, mais o cabeçalho do arquivo. Nunca passa de VOICE_MAX_BYTES."""
    seconds = min(max(declared_seconds, 0.0), settings.voice_max_seconds) + TOLERANCE_SECONDS
    return min(settings.voice_max_bytes, math.ceil(seconds * MAX_BYTES_PER_SECOND) + CONTAINER_BYTES)


def _refuse_before_provider(workspace_id: int, outcome: str, content_type: str, audio: bytes, declared: float) -> None:
    # Nunca o áudio: só o que serve para acompanhar abuso (o formato que os bytes têm e o tamanho).
    logger.info(
        "voice transcription workspace=%s outcome=%s type=%s found=%s bytes=%s declared_s=%s",
        workspace_id,
        outcome,
        content_type,
        sniff_audio(audio) or "unknown",
        len(audio),
        round(declared, 1),
    )


def _settle(
    db: Session,
    account_id: int,
    workspace_id: int,
    plan: str,
    reserved: int,
    used: int,
    moment: datetime,
    *,
    cost_micro: int = 0,
) -> None:
    """Acerta a franquia depois da transcrição: devolve a sobra da reserva ou cobra a diferença, até o teto do plano.
    No mesmo commit, o custo do áudio (`cost_micro`, o que o transcritor cobrou) vai para a lua da empresa."""
    ws.lock_account(db, account_id)  # a conta pode ter sido apagada enquanto o áudio era transcrito
    if used < reserved:
        quota.refund(db, workspace_id, METRIC, reserved - used, now=moment)
    elif used > reserved:
        result = quota.consume(db, workspace_id, METRIC, used - reserved, plan=plan, now=moment)
        if not result.allowed and result.limit is not None and result.used < result.limit:
            # O áudio já foi transcrito (e pago): conta o que ainda cabe, e o próximo pedido encontra o mês cheio.
            quota.consume(db, workspace_id, METRIC, result.limit - result.used, plan=plan, now=moment)
    if cost_micro > 0:
        spend.add_cost(
            db, workspace_id=workspace_id, period=spend.period_for(moment), category="voice", micro_usd=cost_micro
        )
    db.commit()


def _cost(provider: SpeechToText, seconds: int, *, keyterms: bool) -> int:
    """O que o áudio custou no transcritor. Um transcritor sem a conta usa a tabela do Deepgram (o lado caro)."""
    price = getattr(provider, "cost_micro_usd", None)
    if callable(price):
        return max(0, int(price(seconds, keyterms=keyterms)))
    return deepgram.cost_micro_usd(seconds, keyterms=keyterms)


def transcribe_for_owner(
    db: Session,
    account: Account,
    audio: bytes,
    *,
    content_type: str,
    declared_seconds: float,
    provider: SpeechToText,
    now: datetime | None = None,
) -> OwnerTranscript:
    """Transcreve o áudio do dono. `declared_seconds` é a duração que o navegador mediu (já conferida pela rota)."""
    account_id, workspace_id, plan = account.id, account.workspace_id, account.plan
    # Antes da franquia e do transcritor: bytes que não são do formato declarado (ou não são áudio) e áudio grande
    # demais para a duração declarada nem saem daqui, e nada da franquia é gasto.
    if sniff_audio(audio) != content_type:
        _refuse_before_provider(workspace_id, "not_audio", content_type, audio, declared_seconds)
        raise UnreadableAudio("os bytes não são do formato de áudio declarado")
    if len(audio) > max_audio_bytes(declared_seconds):
        _refuse_before_provider(workspace_id, "too_big", content_type, audio, declared_seconds)
        raise AudioTooLong(len(audio))
    try:
        with _one_at_a_time(account_id):
            return _transcribe(
                db, account, audio, content_type=content_type, declared_seconds=declared_seconds, provider=provider,
                now=now,
            )
    except VoiceBusy:
        _refuse_before_provider(workspace_id, "busy", content_type, audio, declared_seconds)
        raise


def _transcribe(
    db: Session,
    account: Account,
    audio: bytes,
    *,
    content_type: str,
    declared_seconds: float,
    provider: SpeechToText,
    now: datetime | None,
) -> OwnerTranscript:
    """Reserva a franquia, chama o transcritor e acerta a conta (um áudio por vez: quem chama segura a vez)."""
    account_id, workspace_id, plan = account.id, account.workspace_id, account.plan
    keyterms = company_keyterms(db, workspace_id, account.workspace.name)
    moment = now or now_utc()  # o mesmo mês na reserva e no acerto, mesmo perto da virada
    if spend.mode(db, workspace_id, plan, now=moment) == "stop":
        # A lua do mês encheu: nem a franquia nem o transcritor (que cobraria o áudio).
        logger.info(
            "voice transcription workspace=%s outcome=usage_paused declared_s=%s", workspace_id, round(declared_seconds, 1)
        )
        raise VoicePaused(spend.stop_message(plan, spend.period_for(moment)))
    reserved = billable_seconds(declared_seconds)
    reservation = quota.consume(db, workspace_id, METRIC, reserved, plan=plan, now=moment)
    if not reservation.allowed:
        db.rollback()
        logger.info("voice transcription workspace=%s outcome=quota declared_s=%s", workspace_id, reserved)
        raise VoiceQuotaExhausted(max((reservation.limit or 0) - reservation.used, 0))
    db.commit()  # no SQLite a escrita segura o banco: o commit vem antes de esperar o transcritor

    started = time.monotonic()
    outcome = "ok"
    try:
        try:
            transcript = provider.transcribe(audio, content_type=content_type, keyterms=keyterms)
        except Exception as exc:  # o transcritor falhou: os segundos voltam para a franquia
            outcome = "unreadable" if isinstance(exc, UnreadableAudio) else "failed"
            _settle(db, account_id, workspace_id, plan, reserved, 0, moment)
            raise
        measured = transcript.duration_seconds
        used = billable_seconds(measured) if measured is not None else reserved
        # O transcritor cobrou pela duração dele (com as palavras da empresa, quando foram): vai para a lua inteiro,
        # mesmo o que passou do teto de segundos do mês.
        cost = _cost(provider, used, keyterms=bool(keyterms))
        _settle(db, account_id, workspace_id, plan, reserved, used, moment, cost_micro=cost)
        if used > settings.voice_max_seconds + TOLERANCE_SECONDS:
            outcome = "too_long"
            raise AudioTooLong(used)
        text = " ".join(transcript.text.split())
        if not text:
            outcome = "no_speech"
            raise NoSpeech()
        confident = transcript.confidence is None or transcript.confidence >= MIN_CONFIDENCE
        if not confident:
            outcome = "unsure"
        return OwnerTranscript(text, round(measured or declared_seconds, 1), transcript.language, confident)
    finally:
        error = sys.exc_info()[1]
        if error is not None and outcome == "ok":
            outcome = "account_gone" if isinstance(error, ws.AccountGone) else "error"
        # Nunca o texto nem o áudio: só o que serve para acompanhar custo e falhas.
        logger.info(
            "voice transcription workspace=%s provider=%s outcome=%s type=%s bytes=%s declared_s=%s keyterms=%s "
            "latency_ms=%s",
            workspace_id,
            getattr(provider, "name", "?"),
            outcome,
            content_type,
            len(audio),
            round(declared_seconds, 1),
            len(keyterms),
            round((time.monotonic() - started) * 1000),
        )


# ---------- o áudio de um cliente no WhatsApp ----------
#
# O cliente manda um áudio para a empresa: ele vira texto para a Luvela preparar uma resposta (que espera o ok do
# dono). Não é pedido do dono: não gasta a franquia de voz dele (voice_seconds) nem enche a lua; o custo do transcritor
# vai para a parte "customer" da empresa (spend.py), que só o relatório de custo mostra. O áudio fica só na memória.

CUSTOMER_AUDIO_MAX_SECONDS = 120
# O teto de tamanho vem antes de qualquer custo: a Cloud API diz o tamanho (file_size) antes do download, e o download
# para quando passa disto. Uma mensagem de voz de 120 s tem bem menos de 1 MB; 2 MB cobrem 120 s até a 128 kbit/s. O
# teto da Meta (16 MB) deixaria um áudio de vários minutos chegar ao transcritor e ser cobrado inteiro antes de a
# duração ser recusada.
CUSTOMER_AUDIO_MAX_BYTES = 2_000_000
CUSTOMER_AUDIO_TYPE = "audio/ogg"  # a mensagem de voz do WhatsApp é OGG/Opus
# Sem a duração do transcritor, a conta vai pelo tamanho: a mensagem de voz do WhatsApp tem uns 16 kbit/s (2 KB/s).
CUSTOMER_AUDIO_BYTES_PER_SECOND = 2_000


class CustomerAudioUnavailable(TranscriptionError):
    """A transcrição está desligada (VOICE_ENABLED) ou a lua do mês da empresa encheu: o áudio nem vai ao transcritor."""


@dataclass(frozen=True)
class CustomerTranscript:
    text: str
    duration_seconds: float
    confident: bool


def transcribe_customer_audio(
    db: Session,
    workspace_id: int,
    audio: bytes,
    *,
    content_type: str,
    provider: SpeechToText,
    now: datetime | None = None,
) -> CustomerTranscript:
    """Transcreve o áudio que um cliente mandou no WhatsApp. Levanta UnreadableAudio (não é OGG), AudioTooLong (grande
    ou longo demais), NoSpeech, CustomerAudioUnavailable ou o erro do transcritor. O custo vai para a parte "customer"
    da empresa, na sessão de quem chama e sem commit (vai junto com a mensagem do cliente)."""
    declared = content_type.split(";", 1)[0].strip().lower()
    moment = now or now_utc()
    started = time.monotonic()
    outcome = "ok"
    try:
        if not settings.voice_enabled:
            outcome = "voice_off"
            raise CustomerAudioUnavailable("a transcrição de áudios está desligada")
        if declared != CUSTOMER_AUDIO_TYPE or sniff_audio(audio) != CUSTOMER_AUDIO_TYPE:
            outcome = "not_audio"
            raise UnreadableAudio("o áudio do cliente não é OGG")
        if len(audio) > CUSTOMER_AUDIO_MAX_BYTES:
            outcome = "too_big"
            raise AudioTooLong(len(audio))
        workspace = db.get(Workspace, workspace_id)
        plan = db.scalar(select(Account.plan).where(Account.workspace_id == workspace_id))
        if workspace is None or plan is None:
            outcome = "account_gone"
            raise CustomerAudioUnavailable("a empresa não existe mais")
        if spend.mode(db, workspace_id, plan, now=moment) == "stop":
            outcome = "usage_paused"
            raise CustomerAudioUnavailable("a lua do mês encheu")
        keyterms = company_keyterms(db, workspace_id, workspace.name)
        try:
            transcript = provider.transcribe(audio, content_type=CUSTOMER_AUDIO_TYPE, keyterms=keyterms)
        except Exception as exc:
            outcome = "unreadable" if isinstance(exc, UnreadableAudio) else "failed"
            raise
        measured = transcript.duration_seconds
        seconds = measured if measured is not None else len(audio) / CUSTOMER_AUDIO_BYTES_PER_SECOND
        used = billable_seconds(seconds)
        spend.add_cost(
            db,
            workspace_id=workspace_id,
            period=spend.period_for(moment),
            category="customer",
            micro_usd=_cost(provider, used, keyterms=bool(keyterms)),
            now=moment,
        )
        if used > CUSTOMER_AUDIO_MAX_SECONDS + TOLERANCE_SECONDS:
            outcome = "too_long"
            raise AudioTooLong(used)
        text = " ".join(transcript.text.split())
        if not text:
            outcome = "no_speech"
            raise NoSpeech()
        confident = transcript.confidence is None or transcript.confidence >= MIN_CONFIDENCE
        return CustomerTranscript(text, round(seconds, 1), confident)
    finally:
        error = sys.exc_info()[1]
        if error is not None and outcome == "ok":
            outcome = "error"
        # Nunca o texto nem o áudio: só o que serve para acompanhar custo e falhas.
        logger.info(
            "customer audio transcription workspace=%s provider=%s outcome=%s bytes=%s latency_ms=%s",
            workspace_id,
            getattr(provider, "name", "?"),
            outcome,
            len(audio),
            round((time.monotonic() - started) * 1000),
        )


__all__ = [
    "AudioTooLong",
    "CUSTOMER_AUDIO_MAX_BYTES",
    "CUSTOMER_AUDIO_MAX_SECONDS",
    "CustomerAudioUnavailable",
    "CustomerTranscript",
    "NoSpeech",
    "OwnerTranscript",
    "TranscriptionError",
    "UnreadableAudio",
    "VoiceBusy",
    "VoicePaused",
    "VoiceQuotaExhausted",
    "billable_seconds",
    "make_provider",
    "max_audio_bytes",
    "transcribe_customer_audio",
    "transcribe_for_owner",
    "voice_status",
]
