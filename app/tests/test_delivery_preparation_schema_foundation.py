from datetime import timedelta

import pytest
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.event import Event
from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.user import User
from app.models.workspace import Workspace
from app.utils.datetime_utils import now_utc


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

    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    try:
        with testing_session_local() as db:
            yield engine, db
    finally:
        engine.dispose()


def create_graph(db: Session, suffix: str = "a"):
    workspace = Workspace(name=f"Workspace {suffix}", type="personal")
    db.add(workspace)
    db.flush()
    event_model = Event(
        workspace_id=workspace.id,
        type="appointment",
        status="scheduled",
        title=f"Consulta {suffix}",
        starts_at=now_utc() + timedelta(hours=2),
    )
    db.add(event_model)
    db.flush()
    recipient = NotificationRecipient(
        workspace_id=workspace.id,
        event_id=event_model.id,
        role="patient",
        channel="whatsapp",
        destination=f"+1555000{suffix}",
        status="active",
        requires_response=True,
        response_status="awaiting_response",
    )
    db.add(recipient)
    db.flush()
    rule = ReminderRule(
        workspace_id=workspace.id,
        event_id=event_model.id,
        notification_recipient_id=recipient.id,
        type="before_event",
        status="active",
        channel="whatsapp",
        max_attempts=3,
    )
    db.add(rule)
    db.commit()
    return workspace, event_model, recipient, rule


def create_job(
    db: Session,
    workspace: Workspace,
    event_model: Event,
    recipient: NotificationRecipient,
    rule: ReminderRule,
    **overrides,
) -> ReminderJob:
    job = ReminderJob(
        workspace_id=workspace.id,
        event_id=event_model.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status=overrides.pop("status", "pending"),
        channel=overrides.pop("channel", "whatsapp"),
        scheduled_for=overrides.pop("scheduled_for", now_utc() + timedelta(hours=1)),
        idempotency_key=overrides.pop("idempotency_key", f"job:{workspace.id}:{event_model.id}:{recipient.id}"),
        **overrides,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def create_user(db: Session, suffix: str) -> User:
    user = User(whatsapp_id=f"55119999999{suffix}", phone_number=f"55119999999{suffix}")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def outbound_values(key: str, **overrides) -> dict:
    values = {
        "user_id": None,
        "phone_number": None,
        "channel": "whatsapp",
        "message_type": "text",
        "body": "Lembrete",
        "status": "pending",
        "attempt_count": 0,
        "max_attempts": 3,
        "next_attempt_at": now_utc(),
        "idempotency_key": key,
    }
    values.update(overrides)
    return values


def canonical_outbound_values(job: ReminderJob, key: str, **overrides) -> dict:
    values = outbound_values(
        key,
        workspace_id=job.workspace_id,
        reminder_job_id=job.id,
        destination="+15550001111",
        environment="staging",
        purpose="appointment_reminder",
        provider="meta",
        provider_account_reference="account-reference",
        provider_route_key="route-primary",
        eligibility_evaluated_at=now_utc(),
    )
    values.update(overrides)
    return values


def test_real_schema_contains_foundation_columns_constraints_foreign_keys_and_indexes(database):
    engine, _db = database
    inspector = inspect(engine)
    job_columns = {column["name"]: column for column in inspector.get_columns("reminder_jobs")}
    outbound_columns = {column["name"]: column for column in inspector.get_columns("outbound_messages")}
    job_checks = {constraint["name"] for constraint in inspector.get_check_constraints("reminder_jobs")}
    outbound_checks = {constraint["name"] for constraint in inspector.get_check_constraints("outbound_messages")}
    job_uniques = {constraint["name"]: tuple(constraint["column_names"]) for constraint in inspector.get_unique_constraints("reminder_jobs")}
    outbound_uniques = {
        constraint["name"]: tuple(constraint["column_names"])
        for constraint in inspector.get_unique_constraints("outbound_messages")
    }
    outbound_foreign_keys = {
        constraint["name"]: (
            tuple(constraint["constrained_columns"]),
            constraint["referred_table"],
            tuple(constraint["referred_columns"]),
        )
        for constraint in inspector.get_foreign_keys("outbound_messages")
    }
    job_indexes = {index["name"]: tuple(index["column_names"]) for index in inspector.get_indexes("reminder_jobs")}
    outbound_indexes = {
        index["name"]: tuple(index["column_names"])
        for index in inspector.get_indexes("outbound_messages")
    }

    assert {"environment", "lock_expires_at", "lock_token"}.issubset(job_columns)
    assert {
        "workspace_id",
        "reminder_job_id",
        "destination",
        "environment",
        "purpose",
        "provider",
        "provider_account_reference",
        "provider_route_key",
        "eligibility_evaluated_at",
    }.issubset(outbound_columns)
    assert job_columns["environment"]["nullable"]
    assert outbound_columns["workspace_id"]["nullable"]
    assert outbound_columns["reminder_job_id"]["nullable"]
    assert outbound_columns["user_id"]["nullable"]
    assert outbound_columns["phone_number"]["nullable"]
    assert {
        "ck_reminder_jobs_environment",
        "ck_reminder_jobs_attempt_count_non_negative",
        "ck_reminder_jobs_max_attempts_positive",
        "ck_reminder_jobs_lease_transition",
    }.issubset(job_checks)
    assert {
        "ck_outbound_messages_environment",
        "ck_outbound_messages_purpose",
        "ck_outbound_messages_provider",
        "ck_outbound_messages_job_workspace",
    }.issubset(outbound_checks)
    assert job_uniques["uq_reminder_jobs_workspace_id_id"] == ("workspace_id", "id")
    assert outbound_uniques["uq_outbound_messages_reminder_job_id"] == ("reminder_job_id",)
    assert outbound_foreign_keys["fk_outbound_messages_workspace_id_workspaces"] == (
        ("workspace_id",),
        "workspaces",
        ("id",),
    )
    assert outbound_foreign_keys["fk_outbound_messages_workspace_reminder_job"] == (
        ("workspace_id", "reminder_job_id"),
        "reminder_jobs",
        ("workspace_id", "id"),
    )
    assert job_indexes["ix_reminder_jobs_workspace_status_schedule_retry"] == (
        "workspace_id",
        "status",
        "scheduled_for",
        "next_attempt_at",
    )
    assert job_indexes["ix_reminder_jobs_workspace_status_lock_expires"] == (
        "workspace_id",
        "status",
        "lock_expires_at",
    )
    assert outbound_indexes["ix_outbound_messages_workspace_status_next_attempt"] == (
        "workspace_id",
        "status",
        "next_attempt_at",
    )


def test_explicit_relationships_use_independent_legacy_and_canonical_foreign_keys(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    user = create_user(db, "1")
    legacy_outbound = OutboundMessage(
        **outbound_values(
            "legacy:relationship",
            user_id=user.id,
            phone_number=user.phone_number,
        )
    )
    db.add(legacy_outbound)
    db.commit()
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        outbound_message_id=legacy_outbound.id,
    )

    assert job.outbound_message is legacy_outbound
    assert legacy_outbound.reminder_job is None

    canonical = OutboundMessage(**canonical_outbound_values(job, "canonical:relationship"))
    db.add(canonical)
    db.commit()
    db.refresh(job)

    assert canonical.reminder_job is job
    assert job.prepared_outbound_message is canonical
    assert job.outbound_message_id == legacy_outbound.id
    assert canonical.id != legacy_outbound.id


def test_assigning_canonical_relationship_populates_only_canonical_foreign_keys(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    job = create_job(db, workspace, event_model, recipient, rule)
    outbound = OutboundMessage(
        **outbound_values(
            "canonical:assignment",
            destination="+15550001111",
            environment="staging",
            purpose="appointment_reminder",
            provider="meta",
            provider_account_reference="account-reference",
            provider_route_key="route-primary",
            eligibility_evaluated_at=now_utc(),
        )
    )
    outbound.reminder_job = job
    db.add(outbound)
    db.commit()

    assert outbound.workspace_id == workspace.id
    assert outbound.reminder_job_id == job.id
    assert job.outbound_message_id is None
    assert job.outbound_message is None
    assert job.prepared_outbound_message is outbound


def test_database_allows_only_one_outbound_message_per_reminder_job(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    job = create_job(db, workspace, event_model, recipient, rule)
    db.add(OutboundMessage(**canonical_outbound_values(job, "canonical:first")))
    db.commit()
    db.add(OutboundMessage(**canonical_outbound_values(job, "canonical:second")))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_multiple_legacy_outboxes_with_null_reminder_job_are_still_allowed(database):
    _engine, db = database
    user = create_user(db, "2")
    db.add_all(
        [
            OutboundMessage(
                **outbound_values(
                    f"legacy:null-job:{index}",
                    user_id=user.id,
                    phone_number=user.phone_number,
                )
            )
            for index in range(2)
        ]
    )
    db.commit()

    assert db.query(OutboundMessage).filter(OutboundMessage.reminder_job_id.is_(None)).count() == 2


def test_composite_foreign_key_rejects_cross_workspace_binding(database):
    _engine, db = database
    workspace_a, event_a, recipient_a, rule_a = create_graph(db, "a")
    workspace_b, _event_b, _recipient_b, _rule_b = create_graph(db, "b")
    job_a = create_job(db, workspace_a, event_a, recipient_a, rule_a)
    db.add(
        OutboundMessage(
            **canonical_outbound_values(
                job_a,
                "canonical:cross-workspace",
                workspace_id=workspace_b.id,
            )
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_job_outbox_requires_explicit_workspace(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    job = create_job(db, workspace, event_model, recipient, rule)
    db.add(
        OutboundMessage(
            **canonical_outbound_values(
                job,
                "canonical:no-workspace",
                workspace_id=None,
            )
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize("environment", ["development", "staging", "production"])
def test_reminder_job_accepts_each_environment_without_default(database, environment):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, environment)
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        environment=environment,
        idempotency_key=f"job:environment:{environment}",
    )

    assert job.environment == environment
    assert ReminderJob.__table__.c.environment.default is None
    assert ReminderJob.__table__.c.environment.server_default is None


def test_invalid_environment_is_rejected_for_job_and_outbox(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    db.add(
        ReminderJob(
            workspace_id=workspace.id,
            event_id=event_model.id,
            notification_recipient_id=recipient.id,
            reminder_rule_id=rule.id,
            status="pending",
            channel="whatsapp",
            scheduled_for=now_utc(),
            environment="sandbox",
            idempotency_key="job:invalid-environment",
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    db.add(OutboundMessage(**outbound_values("outbox:invalid-environment", environment="sandbox")))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_lease_allows_absent_legacy_pair_and_complete_state(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    acquired_at = now_utc()
    unlocked = create_job(db, workspace, event_model, recipient, rule, idempotency_key="job:lease:none")
    legacy = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        idempotency_key="job:lease:legacy",
        locked_at=acquired_at,
        locked_by="legacy-worker",
    )
    complete = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        idempotency_key="job:lease:complete",
        locked_at=acquired_at,
        locked_by="worker-1",
        lock_expires_at=acquired_at + timedelta(minutes=5),
        lock_token="opaque-claim-id",
    )

    assert unlocked.lock_token is None
    assert legacy.lock_token is None
    assert complete.locked_at.tzinfo is not None
    assert complete.lock_expires_at.tzinfo is not None
    assert complete.lock_token == "opaque-claim-id"
    assert ReminderJob.__table__.c.lock_token.default is None


@pytest.mark.parametrize(
    "lease_values",
    [
        {"locked_at": now_utc()},
        {"locked_by": "worker-1"},
        {"locked_at": now_utc(), "locked_by": " "},
        {"lock_token": "orphan-token"},
        {"lock_expires_at": now_utc() + timedelta(minutes=5)},
        {
            "locked_at": now_utc(),
            "locked_by": "worker-1",
            "lock_expires_at": now_utc() + timedelta(minutes=5),
        },
        {
            "locked_at": now_utc(),
            "locked_by": "worker-1",
            "lock_expires_at": now_utc() - timedelta(minutes=1),
            "lock_token": "opaque-claim-id",
        },
        {
            "locked_at": now_utc(),
            "locked_by": "worker-1",
            "lock_expires_at": now_utc() + timedelta(minutes=5),
            "lock_token": " ",
        },
    ],
)
def test_invalid_or_partial_lease_states_are_rejected(database, lease_values):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    db.add(
        ReminderJob(
            workspace_id=workspace.id,
            event_id=event_model.id,
            notification_recipient_id=recipient.id,
            reminder_rule_id=rule.id,
            status="pending",
            channel="whatsapp",
            scheduled_for=now_utc(),
            idempotency_key=f"job:invalid-lease:{len(lease_values)}:{sorted(lease_values)}",
            **lease_values,
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize("field,value", [("attempt_count", -1), ("max_attempts", 0), ("max_attempts", -1)])
def test_invalid_attempt_metadata_is_rejected(database, field, value):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    values = {field: value}
    db.add(
        ReminderJob(
            workspace_id=workspace.id,
            event_id=event_model.id,
            notification_recipient_id=recipient.id,
            reminder_rule_id=rule.id,
            status="pending",
            channel="whatsapp",
            scheduled_for=now_utc(),
            idempotency_key=f"job:invalid-attempt:{field}:{value}",
            **values,
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_attempt_limit_reached_or_exceeded_is_structurally_representable(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    at_limit = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        idempotency_key="job:attempt:at-limit",
        attempt_count=3,
        max_attempts=3,
    )
    over_limit = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        idempotency_key="job:attempt:over-limit",
        attempt_count=4,
        max_attempts=3,
    )

    assert at_limit.attempt_count == at_limit.max_attempts
    assert over_limit.attempt_count > over_limit.max_attempts


@pytest.mark.parametrize(
    "overrides",
    [
        {"destination": " "},
        {"purpose": "unknown"},
        {"provider": "unknown"},
        {"provider_account_reference": " "},
        {"provider_route_key": " "},
    ],
)
def test_invalid_snapshot_domain_or_blank_values_are_rejected(database, overrides):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    job = create_job(db, workspace, event_model, recipient, rule)
    db.add(
        OutboundMessage(
            **canonical_outbound_values(
                job,
                f"canonical:invalid-snapshot:{next(iter(overrides))}",
                **overrides,
            )
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_new_domain_outbox_can_omit_legacy_user_and_phone_fields(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    job = create_job(db, workspace, event_model, recipient, rule)
    outbound = OutboundMessage(**canonical_outbound_values(job, "canonical:generic-destination"))
    db.add(outbound)
    db.commit()

    assert outbound.user_id is None
    assert outbound.phone_number is None
    assert outbound.destination == "+15550001111"
    assert outbound.reminder_job is job
