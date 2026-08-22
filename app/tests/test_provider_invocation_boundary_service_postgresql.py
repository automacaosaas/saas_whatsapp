import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.models.outbound_message import OutboundMessage
from app.services.provider_invocation_boundary_service import (
    PASSED_DECISION_REASON,
    ProviderInvocationBoundaryReason,
    ProviderInvocationBoundaryService,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.tests.test_provider_invocation_boundary_service import claim_identity
from app.tests.test_send_time_revalidation_integration_postgresql import (
    create_postgresql_graph,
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
    reason="Provider invocation boundary tests require an explicit disposable database URL.",
)


def database_now(db):
    return to_utc(db.scalar(select(func.clock_timestamp())))


def create_prepared_attempt(engine, suffix):
    current_time, _context, _owner, attempt_id = create_postgresql_graph(engine, suffix)
    with session_factory(engine)() as db:
        attempt = db.get(OutboundDispatchAttempt, attempt_id)
        outbound = db.get(OutboundMessage, attempt.outbound_message_id)
        attempt.revalidation_decision = "passed"
        attempt.revalidation_primary_reason = PASSED_DECISION_REASON
        attempt.revalidation_reason_codes = [PASSED_DECISION_REASON]
        attempt.revalidation_evaluated_at = current_time
        attempt.revalidation_valid_until = current_time + timedelta(seconds=20)
        attempt.revalidation_retryable = False
        db.commit()
        claim = claim_identity(outbound, attempt)
    return current_time, claim


def reserve_and_finish(engine, claim, barrier=None, commit=True):
    with session_factory(engine)() as db:
        if barrier is not None:
            barrier.wait()
        result = ProviderInvocationBoundaryService(db).reserve_for_invocation(
            claim,
            database_now(db),
        )
        if commit:
            db.commit()
        else:
            db.rollback()
        return result


def test_postgresql_concurrent_reservation_has_exactly_one_winner(postgresql_head):
    _current_time, claim = create_prepared_attempt(postgresql_head, "pg-boundary-race")
    barrier = Barrier(2, timeout=10)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(reserve_and_finish, postgresql_head, claim, barrier)
            for _index in range(2)
        ]
        results = [future.result(timeout=20) for future in futures]

    assert (
        sum(result.reason is ProviderInvocationBoundaryReason.RESERVED for result in results)
        == 1
    )
    assert sum(
        result.reason is ProviderInvocationBoundaryReason.PROVIDER_ALREADY_RESERVED
        for result in results
    ) == 1
    with session_factory(postgresql_head)() as db:
        attempt = db.get(OutboundDispatchAttempt, claim.dispatch_attempt_id)
        assert attempt.provider_outcome == "in_flight"
        assert attempt.provider_invoked_at is not None
        assert attempt.provider_outcome_recorded_at is None
        assert attempt.claim_status == "active"


def test_postgresql_caller_rollback_does_not_publish_in_flight(postgresql_head):
    _current_time, claim = create_prepared_attempt(postgresql_head, "pg-boundary-rollback")

    rolled_back = reserve_and_finish(postgresql_head, claim, commit=False)
    assert rolled_back.reason is ProviderInvocationBoundaryReason.RESERVED
    with session_factory(postgresql_head)() as db:
        attempt = db.get(OutboundDispatchAttempt, claim.dispatch_attempt_id)
        assert attempt.provider_outcome == "not_started"
        assert attempt.provider_invoked_at is None

    committed = reserve_and_finish(postgresql_head, claim)
    assert committed.reason is ProviderInvocationBoundaryReason.RESERVED
    with session_factory(postgresql_head)() as db:
        attempt = db.get(OutboundDispatchAttempt, claim.dispatch_attempt_id)
        assert attempt.provider_outcome == "in_flight"
        assert attempt.provider_invoked_at is not None


def test_postgresql_database_time_and_stale_fence_fail_closed(postgresql_head):
    current_time, claim = create_prepared_attempt(postgresql_head, "pg-boundary-fence")
    stale = reserve_and_finish(
        postgresql_head,
        replace(claim, dispatch_token=str(uuid4())),
    )
    assert stale.reason is ProviderInvocationBoundaryReason.OWNERSHIP_LOST

    with session_factory(postgresql_head)() as db:
        attempt = db.get(OutboundDispatchAttempt, claim.dispatch_attempt_id)
        attempt.revalidation_evaluated_at = current_time - timedelta(seconds=2)
        attempt.revalidation_valid_until = current_time - timedelta(seconds=1)
        db.commit()

    expired = reserve_and_finish(
        postgresql_head,
        claim,
    )
    assert expired.reason is ProviderInvocationBoundaryReason.DECISION_EXPIRED
    with session_factory(postgresql_head)() as db:
        attempt = db.get(OutboundDispatchAttempt, claim.dispatch_attempt_id)
        assert attempt.provider_outcome == "not_started"
        assert attempt.provider_invoked_at is None
        assert database_now(db) > current_time
