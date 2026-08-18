from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Event
import os
import time

import pytest
from sqlalchemy import func, select, update

from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.delivery_preparation_service import (
    DeliveryPreparationDecision,
    DeliveryPreparationReason,
    DeliveryPreparationRollbackRequired,
)
from app.tests.test_delivery_preparation_integration import OWNER, TOKEN, prepare
from app.tests.test_delivery_preparation_integration_postgresql import (
    SimpleGraph,
    build_pg_service,
    configure_transaction,
    create_pg_graph,
    isolated_postgresql,
    postgresql_head,
    session_factory,
)
from app.tests.test_delivery_template_rendering_integration import (
    ALL_VARIABLES_COMPONENTS,
    ALL_VARIABLES_SCHEMA,
)


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires "
        "DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="Rendering integration requires an explicit disposable PostgreSQL URL.",
)


def test_postgresql_rendering_pipeline_persists_complete_bundle_after_commit(postgresql_head):
    session_local = session_factory(postgresql_head)
    with session_local() as db:
        graph = create_pg_graph(
            db,
            "domain-13v-pg-bundle",
            template_variable_schema=ALL_VARIABLES_SCHEMA,
            template_components=ALL_VARIABLES_COMPONENTS,
        )
        result = prepare(build_pg_service(db), graph)
        outbound = db.get(OutboundMessage, result.outbound_message_id)

        assert result.disposition is DeliveryPreparationDecision.PREPARED
        assert outbound.recipient_role == graph.recipient.role
        assert outbound.destination_normalization_version == "whatsapp-e164-v1"
        assert outbound.provider_template_id == graph.template.provider_template_id
        assert outbound.rendering_version == "restricted-components-v1"
        assert [component["type"] for component in outbound.template_components] == [
            "header",
            "body",
        ]
        assert outbound.template_components[1]["parameters"][0]["value"].endswith(
            graph.contact.name
        )
        assert len(outbound.rendered_components_fingerprint) == 64
        assert outbound.body is None
        assert outbound.raw_payload is None
        assert db.commit_calls == db.rollback_calls == db.close_calls == 0
        outbound_id = outbound.id
        db.commit()

    with session_local() as verification:
        assert verification.get(OutboundMessage, outbound_id).template_components


def test_postgresql_uncommitted_rendering_bundle_is_invisible_and_rollback_removes_it(
    postgresql_head,
):
    session_local = session_factory(postgresql_head)
    with session_local() as setup:
        graph = create_pg_graph(setup, "domain-13v-pg-visibility")
        job_id = graph.job.id
        workspace_id = graph.workspace.id

    first = session_local()
    second = session_local()
    try:
        graph_ref = SimpleGraph(workspace_id, first.get(ReminderJob, job_id))
        result = prepare(build_pg_service(first), graph_ref)
        assert result.disposition is DeliveryPreparationDecision.PREPARED
        assert second.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == job_id
            )
        ) == 0

        first.rollback()
        second.expire_all()
        assert second.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == job_id
            )
        ) == 0
        assert second.get(ReminderJob, job_id).status == "locked"
        assert second.get(ReminderJob, job_id).lock_token == TOKEN
    finally:
        first.close()
        second.close()


def test_postgresql_already_prepared_does_not_rerender_and_rejects_fingerprint_mismatch(
    postgresql_head,
    monkeypatch,
):
    session_local = session_factory(postgresql_head)
    with session_local() as db:
        graph = create_pg_graph(db, "domain-13v-pg-already")
        first = prepare(build_pg_service(db), graph)
        db.commit()

        service = build_pg_service(db)
        monkeypatch.setattr(
            service._template_rendering_pipeline,
            "build",
            lambda **_kwargs: pytest.fail("AlreadyPrepared re-rendered"),
        )
        repeated = prepare(service, graph)
        assert repeated.disposition is DeliveryPreparationDecision.ALREADY_PREPARED
        db.rollback()

        db.execute(
            update(OutboundMessage)
            .where(OutboundMessage.id == first.outbound_message_id)
            .values(rendered_components_fingerprint="b" * 64)
        )
        db.commit()
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            prepare(build_pg_service(db), graph)
        assert error.value.result.primary_reason is DeliveryPreparationReason.OUTBOX_CONFLICT
        db.rollback()
        assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1

        other = create_pg_graph(db, "domain-13v-pg-other")
        scoped = create_pg_graph(db, "domain-13v-pg-scope")
        scoped_service = build_pg_service(db)
        monkeypatch.setattr(
            scoped_service._template_rendering_pipeline,
            "build",
            lambda **_kwargs: pytest.fail("Rendering ran without visible owned job"),
        )

        invisible = scoped_service.prepare_claimed_job(
            workspace_id=other.workspace.id,
            job_id=scoped.job.id,
            environment="staging",
            owner=OWNER,
            lock_token=TOKEN,
        )
        assert invisible.primary_reason is DeliveryPreparationReason.JOB_NOT_FOUND_OR_NOT_VISIBLE
        with pytest.raises(DeliveryPreparationRollbackRequired) as error:
            scoped_service.prepare_claimed_job(
                workspace_id=scoped.workspace.id,
                job_id=scoped.job.id,
                environment="staging",
                owner="other-worker",
                lock_token=TOKEN,
            )
        assert error.value.result.primary_reason is DeliveryPreparationReason.OWNERSHIP_MISMATCH
        db.rollback()
        assert db.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == scoped.job.id
            )
        ) == 0


def test_postgresql_row_lock_serializes_rendering_and_creates_one_outbox(postgresql_head):
    session_local = session_factory(postgresql_head)
    with session_local() as setup:
        graph = create_pg_graph(setup, "domain-13v-pg-concurrency")
        job_id = graph.job.id
        workspace_id = graph.workspace.id

    first_entered = Event()
    release_first = Event()
    second_entered = Event()

    def worker(first_worker: bool):
        with session_local() as db:
            configure_transaction(db)
            service = build_pg_service(db)
            original_build = service._template_rendering_pipeline.build

            def observed_build(**kwargs):
                if first_worker:
                    first_entered.set()
                    assert release_first.wait(10)
                else:
                    second_entered.set()
                return original_build(**kwargs)

            service._template_rendering_pipeline.build = observed_build
            if not first_worker:
                assert first_entered.wait(10)
            graph_ref = SimpleGraph(workspace_id, db.get(ReminderJob, job_id))
            result = prepare(service, graph_ref)
            db.commit()
            return result.disposition

    with ThreadPoolExecutor(max_workers=2) as executor:
        first_future = executor.submit(worker, True)
        assert first_entered.wait(10)
        second_future = executor.submit(worker, False)
        time.sleep(0.3)
        assert not second_entered.is_set()
        release_first.set()
        first_result = first_future.result(timeout=20)
        second_result = second_future.result(timeout=20)

    assert first_result is DeliveryPreparationDecision.PREPARED
    assert second_result is DeliveryPreparationDecision.ALREADY_PREPARED
    assert not second_entered.is_set()
    with session_local() as verification:
        assert verification.scalar(
            select(func.count()).select_from(OutboundMessage).where(
                OutboundMessage.reminder_job_id == job_id
            )
        ) == 1
