"""O que configure_logging (app/core/logging.py) tira dos logs que não são do app:

- o endereço de cada pedido HTTP que o httpx (e o httpx2, do SDK da Anthropic e do TestClient) escreve em INFO: o da
  mídia da Meta leva uma assinatura (hash=...) que serve para baixar o áudio do cliente;
- a query do registro de acessos do uvicorn nas rotas /webhook...: a verificação da Meta manda o token nela.
"""

import io
import logging

import httpx
import pytest
from uvicorn.logging import AccessFormatter

from app.core.config import settings
from app.core.logging import REQUEST_URL_LOGGERS, configure_logging
from app.models.whatsapp_account import WhatsAppAccount
from app.services.whatsapp.cloud_api import CloudApiClient
from app.tests.whatsapp_support import GRAPH_HOST, MEDIA_HOST, FakeMeta, no_network  # noqa: F401

pytestmark = pytest.mark.usefixtures("no_network")

PHONE_NUMBER_ID = "123456789012345"
SIGNED = "SECRETSIG"
ACCESS_FORMAT = '%s - "%s %s HTTP/%s" %d'


@pytest.fixture()
def configured_logging():
    """configure_logging de verdade, e depois os loggers voltam como estavam (nível, filtros, ligado ou não)."""
    names = ("uvicorn.access", *REQUEST_URL_LOGGERS)
    saved = {name: (logging.getLogger(name).level, list(logging.getLogger(name).filters)) for name in names}
    access_disabled = logging.getLogger("uvicorn.access").disabled
    configure_logging()
    yield
    for name, (level, filters) in saved.items():
        logger = logging.getLogger(name)
        logger.setLevel(level)
        logger.filters[:] = filters
    logging.getLogger("uvicorn.access").disabled = access_disabled


class SignedMediaMeta(FakeMeta):
    """A Meta falsa, com a URL da mídia assinada como a de verdade (…&hash=...)."""

    def handler(self, request: httpx.Request) -> httpx.Response:
        response = super().handler(request)
        if request.url.host == GRAPH_HOST and request.method == "GET":
            body = response.json()
            body["url"] = f"{body['url']}&ext=1&hash={SIGNED}"
            return httpx.Response(response.status_code, json=body)
        return response


def test_the_request_url_loggers_are_the_ones_the_libraries_use() -> None:
    # O httpx usa "httpx"; o SDK da Anthropic e o TestClient do Starlette usam o httpx2, que registra em "httpx2".
    assert set(REQUEST_URL_LOGGERS) == {"httpx", "httpx2"}


def test_the_signed_media_url_never_reaches_the_log(configured_logging, monkeypatch, caplog) -> None:
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", PHONE_NUMBER_ID)
    monkeypatch.setattr(settings, "whatsapp_access_token", "EAAG-token-de-teste")
    SignedMediaMeta().install(monkeypatch).add_media("778899", b"OggS-audio")
    account = WhatsAppAccount(
        id=1, workspace_id=1, phone_number_id=PHONE_NUMBER_ID, mode="test", credential_source="env", status="active"
    )
    caplog.set_level(logging.INFO)  # só o nível da raiz: o de cada logger fica o que configure_logging deixou
    media = CloudApiClient(account).download_media("778899", max_bytes=1_000)
    assert media.data == b"OggS-audio"
    assert "WhatsApp media downloaded" in caplog.text
    assert MEDIA_HOST not in caplog.text and GRAPH_HOST not in caplog.text
    assert SIGNED not in caplog.text and "hash=" not in caplog.text
    for name in REQUEST_URL_LOGGERS:
        assert logging.getLogger(name).getEffectiveLevel() == logging.WARNING


def _access_line(path: str) -> str:
    """Um registro como o do uvicorn, formatado pelo AccessFormatter dele, depois dos filtros do logger."""
    logger = logging.getLogger("uvicorn.access")
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(AccessFormatter('%(client_addr)s - "%(request_line)s" %(status_code)s', use_colors=False))
    level, disabled, propagate = logger.level, logger.disabled, logger.propagate
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.disabled, logger.propagate = False, False
    try:
        logger.info(ACCESS_FORMAT, "127.0.0.1:50000", "GET", path, "1.1", 200)
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
        logger.disabled, logger.propagate = disabled, propagate
    return stream.getvalue()


def test_the_access_log_drops_the_query_of_webhook_paths(configured_logging) -> None:
    line = _access_line("/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=TOKENX&hub.challenge=1")
    assert "TOKENX" not in line and "?" not in line
    assert '"GET /webhooks/whatsapp HTTP/1.1" 200' in line
    legacy = _access_line("/webhook?hub.verify_token=TOKENX")  # o webhook antigo dos lembretes também
    assert "TOKENX" not in legacy and '"GET /webhook HTTP/1.1" 200' in legacy
    other = _access_line("/api/notices?x=1")
    assert '"GET /api/notices?x=1 HTTP/1.1" 200' in other  # o resto do registro de acessos fica como era


def test_configure_logging_twice_installs_the_filter_once(configured_logging) -> None:
    configure_logging()
    names = [type(f).__name__ for f in logging.getLogger("uvicorn.access").filters]
    assert names.count("HideWebhookQuery") == 1
