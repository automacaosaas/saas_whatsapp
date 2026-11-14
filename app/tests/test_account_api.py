"""Privacidade e segurança: baixar os dados, trocar a senha, sair de todos os aparelhos, apagar a conta e os limites
de tentativas no login e no cadastro."""

import json
import logging
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.api import business, limits
from app.api.account import WRONG_PASSWORD
from app.api.limits import TOO_MANY_ATTEMPTS
from app.core import rate_limit
from app.core.config import settings
from app.core.database import Base, build_engine
from app.main import app
from app.models.account import Account, AccountSession
from app.models.agent_activity import AgentActivity
from app.models.agent_notice import AgentNotice
from app.models.business_brain import AgentAutomation, AgentMessage, AgentThread, BrainFact, Connection
from app.models.carousel import Carousel
from app.models.contact import Contact
from app.models.workspace import Workspace
from app.tests.business_support import ai_response, fake_ai_during, same_browser, signup

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EMAIL = "luiz@example.com"
PASSWORD = "senha-segura"  # a mesma de business_support.signup
NEW_PASSWORD = "nova-senha-123"
WORKSPACE_TABLES = (BrainFact, Connection, AgentAutomation, AgentThread, Carousel, AgentNotice, AgentActivity)


def device() -> TestClient:
    """Outro aparelho: outro navegador, com os próprios cookies, falando com a mesma API."""
    return TestClient(app)


def from_ip(ip: str) -> TestClient:
    async def asgi(scope, receive, send):
        await app({**scope, "client": (ip, 50000)}, receive, send)

    return TestClient(asgi)


def login(client: TestClient, password: str = PASSWORD, email: str = EMAIL):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def change_password(client: TestClient, current: str, new: str = NEW_PASSWORD):
    return client.post("/api/account/password", json={"currentPassword": current, "newPassword": new})


def delete_account(client: TestClient, password: str):
    return client.request("DELETE", "/api/account", json={"password": password})


def fill_everything(client: TestClient) -> None:
    """Pelo menos uma linha em cada tabela da Mira: fatos, conexão, rotina, conversa, carrossel, avisos e histórico."""
    client.post("/api/account/plan", json={"plan": "studio"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    thread = client.post("/api/threads", json={"text": "Lembre os clientes 1 dia antes do horário"}).json()
    proposal = thread["messages"][-1]
    client.post(f"/api/threads/{thread['id']}/messages/{proposal['id']}/decision", json={"decision": "accept"})
    assert client.post("/api/carousels", json={"topic": "5 dicas para cuidar do sorriso", "goal": "teach"}).status_code == 201
    assert client.get("/api/notices").status_code == 200


def ids(session_factory, email: str) -> tuple[int, int]:
    with session_factory() as db:
        return db.execute(select(Account.id, Account.workspace_id).where(Account.email == email)).one()


def row_counts(session_factory, account_id: int, workspace_id: int) -> dict[str, int]:
    with session_factory() as db:
        counts = {
            model.__tablename__: db.scalar(select(func.count()).select_from(model).where(model.workspace_id == workspace_id))
            for model in WORKSPACE_TABLES
        }
        counts["agent_messages"] = db.scalar(
            select(func.count()).select_from(AgentMessage).join(AgentThread).where(AgentThread.workspace_id == workspace_id)
        )
        counts["account_sessions"] = db.scalar(
            select(func.count()).select_from(AccountSession).where(AccountSession.account_id == account_id)
        )
        counts["accounts"] = db.scalar(select(func.count()).select_from(Account).where(Account.id == account_id))
        counts["workspaces"] = db.scalar(select(func.count()).select_from(Workspace).where(Workspace.id == workspace_id))
    return counts


# ---------- baixar os dados ----------

def test_export_has_everything_but_the_password(client: TestClient) -> None:
    assert client.get("/api/account/export").status_code == 401
    signup(client)
    fill_everything(client)

    response = client.get("/api/account/export")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == 'attachment; filename="luvela-dados.json"'
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-type"] == "application/json"
    raw = response.text
    assert PASSWORD not in raw and "scrypt$" not in raw and "password" not in raw.lower()

    data = json.loads(raw)
    assert set(data) == {
        "exportedAt", "account", "company", "brain", "connections", "automations", "threads", "carousels", "activity",
        # Fase 1 (migração 0024): conferidas em test_mira_phase1_account.py.
        "brainSnapshots", "brainGaps", "actions", "reminders", "documents", "usage", "aiUsage", "signals", "accessLogs",
        # Os avisos e o resumo deles escrito pela IA: test_fix_sec_core_export.py.
        "notices", "watchBrief",
        # A IA que evolui (migração 0025): conferidas em test_mira_ai_evolution_account.py.
        "learningRuns", "aiBatchItems",
        # A lua de cada mês (migração 0026).
        "spend",
        # O WhatsApp da empresa (migração 0027): conferido em test_whatsapp_account_data.py.
        "whatsapp",
    }
    assert set(data["account"]) == {"name", "email", "plan", "createdAt"}
    assert (data["account"]["email"], data["account"]["plan"]) == (EMAIL, "studio")
    assert data["company"] == {
        "name": "Clínica Sorriso",
        "site": "",
        "segment": None,
        # A noite nasce ligada (nada roda enquanto o recurso estiver desligado no servidor); a Rede só vale depois de
        # o dono ver a chave e ligar (learning.network_on).
        "learningSleep": True,
        "learningNetwork": False,
        "learningChangedAt": None,
        "learningPausedUntil": None,
        # Sem dinheiro interno: nem o teto de IA em segundo plano nem o valor incluído da empresa (micro-dólares).
        "internal": False,
    }
    assert {"layer": "identity", "text": "Nome: Clínica Sorriso"}.items() <= data["brain"][0].items()
    assert [(c["connector"], c["connected"]) for c in data["connections"]] == [("whatsapp", True)]
    assert [a["title"] for a in data["automations"]] == ["Lembrete 1 dia antes do horário"]
    [thread] = data["threads"]
    assert [m["role"] for m in thread["messages"]] == ["user", "assistant"]
    assert thread["messages"][0]["text"] == "Lembre os clientes 1 dia antes do horário"
    assert thread["messages"][1]["proposal"]["status"] == "accepted"
    assert len(data["carousels"]) == 1 and data["carousels"][0]["slides"]
    assert {"account_created", "automation_created", "carousel_created"} <= {a["action"] for a in data["activity"]}

    assert client.get("/api/activity").json()["items"][0]["action"] == "data_exported"


def test_export_only_has_the_own_company(client: TestClient) -> None:
    signup(client)
    fill_everything(client)
    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="Outra")

    data = client.get("/api/account/export").json()
    assert data["company"]["name"] == "Outra"
    assert (data["threads"], data["automations"], data["carousels"], data["connections"]) == ([], [], [], [])


# ---------- senha e sessões ----------

def test_password_change_keeps_this_device_and_signs_out_the_others(client: TestClient) -> None:
    assert change_password(client, PASSWORD).status_code == 401
    signup(client)
    phone = device()
    assert login(phone).status_code == 200

    wrong = change_password(client, "errada")
    assert wrong.status_code == 400
    assert wrong.json()["detail"] == WRONG_PASSWORD
    assert change_password(client, PASSWORD, new="curta").status_code == 422
    assert phone.get("/api/me").status_code == 200  # nada mudou ainda

    assert change_password(client, PASSWORD).status_code == 204
    assert client.get("/api/me").status_code == 200
    assert phone.get("/api/me").status_code == 401
    assert login(phone).status_code == 401
    assert login(phone, NEW_PASSWORD).status_code == 200


def test_password_checks_are_limited_per_account(client: TestClient) -> None:
    signup(client)
    for _ in range(5):
        assert change_password(client, "chute").status_code == 400
    blocked = change_password(client, PASSWORD)
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == TOO_MANY_ATTEMPTS
    assert delete_account(client, PASSWORD).status_code == 429  # a mesma contagem protege a exclusão


def test_logout_all_ends_every_session(client: TestClient, session_factory) -> None:
    assert client.post("/api/auth/logout-all").status_code == 401
    signup(client)
    phone = device()
    assert login(phone).status_code == 200

    response = client.post("/api/auth/logout-all")
    assert response.status_code == 204
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("mira_session=") and "max-age=0" in cookie
    assert client.get("/api/me").status_code == 401
    assert phone.get("/api/me").status_code == 401
    account_id, workspace_id = ids(session_factory, EMAIL)
    assert row_counts(session_factory, account_id, workspace_id)["account_sessions"] == 0
    assert login(client).status_code == 200


# ---------- apagar a conta ----------

def test_delete_account_erases_the_company_and_nothing_else(client: TestClient, session_factory) -> None:
    assert delete_account(client, PASSWORD).status_code == 401
    other = device()
    signup(other, email="b@example.com", company="Outra")
    fill_everything(other)
    signup(client)
    fill_everything(client)
    assert login(device()).status_code == 200  # uma segunda sessão da conta que vai ser apagada

    mine, theirs = ids(session_factory, EMAIL), ids(session_factory, "b@example.com")
    assert all(row_counts(session_factory, *mine).values())
    before_theirs = row_counts(session_factory, *theirs)

    assert delete_account(client, "errada").status_code == 400
    assert client.request("DELETE", "/api/account", json={}).status_code == 422
    assert all(row_counts(session_factory, *mine).values())

    response = delete_account(client, PASSWORD)
    assert response.status_code == 204
    assert response.headers["set-cookie"].lower().startswith("mira_session=")
    assert set(row_counts(session_factory, *mine).values()) == {0}
    assert row_counts(session_factory, *theirs) == before_theirs
    assert client.get("/api/me").status_code == 401
    assert login(client).status_code == 401
    assert other.get("/api/me").status_code == 200

    signup(client)  # o e-mail fica livre de novo


def test_delete_account_keeps_a_company_row_still_used_elsewhere(client: TestClient, session_factory, caplog) -> None:
    signup(client)
    account_id, workspace_id = ids(session_factory, EMAIL)
    with session_factory() as db:
        db.add(Contact(workspace_id=workspace_id, name="Cliente antigo", phone="+5511999990000", kind="client"))
        db.commit()

    with caplog.at_level(logging.WARNING, logger="app.api.account"):
        assert delete_account(client, PASSWORD).status_code == 204
    counts = row_counts(session_factory, account_id, workspace_id)
    assert counts["accounts"] == 0 and counts["workspaces"] == 1
    assert f"workspace kept because other rows still reference it workspace_id={workspace_id}" in caplog.text


# ---------- apagar a conta enquanto a IA ainda trabalha ----------

def delete_from_another_tab(client: TestClient, answers: list[int]):
    other_tab = same_browser(client)
    return lambda: answers.append(delete_account(other_tab, PASSWORD).status_code)


def assert_next_company_starts_clean(client: TestClient, session_factory, before: tuple[int, int]) -> None:
    """A próxima empresa a se cadastrar não herda nada da que foi apagada: nem ids, nem dados."""
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Account)) == 0
        for model in WORKSPACE_TABLES:
            assert db.scalar(select(func.count()).select_from(model)) == 0, model.__tablename__
    signup(client, email="b@example.com", company="Empresa B")
    account_id, workspace_id = ids(session_factory, "b@example.com")
    assert account_id != before[0] and workspace_id != before[1]  # ids apagados nunca voltam
    assert client.get("/api/carousels").json() == {"carousels": []}
    layers = client.get("/api/brain").json()["layers"]
    assert [fact for layer in layers for fact in layer["facts"]] == ["Nome: Empresa B"]
    assert [i["summary"] for i in client.get("/api/activity").json()["items"]] == ["Conta criada"]


def test_carousel_finished_after_the_account_was_deleted_is_dropped(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client, email="a@example.com", company="Empresa A")
    client.post("/api/account/plan", json={"plan": "studio"})
    before = ids(session_factory, "a@example.com")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    answers: list[int] = []
    slides = [{"kind": kind, "headline": kind, "body": "", "bullets": [], "emoji": None} for kind in ("cover", "content", "cta")]
    fake_ai_during(
        monkeypatch,
        delete_from_another_tab(client, answers),
        ai_response({"title": "Segredos da Empresa A", "caption": "Legenda #a #b #c", "slides": slides}),
    )

    response = client.post("/api/carousels", json={"topic": "Segredos da Empresa A", "goal": "teach", "slides": 3})
    assert answers == [204]
    assert response.status_code == 401
    assert response.json()["detail"] == "Essa conta foi apagada."
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    assert_next_company_starts_clean(client, session_factory, before)


def test_site_read_finished_after_the_account_was_deleted_is_dropped(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client, email="a@example.com", company="Empresa A")
    before = ids(session_factory, "a@example.com")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    answers: list[int] = []
    facts = {
        "readable": True,
        "summary": "Clínica",
        "identity": ["Atende na Rua Secreta, 42", "Consulta custa R$ 300"],
        "channels": ["WhatsApp (11) 99999-0000"],
        "finance": ["Aceita Pix"],
    }
    fake_ai_during(monkeypatch, delete_from_another_tab(client, answers), ai_response(facts))

    response = client.post("/api/brain/site", json={"url": "clinica-a.com.br"})
    assert answers == [204]
    assert response.status_code == 401
    assert response.json()["detail"] == "Essa conta foi apagada."
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    assert_next_company_starts_clean(client, session_factory, before)


def test_chat_reply_finished_after_the_account_was_deleted_is_dropped(
    client: TestClient, session_factory, monkeypatch
) -> None:
    signup(client, email="a@example.com", company="Empresa A")
    before = ids(session_factory, "a@example.com")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    answers: list[int] = []
    fake_ai_during(monkeypatch, delete_from_another_tab(client, answers), ai_response({"reply": "Oi!", "proposal": None}))

    response = client.post("/api/threads", json={"text": "Oi, Mira"})
    assert answers == [204]
    assert response.status_code == 401
    assert response.json()["detail"] == "Essa conta foi apagada."
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(AgentMessage)) == 0
    assert_next_company_starts_clean(client, session_factory, before)


def test_app_engine_enforces_sqlite_foreign_keys(tmp_path) -> None:
    engine = build_engine(f"sqlite:///{tmp_path / 'chaves.db'}")
    try:
        Base.metadata.create_all(bind=engine)
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        with Session(engine) as db, pytest.raises(IntegrityError, match="FOREIGN KEY"):
            db.add(AgentActivity(workspace_id=999, actor="agent", action="x", summary="órfã"))
            db.commit()
    finally:
        engine.dispose()


def test_deleting_the_account_clears_its_usage_limits(client: TestClient, session_factory) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "studio"})
    account_id, _ = ids(session_factory, EMAIL)
    client.post("/api/carousels", json={"topic": "5 dicas para cuidar do sorriso", "goal": "teach", "slides": 3})
    client.post("/api/assist/reply", json={"customerName": "Ana", "messages": [{"from": "customer", "text": "Oi"}]})
    client.post("/api/threads", json={"text": "Oi"})
    client.post("/api/brain/site", json={"url": "sorriso.com.br"})
    change_password(client, "chute")
    # Áudios e notas só contam com a voz ligada e uma nota de verdade: aqui a contagem é marcada direto no limitador.
    # (E a leitura do site que não deu certo só conta com a IA ligada.)
    for kind in (limits.VOICE, limits.DOCUMENTS, limits.SITE_READ_FAILED):
        rate_limit.hit(limits.account_key(kind, account_id), 100, 3600)
    keys = {limits.account_key(kind, account_id) for kind in limits.ACCOUNT_LIMITS}
    assert keys <= set(rate_limit._buckets)

    assert delete_account(client, PASSWORD).status_code == 204
    assert not keys & set(rate_limit._buckets)


# ---------- limites no login e no cadastro ----------

def test_login_locks_after_five_failures_per_email_and_ip(client: TestClient) -> None:
    signup(client)
    signup(device(), email="b@example.com", company="B")
    for _ in range(5):
        assert login(client, "errada").status_code == 401

    blocked = login(client)
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == "Muitas tentativas. Tente de novo em alguns minutos."
    assert login(client, email=" LUIZ@Example.com ").status_code == 429  # o mesmo e-mail, escrito diferente
    assert login(client, email="b@example.com").status_code == 200  # outro e-mail, mesmo IP
    assert login(from_ip("203.0.113.7")).status_code == 200  # mesmo e-mail, outro IP


def test_login_window_and_reset_on_success(client: TestClient, monkeypatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(rate_limit, "_clock", lambda: now[0])
    signup(client)

    for _ in range(4):
        login(client, "errada")
    assert login(client).status_code == 200  # o login certo zera a contagem
    for _ in range(5):
        assert login(client, "errada").status_code == 401
    assert login(client).status_code == 429

    now[0] += 15 * 60  # passou a janela de 15 minutos
    assert login(client).status_code == 200


def test_signup_is_limited_per_ip(client: TestClient) -> None:
    for n in range(10):
        signup(client, email=f"dono{n}@example.com", company=f"Empresa {n}")
    blocked = client.post(
        "/api/auth/signup", json={"name": "X", "email": "mais@example.com", "password": PASSWORD, "company": "Y"}
    )
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == TOO_MANY_ATTEMPTS
    signup(from_ip("198.51.100.20"), email="mais@example.com")


def test_login_is_also_limited_per_email_across_ips(client: TestClient) -> None:
    signup(client)
    for n in range(business.LOGIN_FAILURES_PER_EMAIL):
        assert login(from_ip(f"198.51.100.{n}"), "errada").status_code == 401
    blocked = login(from_ip("203.0.113.50"))  # outro IP, e até com a senha certa
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == TOO_MANY_ATTEMPTS
    signup(device(), email="b@example.com", company="B")
    assert login(from_ip("203.0.113.51"), email="b@example.com").status_code == 200  # outro e-mail não sofre


def test_login_attempts_are_capped_per_ip_across_emails(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(business, "LOGIN_ATTEMPTS_PER_IP", 3)
    for n in range(3):
        assert login(client, email=f"inventado{n}@example.com").status_code == 401
    assert login(client, email="mais-um@example.com").status_code == 429
    assert login(from_ip("203.0.113.8"), email="mais-um@example.com").status_code == 401  # outro IP segue normal
    assert not any(key.startswith("login:mais-um@example.com:testclient") for key in rate_limit._buckets)


def test_default_proxy_setting_ignores_a_forged_forwarded_for(client: TestClient) -> None:
    """Com o padrão do contêiner, o X-Forwarded-For de quem não é o proxy local não troca o IP do limite."""
    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
    [default] = re.findall(r"\$\{FORWARDED_ALLOW_IPS:-([^}]*)\}", dockerfile)
    assert default == "127.0.0.1"
    compose = (PROJECT_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "FORWARDED_ALLOW_IPS: ${FORWARDED_ALLOW_IPS:-127.0.0.1}" in compose

    signup(client)
    proxied = TestClient(ProxyHeadersMiddleware(app, trusted_hosts=default))
    for n in range(5):
        forged = {"X-Forwarded-For": f"198.51.100.{n}"}
        assert proxied.post("/api/auth/login", json={"email": EMAIL, "password": "errada"}, headers=forged).status_code == 401
    again = proxied.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD}, headers={"X-Forwarded-For": "1.2.3.4"})
    assert again.status_code == 429
