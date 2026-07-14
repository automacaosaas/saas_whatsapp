from datetime import datetime, timedelta, timezone
from pathlib import Path
import runpy

import pytest
from sqlalchemy import create_engine, event, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.channel_policy_rule import ChannelPolicyRule
from app.models.consent_log import ConsentLog
from app.models.message_template import MessageTemplate
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.whatsapp_service import WhatsAppService


VALID_CHANNELS = ["whatsapp", "sms", "email", "voice", "in_app"]
VALID_PURPOSES = [
    "appointment_reminder",
    "appointment_confirmation",
    "reschedule",
    "follow_up",
    "marketing_campaign",
    "authentication",
    "all",
]
VALID_ROLES = [
    "primary",
    "self",
    "patient",
    "client",
    "reception",
    "caregiver",
    "family",
    "responsible",
    "staff",
    "admin",
    "observer",
    "all",
]
VALID_ENVIRONMENTS = ["development", "staging", "production"]
VALID_EFFECTS = ["allow", "deny"]
VALID_STATUSES = ["draft", "active", "disabled", "archived"]
FIXED_TIME = datetime(2026, 7, 14, 12, 0, tzinfo=timezone.utc)


def setup_db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return engine, testing_session_local


def create_workspace(db: Session, name: str = "workspace-channel-policy-test-a") -> Workspace:
    workspace = Workspace(name=name, type="business")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def minimum_values(workspace: Workspace) -> dict:
    return {
        "workspace_id": workspace.id,
        "channel": "whatsapp",
        "purpose": "appointment_reminder",
        "recipient_role": "primary",
        "environment": "staging",
        "effect": "allow",
        "status": "draft",
    }


def create_rule(db: Session, workspace: Workspace, **overrides) -> ChannelPolicyRule:
    values = minimum_values(workspace)
    values.update(overrides)
    rule = ChannelPolicyRule(**values)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_channel_policy_rule_schema_constraints_indexes_and_relationships():
    engine, _ = setup_db()
    try:
        inspector = inspect(engine)
        columns = {column["name"]: column for column in inspector.get_columns("channel_policy_rules")}
        checks = {constraint["name"] for constraint in inspector.get_check_constraints("channel_policy_rules")}
        indexes = {index["name"]: tuple(index["column_names"]) for index in inspector.get_indexes("channel_policy_rules")}
        foreign_keys = {
            (tuple(foreign_key["constrained_columns"]), foreign_key["referred_table"])
            for foreign_key in inspector.get_foreign_keys("channel_policy_rules")
        }

        assert ChannelPolicyRule.__tablename__ == "channel_policy_rules"
        assert set(columns) == {
            "id",
            "workspace_id",
            "channel",
            "purpose",
            "recipient_role",
            "environment",
            "effect",
            "status",
            "effective_from",
            "effective_until",
            "source",
            "reason",
            "metadata",
            "created_at",
            "updated_at",
        }
        for field in ("workspace_id", "channel", "purpose", "recipient_role", "environment", "effect", "status"):
            assert columns[field]["nullable"] is False
        for field in ("effective_from", "effective_until", "source", "reason", "metadata"):
            assert columns[field]["nullable"] is True
        assert (("workspace_id",), "workspaces") in foreign_keys
        assert checks == {
            "ck_channel_policy_rules_channel",
            "ck_channel_policy_rules_purpose",
            "ck_channel_policy_rules_recipient_role",
            "ck_channel_policy_rules_environment",
            "ck_channel_policy_rules_effect",
            "ck_channel_policy_rules_status",
            "ck_channel_policy_rules_channel_not_blank",
            "ck_channel_policy_rules_purpose_not_blank",
            "ck_channel_policy_rules_recipient_role_not_blank",
            "ck_channel_policy_rules_environment_not_blank",
            "ck_channel_policy_rules_effect_not_blank",
            "ck_channel_policy_rules_status_not_blank",
            "ck_channel_policy_rules_source_not_blank",
            "ck_channel_policy_rules_reason_length",
            "ck_channel_policy_rules_effective_period",
        }
        assert indexes["ix_channel_policy_rules_workspace_id"] == ("workspace_id",)
        assert indexes["ix_channel_policy_rules_workspace_channel_environment"] == (
            "workspace_id",
            "channel",
            "environment",
        )
        assert indexes["ix_channel_policy_rules_workspace_status"] == ("workspace_id", "status")
        assert indexes["ix_channel_policy_rules_workspace_match"] == (
            "workspace_id",
            "channel",
            "purpose",
            "recipient_role",
            "environment",
        )
        assert "reason" not in {column for index in indexes.values() for column in index}
        assert "metadata" not in {column for index in indexes.values() for column in index}
        assert set(inspect(ChannelPolicyRule).relationships.keys()) == {"workspace"}
        assert "delete" not in Workspace.channel_policy_rules.property.cascade
        assert "delete-orphan" not in Workspace.channel_policy_rules.property.cascade
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_rule_persists_optional_fields_and_bidirectional_workspace_relationship():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            rule = create_rule(
                db,
                workspace,
                status="active",
                effective_from=FIXED_TIME,
                effective_until=FIXED_TIME + timedelta(days=30),
                source="manual_configuration",
                reason="temporary safety rule",
                metadata_payload={"ticket_reference": "FAKE-CHANNEL-POLICY-001"},
            )

            assert rule.workspace is workspace
            assert rule in workspace.channel_policy_rules
            assert rule.metadata_payload == {"ticket_reference": "FAKE-CHANNEL-POLICY-001"}
            assert rule.created_at is not None
            assert rule.updated_at is not None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("channel", VALID_CHANNELS)
def test_accepts_each_existing_channel(channel: str):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            assert create_rule(db, workspace, channel=channel).channel == channel
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("purpose", VALID_PURPOSES)
def test_accepts_each_existing_or_explicit_wildcard_purpose(purpose: str):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            assert create_rule(db, workspace, purpose=purpose).purpose == purpose
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("recipient_role", VALID_ROLES)
def test_accepts_each_existing_or_explicit_wildcard_role(recipient_role: str):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            assert create_rule(db, workspace, recipient_role=recipient_role).recipient_role == recipient_role
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("environment", VALID_ENVIRONMENTS)
def test_accepts_each_environment(environment: str):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            assert create_rule(db, workspace, environment=environment).environment == environment
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("effect", VALID_EFFECTS)
def test_accepts_allow_and_deny_without_operational_behavior(effect: str):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            rule = create_rule(db, workspace, effect=effect, status="active")
            assert rule.effect == effect
            assert count(db, ReminderRule) == 0
            assert count(db, ReminderJob) == 0
            assert count(db, OutboundMessage) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("status", VALID_STATUSES)
def test_accepts_each_status_without_automatic_transition(status: str):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            assert create_rule(db, workspace, status=status).status == status
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "invalid_value"),
    [
        ("channel", "all"),
        ("channel", "push"),
        ("channel", ""),
        ("purpose", "nearby_purpose"),
        ("purpose", ""),
        ("recipient_role", "supervisor"),
        ("recipient_role", ""),
        ("environment", "all"),
        ("environment", "sandbox"),
        ("environment", ""),
        ("effect", "allowed"),
        ("effect", ""),
        ("status", "paused"),
        ("status", ""),
        ("source", "   "),
    ],
)
def test_rejects_invalid_or_blank_domain_values(field: str, invalid_value: str):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            values = minimum_values(workspace)
            values[field] = invalid_value
            db.add(ChannelPolicyRule(**values))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    "field",
    ["workspace_id", "channel", "purpose", "recipient_role", "environment", "effect", "status"],
)
def test_required_fields_do_not_have_business_defaults(field: str):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            values = minimum_values(workspace)
            values.pop(field)
            db.add(ChannelPolicyRule(**values))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("effective_from", "effective_until"),
    [
        (None, None),
        (FIXED_TIME, None),
        (None, FIXED_TIME),
        (FIXED_TIME, FIXED_TIME),
        (FIXED_TIME, FIXED_TIME + timedelta(days=1)),
    ],
)
def test_accepts_open_and_valid_effective_periods(effective_from, effective_until):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            rule = create_rule(
                db,
                workspace,
                effective_from=effective_from,
                effective_until=effective_until,
            )
            assert rule.status == "draft"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_rejects_inverted_effective_period_and_overlong_reason():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            values = minimum_values(workspace)
            values.update(effective_from=FIXED_TIME, effective_until=FIXED_TIME - timedelta(seconds=1))
            db.add(ChannelPolicyRule(**values))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

            values = minimum_values(workspace)
            values["reason"] = "x" * 1001
            db.add(ChannelPolicyRule(**values))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_allows_exact_duplicates_conflicting_effects_and_successive_periods_for_service_resolution():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            create_rule(db, workspace, status="active")
            create_rule(db, workspace, status="active")
            create_rule(db, workspace, status="active", effect="deny")
            create_rule(
                db,
                workspace,
                status="archived",
                effective_from=FIXED_TIME,
                effective_until=FIXED_TIME + timedelta(days=30),
            )
            assert count(db, ChannelPolicyRule) == 4
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_same_configuration_is_isolated_by_workspace_and_unknown_workspace_is_rejected():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace_a = create_workspace(db, "workspace-channel-policy-test-a")
            workspace_b = create_workspace(db, "workspace-channel-policy-test-b")
            rule_a = create_rule(db, workspace_a)
            rule_b = create_rule(db, workspace_b)

            assert rule_a.workspace_id != rule_b.workspace_id
            assert rule_a in workspace_a.channel_policy_rules
            assert rule_b not in workspace_a.channel_policy_rules

            values = minimum_values(workspace_a)
            values["workspace_id"] = 999999
            db.add(ChannelPolicyRule(**values))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_persisting_rules_has_no_delivery_or_guardrail_side_effects(monkeypatch):
    def fail_external_call(*args, **kwargs):
        raise AssertionError("ChannelPolicyRule must not call an external provider.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_external_call)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_external_call)
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db)
            create_rule(
                db,
                workspace,
                effect="allow",
                status="active",
                environment="production",
                metadata_payload={"ticket_reference": "FAKE-CHANNEL-POLICY-001"},
            )
            create_rule(db, workspace, effect="deny", status="active")

            assert count(db, ChannelPolicyRule) == 2
            for model in (ReminderRule, ReminderJob, OutboundMessage, ConsentLog, OptOutLog, MessageTemplate):
                assert count(db, model) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_migration_has_expected_revision_scope_and_no_default_data():
    migration_path = Path("alembic/versions/0014_channel_policy_rule_foundation.py")
    migration = runpy.run_path(str(migration_path))
    source = migration_path.read_text(encoding="utf-8")

    assert migration["revision"] == "0014_channel_policy_rule_foundation"
    assert migration["down_revision"] == "0013_message_template_foundation"
    assert "channel_policy_rules" in source
    assert "bulk_insert" not in source
    assert "op.execute" not in source
    assert "reminder_jobs" not in source
    assert "outbound_messages" not in source
