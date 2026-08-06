from datetime import timedelta
from inspect import signature
from pathlib import Path

import pytest
from sqlalchemy import create_engine, delete, event, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import configure_mappers, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.reminder_job_service import ReminderJobService
from app.tests.test_delivery_preparation_schema_foundation import (
    canonical_outbound_values,
    create_graph,
    create_job,
    create_user,
    outbound_values,
)
from app.tests.test_delivery_preparation_schema_migration import (
    NOW,
    REVISION_0014,
    REVISION_0015,
    REVISION_0016,
    REVISION_0017,
    connect,
    insert_0014_graph,
    run_alembic,
    table_columns,
)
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


def test_unique_violation_preserves_first_outbox_and_session_recovers(database):
    engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    job = create_job(db, workspace, event_model, recipient, rule)
    first = OutboundMessage(**canonical_outbound_values(job, "safety:unique:first"))
    db.add(first)
    db.commit()
    first_id = first.id

    duplicate = OutboundMessage(**canonical_outbound_values(job, "safety:unique:duplicate"))
    db.add(duplicate)
    with pytest.raises(IntegrityError) as error:
        db.commit()

    assert "outbound_messages.reminder_job_id" in str(error.value.orig)
    uniques = {item["name"]: item["column_names"] for item in inspect(engine).get_unique_constraints("outbound_messages")}
    assert uniques["uq_outbound_messages_reminder_job_id"] == ["reminder_job_id"]

    db.rollback()
    assert db.scalar(select(OutboundMessage).where(OutboundMessage.id == first_id)) is first
    assert db.scalar(select(OutboundMessage).where(OutboundMessage.idempotency_key == "safety:unique:duplicate")) is None
    assert db.scalar(select(OutboundMessage).where(OutboundMessage.reminder_job_id == job.id)).id == first_id

    user = create_user(db, "safety-unique")
    db.add(
        OutboundMessage(
            **outbound_values(
                "safety:unique:session-recovered",
                user_id=user.id,
                phone_number=user.phone_number,
            )
        )
    )
    db.commit()
    assert db.scalar(select(OutboundMessage).where(OutboundMessage.idempotency_key == "safety:unique:session-recovered"))


def test_unique_allows_multiple_nulls_and_distinct_jobs(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db)
    first_job = create_job(db, workspace, event_model, recipient, rule, idempotency_key="safety:nulls:job-1")
    second_job = create_job(db, workspace, event_model, recipient, rule, idempotency_key="safety:nulls:job-2")
    user = create_user(db, "safety-nulls")
    db.add_all(
        [
            OutboundMessage(
                **outbound_values(
                    f"safety:nulls:legacy:{index}",
                    user_id=user.id,
                    phone_number=user.phone_number,
                )
            )
            for index in range(3)
        ]
        + [
            OutboundMessage(**canonical_outbound_values(first_job, "safety:nulls:job-outbox-1")),
            OutboundMessage(**canonical_outbound_values(second_job, "safety:nulls:job-outbox-2")),
        ]
    )
    db.commit()

    assert db.query(OutboundMessage).filter(OutboundMessage.reminder_job_id.is_(None)).count() == 3
    assert db.query(OutboundMessage).filter(OutboundMessage.reminder_job_id.is_not(None)).count() == 2


@pytest.mark.parametrize(
    ("workspace_mode", "job_mode"),
    [
        ("other", "valid"),
        ("valid", "missing"),
        ("missing", "valid"),
    ],
)
def test_composite_foreign_key_rejects_invalid_workspace_job_pairs(database, workspace_mode, job_mode):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "fk-a")
    other_workspace, _other_event, _other_recipient, _other_rule = create_graph(db, "fk-b")
    job = create_job(db, workspace, event_model, recipient, rule)
    workspace_id = {
        "valid": workspace.id,
        "other": other_workspace.id,
        "missing": 999_999,
    }[workspace_mode]
    reminder_job_id = job.id if job_mode == "valid" else 999_999
    db.add(
        OutboundMessage(
            **canonical_outbound_values(
                job,
                f"safety:fk:{workspace_mode}:{job_mode}",
                workspace_id=workspace_id,
                reminder_job_id=reminder_job_id,
            )
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    assert db.scalar(select(ReminderJob).where(ReminderJob.id == job.id)) is job
    assert db.query(OutboundMessage).count() == 0


def test_composite_foreign_key_rejects_mismatching_update_and_job_delete(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "fk-update-a")
    other_workspace, _other_event, _other_recipient, _other_rule = create_graph(db, "fk-update-b")
    job = create_job(db, workspace, event_model, recipient, rule)
    outbound = OutboundMessage(**canonical_outbound_values(job, "safety:fk:update"))
    db.add(outbound)
    db.commit()

    outbound.workspace_id = other_workspace.id
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.refresh(outbound)
    assert (outbound.workspace_id, outbound.reminder_job_id) == (workspace.id, job.id)

    with pytest.raises(IntegrityError):
        db.execute(delete(ReminderJob).where(ReminderJob.id == job.id))
        db.commit()
    db.rollback()
    assert db.scalar(select(OutboundMessage).where(OutboundMessage.id == outbound.id)) is outbound


def test_dual_foreign_keys_represent_consistent_legacy_and_divergent_states_without_dual_write(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "dual")
    user = create_user(db, "dual")
    legacy = OutboundMessage(
        **outbound_values(
            "safety:dual:legacy",
            user_id=user.id,
            phone_number=user.phone_number,
        )
    )
    db.add(legacy)
    db.commit()
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        outbound_message_id=legacy.id,
    )

    assert job.outbound_message is legacy
    assert job.prepared_outbound_message is None
    assert legacy.reminder_job is None

    canonical = OutboundMessage(**canonical_outbound_values(job, "safety:dual:canonical"))
    db.add(canonical)
    db.commit()
    db.refresh(job)

    assert job.outbound_message is legacy
    assert job.prepared_outbound_message is canonical
    assert canonical.reminder_job is job
    assert job.outbound_message_id == legacy.id
    assert canonical.id != legacy.id

    canonical.reminder_job = None
    db.commit()
    db.refresh(job)
    assert canonical.reminder_job_id is None
    assert canonical.workspace_id is None
    assert job.outbound_message_id == legacy.id
    assert job.outbound_message is legacy


def test_dual_foreign_keys_can_be_consistent_on_same_outbox(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "dual-consistent")
    user = create_user(db, "dual-consistent")
    outbound = OutboundMessage(
        **outbound_values(
            "safety:dual:consistent",
            user_id=user.id,
            phone_number=user.phone_number,
        )
    )
    db.add(outbound)
    db.commit()
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        outbound_message_id=outbound.id,
    )
    outbound.workspace_id = workspace.id
    outbound.reminder_job_id = job.id
    db.commit()
    db.refresh(job)

    assert job.outbound_message is outbound
    assert job.prepared_outbound_message is outbound
    assert outbound.reminder_job is job


def test_mapper_configuration_and_relationship_contract_are_unambiguous(database):
    _engine, db = database
    configure_mappers()

    legacy = ReminderJob.outbound_message.property
    canonical = ReminderJob.prepared_outbound_message.property
    reverse = OutboundMessage.reminder_job.property
    assert legacy.viewonly is True
    assert canonical.viewonly is False
    assert canonical.uselist is False
    assert reverse.uselist is False
    assert "delete" not in canonical.cascade
    assert "delete-orphan" not in canonical.cascade

    workspace, event_model, recipient, rule = create_graph(db, "mapper-a")
    other_workspace, other_event, other_recipient, other_rule = create_graph(db, "mapper-b")
    job = create_job(db, workspace, event_model, recipient, rule)
    other_job = create_job(db, other_workspace, other_event, other_recipient, other_rule)
    outbound = OutboundMessage(**canonical_outbound_values(job, "safety:mapper"))
    other_outbound = OutboundMessage(**canonical_outbound_values(other_job, "safety:mapper:other"))
    db.add_all([outbound, other_outbound])
    db.commit()
    db.expire_all()

    loaded_job = db.scalar(select(ReminderJob).where(ReminderJob.id == job.id))
    assert loaded_job.prepared_outbound_message.id == outbound.id
    assert loaded_job.prepared_outbound_message.workspace_id == workspace.id
    assert repr(loaded_job).startswith("<app.models.reminder_job.ReminderJob object")


def test_complete_lease_can_be_cleared_and_partial_update_rolls_back(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "lease-update")
    acquired_at = now_utc()
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        locked_at=acquired_at,
        locked_by="worker-a",
        lock_expires_at=acquired_at + timedelta(minutes=5),
        lock_token="opaque-token-a",
    )
    assert job.locked_at.tzinfo is not None
    assert job.lock_expires_at.tzinfo is not None

    job.locked_at = None
    job.locked_by = None
    job.lock_expires_at = None
    job.lock_token = None
    db.commit()
    assert (job.locked_at, job.locked_by, job.lock_expires_at, job.lock_token) == (None, None, None, None)

    job.lock_token = "orphan-token"
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.refresh(job)
    assert (job.locked_at, job.locked_by, job.lock_expires_at, job.lock_token) == (None, None, None, None)


def test_lease_expiration_equal_to_acquisition_is_rejected(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "lease-equal")
    acquired_at = now_utc()
    db.add(
        ReminderJob(
            workspace_id=workspace.id,
            event_id=event_model.id,
            notification_recipient_id=recipient.id,
            reminder_rule_id=rule.id,
            status="locked",
            channel="whatsapp",
            scheduled_for=now_utc(),
            locked_at=acquired_at,
            locked_by="worker-a",
            lock_expires_at=acquired_at,
            lock_token="opaque-token-equal",
            idempotency_key="safety:lease:equal",
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize(
    ("attempt_count", "max_attempts"),
    [(None, None), (0, 1), (1, 3), (3, 3), (4, 3)],
)
def test_attempt_states_are_structural_and_do_not_trigger_runtime(database, attempt_count, max_attempts):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, f"attempt-{attempt_count}-{max_attempts}")
    before_outboxes = db.query(OutboundMessage).count()
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        attempt_count=attempt_count,
        max_attempts=max_attempts,
        idempotency_key=f"safety:attempt:{attempt_count}:{max_attempts}",
    )

    assert (job.attempt_count, job.max_attempts) == (attempt_count, max_attempts)
    assert db.query(OutboundMessage).count() == before_outboxes


def test_invalid_attempt_update_rolls_back_to_previous_values(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "attempt-update")
    job = create_job(db, workspace, event_model, recipient, rule, attempt_count=1, max_attempts=3)

    job.attempt_count = -1
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.refresh(job)
    assert (job.attempt_count, job.max_attempts) == (1, 3)

    job.max_attempts = 0
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.refresh(job)
    assert (job.attempt_count, job.max_attempts) == (1, 3)


@pytest.mark.parametrize("environment", ["development", "staging", "production"])
def test_environment_values_match_on_job_and_outbox(database, environment):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, f"env-{environment}")
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        environment=environment,
        idempotency_key=f"safety:environment:job:{environment}",
    )
    outbound = OutboundMessage(
        **canonical_outbound_values(
            job,
            f"safety:environment:outbox:{environment}",
            environment=environment,
        )
    )
    db.add(outbound)
    db.commit()
    assert outbound.environment == job.environment == environment


@pytest.mark.parametrize("invalid_environment", ["Staging", "", "sandbox"])
def test_environment_rejects_unknown_case_and_blank_values(database, invalid_environment):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, f"env-invalid-{invalid_environment}")
    db.add(
        ReminderJob(
            workspace_id=workspace.id,
            event_id=event_model.id,
            notification_recipient_id=recipient.id,
            reminder_rule_id=rule.id,
            status="pending",
            channel="whatsapp",
            scheduled_for=now_utc(),
            environment=invalid_environment,
            idempotency_key=f"safety:environment:invalid:{invalid_environment}",
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_environment_divergence_is_currently_allowed_and_must_be_guarded_by_future_service(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "env-divergent")
    job = create_job(db, workspace, event_model, recipient, rule, environment="staging")
    outbound = OutboundMessage(
        **canonical_outbound_values(
            job,
            "safety:environment:divergent",
            environment="production",
        )
    )
    db.add(outbound)
    db.commit()

    assert job.environment == "staging"
    assert outbound.environment == "production"


def test_outbox_snapshot_is_scalar_credential_free_and_immutable_from_job_changes(database):
    engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "snapshot")
    job = create_job(
        db,
        workspace,
        event_model,
        recipient,
        rule,
        environment="staging",
        template_key="appointment-reminder-v1",
    )
    evaluated_at = now_utc()
    outbound = OutboundMessage(
        **canonical_outbound_values(
            job,
            "safety:snapshot:complete",
            destination=recipient.destination,
            environment="staging",
            purpose="appointment_reminder",
            provider="meta",
            provider_account_reference="account-reference",
            provider_route_key="route-primary",
            eligibility_evaluated_at=evaluated_at,
            template_name="appointment_reminder",
            template_language="pt_BR",
            template_components=[{"type": "body", "parameters": [{"type": "text", "text": "Consulta"}]}],
        )
    )
    db.add(outbound)
    db.commit()
    snapshot = (
        outbound.destination,
        outbound.environment,
        outbound.purpose,
        outbound.provider,
        outbound.provider_account_reference,
        outbound.provider_route_key,
        outbound.template_name,
        outbound.template_language,
        outbound.template_components,
        outbound.eligibility_evaluated_at,
    )

    job.environment = "production"
    job.template_key = "appointment-reminder-v2"
    recipient.destination = "+15559999999"
    db.commit()
    db.refresh(outbound)
    assert snapshot == (
        outbound.destination,
        outbound.environment,
        outbound.purpose,
        outbound.provider,
        outbound.provider_account_reference,
        outbound.provider_route_key,
        outbound.template_name,
        outbound.template_language,
        outbound.template_components,
        outbound.eligibility_evaluated_at,
    )
    assert isinstance(outbound.template_components, list)
    sensitive_columns = {
        column["name"]
        for column in inspect(engine).get_columns("outbound_messages")
        if any(term in column["name"].lower() for term in ("secret", "password", "access_token", "private_key"))
    }
    assert sensitive_columns == set()


def test_reminder_job_service_contract_remains_legacy_compatible_and_does_not_create_outbox(database):
    _engine, db = database
    workspace, event_model, recipient, rule = create_graph(db, "service")
    create_parameters = signature(ReminderJobService.create_job).parameters
    assert create_parameters["environment"].default is None if "environment" in create_parameters else True
    before_outboxes = db.query(OutboundMessage).count()

    job = ReminderJobService(db).create_job(
        workspace_id=workspace.id,
        event_id=event_model.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=rule.id,
        status="pending",
        channel="whatsapp",
        scheduled_for=now_utc(),
    )

    assert job.environment is None
    assert job.lock_token is None
    assert job.prepared_outbound_message is None
    assert db.query(OutboundMessage).count() == before_outboxes


def _insert_extra_legacy_outboxes(database_path: Path, insertion_order: list[int]) -> None:
    with connect(database_path) as connection:
        for outbound_id in insertion_order:
            connection.execute(
                """
                INSERT INTO outbound_messages (
                    id, user_id, reminder_id, phone_number, channel, message_type, body,
                    status, attempt_count, max_attempts, next_attempt_at, idempotency_key,
                    created_at, updated_at
                ) VALUES (?, 1, NULL, '5511999999999', 'whatsapp', 'text', ?, 'pending', 0, 3, ?, ?, ?, ?)
                """,
                (
                    outbound_id,
                    f"Legacy {outbound_id}",
                    NOW,
                    f"legacy:order:{outbound_id}",
                    NOW,
                    NOW,
                ),
            )
        connection.commit()


def test_backfill_is_deterministic_across_legacy_insertion_order(tmp_path):
    results = []
    for name, insertion_order in (("forward", [3, 4]), ("reverse", [4, 3])):
        database_path = tmp_path / f"deterministic-{name}.db"
        run_alembic(database_path, "upgrade", REVISION_0014)
        with connect(database_path) as connection:
            insert_0014_graph(connection)
        _insert_extra_legacy_outboxes(database_path, insertion_order)
        run_alembic(database_path, "upgrade", REVISION_0015)
        with connect(database_path) as connection:
            results.append(
                connection.execute(
                    """
                    SELECT id, workspace_id, reminder_job_id, destination, environment, provider
                    FROM outbound_messages ORDER BY id
                    """
                ).fetchall()
            )

    assert results[0] == results[1]
    assert results[0] == [
        (1, 1, 1, "5511999999999", None, None),
        (2, None, None, "5511999999999", None, None),
        (3, None, None, "5511999999999", None, None),
        (4, None, None, "5511999999999", None, None),
    ]


@pytest.mark.parametrize(
    ("statement", "expected_error"),
    [
        (
            "UPDATE reminder_jobs SET attempt_count = NULL, last_attempt_at = '2026-07-14 12:00:00' WHERE id = 2",
            "legacy processing evidence prevents a deterministic zero value",
        ),
        (
            "UPDATE reminder_jobs SET attempt_count = -1 WHERE id = 2",
            "negative attempt_count",
        ),
        (
            "UPDATE reminder_jobs SET max_attempts = 0 WHERE id = 2",
            "non-positive max_attempts",
        ),
    ],
)
def test_upgrade_fails_closed_for_ambiguous_or_invalid_attempt_data(tmp_path, statement, expected_error):
    database_path = tmp_path / f"attempt-conflict-{abs(hash(statement))}.db"
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)
        connection.execute(statement)
        connection.commit()

    result = run_alembic(database_path, "upgrade", REVISION_0015, check=False)

    assert result.returncode != 0
    assert expected_error in result.stderr
    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0014
        assert "environment" not in table_columns(connection, "reminder_jobs")
        assert "reminder_job_id" not in table_columns(connection, "outbound_messages")


def test_downgrade_fails_closed_for_divergent_dual_foreign_keys(tmp_path):
    database_path = tmp_path / "downgrade-divergent-links.db"
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)
    run_alembic(database_path, "upgrade", REVISION_0015)
    with connect(database_path) as connection:
        connection.execute("UPDATE outbound_messages SET reminder_job_id = NULL WHERE id = 1")
        connection.execute(
            """
            INSERT INTO outbound_messages (
                id, user_id, reminder_id, workspace_id, reminder_job_id, phone_number, destination,
                channel, message_type, body, status, attempt_count, max_attempts, next_attempt_at,
                idempotency_key, created_at, updated_at
            ) VALUES (
                3, 1, NULL, 1, 1, '5511999999999', '5511999999999', 'whatsapp', 'text',
                'Divergent canonical outbox', 'pending', 0, 3, ?, 'canonical:divergent', ?, ?
            )
            """,
            (NOW, NOW, NOW),
        )
        connection.commit()

    result = run_alembic(database_path, "downgrade", REVISION_0014, check=False)

    assert result.returncode != 0
    assert "canonical and legacy job/outbox links diverge" in result.stderr
    with connect(database_path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == REVISION_0015
        assert connection.execute("SELECT COUNT(*) FROM outbound_messages").fetchone()[0] == 3


def test_canonical_only_link_downgrades_and_reupgrades_without_duplication(tmp_path):
    database_path = tmp_path / "canonical-only-cycle.db"
    run_alembic(database_path, "upgrade", REVISION_0014)
    with connect(database_path) as connection:
        insert_0014_graph(connection)
        connection.execute("UPDATE reminder_jobs SET outbound_message_id = NULL WHERE id = 1")
        connection.commit()
    run_alembic(database_path, "upgrade", REVISION_0015)
    with connect(database_path) as connection:
        connection.execute(
            "UPDATE outbound_messages SET workspace_id = 1, reminder_job_id = 1 WHERE id = 1"
        )
        connection.commit()

    run_alembic(database_path, "downgrade", REVISION_0014)
    with connect(database_path) as connection:
        assert connection.execute("SELECT outbound_message_id FROM reminder_jobs WHERE id = 1").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM outbound_messages").fetchone()[0] == 2

    run_alembic(database_path, "upgrade", REVISION_0015)
    with connect(database_path) as connection:
        assert connection.execute(
            "SELECT workspace_id, reminder_job_id FROM outbound_messages WHERE id = 1"
        ).fetchone() == (1, 1)
        assert connection.execute("SELECT COUNT(*) FROM outbound_messages").fetchone()[0] == 2
        assert connection.execute("SELECT idempotency_key FROM outbound_messages WHERE id = 1").fetchone()[0] == "legacy:linked"


def test_migrated_schema_matches_model_for_delivery_preparation_contract(tmp_path):
    database_path = tmp_path / "model-vs-migration.db"
    run_alembic(database_path, "upgrade", REVISION_0017)
    engine = create_engine(f"sqlite:///{database_path.as_posix()}", future=True)
    try:
        inspector = inspect(engine)
        for model in (ReminderJob, OutboundMessage):
            table_name = model.__tablename__
            database_columns = {column["name"]: column for column in inspector.get_columns(table_name)}
            model_columns = {column.name: column for column in model.__table__.columns}
            assert database_columns.keys() == model_columns.keys()
            for column_name in database_columns:
                assert database_columns[column_name]["nullable"] == model_columns[column_name].nullable
                assert database_columns[column_name]["type"]._type_affinity == model_columns[column_name].type._type_affinity

        job_uniques = {item["name"]: tuple(item["column_names"]) for item in inspector.get_unique_constraints("reminder_jobs")}
        outbound_uniques = {
            item["name"]: tuple(item["column_names"])
            for item in inspector.get_unique_constraints("outbound_messages")
        }
        outbound_foreign_keys = {
            item["name"]: (tuple(item["constrained_columns"]), item["referred_table"], tuple(item["referred_columns"]))
            for item in inspector.get_foreign_keys("outbound_messages")
        }
        assert job_uniques["uq_reminder_jobs_workspace_id_id"] == ("workspace_id", "id")
        assert outbound_uniques["uq_outbound_messages_reminder_job_id"] == ("reminder_job_id",)
        assert outbound_foreign_keys["fk_outbound_messages_workspace_reminder_job"] == (
            ("workspace_id", "reminder_job_id"),
            "reminder_jobs",
            ("workspace_id", "id"),
        )
        assert {item["name"] for item in inspector.get_check_constraints("reminder_jobs")} >= {
            "ck_reminder_jobs_environment",
            "ck_reminder_jobs_attempt_count_non_negative",
            "ck_reminder_jobs_max_attempts_positive",
            "ck_reminder_jobs_lease_transition",
        }
    finally:
        engine.dispose()


def test_safety_suite_does_not_enable_operational_delivery_runtime():
    project_root = Path(__file__).resolve().parents[2]
    production_sources = {
        path.relative_to(project_root).as_posix(): path.read_text(encoding="utf-8")
        for path in (
            project_root / "app/models/reminder_job.py",
            project_root / "app/models/outbound_message.py",
            project_root / "app/services/reminder_job_service.py",
            project_root / "alembic/versions/0015_delivery_preparation_schema_foundation.py",
        )
    }

    assert "lock_token" not in production_sources["app/services/reminder_job_service.py"]
    assert "lock_expires_at" not in production_sources["app/services/reminder_job_service.py"]
    assert "OutboundMessage" not in production_sources["app/services/reminder_job_service.py"]
    for source in production_sources.values():
        assert "DeliveryOrchestrator" not in source
        assert "prepare_delivery" not in source
        assert "SELECT FOR UPDATE" not in source
        assert "WHATSAPP_REAL_SEND_ENABLED = true" not in source
