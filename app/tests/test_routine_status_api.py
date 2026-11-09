"""Rotinas: cada rotina diz de que conexão precisa e se está parada porque ela está desligada (RC1)."""

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models.account import Account
from app.models.business_brain import AgentAutomation
from app.tests.business_support import signup


def approve_reminder(client: TestClient) -> None:
    thread = client.post("/api/threads", json={"text": "Lembre os clientes 1 dia antes do horário"}).json()
    message = thread["messages"][-1]
    assert message["proposal"]["kind"] == "automation"
    decided = client.post(f"/api/threads/{thread['id']}/messages/{message['id']}/decision", json={"decision": "accept"})
    assert decided.status_code == 200


def test_a_routine_is_stopped_while_its_channel_is_off(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    approve_reminder(client)

    [routine] = client.get("/api/automations").json()["automations"]
    assert (routine["connectorId"], routine["blockedBy"]) == ("whatsapp", None)

    client.put("/api/connections/whatsapp", json={"connected": False, "permission": "approve"})
    [routine] = client.get("/api/automations").json()["automations"]
    assert (routine["connectorId"], routine["blockedBy"]) == ("whatsapp", "whatsapp")
    assert routine["active"] is True  # a chave continua como o dono deixou; parada é outra coisa
    # Nada executa as rotinas ainda: a API nunca fala de última ou próxima execução.
    assert set(routine) == {"id", "title", "description", "schedule", "channel", "active", "connectorId", "blockedBy"}

    paused = client.patch(f"/api/automations/{routine['id']}", json={"active": False}).json()["automations"][0]
    assert paused["blockedBy"] == "whatsapp"  # a resposta do liga/desliga traz o mesmo estado

    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    assert client.get("/api/automations").json()["automations"][0]["blockedBy"] is None


def test_a_routine_without_a_connected_channel_is_never_stopped(client: TestClient, session_factory) -> None:
    signup(client)
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == "luiz@example.com"))
        db.add_all(
            [
                AgentAutomation(workspace_id=workspace_id, title="Resumo da semana", schedule="Toda segunda", channel=""),
                AgentAutomation(workspace_id=workspace_id, title="Avisar a equipe", schedule="Todo dia", channel="Mural"),
                AgentAutomation(workspace_id=workspace_id, title="Responder e-mails", schedule="Sempre", channel="E-mail"),
            ]
        )
        db.commit()

    routines = {r["title"]: r for r in client.get("/api/automations").json()["automations"]}
    assert (routines["Resumo da semana"]["connectorId"], routines["Resumo da semana"]["blockedBy"]) == (None, None)
    assert (routines["Avisar a equipe"]["connectorId"], routines["Avisar a equipe"]["blockedBy"]) == (None, None)
    # E-mail depende do Gmail, que ainda não existe: a rotina fica parada até ele chegar.
    assert (routines["Responder e-mails"]["connectorId"], routines["Responder e-mails"]["blockedBy"]) == ("gmail", "gmail")


def test_routines_of_another_company_do_not_mix(client: TestClient) -> None:
    signup(client, email="a@example.com", company="A")
    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    approve_reminder(client)
    client.post("/api/auth/logout")

    signup(client, email="b@example.com", company="B")
    assert client.get("/api/automations").json()["automations"] == []
