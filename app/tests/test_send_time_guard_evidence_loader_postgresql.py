import os

import pytest
from sqlalchemy import event
from sqlalchemy.orm import sessionmaker

from app.models.workspace import Workspace
from app.services.send_time_guard_evidence_loader import (
    SendTimeComplianceEvidenceLoader,
    SendTimeDestinationPolicyEvidenceLoader,
    SendTimeEvidenceLoadDecision,
    SendTimeEvidenceLoadReason,
    SendTimeGuardEvidenceLoader,
    SendTimeProviderCapabilityEvidenceLoader,
)
from app.tests.test_delivery_preparation_postgresql import (  # noqa: F401
    isolated_postgresql,
    postgresql_head,
)
from app.tests.test_send_time_guard_evidence_loader import (
    NOW,
    StaticSource,
    compliance_context,
    compliance_record,
    destination_context,
    destination_record,
    evidence_context,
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
    reason="Send-time evidence loader tests require an explicit disposable database URL.",
)


def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=True, expire_on_commit=False, future=True)


@pytest.mark.parametrize(
    ("loader_factory", "context", "record"),
    (
        (SendTimeComplianceEvidenceLoader, compliance_context(), compliance_record()),
        (
            SendTimeDestinationPolicyEvidenceLoader,
            destination_context(),
            destination_record(),
        ),
        (
            SendTimeProviderCapabilityEvidenceLoader,
            provider_context(),
            provider_record(),
        ),
    ),
)
def test_postgresql_loader_is_no_autoflush_and_read_only(
    postgresql_head, loader_factory, context, record
):
    with session_factory(postgresql_head)() as db:
        existing = Workspace(name=f"Existing {loader_factory.__name__}", type="business")
        db.add(existing)
        db.commit()
        existing.name = "Dirty"
        pending = Workspace(name=f"Pending {loader_factory.__name__}", type="business")
        db.add(pending)
        flushes = []

        def capture_flush(*_args):
            flushes.append(True)

        event.listen(db, "before_flush", capture_flush)
        try:
            result = loader_factory(db, source=StaticSource(record, query=True)).load(
                context, NOW
            )
        finally:
            event.remove(db, "before_flush", capture_flush)

        assert result.decision is SendTimeEvidenceLoadDecision.PASSED
        assert flushes == []
        assert pending in db.new
        assert existing in db.dirty


def test_postgresql_cross_tenant_records_fail_closed_without_writes(postgresql_head):
    with session_factory(postgresql_head)() as db:
        compliance = SendTimeComplianceEvidenceLoader(
            db,
            source=StaticSource(compliance_record(environment="development")),
        ).load(compliance_context(), NOW)
        destination = SendTimeDestinationPolicyEvidenceLoader(
            db,
            source=StaticSource(destination_record(environment="development")),
        ).load(destination_context(), NOW)
        provider = SendTimeProviderCapabilityEvidenceLoader(
            db,
            source=StaticSource(provider_record(environment="development")),
        ).load(provider_context(), NOW)

        assert compliance.primary_reason is SendTimeEvidenceLoadReason.COMPLIANCE_SCOPE_MISMATCH
        assert destination.primary_reason is SendTimeEvidenceLoadReason.DESTINATION_POLICY_SCOPE_MISMATCH
        assert provider.primary_reason is SendTimeEvidenceLoadReason.PROVIDER_CAPABILITY_SCOPE_MISMATCH
        assert not db.new
        assert not db.dirty
        assert not db.deleted


def test_postgresql_composed_bundle_is_read_only(postgresql_head):
    with session_factory(postgresql_head)() as db:
        sources = (
            StaticSource(compliance_record(), query=True),
            StaticSource(destination_record(), query=True),
            StaticSource(provider_record(), query=True),
        )
        loader = SendTimeGuardEvidenceLoader(
            compliance_loader=SendTimeComplianceEvidenceLoader(db, source=sources[0]),
            destination_loader=SendTimeDestinationPolicyEvidenceLoader(
                db, source=sources[1]
            ),
            provider_loader=SendTimeProviderCapabilityEvidenceLoader(db, source=sources[2]),
        )

        result = loader.load(evidence_context(), NOW)

        assert result.decision is SendTimeEvidenceLoadDecision.PASSED
        assert result.bundle is not None
        assert [len(source.calls) for source in sources] == [1, 1, 1]
        assert not db.new
        assert not db.dirty
        assert not db.deleted
