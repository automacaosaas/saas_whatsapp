"""O robô de lembretes antigo ('due-reminders' → process_due_reminders → whatsapp_service) manda pelo mesmo número
da Meta sem nenhuma aprovação do dono. Ele só entra no agendador com LEGACY_REMINDER_BOT_ENABLED=true; desligado (o
padrão), nada sai sozinho, mesmo com o envio real ligado."""

from app.core.config import Settings, settings
from app.services.scheduler_service import SchedulerService


def test_the_flag_is_off_by_default(monkeypatch) -> None:
    monkeypatch.delenv("LEGACY_REMINDER_BOT_ENABLED", raising=False)
    assert Settings(_env_file=None).legacy_reminder_bot_enabled is False
    monkeypatch.setenv("LEGACY_REMINDER_BOT_ENABLED", "true")
    assert Settings(_env_file=None).legacy_reminder_bot_enabled is True


def test_flag_off_registers_no_reminder_job(session_factory, monkeypatch) -> None:
    monkeypatch.setattr(settings, "legacy_reminder_bot_enabled", False)
    monkeypatch.setattr(settings, "whatsapp_mock_mode", False)  # nem com o envio real ligado
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", True)
    service = SchedulerService(session_factory=session_factory)
    service.start()
    try:
        assert service.scheduler.get_job("due-reminders") is None
        assert service.scheduler.get_job("mira-watch") is not None  # o resto do agendador continua
    finally:
        service.shutdown()


def test_flag_on_registers_the_reminder_job(session_factory, monkeypatch) -> None:
    monkeypatch.setattr(settings, "legacy_reminder_bot_enabled", True)
    service = SchedulerService(session_factory=session_factory)
    service.start()
    try:
        job = service.scheduler.get_job("due-reminders")
        assert job is not None and job.func == service.process_due_reminders
    finally:
        service.shutdown()


def test_process_due_reminders_stays_callable_with_the_flag_off(session_factory, monkeypatch) -> None:
    monkeypatch.setattr(settings, "legacy_reminder_bot_enabled", False)
    assert SchedulerService(session_factory=session_factory).process_due_reminders() == 0
