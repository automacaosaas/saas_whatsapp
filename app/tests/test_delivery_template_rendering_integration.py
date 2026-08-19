from __future__ import annotations

from dataclasses import replace
import inspect

import pytest
from sqlalchemy import func, select, update

from app.models.notification_recipient import NotificationRecipient
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.services.delivery_preparation_context_resolver import (
    DeliveryPreparationContextResolutionError,
    DeliveryPreparationContextResolutionReason,
)
from app.services.delivery_preparation_service import (
    DeliveryPreparationDecision,
    DeliveryPreparationReason,
    DeliveryPreparationRollbackRequired,
)
from app.services.delivery_template_renderer import DeliveryTemplateRenderingError
from app.services.delivery_template_rendering_pipeline import DeliveryTemplateRenderingPipeline
from app.services.delivery_template_variable_resolver import (
    DeliveryTemplateVariableResolutionError,
    DeliveryTemplateVariableResolver,
)
from app.tests.test_delivery_preparation_integration import (
    DESTINATION,
    EVALUATED_AT,
    TOKEN,
    add_opt_out,
    build_concrete_service,
    create_graph,
    database,
    prepare,
)


ALL_VARIABLES_SCHEMA = {
    "header": [
        {"name": "workspace_name", "type": "string", "required": True, "position": 1}
    ],
    "body": [
        {"name": "recipient_name", "type": "string", "required": True, "position": 1},
        {"name": "event_date", "type": "date", "required": True, "position": 2},
        {"name": "event_time", "type": "time", "required": True, "position": 3},
    ],
    "buttons": [],
}
ALL_VARIABLES_COMPONENTS = [
    {
        "type": "header",
        "parameters": [{"position": 1, "value_template": "{{workspace_name}}"}],
    },
    {
        "type": "body",
        "parameters": [
            {"position": 1, "value_template": "Olá, {{recipient_name}}"},
            {"position": 2, "value_template": "Data: {{event_date}}"},
            {"position": 3, "value_template": "Hora: {{event_time}}"},
        ],
    },
]


def test_explicit_composition_shares_one_session_and_keeps_pure_stages_sessionless(database):
    service, _ = build_concrete_service(database.db)
    pipeline = service._template_rendering_pipeline

    assert isinstance(pipeline, DeliveryTemplateRenderingPipeline)
    assert pipeline._variable_resolver.db is database.db
    assert service._context_resolver.db is database.db
    assert service._delivery_guard._db is database.db
    assert not hasattr(pipeline._renderer, "db")
    assert not hasattr(pipeline._component_builder, "db")
    assert not hasattr(service._snapshot_builder, "db")


def test_literal_template_persists_complete_rendering_bundle(database):
    graph = create_graph(database.db, "domain-13v-literal")
    service, _ = build_concrete_service(database.db)

    result = prepare(service, graph)
    outbound = database.db.get(OutboundMessage, result.outbound_message_id)

    assert result.disposition is DeliveryPreparationDecision.PREPARED
    assert outbound.recipient_role == "patient"
    assert outbound.destination_normalization_version == "whatsapp-e164-v1"
    assert outbound.provider_template_id == graph.template.provider_template_id
    assert outbound.rendering_version == "restricted-components-v1"
    assert outbound.body is None
    assert outbound.raw_payload is None
    assert outbound.template_components[0]["parameters"][0]["value"] == "Lembrete de consulta"
    assert len(outbound.rendered_components_fingerprint) == 64
    assert outbound.rendered_components_fingerprint == outbound.rendered_components_fingerprint.lower()


def test_all_authorized_variables_use_real_sources_timezone_order_and_minimal_pii(database):
    graph = create_graph(
        database.db,
        "domain-13v-all-vars",
        template_variable_schema=ALL_VARIABLES_SCHEMA,
        template_components=ALL_VARIABLES_COMPONENTS,
    )
    service, _ = build_concrete_service(database.db)

    result = prepare(service, graph)
    outbound = database.db.get(OutboundMessage, result.outbound_message_id)
    components = outbound.template_components

    assert [item["type"] for item in components] == ["header", "body"]
    assert components[0]["parameters"][0]["value"] == graph.workspace.name
    assert [item["position"] for item in components[1]["parameters"]] == [1, 2, 3]
    assert components[1]["parameters"][0]["value"] == f"Olá, {graph.contact.name}"
    assert components[1]["parameters"][1]["value"] == "Data: 22/07/2026"
    assert components[1]["parameters"][2]["value"] == "Hora: 14:00"
    serialized = repr(components)
    assert DESTINATION not in serialized
    assert graph.event.title not in serialized
    assert graph.job.idempotency_key not in serialized


def test_pipeline_is_deterministic_and_single_pass_for_braces_inside_values(database):
    graph = create_graph(
        database.db,
        "domain-13v-single-pass",
        template_variable_schema={
            "header": [],
            "body": [
                {"name": "recipient_name", "type": "string", "required": True, "position": 1}
            ],
            "buttons": [],
        },
        template_components=[
            {
                "type": "body",
                "parameters": [{"position": 1, "value_template": "Olá {{recipient_name}}"}],
            }
        ],
    )
    graph.contact.name = "Nome {{event_date}}"
    database.db.commit()
    context = build_concrete_service(database.db)[0]._context_resolver.resolve(
        job=graph.job,
        workspace_id=graph.workspace.id,
        environment="staging",
        evaluated_at=EVALUATED_AT,
    )
    pipeline = build_concrete_service(database.db)[0]._template_rendering_pipeline

    first = pipeline.build(context=context, evaluated_at=EVALUATED_AT)
    second = pipeline.build(context=context, evaluated_at=EVALUATED_AT)

    assert first == second
    assert first.components[0].parameters[0].value == "Olá Nome {{event_date}}"


def test_real_pipeline_order_is_after_guard_and_before_snapshot(database, monkeypatch):
    graph = create_graph(database.db, "domain-13v-order")
    service, _ = build_concrete_service(database.db)
    order = []

    original_eligibility = service._eligibility_service.evaluate
    original_guard = service._delivery_guard.evaluate
    original_pipeline = service._template_rendering_pipeline.build
    snapshot_builder_type = type(service._snapshot_builder)
    original_snapshot = snapshot_builder_type.build
    original_insert = service._insert_outbox

    monkeypatch.setattr(
        service._eligibility_service,
        "evaluate",
        lambda context: (order.append("eligibility"), original_eligibility(context))[1],
    )
    monkeypatch.setattr(
        service._delivery_guard,
        "evaluate",
        lambda context: (order.append("guard"), original_guard(context))[1],
    )
    monkeypatch.setattr(
        service._template_rendering_pipeline,
        "build",
        lambda **kwargs: (order.append("rendering_pipeline"), original_pipeline(**kwargs))[1],
    )
    monkeypatch.setattr(
        snapshot_builder_type,
        "build",
        lambda self, **kwargs: (order.append("snapshot"), original_snapshot(self, **kwargs))[1],
    )
    monkeypatch.setattr(
        service,
        "_insert_outbox",
        lambda *args: (order.append("insert"), original_insert(*args))[1],
    )

    assert prepare(service, graph).disposition is DeliveryPreparationDecision.PREPARED
    assert order == ["eligibility", "guard", "rendering_pipeline", "snapshot", "insert"]


def test_blocked_compliance_path_does_not_resolve_or_render_pii(database, monkeypatch):
    graph = create_graph(database.db, "domain-13v-blocked")
    add_opt_out(database.db, graph)
    service, _ = build_concrete_service(database.db)
    monkeypatch.setattr(
        service._template_rendering_pipeline,
        "build",
        lambda **_kwargs: pytest.fail("rendering pipeline ran after compliance block"),
    )

    result = prepare(service, graph)

    assert result.disposition is DeliveryPreparationDecision.BLOCKED
    assert database.db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_production_guard_blocks_before_rendering(database, monkeypatch):
    graph = create_graph(database.db, "domain-13v-production", environment="production")
    service, _ = build_concrete_service(database.db)
    monkeypatch.setattr(
        service._template_rendering_pipeline,
        "build",
        lambda **_kwargs: pytest.fail("rendering pipeline ran in blocked production"),
    )

    result = prepare(service, graph)

    assert result.primary_reason is DeliveryPreparationReason.DELIVERY_GUARD_BLOCKED
    assert database.db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_real_variable_resolver_failure_stops_later_stages(database):
    graph = create_graph(database.db, "domain-13v-resolver-failure")
    service, _ = build_concrete_service(database.db)
    context = service._context_resolver.resolve(
        job=graph.job,
        workspace_id=graph.workspace.id,
        environment="staging",
        evaluated_at=EVALUATED_AT,
    )
    invalid = replace(
        context,
        template_variable_schema={
            "header": [],
            "body": [{"name": "metadata", "type": "string", "required": True, "position": 1}],
            "buttons": [],
        },
    )

    with pytest.raises(DeliveryTemplateVariableResolutionError):
        service._template_rendering_pipeline.build(context=invalid, evaluated_at=EVALUATED_AT)


def test_real_renderer_and_component_failures_are_sanitized_and_persist_nothing(database):
    malformed = create_graph(database.db, "domain-13v-renderer-failure")
    malformed.template.components = [
        {"type": "body", "parameters": [{"position": 1, "value_template": "{{unknown}}"}]}
    ]
    database.db.commit()
    service, _ = build_concrete_service(database.db)
    with pytest.raises(DeliveryTemplateRenderingError):
        prepare(service, malformed)
    database.db.rollback()

    missing_body = create_graph(database.db, "domain-13v-component-failure")
    missing_body.template.components = []
    database.db.commit()
    result = prepare(build_concrete_service(database.db)[0], missing_body)

    assert result.disposition is DeliveryPreparationDecision.BLOCKED
    assert (
        result.primary_reason
        is DeliveryPreparationReason.PROVIDER_CAPABILITY_GUARD_BLOCKED
    )

    assert database.db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_legacy_null_normalization_binding_fails_closed(database):
    graph = create_graph(database.db, "domain-13v-legacy-null")
    database.db.execute(
        update(NotificationRecipient)
        .where(NotificationRecipient.id == graph.recipient.id)
        .values(destination_normalization_version=None)
    )
    database.db.commit()

    with pytest.raises(DeliveryPreparationContextResolutionError) as error:
        prepare(build_concrete_service(database.db)[0], graph)

    assert error.value.reason is (
        DeliveryPreparationContextResolutionReason.DESTINATION_NORMALIZATION_VERSION_UNRESOLVED
    )
    assert database.db.scalar(select(func.count()).select_from(OutboundMessage)) == 0


def test_external_rollback_removes_components_and_restores_claim(database):
    graph = create_graph(database.db, "domain-13v-rollback")
    result = prepare(build_concrete_service(database.db)[0], graph)
    assert database.db.get(OutboundMessage, result.outbound_message_id).template_components

    database.db.rollback()

    with database.session_local() as verification:
        job = verification.get(ReminderJob, graph.job.id)
        assert job.status == "locked"
        assert job.lock_token == TOKEN
        assert verification.scalar(select(func.count()).select_from(OutboundMessage)) == 0


@pytest.mark.parametrize(
    "updates",
    [
        {"recipient_role": "caregiver"},
        {"destination_normalization_version": None},
        {"provider_template_id": "other-provider-id"},
        {"rendering_version": None, "rendered_components_fingerprint": None},
        {"rendered_components_fingerprint": "b" * 64},
        {
            "template_components": [
                {
                    "type": "body",
                    "parameters": [
                        {"position": 1, "value_type": "text", "value": "Alterado"}
                    ],
                }
            ]
        },
    ],
)
def test_already_prepared_rejects_each_rendering_binding_mismatch(database, updates):
    suffix = next(iter(updates))
    graph = create_graph(database.db, f"domain-13v-mismatch-{suffix}")
    service, _ = build_concrete_service(database.db)
    result = prepare(service, graph)
    database.db.commit()
    database.db.execute(
        update(OutboundMessage)
        .where(OutboundMessage.id == result.outbound_message_id)
        .values(**updates)
    )
    database.db.commit()

    with pytest.raises(DeliveryPreparationRollbackRequired) as error:
        prepare(build_concrete_service(database.db)[0], graph)

    assert error.value.result.primary_reason is DeliveryPreparationReason.OUTBOX_CONFLICT
    assert database.db.scalar(select(func.count()).select_from(OutboundMessage)) == 1


def test_already_prepared_is_read_only_and_does_not_rerender(database, monkeypatch):
    graph = create_graph(database.db, "domain-13v-already")
    first = prepare(build_concrete_service(database.db)[0], graph)
    database.db.commit()
    service, _ = build_concrete_service(database.db)
    monkeypatch.setattr(
        service._template_rendering_pipeline,
        "build",
        lambda **_kwargs: pytest.fail("already prepared re-rendered"),
    )

    second = prepare(service, graph)

    assert second.disposition is DeliveryPreparationDecision.ALREADY_PREPARED
    assert second.outbound_message_id == first.outbound_message_id
    assert database.db.scalar(select(func.count()).select_from(OutboundMessage)) == 1


def test_no_provider_http_scheduler_or_dispatcher_is_reachable_from_pipeline():
    source = inspect.getsource(DeliveryTemplateRenderingPipeline).lower()
    for forbidden in (
        "requests",
        "httpx",
        "urllib",
        "whatsappservice",
        "dispatcher",
        "scheduler",
        "apscheduler",
        "provider_client",
        "commit(",
        "rollback(",
    ):
        assert forbidden not in source
