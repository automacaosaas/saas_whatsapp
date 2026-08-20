import os

import pytest
from sqlalchemy import event
from sqlalchemy.orm import sessionmaker

from app.models.workspace import Workspace
from app.services.preparation_guard_evidence_loader import (
    DeliveryPreparationGuardEvidenceLoader,
    DestinationPolicyEvidenceLoader,
    PreparationEvidenceLoadDecision,
    PreparationEvidenceLoadReason,
    ProviderCapabilityEvidenceLoader,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.tests.test_preparation_guard_evidence_loader import (
    NOW,
    StaticSource,
    destination_context,
    destination_record,
    preparation_context,
    provider_context,
    provider_record,
)


POSTGRESQL_URL = os.getenv("DELIVERY_PREPARATION_POSTGRESQL_URL")
POSTGRESQL_REQUIRED = os.getenv("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL") == "1"

if POSTGRESQL_REQUIRED and not POSTGRESQL_URL:
    raise RuntimeError(
        "REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1 requires "
        "DELIVERY_PREPARATION_POSTGRESQL_URL."
    )

pytestmark = pytest.mark.skipif(
    not POSTGRESQL_URL,
    reason="Preparation evidence loader PostgreSQL tests require an explicit disposable database URL.",
)


def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=True, expire_on_commit=False, future=True)


def test_postgresql_destination_loader_is_no_autoflush_and_read_only(postgresql_head):
    with session_factory(postgresql_head)() as db:
        existing = Workspace(name="Destination existing", type="business")
        db.add(existing)
        db.commit()
        existing.name = "Destination dirty"
        pending = Workspace(name="Destination pending", type="business")
        db.add(pending)
        flushes = []

        def capture_flush(*_args):
            flushes.append(True)

        event.listen(db, "before_flush", capture_flush)
        try:
            result = DestinationPolicyEvidenceLoader(
                db,
                source=StaticSource(destination_record(), query=True),
            ).load(destination_context(), NOW)
        finally:
            event.remove(db, "before_flush", capture_flush)

        assert result.decision is PreparationEvidenceLoadDecision.PASSED
        assert flushes == []
        assert pending in db.new
        assert existing in db.dirty


def test_postgresql_provider_loader_is_no_autoflush_and_read_only(postgresql_head):
    with session_factory(postgresql_head)() as db:
        existing = Workspace(name="Provider existing", type="business")
        db.add(existing)
        db.commit()
        existing.name = "Provider dirty"
        pending = Workspace(name="Provider pending", type="business")
        db.add(pending)
        flushes = []

        def capture_flush(*_args):
            flushes.append(True)

        event.listen(db, "before_flush", capture_flush)
        try:
            result = ProviderCapabilityEvidenceLoader(
                db,
                source=StaticSource(provider_record(), query=True),
            ).load(provider_context(), NOW)
        finally:
            event.remove(db, "before_flush", capture_flush)

        assert result.decision is PreparationEvidenceLoadDecision.PASSED
        assert flushes == []
        assert pending in db.new
        assert existing in db.dirty


def test_postgresql_tenant_scope_mismatch_fails_closed_without_evidence(postgresql_head):
    with session_factory(postgresql_head)() as db:
        destination_result = DestinationPolicyEvidenceLoader(
            db,
            source=StaticSource(destination_record(workspace_id=999)),
        ).load(destination_context(), NOW)
        provider_result = ProviderCapabilityEvidenceLoader(
            db,
            source=StaticSource(provider_record(workspace_id=999)),
        ).load(provider_context(), NOW)

        assert destination_result.primary_reason is PreparationEvidenceLoadReason.DESTINATION_POLICY_SCOPE_MISMATCH
        assert provider_result.primary_reason is PreparationEvidenceLoadReason.PROVIDER_CAPABILITY_SCOPE_MISMATCH
        assert destination_result.evidence is None
        assert provider_result.evidence is None
        assert not db.new
        assert not db.dirty
        assert not db.deleted


def test_postgresql_composed_loader_returns_guard_bundle_without_writes(postgresql_head):
    with session_factory(postgresql_head)() as db:
        destination_source = StaticSource(destination_record(), query=True)
        provider_source = StaticSource(provider_record(), query=True)
        resolver = DeliveryPreparationGuardEvidenceLoader(
            destination_loader=DestinationPolicyEvidenceLoader(db, source=destination_source),
            provider_loader=ProviderCapabilityEvidenceLoader(db, source=provider_source),
        )

        result = resolver.resolve(context=preparation_context(), evaluated_at=NOW)

        assert result is not None
        assert result.evaluated_at == NOW
        assert len(destination_source.calls) == 1
        assert len(provider_source.calls) == 1
        assert not db.new
        assert not db.dirty
        assert not db.deleted
