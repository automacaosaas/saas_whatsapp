"""Tenant-scoped and idempotent persistence for validated inbound messages."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from string import hexdigits

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.inbound_event import InboundEvent
from app.models.inbound_message import InboundMessage
from app.services.inbound_event_persistence_service import (
    ALLOWED_INBOUND_ENVIRONMENTS,
    InboundPersistenceError,
    InboundPersistenceReason,
    InboundPersistenceStatus,
)
from app.utils.datetime_utils import to_utc


@dataclass(frozen=True)
class InboundMessagePersistenceRequest:
    workspace_id: int
    environment: str
    provider: str = field(repr=False)
    provider_account_reference: str = field(repr=False)
    inbound_event_id: int
    provider_message_id: str = field(repr=False)
    channel: str
    sender_external_id: str = field(repr=False)
    sender_identity_normalization_version: str | None
    message_type: str
    provider_occurred_at: datetime | None = field(repr=False)
    received_at: datetime = field(repr=False)
    ordering_key: str | None = field(default=None, repr=False)
    provider_sequence: str | None = field(default=None, repr=False)
    content_reference: str | None = field(default=None, repr=False)
    content_fingerprint: str | None = field(default=None, repr=False)
    processing_version: str = "inbound-processing-v1"
    reply_to_provider_message_id: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class InboundMessagePersistenceResult:
    status: InboundPersistenceStatus
    inbound_message_id: int
    inbound_event_id: int
    workspace_id: int
    environment: str

    @property
    def created(self) -> bool:
        return self.status is InboundPersistenceStatus.CREATED


class InboundMessagePersistenceService:
    """Persist an inbound message without committing or rolling back the caller."""

    _IDENTITY_COLUMNS = (
        "workspace_id",
        "environment",
        "provider",
        "provider_account_reference",
        "provider_message_id",
    )

    def __init__(self, db: Session) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        self.db = db

    def persist(
        self,
        request: InboundMessagePersistenceRequest,
    ) -> InboundMessagePersistenceResult:
        self._validate_request(request)
        values = self._values(request)

        try:
            with self.db.no_autoflush:
                if not self._scoped_event_exists(request):
                    self._raise(InboundPersistenceReason.EVENT_NOT_FOUND_OR_NOT_VISIBLE)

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
            dialect_insert(InboundMessage)
            .values(**values)
            .on_conflict_do_nothing(index_elements=list(self._IDENTITY_COLUMNS))
            .returning(InboundMessage.id)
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

    def _scoped_event_exists(self, request: InboundMessagePersistenceRequest) -> bool:
        return (
            self.db.scalar(
                select(InboundEvent.id).where(
                    InboundEvent.id == request.inbound_event_id,
                    InboundEvent.workspace_id == request.workspace_id,
                    InboundEvent.environment == request.environment,
                    InboundEvent.provider == request.provider,
                    InboundEvent.provider_account_reference
                    == request.provider_account_reference,
                )
            )
            is not None
        )

    def _ensure_outer_transaction_materialized(self) -> None:
        if self.db.get_bind().dialect.name != "sqlite":
            return
        connection = self.db.connection()
        driver_connection = connection.connection.driver_connection
        if not driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN")

    def _load_existing(self, request: InboundMessagePersistenceRequest) -> InboundMessage | None:
        return self.db.scalar(
            select(InboundMessage).where(
                InboundMessage.workspace_id == request.workspace_id,
                InboundMessage.environment == request.environment,
                InboundMessage.provider == request.provider,
                InboundMessage.provider_account_reference == request.provider_account_reference,
                InboundMessage.provider_message_id == request.provider_message_id,
            )
        )

    def _reconcile(
        self,
        existing: InboundMessage,
        request: InboundMessagePersistenceRequest,
    ) -> InboundMessagePersistenceResult:
        expected = (
            request.inbound_event_id,
            request.channel,
            request.sender_external_id,
            request.sender_identity_normalization_version,
            request.message_type,
            self._utc_or_none(request.provider_occurred_at),
            request.ordering_key,
            request.provider_sequence,
            request.content_reference,
            request.content_fingerprint,
            request.processing_version,
            request.reply_to_provider_message_id,
        )
        actual = (
            existing.inbound_event_id,
            existing.channel,
            existing.sender_external_id,
            existing.sender_identity_normalization_version,
            existing.message_type,
            self._utc_or_none(existing.provider_occurred_at),
            existing.ordering_key,
            existing.provider_sequence,
            existing.content_reference,
            existing.content_fingerprint,
            existing.processing_version,
            existing.reply_to_provider_message_id,
        )
        if actual != expected:
            self._raise(InboundPersistenceReason.MESSAGE_IDENTITY_CONFLICT)
        return self._result(InboundPersistenceStatus.EXISTING, existing.id, request)

    @staticmethod
    def _values(request: InboundMessagePersistenceRequest) -> dict[str, object]:
        return {
            "workspace_id": request.workspace_id,
            "environment": request.environment,
            "provider": request.provider,
            "provider_account_reference": request.provider_account_reference,
            "inbound_event_id": request.inbound_event_id,
            "provider_message_id": request.provider_message_id,
            "channel": request.channel,
            "sender_external_id": request.sender_external_id,
            "sender_identity_normalization_version": request.sender_identity_normalization_version,
            "message_type": request.message_type,
            "provider_occurred_at": InboundMessagePersistenceService._utc_or_none(
                request.provider_occurred_at
            ),
            "received_at": to_utc(request.received_at),
            "ordering_key": request.ordering_key,
            "provider_sequence": request.provider_sequence,
            "content_reference": request.content_reference,
            "content_fingerprint": request.content_fingerprint,
            "processing_state": "pending",
            "processing_version": request.processing_version,
            "processed_at": None,
            "reply_to_provider_message_id": request.reply_to_provider_message_id,
        }

    @staticmethod
    def _result(
        status: InboundPersistenceStatus,
        inbound_message_id: int,
        request: InboundMessagePersistenceRequest,
    ) -> InboundMessagePersistenceResult:
        return InboundMessagePersistenceResult(
            status=status,
            inbound_message_id=inbound_message_id,
            inbound_event_id=request.inbound_event_id,
            workspace_id=request.workspace_id,
            environment=request.environment,
        )

    @classmethod
    def _validate_request(cls, request: InboundMessagePersistenceRequest) -> None:
        valid = (
            isinstance(request, InboundMessagePersistenceRequest)
            and cls._valid_id(request.workspace_id)
            and request.environment in ALLOWED_INBOUND_ENVIRONMENTS
            and cls._valid_text(request.provider, 50)
            and cls._valid_text(request.provider_account_reference, 255)
            and cls._valid_id(request.inbound_event_id)
            and cls._valid_text(request.provider_message_id, 255)
            and cls._valid_text(request.channel, 50)
            and cls._valid_text(request.sender_external_id, 255)
            and cls._valid_optional_text(request.sender_identity_normalization_version, 50)
            and cls._valid_text(request.message_type, 50)
            and cls._valid_optional_datetime(request.provider_occurred_at)
            and cls._valid_datetime(request.received_at)
            and cls._valid_optional_text(request.ordering_key, 255)
            and cls._valid_optional_text(request.provider_sequence, 255)
            and cls._valid_optional_text(request.content_reference, 500)
            and cls._valid_fingerprint(request.content_fingerprint)
            and cls._valid_text(request.processing_version, 50)
            and cls._valid_optional_text(request.reply_to_provider_message_id, 255)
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
