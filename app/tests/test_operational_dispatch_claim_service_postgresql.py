import os
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.services.operational_dispatch_claim_service import (
    DispatchClaimReason,
    DispatchClaimReleaseReason,
    OperationalDispatchClaimService,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.tests.test_operational_dispatch_claim_service import (
    claim_context,
    create_outbound,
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
    reason="Operational dispatch claim tests require an explicit disposable database URL.",
)


def session_factory(engine):
    return sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        future=True,
    )


def create_postgresql_outbound(engine, suffix):
    with session_factory(engine)() as db:
        current_time = to_utc(db.scalar(select(func.clock_timestamp())))
        outbound = create_outbound(
            db,
            suffix,
            eligibility_evaluated_at=current_time - timedelta(minutes=1),
            next_attempt_at=current_time - timedelta(seconds=1),
        )
        context = claim_context(outbound)
    return current_time, context


def test_postgresql_acquire_commit_and_caller_rollback(postgresql_head):
    current_time, context = create_postgresql_outbound(postgresql_head, "pg-claim-1")
    with session_factory(postgresql_head)() as db:
        claimed = OperationalDispatchClaimService(db).acquire(context, current_time)
        assert claimed.reason is DispatchClaimReason.CLAIMED
        identity = claimed.identity
        db.rollback()

    with session_factory(postgresql_head)() as db:
        assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 0
        claimed = OperationalDispatchClaimService(db).acquire(context, current_time)
        assert claimed.reason is DispatchClaimReason.CLAIMED
        identity = claimed.identity
        db.commit()

    with session_factory(postgresql_head)() as db:
        persisted = db.get(OutboundDispatchAttempt, identity.dispatch_attempt_id)
        assert persisted.dispatch_token == identity.dispatch_token
        assert persisted.claim_status == "active"


def test_postgresql_skip_locked_prevents_competing_acquire(postgresql_head):
    current_time, context = create_postgresql_outbound(postgresql_head, "pg-claim-2")
    first = session_factory(postgresql_head)()
    second = session_factory(postgresql_head)()
    try:
        first_result = OperationalDispatchClaimService(first).acquire(context, current_time)
        assert first_result.reason is DispatchClaimReason.CLAIMED

        competing = OperationalDispatchClaimService(second).acquire(
            replace(context, owner="competing-worker"),
            current_time,
        )
        assert competing.reason is DispatchClaimReason.NOT_FOUND_OR_NOT_VISIBLE
        second.rollback()
        first.commit()
    finally:
        first.close()
        second.close()

    with session_factory(postgresql_head)() as db:
        assert db.scalar(select(func.count()).select_from(OutboundDispatchAttempt)) == 1


def test_postgresql_renew_and_release_use_exact_fence(postgresql_head):
    current_time, context = create_postgresql_outbound(postgresql_head, "pg-claim-3")
    with session_factory(postgresql_head)() as db:
        claimed = OperationalDispatchClaimService(db).acquire(context, current_time)
        identity = claimed.identity
        db.commit()

    with session_factory(postgresql_head)() as db:
        service = OperationalDispatchClaimService(db)
        stale = service.renew(
            replace(identity, dispatch_token=str(uuid4())),
            current_time,
        )
        assert stale.reason is DispatchClaimReason.OWNERSHIP_LOST

        renewed = service.renew(identity, current_time)
        assert renewed.reason is DispatchClaimReason.RENEWED
        db.commit()
        identity = renewed.identity

    with session_factory(postgresql_head)() as db:
        released = OperationalDispatchClaimService(db).release_before_invocation(
            identity,
            DispatchClaimReleaseReason.CANCELLED_BEFORE_INVOCATION,
            current_time,
        )
        assert released.reason is DispatchClaimReason.RELEASED
        db.commit()

    with session_factory(postgresql_head)() as db:
        attempt = db.get(OutboundDispatchAttempt, identity.dispatch_attempt_id)
        assert attempt.claim_status == "released"
        assert attempt.claim_end_reason == "cancelled_before_invocation"
