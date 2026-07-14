from datetime import datetime, timedelta, timezone
import inspect
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, inspect as sqlalchemy_inspect, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base
from app.models.channel_policy_rule import ChannelPolicyRule
from app.models.event import Event
from app.models.message_template import MessageTemplate
from app.models.notification_recipient import NotificationRecipient
from app.models.opt_out_log import OptOutLog
from app.models.outbound_message import OutboundMessage
from app.models.pending_reminder import PendingReminder
from app.models.reminder import Reminder
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.models.user import User
from app.models.workspace import Workspace
from app.services.channel_policy_service import ChannelPolicyService
from app.services.consent_guard import ConsentGuard
from app.services.opt_out_guard import OptOutGuard
from app.services.template_guard import TemplateGuard
from app.services.whatsapp_service import WhatsAppService


EVALUATED_AT = datetime(2026, 7, 14, 12, 0, tzinfo=timezone.utc)


def setup_db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return engine, testing_session_local


def create_workspace(db: Session, name: str) -> Workspace:
    workspace = Workspace(name=name, type="business")
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def policy_payload(workspace_id: int, **overrides) -> dict:
    payload = {
        "workspace_id": workspace_id,
        "channel": "whatsapp",
        "purpose": "appointment_reminder",
        "recipient_role": "primary",
        "environment": "staging",
        "effect": "allow",
        "status": "draft",
        "effective_from": None,
        "effective_until": None,
        "source": None,
        "reason": None,
        "metadata": None,
    }
    payload.update(overrides)
    return payload


def create_policy(service: ChannelPolicyService, workspace: Workspace, **overrides) -> ChannelPolicyRule:
    return service.create_rule(**policy_payload(workspace.id, **overrides))


def count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def create_legacy_records(db: Session, workspace: Workspace) -> dict[str, object]:
    user = User(whatsapp_id="fake-safety-user", phone_number="5511000000000", name="Safety User")
    db.add(user)
    db.flush()
    reminder = Reminder(
        user_id=user.id,
        description="legacy safety reminder",
        remind_at=EVALUATED_AT + timedelta(hours=1),
        status="scheduled",
    )
    pending_reminder = PendingReminder(
        user_id=user.id,
        description="legacy safety pending reminder",
        remind_at=EVALUATED_AT + timedelta(hours=2),
        expires_at=EVALUATED_AT + timedelta(days=1),
        status="pending",
        state="awaiting_confirmation",
    )
    event = Event(
        workspace_id=workspace.id,
        type="appointment",
        status="scheduled",
        title="Safety event",
        starts_at=EVALUATED_AT + timedelta(days=1),
    )
    db.add_all([reminder, pending_reminder, event])
    db.flush()
    recipient = NotificationRecipient(
        workspace_id=workspace.id,
        event_id=event.id,
        role="primary",
        channel="whatsapp",
        status="active",
        requires_response=False,
        response_status="not_required",
    )
    db.add(recipient)
    db.flush()
    reminder_rule = ReminderRule(
        workspace_id=workspace.id,
        event_id=event.id,
        notification_recipient_id=recipient.id,
        type="before_event",
        status="active",
        channel="whatsapp",
        template_key="legacy-template-key",
    )
    outbound_message = OutboundMessage(
        user_id=user.id,
        reminder_id=reminder.id,
        phone_number="5511000000000",
        message_type="text",
        body="legacy outbound body",
        idempotency_key="fake-channel-policy-safety-outbound",
    )
    db.add_all([reminder_rule, outbound_message])
    db.flush()
    reminder_job = ReminderJob(
        workspace_id=workspace.id,
        event_id=event.id,
        notification_recipient_id=recipient.id,
        reminder_rule_id=reminder_rule.id,
        status="pending",
        channel="whatsapp",
        scheduled_for=EVALUATED_AT + timedelta(days=1),
        idempotency_key="fake-channel-policy-safety-job",
        attempt_count=0,
        next_attempt_at=EVALUATED_AT + timedelta(days=1),
    )
    db.add(reminder_job)
    db.commit()
    return {
        "reminder": reminder,
        "pending_reminder": pending_reminder,
        "reminder_rule": reminder_rule,
        "reminder_job": reminder_job,
        "outbound_message": outbound_message,
    }


def legacy_snapshot(db: Session, records: dict[str, object]) -> dict:
    reminder = records["reminder"]
    pending_reminder = records["pending_reminder"]
    reminder_rule = records["reminder_rule"]
    reminder_job = records["reminder_job"]
    outbound_message = records["outbound_message"]
    return {
        "counts": {
            model.__name__: count(db, model)
            for model in (
                Reminder,
                PendingReminder,
                ReminderRule,
                ReminderJob,
                OutboundMessage,
                MessageTemplate,
                OptOutLog,
            )
        },
        "reminder_status": reminder.status,
        "pending_state": pending_reminder.state,
        "rule_status": reminder_rule.status,
        "rule_template_key": reminder_rule.template_key,
        "job_status": reminder_job.status,
        "job_attempt_count": reminder_job.attempt_count,
        "job_next_attempt_at": reminder_job.next_attempt_at,
        "job_outbound_message_id": reminder_job.outbound_message_id,
        "outbound_status": outbound_message.status,
    }


def candidate_context(workspace_id: int, **overrides) -> dict:
    context = {
        "workspace_id": workspace_id,
        "channel": "whatsapp",
        "purpose": "appointment_reminder",
        "recipient_role": "primary",
        "environment": "staging",
        "evaluated_at": EVALUATED_AT,
    }
    context.update(overrides)
    return context


def test_public_api_is_limited_to_catalog_operations_without_dangerous_methods():
    public_methods = {
        name
        for name, member in inspect.getmembers(ChannelPolicyService, predicate=inspect.isfunction)
        if not name.startswith("_")
    }

    assert public_methods == {
        "create_rule",
        "get_rule_by_id",
        "get_rule_for_workspace",
        "list_rules_for_workspace",
        "list_rules_by_dimensions",
        "list_candidate_rules",
        "update_rule_status",
        "update_draft_effective_period",
    }
    assert not public_methods.intersection(
        {
            "evaluate",
            "resolve_policy",
            "select_winner",
            "can_send",
            "authorize_delivery",
            "create_outbox",
            "cancel_job",
            "pause_rule",
            "send",
            "process_webhook",
            "update_rule",
        }
    )


def test_legacy_webhook_parser_and_scheduler_do_not_import_channel_policy_service():
    legacy_paths = (
        Path("app/api/webhook.py"),
        Path("app/services/parser_service.py"),
        Path("app/services/scheduler_service.py"),
    )

    for path in legacy_paths:
        assert "ChannelPolicyService" not in path.read_text(encoding="utf-8")


def test_allow_and_deny_policies_leave_legacy_records_rules_jobs_and_outbox_unchanged(monkeypatch):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-channel-policy-safety-a")
            records = create_legacy_records(db, workspace)
            before = legacy_snapshot(db, records)
            service = ChannelPolicyService(db)

            def fail_external_call(*args, **kwargs):
                raise AssertionError("ChannelPolicyService must not call guards or external messaging.")

            monkeypatch.setattr(WhatsAppService, "send_text_message", fail_external_call)
            monkeypatch.setattr(WhatsAppService, "send_template_message", fail_external_call)
            monkeypatch.setattr(TemplateGuard, "evaluate", fail_external_call)
            monkeypatch.setattr(ConsentGuard, "evaluate", fail_external_call)
            monkeypatch.setattr(OptOutGuard, "evaluate", fail_external_call)

            create_policy(service, workspace, status="active", effect="allow", reason="allow remains catalog data")
            create_policy(service, workspace, status="active", effect="deny", reason="deny remains catalog data")
            service.list_candidate_rules(**candidate_context(workspace.id))
            after = legacy_snapshot(db, records)

            assert before == after
            assert count(db, ChannelPolicyRule) == 2
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_and_updates_flush_without_commit_and_caller_rollback_reverts_them(monkeypatch):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-channel-policy-transaction")
            service = ChannelPolicyService(db)

            def fail_commit():
                raise AssertionError("ChannelPolicyService must not commit.")

            monkeypatch.setattr(db, "commit", fail_commit)
            created = create_policy(service, workspace, reason="rollback create")
            assert created.id is not None
            assert count(db, ChannelPolicyRule) == 1
            db.rollback()
            assert count(db, ChannelPolicyRule) == 0

            monkeypatch.undo()
            committed = create_policy(service, workspace, reason="rollback updates")
            db.commit()
            monkeypatch.setattr(db, "commit", fail_commit)
            service.update_draft_effective_period(
                committed.id,
                workspace.id,
                effective_from=EVALUATED_AT,
                effective_until=EVALUATED_AT + timedelta(days=1),
            )
            service.update_rule_status(committed.id, workspace.id, "active")
            db.rollback()
            db.refresh(committed)
            assert committed.status == "draft"
            assert committed.effective_from is None
            assert committed.effective_until is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_exact_duplicates_are_rejected_structurally_but_semantic_variants_are_preserved():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace_a = create_workspace(db, "workspace-channel-policy-duplicates-a")
            workspace_b = create_workspace(db, "workspace-channel-policy-duplicates-b")
            service = ChannelPolicyService(db)
            create_policy(
                service,
                workspace_a,
                source="manual_configuration",
                reason="safety test rule",
                metadata={"a": 1, "b": {"items": ["a", "b"]}},
            )

            with pytest.raises(ValueError, match="exact duplicate"):
                create_policy(
                    service,
                    workspace_a,
                    source="  manual_configuration  ",
                    reason="  safety test rule  ",
                    metadata={"b": {"items": ["a", "b"]}, "a": 1},
                )
            assert count(db, ChannelPolicyRule) == 1

            create_policy(service, workspace_a, metadata={"a": 1, "b": {"items": ["b", "a"]}})
            create_policy(service, workspace_a, effect="deny")
            create_policy(service, workspace_a, effective_from=EVALUATED_AT)
            create_policy(service, workspace_b)
            assert count(db, ChannelPolicyRule) == 5
            assert sqlalchemy_inspect(engine).get_unique_constraints("channel_policy_rules") == []
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_workspace_scoped_queries_and_read_only_operations_do_not_leak_or_mutate_records():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace_a = create_workspace(db, "workspace-channel-policy-query-a")
            workspace_b = create_workspace(db, "workspace-channel-policy-query-b")
            service = ChannelPolicyService(db)
            rule_a = create_policy(service, workspace_a, status="active", reason="workspace a")
            rule_b = create_policy(service, workspace_b, status="active", reason="workspace b")
            db.commit()
            before = (rule_a.status, rule_a.updated_at, count(db, ChannelPolicyRule))

            assert service.get_rule_by_id(rule_a.id) == rule_a
            assert service.get_rule_for_workspace(rule_a.id, workspace_a.id) == rule_a
            assert service.get_rule_for_workspace(rule_a.id, workspace_b.id) is None
            assert service.list_rules_for_workspace(workspace_a.id) == [rule_a]
            assert service.list_rules_by_dimensions(
                workspace_id=workspace_a.id,
                channel="whatsapp",
                environment="staging",
            ) == [rule_a]
            assert service.list_candidate_rules(**candidate_context(workspace_a.id)) == [rule_a]
            db.refresh(rule_a)

            assert (rule_a.status, rule_a.updated_at, count(db, ChannelPolicyRule)) == before
            assert rule_b.status == "active"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_candidate_listing_is_deterministic_inclusive_and_preserves_all_conflicts():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-channel-policy-candidates")
            service = ChannelPolicyService(db)
            all_all_deny = create_policy(
                service,
                workspace,
                status="active",
                purpose="all",
                recipient_role="all",
                effect="deny",
                reason="all all deny",
            )
            exact_all_allow = create_policy(
                service,
                workspace,
                status="active",
                recipient_role="all",
                effect="allow",
                reason="exact all allow",
            )
            all_exact_allow = create_policy(
                service,
                workspace,
                status="active",
                purpose="all",
                effect="allow",
                reason="all exact allow",
            )
            exact_exact_deny = create_policy(
                service,
                workspace,
                status="active",
                effect="deny",
                effective_from=EVALUATED_AT,
                effective_until=EVALUATED_AT,
                reason="exact exact deny",
            )
            future_rule = create_policy(
                service,
                workspace,
                status="active",
                effective_from=EVALUATED_AT + timedelta(microseconds=1),
                reason="future rule",
            )
            expired_rule = create_policy(
                service,
                workspace,
                status="active",
                effective_until=EVALUATED_AT - timedelta(microseconds=1),
                reason="expired rule",
            )
            create_policy(service, workspace, status="draft", reason="draft rule")

            first = service.list_candidate_rules(**candidate_context(workspace.id))
            second = service.list_candidate_rules(**candidate_context(workspace.id))
            candidate_ids = {rule.id for rule in first}
            assert [rule.id for rule in first] == [rule.id for rule in second]
            assert {all_all_deny.id, exact_all_allow.id, all_exact_allow.id, exact_exact_deny.id} == candidate_ids
            assert future_rule.id not in candidate_ids
            assert expired_rule.id not in candidate_ids
            assert {rule.effect for rule in first} == {"allow", "deny"}
            assert not hasattr(first, "decision")
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_candidate_filters_are_exact_across_workspace_channel_environment_purpose_and_role():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace_a = create_workspace(db, "workspace-channel-policy-filters-a")
            workspace_b = create_workspace(db, "workspace-channel-policy-filters-b")
            service = ChannelPolicyService(db)
            expected = create_policy(service, workspace_a, status="active", reason="expected")
            create_policy(service, workspace_a, status="active", channel="sms", reason="other channel")
            create_policy(service, workspace_a, status="active", environment="production", reason="other environment")
            create_policy(service, workspace_a, status="active", purpose="follow_up", reason="other purpose")
            create_policy(service, workspace_a, status="active", recipient_role="caregiver", reason="other role")
            create_policy(service, workspace_b, status="active", reason="other workspace")

            assert service.list_candidate_rules(**candidate_context(workspace_a.id)) == [expected]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_candidate_time_window_is_inclusive_and_queries_do_not_archive_or_mutate_rules():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-channel-policy-time-window")
            service = ChannelPolicyService(db)
            bounded_rule = create_policy(
                service,
                workspace,
                status="active",
                effective_from=EVALUATED_AT,
                effective_until=EVALUATED_AT + timedelta(hours=1),
                reason="bounded window",
            )
            db.commit()
            original_state = (bounded_rule.status, bounded_rule.updated_at)

            assert service.list_candidate_rules(
                **candidate_context(workspace.id, evaluated_at=EVALUATED_AT - timedelta(microseconds=1))
            ) == []
            assert service.list_candidate_rules(**candidate_context(workspace.id, evaluated_at=EVALUATED_AT)) == [bounded_rule]
            assert service.list_candidate_rules(
                **candidate_context(workspace.id, evaluated_at=EVALUATED_AT + timedelta(hours=1))
            ) == [bounded_rule]
            assert service.list_candidate_rules(
                **candidate_context(workspace.id, evaluated_at=EVALUATED_AT + timedelta(hours=1, microseconds=1))
            ) == []
            db.refresh(bounded_rule)
            assert (bounded_rule.status, bounded_rule.updated_at) == original_state
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_empty_candidate_collection_does_not_create_default_policy_or_operational_effects():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-channel-policy-empty")
            records = create_legacy_records(db, workspace)
            before = legacy_snapshot(db, records)
            candidates = ChannelPolicyService(db).list_candidate_rules(**candidate_context(workspace.id))

            assert candidates == []
            assert legacy_snapshot(db, records) == before
            assert count(db, ChannelPolicyRule) == 0
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_status_updates_are_workspace_scoped_and_preserve_all_other_rule_fields():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace_a = create_workspace(db, "workspace-channel-policy-status-a")
            workspace_b = create_workspace(db, "workspace-channel-policy-status-b")
            service = ChannelPolicyService(db)
            rule_a = create_policy(
                service,
                workspace_a,
                source="manual_configuration",
                reason="status safety",
                metadata={"ticket_reference": "FAKE-CHANNEL-POLICY-SAFETY-002"},
                effective_from=EVALUATED_AT,
                effective_until=EVALUATED_AT + timedelta(days=2),
            )
            rule_b = create_policy(service, workspace_b, reason="other tenant")
            preserved = (
                rule_a.channel,
                rule_a.purpose,
                rule_a.recipient_role,
                rule_a.environment,
                rule_a.effect,
                rule_a.effective_from,
                rule_a.effective_until,
                rule_a.source,
                rule_a.reason,
                rule_a.metadata_payload,
            )

            assert service.update_rule_status(rule_a.id, workspace_a.id, "active") is rule_a
            assert service.update_rule_status(rule_b.id, workspace_a.id, "disabled") is None
            assert rule_b.status == "draft"
            assert (
                rule_a.channel,
                rule_a.purpose,
                rule_a.recipient_role,
                rule_a.environment,
                rule_a.effect,
                rule_a.effective_from,
                rule_a.effective_until,
                rule_a.source,
                rule_a.reason,
                rule_a.metadata_payload,
            ) == preserved
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_none_and_metadata_list_order_follow_the_exact_duplicate_contract():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-channel-policy-metadata")
            service = ChannelPolicyService(db)
            create_policy(service, workspace)
            with pytest.raises(ValueError, match="exact duplicate"):
                create_policy(service, workspace)

            first_list = create_policy(
                service,
                workspace,
                metadata={"items": ["a", "b"]},
            )
            second_list = create_policy(
                service,
                workspace,
                metadata={"items": ["b", "a"]},
            )
            assert first_list.id != second_list.id
            assert count(db, ChannelPolicyRule) == 3
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_naive_evaluated_at_uses_the_same_utc_normalization_as_creation_and_updates():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-channel-policy-naive-query")
            service = ChannelPolicyService(db)
            rule = create_policy(
                service,
                workspace,
                status="active",
                effective_from=datetime(2026, 7, 14, 12, 0),
                effective_until=datetime(2026, 7, 14, 12, 0),
            )

            aware_result = service.list_candidate_rules(**candidate_context(workspace.id, evaluated_at=EVALUATED_AT))
            naive_result = service.list_candidate_rules(
                **candidate_context(workspace.id, evaluated_at=datetime(2026, 7, 14, 12, 0))
            )
            assert aware_result == [rule]
            assert naive_result == [rule]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("status", ["active", "disabled", "archived"])
def test_only_draft_rules_can_change_effective_period(status: str):
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, f"workspace-channel-policy-period-{status}")
            service = ChannelPolicyService(db)
            rule = create_policy(service, workspace, status=status)

            with pytest.raises(ValueError, match="Only draft"):
                service.update_draft_effective_period(
                    rule.id,
                    workspace.id,
                    effective_from=EVALUATED_AT,
                    effective_until=EVALUATED_AT,
                )
            assert rule.effective_from is None
            assert rule.effective_until is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_draft_period_update_normalizes_naive_datetimes_without_changing_semantic_fields():
    engine, testing_session_local = setup_db()
    try:
        with testing_session_local() as db:
            workspace = create_workspace(db, "workspace-channel-policy-naive")
            service = ChannelPolicyService(db)
            rule = create_policy(
                service,
                workspace,
                source="fake_admin_import",
                reason="naive datetime safety",
                metadata={"ticket_reference": "FAKE-CHANNEL-POLICY-SAFETY-001"},
            )
            before = (rule.channel, rule.purpose, rule.recipient_role, rule.environment, rule.effect, rule.status, rule.metadata_payload)

            service.update_draft_effective_period(
                rule.id,
                workspace.id,
                effective_from=datetime(2026, 7, 14, 10, 0),
                effective_until=datetime(2026, 7, 14, 11, 0),
            )

            assert rule.effective_from == datetime(2026, 7, 14, 10, 0, tzinfo=timezone.utc)
            assert rule.effective_until == datetime(2026, 7, 14, 11, 0, tzinfo=timezone.utc)
            assert (rule.channel, rule.purpose, rule.recipient_role, rule.environment, rule.effect, rule.status, rule.metadata_payload) == before
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
