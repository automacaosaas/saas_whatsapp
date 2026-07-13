from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
import inspect

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.consent_log import ConsentLog
from app.models.contact import Contact
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.workspace import Workspace
from app.services.consent_log_service import ConsentLogService
from app.services.opt_out_guard import (
    OptOutGuard,
    OptOutGuardContext,
    OptOutGuardDecision,
    OptOutGuardReason,
)
from app.services.opt_out_service import OptOutService, OptOutState
from app.services.template_guard import TemplateGuard
from app.services.whatsapp_service import WhatsAppService


EVALUATED_AT = datetime(2099, 1, 1, 12, 0, tzinfo=timezone.utc)


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, future=True)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def create_workspace(db: Session, name: str = "workspace-optout-guard-a") -> Workspace:
    workspace = Workspace(name=name, type="personal")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def create_contact(db: Session, workspace: Workspace, phone: str = "+15550004001") -> Contact:
    contact = Contact(
        workspace_id=workspace.id,
        name="Opt-out guard contact",
        phone=phone,
        email="optout-guard@example.invalid",
        kind="client",
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def context_for(workspace: Workspace, contact: Contact, **overrides) -> OptOutGuardContext:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "scope": "reminder",
        "evaluated_at": EVALUATED_AT,
    }
    payload.update(overrides)
    return OptOutGuardContext(**payload)


def guard(db: Session) -> OptOutGuard:
    return OptOutGuard(OptOutService(db))


def register_opt_out(db: Session, workspace: Workspace, contact: Contact, **overrides) -> OptOutLog:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "scope": "reminder",
        "source": "manual",
        "effective_at": EVALUATED_AT - timedelta(minutes=1),
        "captured_at": EVALUATED_AT - timedelta(minutes=1),
    }
    payload.update(overrides)
    return OptOutService(db).register_opt_out(**payload)


def register_resubscription(db: Session, workspace: Workspace, contact: Contact, **overrides) -> OptOutLog:
    payload = {
        "workspace_id": workspace.id,
        "contact_id": contact.id,
        "channel": "whatsapp",
        "destination": contact.phone,
        "scope": "reminder",
        "source": "manual",
        "effective_at": EVALUATED_AT - timedelta(minutes=1),
        "captured_at": EVALUATED_AT - timedelta(minutes=1),
    }
    payload.update(overrides)
    return OptOutService(db).register_resubscription(**payload)


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_guard_public_api_is_limited_to_evaluate():
    public_methods = {name for name in dir(OptOutGuard) if not name.startswith("_")}
    forbidden_methods = {"can_send", "authorize_delivery", "create_outbox", "cancel_job", "send", "reactivate_job"}
    source = inspect.getsource(OptOutGuard)
    forbidden_dependencies = (
        "ConsentLogService",
        "TemplateGuard",
        "ReminderJobService",
        "OutboundMessage",
        "WhatsAppService",
    )

    assert public_methods == {"evaluate"}
    assert not public_methods.intersection(forbidden_methods)
    assert not any(dependency in source for dependency in forbidden_dependencies)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("workspace_id", 0),
        ("contact_id", 0),
        ("channel", "push"),
        ("destination", ""),
        ("destination", "   "),
        ("scope", "clinical"),
        ("evaluated_at", datetime(2099, 1, 1, 12, 0)),
    ],
)
def test_guard_rejects_invalid_context(db: Session, field: str, value):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    payload = {field: value}

    with pytest.raises(ValueError):
        guard(db).evaluate(context_for(workspace, contact, **payload))


def test_no_history_is_not_blocked_and_does_not_authorize_delivery(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)

    result = guard(db).evaluate(context_for(workspace, contact))

    assert result.decision == OptOutGuardDecision.NOT_BLOCKED
    assert result.reason == OptOutGuardReason.NO_ACTIVE_OPT_OUT
    assert result.evaluated_at == EVALUATED_AT
    assert result.exact_scope_state == OptOutState.UNKNOWN
    assert result.all_scope_state == OptOutState.UNKNOWN
    assert "authorized" not in result.decision.value


@pytest.mark.parametrize(
    ("scope", "action", "expected_decision", "expected_reason"),
    [
        ("reminder", "opt_out", OptOutGuardDecision.BLOCKED, OptOutGuardReason.EXACT_SCOPE_OPTED_OUT),
        ("reminder", "resubscribe", OptOutGuardDecision.NOT_BLOCKED, OptOutGuardReason.EXACT_SCOPE_RESUBSCRIBED),
        ("all", "opt_out", OptOutGuardDecision.BLOCKED, OptOutGuardReason.ALL_SCOPE_OPTED_OUT),
        ("all", "resubscribe", OptOutGuardDecision.NOT_BLOCKED, OptOutGuardReason.ALL_SCOPE_RESUBSCRIBED),
    ],
)
def test_exact_scope_and_all_scope_results_are_explicit(
    db: Session,
    scope: str,
    action: str,
    expected_decision: OptOutGuardDecision,
    expected_reason: OptOutGuardReason,
):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register = register_opt_out if action == "opt_out" else register_resubscription
    register(db, workspace, contact, scope=scope)

    result = guard(db).evaluate(context_for(workspace, contact, scope=scope))

    assert (result.decision, result.reason) == (expected_decision, expected_reason)
    assert result.all_scope_state is None if scope == "all" else result.all_scope_state == OptOutState.UNKNOWN


@pytest.mark.parametrize("scope", ["reminder", "marketing", "transactional"])
def test_all_scope_opt_out_blocks_every_specific_scope(db: Session, scope: str):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_opt_out(db, workspace, contact, scope="all")

    result = guard(db).evaluate(context_for(workspace, contact, scope=scope))

    assert (result.decision, result.reason) == (
        OptOutGuardDecision.BLOCKED,
        OptOutGuardReason.ALL_SCOPE_OPTED_OUT,
    )


@pytest.mark.parametrize(
    ("exact_action", "all_action", "decision", "reason"),
    [
        ("opt_out", None, OptOutGuardDecision.BLOCKED, OptOutGuardReason.EXACT_SCOPE_OPTED_OUT),
        (None, "opt_out", OptOutGuardDecision.BLOCKED, OptOutGuardReason.ALL_SCOPE_OPTED_OUT),
        ("resubscribe", "opt_out", OptOutGuardDecision.BLOCKED, OptOutGuardReason.ALL_SCOPE_OPTED_OUT),
        ("opt_out", "resubscribe", OptOutGuardDecision.BLOCKED, OptOutGuardReason.EXACT_SCOPE_OPTED_OUT),
        ("opt_out", "opt_out", OptOutGuardDecision.BLOCKED, OptOutGuardReason.EXACT_SCOPE_OPTED_OUT),
        ("resubscribe", "resubscribe", OptOutGuardDecision.NOT_BLOCKED, OptOutGuardReason.EXACT_SCOPE_RESUBSCRIBED),
        (None, "resubscribe", OptOutGuardDecision.NOT_BLOCKED, OptOutGuardReason.ALL_SCOPE_RESUBSCRIBED),
    ],
)
def test_scope_precedence_is_conservative_and_deterministic(
    db: Session,
    exact_action: str | None,
    all_action: str | None,
    decision: OptOutGuardDecision,
    reason: OptOutGuardReason,
):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    if exact_action == "opt_out":
        register_opt_out(db, workspace, contact)
    elif exact_action == "resubscribe":
        register_resubscription(db, workspace, contact)
    if all_action == "opt_out":
        register_opt_out(db, workspace, contact, scope="all")
    elif all_action == "resubscribe":
        register_resubscription(db, workspace, contact, scope="all")

    result = guard(db).evaluate(context_for(workspace, contact))

    assert (result.decision, result.reason) == (decision, reason)


def test_guard_uses_same_explicit_instant_for_exact_and_all(db: Session, monkeypatch):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    service = OptOutService(db)
    instance = OptOutGuard(service)
    received_as_of = []
    original = service.resolve_opt_out_state

    def track_as_of(**kwargs):
        received_as_of.append((kwargs["scope"], kwargs["as_of"]))
        return original(**kwargs)

    monkeypatch.setattr(service, "resolve_opt_out_state", track_as_of)

    instance.evaluate(context_for(workspace, contact))

    assert received_as_of == [("reminder", EVALUATED_AT), ("all", EVALUATED_AT)]


def test_evaluated_at_defaults_once_and_is_reused(db: Session, monkeypatch):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    fixed_now = EVALUATED_AT + timedelta(hours=1)
    monkeypatch.setattr("app.services.opt_out_guard.now_utc", lambda: fixed_now)
    service = OptOutService(db)
    instance = OptOutGuard(service)
    received_as_of = []
    original = service.resolve_opt_out_state

    def track_as_of(**kwargs):
        received_as_of.append(kwargs["as_of"])
        return original(**kwargs)

    monkeypatch.setattr(service, "resolve_opt_out_state", track_as_of)

    result = instance.evaluate(context_for(workspace, contact, evaluated_at=None))

    assert result.evaluated_at == fixed_now
    assert received_as_of == [fixed_now, fixed_now]


def test_as_of_ignores_future_facts_and_includes_equal_effective_time(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_opt_out(db, workspace, contact, effective_at=EVALUATED_AT + timedelta(seconds=1), captured_at=EVALUATED_AT)

    before_future = guard(db).evaluate(context_for(workspace, contact))
    assert before_future.reason == OptOutGuardReason.NO_ACTIVE_OPT_OUT

    at_future = guard(db).evaluate(context_for(workspace, contact, evaluated_at=EVALUATED_AT + timedelta(seconds=1)))
    assert at_future.reason == OptOutGuardReason.EXACT_SCOPE_OPTED_OUT


@pytest.mark.parametrize("scope", ["reminder", "all"])
def test_same_timestamp_tie_remains_opted_out(db: Session, scope: str):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_resubscription(db, workspace, contact, scope=scope, effective_at=EVALUATED_AT, captured_at=EVALUATED_AT)
    register_opt_out(db, workspace, contact, scope=scope, effective_at=EVALUATED_AT, captured_at=EVALUATED_AT)

    result = guard(db).evaluate(context_for(workspace, contact, scope=scope))

    assert result.decision == OptOutGuardDecision.BLOCKED
    assert result.reason == (
        OptOutGuardReason.ALL_SCOPE_OPTED_OUT if scope == "all" else OptOutGuardReason.EXACT_SCOPE_OPTED_OUT
    )


def test_workspace_contact_channel_and_destination_are_strictly_isolated(db: Session):
    workspace_a = create_workspace(db, "workspace-optout-guard-a")
    workspace_b = create_workspace(db, "workspace-optout-guard-b")
    contact_a = create_contact(db, workspace_a, "+15550004001")
    contact_b = create_contact(db, workspace_b, "+15550004001")
    register_opt_out(db, workspace_a, contact_a, destination="+15550004001", channel="whatsapp")

    assert guard(db).evaluate(context_for(workspace_b, contact_b)).reason == OptOutGuardReason.NO_ACTIVE_OPT_OUT
    assert guard(db).evaluate(context_for(workspace_a, contact_a, channel="sms")).reason == OptOutGuardReason.NO_ACTIVE_OPT_OUT
    assert guard(db).evaluate(context_for(workspace_a, contact_a, destination="+15550004002")).reason == OptOutGuardReason.NO_ACTIVE_OPT_OUT
    with pytest.raises(ValueError, match="Contact must belong to the opt-out workspace."):
        guard(db).evaluate(context_for(workspace_a, contact_b))


def test_destination_uses_only_external_trim_without_fallback(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_opt_out(db, workspace, contact)

    trimmed = guard(db).evaluate(context_for(workspace, contact, destination="  +15550004001  "))
    different = guard(db).evaluate(context_for(workspace, contact, destination="+1 5550004001"))

    assert trimmed.reason == OptOutGuardReason.EXACT_SCOPE_OPTED_OUT
    assert different.reason == OptOutGuardReason.NO_ACTIVE_OPT_OUT


def test_evaluate_is_read_only_and_does_not_create_runtime_records(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    log = register_opt_out(db, workspace, contact, source_reference="fake-message-reference", reason="fictitious")
    counts_before = {
        model: count(db, model)
        for model in (OptOutLog, ConsentLog, ReminderRule, ReminderJob, OutboundMessage)
    }
    log_state = (log.action, log.captured_at, log.effective_at, log.updated_at)

    result = guard(db).evaluate(context_for(workspace, contact))

    assert result.reason == OptOutGuardReason.EXACT_SCOPE_OPTED_OUT
    assert {model: count(db, model) for model in counts_before} == counts_before
    assert (log.action, log.captured_at, log.effective_at, log.updated_at) == log_state


def test_guard_does_not_call_external_or_other_guard_services(db: Session, monkeypatch):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)

    def fail(*args, **kwargs):
        raise AssertionError("OptOutGuard must not call an external or unrelated guard service.")

    monkeypatch.setattr(WhatsAppService, "send_text_message", fail)
    monkeypatch.setattr(WhatsAppService, "send_template_message", fail)
    monkeypatch.setattr(ConsentLogService, "resolve_consent_state", fail)
    monkeypatch.setattr(TemplateGuard, "evaluate", fail)

    assert guard(db).evaluate(context_for(workspace, contact)).reason == OptOutGuardReason.NO_ACTIVE_OPT_OUT


def test_result_is_deterministic_immutable_and_has_no_sensitive_context_data(db: Session):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    register_resubscription(db, workspace, contact, source_reference="fake-message-reference", reason="private detail")
    context = context_for(workspace, contact)

    first = guard(db).evaluate(context)
    second = guard(db).evaluate(context)

    assert first == second
    assert first.exact_scope == "reminder"
    assert "destination" not in first.__dataclass_fields__
    assert contact.phone not in repr(first)
    assert "fake-message-reference" not in repr(first)
    assert "private detail" not in repr(first)
    with pytest.raises(FrozenInstanceError):
        context.scope = "marketing"
    with pytest.raises(FrozenInstanceError):
        first.reason = OptOutGuardReason.NO_ACTIVE_OPT_OUT


def test_unexpected_service_state_is_indeterminate_without_fallback(db: Session, monkeypatch):
    workspace = create_workspace(db)
    contact = create_contact(db, workspace)
    service = OptOutService(db)
    monkeypatch.setattr(service, "resolve_opt_out_state", lambda **kwargs: "unexpected")

    result = OptOutGuard(service).evaluate(context_for(workspace, contact, scope="all"))

    assert (result.decision, result.reason) == (
        OptOutGuardDecision.INDETERMINATE,
        OptOutGuardReason.STATE_INDETERMINATE,
    )
