"""Como a Mira escreve datas, repetições e valores dos lembretes (F1.4), sempre na hora de São Paulo.

Os mesmos casos estão em web/src/lib/reminders.test.ts: a tela e o aviso falam do mesmo jeito.
"""

from datetime import datetime, timedelta

import pytest

from app.models.owner_reminder import OwnerReminder
from app.services.business import reminders
from app.tests.mira_phase1_support import UTC, sp

NOW = sp(2026, 11, 13, 10, 15)  # sexta, 10h15 em São Paulo


def reminder(**fields) -> OwnerReminder:
    values = {"kind": "reminder", "title": "Pagar o freelancer", "due_at": sp(2026, 11, 13, 9), "repeat": "none"}
    values.update(fields)
    return OwnerReminder(**values)


@pytest.mark.parametrize(
    ("moment", "expected"),
    [(sp(2026, 11, 13, 9), "9h"), (sp(2026, 11, 13, 10, 15), "10h15"), (sp(2026, 11, 13, 0, 30), "0h30"),
     (datetime(2026, 11, 13, 12, 5, tzinfo=UTC), "9h05")],
)
def test_clock_text_uses_sao_paulo_time(moment, expected) -> None:
    assert reminders.clock_text(moment) == expected


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (sp(2026, 11, 13, 9), "hoje às 9h"),
        (sp(2026, 11, 14, 9), "amanhã às 9h"),
        (sp(2026, 11, 12, 18, 30), "ontem às 18h30"),
        (sp(2026, 11, 16, 9), "seg., 16 nov às 9h"),
        (sp(2026, 11, 14, 1), "amanhã à 1h"),
        (sp(2026, 11, 14, 0, 30), "amanhã à 0h30"),
        (sp(2027, 1, 4, 9), "seg., 4 jan de 2027 às 9h"),
    ],
)
def test_when_text_is_relative_near_today(moment, expected) -> None:
    assert reminders.when_text(moment, now=NOW) == expected


def test_today_follows_sao_paulo_not_utc() -> None:
    late_night = sp(2026, 11, 13, 22)  # já é sábado em UTC
    assert reminders.when_text(sp(2026, 11, 13, 23), now=late_night) == "hoje às 23h"
    assert reminders.when_text(sp(2026, 11, 14, 9), now=late_night) == "amanhã às 9h"


def test_describe_when_is_for_receipts() -> None:
    assert reminders.describe_when(sp(2026, 11, 13, 9), now=NOW) == "sex., 13 nov, 9h"
    assert reminders.describe_when(sp(2027, 2, 1, 14, 30), now=NOW) == "seg., 1 fev de 2027, 14h30"


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"repeat": "none"}, None),
        ({"repeat": "daily"}, "todo dia"),
        ({"repeat": "weekly"}, "toda sexta"),
        ({"repeat": "weekly", "due_at": sp(2026, 11, 14, 9)}, "todo sábado"),
        ({"repeat": "weekly", "due_at": sp(2026, 11, 15, 9)}, "todo domingo"),
        ({"repeat": "monthly", "repeat_day": 5}, "todo dia 5"),
        ({"repeat": "monthly", "repeat_day": None}, "todo dia 13"),
        ({"repeat": "yearly", "repeat_day": 29, "due_at": sp(2027, 2, 28, 9)}, "todo ano em 29 fev"),
    ],
)
def test_repeat_text(fields, expected) -> None:
    assert reminders.repeat_text(reminder(**fields)) == expected


@pytest.mark.parametrize(
    ("cents", "expected"), [(80000, "R$\u00a0800,00"), (123456789, "R$\u00a01.234.567,89"), (5, "R$\u00a00,05")]
)
def test_money_text(cents, expected) -> None:
    assert reminders.money_text(cents) == expected


def test_notice_body_says_on_time_then_late() -> None:
    late_after = timedelta(hours=1)
    on_time = reminder(due_at=sp(2026, 11, 13, 9, 30))
    assert reminders.notice_body(on_time, now=NOW, late_after=late_after) == "Você me pediu para lembrar hoje às 9h30."
    late = reminder(due_at=sp(2026, 11, 13, 9))
    assert reminders.notice_body(late, now=NOW, late_after=late_after) == "Era para hoje às 9h."
    yesterday = reminder(due_at=sp(2026, 11, 12, 23, 50))  # menos de 1 hora... mas foi ontem
    assert reminders.notice_body(yesterday, now=sp(2026, 11, 13, 0, 10), late_after=late_after) == "Era para ontem às 23h50."
    older = reminder(due_at=sp(2026, 11, 9, 9))
    assert reminders.notice_body(older, now=NOW, late_after=late_after) == "Era para seg., 9 nov às 9h."


def test_notice_body_of_a_bill_has_the_amount_and_who_gets_it() -> None:
    bill = reminder(kind="payable", due_at=sp(2026, 11, 13, 10), amount_cents=80000, payee="João")
    body = reminders.notice_body(bill, now=NOW, late_after=timedelta(hours=1))
    assert body == "Você me pediu para lembrar hoje às 10h. R$\u00a0800,00 para João."
    only_payee = reminder(kind="payable", due_at=sp(2026, 11, 13, 10), payee="Maria")
    assert reminders.notice_body(only_payee, now=NOW, late_after=timedelta(hours=1)).endswith(" Para Maria.")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Me lembre de pagar o aluguel todo dia 5", ("monthly", 5)),
        ("pagar a internet dia 10 de cada mês", ("monthly", 10)),
        ("todo mês no dia 31, pagar o contador", ("monthly", 31)),
        ("Todo mês, conferir o caixa", ("monthly", None)),
        ("todo dia 9h fechar o caixa", ("daily", None)),
        ("todo dia às 18h, conferir o estoque", ("daily", None)),
        ("todo dia 10:30 regar as plantas", ("daily", None)),
        ("Toda segunda-feira, ligar para o fornecedor", ("weekly", None)),
        ("todo sábado limpar a vitrine", ("weekly", None)),
        ("toda semana mandar o relatório", ("weekly", None)),
        ("Todo ano renovar o alvará", ("yearly", None)),
        ("me lembre de pagar o freelancer sexta", ("none", None)),
    ],
)
def test_repeat_from_text(text, expected) -> None:
    assert reminders.repeat_from_text(text) == expected
