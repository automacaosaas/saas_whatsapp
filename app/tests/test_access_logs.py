"""Registros de acesso (F1.8; Marco Civil, art. 15): entrar, sair, usar e as ações sensíveis ficam com data, hora, IP
e navegador por 6 meses, sobrevivem à exclusão da conta e saem no "Baixar meus dados". Nunca guardam conteúdo."""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from starlette.requests import Request

from app.core import access_log
from app.models.access_log import AccessLog
from app.models.account import Account, AccountSession
from app.services.scheduler_service import SchedulerService
from app.tests.business_support import signup
from app.tests.security_support import PASSWORD, access_events, access_rows, account_id
from app.utils.datetime_utils import now_utc

UTC = ZoneInfo("UTC")
SAO_PAULO = ZoneInfo("America/Sao_Paulo")


@pytest.fixture(autouse=True)
def fresh_seen():
    """Cada teste começa sem sessões anotadas na memória do processo."""
    access_log.forget_seen()
    yield
    access_log.forget_seen()


def fake_request(ip: str | None = "203.0.113.7", user_agent: str | None = "Navegador de teste") -> Request:
    headers = [(b"user-agent", user_agent.encode("latin-1"))] if user_agent is not None else []
    scope = {"type": "http", "method": "GET", "path": "/api/me", "headers": headers}
    if ip is not None:
        scope["client"] = (ip, 51234)
    return Request(scope)


def login(client: TestClient, password: str = PASSWORD, email: str = "luiz@example.com"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


# ---------- entrar e sair ----------

def test_signup_login_failures_and_logout_are_recorded(client: TestClient, session_factory) -> None:
    signup(client)
    me = account_id(session_factory)
    client.post("/api/auth/logout")
    assert login(client, "senha-errada").status_code == 401
    assert login(client, email="ninguem@example.com").status_code == 401
    assert login(client).status_code == 200

    assert access_rows(session_factory) == [
        (me, "signup", "testclient"),
        (me, "logout", "testclient"),
        (me, "login_failed", "testclient"),
        (None, "login_failed", "testclient"),  # e-mail que não existe: sem conta, e o e-mail nunca é guardado
        (me, "login", "testclient"),
    ]


def test_records_never_hold_the_email_or_the_password_typed(client: TestClient, session_factory) -> None:
    signup(client)
    login(client, "chute-errado-123", email="outra.pessoa@example.com")
    with session_factory() as db:
        rows = db.scalars(select(AccessLog)).all()
    dumped = " ".join(f"{r.account_id} {r.event} {r.ip} {r.user_agent}" for r in rows)
    for secret in ("luiz@example.com", "outra.pessoa@example.com", "chute-errado-123", PASSWORD):
        assert secret not in dumped


def test_blocked_attempts_add_no_rows(client: TestClient, session_factory) -> None:
    signup(client)
    client.post("/api/auth/logout")
    for _ in range(5):
        login(client, "senha-errada")
    count = len(access_rows(session_factory))
    assert login(client, "senha-errada").status_code == 429
    assert login(client).status_code == 429
    assert len(access_rows(session_factory)) == count


def test_the_browser_is_kept_short_and_clean(client: TestClient, session_factory) -> None:
    agent = "Mozilla/5.0\x07\x1b(Teste) " + "x" * 400
    client.post(
        "/api/auth/signup",
        json={"name": "Luiz", "email": "luiz@example.com", "password": PASSWORD, "company": "Clínica Sorriso"},
        headers={"User-Agent": agent},
    )
    with session_factory() as db:
        stored = db.scalar(select(AccessLog.user_agent))
    assert stored.startswith("Mozilla/5.0 (Teste) x") and len(stored) == access_log.USER_AGENT_MAX
    assert not any(ord(char) < 32 for char in stored)


# ---------- ações sensíveis ----------

def test_sensitive_actions_are_recorded(client: TestClient, session_factory) -> None:
    signup(client)
    me = account_id(session_factory)
    wrong = client.post("/api/account/password", json={"currentPassword": "chute", "newPassword": "uma frase nova minha"})
    assert wrong.status_code == 400
    assert client.post(
        "/api/account/password", json={"currentPassword": PASSWORD, "newPassword": "uma frase nova minha"}
    ).status_code == 204
    data = client.get("/api/account/export").json()
    assert client.post("/api/auth/logout-all").status_code == 204

    assert access_events(session_factory) == [
        "signup", "password_check_failed", "password_changed", "data_exported", "logout_all"
    ]
    # O "Baixar meus dados" traz os registros desta conta até aquele momento.
    assert [(a["event"], a["ip"]) for a in data["accessLogs"]] == [
        ("signup", "testclient"), ("password_check_failed", "testclient"), ("password_changed", "testclient"),
    ]
    assert all(row[0] == me for row in access_rows(session_factory))


def test_records_survive_the_account_deletion(client: TestClient, session_factory) -> None:
    signup(client)
    me = account_id(session_factory)
    assert client.request("DELETE", "/api/account", json={"password": "errada"}).status_code == 400
    assert client.request("DELETE", "/api/account", json={"password": PASSWORD}).status_code == 204

    assert access_rows(session_factory) == [
        (me, "signup", "testclient"),
        (me, "password_check_failed", "testclient"),
        (me, "account_deleted", "testclient"),
    ]


# ---------- uso com a sessão aberta ----------

def make_session(session_factory, email: str = "luiz@example.com") -> AccountSession:
    """A sessão aberta no cadastro, solta do banco (só o hash do token e a conta são lidos)."""
    with session_factory() as db:
        session = db.scalar(select(AccountSession).join(Account).where(Account.email == email))
        db.expunge(session)
        return session


def seen_rows(session_factory) -> list[tuple[str, str | None]]:
    with session_factory() as db:
        rows = db.scalars(select(AccessLog).where(AccessLog.event == "session_seen").order_by(AccessLog.id))
        return [(row.ip, row.user_agent) for row in rows]


def test_using_the_app_is_recorded_once_a_day_per_ip(client: TestClient, session_factory) -> None:
    signup(client)
    session = make_session(session_factory)
    noon = datetime(2026, 11, 9, 12, 0, tzinfo=SAO_PAULO)

    with session_factory() as db:
        assert access_log.note_session_seen(db, fake_request(), session, now=noon)
        assert not access_log.note_session_seen(db, fake_request(), session, now=noon + timedelta(hours=1))
    access_log.forget_seen()  # outro processo (ou o servidor reiniciou): o banco já tem a linha do dia
    with session_factory() as db:
        assert not access_log.note_session_seen(db, fake_request(), session, now=noon + timedelta(hours=2))
        assert access_log.note_session_seen(db, fake_request(ip="198.51.100.20"), session, now=noon)  # outro IP
        next_day = datetime(2026, 11, 10, 0, 5, tzinfo=SAO_PAULO)  # o dia vira à meia-noite de São Paulo
        assert access_log.note_session_seen(db, fake_request(), session, now=next_day)

    assert seen_rows(session_factory) == [
        ("203.0.113.7", "Navegador de teste"), ("198.51.100.20", "Navegador de teste"), ("203.0.113.7", "Navegador de teste")
    ]


def test_a_login_the_same_day_already_counts_as_use(client: TestClient, session_factory) -> None:
    signup(client)  # "signup" de testclient hoje
    for path in ("/api/me", "/api/activity", "/api/me"):
        assert client.get(path).status_code == 200
    assert seen_rows(session_factory) == []


def test_a_session_from_another_day_is_recorded_on_first_use(client: TestClient, session_factory) -> None:
    signup(client)
    with session_factory() as db:
        for row in db.scalars(select(AccessLog)):
            row.created_at = now_utc() - timedelta(days=2)  # a entrada foi anteontem
        db.commit()
    for _ in range(3):
        assert client.get("/api/me").status_code == 200
    assert seen_rows(session_factory) == [("testclient", "testclient")]


def test_a_database_failure_never_blocks_the_request(client: TestClient, session_factory, caplog) -> None:
    signup(client)
    session = make_session(session_factory)
    tomorrow = now_utc() + timedelta(days=1)

    def locked() -> None:
        raise OperationalError("INSERT", {}, Exception("database is locked"))

    with session_factory() as db, caplog.at_level(logging.WARNING, logger=access_log.__name__):
        db.commit = locked  # só nesta sessão
        assert access_log.note_session_seen(db, fake_request(), session, now=tomorrow) is False
    assert "access log not recorded event=session_seen" in caplog.text
    with session_factory() as db:  # na próxima vez tenta de novo, e nada da tentativa ficou
        assert seen_rows(session_factory) == []
        assert access_log.note_session_seen(db, fake_request(), session, now=tomorrow) is True


def test_unknown_events_are_refused() -> None:
    with pytest.raises(ValueError):
        access_log.record(None, fake_request(), "message_sent", 1)  # type: ignore[arg-type]


def test_requests_without_client_or_browser_still_record() -> None:
    class FakeDb:
        def __init__(self) -> None:
            self.added = []

        def add(self, row) -> None:
            self.added.append(row)

    db = FakeDb()
    row = access_log.record(db, fake_request(ip=None, user_agent=None), access_log.LOGIN, 7)  # type: ignore[arg-type]
    assert (row.account_id, row.event, row.ip, row.user_agent) == (7, "login", None, None)
    assert db.added == [row]


# ---------- 6 meses e o expurgo ----------

@pytest.mark.parametrize(
    ("now", "cutoff"),
    [
        (datetime(2026, 11, 9, 15, 30, tzinfo=UTC), datetime(2026, 5, 9, 15, 30, tzinfo=UTC)),
        (datetime(2026, 8, 31, 10, 0, tzinfo=UTC), datetime(2026, 2, 28, 10, 0, tzinfo=UTC)),
        (datetime(2028, 8, 31, 10, 0, tzinfo=UTC), datetime(2028, 2, 29, 10, 0, tzinfo=UTC)),  # ano bissexto
        (datetime(2027, 3, 15, 0, 0, tzinfo=UTC), datetime(2026, 9, 15, 0, 0, tzinfo=UTC)),  # vira o ano
    ],
)
def test_retention_is_six_calendar_months(now: datetime, cutoff: datetime) -> None:
    assert access_log.retention_cutoff(now) == cutoff


def test_the_daily_job_deletes_only_what_passed_six_months(session_factory, caplog) -> None:
    now = datetime(2026, 11, 9, 3, 0, tzinfo=UTC)
    cutoff = access_log.retention_cutoff(now)
    with session_factory() as db:
        for event, moment in (
            ("login", cutoff - timedelta(days=30)),
            ("logout", cutoff - timedelta(seconds=1)),
            ("login", cutoff + timedelta(seconds=1)),
            ("account_deleted", now - timedelta(days=1)),  # conta apagada: o registro fica pelo prazo
        ):
            db.add(AccessLog(account_id=9, event=event, ip="203.0.113.7", created_at=moment))
        db.commit()

    service = SchedulerService(session_factory=session_factory)
    with caplog.at_level(logging.INFO, logger="app.services.scheduler_service"):
        assert service.purge_access_logs(now=now) == 2
    assert "Access logs purged source=scheduler count=2" in caplog.text
    with session_factory() as db:
        assert [row.event for row in db.scalars(select(AccessLog).order_by(AccessLog.id))] == ["login", "account_deleted"]
    assert service.purge_access_logs(now=now) == 0


def test_a_failed_purge_is_logged_and_does_not_break_the_scheduler(caplog) -> None:
    class BrokenSession:
        def execute(self, *_args, **_kwargs):
            raise RuntimeError("banco fora do ar")

        def rollback(self) -> None:
            self.rolled_back = True

        def close(self) -> None:
            self.closed = True

    broken = BrokenSession()
    service = SchedulerService(session_factory=lambda: broken)
    with caplog.at_level(logging.ERROR, logger="app.services.scheduler_service"):
        assert service.purge_access_logs() == 0
    assert broken.rolled_back and broken.closed
    assert "Access log purge failed" in caplog.text


def test_the_scheduler_runs_the_purge_soon_after_start_and_daily(session_factory) -> None:
    service = SchedulerService(session_factory=session_factory)
    service.start()
    try:
        job = service.scheduler.get_job("access-logs-purge")
        assert job is not None
        assert job.trigger.interval == timedelta(hours=24)
        assert timedelta(0) < job.next_run_time - datetime.now(UTC) <= timedelta(minutes=5)
    finally:
        service.shutdown()
