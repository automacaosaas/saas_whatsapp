from __future__ import annotations

from datetime import datetime, timedelta, timezone
import inspect
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event, func, insert, select, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.contact import Contact
from app.models.event import Event
from app.models.message_template import MessageTemplate
from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.delivery_eligibility_service import (
    DeliveryEligibilityDecision,
    DeliveryEligibilityReason,
    DeliveryEligibilityResult,
    GuardDecisionSummary,
)
from app.services.delivery_guard import (
    DeliveryGuardDecision,
    DeliveryGuardReason,
    DeliveryGuardResult,
)
from app.services.destination_guard import (
    DestinationGuardDecision,
    DestinationGuardPhase,
    DestinationGuardReason,
    DestinationGuardResult,
)
from app.services.provider_capability_guard import (
    ProviderCapabilityGuardDecision,
    ProviderCapabilityGuardPhase,
    ProviderCapabilityGuardReason,
    ProviderCapabilityGuardResult,
)
from app.services.delivery_preparation_service import (
    DeliveryPreparationContext,
    DeliveryPreparationDecision,
    DeliveryPreparationGuardEvidence,
    DeliveryPreparationReason,
    DeliveryPreparationResult,
    DeliveryPreparationRollbackRequired,
    DeliveryPreparationService,
    PreparedOutboundSnapshot,
)


EVALUATED_AT = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
FINAL_AT = EVALUATED_AT + timedelta(seconds=1)
OWNER = "worker-delivery-preparation"
TOKEN = "11111111-1111-4111-8111-111111111111"
OTHER_TOKEN = "22222222-2222-4222-8222-222222222222"
DESTINATION = "+5511999999000"


class TrackingSession(Session):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.commit_calls = 0
        self.rollback_calls = 0
        self.close_calls = 0

    def commit(self) -> None:
        self.commit_calls += 1
        super().commit()

    def rollback(self) -> None:
        self.rollback_calls += 1
        super().rollback()

    def close(self) -> None:
        self.close_calls += 1
        super().close()


class SequenceClock:
    def __init__(self, *values: datetime):
        self.values = list(values)
        self.calls: list[datetime] = []

    def __call__(self) -> datetime:
        if not self.values:
            raise AssertionError("Unexpected clock call.")
        value = self.values.pop(0)
        self.calls.append(value)
        return value


class StubEligibilityService:
    def __init__(self, decision: DeliveryEligibilityDecision = DeliveryEligibilityDecision.ELIGIBLE):
        self.decision = decision
        self.contexts = []
        self.override_result: object | None = None
        self.error: Exception | None = None

    def evaluate(self, context):
        self.contexts.append(context)
        if self.error is not None:
            raise self.error
        if self.override_result is not None:
            return self.override_result
        if self.decision is DeliveryEligibilityDecision.ELIGIBLE:
            reason = DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED
        elif self.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE:
            reason = DeliveryEligibilityReason.OPT_OUT_BLOCKED
        else:
            reason = DeliveryEligibilityReason.OPT_OUT_INDETERMINATE
        summary = GuardDecisionSummary(decision="test", reason="test")
        return DeliveryEligibilityResult(
            decision=self.decision,
            primary_reason=reason,
            reason_codes=(reason,),
            evaluated_at=context.evaluated_at,
            workspace_id=context.workspace_id,
            channel=context.channel,
            purpose=context.purpose,
            recipient_role=context.recipient_role,
            environment=context.environment,
            opt_out_summary=summary,
            consent_summary=summary,
            channel_policy_summary=summary,
            template_summary=summary,
        )


class StubDeliveryGuard:
    def __init__(self, decision: DeliveryGuardDecision = DeliveryGuardDecision.PASSED):
        self.decision = decision
        self.contexts = []
        self.override_result: object | None = None
        self.error: Exception | None = None

    def evaluate(self, context):
        self.contexts.append(context)
        if self.error is not None:
            raise self.error
        if self.override_result is not None:
            return self.override_result
        if self.decision is DeliveryGuardDecision.PASSED:
            reason = DeliveryGuardReason.ALL_OPERATIONAL_CHECKS_PASSED
        elif self.decision is DeliveryGuardDecision.BLOCKED:
            reason = DeliveryGuardReason.JOB_NOT_DUE
        else:
            reason = DeliveryGuardReason.JOB_STATE_INDETERMINATE
        return DeliveryGuardResult(
            decision=self.decision,
            primary_reason=reason,
            reason_codes=(reason,),
            evaluated_at=context.evaluated_at,
            workspace_id=context.workspace_id,
            reminder_job_id=context.reminder_job_id,
            channel=context.channel,
            environment=context.environment,
            checks=(),
        )


class StubDestinationGuard:
    def __init__(
        self,
        decision: DestinationGuardDecision = DestinationGuardDecision.PASSED,
    ):
        self.decision = decision
        self.calls = []
        self.override_result: object | None = None
        self.error: Exception | None = None

    def evaluate(self, context, evaluated_at):
        self.calls.append((context, evaluated_at))
        if self.error is not None:
            raise self.error
        if self.override_result is not None:
            return self.override_result
        if self.decision is DestinationGuardDecision.PASSED:
            reason = DestinationGuardReason.DESTINATION_ALLOWED
        elif self.decision is DestinationGuardDecision.BLOCKED:
            reason = DestinationGuardReason.DESTINATION_POLICY_BLOCKED
        else:
            reason = DestinationGuardReason.DESTINATION_POLICY_UNAVAILABLE
        return DestinationGuardResult(
            decision=self.decision,
            primary_reason=reason,
            reason_codes=(reason,),
            phase=DestinationGuardPhase.PREPARATION,
            evaluated_at=evaluated_at,
            workspace_id=context.workspace_id,
            job_id=context.job_id,
            notification_recipient_id=context.notification_recipient_id,
            outbound_message_id=None,
            channel=context.channel,
            environment=context.environment,
            retryable=self.decision is DestinationGuardDecision.INDETERMINATE,
            policy_version=None,
            policy_evaluated_at=None,
            policy_valid_until=None,
            checks=(),
        )


class StubProviderCapabilityGuard:
    def __init__(
        self,
        decision: ProviderCapabilityGuardDecision = ProviderCapabilityGuardDecision.PASSED,
    ):
        self.decision = decision
        self.calls = []
        self.override_result: object | None = None
        self.error: Exception | None = None

    def evaluate(self, context, evaluated_at):
        self.calls.append((context, evaluated_at))
        if self.error is not None:
            raise self.error
        if self.override_result is not None:
            return self.override_result
        if self.decision is ProviderCapabilityGuardDecision.PASSED:
            reason = ProviderCapabilityGuardReason.PROVIDER_CAPABILITY_ALLOWED
        elif self.decision is ProviderCapabilityGuardDecision.BLOCKED:
            reason = ProviderCapabilityGuardReason.PROVIDER_ROUTE_UNAVAILABLE
        else:
            reason = ProviderCapabilityGuardReason.PROVIDER_READINESS_UNAVAILABLE
        return ProviderCapabilityGuardResult(
            decision=self.decision,
            primary_reason=reason,
            reason_codes=(reason,),
            phase=ProviderCapabilityGuardPhase.PREPARATION,
            evaluated_at=evaluated_at,
            workspace_id=context.workspace_id,
            job_id=context.job_id,
            outbound_message_id=None,
            channel=context.channel,
            environment=context.environment,
            provider=context.provider,
            retryable=self.decision is ProviderCapabilityGuardDecision.INDETERMINATE,
            capability_version=None,
            source_version=None,
            kill_switch_version=None,
            feature_flag_version=None,
            rate_state_version=None,
            capability_evaluated_at=None,
            kill_switch_evaluated_at=None,
            feature_evaluated_at=None,
            rate_evaluated_at=None,
            checks=(),
        )


class StubGuardEvidenceResolver:
    def __init__(self):
        self.calls = []
        self.override_result: object | None = None
        self.return_none = False
        self.error: Exception | None = None

    def resolve(self, *, context, evaluated_at):
        self.calls.append((context, evaluated_at))
        if self.error is not None:
            raise self.error
        if self.return_none:
            return None
        if self.override_result is not None:
            return self.override_result
        return DeliveryPreparationGuardEvidence(
            evaluated_at=evaluated_at,
            destination_policy_evidence=object(),
            provider_capability_evidence=object(),
        )


class StubContextResolver:
    def __init__(self, contact_id: int, *, overrides: dict | None = None):
        self.contact_id = contact_id
        self.overrides = overrides or {}
        self.calls = []
        self.return_none = False
        self.error: Exception | None = None

    def resolve(
        self,
        *,
        job: ReminderJob,
        workspace_id: int | None = None,
        environment: str | None = None,
        evaluated_at: datetime,
    ):
        self.calls.append((job.id, evaluated_at))
        if self.error is not None:
            raise self.error
        if self.return_none:
            return None
        payload = {
            "workspace_id": job.workspace_id,
            "job_id": job.id,
            "event_id": job.event_id,
            "notification_recipient_id": job.notification_recipient_id,
            "reminder_rule_id": job.reminder_rule_id,
            "contact_id": self.contact_id,
            "channel": job.channel,
            "destination": DESTINATION,
            "purpose": "appointment_reminder",
            "recipient_role": "patient",
            "environment": job.environment,
            "template_provider": "meta",
            "template_key": "appointment_reminder",
            "template_language": "pt_BR",
            "template_version": 1,
            "template_category": "utility",
            "provider_account_reference": "meta-account-staging",
            "provider_route_key": "meta-staging-primary",
            "template_variables": {"event": "Consulta"},
            "evaluated_at": evaluated_at,
            "recipient_active": True,
            "recipient_updated_at": evaluated_at - timedelta(minutes=1),
        }
        payload.update(self.overrides)
        return DeliveryPreparationContext(**payload)


class StubSnapshotBuilder:
    def __init__(self, *, overrides: dict | None = None, callback=None):
        self.overrides = overrides or {}
        self.callback = callback
        self.contexts = []
        self.return_none = False
        self.error: Exception | None = None

    def build(
        self,
        *,
        context: DeliveryPreparationContext,
        eligibility_result=None,
        guard_result=None,
        provider_template_components=None,
        evaluated_at: datetime | None = None,
    ):
        self.contexts.append(context)
        if self.error is not None:
            raise self.error
        if self.callback is not None:
            self.callback(context)
        if self.return_none:
            return None
        payload = {
            "workspace_id": context.workspace_id,
            "reminder_job_id": context.job_id,
            "destination": context.destination,
            "channel": context.channel,
            "environment": context.environment,
            "purpose": context.purpose,
            "provider": context.template_provider,
            "provider_account_reference": context.provider_account_reference,
            "provider_route_key": context.provider_route_key,
            "eligibility_evaluated_at": context.evaluated_at,
            "message_type": "text",
            "body": "Lembrete de consulta",
            "max_attempts": 4,
        }
        payload.update(self.overrides)
        return PreparedOutboundSnapshot(**payload)


class StubTemplateRenderingPipeline:
    def __init__(self):
        self.calls = []

    def build(self, *, context, evaluated_at):
        self.calls.append((context, evaluated_at))
        return object()


@pytest.fixture
def database():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    session_local = sessionmaker(
        bind=engine,
        class_=TrackingSession,
        autoflush=False,
        expire_on_commit=False,
        future=True,
    )
    Base.metadata.create_all(engine)
    try:
        with session_local() as db:
            yield SimpleNamespace(engine=engine, db=db, session_local=session_local)
    finally:
        engine.dispose()


def create_claimed_job(
    db: Session,
    *,
    suffix: str = "a",
    status: str = "locked",
    environment: str = "staging",
    lock_expires_at: datetime = EVALUATED_AT + timedelta(minutes=2),
) -> tuple[Workspace, Contact, ReminderJob]:
    workspace = Workspace(name=f"Preparation {suffix}", type="personal")
    db.add(workspace)
    db.flush()
    contact = Contact(
        workspace_id=workspace.id,
        name=f"Contact {suffix}",
        phone=f"+55119999{workspace.id:04d}",
        email=f"preparation-{suffix}@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.flush()
    event_record = Event(
        workspace_id=workspace.id,
        primary_contact_id=contact.id,
        type="appointment",
        status="scheduled",
        title=f"Consulta {suffix}",
        starts_at=EVALUATED_AT + timedelta(days=1),
    )
    db.add(event_record)
    db.flush()
    recipient = NotificationRecipient(
        workspace_id=workspace.id,
        event_id=event_record.id,
        contact_id=contact.id,
        role="patient",
        channel="whatsapp",
        destination=DESTINATION,
        status="active",
        requires_response=False,
        response_status="not_required",
    )
    db.add(recipient)
    db.flush()
    rule = ReminderRule(
        workspace_id=workspace.id,
        event_id=event_record.id,
        notification_recipient_id=recipient.id,
        type="before_event",
        status="active",
        channel="whatsapp",
        template_key="appointment_reminder",
        max_attempts=3,
    )
    db.add(rule)
    db.flush()
    lease_values = {
        "locked_at": EVALUATED_AT - timedelta(minutes=1),
        "locked_by": OWNER,
        "lock_token": TOKEN,
        "lock_expires_at": lock_expires_at,
    } if status == "locked" else {
        "locked_at": None,
        "locked_by": None,
        "lock_token": None,
        "lock_expires_at": None,
    }
    job = ReminderJob(
        workspace_id=workspace.id,
        event_id=event_record.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status=status,
        channel="whatsapp",
        scheduled_for=EVALUATED_AT - timedelta(minutes=5),
        environment=environment,
        attempt_count=1,
        max_attempts=3,
        last_attempt_at=EVALUATED_AT - timedelta(minutes=1),
        next_attempt_at=None,
        idempotency_key=f"preparation-job:{workspace.id}:{suffix}",
        template_key="appointment_reminder",
        **lease_values,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    db.commit_calls = 0
    db.rollback_calls = 0
    return workspace, contact, job


def build_service(
    db: Session,
    contact_id: int,
    *,
    eligibility: StubEligibilityService | None = None,
    guard: StubDeliveryGuard | None = None,
    destination_guard: StubDestinationGuard | None = None,
    provider_guard: StubProviderCapabilityGuard | None = None,
    evidence_resolver: StubGuardEvidenceResolver | None = None,
    resolver: StubContextResolver | None = None,
    builder: StubSnapshotBuilder | None = None,
    clock: SequenceClock | None = None,
) -> tuple[DeliveryPreparationService, StubEligibilityService, StubDeliveryGuard, StubContextResolver, StubSnapshotBuilder, SequenceClock]:
    eligibility = eligibility or StubEligibilityService()
    guard = guard or StubDeliveryGuard()
    destination_guard = destination_guard or StubDestinationGuard()
    provider_guard = provider_guard or StubProviderCapabilityGuard()
    evidence_resolver = evidence_resolver or StubGuardEvidenceResolver()
    resolver = resolver or StubContextResolver(contact_id)
    builder = builder or StubSnapshotBuilder()
    clock = clock or SequenceClock(EVALUATED_AT, FINAL_AT)
    service = DeliveryPreparationService(
        db,
        eligibility_service=eligibility,
        delivery_guard=guard,
        destination_guard=destination_guard,
        provider_capability_guard=provider_guard,
        guard_evidence_resolver=evidence_resolver,
        context_resolver=resolver,
        template_rendering_pipeline=StubTemplateRenderingPipeline(),
        snapshot_builder=builder,
        eligibility_max_age=timedelta(minutes=5),
        minimum_remaining_lease=timedelta(seconds=5),
        dispatch_max_attempts=4,
        sqlite_clock=clock,
    )
    return service, eligibility, guard, resolver, builder, clock


def prepare(service: DeliveryPreparationService, job: ReminderJob, **overrides):
    payload = {
        "workspace_id": job.workspace_id,
        "job_id": job.id,
        "environment": job.environment,
        "owner": OWNER,
        "lock_token": TOKEN,
    }
    payload.update(overrides)
    return service.prepare_claimed_job(**payload)


def assert_rollback_reason(error, decision, reason):
    result = error.value.result
    assert result.disposition is decision
    assert result.primary_reason is reason
    assert result.reason_codes == (reason,)
    assert DESTINATION not in repr(result)
    assert TOKEN not in repr(result)


def inserted_outbox_values(service, snapshot, job):
    return service._outbox_values(snapshot, service.build_idempotency_key(job.idempotency_key))


def test_public_contracts_are_immutable_closed_and_sanitized():
    context = DeliveryPreparationContext(
        1, 2, 3, 4, 5, 6, "whatsapp", DESTINATION, "appointment_reminder",
        "patient", "staging", "meta", "key", "pt_BR", 1, "utility",
        "account", "route", {"nested": [1, {"value": True}]}, EVALUATED_AT,
    )
    snapshot = PreparedOutboundSnapshot(
        1, 2, DESTINATION, "whatsapp", "staging", "appointment_reminder", "meta",
        "account", "route", EVALUATED_AT, "template", template_name="name",
        template_language="pt_BR", template_components=({"type": "body"},), max_attempts=4,
    )
    result = DeliveryPreparationResult(
        DeliveryPreparationDecision.PREPARED,
        DeliveryPreparationReason.PREPARED,
        (DeliveryPreparationReason.PREPARED,),
        1,
        2,
    )

    with pytest.raises((AttributeError, TypeError)):
        context.template_variables["new"] = "value"
    with pytest.raises((AttributeError, TypeError)):
        snapshot.template_components[0]["new"] = "value"
    with pytest.raises(Exception):
        result.retryable = True
    assert {"destination", "owner", "lock_token", "payload"}.isdisjoint(
        DeliveryPreparationResult.__dataclass_fields__
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("workspace_id", 0),
        ("workspace_id", True),
        ("job_id", -1),
        ("environment", "unknown"),
        ("environment", " staging"),
        ("owner", ""),
        ("owner", " worker"),
        ("owner", "x" * 256),
        ("lock_token", "not-a-token"),
        ("lock_token", "AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA"),
    ],
)
def test_invalid_inputs_fail_before_query(database, field, value):
    db = database.db
    _, contact, job = create_claimed_job(db)
    service, *_ = build_service(db, contact.id)
    statements = []

    @event.listens_for(database.engine, "before_cursor_execute")
    def capture(_conn, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    try:
        with pytest.raises(ValueError):
            prepare(service, job, **{field: value})
    finally:
        event.remove(database.engine, "before_cursor_execute", capture)
    assert statements == []


def test_success_creates_deterministic_outbox_finalizes_job_and_preserves_attempts(database):
    db = database.db
    _, contact, job = create_claimed_job(db)
    service, eligibility, guard, resolver, builder, clock = build_service(db, contact.id)

    result = prepare(service, job)
    db.expire_all()
    saved_job = db.get(ReminderJob, job.id)
    outbound = db.scalar(select(OutboundMessage).where(OutboundMessage.reminder_job_id == job.id))

    assert result.disposition is DeliveryPreparationDecision.PREPARED
    assert result.outbound_message_id == outbound.id
    assert result.evaluated_at == EVALUATED_AT
    assert saved_job.status == "sent_to_outbox"
    assert (saved_job.locked_at, saved_job.locked_by, saved_job.lock_token, saved_job.lock_expires_at) == (
        None, None, None, None,
    )
    assert saved_job.attempt_count == 1
    assert saved_job.outbound_message_id is None
    assert outbound.workspace_id == job.workspace_id
    assert outbound.environment == "staging"
    assert outbound.destination == DESTINATION
    assert outbound.purpose == "appointment_reminder"
    assert outbound.provider == "meta"
    assert outbound.provider_route_key == "meta-staging-primary"
    assert outbound.eligibility_evaluated_at == EVALUATED_AT
    assert outbound.idempotency_key == service.build_idempotency_key(job.idempotency_key)
    assert job.idempotency_key not in outbound.idempotency_key
    assert outbound.raw_payload is None
    assert outbound.phone_number is None
    assert eligibility.contexts[0].evaluated_at is resolver.calls[0][1]
    assert guard.contexts[0].evaluated_at is eligibility.contexts[0].evaluated_at
    assert builder.contexts[0].evaluated_at is eligibility.contexts[0].evaluated_at
    assert clock.calls == [EVALUATED_AT, FINAL_AT]
    assert db.commit_calls == 0
    assert db.rollback_calls == 0


def test_caller_commit_and_rollback_control_success(database):
    db = database.db
    _, contact, first = create_claimed_job(db, suffix="rollback")
    service, *_ = build_service(db, contact.id)
    prepare(service, first)
    db.rollback()
    db.expire_all()

    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0
    restored = db.get(ReminderJob, first.id)
    assert restored.status == "locked"
    assert restored.lock_token == TOKEN

    db.rollback_calls = 0
    service, *_ = build_service(db, contact.id)
    result = prepare(service, restored)
    db.commit()
    db.expire_all()
    assert db.get(ReminderJob, restored.id).status == "sent_to_outbox"
    assert db.get(OutboundMessage, result.outbound_message_id) is not None


@pytest.mark.parametrize(
    ("decision", "reason"),
    [
        (DeliveryEligibilityDecision.NOT_ELIGIBLE, DeliveryPreparationReason.ELIGIBILITY_NOT_ELIGIBLE),
    ],
)
def test_negative_eligibility_blocks_without_outbox(database, decision, reason):
    db = database.db
    _, contact, job = create_claimed_job(db)
    eligibility = StubEligibilityService(decision)
    service, _, guard, *_ = build_service(db, contact.id, eligibility=eligibility)

    result = prepare(service, job)
    db.expire_all()
    saved = db.get(ReminderJob, job.id)

    assert result.disposition is DeliveryPreparationDecision.BLOCKED
    assert result.primary_reason is reason
    assert saved.status == "skipped"
    assert saved.failure_reason == f"delivery_preparation:{reason.value}"
    assert saved.attempt_count == 1
    assert saved.lock_token is None
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0
    assert guard.contexts == []


def test_guard_blocked_finalizes_skipped_without_outbox(database):
    db = database.db
    _, contact, job = create_claimed_job(db)
    guard = StubDeliveryGuard(DeliveryGuardDecision.BLOCKED)
    service, *_ = build_service(db, contact.id, guard=guard)

    result = prepare(service, job)
    db.expire_all()
    saved = db.get(ReminderJob, job.id)

    assert result.disposition is DeliveryPreparationDecision.BLOCKED
    assert result.primary_reason is DeliveryPreparationReason.DELIVERY_GUARD_BLOCKED
    assert saved.status == "skipped"
    assert saved.lock_token is None
    assert saved.attempt_count == 1
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


@pytest.mark.parametrize(
    ("source", "reason"),
    [
        ("eligibility", DeliveryPreparationReason.ELIGIBILITY_INDETERMINATE),
        ("guard", DeliveryPreparationReason.DELIVERY_GUARD_INDETERMINATE),
        ("resolver", DeliveryPreparationReason.CONTEXT_UNAVAILABLE),
        ("builder", DeliveryPreparationReason.SNAPSHOT_UNAVAILABLE),
    ],
)
def test_indeterminate_requires_explicit_caller_rollback_and_preserves_claim(database, source, reason):
    db = database.db
    _, contact, job = create_claimed_job(db)
    eligibility = StubEligibilityService(
        DeliveryEligibilityDecision.INDETERMINATE
        if source == "eligibility"
        else DeliveryEligibilityDecision.ELIGIBLE
    )
    guard = StubDeliveryGuard(
        DeliveryGuardDecision.INDETERMINATE if source == "guard" else DeliveryGuardDecision.PASSED
    )
    resolver = StubContextResolver(contact.id)
    resolver.return_none = source == "resolver"
    builder = StubSnapshotBuilder()
    builder.return_none = source == "builder"
    service, *_ = build_service(
        db,
        contact.id,
        eligibility=eligibility,
        guard=guard,
        resolver=resolver,
        builder=builder,
        clock=SequenceClock(EVALUATED_AT),
    )

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)
    assert_rollback_reason(error, DeliveryPreparationDecision.INDETERMINATE, reason)
    db.rollback()
    db.expire_all()

    saved = db.get(ReminderJob, job.id)
    assert saved.status == "locked"
    assert saved.lock_token == TOKEN
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_insufficient_remaining_lease_is_indeterminate_before_dependencies(database):
    db = database.db
    _, contact, job = create_claimed_job(
        db,
        lock_expires_at=EVALUATED_AT + timedelta(seconds=4),
    )
    service, eligibility, guard, resolver, builder, _ = build_service(
        db,
        contact.id,
        clock=SequenceClock(EVALUATED_AT),
    )

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)
    assert_rollback_reason(
        error,
        DeliveryPreparationDecision.INDETERMINATE,
        DeliveryPreparationReason.INSUFFICIENT_REMAINING_LEASE,
    )
    assert eligibility.contexts == guard.contexts == resolver.calls == builder.contexts == []


@pytest.mark.parametrize(
    ("owner", "token", "clock_value", "reason"),
    [
        ("another-worker", TOKEN, EVALUATED_AT, DeliveryPreparationReason.OWNERSHIP_MISMATCH),
        (OWNER, OTHER_TOKEN, EVALUATED_AT, DeliveryPreparationReason.OWNERSHIP_MISMATCH),
        (OWNER, TOKEN, EVALUATED_AT + timedelta(minutes=3), DeliveryPreparationReason.LEASE_EXPIRED),
    ],
)
def test_initial_ownership_failure_is_typed_and_has_no_writes(database, owner, token, clock_value, reason):
    db = database.db
    _, contact, job = create_claimed_job(db)
    service, *_ = build_service(db, contact.id, clock=SequenceClock(clock_value))

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job, owner=owner, lock_token=token)
    assert_rollback_reason(error, DeliveryPreparationDecision.OWNERSHIP_LOST, reason)
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


@pytest.mark.parametrize(
    "mutator",
    [
        lambda job: setattr(job, "locked_by", None),
        lambda job: setattr(job, "lock_token", None),
        lambda job: setattr(job, "lock_expires_at", None),
        lambda job: setattr(job, "attempt_count", None),
        lambda job: setattr(job, "max_attempts", 0),
    ],
)
def test_partial_lease_and_invalid_attempt_state_fail_closed(database, mutator):
    db = database.db
    _, contact, job = create_claimed_job(db)
    db.execute(text("PRAGMA ignore_check_constraints = ON"))
    mutator(job)
    db.flush()
    db.commit()
    db.execute(text("PRAGMA ignore_check_constraints = OFF"))
    db.commit()
    service, *_ = build_service(db, contact.id, clock=SequenceClock(EVALUATED_AT))

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)
    assert error.value.result.disposition is DeliveryPreparationDecision.INVALID_STATE
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


@pytest.mark.parametrize(
    ("status", "decision", "reason"),
    [
        ("pending", DeliveryPreparationDecision.NOT_PREPARABLE, DeliveryPreparationReason.CLAIM_REQUIRED),
        ("sent", DeliveryPreparationDecision.NOT_PREPARABLE, DeliveryPreparationReason.JOB_TERMINAL),
        ("skipped", DeliveryPreparationDecision.NOT_PREPARABLE, DeliveryPreparationReason.JOB_TERMINAL),
        ("cancelled", DeliveryPreparationDecision.NOT_PREPARABLE, DeliveryPreparationReason.JOB_TERMINAL),
        ("expired", DeliveryPreparationDecision.NOT_PREPARABLE, DeliveryPreparationReason.JOB_TERMINAL),
        ("failed", DeliveryPreparationDecision.NOT_PREPARABLE, DeliveryPreparationReason.JOB_RECOVERY_NOT_DEFINED),
    ],
)
def test_non_preparable_status_matrix_is_read_only(database, status, decision, reason):
    db = database.db
    _, contact, job = create_claimed_job(db, status=status)
    service, eligibility, guard, resolver, builder, clock = build_service(db, contact.id)

    result = prepare(service, job)

    assert result.disposition is decision
    assert result.primary_reason is reason
    assert eligibility.contexts == guard.contexts == resolver.calls == builder.contexts == []
    assert clock.calls == []


def test_ready_status_is_invalid_state(database):
    db = database.db
    _, contact, job = create_claimed_job(db, status="ready")
    service, *_ = build_service(db, contact.id)
    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)
    assert_rollback_reason(
        error,
        DeliveryPreparationDecision.INVALID_STATE,
        DeliveryPreparationReason.READY_STATE_INVALID,
    )


def test_tenant_and_environment_scope_are_indistinguishable_from_missing(database):
    db = database.db
    other_workspace, _, _ = create_claimed_job(db, suffix="other")
    _, contact, job = create_claimed_job(db, suffix="target")
    service, eligibility, guard, resolver, builder, clock = build_service(db, contact.id)

    cross_workspace = prepare(service, job, workspace_id=other_workspace.id)
    wrong_environment = prepare(service, job, environment="development")

    assert cross_workspace.primary_reason is DeliveryPreparationReason.JOB_NOT_FOUND_OR_NOT_VISIBLE
    assert wrong_environment.primary_reason is DeliveryPreparationReason.JOB_NOT_FOUND_OR_NOT_VISIBLE
    assert eligibility.contexts == guard.contexts == resolver.calls == builder.contexts == []
    assert clock.calls == []


def test_context_snapshot_and_dependency_mismatches_fail_closed(database):
    db = database.db
    _, contact, job = create_claimed_job(db)
    cases = []
    cases.append(build_service(db, contact.id, resolver=StubContextResolver(contact.id, overrides={"workspace_id": 999})))
    cases.append(build_service(db, contact.id, builder=StubSnapshotBuilder(overrides={"environment": "development"})))
    malformed_eligibility = StubEligibilityService()
    malformed_eligibility.override_result = object()
    cases.append(build_service(db, contact.id, eligibility=malformed_eligibility))
    malformed_guard = StubDeliveryGuard()
    malformed_guard.override_result = object()
    cases.append(build_service(db, contact.id, guard=malformed_guard))

    for service, *_ in cases:
        db.rollback()
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare(service, job)
        assert error.value.result.disposition is DeliveryPreparationDecision.INVALID_STATE
        assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


@pytest.mark.parametrize("dependency", ["eligibility", "guard", "resolver", "builder"])
def test_dependency_exceptions_propagate_without_conversion(database, dependency):
    db = database.db
    _, contact, job = create_claimed_job(db)
    eligibility = StubEligibilityService()
    guard = StubDeliveryGuard()
    resolver = StubContextResolver(contact.id)
    builder = StubSnapshotBuilder()
    target = {"eligibility": eligibility, "guard": guard, "resolver": resolver, "builder": builder}[dependency]
    target.error = RuntimeError(f"{dependency} unavailable")
    service, *_ = build_service(
        db, contact.id, eligibility=eligibility, guard=guard, resolver=resolver, builder=builder,
        clock=SequenceClock(EVALUATED_AT),
    )

    with pytest.raises(RuntimeError, match="unavailable"):
        prepare(service, job)
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_already_prepared_is_read_only_and_resolves_only_canonical_context(database):
    db = database.db
    _, contact, job = create_claimed_job(db)
    service, *_ = build_service(db, contact.id)
    first = prepare(service, job)
    db.commit()
    db.commit_calls = 0
    service, eligibility, guard, resolver, builder, clock = build_service(db, contact.id)

    second = prepare(service, job)

    assert second.disposition is DeliveryPreparationDecision.ALREADY_PREPARED
    assert second.outbound_message_id == first.outbound_message_id
    assert not second.reconciled_existing_outbox
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1
    assert eligibility.contexts == guard.contexts == builder.contexts == []
    assert resolver.calls == [(job.id, EVALUATED_AT)]
    assert clock.calls == [EVALUATED_AT]
    assert db.commit_calls == 0


def test_inconsistent_existing_outbox_fails_closed_without_repair(database):
    db = database.db
    _, contact, job = create_claimed_job(db)
    service, *_ = build_service(db, contact.id)
    result = prepare(service, job)
    db.commit()
    outbound = db.get(OutboundMessage, result.outbound_message_id)
    outbound.environment = "development"
    db.commit()

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(build_service(db, contact.id)[0], job)
    assert_rollback_reason(
        error,
        DeliveryPreparationDecision.INVALID_STATE,
        DeliveryPreparationReason.OUTBOX_CONFLICT,
    )
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1


def test_consistent_insert_conflict_reconciles_one_outbox(database):
    db = database.db
    _, contact, job = create_claimed_job(db)
    service_holder = {}

    def insert_before_write(context):
        snapshot = StubSnapshotBuilder().build(context=context)
        db.execute(insert(OutboundMessage).values(**inserted_outbox_values(service_holder["service"], snapshot, job)))

    builder = StubSnapshotBuilder(callback=insert_before_write)
    service, *_ = build_service(db, contact.id, builder=builder)
    service_holder["service"] = service

    result = prepare(service, job)
    db.expire_all()

    assert result.disposition is DeliveryPreparationDecision.ALREADY_PREPARED
    assert result.reconciled_existing_outbox
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1
    assert db.get(ReminderJob, job.id).status == "sent_to_outbox"


def test_inconsistent_insert_conflict_is_invalid_and_never_duplicates(database):
    db = database.db
    _, contact, job = create_claimed_job(db)
    service_holder = {}

    def insert_before_write(context):
        snapshot = StubSnapshotBuilder(overrides={"body": "Different"}).build(context=context)
        db.execute(insert(OutboundMessage).values(**inserted_outbox_values(service_holder["service"], snapshot, job)))

    builder = StubSnapshotBuilder(callback=insert_before_write)
    service, *_ = build_service(db, contact.id, builder=builder)
    service_holder["service"] = service

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)
    assert_rollback_reason(
        error,
        DeliveryPreparationDecision.INVALID_STATE,
        DeliveryPreparationReason.OUTBOX_CONFLICT,
    )
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1


def test_final_lease_expiry_rolls_back_savepoint_insert(database):
    db = database.db
    _, contact, job = create_claimed_job(
        db,
        lock_expires_at=EVALUATED_AT + timedelta(seconds=10),
    )
    service, *_ = build_service(
        db,
        contact.id,
        clock=SequenceClock(EVALUATED_AT, EVALUATED_AT + timedelta(seconds=11)),
    )

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, job)
    assert_rollback_reason(
        error,
        DeliveryPreparationDecision.OWNERSHIP_LOST,
        DeliveryPreparationReason.OWNERSHIP_LOST,
    )
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0
    db.rollback()
    db.expire_all()
    saved = db.get(ReminderJob, job.id)
    assert saved.status == "locked"
    assert saved.lock_token == TOKEN


def test_external_rollback_reverts_blocked_status_and_lease_cleanup(database):
    db = database.db
    _, contact, job = create_claimed_job(db)
    service, *_ = build_service(
        db,
        contact.id,
        eligibility=StubEligibilityService(DeliveryEligibilityDecision.NOT_ELIGIBLE),
    )
    prepare(service, job)
    db.rollback()
    db.expire_all()

    restored = db.get(ReminderJob, job.id)
    assert restored.status == "locked"
    assert restored.failure_reason is None
    assert restored.lock_token == TOKEN


def test_idempotency_key_contract_is_stable_private_and_namespaced():
    first = DeliveryPreparationService.build_idempotency_key("sensitive-original-value")
    repeated = DeliveryPreparationService.build_idempotency_key("sensitive-original-value")
    second = DeliveryPreparationService.build_idempotency_key("another-value")

    assert first == repeated
    assert first != second
    assert first.startswith("reminder-job:") and first.endswith(":delivery:v1")
    assert len(first.split(":" )[1]) == 64
    assert "sensitive-original-value" not in first
    assert DESTINATION not in first


def test_template_snapshot_is_copied_without_raw_payload_or_ownership_data(database):
    db = database.db
    workspace, contact, job = create_claimed_job(db)
    fingerprint = "a" * 64
    template = MessageTemplate(
        workspace_id=workspace.id,
        channel="whatsapp",
        provider="meta",
        template_key="appointment_reminder_v1",
        provider_template_id="provider-template-id",
        provider_template_name="appointment_reminder_v1",
        language="pt_BR",
        category="utility",
        purpose="appointment_reminder",
        version=1,
        internal_status="active",
        provider_status="approved",
        environment="staging",
        provider_account_reference="account-reference",
        content_fingerprint=fingerprint,
        rendering_version="restricted-components-v1",
        variable_schema={},
        components=[
            {"type": "body", "parameters": [{"position": 1, "value_template": "Consulta"}]}
        ],
    )
    db.add(template)
    db.flush()
    resolver = StubContextResolver(
        contact.id,
        overrides={
            "message_template_id": template.id,
            "template_content_fingerprint": fingerprint,
            "provider_template_id": "provider-template-id",
            "provider_template_name": "appointment_reminder_v1",
            "destination_normalization_version": "whatsapp-e164-v1",
            "template_variable_schema": {},
            "template_component_definitions": (
                {"type": "body", "parameters": [{"position": 1, "value_template": "Consulta"}]},
            ),
            "rendering_version": "restricted-components-v1",
            "job_idempotency_key": job.idempotency_key,
        },
    )
    builder = StubSnapshotBuilder(
        overrides={
            "message_type": "template",
            "body": None,
            "template_name": "appointment_reminder_v1",
            "template_language": "pt_BR",
            "template_components": ({"type": "body", "parameters": [{"text": "Consulta"}]},),
            "message_template_id": template.id,
            "template_version": 1,
            "template_content_fingerprint": fingerprint,
            "recipient_role": "patient",
            "destination_normalization_version": "whatsapp-e164-v1",
            "provider_template_id": "provider-template-id",
            "rendering_version": "restricted-components-v1",
            "rendered_components_fingerprint": "b" * 64,
            "idempotency_key": DeliveryPreparationService.build_idempotency_key(
                job.idempotency_key
            ),
        }
    )
    service, *_ = build_service(db, contact.id, resolver=resolver, builder=builder)

    result = prepare(service, job)
    outbound = db.get(OutboundMessage, result.outbound_message_id)

    assert outbound.message_type == "template"
    assert outbound.template_name == "appointment_reminder_v1"
    assert outbound.template_language == "pt_BR"
    assert outbound.template_components == [{"type": "body", "parameters": [{"text": "Consulta"}]}]
    assert outbound.raw_payload is None
    serialized = repr(outbound.template_components)
    assert TOKEN not in serialized and OWNER not in serialized


def test_service_has_no_operational_integrations_or_internal_commit_contract():
    source = inspect.getsource(DeliveryPreparationService)
    assert not any(
        forbidden in source
        for forbidden in (
            "WhatsAppService",
            "requests",
            "httpx",
            "scheduler",
            "provider_client",
            "self.db.commit(",
            "self.db.rollback(",
            "self.db.close(",
        )
    )
