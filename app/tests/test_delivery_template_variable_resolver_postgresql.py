from dataclasses import replace
from datetime import datetime
import os

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import sessionmaker

from app.models.contact import Contact
from app.models.reminder_job import ReminderJob
from app.models.workspace import Workspace
from app.services.delivery_preparation_context_resolver import DeliveryPreparationContextResolver
from app.services.delivery_template_variable_resolver import (
    DeliveryTemplateVariableResolutionError,
    DeliveryTemplateVariableResolutionReason,
    DeliveryTemplateVariableResolver,
)
from app.tests.test_delivery_preparation_context_resolver import (
    EVALUATED_AT,
    create_resolvable_graph,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.tests.test_delivery_template_variable_resolver import (
    EVENT_STARTS_AT,
    EVENT_TIMEZONE,
    all_variables_schema,
    schema_for,
    variable,
)


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="Variable resolver PostgreSQL tests require an explicit disposable database URL.",
)


def prepare_graph(db, suffix):
    graph = create_resolvable_graph(db, suffix)
    graph.event.starts_at = EVENT_STARTS_AT
    graph.event.timezone = EVENT_TIMEZONE
    db.commit()
    return graph


def prepare_context(db, graph):
    return DeliveryPreparationContextResolver(db).resolve(
        job=graph.job,
        workspace_id=graph.workspace.id,
        environment=graph.job.environment,
        evaluated_at=EVALUATED_AT,
    )


def resolve_variables(db, context, variable_schema):
    return DeliveryTemplateVariableResolver(db).resolve(
        context=context,
        variable_schema=variable_schema,
        evaluated_at=EVALUATED_AT,
    )


def test_postgresql_query_plan_is_minimal_tenant_scoped_and_lock_free(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=True, expire_on_commit=False, future=True)
    with session_local() as db:
        graph = prepare_graph(db, "pg-variable-query")
        context = prepare_context(db, graph)
        statements = []

        @event.listens_for(postgresql_head, "before_cursor_execute")
        def capture(_connection, _cursor, statement, _parameters, _context, _executemany):
            statements.append(statement.lower())

        try:
            result = resolve_variables(db, context, all_variables_schema())
        finally:
            event.remove(postgresql_head, "before_cursor_execute", capture)

        selects = [statement for statement in statements if statement.lstrip().startswith("select")]
        assert tuple(item.name for item in result.items) == (
            "workspace_name",
            "recipient_name",
            "event_date",
            "event_time",
        )
        assert len(selects) == 3
        assert "from workspaces" in selects[0]
        assert "from contacts" in selects[1] and "contacts.workspace_id" in selects[1]
        assert "from events" in selects[2] and "events.workspace_id" in selects[2]
        assert not any("reminder_jobs" in statement or "outbound_messages" in statement for statement in selects)
        assert not any("for update" in statement or "for share" in statement for statement in selects)


def test_postgresql_no_autoflush_preserves_pending_caller_state(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=True, expire_on_commit=False, future=True)
    with session_local() as db:
        graph = prepare_graph(db, "pg-variable-autoflush")
        context = prepare_context(db, graph)
        pending = Workspace(name="PG pending variable workspace", type="business")
        db.add(pending)
        graph.contact.phone = "+5511777777777"
        flushes = []

        def capture_flush(*_args):
            flushes.append(True)

        event.listen(db, "before_flush", capture_flush)
        try:
            result = resolve_variables(
                db,
                context,
                schema_for(variable("recipient_name", "string", 1)),
            )
        finally:
            event.remove(db, "before_flush", capture_flush)

        assert result.items[0].value == graph.contact.name
        assert flushes == []
        assert pending in db.new
        assert graph.contact in db.dirty


def test_postgresql_read_committed_visibility_changes_only_after_commit(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=False, expire_on_commit=False, future=True)
    with session_local() as setup:
        graph = prepare_graph(setup, "pg-variable-visibility")
        job_id = graph.job.id
        contact_id = graph.contact.id
        original_name = graph.contact.name

    writer = session_local()
    reader = session_local()
    try:
        job = reader.get(ReminderJob, job_id)
        context = DeliveryPreparationContextResolver(reader).resolve(
            job=job,
            workspace_id=job.workspace_id,
            environment=job.environment,
            evaluated_at=EVALUATED_AT,
        )
        contact = writer.get(Contact, contact_id)
        contact.name = "Committed recipient name"
        writer.flush()

        before_commit = resolve_variables(
            reader,
            context,
            schema_for(variable("recipient_name", "string", 1)),
        )
        assert before_commit.items[0].value == original_name

        writer.commit()
        after_commit = resolve_variables(
            reader,
            context,
            schema_for(variable("recipient_name", "string", 1)),
        )
        assert after_commit.items[0].value == "Committed recipient name"
    finally:
        writer.rollback()
        reader.rollback()
        writer.close()
        reader.close()


def test_postgresql_resolver_does_not_block_related_contact_update(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=False, expire_on_commit=False, future=True)
    with session_local() as setup:
        graph = prepare_graph(setup, "pg-variable-lock")
        job_id = graph.job.id
        contact_id = graph.contact.id

    reader = session_local()
    writer = session_local()
    try:
        job = reader.get(ReminderJob, job_id)
        context = DeliveryPreparationContextResolver(reader).resolve(
            job=job,
            workspace_id=job.workspace_id,
            environment=job.environment,
            evaluated_at=EVALUATED_AT,
        )
        resolve_variables(
            reader,
            context,
            schema_for(variable("recipient_name", "string", 1)),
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


def test_postgresql_contact_and_event_are_isolated_by_workspace(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=False, expire_on_commit=False, future=True)
    with session_local() as db:
        graph = prepare_graph(db, "pg-variable-tenant-a")
        other = prepare_graph(db, "pg-variable-tenant-b")
        context = prepare_context(db, graph)

        with pytest.raises(DeliveryTemplateVariableResolutionError) as contact_error:
            resolve_variables(
                db,
                replace(context, contact_id=other.contact.id),
                schema_for(variable("recipient_name", "string", 1)),
            )
        assert contact_error.value.reason is DeliveryTemplateVariableResolutionReason.CONTACT_NOT_VISIBLE

        with pytest.raises(DeliveryTemplateVariableResolutionError) as event_error:
            resolve_variables(
                db,
                replace(context, event_id=other.event.id),
                schema_for(variable("event_date", "date", 1)),
            )
        assert event_error.value.reason is DeliveryTemplateVariableResolutionReason.EVENT_NOT_VISIBLE


def test_postgresql_event_values_are_typed_and_timezone_aware_at_source(postgresql_head):
    session_local = sessionmaker(bind=postgresql_head, autoflush=False, expire_on_commit=False, future=True)
    with session_local() as db:
        graph = prepare_graph(db, "pg-variable-timezone")
        context = prepare_context(db, graph)

        result = resolve_variables(
            db,
            context,
            schema_for(
                variable("event_date", "date", 1),
                variable("event_time", "time", 2),
            ),
        )

        assert isinstance(graph.event.starts_at, datetime)
        assert graph.event.starts_at.tzinfo is not None
        assert result.items[0].value.isoformat() == "2026-07-23"
        assert result.items[1].value.isoformat() == "09:30:00"
