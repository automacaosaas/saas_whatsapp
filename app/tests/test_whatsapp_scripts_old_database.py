"""Os scripts da equipe do WhatsApp (whatsapp_bind_test_number.py e whatsapp_usage.py) num banco que parou na 0026,
antes das tabelas do WhatsApp: uma linha em português pedindo o `alembic upgrade head` e o código de saída 2, sem
traceback, sem segredo e sem gravar nada."""

import shutil
import sqlite3
from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.services.whatsapp import accounts
from app.tests.test_delivery_preparation_schema_migration import run_alembic
from app.tests.test_whatsapp_accounts import _no_secrets, _run_script
from app.tests.test_whatsapp_meter import _load_usage_script

REVISION_0026 = "0026_workspace_spend"
NOW = "2026-11-13 12:00:00"
MESSAGE = "O banco ainda não está na versão mais nova. Rode: .\\.venv\\Scripts\\python.exe -m alembic upgrade head"


@pytest.fixture(scope="module")
def database_0026(tmp_path_factory) -> Path:
    """Um banco migrado só até a 0026, com uma empresa e o dono dela (feito uma vez; cada teste usa uma cópia)."""
    path = tmp_path_factory.mktemp("banco_0026") / "old0026.db"
    run_alembic(path, "upgrade", REVISION_0026)
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            "INSERT INTO workspaces (id, name, type, created_at, updated_at) VALUES (1, 'Pizzaria Aurora', 'business', ?, ?)",
            (NOW, NOW),
        )
        connection.execute(
            "INSERT INTO accounts (workspace_id, name, email, password_hash, plan, created_at, updated_at) "
            "VALUES (1, 'Dona', 'dona@example.com', 'x', 'pro', ?, ?)",
            (NOW, NOW),
        )
        connection.commit()
    finally:
        connection.close()
    return path


@pytest.fixture()
def old_db(database_0026, tmp_path) -> Path:
    copy = tmp_path / "old0026.db"
    shutil.copy(database_0026, copy)
    return copy


def _tables(path: Path) -> set[str]:
    connection = sqlite3.connect(path)
    try:
        return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        connection.close()


def test_the_scratch_database_really_stops_at_0026(old_db) -> None:
    assert "workspaces" in _tables(old_db)
    assert "whatsapp_accounts" not in _tables(old_db) and "message_usage_daily" not in _tables(old_db)


def test_usage_script_asks_for_alembic(old_db, capsys) -> None:
    script = _load_usage_script()
    url = f"sqlite:///{old_db.as_posix()}"
    code = script.main(["--workspace-id", "1", "--month", "2026-11", "--database-url", url])
    captured = capsys.readouterr()
    assert code == 2
    assert captured.err.strip() == MESSAGE
    assert captured.out == ""


@pytest.mark.parametrize(
    "arguments",
    [("--list",), ("--workspace-id", "1"), ("--workspace-id", "1", "--dry-run"), ("--workspace-id", "1", "--unbind")],
)
def test_bind_script_asks_for_alembic(old_db, arguments) -> None:
    result = _run_script(old_db, *arguments)
    assert result.returncode == 2, result.stderr
    assert result.stderr.strip() == MESSAGE
    assert "Traceback" not in result.stdout + result.stderr
    _no_secrets(result)
    assert "whatsapp_accounts" not in _tables(old_db)  # nada foi criado nem gravado


def _error(kind, original: Exception):
    return kind("SELECT 1", {}, original)


class _PgError(Exception):
    def __init__(self, sqlstate: str) -> None:
        super().__init__("erro do PostgreSQL")
        self.sqlstate = sqlstate


@pytest.mark.parametrize(
    ("error", "behind"),
    [
        (_error(OperationalError, Exception("no such table: whatsapp_accounts")), True),
        (_error(OperationalError, Exception("no such column: customer_messages.phone_number_id")), True),
        (_error(ProgrammingError, _PgError("42P01")), True),
        (_error(ProgrammingError, _PgError("42703")), True),
        (_error(OperationalError, Exception("database is locked")), False),
        (_error(ProgrammingError, _PgError("42601")), False),
        (ValueError("no such table"), False),
    ],
)
def test_only_a_missing_table_or_column_counts_as_an_old_database(error, behind) -> None:
    assert accounts.database_behind(error) is behind
