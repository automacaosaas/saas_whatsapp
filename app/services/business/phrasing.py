"""Como a Mira escreve datas, horas, valores e repetições, sempre na hora de São Paulo.

Uma fonte só para o recibo do chat (actions.py), o aviso e a lista dos lembretes (reminders.py) e as notas da conversa
que vão para a IA (conversation.py): o mesmo lembrete diz a mesma data, a mesma repetição e o mesmo valor em todo lugar.
A tela repete estas regras em web/src/lib/reminders.ts (os mesmos casos estão em app/tests/test_reminder_texts.py e em
web/src/lib/reminders.test.ts).

- Hora: "9h", "10h15", "0h30".
- Dia: "sex., 14 nov"; com o ano quando não é o de agora: "seg., 1 fev de 2027".
- Recibo (não depende de quando é lido): "sex., 14 nov, 9h"; "seg., 1 fev de 2027, 14h30".
- Numa frase: "hoje às 9h", "amanhã às 9h", "ontem às 18h30", "seg., 16 nov às 9h"; "à 1h" e "à 0h30".
- Repetição: "todo dia", "toda segunda" ("todo sábado", "todo domingo"), "todo dia 5" (o dia combinado, mesmo quando
  a vez de agora caiu antes, num mês mais curto), "todo ano em 14 nov".
- Valor: "R$ 1.234,56", com um espaço que não quebra a linha depois do "R$" (U+00A0). O recibo do chat é uma linha só:
  nele, todo espaço vira um espaço comum.
- Data completa, para as notas da IA: "sex., 14/11/2026, 9h".
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from app.utils.datetime_utils import now_utc

TIMEZONE = ZoneInfo("America/Sao_Paulo")
# Segunda = 0, como em weekday().
WEEKDAY_SHORT = ("seg.", "ter.", "qua.", "qui.", "sex.", "sáb.", "dom.")
WEEKDAY_NAMES = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
MONTH_SHORT = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
NO_BREAK_SPACE = " "


def to_local(moment: datetime) -> datetime:
    """A data no fuso da empresa. Sem fuso, ela já é a hora de São Paulo (ex.: "sexta, 9h")."""
    if moment.tzinfo is None:
        return moment.replace(tzinfo=TIMEZONE)
    return moment.astimezone(TIMEZONE)


def clock_text(moment: datetime) -> str:
    """A hora em São Paulo: "9h", "10h15", "0h30"."""
    local = to_local(moment)
    return f"{local.hour}h" if local.minute == 0 else f"{local.hour}h{local.minute:02d}"


def _at(moment: datetime) -> str:
    # "à 1h" e "à 0h30" (uma hora, zero hora); "às" nas outras.
    return "à" if to_local(moment).hour in (0, 1) else "às"


def date_text(moment: datetime, *, now: datetime | None = None) -> str:
    """O dia em São Paulo: "sex., 14 nov", com o ano quando não é o de agora ("sex., 14 nov de 2027")."""
    local = to_local(moment)
    text = f"{WEEKDAY_SHORT[local.weekday()]}, {local.day} {MONTH_SHORT[local.month - 1]}"
    return text if local.year == to_local(now or now_utc()).year else f"{text} de {local.year}"


def describe_when(moment: datetime, *, now: datetime | None = None) -> str:
    """Para um recibo, sem depender de quando ele é lido: "sex., 14 nov, 9h"."""
    return f"{date_text(moment, now=now)}, {clock_text(moment)}"


def when_text(moment: datetime, *, now: datetime | None = None) -> str:
    """Para uma frase: "hoje às 9h", "amanhã às 9h", "ontem às 10h15" ou "sex., 14 nov às 9h"."""
    reference = now or now_utc()
    days = (to_local(moment).date() - to_local(reference).date()).days
    day = {0: "hoje", 1: "amanhã", -1: "ontem"}.get(days) or date_text(moment, now=reference)
    return f"{day} {_at(moment)} {clock_text(moment)}"


def absolute_text(moment: datetime) -> str:
    """Data completa, a mesma em qualquer dia em que for lida ("sex., 14/11/2026, 9h"): para as notas da IA."""
    local = to_local(moment)
    return f"{WEEKDAY_SHORT[local.weekday()]}, {local.day:02d}/{local.month:02d}/{local.year}, {clock_text(local)}"


def repeat_phrase(repeat: str, due_at: datetime, repeat_day: int | None = None) -> str | None:
    """A repetição em palavras, sem a hora: "todo dia", "toda segunda", "todo dia 5", "todo ano em 14 nov". `due_at` é
    a vez de agora (dá o dia da semana e o mês); `repeat_day`, o dia combinado (mensal e anual). Sem repetição: None."""
    local = to_local(due_at)
    if repeat == "daily":
        return "todo dia"
    if repeat == "weekly":
        weekday = local.weekday()
        return f"{'todo' if weekday >= 5 else 'toda'} {WEEKDAY_NAMES[weekday]}"  # sábado e domingo: "todo"
    if repeat == "monthly":
        return f"todo dia {repeat_day or local.day}"
    if repeat == "yearly":
        return f"todo ano em {repeat_day or local.day} {MONTH_SHORT[local.month - 1]}"
    return None


def money_text(cents: int) -> str:
    """Reais do jeito brasileiro: "R$ 1.234,56" (o espaço não quebra a linha)."""
    whole, rest = divmod(int(cents), 100)
    return f"R${NO_BREAK_SPACE}{whole:,}".replace(",", ".") + f",{rest:02d}"
