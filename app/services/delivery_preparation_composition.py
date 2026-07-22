"""Explicit construction of the concrete delivery preparation service graph."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.services.channel_policy_guard import ChannelPolicyGuard
from app.services.channel_policy_service import ChannelPolicyService
from app.services.consent_guard import ConsentGuard
from app.services.consent_log_service import ConsentLogService
from app.services.delivery_eligibility_service import DeliveryEligibilityService
from app.services.delivery_guard import DeliveryGuard
from app.services.delivery_preparation_context_resolver import DeliveryPreparationContextResolver
from app.services.delivery_preparation_service import DeliveryPreparationService
from app.services.delivery_preparation_snapshot_builder import DeliveryPreparationSnapshotBuilder
from app.services.message_template_service import MessageTemplateService
from app.services.opt_out_guard import OptOutGuard
from app.services.opt_out_service import OptOutService
from app.services.template_guard import TemplateGuard


def create_delivery_preparation_service(
    db: Session,
    *,
    eligibility_max_age: timedelta,
    template_provider_status_max_age: timedelta,
    minimum_remaining_lease: timedelta,
    dispatch_max_attempts: int,
    sqlite_clock: Callable[[], datetime] | None,
) -> DeliveryPreparationService:
    """Build all stateful components over the caller-owned session."""
    eligibility_service = DeliveryEligibilityService(
        OptOutGuard(OptOutService(db)),
        ConsentGuard(ConsentLogService(db)),
        ChannelPolicyGuard(ChannelPolicyService(db)),
        TemplateGuard(
            MessageTemplateService(db),
            provider_status_max_age=template_provider_status_max_age,
        ),
    )
    return DeliveryPreparationService(
        db,
        eligibility_service=eligibility_service,
        delivery_guard=DeliveryGuard(db, eligibility_max_age=eligibility_max_age),
        context_resolver=DeliveryPreparationContextResolver(db),
        snapshot_builder=DeliveryPreparationSnapshotBuilder(max_attempts=dispatch_max_attempts),
        eligibility_max_age=eligibility_max_age,
        minimum_remaining_lease=minimum_remaining_lease,
        dispatch_max_attempts=dispatch_max_attempts,
        sqlite_clock=sqlite_clock,
    )
