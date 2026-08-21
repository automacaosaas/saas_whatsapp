from pathlib import Path

from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = PROJECT_ROOT / "app/models/outbound_dispatch_attempt.py"
MIGRATION_PATH = (
    PROJECT_ROOT
    / "alembic/versions/0018_send_time_dispatch_claim_decision_schema_foundation.py"
)


def test_attempt_schema_contains_no_message_content_or_credentials():
    columns = {column.name for column in OutboundDispatchAttempt.__table__.columns}
    forbidden = {
        "destination",
        "phone_number",
        "body",
        "template_components",
        "credential",
        "access_token",
        "authorization_header",
        "provider_payload",
        "raw_payload",
    }

    assert columns.isdisjoint(forbidden)


def test_foundation_has_no_service_provider_http_or_dispatcher_dependency():
    source = MODEL_PATH.read_text(encoding="utf-8").lower()

    for forbidden in (
        "app.services",
        "app.repositories",
        "requests",
        "httpx",
        "urllib",
        "whatsapp_service",
        "dispatcher",
        "scheduler",
    ):
        assert forbidden not in source


def test_identity_and_claim_columns_have_no_generated_semantic_defaults():
    table = OutboundDispatchAttempt.__table__
    for name in (
        "attempt_id",
        "provider_request_id",
        "dispatch_owner",
        "dispatch_token",
        "dispatch_locked_at",
        "dispatch_lock_expires_at",
        "claim_status",
        "provider_outcome",
    ):
        column = table.c[name]
        assert column.default is None
        assert column.server_default is None
        assert not column.nullable


def test_migration_is_schema_only_and_does_not_enable_production():
    source = MIGRATION_PATH.read_text(encoding="utf-8")
    lowered = source.lower()

    assert "op.create_table" in source
    assert "outbound_dispatch_attempts" in source
    assert "op.execute" not in source
    assert "requests" not in lowered
    assert "httpx" not in lowered
    assert "whatsapp_real_send_enabled" not in lowered
    assert "production_send" not in lowered
