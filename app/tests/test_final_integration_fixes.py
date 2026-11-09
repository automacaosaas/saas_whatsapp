"""Achados da revisão da Fase 1 que nenhum dos consertos cobriu, resolvidos na integração final.

- B4: a mesma foto enviada duas vezes enquanto a primeira ainda é lida (dois toques, outra aba) virava duas notas e
  gastava a franquia duas vezes.
- "todo dia 31" pedido em fevereiro no modo demonstração pulava fevereiro (o primeiro lembrete caía em 31 de março).
- O modo demonstração recebe o Cérebro: corrigir o horário que já existe não duplica.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.models.account import Account
from app.models.ai_usage import UsageCounter
from app.models.document import Document
from app.models.owner_reminder import OwnerReminder
from app.services.business import demo_agent, reminders
from app.tests.business_support import add_facts, ai_response, fake_ai_during, same_browser
from app.tests.fiscal_support import PNG, ai_document, signup_with_plan, upload
from evals.harness.world import frozen_clock

EMAIL = "luiz@example.com"
SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def _used(session_factory, metric: str) -> int:
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == EMAIL))
        return db.scalar(
            select(func.coalesce(func.sum(UsageCounter.used), 0)).where(
                UsageCounter.workspace_id == workspace_id, UsageCounter.metric == metric
            )
        )


def test_the_same_photo_sent_twice_while_the_first_is_read_is_one_note(
    client: TestClient, session_factory, monkeypatch, tmp_path
) -> None:
    monkeypatch.setattr(settings, "files_dir", str(tmp_path / "files"))
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test-not-real")
    signup_with_plan(client, "pro")
    other_tab = same_browser(client)
    receipt = ai_document(kind="receipt", access_key=None, installments=[], number=None, series=None)
    second = {}

    def second_upload() -> None:
        response = upload(other_tab, PNG, name="recibo.png")
        second["status"], second["body"] = response.status_code, response.json()

    # A outra aba manda a mesma foto enquanto a IA ainda lê a primeira.
    fake_ai_during(monkeypatch, second_upload, ai_response(receipt))
    first = upload(client, PNG, name="recibo.png")

    assert second["status"] == 201, second
    assert first.status_code == 200, first.text
    assert first.json()["duplicate"] is True and first.json()["id"] == second["body"]["id"]
    with session_factory() as db:
        assert db.scalars(select(Document.id)).all() == [second["body"]["id"]]
    assert _used(session_factory, "documents") == 1  # o envio que achou a nota pronta não conta


def test_every_31st_asked_in_february_starts_in_february_in_demo_mode() -> None:
    february = datetime(2027, 2, 10, 10, 0, tzinfo=SAO_PAULO)
    turn = demo_agent.demo_turn("todo dia 31 me lembra do aluguel", "Padaria", set(), now=february)
    [action] = turn.actions
    assert (action.type, action.due_at, action.repeat) == ("create_reminder", "2027-02-28T09:00", "monthly")
    # No último dia de fevereiro, já depois da hora: a próxima vez é 31 de março.
    late = datetime(2027, 2, 28, 20, 0, tzinfo=SAO_PAULO)
    [action] = demo_agent.demo_turn("todo dia 31 me lembra do aluguel", "Padaria", set(), now=late).actions
    assert action.due_at == "2027-03-31T09:00"
    # O dia 5 continua o dia 5.
    [action] = demo_agent.demo_turn("todo dia 5 me lembra do aluguel", "Padaria", set(), now=february).actions
    assert action.due_at == "2027-03-05T09:00"


def test_demo_reminder_for_every_31st_keeps_the_31st_after_february(client: TestClient, session_factory) -> None:
    # O relógio parado em todo o app (o mesmo das avaliações), para "hoje" ser 10 de fevereiro desde o cadastro.
    with frozen_clock(datetime(2027, 2, 10, 10, 0, tzinfo=SAO_PAULO)):
        signup_with_plan(client, "free")
        created = client.post("/api/threads", json={"text": "todo dia 31 me lembra do aluguel"})
    assert created.status_code == 201, created.text
    with session_factory() as db:
        [row] = db.scalars(select(OwnerReminder)).all()
        assert row.due_at.astimezone(SAO_PAULO).date().isoformat() == "2027-02-28"
        assert row.repeat == "monthly" and row.repeat_day == 31
        assert reminders.next_occurrence(row, after=row.due_at).astimezone(SAO_PAULO).day == 31


def test_demo_mode_corrects_the_hours_it_already_knows_instead_of_adding_a_second_one(
    client: TestClient, session_factory
) -> None:
    signup_with_plan(client, "free")
    add_facts(session_factory, EMAIL, "identity", "Segunda a sexta, das 8h às 18h; sábado até 12h")
    created = client.post("/api/threads", json={"text": "Corrige aí: sábado agora a gente vai até as 14h"})
    assert created.status_code == 201, created.text
    brain = client.get("/api/brain").json()["layers"]
    identity = next(layer for layer in brain if layer["id"] == "identity")["facts"]
    hours = [fact for fact in identity if "sábado" in fact.lower() or "sabado" in fact.lower()]
    assert len(hours) == 1, identity
    assert "14h" in hours[0] and "12h" not in hours[0] and "sexta" in hours[0].lower()
