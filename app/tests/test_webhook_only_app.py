"""O app só do webhook (app/webhook_only.py), a porta que vai para o túnel no teste com o número da Meta: uma rota só,
fechado sem o segredo do app, assinatura sempre conferida, sem registro de acessos (o token de verificação viria nele).
"""

import json
import logging
from collections import OrderedDict
from collections.abc import Generator
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app import webhook_only
from app.core import rate_limit
from app.core.config import settings
from app.core.database import build_engine, get_db
from app.models.whatsapp_account import WhatsAppEvent
from app.tests.whatsapp_support import (
    DispatchSpy,
    bind_number,
    make_company,
    no_network,  # noqa: F401
    sign,
    text_payload,
)
from app.webhook_only import app as webhook_app

pytestmark = pytest.mark.usefixtures("no_network")

URL = "/webhooks/whatsapp"
NUMBER = "1000000000000001"
CUSTOMER = "5511987654321"
SECRET = "segredo-do-app-de-teste-0123456789"
VERIFY = "verificacao-longa-de-teste-abcdef"


@contextmanager
def _client_on(session_factory, monkeypatch, schema_engine: Engine) -> Generator[TestClient, None, None]:
    """O app só do webhook com o banco do teste; a conferência da migração (na subida) olha `schema_engine`."""

    def override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "whatsapp_verify_token", VERIFY)
    monkeypatch.setattr(settings, "whatsapp_app_secret", SECRET)
    monkeypatch.setattr(settings, "whatsapp_require_signature", False)  # o segredo sozinho já liga a conferência
    monkeypatch.setattr(rate_limit, "_buckets", OrderedDict())
    monkeypatch.setattr(webhook_only, "_database_engine", lambda: schema_engine)  # nunca o app.db
    access_log = logging.getLogger("uvicorn.access")
    was_disabled = access_log.disabled
    webhook_app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(webhook_app) as test_client:
            yield test_client
    finally:
        webhook_app.dependency_overrides.clear()
        access_log.disabled = was_disabled


@pytest.fixture()
def webhook_client(session_factory, monkeypatch) -> Generator[TestClient, None, None]:
    with _client_on(session_factory, monkeypatch, session_factory.kw["bind"]) as test_client:
        yield test_client


@pytest.fixture()
def company(session_factory) -> int:
    with session_factory() as db:
        account = make_company(db, name="Pizzaria Aurora")
        bind_number(db, account.workspace_id, NUMBER)
        return account.workspace_id


def _verify(client: TestClient, token: str = VERIFY):
    return client.get(URL, params={"hub.mode": "subscribe", "hub.verify_token": token, "hub.challenge": "4242"})


def _post(client: TestClient, payload: dict, *, signature: str | None = None):
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if signature is not None:
        headers["X-Hub-Signature-256"] = signature if signature != "right" else sign(body, SECRET)
    return client.post(URL, content=body, headers=headers)


def _stored(session_factory) -> int:
    with session_factory() as db:
        return db.scalar(select(func.count(WhatsAppEvent.id))) or 0


def test_only_the_whatsapp_webhook_exists() -> None:
    # O que o app sabe atender, pela descrição que o próprio FastAPI monta (a página /openapi.json não existe aqui).
    assert set(webhook_app.openapi()["paths"]) == {URL}
    assert webhook_app.docs_url is None and webhook_app.redoc_url is None and webhook_app.openapi_url is None


@pytest.mark.parametrize(
    "path",
    ["/", "/docs", "/redoc", "/openapi.json", "/health", "/entrar", "/api/account/me", "/api/business/threads", "/webhook"],
)
def test_everything_else_is_404(webhook_client, path) -> None:
    assert webhook_client.get(path).status_code == 404
    assert webhook_client.post(path, json={}).status_code == 404


def test_meta_verification_returns_the_challenge(webhook_client) -> None:
    response = _verify(webhook_client)
    assert response.status_code == 200
    assert response.text == "4242"
    assert _verify(webhook_client, "outro-token").status_code == 403


def test_a_signed_message_is_stored_and_dispatched(webhook_client, session_factory, company, monkeypatch) -> None:
    spy = DispatchSpy(monkeypatch)
    response = _post(webhook_client, text_payload(NUMBER, wamid="wamid.1", wa_id=CUSTOMER, text="oi"), signature="right")
    assert response.status_code == 200
    assert response.json() == {"status": "received", "stored": 1, "duplicates": 0, "ignored": 0}
    assert _stored(session_factory) == 1
    assert [seen["workspace_id"] for seen in spy.messages] == [company]


@pytest.mark.parametrize("signature", [None, "sha256=" + "0" * 64, "nada"])
def test_an_unsigned_or_badly_signed_message_never_enters(
    webhook_client, session_factory, company, monkeypatch, signature
) -> None:
    spy = DispatchSpy(monkeypatch)
    response = _post(webhook_client, text_payload(NUMBER, wamid="wamid.2", wa_id=CUSTOMER, text="oi"), signature=signature)
    assert response.status_code == 403
    assert _stored(session_factory) == 0
    assert spy.messages == []


def test_without_the_app_secret_the_public_door_is_closed(webhook_client, session_factory, company, monkeypatch) -> None:
    """No app de sempre, em desenvolvimento, o webhook aceita aviso sem assinatura. Na porta pública, nunca."""
    monkeypatch.setattr(settings, "whatsapp_app_secret", "")
    spy = DispatchSpy(monkeypatch)
    assert _verify(webhook_client).status_code == 503
    payload = text_payload(NUMBER, wamid="wamid.3", wa_id=CUSTOMER, text="oi")
    assert _post(webhook_client, payload).status_code == 503
    assert _post(webhook_client, payload, signature="right").status_code == 503
    assert _stored(session_factory) == 0
    assert spy.messages == []


def test_access_log_is_off_and_security_headers_are_on(webhook_client) -> None:
    assert logging.getLogger("uvicorn.access").disabled is True
    response = _verify(webhook_client)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_no_log_line_carries_the_verify_token_or_the_secret(webhook_client, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    _verify(webhook_client)
    _verify(webhook_client, "outro-token")
    _post(webhook_client, text_payload(NUMBER, wamid="wamid.4", wa_id=CUSTOMER, text="oi"), signature="nada")
    # Só o que o servidor escreve (o cliente de teste, httpx, registra o endereço que ele mesmo pediu).
    server = [record for record in caplog.records if record.name.split(".")[0] in ("app", "uvicorn", "fastapi")]
    assert server, "o servidor deveria ter registrado as recusas"
    logged = "\n".join(record.getMessage() for record in server)
    assert VERIFY not in logged and SECRET not in logged and "outro-token" not in logged


# ---------- banco sem a migração 0028 ----------

@pytest.mark.parametrize(
    "schema",
    [
        [],  # banco vazio: nem a tabela
        ["CREATE TABLE whatsapp_events (id INTEGER PRIMARY KEY, dedupe_key VARCHAR(160), state VARCHAR(16))"],  # 0027
    ],
)
def test_a_database_before_0028_keeps_the_door_closed(
    session_factory, company, monkeypatch, tmp_path, caplog, schema
) -> None:
    """Sem as colunas da 0028 (attempts, claimed_at...), cada aviso daria erro e a Meta desistiria dele: a porta fica
    fechada (503) até rodar a migração, e o log diz o que fazer."""
    old = build_engine(f"sqlite:///{tmp_path / 'antigo.db'}")
    with old.begin() as connection:
        for statement in schema:
            connection.execute(text(statement))
    spy = DispatchSpy(monkeypatch)
    caplog.set_level(logging.ERROR, logger="app.webhook_only")
    try:
        with _client_on(session_factory, monkeypatch, old) as client:
            verify = _verify(client)
            post = _post(client, text_payload(NUMBER, wamid="wamid.old", wa_id=CUSTOMER, text="oi"), signature="right")
    finally:
        old.dispose()
    assert (verify.status_code, verify.json()) == (503, {"detail": "Database is not migrated"})
    assert (post.status_code, post.json()) == (503, {"detail": "Database is not migrated"})
    assert _stored(session_factory) == 0 and spy.messages == []
    assert "python -m alembic upgrade head" in caplog.text


def test_a_migrated_database_opens_the_door(webhook_client) -> None:
    assert webhook_app.state.database_ready is True
    assert _verify(webhook_client).status_code == 200
