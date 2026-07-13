"""Internal catalog operations for versioned message templates.

This service creates and queries internal template records, versions, and known
states. It does not determine delivery eligibility, render content, create an
outbox record, or call a provider.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.message_template import MessageTemplate
from app.models.workspace import Workspace
from app.utils.datetime_utils import now_utc, to_utc


ALLOWED_CHANNELS = {"whatsapp", "sms", "email", "voice", "in_app"}
ALLOWED_PROVIDERS = {"meta", "twilio", "sendgrid", "internal", "other"}
ALLOWED_CATEGORIES = {"utility", "marketing", "authentication"}
ALLOWED_PURPOSES = {
    "appointment_reminder",
    "appointment_confirmation",
    "reschedule",
    "follow_up",
    "marketing_campaign",
    "authentication",
}
ALLOWED_INTERNAL_STATUSES = {"draft", "active", "paused", "disabled", "archived"}
ALLOWED_PROVIDER_STATUSES = {"unknown", "pending", "approved", "rejected", "paused", "disabled", "deleted"}
ALLOWED_ENVIRONMENTS = {"development", "staging", "production"}

_UNSET = object()


class MessageTemplateService:
    """Operates the internal template catalog without delivery side effects."""

    def __init__(self, db: Session):
        self.db = db

    def create_template(
        self,
        *,
        workspace_id: int,
        channel: str,
        provider: str,
        template_key: str,
        language: str,
        category: str,
        purpose: str,
        version: int,
        internal_status: str,
        provider_status: str,
        environment: str,
        provider_account_reference: str,
        provider_template_id: str | None = None,
        provider_template_name: str | None = None,
        content_fingerprint: str | None = None,
        variable_schema: dict[str, Any] | None = None,
        components: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
        approved_at: datetime | None = None,
        rejected_at: datetime | None = None,
        paused_at: datetime | None = None,
        disabled_at: datetime | None = None,
        last_synced_at: datetime | None = None,
        valid_from: datetime | None = None,
        valid_until: datetime | None = None,
    ) -> MessageTemplate:
        """Create one internal template record without committing the transaction."""
        normalized = self._validate_template_values(
            workspace_id=workspace_id,
            channel=channel,
            provider=provider,
            template_key=template_key,
            language=language,
            category=category,
            purpose=purpose,
            version=version,
            internal_status=internal_status,
            provider_status=provider_status,
            environment=environment,
            provider_account_reference=provider_account_reference,
            variable_schema=variable_schema,
            components=components,
            metadata=metadata,
            approved_at=approved_at,
            rejected_at=rejected_at,
            paused_at=paused_at,
            disabled_at=disabled_at,
            last_synced_at=last_synced_at,
            valid_from=valid_from,
            valid_until=valid_until,
        )
        identity = {
            field: normalized[field]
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
        if self._get_template_by_identity(**identity) is not None:
            raise ValueError("Message template logical identity already exists.")

        template = MessageTemplate(
            **normalized,
            provider_template_id=provider_template_id,
            provider_template_name=provider_template_name,
            content_fingerprint=content_fingerprint,
        )
        self.db.add(template)
        self.db.flush()
        return template

    def get_template_by_id(self, template_id: int) -> MessageTemplate | None:
        """Return a template by its internal identifier, if present."""
        return self.db.query(MessageTemplate).filter(MessageTemplate.id == template_id).first()

    def get_template_for_workspace(self, template_id: int, workspace_id: int) -> MessageTemplate | None:
        """Return a template only when it belongs to the requested workspace."""
        self._validate_workspace_exists(workspace_id)
        return (
            self.db.query(MessageTemplate)
            .filter(MessageTemplate.id == template_id, MessageTemplate.workspace_id == workspace_id)
            .first()
        )

    def get_template_by_identity(
        self,
        *,
        workspace_id: int,
        channel: str,
        provider: str,
        template_key: str,
        language: str,
        version: int,
        environment: str,
        provider_account_reference: str,
    ) -> MessageTemplate | None:
        """Return an exact logical identity without fallback across its scope."""
        identity = self._validate_identity(
            workspace_id=workspace_id,
            channel=channel,
            provider=provider,
            template_key=template_key,
            language=language,
            version=version,
            environment=environment,
            provider_account_reference=provider_account_reference,
        )
        return self._get_template_by_identity(**identity)

    def list_templates_for_workspace(
        self,
        workspace_id: int,
        *,
        channel: str | None = None,
        provider: str | None = None,
        internal_status: str | None = None,
        provider_status: str | None = None,
        environment: str | None = None,
        category: str | None = None,
        purpose: str | None = None,
        language: str | None = None,
        template_key: str | None = None,
    ) -> list[MessageTemplate]:
        """List catalog entries within one workspace using deterministic ordering."""
        self._validate_workspace_exists(workspace_id)
        query = self.db.query(MessageTemplate).filter(MessageTemplate.workspace_id == workspace_id)

        filters = (
            ("channel", channel, self._validate_channel),
            ("provider", provider, self._validate_provider),
            ("internal_status", internal_status, self._validate_internal_status),
            ("provider_status", provider_status, self._validate_provider_status),
            ("environment", environment, self._validate_environment),
            ("category", category, self._validate_category),
            ("purpose", purpose, self._validate_purpose),
        )
        for field, value, validator in filters:
            if value is not None:
                validator(value)
                query = query.filter(getattr(MessageTemplate, field) == value)

        if language is not None:
            query = query.filter(MessageTemplate.language == self._normalize_required_string(language, "Language"))
        if template_key is not None:
            query = query.filter(MessageTemplate.template_key == self._normalize_required_string(template_key, "Template key"))

        return (
            query.order_by(
                MessageTemplate.template_key.asc(),
                MessageTemplate.language.asc(),
                MessageTemplate.version.desc(),
                MessageTemplate.created_at.desc(),
                MessageTemplate.id.desc(),
            )
            .all()
        )

    def list_template_versions(
        self,
        *,
        workspace_id: int,
        channel: str,
        provider: str,
        template_key: str,
        language: str,
        environment: str,
        provider_account_reference: str,
    ) -> list[MessageTemplate]:
        """List all versions in one exact logical template scope."""
        scope = self._validate_identity(
            workspace_id=workspace_id,
            channel=channel,
            provider=provider,
            template_key=template_key,
            language=language,
            version=1,
            environment=environment,
            provider_account_reference=provider_account_reference,
        )
        scope.pop("version")
        return (
            self.db.query(MessageTemplate)
            .filter_by(**scope)
            .order_by(MessageTemplate.version.desc(), MessageTemplate.created_at.desc(), MessageTemplate.id.desc())
            .all()
        )

    def list_active_templates(
        self,
        workspace_id: int,
        *,
        channel: str | None = None,
        provider: str | None = None,
        environment: str | None = None,
        provider_account_reference: str | None = None,
    ) -> list[MessageTemplate]:
        """List internally active entries; this is not delivery eligibility."""
        templates = self.list_templates_for_workspace(
            workspace_id,
            channel=channel,
            provider=provider,
            environment=environment,
            internal_status="active",
        )
        if provider_account_reference is None:
            return templates
        reference = self._normalize_required_string(provider_account_reference, "Provider account reference")
        return [template for template in templates if template.provider_account_reference == reference]

    def update_internal_status(
        self,
        template_id: int,
        workspace_id: int,
        internal_status: str,
        *,
        changed_at: datetime | None = None,
    ) -> MessageTemplate | None:
        """Update only the internal catalog status and applicable lifecycle facts."""
        self._validate_internal_status(internal_status)
        template = self.get_template_for_workspace(template_id, workspace_id)
        if template is None:
            return None

        effective_changed_at = self._normalize_datetime(changed_at, "Changed at") if changed_at else now_utc()
        template.internal_status = internal_status
        if internal_status == "paused":
            template.paused_at = effective_changed_at
        elif internal_status == "disabled":
            template.disabled_at = effective_changed_at
        self.db.flush()
        return template

    def record_provider_status(
        self,
        template_id: int,
        workspace_id: int,
        provider_status: str,
        *,
        observed_at: datetime | None = None,
        provider_template_id: str | None = None,
        provider_template_name: str | None = None,
    ) -> MessageTemplate | None:
        """Record the latest known provider state without querying a provider in real time."""
        self._validate_provider_status(provider_status)
        template = self.get_template_for_workspace(template_id, workspace_id)
        if template is None:
            return None

        effective_observed_at = self._normalize_datetime(observed_at, "Observed at") if observed_at else now_utc()
        template.provider_status = provider_status
        template.last_synced_at = effective_observed_at
        if provider_template_id is not None:
            template.provider_template_id = provider_template_id
        if provider_template_name is not None:
            template.provider_template_name = provider_template_name
        if provider_status == "approved":
            template.approved_at = effective_observed_at
        elif provider_status == "rejected":
            template.rejected_at = effective_observed_at
        elif provider_status == "paused":
            template.paused_at = effective_observed_at
        elif provider_status == "disabled":
            template.disabled_at = effective_observed_at
        self.db.flush()
        return template

    def create_new_version(
        self,
        template_id: int,
        workspace_id: int,
        *,
        version: int,
        provider_template_id: str | None | object = _UNSET,
        provider_template_name: str | None | object = _UNSET,
        content_fingerprint: str | None | object = _UNSET,
        variable_schema: dict[str, Any] | None | object = _UNSET,
        components: list[dict[str, Any]] | None | object = _UNSET,
        metadata: dict[str, Any] | None | object = _UNSET,
        internal_status: str | object = _UNSET,
        provider_status: str | object = _UNSET,
        approved_at: datetime | None | object = _UNSET,
        rejected_at: datetime | None | object = _UNSET,
        paused_at: datetime | None | object = _UNSET,
        disabled_at: datetime | None | object = _UNSET,
        last_synced_at: datetime | None | object = _UNSET,
        valid_from: datetime | None | object = _UNSET,
        valid_until: datetime | None | object = _UNSET,
    ) -> MessageTemplate:
        """Create an explicit new version while preserving the previous record."""
        base = self.get_template_for_workspace(template_id, workspace_id)
        if base is None:
            raise ValueError("Message template does not exist in this workspace.")
        self._validate_version(version)

        values = {
            "provider_template_id": self._copy_or_override(provider_template_id, base.provider_template_id),
            "provider_template_name": self._copy_or_override(provider_template_name, base.provider_template_name),
            "content_fingerprint": self._copy_or_override(content_fingerprint, base.content_fingerprint),
            "variable_schema": self._copy_or_override(variable_schema, base.variable_schema),
            "components": self._copy_or_override(components, base.components),
            "metadata": self._copy_or_override(metadata, base.metadata_payload),
            "internal_status": self._copy_or_override(internal_status, base.internal_status),
            "provider_status": self._copy_or_override(provider_status, base.provider_status),
            "approved_at": self._copy_or_override(approved_at, base.approved_at),
            "rejected_at": self._copy_or_override(rejected_at, base.rejected_at),
            "paused_at": self._copy_or_override(paused_at, base.paused_at),
            "disabled_at": self._copy_or_override(disabled_at, base.disabled_at),
            "last_synced_at": self._copy_or_override(last_synced_at, base.last_synced_at),
            "valid_from": self._copy_or_override(valid_from, base.valid_from),
            "valid_until": self._copy_or_override(valid_until, base.valid_until),
        }
        return self.create_template(
            workspace_id=base.workspace_id,
            channel=base.channel,
            provider=base.provider,
            template_key=base.template_key,
            language=base.language,
            category=base.category,
            purpose=base.purpose,
            version=version,
            environment=base.environment,
            provider_account_reference=base.provider_account_reference,
            **values,
        )

    def _get_template_by_identity(self, **identity: Any) -> MessageTemplate | None:
        return self.db.query(MessageTemplate).filter_by(**identity).first()

    def _validate_template_values(self, **values: Any) -> dict[str, Any]:
        identity = self._validate_identity(
            workspace_id=values["workspace_id"],
            channel=values["channel"],
            provider=values["provider"],
            template_key=values["template_key"],
            language=values["language"],
            version=values["version"],
            environment=values["environment"],
            provider_account_reference=values["provider_account_reference"],
        )
        self._validate_category(values["category"])
        self._validate_purpose(values["purpose"])
        self._validate_internal_status(values["internal_status"])
        self._validate_provider_status(values["provider_status"])
        self._validate_json_object(values["variable_schema"], "Variable schema")
        self._validate_components(values["components"])
        self._validate_json_object(values["metadata"], "Metadata")

        normalized = {
            **identity,
            "category": values["category"],
            "purpose": values["purpose"],
            "internal_status": values["internal_status"],
            "provider_status": values["provider_status"],
            "variable_schema": values["variable_schema"],
            "components": values["components"],
            "metadata_payload": values["metadata"],
        }
        for field in (
            "approved_at",
            "rejected_at",
            "paused_at",
            "disabled_at",
            "last_synced_at",
            "valid_from",
            "valid_until",
        ):
            normalized[field] = self._normalize_datetime(values[field], field.replace("_", " ").title())

        if normalized["valid_from"] and normalized["valid_until"] and normalized["valid_until"] < normalized["valid_from"]:
            raise ValueError("Valid until must be greater than or equal to valid from.")
        return normalized

    def _validate_identity(self, **identity: Any) -> dict[str, Any]:
        self._validate_workspace_exists(identity["workspace_id"])
        self._validate_channel(identity["channel"])
        self._validate_provider(identity["provider"])
        self._validate_version(identity["version"])
        self._validate_environment(identity["environment"])
        return {
            "workspace_id": identity["workspace_id"],
            "channel": identity["channel"],
            "provider": identity["provider"],
            "template_key": self._normalize_required_string(identity["template_key"], "Template key"),
            "language": self._normalize_required_string(identity["language"], "Language"),
            "version": identity["version"],
            "environment": identity["environment"],
            "provider_account_reference": self._normalize_required_string(
                identity["provider_account_reference"], "Provider account reference"
            ),
        }

    def _validate_workspace_exists(self, workspace_id: int) -> None:
        if not isinstance(workspace_id, int) or isinstance(workspace_id, bool):
            raise ValueError("Workspace id must be an integer.")
        exists = self.db.query(Workspace.id).filter(Workspace.id == workspace_id).first()
        if exists is None:
            raise ValueError("Workspace does not exist.")

    def _validate_channel(self, value: str) -> None:
        self._validate_allowed_value(value, ALLOWED_CHANNELS, "channel")

    def _validate_provider(self, value: str) -> None:
        self._validate_allowed_value(value, ALLOWED_PROVIDERS, "provider")

    def _validate_category(self, value: str) -> None:
        self._validate_allowed_value(value, ALLOWED_CATEGORIES, "category")

    def _validate_purpose(self, value: str) -> None:
        self._validate_allowed_value(value, ALLOWED_PURPOSES, "purpose")

    def _validate_internal_status(self, value: str) -> None:
        self._validate_allowed_value(value, ALLOWED_INTERNAL_STATUSES, "internal status")

    def _validate_provider_status(self, value: str) -> None:
        self._validate_allowed_value(value, ALLOWED_PROVIDER_STATUSES, "provider status")

    def _validate_environment(self, value: str) -> None:
        self._validate_allowed_value(value, ALLOWED_ENVIRONMENTS, "environment")

    def _validate_allowed_value(self, value: str, allowed_values: set[str], label: str) -> None:
        if value not in allowed_values:
            raise ValueError(f"Invalid {label}.")

    def _validate_version(self, version: int) -> None:
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise ValueError("Version must be a positive integer.")

    def _normalize_required_string(self, value: str, label: str) -> str:
        if not isinstance(value, str):
            raise ValueError(f"{label} must be a non-empty string.")
        normalized = value.strip()
        if not normalized:
            raise ValueError(f"{label} must be a non-empty string.")
        return normalized

    def _validate_json_object(self, value: dict[str, Any] | None, label: str) -> None:
        if value is not None and not isinstance(value, dict):
            raise ValueError(f"{label} must be a JSON object or None.")
        self._validate_json_compatible(value, label)

    def _validate_components(self, value: list[dict[str, Any]] | None) -> None:
        if value is not None and (not isinstance(value, list) or not all(isinstance(item, dict) for item in value)):
            raise ValueError("Components must be a list of JSON objects or None.")
        self._validate_json_compatible(value, "Components")

    def _validate_json_compatible(self, value: Any, label: str) -> None:
        try:
            json.dumps(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{label} must contain JSON-compatible values.") from error

    def _normalize_datetime(self, value: datetime | None, label: str) -> datetime | None:
        if value is None:
            return None
        if not isinstance(value, datetime):
            raise ValueError(f"{label} must be a datetime or None.")
        return to_utc(value)

    def _copy_or_override(self, value: Any, fallback: Any) -> Any:
        return fallback if value is _UNSET else value
