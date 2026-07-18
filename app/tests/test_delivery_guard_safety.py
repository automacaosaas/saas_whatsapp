import ast
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from itertools import permutations, product

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.exc import SQLAlchemyError

import app.services.delivery_guard as delivery_guard_module
from app.models.channel_policy_rule import ChannelPolicyRule
from app.models.consent_log import ConsentLog
from app.models.event import Event
from app.models.message_template import MessageTemplate
from app.models.notification_recipient import NotificationRecipient
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.delivery_eligibility_service import (
    DeliveryEligibilityDecision,
    DeliveryEligibilityReason,
)
from app.services.delivery_guard import (
    DeliveryEligibilityEvidence,
    DeliveryGuard,
    DeliveryGuardCheck,
    DeliveryGuardCheckDecision,
    DeliveryGuardDecision,
    DeliveryGuardReason,
)
from app.tests.test_delivery_guard import (
    DESTINATION,
    EVALUATED_AT,
    context_for,
    create_claimed_job,
    db,
    eligibility_result,
    evidence_for,
    guard,
)


def evaluate_with(
    db,
    *,
    job_overrides=None,
    context_overrides=None,
    evidence_overrides=None,
    result_overrides=None,
):
    workspace, job = create_claimed_job(db)
    workspace_id = workspace.id
    job_id = job.id
    for field, value in (job_overrides or {}).items():
        setattr(job, field, value)
    result_payload = {"workspace_id": workspace_id}
    result_payload.update(result_overrides or {})
    result = eligibility_result(**result_payload)
    evidence = evidence_for(
        workspace_id,
        result=result,
        **(evidence_overrides or {}),
    )
    context = context_for(
        workspace_id,
        job_id,
        eligibility_evidence=evidence,
        **(context_overrides or {}),
    )
    return guard(db).evaluate(context), workspace, job, context, evidence


def aggregate(db, outcomes):
    reasons = {
        DeliveryGuardCheckDecision.BLOCKED: DeliveryGuardReason.JOB_NOT_DUE,
        DeliveryGuardCheckDecision.INDETERMINATE: DeliveryGuardReason.JOB_STATE_INDETERMINATE,
    }
    checks = tuple(
        delivery_guard_module._CheckResult(
            DeliveryGuardCheck(index),
            decision,
            () if decision is DeliveryGuardCheckDecision.PASSED else (reasons[decision],),
        )
        for index, decision in zip(
            (
                DeliveryGuardCheck.ELIGIBILITY,
                DeliveryGuardCheck.JOB_STATE,
                DeliveryGuardCheck.SCHEDULE,
            ),
            outcomes,
        )
    )
    context = context_for(1, 1)
    return guard(db)._aggregate(context, EVALUATED_AT, checks)


@pytest.mark.parametrize(
    ("eligibility", "operational", "expected"),
    [
        ("positive", "positive", DeliveryGuardDecision.PASSED),
        ("negative", "positive", DeliveryGuardDecision.BLOCKED),
        ("indeterminate", "positive", DeliveryGuardDecision.INDETERMINATE),
        ("positive", "blocked", DeliveryGuardDecision.BLOCKED),
        ("positive", "indeterminate", DeliveryGuardDecision.INDETERMINATE),
        ("negative", "indeterminate", DeliveryGuardDecision.BLOCKED),
        ("indeterminate", "blocked", DeliveryGuardDecision.BLOCKED),
        ("malformed", "positive", DeliveryGuardDecision.INDETERMINATE),
        ("stale", "positive", DeliveryGuardDecision.INDETERMINATE),
        ("divergent", "positive", DeliveryGuardDecision.INDETERMINATE),
    ],
)
def test_decision_matrix_is_fail_closed(db, eligibility, operational, expected):
    result_overrides = {}
    evidence_overrides = {}
    context_overrides = {}
    if eligibility == "negative":
        result_overrides = {
            "decision": DeliveryEligibilityDecision.NOT_ELIGIBLE,
            "primary_reason": DeliveryEligibilityReason.OPT_OUT_BLOCKED,
            "reason_codes": (DeliveryEligibilityReason.OPT_OUT_BLOCKED,),
        }
    elif eligibility == "indeterminate":
        result_overrides = {
            "decision": DeliveryEligibilityDecision.INDETERMINATE,
            "primary_reason": DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,
            "reason_codes": (DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,),
        }
    elif eligibility == "malformed":
        result_overrides = {"reason_codes": ()}
    elif eligibility == "stale":
        stale_at = EVALUATED_AT - timedelta(minutes=6)
        result_overrides = {"evaluated_at": stale_at}
        evidence_overrides = {"produced_at": stale_at}
    elif eligibility == "divergent":
        evidence_overrides = {"destination": "+15550139999"}

    job_overrides = {}
    if operational == "blocked":
        job_overrides = {"scheduled_for": EVALUATED_AT + timedelta(seconds=1)}
    elif operational == "indeterminate":
        job_overrides = {"status": "ready"}

    result, *_ = evaluate_with(
        db,
        job_overrides=job_overrides,
        context_overrides=context_overrides,
        evidence_overrides=evidence_overrides,
        result_overrides=result_overrides,
    )
    assert result.decision is expected


@pytest.mark.parametrize("outcomes", product(DeliveryGuardCheckDecision, repeat=3))
def test_aggregate_precedence_matches_blocked_then_indeterminate(db, outcomes):
    result = aggregate(db, outcomes)
    if DeliveryGuardCheckDecision.BLOCKED in outcomes:
        assert result.decision is DeliveryGuardDecision.BLOCKED
    elif DeliveryGuardCheckDecision.INDETERMINATE in outcomes:
        assert result.decision is DeliveryGuardDecision.INDETERMINATE
    else:
        assert result.decision is DeliveryGuardDecision.PASSED


def test_reason_order_is_canonical_for_every_check_order(db):
    checks = (
        delivery_guard_module._CheckResult(
            DeliveryGuardCheck.ELIGIBILITY,
            DeliveryGuardCheckDecision.INDETERMINATE,
            (DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID,),
        ),
        delivery_guard_module._CheckResult(
            DeliveryGuardCheck.SCHEDULE,
            DeliveryGuardCheckDecision.BLOCKED,
            (DeliveryGuardReason.JOB_NOT_DUE,),
        ),
        delivery_guard_module._CheckResult(
            DeliveryGuardCheck.PRODUCTION_GATE,
            DeliveryGuardCheckDecision.BLOCKED,
            (DeliveryGuardReason.PRODUCTION_NOT_AUTHORIZED,),
        ),
    )
    observed = {
        guard(db)._aggregate(context_for(1, 1), EVALUATED_AT, order).reason_codes
        for order in permutations(checks)
    }
    assert observed == {
        (
            DeliveryGuardReason.JOB_NOT_DUE,
            DeliveryGuardReason.PRODUCTION_NOT_AUTHORIZED,
            DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID,
        )
    }


def test_reason_codes_are_deduplicated_immutable_and_sanitized(db):
    duplicate = delivery_guard_module._CheckResult(
        DeliveryGuardCheck.SCHEDULE,
        DeliveryGuardCheckDecision.BLOCKED,
        (DeliveryGuardReason.JOB_NOT_DUE,),
    )
    result = guard(db)._aggregate(
        context_for(1, 1),
        EVALUATED_AT,
        (duplicate, duplicate),
    )
    assert result.reason_codes == (DeliveryGuardReason.JOB_NOT_DUE,)
    with pytest.raises(TypeError):
        result.reason_codes[0] = DeliveryGuardReason.JOB_TERMINAL
    assert DESTINATION not in repr(result)


@pytest.mark.parametrize(
    "overrides",
    [
        {"decision": "eligible"},
        {"primary_reason": "all_required_guardrails_satisfied"},
        {"reason_codes": ()},
        {
            "primary_reason": DeliveryEligibilityReason.OPT_OUT_BLOCKED,
            "reason_codes": (DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED,),
        },
        {
            "reason_codes": (
                DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED,
                DeliveryEligibilityReason.ALL_REQUIRED_GUARDRAILS_SATISFIED,
            )
        },
        {"evaluated_at": datetime(2099, 1, 1, 12, 0)},
        {"workspace_id": 0},
        {"channel": 1},
        {
            "decision": DeliveryEligibilityDecision.ELIGIBLE,
            "primary_reason": DeliveryEligibilityReason.OPT_OUT_BLOCKED,
            "reason_codes": (DeliveryEligibilityReason.OPT_OUT_BLOCKED,),
        },
        {
            "decision": DeliveryEligibilityDecision.NOT_ELIGIBLE,
            "primary_reason": DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,
            "reason_codes": (DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,),
        },
        {
            "decision": DeliveryEligibilityDecision.INDETERMINATE,
            "primary_reason": DeliveryEligibilityReason.OPT_OUT_BLOCKED,
            "reason_codes": (DeliveryEligibilityReason.OPT_OUT_BLOCKED,),
        },
    ],
)
def test_malformed_eligibility_result_never_passes(db, overrides):
    result, *_ = evaluate_with(db, result_overrides=overrides)
    assert result.decision is DeliveryGuardDecision.INDETERMINATE
    assert result.primary_reason is DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID


@pytest.mark.parametrize(
    ("age", "expected_reason"),
    [
        (timedelta(0), DeliveryGuardReason.ALL_OPERATIONAL_CHECKS_PASSED),
        (timedelta(minutes=5) - timedelta(microseconds=1), DeliveryGuardReason.EVALUATED_AT_MISMATCH),
        (timedelta(minutes=5), DeliveryGuardReason.EVALUATED_AT_MISMATCH),
        (timedelta(minutes=5) + timedelta(microseconds=1), DeliveryGuardReason.ELIGIBILITY_STALE),
    ],
)
def test_freshness_boundaries_are_exact_and_fail_closed(db, age, expected_reason):
    result_at = EVALUATED_AT - age
    result, *_ = evaluate_with(
        db,
        result_overrides={"evaluated_at": result_at},
        evidence_overrides={"produced_at": result_at},
    )
    assert result.primary_reason is expected_reason


@pytest.mark.parametrize("delta", [timedelta(microseconds=1), timedelta(seconds=1)])
def test_future_eligibility_time_is_indeterminate(db, delta):
    future = EVALUATED_AT + delta
    result, *_ = evaluate_with(
        db,
        result_overrides={"evaluated_at": future},
        evidence_overrides={"produced_at": future},
    )
    assert result.decision is DeliveryGuardDecision.INDETERMINATE
    assert result.primary_reason is DeliveryGuardReason.EVALUATED_AT_MISMATCH


def test_equivalent_result_timezone_is_normalized_but_evidence_must_be_utc(db):
    equivalent = EVALUATED_AT.astimezone(timezone(timedelta(hours=-3)))
    accepted, *_ = evaluate_with(db, result_overrides={"evaluated_at": equivalent})
    rejected, *_ = evaluate_with(db, evidence_overrides={"produced_at": equivalent})
    assert accepted.decision is DeliveryGuardDecision.PASSED
    assert rejected.primary_reason is DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID


@pytest.mark.parametrize(
    "produced_at",
    [None, datetime(2099, 1, 1, 12, 0), "2099-01-01T12:00:00Z"],
)
def test_malformed_evidence_timestamp_never_passes(db, produced_at):
    result, *_ = evaluate_with(db, evidence_overrides={"produced_at": produced_at})
    assert result.decision is DeliveryGuardDecision.INDETERMINATE
    assert result.primary_reason is DeliveryGuardReason.ELIGIBILITY_RESULT_INVALID


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("evaluated_at", None),
        ("environment", None),
        ("channel", None),
        ("destination", None),
        ("destination", " "),
        ("purpose", None),
        ("recipient_role", None),
        ("provider_route", None),
        ("provider_route", " "),
    ],
)
def test_incomplete_context_is_rejected_before_queries_without_pii(db, monkeypatch, field, value):
    workspace, job = create_claimed_job(db)
    context = context_for(workspace.id, job.id)
    calls = []
    monkeypatch.setattr(db, "execute", lambda *args, **kwargs: calls.append(True))
    with pytest.raises(ValueError) as error:
        guard(db).evaluate(replace(context, **{field: value}))
    assert calls == []
    assert DESTINATION not in str(error.value)


@pytest.mark.parametrize(
    ("scheduled_for", "expected", "reason"),
    [
        (EVALUATED_AT - timedelta(microseconds=1), DeliveryGuardDecision.PASSED, None),
        (EVALUATED_AT, DeliveryGuardDecision.PASSED, None),
        (EVALUATED_AT + timedelta(microseconds=1), DeliveryGuardDecision.BLOCKED, DeliveryGuardReason.JOB_NOT_DUE),
        (None, DeliveryGuardDecision.INDETERMINATE, DeliveryGuardReason.JOB_STATE_INDETERMINATE),
        (datetime(2099, 1, 1, 12, 0), DeliveryGuardDecision.INDETERMINATE, DeliveryGuardReason.JOB_STATE_INDETERMINATE),
    ],
)
def test_due_time_boundaries(scheduled_for, expected, reason, db):
    result, *_ = evaluate_with(db, job_overrides={"scheduled_for": scheduled_for})
    assert result.decision is expected
    if reason is not None:
        assert reason in result.reason_codes


@pytest.mark.parametrize(
    ("attempt_count", "max_attempts", "next_attempt_at", "expected", "reason"),
    [
        (0, 3, EVALUATED_AT, DeliveryGuardDecision.PASSED, None),
        (2, 3, EVALUATED_AT, DeliveryGuardDecision.PASSED, None),
        (3, 3, EVALUATED_AT, DeliveryGuardDecision.BLOCKED, DeliveryGuardReason.ATTEMPT_LIMIT_REACHED),
        (4, 3, EVALUATED_AT, DeliveryGuardDecision.INDETERMINATE, DeliveryGuardReason.ATTEMPT_STATE_INDETERMINATE),
        (None, 3, EVALUATED_AT, DeliveryGuardDecision.INDETERMINATE, DeliveryGuardReason.ATTEMPT_STATE_INDETERMINATE),
        (0, None, EVALUATED_AT, DeliveryGuardDecision.INDETERMINATE, DeliveryGuardReason.ATTEMPT_STATE_INDETERMINATE),
        (0, 0, EVALUATED_AT, DeliveryGuardDecision.INDETERMINATE, DeliveryGuardReason.ATTEMPT_STATE_INDETERMINATE),
        (-1, 3, EVALUATED_AT, DeliveryGuardDecision.INDETERMINATE, DeliveryGuardReason.ATTEMPT_STATE_INDETERMINATE),
        (0, -1, EVALUATED_AT, DeliveryGuardDecision.INDETERMINATE, DeliveryGuardReason.ATTEMPT_STATE_INDETERMINATE),
        (0, 3, EVALUATED_AT + timedelta(microseconds=1), DeliveryGuardDecision.BLOCKED, DeliveryGuardReason.RETRY_NOT_DUE),
    ],
)
def test_attempt_and_retry_matrix(db, attempt_count, max_attempts, next_attempt_at, expected, reason):
    result, *_ = evaluate_with(
        db,
        job_overrides={
            "attempt_count": attempt_count,
            "max_attempts": max_attempts,
            "next_attempt_at": next_attempt_at,
        },
    )
    assert result.decision is expected
    if reason is not None:
        assert reason in result.reason_codes


@pytest.mark.parametrize(
    "lease_overrides",
    [
        {"locked_at": None, "locked_by": None, "lock_token": None, "lock_expires_at": None},
        {"lock_token": None},
        {"locked_by": None},
        {"locked_at": None},
        {"lock_expires_at": None},
        {"lock_expires_at": EVALUATED_AT},
        {"lock_expires_at": EVALUATED_AT - timedelta(microseconds=1)},
        {"locked_by": " "},
        {"lock_token": " "},
    ],
)
def test_partial_expired_or_empty_lease_never_passes(db, lease_overrides):
    result, *_ = evaluate_with(db, job_overrides=lease_overrides)
    assert result.decision is DeliveryGuardDecision.INDETERMINATE
    assert DeliveryGuardReason.LOCK_STATE_INDETERMINATE in result.reason_codes


@pytest.mark.parametrize("status", [None, "", "unknown"])
def test_unknown_or_missing_job_status_is_indeterminate(db, status):
    result, *_ = evaluate_with(db, job_overrides={"status": status})
    assert result.decision is DeliveryGuardDecision.INDETERMINATE
    assert DeliveryGuardReason.JOB_STATE_INDETERMINATE in result.reason_codes


@pytest.mark.parametrize("environment", [None, "", "STAGING", "unknown"])
def test_unknown_job_environment_is_indeterminate(db, environment):
    result, *_ = evaluate_with(db, job_overrides={"environment": environment})
    assert result.decision is DeliveryGuardDecision.INDETERMINATE
    assert DeliveryGuardReason.ENVIRONMENT_INDETERMINATE in result.reason_codes


def test_cross_tenant_relationships_and_legacy_outbox_are_never_reused(db):
    workspace_a, job_a = create_claimed_job(db, workspace_name="Tenant A")
    workspace_b, job_b = create_claimed_job(
        db,
        workspace_name="Tenant B",
        destination="+15550139998",
    )
    foreign_recipient_id = job_b.notification_recipient_id
    job_a.notification_recipient_id = foreign_recipient_id
    relation_result = guard(db).evaluate(context_for(workspace_a.id, job_a.id))
    assert relation_result.decision is DeliveryGuardDecision.INDETERMINATE
    assert DeliveryGuardReason.JOB_STATE_INDETERMINATE in relation_result.reason_codes

    job_a.notification_recipient_id = job_a.reminder_rule.notification_recipient_id
    foreign_outbox = OutboundMessage(
        workspace_id=workspace_b.id,
        reminder_job_id=job_b.id,
        destination="+15550139998",
        channel="whatsapp",
        message_type="text",
        body="foreign",
        status="pending",
        idempotency_key="guard-safety-foreign-outbox",
    )
    db.add(foreign_outbox)
    db.flush()
    job_a.outbound_message_id = foreign_outbox.id
    outbox_result = guard(db).evaluate(context_for(workspace_a.id, job_a.id))
    assert outbox_result.decision is DeliveryGuardDecision.INDETERMINATE
    assert DeliveryGuardReason.OUTBOX_STATE_INDETERMINATE in outbox_result.reason_codes
    serialized = repr((relation_result, outbox_result))
    assert "Tenant B" not in serialized
    assert "+15550139998" not in serialized


def test_production_block_wins_negative_and_indeterminate_eligibility(db):
    for eligibility_decision, primary, reasons in (
        (
            DeliveryEligibilityDecision.NOT_ELIGIBLE,
            DeliveryEligibilityReason.OPT_OUT_BLOCKED,
            (DeliveryEligibilityReason.OPT_OUT_BLOCKED,),
        ),
        (
            DeliveryEligibilityDecision.INDETERMINATE,
            DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,
            (DeliveryEligibilityReason.TEMPLATE_INDETERMINATE,),
        ),
    ):
        result, *_ = evaluate_with(
            db,
            job_overrides={"environment": "production"},
            context_overrides={"environment": "production"},
            result_overrides={
                "environment": "production",
                "decision": eligibility_decision,
                "primary_reason": primary,
                "reason_codes": reasons,
            },
        )
        assert result.decision is DeliveryGuardDecision.BLOCKED
        assert DeliveryGuardReason.PRODUCTION_NOT_AUTHORIZED in result.reason_codes


def test_result_does_not_expose_destination_route_owner_token_or_content(db):
    canary_destination = "+15550987654"
    workspace, job = create_claimed_job(db, destination=canary_destination)
    job.locked_by = "OWNER-CANARY-13I"
    job.lock_token = "TOKEN-CANARY-13I"
    context = context_for(
        workspace.id,
        job.id,
        destination=canary_destination,
        provider_route="ROUTE-CANARY-13I",
        eligibility_evidence=evidence_for(
            workspace.id,
            destination=canary_destination,
        ),
    )
    result = guard(db).evaluate(context)
    serialized = repr(result)
    for canary in (
        canary_destination,
        "OWNER-CANARY-13I",
        "TOKEN-CANARY-13I",
        "ROUTE-CANARY-13I",
        "Delivery guard event",
    ):
        assert canary not in serialized


def test_dtos_results_and_repeated_evaluations_are_immutable_and_deterministic(db):
    workspace, job = create_claimed_job(db)
    context = context_for(workspace.id, job.id)
    evidence = context.eligibility_evidence
    results = tuple(guard(db).evaluate(context) for _ in range(5))
    assert all(result == results[0] for result in results)
    with pytest.raises(FrozenInstanceError):
        evidence.produced_at = EVALUATED_AT + timedelta(seconds=1)
    with pytest.raises(FrozenInstanceError):
        results[0].checks = ()
    with pytest.raises(TypeError):
        results[0].checks[0] = results[0].checks[-1]


def test_guard_does_not_autoflush_unrelated_pending_changes(db):
    workspace, job = create_claimed_job(db)
    context = context_for(workspace.id, job.id)
    pending = Workspace(name="UNFLUSHED-CANARY-13I", type="personal")
    db.add(pending)
    flushes = []
    event.listen(db, "before_flush", lambda *args: flushes.append(True))

    result = guard(db).evaluate(context)

    assert result.decision is DeliveryGuardDecision.PASSED
    assert flushes == []
    assert pending in db.new
    assert pending.id is None


def test_guard_calls_no_mutating_session_method(db, monkeypatch):
    workspace, job = create_claimed_job(db)
    context = context_for(workspace.id, job.id)
    calls = []

    def forbidden(name):
        def fail(*args, **kwargs):
            calls.append(name)
            raise AssertionError(f"DeliveryGuard called Session.{name}")

        return fail

    for method in ("add", "delete", "flush", "commit", "rollback"):
        monkeypatch.setattr(db, method, forbidden(method))

    result = guard(db).evaluate(context)
    assert result.decision is DeliveryGuardDecision.PASSED
    assert calls == []


def test_persisted_domain_snapshots_are_unchanged_after_evaluation(db):
    workspace, job = create_claimed_job(db)
    models = (
        ReminderJob,
        OutboundMessage,
        Event,
        ReminderRule,
        NotificationRecipient,
        MessageTemplate,
        ChannelPolicyRule,
        ConsentLog,
        OptOutLog,
    )
    before = {model: db.scalar(select(func.count()).select_from(model)) for model in models}
    job_snapshot = tuple(getattr(job, field) for field in ReminderJob.__table__.columns.keys())

    result = guard(db).evaluate(context_for(workspace.id, job.id))

    db.expire_all()
    saved = db.get(ReminderJob, job.id)
    after = {model: db.scalar(select(func.count()).select_from(model)) for model in models}
    assert result.decision is DeliveryGuardDecision.PASSED
    assert after == before
    assert tuple(getattr(saved, field) for field in ReminderJob.__table__.columns.keys()) == job_snapshot


def test_database_failure_propagates_without_rollback_or_sensitive_result(db, monkeypatch):
    workspace, job = create_claimed_job(db)
    rollbacks = []

    def fail_execute(*args, **kwargs):
        raise SQLAlchemyError("DATABASE-CANARY-NO-RESULT")

    monkeypatch.setattr(db, "execute", fail_execute)
    monkeypatch.setattr(db, "rollback", lambda: rollbacks.append(True))
    with pytest.raises(SQLAlchemyError, match="DATABASE-CANARY-NO-RESULT"):
        guard(db).evaluate(context_for(workspace.id, job.id))
    assert rollbacks == []


def test_delivery_guard_imports_no_operational_or_network_dependency():
    source = open(delivery_guard_module.__file__, encoding="utf-8").read()
    tree = ast.parse(source)
    imports = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        node.module or ""
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    }
    forbidden = (
        "requests",
        "httpx",
        "urllib",
        "apscheduler",
        "whatsapp_service",
        "reminder_job_claim_service",
        "delivery_preparation_service",
    )
    assert not any(any(name in imported.lower() for name in forbidden) for imported in imports)


def test_provider_route_is_only_structural_and_never_returned(db):
    result, *_ = evaluate_with(
        db,
        context_overrides={"provider_route": "future-internal-route"},
    )
    assert result.decision is DeliveryGuardDecision.PASSED
    assert "future-internal-route" not in repr(result)
    assert not hasattr(result, "provider_route")
