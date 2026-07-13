from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.consent_log import ConsentLog
from app.models.message_template import MessageTemplate
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.message_template_service import (
    ALLOWED_CATEGORIES,
    ALLOWED_CHANNELS,
    ALLOWED_ENVIRONMENTS,
    ALLOWED_INTERNAL_STATUSES,
    ALLOWED_PROVIDERS,
    ALLOWED_PROVIDER_STATUSES,
    ALLOWED_PURPOSES,
    MessageTemplateService,
)


UTC_TIME = datetime(2026, 7, 13, 12, 0, tzinfo=timezone.utc)


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def create_workspace(db: Session, name: str) -> Workspace:
    workspace = Workspace(name=name, type="clinic")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def template_payload(workspace_id: int, **overrides):
    payload = {
        "workspace_id": workspace_id,
        "channel": "whatsapp",
        "provider": "meta",
        "template_key": "appointment_reminder",
        "language": "pt-BR",
        "category": "utility",
        "purpose": "appointment_reminder",
        "version": 1,
        "internal_status": "draft",
        "provider_status": "pending",
        "environment": "staging",
        "provider_account_reference": "meta-account-test-a",
    }
    payload.update(overrides)
    return payload


def identity_payload(workspace_id: int, **overrides):
    payload = template_payload(workspace_id, **overrides)
    return {
        field: payload[field]
        for field in (
            "workspace_id",
            "channel",
            "provider",
            "template_key",
            "language",
            "version",
            "environment",
            "provider_account_reference",
        )
    }


def create_template(db: Session, workspace: Workspace, **overrides) -> MessageTemplate:
    template = MessageTemplateService(db).create_template(**template_payload(workspace.id, **overrides))
    db.commit()
    db.refresh(template)
    return template


def test_create_template_validates_normalizes_and_only_flushes(db: Session):
    workspace = create_workspace(db, "Workspace templates")
    service = MessageTemplateService(db)

    template = service.create_template(
        **template_payload(
            workspace.id,
            template_key="  appointment_reminder  ",
            language=" pt-BR ",
            provider_account_reference=" meta-account-test-a ",
            variable_schema={"body": [{"name": "appointment_date", "type": "string"}]},
            components=[{"type": "body", "text": "Lembrete fictício"}],
            metadata={"source": "test"},
            valid_from=datetime(2026, 7, 13, 9, 0),
            valid_until=datetime(2026, 7, 14, 9, 0),
        )
    )

    assert template.id is not None
    assert template.template_key == "appointment_reminder"
    assert template.language == "pt-BR"
    assert template.provider_account_reference == "meta-account-test-a"
    assert template.valid_from == datetime(2026, 7, 13, 9, 0, tzinfo=timezone.utc)
    assert db.query(MessageTemplate).count() == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("channel", "invalid"),
        ("provider", "invalid"),
        ("category", "invalid"),
        ("purpose", "invalid"),
        ("internal_status", "invalid"),
        ("provider_status", "invalid"),
        ("environment", "invalid"),
    ],
)
def test_create_template_rejects_invalid_domain_values(db: Session, field: str, value: str):
    workspace = create_workspace(db, "Workspace domains")
    with pytest.raises(ValueError):
        MessageTemplateService(db).create_template(**template_payload(workspace.id, **{field: value}))


@pytest.mark.parametrize("version", [0, -1, True, "1"])
def test_create_template_rejects_invalid_version(db: Session, version):
    workspace = create_workspace(db, "Workspace version")
    with pytest.raises(ValueError):
        MessageTemplateService(db).create_template(**template_payload(workspace.id, version=version))


@pytest.mark.parametrize("field", ["template_key", "language", "provider_account_reference"])
@pytest.mark.parametrize("value", ["", "   ", None, 1])
def test_create_template_rejects_blank_or_invalid_required_identity_strings(db: Session, field: str, value):
    workspace = create_workspace(db, "Workspace strings")
    with pytest.raises(ValueError):
        MessageTemplateService(db).create_template(**template_payload(workspace.id, **{field: value}))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("variable_schema", []),
        ("variable_schema", {"bad": {1}}),
        ("components", {"not": "a list"}),
        ("components", ["not an object"]),
        ("components", [{"bad": {1}}]),
        ("metadata", []),
        ("metadata", {"bad": {1}}),
    ],
)
def test_create_template_rejects_invalid_json_shapes(db: Session, field: str, value):
    workspace = create_workspace(db, "Workspace json")
    with pytest.raises(ValueError):
        MessageTemplateService(db).create_template(**template_payload(workspace.id, **{field: value}))


def test_create_template_rejects_unknown_workspace_and_invalid_validity_window(db: Session):
    service = MessageTemplateService(db)
    with pytest.raises(ValueError, match="Workspace"):
        service.create_template(**template_payload(999))

    workspace = create_workspace(db, "Workspace validity")
    with pytest.raises(ValueError, match="Valid until"):
        service.create_template(
            **template_payload(
                workspace.id,
                valid_from=UTC_TIME,
                valid_until=UTC_TIME - timedelta(seconds=1),
            )
        )


def test_duplicate_logical_identity_is_rejected_before_a_second_record(db: Session):
    workspace = create_workspace(db, "Workspace identity")
    create_template(db, workspace)

    with pytest.raises(ValueError, match="logical identity"):
        MessageTemplateService(db).create_template(**template_payload(workspace.id, category="authentication"))
    assert db.query(MessageTemplate).count() == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("channel", "sms"),
        ("provider", "twilio"),
        ("language", "en"),
        ("version", 2),
        ("environment", "production"),
        ("provider_account_reference", "meta-account-test-b"),
    ],
)
def test_logical_identity_accepts_scope_variants(db: Session, field: str, value):
    workspace = create_workspace(db, "Workspace variants")
    create_template(db, workspace)
    create_template(db, workspace, **{field: value})
    assert db.query(MessageTemplate).count() == 2


def test_get_template_queries_respect_workspace_isolation(db: Session):
    workspace_a = create_workspace(db, "Workspace A")
    workspace_b = create_workspace(db, "Workspace B")
    template = create_template(db, workspace_a)
    service = MessageTemplateService(db)

    assert service.get_template_by_id(template.id) == template
    assert service.get_template_for_workspace(template.id, workspace_a.id) == template
    assert service.get_template_for_workspace(template.id, workspace_b.id) is None
    with pytest.raises(ValueError):
        service.get_template_for_workspace(template.id, 999)


def test_get_template_by_identity_requires_exact_scope_and_no_fallback(db: Session):
    workspace = create_workspace(db, "Workspace lookup")
    template = create_template(db, workspace)
    service = MessageTemplateService(db)

    assert service.get_template_by_identity(**identity_payload(workspace.id)) == template
    assert service.get_template_by_identity(**identity_payload(workspace.id, language="en")) is None
    assert service.get_template_by_identity(**identity_payload(workspace.id, version=2)) is None


def test_workspace_listing_filters_and_orders_templates_deterministically(db: Session):
    workspace_a = create_workspace(db, "Workspace listing A")
    workspace_b = create_workspace(db, "Workspace listing B")
    create_template(db, workspace_a, template_key="zeta", version=1)
    alpha_one = create_template(db, workspace_a, template_key="alpha", version=1)
    alpha_two = create_template(db, workspace_a, template_key="alpha", version=2, internal_status="active")
    create_template(db, workspace_b, template_key="alpha", version=3)
    service = MessageTemplateService(db)

    templates = service.list_templates_for_workspace(workspace_a.id)
    assert [template.id for template in templates] == [alpha_two.id, alpha_one.id, templates[2].id]
    assert [template.template_key for template in templates] == ["alpha", "alpha", "zeta"]
    assert service.list_templates_for_workspace(workspace_a.id, internal_status="active") == [alpha_two]
    assert service.list_templates_for_workspace(workspace_a.id, template_key=" alpha ") == [alpha_two, alpha_one]


def test_list_template_versions_does_not_mix_scope(db: Session):
    workspace = create_workspace(db, "Workspace versions")
    one = create_template(db, workspace, version=1)
    two = create_template(db, workspace, version=2)
    create_template(db, workspace, version=3, language="en")
    service = MessageTemplateService(db)

    versions = service.list_template_versions(
        workspace_id=workspace.id,
        channel="whatsapp",
        provider="meta",
        template_key="appointment_reminder",
        language="pt-BR",
        environment="staging",
        provider_account_reference="meta-account-test-a",
    )
    assert versions == [two, one]


def test_list_active_templates_uses_internal_status_only(db: Session):
    workspace = create_workspace(db, "Workspace active")
    active_pending = create_template(db, workspace, template_key="active_pending", internal_status="active")
    create_template(db, workspace, template_key="draft_approved", provider_status="approved")
    active_approved = create_template(
        db, workspace, template_key="active_approved", version=2, internal_status="active", provider_status="approved"
    )

    templates = MessageTemplateService(db).list_active_templates(workspace.id)
    assert {template.id for template in templates} == {active_pending.id, active_approved.id}


@pytest.mark.parametrize("status", sorted(ALLOWED_INTERNAL_STATUSES))
def test_update_internal_status_accepts_domain_values_without_touching_provider_status(db: Session, status: str):
    workspace = create_workspace(db, f"Workspace internal {status}")
    template = create_template(db, workspace, provider_status="approved")
    changed_at = UTC_TIME + timedelta(minutes=1)

    updated = MessageTemplateService(db).update_internal_status(template.id, workspace.id, status, changed_at=changed_at)

    assert updated is template
    assert template.internal_status == status
    assert template.provider_status == "approved"
    if status == "paused":
        assert template.paused_at == changed_at
    if status == "disabled":
        assert template.disabled_at == changed_at


def test_update_internal_status_is_scoped_and_rejects_invalid_values(db: Session):
    workspace_a = create_workspace(db, "Workspace status A")
    workspace_b = create_workspace(db, "Workspace status B")
    template = create_template(db, workspace_a)
    service = MessageTemplateService(db)

    assert service.update_internal_status(template.id, workspace_b.id, "active") is None
    with pytest.raises(ValueError):
        service.update_internal_status(template.id, workspace_a.id, "sendable")
    assert template.internal_status == "draft"


@pytest.mark.parametrize(
    ("status", "timestamp_field"),
    [
        ("approved", "approved_at"),
        ("rejected", "rejected_at"),
        ("paused", "paused_at"),
        ("disabled", "disabled_at"),
        ("pending", None),
        ("deleted", None),
        ("unknown", None),
    ],
)
def test_record_provider_status_records_observations_without_changing_internal_state(
    db: Session, status: str, timestamp_field: str | None
):
    workspace = create_workspace(db, f"Workspace provider {status}")
    template = create_template(db, workspace, internal_status="draft")
    observed_at = UTC_TIME + timedelta(minutes=2)

    updated = MessageTemplateService(db).record_provider_status(
        template.id,
        workspace.id,
        status,
        observed_at=observed_at,
        provider_template_id="fake-provider-id",
        provider_template_name="fake_provider_name",
    )

    assert updated is template
    assert template.provider_status == status
    assert template.internal_status == "draft"
    assert template.last_synced_at == observed_at
    assert template.provider_template_id == "fake-provider-id"
    assert template.provider_template_name == "fake_provider_name"
    if timestamp_field:
        assert getattr(template, timestamp_field) == observed_at


def test_record_provider_status_preserves_omitted_external_identity_and_is_scoped(db: Session):
    workspace_a = create_workspace(db, "Workspace provider A")
    workspace_b = create_workspace(db, "Workspace provider B")
    template = create_template(
        db,
        workspace_a,
        provider_template_id="existing-id",
        provider_template_name="existing-name",
    )
    service = MessageTemplateService(db)

    assert service.record_provider_status(template.id, workspace_b.id, "approved") is None
    service.record_provider_status(template.id, workspace_a.id, "approved", observed_at=UTC_TIME)
    assert template.provider_template_id == "existing-id"
    assert template.provider_template_name == "existing-name"
    with pytest.raises(ValueError):
        service.record_provider_status(template.id, workspace_a.id, "invalid")


def test_create_new_version_preserves_base_and_allows_explicit_safe_overrides(db: Session):
    workspace = create_workspace(db, "Workspace new version")
    base = create_template(
        db,
        workspace,
        internal_status="active",
        provider_status="approved",
        content_fingerprint="first",
        variable_schema={"body": [{"name": "date"}]},
        metadata={"revision": 1},
    )
    service = MessageTemplateService(db)

    newer = service.create_new_version(
        base.id,
        workspace.id,
        version=2,
        content_fingerprint="second",
        variable_schema={"body": [{"name": "time"}]},
        components=[{"type": "body", "text": "Conteúdo fictício v2"}],
        metadata={"revision": 2},
        internal_status="draft",
        provider_status="pending",
        provider_template_id="new-fake-id",
        valid_from=UTC_TIME,
    )

    assert newer.id != base.id
    assert newer.version == 2
    assert newer.workspace_id == base.workspace_id
    assert newer.channel == base.channel
    assert newer.provider == base.provider
    assert newer.template_key == base.template_key
    assert newer.language == base.language
    assert newer.environment == base.environment
    assert newer.provider_account_reference == base.provider_account_reference
    assert newer.content_fingerprint == "second"
    assert newer.internal_status == "draft"
    assert newer.provider_status == "pending"
    assert base.version == 1
    assert base.content_fingerprint == "first"
    assert base.internal_status == "active"


def test_create_new_version_rejects_duplicate_or_cross_workspace_base(db: Session):
    workspace_a = create_workspace(db, "Workspace version A")
    workspace_b = create_workspace(db, "Workspace version B")
    base = create_template(db, workspace_a)
    service = MessageTemplateService(db)

    with pytest.raises(ValueError, match="logical identity"):
        service.create_new_version(base.id, workspace_a.id, version=1)
    with pytest.raises(ValueError, match="does not exist"):
        service.create_new_version(base.id, workspace_b.id, version=2)


def test_catalog_operations_do_not_create_delivery_or_policy_side_effects(db: Session):
    workspace = create_workspace(db, "Workspace isolation")
    service = MessageTemplateService(db)
    template = service.create_template(
        **template_payload(workspace.id, internal_status="active", provider_status="approved")
    )
    service.record_provider_status(template.id, workspace.id, "approved", observed_at=UTC_TIME)
    service.create_new_version(template.id, workspace.id, version=2)

    assert db.query(ReminderRule).count() == 0
    assert db.query(ReminderJob).count() == 0
    assert db.query(OutboundMessage).count() == 0
    assert db.query(ConsentLog).count() == 0
    assert db.query(OptOutLog).count() == 0
    forbidden = {
        "can_send",
        "is_sendable",
        "is_approved_for_delivery",
        "authorize_delivery",
        "check_delivery",
        "render",
        "send",
        "sync_with_meta",
        "create_outbox",
    }
    assert not forbidden.intersection(dir(service))


@pytest.mark.parametrize(
    ("allowed_values", "field"),
    [
        (ALLOWED_CHANNELS, "channel"),
        (ALLOWED_PROVIDERS, "provider"),
        (ALLOWED_CATEGORIES, "category"),
        (ALLOWED_PURPOSES, "purpose"),
        (ALLOWED_INTERNAL_STATUSES, "internal_status"),
        (ALLOWED_PROVIDER_STATUSES, "provider_status"),
        (ALLOWED_ENVIRONMENTS, "environment"),
    ],
)
def test_create_template_accepts_all_declared_domain_values(db: Session, allowed_values: set[str], field: str):
    workspace = create_workspace(db, f"Workspace all values {field}")
    service = MessageTemplateService(db)
    for index, value in enumerate(sorted(allowed_values), start=1):
        payload = template_payload(workspace.id, version=index, **{field: value})
        if field == "channel" and value != "whatsapp":
            payload["provider"] = "internal"
        service.create_template(**payload)
    assert db.query(MessageTemplate).count() == len(allowed_values)
