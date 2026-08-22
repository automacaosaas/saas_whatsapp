"""Composition boundary for fenced send-time revalidation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.services.send_time_guard_evidence_loader import (
    SendTimeEvidenceContext,
    SendTimeEvidenceLoadDecision,
    SendTimeGuardEvidenceLoader,
)
from app.services.send_time_revalidation_service import (
    FencedSendTimeContinuationResult,
    FencedSendTimeRevalidationResult,
    FencedSendTimeRevalidationService,
)


@dataclass(frozen=True)
class IntegratedSendTimeRevalidationResult:
    evidence_decision: SendTimeEvidenceLoadDecision
    evidence_primary_reason: str
    evidence_reason_codes: tuple[str, ...]
    workspace_id: int
    outbound_message_id: int
    dispatch_attempt_id: int
    attempt_id: str
    fenced_result: FencedSendTimeRevalidationResult = field(repr=False)

    @property
    def recorded(self) -> bool:
        return self.fenced_result.recorded


class SendTimeRevalidationIntegrationService:
    """Load current evidence and delegate fenced decision persistence."""

    def __init__(
        self,
        *,
        evidence_loader: SendTimeGuardEvidenceLoader,
        fenced_revalidation: FencedSendTimeRevalidationService,
    ) -> None:
        if not callable(getattr(evidence_loader, "load", None)):
            raise ValueError("A send-time evidence loader is required.")
        if not callable(getattr(fenced_revalidation, "evaluate_and_record", None)):
            raise ValueError("A fenced send-time revalidation service is required.")
        if not callable(getattr(fenced_revalidation, "validate_continuation", None)):
            raise ValueError("A fenced continuation validator is required.")
        self._evidence_loader = evidence_loader
        self._fenced_revalidation = fenced_revalidation

    def evaluate_and_record(
        self,
        *,
        context: SendTimeEvidenceContext,
        evaluated_at: datetime,
        dispatch_owner: str,
    ) -> IntegratedSendTimeRevalidationResult:
        evidence_result = self._evidence_loader.load(context, evaluated_at)
        fenced_result = self._fenced_revalidation.evaluate_and_record(
            context=context,
            evidence_result=evidence_result,
            evaluated_at=evaluated_at,
            dispatch_owner=dispatch_owner,
        )
        return IntegratedSendTimeRevalidationResult(
            evidence_decision=evidence_result.decision,
            evidence_primary_reason=evidence_result.primary_reason.value,
            evidence_reason_codes=tuple(
                reason.value for reason in evidence_result.reason_codes
            ),
            workspace_id=fenced_result.workspace_id,
            outbound_message_id=fenced_result.outbound_message_id,
            dispatch_attempt_id=fenced_result.dispatch_attempt_id,
            attempt_id=fenced_result.attempt_id,
            fenced_result=fenced_result,
        )

    def validate_continuation(
        self,
        *,
        context: SendTimeEvidenceContext,
        dispatch_owner: str,
    ) -> FencedSendTimeContinuationResult:
        return self._fenced_revalidation.validate_continuation(
            context=context,
            dispatch_owner=dispatch_owner,
        )
