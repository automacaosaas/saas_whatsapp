import sqlite3
from pathlib import Path

import pytest

from app.tests.test_delivery_preparation_schema_migration import (
    REVISION_0014,
    REVISION_0015,
    connect,
    insert_0014_graph,
    run_alembic,
    table_columns,
)
from app.tests.test_delivery_preparation_snapshot_schema_migration import (
    REVISION_0016,
    insert_template,
    table_sql,
)


REVISION_0017 = "0017_template_rendering_provider_component_schema_foundation"
REVISION_0018 = "0018_send_time_dispatch_claim_decision_schema_foundation"
REVISION_0019 = "0019_inbound_event_message_schema_foundation"
REVISION_0020 = "0020_inbound_processing_claim_schema_foundation"
CURRENT_HEAD = "0021_business_agent_foundation"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
NEW_COLUMNS = {
    "message_templates": {"rendering_version"},
    "notification_recipients": {"destination_normalization_version"},
    "outbound_messages": {
        "recipient_role",
        "destination_normalization_version",
        "provider_template_id",
        "rendering_version",
        "rendered_components_fingerprint",
    },
}


def database_at_0016(database_path):
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)
    run_alembic(database_path, "upgrade", REVISION_0015)
    with connect(database_path) as connection:
        insert_template(connection)
    run_alembic(database_path, "upgrade", REVISION_0016)


def legacy_snapshot(connection: sqlite3.Connection) -> dict[str, list[tuple]]:
    return {
        "templates": connection.execute(
            "SELECT id, workspace_id, template_key, provider_template_id, language, version, "
            "content_fingerprint FROM message_templates ORDER BY id"
        ).fetchall(),
        "recipients": connection.execute(
            "SELECT id, workspace_id, event_id, role, channel, destination, status FROM "
            "notification_recipients ORDER BY id"
        ).fetchall(),
        "outbound": connection.execute(
            "SELECT id, workspace_id, reminder_job_id, destination, channel, message_type, body, "
            "status, attempt_count, max_attempts, idempotency_key FROM outbound_messages ORDER BY id"
        ).fetchall(),
    }


def test_clean_database_latest_head_preserves_0017_foundation(tmp_path):
    database_path = tmp_path / "clean-rendering.db"
    run_alembic(database_path, "upgrade", "head")

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_HEAD
        for table_name, columns in NEW_COLUMNS.items():
            assert columns <= table_columns(connection, table_name)

    heads = run_alembic(database_path, "heads")
    assert heads.stdout.count("(head)") == 1
    assert f"{CURRENT_HEAD} (head)" in heads.stdout


def test_upgrade_from_0016_preserves_legacy_rows_and_leaves_new_columns_null(tmp_path):
    database_path = tmp_path / "legacy-rendering.db"
    database_at_0016(database_path)
    with connect(database_path) as connection:
        before = legacy_snapshot(connection)

    run_alembic(database_path, "upgrade", REVISION_0017)

    with connect(database_path) as connection:
        assert legacy_snapshot(connection) == before
        assert connection.execute(
            "SELECT rendering_version FROM message_templates ORDER BY id"
        ).fetchall() == [(None,)]
        assert connection.execute(
            "SELECT destination_normalization_version FROM notification_recipients ORDER BY id"
        ).fetchall() == [(None,)]
        assert connection.execute(
            "SELECT recipient_role, destination_normalization_version, provider_template_id, "
            "rendering_version, rendered_components_fingerprint FROM outbound_messages ORDER BY id"
        ).fetchall() == [(None, None, None, None, None), (None, None, None, None, None)]


def test_0017_constraints_are_named_and_enforced_in_sqlite(tmp_path):
    database_path = tmp_path / "constraints-rendering.db"
    database_at_0016(database_path)
    run_alembic(database_path, "upgrade", REVISION_0017)

    with connect(database_path) as connection:
        message_template_sql = table_sql(connection, "message_templates")
        for constraint_name in (
            "ck_message_templates_rendering_version_not_blank",
            "ck_message_templates_rendering_version_supported",
        ):
            assert constraint_name in message_template_sql
        recipient_sql = table_sql(connection, "notification_recipients")
        outbound_sql = table_sql(connection, "outbound_messages")
        for name in (
            "ck_notification_recipients_dest_norm_version_not_blank",
            "ck_notification_recipients_dest_norm_version_supported",
            "ck_notification_recipients_destination_normalization_bundle",
        ):
            assert name in recipient_sql
        for name in (
            "ck_outbound_messages_recipient_role",
            "ck_outbound_messages_dest_norm_version_not_blank",
            "ck_outbound_messages_dest_norm_version_supported",
            "ck_outbound_messages_destination_normalization_bundle",
            "ck_outbound_messages_provider_template_id_not_blank",
            "ck_outbound_messages_rendering_version_not_blank",
            "ck_outbound_messages_rendering_version_supported",
            "ck_outbound_messages_rendered_components_fingerprint_not_blank",
            "ck_outbound_messages_rendered_components_fingerprint_length",
            "ck_outbound_messages_rendering_bundle",
        ):
            assert name in outbound_sql

        invalid_updates = (
            "UPDATE message_templates SET rendering_version = ' ' WHERE id = 1",
            "UPDATE notification_recipients SET destination_normalization_version = 'unknown' WHERE id = 1",
            "UPDATE outbound_messages SET recipient_role = 'all' WHERE id = 1",
            "UPDATE outbound_messages SET rendering_version = 'restricted-components-v1' WHERE id = 1",
            "UPDATE outbound_messages SET provider_template_id = ' ' WHERE id = 1",
        )
        for statement in invalid_updates:
            with pytest.raises(sqlite3.IntegrityError):
                connection.execute(statement)
            connection.rollback()

        connection.execute(
            "UPDATE message_templates SET rendering_version = 'restricted-components-v1' WHERE id = 1"
        )
        connection.execute(
            "UPDATE notification_recipients SET destination_normalization_version = 'whatsapp-e164-v1' "
            "WHERE id = 1"
        )
        connection.execute(
            "UPDATE outbound_messages SET recipient_role = 'patient', "
            "destination_normalization_version = 'whatsapp-e164-v1', "
            "provider_template_id = 'provider-id-1', rendering_version = 'restricted-components-v1', "
            "rendered_components_fingerprint = ? WHERE id = 1",
            ("a" * 64,),
        )
        connection.commit()


def test_0016_0017_downgrade_reupgrade_cycle_is_reversible(tmp_path):
    database_path = tmp_path / "cycle-rendering.db"
    database_at_0016(database_path)
    with connect(database_path) as connection:
        before = legacy_snapshot(connection)
    run_alembic(database_path, "upgrade", REVISION_0017)
    run_alembic(database_path, "downgrade", REVISION_0016)

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0016
        assert legacy_snapshot(connection) == before
        for table_name, columns in NEW_COLUMNS.items():
            assert columns.isdisjoint(table_columns(connection, table_name))
        assert "ck_outbound_messages_rendering_bundle" not in table_sql(
            connection, "outbound_messages"
        )

    run_alembic(database_path, "upgrade", REVISION_0017)
    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0017
        for table_name, columns in NEW_COLUMNS.items():
            assert columns <= table_columns(connection, table_name)


def test_0017_migration_is_additive_without_defaults_or_backfill():
    source = (
        PROJECT_ROOT
        / "alembic/versions/0017_template_rendering_provider_component_schema_foundation.py"
    ).read_text(encoding="utf-8")
    lowered = source.lower()

    assert 'revision = "0017_template_rendering_provider_component_schema_foundation"' in source
    assert 'down_revision = "0016_delivery_preparation_snapshot_schema_foundation"' in source
    assert "op.execute" not in source
    assert " update " not in f" {lowered.replace(chr(10), ' ')} "
    assert "server_default" not in source
    assert "default=" not in source
    assert "postgresql://" not in lowered
