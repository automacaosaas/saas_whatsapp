"""O cliente da Cloud API por empresa: simulado por padrão, de verdade só com todas as travas abertas, e nunca com o
token, o texto ou o telefone inteiro em log ou erro. A Meta é sempre a falsa (FakeMeta)."""

import json
import logging

import httpx
import pytest

from app.core.config import settings
from app.models.whatsapp_account import WhatsAppAccount
from app.services.whatsapp import cloud_api
from app.services.whatsapp.cloud_api import (
    CloudApiClient,
    WhatsAppMediaTooLarge,
    WhatsAppProviderError,
    WhatsAppSendBlocked,
    WhatsAppTransportError,
    real_send_blockers,
)
from app.tests.whatsapp_support import FakeMeta, meta_error, no_network  # noqa: F401 - no_network é fixture

PHONE_NUMBER_ID = "100200300400"
TOKEN = "TOKEN-SENTINELA-nao-pode-vazar-123"
APP_SECRET = "SEGREDO-SENTINELA-do-app-456"
CUSTOMER = "5511987654321"
BODY = "Seu pedido sai às 18h. Texto que não pode ir para o log."

pytestmark = pytest.mark.usefixtures("no_network")


def _account(**overrides) -> WhatsAppAccount:
    values = {
        "id": 1, "workspace_id": 1, "phone_number_id": PHONE_NUMBER_ID, "mode": "test", "credential_source": "env",
        "status": "active",
    }
    values.update(overrides)
    return WhatsAppAccount(**values)


@pytest.fixture()
def meta(monkeypatch) -> FakeMeta:
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", PHONE_NUMBER_ID)
    monkeypatch.setattr(settings, "whatsapp_access_token", TOKEN)
    return FakeMeta().install(monkeypatch)


@pytest.fixture()
def real(monkeypatch, meta) -> FakeMeta:
    """Todas as travas do envio de verdade abertas."""
    monkeypatch.setattr(settings, "whatsapp_mock_mode", False)
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", True)
    monkeypatch.setattr(settings, "whatsapp_app_secret", APP_SECRET)
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_verify_token", "um-token-de-verificacao-longo-e-aleatorio")
    monkeypatch.setattr(settings, "whatsapp_api_version", "v26.0")
    return meta


def _no_secret_in(text: str) -> None:
    assert TOKEN not in text
    assert APP_SECRET not in text
    assert "Bearer" not in text
    assert BODY not in text
    assert CUSTOMER not in text


# ---------- modo simulado ----------

def test_mock_mode_sends_nothing(meta, monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_mock_mode", True)
    client = CloudApiClient(_account())
    assert client.simulated is True
    text_ack = client.send_text(CUSTOMER, BODY)
    template_ack = client.send_template(CUSTOMER, "hello_world", "en_US")
    assert meta.requests == []
    assert text_ack.simulated and template_ack.simulated
    assert text_ack.provider_message_id.startswith("mock-")
    assert text_ack.provider_message_id != template_ack.provider_message_id


# ---------- as travas do envio de verdade ----------

def test_real_send_disabled_blocks_without_http(meta, monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_mock_mode", False)
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", False)
    with pytest.raises(WhatsAppSendBlocked) as caught:
        CloudApiClient(_account()).send_text(CUSTOMER, BODY)
    assert caught.value.code == "real_send_disabled"
    assert meta.requests == []


@pytest.mark.parametrize(
    "setting, value",
    [
        ("whatsapp_app_secret", ""),
        ("whatsapp_verify_token", "change-me"),
        ("whatsapp_api_version", "v20.0"),
        ("whatsapp_require_signature", False),
    ],
)
def test_unsafe_config_blocks(real, monkeypatch, setting, value):
    monkeypatch.setattr(settings, setting, value)
    with pytest.raises(WhatsAppSendBlocked) as caught:
        CloudApiClient(_account()).send_text(CUSTOMER, BODY)
    assert caught.value.code == "unsafe_config"
    assert real.requests == []


def test_other_number_has_no_credentials(real):
    """O token do .env só vale para o número que o .env nomeia: outra empresa, com outro número, não envia."""
    with pytest.raises(WhatsAppSendBlocked) as caught:
        CloudApiClient(_account(phone_number_id="999888777666")).send_text(CUSTOMER, BODY)
    assert caught.value.code == "no_credentials"
    assert real.requests == []


def test_missing_token_has_no_credentials(real, monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_access_token", "")
    assert real_send_blockers(_account()) == ["no_credentials"]


def test_disabled_account_is_blocked(real):
    with pytest.raises(WhatsAppSendBlocked) as caught:
        CloudApiClient(_account(status="disabled")).send_text(CUSTOMER, BODY)
    assert caught.value.code == "account_disabled"
    assert real.requests == []


def test_blockers_are_empty_when_everything_is_allowed(real):
    assert real_send_blockers(_account()) == []


def test_real_text_send_has_the_exact_request_shape(real):
    ack = CloudApiClient(_account()).send_text(CUSTOMER, BODY)
    assert ack.simulated is False
    assert ack.provider_message_id == "wamid.out.1"
    assert len(real.requests) == 1
    request = real.requests[0]
    assert request.method == "POST"
    assert str(request.url) == f"https://graph.facebook.com/v26.0/{PHONE_NUMBER_ID}/messages"
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert json.loads(request.content) == {
        "messaging_product": "whatsapp",
        "to": CUSTOMER,
        "type": "text",
        "text": {"body": BODY, "preview_url": False},
    }


def test_real_template_send(real):
    ack = CloudApiClient(_account()).send_template(CUSTOMER, "hello_world", "en_US")
    assert ack.provider_message_id == "wamid.out.1"
    assert real.sent == [
        {
            "messaging_product": "whatsapp",
            "to": CUSTOMER,
            "type": "template",
            "template": {"name": "hello_world", "language": {"code": "en_US"}},
        }
    ]


def test_empty_or_long_text_is_refused_before_anything(real):
    client = CloudApiClient(_account())
    with pytest.raises(ValueError):
        client.send_text(CUSTOMER, "   ")
    with pytest.raises(ValueError):
        client.send_text(CUSTOMER, "a" * 4097)
    assert real.requests == []


# ---------- erros da Meta ----------

def test_meta_error_keeps_only_the_codes(real, caplog):
    real.fail("send", meta_error(131047, f"Re-engagement message {TOKEN} {BODY}"))
    caplog.set_level(logging.DEBUG)
    with pytest.raises(WhatsAppProviderError) as caught:
        CloudApiClient(_account()).send_text(CUSTOMER, BODY)
    assert caught.value.status_code == 400
    assert caught.value.error_code == "131047"
    assert "131047" in str(caught.value)
    assert "Re-engagement" not in str(caught.value)
    _no_secret_in(str(caught.value))
    _no_secret_in(caplog.text)
    assert "***4321" in caplog.text  # o telefone só mascarado


def test_rate_limit_code_is_parsed(real):
    real.fail("send", meta_error(130429, "Rate limit hit", 429))
    with pytest.raises(WhatsAppProviderError) as caught:
        CloudApiClient(_account()).send_text(CUSTOMER, BODY)
    assert (caught.value.status_code, caught.value.error_code) == (429, "130429")


def test_answer_without_message_id_is_an_error(real):
    real.fail("send", httpx.Response(200, json={"messages": []}))
    with pytest.raises(WhatsAppProviderError):
        CloudApiClient(_account()).send_text(CUSTOMER, BODY)


def test_timeout_is_a_transport_error(real, monkeypatch, caplog):
    def timeout(request):
        raise httpx.ReadTimeout("timed out", request=request)

    monkeypatch.setattr(
        cloud_api, "make_http_client", lambda: httpx.Client(transport=httpx.MockTransport(timeout), timeout=20.0)
    )
    caplog.set_level(logging.DEBUG)
    with pytest.raises(WhatsAppTransportError) as caught:
        CloudApiClient(_account()).send_text(CUSTOMER, BODY)
    assert caught.value.__cause__ is None
    _no_secret_in(str(caught.value))
    _no_secret_in(caplog.text)


# ---------- mídia (o áudio do cliente) ----------

def test_download_media_returns_bytes_and_mime(meta, monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_mock_mode", True)  # baixar é leitura: vale no modo simulado
    meta.add_media("778899", b"OggS-audio-de-teste", "audio/ogg")
    media = CloudApiClient(_account()).download_media("778899", max_bytes=1_000)
    assert media.data == b"OggS-audio-de-teste"
    assert media.mime_type == "audio/ogg"
    assert [request.url.host for request in meta.requests] == ["graph.facebook.com", "lookaside.fbsbx.com"]
    assert all(request.headers["Authorization"] == f"Bearer {TOKEN}" for request in meta.requests)
    assert str(meta.requests[0].url) == "https://graph.facebook.com/v26.0/778899"


def test_download_media_refuses_big_files(meta):
    meta.add_media("778899", b"x" * 2_000)
    with pytest.raises(WhatsAppMediaTooLarge):
        CloudApiClient(_account()).download_media("778899", max_bytes=1_000)
    assert len(meta.requests) == 1  # o tamanho que a Meta informa já basta: nem baixa


def test_download_media_stops_when_the_file_is_bigger_than_announced(meta):
    meta.add_media("778899", b"x" * 2_000)
    original = meta.handler

    def lying(request):
        response = original(request)
        if request.url.host == "graph.facebook.com":
            body = json.loads(response.content)
            body["file_size"] = 10
            return httpx.Response(200, json=body)
        return response

    meta.handler = lying
    with pytest.raises(WhatsAppMediaTooLarge):
        CloudApiClient(_account()).download_media("778899", max_bytes=1_000)


def test_download_media_needs_the_token(meta, monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_access_token", "")
    meta.add_media("778899", b"audio")
    with pytest.raises(WhatsAppSendBlocked) as caught:
        CloudApiClient(_account()).download_media("778899", max_bytes=1_000)
    assert caught.value.code == "no_credentials"
    assert meta.requests == []


def test_download_media_only_sends_the_token_to_meta_hosts(meta):
    meta.add_media("778899", b"audio")
    original = meta.handler

    def elsewhere(request):
        response = original(request)
        if request.url.host == "graph.facebook.com":
            return httpx.Response(200, json={"url": "https://example.com/roubo", "mime_type": "audio/ogg"})
        return response

    meta.handler = elsewhere
    with pytest.raises(WhatsAppProviderError):
        CloudApiClient(_account()).download_media("778899", max_bytes=1_000)
    assert [request.url.host for request in meta.requests] == ["graph.facebook.com"]


def test_download_media_error_from_meta(meta):
    meta.fail("media", meta_error(131052, "Media download error", 400))
    with pytest.raises(WhatsAppProviderError) as caught:
        CloudApiClient(_account()).download_media("778899", max_bytes=1_000)
    assert caught.value.error_code == "131052"


def test_token_never_reaches_the_logs(real, caplog):
    """Com valores-sentinela, nenhuma chamada do cliente põe o token (nem o segredo, o texto ou o telefone) no log."""
    caplog.set_level(logging.DEBUG)
    client = CloudApiClient(_account())
    real.add_media("778899", b"audio")
    client.send_text(CUSTOMER, BODY)
    client.send_template(CUSTOMER, "hello_world", "en_US")
    client.download_media("778899", max_bytes=1_000)
    real.fail("send", meta_error(131047))
    with pytest.raises(WhatsAppProviderError):
        client.send_text(CUSTOMER, BODY)
    with pytest.raises(WhatsAppSendBlocked):
        CloudApiClient(_account(phone_number_id="999888777666")).send_text(CUSTOMER, BODY)
    assert caplog.records
    _no_secret_in(caplog.text)
