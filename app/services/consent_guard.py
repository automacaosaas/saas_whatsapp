"""Read-only interpretation of consent history for one exact context."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from app.services.consent_log_service import (
    ALLOWED_CONSENT_LOG_CHANNELS,
    ALLOWED_CONSENT_LOG_TYPES,
    ConsentLogService,
    ConsentState,
)
from app.utils.datetime_utils import now_utc


class ConsentGuardDecision(str, Enum):
    """A consent-level decision only; it does not authorize a delivery."""

    SATISFIED = "satisfied"
    NOT_SATISFIED = "not_satisfied"
    INDETERMINATE = "indeterminate"


class ConsentGuardReason(str, Enum):
    """Stable, non-sensitive reasons returned by :class:`ConsentGuard`."""

    CONSENT_GRANTED = "consent_granted"
    CONSENT_REVOKED = "consent_revoked"
    CONSENT_EXPIRED = "consent_expired"
    CONSENT_UNKNOWN = "consent_unknown"
    STATE_INDETERMINATE = "state_indeterminate"


@dataclass(frozen=True)
class ConsentGuardContext:
    """The exact consent identity evaluated at one optional fixed instant."""

    workspace_id: int
    contact_id: int
    channel: str
    destination: str
    consent_type: str
    evaluated_at: datetime | None = None


@dataclass(frozen=True)
class ConsentGuardResult:
    """A minimized consent result without destination or history data."""

    decision: ConsentGuardDecision
    reason: ConsentGuardReason
    evaluated_at: datetime
    consent_type: str
    state: ConsentState


class ConsentGuard:
    """Evaluate consent for one exact identity without external side effects."""

    def __init__(self, consent_log_service: ConsentLogService):
        self._consent_log_service = consent_log_service

    def evaluate(self, context: ConsentGuardContext) -> ConsentGuardResult:
        """Return one deterministic, read-only interpretation of consent history."""
        evaluated_at, destination = self._validate_context(context)
        state = self._consent_log_service.resolve_consent_state(
            workspace_id=context.workspace_id,
            contact_id=context.contact_id,
            channel=context.channel,
            destination=destination,
            consent_type=context.consent_type,
            as_of=evaluated_at,
        )

        if not isinstance(state, ConsentState):
            return ConsentGuardResult(
                ConsentGuardDecision.INDETERMINATE,
                ConsentGuardReason.STATE_INDETERMINATE,
                evaluated_at,
                context.consent_type,
                ConsentState.UNKNOWN,
            )
        if state is ConsentState.GRANTED:
            return self._result(
                ConsentGuardDecision.SATISFIED,
                ConsentGuardReason.CONSENT_GRANTED,
                evaluated_at,
                context.consent_type,
                state,
            )
        if state is ConsentState.REVOKED:
            return self._result(
                ConsentGuardDecision.NOT_SATISFIED,
                ConsentGuardReason.CONSENT_REVOKED,
                evaluated_at,
                context.consent_type,
                state,
            )
        if state is ConsentState.EXPIRED:
            return self._result(
                ConsentGuardDecision.NOT_SATISFIED,
                ConsentGuardReason.CONSENT_EXPIRED,
                evaluated_at,
                context.consent_type,
                state,
            )
        return self._result(
            ConsentGuardDecision.NOT_SATISFIED,
            ConsentGuardReason.CONSENT_UNKNOWN,
            evaluated_at,
            context.consent_type,
            state,
        )

    def _result(
        self,
        decision: ConsentGuardDecision,
        reason: ConsentGuardReason,
        evaluated_at: datetime,
        consent_type: str,
        state: ConsentState,
    ) -> ConsentGuardResult:
        return ConsentGuardResult(decision, reason, evaluated_at, consent_type, state)

    def _validate_context(self, context: ConsentGuardContext) -> tuple[datetime, str]:
        if not isinstance(context, ConsentGuardContext):
            raise ValueError("Context must be a ConsentGuardContext.")
        self._validate_positive_id(context.workspace_id, "Workspace id")
        self._validate_positive_id(context.contact_id, "Contact id")
        if context.channel not in ALLOWED_CONSENT_LOG_CHANNELS:
            raise ValueError("Invalid consent channel.")
        if context.consent_type not in ALLOWED_CONSENT_LOG_TYPES:
            raise ValueError("Invalid consent type.")
        if not isinstance(context.destination, str) or not context.destination.strip():
            raise ValueError("Consent destination is required.")

        evaluated_at = now_utc() if context.evaluated_at is None else context.evaluated_at
        if not isinstance(evaluated_at, datetime) or evaluated_at.tzinfo is None or evaluated_at.utcoffset() is None:
            raise ValueError("Evaluated at must be timezone-aware.")
        return evaluated_at, context.destination.strip()

    def _validate_positive_id(self, value: int, label: str) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError(f"{label} must be a positive integer.")
