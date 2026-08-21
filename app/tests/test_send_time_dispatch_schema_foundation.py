from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.outbound_dispatch_attempt import OutboundDispatchAttempt
from app.models.outbound_message import OutboundMessage
from app.tests.test_delivery_preparation_schema_foundation import (
    canonical_outbound_values,
    create_graph,
    create_job,
)
from app.utils.datetime_utils import now_utc


EXPECTED_COLUMNS = {
    "id",
    "workspace_id",
    "outbound_message_id",
    "attempt_id",
    "provider_request_id",
    "dispatch_owner",
    "dispatch_token",
    "dispatch_locked_at",
    "dispatch_lock_expires_at",
    "claim_status",
    "claim_ended_at",
    "claim_end_reason",
    "revalidation_decision",
    "revalidation_primary_reason",
    "revalidation_reason_codes",
    "revalidation_evaluated_at",
    "revalidation_valid_until",
    "revalidation_retryable",
    "provider_outcome",
    "provider_invoked_at",
    "provider_outcome_recorded_at",
    "provider_message_id",
    "provider_reason_code",
    "created_at",
    "updated_at",
}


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

    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    try:
        with session_local() as db:
            yield engine, db
    finally:
        engine.dispose()


def create_outbound(db, suffix: str) -> OutboundMessage:
    workspace, event_model, recipient, rule = create_graph(db, suffix)
    job = create_job(db, workspace, event_model, recipient, rule)
    outbound = OutboundMessage(**canonical_outbound_values(job, f"dispatch:{suffix}"))
    db.add(outbound)
    db.commit()
    db.refresh(outbound)
    return outbound


def attempt_values(outbound: OutboundMessage, suffix: str, **overrides) -> dict:
    locked_at = now_utc()
    values = {
        "workspace_id": outbound.workspace_id,
        "outbound_message_id": outbound.id,
        "attempt_id": str(uuid4()),
        "provider_request_id": f"provider-request:{suffix}",
        "dispatch_owner": f"worker:{suffix}",
        "dispatch_token": str(uuid4()),
        "dispatch_locked_at": locked_at,
        "dispatch_lock_expires_at": locked_at + timedelta(minutes=5),
        "claim_status": "active",
        "provider_outcome": "not_started",
    }
    values.update(overrides)
    return values


def passed_revalidation(locked_at) -> dict:
    return {
        "revalidation_decision": "passed",
        "revalidation_primary_reason": "all_checks_passed",
        "revalidation_reason_codes": ["all_checks_passed"],
        "revalidation_evaluated_at": locked_at + timedelta(seconds=1),
        "revalidation_valid_until": locked_at + timedelta(minutes=2),
        "revalidation_retryable": False,
    }


def test_schema_exposes_only_dispatch_metadata_without_pii(database):
    engine, _db = database
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("outbound_dispatch_attempts")}

    assert columns == EXPECTED_COLUMNS
    lowered = {name.lower() for name in columns}
    for forbidden in (
        "destination",
        "phone_number",
        "body",
        "components",
        "credential",
        "access_token",
        "header",
        "payload",
    ):
        assert forbidden not in lowered


def test_named_constraints_indexes_and_tenant_foreign_key_are_present(database):
    engine, _db = database
    inspector = inspect(engine)
    checks = {item["name"] for item in inspector.get_check_constraints("outbound_dispatch_attempts")}
    indexes = {item["name"]: item for item in inspector.get_indexes("outbound_dispatch_attempts")}
    foreign_keys = {item["name"]: item for item in inspector.get_foreign_keys("outbound_dispatch_attempts")}
    outbound_uniques = {
        item["name"]: tuple(item["column_names"])
        for item in inspector.get_unique_constraints("outbound_messages")
    }

    assert {
        "ck_outbound_dispatch_attempts_lease_window",
        "ck_outbound_dispatch_attempts_claim_end_bundle",
        "ck_outbound_dispatch_attempts_revalidation_bundle",
        "ck_outbound_dispatch_attempts_provider_outcome_bundle",
        "ck_outbound_dispatch_attempts_provider_requires_passed",
        "ck_outbound_dispatch_attempts_release_resolved",
        "ck_outbound_dispatch_attempts_lost_unresolved",
    } <= checks
    assert indexes["uq_dispatch_attempts_unresolved_outbound"]["unique"]
    assert tuple(indexes["ix_dispatch_attempts_workspace_claim_lease"]["column_names"]) == (
        "workspace_id",
        "claim_status",
        "dispatch_lock_expires_at",
    )
    assert foreign_keys["fk_dispatch_attempts_workspace_outbound"]["constrained_columns"] == [
        "workspace_id",
        "outbound_message_id",
    ]
    assert outbound_uniques["uq_outbound_messages_workspace_id_id"] == ("workspace_id", "id")


def test_legacy_outbox_remains_valid_without_dispatch_attempt(database):
    _engine, db = database
    outbound = create_outbound(db, "legacy")

    assert outbound.dispatch_attempts == []
    assert outbound.attempt_count == 0


def test_active_not_started_attempt_is_accepted(database):
    _engine, db = database
    outbound = create_outbound(db, "active")
    attempt = OutboundDispatchAttempt(**attempt_values(outbound, "active"))
    db.add(attempt)
    db.commit()

    assert attempt.outbound_message is outbound
    assert outbound.dispatch_attempts == [attempt]
    assert attempt.provider_outcome == "not_started"


def test_expired_or_zero_length_lease_is_rejected(database):
    _engine, db = database
    outbound = create_outbound(db, "invalid-lease")
    values = attempt_values(outbound, "invalid-lease")
    values["dispatch_lock_expires_at"] = values["dispatch_locked_at"]
    db.add(OutboundDispatchAttempt(**values))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize(
    "overrides",
    (
        {"dispatch_owner": " "},
        {"dispatch_token": "short"},
        {"attempt_id": "short"},
        {"provider_request_id": ""},
        {"claim_status": "released"},
    ),
)
def test_identity_lease_and_claim_bundles_reject_invalid_states(database, overrides):
    _engine, db = database
    outbound = create_outbound(db, f"claim-{len(str(overrides))}")
    values = attempt_values(outbound, f"claim-{len(str(overrides))}")
    values.update(overrides)
    db.add(OutboundDispatchAttempt(**values))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize(
    "overrides",
    (
        {"revalidation_decision": "passed"},
        {
            "revalidation_decision": "unknown",
            "revalidation_primary_reason": "unknown",
            "revalidation_reason_codes": ["unknown"],
            "revalidation_retryable": True,
        },
    ),
)
def test_partial_or_unknown_revalidation_decision_is_rejected(database, overrides):
    _engine, db = database
    outbound = create_outbound(db, f"decision-{len(str(overrides))}")
    db.add(
        OutboundDispatchAttempt(
            **attempt_values(outbound, f"decision-{len(str(overrides))}", **overrides)
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_provider_invocation_requires_fresh_passed_revalidation(database):
    _engine, db = database
    outbound = create_outbound(db, "provider-without-pass")
    values = attempt_values(outbound, "provider-without-pass")
    invoked_at = values["dispatch_locked_at"] + timedelta(seconds=1)
    values.update(provider_outcome="in_flight", provider_invoked_at=invoked_at)
    db.add(OutboundDispatchAttempt(**values))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_unknown_provider_outcome_is_persisted_as_lost_and_unresolved(database):
    _engine, db = database
    outbound = create_outbound(db, "unknown")
    values = attempt_values(outbound, "unknown")
    locked_at = values["dispatch_locked_at"]
    values.update(
        **passed_revalidation(locked_at),
        claim_status="lost",
        claim_ended_at=locked_at + timedelta(seconds=3),
        claim_end_reason="ownership_lost_after_connection_loss",
        provider_outcome="unknown",
        provider_invoked_at=locked_at + timedelta(seconds=2),
        provider_outcome_recorded_at=locked_at + timedelta(seconds=3),
        provider_reason_code="connection_lost",
    )
    attempt = OutboundDispatchAttempt(**values)
    db.add(attempt)
    db.commit()

    assert attempt.claim_status == "lost"
    assert attempt.provider_outcome == "unknown"


def test_accepted_provider_outcome_can_release_with_attempt_bound_message_id(database):
    _engine, db = database
    outbound = create_outbound(db, "accepted")
    values = attempt_values(outbound, "accepted")
    locked_at = values["dispatch_locked_at"]
    values.update(
        **passed_revalidation(locked_at),
        claim_status="released",
        claim_ended_at=locked_at + timedelta(seconds=4),
        claim_end_reason="provider_accepted",
        provider_outcome="accepted",
        provider_invoked_at=locked_at + timedelta(seconds=2),
        provider_outcome_recorded_at=locked_at + timedelta(seconds=3),
        provider_message_id="provider-message-accepted",
    )
    attempt = OutboundDispatchAttempt(**values)
    db.add(attempt)
    db.commit()

    assert attempt.provider_outcome == "accepted"
    assert attempt.provider_message_id == "provider-message-accepted"


def test_unknown_or_in_flight_attempt_cannot_be_released(database):
    _engine, db = database
    outbound = create_outbound(db, "unsafe-release")
    values = attempt_values(outbound, "unsafe-release")
    locked_at = values["dispatch_locked_at"]
    values.update(
        **passed_revalidation(locked_at),
        claim_status="released",
        claim_ended_at=locked_at + timedelta(seconds=3),
        claim_end_reason="retry_requested",
        provider_outcome="unknown",
        provider_invoked_at=locked_at + timedelta(seconds=2),
        provider_outcome_recorded_at=locked_at + timedelta(seconds=3),
        provider_reason_code="connection_lost",
    )
    db.add(OutboundDispatchAttempt(**values))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_second_unresolved_attempt_is_blocked(database):
    _engine, db = database
    outbound = create_outbound(db, "concurrent")
    db.add(OutboundDispatchAttempt(**attempt_values(outbound, "concurrent-a")))
    db.commit()
    db.add(OutboundDispatchAttempt(**attempt_values(outbound, "concurrent-b")))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_released_pre_provider_attempt_allows_a_new_claim(database):
    _engine, db = database
    outbound = create_outbound(db, "released")
    first_values = attempt_values(outbound, "released-a")
    locked_at = first_values["dispatch_locked_at"]
    first_values.update(
        claim_status="released",
        claim_ended_at=locked_at + timedelta(seconds=2),
        claim_end_reason="revalidation_blocked",
        revalidation_decision="blocked",
        revalidation_primary_reason="opt_out_active",
        revalidation_reason_codes=["opt_out_active"],
        revalidation_evaluated_at=locked_at + timedelta(seconds=1),
        revalidation_valid_until=locked_at + timedelta(minutes=1),
        revalidation_retryable=False,
    )
    db.add(OutboundDispatchAttempt(**first_values))
    db.commit()

    second = OutboundDispatchAttempt(**attempt_values(outbound, "released-b"))
    db.add(second)
    db.commit()

    assert len(outbound.dispatch_attempts) == 2
    assert second.claim_status == "active"


def test_cross_workspace_attempt_is_rejected(database):
    _engine, db = database
    outbound = create_outbound(db, "tenant-a")
    other_outbound = create_outbound(db, "tenant-b")
    values = attempt_values(outbound, "cross-workspace")
    values["workspace_id"] = other_outbound.workspace_id
    db.add(OutboundDispatchAttempt(**values))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
