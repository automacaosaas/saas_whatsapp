"""Rota da voz do dono (F1.6): o áudio vira texto e nunca é guardado.

`POST /api/voice/transcriptions?seconds=7.3` com o próprio áudio no corpo (audio/webm, audio/mp4 ou audio/ogg, com ou
sem `;codecs=`), até VOICE_MAX_BYTES e VOICE_MAX_SECONDS. `seconds` é a duração que o navegador mediu. Devolve
`{text, durationSeconds, language, confident}`; o painel manda o texto direto para a conversa quando `confident`, e põe
na caixa para o dono conferir quando não.

A empresa vem sempre da sessão (get_current_account). A ordem das conferências importa: primeiro o que não custa nada
(sessão, voz ligada, tipo, duração e tamanho declarados, limite por minuto) e só então o corpo é lido, com teto: o
tamanho que cabe na duração declarada (transcription.max_audio_bytes), nunca mais que VOICE_MAX_BYTES. Antes de chegar
ao transcritor, os primeiros bytes ainda precisam ser do formato declarado (415 quando não são).
"""

import math
from dataclasses import dataclass

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api import limits
from app.api.deps import get_current_account
from app.core.config import settings
from app.core.database import get_db
from app.models.account import Account
from app.services.business import plans, spend
from app.services.voice import transcription
from app.services.voice.stt import AUDIO_TYPES, SpeechToText, TranscriptionError, UnreadableAudio

router = APIRouter(prefix="/api", tags=["voz"])

# Contra abuso (a franquia do mês é o teto de custo): um dono de verdade manda um áudio de cada vez.
VOICE_PER_MINUTE = 20
VOICE_LIMIT_KIND = limits.VOICE  # zerado junto com os outros limites quando a conta é apagada

VOICE_OFF = "A voz ainda não está ligada. Por enquanto, é só escrever pra mim."
UNSUPPORTED = "Não consegui abrir esse áudio. Tenta gravar de novo?"
NO_AUDIO = "Não chegou nenhum áudio. Tenta gravar de novo?"
NO_SPEECH = "Não ouvi nada. Tenta de novo, mais perto do microfone?"
BAD_SECONDS = "Não entendi quanto tempo tem esse áudio. Tenta gravar de novo?"
TOO_MANY = "Você mandou muitos áudios seguidos. Me dá um minutinho e tenta de novo?"
BUSY = "Ainda estou ouvindo o seu outro áudio. Espere ele terminar e mande de novo."
FAILED = "Não consegui entender o áudio agora. Tenta de novo ou escreve pra mim?"


def _span(seconds: int) -> str:
    """60 → "1 minuto", 120 → "2 minutos", 45 → "45 segundos"."""
    if seconds % 60 == 0:
        minutes = seconds // 60
        return "1 minuto" if minutes == 1 else f"{minutes} minutos"
    return f"{seconds} segundos"


def too_long() -> str:
    return f"Esse áudio ficou longo demais. Me manda em partes de até {_span(settings.voice_max_seconds)}?"


def quota_over(remaining: int) -> str:
    """O 429 do trilho de voz (uso justo: a lua do mês para antes dele, menos num abuso)."""
    if remaining <= 0:
        return plans.fair_use_message()
    left = "1 segundo" if remaining == 1 else f"{remaining} segundos"
    return f"Sobrou só {left} de voz este mês, e esse áudio passa disso. Manda um mais curto ou escreve pra mim?"


@dataclass(frozen=True)
class Audio:
    data: bytes
    content_type: str
    seconds: float


def speech_to_text() -> SpeechToText:
    """O transcritor configurado. Sem a chave do transcritor a voz está desligada, e o painel nem mostra o microfone."""
    if not settings.voice_enabled:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, VOICE_OFF)
    return transcription.make_provider()


def audio_type(header: str | None) -> str:
    """"audio/webm;codecs=opus" → "audio/webm". Outro tipo (ou nenhum) é 415."""
    media = (header or "").split(";", 1)[0].strip().lower()
    if media not in AUDIO_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, UNSUPPORTED)
    return media


def _declared(seconds: float | None) -> float:
    if seconds is None:  # o painel sempre manda; sem ela, reserva o máximo e acerta depois
        return float(settings.voice_max_seconds)
    if not math.isfinite(seconds):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, BAD_SECONDS)
    if seconds > settings.voice_max_seconds + transcription.TOLERANCE_SECONDS:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, too_long())
    return seconds


async def _body(request: Request, limit: int) -> bytes:
    """O corpo inteiro, só até `limit` bytes: passou disso, para de ler e responde 413."""
    length = request.headers.get("content-length")
    if length is not None and length.isdigit() and int(length) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, too_long())
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, too_long())
        chunks.append(chunk)
    return b"".join(chunks)


async def read_audio(
    request: Request,
    seconds: float | None = Query(default=None, gt=0, description="Duração que o navegador mediu, em segundos."),
    account: Account = Depends(get_current_account),
    _provider: SpeechToText = Depends(speech_to_text),
) -> Audio:
    content_type = audio_type(request.headers.get("content-type"))
    declared = _declared(seconds)
    limits.enforce(limits.account_key(VOICE_LIMIT_KIND, account.id), VOICE_PER_MINUTE, 60, TOO_MANY)
    # Quem declara 1 segundo não manda 3 MB: o teto acompanha a duração declarada (413 antes de ler o resto).
    data = await _body(request, transcription.max_audio_bytes(declared))
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, NO_AUDIO)
    return Audio(data, content_type, declared)


_AUDIO_BODY = {
    "requestBody": {
        "required": True,
        "description": "O áudio gravado no navegador, até 1 minuto. Não é guardado.",
        "content": {kind: {"schema": {"type": "string", "format": "binary"}} for kind in AUDIO_TYPES},
    }
}


@router.post("/voice/transcriptions", openapi_extra=_AUDIO_BODY)
def create_transcription(
    audio: Audio = Depends(read_audio),
    account: Account = Depends(get_current_account),
    provider: SpeechToText = Depends(speech_to_text),
    db: Session = Depends(get_db),
) -> dict:
    try:
        result = transcription.transcribe_for_owner(
            db,
            account,
            audio.data,
            content_type=audio.content_type,
            declared_seconds=audio.seconds,
            provider=provider,
        )
    except transcription.VoicePaused as exc:  # a lua do mês encheu: o microfone some até o dia 1º
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, str(exc), headers={spend.USAGE_STATE_HEADER: "paused"}
        ) from exc
    except transcription.VoiceQuotaExhausted as exc:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, quota_over(exc.remaining)) from exc
    except transcription.VoiceBusy as exc:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, BUSY, headers={"Retry-After": "5"}) from exc
    except transcription.AudioTooLong as exc:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, too_long()) from exc
    except transcription.NoSpeech as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, NO_SPEECH) from exc
    except UnreadableAudio as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, UNSUPPORTED) from exc
    except TranscriptionError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, FAILED) from exc
    return {
        "text": result.text,
        "durationSeconds": result.duration_seconds,
        "language": result.language,
        "confident": result.confident,
    }
