from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.services.parser_service import parser_service
from app.utils.text_utils import normalize_text


def _set_fixed_now(monkeypatch, *, year: int = 2026, month: int = 6, day: int = 24, hour: int = 10, minute: int = 0):
    fixed_now = datetime(year, month, day, hour, minute, tzinfo=ZoneInfo("America/Sao_Paulo"))
    monkeypatch.setattr(parser_service, "now_provider", lambda: fixed_now)
    return fixed_now


def test_parser_amanha_as_9h(monkeypatch):
    _set_fixed_now(monkeypatch)
    parsed = parser_service.parse("me lembre amanha as 9h de tomar remedio")
    assert parsed.intent == "create_reminder"
    assert parsed.description == "tomar remedio"
    assert parsed.remind_at is not None
    assert parsed.remind_at.hour == 9


def test_parser_hoje_as_18h_pagar_conta(monkeypatch):
    _set_fixed_now(monkeypatch)
    parsed = parser_service.parse("hoje as 18h pagar conta")
    assert parsed.intent == "create_reminder"
    assert parsed.description == "pagar conta"
    assert parsed.remind_at is not None
    assert parsed.remind_at.hour == 18


def test_parser_sem_data(monkeypatch):
    _set_fixed_now(monkeypatch)
    parsed = parser_service.parse("me lembre de tomar agua")
    assert parsed.needs_clarification is True
    assert parsed.clarification_question is not None
    assert parsed.missing_fields == ["date", "time"]


def test_parser_missing_only_time_preserves_date(monkeypatch):
    fixed_now = _set_fixed_now(monkeypatch)
    parsed = parser_service.parse("Tenho consulta amanha")
    assert parsed.needs_clarification is True
    assert parsed.missing_fields == ["time"]
    assert parsed.pending_date == (fixed_now + timedelta(days=1)).date()
    assert parsed.pending_time is None


def test_parser_missing_only_date_preserves_time(monkeypatch):
    _set_fixed_now(monkeypatch)
    parsed = parser_service.parse("Me lembre as 9h de tomar o remedio")
    assert parsed.needs_clarification is True
    assert parsed.missing_fields == ["date"]
    assert parsed.pending_date is None
    assert parsed.pending_time == "09:00"


def test_parser_amanha_cedo(monkeypatch):
    fixed_now = _set_fixed_now(monkeypatch)
    parsed = parser_service.parse("Me lembre amanha cedo de tomar o remedio")
    assert parsed.intent == "create_reminder"
    assert parsed.needs_clarification is False
    assert parsed.description == "tomar o remedio"
    assert parsed.remind_at is not None
    assert parsed.remind_at.date() == (fixed_now + timedelta(days=1)).date()
    assert parsed.remind_at.hour == 8
    assert parsed.remind_at.minute == 0


def test_parser_amanha_de_manha(monkeypatch):
    _set_fixed_now(monkeypatch)
    parsed = parser_service.parse("Me lembre amanha de manha de tomar o remedio")
    assert parsed.intent == "create_reminder"
    assert parsed.needs_clarification is False
    assert parsed.description == "tomar o remedio"
    assert parsed.remind_at is not None
    assert parsed.remind_at.hour == 8
    assert parsed.remind_at.minute == 0


def test_parser_hoje_a_noite(monkeypatch):
    fixed_now = _set_fixed_now(monkeypatch, hour=9)
    parsed = parser_service.parse("Me avise hoje a noite de ligar para minha filha")
    assert parsed.intent == "create_reminder"
    assert parsed.needs_clarification is False
    assert parsed.description == "ligar para minha filha"
    assert parsed.remind_at is not None
    assert parsed.remind_at.date() == fixed_now.date()
    assert parsed.remind_at.hour == 19
    assert parsed.remind_at.minute == 0


def test_parser_daqui_a_duas_horas(monkeypatch):
    fixed_now = _set_fixed_now(monkeypatch, hour=10, minute=15)
    parsed = parser_service.parse("Daqui a duas horas me lembra de beber agua")
    assert parsed.intent == "create_reminder"
    assert parsed.needs_clarification is False
    assert parsed.description == "beber agua"
    assert parsed.remind_at == fixed_now + timedelta(hours=2)


def test_parser_daqui_30_minutos(monkeypatch):
    fixed_now = _set_fixed_now(monkeypatch, hour=10, minute=15)
    parsed = parser_service.parse("Daqui 30 minutos me lembra de olhar o forno")
    assert parsed.intent == "create_reminder"
    assert parsed.needs_clarification is False
    assert parsed.description == "olhar o forno"
    assert parsed.remind_at == fixed_now.replace(minute=45)


def test_parser_sexta_que_vem_as_14h(monkeypatch):
    fixed_now = _set_fixed_now(monkeypatch, year=2026, month=6, day=24, hour=10, minute=0)
    parsed = parser_service.parse("Sexta que vem as 14h tenho consulta")
    assert parsed.intent == "create_reminder"
    assert parsed.needs_clarification is False
    assert parsed.description == "consulta"
    assert parsed.remind_at is not None
    assert parsed.remind_at.date().isoformat() == "2026-06-26"
    assert parsed.remind_at > fixed_now
    assert parsed.remind_at.hour == 14


def test_parser_semana_que_vem_pede_esclarecimento(monkeypatch):
    _set_fixed_now(monkeypatch)
    parsed = parser_service.parse("Semana que vem tenho consulta")
    assert parsed.intent == "create_reminder"
    assert parsed.needs_clarification is True
    assert parsed.description == "consulta"
    assert normalize_text(parsed.clarification_question or "") == (
        "claro. em qual dia e horario da semana que vem voce quer esse lembrete?"
    )


def test_parser_identifies_strong_new_reminder_intent():
    assert parser_service.has_strong_new_reminder_intent("me lembre sexta as 9h de pagar conta") is True
    assert parser_service.has_strong_new_reminder_intent("novo lembrete para amanha") is True
    assert parser_service.has_strong_new_reminder_intent("consulta amanha") is False
    assert parser_service.has_strong_new_reminder_intent("no medico") is False


def test_parser_detects_list_reminders_intent_variations():
    assert parser_service.parse("quais sao meus lembretes?").intent == "list_reminders"
    assert parser_service.parse("meus lembretes").intent == "list_reminders"
    assert parser_service.parse("me mostra meus lembretes").intent == "list_reminders"
    assert parser_service.parse("tenho algum lembrete?").intent == "list_reminders"


def test_parser_detects_cancel_reminder_by_number_variations():
    assert parser_service.parse("cancela o 1").intent == "cancel_reminder"
    assert parser_service.parse("cancela o 1").cancel_index == 1
    assert parser_service.parse("cancelar 2").cancel_index == 2
    assert parser_service.parse("apaga o 3").cancel_index == 3
    assert parser_service.parse("remove 1").cancel_index == 1
    assert parser_service.parse("excluir 2").cancel_index == 2


def test_parser_detects_cancel_reminder_by_natural_query_variations():
    assert parser_service.parse("cancela o remedio").cancel_query == "remedio"
    assert parser_service.parse("apaga a consulta").cancel_query == "consulta"
    assert parser_service.parse("remove conta de luz").cancel_query == "conta de luz"
    assert parser_service.parse("nao precisa mais me lembrar do remedio").cancel_query == "remedio"


def test_parser_extracts_selection_index_variations():
    assert parser_service.extract_selection_index("1") == 1
    assert parser_service.extract_selection_index("o 1") == 1
    assert parser_service.extract_selection_index("numero 1") == 1
    assert parser_service.extract_selection_index("número 1") == 1
    assert parser_service.extract_selection_index("primeiro") == 1
    assert parser_service.extract_selection_index("segundo") == 2
    assert parser_service.extract_selection_index("terceiro") == 3
