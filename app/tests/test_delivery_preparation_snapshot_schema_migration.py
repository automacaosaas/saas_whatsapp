import sqlite3

from app.tests.test_delivery_preparation_schema_migration import (
    NOW,
    REVISION_0014,
    REVISION_0015,
    connect,
    insert_0014_graph,
    run_alembic,
    table_columns,
)


REVISION_0016 = "0016_delivery_preparation_snapshot_schema_foundation"


def insert_template(connection: sqlite3.Connection, template_id: int = 1, workspace_id: int = 1) -> None:
    connection.execute(
        """
        INSERT INTO message_templates (
            id, workspace_id, channel, provider, template_key,
            provider_template_id, provider_template_name, language, category,
            purpose, version, internal_status, provider_status, environment,
            provider_account_reference, content_fingerprint, created_at, updated_at
        ) VALUES (
            ?, ?, 'whatsapp', 'meta', ?, ?, ?, 'pt_BR', 'utility',
            'appointment_reminder', 2, 'active', 'approved', 'staging',
            ?, ?, ?, ?
        )
        """,
        (
            template_id,
            workspace_id,
            f"appointment-{template_id}",
            f"provider-id-{template_id}",
            f"appointment_{template_id}",
            f"account-{template_id}",
            f"fingerprint-{template_id}",
            NOW,
            NOW,
        ),
    )
    connection.commit()


def table_sql(connection: sqlite3.Connection, table_name: str) -> str:
    return connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()[0]


def index_columns(connection: sqlite3.Connection, index_name: str) -> tuple[str, ...]:
    return tuple(row[2] for row in connection.execute(f'PRAGMA index_info("{index_name}")'))


def test_clean_database_migrates_from_base_to_single_0016_head(tmp_path):
    database_path = tmp_path / "clean-snapshot.db"
    run_alembic(database_path, "upgrade", "head")

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0016
        assert {"purpose", "message_template_id", "provider", "provider_account_reference", "provider_route_key"} <= table_columns(
            connection,
            "reminder_jobs",
        )
        assert {"message_template_id", "template_version", "template_content_fingerprint"} <= table_columns(
            connection,
            "outbound_messages",
        )

    heads = run_alembic(database_path, "heads")
    assert f"{REVISION_0016} (head)" in heads.stdout


def test_upgrade_from_0015_preserves_legacy_rows_without_semantic_backfill(tmp_path):
    database_path = tmp_path / "legacy-snapshot.db"
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)
    run_alembic(database_path, "upgrade", REVISION_0015)
    with connect(database_path) as connection:
        insert_template(connection)

    run_alembic(database_path, "upgrade", REVISION_0016)

    with connect(database_path) as connection:
        jobs = connection.execute(
            """
            SELECT purpose, message_template_id, provider, provider_account_reference, provider_route_key,
                   attempt_count, max_attempts, outbound_message_id
            FROM reminder_jobs ORDER BY id
            """
        ).fetchall()
        outboxes = connection.execute(
            """
            SELECT message_template_id, template_version, template_content_fingerprint,
                   workspace_id, reminder_job_id
            FROM outbound_messages ORDER BY id
            """
        ).fetchall()
        assert jobs == [
            (None, None, None, None, None, 1, 3, 1),
            (None, None, None, None, None, 0, 3, None),
        ]
        assert outboxes == [(None, None, None, 1, 1), (None, None, None, None, None)]
        assert connection.execute("SELECT COUNT(*) FROM message_templates").fetchone()[0] == 1


def test_0016_schema_has_named_constraints_foreign_keys_and_indexes(tmp_path):
    database_path = tmp_path / "introspection-snapshot.db"
    run_alembic(database_path, "upgrade", REVISION_0016)

    with connect(database_path) as connection:
        job_sql = table_sql(connection, "reminder_jobs")
        outbound_sql = table_sql(connection, "outbound_messages")
        template_sql = table_sql(connection, "message_templates")
        for name in (
            "ck_reminder_jobs_purpose",
            "ck_reminder_jobs_provider",
            "ck_reminder_jobs_provider_route_bundle",
            "fk_reminder_jobs_workspace_message_template",
        ):
            assert name in job_sql
        for name in (
            "ck_outbound_messages_template_workspace",
            "ck_outbound_messages_template_version_positive",
            "ck_outbound_messages_template_content_fingerprint_not_blank",
            "ck_outbound_messages_template_snapshot_bundle",
            "fk_outbound_messages_workspace_message_template",
        ):
            assert name in outbound_sql
        assert "uq_message_templates_workspace_id_id" in template_sql
        assert index_columns(connection, "ix_reminder_jobs_workspace_message_template") == (
            "workspace_id",
            "message_template_id",
        )
        assert index_columns(connection, "ix_outbound_messages_workspace_message_template") == (
            "workspace_id",
            "message_template_id",
        )


def test_upgrade_accepts_fully_bound_rows_and_rejects_cross_workspace_template(tmp_path):
    database_path = tmp_path / "bound-snapshot.db"
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)
        connection.execute(
            "INSERT INTO workspaces (id, name, type, created_at, updated_at) VALUES (2, 'Other', 'personal', ?, ?)",
            (NOW, NOW),
        )
        connection.commit()
    run_alembic(database_path, "upgrade", REVISION_0015)
    with connect(database_path) as connection:
        insert_template(connection, 1, 1)
        insert_template(connection, 2, 2)
    run_alembic(database_path, "upgrade", REVISION_0016)

    with connect(database_path) as connection:
        connection.execute(
            """
            UPDATE reminder_jobs
            SET purpose = 'appointment_reminder', message_template_id = 1,
                environment = 'staging', provider = 'meta',
                provider_account_reference = 'account-1', provider_route_key = 'route-primary'
            WHERE id = 1
            """
        )
        connection.execute(
            """
            UPDATE outbound_messages
            SET message_template_id = 1, template_version = 2,
                template_content_fingerprint = 'fingerprint-1'
            WHERE id = 1
            """
        )
        connection.commit()
        assert connection.execute(
            "SELECT purpose, message_template_id, provider_route_key FROM reminder_jobs WHERE id = 1"
        ).fetchone() == ("appointment_reminder", 1, "route-primary")
        assert connection.execute(
            "SELECT message_template_id, template_version, template_content_fingerprint FROM outbound_messages WHERE id = 1"
        ).fetchone() == (1, 2, "fingerprint-1")

        try:
            connection.execute("UPDATE reminder_jobs SET message_template_id = 2 WHERE id = 1")
            connection.commit()
        except sqlite3.IntegrityError:
            connection.rollback()
        else:
            raise AssertionError("Cross-workspace job/template binding was accepted.")


def test_0015_0016_downgrade_reupgrade_cycle_preserves_legacy_data(tmp_path):
    database_path = tmp_path / "cycle-snapshot.db"
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)
    run_alembic(database_path, "upgrade", REVISION_0015)
    with connect(database_path) as connection:
        insert_template(connection)
    run_alembic(database_path, "upgrade", REVISION_0016)
    run_alembic(database_path, "downgrade", REVISION_0015)

    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0015
        assert "purpose" not in table_columns(connection, "reminder_jobs")
        assert "message_template_id" not in table_columns(connection, "outbound_messages")
        assert connection.execute("SELECT COUNT(*) FROM reminder_jobs").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM outbound_messages").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM message_templates").fetchone()[0] == 1

    run_alembic(database_path, "upgrade", REVISION_0016)
    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0016
        assert "purpose" in table_columns(connection, "reminder_jobs")
        assert "message_template_id" in table_columns(connection, "outbound_messages")
