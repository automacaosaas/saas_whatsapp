"""Deepgram Nova-3 em pt-BR, para áudio já gravado: o arquivo vai inteiro no corpo de um POST /v1/listen.

- Preço (deepgram.com/pricing, lido em 08/11/2026; docs/research/03-voz-e-assistente-flutuante.md): US$ 0,0043 por
  minuto de áudio, mais US$ 0,0013 por minuto quando vão as palavras da empresa (keyterm). Cobra por segundo.
- Privacidade: `mip_opt_out=true` tira o áudio do programa de melhoria de modelos do Deepgram. A chave fica só no
  servidor; nem o áudio nem o texto vão para o log.
- Sem novas tentativas pagas: falha de rede, demora ou erro do Deepgram viram TranscriptionError na hora. A única
  repetição é sem as palavras da empresa, quando o Deepgram recusa o pedido (400) antes de processar, o que não é
  cobrado: assim uma palavra que ele não aceite não derruba a voz.
"""

import logging
import math
from collections.abc import Sequence
from decimal import ROUND_CEILING, Decimal
from typing import Any

import httpx

from app.services.voice.stt import LANGUAGE, Transcript, TranscriptionError, UnreadableAudio

logger = logging.getLogger(__name__)

LISTEN_URL = "https://api.deepgram.com/v1/listen"
DEEPGRAM_HOST = "api.deepgram.com"
PRICES_AS_OF = "2026-11-08"
PRICE_PER_MINUTE_USD = Decimal("0.0043")
KEYTERM_PRICE_PER_MINUTE_USD = Decimal("0.0013")
# Um áudio de até 1 minuto volta em poucos segundos; passar disso é o Deepgram com problema e o dono esperando.
TIMEOUT = httpx.Timeout(20.0, connect=5.0)


class _HideDeepgramQuery(logging.Filter):
    """O httpx escreve no log o endereço inteiro de cada pedido, e o do Deepgram leva as palavras da empresa na query:
    no log fica só o caminho."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and any(_is_deepgram(arg) for arg in record.args):
            record.args = tuple(
                str(arg.copy_with(query=None)) if _is_deepgram(arg) else arg for arg in record.args
            )
        return True


def _is_deepgram(value: object) -> bool:
    return isinstance(value, httpx.URL) and value.host == DEEPGRAM_HOST and bool(value.query)


logging.getLogger("httpx").addFilter(_HideDeepgramQuery())


def cost_micro_usd(seconds: float, *, keyterms: bool) -> int:
    """Quanto um áudio custa no Deepgram, em milionésimos de dólar (arredondado para cima)."""
    per_minute = PRICE_PER_MINUTE_USD + (KEYTERM_PRICE_PER_MINUTE_USD if keyterms else Decimal(0))
    cost = per_minute * Decimal(str(max(seconds, 0))) / Decimal(60) * Decimal(1_000_000)
    return int(cost.to_integral_value(rounding=ROUND_CEILING))


class DeepgramSpeechToText:
    """O transcritor da Fase 1. `transport` existe para os testes (httpx.MockTransport): nenhum teste vai à rede."""

    name = "Deepgram"

    def __init__(
        self,
        api_key: str,
        *,
        model: str = "nova-3",
        transport: httpx.BaseTransport | None = None,
        timeout: httpx.Timeout = TIMEOUT,
    ) -> None:
        if not api_key:
            raise ValueError("sem DEEPGRAM_API_KEY a voz fica desligada")
        self._api_key = api_key
        self.model = model
        self._transport = transport
        self._timeout = timeout

    def cost_micro_usd(self, seconds: float, *, keyterms: bool) -> int:
        """O preço do Deepgram para `seconds` de áudio (veja `cost_micro_usd` do módulo)."""
        return cost_micro_usd(seconds, keyterms=keyterms)

    def params(self, keyterms: Sequence[str] = ()) -> list[tuple[str, str]]:
        params = [
            ("model", self.model),
            ("language", LANGUAGE),
            ("smart_format", "true"),  # pontuação e números ("350 reais", "dia 10")
            ("punctuate", "true"),
            ("mip_opt_out", "true"),
        ]
        params.extend(("keyterm", term) for term in keyterms)
        return params

    def _post(self, audio: bytes, content_type: str, keyterms: Sequence[str]) -> httpx.Response:
        try:
            with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
                return client.post(
                    LISTEN_URL,
                    params=self.params(keyterms),
                    headers={"Authorization": f"Token {self._api_key}", "Content-Type": content_type},
                    content=audio,
                )
        except httpx.TimeoutException as exc:
            logger.warning("deepgram timeout model=%s", self.model)
            raise TranscriptionError("o Deepgram demorou demais") from exc
        except httpx.RequestError as exc:
            logger.warning("deepgram unreachable model=%s error=%s", self.model, type(exc).__name__)
            raise TranscriptionError("não deu para falar com o Deepgram") from exc

    def transcribe(self, audio: bytes, *, content_type: str, keyterms: Sequence[str] = ()) -> Transcript:
        response = self._post(audio, content_type, keyterms)
        if response.status_code == 400 and keyterms:
            logger.warning(
                "deepgram refused the request with keyterms, retrying without them err_code=%s request_id=%s",
                _error_code(response),
                _request_id(response),
            )
            response = self._post(audio, content_type, ())
        if response.status_code == 400:
            logger.info(
                "deepgram could not read the audio type=%s bytes=%s err_code=%s request_id=%s",
                content_type,
                len(audio),
                _error_code(response),
                _request_id(response),
            )
            raise UnreadableAudio("o Deepgram não abriu o áudio")
        if response.status_code != 200:
            # 401/403: chave errada; 402: créditos acabaram; 429: limite do Deepgram; 5xx: fora do ar.
            logger.error(
                "deepgram error status=%s err_code=%s request_id=%s",
                response.status_code,
                _error_code(response),
                _request_id(response),
            )
            raise TranscriptionError(f"o Deepgram respondeu {response.status_code}")
        return _transcript(response)


def _json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _error_code(response: httpx.Response) -> str:
    data = _json(response)
    return str(data.get("err_code", "")) if isinstance(data, dict) else ""


def _request_id(response: httpx.Response) -> str:
    data = _json(response)
    metadata = data.get("metadata") if isinstance(data, dict) else None
    if isinstance(metadata, dict) and metadata.get("request_id"):
        return str(metadata["request_id"])
    if isinstance(data, dict) and data.get("request_id"):
        return str(data["request_id"])
    return response.headers.get("dg-request-id", "")


def _number(value: Any, *, upper: float | None = None) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        return None
    return min(float(value), upper) if upper is not None else float(value)


def _transcript(response: httpx.Response) -> Transcript:
    """A melhor alternativa do primeiro canal. Sem fala, o Deepgram manda o texto vazio (e não um erro)."""
    data = _json(response)
    if not isinstance(data, dict) or not isinstance(data.get("results"), dict):
        logger.error("deepgram answered in an unexpected format request_id=%s", _request_id(response))
        raise TranscriptionError("resposta do Deepgram fora do formato")
    metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    channels = data["results"].get("channels") or []
    channel = channels[0] if isinstance(channels, list) and channels and isinstance(channels[0], dict) else {}
    alternatives = channel.get("alternatives") or []
    best = alternatives[0] if isinstance(alternatives, list) and alternatives and isinstance(alternatives[0], dict) else {}
    text = best.get("transcript") if isinstance(best.get("transcript"), str) else ""
    language = channel.get("detected_language") if isinstance(channel.get("detected_language"), str) else LANGUAGE
    return Transcript(
        text=text,
        duration_seconds=_number(metadata.get("duration")),
        language=language or LANGUAGE,
        confidence=_number(best.get("confidence"), upper=1.0),
    )
