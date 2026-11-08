import sqlite3
from pathlib import Path

import pytest

from app.tests.test_delivery_preparation_schema_migration import connect, run_alembic, table_columns
from app.tests.test_delivery_preparation_snapshot_schema_migration import table_sql
from app.tests.test_template_rendering_provider_component_schema_migration import (
    REVISION_0017,
    database_at_0016,
    legacy_snapshot,
)


REVISION_0018 = "0018_send_time_dispatch_claim_decision_schema_foundation"
REVISION_0019 = "0019_inbound_event_message_schema_foundation"
REVISION_0020 = "0020_inbound_processing_claim_schema_foundation"
CURRENT_HEAD = "0021_business_agent_foundation"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ATTEMPT_TABLE = "outbound_dispatch_attempts"


def database_at_0017(database_path) -> None:
    database_at_0016(database_path)
    run_alembic(database_path, "upgrade", REVISION_0017)


def insert_attempt(
    connection: sqlite3.Connection,
    *,
    attempt_id: str = "a" * 36,
    request_id: str = "request-a",
    token: str = "b" * 36,
    claim_status: str = "active",
    outbound_message_id: int = 1,
    workspace_id: int = 1,
) -> None:
    ended_at = None if claim_status == "active" else "2030-01-01 00:01:00+00:00"
    end_reason = None if claim_status == "active" else "revalidation_blocked"
    connection.execute(
        """
        INSERT INTO outbound_dispatch_attempts (
            workspace_id, outbound_message_id, attempt_id, provider_request_id,
            dispatch_owner, dispatch_token, dispatch_locked_at,
            dispatch_lock_expires_at, claim_status, claim_ended_at,
            claim_end_reason, provider_outcome, created_at, updated_at
        ) VALUES (?, ?, ?, ?, 'worker-a', ?, '2030-01-01 00:00:00+00:00',
                  '2030-01-01 00:05:00+00:00', ?, ?, ?, 'not_started',
                  '2030-01-01 00:00:00+00:00', '2030-01-01 00:00:00+00:00')
        """,
        (
            workspace_id,
            outbound_message_id,
            attempt_id,
            request_id,
            token,
            claim_status,
            ended_at,
            end_reason,
        ),
    )


def test_clean_database_migrates_to_single_current_head(tmp_path):
    database_path = tmp_path / "clean-dispatch.db"
    run_alembic(database_path, "upgrade", "head")

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        assert ATTEMPT_TABLE in {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert {
            "attempt_id",
            "dispatch_token",
            "revalidation_decision",
            "provider_outcome",
        } <= table_columns(connection, ATTEMPT_TABLE)

    heads = run_alembic(database_path, "heads")
    assert heads.stdout.count("(head)") == 1
    assert f"{CURRENT_HEAD} (head)" in heads.stdout


def test_upgrade_from_0017_preserves_legacy_outbox_without_semantic_backfill(tmp_path):
    database_path = tmp_path / "legacy-dispatch.db"
    database_at_0017(database_path)
    with connect(database_path) as connection:
        before = legacy_snapshot(connection)

    run_alembic(database_path, "upgrade", REVISION_0018)

    with connect(database_path) as connection:
        assert legacy_snapshot(connection) == before
        assert connection.execute("SELECT COUNT(*) FROM outbound_dispatch_attempts").fetchone()[0] == 0
        assert connection.execute("SELECT attempt_count FROM outbound_messages ORDER BY id").fetchall() == [
            (0,),
            (0,),
        ]


def test_0018_constraints_and_partial_unresolved_index_are_enforced(tmp_path):
    database_path = tmp_path / "constraints-dispatch.db"
    database_at_0017(database_path)
    run_alembic(database_path, "upgrade", REVISION_0018)

    with connect(database_path) as connection:
        attempt_sql = table_sql(connection, ATTEMPT_TABLE)
        outbound_sql = table_sql(connection, "outbound_messages")
        for name in (
            "ck_outbound_dispatch_attempts_lease_window",
            "ck_outbound_dispatch_attempts_claim_end_bundle",
            "ck_outbound_dispatch_attempts_revalidation_bundle",
            "ck_outbound_dispatch_attempts_provider_outcome_bundle",
            "ck_outbound_dispatch_attempts_provider_requires_passed",
            "ck_outbound_dispatch_attempts_release_resolved",
            "ck_outbound_dispatch_attempts_lost_unresolved",
            "fk_dispatch_attempts_workspace_outbound",
        ):
            assert name in attempt_sql
        assert "uq_outbound_messages_workspace_id_id" in outbound_sql

        index_sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'index' AND "
            "name = 'uq_dispatch_attempts_unresolved_outbound'"
        ).fetchone()[0]
        assert "WHERE claim_status IN ('active', 'lost')" in index_sql

        insert_attempt(connection)
        connection.commit()
        with pytest.raises(sqlite3.IntegrityError):
            insert_attempt(
                connection,
                attempt_id="c" * 36,
                request_id="request-b",
                token="d" * 36,
            )
        connection.rollback()


def test_released_attempt_allows_new_claim_but_unknown_cannot_be_released(tmp_path):
    database_path = tmp_path / "release-dispatch.db"
    database_at_0017(database_path)
    run_alembic(database_path, "upgrade", REVISION_0018)

    with connect(database_path) as connection:
        insert_attempt(connection, claim_status="released")
        insert_attempt(
            connection,
            attempt_id="c" * 36,
            request_id="request-b",
            token="d" * 36,
        )
        connection.commit()

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                UPDATE outbound_dispatch_attempts
                SET claim_status = 'released',
                    claim_ended_at = '2030-01-01 00:02:00+00:00',
                    claim_end_reason = 'retry_requested',
                    revalidation_decision = 'passed',
                    revalidation_primary_reason = 'all_checks_passed',
                    revalidation_reason_codes = '["all_checks_passed"]',
                    revalidation_evaluated_at = '2030-01-01 00:00:30+00:00',
                    revalidation_valid_until = '2030-01-01 00:03:00+00:00',
                    revalidation_retryable = 0,
                    provider_outcome = 'unknown',
                    provider_invoked_at = '2030-01-01 00:01:00+00:00',
                    provider_outcome_recorded_at = '2030-01-01 00:02:00+00:00',
                    provider_reason_code = 'connection_lost'
                WHERE attempt_id = ?
                """,
                ("c" * 36,),
            )
        connection.rollback()


def test_cross_workspace_attempt_is_rejected_by_composite_foreign_key(tmp_path):
    database_path = tmp_path / "tenant-dispatch.db"
    database_at_0017(database_path)
    run_alembic(database_path, "upgrade", REVISION_0018)

    with connect(database_path) as connection:
        connection.execute(
            "INSERT INTO workspaces (id, name, type, created_at, updated_at) "
            "VALUES (2, 'Other', 'personal', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
        with pytest.raises(sqlite3.IntegrityError):
            insert_attempt(connection, workspace_id=2)
        connection.rollback()


def test_0017_0018_downgrade_reupgrade_cycle_preserves_legacy_data(tmp_path):
    database_path = tmp_path / "cycle-dispatch.db"
    database_at_0017(database_path)
    with connect(database_path) as connection:
        before = legacy_snapshot(connection)

    run_alembic(database_path, "upgrade", REVISION_0018)
    run_alembic(database_path, "downgrade", REVISION_0017)

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0017
        assert legacy_snapshot(connection) == before
        assert ATTEMPT_TABLE not in {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert "uq_outbound_messages_workspace_id_id" not in table_sql(
            connection,
            "outbound_messages",
        )

    run_alembic(database_path, "upgrade", REVISION_0018)
    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0018
        assert legacy_snapshot(connection) == before


def test_0018_migration_has_no_semantic_backfill_or_server_defaults():
    source = (
        PROJECT_ROOT
        / "alembic/versions/0018_send_time_dispatch_claim_decision_schema_foundation.py"
    ).read_text(encoding="utf-8")
    lowered = source.lower()

    assert 'revision = "0018_send_time_dispatch_claim_decision_schema_foundation"' in source
    assert 'down_revision = "0017_template_rendering_provider_component_schema_foundation"' in source
    assert "op.execute" not in source
    assert " update " not in f" {lowered.replace(chr(10), ' ')} "
    assert "server_default" not in source
    assert "default=" not in source
    assert "postgresql://" not in lowered
