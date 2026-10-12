"""Tenant-scoped and idempotent persistence for validated inbound events."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from string import hexdigits

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.inbound_event import InboundEvent
from app.models.workspace import Workspace
from app.utils.datetime_utils import to_utc


ALLOWED_INBOUND_ENVIRONMENTS = frozenset({"development", "staging", "production"})
ALLOWED_AUTHENTICITY_RESULTS = frozenset({"verified", "failed", "indeterminate"})


class InboundPersistenceStatus(str, Enum):
    CREATED = "created"
    EXISTING = "existing"


class InboundPersistenceReason(str, Enum):
    INVALID_REQUEST = "invalid_request"
    WORKSPACE_NOT_FOUND_OR_NOT_VISIBLE = "workspace_not_found_or_not_visible"
    EVENT_NOT_FOUND_OR_NOT_VISIBLE = "event_not_found_or_not_visible"
    EVENT_IDENTITY_CONFLICT = "event_identity_conflict"
    MESSAGE_IDENTITY_CONFLICT = "message_identity_conflict"
    PERSISTENCE_REJECTED = "persistence_rejected"
    UNSUPPORTED_DATABASE = "unsupported_database"


class InboundPersistenceError(RuntimeError):
    """Sanitized persistence failure that never includes inbound identifiers."""

    def __init__(self, reason: InboundPersistenceReason) -> None:
        self.reason = reason
        super().__init__(reason.value)


@dataclass(frozen=True)
class InboundEventPersistenceRequest:
    workspace_id: int
    environment: str
    provider: str = field(repr=False)
    provider_account_reference: str = field(repr=False)
    provider_event_id: str = field(repr=False)
    event_kind: str
    schema_version: str
    authenticity_result: str
    received_at: datetime = field(repr=False)
    provider_occurred_at: datetime | None = field(default=None, repr=False)
    payload_reference: str | None = field(default=None, repr=False)
    payload_fingerprint: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class InboundEventPersistenceResult:
    status: InboundPersistenceStatus
    inbound_event_id: int
    workspace_id: int
    environment: str

    @property
    def created(self) -> bool:
        return self.status is InboundPersistenceStatus.CREATED


class InboundEventPersistenceService:
    """Persist an inbound event without committing or rolling back the caller."""

    _IDENTITY_COLUMNS = (
        "workspace_id",
        "environment",
        "provider",
        "provider_account_reference",
        "provider_event_id",
    )

    def __init__(self, db: Session) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        self.db = db

    def persist(self, request: InboundEventPersistenceRequest) -> InboundEventPersistenceResult:
        self._validate_request(request)
        values = self._values(request)

        try:
            with self.db.no_autoflush:
                if not self._workspace_exists(request.workspace_id):
                    self._raise(InboundPersistenceReason.WORKSPACE_NOT_FOUND_OR_NOT_VISIBLE)

                existing = self._load_existing(request)
                if existing is not None:
                    return self._reconcile(existing, request)

                created_id = self._insert(values)
                if created_id is not None:
                    return self._result(InboundPersistenceStatus.CREATED, created_id, request)

                existing = self._load_existing(request)
                if existing is None:
                    self._raise(InboundPersistenceReason.PERSISTENCE_REJECTED)
                return self._reconcile(existing, request)
        except InboundPersistenceError:
            raise
        except SQLAlchemyError:
            self._raise(InboundPersistenceReason.PERSISTENCE_REJECTED)

    def _insert(self, values: dict[str, object]) -> int | None:
        dialect = self.db.get_bind().dialect.name
        if dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert as dialect_insert
        elif dialect == "sqlite":
            from sqlalchemy.dialects.sqlite import insert as dialect_insert
        else:
            self._raise(InboundPersistenceReason.UNSUPPORTED_DATABASE)

        statement = (
            dialect_insert(InboundEvent)
            .values(**values)
            .on_conflict_do_nothing(index_elements=list(self._IDENTITY_COLUMNS))
            .returning(InboundEvent.id)
        )
        self._ensure_outer_transaction_materialized()
        connection = self.db.connection()
        savepoint = connection.begin_nested()
        try:
            created_id = connection.execute(statement).scalar_one_or_none()
            savepoint.commit()
            return created_id
        except SQLAlchemyError:
            if savepoint.is_active:
                savepoint.rollback()
            self._raise(InboundPersistenceReason.PERSISTENCE_REJECTED)

    def _load_existing(self, request: InboundEventPersistenceRequest) -> InboundEvent | None:
        return self.db.scalar(
            select(InboundEvent).where(
                InboundEvent.workspace_id == request.workspace_id,
                InboundEvent.environment == request.environment,
                InboundEvent.provider == request.provider,
                InboundEvent.provider_account_reference == request.provider_account_reference,
                InboundEvent.provider_event_id == request.provider_event_id,
            )
        )

    def _workspace_exists(self, workspace_id: int) -> bool:
        return self.db.scalar(select(Workspace.id).where(Workspace.id == workspace_id)) is not None

    def _ensure_outer_transaction_materialized(self) -> None:
        if self.db.get_bind().dialect.name != "sqlite":
            return
        connection = self.db.connection()
        driver_connection = connection.connection.driver_connection
        if not driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN")

    def _reconcile(
        self,
        existing: InboundEvent,
        request: InboundEventPersistenceRequest,
    ) -> InboundEventPersistenceResult:
        expected = (
            request.event_kind,
            request.schema_version,
            request.authenticity_result,
            self._utc_or_none(request.provider_occurred_at),
            request.payload_reference,
            request.payload_fingerprint,
        )
        actual = (
            existing.event_kind,
            existing.schema_version,
            existing.authenticity_result,
            self._utc_or_none(existing.provider_occurred_at),
            existing.payload_reference,
            existing.payload_fingerprint,
        )
        if actual != expected:
            self._raise(InboundPersistenceReason.EVENT_IDENTITY_CONFLICT)
        return self._result(InboundPersistenceStatus.EXISTING, existing.id, request)

    @staticmethod
    def _values(request: InboundEventPersistenceRequest) -> dict[str, object]:
        return {
            "workspace_id": request.workspace_id,
            "environment": request.environment,
            "provider": request.provider,
            "provider_account_reference": request.provider_account_reference,
            "provider_event_id": request.provider_event_id,
            "event_kind": request.event_kind,
            "schema_version": request.schema_version,
            "authenticity_result": request.authenticity_result,
            "received_at": to_utc(request.received_at),
            "provider_occurred_at": InboundEventPersistenceService._utc_or_none(
                request.provider_occurred_at
            ),
            "payload_reference": request.payload_reference,
            "payload_fingerprint": request.payload_fingerprint,
            "processing_state": "pending",
            "attempt_count": 0,
            "next_attempt_at": None,
            "processed_at": None,
            "last_failure_code": None,
        }

    @staticmethod
    def _result(
        status: InboundPersistenceStatus,
        inbound_event_id: int,
        request: InboundEventPersistenceRequest,
    ) -> InboundEventPersistenceResult:
        return InboundEventPersistenceResult(
            status=status,
            inbound_event_id=inbound_event_id,
            workspace_id=request.workspace_id,
            environment=request.environment,
        )

    @classmethod
    def _validate_request(cls, request: InboundEventPersistenceRequest) -> None:
        valid = (
            isinstance(request, InboundEventPersistenceRequest)
            and cls._valid_id(request.workspace_id)
            and request.environment in ALLOWED_INBOUND_ENVIRONMENTS
            and cls._valid_text(request.provider, 50)
            and cls._valid_text(request.provider_account_reference, 255)
            and cls._valid_text(request.provider_event_id, 255)
            and cls._valid_text(request.event_kind, 100)
            and cls._valid_text(request.schema_version, 50)
            and request.authenticity_result in ALLOWED_AUTHENTICITY_RESULTS
            and cls._valid_datetime(request.received_at)
            and cls._valid_optional_datetime(request.provider_occurred_at)
            and cls._valid_optional_text(request.payload_reference, 500)
            and cls._valid_fingerprint(request.payload_fingerprint)
        )
        if not valid:
            cls._raise(InboundPersistenceReason.INVALID_REQUEST)

    @staticmethod
    def _valid_id(value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    @staticmethod
    def _valid_text(value: object, max_length: int) -> bool:
        return isinstance(value, str) and bool(value.strip()) and len(value) <= max_length

    @classmethod
    def _valid_optional_text(cls, value: object, max_length: int) -> bool:
        return value is None or cls._valid_text(value, max_length)

    @staticmethod
    def _valid_datetime(value: object) -> bool:
        return isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None

    @classmethod
    def _valid_optional_datetime(cls, value: object) -> bool:
        return value is None or cls._valid_datetime(value)

    @staticmethod
    def _valid_fingerprint(value: object) -> bool:
        return value is None or (
            isinstance(value, str)
            and len(value) == 64
            and all(character in hexdigits for character in value)
        )

    @staticmethod
    def _utc_or_none(value: datetime | None) -> datetime | None:
        return to_utc(value) if value is not None else None

    @staticmethod
    def _raise(reason: InboundPersistenceReason) -> None:
        raise InboundPersistenceError(reason) from None
