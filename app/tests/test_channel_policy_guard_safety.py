from datetime import datetime, timedelta, timezone
import inspect
from pathlib import Path
import random
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.channel_policy_rule import ChannelPolicyRule
from app.models.consent_log import ConsentLog
from app.models.event import Event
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
from app.services.channel_policy_guard import (
    ChannelPolicyContext,
    ChannelPolicyDecision,
    ChannelPolicyGuard,
    ChannelPolicyReason,
)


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


def create_workspace(db: Session, name: str) -> Workspace:
    workspace = Workspace(name=name, type="business")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def context_for(workspace_id: int, **overrides) -> ChannelPolicyContext:
    payload = {
        "workspace_id": workspace_id,
        "channel": "whatsapp",
        "purpose": "appointment_reminder",
        "recipient_role": "primary",
        "environment": "staging",
        "evaluated_at": EVALUATED_AT,
    }
    payload.update(overrides)
    return ChannelPolicyContext(**payload)


def candidate(rule_id: int, workspace_id: int, **overrides) -> SimpleNamespace:
    payload = {
        "id": rule_id,
        "workspace_id": workspace_id,
        "channel": "whatsapp",
        "purpose": "appointment_reminder",
        "recipient_role": "primary",
        "environment": "staging",
        "effect": "allow",
    }
    payload.update(overrides)
    return SimpleNamespace(**payload)


class GuardSafetyPolicyService:
    """Spy exposing only the catalog query used by the guard."""

    def __init__(self, candidates):
        self.candidates = candidates
        self.calls: list[dict] = []

    def list_candidate_rules(self, **kwargs):
        self.calls.append(kwargs)
        return self.candidates

    def create_rule(self, **kwargs):
        raise AssertionError("ChannelPolicyGuard must not create rules.")

    def update_rule_status(self, *args, **kwargs):
        raise AssertionError("ChannelPolicyGuard must not update rule status.")

    def update_draft_effective_period(self, *args, **kwargs):
        raise AssertionError("ChannelPolicyGuard must not update rule periods.")


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def create_runtime_records(db: Session, workspace: Workspace) -> dict[str, object]:
    user = User(whatsapp_id="fake-guard-safety-user", phone_number="5511000000000", name="Guard Safety User")
    db.add(user)
    db.flush()
    reminder = Reminder(
        user_id=user.id,
        description="fake guard safety reminder",
        remind_at=EVALUATED_AT + timedelta(hours=1),
        status="scheduled",
    )
    pending_reminder = PendingReminder(
        user_id=user.id,
        description="fake guard safety pending reminder",
        remind_at=EVALUATED_AT + timedelta(hours=2),
        expires_at=EVALUATED_AT + timedelta(days=1),
        status="pending",
        state="awaiting_confirmation",
    )
    event = Event(
        workspace_id=workspace.id,
        type="appointment",
        status="scheduled",
        title="Guard safety event",
        starts_at=EVALUATED_AT + timedelta(days=1),
    )
    db.add_all([reminder, pending_reminder, event])
    db.flush()
    recipient = NotificationRecipient(
        workspace_id=workspace.id,
        event_id=event.id,
        role="primary",
        channel="whatsapp",
        status="active",
        requires_response=False,
        response_status="not_required",
    )
    db.add(recipient)
    db.flush()
    reminder_rule = ReminderRule(
        workspace_id=workspace.id,
        event_id=event.id,
        notification_recipient_id=recipient.id,
        type="before_event",
        status="active",
        channel="whatsapp",
        template_key="fake-guard-safety-template",
    )
    outbound_message = OutboundMessage(
        user_id=user.id,
        reminder_id=reminder.id,
        phone_number="5511000000000",
        message_type="text",
        body="fake guard safety outbound",
        idempotency_key="fake-channel-policy-guard-safety-outbound",
    )
    db.add_all([reminder_rule, outbound_message])
    db.flush()
    reminder_job = ReminderJob(
        workspace_id=workspace.id,
        event_id=event.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=reminder_rule.id,
        status="pending",
        channel="whatsapp",
        scheduled_for=EVALUATED_AT + timedelta(days=1),
        idempotency_key="fake-channel-policy-guard-safety-job",
        attempt_count=0,
        next_attempt_at=EVALUATED_AT + timedelta(days=1),
    )
    db.add(reminder_job)
    db.commit()
    return {
        "reminder": reminder,
        "pending_reminder": pending_reminder,
        "reminder_rule": reminder_rule,
        "reminder_job": reminder_job,
        "outbound_message": outbound_message,
    }


def runtime_snapshot(db: Session, records: dict[str, object]) -> dict:
    reminder = records["reminder"]
    pending_reminder = records["pending_reminder"]
    reminder_rule = records["reminder_rule"]
    reminder_job = records["reminder_job"]
    outbound_message = records["outbound_message"]
    return {
        "counts": {
            model.__name__: count(db, model)
            for model in (
                ChannelPolicyRule,
                Reminder,
                PendingReminder,
                ReminderRule,
                ReminderJob,
                OutboundMessage,
                ConsentLog,
                OptOutLog,
                MessageTemplate,
            )
        },
        "reminder_status": reminder.status,
        "pending_state": pending_reminder.state,
        "rule_status": reminder_rule.status,
        "rule_template_key": reminder_rule.template_key,
        "job_status": reminder_job.status,
        "job_attempt_count": reminder_job.attempt_count,
        "job_next_attempt_at": reminder_job.next_attempt_at,
        "job_outbound_message_id": reminder_job.outbound_message_id,
        "outbound_status": outbound_message.status,
    }


def test_guard_api_is_read_only_and_legacy_paths_do_not_import_it():
    public_methods = {
        name for name, member in inspect.getmembers(ChannelPolicyGuard, inspect.isfunction) if not name.startswith("_")
    }
    source = inspect.getsource(ChannelPolicyGuard)
    legacy_paths = (
        Path("app/api/webhook.py"),
        Path("app/services/parser_service.py"),
        Path("app/services/scheduler_service.py"),
    )

    assert public_methods == {"evaluate"}
    assert not {
        "can_send",
        "authorize_delivery",
        "evaluate_delivery",
        "create_outbox",
        "cancel_job",
        "pause_rule",
        "send",
        "process_webhook",
        "resolve_all_guardrails",
    }.intersection(public_methods)
    assert not any(
        dependency in source
        for dependency in ("TemplateGuard", "ConsentGuard", "OptOutGuard", "WhatsAppService", "OutboundMessage")
    )
    for path in legacy_paths:
        assert "ChannelPolicyGuard" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("candidates", "expected_decision", "expected_reason"),
    [
        ([], ChannelPolicyDecision.NOT_ALLOWED, ChannelPolicyReason.NO_MATCHING_POLICY),
        ([candidate(5, 1)], ChannelPolicyDecision.ALLOWED, ChannelPolicyReason.CHANNEL_POLICY_ALLOWED),
        ([candidate(5, 1, effect="deny")], ChannelPolicyDecision.NOT_ALLOWED, ChannelPolicyReason.CHANNEL_POLICY_DENIED),
        ([candidate(5, 1, effect="unexpected")], ChannelPolicyDecision.INDETERMINATE, ChannelPolicyReason.STATE_INDETERMINATE),
    ],
)
def test_all_guard_decisions_leave_legacy_rules_jobs_outbox_and_logs_unchanged(
    db: Session,
    candidates,
    expected_decision,
    expected_reason,
):
    workspace = create_workspace(db, f"workspace-channel-policy-guard-safety-{expected_decision.value}")
    records = create_runtime_records(db, workspace)
    before = runtime_snapshot(db, records)
    service = GuardSafetyPolicyService(candidates)

    result = ChannelPolicyGuard(service).evaluate(context_for(workspace.id))
    after = runtime_snapshot(db, records)

    assert (result.decision, result.reason) == (expected_decision, expected_reason)
    assert before == after
    assert len(service.calls) == 1


def test_guard_queries_service_once_with_normalized_context_and_never_calls_writes():
    naive = datetime(2099, 1, 1, 12, 0)
    service = GuardSafetyPolicyService([])

    result = ChannelPolicyGuard(service).evaluate(
        context_for(
            11,
            channel=" whatsapp ",
            purpose=" appointment_reminder ",
            recipient_role=" primary ",
            environment=" staging ",
            evaluated_at=naive,
        )
    )

    assert service.calls == [
        {
            "workspace_id": 11,
            "channel": "whatsapp",
            "purpose": "appointment_reminder",
            "recipient_role": "primary",
            "environment": "staging",
            "evaluated_at": naive.replace(tzinfo=timezone.utc),
        }
    ]
    assert result.evaluated_at == naive.replace(tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("higher", "lower"),
    [
        (("appointment_reminder", "primary"), ("appointment_reminder", "all")),
        (("appointment_reminder", "primary"), ("all", "primary")),
        (("appointment_reminder", "primary"), ("all", "all")),
        (("appointment_reminder", "all"), ("all", "primary")),
        (("appointment_reminder", "all"), ("all", "all")),
        (("all", "primary"), ("all", "all")),
    ],
)
def test_higher_specificity_discards_lower_deny_independently_of_id_and_order(higher, lower):
    candidates = [
        candidate(99, 1, purpose=higher[0], recipient_role=higher[1], effect="allow"),
        candidate(1, 1, purpose=lower[0], recipient_role=lower[1], effect="deny"),
    ]

    for ordered_candidates in (candidates, list(reversed(candidates))):
        result = ChannelPolicyGuard(GuardSafetyPolicyService(ordered_candidates)).evaluate(context_for(1))
        assert (result.decision, result.reason, result.matched_rule_id) == (
            ChannelPolicyDecision.ALLOWED,
            ChannelPolicyReason.CHANNEL_POLICY_ALLOWED,
            99,
        )


@pytest.mark.parametrize(
    ("purpose", "recipient_role"),
    [
        ("appointment_reminder", "primary"),
        ("appointment_reminder", "all"),
        ("all", "primary"),
        ("all", "all"),
    ],
)
def test_deny_wins_only_ties_at_the_highest_specificity_and_selects_lowest_deny_id(purpose, recipient_role):
    candidates = [
        candidate(30, 1, purpose=purpose, recipient_role=recipient_role, effect="allow"),
        candidate(12, 1, purpose=purpose, recipient_role=recipient_role, effect="deny"),
        candidate(4, 1, purpose=purpose, recipient_role=recipient_role, effect="deny"),
        candidate(1, 1, purpose="all", recipient_role="all", effect="allow"),
    ]

    result = ChannelPolicyGuard(GuardSafetyPolicyService(list(reversed(candidates)))).evaluate(context_for(1))

    assert (result.decision, result.reason, result.matched_rule_id) == (
        ChannelPolicyDecision.NOT_ALLOWED,
        ChannelPolicyReason.CHANNEL_POLICY_DENIED,
        4,
    )


@pytest.mark.parametrize("effect", ["allow", "deny"])
def test_equivalent_duplicates_are_deterministic_across_direct_reverse_and_random_orders(effect):
    candidates = [candidate(8, 1, effect=effect), candidate(3, 1, effect=effect), candidate(5, 1, effect=effect)]
    expected_decision = ChannelPolicyDecision.ALLOWED if effect == "allow" else ChannelPolicyDecision.NOT_ALLOWED
    expected_reason = (
        ChannelPolicyReason.CHANNEL_POLICY_ALLOWED if effect == "allow" else ChannelPolicyReason.CHANNEL_POLICY_DENIED
    )

    for seed in range(6):
        shuffled = candidates.copy()
        random.Random(seed).shuffle(shuffled)
        result = ChannelPolicyGuard(GuardSafetyPolicyService(shuffled)).evaluate(context_for(1))
        assert (result.decision, result.reason, result.matched_rule_id) == (expected_decision, expected_reason, 3)


@pytest.mark.parametrize(
    "override",
    [
        {"effect": "unexpected"},
        {"workspace_id": 2},
        {"channel": "sms"},
        {"environment": "production"},
        {"purpose": "follow_up"},
        {"recipient_role": "caregiver"},
        {"id": 0},
    ],
)
def test_inconsistent_candidates_are_indeterminate_never_permissive_and_do_not_fallback(override):
    rule = candidate(5, override["workspace_id"]) if "workspace_id" in override else candidate(5, 1, **override)

    result = ChannelPolicyGuard(GuardSafetyPolicyService([rule])).evaluate(context_for(1))

    assert (result.decision, result.reason, result.matched_rule_id) == (
        ChannelPolicyDecision.INDETERMINATE,
        ChannelPolicyReason.STATE_INDETERMINATE,
        None,
    )


def test_missing_candidate_fields_are_indeterminate_and_result_has_no_administrative_data():
    result = ChannelPolicyGuard(GuardSafetyPolicyService([SimpleNamespace(id=1, workspace_id=1)])).evaluate(context_for(1))

    assert result.decision is ChannelPolicyDecision.INDETERMINATE
    assert not {
        "workspace_id",
        "source",
        "metadata",
        "destination",
        "phone",
        "email",
        "provider",
        "candidates",
    }.intersection(result.__dict__)


def test_workspace_isolation_rejects_foreign_candidate_without_exposing_it():
    foreign_candidate = candidate(7, 2, effect="deny")

    result = ChannelPolicyGuard(GuardSafetyPolicyService([foreign_candidate])).evaluate(context_for(1))

    assert (result.decision, result.reason, result.matched_rule_id) == (
        ChannelPolicyDecision.INDETERMINATE,
        ChannelPolicyReason.STATE_INDETERMINATE,
        None,
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("channel", "all"),
        ("purpose", "all"),
        ("recipient_role", "all"),
        ("environment", "all"),
        ("channel", "whats app"),
        ("workspace_id", 0),
    ],
)
def test_invalid_context_never_queries_service(field, value):
    service = GuardSafetyPolicyService([])
    context = context_for(value) if field == "workspace_id" else context_for(1, **{field: value})

    with pytest.raises(ValueError):
        ChannelPolicyGuard(service).evaluate(context)

    assert service.calls == []
