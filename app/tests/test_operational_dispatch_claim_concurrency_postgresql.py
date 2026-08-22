import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from threading import Barrier

import pytest
from sqlalchemy import func, select

from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.services.operational_dispatch_claim_service import (
    DispatchClaimDisposition,
    DispatchClaimReason,
    DispatchClaimReleaseReason,
    OperationalDispatchClaimService,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.tests.test_operational_dispatch_claim_service import mark_provider_in_flight
from app.tests.test_operational_dispatch_claim_service_postgresql import (
    create_postgresql_outbound,
    session_factory,
)
from app.utils.datetime_utils import to_utc


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires "
        "DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="Dispatch claim concurrency tests require an explicit disposable database URL.",
)


def database_now(db):
    return to_utc(db.scalar(select(func.clock_timestamp())))


def acquire_and_commit(engine, context, barrier=None):
    with session_factory(engine)() as db:
        if barrier is not None:
            barrier.wait()
        result = OperationalDispatchClaimService(db).acquire(
            context,
            database_now(db),
        )
        if result.disposition is DispatchClaimDisposition.CLAIMED:
            db.commit()
        else:
            db.rollback()
        return result


def expire_claim(engine, dispatch_attempt_id):
    with session_factory(engine)() as db:
        operation_now = database_now(db)
        attempt = db.get(OutboundDispatchAttempt, dispatch_attempt_id)
        attempt.dispatch_locked_at = operation_now - timedelta(seconds=30)
        attempt.dispatch_lock_expires_at = operation_now - timedelta(seconds=1)
        db.commit()
        return operation_now


def test_postgresql_concurrent_acquire_has_exactly_one_owner(postgresql_head):
    _current_time, context = create_postgresql_outbound(
        postgresql_head,
        "pg-concurrent-owner",
    )
    barrier = Barrier(2, timeout=10)
    contexts = [
        replace(context, owner="dispatch-worker-a"),
        replace(context, owner="dispatch-worker-b"),
    ]

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                lambda item: acquire_and_commit(postgresql_head, item, barrier),
                contexts,
            )
        )

    assert sum(result.reason is DispatchClaimReason.CLAIMED for result in results) == 1
    assert all(
        result.reason
        in {
            DispatchClaimReason.CLAIMED,
            DispatchClaimReason.ALREADY_CLAIMED,
            DispatchClaimReason.NOT_FOUND_OR_NOT_VISIBLE,
        }
        for result in results
    )
    with session_factory(postgresql_head)() as db:
        attempts = db.scalars(select(OutboundDispatchAttempt)).all()
        assert len(attempts) == 1
        assert attempts[0].claim_status == "active"
        assert attempts[0].provider_outcome == "not_started"


def test_postgresql_overlapping_batches_have_disjoint_claims(postgresql_head):
    contexts = [
        create_postgresql_outbound(postgresql_head, f"pg-batch-{index}")[1]
        for index in range(6)
    ]
    barrier = Barrier(2, timeout=10)

    def claim_batch(owner, candidates):
        claimed_ids = set()
        for context in candidates:
            barrier.wait()
            result = acquire_and_commit(
                postgresql_head,
                replace(context, owner=owner),
            )
            if result.reason is DispatchClaimReason.CLAIMED:
                claimed_ids.add(context.outbound_message_id)
        return claimed_ids

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(claim_batch, "batch-worker-a", contexts)
        second = executor.submit(claim_batch, "batch-worker-b", list(reversed(contexts)))
        first_claims = first.result(timeout=30)
        second_claims = second.result(timeout=30)

    expected = {context.outbound_message_id for context in contexts}
    assert first_claims
    assert second_claims
    assert first_claims.isdisjoint(second_claims)
    assert first_claims | second_claims == expected
    with session_factory(postgresql_head)() as db:
        attempts = db.scalars(select(OutboundDispatchAttempt)).all()
        assert len(attempts) == len(expected)
        assert {attempt.outbound_message_id for attempt in attempts} == expected
        assert all(attempt.claim_status == "active" for attempt in attempts)
        assert all(attempt.provider_outcome == "not_started" for attempt in attempts)


def test_postgresql_expired_reclaim_has_one_winner_and_stales_old_fence(postgresql_head):
    current_time, context = create_postgresql_outbound(
        postgresql_head,
        "pg-expired-race",
    )
    original = acquire_and_commit(postgresql_head, context)
    original_identity = original.identity

    before_expiry = acquire_and_commit(
        postgresql_head,
        replace(context, owner="before-expiry-worker"),
    )
    assert before_expiry.reason is DispatchClaimReason.ALREADY_CLAIMED

    operation_now = expire_claim(postgresql_head, original_identity.dispatch_attempt_id)
    barrier = Barrier(2, timeout=10)
    contexts = [
        replace(context, owner="reclaim-worker-a"),
        replace(context, owner="reclaim-worker-b"),
    ]
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                lambda item: acquire_and_commit(postgresql_head, item, barrier),
                contexts,
            )
        )

    assert sum(result.reason is DispatchClaimReason.CLAIMED for result in results) == 1
    with session_factory(postgresql_head)() as db:
        attempts = db.scalars(
            select(OutboundDispatchAttempt).order_by(OutboundDispatchAttempt.id)
        ).all()
        assert len(attempts) == 2
        assert attempts[0].claim_status == "released"
        assert attempts[0].claim_end_reason == "lease_expired_reclaimed"
        assert attempts[1].claim_status == "active"
        assert attempts[1].provider_outcome == "not_started"
        assert to_utc(attempts[1].dispatch_locked_at) >= operation_now

        service = OperationalDispatchClaimService(db)
        assert (
            service.validate(original_identity, current_time).reason
            is DispatchClaimReason.CLAIM_INACTIVE
        )
        assert (
            service.renew(original_identity, current_time).reason
            is DispatchClaimReason.CLAIM_INACTIVE
        )
        assert (
            service.release_before_invocation(
                original_identity,
                DispatchClaimReleaseReason.CANCELLED_BEFORE_INVOCATION,
                current_time,
            ).reason
            is DispatchClaimReason.CLAIM_INACTIVE
        )


def test_postgresql_reclaim_rollback_scope_and_incompatible_state_fail_closed(postgresql_head):
    current_time, context = create_postgresql_outbound(
        postgresql_head,
        "pg-reclaim-rollback",
    )
    original = acquire_and_commit(postgresql_head, context)
    expire_claim(postgresql_head, original.identity.dispatch_attempt_id)

    with session_factory(postgresql_head)() as db:
        service = OperationalDispatchClaimService(db)
        assert (
            service.acquire(
                replace(
                    context,
                    workspace_id=context.workspace_id + 999,
                    owner="wrong-workspace",
                ),
                current_time,
            ).reason
            is DispatchClaimReason.NOT_FOUND_OR_NOT_VISIBLE
        )
        assert (
            service.acquire(
                replace(context, environment="production", owner="wrong-environment"),
                current_time,
            ).reason
            is DispatchClaimReason.ENVIRONMENT_MISMATCH
        )
        reclaimed = service.acquire(
            replace(context, owner="rollback-worker"),
            current_time,
        )
        assert reclaimed.reason is DispatchClaimReason.CLAIMED
        db.rollback()

    with session_factory(postgresql_head)() as db:
        attempts = db.scalars(select(OutboundDispatchAttempt)).all()
        assert len(attempts) == 1
        assert attempts[0].claim_status == "active"

    incompatible_time, incompatible_context = create_postgresql_outbound(
        postgresql_head,
        "pg-incompatible-expired",
    )
    incompatible = acquire_and_commit(postgresql_head, incompatible_context)
    with session_factory(postgresql_head)() as db:
        attempt = db.get(
            OutboundDispatchAttempt,
            incompatible.identity.dispatch_attempt_id,
        )
        mark_provider_in_flight(attempt)
        db.commit()
    expire_claim(postgresql_head, incompatible.identity.dispatch_attempt_id)

    blocked = acquire_and_commit(
        postgresql_head,
        replace(incompatible_context, owner="blocked-reclaim-worker"),
    )
    assert blocked.reason is DispatchClaimReason.UNRESOLVED_ATTEMPT
    with session_factory(postgresql_head)() as db:
        attempt = db.get(
            OutboundDispatchAttempt,
            incompatible.identity.dispatch_attempt_id,
        )
        assert attempt.claim_status == "active"
        assert attempt.provider_outcome == "in_flight"
        assert database_now(db) >= incompatible_time


def test_postgresql_concurrent_renew_and_release_are_fenced(postgresql_head):
    _current_time, renew_context = create_postgresql_outbound(
        postgresql_head,
        "pg-concurrent-renew",
    )
    acquired = acquire_and_commit(postgresql_head, renew_context)
    renew_barrier = Barrier(2, timeout=10)

    def renew():
        with session_factory(postgresql_head)() as db:
            renew_barrier.wait()
            result = OperationalDispatchClaimService(db).renew(
                acquired.identity,
                database_now(db),
            )
            if result.reason is DispatchClaimReason.RENEWED:
                db.commit()
            else:
                db.rollback()
            return result

    with ThreadPoolExecutor(max_workers=2) as executor:
        renew_futures = [executor.submit(renew), executor.submit(renew)]
        renew_results = [future.result(timeout=20) for future in renew_futures]

    assert sum(result.reason is DispatchClaimReason.RENEWED for result in renew_results) == 1
    assert (
        sum(result.reason is DispatchClaimReason.OWNERSHIP_LOST for result in renew_results)
        == 1
    )

    _release_time, release_context = create_postgresql_outbound(
        postgresql_head,
        "pg-concurrent-release",
    )
    release_claim = acquire_and_commit(postgresql_head, release_context)
    release_barrier = Barrier(2, timeout=10)

    def release():
        with session_factory(postgresql_head)() as db:
            release_barrier.wait()
            result = OperationalDispatchClaimService(db).release_before_invocation(
                release_claim.identity,
                DispatchClaimReleaseReason.CANCELLED_BEFORE_INVOCATION,
                database_now(db),
            )
            if result.reason is DispatchClaimReason.RELEASED:
                db.commit()
            else:
                db.rollback()
            return result

    with ThreadPoolExecutor(max_workers=2) as executor:
        release_results = [
            future.result(timeout=20)
            for future in [executor.submit(release), executor.submit(release)]
        ]

    assert (
        sum(result.reason is DispatchClaimReason.RELEASED for result in release_results)
        == 1
    )
    assert (
        sum(result.reason is DispatchClaimReason.CLAIM_INACTIVE for result in release_results)
        == 1
    )
    with session_factory(postgresql_head)() as db:
        renewed_attempt = db.get(
            OutboundDispatchAttempt,
            acquired.identity.dispatch_attempt_id,
        )
        released_attempt = db.get(
            OutboundDispatchAttempt,
            release_claim.identity.dispatch_attempt_id,
        )
        assert renewed_attempt.claim_status == "active"
        assert renewed_attempt.provider_outcome == "not_started"
        assert released_attempt.claim_status == "released"
        assert released_attempt.provider_outcome == "not_started"
