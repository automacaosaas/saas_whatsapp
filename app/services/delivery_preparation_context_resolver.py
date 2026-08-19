"""Read-only resolution of authoritative delivery preparation context."""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import Enum

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session, object_session

from app.models.contact import Contact
from app.models.event import Event
from app.models.message_template import MessageTemplate
from app.models.notification_recipient import NotificationRecipient
from app.models.reminder_job import ReminderJob
from app.models.reminder_rule import ReminderRule
from app.services.channel_policy_service import ALLOWED_RECIPIENT_ROLES
from app.services.delivery_preparation_service import DeliveryPreparationContext
from app.services.message_template_service import (
    ALLOWED_CATEGORIES,
    ALLOWED_CHANNELS,
    ALLOWED_ENVIRONMENTS,
    ALLOWED_PROVIDERS,
)
from app.utils.datetime_utils import to_utc


ALLOWED_PREPARATION_PURPOSES = frozenset(
    {
        "appointment_reminder",
        "appointment_confirmation",
        "reschedule",
        "follow_up",
        "marketing_campaign",
    }
)

_EXPECTED_TEMPLATE_CATEGORY = {
    "appointment_reminder": "utility",
    "appointment_confirmation": "utility",
    "reschedule": "utility",
    "follow_up": "utility",
    "marketing_campaign": "marketing",
}

_REQUIRED_JOB_ATTRIBUTES = frozenset(
    {
        "id",
        "workspace_id",
        "event_id",
        "notification_recipient_id",
        "reminder_rule_id",
        "channel",
        "environment",
        "purpose",
        "message_template_id",
        "provider",
        "provider_account_reference",
        "provider_route_key",
        "template_key",
        "idempotency_key",
    }
)


class DeliveryPreparationContextResolutionReason(str, Enum):
    JOB_NOT_ATTACHED_OR_INVALID = "job_not_attached_or_invalid"
    WORKSPACE_MISMATCH = "workspace_mismatch"
    ENVIRONMENT_MISMATCH = "environment_mismatch"
    EVALUATED_AT_INVALID = "evaluated_at_invalid"
    EVENT_NOT_FOUND_OR_OUT_OF_SCOPE = "event_not_found_or_out_of_scope"
    RULE_NOT_FOUND_OR_OUT_OF_SCOPE = "rule_not_found_or_out_of_scope"
    RECIPIENT_NOT_FOUND_OR_OUT_OF_SCOPE = "recipient_not_found_or_out_of_scope"
    CONTACT_NOT_FOUND_OR_OUT_OF_SCOPE = "contact_not_found_or_out_of_scope"
    RELATIONSHIP_MISMATCH = "relationship_mismatch"
    CHANNEL_UNRESOLVED = "channel_unresolved"
    CHANNEL_MISMATCH = "channel_mismatch"
    DESTINATION_UNAVAILABLE = "destination_unavailable"
    DESTINATION_MISMATCH = "destination_mismatch"
    DESTINATION_NORMALIZATION_VERSION_UNRESOLVED = "destination_normalization_version_unresolved"
    PURPOSE_UNAVAILABLE = "purpose_unavailable"
    PURPOSE_UNSUPPORTED = "purpose_unsupported"
    RECIPIENT_ROLE_UNRESOLVED = "recipient_role_unresolved"
    TEMPLATE_BINDING_UNAVAILABLE = "template_binding_unavailable"
    TEMPLATE_NOT_FOUND_OR_OUT_OF_SCOPE = "template_not_found_or_out_of_scope"
    TEMPLATE_NOT_USABLE = "template_not_usable"
    TEMPLATE_CHANNEL_MISMATCH = "template_channel_mismatch"
    TEMPLATE_PURPOSE_MISMATCH = "template_purpose_mismatch"
    TEMPLATE_LANGUAGE_MISSING = "template_language_missing"
    TEMPLATE_MISMATCH = "template_mismatch"
    TEMPLATE_RENDERING_BINDING_UNAVAILABLE = "template_rendering_binding_unavailable"
    PROVIDER_ROUTE_BINDING_MISSING = "provider_route_binding_missing"
    PROVIDER_ROUTE_BINDING_INVALID = "provider_route_binding_invalid"


class DeliveryPreparationContextResolutionError(RuntimeError):
    """A sanitized fail-closed domain error."""

    def __init__(
        self,
        reason: DeliveryPreparationContextResolutionReason,
        *,
        retryable: bool,
    ) -> None:
        self.reason = reason
        self.retryable = retryable
        super().__init__(f"Delivery preparation context resolution failed: {reason.value}.")


class DeliveryPreparationContextResolver:
    """Resolve one immutable context without policy execution or side effects."""

    def __init__(self, db: Session) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        self.db = db

    def resolve(
        self,
        *,
        job: ReminderJob,
        workspace_id: int,
        environment: str,
        evaluated_at: datetime,
    ) -> DeliveryPreparationContext:
        self._validate_job_attachment(job)
        self._validate_positive_integer(workspace_id, DeliveryPreparationContextResolutionReason.WORKSPACE_MISMATCH)
        if job.workspace_id != workspace_id:
            self._fail(DeliveryPreparationContextResolutionReason.WORKSPACE_MISMATCH)
        self._validate_environment(job.environment, environment)
        self._validate_evaluated_at(evaluated_at)
        self._validate_job_ids(job)

        with self.db.no_autoflush:
            event_row = self.db.execute(
                select(Event.id, Event.workspace_id).where(
                    Event.id == job.event_id,
                    Event.workspace_id == workspace_id,
                )
            ).one_or_none()
            if event_row is None:
                self._fail(DeliveryPreparationContextResolutionReason.EVENT_NOT_FOUND_OR_OUT_OF_SCOPE, retryable=True)

            rule_row = self.db.execute(
                select(
                    ReminderRule.id,
                    ReminderRule.workspace_id,
                    ReminderRule.event_id,
                    ReminderRule.notification_recipient_id,
                    ReminderRule.channel,
                    ReminderRule.template_key,
                ).where(
                    ReminderRule.id == job.reminder_rule_id,
                    ReminderRule.workspace_id == workspace_id,
                    ReminderRule.event_id == job.event_id,
                    ReminderRule.notification_recipient_id == job.notification_recipient_id,
                )
            ).one_or_none()
            if rule_row is None:
                self._fail(DeliveryPreparationContextResolutionReason.RULE_NOT_FOUND_OR_OUT_OF_SCOPE, retryable=True)

            recipient_row = self.db.execute(
                select(
                    NotificationRecipient.id,
                    NotificationRecipient.workspace_id,
                    NotificationRecipient.event_id,
                    NotificationRecipient.contact_id,
                    NotificationRecipient.role,
                    NotificationRecipient.channel,
                    NotificationRecipient.destination,
                    NotificationRecipient.destination_normalization_version,
                    NotificationRecipient.status,
                    NotificationRecipient.updated_at,
                ).where(
                    NotificationRecipient.id == job.notification_recipient_id,
                    NotificationRecipient.workspace_id == workspace_id,
                    NotificationRecipient.event_id == job.event_id,
                )
            ).one_or_none()
            if recipient_row is None:
                self._fail(
                    DeliveryPreparationContextResolutionReason.RECIPIENT_NOT_FOUND_OR_OUT_OF_SCOPE,
                    retryable=True,
                )

            self._validate_positive_integer(
                recipient_row.contact_id,
                DeliveryPreparationContextResolutionReason.CONTACT_NOT_FOUND_OR_OUT_OF_SCOPE,
            )
            contact_row = self.db.execute(
                select(Contact.id, Contact.workspace_id, Contact.phone, Contact.email).where(
                    Contact.id == recipient_row.contact_id,
                    Contact.workspace_id == workspace_id,
                )
            ).one_or_none()
            if contact_row is None:
                self._fail(
                    DeliveryPreparationContextResolutionReason.CONTACT_NOT_FOUND_OR_OUT_OF_SCOPE,
                    retryable=True,
                )

            self._validate_positive_integer(
                job.message_template_id,
                DeliveryPreparationContextResolutionReason.TEMPLATE_BINDING_UNAVAILABLE,
            )
            template_row = self.db.execute(
                select(
                    MessageTemplate.id,
                    MessageTemplate.workspace_id,
                    MessageTemplate.channel,
                    MessageTemplate.provider,
                    MessageTemplate.template_key,
                    MessageTemplate.provider_template_id,
                    MessageTemplate.provider_template_name,
                    MessageTemplate.language,
                    MessageTemplate.category,
                    MessageTemplate.purpose,
                    MessageTemplate.version,
                    MessageTemplate.internal_status,
                    MessageTemplate.provider_status,
                    MessageTemplate.environment,
                    MessageTemplate.provider_account_reference,
                    MessageTemplate.content_fingerprint,
                    MessageTemplate.rendering_version,
                    MessageTemplate.variable_schema,
                    MessageTemplate.components,
                    MessageTemplate.valid_from,
                    MessageTemplate.valid_until,
                ).where(
                    MessageTemplate.id == job.message_template_id,
                    MessageTemplate.workspace_id == workspace_id,
                )
            ).one_or_none()
            if template_row is None:
                self._fail(
                    DeliveryPreparationContextResolutionReason.TEMPLATE_NOT_FOUND_OR_OUT_OF_SCOPE,
                    retryable=True,
                )

        channel = self._validate_channel(job.channel, rule_row.channel, recipient_row.channel)
        purpose = self._validate_purpose(job.purpose)
        recipient_role = self._validate_recipient_role(recipient_row.role)
        destination = self._validate_destination(channel, recipient_row.destination, contact_row)
        destination_normalization_version = self._validate_destination_normalization_version(
            channel,
            recipient_row.destination_normalization_version,
        )
        provider, account_reference, route_key = self._validate_route(job)
        self._validate_template(
            template_row,
            job=job,
            rule_template_key=rule_row.template_key,
            channel=channel,
            purpose=purpose,
            environment=environment,
            provider=provider,
            account_reference=account_reference,
            evaluated_at=evaluated_at,
        )

        return DeliveryPreparationContext(
            workspace_id=workspace_id,
            job_id=job.id,
            event_id=event_row.id,
            notification_recipient_id=recipient_row.id,
            reminder_rule_id=rule_row.id,
            contact_id=contact_row.id,
            channel=channel,
            destination=destination,
            purpose=purpose,
            recipient_role=recipient_role,
            environment=environment,
            template_provider=template_row.provider,
            template_key=template_row.template_key,
            template_language=template_row.language,
            template_version=template_row.version,
            template_category=template_row.category,
            provider_account_reference=account_reference,
            provider_route_key=route_key,
            template_variables={},
            evaluated_at=evaluated_at,
            message_template_id=template_row.id,
            template_content_fingerprint=template_row.content_fingerprint,
            provider_template_id=template_row.provider_template_id,
            provider_template_name=template_row.provider_template_name,
            job_idempotency_key=job.idempotency_key,
            destination_normalization_version=destination_normalization_version,
            template_variable_schema=template_row.variable_schema,
            template_component_definitions=tuple(template_row.components),
            rendering_version=template_row.rendering_version,
            recipient_active=recipient_row.status == "active",
            recipient_updated_at=to_utc(recipient_row.updated_at),
        )

    def _validate_job_attachment(self, job: object) -> None:
        if not isinstance(job, ReminderJob):
            self._fail(DeliveryPreparationContextResolutionReason.JOB_NOT_ATTACHED_OR_INVALID)
        state = inspect(job)
        if (
            object_session(job) is not self.db
            or not state.persistent
            or state.modified
            or bool(_REQUIRED_JOB_ATTRIBUTES & state.unloaded)
        ):
            self._fail(DeliveryPreparationContextResolutionReason.JOB_NOT_ATTACHED_OR_INVALID)

    def _validate_job_ids(self, job: ReminderJob) -> None:
        for value in (
            job.id,
            job.workspace_id,
            job.event_id,
            job.notification_recipient_id,
            job.reminder_rule_id,
        ):
            self._validate_positive_integer(
                value,
                DeliveryPreparationContextResolutionReason.JOB_NOT_ATTACHED_OR_INVALID,
            )

    def _validate_environment(self, job_environment: object, environment: object) -> None:
        if (
            not isinstance(environment, str)
            or environment not in ALLOWED_ENVIRONMENTS
            or not isinstance(job_environment, str)
            or job_environment not in ALLOWED_ENVIRONMENTS
            or environment != job_environment
        ):
            self._fail(DeliveryPreparationContextResolutionReason.ENVIRONMENT_MISMATCH)

    def _validate_evaluated_at(self, evaluated_at: object) -> None:
        if (
            not isinstance(evaluated_at, datetime)
            or evaluated_at.tzinfo is None
            or evaluated_at.utcoffset() is None
            or evaluated_at.utcoffset() != timedelta(0)
        ):
            self._fail(DeliveryPreparationContextResolutionReason.EVALUATED_AT_INVALID)

    def _validate_channel(self, job_channel: object, rule_channel: object, recipient_channel: object) -> str:
        if not isinstance(job_channel, str) or job_channel not in ALLOWED_CHANNELS:
            self._fail(DeliveryPreparationContextResolutionReason.CHANNEL_UNRESOLVED)
        if rule_channel != job_channel or recipient_channel != job_channel:
            self._fail(DeliveryPreparationContextResolutionReason.CHANNEL_MISMATCH)
        return job_channel

    def _validate_purpose(self, purpose: object) -> str:
        if not isinstance(purpose, str) or not purpose:
            self._fail(DeliveryPreparationContextResolutionReason.PURPOSE_UNAVAILABLE)
        if purpose != purpose.strip() or purpose not in ALLOWED_PREPARATION_PURPOSES:
            self._fail(DeliveryPreparationContextResolutionReason.PURPOSE_UNSUPPORTED)
        return purpose

    def _validate_recipient_role(self, role: object) -> str:
        if not isinstance(role, str) or role not in ALLOWED_RECIPIENT_ROLES or role == "all":
            self._fail(DeliveryPreparationContextResolutionReason.RECIPIENT_ROLE_UNRESOLVED)
        return role

    def _validate_destination(self, channel: str, destination: object, contact_row: object) -> str:
        if not isinstance(destination, str) or not destination.strip():
            self._fail(DeliveryPreparationContextResolutionReason.DESTINATION_UNAVAILABLE)
        canonical = destination.strip()
        comparable = None
        if channel in {"whatsapp", "sms", "voice"}:
            comparable = contact_row.phone
        elif channel == "email":
            comparable = contact_row.email
        if comparable is not None and (
            not isinstance(comparable, str) or not comparable.strip() or comparable.strip() != canonical
        ):
            self._fail(DeliveryPreparationContextResolutionReason.DESTINATION_MISMATCH)
        if channel in {"whatsapp", "sms", "voice", "email"} and comparable is None:
            self._fail(DeliveryPreparationContextResolutionReason.DESTINATION_MISMATCH)
        return canonical

    def _validate_destination_normalization_version(self, channel: str, value: object) -> str:
        if channel != "whatsapp" or value != "whatsapp-e164-v1":
            self._fail(
                DeliveryPreparationContextResolutionReason.DESTINATION_NORMALIZATION_VERSION_UNRESOLVED
            )
        return value

    def _validate_route(self, job: ReminderJob) -> tuple[str, str, str]:
        values = (job.provider, job.provider_account_reference, job.provider_route_key)
        if all(value is None for value in values):
            self._fail(DeliveryPreparationContextResolutionReason.PROVIDER_ROUTE_BINDING_MISSING)
        if (
            not isinstance(job.provider, str)
            or job.provider not in ALLOWED_PROVIDERS
            or not self._is_exact_string(job.provider_account_reference)
            or not self._is_exact_string(job.provider_route_key)
        ):
            self._fail(DeliveryPreparationContextResolutionReason.PROVIDER_ROUTE_BINDING_INVALID)
        return job.provider, job.provider_account_reference, job.provider_route_key

    def _validate_template(
        self,
        template_row: object,
        *,
        job: ReminderJob,
        rule_template_key: object,
        channel: str,
        purpose: str,
        environment: str,
        provider: str,
        account_reference: str,
        evaluated_at: datetime,
    ) -> None:
        if template_row.channel != channel:
            self._fail(DeliveryPreparationContextResolutionReason.TEMPLATE_CHANNEL_MISMATCH)
        if template_row.purpose != purpose or template_row.category != _EXPECTED_TEMPLATE_CATEGORY[purpose]:
            self._fail(DeliveryPreparationContextResolutionReason.TEMPLATE_PURPOSE_MISMATCH)
        if not self._is_exact_string(template_row.language):
            self._fail(DeliveryPreparationContextResolutionReason.TEMPLATE_LANGUAGE_MISSING)
        if (
            template_row.environment != environment
            or template_row.provider != provider
            or template_row.provider_account_reference != account_reference
            or template_row.provider not in ALLOWED_PROVIDERS
            or template_row.category not in ALLOWED_CATEGORIES
            or not self._is_exact_string(template_row.template_key)
            or not self._is_positive_integer(template_row.version)
        ):
            self._fail(DeliveryPreparationContextResolutionReason.TEMPLATE_MISMATCH)
        if job.template_key is not None and job.template_key != template_row.template_key:
            self._fail(DeliveryPreparationContextResolutionReason.TEMPLATE_MISMATCH)
        if rule_template_key is not None and rule_template_key != template_row.template_key:
            self._fail(DeliveryPreparationContextResolutionReason.TEMPLATE_MISMATCH)
        if (
            template_row.internal_status != "active"
            or template_row.provider_status != "approved"
            or not self._is_exact_string(template_row.content_fingerprint)
            or (template_row.valid_from is not None and to_utc(template_row.valid_from) > evaluated_at)
            or (template_row.valid_until is not None and to_utc(template_row.valid_until) < evaluated_at)
        ):
            self._fail(DeliveryPreparationContextResolutionReason.TEMPLATE_NOT_USABLE, retryable=True)
        if (
            not self._is_exact_string(template_row.provider_template_name)
            or not self._is_exact_string(template_row.provider_template_id)
            or template_row.rendering_version != "restricted-components-v1"
            or not isinstance(template_row.variable_schema, dict)
            or not isinstance(template_row.components, list)
        ):
            self._fail(
                DeliveryPreparationContextResolutionReason.TEMPLATE_RENDERING_BINDING_UNAVAILABLE
            )

    def _validate_positive_integer(
        self,
        value: object,
        reason: DeliveryPreparationContextResolutionReason,
    ) -> None:
        if not self._is_positive_integer(value):
            self._fail(reason)

    def _is_positive_integer(self, value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    def _is_exact_string(self, value: object) -> bool:
        return isinstance(value, str) and bool(value) and value == value.strip()

    def _fail(
        self,
        reason: DeliveryPreparationContextResolutionReason,
        *,
        retryable: bool = False,
    ) -> None:
        raise DeliveryPreparationContextResolutionError(reason, retryable=retryable)
