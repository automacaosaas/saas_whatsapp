"""Avisos de lembrete (revisões B2 e B6).

B2: o X ("Dispensar aviso") num aviso de lembrete esconde só a vez de agora. Num lembrete que se repete, a próxima vez
volta a avisar; num lembrete de uma vez só, o aviso fica escondido até o dono tocar em Feito, Adiar ou apagar.
B6: a verificação dos avisos (a cada consulta da tela) não carrega o histórico inteiro de avisos já resolvidos.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import event, select

from app.models.account import Account
from app.models.agent_notice import AgentNotice
from app.services.business import reminders, watch
from app.tests.mira_phase1_support import make_company

SP = ZoneInfo("America/Sao_Paulo")
UTC = ZoneInfo("UTC")


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


class Clock:
    def __init__(self, monkeypatch) -> None:
        self.now = datetime(2026, 11, 20, 12, 0, tzinfo=SP).astimezone(UTC)
        monkeypatch.setattr(watch, "now_utc", lambda: self.now)

    def set(self, *parts: int) -> None:
        self.now = datetime(*parts, tzinfo=SP).astimezone(UTC)


def _visible_keys(db, account) -> list[str]:
    return [n.dedupe_key for n in watch.visible(db, account.workspace_id)]


def _notice(db, key: str) -> AgentNotice:
    notice = db.scalar(select(AgentNotice).where(AgentNotice.dedupe_key == key))
    assert notice is not None
    return notice


def _dismiss_at(db, account, clock: Clock, key: str, *parts: int) -> None:
    clock.set(*parts)
    watch.check(db, account)
    assert key in _visible_keys(db, account)
    watch.dismiss(db, account, _notice(db, key).id)
    assert key not in _visible_keys(db, account)


def test_a_dismissed_monthly_reminder_comes_back_on_its_next_occurrence(db, monkeypatch) -> None:
    account = make_company(db, plan="pro")
    clock = Clock(monkeypatch)
    rent = reminders.create(
        db, account.workspace_id, title="Pagar aluguel", due_at=datetime(2026, 12, 5, 9, 0, tzinfo=SP),
        repeat="monthly", now=clock.now,
    )
    db.commit()
    key = reminders.notice_key(rent.id)
    _dismiss_at(db, account, clock, key, 2026, 12, 5, 9, 30)

    clock.set(2026, 12, 20, 12, 0)  # antes da próxima vez: continua escondido
    watch.check(db, account)
    assert key not in _visible_keys(db, account)

    clock.set(2027, 1, 5, 9, 30)  # chegou a vez de janeiro
    watch.check(db, account)
    assert key in _visible_keys(db, account)
    notice = _notice(db, key)
    assert notice.dismissed_at is None and notice.created_at.astimezone(UTC) == clock.now


def test_a_dismissed_daily_reminder_comes_back_the_next_day(db, monkeypatch) -> None:
    account = make_company(db, plan="pro")
    clock = Clock(monkeypatch)
    cash = reminders.create(
        db, account.workspace_id, title="Fechar o caixa", due_at=datetime(2026, 11, 21, 18, 0, tzinfo=SP),
        repeat="daily", now=clock.now,
    )
    db.commit()
    key = reminders.notice_key(cash.id)
    _dismiss_at(db, account, clock, key, 2026, 11, 21, 18, 5)

    clock.set(2026, 11, 22, 17, 59)
    watch.check(db, account)
    assert key not in _visible_keys(db, account)
    clock.set(2026, 11, 22, 18, 0)
    watch.check(db, account)
    assert key in _visible_keys(db, account)


def test_a_dismissed_one_off_reminder_stays_hidden_until_done(db, monkeypatch) -> None:
    account = make_company(db, plan="pro")
    clock = Clock(monkeypatch)
    once = reminders.create(
        db, account.workspace_id, title="Renovar o alvará", due_at=datetime(2026, 11, 25, 9, 0, tzinfo=SP),
        now=clock.now,
    )
    db.commit()
    key = reminders.notice_key(once.id)
    _dismiss_at(db, account, clock, key, 2026, 11, 25, 9, 30)

    for day in (26, 27, 30):
        clock.set(2026, 11, day, 9, 30)
        watch.check(db, account)
        assert key not in _visible_keys(db, account)


def test_the_check_does_not_load_every_resolved_notice(session_factory, monkeypatch) -> None:
    with session_factory() as db:
        account = make_company(db, plan="pro")
        account_id, wid = account.id, account.workspace_id
        start = datetime(2026, 1, 5, 9, 0, tzinfo=SP)
        for index in range(300):  # meses de lembretes que avisaram e foram feitos
            due = start + timedelta(hours=12 * index)
            reminder = reminders.create(db, wid, title=f"Lembrete {index}", due_at=due, now=due - timedelta(minutes=5), log=False)
            db.add(
                AgentNotice(
                    workspace_id=wid, kind="reminder", severity="warning", title=reminder.title, body="x",
                    dedupe_key=reminders.notice_key(reminder.id), created_at=due.astimezone(UTC),
                    resolved_at=(due + timedelta(minutes=3)).astimezone(UTC),
                )
            )
            reminder.status = "done"
        reminders.create(
            db, wid, title="Pagar o freelancer", due_at=datetime(2026, 11, 20, 9, 0, tzinfo=SP),
            now=datetime(2026, 11, 19, 9, 0, tzinfo=SP),
        )
        db.commit()
    monkeypatch.setattr(watch, "now_utc", lambda: datetime(2026, 11, 20, 10, 0, tzinfo=SP).astimezone(UTC))

    with session_factory() as db:  # uma sessão nova: cada aviso lido do banco passa por aqui
        account = db.get(Account, account_id)
        seen: list[object] = []

        def loaded(session, instance) -> None:  # noqa: ARG001
            seen.append(instance)

        event.listen(db, "loaded_as_persistent", loaded)
        try:
            out = watch.overview(db, account)
            again = watch.overview(db, account)
        finally:
            event.remove(db, "loaded_as_persistent", loaded)
    notices_loaded = [obj for obj in seen if isinstance(obj, AgentNotice)]
    assert [n["title"] for n in out["notices"] if n["kind"] == "reminder"] == ["Pagar o freelancer"]
    assert [n["title"] for n in again["notices"] if n["kind"] == "reminder"] == ["Pagar o freelancer"]
    assert len(notices_loaded) < 20, len(notices_loaded)
