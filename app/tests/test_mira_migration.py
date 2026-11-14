import sqlite3
from pathlib import Path

import pytest

from app.tests.test_delivery_preparation_schema_migration import (
    CURRENT_HEAD,
    connect,
    run_alembic,
    table_columns,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REVISION_0021 = "0021_business_agent_foundation"
REVISION_0022 = "0022_mira_foundation"
REVISION_0023 = "0023_ids_never_reused"
REVISION_0024 = "0024_mira_brain_v2"
REVISION_0025 = "0025_mira_ai_evolution"
REVISION_0026 = "0026_workspace_spend"
REVISION_0027 = "0027_whatsapp_test_number"
REVISION_0028 = "0028_whatsapp_retry_and_marks"
NOW = "2026-11-08 12:00:00"
MIRA_TABLES = {"carousels", "agent_notices", "agent_activity"}
MIRA_INDEXES = {"ix_carousels_workspace_id", "ix_agent_notices_workspace_id", "ix_agent_activity_workspace_created"}
MIRA_CONSTRAINTS = {
    "ck_accounts_plan",
    "ck_carousels_goal",
    "ck_carousels_style",
    "ck_agent_notices_severity",
    "uq_agent_notices_workspace_dedupe_key",
    "ck_agent_activity_actor",
}


def tables(connection: sqlite3.Connection) -> set[str]:
    return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def indexes(connection: sqlite3.Connection) -> set[str]:
    return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}


def insert_studio_account(connection: sqlite3.Connection) -> None:
    connection.execute(
        "INSERT INTO workspaces (id, name, type, created_at, updated_at) VALUES (1, 'Clínica', 'business', ?, ?)",
        (NOW, NOW),
    )
    connection.execute(
        """
        INSERT INTO accounts (id, workspace_id, name, email, password_hash, plan, created_at, updated_at)
        VALUES (1, 1, 'Luiz', 'luiz@example.com', 'hash', 'studio', ?, ?)
        """,
        (NOW, NOW),
    )
    connection.execute(
        "INSERT INTO account_sessions (account_id, token_hash, created_at, expires_at) VALUES (1, 'token', ?, ?)",
        (NOW, NOW),
    )
    connection.commit()


def test_head_creates_mira_schema_with_named_constraints(tmp_path) -> None:
    database_path = tmp_path / "mira.db"
    run_alembic(database_path, "upgrade", "head")

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        assert MIRA_TABLES <= tables(connection)
        assert MIRA_INDEXES | {"ix_accounts_id"} <= indexes(connection)
        assert {"watch_brief", "watch_brief_at"} <= table_columns(connection, "accounts")
        schema = " ".join(row[0] for row in connection.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL"))
        for name in MIRA_CONSTRAINTS | {"uq_accounts_email", "uq_accounts_workspace_id"}:
            assert name in schema

        insert_studio_account(connection)
        with pytest.raises(sqlite3.IntegrityError, match="ck_accounts_plan"):
            connection.execute("UPDATE accounts SET plan = 'gold' WHERE id = 1")
        with pytest.raises(sqlite3.IntegrityError, match="ck_carousels_goal"):
            connection.execute(
                "INSERT INTO carousels VALUES ('c1', 1, 'T', 'Tema', 'viral', 'mira', '', '[]', ?, ?)", (NOW, NOW)
            )
        with pytest.raises(sqlite3.IntegrityError, match="ck_agent_activity_actor"):
            connection.execute(
                "INSERT INTO agent_activity (workspace_id, actor, action, summary, created_at) VALUES (1, 'bot', 'x', 'y', ?)",
                (NOW,),
            )
        notice = (
            "INSERT INTO agent_notices (workspace_id, kind, severity, title, body, dedupe_key, created_at) "
            "VALUES (1, 'welcome', ?, 'Oi', 'Bem-vindo', 'welcome', ?)"
        )
        with pytest.raises(sqlite3.IntegrityError, match="ck_agent_notices_severity"):
            connection.execute(notice, ("urgent", NOW))
        connection.execute(notice, ("info", NOW))
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(notice, ("tip", NOW))


def test_downgrade_moves_studio_to_pro_and_reupgrade_restores_schema(tmp_path) -> None:
    database_path = tmp_path / "mira-cycle.db"
    run_alembic(database_path, "upgrade", "head")
    with connect(database_path) as connection:
        insert_studio_account(connection)
        connection.execute(
            "INSERT INTO carousels VALUES ('c1', 1, 'T', 'Tema', 'sell', 'mira', '', '[]', ?, ?)", (NOW, NOW)
        )
        connection.commit()

    run_alembic(database_path, "downgrade", REVISION_0021)

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0021
        assert not MIRA_TABLES & tables(connection)
        assert not MIRA_INDEXES & indexes(connection)
        assert "ix_accounts_id" in indexes(connection)
        assert not {"watch_brief", "watch_brief_at"} & table_columns(connection, "accounts")
        assert connection.execute("SELECT plan FROM accounts").fetchall() == [("pro",)]
        assert connection.execute("SELECT COUNT(*) FROM account_sessions").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError, match="ck_accounts_plan"):
            connection.execute("UPDATE accounts SET plan = 'studio'")

    run_alembic(database_path, "upgrade", "head")

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        assert MIRA_TABLES <= tables(connection)
        connection.execute("UPDATE accounts SET plan = 'studio'")
        connection.commit()


def test_alembic_check_reports_no_mira_drift(tmp_path) -> None:
    database_path = tmp_path / "mira-check.db"
    run_alembic(database_path, "upgrade", "head")
    result = run_alembic(database_path, "check", check=False)
    combined = f"{result.stdout}\n{result.stderr}"

    assert "No new upgrade operations detected" in combined or "FAILED: New upgrade operations detected" in combined
    assert "('add_table'" not in combined
    for name in MIRA_TABLES | MIRA_INDEXES | MIRA_CONSTRAINTS | {"accounts", "watch_brief"}:
        assert name not in combined


def test_heads_has_a_single_mira_head(tmp_path) -> None:
    heads = run_alembic(tmp_path / "heads.db", "heads")
    assert heads.stdout.count("(head)") == 1
    assert f"{REVISION_0028} (head)" in heads.stdout
    assert CURRENT_HEAD == REVISION_0028

    source = (PROJECT_ROOT / "alembic/versions/0022_mira_foundation.py").read_text(encoding="utf-8")
    assert f'revision = "{REVISION_0022}"' in source
    assert f'down_revision = "{REVISION_0021}"' in source
    source = (PROJECT_ROOT / "alembic/versions/0023_ids_never_reused.py").read_text(encoding="utf-8")
    assert f'revision = "{REVISION_0023}"' in source
    assert f'down_revision = "{REVISION_0022}"' in source
    source = (PROJECT_ROOT / "alembic/versions/0024_mira_brain_v2.py").read_text(encoding="utf-8")
    assert f'revision = "{REVISION_0024}"' in source
    assert f'down_revision = "{REVISION_0023}"' in source
    source = (PROJECT_ROOT / "alembic/versions/0025_mira_ai_evolution.py").read_text(encoding="utf-8")
    assert f'revision = "{REVISION_0025}"' in source
    assert f'down_revision = "{REVISION_0024}"' in source
    source = (PROJECT_ROOT / "alembic/versions/0026_workspace_spend.py").read_text(encoding="utf-8")
    assert f'revision = "{REVISION_0026}"' in source
    assert f'down_revision = "{REVISION_0025}"' in source
    source = (PROJECT_ROOT / "alembic/versions/0027_whatsapp_test_number.py").read_text(encoding="utf-8")
    assert f'revision = "{REVISION_0027}"' in source
    assert f'down_revision = "{REVISION_0026}"' in source
    source = (PROJECT_ROOT / "alembic/versions/0028_whatsapp_retry_and_marks.py").read_text(encoding="utf-8")
    assert f'revision = "{REVISION_0028}"' in source
    assert f'down_revision = "{REVISION_0027}"' in source


# ---------- 0023: ids de empresa e de conta nunca se repetem ----------

def table_sql(connection: sqlite3.Connection, name: str) -> str:
    return connection.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone()[0]


def insert_company(connection: sqlite3.Connection, number: int) -> None:
    connection.execute(
        "INSERT INTO workspaces (id, name, type, created_at, updated_at) VALUES (?, 'Empresa', 'business', ?, ?)",
        (number, NOW, NOW),
    )
    connection.execute(
        """
        INSERT INTO accounts (id, workspace_id, name, email, password_hash, plan, created_at, updated_at)
        VALUES (?, ?, 'Dono', ?, 'hash', 'free', ?, ?)
        """,
        (number, number, f"dono{number}@example.com", NOW, NOW),
    )


def test_0023_keeps_the_data_and_never_reuses_a_deleted_id(tmp_path) -> None:
    database_path = tmp_path / "ids.db"
    run_alembic(database_path, "upgrade", REVISION_0022)
    with connect(database_path) as connection:
        for number in (1, 2, 3):
            insert_company(connection, number)
        connection.execute(
            "INSERT INTO account_sessions (account_id, token_hash, created_at, expires_at) VALUES (3, 'token', ?, ?)",
            (NOW, NOW),
        )
        connection.commit()

    run_alembic(database_path, "upgrade", REVISION_0023)

    with connect(database_path) as connection:
        for name in ("workspaces", "accounts"):
            assert "AUTOINCREMENT" in table_sql(connection, name)
        schema = " ".join(row[0] for row in connection.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL"))
        for name in ("ck_workspaces_type", "ck_accounts_plan", "uq_accounts_email", "uq_accounts_workspace_id"):
            assert name in schema
        assert {"ix_workspaces_id", "ix_accounts_id"} <= indexes(connection)
        assert connection.execute("SELECT id, email FROM accounts ORDER BY id").fetchall() == [
            (1, "dono1@example.com"), (2, "dono2@example.com"), (3, "dono3@example.com")
        ]
        assert connection.execute("SELECT COUNT(*) FROM account_sessions").fetchone()[0] == 1
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

        # A empresa com o maior id sai; o próximo cadastro não recebe o id dela.
        connection.execute("DELETE FROM account_sessions")
        connection.execute("DELETE FROM accounts WHERE id = 3")
        connection.execute("DELETE FROM workspaces WHERE id = 3")
        workspace = connection.execute(
            "INSERT INTO workspaces (name, type, created_at, updated_at) VALUES ('Nova', 'business', ?, ?)", (NOW, NOW)
        ).lastrowid
        account = connection.execute(
            """
            INSERT INTO accounts (workspace_id, name, email, password_hash, plan, created_at, updated_at)
            VALUES (?, 'Nova', 'nova@example.com', 'hash', 'free', ?, ?)
            """,
            (workspace, NOW, NOW),
        ).lastrowid
        assert (workspace, account) == (4, 4)
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            connection.execute(
                """
                INSERT INTO accounts (workspace_id, name, email, password_hash, plan, created_at, updated_at)
                VALUES (999, 'X', 'x@example.com', 'hash', 'free', ?, ?)
                """,
                (NOW, NOW),
            )
        connection.commit()

    run_alembic(database_path, "downgrade", REVISION_0022)

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0022
        for name in ("workspaces", "accounts"):
            assert "AUTOINCREMENT" not in table_sql(connection, name)
        assert connection.execute("SELECT id FROM workspaces ORDER BY id").fetchall() == [(1,), (2,), (4,)]
        assert "ck_accounts_plan" in table_sql(connection, "accounts")

    run_alembic(database_path, "upgrade", "head")
    with connect(database_path) as connection:
        assert "AUTOINCREMENT" in table_sql(connection, "workspaces")
        assert connection.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 3


def test_models_create_the_same_never_reused_ids(tmp_path) -> None:
    from app.core.database import Base, build_engine

    engine = build_engine(f"sqlite:///{tmp_path / 'modelos.db'}")
    try:
        Base.metadata.create_all(bind=engine)
        with engine.connect() as connection:
            for name in ("workspaces", "accounts"):
                sql = connection.exec_driver_sql(
                    "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
                ).scalar()
                assert "AUTOINCREMENT" in sql
    finally:
        engine.dispose()
