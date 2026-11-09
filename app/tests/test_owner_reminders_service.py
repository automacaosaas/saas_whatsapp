"""Lembretes do dono (F1.0 e F1.4): datas de São Paulo conferidas no servidor, vencer, adiar, concluir e repetir."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.models.agent_notice import AgentNotice
from app.models.mira_action import MiraAction
from app.models.owner_reminder import OwnerReminder
from app.services.business import reminders
from app.tests.mira_phase1_support import UTC, activity_lines, make_company, sp

NOW = sp(2026, 11, 10, 15)  # terça, 15h em São Paulo


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def wid(db) -> int:
    account = make_company(db)
    db.commit()
    return account.workspace_id


def create(db, wid: int, **kwargs) -> OwnerReminder:
    kwargs.setdefault("title", "Pagar o freelancer")
    kwargs.setdefault("due_at", sp(2026, 11, 14, 9))
    return reminders.create(db, wid, now=NOW, **kwargs)


def local(moment: datetime) -> tuple:
    value = reminders.to_local(moment)
    return (value.year, value.month, value.day, value.hour, value.minute)


def test_create_keeps_sao_paulo_time_in_utc_and_logs_without_content(db, wid) -> None:
    reminder = create(db, wid, note="Combinado R$ 800", amount_cents=80000, payee="João", kind="payable")
    db.commit()
    db.refresh(reminder)

    assert reminder.due_at == datetime(2026, 11, 14, 12, 0, tzinfo=UTC)  # 9h em São Paulo
    assert (reminder.status, reminder.repeat, reminder.repeat_day) == ("open", "none", None)
    assert (reminder.amount_cents, reminder.payee, reminder.kind) == (80000, "João", "payable")
    assert activity_lines(db, wid) == [("agent", "reminder_create", "Conta a pagar criada")]
    naive = create(db, wid, title="Ligar para o contador", due_at=datetime(2026, 11, 14, 9))  # sem fuso: São Paulo
    assert naive.due_at == reminder.due_at


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"due_at": sp(2026, 11, 10, 14)}, reminders.PAST_DATE),
        ({"due_at": NOW}, reminders.PAST_DATE),
        ({"due_at": sp(2032, 1, 1)}, reminders.TOO_FAR),
        ({"title": "   "}, reminders.NO_TITLE),
        ({"amount_cents": -1}, reminders.BAD_AMOUNT),
        ({"amount_cents": 10.5}, reminders.BAD_AMOUNT),
    ],
)
def test_create_refuses_bad_dates_and_values_with_friendly_messages(db, wid, kwargs, message) -> None:
    with pytest.raises(reminders.InvalidReminder, match=message):
        create(db, wid, **kwargs)
    assert db.scalar(select(func.count()).select_from(OwnerReminder)) == 0


@pytest.mark.parametrize("kwargs", [{"kind": "bill"}, {"repeat": "hourly"}, {"repeat": "monthly", "repeat_day": 32}])
def test_create_refuses_unknown_kind_repeat_and_day(db, wid, kwargs) -> None:
    with pytest.raises(ValueError):
        create(db, wid, **kwargs)


def test_due_respects_snooze(db, wid) -> None:
    reminder = create(db, wid, due_at=sp(2026, 11, 10, 16))
    assert reminders.due(db, wid, now=NOW) == []
    friday = sp(2026, 11, 10, 16, 5)
    assert [r.id for r in reminders.due(db, wid, now=friday)] == [reminder.id]

    reminders.snooze(db, wid, reminder.id, until=sp(2026, 11, 10, 17), now=friday)
    assert reminders.due(db, wid, now=sp(2026, 11, 10, 16, 30)) == []
    assert [r.id for r in reminders.due(db, wid, now=sp(2026, 11, 10, 17))] == [reminder.id]
    with pytest.raises(reminders.InvalidReminder, match=reminders.SNOOZE_PAST):
        reminders.snooze(db, wid, reminder.id, until=sp(2026, 11, 10, 16), now=friday)
    # Adiar só empurra para depois: um "adiamento" antes do vencimento é recusado (não adianta o lembrete).
    later = create(db, wid, title="Pagar o contador", due_at=sp(2026, 11, 20, 9))
    with pytest.raises(reminders.InvalidReminder, match=reminders.SNOOZE_EARLY):
        reminders.snooze(db, wid, later.id, until=sp(2026, 11, 12, 9), now=NOW)
    assert later.snoozed_until is None
    assert later not in reminders.due(db, wid, now=sp(2026, 11, 15, 9))
    reminders.snooze(db, wid, later.id, until=sp(2026, 11, 21, 9), now=NOW)  # para depois do vencimento, vale
    assert reminders.effective_due(later) == sp(2026, 11, 21, 9)
    assert later not in reminders.due(db, wid, now=sp(2026, 11, 20, 12))


def test_complete_without_repeat_finishes_it(db, wid) -> None:
    reminder = create(db, wid)
    done = reminders.complete(db, wid, reminder.id, now=sp(2026, 11, 14, 9, 5))
    assert (done.status, done.snoozed_until) == ("done", None) and done.completed_at is not None
    assert reminders.list_reminders(db, wid) == [] and len(reminders.list_reminders(db, wid, status=None)) == 1
    with pytest.raises(reminders.InvalidReminder, match=reminders.NOT_OPEN):
        reminders.complete(db, wid, reminder.id, now=NOW)
    assert activity_lines(db, wid)[-1] == ("owner", "reminder_complete", "Lembrete concluído")


def test_monthly_repeat_keeps_the_agreed_day_across_short_months(db, wid) -> None:
    reminder = create(db, wid, title="Pagar o aluguel", due_at=sp(2027, 1, 31, 9), repeat="monthly")
    assert reminder.repeat_day == 31
    seen = []
    moment = sp(2027, 1, 31, 10)
    for _ in range(3):
        reminders.complete(db, wid, reminder.id, now=moment)
        seen.append(local(reminder.due_at))
        moment = reminder.due_at + timedelta(hours=1)
    assert seen == [(2027, 2, 28, 9, 0), (2027, 3, 31, 9, 0), (2027, 4, 30, 9, 0)]
    assert reminder.status == "open"


def test_repeat_done_late_jumps_to_the_next_future_occurrence(db, wid) -> None:
    weekly = create(db, wid, title="Conferir o caixa", due_at=sp(2026, 11, 11, 18), repeat="weekly")
    reminders.complete(db, wid, weekly.id, now=sp(2026, 11, 30, 12))
    assert local(weekly.due_at) == (2026, 12, 2, 18, 0)  # quarta de novo, depois de agora
    daily = create(db, wid, title="Fechar a loja", due_at=sp(2026, 11, 10, 20), repeat="daily")
    reminders.complete(db, wid, daily.id, now=sp(2026, 11, 10, 20, 30))
    assert local(daily.due_at) == (2026, 11, 11, 20, 0)
    yearly = create(db, wid, title="Renovar o alvará", due_at=sp(2027, 2, 28, 9), repeat="yearly", repeat_day=29)
    reminders.complete(db, wid, yearly.id, now=sp(2027, 3, 1))
    assert local(yearly.due_at) == (2028, 2, 29, 9, 0)


def test_cancel_and_delete(db, wid) -> None:
    first = create(db, wid)
    second = create(db, wid, title="Ligar para o contador")
    assert reminders.cancel(db, wid, first.id).status == "cancelled"
    reminders.delete(db, wid, second.id)
    db.commit()
    assert db.get(OwnerReminder, second.id) is None
    assert activity_lines(db, wid)[-1] == ("owner", "reminder_delete", "Lembrete apagado")
    assert [r.id for r in reminders.list_reminders(db, wid, status="cancelled")] == [first.id]


def test_other_company_never_sees_or_changes_the_reminder(db, wid) -> None:
    reminder = create(db, wid)
    other = make_company(db, email="outra@example.com").workspace_id
    for call in (
        lambda: reminders.get(db, other, reminder.id),
        lambda: reminders.complete(db, other, reminder.id, now=NOW),
        lambda: reminders.snooze(db, other, reminder.id, until=sp(2026, 11, 20), now=NOW),
        lambda: reminders.delete(db, other, reminder.id),
        lambda: reminders.get(db, wid, "x" * 99),
    ):
        with pytest.raises(reminders.ReminderNotFound):
            call()
    assert reminders.list_reminders(db, other) == [] and reminders.due(db, other, now=sp(2026, 12, 1)) == []


def test_same_source_action_creates_only_one_reminder(db, wid) -> None:
    now = NOW.astimezone(UTC)
    action = MiraAction(
        id="action-1", workspace_id=wid, type="create_reminder", payload={}, level="N3", idempotency_key="k1",
        created_at=now, updated_at=now,
    )
    db.add(action)
    db.flush()
    first = create(db, wid, source_action_id="action-1")
    again = create(db, wid, source_action_id="action-1", title="Outro título")
    assert again.id == first.id
    other = make_company(db, email="outra@example.com").workspace_id
    with pytest.raises(ValueError):
        reminders.create(db, other, title="X", due_at=sp(2026, 11, 20), source_action_id="action-1", now=NOW)


def test_reminder_out_has_the_api_fields(db, wid) -> None:
    data = reminders.reminder_out(create(db, wid, repeat="monthly"))
    assert set(data) == {
        "id", "kind", "title", "note", "dueAt", "remindAt", "repeat", "repeatDay", "amountCents", "payee", "status",
        "snoozedUntil", "sourceActionId", "createdAt", "completedAt",
    }
    assert data["dueAt"].endswith("+00:00") and data["repeatDay"] == 14
    assert data["remindAt"] == data["dueAt"]  # sem adiamento, eu aviso no vencimento


def test_remind_at_follows_the_snooze(db, wid) -> None:
    reminder = create(db, wid, due_at=sp(2026, 11, 10, 16))
    reminders.snooze(db, wid, reminder.id, until=sp(2026, 11, 11, 9), now=sp(2026, 11, 10, 16, 5))
    data = reminders.reminder_out(reminder)
    assert data["remindAt"] == data["snoozedUntil"] == sp(2026, 11, 11, 9).astimezone(UTC).isoformat()


# ---------- F1.4: minuto cheio, "Feito" sem pular, aviso apagado junto, ordem ----------

def test_dates_are_kept_to_the_minute(db, wid) -> None:
    reminder = create(db, wid, due_at=datetime(2026, 11, 14, 9, 0, 42, 123456))  # sem fuso: São Paulo
    assert reminder.due_at == datetime(2026, 11, 14, 12, 0, tzinfo=UTC)
    reminders.snooze(db, wid, reminder.id, until=sp(2026, 11, 15, 10, 15).replace(second=59), now=NOW)
    assert reminder.snoozed_until == datetime(2026, 11, 15, 13, 15, tzinfo=UTC)


def test_done_with_the_occurrence_seen_never_skips_one(db, wid) -> None:
    rent = create(db, wid, title="Pagar o aluguel", due_at=sp(2026, 12, 5, 9), repeat="monthly")
    seen = rent.due_at
    moment = sp(2026, 12, 5, 10)
    reminders.complete(db, wid, rent.id, occurrence=seen, now=moment)
    assert local(rent.due_at) == (2027, 1, 5, 9, 0)
    # O mesmo "Feito" de novo (toque repetido, outra aba, pedido reenviado): nada muda, janeiro continua marcado.
    again = reminders.complete(db, wid, rent.id, occurrence=seen, now=moment)
    assert again is rent and local(rent.due_at) == (2027, 1, 5, 9, 0)
    assert [line for line in activity_lines(db, wid) if line[1] == "reminder_complete"] == [
        ("owner", "reminder_complete", "Lembrete concluído")
    ]

    once = create(db, wid, title="Pagar o freelancer")
    reminders.complete(db, wid, once.id, occurrence=once.due_at, now=NOW)
    assert reminders.complete(db, wid, once.id, occurrence=once.due_at, now=NOW).status == "done"  # sem erro
    with pytest.raises(reminders.ReminderNotOpen, match=reminders.NOT_OPEN):
        reminders.complete(db, wid, once.id, now=NOW)  # sem dizer qual vez: já foi concluído


def test_two_done_at_the_same_time_count_once(session_factory, wid) -> None:
    with session_factory() as first, session_factory() as second:
        rent = create(first, wid, title="Pagar o aluguel", due_at=sp(2026, 12, 5, 9), repeat="monthly")
        first.commit()
        rent_id, seen = rent.id, rent.due_at
        other = reminders.get(second, wid, rent_id)  # a outra aba já leu o lembrete
        assert other.due_at == seen
        reminders.complete(first, wid, rent_id, occurrence=seen, now=sp(2026, 12, 5, 10))
        first.commit()
        reminders.complete(second, wid, rent_id, occurrence=seen, now=sp(2026, 12, 5, 10))
        second.commit()
    with session_factory() as db:
        assert local(reminders.get(db, wid, rent_id).due_at) == (2027, 1, 5, 9, 0)  # passou uma vez só
        assert [line[1] for line in activity_lines(db, wid)].count("reminder_complete") == 1


def notice_keys(db, wid: int) -> list[str]:
    return sorted(db.scalars(select(AgentNotice.dedupe_key).where(AgentNotice.workspace_id == wid)))


def test_cancel_and_delete_take_the_reminder_notice_along(db, wid) -> None:
    first, second = create(db, wid), create(db, wid, title="Ligar para o contador")
    for key in (reminders.notice_key(first.id), reminders.notice_key(second.id), "welcome"):
        db.add(AgentNotice(workspace_id=wid, dedupe_key=key, kind="reminder", severity="warning", title="X", body="Y"))
    db.flush()
    reminders.cancel(db, wid, first.id)
    assert notice_keys(db, wid) == sorted([reminders.notice_key(second.id), "welcome"])
    reminders.delete(db, wid, second.id)
    assert notice_keys(db, wid) == ["welcome"]  # o título do lembrete não fica para trás no aviso


def test_done_and_snooze_settle_the_reminder_notice_right_away(db, wid) -> None:
    """Sem esperar a próxima verificação: quando o lembrete vencer de novo, o aviso volta como novo."""
    daily = create(db, wid, title="Fechar o caixa", due_at=sp(2026, 11, 10, 18), repeat="daily")
    once = create(db, wid, title="Pagar o freelancer", due_at=sp(2026, 11, 10, 16))
    for reminder in (daily, once):
        db.add(
            AgentNotice(
                workspace_id=wid, dedupe_key=reminders.notice_key(reminder.id), kind="reminder", severity="warning",
                title=reminder.title, body="…", dismissed_at=NOW,
            )
        )
    db.flush()
    reminders.complete(db, wid, daily.id, now=sp(2026, 11, 10, 18, 5))
    reminders.snooze(db, wid, once.id, until=sp(2026, 11, 11, 9), now=sp(2026, 11, 10, 16, 5))
    resolved = dict(db.execute(select(AgentNotice.dedupe_key, AgentNotice.resolved_at)).all())
    assert resolved[reminders.notice_key(daily.id)] == sp(2026, 11, 10, 18, 5)
    assert resolved[reminders.notice_key(once.id)] == sp(2026, 11, 10, 16, 5)


def test_notice_key_round_trip() -> None:
    key = reminders.notice_key("0b9f7c2e-0000-4000-8000-000000000000")
    assert key == "reminder:0b9f7c2e-0000-4000-8000-000000000000" and len(key) <= 120
    assert reminders.reminder_id_of(key) == "0b9f7c2e-0000-4000-8000-000000000000"
    assert reminders.reminder_id_of("proposal_waiting:abc") is None


def test_open_list_follows_when_i_will_remind(db, wid) -> None:
    friday = create(db, wid, title="Pagar o freelancer", due_at=sp(2026, 11, 13, 9))
    tuesday = create(db, wid, title="Ligar para o contador", due_at=sp(2026, 11, 10, 16))
    wednesday = create(db, wid, title="Conferir o caixa", due_at=sp(2026, 11, 11, 9))
    reminders.snooze(db, wid, tuesday.id, until=sp(2026, 11, 14, 9), now=sp(2026, 11, 10, 16, 5))
    assert [r.id for r in reminders.by_remind_time(db, wid)] == [wednesday.id, friday.id, tuesday.id]


def test_same_remind_time_puts_the_older_due_first(db, wid) -> None:
    upcoming = create(db, wid, title="Renovar o alvará", due_at=sp(2026, 11, 14, 9))
    overdue = create(db, wid, title="Pagar o freelancer", due_at=sp(2026, 11, 10, 16))
    reminders.snooze(db, wid, overdue.id, until=sp(2026, 11, 14, 9), now=sp(2026, 11, 10, 16, 5))
    assert [r.id for r in reminders.by_remind_time(db, wid)] == [overdue.id, upcoming.id]


def test_done_recently_lists_the_finished_ones_newest_first(db, wid) -> None:
    first, second = create(db, wid), create(db, wid, title="Ligar para o contador")
    create(db, wid, title="Ainda aberto")
    reminders.complete(db, wid, first.id, now=sp(2026, 11, 10, 16))
    reminders.complete(db, wid, second.id, now=sp(2026, 11, 10, 17))
    assert [r.id for r in reminders.done_recently(db, wid)] == [second.id, first.id]
