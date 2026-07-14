from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
import inspect

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.consent_log import ConsentLog
from app.models.contact import Contact
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.consent_guard import (
    ConsentGuard,
    ConsentGuardContext,
    ConsentGuardDecision,
    ConsentGuardReason,
)
from app.services.consent_log_service import ConsentLogService, ConsentState


EVALUATED_AT = datetime(2099, 1, 1, 12, 0, tzinfo=timezone.utc)


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, future=True)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def create_workspace(db: Session, name: str = "workspace-consent-guard-a") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def create_contact(db: Session, workspace: Workspace, phone: str = "+15550006001") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Consent guard contact",
        phone=phone,
        email="consent-guard@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def context_for(workspace: Workspace, contact: Contact, **overrides) -> ConsentGuardContext:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "consent_type": "reminder",
        "evaluated_at": EVALUATED_AT,
    }
    payload.update(overrides)
    return ConsentGuardContext(**payload)


def guard(db: Session) -> ConsentGuard:
    return ConsentGuard(ConsentLogService(db))


def register_consent(db: Session, workspace: Workspace, contact: Contact, **overrides) -> ConsentLog:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "consent_type": "reminder",
        "source": "manual",
        "captured_at": EVALUATED_AT - timedelta(minutes=1),
        "source_reference": "fake-consent-reference",
    }
    payload.update(overrides)
    return ConsentLogService(db).register_consent(**payload)


def register_revocation(db: Session, workspace: Workspace, contact: Contact, **overrides) -> ConsentLog:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "consent_type": "reminder",
        "source": "manual",
        "captured_at": EVALUATED_AT - timedelta(minutes=1),
        "revoked_at": EVALUATED_AT - timedelta(minutes=1),
    }
    payload.update(overrides)
    return ConsentLogService(db).register_revocation(**payload)


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_guard_public_api_is_limited_to_evaluate_and_has_no_operational_dependencies():
    public_methods = {name for name in dir(ConsentGuard) if not name.startswith("_")}
    source = inspect.getsource(ConsentGuard)
    forbidden_methods = {"can_send", "authorize_delivery", "create_outbox", "grant_consent", "revoke_consent"}
    forbidden_dependencies = (
        "OptOutGuard",
        "TemplateGuard",
        "ReminderJobService",
        "OutboundMessage",
        "WhatsAppService",
    )

    assert public_methods == {"evaluate"}
    assert not public_methods.intersection(forbidden_methods)
    assert not any(dependency in source for dependency in forbidden_dependencies)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("workspace_id", 0),
        ("contact_id", 0),
        ("channel", "push"),
        ("destination", ""),
        ("destination", "   "),
        ("consent_type", "clinical"),
        ("evaluated_at", datetime(2099, 1, 1, 12, 0)),
    ],
)
def test_guard_rejects_invalid_context(db: Session, field: str, value):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)

    with pytest.raises(ValueError):
        guard(db).evaluate(context_for(workspace, contact, **{field: value}))


@pytest.mark.parametrize(
    ("action", "decision", "reason", "state"),
    [
        ("grant", ConsentGuardDecision.SATISFIED, ConsentGuardReason.CONSENT_GRANTED, ConsentState.GRANTED),
        ("revoke", ConsentGuardDecision.NOT_SATISFIED, ConsentGuardReason.CONSENT_REVOKED, ConsentState.REVOKED),
        ("expire", ConsentGuardDecision.NOT_SATISFIED, ConsentGuardReason.CONSENT_EXPIRED, ConsentState.EXPIRED),
        ("unknown", ConsentGuardDecision.NOT_SATISFIED, ConsentGuardReason.CONSENT_UNKNOWN, ConsentState.UNKNOWN),
    ],
)
def test_guard_maps_each_known_state_conservatively(
    db: Session,
    action: str,
    decision: ConsentGuardDecision,
    reason: ConsentGuardReason,
    state: ConsentState,
):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    if action == "grant":
        register_consent(db, workspace, contact)
    elif action == "revoke":
        register_revocation(db, workspace, contact)
    elif action == "expire":
        register_consent(db, workspace, contact, expires_at=EVALUATED_AT)

    result = guard(db).evaluate(context_for(workspace, contact))

    assert (result.decision, result.reason, result.state) == (decision, reason, state)
    assert result.evaluated_at == EVALUATED_AT
    assert result.consent_type == "reminder"


def test_context_and_result_are_frozen_and_result_is_minimized(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    context = context_for(workspace, contact)
    result = guard(db).evaluate(context)

    with pytest.raises(FrozenInstanceError):
        context.destination = "+15550006002"
    with pytest.raises(FrozenInstanceError):
        result.state = ConsentState.GRANTED

    assert tuple(result.__dict__) == ("decision", "reason", "evaluated_at", "consent_type", "state")
    assert contact.phone not in result.__dict__.values()


def test_guard_uses_the_same_explicit_as_of_for_historical_resolution(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    granted_at = EVALUATED_AT - timedelta(hours=2)
    revoked_at = EVALUATED_AT - timedelta(hours=1)
    register_consent(db, workspace, contact, captured_at=granted_at)
    register_revocation(db, workspace, contact, captured_at=revoked_at, revoked_at=revoked_at)

    before_revocation = guard(db).evaluate(context_for(workspace, contact, evaluated_at=granted_at + timedelta(minutes=1)))
    at_revocation = guard(db).evaluate(context_for(workspace, contact, evaluated_at=revoked_at))
    after_revocation = guard(db).evaluate(context_for(workspace, contact))

    assert before_revocation.state == ConsentState.GRANTED
    assert at_revocation.state == ConsentState.REVOKED
    assert after_revocation.state == ConsentState.REVOKED


def test_future_grant_is_ignored_and_expiration_boundary_is_conservative(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_consent(
        db,
        workspace,
        contact,
        captured_at=EVALUATED_AT + timedelta(minutes=1),
        expires_at=EVALUATED_AT + timedelta(days=1),
    )

    assert guard(db).evaluate(context_for(workspace, contact)).state == ConsentState.UNKNOWN

    expiring_contact = create_contact(db, workspace, "+15550006002")
    expires_at = EVALUATED_AT + timedelta(hours=1)
    register_consent(
        db,
        workspace,
        expiring_contact,
        captured_at=EVALUATED_AT - timedelta(hours=1),
        expires_at=expires_at,
    )
    assert (
        guard(db).evaluate(context_for(workspace, expiring_contact, evaluated_at=expires_at)).state
        == ConsentState.EXPIRED
    )


def test_revocation_wins_at_the_same_effective_time(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    tie_at = EVALUATED_AT - timedelta(minutes=1)
    register_consent(db, workspace, contact, captured_at=tie_at)
    register_revocation(db, workspace, contact, captured_at=tie_at, revoked_at=tie_at)

    result = guard(db).evaluate(context_for(workspace, contact))

    assert (result.decision, result.reason, result.state) == (
        ConsentGuardDecision.NOT_SATISFIED,
        ConsentGuardReason.CONSENT_REVOKED,
        ConsentState.REVOKED,
    )


@pytest.mark.parametrize(
    ("field", "register_overrides", "context_overrides"),
    [
        ("consent_type", {"consent_type": "marketing"}, {}),
        ("channel", {"channel": "sms"}, {}),
        ("destination", {"destination": "+15550006002"}, {}),
    ],
)
def test_guard_requires_exact_type_channel_and_destination(
    db: Session,
    field: str,
    register_overrides: dict,
    context_overrides: dict,
):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_consent(db, workspace, contact, **register_overrides)

    result = guard(db).evaluate(context_for(workspace, contact, **context_overrides))

    assert result.state == ConsentState.UNKNOWN, field
    assert result.reason == ConsentGuardReason.CONSENT_UNKNOWN


def test_guard_keeps_same_destination_isolated_between_workspaces(db: Session):
    workspace_a = create_workspace(db, "workspace-consent-guard-a")
    workspace_b = create_workspace(db, "workspace-consent-guard-b")
    contact_a = create_contact(db, workspace_a, "+15550006001")
    contact_b = create_contact(db, workspace_b, "+15550006001")
    register_consent(db, workspace_a, contact_a)

    result = guard(db).evaluate(context_for(workspace_b, contact_b))

    assert result.state == ConsentState.UNKNOWN


def test_guard_delegates_contact_workspace_validation_to_service(db: Session):
    workspace_a = create_workspace(db, "workspace-consent-guard-a")
    workspace_b = create_workspace(db, "workspace-consent-guard-b")
    contact_a = create_contact(db, workspace_a)

    with pytest.raises(ValueError, match="Contact must belong"):
        guard(db).evaluate(context_for(workspace_b, contact_a))


def test_evaluate_is_read_only_for_consent_and_runtime_artifacts(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    consent = register_consent(db, workspace, contact)
    before = {
        "consents": count(db, ConsentLog),
        "opt_outs": count(db, OptOutLog),
        "rules": count(db, ReminderRule),
        "jobs": count(db, ReminderJob),
        "outbound": count(db, OutboundMessage),
        "updated_at": consent.updated_at,
    }

    result = guard(db).evaluate(context_for(workspace, contact))
    db.refresh(consent)

    assert result.decision == ConsentGuardDecision.SATISFIED
    assert count(db, ConsentLog) == before["consents"]
    assert count(db, OptOutLog) == before["opt_outs"]
    assert count(db, ReminderRule) == before["rules"]
    assert count(db, ReminderJob) == before["jobs"]
    assert count(db, OutboundMessage) == before["outbound"]
    assert consent.updated_at == before["updated_at"]


def test_same_context_and_instant_are_deterministic(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_consent(db, workspace, contact)
    context = context_for(workspace, contact)

    assert guard(db).evaluate(context) == guard(db).evaluate(context)


def test_guard_treats_unexpected_service_state_as_indeterminate():
    class UnexpectedStateService:
        def resolve_consent_state(self, **kwargs):
            return "unexpected"

    context = ConsentGuardContext(1, 1, "whatsapp", "+15550006001", "reminder", EVALUATED_AT)

    result = ConsentGuard(UnexpectedStateService()).evaluate(context)

    assert (result.decision, result.reason, result.state) == (
        ConsentGuardDecision.INDETERMINATE,
        ConsentGuardReason.STATE_INDETERMINATE,
        ConsentState.UNKNOWN,
    )


def test_omitted_evaluated_at_is_resolved_once_and_passed_to_service(monkeypatch):
    received = []

    class RecordingService:
        def resolve_consent_state(self, **kwargs):
            received.append(kwargs["as_of"])
            return ConsentState.UNKNOWN

    monkeypatch.setattr("app.services.consent_guard.now_utc", lambda: EVALUATED_AT)
    context = ConsentGuardContext(1, 1, "whatsapp", "+15550006001", "reminder")

    result = ConsentGuard(RecordingService()).evaluate(context)

    assert result.evaluated_at == EVALUATED_AT
    assert received == [EVALUATED_AT]
