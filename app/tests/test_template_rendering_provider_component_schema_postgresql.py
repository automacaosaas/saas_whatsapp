import os

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.tests.test_delivery_preparation_postgresql import _run_alembic, isolated_postgresql
from app.tests.test_delivery_preparation_snapshot_schema_postgresql import insert_0015_legacy_graph


REVISION_0016 = "0016_delivery_preparation_snapshot_schema_foundation"
REVISION_0017 = "0017_template_rendering_provider_component_schema_foundation"
POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"
KNOWN_HISTORICAL_INDEXES = {
    "ix_message_logs_id",
    "ix_pending_reminders_id",
    "ix_reminders_id",
    "ix_users_id",
}

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="PostgreSQL rendering schema validation requires explicit DELIVERY_PREPARATION_POSTGRESQL_URL.",
)


@pytest.fixture
def postgresql_head(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", "head")
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        yield engine
    finally:
        engine.dispose()


def test_postgresql_clean_upgrade_introspects_columns_and_constraints(postgresql_head):
    inspector = inspect(postgresql_head)
    expected_columns = {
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
    expected_checks = {
        "message_templates": {
            "ck_message_templates_rendering_version_not_blank",
            "ck_message_templates_rendering_version_supported",
        },
        "notification_recipients": {
            "ck_notification_recipients_dest_norm_version_not_blank",
            "ck_notification_recipients_dest_norm_version_supported",
            "ck_notification_recipients_destination_normalization_bundle",
        },
        "outbound_messages": {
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
        },
    }
    for table_name, names in expected_columns.items():
        columns = {column["name"]: column for column in inspector.get_columns(table_name)}
        assert names <= set(columns)
        for name in names:
            assert columns[name]["nullable"]
            assert columns[name]["default"] is None
        checks = {item["name"] for item in inspector.get_check_constraints(table_name)}
        assert expected_checks[table_name] <= checks


def test_postgresql_upgrade_preserves_0016_legacy_rows_with_null_bindings(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0016)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        insert_0015_legacy_graph(engine)
        with engine.connect() as connection:
            before = connection.execute(
                text(
                    "SELECT destination, channel, message_type, body, status, attempt_count, "
                    "max_attempts, idempotency_key FROM outbound_messages WHERE id = 1"
                )
            ).one()

        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0017)
        with engine.connect() as connection:
            after = connection.execute(
                text(
                    "SELECT destination, channel, message_type, body, status, attempt_count, "
                    "max_attempts, idempotency_key FROM outbound_messages WHERE id = 1"
                )
            ).one()
            assert after == before
            assert connection.execute(
                text("SELECT rendering_version FROM message_templates WHERE id = 1")
            ).one() == (None,)
            assert connection.execute(
                text(
                    "SELECT destination_normalization_version FROM notification_recipients WHERE id = 1"
                )
            ).one() == (None,)
            assert connection.execute(
                text(
                    "SELECT recipient_role, destination_normalization_version, provider_template_id, "
                    "rendering_version, rendered_components_fingerprint FROM outbound_messages WHERE id = 1"
                )
            ).one() == (None, None, None, None, None)
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "statement",
    (
        "UPDATE message_templates SET rendering_version = ' ' WHERE id = 1",
        "UPDATE notification_recipients SET destination_normalization_version = 'unknown' WHERE id = 1",
        "UPDATE outbound_messages SET recipient_role = 'all' WHERE id = 1",
        "UPDATE outbound_messages SET provider_template_id = ' ' WHERE id = 1",
        "UPDATE outbound_messages SET rendering_version = 'restricted-components-v1' WHERE id = 1",
        "UPDATE outbound_messages SET rendering_version = 'restricted-components-v1', "
        "rendered_components_fingerprint = 'short' WHERE id = 1",
    ),
)
def test_postgresql_rejects_invalid_new_states(isolated_postgresql, statement):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0016)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        insert_0015_legacy_graph(engine)
        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0017)
        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(text(statement))
    finally:
        engine.dispose()


def test_postgresql_accepts_fully_bound_state(postgresql_head):
    insert_0015_legacy_graph(postgresql_head)

    with postgresql_head.begin() as connection:
        connection.execute(
            text(
                "UPDATE message_templates SET rendering_version = 'restricted-components-v1' WHERE id = 1"
            )
        )
        connection.execute(
            text(
                "UPDATE notification_recipients SET "
                "destination_normalization_version = 'whatsapp-e164-v1' WHERE id = 1"
            )
        )
        connection.execute(
            text(
                "UPDATE outbound_messages SET recipient_role = 'patient', "
                "destination_normalization_version = 'whatsapp-e164-v1', "
                "provider_template_id = 'provider-template-1', "
                "rendering_version = 'restricted-components-v1', "
                "rendered_components_fingerprint = :fingerprint WHERE id = 1"
            ),
            {"fingerprint": "a" * 64},
        )
    with postgresql_head.connect() as connection:
        assert connection.execute(
            text(
                "SELECT recipient_role, destination_normalization_version, provider_template_id, "
                "rendering_version, rendered_components_fingerprint FROM outbound_messages WHERE id = 1"
            )
        ).one() == (
            "patient",
            "whatsapp-e164-v1",
            "provider-template-1",
            "restricted-components-v1",
            "a" * 64,
        )


def test_postgresql_downgrade_reupgrade_and_known_drift_only(isolated_postgresql):
    _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0017)
    engine = create_engine(isolated_postgresql.url, future=True)
    try:
        _run_alembic(isolated_postgresql.url, "downgrade", REVISION_0016)
        assert "rendering_version" not in {
            column["name"] for column in inspect(engine).get_columns("message_templates")
        }
        _run_alembic(isolated_postgresql.url, "upgrade", REVISION_0017)
        assert "rendering_version" in {
            column["name"] for column in inspect(engine).get_columns("message_templates")
        }
        current = _run_alembic(isolated_postgresql.url, "current")
        assert f"{REVISION_0017} (head)" in current.stdout
        check = _run_alembic(isolated_postgresql.url, "check", check=False)
        combined = f"{check.stdout}\n{check.stderr}"
        assert "rendering_version" not in combined
        assert "destination_normalization_version" not in combined
        assert "recipient_role" not in combined
        assert "provider_template_id" not in combined
        assert "rendered_components_fingerprint" not in combined
        found_indexes = {name for name in KNOWN_HISTORICAL_INDEXES if name in combined}
        assert found_indexes in (set(), KNOWN_HISTORICAL_INDEXES)
    finally:
        engine.dispose()
