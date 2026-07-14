"""Read-only resolution of internal Channel Policy rules.

``ChannelPolicyGuard`` evaluates only internal channel-policy rules. An
``allowed`` decision means the channel is permitted by policy for the supplied
context; it does not authorize consent, opt-out, template, destination,
provider, or complete delivery.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any

from app.services.channel_policy_service import (
    ALLOWED_CHANNELS,
    ALLOWED_ENVIRONMENTS,
    ALLOWED_PURPOSES,
    ALLOWED_RECIPIENT_ROLES,
    ChannelPolicyService,
)
from app.utils.datetime_utils import now_utc, to_utc


class ChannelPolicyDecision(str, Enum):
    """A channel-policy-level decision, not a delivery authorization."""

    ALLOWED = "allowed"
    NOT_ALLOWED = "not_allowed"
    INDETERMINATE = "indeterminate"


class ChannelPolicyReason(str, Enum):
    """Stable, non-sensitive reasons returned by :class:`ChannelPolicyGuard`."""

    CHANNEL_POLICY_ALLOWED = "channel_policy_allowed"
    CHANNEL_POLICY_DENIED = "channel_policy_denied"
    NO_MATCHING_POLICY = "no_matching_policy"
    STATE_INDETERMINATE = "state_indeterminate"


@dataclass(frozen=True)
class ChannelPolicyContext:
    """One concrete, non-sensitive channel-policy evaluation context."""

    workspace_id: int
    channel: str
    purpose: str
    recipient_role: str
    environment: str
    evaluated_at: datetime | None = None


@dataclass(frozen=True)
class ChannelPolicyResult:
    """A minimized policy result without candidate or administrative details."""

    decision: ChannelPolicyDecision
    reason: ChannelPolicyReason
    evaluated_at: datetime
    channel: str
    purpose: str
    recipient_role: str
    environment: str
    matched_rule_id: int | None


class ChannelPolicyGuard:
    """Resolve the highest-specificity Channel Policy candidate read-only."""

    def __init__(self, policy_service: ChannelPolicyService):
        self._policy_service = policy_service

    def evaluate(self, context: ChannelPolicyContext) -> ChannelPolicyResult:
        """Return one deterministic policy decision for a concrete context."""
        workspace_id, channel, purpose, recipient_role, environment, evaluated_at = self._validate_context(context)
        candidates = self._policy_service.list_candidate_rules(
            workspace_id=workspace_id,
            channel=channel,
            purpose=purpose,
            recipient_role=recipient_role,
            environment=environment,
            evaluated_at=evaluated_at,
        )
        if not candidates:
            return self._result(
                ChannelPolicyDecision.NOT_ALLOWED,
                ChannelPolicyReason.NO_MATCHING_POLICY,
                evaluated_at,
                channel,
                purpose,
                recipient_role,
                environment,
                None,
            )

        ranked_candidates: list[tuple[int, Any]] = []
        for candidate in candidates:
            rank = self._specificity_rank(
                candidate,
                workspace_id=workspace_id,
                channel=channel,
                purpose=purpose,
                recipient_role=recipient_role,
                environment=environment,
            )
            if rank is None:
                return self._indeterminate(
                    evaluated_at,
                    channel,
                    purpose,
                    recipient_role,
                    environment,
                )
            ranked_candidates.append((rank, candidate))

        highest_rank = max(rank for rank, _ in ranked_candidates)
        winners = [candidate for rank, candidate in ranked_candidates if rank == highest_rank]
        denies = [candidate for candidate in winners if candidate.effect == "deny"]
        if denies:
            return self._result(
                ChannelPolicyDecision.NOT_ALLOWED,
                ChannelPolicyReason.CHANNEL_POLICY_DENIED,
                evaluated_at,
                channel,
                purpose,
                recipient_role,
                environment,
                self._representative_rule_id(denies),
            )

        return self._result(
            ChannelPolicyDecision.ALLOWED,
            ChannelPolicyReason.CHANNEL_POLICY_ALLOWED,
            evaluated_at,
            channel,
            purpose,
            recipient_role,
            environment,
            self._representative_rule_id(winners),
        )

    def _validate_context(self, context: ChannelPolicyContext) -> tuple[int, str, str, str, str, datetime]:
        if not isinstance(context, ChannelPolicyContext):
            raise ValueError("Context must be a ChannelPolicyContext.")
        if not isinstance(context.workspace_id, int) or isinstance(context.workspace_id, bool) or context.workspace_id < 1:
            raise ValueError("Workspace id must be a positive integer.")

        channel = self._validate_concrete_value(context.channel, ALLOWED_CHANNELS, "channel")
        purpose = self._validate_concrete_value(context.purpose, ALLOWED_PURPOSES, "purpose")
        recipient_role = self._validate_concrete_value(
            context.recipient_role,
            ALLOWED_RECIPIENT_ROLES,
            "recipient role",
        )
        environment = self._validate_concrete_value(context.environment, ALLOWED_ENVIRONMENTS, "environment")
        evaluated_at = now_utc() if context.evaluated_at is None else context.evaluated_at
        if not isinstance(evaluated_at, datetime):
            raise ValueError("Evaluated at must be a datetime or None.")
        return context.workspace_id, channel, purpose, recipient_role, environment, to_utc(evaluated_at)

    def _validate_concrete_value(self, value: str, allowed_values: set[str], label: str) -> str:
        if not isinstance(value, str):
            raise ValueError(f"Invalid {label}.")
        normalized = value.strip()
        if not normalized or normalized == "all" or normalized not in allowed_values:
            raise ValueError(f"Invalid {label}.")
        return normalized

    def _specificity_rank(
        self,
        candidate: Any,
        *,
        workspace_id: int,
        channel: str,
        purpose: str,
        recipient_role: str,
        environment: str,
    ) -> int | None:
        try:
            candidate_id = candidate.id
            candidate_workspace_id = candidate.workspace_id
            candidate_channel = candidate.channel
            candidate_purpose = candidate.purpose
            candidate_role = candidate.recipient_role
            candidate_environment = candidate.environment
            candidate_effect = candidate.effect
        except AttributeError:
            return None

        if (
            not isinstance(candidate_id, int)
            or isinstance(candidate_id, bool)
            or candidate_id < 1
            or candidate_workspace_id != workspace_id
            or candidate_channel != channel
            or candidate_environment != environment
            or candidate_effect not in {"allow", "deny"}
            or candidate_purpose not in {purpose, "all"}
            or candidate_role not in {recipient_role, "all"}
        ):
            return None

        if candidate_purpose == purpose and candidate_role == recipient_role:
            return 4
        if candidate_purpose == purpose and candidate_role == "all":
            return 3
        if candidate_purpose == "all" and candidate_role == recipient_role:
            return 2
        return 1

    def _representative_rule_id(self, candidates: list[Any]) -> int:
        """Choose the lowest numeric identifier independently of query order."""
        return min(candidate.id for candidate in candidates)

    def _indeterminate(
        self,
        evaluated_at: datetime,
        channel: str,
        purpose: str,
        recipient_role: str,
        environment: str,
    ) -> ChannelPolicyResult:
        return self._result(
            ChannelPolicyDecision.INDETERMINATE,
            ChannelPolicyReason.STATE_INDETERMINATE,
            evaluated_at,
            channel,
            purpose,
            recipient_role,
            environment,
            None,
        )

    def _result(
        self,
        decision: ChannelPolicyDecision,
        reason: ChannelPolicyReason,
        evaluated_at: datetime,
        channel: str,
        purpose: str,
        recipient_role: str,
        environment: str,
        matched_rule_id: int | None,
    ) -> ChannelPolicyResult:
        return ChannelPolicyResult(
            decision,
            reason,
            evaluated_at,
            channel,
            purpose,
            recipient_role,
            environment,
            matched_rule_id,
        )
