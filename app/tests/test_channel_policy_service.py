from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, func, select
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
from app.services.channel_policy_service import ChannelPolicyService


EVALUATED_AT = datetime(2026, 7, 14, 12, 0, tzinfo=timezone.utc)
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
VALID_RECIPIENT_ROLES = [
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


def setup_db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return engine, testing_session_local


def create_workspace(db: Session, name: str) -> Workspace:
    workspace = Workspace(name=name, type="business")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def rule_payload(workspace_id: int, **overrides) -> dict:
    payload = {
        "workspace_id": workspace_id,
        "channel": "whatsapp",
        "purpose": "appointment_reminder",
        "recipient_role": "primary",
        "environment": "staging",
        "effect": "allow",
        "status": "draft",
        "effective_from": None,
        "effective_until": None,
        "source": None,
        "reason": None,
        "metadata": None,
    }
    payload.update(overrides)
    return payload


def create_rule(service: ChannelPolicyService, workspace: Workspace, **overrides) -> ChannelPolicyRule:
    return service.create_rule(**rule_payload(workspace.id, **overrides))


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_service_creates_rule_with_flush_only_and_preserves_fields(monkeypatch):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-channel-policy-service-a")
            service = ChannelPolicyService(db)

            def fail_commit():
                raise AssertionError("ChannelPolicyService must not commit.")

            monkeypatch.setattr(db, "commit", fail_commit)
            rule = create_rule(
                service,
                workspace,
                channel="  whatsapp  ",
                purpose="  appointment_reminder  ",
                recipient_role="  primary  ",
                environment="  staging  ",
                effect="  allow  ",
                status="  draft  ",
                effective_from=datetime(2026, 7, 14, 9, 0),
                effective_until=EVALUATED_AT,
                source="  manual_configuration  ",
                reason="  temporary test rule  ",
                metadata={"ticket_reference": "FAKE-CHANNEL-POLICY-SERVICE-001"},
            )

            assert rule.id is not None
            assert rule.workspace_id == workspace.id
            assert rule.channel == "whatsapp"
            assert rule.purpose == "appointment_reminder"
            assert rule.recipient_role == "primary"
            assert rule.environment == "staging"
            assert rule.effect == "allow"
            assert rule.status == "draft"
            assert rule.effective_from == datetime(2026, 7, 14, 9, 0, tzinfo=timezone.utc)
            assert rule.effective_until == EVALUATED_AT
            assert rule.source == "manual_configuration"
            assert rule.reason == "temporary test rule"
            assert rule.metadata_payload == {"ticket_reference": "FAKE-CHANNEL-POLICY-SERVICE-001"}
            assert count(db, ChannelPolicyRule) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "values"),
    [
        ("channel", VALID_CHANNELS),
        ("purpose", VALID_PURPOSES),
        ("recipient_role", VALID_RECIPIENT_ROLES),
        ("environment", VALID_ENVIRONMENTS),
        ("effect", VALID_EFFECTS),
        ("status", VALID_STATUSES),
    ],
)
def test_create_rule_accepts_all_closed_domain_values(field: str, values: list[str]):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, f"workspace-domain-{field}")
            service = ChannelPolicyService(db)
            for index, value in enumerate(values):
                rule = create_rule(service, workspace, **{field: value, "reason": f"test {field} {index}"})
                assert getattr(rule, field) == value
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("channel", "all"),
        ("channel", "*"),
        ("channel", "push"),
        ("channel", " "),
        ("purpose", "*"),
        ("purpose", "unknown"),
        ("purpose", " "),
        ("recipient_role", "owner"),
        ("recipient_role", " "),
        ("environment", "all"),
        ("environment", "sandbox"),
        ("environment", " "),
        ("effect", "allowed"),
        ("effect", " "),
        ("status", "paused"),
        ("status", " "),
    ],
)
def test_create_rule_rejects_invalid_or_blank_domain_values(field: str, value: str):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, f"workspace-invalid-{field}")
            with pytest.raises(ValueError):
                create_rule(ChannelPolicyService(db), workspace, **{field: value})
            assert count(db, ChannelPolicyRule) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_rule_requires_existing_workspace_and_explicit_business_fields():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            service = ChannelPolicyService(db)
            with pytest.raises(ValueError, match="Workspace"):
                service.create_rule(**rule_payload(999))

            workspace = create_workspace(db, "workspace-required-fields")
            values = rule_payload(workspace.id)
            values.pop("effect")
            with pytest.raises(TypeError):
                service.create_rule(**values)
            assert count(db, Workspace) == 1
            assert count(db, ChannelPolicyRule) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_rule_validates_period_optional_text_and_metadata():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-validation")
            service = ChannelPolicyService(db)

            for effective_from, effective_until in (
                (None, None),
                (EVALUATED_AT, None),
                (None, EVALUATED_AT),
                (EVALUATED_AT, EVALUATED_AT),
            ):
                create_rule(
                    service,
                    workspace,
                    effective_from=effective_from,
                    effective_until=effective_until,
                    reason=f"period-{effective_from}-{effective_until}",
                )

            with pytest.raises(ValueError, match="Effective until"):
                create_rule(
                    service,
                    workspace,
                    effective_from=EVALUATED_AT,
                    effective_until=EVALUATED_AT - timedelta(seconds=1),
                )
            with pytest.raises(ValueError, match="Source"):
                create_rule(service, workspace, source=" ")
            with pytest.raises(ValueError, match="Reason"):
                create_rule(service, workspace, reason="x" * 1001)
            with pytest.raises(ValueError, match="Metadata"):
                create_rule(service, workspace, metadata={"invalid": {1}})
            with pytest.raises(ValueError, match="Metadata"):
                create_rule(service, workspace, metadata=["not", "an", "object"])
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_exact_duplicate_compares_normalized_values_and_metadata_structurally():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-duplicates")
            service = ChannelPolicyService(db)
            create_rule(
                service,
                workspace,
                source="manual_configuration",
                reason="same rule",
                metadata={"first": 1, "nested": {"items": ["a", "b"]}},
            )

            with pytest.raises(ValueError, match="exact duplicate"):
                create_rule(
                    service,
                    workspace,
                    source="  manual_configuration  ",
                    reason="  same rule  ",
                    metadata={"nested": {"items": ["a", "b"]}, "first": 1},
                )
            assert count(db, ChannelPolicyRule) == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("effect", "deny"),
        ("status", "active"),
        ("effective_from", EVALUATED_AT),
        ("source", "imported_configuration"),
        ("reason", "different reason"),
        ("metadata", {"ticket_reference": "FAKE-CHANNEL-POLICY-SERVICE-002"}),
        ("purpose", "follow_up"),
        ("recipient_role", "caregiver"),
        ("environment", "production"),
        ("channel", "sms"),
    ],
)
def test_non_exact_variations_and_other_workspaces_are_preserved(field: str, value):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace_a = create_workspace(db, "workspace-variants-a")
            workspace_b = create_workspace(db, "workspace-variants-b")
            service = ChannelPolicyService(db)
            create_rule(service, workspace_a)
            create_rule(service, workspace_a, **{field: value})
            create_rule(service, workspace_b)
            assert count(db, ChannelPolicyRule) == 3
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_workspace_scoped_lookup_and_list_filters_are_isolated_and_deterministic():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace_a = create_workspace(db, "workspace-list-a")
            workspace_b = create_workspace(db, "workspace-list-b")
            service = ChannelPolicyService(db)
            rule_zeta = create_rule(service, workspace_a, channel="sms", purpose="follow_up", reason="zeta")
            rule_alpha = create_rule(service, workspace_a, channel="email", purpose="appointment_reminder", reason="alpha")
            create_rule(service, workspace_a, channel="whatsapp", purpose="follow_up", effect="deny")
            foreign_rule = create_rule(service, workspace_b)

            assert service.get_rule_by_id(rule_alpha.id) == rule_alpha
            assert service.get_rule_for_workspace(rule_alpha.id, workspace_a.id) == rule_alpha
            assert service.get_rule_for_workspace(rule_alpha.id, workspace_b.id) is None
            assert service.get_rule_for_workspace(foreign_rule.id, workspace_a.id) is None
            with pytest.raises(ValueError, match="Workspace"):
                service.get_rule_for_workspace(rule_alpha.id, 999)

            listed = service.list_rules_for_workspace(workspace_a.id)
            assert [rule.id for rule in listed] == [rule_alpha.id, rule_zeta.id, listed[2].id]
            assert service.list_rules_for_workspace(workspace_a.id, channel="whatsapp") == [listed[2]]
            assert service.list_rules_for_workspace(workspace_a.id, purpose="follow_up") == [rule_zeta, listed[2]]
            assert service.list_rules_for_workspace(workspace_a.id, effect="deny") == [listed[2]]
            assert service.list_rules_by_dimensions(
                workspace_id=workspace_a.id,
                channel="whatsapp",
                environment="staging",
                purpose="follow_up",
                effect="deny",
            ) == [listed[2]]
            with pytest.raises(ValueError):
                service.list_rules_by_dimensions(workspace_id=workspace_a.id, channel="all", environment="staging")
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_candidate_listing_keeps_all_matching_rules_without_resolving_conflicts():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace_a = create_workspace(db, "workspace-candidates-a")
            workspace_b = create_workspace(db, "workspace-candidates-b")
            service = ChannelPolicyService(db)
            exact_allow = create_rule(service, workspace_a, status="active", effect="allow", reason="exact allow")
            exact_deny = create_rule(service, workspace_a, status="active", effect="deny", reason="exact deny")
            purpose_all = create_rule(
                service,
                workspace_a,
                status="active",
                purpose="all",
                recipient_role="primary",
                reason="purpose all",
            )
            role_all = create_rule(
                service,
                workspace_a,
                status="active",
                purpose="appointment_reminder",
                recipient_role="all",
                reason="role all",
            )
            all_all = create_rule(
                service,
                workspace_a,
                status="active",
                purpose="all",
                recipient_role="all",
                reason="all all",
            )
            create_rule(service, workspace_a, status="draft", reason="draft")
            create_rule(service, workspace_a, status="disabled", reason="disabled")
            create_rule(service, workspace_a, status="archived", reason="archived")
            create_rule(service, workspace_a, status="active", channel="sms", reason="other channel")
            create_rule(service, workspace_a, status="active", environment="production", reason="other environment")
            create_rule(service, workspace_a, status="active", purpose="follow_up", reason="other purpose")
            create_rule(service, workspace_a, status="active", recipient_role="caregiver", reason="other role")
            create_rule(
                service,
                workspace_a,
                status="active",
                effective_from=EVALUATED_AT + timedelta(seconds=1),
                reason="future",
            )
            create_rule(
                service,
                workspace_a,
                status="active",
                effective_until=EVALUATED_AT - timedelta(seconds=1),
                reason="expired",
            )
            starts_now = create_rule(
                service,
                workspace_a,
                status="active",
                effective_from=EVALUATED_AT,
                reason="starts now",
            )
            ends_now = create_rule(
                service,
                workspace_a,
                status="active",
                effective_until=EVALUATED_AT,
                reason="ends now",
            )
            create_rule(service, workspace_b, status="active", reason="other workspace")

            candidates = service.list_candidate_rules(
                workspace_id=workspace_a.id,
                channel="whatsapp",
                purpose="appointment_reminder",
                recipient_role="primary",
                environment="staging",
                evaluated_at=EVALUATED_AT,
            )
            candidate_ids = {rule.id for rule in candidates}
            assert {exact_allow.id, exact_deny.id, purpose_all.id, role_all.id, all_all.id, starts_now.id, ends_now.id} <= candidate_ids
            assert len(candidates) == 7
            assert service.list_candidate_rules(
                workspace_id=workspace_a.id,
                channel="whatsapp",
                purpose="appointment_reminder",
                recipient_role="primary",
                environment="staging",
                evaluated_at=EVALUATED_AT,
            ) == candidates
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_candidate_listing_validates_context_and_returns_empty_collection_without_rules():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-empty-candidates")
            service = ChannelPolicyService(db)
            assert service.list_candidate_rules(
                workspace_id=workspace.id,
                channel="whatsapp",
                purpose="appointment_reminder",
                recipient_role="primary",
                environment="staging",
                evaluated_at=EVALUATED_AT,
            ) == []
            for invalid_values in (
                {"workspace_id": 999},
                {"channel": "all"},
                {"purpose": "unknown"},
                {"recipient_role": "unknown"},
                {"environment": "all"},
                {"evaluated_at": "not-a-datetime"},
            ):
                values = {
                    "workspace_id": workspace.id,
                    "channel": "whatsapp",
                    "purpose": "appointment_reminder",
                    "recipient_role": "primary",
                    "environment": "staging",
                    "evaluated_at": EVALUATED_AT,
                }
                values.update(invalid_values)
                with pytest.raises(ValueError):
                    service.list_candidate_rules(**values)
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_status_and_draft_period_updates_are_scoped_and_preserve_other_fields(monkeypatch):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace_a = create_workspace(db, "workspace-updates-a")
            workspace_b = create_workspace(db, "workspace-updates-b")
            service = ChannelPolicyService(db)
            draft_rule = create_rule(
                service,
                workspace_a,
                source="manual_configuration",
                reason="preserve fields",
                metadata={"ticket_reference": "FAKE-CHANNEL-POLICY-SERVICE-003"},
            )
            active_rule = create_rule(service, workspace_a, status="active", effect="deny")
            foreign_rule = create_rule(service, workspace_b)
            original_effect = draft_rule.effect
            original_metadata = draft_rule.metadata_payload

            def fail_commit():
                raise AssertionError("ChannelPolicyService must not commit.")

            monkeypatch.setattr(db, "commit", fail_commit)
            updated_period = service.update_draft_effective_period(
                draft_rule.id,
                workspace_a.id,
                effective_from=EVALUATED_AT,
                effective_until=EVALUATED_AT + timedelta(days=1),
            )
            assert updated_period is draft_rule
            assert draft_rule.effect == original_effect
            assert draft_rule.metadata_payload == original_metadata
            assert draft_rule.effective_until == EVALUATED_AT + timedelta(days=1)

            updated_status = service.update_rule_status(draft_rule.id, workspace_a.id, "active")
            assert updated_status is draft_rule
            assert draft_rule.status == "active"
            assert active_rule.status == "active"
            assert service.update_rule_status(foreign_rule.id, workspace_a.id, "disabled") is None
            with pytest.raises(ValueError, match="Only draft"):
                service.update_draft_effective_period(
                    draft_rule.id,
                    workspace_a.id,
                    effective_from=None,
                    effective_until=None,
                )
            with pytest.raises(ValueError):
                service.update_rule_status(draft_rule.id, workspace_a.id, "paused")
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_service_has_no_operational_side_effects_or_dangerous_public_api():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-no-side-effects")
            service = ChannelPolicyService(db)
            create_rule(service, workspace, status="active", environment="production")
            create_rule(service, workspace, status="active", effect="deny", reason="deny remains data")

            assert count(db, ReminderRule) == 0
            assert count(db, ReminderJob) == 0
            assert count(db, OutboundMessage) == 0
            assert count(db, ConsentLog) == 0
            assert count(db, OptOutLog) == 0
            assert count(db, MessageTemplate) == 0
            for method_name in (
                "can_send",
                "authorize_delivery",
                "evaluate",
                "create_outbox",
                "cancel_job",
                "send",
                "resolve_policy",
                "select_winner",
            ):
                assert not hasattr(service, method_name)
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
