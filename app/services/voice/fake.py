"""Um transcritor de mentira, para os testes: nenhum teste chama o Deepgram de verdade.

Ele devolve o texto que o teste escolheu (ou o erro) e anota só o tamanho e o tipo de cada áudio que recebeu, mais as
palavras da empresa: nem o falso guarda o que o dono falou.
"""

from collections.abc import Callable, Sequence

from app.services.voice import deepgram
from app.services.voice.stt import LANGUAGE, Transcript


class FakeSpeechToText:
    name = "Transcritor de teste"

    def __init__(
        self,
        text: str = "Me lembra de pagar o freelancer na sexta",
        *,
        duration_seconds: float | None = 4.2,
        confidence: float | None = 0.97,
        language: str = LANGUAGE,
        error: Exception | None = None,
        during: Callable[[], None] | None = None,
    ) -> None:
        self.text = text
        self.duration_seconds = duration_seconds
        self.confidence = confidence
        self.language = language
        self.error = error
        # Roda uma vez, no meio da primeira transcrição: o que outra aba faz enquanto o áudio é transcrito.
        self.during = during
        self.calls: list[dict] = []

    def cost_micro_usd(self, seconds: float, *, keyterms: bool) -> int:
        """A mesma tabela do Deepgram (as contas dos testes são as de verdade)."""
        return deepgram.cost_micro_usd(seconds, keyterms=keyterms)

    def transcribe(self, audio: bytes, *, content_type: str, keyterms: Sequence[str] = ()) -> Transcript:
        self.calls.append({"size": len(audio), "content_type": content_type, "keyterms": list(keyterms)})
        if self.during is not None:
            during, self.during = self.during, None
            during()
        if self.error is not None:
            raise self.error
        return Transcript(self.text, self.duration_seconds, self.language, self.confidence)
