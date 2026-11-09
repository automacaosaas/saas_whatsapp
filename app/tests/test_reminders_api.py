"""Rotas dos lembretes do dono (F1.4): listar, "Feito", "Adiar" e apagar, com relógio fixo e o aviso no Início.

"Contratei um freelancer hoje, me lembre de pagar ele sexta" vira um aviso de verdade às 9h de sexta, e some com
"Feito" ou "Adiar". Nada aqui chama a IA (o cliente de teste está em modo demonstração).
"""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models.account import Account
from app.models.owner_reminder import OwnerReminder
from app.services.business import reminders, watch
from app.tests.business_support import signup
from app.tests.mira_phase1_support import UTC, activity_lines, sp

EMAIL = "luiz@example.com"


class Clock:
    """O relógio do vigia e dos lembretes, parado onde o teste mandar."""

    def __init__(self, start: datetime) -> None:
        self.now = start.astimezone(UTC)

    def __call__(self) -> datetime:
        return self.now

    def at(self, moment: datetime) -> None:
        self.now = moment.astimezone(UTC)


@pytest.fixture()
def clock(monkeypatch) -> Clock:
    fixed = Clock(sp(2026, 11, 9, 14))  # segunda, 14h: o dono pede o lembrete para sexta
    monkeypatch.setattr(watch, "now_utc", fixed)
    monkeypatch.setattr(reminders, "now_utc", fixed)
    return fixed


def workspace_of(session_factory, email: str = EMAIL) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == email))


def add_reminder(session_factory, clock: Clock, email: str = EMAIL, **fields) -> str:
    """O que a ação create_reminder da Mira (F1.3) faz: guarda o lembrete pelo serviço."""
    fields.setdefault("title", "Pagar o freelancer")
    fields.setdefault("due_at", sp(2026, 11, 13, 9))
    with session_factory() as db:
        reminder = reminders.create(db, workspace_of(session_factory, email), now=clock.now, **fields)
        db.commit()
        return reminder.id


def notices(client: TestClient) -> list[dict]:
    response = client.get("/api/notices")
    assert response.status_code == 200, response.text
    return response.json()["notices"]


def reminder_notices(client: TestClient) -> list[dict]:
    return [n for n in notices(client) if n["kind"] == "reminder"]


def test_routes_need_a_session(client: TestClient) -> None:
    assert client.get("/api/reminders").status_code == 401
    assert client.post("/api/reminders/x/done").status_code == 401
    assert client.post("/api/reminders/x/snooze", json={"until": "2026-11-14T09:00:00"}).status_code == 401
    assert client.delete("/api/reminders/x").status_code == 401


def test_friday_9am_the_reminder_becomes_a_notice_with_its_data(client: TestClient, session_factory, clock) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock, kind="payable", amount_cents=80000, payee="João")

    listed = client.get("/api/reminders").json()["reminders"]
    assert [(r["id"], r["title"], r["status"]) for r in listed] == [(rid, "Pagar o freelancer", "open")]
    assert reminder_notices(client) == []  # antes da hora, nada de aviso

    clock.at(sp(2026, 11, 13, 9))  # sexta, 9h
    [notice] = reminder_notices(client)
    assert (notice["severity"], notice["title"]) == ("warning", "Pagar o freelancer")
    assert notice["body"] == "Você me pediu para lembrar hoje às 9h. R$\u00a0800,00 para João."
    assert (notice["actionLabel"], notice["actionHref"]) == ("Ver lembretes", "/rotinas#lembretes")
    assert notice["reminder"]["id"] == rid and notice["reminder"]["dueAt"] == listed[0]["dueAt"]
    assert client.get("/api/notices").json()["brief"].endswith("“Pagar o freelancer”.")

    clock.at(sp(2026, 11, 13, 10, 30))  # passou da hora: o aviso diz que está atrasado
    assert reminder_notices(client)[0]["body"].startswith("Era para hoje às 9h.")
    clock.at(sp(2026, 11, 14, 8))
    assert reminder_notices(client)[0]["body"].startswith("Era para ontem às 9h.")


def test_done_resolves_the_notice_and_logs_it(client: TestClient, session_factory, clock) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock)
    clock.at(sp(2026, 11, 13, 9, 2))
    [notice] = reminder_notices(client)

    response = client.post(f"/api/reminders/{rid}/done", json={"dueAt": notice["reminder"]["dueAt"]})
    assert response.status_code == 200, response.text
    assert response.json()["reminder"]["status"] == "done"
    assert reminder_notices(client) == []
    assert client.get("/api/reminders").json()["reminders"] == []
    done = client.get("/api/reminders?status=done").json()["reminders"]
    assert [r["id"] for r in done] == [rid]
    assert ("owner", "reminder_complete", "Lembrete concluído") in activity_lines_of(session_factory)

    # O mesmo toque de novo (pedido reenviado) não dá erro nem muda nada; sem dizer qual vez, é 409.
    assert client.post(f"/api/reminders/{rid}/done", json={"dueAt": notice["reminder"]["dueAt"]}).status_code == 200
    conflict = client.post(f"/api/reminders/{rid}/done")
    assert conflict.status_code == 409 and conflict.json()["detail"] == reminders.NOT_OPEN


def activity_lines_of(session_factory, email: str = EMAIL) -> list[tuple[str, str, str]]:
    with session_factory() as db:
        return activity_lines(db, workspace_of(session_factory, email))


def test_monthly_reminder_comes_back_next_month_as_a_new_notice(client: TestClient, session_factory, clock) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock, title="Pagar o aluguel", due_at=sp(2026, 12, 5, 9), repeat="monthly")
    clock.at(sp(2026, 12, 5, 9))
    [first] = reminder_notices(client)
    client.post(f"/api/notices/{first['id']}/dismiss")  # o dono tira da frente sem concluir
    assert reminder_notices(client) == []

    done = client.post(f"/api/reminders/{rid}/done", json={"dueAt": first["reminder"]["dueAt"]}).json()["reminder"]
    assert done["status"] == "open" and done["dueAt"] == sp(2027, 1, 5, 9).astimezone(UTC).isoformat()
    # Repetir o "Feito" daquela vez não pula fevereiro.
    again = client.post(f"/api/reminders/{rid}/done", json={"dueAt": first["reminder"]["dueAt"]}).json()["reminder"]
    assert again["dueAt"] == done["dueAt"]

    clock.at(sp(2027, 1, 5, 9))
    [back] = reminder_notices(client)  # venceu de novo: aparece como aviso novo, mesmo dispensado antes
    assert back["id"] == first["id"] and back["createdAt"] > first["createdAt"]


def test_snooze_hides_the_notice_until_the_new_time(client: TestClient, session_factory, clock) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock)
    clock.at(sp(2026, 11, 13, 9, 15))
    assert len(reminder_notices(client)) == 1

    response = client.post(f"/api/reminders/{rid}/snooze", json={"until": "2026-11-13T10:15:00"})  # sem fuso: SP
    assert response.status_code == 200, response.text
    snoozed = response.json()["reminder"]
    assert snoozed["remindAt"] == snoozed["snoozedUntil"] == sp(2026, 11, 13, 10, 15).astimezone(UTC).isoformat()
    assert reminder_notices(client) == []
    assert ("owner", "reminder_snooze", "Lembrete adiado") in activity_lines_of(session_factory)

    clock.at(sp(2026, 11, 13, 10, 15))
    [back] = reminder_notices(client)
    assert back["body"] == "Era para hoje às 9h."  # o vencimento era às 9h; o adiamento só segurou o aviso

    # Com fuso também vale (o "Em 1 hora" da tela manda a hora em UTC).
    later = client.post(f"/api/reminders/{rid}/snooze", json={"until": "2026-11-13T14:15:00Z"})
    assert later.json()["reminder"]["snoozedUntil"] == "2026-11-13T14:15:00+00:00"


@pytest.mark.parametrize(
    ("until", "detail"),
    [
        ("2026-11-13T09:00:00", reminders.SNOOZE_PAST),
        ("2032-01-01T09:00:00", reminders.TOO_FAR),
    ],
)
def test_snooze_checks_the_date_on_the_server(client: TestClient, session_factory, clock, until, detail) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock)
    clock.at(sp(2026, 11, 13, 9, 30))
    response = client.post(f"/api/reminders/{rid}/snooze", json={"until": until})
    assert response.status_code == 422 and response.json()["detail"] == detail
    with session_factory() as db:
        assert db.get(OwnerReminder, rid).snoozed_until is None


def test_snooze_cannot_bring_a_reminder_forward(client: TestClient, session_factory, clock) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock)  # sexta, 9h; agora é segunda
    response = client.post(f"/api/reminders/{rid}/snooze", json={"until": "2026-11-10T09:00:00"})
    assert response.status_code == 422 and response.json()["detail"] == reminders.SNOOZE_EARLY


@pytest.mark.parametrize(
    "body", [{}, {"until": "amanhã"}, {"until": None}, {"until": "2026-13-40T99:00:00"}]
)
def test_snooze_needs_a_valid_date(client: TestClient, session_factory, clock, body) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock)
    assert client.post(f"/api/reminders/{rid}/snooze", json=body).status_code == 422


def test_done_and_list_validate_their_input(client: TestClient, session_factory, clock) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock)
    assert client.post(f"/api/reminders/{rid}/done", json={"dueAt": "sexta"}).status_code == 422
    assert client.get("/api/reminders?status=todos").status_code == 422


def test_snoozing_a_finished_reminder_is_a_conflict(client: TestClient, session_factory, clock) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock)
    client.post(f"/api/reminders/{rid}/done")
    response = client.post(f"/api/reminders/{rid}/snooze", json={"until": "2026-11-20T09:00:00"})
    assert response.status_code == 409 and response.json()["detail"] == reminders.NOT_OPEN


def test_delete_removes_the_reminder_and_its_notice(client: TestClient, session_factory, clock) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock)
    clock.at(sp(2026, 11, 13, 9))
    assert len(reminder_notices(client)) == 1

    assert client.delete(f"/api/reminders/{rid}").status_code == 204
    assert reminder_notices(client) == [] and client.get("/api/reminders").json()["reminders"] == []
    with session_factory() as db:
        assert db.get(OwnerReminder, rid) is None
    assert ("owner", "reminder_delete", "Lembrete apagado") in activity_lines_of(session_factory)
    assert client.delete(f"/api/reminders/{rid}").status_code == 404


def test_another_company_gets_404_and_sees_nothing(client: TestClient, session_factory, clock) -> None:
    signup(client, email="a@example.com", company="A")
    rid = add_reminder(session_factory, clock, email="a@example.com")
    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="B")

    assert client.get("/api/reminders").json()["reminders"] == []
    for response in (
        client.post(f"/api/reminders/{rid}/done"),
        client.post(f"/api/reminders/{rid}/snooze", json={"until": "2026-11-20T09:00:00"}),
        client.delete(f"/api/reminders/{rid}"),
        client.post(f"/api/reminders/{'x' * 80}/done"),
    ):
        assert response.status_code == 404 and response.json()["detail"] == "Não achei esse lembrete."
    clock.at(sp(2026, 11, 13, 9))
    assert reminder_notices(client) == []  # o aviso é só da empresa A

    with session_factory() as db:
        still = db.get(OwnerReminder, rid)
        assert (still.status, still.snoozed_until) == ("open", None)
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"email": "a@example.com", "password": "senha-segura"})
    assert [n["reminder"]["id"] for n in reminder_notices(client)] == [rid]


def test_reminders_come_first_in_the_brief_order(client: TestClient, session_factory, clock) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})  # nasce o aviso de atenção do WhatsApp
    late = add_reminder(session_factory, clock, title="Ligar para o contador", due_at=sp(2026, 11, 12, 9))
    first = add_reminder(session_factory, clock, title="Pagar o freelancer", due_at=sp(2026, 11, 13, 9))
    clock.at(sp(2026, 11, 13, 9, 5))

    data = client.get("/api/notices").json()
    kinds = [(n["kind"], (n["reminder"] or {}).get("id")) for n in data["notices"]]
    assert kinds[:3] == [("reminder", late), ("reminder", first), ("whatsapp_missing", None)]
    assert data["brief"] == f"Separei {len(kinds)} avisos para você. O mais importante: o lembrete “Ligar para o contador”."
    # Dispensar devolve a lista na mesma ordem, com os lembretes juntos.
    dismissed = client.post(f"/api/notices/{data['notices'][-1]['id']}/dismiss").json()["notices"]
    assert [n["id"] for n in dismissed] == [n["id"] for n in data["notices"][:-1]]
    assert dismissed[0]["reminder"]["id"] == late
