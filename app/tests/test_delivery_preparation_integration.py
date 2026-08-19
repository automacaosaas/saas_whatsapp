from __future__ import annotations

import inspect
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.channel_policy_rule import ChannelPolicyRule
from app.models.consent_log import ConsentLog
from app.models.contact import Contact
from app.models.event import Event
from app.models.message_template import MessageTemplate
from app.models.notification_recipient import NotificationRecipient
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.delivery_preparation_composition import create_delivery_preparation_service
from app.services.delivery_preparation_context_resolver import (
    DeliveryPreparationContextResolutionError,
    DeliveryPreparationContextResolver,
)
from app.services.delivery_preparation_service import (
    DeliveryPreparationDecision,
    DeliveryPreparationGuardEvidence,
    DeliveryPreparationReason,
    DeliveryPreparationRollbackRequired,
    build_delivery_idempotency_key,
)
from app.services.destination_guard import (
    DESTINATION_POLICY_VERSION,
    DestinationNumberKind,
    DestinationPolicyEvidence,
    DestinationPolicyState,
)
from app.services.provider_capability_guard import (
    PROVIDER_CAPABILITY_VERSION,
    PROVIDER_FEATURE_FLAG_VERSION,
    PROVIDER_KILL_SWITCH_VERSION,
    PROVIDER_RATE_STATE_VERSION,
    PROVIDER_READINESS_SOURCE_VERSION,
    ProviderCapabilityEvidence,
    ProviderFeatureState,
    ProviderKillSwitchState,
    ProviderRateState,
    ProviderReadinessState,
)
from app.services.delivery_preparation_snapshot_builder import DeliveryPreparationSnapshotBuilder
from app.utils.datetime_utils import UTC


EVALUATED_AT = datetime(2026, 7, 22, 15, 0, tzinfo=UTC)
OWNER = "integration-worker"
TOKEN = "11111111-1111-4111-8111-111111111111"
DESTINATION = "+5511999999999"
ACCOUNT_REFERENCE = "meta-account-staging"
ROUTE_KEY = "meta-staging-primary"
FINGERPRINT = "a" * 64
PURPOSE_CONFIG = {
    "appointment_reminder": ("reminder", "utility"),
    "appointment_confirmation": ("confirmation", "utility"),
    "reschedule": ("transactional", "utility"),
    "follow_up": ("support", "utility"),
    "marketing_campaign": ("marketing", "marketing"),
}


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


class FixedClock:
    def __init__(self, value: datetime = EVALUATED_AT):
        self.value = value
        self.calls: list[datetime] = []

    def __call__(self) -> datetime:
        self.calls.append(self.value)
        return self.value


class StaticPreparationGuardEvidenceResolver:
    def __init__(self):
        self.calls = []

    def resolve(self, *, context, evaluated_at):
        self.calls.append((context, evaluated_at))
        destination_evidence = DestinationPolicyEvidence(
            workspace_id=context.workspace_id,
            environment=context.environment,
            channel=context.channel,
            destination=context.destination,
            normalization_version=context.destination_normalization_version,
            policy_version=DESTINATION_POLICY_VERSION,
            available=True,
            environment_state=DestinationPolicyState.ALLOWED,
            region_state=DestinationPolicyState.ALLOWED,
            number_kind=DestinationNumberKind.TEST,
            test_number_state=DestinationPolicyState.ALLOWED,
            real_destination_state=DestinationPolicyState.BLOCKED,
            evaluated_at=evaluated_at,
            valid_until=evaluated_at + timedelta(minutes=1),
        )
        provider_evidence = ProviderCapabilityEvidence(
            workspace_id=context.workspace_id,
            environment=context.environment,
            channel=context.channel,
            message_type="template",
            provider=context.template_provider,
            provider_account_reference=context.provider_account_reference,
            provider_route_key=context.provider_route_key,
            provider_template_id=context.provider_template_id,
            provider_template_name=context.provider_template_name,
            capability_version=PROVIDER_CAPABILITY_VERSION,
            source_version=PROVIDER_READINESS_SOURCE_VERSION,
            available=True,
            supported_message_types=("template",),
            supported_languages=(context.template_language,),
            supported_rendering_versions=(context.rendering_version,),
            supported_component_types=("header", "body"),
            environment_state=ProviderReadinessState.READY,
            capability_state=ProviderReadinessState.READY,
            account_state=ProviderReadinessState.READY,
            route_state=ProviderReadinessState.READY,
            template_state=ProviderReadinessState.READY,
            kill_switch_state=ProviderKillSwitchState.INACTIVE,
            feature_state=ProviderFeatureState.ENABLED,
            rate_state=ProviderRateState.READY,
            kill_switch_version=PROVIDER_KILL_SWITCH_VERSION,
            feature_flag_version=PROVIDER_FEATURE_FLAG_VERSION,
            rate_state_version=PROVIDER_RATE_STATE_VERSION,
            capability_evaluated_at=evaluated_at,
            capability_valid_until=evaluated_at + timedelta(minutes=5),
            kill_switch_evaluated_at=evaluated_at,
            kill_switch_valid_until=evaluated_at + timedelta(minutes=1),
            feature_evaluated_at=evaluated_at,
            feature_valid_until=evaluated_at + timedelta(minutes=1),
            rate_evaluated_at=evaluated_at,
            rate_valid_until=evaluated_at + timedelta(minutes=1),
        )
        return DeliveryPreparationGuardEvidence(
            evaluated_at=evaluated_at,
            destination_policy_evidence=destination_evidence,
            provider_capability_evidence=provider_evidence,
        )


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
        autoflush=True,
        expire_on_commit=False,
        future=True,
    )
    Base.metadata.create_all(engine)
    try:
        with session_local() as db:
            yield SimpleNamespace(engine=engine, session_local=session_local, db=db)
    finally:
        engine.dispose()


def create_graph(
    db: TrackingSession,
    suffix: str = "a",
    *,
    purpose: str = "appointment_reminder",
    environment: str = "staging",
    consent_status: str = "granted",
    policy_effect: str = "allow",
    template_variable_schema: dict | None = None,
    template_components: list[dict] | None = None,
    template_last_synced_at: datetime | None = None,
    recipient_destination: str | None = DESTINATION,
    evaluated_at: datetime = EVALUATED_AT,
):
    consent_type, category = PURPOSE_CONFIG[purpose]
    template_last_synced_at = template_last_synced_at or evaluated_at - timedelta(minutes=1)
    workspace = Workspace(name=f"Integration {suffix}", type="business")
    db.add(workspace)
    db.flush()
    contact = Contact(
        workspace_id=workspace.id,
        name=f"Contact {suffix}",
        phone=DESTINATION,
        email=f"integration-{suffix}@example.test",
        kind="client",
    )
    db.add(contact)
    db.flush()
    event_model = Event(
        workspace_id=workspace.id,
        primary_contact_id=contact.id,
        type="appointment",
        status="scheduled",
        title=f"Appointment {suffix}",
        starts_at=evaluated_at + timedelta(hours=2),
        timezone="America/Sao_Paulo",
    )
    db.add(event_model)
    db.flush()
    recipient = NotificationRecipient(
        workspace_id=workspace.id,
        event_id=event_model.id,
        contact_id=contact.id,
        role="patient",
        channel="whatsapp",
        destination=recipient_destination,
        destination_normalization_version="whatsapp-e164-v1",
        status="active",
        requires_response=True,
        response_status="awaiting_response",
        created_at=evaluated_at - timedelta(days=1),
        updated_at=evaluated_at - timedelta(minutes=1),
    )
    db.add(recipient)
    db.flush()
    template_key = f"template-{suffix}"
    rule = ReminderRule(
        workspace_id=workspace.id,
        event_id=event_model.id,
        notification_recipient_id=recipient.id,
        type="before_event",
        status="active",
        channel="whatsapp",
        template_key=template_key,
        max_attempts=3,
    )
    db.add(rule)
    db.flush()
    template = MessageTemplate(
        workspace_id=workspace.id,
        channel="whatsapp",
        provider="meta",
        template_key=template_key,
        provider_template_id=f"provider-id-{suffix}",
        provider_template_name=f"provider_name_{suffix}",
        language="pt_BR",
        category=category,
        purpose=purpose,
        version=1,
        internal_status="active",
        provider_status="approved",
        environment=environment,
        provider_account_reference=ACCOUNT_REFERENCE,
        content_fingerprint=FINGERPRINT,
        variable_schema={} if template_variable_schema is None else template_variable_schema,
        components=template_components or [
            {
                "type": "body",
                "parameters": [{"position": 1, "value_template": "Lembrete de consulta"}],
            }
        ],
        rendering_version="restricted-components-v1",
        approved_at=evaluated_at - timedelta(days=1),
        last_synced_at=template_last_synced_at,
        valid_from=evaluated_at - timedelta(days=1),
        valid_until=evaluated_at + timedelta(days=1),
    )
    db.add(template)
    db.flush()
    consent = ConsentLog(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel="whatsapp",
        destination=DESTINATION,
        consent_type=consent_type,
        status=consent_status,
        source="system",
        captured_at=evaluated_at - timedelta(days=1),
        revoked_at=evaluated_at - timedelta(minutes=5) if consent_status == "revoked" else None,
        expires_at=evaluated_at + timedelta(days=1),
    )
    policy = ChannelPolicyRule(
        workspace_id=workspace.id,
        channel="whatsapp",
        purpose=purpose,
        recipient_role="patient",
        environment=environment,
        effect=policy_effect,
        status="active",
        effective_from=evaluated_at - timedelta(days=1),
        effective_until=evaluated_at + timedelta(days=1),
        source="system",
    )
    db.add_all((consent, policy))
    db.flush()
    job = ReminderJob(
        workspace_id=workspace.id,
        event_id=event_model.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status="locked",
        channel="whatsapp",
        scheduled_for=evaluated_at - timedelta(minutes=5),
        environment=environment,
        purpose=purpose,
        message_template_id=template.id,
        provider="meta",
        provider_account_reference=ACCOUNT_REFERENCE,
        provider_route_key=ROUTE_KEY,
        locked_at=evaluated_at - timedelta(minutes=1),
        locked_by=OWNER,
        lock_expires_at=evaluated_at + timedelta(minutes=10),
        lock_token=TOKEN,
        attempt_count=1,
        max_attempts=3,
        last_attempt_at=evaluated_at - timedelta(minutes=1),
        next_attempt_at=None,
        idempotency_key=f"job:{suffix}:{purpose}:{environment}",
        template_key=template_key,
    )
    db.add(job)
    db.commit()
    db.commit_calls = 0
    db.rollback_calls = 0
    return SimpleNamespace(
        workspace=workspace,
        contact=contact,
        event=event_model,
        recipient=recipient,
        rule=rule,
        template=template,
        consent=consent,
        policy=policy,
        job=job,
        evaluated_at=evaluated_at,
    )


def build_concrete_service(db: Session, clock: FixedClock | None = None):
    clock = clock or FixedClock()
    return create_delivery_preparation_service(
        db,
        eligibility_max_age=timedelta(minutes=5),
        template_provider_status_max_age=timedelta(hours=1),
        minimum_remaining_lease=timedelta(minutes=1),
        dispatch_max_attempts=4,
        sqlite_clock=clock,
        guard_evidence_resolver=StaticPreparationGuardEvidenceResolver(),
    ), clock


def prepare(service, graph):
    return service.prepare_claimed_job(
        workspace_id=graph.workspace.id,
        job_id=graph.job.id,
        environment=graph.job.environment,
        owner=OWNER,
        lock_token=TOKEN,
    )


def add_opt_out(db: TrackingSession, graph) -> None:
    db.add(
        OptOutLog(
            workspace_id=graph.workspace.id,
            contact_id=graph.contact.id,
            channel="whatsapp",
            destination=DESTINATION,
            scope="reminder",
            action="opted_out",
            source="system",
            captured_at=graph.evaluated_at - timedelta(minutes=2),
            effective_at=graph.evaluated_at - timedelta(minutes=2),
        )
    )
    db.commit()
    db.commit_calls = 0


def assert_outbox_snapshot(
    outbound: OutboundMessage,
    graph,
    *,
    expected_evaluated_at: datetime | None = None,
) -> None:
    expected_evaluated_at = expected_evaluated_at or graph.evaluated_at
    assert outbound.workspace_id == graph.workspace.id
    assert outbound.reminder_job_id == graph.job.id
    assert outbound.destination == DESTINATION
    assert outbound.channel == "whatsapp"
    assert outbound.environment == graph.job.environment
    assert outbound.purpose == graph.job.purpose
    assert outbound.provider == graph.job.provider
    assert outbound.provider_account_reference == graph.job.provider_account_reference
    assert outbound.provider_route_key == graph.job.provider_route_key
    assert outbound.message_template_id == graph.template.id
    assert outbound.template_version == graph.template.version
    assert outbound.template_content_fingerprint == graph.template.content_fingerprint
    assert outbound.template_name == graph.template.provider_template_name
    assert outbound.template_language == graph.template.language
    assert outbound.message_type == "template"
    assert outbound.body is None
    assert outbound.recipient_role == graph.recipient.role
    assert outbound.destination_normalization_version == "whatsapp-e164-v1"
    assert outbound.provider_template_id == graph.template.provider_template_id
    assert outbound.rendering_version == "restricted-components-v1"
    assert outbound.template_components == [
        {
            "type": "body",
            "parameters": [
                {"position": 1, "value_type": "text", "value": "Lembrete de consulta"}
            ],
        }
    ]
    assert len(outbound.rendered_components_fingerprint) == 64
    assert outbound.eligibility_evaluated_at == expected_evaluated_at
    assert outbound.idempotency_key == build_delivery_idempotency_key(graph.job.idempotency_key)
    assert outbound.status == "pending"
    assert outbound.attempt_count == 0
    assert outbound.max_attempts == 4
    assert outbound.next_attempt_at == expected_evaluated_at
    assert outbound.last_error is None
    assert outbound.provider_message_id is None
    assert outbound.user_id is None
    assert outbound.reminder_id is None
    assert outbound.phone_number is None
    assert outbound.raw_payload is None


def test_composition_uses_one_session_and_requires_every_policy(database):
    db = database.db
    service, _ = build_concrete_service(db)
    eligibility = service._eligibility_service

    assert service.db is db
    assert service._context_resolver.db is db
    assert service._delivery_guard._db is db
    assert eligibility._opt_out_guard._opt_out_service.db is db
    assert eligibility._consent_guard._consent_log_service.db is db
    assert eligibility._channel_policy_guard._policy_service.db is db
    assert eligibility._template_guard.template_service.db is db
    assert not hasattr(service._snapshot_builder, "db")
    assert isinstance(service._context_resolver, DeliveryPreparationContextResolver)
    assert isinstance(service._snapshot_builder, DeliveryPreparationSnapshotBuilder)

    parameters = inspect.signature(create_delivery_preparation_service).parameters
    for name in (
        "eligibility_max_age",
        "template_provider_status_max_age",
        "minimum_remaining_lease",
        "dispatch_max_attempts",
        "sqlite_clock",
        "guard_evidence_resolver",
    ):
        assert parameters[name].default is inspect.Parameter.empty


def test_real_happy_path_preserves_order_context_clock_and_complete_snapshot(database, monkeypatch):
    db = database.db
    graph = create_graph(db, "happy")
    service, clock = build_concrete_service(db)
    order: list[str] = []
    captured: dict[str, object] = {}

    original_resolve = DeliveryPreparationContextResolver.resolve
    original_builder = DeliveryPreparationSnapshotBuilder.build
    original_eligibility = service._eligibility_service.evaluate
    original_guard = service._delivery_guard.evaluate
    original_evidence = service._guard_evidence_resolver.resolve
    original_destination_guard = service._destination_guard.evaluate
    original_provider_guard = service._provider_capability_guard.evaluate
    original_rendering = service._template_rendering_pipeline.build
    original_insert = service._insert_outbox
    original_finalize = service._conditional_finalize

    def resolve_spy(resolver, **kwargs):
        order.append("resolver")
        captured["resolver_arguments"] = kwargs
        context = original_resolve(resolver, **kwargs)
        captured["context"] = context
        return context

    def eligibility_spy(context):
        order.append("eligibility")
        captured["eligibility_context"] = context
        result = original_eligibility(context)
        captured["eligibility_result"] = result
        return result

    def guard_spy(context):
        order.append("guard")
        captured["guard_context"] = context
        result = original_guard(context)
        captured["guard_result"] = result
        return result

    def evidence_spy(**kwargs):
        order.append("evidence")
        captured["evidence_arguments"] = kwargs
        return original_evidence(**kwargs)

    def destination_guard_spy(context, evaluated_at):
        order.append("destination_guard")
        captured["destination_guard_context"] = context
        result = original_destination_guard(context, evaluated_at)
        captured["destination_guard_result"] = result
        return result

    def provider_guard_spy(context, evaluated_at):
        order.append("provider_guard")
        captured["provider_guard_context"] = context
        result = original_provider_guard(context, evaluated_at)
        captured["provider_guard_result"] = result
        return result

    def rendering_spy(**kwargs):
        order.append("rendering")
        captured["rendering_arguments"] = kwargs
        return original_rendering(**kwargs)

    def builder_spy(builder, **kwargs):
        order.append("builder")
        captured["builder_arguments"] = kwargs
        snapshot = original_builder(builder, **kwargs)
        captured["snapshot"] = snapshot
        return snapshot

    def insert_spy(snapshot, idempotency_key):
        order.append("insert")
        return original_insert(snapshot, idempotency_key)

    def finalize_spy(*args, **kwargs):
        order.append("finalize")
        return original_finalize(*args, **kwargs)

    monkeypatch.setattr(DeliveryPreparationContextResolver, "resolve", resolve_spy)
    monkeypatch.setattr(service._eligibility_service, "evaluate", eligibility_spy)
    monkeypatch.setattr(service._delivery_guard, "evaluate", guard_spy)
    monkeypatch.setattr(service._guard_evidence_resolver, "resolve", evidence_spy)
    monkeypatch.setattr(service._destination_guard, "evaluate", destination_guard_spy)
    monkeypatch.setattr(service._provider_capability_guard, "evaluate", provider_guard_spy)
    monkeypatch.setattr(service._template_rendering_pipeline, "build", rendering_spy)
    monkeypatch.setattr(DeliveryPreparationSnapshotBuilder, "build", builder_spy)
    monkeypatch.setattr(service, "_insert_outbox", insert_spy)
    monkeypatch.setattr(service, "_conditional_finalize", finalize_spy)

    result = prepare(service, graph)
    outbound = db.get(OutboundMessage, result.outbound_message_id)
    db.refresh(graph.job)

    assert result.disposition is DeliveryPreparationDecision.PREPARED
    assert order == [
        "resolver",
        "eligibility",
        "guard",
        "evidence",
        "destination_guard",
        "provider_guard",
        "rendering",
        "builder",
        "insert",
        "finalize",
    ]
    assert captured["resolver_arguments"]["evaluated_at"] == EVALUATED_AT
    context = captured["context"]
    eligibility_context = captured["eligibility_context"]
    guard_context = captured["guard_context"]
    evidence_arguments = captured["evidence_arguments"]
    destination_guard_context = captured["destination_guard_context"]
    provider_guard_context = captured["provider_guard_context"]
    rendering_arguments = captured["rendering_arguments"]
    builder_arguments = captured["builder_arguments"]
    snapshot = captured["snapshot"]
    assert context.evaluated_at == eligibility_context.evaluated_at == guard_context.evaluated_at
    assert evidence_arguments["evaluated_at"] == EVALUATED_AT
    assert destination_guard_context.phase.value == "preparation"
    assert provider_guard_context.phase.value == "preparation"
    assert rendering_arguments["evaluated_at"] == EVALUATED_AT
    assert builder_arguments["evaluated_at"] == snapshot.eligibility_evaluated_at == EVALUATED_AT
    assert builder_arguments["eligibility_result"] is captured["eligibility_result"]
    assert builder_arguments["guard_result"] is captured["guard_result"]
    assert context.destination == eligibility_context.destination == guard_context.destination
    assert context.purpose == eligibility_context.purpose == guard_context.purpose
    assert context.provider_route_key == guard_context.provider_route == snapshot.provider_route_key
    assert_outbox_snapshot(outbound, graph)
    assert graph.job.status == "sent_to_outbox"
    assert graph.job.attempt_count == 1
    assert graph.job.locked_at is None
    assert graph.job.locked_by is None
    assert graph.job.lock_token is None
    assert graph.job.lock_expires_at is None
    assert db.commit_calls == db.rollback_calls == 0
    assert clock.calls == [EVALUATED_AT, EVALUATED_AT]
    for sensitive in (DESTINATION, ACCOUNT_REFERENCE, ROUTE_KEY, FINGERPRINT, graph.job.idempotency_key, TOKEN, OWNER):
        assert sensitive not in repr(context)
        assert sensitive not in repr(snapshot)
        assert sensitive not in repr(result)


def test_prepared_is_controlled_by_caller_rollback(database):
    db = database.db
    graph = create_graph(db, "rollback")
    service, _ = build_concrete_service(db)

    assert prepare(service, graph).disposition is DeliveryPreparationDecision.PREPARED
    db.rollback()

    with database.session_local() as verification:
        job = verification.get(ReminderJob, graph.job.id)
        assert job.status == "locked"
        assert job.lock_token == TOKEN
        assert verification.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_inactive_recipient_is_blocked_before_rendering(database, monkeypatch):
    db = database.db
    graph = create_graph(db, "inactive-recipient")
    graph.recipient.status = "cancelled"
    graph.recipient.updated_at = EVALUATED_AT - timedelta(seconds=30)
    db.commit()
    service, _ = build_concrete_service(db)
    monkeypatch.setattr(
        service._template_rendering_pipeline,
        "build",
        lambda **_kwargs: pytest.fail("rendering must not run"),
    )

    result = prepare(service, graph)

    assert result.disposition is DeliveryPreparationDecision.BLOCKED
    assert result.primary_reason is DeliveryPreparationReason.DESTINATION_GUARD_BLOCKED
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_recipient_changed_after_evaluation_fails_closed_before_rendering(database, monkeypatch):
    db = database.db
    graph = create_graph(db, "changed-recipient")
    graph.recipient.updated_at = EVALUATED_AT + timedelta(seconds=1)
    db.commit()
    service, _ = build_concrete_service(db)
    monkeypatch.setattr(
        service._template_rendering_pipeline,
        "build",
        lambda **_kwargs: pytest.fail("rendering must not run"),
    )

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, graph)

    assert error.value.result.disposition is DeliveryPreparationDecision.INVALID_STATE
    assert error.value.result.primary_reason is DeliveryPreparationReason.CONTEXT_INVALID
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


@pytest.mark.parametrize("blocker", ["opt_out", "consent", "policy", "template"])
def test_real_compliance_blockers_skip_without_outbox(database, blocker):
    db = database.db
    graph = create_graph(
        db,
        f"blocked-{blocker}",
        consent_status="revoked" if blocker == "consent" else "granted",
        policy_effect="deny" if blocker == "policy" else "allow",
        template_variable_schema=(
            {"body": [{"name": "appointment_date", "required": True}]}
            if blocker == "template"
            else None
        ),
    )
    if blocker == "opt_out":
        add_opt_out(db, graph)
    service, _ = build_concrete_service(db)

    result = prepare(service, graph)
    db.refresh(graph.job)

    assert result.disposition is DeliveryPreparationDecision.BLOCKED
    assert result.primary_reason is DeliveryPreparationReason.ELIGIBILITY_NOT_ELIGIBLE
    assert graph.job.status == "skipped"
    assert graph.job.attempt_count == 1
    assert graph.job.lock_token is None
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_production_is_blocked_by_real_delivery_guard(database):
    db = database.db
    graph = create_graph(db, "production", environment="production")
    service, _ = build_concrete_service(db)

    result = prepare(service, graph)

    assert result.disposition is DeliveryPreparationDecision.BLOCKED
    assert result.primary_reason is DeliveryPreparationReason.DELIVERY_GUARD_BLOCKED
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_stale_template_is_real_indeterminate_and_requires_rollback(database):
    db = database.db
    graph = create_graph(
        db,
        "stale",
        template_last_synced_at=EVALUATED_AT - timedelta(hours=2),
    )
    service, _ = build_concrete_service(db)

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, graph)
    assert error.value.result.disposition is DeliveryPreparationDecision.INDETERMINATE
    assert error.value.result.primary_reason is DeliveryPreparationReason.ELIGIBILITY_INDETERMINATE
    db.rollback()

    with database.session_local() as verification:
        job = verification.get(ReminderJob, graph.job.id)
        assert job.status == "locked"
        assert job.lock_token == TOKEN
        assert verification.scalar(select(func.count()).select_from(OutboundMessage)) == 0


@pytest.mark.parametrize("invalid_source", ["purpose", "template", "route", "destination"])
def test_legacy_or_incomplete_canonical_sources_fail_closed(database, invalid_source):
    db = database.db
    graph = create_graph(db, f"invalid-{invalid_source}")
    if invalid_source == "purpose":
        graph.job.purpose = None
    elif invalid_source == "template":
        graph.job.message_template_id = None
    elif invalid_source == "route":
        graph.job.provider = None
        graph.job.provider_account_reference = None
        graph.job.provider_route_key = None
    else:
        graph.recipient.destination = None
        graph.recipient.destination_normalization_version = None
    db.commit()
    db.commit_calls = 0
    service, _ = build_concrete_service(db)

    with pytest.raises(DeliveryPreparationContextResolutionError):
        prepare(service, graph)
    db.rollback()

    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0
    db.refresh(graph.job)
    assert graph.job.status == "locked"
    assert graph.job.lock_token == TOKEN
    if invalid_source == "destination":
        assert graph.contact.phone == DESTINATION


@pytest.mark.parametrize("purpose", tuple(PURPOSE_CONFIG))
def test_every_supported_purpose_uses_exact_template_and_outbox_binding(database, purpose):
    db = database.db
    graph = create_graph(db, purpose, purpose=purpose)
    service, _ = build_concrete_service(db)

    result = prepare(service, graph)
    outbound = db.get(OutboundMessage, result.outbound_message_id)

    assert result.disposition is DeliveryPreparationDecision.PREPARED
    assert outbound.purpose == purpose
    assert outbound.message_template_id == graph.template.id
    assert outbound.template_version == graph.template.version
    assert outbound.template_content_fingerprint == graph.template.content_fingerprint


def test_already_prepared_reuses_complete_snapshot_without_policy_or_builder(database, monkeypatch):
    db = database.db
    graph = create_graph(db, "already")
    service, _ = build_concrete_service(db)
    first = prepare(service, graph)
    db.commit()
    service, _ = build_concrete_service(db)

    monkeypatch.setattr(service._eligibility_service, "evaluate", lambda *_args, **_kwargs: pytest.fail("eligibility"))
    monkeypatch.setattr(service._delivery_guard, "evaluate", lambda *_args, **_kwargs: pytest.fail("guard"))
    monkeypatch.setattr(
        service._guard_evidence_resolver,
        "resolve",
        lambda *_args, **_kwargs: pytest.fail("evidence"),
    )
    monkeypatch.setattr(
        service._destination_guard,
        "evaluate",
        lambda *_args, **_kwargs: pytest.fail("destination guard"),
    )
    monkeypatch.setattr(
        service._provider_capability_guard,
        "evaluate",
        lambda *_args, **_kwargs: pytest.fail("provider guard"),
    )
    monkeypatch.setattr(
        DeliveryPreparationSnapshotBuilder,
        "build",
        lambda *_args, **_kwargs: pytest.fail("builder"),
    )

    second = prepare(service, graph)

    assert second.disposition is DeliveryPreparationDecision.ALREADY_PREPARED
    assert second.outbound_message_id == first.outbound_message_id
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("destination", "+5511888888888"),
        ("purpose", "follow_up"),
        ("provider_route_key", "meta-staging-secondary"),
        ("message_template_id", "alternative"),
        ("template_version", 2),
        ("template_content_fingerprint", "different-fingerprint"),
        ("template_name", "different_template"),
        ("idempotency_key", "different-idempotency"),
    ],
)
def test_already_prepared_rejects_every_immutable_binding_divergence(database, field, value):
    db = database.db
    graph = create_graph(db, f"mismatch-{field}")
    service, _ = build_concrete_service(db)
    first = prepare(service, graph)
    db.commit()
    outbound = db.get(OutboundMessage, first.outbound_message_id)
    if field == "message_template_id":
        alternative = MessageTemplate(
            workspace_id=graph.workspace.id,
            channel="whatsapp",
            provider="meta",
            template_key=f"{graph.template.template_key}-alternative",
            provider_template_id="provider-id-alternative",
            provider_template_name="provider_name_alternative",
            language="pt_BR",
            category=graph.template.category,
            purpose=graph.template.purpose,
            version=1,
            internal_status="active",
            provider_status="approved",
            environment=graph.template.environment,
            provider_account_reference=ACCOUNT_REFERENCE,
            content_fingerprint="alternative-fingerprint",
            last_synced_at=EVALUATED_AT,
        )
        db.add(alternative)
        db.flush()
        value = alternative.id
    setattr(outbound, field, value)
    db.commit()
    service, _ = build_concrete_service(db)

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(service, graph)

    assert error.value.result.disposition is DeliveryPreparationDecision.INVALID_STATE
    assert error.value.result.primary_reason is DeliveryPreparationReason.OUTBOX_CONFLICT
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1


def test_unrelated_pending_state_is_not_autoflushed_or_committed(database):
    db = database.db
    graph = create_graph(db, "no-autoflush")
    pending = Workspace(name="Unrelated pending", type="business")
    db.add(pending)
    graph.contact.name = "Uncommitted contact change"
    flushes: list[bool] = []

    def capture_flush(*_args):
        flushes.append(True)

    event.listen(db, "before_flush", capture_flush)
    try:
        result = prepare(build_concrete_service(db)[0], graph)
    finally:
        event.remove(db, "before_flush", capture_flush)

    assert result.disposition is DeliveryPreparationDecision.PREPARED
    assert flushes == []
    assert pending in db.new
    assert pending.id is None
    assert graph.contact in db.dirty
    assert db.commit_calls == db.rollback_calls == 0


def test_composition_has_no_external_or_operational_dependency():
    source = inspect.getsource(create_delivery_preparation_service)
    for forbidden in (
        "requests",
        "httpx",
        "urllib",
        "WhatsAppService",
        "scheduler",
        "dispatcher",
        "provider SDK",
        "commit(",
        "rollback(",
        "Session(",
    ):
        assert forbidden not in source
