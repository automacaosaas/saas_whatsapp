"""Histórico (GET /api/activity): cada ação relevante entra com quem fez, e nada sensível aparece."""

import json
from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.models.account import Account
from app.models.agent_activity import AgentActivity
from app.tests.business_support import ai_response, fake_ai, signup

PASSWORD = "senha-segura"  # a mesma de business_support.signup


def entries(client: TestClient) -> list[tuple[str, str, str]]:
    """(quem, ação, resumo) em ordem cronológica, para ler na ordem em que aconteceu."""
    response = client.get("/api/activity", params={"limit": 200})
    assert response.status_code == 200
    return [(i["actor"], i["action"], i["summary"]) for i in reversed(response.json()["items"])]


def new_entries(client: TestClient, before: list) -> list[tuple[str, str, str]]:
    after = entries(client)
    assert after[: len(before)] == before
    return after[len(before):]


def test_signup_is_logged_by_the_system(client: TestClient) -> None:
    signup(client)
    items = client.get("/api/activity").json()["items"]
    assert [(i["actor"], i["action"], i["summary"]) for i in items] == [("system", "account_created", "Conta criada")]
    assert set(items[0]) == {"id", "actor", "action", "summary", "createdAt"}
    assert isinstance(items[0]["id"], str)
    assert datetime.fromisoformat(items[0]["createdAt"]).tzinfo is not None


def test_connection_changes_are_logged_only_when_something_changes(client: TestClient) -> None:
    signup(client)
    before = entries(client)

    client.put("/api/connections/site", json={"connected": True, "permission": "read"})
    client.put("/api/connections/site", json={"connected": True, "permission": "read"})  # nada mudou
    client.put("/api/connections/site", json={"connected": True, "permission": "suggest"})
    client.put("/api/connections/site", json={"connected": False, "permission": "suggest"})
    client.put("/api/connections/google_maps", json={"connected": False, "permission": "auto"})
    assert client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"}).status_code == 402

    assert new_entries(client, before) == [
        ("owner", "connection_on", "Conexão ligada: Site e links"),
        ("owner", "connection_permission", "Nova permissão para Site e links: Sugerir"),
        ("owner", "connection_off", "Conexão desligada: Site e links"),
        ("owner", "connection_permission", "Nova permissão para Google Maps: Agir sozinha"),
    ]


def test_proposal_decisions_log_the_owner_and_what_mira_did(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    before = entries(client)

    thread = client.post("/api/threads", json={"text": "Lembre os clientes 1 dia antes do horário"}).json()
    proposal = thread["messages"][-1]
    url = f"/api/threads/{thread['id']}/messages/{proposal['id']}/decision"
    assert client.post(url, json={"decision": "accept"}).status_code == 200
    assert client.post(url, json={"decision": "accept"}).status_code == 409  # já decidida: nada novo

    other = client.post(f"/api/threads/{thread['id']}/messages", json={"text": "Cobre quem atrasar todo dia 5"}).json()
    dismissed = other["messages"][-1]
    client.post(f"/api/threads/{thread['id']}/messages/{dismissed['id']}/decision", json={"decision": "dismiss"})

    assert new_entries(client, before) == [
        ("owner", "proposal_accepted", "Proposta aprovada: Lembrete 1 dia antes do horário"),
        ("agent", "automation_created", "Guardei a rotina “Lembrete 1 dia antes do horário”."),
        ("owner", "proposal_dismissed", "Proposta descartada: Cobrança mensal no dia 5"),
    ]


def test_site_proposal_logs_the_approval_before_the_reading(client: TestClient) -> None:
    signup(client)
    before = entries(client)
    thread = client.post("/api/threads", json={"text": "Leia sorriso.com.br"}).json()
    proposal = thread["messages"][-1]
    assert proposal["proposal"]["kind"] == "brain"
    client.post(f"/api/threads/{thread['id']}/messages/{proposal['id']}/decision", json={"decision": "accept"})

    assert new_entries(client, before) == [
        ("owner", "proposal_accepted", "Proposta aprovada: Montar o cérebro a partir do site"),
        ("agent", "site_read", "Guardei o link do site sorriso.com.br."),
    ]


def test_site_reading_is_logged_by_mira(client: TestClient, monkeypatch) -> None:
    signup(client)
    client.post("/api/brain/site", json={"url": "clinicasorriso.com.br"})
    assert entries(client)[-1] == ("agent", "site_read", "Guardei o link do site clinicasorriso.com.br.")

    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    facts = {"readable": True, "summary": "Clínica", "identity": ["Clínica em Campinas"], "channels": [], "finance": []}
    fake_ai(monkeypatch, ai_response(facts))
    client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"})
    assert entries(client)[-1] == ("agent", "site_read", "Li o site www.sorriso.com.br e guardei 1 informação nova.")


def test_routine_pause_and_plan_changes_are_logged(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    client.post("/api/account/plan", json={"plan": "pro"})  # o mesmo plano: nada novo
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    thread = client.post("/api/threads", json={"text": "Lembre os clientes 1 dia antes do horário"}).json()
    proposal = thread["messages"][-1]
    client.post(f"/api/threads/{thread['id']}/messages/{proposal['id']}/decision", json={"decision": "accept"})
    routine = client.get("/api/automations").json()["automations"][0]
    before = entries(client)

    client.patch(f"/api/automations/{routine['id']}", json={"active": False})
    client.patch(f"/api/automations/{routine['id']}", json={"active": False})
    client.patch(f"/api/automations/{routine['id']}", json={"active": True})
    client.post("/api/account/plan", json={"plan": "studio"})

    assert new_entries(client, before) == [
        ("owner", "automation_paused", "Rotina pausada: Lembrete 1 dia antes do horário"),
        ("owner", "automation_activated", "Rotina ativada: Lembrete 1 dia antes do horário"),
        ("owner", "plan_changed", "Plano alterado para Studio"),
    ]
    assert ("owner", "plan_changed", "Plano alterado para Pro") in before


def test_carousels_and_account_actions_are_logged(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "studio"})
    before = entries(client)

    carousel = client.post("/api/carousels", json={"topic": "5 dicas para cuidar do sorriso", "goal": "teach"}).json()
    assert client.delete(f"/api/carousels/{carousel['id']}").status_code == 204
    assert client.get("/api/account/export").status_code == 200
    changed = client.post("/api/account/password", json={"currentPassword": PASSWORD, "newPassword": "senha-nova-123"})
    assert changed.status_code == 204
    assert client.post("/api/auth/logout-all").status_code == 204
    client.post("/api/auth/login", json={"email": "luiz@example.com", "password": "senha-nova-123"})

    assert new_entries(client, before) == [
        ("agent", "carousel_created", "Criei o carrossel “Exemplo: 5 dicas para cuidar do sorriso”."),
        ("owner", "carousel_deleted", "Carrossel apagado: Exemplo: 5 dicas para cuidar do sorriso"),
        ("owner", "data_exported", "Dados da empresa baixados"),
        ("owner", "password_changed", "Senha alterada e outros aparelhos desconectados"),
        ("owner", "sessions_ended", "Sessões encerradas em todos os aparelhos"),
    ]


def test_history_never_holds_passwords_tokens_or_message_contents(client: TestClient, session_factory) -> None:
    signup(client)
    token = client.cookies.get(settings.session_cookie_name)
    chat = "Meu cliente João paga com o cartão 4111 1111 1111 1111"
    client.post("/api/threads", json={"text": chat})
    client.post("/api/account/password", json={"currentPassword": PASSWORD, "newPassword": "outra-senha-forte"})
    client.post("/api/account/password", json={"currentPassword": "chute-errado", "newPassword": "mais-uma-senha"})
    client.get("/api/account/export")

    with session_factory() as db:
        stored = " ".join(db.scalars(select(AgentActivity.summary)))
    shown = json.dumps(client.get("/api/activity").json(), ensure_ascii=False)
    for secret in (PASSWORD, "outra-senha-forte", "chute-errado", "mais-uma-senha", token, chat, "4111", "João"):
        assert secret not in stored
        assert secret not in shown


def test_history_is_newest_first_limited_and_private(client: TestClient, session_factory) -> None:
    assert client.get("/api/activity").status_code == 401
    signup(client, email="a@example.com", company="A")
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == "a@example.com"))
        for n in range(230):
            db.add(AgentActivity(workspace_id=workspace_id, actor="agent", action="test", summary=f"Ação {n}"))
        db.commit()

    default = client.get("/api/activity").json()["items"]
    assert len(default) == 50
    assert [i["summary"] for i in default[:2]] == ["Ação 229", "Ação 228"]
    assert len(client.get("/api/activity", params={"limit": 500}).json()["items"]) == 200
    assert len(client.get("/api/activity", params={"limit": 3}).json()["items"]) == 3
    assert client.get("/api/activity", params={"limit": 0}).status_code == 422

    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="B")
    assert entries(client) == [("system", "account_created", "Conta criada")]
