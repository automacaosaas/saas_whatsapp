"""Fundação da Fase 1 (F1.0): variáveis de ambiente, rotas novas registradas, tarefas novas da IA e modelos."""

import importlib
from pathlib import Path

import pytest
from pydantic import ValidationError

import app.models as models
from app.core.config import PROJECT_ROOT, Settings
from app.services.business import ai_router

ROOT = Path(__file__).resolve().parents[2]
NEW_ROUTERS = {
    "mira": "mira",
    "reminders": "lembretes",
    "documents": "documentos",
    "voice": "voz",
    "usage": "uso",
    "company": "empresa",
}
NEW_VARIABLES = (
    "APP_RELEASE",
    "STT_PROVIDER",
    "DEEPGRAM_API_KEY",
    "DEEPGRAM_MODEL",
    "VOICE_MAX_SECONDS",
    "VOICE_MAX_BYTES",
    "FILES_DIR",
    "DOCUMENT_MAX_BYTES",
    "DOCUMENT_MAX_PAGES",
)


def test_phase1_settings_defaults() -> None:
    defaults = Settings(_env_file=None)
    assert (defaults.stt_provider, defaults.deepgram_api_key, defaults.deepgram_model) == ("deepgram", "", "nova-3")
    assert (defaults.voice_max_seconds, defaults.voice_max_bytes) == (60, 3_000_000)
    assert (defaults.document_max_bytes, defaults.document_max_pages) == (10_000_000, 10)
    assert defaults.files_dir == "data/files" and defaults.files_path == PROJECT_ROOT / "data" / "files"
    assert defaults.app_release == "" and defaults.whatsapp_api_version == "v26.0"
    assert defaults.voice_enabled is False  # sem a chave, o microfone não aparece


def test_phase1_settings_read_the_environment(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("DEEPGRAM_API_KEY", "dg-test")
    monkeypatch.setenv("VOICE_MAX_SECONDS", "30")
    monkeypatch.setenv("FILES_DIR", str(tmp_path))
    monkeypatch.setenv("APP_RELEASE", "2026.11.08")
    loaded = Settings(_env_file=None)
    assert loaded.voice_enabled is True and loaded.voice_max_seconds == 30
    assert loaded.files_path == tmp_path and loaded.app_release == "2026.11.08"
    monkeypatch.setenv("STT_PROVIDER", "web-speech")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_env_example_lists_every_new_variable() -> None:
    names = {line.split("=", 1)[0] for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines() if "=" in line}
    assert set(NEW_VARIABLES) <= names
    assert "WHATSAPP_API_VERSION=v26.0" in (ROOT / ".env.example").read_text(encoding="utf-8")


def test_files_dir_is_ignored_by_git() -> None:
    assert "/data/files/" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()


@pytest.mark.parametrize(("module", "tag"), NEW_ROUTERS.items())
def test_new_router_modules_are_registered(module: str, tag: str) -> None:
    router = importlib.import_module(f"app.api.{module}").router
    assert router.prefix == "/api" and router.tags == [tag]
    main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    assert f"from app.api.{module} import router as {module}_router" in main
    assert f"app.include_router({module}_router)" in main


def test_new_ai_tasks_are_in_the_task_table() -> None:
    assert ai_router.TASK_TIERS["doc_extract"] == "fast"
    assert ai_router.TASK_TIERS["carousel_premium"] == "creative"
    assert ai_router.route("doc_extract").model == "claude-haiku-5-5"
    assert ai_router.route("carousel_premium").model == "claude-fable-5-1"
    assert ai_router.route("carousel_premium").label == "Criação"


def test_new_models_are_exported() -> None:
    for name in (
        "AIUsage", "AccessLog", "BrainGap", "BrainSnapshot", "Document", "MiraAction", "MiraSignal", "OwnerReminder",
        "UsageCounter",
    ):
        assert name in models.__all__ and hasattr(models, name)


def test_ai_usage_has_no_content_columns() -> None:
    columns = {column.name for column in models.AIUsage.__table__.columns}
    assert not columns & {"text", "content", "prompt", "messages", "response", "output", "input", "system"}
    assert {"cost_micro_usd", "cache_read_tokens", "cache_write_5m_tokens", "cache_write_1h_tokens", "outcome"} <= columns


def test_access_logs_have_no_foreign_key_to_the_account() -> None:
    assert not models.AccessLog.__table__.foreign_keys
