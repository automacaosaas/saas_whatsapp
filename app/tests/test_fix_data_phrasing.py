"""Um jeito só de escrever datas, horas, valores e repetições (K7) e o "todo dia 31" que começa num mês curto (B7).

O recibo do chat (actions.py) e o aviso do lembrete (reminders.py) usam as mesmas funções (phrasing.py): o mesmo
lembrete diz a mesma data, a mesma repetição e o mesmo valor nos dois lugares.
"""

from datetime import datetime, timedelta

import pytest

from app.models.owner_reminder import OwnerReminder
from app.schemas.business import TurnAction
from app.services.business import actions, phrasing, reminders
from app.services.business import agent_service as agent
from app.models.business_brain import AgentMessage, AgentThread
from app.tests.mira_phase1_support import make_company, sp

NOW = sp(2026, 11, 13, 10, 15)  # sexta, 10h15 em São Paulo


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


def reminder(**fields) -> OwnerReminder:
    values = {"kind": "reminder", "title": "Pagar o freelancer", "due_at": sp(2026, 11, 13, 9), "repeat": "none"}
    values.update(fields)
    return OwnerReminder(**values)


def test_the_old_names_still_work_and_point_to_one_source() -> None:
    assert actions.format_when is phrasing.describe_when
    assert reminders.describe_when is phrasing.describe_when
    assert reminders.when_text is phrasing.when_text and reminders.clock_text is phrasing.clock_text
    assert reminders.money_text is phrasing.money_text and actions.format_brl is phrasing.money_text
    assert actions.format_date is phrasing.absolute_text
    assert reminders.WEEKDAY_SHORT == phrasing.WEEKDAY_SHORT and reminders.MONTH_SHORT == phrasing.MONTH_SHORT


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (sp(2026, 11, 14, 9), "sáb., 14 nov, 9h"),
        (sp(2027, 2, 1, 14, 30), "seg., 1 fev de 2027, 14h30"),  # o recibo e o aviso: "de 2027"
    ],
)
def test_receipt_dates_read_like_the_notice(moment, expected) -> None:
    assert actions.format_when(moment, now=NOW) == expected == reminders.describe_when(moment, now=NOW)


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"repeat": "yearly", "due_at": sp(2027, 11, 14, 9)}, "todo ano em 14 nov"),
        ({"repeat": "monthly", "repeat_day": 31, "due_at": sp(2027, 2, 28, 9)}, "todo dia 31"),
        ({"repeat": "weekly", "due_at": sp(2026, 11, 14, 9)}, "todo sábado"),
        ({"repeat": "daily"}, "todo dia"),
        ({"repeat": "none"}, None),
    ],
)
def test_the_receipt_repeat_is_the_notice_repeat(fields, expected) -> None:
    row = reminder(**fields)
    assert reminders.repeat_text(row) == expected
    assert actions.repeat_label(row.repeat, row.due_at, row.repeat_day) == expected


def test_money_is_written_the_same_way() -> None:
    assert phrasing.money_text(150050) == "R$ 1.500,50"
    assert actions.format_brl(5) == "R$ 0,05"


def test_absolute_dates_for_the_ai_notes() -> None:
    assert phrasing.absolute_text(sp(2026, 11, 14, 9)) == "sáb., 14/11/2026, 9h"


def test_a_yearly_payable_receipt_says_the_day_of_the_year(db) -> None:
    account = make_company(db, plan="pro")
    due = (datetime.now(actions.TIMEZONE) + timedelta(days=40)).replace(hour=9, minute=0, second=0, microsecond=0)
    payload = {"title": "renovar o alvará", "dueAt": due.strftime("%Y-%m-%dT%H:%M"), "repeat": "yearly"}
    registered = actions.register(
        db, account.workspace_id, thread_id=None, message_id=None, type="create_reminder", payload=payload, level="N3",
        idempotency_key="k7-yearly",
    )
    action = actions.execute(db, registered.action)
    month = phrasing.MONTH_SHORT[due.month - 1]
    assert action.receipt.endswith(f" · todo ano em {due.day} {month}")


# ---------- B7: "todo dia 31" pedido num mês sem dia 31 ----------

def _reply(db, account, owner_text: str, item: TurnAction):
    thread = AgentThread(id="thread-b7", workspace_id=account.workspace_id, title="Conversa")
    db.add(thread)
    db.flush()
    message = AgentMessage(id="m-b7", thread_id=thread.id, role="assistant", text="ok")
    db.add(message)
    db.flush()
    [action_id] = agent._apply_actions(db, account, thread, message, [item], "chat", owner_text=owner_text)
    db.commit()
    return db.get(actions.MiraAction, action_id)


def test_every_31st_asked_in_a_short_month_keeps_the_31st(db, monkeypatch) -> None:
    account = make_company(db, plan="pro")
    february = datetime(2027, 2, 10, 12, 0, tzinfo=actions.TIMEZONE)
    monkeypatch.setattr(reminders, "now_utc", lambda: february)
    item = TurnAction(type="create_reminder", title="Pagar aluguel", due_at="2027-02-28T09:00", repeat="monthly")
    action = _reply(db, account, "me lembra todo dia 31 de pagar o aluguel", item)
    row = db.get(OwnerReminder, action.result["reminderId"])
    assert row.repeat_day == 31
    assert reminders.next_occurrence(row, after=row.due_at).astimezone(actions.TIMEZONE).day == 31
    assert action.receipt.endswith("· todo dia 31")


def test_a_day_from_the_text_that_does_not_fit_the_due_date_is_ignored(db, monkeypatch) -> None:
    account = make_company(db, plan="pro")
    monkeypatch.setattr(reminders, "now_utc", lambda: datetime(2027, 2, 10, 12, 0, tzinfo=actions.TIMEZONE))
    item = TurnAction(type="create_reminder", title="Pagar a internet", due_at="2027-02-10T18:00", repeat="monthly")
    action = _reply(db, account, "todo dia 5 o aluguel e todo dia 10 a internet", item)
    assert db.get(OwnerReminder, action.result["reminderId"]).repeat_day == 10
