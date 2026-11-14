"""O transcritor Deepgram com respostas simuladas (httpx.MockTransport): nenhum teste vai à rede nem gasta crédito."""

import logging

import httpx
import pytest

from app.services.voice import deepgram
from app.services.voice.deepgram import DeepgramSpeechToText
from app.services.voice.stt import Transcript, TranscriptionError, UnreadableAudio

AUDIO = b"\x1aE\xdf\xa3 audio webm de mentira"
SAID = "me lembra de pagar o freelancer na sexta"
KEY = "dg-chave-de-teste"


def heard(text: str = SAID, *, duration: float | None = 4.2, confidence: float | None = 0.96, **channel) -> dict:
    alternative = {"transcript": text, "words": []}
    if confidence is not None:
        alternative["confidence"] = confidence
    metadata = {"request_id": "req-123", "channels": 1}
    if duration is not None:
        metadata["duration"] = duration
    return {"metadata": metadata, "results": {"channels": [{"alternatives": [alternative], **channel}]}}


class FakeDeepgram:
    """O servidor do Deepgram de mentira: responde na ordem (a última resposta se repete) e guarda cada pedido."""

    def __init__(self, *replies) -> None:
        self.replies = list(replies)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        status, body = reply
        if isinstance(body, (bytes, str)):
            return httpx.Response(status, content=body)
        return httpx.Response(status, json=body)


def provider(server: FakeDeepgram, **kwargs) -> DeepgramSpeechToText:
    return DeepgramSpeechToText(KEY, transport=httpx.MockTransport(server), **kwargs)


def params(request: httpx.Request) -> list[tuple[str, str]]:
    return list(request.url.params.multi_items())


def test_manda_o_audio_cru_em_pt_br_com_nova_3_sem_entrar_na_melhoria_de_modelos():
    server = FakeDeepgram((200, heard()))

    provider(server).transcribe(AUDIO, content_type="audio/webm", keyterms=["Clínica Sorriso", "clareamento"])

    (request,) = server.requests
    assert request.method == "POST"
    assert (request.url.scheme, request.url.host, request.url.path) == ("https", "api.deepgram.com", "/v1/listen")
    assert params(request) == [
        ("model", "nova-3"),
        ("language", "pt-BR"),
        ("smart_format", "true"),
        ("punctuate", "true"),
        ("mip_opt_out", "true"),
        ("keyterm", "Clínica Sorriso"),
        ("keyterm", "clareamento"),
    ]
    assert request.headers["authorization"] == f"Token {KEY}"
    assert request.headers["content-type"] == "audio/webm"
    assert request.content == AUDIO


def test_o_modelo_vem_da_configuracao_e_sem_palavras_nao_vai_keyterm():
    server = FakeDeepgram((200, heard()))

    provider(server, model="nova-3-medical").transcribe(AUDIO, content_type="audio/mp4")

    (request,) = server.requests
    assert ("model", "nova-3-medical") in params(request)
    assert all(name != "keyterm" for name, _ in params(request))
    assert request.headers["content-type"] == "audio/mp4"


def test_le_texto_duracao_confianca_e_idioma():
    server = FakeDeepgram((200, heard(duration=7.62, confidence=0.91)))

    result = provider(server).transcribe(AUDIO, content_type="audio/ogg")

    assert result == Transcript(text=SAID, duration_seconds=7.62, language="pt-BR", confidence=0.91)


def test_idioma_detectado_quando_o_deepgram_diz():
    server = FakeDeepgram((200, heard(detected_language="pt")))

    assert provider(server).transcribe(AUDIO, content_type="audio/webm").language == "pt"


def test_silencio_vem_como_texto_vazio_e_nao_como_erro():
    server = FakeDeepgram((200, heard("", confidence=0.0, duration=2.0)))

    result = provider(server).transcribe(AUDIO, content_type="audio/webm")

    assert (result.text, result.duration_seconds, result.confidence) == ("", 2.0, 0.0)


def test_sem_alternativas_nem_duracao_tambem_e_texto_vazio():
    body = {"metadata": {"request_id": "r"}, "results": {"channels": [{"alternatives": []}]}}
    server = FakeDeepgram((200, body))

    result = provider(server).transcribe(AUDIO, content_type="audio/webm")

    assert result == Transcript(text="", duration_seconds=None, language="pt-BR", confidence=None)


@pytest.mark.parametrize("confidence, expected", [(1.7, 1.0), (-0.2, None), ("alta", None), (True, None)])
def test_confianca_estranha_fica_entre_zero_e_um_ou_some(confidence, expected):
    body = heard()
    body["results"]["channels"][0]["alternatives"][0]["confidence"] = confidence
    server = FakeDeepgram((200, body))

    assert provider(server).transcribe(AUDIO, content_type="audio/webm").confidence == expected


def test_recusa_com_palavras_da_empresa_tenta_uma_vez_sem_elas():
    server = FakeDeepgram((400, {"err_code": "Bad Request", "err_msg": "keyterm"}), (200, heard()))

    result = provider(server).transcribe(AUDIO, content_type="audio/webm", keyterms=["Clínica Sorriso"])

    assert result.text == SAID
    first, second = server.requests
    assert ("keyterm", "Clínica Sorriso") in params(first)
    assert all(name != "keyterm" for name, _ in params(second))
    assert second.content == AUDIO


def test_audio_que_o_deepgram_nao_abre_e_unreadable_sem_repetir_sem_palavras():
    server = FakeDeepgram((400, {"err_code": "Bad Request", "err_msg": "corrupt or unsupported data"}))

    with pytest.raises(UnreadableAudio):
        provider(server).transcribe(AUDIO, content_type="audio/webm")

    assert len(server.requests) == 1


def test_audio_ruim_com_palavras_da_empresa_tenta_duas_vezes_no_maximo():
    server = FakeDeepgram((400, {"err_code": "Bad Request"}))

    with pytest.raises(UnreadableAudio):
        provider(server).transcribe(AUDIO, content_type="audio/webm", keyterms=["Sorriso"])

    assert len(server.requests) == 2


@pytest.mark.parametrize("status", [401, 402, 403, 413, 429, 500, 502, 503])
def test_outros_erros_viram_falha_na_hora_sem_nova_tentativa_paga(status):
    server = FakeDeepgram((status, {"err_code": "ERRO", "err_msg": "algo"}))

    with pytest.raises(TranscriptionError) as error:
        provider(server).transcribe(AUDIO, content_type="audio/webm", keyterms=["Sorriso"])

    assert not isinstance(error.value, UnreadableAudio)
    assert len(server.requests) == 1


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ReadTimeout("demorou"),
        httpx.ConnectTimeout("demorou"),
        httpx.ConnectError("fora do ar"),
        httpx.RemoteProtocolError("caiu"),
    ],
)
def test_demora_e_rede_viram_falha_sem_nova_tentativa(failure):
    server = FakeDeepgram(failure)

    with pytest.raises(TranscriptionError):
        provider(server).transcribe(AUDIO, content_type="audio/webm", keyterms=["Sorriso"])

    assert len(server.requests) == 1


@pytest.mark.parametrize("body", [b"<html>erro</html>", {"metadata": {}}, {"results": "nada"}, ["lista"]])
def test_resposta_fora_do_formato_e_falha(body):
    server = FakeDeepgram((200, body))

    with pytest.raises(TranscriptionError):
        provider(server).transcribe(AUDIO, content_type="audio/webm")


def test_sem_chave_nao_existe_transcritor():
    with pytest.raises(ValueError):
        DeepgramSpeechToText("")


def test_espera_curta_por_padrao():
    assert deepgram.TIMEOUT.connect == 5.0
    assert deepgram.TIMEOUT.read == 20.0


def test_log_nunca_leva_o_texto_a_chave_nem_as_palavras_da_empresa(caplog):
    caplog.set_level(logging.DEBUG)
    # configure_logging (no começo de cada app) deixa o "httpx" só em WARNING; aqui ele volta a INFO para conferir
    # que, mesmo registrando o pedido, o filtro do Deepgram tira a query.
    caplog.set_level(logging.INFO, logger="httpx")
    ok = FakeDeepgram((200, heard()))
    provider(ok).transcribe(AUDIO, content_type="audio/webm", keyterms=["Clínica Sorriso"])
    failing = FakeDeepgram((400, {"err_code": "Bad Request"}), (500, {"err_code": "ERRO"}))
    with pytest.raises(TranscriptionError):
        provider(failing).transcribe(AUDIO, content_type="audio/webm", keyterms=["Clínica Sorriso"])

    assert "api.deepgram.com/v1/listen" in caplog.text  # o httpx registra o pedido, mas só o caminho
    for secret in (SAID, KEY, "Sorriso", "Cl%C3%ADnica", "keyterm="):
        assert secret not in caplog.text


@pytest.mark.parametrize(
    "seconds, keyterms, micro_usd",
    [(60, False, 4300), (60, True, 5600), (30, False, 2150), (1, False, 72), (0, True, 0)],
)
def test_custo_em_milionesimos_de_dolar(seconds, keyterms, micro_usd):
    assert deepgram.cost_micro_usd(seconds, keyterms=keyterms) == micro_usd
