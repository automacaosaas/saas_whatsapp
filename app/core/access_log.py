"""Registros de acesso (Marco Civil da Internet, art. 15): quando e de qual IP a conta entrou, saiu, usou o app ou fez
uma ação sensível, com o navegador truncado. Ficam 6 meses e depois o agendador apaga (purge_expired).

Nada de conteúdo: nem senha, nem e-mail digitado, nem mensagem. A conta fica sem chave estrangeira, de propósito: o
registro sobrevive à exclusão da conta pelo prazo legal (LGPD, art. 16, I) e sai no "Baixar meus dados".
"""

import calendar
import logging
import re
import threading
from collections import OrderedDict
from datetime import datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import delete, exists, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.core.config import settings
from app.models.access_log import AccessLog
from app.models.account import AccountSession
from app.utils.datetime_utils import UTC, now_utc, to_utc

logger = logging.getLogger(__name__)

SIGNUP = "signup"
LOGIN = "login"
LOGIN_FAILED = "login_failed"  # e-mail que não existe também (sem conta); o e-mail digitado nunca é guardado
LOGOUT = "logout"
LOGOUT_ALL = "logout_all"
SESSION_SEEN = "session_seen"  # uso com a sessão aberta: a primeira vez do dia em cada IP
PASSWORD_CHANGED = "password_changed"
PASSWORD_CHECK_FAILED = "password_check_failed"  # senha atual errada ao trocar a senha ou apagar a conta
DATA_EXPORTED = "data_exported"
ACCOUNT_DELETED = "account_deleted"
EVENTS = frozenset(
    {
        SIGNUP,
        LOGIN,
        LOGIN_FAILED,
        LOGOUT,
        LOGOUT_ALL,
        SESSION_SEEN,
        PASSWORD_CHANGED,
        PASSWORD_CHECK_FAILED,
        DATA_EXPORTED,
        ACCOUNT_DELETED,
    }
)
# O que prova uma sessão aberta naquele IP: com um desses no dia, o uso não precisa de outra linha.
_SESSION_EVENTS = (SIGNUP, LOGIN, SESSION_SEEN)

RETENTION_MONTHS = 6  # o prazo do art. 15. Um pedido de autoridade para guardar por mais tempo (§ 2º) muda aqui.
IP_MAX = 45  # cabe um IPv6
USER_AGENT_MAX = 200
_CONTROL = re.compile(r"[\x00-\x1f\x7f]+")

# Sessões que já deixaram a linha do dia neste processo, para não ir ao banco em todo pedido. Com vários processos,
# cada um anota no máximo uma vez por dia.
_SEEN_MAX = 10_000
_seen_lock = threading.Lock()
_seen: OrderedDict[tuple[str, str, str], None] = OrderedDict()


def client_ip(request: Request) -> str | None:
    # Atrás de proxy, o uvicorn (--proxy-headers) já troca este endereço pelo do X-Forwarded-For, mas só quando a
    # conexão vem de um IP listado em FORWARDED_ALLOW_IPS (o mesmo IP dos limites de tentativa).
    host = request.client.host if request.client else None
    return host[:IP_MAX] if host else None


def _user_agent(request: Request) -> str | None:
    raw = request.headers.get("user-agent")
    if not raw:
        return None
    return _CONTROL.sub(" ", raw).strip()[:USER_AGENT_MAX] or None


def record(
    db: Session, request: Request, event: str, account_id: int | None, *, now: datetime | None = None
) -> AccessLog:
    """Anota o acesso na transação do pedido; quem chama faz o commit (junto com o resto, ou antes de recusar)."""
    if event not in EVENTS:
        raise ValueError(f"unknown access log event: {event}")
    row = AccessLog(
        account_id=account_id,
        event=event,
        ip=client_ip(request),
        user_agent=_user_agent(request),
        created_at=to_utc(now) if now else now_utc(),
    )
    db.add(row)
    return row


def _day_start(moment: datetime) -> datetime:
    """Meia-noite de São Paulo do dia de `moment`, em UTC."""
    zone = ZoneInfo(settings.app_timezone)
    return datetime.combine(moment.astimezone(zone).date(), time.min, tzinfo=zone).astimezone(UTC)


def note_session_seen(db: Session, request: Request, session: AccountSession, *, now: datetime | None = None) -> bool:
    """Uso do app com a sessão já aberta: uma linha por sessão, IP e dia, na primeira vez (o login do dia no mesmo IP
    já conta). Grava e faz o commit na hora, antes da rota começar; se o banco falhar, o pedido segue sem a linha.
    Devolve se gravou."""
    moment = to_utc(now or now_utc())
    start = _day_start(moment)
    ip = client_ip(request)
    key = (session.token_hash, ip or "", start.isoformat())
    with _seen_lock:
        if key in _seen:
            _seen.move_to_end(key)
            return False
        _seen[key] = None
        while len(_seen) > _SEEN_MAX:
            _seen.popitem(last=False)
    same_ip = AccessLog.ip.is_(None) if ip is None else AccessLog.ip == ip
    try:
        already = db.scalar(
            select(
                exists().where(
                    AccessLog.account_id == session.account_id,
                    same_ip,
                    AccessLog.event.in_(_SESSION_EVENTS),
                    AccessLog.created_at >= start,
                )
            )
        )
        if already:
            return False
        record(db, request, SESSION_SEEN, session.account_id, now=moment)
        db.commit()
        return True
    except SQLAlchemyError:
        db.rollback()
        with _seen_lock:
            _seen.pop(key, None)
        logger.warning("access log not recorded event=%s", SESSION_SEEN, exc_info=True)
        return False


def forget_seen() -> None:
    """Esquece as sessões já anotadas hoje (testes)."""
    with _seen_lock:
        _seen.clear()


def retention_cutoff(now: datetime | None = None) -> datetime:
    """Antes deste instante, o registro já passou dos 6 meses: o mesmo dia e hora, 6 meses antes (31/08 vira o último
    dia de fevereiro)."""
    moment = to_utc(now or now_utc())
    year, month_index = divmod(moment.year * 12 + moment.month - 1 - RETENTION_MONTHS, 12)
    month = month_index + 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def purge_expired(db: Session, *, now: datetime | None = None) -> int:
    """Apaga os registros com mais de 6 meses; quem chama faz o commit. Devolve quantos saíram."""
    statement = delete(AccessLog).where(AccessLog.created_at < retention_cutoff(now))
    result = db.execute(statement.execution_options(synchronize_session=False))
    return result.rowcount or 0
