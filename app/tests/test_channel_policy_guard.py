from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
from types import SimpleNamespace
import inspect
import random

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.channel_policy_rule import ChannelPolicyRule
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.channel_policy_guard import (
    ChannelPolicyContext,
    ChannelPolicyDecision,
    ChannelPolicyGuard,
    ChannelPolicyReason,
)
from app.services.channel_policy_service import ChannelPolicyService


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


def create_workspace(db: Session, name: str = "workspace-channel-policy-guard-a") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def context_for(workspace_id: int, **overrides) -> ChannelPolicyContext:
    payload = {
        "workspace_id": workspace_id,
        "channel": "whatsapp",
        "purpose": "appointment_reminder",
        "recipient_role": "patient",
        "environment": "development",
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
        "recipient_role": "patient",
        "environment": "development",
        "effect": "allow",
    }
    payload.update(overrides)
    return SimpleNamespace(**payload)


class RecordingPolicyService:
    def __init__(self, candidates):
        self.candidates = candidates
        self.calls: list[dict] = []

    def list_candidate_rules(self, **kwargs):
        self.calls.append(kwargs)
        return self.candidates


def evaluate(candidates, context: ChannelPolicyContext):
    service = RecordingPolicyService(candidates)
    return ChannelPolicyGuard(service).evaluate(context), service


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_guard_has_only_evaluate_public_api_and_no_operational_dependencies():
    public_methods = {
        name for name, member in inspect.getmembers(ChannelPolicyGuard, inspect.isfunction) if not name.startswith("_")
    }
    source = inspect.getsource(ChannelPolicyGuard)

    assert public_methods == {"evaluate"}
    assert not {"can_send", "authorize_delivery", "create_outbox", "evaluate_delivery"}.intersection(public_methods)
    assert not any(name in source for name in ("TemplateGuard", "ConsentGuard", "OptOutGuard", "WhatsAppService"))


def test_context_and_result_are_frozen_and_result_is_minimized():
    context = context_for(1)
    result, _ = evaluate([], context)

    with pytest.raises(FrozenInstanceError):
        context.channel = "sms"
    with pytest.raises(FrozenInstanceError):
        result.decision = ChannelPolicyDecision.ALLOWED

    assert tuple(result.__dict__) == (
        "decision",
        "reason",
        "evaluated_at",
        "channel",
        "purpose",
        "recipient_role",
        "environment",
        "matched_rule_id",
    )


def test_decision_and_reason_values_are_stable():
    assert [decision.value for decision in ChannelPolicyDecision] == ["allowed", "not_allowed", "indeterminate"]
    assert [reason.value for reason in ChannelPolicyReason] == [
        "channel_policy_allowed",
        "channel_policy_denied",
        "no_matching_policy",
        "state_indeterminate",
    ]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("workspace_id", 0),
        ("workspace_id", True),
        ("channel", "all"),
        ("channel", "invalid"),
        ("purpose", "all"),
        ("purpose", "invalid"),
        ("recipient_role", "all"),
        ("recipient_role", "invalid"),
        ("environment", "all"),
        ("environment", "invalid"),
        ("channel", "   "),
        ("evaluated_at", "not-a-datetime"),
    ],
)
def test_guard_rejects_invalid_or_wildcard_context_values(field: str, value):
    context = context_for(value) if field == "workspace_id" else context_for(1, **{field: value})

    with pytest.raises(ValueError):
        evaluate([], context)


def test_guard_trims_context_and_normalizes_naive_datetime_before_one_service_call():
    naive = datetime(2099, 1, 1, 12, 0)
    result, service = evaluate(
        [],
        context_for(
            7,
            channel=" whatsapp ",
            purpose=" appointment_reminder ",
            recipient_role=" patient ",
            environment=" development ",
            evaluated_at=naive,
        ),
    )

    assert result.evaluated_at == naive.replace(tzinfo=timezone.utc)
    assert service.calls == [
        {
            "workspace_id": 7,
            "channel": "whatsapp",
            "purpose": "appointment_reminder",
            "recipient_role": "patient",
            "environment": "development",
            "evaluated_at": result.evaluated_at,
        }
    ]


def test_guard_resolves_omitted_datetime_once(monkeypatch):
    monkeypatch.setattr("app.services.channel_policy_guard.now_utc", lambda: EVALUATED_AT)

    result, service = evaluate([], context_for(1, evaluated_at=None))

    assert result.evaluated_at == EVALUATED_AT
    assert service.calls[0]["evaluated_at"] == EVALUATED_AT


def test_default_deny_is_read_only_and_has_no_representative_rule(db: Session):
    workspace = create_workspace(db)
    before = {model: count(db, model) for model in (ChannelPolicyRule, ReminderRule, ReminderJob, OutboundMessage)}

    result = ChannelPolicyGuard(ChannelPolicyService(db)).evaluate(context_for(workspace.id))

    assert (result.decision, result.reason, result.matched_rule_id) == (
        ChannelPolicyDecision.NOT_ALLOWED,
        ChannelPolicyReason.NO_MATCHING_POLICY,
        None,
    )
    assert {model: count(db, model) for model in before} == before


@pytest.mark.parametrize(
    ("effect", "decision", "reason"),
    [
        ("allow", ChannelPolicyDecision.ALLOWED, ChannelPolicyReason.CHANNEL_POLICY_ALLOWED),
        ("deny", ChannelPolicyDecision.NOT_ALLOWED, ChannelPolicyReason.CHANNEL_POLICY_DENIED),
    ],
)
def test_exact_rules_map_to_decisions_and_deterministic_representatives(effect, decision, reason):
    result, _ = evaluate([candidate(9, 1, effect=effect)], context_for(1))

    assert (result.decision, result.reason, result.matched_rule_id) == (decision, reason, 9)


@pytest.mark.parametrize(
    ("purpose", "recipient_role", "expected_rank"),
    [
        ("appointment_reminder", "patient", 4),
        ("appointment_reminder", "all", 3),
        ("all", "patient", 2),
        ("all", "all", 1),
    ],
)
def test_specificity_matrix_selects_each_documented_rank(purpose, recipient_role, expected_rank):
    guard = ChannelPolicyGuard(RecordingPolicyService([]))
    assert guard._specificity_rank(
        candidate(1, 1, purpose=purpose, recipient_role=recipient_role),
        workspace_id=1,
        channel="whatsapp",
        purpose="appointment_reminder",
        recipient_role="patient",
        environment="development",
    ) == expected_rank


@pytest.mark.parametrize(
    ("higher", "lower"),
    [
        (("appointment_reminder", "patient"), ("appointment_reminder", "all")),
        (("appointment_reminder", "patient"), ("all", "patient")),
        (("appointment_reminder", "patient"), ("all", "all")),
        (("appointment_reminder", "all"), ("all", "patient")),
        (("appointment_reminder", "all"), ("all", "all")),
        (("all", "patient"), ("all", "all")),
    ],
)
def test_higher_specificity_wins_over_lower_even_when_lower_is_deny(higher, lower):
    candidates = [
        candidate(20, 1, purpose=higher[0], recipient_role=higher[1], effect="allow"),
        candidate(10, 1, purpose=lower[0], recipient_role=lower[1], effect="deny"),
    ]

    result, _ = evaluate(candidates, context_for(1))

    assert (result.decision, result.reason, result.matched_rule_id) == (
        ChannelPolicyDecision.ALLOWED,
        ChannelPolicyReason.CHANNEL_POLICY_ALLOWED,
        20,
    )


@pytest.mark.parametrize(
    ("purpose", "recipient_role"),
    [
        ("appointment_reminder", "patient"),
        ("appointment_reminder", "all"),
        ("all", "patient"),
        ("all", "all"),
    ],
)
def test_deny_wins_allow_ties_at_every_specificity_level(purpose, recipient_role):
    result, _ = evaluate(
        [
            candidate(20, 1, purpose=purpose, recipient_role=recipient_role, effect="allow"),
            candidate(10, 1, purpose=purpose, recipient_role=recipient_role, effect="deny"),
        ],
        context_for(1),
    )

    assert (result.decision, result.reason, result.matched_rule_id) == (
        ChannelPolicyDecision.NOT_ALLOWED,
        ChannelPolicyReason.CHANNEL_POLICY_DENIED,
        10,
    )


def test_less_specific_allow_does_not_win_over_more_specific_deny():
    result, _ = evaluate(
        [
            candidate(20, 1, purpose="all", recipient_role="all", effect="allow"),
            candidate(10, 1, effect="deny"),
        ],
        context_for(1),
    )

    assert (result.decision, result.reason, result.matched_rule_id) == (
        ChannelPolicyDecision.NOT_ALLOWED,
        ChannelPolicyReason.CHANNEL_POLICY_DENIED,
        10,
    )


@pytest.mark.parametrize(
    ("effect", "decision", "reason"),
    [
        ("allow", ChannelPolicyDecision.ALLOWED, ChannelPolicyReason.CHANNEL_POLICY_ALLOWED),
        ("deny", ChannelPolicyDecision.NOT_ALLOWED, ChannelPolicyReason.CHANNEL_POLICY_DENIED),
    ],
)
def test_equivalent_duplicates_and_random_order_keep_one_deterministic_id(effect, decision, reason):
    original = [candidate(9, 1, effect=effect), candidate(3, 1, effect=effect), candidate(6, 1, effect=effect)]
    expected = (decision, reason, 3)

    for seed in range(5):
        shuffled = original.copy()
        random.Random(seed).shuffle(shuffled)
        result, _ = evaluate(shuffled, context_for(1))
        assert (result.decision, result.reason, result.matched_rule_id) == expected


@pytest.mark.parametrize(
    "override",
    [
        {"effect": "unexpected"},
        {"workspace_id": 2},
        {"channel": "sms"},
        {"environment": "production"},
        {"purpose": "follow_up"},
        {"recipient_role": "caregiver"},
        {"id": "not-an-id"},
    ],
)
def test_structurally_unexpected_candidates_are_indeterminate(override):
    rule = candidate(1, override["workspace_id"]) if "workspace_id" in override else candidate(1, 1, **override)
    result, _ = evaluate([rule], context_for(1))

    assert (result.decision, result.reason, result.matched_rule_id) == (
        ChannelPolicyDecision.INDETERMINATE,
        ChannelPolicyReason.STATE_INDETERMINATE,
        None,
    )


def test_candidate_missing_required_field_is_indeterminate():
    malformed = SimpleNamespace(id=1, workspace_id=1, channel="whatsapp")

    result, _ = evaluate([malformed], context_for(1))

    assert result.decision is ChannelPolicyDecision.INDETERMINATE


def test_real_service_keeps_workspace_isolation_and_guard_is_read_only(db: Session):
    workspace_a = create_workspace(db, "workspace-channel-policy-guard-a")
    workspace_b = create_workspace(db, "workspace-channel-policy-guard-b")
    service = ChannelPolicyService(db)
    rule = service.create_rule(
        workspace_id=workspace_a.id,
        channel="whatsapp",
        purpose="appointment_reminder",
        recipient_role="patient",
        environment="development",
        effect="allow",
        status="active",
        source="test",
        reason="FAKE-CHANNEL-POLICY-GUARD-001",
        metadata={"ticket_reference": "FAKE-CHANNEL-POLICY-GUARD-001"},
    )
    db.commit()
    before_updated_at = rule.updated_at
    before = {model: count(db, model) for model in (ChannelPolicyRule, ReminderRule, ReminderJob, OutboundMessage)}

    result_a = ChannelPolicyGuard(service).evaluate(context_for(workspace_a.id))
    result_b = ChannelPolicyGuard(service).evaluate(context_for(workspace_b.id))
    db.refresh(rule)

    assert result_a.matched_rule_id == rule.id
    assert result_a.decision is ChannelPolicyDecision.ALLOWED
    assert result_b.decision is ChannelPolicyDecision.NOT_ALLOWED
    assert result_b.reason is ChannelPolicyReason.NO_MATCHING_POLICY
    assert {model: count(db, model) for model in before} == before
    assert rule.updated_at == before_updated_at


def test_allowed_is_only_channel_policy_level_and_does_not_expose_administrative_data():
    rule = candidate(4, 1)
    result, _ = evaluate([rule], context_for(1))

    assert result.decision is ChannelPolicyDecision.ALLOWED
    assert not {"workspace_id", "source", "metadata", "destination", "provider"}.intersection(result.__dict__)
