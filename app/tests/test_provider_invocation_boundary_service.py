from dataclasses import FrozenInstanceError, replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.services.operational_dispatch_claim_service import DispatchClaimIdentity
from app.services.provider_invocation_boundary_service import (
    PASSED_DECISION_REASON,
    ProviderInvocationBoundaryDisposition,
    ProviderInvocationBoundaryReason,
    ProviderInvocationBoundaryService,
)
from app.services.send_time_revalidation_service import FencedSendTimeRevalidationService
from app.tests.test_send_time_guard_evidence_loader import NOW
from app.tests.test_send_time_revalidation_service import (  # noqa: F401
    create_dispatch_graph,
    database,
    dispatch_context,
    dispatch_evidence,
)
from app.utils.datetime_utils import to_utc


def claim_identity(outbound, attempt, **overrides):
    values = {
        "workspace_id": attempt.workspace_id,
        "outbound_message_id": attempt.outbound_message_id,
        "dispatch_attempt_id": attempt.id,
        "attempt_id": attempt.attempt_id,
        "provider_request_id": attempt.provider_request_id,
        "environment": outbound.environment,
        "owner": attempt.dispatch_owner,
        "dispatch_token": attempt.dispatch_token,
        "locked_at": to_utc(attempt.dispatch_locked_at),
        "lock_expires_at": to_utc(attempt.dispatch_lock_expires_at),
    }
    values.update(overrides)
    return DispatchClaimIdentity(**values)


def set_decision(
    db,
    attempt,
    *,
    decision="passed",
    evaluated_at=NOW,
    valid_until=None,
    primary_reason=None,
    reason_codes=None,
    retryable=False,
):
    valid_until = valid_until or NOW + timedelta(seconds=4)
    if primary_reason is None:
        primary_reason = (
            PASSED_DECISION_REASON if decision == "passed" else f"{decision}_reason"
        )
    if reason_codes is None:
        reason_codes = [primary_reason]
    attempt.revalidation_decision = decision
    attempt.revalidation_primary_reason = primary_reason
    attempt.revalidation_reason_codes = reason_codes
    attempt.revalidation_evaluated_at = evaluated_at
    attempt.revalidation_valid_until = valid_until
    attempt.revalidation_retryable = retryable
    db.commit()


def prepared_attempt(db, suffix="boundary-1", **decision_overrides):
    outbound, _job, _recipient, _contact, attempt = create_dispatch_graph(db, suffix)
    set_decision(db, attempt, **decision_overrides)
    return outbound, attempt, claim_identity(outbound, attempt)


def test_reservation_is_frozen_pii_safe_and_caller_controls_commit(database):
    outbound, attempt, claim = prepared_attempt(database)
    service = ProviderInvocationBoundaryService(database, sqlite_clock=lambda: NOW)

    result = service.reserve_for_invocation(claim, NOW)

    assert result.disposition is ProviderInvocationBoundaryDisposition.RESERVED
    assert result.reason is ProviderInvocationBoundaryReason.RESERVED
    assert result.reserved
    assert result.reservation.provider_request_id == claim.provider_request_id
    assert result.reservation.reserved_at == NOW
    assert result.reservation.decision_valid_until == NOW + timedelta(seconds=4)
    persisted = database.get(OutboundDispatchAttempt, attempt.id)
    assert persisted.provider_outcome == "in_flight"
    assert to_utc(persisted.provider_invoked_at) == NOW
    assert persisted.provider_outcome_recorded_at is None
    assert persisted.provider_message_id is None
    assert persisted.provider_reason_code is None
    assert persisted.claim_status == "active"
    assert persisted.revalidation_decision == "passed"

    serialized = repr(result)
    assert outbound.destination not in serialized
    assert claim.dispatch_token not in serialized
    assert outbound.provider_account_reference not in serialized
    with pytest.raises(FrozenInstanceError):
        result.reservation.reserved_at = NOW + timedelta(seconds=1)

    database.rollback()
    assert database.get(OutboundDispatchAttempt, attempt.id).provider_outcome == "not_started"

    committed = service.reserve_for_invocation(claim, NOW)
    assert committed.reserved
    database.commit()
    repeated = service.reserve_for_invocation(claim, NOW)
    assert repeated.reason is ProviderInvocationBoundaryReason.PROVIDER_ALREADY_RESERVED


def test_real_fenced_revalidation_flows_into_same_attempt_boundary(database):
    values = create_dispatch_graph(database, "1991")
    outbound, _job, _recipient, _contact, attempt = values
    context = dispatch_context(*values)
    revalidated = FencedSendTimeRevalidationService(
        database,
        sqlite_clock=lambda: NOW,
    ).evaluate_and_record(
        context=context,
        evidence_result=dispatch_evidence(database, context),
        evaluated_at=NOW,
        dispatch_owner=attempt.dispatch_owner,
    )
    assert revalidated.recorded
    database.commit()

    claim = claim_identity(outbound, attempt)
    reserved = ProviderInvocationBoundaryService(
        database,
        sqlite_clock=lambda: NOW,
    ).reserve_for_invocation(claim, NOW)

    assert reserved.reserved, reserved.reason
    assert reserved.dispatch_attempt_id == context.dispatch_attempt_id
    assert reserved.attempt_id == context.attempt_id
    assert database.get(OutboundDispatchAttempt, attempt.id).provider_outcome == "in_flight"


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"workspace_id": 999999}, ProviderInvocationBoundaryReason.NOT_FOUND_OR_NOT_VISIBLE),
        (
            {"outbound_message_id": 999999},
            ProviderInvocationBoundaryReason.NOT_FOUND_OR_NOT_VISIBLE,
        ),
        ({"environment": "production"}, ProviderInvocationBoundaryReason.ENVIRONMENT_MISMATCH),
        ({"owner": "stale-owner"}, ProviderInvocationBoundaryReason.OWNERSHIP_LOST),
        ({"dispatch_token": str(uuid4())}, ProviderInvocationBoundaryReason.OWNERSHIP_LOST),
        ({"attempt_id": str(uuid4())}, ProviderInvocationBoundaryReason.OWNERSHIP_LOST),
        (
            {"provider_request_id": "stale-provider-request"},
            ProviderInvocationBoundaryReason.OWNERSHIP_LOST,
        ),
        (
            {"locked_at": NOW - timedelta(seconds=9)},
            ProviderInvocationBoundaryReason.OWNERSHIP_LOST,
        ),
        (
            {"lock_expires_at": NOW + timedelta(seconds=29)},
            ProviderInvocationBoundaryReason.OWNERSHIP_LOST,
        ),
    ],
)
def test_stale_scope_and_fence_never_reserve(database, overrides, reason):
    _outbound, attempt, claim = prepared_attempt(
        database,
        f"stale-{uuid4().hex[:8]}",
    )

    result = ProviderInvocationBoundaryService(
        database,
        sqlite_clock=lambda: NOW,
    ).reserve_for_invocation(replace(claim, **overrides), NOW)

    assert result.reason is reason
    assert not result.reserved
    assert database.get(OutboundDispatchAttempt, attempt.id).provider_outcome == "not_started"


@pytest.mark.parametrize(
    ("decision_overrides", "clock", "reason"),
    [
        ({"decision": "blocked"}, NOW, ProviderInvocationBoundaryReason.DECISION_NOT_PASSED),
        (
            {"decision": "indeterminate"},
            NOW,
            ProviderInvocationBoundaryReason.DECISION_NOT_PASSED,
        ),
        (
            {"primary_reason": "unexpected_passed_reason"},
            NOW,
            ProviderInvocationBoundaryReason.DECISION_INVALID,
        ),
        (
            {"reason_codes": [PASSED_DECISION_REASON, "extra_reason"]},
            NOW,
            ProviderInvocationBoundaryReason.DECISION_INVALID,
        ),
        (
            {"retryable": True},
            NOW,
            ProviderInvocationBoundaryReason.DECISION_INVALID,
        ),
        (
            {"evaluated_at": NOW + timedelta(seconds=1)},
            NOW,
            ProviderInvocationBoundaryReason.DECISION_INVALID,
        ),
        (
            {"valid_until": NOW + timedelta(seconds=31)},
            NOW,
            ProviderInvocationBoundaryReason.DECISION_INVALID,
        ),
        (
            {},
            NOW + timedelta(seconds=5),
            ProviderInvocationBoundaryReason.DECISION_EXPIRED,
        ),
    ],
)
def test_non_passed_invalid_or_expired_decision_never_reserves(
    database,
    decision_overrides,
    clock,
    reason,
):
    _outbound, attempt, claim = prepared_attempt(
        database,
        f"decision-{uuid4().hex[:8]}",
        **decision_overrides,
    )

    result = ProviderInvocationBoundaryService(
        database,
        sqlite_clock=lambda: clock,
    ).reserve_for_invocation(claim, NOW)

    assert result.reason is reason
    assert database.get(OutboundDispatchAttempt, attempt.id).provider_outcome == "not_started"


def test_missing_decision_expired_lease_terminal_outbox_and_inactive_claim_fail_closed(database):
    outbound, _job, _recipient, _contact, missing_attempt = create_dispatch_graph(
        database,
        "missing-decision",
    )
    missing_claim = claim_identity(outbound, missing_attempt)
    missing = ProviderInvocationBoundaryService(
        database,
        sqlite_clock=lambda: NOW,
    ).reserve_for_invocation(missing_claim, NOW)
    assert missing.reason is ProviderInvocationBoundaryReason.DECISION_MISSING

    _outbound, lease_attempt, lease_claim = prepared_attempt(database, "expired-lease")
    expired_lease = ProviderInvocationBoundaryService(
        database,
        sqlite_clock=lambda: NOW + timedelta(seconds=31),
    ).reserve_for_invocation(lease_claim, NOW)
    assert expired_lease.reason is ProviderInvocationBoundaryReason.LEASE_EXPIRED

    terminal_outbound, terminal_attempt, terminal_claim = prepared_attempt(
        database,
        "terminal-outbox",
    )
    terminal_outbound.status = "cancelled"
    database.commit()
    terminal = ProviderInvocationBoundaryService(
        database,
        sqlite_clock=lambda: NOW,
    ).reserve_for_invocation(terminal_claim, NOW)
    assert terminal.reason is ProviderInvocationBoundaryReason.OUTBOUND_NOT_DISPATCHABLE

    _outbound, inactive_attempt, inactive_claim = prepared_attempt(database, "inactive-claim")
    inactive_attempt.claim_status = "released"
    inactive_attempt.claim_ended_at = NOW
    inactive_attempt.claim_end_reason = "released_before_invocation"
    database.commit()
    inactive = ProviderInvocationBoundaryService(
        database,
        sqlite_clock=lambda: NOW,
    ).reserve_for_invocation(inactive_claim, NOW)
    assert inactive.reason is ProviderInvocationBoundaryReason.CLAIM_INACTIVE
    assert all(
        attempt.provider_outcome == "not_started"
        for attempt in (missing_attempt, lease_attempt, terminal_attempt, inactive_attempt)
    )


@pytest.mark.parametrize("provider_outcome", ["in_flight", "unknown", "accepted", "rejected"])
def test_existing_provider_outcome_never_repeats_reservation(database, provider_outcome):
    _outbound, attempt, claim = prepared_attempt(
        database,
        f"outcome-{provider_outcome}",
    )
    attempt.provider_outcome = provider_outcome
    attempt.provider_invoked_at = NOW + timedelta(seconds=1)
    if provider_outcome == "unknown":
        attempt.provider_outcome_recorded_at = NOW + timedelta(seconds=2)
        attempt.provider_reason_code = "provider_outcome_unknown"
    elif provider_outcome == "accepted":
        attempt.provider_outcome_recorded_at = NOW + timedelta(seconds=2)
        attempt.provider_message_id = "provider-message-id"
    elif provider_outcome == "rejected":
        attempt.provider_outcome_recorded_at = NOW + timedelta(seconds=2)
        attempt.provider_reason_code = "provider_rejected"
    database.commit()

    result = ProviderInvocationBoundaryService(
        database,
        sqlite_clock=lambda: NOW,
    ).reserve_for_invocation(claim, NOW)

    assert result.reason is ProviderInvocationBoundaryReason.PROVIDER_ALREADY_RESERVED
    assert database.get(OutboundDispatchAttempt, attempt.id).provider_outcome == provider_outcome


def test_invalid_input_and_future_caller_timestamp_fail_without_mutation(database):
    _outbound, attempt, claim = prepared_attempt(database, "invalid-input")
    service = ProviderInvocationBoundaryService(database, sqlite_clock=lambda: NOW)

    invalid = service.reserve_for_invocation(None, NOW)
    future = service.reserve_for_invocation(claim, NOW + timedelta(microseconds=1))

    assert invalid.reason is ProviderInvocationBoundaryReason.INVALID_REQUEST
    assert future.reason is ProviderInvocationBoundaryReason.INVALID_REQUEST
    assert database.scalar(
        select(OutboundDispatchAttempt.provider_outcome).where(
            OutboundDispatchAttempt.id == attempt.id
        )
    ) == "not_started"
