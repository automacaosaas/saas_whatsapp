"""A interface da transcrição: o áudio do dono vira texto em pt-BR, com o fornecedor trocável pela configuração.

Hoje só existe o Deepgram (STT_PROVIDER=deepgram). Outro fornecedor entra como outra classe com o mesmo `transcribe`,
sem mudar a rota nem o painel. O falso dos testes fica em `fake.py`.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

# O que os navegadores gravam: WebM/Opus (Chrome, Firefox, Safari 18.4+), MP4/AAC (Safari antigo) e OGG/Opus.
AUDIO_TYPES: tuple[str, ...] = ("audio/webm", "audio/mp4", "audio/ogg")
LANGUAGE = "pt-BR"
# Quem transcreve, do jeito que a tela de Privacidade mostra.
PROVIDER_NAMES: dict[str, str] = {"deepgram": "Deepgram"}


def sniff_audio(data: bytes) -> str | None:
    """O formato do áudio pelos primeiros bytes (os "números mágicos" de cada formato), sem confiar no Content-Type:
    "audio/webm" (WebM/Matroska), "audio/ogg", "audio/mp4", "audio/wav" ou "audio/mpeg" (MP3); None quando os bytes
    não começam como áudio nenhum. WAV e MP3 são reconhecidos só para o log: o painel não grava neles."""
    if data[:4] == b"\x1a\x45\xdf\xa3":  # EBML
        return "audio/webm"
    if data[:4] == b"OggS":
        return "audio/ogg"
    if data[4:8] == b"ftyp":  # ISO BMFF: a primeira caixa do MP4/M4A
        return "audio/mp4"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    # MP3: a etiqueta ID3 ou o começo de um quadro MPEG (11 bits de sincronia e a camada preenchida).
    if data[:3] == b"ID3" or (len(data) >= 2 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0 and data[1] & 0x06):
        return "audio/mpeg"
    return None


@dataclass(frozen=True)
class Transcript:
    """O que o transcritor devolveu. Só o texto vai para o dono, e nada disso é guardado."""

    text: str
    duration_seconds: float | None  # quanto o áudio durou, pela conta do transcritor (None quando ele não diz)
    language: str
    confidence: float | None  # de 0 a 1 (None quando o transcritor não diz)


class TranscriptionError(Exception):
    """O transcritor falhou: fora do ar, demorou, chave errada ou resposta estranha. O dono vê 502."""


class UnreadableAudio(TranscriptionError):
    """O transcritor não conseguiu abrir o áudio (arquivo corrompido ou num formato que ele não lê). O dono vê 415."""


class SpeechToText(Protocol):
    """Um fornecedor de transcrição. Recebe o áudio inteiro (até 1 minuto) e devolve o texto em pt-BR."""

    name: str

    def transcribe(self, audio: bytes, *, content_type: str, keyterms: Sequence[str] = ()) -> Transcript:
        """`content_type` é o tipo do áudio sem parâmetros (ex.: "audio/webm"); `keyterms`, as palavras da empresa."""
        ...

    def cost_micro_usd(self, seconds: float, *, keyterms: bool) -> int:
        """Quanto `seconds` de áudio custam no fornecedor, em micro-dólares (arredondado para cima), com ou sem as
        palavras da empresa. Vai para a lua do mês da empresa (parte "Áudios")."""
        ...
