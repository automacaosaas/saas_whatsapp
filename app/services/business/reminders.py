"""Lembretes e contas a pagar do próprio dono: a primeira coisa que a Mira executa de verdade (F1.4).

Datas pensadas em America/Sao_Paulo e guardadas em UTC, sempre no minuto cheio; o vencimento é conferido aqui, no
servidor, e tem de ser no futuro. Repetição simples: todo dia, toda semana, todo mês (no dia combinado: "todo dia 31"
cai no último dia dos meses mais curtos e volta ao 31) e todo ano. Nada aqui manda mensagem para ninguém: o lembrete
vencido vira um aviso no app por uma regra do vigia (watch.py), que some quando o dono toca em "Feito" ou "Adiar". A
empresa vem sempre de quem chama (a sessão); lembrete de outra empresa é ReminderNotFound. Quem chama faz o commit.

Os textos de data ("sex., 14 nov, 9h", "hoje às 9h", "todo dia 5") moram em phrasing.py, a fonte única do aviso, do
recibo do chat e das notas da IA; os nomes de sempre continuam valendo aqui (clock_text, when_text, describe_when,
repeat_text, money_text...).
"""

import calendar
import re
import unicodedata
import uuid
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import delete as sql_delete
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.agent_notice import AgentNotice
from app.models.mira_action import MiraAction
from app.models.owner_reminder import REMINDER_KINDS, REMINDER_REPEATS, OwnerReminder
from app.services.business import phrasing
from app.services.business.activity import Actor, log_activity
from app.services.business.phrasing import (  # noqa: F401 (nomes que outros módulos e testes importam daqui)
    MONTH_SHORT,
    TIMEZONE,
    WEEKDAY_NAMES,
    WEEKDAY_SHORT,
    clock_text,
    date_text,
    describe_when,
    money_text,
    to_local,
    when_text,
)
from app.utils.datetime_utils import now_utc

UTC = ZoneInfo("UTC")
MAX_TITLE_LENGTH = 160
MAX_NOTE_LENGTH = 500
MAX_PAYEE_LENGTH = 120
MAX_AHEAD = timedelta(days=5 * 366)  # até 5 anos para a frente
ANCHORED_REPEATS = ("monthly", "yearly")  # guardam o dia combinado em repeat_day
NOTICE_KIND = "reminder"  # o tipo do aviso do vigia para um lembrete que chegou na hora
NOTICE_BODY_MAX = 400  # o tamanho da coluna agent_notices.body
_NOTICE_PREFIX = "reminder:"

NO_TITLE = "Do que eu devo te lembrar?"
PAST_DATE = "Essa data já passou. Me diz outra?"
TOO_FAR = "Essa data está longe demais. Me diz uma até daqui a 5 anos?"
NOT_OPEN = "Esse lembrete já foi concluído."
SNOOZE_PAST = "Esse horário já passou. Escolhe outro?"
SNOOZE_EARLY = "Esse lembrete já está marcado para depois desse horário."
BAD_AMOUNT = "Não entendi o valor. Me diz de novo?"

_SUMMARIES = {
    ("reminder", "create"): "Lembrete criado",
    ("payable", "create"): "Conta a pagar criada",
    ("reminder", "complete"): "Lembrete concluído",
    ("payable", "complete"): "Conta a pagar concluída",
    ("reminder", "snooze"): "Lembrete adiado",
    ("payable", "snooze"): "Conta a pagar adiada",
    ("reminder", "delete"): "Lembrete apagado",
    ("payable", "delete"): "Conta a pagar apagada",
}


class ReminderNotFound(LookupError):
    """Não existe ou é de outra empresa (as duas coisas respondem igual, 404)."""


class InvalidReminder(ValueError):
    """Pedido que não dá para guardar. A mensagem já vem em pt-BR, para o dono."""


class ReminderNotOpen(InvalidReminder):
    """O lembrete já foi concluído (ou desfeito): não dá mais para concluir nem adiar (409 na rota)."""


def _aware(moment: datetime) -> datetime:
    return to_local(moment).astimezone(UTC)


def _minute(moment: datetime) -> datetime:
    """Lembrete vale no minuto: segundos e frações saem (o "Feito" compara o vencimento que a tela viu)."""
    return _aware(moment).replace(second=0, microsecond=0)


def _clean(raw: str | None, limit: int) -> str | None:
    text = " ".join(str(raw or "").split())[:limit]
    return text or None


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _check_future(moment: datetime, now: datetime, past_message: str) -> None:
    if moment <= now:
        raise InvalidReminder(past_message)
    if moment - now > MAX_AHEAD:
        raise InvalidReminder(TOO_FAR)


def _log(db: Session, reminder: OwnerReminder, operation: str, actor: Actor, log: bool) -> None:
    if log:
        log_activity(db, reminder.workspace_id, actor, f"reminder_{operation}", _SUMMARIES[(reminder.kind, operation)])
        db.flush()


def _add_months(local: datetime, months: int, day: int) -> datetime:
    index = local.month - 1 + months
    year, month = local.year + index // 12, index % 12 + 1
    return local.replace(year=year, month=month, day=min(day, calendar.monthrange(year, month)[1]))


def _step(local: datetime, repeat: str, repeat_day: int | None) -> datetime:
    if repeat == "daily":
        return local + timedelta(days=1)  # mesma hora do relógio de São Paulo
    if repeat == "weekly":
        return local + timedelta(days=7)
    if repeat == "monthly":
        return _add_months(local, 1, repeat_day or local.day)
    if repeat == "yearly":
        return _add_months(local, 12, repeat_day or local.day)
    raise ValueError(f"repetição inválida: {repeat!r}")


def next_occurrence(reminder: OwnerReminder, *, after: datetime) -> datetime:
    """O próximo vencimento de um lembrete que se repete, depois de `after` (em UTC)."""
    local = to_local(reminder.due_at)
    for _ in range(5000):  # todo dia por mais de 13 anos de atraso ainda cabe
        local = _step(local, reminder.repeat, reminder.repeat_day)
        if local.astimezone(UTC) > after:
            return local.astimezone(UTC)
    raise ValueError("lembrete atrasado demais para repetir")


def latest_occurrence(reminder: OwnerReminder, *, at: datetime) -> datetime:
    """A vez mais recente do lembrete até `at` (em UTC): o vencimento guardado ou, num lembrete que se repete, a última
    data da repetição que já chegou (o vigia usa para saber se uma vez nova venceu depois de o dono dispensar o
    aviso)."""
    local = to_local(reminder.due_at)
    if reminder.repeat == "none":
        return local.astimezone(UTC)
    for _ in range(5000):  # todo dia por mais de 13 anos ainda cabe
        following = _step(local, reminder.repeat, reminder.repeat_day)
        if following.astimezone(UTC) > at:
            break
        local = following
    return local.astimezone(UTC)


def notice_key(reminder_id: str) -> str:
    """A dedupe_key do aviso deste lembrete (um aviso por lembrete, reaproveitado a cada vez que ele vence)."""
    return f"{_NOTICE_PREFIX}{reminder_id}"


def reminder_id_of(dedupe_key: str) -> str | None:
    """O id do lembrete de um aviso de lembrete (ou None, se o aviso é de outra regra)."""
    return dedupe_key[len(_NOTICE_PREFIX):] if dedupe_key.startswith(_NOTICE_PREFIX) else None


def _settle_notice(db: Session, workspace_id: int, reminder_id: str, now: datetime) -> None:
    """"Feito" ou "Adiar": o aviso deste lembrete se resolve na hora, sem esperar a próxima verificação. Assim,
    quando o lembrete vencer de novo, o aviso volta como novo (mesmo que o dono o tenha dispensado antes)."""
    db.execute(
        update(AgentNotice)
        .where(
            AgentNotice.workspace_id == workspace_id,
            AgentNotice.dedupe_key == notice_key(reminder_id),
            AgentNotice.resolved_at.is_(None),
        )
        .values(resolved_at=now)
        .execution_options(synchronize_session=False)
    )


def _forget_notice(db: Session, workspace_id: int, reminder_id: str) -> None:
    # O aviso guarda o título do lembrete: apagado o lembrete, o aviso vai junto (nada do texto fica para trás).
    db.execute(
        sql_delete(AgentNotice)
        .where(AgentNotice.workspace_id == workspace_id, AgentNotice.dedupe_key == notice_key(reminder_id))
        .execution_options(synchronize_session=False)
    )


def get(db: Session, workspace_id: int, reminder_id: str) -> OwnerReminder:
    valid = isinstance(reminder_id, str) and 0 < len(reminder_id) <= 36
    reminder = db.get(OwnerReminder, reminder_id) if valid else None
    if reminder is None or reminder.workspace_id != workspace_id:
        raise ReminderNotFound(reminder_id)
    return reminder


def create(
    db: Session,
    workspace_id: int,
    *,
    title: str,
    due_at: datetime,
    kind: str = "reminder",
    note: str | None = None,
    repeat: str = "none",
    repeat_day: int | None = None,
    amount_cents: int | None = None,
    payee: str | None = None,
    source_action_id: str | None = None,
    actor: Actor = "agent",
    now: datetime | None = None,
    log: bool = True,
) -> OwnerReminder:
    """Guarda um lembrete (kind "reminder") ou uma conta a pagar ("payable"). `due_at` sem fuso é hora de São Paulo
    e fica no minuto cheio.

    Levanta InvalidReminder (mensagem em pt-BR: sem título, data no passado ou longe demais, valor inválido) e
    ValueError (tipo, repetição ou dia inválidos; ação de origem de outra empresa). Com a mesma ação de origem,
    devolve o lembrete que ela já criou."""
    if kind not in REMINDER_KINDS:
        raise ValueError(f"tipo de lembrete inválido: {kind!r}")
    if repeat not in REMINDER_REPEATS:
        raise ValueError(f"repetição inválida: {repeat!r}")
    clean_title = _clean(title, MAX_TITLE_LENGTH)
    if clean_title is None:
        raise InvalidReminder(NO_TITLE)
    moment = now or now_utc()
    due = _minute(due_at)
    _check_future(due, moment, PAST_DATE)
    if amount_cents is not None and not _is_count(amount_cents):
        raise InvalidReminder(BAD_AMOUNT)
    if repeat in ANCHORED_REPEATS:
        day = to_local(due).day if repeat_day is None else repeat_day
        if not isinstance(day, int) or isinstance(day, bool) or not 1 <= day <= 31:
            raise ValueError(f"dia de repetição inválido: {repeat_day!r}")
    else:
        day = None
    if source_action_id is not None:
        action = db.get(MiraAction, source_action_id)
        if action is None or action.workspace_id != workspace_id:
            raise ValueError("ação de origem de outra empresa")
        existing = db.scalar(select(OwnerReminder).where(OwnerReminder.source_action_id == source_action_id))
        if existing is not None:
            return existing
    reminder = OwnerReminder(
        id=str(uuid.uuid4()),
        workspace_id=workspace_id,
        kind=kind,
        title=clean_title,
        note=_clean(note, MAX_NOTE_LENGTH),
        due_at=due,
        repeat=repeat,
        repeat_day=day,
        amount_cents=amount_cents,
        payee=_clean(payee, MAX_PAYEE_LENGTH),
        status="open",
        source_action_id=source_action_id,
    )
    db.add(reminder)
    db.flush()
    _log(db, reminder, "create", actor, log)
    return reminder


def list_reminders(db: Session, workspace_id: int, *, status: str | None = "open") -> list[OwnerReminder]:
    """Os lembretes da empresa, do vencimento mais próximo ao mais distante. `status=None` traz todos."""
    query = select(OwnerReminder).where(OwnerReminder.workspace_id == workspace_id)
    if status is not None:
        query = query.where(OwnerReminder.status == status)
    return list(db.scalars(query.order_by(OwnerReminder.due_at, OwnerReminder.created_at, OwnerReminder.id)))


def effective_due(reminder: OwnerReminder) -> datetime:
    """Quando o lembrete avisa: o vencimento ou, se o dono adiou para depois dele, o horário do adiamento."""
    if reminder.snoozed_until is not None and reminder.snoozed_until > reminder.due_at:
        return reminder.snoozed_until
    return reminder.due_at


def by_remind_time(db: Session, workspace_id: int) -> list[OwnerReminder]:
    """Os lembretes abertos na ordem em que eu vou avisar (um adiado vai para a hora do adiamento). Na mesma hora, o
    que venceu antes vem antes."""
    rows = list_reminders(db, workspace_id)
    return sorted(rows, key=lambda r: (effective_due(r), r.due_at, r.created_at, r.id))


def done_recently(db: Session, workspace_id: int, *, limit: int = 50) -> list[OwnerReminder]:
    """Os concluídos de uma vez só (sem repetição), o mais recente primeiro."""
    query = (
        select(OwnerReminder)
        .where(OwnerReminder.workspace_id == workspace_id, OwnerReminder.status == "done")
        .order_by(OwnerReminder.completed_at.desc(), OwnerReminder.id)
        .limit(limit)
    )
    return list(db.scalars(query))


def due(db: Session, workspace_id: int, *, now: datetime | None = None) -> list[OwnerReminder]:
    """Os lembretes abertos que já venceram (ou cujo adiamento acabou), o mais antigo primeiro."""
    moment = now or now_utc()
    rows = db.scalars(
        select(OwnerReminder)
        .where(
            OwnerReminder.workspace_id == workspace_id,
            OwnerReminder.status == "open",
            OwnerReminder.due_at <= moment,
        )
        .order_by(OwnerReminder.due_at, OwnerReminder.id)
    )
    return [row for row in rows if effective_due(row) <= moment]


def complete(
    db: Session,
    workspace_id: int,
    reminder_id: str,
    *,
    occurrence: datetime | None = None,
    actor: Actor = "owner",
    now: datetime | None = None,
    log: bool = True,
) -> OwnerReminder:
    """"Feito". Sem repetição, o lembrete fica concluído; com repetição, ele passa para o próximo vencimento.

    `occurrence` é o vencimento que a tela mostrava: se ele já foi concluído (toque repetido, outra aba, pedido que
    voltou a ser enviado), nada muda e o lembrete volta como está, sem pular uma vez. Dois "Feito" ao mesmo tempo
    contam uma vez só. Sem `occurrence`, um lembrete já concluído levanta ReminderNotOpen."""
    reminder = get(db, workspace_id, reminder_id)
    current = reminder.due_at
    seen = None if occurrence is None else _minute(occurrence)
    if reminder.status != "open":
        if seen is not None and seen == _minute(current):
            return reminder  # essa vez já estava concluída: o mesmo pedido de novo
        raise ReminderNotOpen(NOT_OPEN)
    if seen is not None and seen != _minute(current):
        return reminder  # essa vez já foi concluída e o lembrete já passou para a próxima
    moment = now or now_utc()
    values: dict[str, Any] = {"completed_at": moment, "snoozed_until": None, "updated_at": now_utc()}
    if reminder.repeat == "none":
        values["status"] = "done"
    else:
        values["due_at"] = next_occurrence(reminder, after=moment)
    db.flush()
    changed = db.execute(
        update(OwnerReminder)
        .where(OwnerReminder.id == reminder.id, OwnerReminder.status == "open", OwnerReminder.due_at == current)
        .values(**values)
        .execution_options(synchronize_session=False)
    ).rowcount
    db.refresh(reminder)
    if changed != 1:  # outro "Feito" chegou antes: vale o dele
        return reminder
    _settle_notice(db, workspace_id, reminder.id, moment)
    _log(db, reminder, "complete", actor, log)
    return reminder


def snooze(
    db: Session,
    workspace_id: int,
    reminder_id: str,
    *,
    until: datetime,
    actor: Actor = "owner",
    now: datetime | None = None,
    log: bool = True,
) -> OwnerReminder:
    """"Adiar" até `until` (sem fuso, hora de São Paulo; fica no minuto cheio), que tem de ser no futuro e depois do
    vencimento (adiar não adianta o lembrete)."""
    reminder = get(db, workspace_id, reminder_id)
    if reminder.status != "open":
        raise ReminderNotOpen(NOT_OPEN)
    moment = now or now_utc()
    when = _minute(until)
    _check_future(when, moment, SNOOZE_PAST)
    if when <= reminder.due_at:
        raise InvalidReminder(SNOOZE_EARLY)
    reminder.snoozed_until = when
    db.flush()
    _settle_notice(db, workspace_id, reminder.id, moment)
    _log(db, reminder, "snooze", actor, log)
    return reminder


def cancel(db: Session, workspace_id: int, reminder_id: str) -> OwnerReminder:
    """Desfaz a criação (o "Desfazer" do recibo): o lembrete sai da lista e o aviso dele some, sem linha no Histórico
    (quem desfaz registra)."""
    reminder = get(db, workspace_id, reminder_id)
    reminder.status = "cancelled"
    reminder.snoozed_until = None
    _forget_notice(db, workspace_id, reminder.id)
    db.flush()
    return reminder


def _forget_source_action(db: Session, reminder: OwnerReminder) -> None:
    """A ação da conversa que criou o lembrete guarda o título (no pedido e no recibo): apagado o lembrete, o título
    sai de lá também (achado A5)."""
    if reminder.source_action_id is None:
        return
    action = db.get(MiraAction, reminder.source_action_id)
    if action is None or action.workspace_id != reminder.workspace_id:
        return
    payload = dict(action.payload or {})
    for field in ("title", "payee"):
        if field in payload:
            payload[field] = None
    action.payload = payload
    action.receipt = "Conta a pagar apagada" if reminder.kind == "payable" else "Lembrete apagado"
    action.updated_at = now_utc()


def delete(db: Session, workspace_id: int, reminder_id: str, *, actor: Actor = "owner", log: bool = True) -> None:
    """Apaga o lembrete, o aviso dele e o título guardado na ação que o criou."""
    reminder = get(db, workspace_id, reminder_id)
    _log(db, reminder, "delete", actor, log)
    _forget_notice(db, workspace_id, reminder.id)
    _forget_source_action(db, reminder)
    db.delete(reminder)
    db.flush()


# ---------- como a Mira escreve um lembrete (as regras de data, hora e valor estão em phrasing.py) ----------

def repeat_text(reminder: OwnerReminder) -> str | None:
    """A repetição em palavras, sem a hora: "todo dia", "toda segunda", "todo dia 5", "todo ano em 14 nov"."""
    return phrasing.repeat_phrase(reminder.repeat, reminder.due_at, reminder.repeat_day)


def notice_body(reminder: OwnerReminder, *, now: datetime, late_after: timedelta) -> str:
    """O texto do aviso de um lembrete que chegou na hora: quando era e, numa conta, o valor e para quem."""
    due_at = reminder.due_at
    on_time = to_local(due_at).date() == to_local(now).date() and now - due_at < late_after
    when = when_text(due_at, now=now)
    parts = [f"Você me pediu para lembrar {when}." if on_time else f"Era para {when}."]
    pay = [money_text(reminder.amount_cents)] if reminder.amount_cents is not None else []
    if reminder.payee:
        pay.append(f"para {reminder.payee}")
    if pay:
        sentence = " ".join(pay)
        parts.append(f"{sentence[0].upper()}{sentence[1:]}.")
    body = " ".join(parts)  # sem textwrap.shorten: ele trocaria o espaço que não quebra do "R$"
    return body if len(body) <= NOTICE_BODY_MAX else f"{body[: NOTICE_BODY_MAX - 1]}…"


# ---------- repetição dita em palavras ----------

# "todo dia 9h" é todo dia às 9h, não todo dia 9 do mês.
_NOT_AN_HOUR = r"(?!\s*(?:h|hs|hrs?|horas?)\b|:)"
_MONTH_DAY = (
    re.compile(rf"\btodo (?:o )?dia (\d{{1,2}})\b{_NOT_AN_HOUR}"),  # "todo dia 5"
    re.compile(r"\bdia (\d{1,2}) de (?:cada|todo) mes\b"),  # "dia 5 de cada mês"
    re.compile(r"\btodo mes,? (?:no )?dia (\d{1,2})\b"),  # "todo mês no dia 5"
)
_REPEAT_WORDS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:todo dia|todos os dias|diariamente|cada dia)\b"), "daily"),
    (
        re.compile(
            r"\b(?:toda semana|todas as semanas|semanalmente|toda (?:segunda|terca|quarta|quinta|sexta)"
            r"|todo (?:sabado|domingo)|todas as (?:segundas|tercas|quartas|quintas|sextas)|todos os (?:sabados|domingos))"
        ),
        "weekly",
    ),
    (re.compile(r"\b(?:todo mes|todos os meses|mensalmente|uma vez por mes)\b"), "monthly"),
    (re.compile(r"\b(?:todo ano|todos os anos|anualmente|uma vez por ano)\b"), "yearly"),
)


def _plain(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(c for c in folded if not unicodedata.combining(c)).split())


def repeat_from_text(text: str) -> tuple[str, int | None]:
    """A repetição de um pedido em pt-BR, para o modo demonstração e para conferir o que a IA entendeu:
    "todo dia 5" -> ("monthly", 5), "toda segunda" -> ("weekly", None), "todo dia" -> ("daily", None),
    "todo ano" -> ("yearly", None); sem repetição -> ("none", None). O dia da semana e a hora vêm da data."""
    plain = _plain(text)
    for pattern in _MONTH_DAY:
        match = pattern.search(plain)
        if match and 1 <= int(match.group(1)) <= 31:
            return "monthly", int(match.group(1))
    for pattern, repeat in _REPEAT_WORDS:
        if pattern.search(plain):
            return repeat, None
    return "none", None


# ---------- saída ----------

def _iso(moment: datetime | None) -> str | None:
    return moment.isoformat() if moment else None


def reminder_out(reminder: OwnerReminder) -> dict[str, Any]:
    return {
        "id": reminder.id,
        "kind": reminder.kind,
        "title": reminder.title,
        "note": reminder.note,
        "dueAt": reminder.due_at.isoformat(),
        "remindAt": effective_due(reminder).isoformat(),
        "repeat": reminder.repeat,
        "repeatDay": reminder.repeat_day,
        "amountCents": reminder.amount_cents,
        "payee": reminder.payee,
        "status": reminder.status,
        "snoozedUntil": _iso(reminder.snoozed_until),
        "sourceActionId": reminder.source_action_id,
        "createdAt": reminder.created_at.isoformat(),
        "completedAt": _iso(reminder.completed_at),
    }
