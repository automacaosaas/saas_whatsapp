import json
from collections.abc import Generator
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import hash_password, verify_password
from app.main import app
from app.services.business import claude_agent
from app.services.business.agent_service import InvalidSiteUrl, normalize_site_url


@pytest.fixture()
def client(tmp_path, monkeypatch) -> Generator[TestClient, None, None]:
    engine = create_engine(f"sqlite:///{tmp_path / 'business.db'}", future=True, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

    def override_get_db() -> Generator[Session, None, None]:
        db = local()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(settings, "scheduler_enabled", False)
    monkeypatch.setattr(settings, "db_auto_create_tables", False)
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "app_env", "development")
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def signup(client: TestClient, email: str = "luiz@example.com", company: str = "Clínica Sorriso") -> dict:
    response = client.post(
        "/api/auth/signup", json={"name": "Luiz", "email": email, "password": "senha-segura", "company": company}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_password_hash_roundtrip() -> None:
    stored = hash_password("abc12345")
    assert stored.startswith("scrypt$")
    assert verify_password("abc12345", stored)
    assert not verify_password("outra", stored)
    assert not verify_password("abc12345", "lixo")


def test_signup_login_logout_flow(client: TestClient) -> None:
    me = signup(client, email=" Luiz@Example.com ")
    assert me["user"]["email"] == "luiz@example.com"
    assert me["company"]["name"] == "Clínica Sorriso"
    assert me["plan"] == "free"
    assert me["agentMode"] == "demo"
    assert client.get("/api/me").status_code == 200

    duplicate = client.post(
        "/api/auth/signup", json={"name": "X", "email": "luiz@example.com", "password": "12345678", "company": "Y"}
    )
    assert duplicate.status_code == 409

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/me").status_code == 401

    wrong = client.post("/api/auth/login", json={"email": "luiz@example.com", "password": "errada"})
    assert wrong.status_code == 401
    unknown = client.post("/api/auth/login", json={"email": "ninguem@example.com", "password": "errada"})
    assert unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"]

    ok = client.post("/api/auth/login", json={"email": "LUIZ@example.com", "password": "senha-segura"})
    assert ok.status_code == 200
    assert client.get("/api/me").status_code == 200


def test_session_cookie_is_http_only(client: TestClient) -> None:
    response = client.post(
        "/api/auth/signup", json={"name": "Luiz", "email": "a@example.com", "password": "12345678", "company": "A"}
    )
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def test_endpoints_require_login(client: TestClient) -> None:
    for path in ("/api/me", "/api/brain", "/api/connections", "/api/automations", "/api/threads"):
        assert client.get(path).status_code == 401


def test_short_password_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/auth/signup", json={"name": "Luiz", "email": "a@example.com", "password": "123", "company": "A"}
    )
    assert response.status_code == 422


def test_brain_starts_with_company_name(client: TestClient) -> None:
    signup(client)
    layers = client.get("/api/brain").json()["layers"]
    assert [layer["id"] for layer in layers] == ["identity", "channels", "customers", "finance", "routines"]
    assert layers[0]["facts"] == ["Nome: Clínica Sorriso"]


def test_pro_connectors_need_pro_plan(client: TestClient) -> None:
    signup(client)
    blocked = client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    assert blocked.status_code == 402

    free_ok = client.put("/api/connections/site", json={"connected": True, "permission": "read"})
    assert free_ok.status_code == 200

    assert client.put("/api/connections/gmail", json={"connected": True, "permission": "read"}).status_code == 404
    assert client.put("/api/connections/unknown", json={"connected": True, "permission": "read"}).status_code == 404

    assert client.post("/api/account/plan", json={"plan": "pro"}).json()["plan"] == "pro"
    connectors = client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"}).json()
    whatsapp = next(c for c in connectors["connectors"] if c["id"] == "whatsapp")
    assert whatsapp == {**whatsapp, "connected": True, "permission": "approve"}

    channels = client.get("/api/brain").json()["layers"][1]["facts"]
    assert "WhatsApp Business conectado" in channels


def test_plan_switch_blocked_in_production(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "app_env", "production")
    assert client.post("/api/account/plan", json={"plan": "pro"}).status_code == 403


def test_agent_demo_flow_creates_automation_after_approval(client: TestClient) -> None:
    signup(client)
    first = client.post("/api/threads", json={"text": "Cobre quem está atrasado todo dia 10"})
    assert first.status_code == 201
    thread = first.json()
    assert [m["role"] for m in thread["messages"]] == ["user", "assistant"]
    assert thread["messages"][1]["proposal"]["kind"] == "connect"
    assert thread["messages"][1]["proposal"]["connectorId"] == "whatsapp"

    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})

    second = client.post(f"/api/threads/{thread['id']}/messages", json={"text": "Agora cobre todo dia 10"}).json()
    proposal_message = second["messages"][-1]
    assert proposal_message["proposal"]["kind"] == "automation"
    assert proposal_message["proposal"]["title"] == "Cobrança mensal no dia 10"
    assert proposal_message["proposal"]["status"] == "pending"

    decision_url = f"/api/threads/{thread['id']}/messages/{proposal_message['id']}/decision"
    accepted = client.post(decision_url, json={"decision": "accept"})
    assert accepted.status_code == 200
    assert accepted.json()["message"]["proposal"]["status"] == "accepted"
    assert client.post(decision_url, json={"decision": "accept"}).status_code == 409

    automations = client.get("/api/automations").json()["automations"]
    assert [a["title"] for a in automations] == ["Cobrança mensal no dia 10"]
    routines = client.get("/api/brain").json()["layers"][4]["facts"]
    assert routines == ["Cobrança mensal no dia 10 — Todo dia 10, às 9h"]

    paused = client.patch(f"/api/automations/{automations[0]['id']}", json={"active": False}).json()
    assert paused["automations"][0]["active"] is False

    assert [t["id"] for t in client.get("/api/threads").json()["threads"]] == [thread["id"]]


def test_automation_approval_requires_pro_and_connector(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    thread = client.post("/api/threads", json={"text": "Lembre os clientes 1 dia antes do horário"}).json()
    message = thread["messages"][-1]
    url = f"/api/threads/{thread['id']}/messages/{message['id']}/decision"

    client.put("/api/connections/whatsapp", json={"connected": False, "permission": "approve"})
    assert client.post(url, json={"decision": "accept"}).status_code == 409

    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    client.post("/api/account/plan", json={"plan": "free"})
    assert client.post(url, json={"decision": "accept"}).status_code == 402

    assert client.post(url, json={"decision": "dismiss"}).json()["message"]["proposal"]["status"] == "dismissed"
    assert client.get("/api/automations").json()["automations"] == []


def test_threads_are_isolated_between_companies(client: TestClient) -> None:
    signup(client, email="a@example.com", company="A")
    thread = client.post("/api/threads", json={"text": "Oi"}).json()
    client.post("/api/auth/logout")

    signup(client, email="b@example.com", company="B")
    assert client.get(f"/api/threads/{thread['id']}").status_code == 404
    assert client.post(f"/api/threads/{thread['id']}/messages", json={"text": "oi"}).status_code == 404
    assert client.get("/api/threads").json()["threads"] == []


def test_site_reading_in_demo_mode_stores_only_the_link(client: TestClient) -> None:
    signup(client)
    response = client.post("/api/brain/site", json={"url": "clinicasorriso.com.br"})
    assert response.status_code == 200
    identity = response.json()["layers"][0]["facts"]
    assert "Site: https://clinicasorriso.com.br/" in identity
    assert len(identity) == 2  # nome + link, nada inventado
    assert client.get("/api/me").json()["company"]["site"] == "https://clinicasorriso.com.br/"


@pytest.mark.parametrize(
    "url",
    ["http://localhost:8000", "http://127.0.0.1/", "https://10.0.0.1", "ftp://example.com", "https://user:pw@example.com",
     "https://example.com:8443", "intranet", "https://printer.local"],
)
def test_site_url_validation_rejects_internal_targets(url: str) -> None:
    with pytest.raises(InvalidSiteUrl):
        normalize_site_url(url)


def test_site_url_normalization() -> None:
    assert normalize_site_url("Example.com/Servicos#x") == ("https://example.com/Servicos", "example.com")


# ---------- agente com IA (cliente falso, sem rede) ----------

class FakeMessages:
    def __init__(self, response) -> None:
        self.response = response
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def fake_client(monkeypatch, response) -> FakeMessages:
    messages = FakeMessages(response)
    monkeypatch.setattr(claude_agent, "_client", lambda: SimpleNamespace(beta=SimpleNamespace(messages=messages)))
    return messages


def text_response(payload, stop_reason: str = "end_turn"):
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)])


def test_ai_agent_parses_structured_reply_and_sends_context(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    payload = {
        "reply": "Posso cuidar disso.",
        "proposal": {
            "kind": "connect",
            "title": "Conectar WhatsApp",
            "steps": ["Autorizar"],
            "description": None,
            "schedule": None,
            "channel": None,
            "connector_id": "whatsapp",
            "url": None,
        },
    }
    messages = fake_client(monkeypatch, text_response(payload))

    thread = client.post("/api/threads", json={"text": "Quero cobrar meus clientes"}).json()
    reply = thread["messages"][-1]
    assert reply["text"] == "Posso cuidar disso."
    assert reply["proposal"]["connectorId"] == "whatsapp"

    call = messages.calls[0]
    assert call["model"] == settings.agent_model
    assert call["fallbacks"] == "default"
    assert call["output_config"]["format"]["schema"] == claude_agent.TURN_SCHEMA
    assert call["messages"] == [{"role": "user", "content": "Quero cobrar meus clientes"}]
    assert "Clínica Sorriso" in call["system"][1]["text"]
    assert "cache_control" in call["system"][0]


def test_ai_agent_handles_refusal_and_invalid_output(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")

    fake_client(monkeypatch, text_response("", stop_reason="refusal"))
    refused = client.post("/api/threads", json={"text": "algo"}).json()["messages"][-1]
    assert refused["proposal"] is None and "não consigo" in refused["text"]

    fake_client(monkeypatch, text_response("não é json"))
    broken = client.post("/api/threads", json={"text": "algo"}).json()["messages"][-1]
    assert broken["proposal"] is None and "repetir" in broken["text"]


def test_ai_site_reading_adds_facts_from_model(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_client(
        monkeypatch,
        text_response(
            {
                "readable": True,
                "summary": "Clínica odontológica",
                "identity": ["Clínica odontológica em Campinas", "Atende de seg a sex, 8h às 18h"],
                "channels": ["WhatsApp (19) 99999-0000"],
                "finance": ["Aceita Pix e cartão em até 3x"],
            }
        ),
    )
    response = client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"})
    assert response.status_code == 200
    assert "4 informações novas" in response.json()["note"]
    tool = messages.calls[0]["tools"][0]
    assert tool["type"] == "web_fetch_20260209"
    assert tool["allowed_domains"] == ["sorriso.com.br"]

    fake_client(monkeypatch, text_response({"readable": False, "summary": "Página fora do ar", "identity": [], "channels": [], "finance": []}))
    failed = client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"})
    assert failed.status_code == 502
    assert failed.json()["detail"] == "Página fora do ar"
