from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
import inspect

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.api.webhook as webhook_module
import app.models  # noqa: F401
from app.core.database import Base
from app.main import app
from app.models.channel_policy_rule import ChannelPolicyRule
from app.models.consent_log import ConsentLog
from app.models.contact import Contact
from app.models.event import Event
from app.models.message_log import MessageLog
from app.models.message_template import MessageTemplate
from app.models.notification_recipient import NotificationRecipient
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.user import User
from app.models.workspace import Workspace
from app.services.channel_policy_guard import ChannelPolicyGuard
from app.services.channel_policy_service import ChannelPolicyService
from app.services.consent_guard import ConsentGuard
from app.services.consent_log_service import ConsentLogService
from app.services.delivery_eligibility_service import (
    DeliveryEligibilityContext,
    DeliveryEligibilityDecision,
    DeliveryEligibilityReason,
    DeliveryEligibilityService,
)
from app.services.message_template_service import MessageTemplateService
from app.services.opt_out_guard import OptOutGuard
from app.services.opt_out_service import OptOutService
from app.services.parser_service import ParserService
from app.services.reminder_service import ReminderService
from app.services.scheduler_service import SchedulerService
from app.services.template_guard import TemplateGuard
from app.services.whatsapp_service import WhatsAppService


EVALUATED_AT = datetime(2099, 1, 1, 12, 0, tzinfo=timezone.utc)
PROVIDER_ACCOUNT_REFERENCE = "meta-account-delivery-eligibility-safety"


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


def create_workspace(db: Session, name: str) -> Workspace:
    workspace = Workspace(name=name, type="business")
    db.add(workspace)
    db.flush()
    return workspace


def create_contact(db: Session, workspace: Workspace, phone: str) -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name=f"Contact {workspace.name}",
        phone=phone,
        email=f"{workspace.name.lower().replace(' ', '-')}@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.flush()
    return contact


def purpose_mapping(purpose: str) -> tuple[str, str]:
    mappings = {
        "appointment_reminder": ("reminder", "reminder"),
        "appointment_confirmation": ("confirmation", "transactional"),
        "reschedule": ("transactional", "transactional"),
        "follow_up": ("support", "transactional"),
        "marketing_campaign": ("marketing", "marketing"),
    }
    return mappings[purpose]


def create_template(db: Session, workspace: Workspace, purpose: str, **overrides) -> MessageTemplate:
    payload = {
        "workspace_id": workspace.id,
        "channel": "whatsapp",
        "provider": "meta",
        "template_key": purpose,
        "language": "pt-BR",
        "category": "utility" if purpose != "marketing_campaign" else "marketing",
        "purpose": purpose,
        "version": 1,
        "internal_status": "active",
        "provider_status": "approved",
        "environment": "staging",
        "provider_account_reference": PROVIDER_ACCOUNT_REFERENCE,
        "last_synced_at": EVALUATED_AT - timedelta(minutes=1),
    }
    payload.update(overrides)
    return MessageTemplateService(db).create_template(**payload)


def create_policy(db: Session, workspace: Workspace, purpose: str, effect: str = "allow") -> ChannelPolicyRule:
    return ChannelPolicyService(db).create_rule(
        workspace_id=workspace.id,
        channel="whatsapp",
        purpose=purpose,
        recipient_role="patient",
        environment="staging",
        effect=effect,
        status="active",
        effective_from=EVALUATED_AT,
        source="manual",
        reason="delivery eligibility safety fixture",
    )


def register_consent(db: Session, workspace: Workspace, contact: Contact, purpose: str, **overrides) -> ConsentLog:
    consent_type, _ = purpose_mapping(purpose)
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "consent_type": consent_type,
        "source": "manual",
        "captured_at": EVALUATED_AT - timedelta(minutes=1),
        "commit": False,
    }
    payload.update(overrides)
    return ConsentLogService(db).register_consent(**payload)


def eligible_setup(
    db: Session,
    *,
    name: str = "Delivery eligibility workspace",
    phone: str = "+15550100001",
    purpose: str = "appointment_reminder",
    include_consent: bool = True,
    include_policy: bool = True,
    include_template: bool = True,
) -> tuple[Workspace, Contact]:
    workspace = create_workspace(db, name)
    contact = create_contact(db, workspace, phone)
    if include_consent:
        register_consent(db, workspace, contact, purpose)
    if include_policy:
        create_policy(db, workspace, purpose)
    if include_template:
        create_template(db, workspace, purpose)
    db.commit()
    return workspace, contact


def context_for(workspace: Workspace, contact: Contact, *, purpose: str = "appointment_reminder", **overrides):
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "purpose": purpose,
        "recipient_role": "patient",
        "environment": "staging",
        "template_provider": "meta",
        "template_key": purpose,
        "template_language": "pt-BR",
        "template_version": 1,
        "template_category": "utility" if purpose != "marketing_campaign" else "marketing",
        "provider_account_reference": PROVIDER_ACCOUNT_REFERENCE,
        "template_variables": {},
        "evaluated_at": EVALUATED_AT,
    }
    payload.update(overrides)
    return DeliveryEligibilityContext(**payload)


class RecordingGuard:
    def __init__(self, name: str, guard: object, calls: list[tuple[str, object]]):
        self.name = name
        self.guard = guard
        self.calls = calls

    def evaluate(self, context):
        self.calls.append((self.name, context))
        return self.guard.evaluate(context)


class FailingGuard:
    def evaluate(self, context):
        raise AssertionError("Invalid eligibility context must not call guards.")


def delivery_service(db: Session, calls: list[tuple[str, object]] | None = None) -> DeliveryEligibilityService:
    guards = (
        ("opt_out", OptOutGuard(OptOutService(db))),
        ("consent", ConsentGuard(ConsentLogService(db))),
        ("channel_policy", ChannelPolicyGuard(ChannelPolicyService(db))),
        (
            "template",
            TemplateGuard(MessageTemplateService(db), provider_status_max_age=timedelta(minutes=5)),
        ),
    )
    if calls is None:
        return DeliveryEligibilityService(*(guard for _, guard in guards))
    return DeliveryEligibilityService(*(RecordingGuard(name, guard, calls) for name, guard in guards))


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def create_runtime_records(db: Session, workspace: Workspace, contact: Contact) -> dict[str, object]:
    user = User(whatsapp_id=f"safety-{workspace.id}", phone_number=contact.phone, name="Safety user")
    db.add(user)
    db.flush()
    reminder = Reminder(
        user_id=user.id,
        description="Delivery eligibility safety reminder",
        remind_at=EVALUATED_AT + timedelta(hours=1),
        status="scheduled",
    )
    pending_reminder = PendingReminder(
        user_id=user.id,
        description="Delivery eligibility safety pending reminder",
        remind_at=EVALUATED_AT + timedelta(hours=2),
        expires_at=EVALUATED_AT + timedelta(days=1),
        status="pending",
        state="awaiting_confirmation",
    )
    event_record = Event(
        workspace_id=workspace.id,
        primary_contact_id=contact.id,
        type="appointment",
        status="scheduled",
        title="Delivery eligibility safety event",
        starts_at=EVALUATED_AT + timedelta(days=1),
    )
    db.add_all((reminder, pending_reminder, event_record))
    db.flush()
    recipient = NotificationRecipient(
        workspace_id=workspace.id,
        event_id=event_record.id,
        contact_id=contact.id,
        role="patient",
        channel="whatsapp",
        destination=contact.phone,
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
        template_key="delivery-eligibility-safety",
    )
    outbox = OutboundMessage(
        user_id=user.id,
        reminder_id=reminder.id,
        phone_number=contact.phone,
        channel="whatsapp",
        message_type="text",
        body="Safety-only message",
        status="pending",
        idempotency_key=f"delivery-eligibility-safety-outbox-{workspace.id}",
    )
    db.add_all((rule, outbox))
    db.flush()
    job = ReminderJob(
        workspace_id=workspace.id,
        event_id=event_record.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status="pending",
        channel="whatsapp",
        scheduled_for=EVALUATED_AT + timedelta(days=1),
        attempt_count=0,
        next_attempt_at=EVALUATED_AT + timedelta(days=1),
        idempotency_key=f"delivery-eligibility-safety-job-{workspace.id}",
    )
    db.add(job)
    db.commit()
    return {
        "reminder": reminder,
        "pending_reminder": pending_reminder,
        "rule": rule,
        "job": job,
        "outbox": outbox,
    }


def persisted_snapshot(db: Session, records: dict[str, object]) -> dict[str, object]:
    reminder = records["reminder"]
    pending_reminder = records["pending_reminder"]
    rule = records["rule"]
    job = records["job"]
    outbox = records["outbox"]
    models = (
        ConsentLog,
        OptOutLog,
        MessageTemplate,
        ChannelPolicyRule,
        Event,
        NotificationRecipient,
        ReminderRule,
        ReminderJob,
        OutboundMessage,
        Reminder,
        PendingReminder,
        MessageLog,
    )
    return {
        "counts": {model.__tablename__: count(db, model) for model in models},
        "reminder": (reminder.status, reminder.updated_at),
        "pending_reminder": (pending_reminder.status, pending_reminder.state, pending_reminder.updated_at),
        "rule": (rule.status, rule.template_key, rule.updated_at),
        "job": (
            job.status,
            job.locked_at,
            job.locked_by,
            job.attempt_count,
            job.next_attempt_at,
            job.outbound_message_id,
            job.updated_at,
        ),
        "outbox": (outbox.status, outbox.attempt_count, outbox.next_attempt_at, outbox.updated_at),
    }


def test_real_guards_produce_eligible_result_without_persisting_or_sending(db: Session, monkeypatch):
    workspace, contact = eligible_setup(db)
    records = create_runtime_records(db, workspace, contact)
    snapshot_before = persisted_snapshot(db, records)
    writes: list[str] = []
    event.listen(db, "before_flush", lambda *args: writes.append("flush"))
    event.listen(db, "after_commit", lambda *args: writes.append("commit"))
    event.listen(db, "after_rollback", lambda *args: writes.append("rollback"))

    def fail_external(*args, **kwargs):
        raise AssertionError("Delivery eligibility must not call WhatsAppService.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail_external)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail_external)
    result = delivery_service(db).evaluate(context_for(workspace, contact))

    assert result.decision is DeliveryEligibilityDecision.ELIGIBLE
    assert result.reason_codes == (DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED,)
    assert result.evaluated_at == EVALUATED_AT
    assert result.workspace_id == workspace.id
    assert result.opt_out_summary.decision == "not_blocked"
    assert result.consent_summary.decision == "satisfied"
    assert result.channel_policy_summary.decision == "allowed"
    assert result.template_summary.decision == "eligible"
    assert not {"destination", "variables", "guard_results", "session"}.intersection(result.__dataclass_fields__)
    assert contact.phone not in repr(result)
    assert writes == []
    assert not db.new and not db.dirty and not db.deleted
    assert persisted_snapshot(db, records) == snapshot_before


@pytest.mark.parametrize(
    ("scope", "expected_reason"),
    [
        ("reminder", DeliveryEligibilityReason.OPT_OUT_BLOCKED),
        ("all", DeliveryEligibilityReason.OPT_OUT_BLOCKED),
    ],
)
def test_real_specific_and_global_opt_out_block_eligibility(db: Session, scope: str, expected_reason):
    workspace, contact = eligible_setup(db)
    OptOutService(db).register_opt_out(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel="whatsapp",
        destination=contact.phone,
        scope=scope,
        source="manual",
        captured_at=EVALUATED_AT - timedelta(minutes=1),
        effective_at=EVALUATED_AT - timedelta(minutes=1),
    )

    result = delivery_service(db).evaluate(context_for(workspace, contact))

    assert result.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE
    assert expected_reason in result.reason_codes
    assert result.opt_out_summary.reason in {"exact_scope_opted_out", "all_scope_opted_out"}


@pytest.mark.parametrize("state", ["absent", "revoked", "expired"])
def test_real_consent_absent_revoked_or_expired_blocks_eligibility(db: Session, state: str):
    workspace, contact = eligible_setup(db, include_consent=False)
    if state == "revoked":
        ConsentLogService(db).register_revocation(
            workspace_id=workspace.id,
            contact_id=contact.id,
            channel="whatsapp",
            destination=contact.phone,
            consent_type="reminder",
            source="manual",
            captured_at=EVALUATED_AT - timedelta(minutes=1),
            revoked_at=EVALUATED_AT - timedelta(minutes=1),
        )
    elif state == "expired":
        register_consent(
            db,
            workspace,
            contact,
            "appointment_reminder",
            expires_at=EVALUATED_AT - timedelta(seconds=1),
        )
        db.commit()

    result = delivery_service(db).evaluate(context_for(workspace, contact))

    assert result.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE
    assert DeliveryEligibilityReason.CONSENT_NOT_SATISFIED in result.reason_codes
    assert result.consent_summary.reason in {"consent_unknown", "consent_revoked", "consent_expired"}


@pytest.mark.parametrize("scenario", ["default_deny", "deny", "missing_template", "disabled_template"])
def test_real_policy_and_template_blocks_are_fail_closed(db: Session, scenario: str):
    options = {
        "default_deny": {"include_policy": False},
        "deny": {"include_policy": False},
        "missing_template": {"include_template": False},
        "disabled_template": {"include_template": False},
    }
    workspace, contact = eligible_setup(db, **options[scenario])
    if scenario == "deny":
        create_policy(db, workspace, "appointment_reminder", effect="deny")
        db.commit()
    elif scenario == "disabled_template":
        create_template(db, workspace, "appointment_reminder", internal_status="disabled")
        db.commit()

    result = delivery_service(db).evaluate(context_for(workspace, contact))

    assert result.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE
    if scenario in {"default_deny", "deny"}:
        assert DeliveryEligibilityReason.CHANNEL_POLICY_NOT_ALLOWED in result.reason_codes
    else:
        assert DeliveryEligibilityReason.TEMPLATE_INELIGIBLE in result.reason_codes


def test_workspace_and_destination_contexts_never_fallback_between_tenants(db: Session):
    workspace_a, contact_a = eligible_setup(db, name="Eligibility A", phone="+15550100010")
    workspace_b, contact_b = eligible_setup(db, name="Eligibility B", phone="+15550100010")
    OptOutService(db).register_opt_out(
        workspace_id=workspace_a.id,
        contact_id=contact_a.id,
        channel="whatsapp",
        destination=contact_a.phone,
        scope="all",
        source="manual",
        captured_at=EVALUATED_AT - timedelta(minutes=1),
        effective_at=EVALUATED_AT - timedelta(minutes=1),
    )

    service = delivery_service(db)
    workspace_b_result = service.evaluate(context_for(workspace_b, contact_b))
    changed_destination_result = service.evaluate(
        context_for(workspace_b, contact_b, destination="+15550100999")
    )

    assert workspace_b_result.decision is DeliveryEligibilityDecision.ELIGIBLE
    assert changed_destination_result.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE
    assert DeliveryEligibilityReason.CONSENT_NOT_SATISFIED in changed_destination_result.reason_codes


@pytest.mark.parametrize(
    ("purpose", "expected_consent", "expected_scope"),
    [
        ("appointment_reminder", "reminder", "reminder"),
        ("appointment_confirmation", "confirmation", "transactional"),
        ("reschedule", "transactional", "transactional"),
        ("follow_up", "support", "transactional"),
        ("marketing_campaign", "marketing", "marketing"),
    ],
)
def test_real_guards_receive_the_approved_purpose_mapping(
    db: Session,
    purpose: str,
    expected_consent: str,
    expected_scope: str,
):
    workspace, contact = eligible_setup(db, name=f"Purpose {purpose}", purpose=purpose)
    calls: list[tuple[str, object]] = []

    result = delivery_service(db, calls).evaluate(context_for(workspace, contact, purpose=purpose))
    received = dict(calls)

    assert result.decision is DeliveryEligibilityDecision.ELIGIBLE
    assert received["opt_out"].scope == expected_scope
    assert received["consent"].consent_type == expected_consent
    assert received["channel_policy"].purpose == purpose
    assert received["template"].purpose == purpose
    if purpose == "follow_up":
        assert "content" not in DeliveryEligibilityContext.__dataclass_fields__
        assert "metadata" not in DeliveryEligibilityContext.__dataclass_fields__


@pytest.mark.parametrize("purpose", ["authentication", "unknown", "all", "", " appointment_reminder ", None])
def test_unapproved_purposes_fail_before_any_guard_is_called(purpose):
    failing_guard = FailingGuard()
    service = DeliveryEligibilityService(failing_guard, failing_guard, failing_guard, failing_guard)
    context = DeliveryEligibilityContext(
        workspace_id=1,
        contact_id=1,
        channel="whatsapp",
        destination="+15550100020",
        purpose=purpose,
        recipient_role="patient",
        environment="staging",
        template_provider="meta",
        template_key="appointment_reminder",
        template_language="pt-BR",
        template_version=1,
        template_category="utility",
        provider_account_reference=PROVIDER_ACCOUNT_REFERENCE,
        evaluated_at=EVALUATED_AT,
    )

    with pytest.raises(ValueError, match="approved eligibility mapping"):
        service.evaluate(context)


def test_real_blocked_result_precedes_indeterminate_and_all_guards_are_evaluated(db: Session):
    workspace, contact = eligible_setup(db)
    OptOutService(db).register_opt_out(
        workspace_id=workspace.id,
        contact_id=contact.id,
        channel="whatsapp",
        destination=contact.phone,
        scope="all",
        source="manual",
        captured_at=EVALUATED_AT - timedelta(minutes=1),
        effective_at=EVALUATED_AT - timedelta(minutes=1),
    )
    template = db.query(MessageTemplate).filter(MessageTemplate.workspace_id == workspace.id).one()
    template.last_synced_at = EVALUATED_AT - timedelta(minutes=6)
    db.commit()
    calls: list[tuple[str, object]] = []

    result = delivery_service(db, calls).evaluate(context_for(workspace, contact))

    assert result.decision is DeliveryEligibilityDecision.NOT_ELIGIBLE
    assert result.reason_codes == (
        DeliveryEligibilityReason.OPT_OUT_BLOCKED,
        DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,
    )
    assert [name for name, _ in calls] == ["opt_out", "consent", "channel_policy", "template"]


def test_real_indeterminate_never_becomes_eligible_and_result_stays_immutable(db: Session):
    workspace, contact = eligible_setup(db)
    template = db.query(MessageTemplate).filter(MessageTemplate.workspace_id == workspace.id).one()
    template.last_synced_at = EVALUATED_AT - timedelta(minutes=6)
    db.commit()

    first = delivery_service(db).evaluate(context_for(workspace, contact))
    second = delivery_service(db).evaluate(context_for(workspace, contact))

    assert first.decision is DeliveryEligibilityDecision.INDETERMINATE
    assert first.reason_codes == (DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,)
    assert first == second
    with pytest.raises(FrozenInstanceError):
        first.template_summary.reason = "changed"
    with pytest.raises(TypeError):
        first.reason_codes[0] = DeliveryEligibilityReason.GUARD_RESULT_INVALID


def _route_paths() -> list[str]:
    # A partir do FastAPI 0.141, cada roteador incluído fica num _IncludedRouter (sem .path), com as rotas dentro.
    paths = []
    for route in app.routes:
        if isinstance(getattr(route, "path", None), str):
            paths.append(route.path)
        candidates = getattr(route, "effective_candidates", None)
        if callable(candidates):
            paths.extend(candidate.path for candidate in candidates())
    return paths


def test_legacy_scheduler_webhook_and_routes_remain_disconnected_from_eligibility():
    for component in (ReminderService, SchedulerService, ParserService, webhook_module):
        assert "DeliveryEligibilityService" not in inspect.getsource(component)
    paths = _route_paths()
    assert "/webhook" in paths and "/api/me" in paths  # a lista é a de verdade, com as rotas incluídas
    assert not any("eligibility" in path for path in paths)
    source = inspect.getsource(DeliveryEligibilityService)
    assert not any(
        forbidden in source
        for forbidden in (
            "ReminderJob",
            "ReminderJobService",
            "OutboundMessage",
            "scheduler",
            "dispatcher",
            "WhatsAppService",
            "requests",
            "httpx",
            "APIRouter",
        )
    )


def test_unexpected_real_guard_failure_is_propagated_without_operational_fallback(db: Session, monkeypatch):
    workspace, contact = eligible_setup(db)
    service = delivery_service(db)

    def fail_resolve(*args, **kwargs):
        raise RuntimeError("database read failure")

    monkeypatch.setattr(OptOutService, "resolve_opt_out_state", fail_resolve)

    with pytest.raises(RuntimeError, match="database read failure"):
        service.evaluate(context_for(workspace, contact))
