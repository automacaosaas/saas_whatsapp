import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
REVISION_0014 = "0014_channel_policy_rule_foundation"
REVISION_0015 = "0015_delivery_preparation_schema_foundation"
REVISION_0016 = "0016_delivery_preparation_snapshot_schema_foundation"
REVISION_0017 = "0017_template_rendering_provider_component_schema_foundation"
REVISION_0018 = "0018_send_time_dispatch_claim_decision_schema_foundation"
REVISION_0019 = "0019_inbound_event_message_schema_foundation"
REVISION_0020 = "0020_inbound_processing_claim_schema_foundation"
CURRENT_HEAD = "0021_business_agent_foundation"
NOW = "2026-07-14 12:00:00"


def run_alembic(database_path: Path, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["DATABASE_URL"] = f"sqlite:///{database_path.resolve().as_posix()}"
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *arguments],
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    if check and result.returncode != 0:
        pytest.fail(f"Alembic command failed: {' '.join(arguments)}\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
    return result


def connect(database_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path)
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def insert_0014_graph(connection: sqlite3.Connection) -> None:
    connection.execute(
        "INSERT INTO workspaces (id, name, type, created_at, updated_at) VALUES (1, 'Workspace', 'personal', ?, ?)",
        (NOW, NOW),
    )
    connection.execute(
        """
        INSERT INTO users (id, whatsapp_id, phone_number, name, timezone, created_at, updated_at)
        VALUES (1, '5511999999999', '5511999999999', 'Maria', 'America/Sao_Paulo', ?, ?)
        """,
        (NOW, NOW),
    )
    connection.execute(
        """
        INSERT INTO events (
            id, workspace_id, type, status, title, starts_at, created_at, updated_at
        ) VALUES (1, 1, 'appointment', 'scheduled', 'Consulta', ?, ?, ?)
        """,
        (NOW, NOW, NOW),
    )
    connection.execute(
        """
        INSERT INTO notification_recipients (
            id, workspace_id, event_id, role, channel, destination, status,
            requires_response, response_status, created_at, updated_at
        ) VALUES (
            1, 1, 1, 'patient', 'whatsapp', '+15550001111', 'active',
            1, 'awaiting_response', ?, ?
        )
        """,
        (NOW, NOW),
    )
    connection.execute(
        """
        INSERT INTO reminder_rules (
            id, workspace_id, event_id, notification_recipient_id, type, status,
            channel, max_attempts, created_at, updated_at
        ) VALUES (1, 1, 1, 1, 'before_event', 'active', 'whatsapp', 3, ?, ?)
        """,
        (NOW, NOW),
    )
    connection.executemany(
        """
        INSERT INTO outbound_messages (
            id, user_id, reminder_id, phone_number, channel, message_type, body,
            status, attempt_count, max_attempts, next_attempt_at, idempotency_key,
            created_at, updated_at
        ) VALUES (?, 1, NULL, '5511999999999', 'whatsapp', 'text', ?, 'pending', 0, 3, ?, ?, ?, ?)
        """,
        [
            (1, "Linked legacy outbox", NOW, "legacy:linked", NOW, NOW),
            (2, "Unlinked legacy outbox", NOW, "legacy:unlinked", NOW, NOW),
        ],
    )
    connection.executemany(
        """
        INSERT INTO reminder_jobs (
            id, workspace_id, event_id, notification_recipient_id, reminder_rule_id,
            status, channel, scheduled_for, attempt_count, max_attempts,
            outbound_message_id, idempotency_key, created_at, updated_at
        ) VALUES (?, 1, 1, 1, 1, 'pending', 'whatsapp', ?, ?, NULL, ?, ?, ?, ?)
        """,
        [
            (1, NOW, 1, 1, "job:linked", NOW, NOW),
            (2, NOW, None, None, "job:unlinked", NOW, NOW),
        ],
    )
    connection.commit()


def table_columns(connection: sqlite3.Connection, table_name: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA table_info({table_name})")}


def test_clean_database_migrates_from_base_to_single_current_head(tmp_path):
    database_path = tmp_path / "clean.db"

    run_alembic(database_path, "upgrade", "head")

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        assert {"environment", "lock_expires_at", "lock_token"}.issubset(
            table_columns(connection, "reminder_jobs")
        )
        assert {
            "workspace_id",
            "reminder_job_id",
            "destination",
            "environment",
            "purpose",
            "provider",
            "provider_account_reference",
            "provider_route_key",
            "eligibility_evaluated_at",
        }.issubset(table_columns(connection, "outbound_messages"))

    heads = run_alembic(database_path, "heads")
    assert f"{CURRENT_HEAD} (head)" in heads.stdout


def test_upgrade_from_0014_backfills_only_deterministic_legacy_values(tmp_path):
    database_path = tmp_path / "upgrade.db"
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)

    run_alembic(database_path, "upgrade", REVISION_0015)

    with connect(database_path) as connection:
        linked_outbox = connection.execute(
            """
            SELECT workspace_id, reminder_job_id, destination, environment, provider
            FROM outbound_messages WHERE id = 1
            """
        ).fetchone()
        unlinked_outbox = connection.execute(
            """
            SELECT workspace_id, reminder_job_id, destination
            FROM outbound_messages WHERE id = 2
            """
        ).fetchone()
        jobs = connection.execute(
            "SELECT id, attempt_count, max_attempts, environment, outbound_message_id FROM reminder_jobs ORDER BY id"
        ).fetchall()

        assert linked_outbox == (1, 1, "5511999999999", None, None)
        assert unlinked_outbox == (None, None, "5511999999999")
        assert jobs == [
            (1, 1, 3, None, 1),
            (2, 0, 3, None, None),
        ]
        assert connection.execute("SELECT COUNT(*) FROM outbound_messages").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM reminder_jobs").fetchone()[0] == 2


def test_upgrade_downgrade_reupgrade_preserves_legacy_rows_and_link(tmp_path):
    database_path = tmp_path / "cycle.db"
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)

    run_alembic(database_path, "upgrade", REVISION_0015)
    run_alembic(database_path, "downgrade", REVISION_0014)

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0014
        assert "reminder_job_id" not in table_columns(connection, "outbound_messages")
        assert "environment" not in table_columns(connection, "reminder_jobs")
        assert connection.execute("SELECT outbound_message_id FROM reminder_jobs WHERE id = 1").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM outbound_messages").fetchone()[0] == 2

    run_alembic(database_path, "upgrade", REVISION_0015)

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0015
        assert connection.execute(
            "SELECT workspace_id, reminder_job_id FROM outbound_messages WHERE id = 1"
        ).fetchone() == (1, 1)


def test_upgrade_fails_closed_when_two_jobs_reference_the_same_outbox(tmp_path):
    database_path = tmp_path / "duplicate-link.db"
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)
        connection.execute(
            "UPDATE reminder_jobs SET outbound_message_id = 1, attempt_count = 1 WHERE id = 2"
        )
        connection.commit()

    result = run_alembic(database_path, "upgrade", REVISION_0015, check=False)

    assert result.returncode != 0
    assert "more than one reminder job references the same outbound message" in result.stderr
    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0014
        assert "reminder_job_id" not in table_columns(connection, "outbound_messages")


def test_upgrade_fails_closed_for_missing_outbox_or_partial_legacy_lock(tmp_path):
    missing_database = tmp_path / "missing-outbox.db"
    run_alembic(missing_database, "upgrade", REVISION_0014)
    with connect(missing_database) as connection:
        connection.execute("PRAGMA foreign_keys=OFF")
        insert_0014_graph(connection)
        connection.execute(
            "UPDATE reminder_jobs SET outbound_message_id = 999, attempt_count = 1 WHERE id = 1"
        )
        connection.commit()
    missing_result = run_alembic(missing_database, "upgrade", REVISION_0015, check=False)

    assert missing_result.returncode != 0
    assert "references a missing outbound message" in missing_result.stderr

    lock_database = tmp_path / "partial-lock.db"
    run_alembic(lock_database, "upgrade", REVISION_0014)
    with connect(lock_database) as connection:
        insert_0014_graph(connection)
        connection.execute("UPDATE reminder_jobs SET locked_at = ?, locked_by = NULL WHERE id = 2", (NOW,))
        connection.commit()
    lock_result = run_alembic(lock_database, "upgrade", REVISION_0015, check=False)

    assert lock_result.returncode != 0
    assert "legacy lock metadata is partial or blank" in lock_result.stderr


def test_downgrade_fails_closed_when_new_domain_outbox_cannot_fit_legacy_schema(tmp_path):
    database_path = tmp_path / "unsafe-downgrade.db"
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)
    run_alembic(database_path, "upgrade", REVISION_0015)
    with connect(database_path) as connection:
        connection.execute(
            """
            UPDATE outbound_messages
            SET user_id = NULL, phone_number = NULL
            WHERE id = 1
            """
        )
        connection.commit()

    result = run_alembic(database_path, "downgrade", REVISION_0014, check=False)

    assert result.returncode != 0
    assert "lacks legacy user_id or phone_number" in result.stderr
    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0015


def test_migration_revision_scope_is_explicit_and_does_not_enable_runtime():
    migration_path = PROJECT_ROOT / "alembic/versions/0015_delivery_preparation_schema_foundation.py"
    source = migration_path.read_text(encoding="utf-8")

    assert 'revision = "0015_delivery_preparation_schema_foundation"' in source
    assert 'down_revision = "0014_channel_policy_rule_foundation"' in source
    assert "fk_outbound_messages_workspace_reminder_job" in source
    assert "uq_outbound_messages_reminder_job_id" in source
    assert "WHATSAPP_REAL_SEND_ENABLED" not in source
    assert "WhatsAppService" not in source
    assert "DeliveryGuard" not in source
    assert "prepare_delivery" not in source
