import os

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import attributes, sessionmaker

from app.models.contact import Contact
from app.models.notification_recipient import NotificationRecipient
from app.models.reminder_job import ReminderJob
from app.models.workspace import Workspace
from app.services.delivery_preparation_context_resolver import (
    DeliveryPreparationContextResolutionError,
    DeliveryPreparationContextResolutionReason,
    DeliveryPreparationContextResolver,
)
from app.tests.test_delivery_preparation_context_resolver import (
    EVALUATED_AT,
    create_resolvable_graph,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="Context resolver PostgreSQL tests require an explicit disposable database URL.",
)


def resolver_arguments(graph):
    return {
        "job": graph.job,
        "workspace_id": graph.workspace.id,
        "environment": graph.job.environment,
        "evaluated_at": EVALUATED_AT,
    }


def test_postgresql_resolves_with_five_tenant_queries_and_no_locks(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=True, expire_on_commit=False, future=True)
    with session_local() as db:
        graph = create_resolvable_graph(db, "pg-query")
        statements = []

        @event.listens_for(postgresql_head, "before_cursor_execute")
        def capture(_connection, _cursor, statement, _parameters, _context, _executemany):
            statements.append(statement.lower())

        try:
            context = DeliveryPreparationContextResolver(db).resolve(**resolver_arguments(graph))
        finally:
            event.remove(postgresql_head, "before_cursor_execute", capture)

        selects = [statement for statement in statements if statement.lstrip().startswith("select")]
        assert context.job_id == graph.job.id
        assert len(selects) == 5
        assert not any("reminder_jobs" in statement for statement in selects)
        assert not any("for update" in statement or "for share" in statement for statement in selects)
        assert all("workspace_id" in statement for statement in selects)


def test_postgresql_no_autoflush_and_read_only_state(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=True, expire_on_commit=False, future=True)
    with session_local() as db:
        graph = create_resolvable_graph(db, "pg-autoflush")
        pending = Workspace(name="PG pending", type="business")
        db.add(pending)
        graph.contact.phone = "+5511777777777"
        flushes = []

        def capture_flush(*_args):
            flushes.append(True)

        event.listen(db, "before_flush", capture_flush)
        try:
            context = DeliveryPreparationContextResolver(db).resolve(**resolver_arguments(graph))
        finally:
            event.remove(db, "before_flush", capture_flush)

        assert context.destination == graph.recipient.destination
        assert flushes == []
        assert pending in db.new
        assert graph.contact in db.dirty


def test_postgresql_read_committed_visibility_has_no_global_cache(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=False, expire_on_commit=False, future=True)
    with session_local() as setup:
        graph = create_resolvable_graph(setup, "pg-visibility")
        job_id = graph.job.id
        recipient_id = graph.recipient.id
        contact_id = graph.contact.id
        original_destination = graph.recipient.destination

    session_a = session_local()
    session_b = session_local()
    try:
        recipient_a = session_a.get(NotificationRecipient, recipient_id)
        contact_a = session_a.get(Contact, contact_id)
        job_b = session_b.get(ReminderJob, job_id)
        recipient_a.destination = "+5511666666666"
        contact_a.phone = "+5511666666666"
        session_a.flush()

        resolver = DeliveryPreparationContextResolver(session_b)
        arguments = {
            "job": job_b,
            "workspace_id": job_b.workspace_id,
            "environment": job_b.environment,
            "evaluated_at": EVALUATED_AT,
        }
        before_commit = resolver.resolve(**arguments)
        assert before_commit.destination == original_destination

        session_a.commit()
        after_commit = resolver.resolve(**arguments)
        assert after_commit.destination == "+5511666666666"
    finally:
        session_a.rollback()
        session_b.rollback()
        session_a.close()
        session_b.close()


def test_postgresql_resolver_does_not_block_related_row_update(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=False, expire_on_commit=False, future=True)
    with session_local() as setup:
        graph = create_resolvable_graph(setup, "pg-lock")
        job_id = graph.job.id
        contact_id = graph.contact.id

    reader = session_local()
    writer = session_local()
    try:
        job = reader.get(ReminderJob, job_id)
        DeliveryPreparationContextResolver(reader).resolve(
            job=job,
            workspace_id=job.workspace_id,
            environment=job.environment,
            evaluated_at=EVALUATED_AT,
        )

        writer.execute(text("SET LOCAL lock_timeout = '2s'"))
        contact = writer.get(Contact, contact_id)
        contact.name = "Updated without resolver lock"
        writer.commit()
    finally:
        reader.rollback()
        writer.rollback()
        reader.close()
        writer.close()


def test_postgresql_template_resolution_is_tenant_scoped(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=False, expire_on_commit=False, future=True)
    with session_local() as db:
        graph = create_resolvable_graph(db, "pg-a")
        other = create_resolvable_graph(db, "pg-b")
        attributes.set_committed_value(graph.job, "message_template_id", other.template.id)

        with pytest.raises(DeliveryPreparationContextResolutionError) as error:
            DeliveryPreparationContextResolver(db).resolve(**resolver_arguments(graph))

        assert error.value.reason is DeliveryPreparationContextResolutionReason.TEMPLATE_NOT_FOUND_OR_OUT_OF_SCOPE
        assert other.template.id is not None
