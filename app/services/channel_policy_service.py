"""Persistent catalog operations for Channel Policy rules.

ChannelPolicyService creates, queries, and administers persisted channel-policy
rules. It does not choose a winning rule, resolve allow versus deny, authorize
delivery, create an outbox record, or call providers.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import case, or_
from sqlalchemy.orm import Query, Session

from app.models.channel_policy_rule import ChannelPolicyRule
from app.models.workspace import Workspace
from app.utils.datetime_utils import to_utc


ALLOWED_CHANNELS = {"whatsapp", "sms", "email", "voice", "in_app"}
ALLOWED_PURPOSES = {
    "appointment_reminder",
    "appointment_confirmation",
    "reschedule",
    "follow_up",
    "marketing_campaign",
    "authentication",
    "all",
}
ALLOWED_RECIPIENT_ROLES = {
    "primary",
    "self",
    "patient",
    "client",
    "reception",
    "caregiver",
    "family",
    "responsible",
    "staff",
    "admin",
    "observer",
    "all",
}
ALLOWED_ENVIRONMENTS = {"development", "staging", "production"}
ALLOWED_EFFECTS = {"allow", "deny"}
ALLOWED_STATUSES = {"draft", "active", "disabled", "archived"}


class ChannelPolicyService:
    """Manage persistent rules without resolving policy or delivery behavior."""

    def __init__(self, db: Session):
        self.db = db

    def create_rule(
        self,
        *,
        workspace_id: int,
        channel: str,
        purpose: str,
        recipient_role: str,
        environment: str,
        effect: str,
        status: str,
        effective_from: datetime | None = None,
        effective_until: datetime | None = None,
        source: str | None = None,
        reason: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ChannelPolicyRule:
        """Create one rule after validation and exact-duplicate prevention.

        The caller owns the transaction. This method flushes but never commits.
        """
        normalized = self._validate_rule_values(
            workspace_id=workspace_id,
            channel=channel,
            purpose=purpose,
            recipient_role=recipient_role,
            environment=environment,
            effect=effect,
            status=status,
            effective_from=effective_from,
            effective_until=effective_until,
            source=source,
            reason=reason,
            metadata=metadata,
        )
        if self._find_exact_duplicate(**normalized) is not None:
            raise ValueError("Channel policy rule exact duplicate already exists.")

        rule = ChannelPolicyRule(**normalized)
        self.db.add(rule)
        self.db.flush()
        return rule

    def get_rule_by_id(self, rule_id: int) -> ChannelPolicyRule | None:
        """Return a rule by internal identifier without inferring tenant access."""
        return self.db.query(ChannelPolicyRule).filter(ChannelPolicyRule.id == rule_id).first()

    def get_rule_for_workspace(self, rule_id: int, workspace_id: int) -> ChannelPolicyRule | None:
        """Return a rule only when it belongs to the specified workspace."""
        self._validate_workspace_exists(workspace_id)
        return (
            self.db.query(ChannelPolicyRule)
            .filter(ChannelPolicyRule.id == rule_id, ChannelPolicyRule.workspace_id == workspace_id)
            .first()
        )

    def list_rules_for_workspace(
        self,
        workspace_id: int,
        *,
        channel: str | None = None,
        purpose: str | None = None,
        recipient_role: str | None = None,
        environment: str | None = None,
        effect: str | None = None,
        status: str | None = None,
    ) -> list[ChannelPolicyRule]:
        """List administrative records within one workspace in neutral order."""
        self._validate_workspace_exists(workspace_id)
        query = self.db.query(ChannelPolicyRule).filter(ChannelPolicyRule.workspace_id == workspace_id)
        query = self._apply_optional_dimension_filters(
            query,
            channel=channel,
            purpose=purpose,
            recipient_role=recipient_role,
            environment=environment,
            effect=effect,
            status=status,
        )
        return self._order_rules(query).all()

    def list_rules_by_dimensions(
        self,
        *,
        workspace_id: int,
        channel: str,
        environment: str,
        purpose: str | None = None,
        recipient_role: str | None = None,
        effect: str | None = None,
        status: str | None = None,
    ) -> list[ChannelPolicyRule]:
        """List exact administrative dimensions without wildcard evaluation."""
        self._validate_workspace_exists(workspace_id)
        normalized_channel = self._validate_channel(channel)
        normalized_environment = self._validate_environment(environment)
        query = self.db.query(ChannelPolicyRule).filter(
            ChannelPolicyRule.workspace_id == workspace_id,
            ChannelPolicyRule.channel == normalized_channel,
            ChannelPolicyRule.environment == normalized_environment,
        )
        query = self._apply_optional_dimension_filters(
            query,
            purpose=purpose,
            recipient_role=recipient_role,
            effect=effect,
            status=status,
        )
        return self._order_rules(query).all()

    def list_candidate_rules(
        self,
        *,
        workspace_id: int,
        channel: str,
        purpose: str,
        recipient_role: str,
        environment: str,
        evaluated_at: datetime,
    ) -> list[ChannelPolicyRule]:
        """Return all active, time-applicable records for a future guard.

        The neutral ordering is deterministic only; it does not convey policy
        precedence or select a record.
        """
        self._validate_workspace_exists(workspace_id)
        normalized_channel = self._validate_channel(channel)
        normalized_purpose = self._validate_purpose(purpose)
        normalized_role = self._validate_recipient_role(recipient_role)
        normalized_environment = self._validate_environment(environment)
        normalized_evaluated_at = self._normalize_datetime(evaluated_at, "Evaluated at")

        query = self.db.query(ChannelPolicyRule).filter(
            ChannelPolicyRule.workspace_id == workspace_id,
            ChannelPolicyRule.channel == normalized_channel,
            ChannelPolicyRule.environment == normalized_environment,
            ChannelPolicyRule.status == "active",
            ChannelPolicyRule.purpose.in_((normalized_purpose, "all")),
            ChannelPolicyRule.recipient_role.in_((normalized_role, "all")),
            or_(
                ChannelPolicyRule.effective_from.is_(None),
                ChannelPolicyRule.effective_from <= normalized_evaluated_at,
            ),
            or_(
                ChannelPolicyRule.effective_until.is_(None),
                ChannelPolicyRule.effective_until >= normalized_evaluated_at,
            ),
        )
        return self._order_candidate_rules(query).all()

    def update_rule_status(
        self,
        rule_id: int,
        workspace_id: int,
        status: str,
    ) -> ChannelPolicyRule | None:
        """Update only the status of one workspace-scoped rule and flush."""
        normalized_status = self._validate_status(status)
        rule = self.get_rule_for_workspace(rule_id, workspace_id)
        if rule is None:
            return None

        rule.status = normalized_status
        self.db.flush()
        return rule

    def update_draft_effective_period(
        self,
        rule_id: int,
        workspace_id: int,
        *,
        effective_from: datetime | None,
        effective_until: datetime | None,
    ) -> ChannelPolicyRule | None:
        """Update only a draft rule's effective period and flush."""
        normalized_from = self._normalize_datetime(effective_from, "Effective from")
        normalized_until = self._normalize_datetime(effective_until, "Effective until")
        self._validate_effective_period(normalized_from, normalized_until)
        rule = self.get_rule_for_workspace(rule_id, workspace_id)
        if rule is None:
            return None
        if rule.status != "draft":
            raise ValueError("Only draft channel policy rules can change their effective period.")

        rule.effective_from = normalized_from
        rule.effective_until = normalized_until
        self.db.flush()
        return rule

    def _validate_rule_values(self, **values: Any) -> dict[str, Any]:
        self._validate_workspace_exists(values["workspace_id"])
        normalized_from = self._normalize_datetime(values["effective_from"], "Effective from")
        normalized_until = self._normalize_datetime(values["effective_until"], "Effective until")
        self._validate_effective_period(normalized_from, normalized_until)
        normalized_metadata = self._validate_metadata(values["metadata"])
        return {
            "workspace_id": values["workspace_id"],
            "channel": self._validate_channel(values["channel"]),
            "purpose": self._validate_purpose(values["purpose"]),
            "recipient_role": self._validate_recipient_role(values["recipient_role"]),
            "environment": self._validate_environment(values["environment"]),
            "effect": self._validate_effect(values["effect"]),
            "status": self._validate_status(values["status"]),
            "effective_from": normalized_from,
            "effective_until": normalized_until,
            "source": self._normalize_optional_string(values["source"], "Source", maximum_length=100),
            "reason": self._normalize_optional_string(values["reason"], "Reason", maximum_length=1000),
            "metadata_payload": normalized_metadata,
        }

    def _find_exact_duplicate(self, **values: Any) -> ChannelPolicyRule | None:
        """Find a duplicate through scalar SQL filtering and Python JSON comparison."""
        scalar_fields = (
            "workspace_id",
            "channel",
            "purpose",
            "recipient_role",
            "environment",
            "effect",
            "status",
            "effective_from",
            "effective_until",
        )
        query = self.db.query(ChannelPolicyRule)
        for field in scalar_fields:
            column = getattr(ChannelPolicyRule, field)
            value = values[field]
            query = query.filter(column.is_(None) if value is None else column == value)

        for candidate in query.all():
            if (
                candidate.source == values["source"]
                and candidate.reason == values["reason"]
                and candidate.metadata_payload == values["metadata_payload"]
            ):
                return candidate
        return None

    def _apply_optional_dimension_filters(
        self,
        query: Query,
        *,
        channel: str | None = None,
        purpose: str | None = None,
        recipient_role: str | None = None,
        environment: str | None = None,
        effect: str | None = None,
        status: str | None = None,
    ) -> Query:
        filters = (
            ("channel", channel, self._validate_channel),
            ("purpose", purpose, self._validate_purpose),
            ("recipient_role", recipient_role, self._validate_recipient_role),
            ("environment", environment, self._validate_environment),
            ("effect", effect, self._validate_effect),
            ("status", status, self._validate_status),
        )
        for field, value, validator in filters:
            if value is not None:
                query = query.filter(getattr(ChannelPolicyRule, field) == validator(value))
        return query

    def _order_rules(self, query: Query) -> Query:
        return query.order_by(
            ChannelPolicyRule.channel.asc(),
            ChannelPolicyRule.environment.asc(),
            ChannelPolicyRule.purpose.asc(),
            ChannelPolicyRule.recipient_role.asc(),
            ChannelPolicyRule.effect.asc(),
            case((ChannelPolicyRule.effective_from.is_(None), 0), else_=1).asc(),
            ChannelPolicyRule.effective_from.asc(),
            ChannelPolicyRule.created_at.asc(),
            ChannelPolicyRule.id.asc(),
        )

    def _order_candidate_rules(self, query: Query) -> Query:
        return query.order_by(
            ChannelPolicyRule.purpose.asc(),
            ChannelPolicyRule.recipient_role.asc(),
            ChannelPolicyRule.effect.asc(),
            case((ChannelPolicyRule.effective_from.is_(None), 0), else_=1).asc(),
            ChannelPolicyRule.effective_from.asc(),
            ChannelPolicyRule.created_at.asc(),
            ChannelPolicyRule.id.asc(),
        )

    def _validate_workspace_exists(self, workspace_id: int) -> None:
        if not isinstance(workspace_id, int) or isinstance(workspace_id, bool):
            raise ValueError("Workspace id must be an integer.")
        exists = self.db.query(Workspace.id).filter(Workspace.id == workspace_id).first()
        if exists is None:
            raise ValueError("Workspace does not exist.")

    def _validate_channel(self, value: str) -> str:
        return self._validate_allowed_value(value, ALLOWED_CHANNELS, "channel")

    def _validate_purpose(self, value: str) -> str:
        return self._validate_allowed_value(value, ALLOWED_PURPOSES, "purpose")

    def _validate_recipient_role(self, value: str) -> str:
        return self._validate_allowed_value(value, ALLOWED_RECIPIENT_ROLES, "recipient role")

    def _validate_environment(self, value: str) -> str:
        return self._validate_allowed_value(value, ALLOWED_ENVIRONMENTS, "environment")

    def _validate_effect(self, value: str) -> str:
        return self._validate_allowed_value(value, ALLOWED_EFFECTS, "effect")

    def _validate_status(self, value: str) -> str:
        return self._validate_allowed_value(value, ALLOWED_STATUSES, "status")

    def _validate_allowed_value(self, value: str, allowed_values: set[str], label: str) -> str:
        normalized = self._normalize_required_string(value, label.title())
        if normalized not in allowed_values:
            raise ValueError(f"Invalid {label}.")
        return normalized

    def _normalize_required_string(self, value: str, label: str) -> str:
        if not isinstance(value, str):
            raise ValueError(f"{label} must be a non-empty string.")
        normalized = value.strip()
        if not normalized:
            raise ValueError(f"{label} must be a non-empty string.")
        return normalized

    def _normalize_optional_string(self, value: str | None, label: str, *, maximum_length: int) -> str | None:
        if value is None:
            return None
        normalized = self._normalize_required_string(value, label)
        if len(normalized) > maximum_length:
            raise ValueError(f"{label} must be at most {maximum_length} characters.")
        return normalized

    def _normalize_datetime(self, value: datetime | None, label: str) -> datetime | None:
        if value is None:
            return None
        if not isinstance(value, datetime):
            raise ValueError(f"{label} must be a datetime or None.")
        return to_utc(value)

    def _validate_effective_period(
        self,
        effective_from: datetime | None,
        effective_until: datetime | None,
    ) -> None:
        if effective_from is not None and effective_until is not None and effective_until < effective_from:
            raise ValueError("Effective until must be greater than or equal to effective from.")

    def _validate_metadata(self, metadata: dict[str, Any] | None) -> dict[str, Any] | None:
        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("Metadata must be a JSON object or None.")
        try:
            json.dumps(metadata)
        except (TypeError, ValueError) as error:
            raise ValueError("Metadata must contain JSON-compatible values.") from error
        return metadata
