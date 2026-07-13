"""Read-only interpretation of opt-out history for one explicit context."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from app.services.opt_out_service import (
    ALLOWED_OPT_OUT_CHANNELS,
    ALLOWED_OPT_OUT_SCOPES,
    OptOutService,
    OptOutState,
)
from app.utils.datetime_utils import now_utc


class OptOutGuardDecision(str, Enum):
    """A decision about an active opt-out only, never delivery authorization."""

    BLOCKED = "blocked"
    NOT_BLOCKED = "not_blocked"
    INDETERMINATE = "indeterminate"


class OptOutGuardReason(str, Enum):
    """Stable, non-sensitive reasons returned by :class:`OptOutGuard`."""

    EXACT_SCOPE_OPTED_OUT = "exact_scope_opted_out"
    ALL_SCOPE_OPTED_OUT = "all_scope_opted_out"
    EXACT_SCOPE_RESUBSCRIBED = "exact_scope_resubscribed"
    ALL_SCOPE_RESUBSCRIBED = "all_scope_resubscribed"
    NO_ACTIVE_OPT_OUT = "no_active_opt_out"
    STATE_INDETERMINATE = "state_indeterminate"


@dataclass(frozen=True)
class OptOutGuardContext:
    """The exact opt-out scope evaluated at one optional fixed instant."""

    workspace_id: int
    contact_id: int
    channel: str
    destination: str
    scope: str
    evaluated_at: datetime | None = None


@dataclass(frozen=True)
class OptOutGuardResult:
    """A read-only opt-out result without destination or delivery data."""

    decision: OptOutGuardDecision
    reason: OptOutGuardReason
    evaluated_at: datetime
    exact_scope: str
    exact_scope_state: OptOutState
    all_scope_state: OptOutState | None


class OptOutGuard:
    """Evaluate active opt-out in the exact and ``all`` scopes only.

    A ``not_blocked`` result means only that opt-out does not block this
    context. It does not authorize a delivery or evaluate other guardrails.
    """

    def __init__(self, opt_out_service: OptOutService):
        self._opt_out_service = opt_out_service

    def evaluate(self, context: OptOutGuardContext) -> OptOutGuardResult:
        """Return one deterministic, read-only interpretation of opt-out history."""
        evaluated_at, destination = self._validate_context(context)
        exact_state = self._resolve_state(context, destination, context.scope, evaluated_at)
        all_state = None
        if context.scope != "all":
            all_state = self._resolve_state(context, destination, "all", evaluated_at)

        if not self._is_known_state(exact_state) or (all_state is not None and not self._is_known_state(all_state)):
            return OptOutGuardResult(
                OptOutGuardDecision.INDETERMINATE,
                OptOutGuardReason.STATE_INDETERMINATE,
                evaluated_at,
                context.scope,
                self._safe_state(exact_state),
                None if all_state is None else self._safe_state(all_state),
            )

        if exact_state is OptOutState.OPTED_OUT:
            reason = (
                OptOutGuardReason.ALL_SCOPE_OPTED_OUT
                if context.scope == "all"
                else OptOutGuardReason.EXACT_SCOPE_OPTED_OUT
            )
            return OptOutGuardResult(
                OptOutGuardDecision.BLOCKED,
                reason,
                evaluated_at,
                context.scope,
                exact_state,
                all_state,
            )
        if all_state is OptOutState.OPTED_OUT:
            return OptOutGuardResult(
                OptOutGuardDecision.BLOCKED,
                OptOutGuardReason.ALL_SCOPE_OPTED_OUT,
                evaluated_at,
                context.scope,
                exact_state,
                all_state,
            )
        if exact_state is OptOutState.RESUBSCRIBED:
            reason = (
                OptOutGuardReason.ALL_SCOPE_RESUBSCRIBED
                if context.scope == "all"
                else OptOutGuardReason.EXACT_SCOPE_RESUBSCRIBED
            )
            return OptOutGuardResult(
                OptOutGuardDecision.NOT_BLOCKED,
                reason,
                evaluated_at,
                context.scope,
                exact_state,
                all_state,
            )
        if all_state is OptOutState.RESUBSCRIBED:
            return OptOutGuardResult(
                OptOutGuardDecision.NOT_BLOCKED,
                OptOutGuardReason.ALL_SCOPE_RESUBSCRIBED,
                evaluated_at,
                context.scope,
                exact_state,
                all_state,
            )
        return OptOutGuardResult(
            OptOutGuardDecision.NOT_BLOCKED,
            OptOutGuardReason.NO_ACTIVE_OPT_OUT,
            evaluated_at,
            context.scope,
            exact_state,
            all_state,
        )

    def _validate_context(self, context: OptOutGuardContext) -> tuple[datetime, str]:
        if not isinstance(context, OptOutGuardContext):
            raise ValueError("Context must be an OptOutGuardContext.")
        self._validate_positive_id(context.workspace_id, "Workspace id")
        self._validate_positive_id(context.contact_id, "Contact id")
        if context.channel not in ALLOWED_OPT_OUT_CHANNELS:
            raise ValueError("Invalid opt-out channel.")
        if context.scope not in ALLOWED_OPT_OUT_SCOPES:
            raise ValueError("Invalid opt-out scope.")
        if not isinstance(context.destination, str) or not context.destination.strip():
            raise ValueError("Opt-out destination is required.")

        evaluated_at = now_utc() if context.evaluated_at is None else context.evaluated_at
        if not isinstance(evaluated_at, datetime) or evaluated_at.tzinfo is None or evaluated_at.utcoffset() is None:
            raise ValueError("Evaluated at must be timezone-aware.")
        return evaluated_at, context.destination.strip()

    def _resolve_state(
        self,
        context: OptOutGuardContext,
        destination: str,
        scope: str,
        evaluated_at: datetime,
    ) -> OptOutState:
        return self._opt_out_service.resolve_opt_out_state(
            workspace_id=context.workspace_id,
            contact_id=context.contact_id,
            channel=context.channel,
            destination=destination,
            scope=scope,
            as_of=evaluated_at,
        )

    def _is_known_state(self, state: object) -> bool:
        return isinstance(state, OptOutState)

    def _safe_state(self, state: object) -> OptOutState:
        return state if isinstance(state, OptOutState) else OptOutState.UNKNOWN

    def _validate_positive_id(self, value: int, label: str) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError(f"{label} must be a positive integer.")
