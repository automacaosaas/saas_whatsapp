from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy.orm import Session

from app.models.consent_log import ConsentLog
from app.models.contact import Contact
from app.models.workspace import Workspace
from app.utils.datetime_utils import now_utc, to_utc


ALLOWED_CONSENT_LOG_CHANNELS = {
    "whatsapp",
    "sms",
    "email",
    "voice",
    "in_app",
}

ALLOWED_CONSENT_LOG_TYPES = {
    "transactional",
    "marketing",
    "reminder",
    "confirmation",
    "caregiver",
    "support",
}

ALLOWED_CONSENT_LOG_SOURCES = {
    "manual",
    "web_form",
    "whatsapp_reply",
    "import",
    "api",
    "system",
}


class ConsentState(str, Enum):
    GRANTED = "granted"
    REVOKED = "revoked"
    EXPIRED = "expired"
    UNKNOWN = "unknown"


class ConsentLogService:
    """Registers and reads consent facts; it does not authorize delivery."""

    def __init__(self, db: Session):
        self.db = db

    def register_consent(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        consent_type: str,
        source: str,
        source_reference: str | None = None,
        captured_at: datetime | None = None,
        expires_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
        commit: bool = True,
    ) -> ConsentLog:
        return self._create_consent_log(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            consent_type=consent_type,
            status=ConsentState.GRANTED.value,
            source=source,
            source_reference=source_reference,
            captured_at=captured_at or now_utc(),
            revoked_at=None,
            expires_at=expires_at,
            metadata=metadata,
            commit=commit,
        )

    def register_revocation(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        consent_type: str,
        source: str,
        source_reference: str | None = None,
        captured_at: datetime | None = None,
        revoked_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
        commit: bool = True,
    ) -> ConsentLog:
        effective_captured_at = captured_at or now_utc()
        return self._create_consent_log(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            consent_type=consent_type,
            status=ConsentState.REVOKED.value,
            source=source,
            source_reference=source_reference,
            captured_at=effective_captured_at,
            revoked_at=revoked_at or effective_captured_at,
            expires_at=None,
            metadata=metadata,
            commit=commit,
        )

    def get_consent_log_by_id(self, consent_log_id: int) -> ConsentLog | None:
        return self.db.query(ConsentLog).filter(ConsentLog.id == consent_log_id).first()

    def get_consent_log_for_workspace(self, consent_log_id: int, workspace_id: int) -> ConsentLog | None:
        return (
            self.db.query(ConsentLog)
            .filter(
                ConsentLog.id == consent_log_id,
                ConsentLog.workspace_id == workspace_id,
            )
            .first()
        )

    def list_consent_history(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        consent_type: str | None = None,
    ) -> list[ConsentLog]:
        self._validate_scope(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            consent_type=consent_type,
        )
        query = self._base_scope_query(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=self._normalize_destination(destination),
        )
        if consent_type is not None:
            query = query.filter(ConsentLog.consent_type == consent_type)
        return self._order_history(query).all()

    def get_latest_consent_log(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        consent_type: str,
        as_of: datetime | None = None,
    ) -> ConsentLog | None:
        self._validate_scope(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            consent_type=consent_type,
        )
        query = self._base_scope_query(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=self._normalize_destination(destination),
        ).filter(ConsentLog.consent_type == consent_type)

        if as_of is not None:
            query = query.filter(ConsentLog.captured_at <= to_utc(as_of))

        return self._order_history(query).first()

    def resolve_consent_state(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        consent_type: str,
        as_of: datetime | None = None,
    ) -> ConsentState:
        latest = self.get_latest_consent_log(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            consent_type=consent_type,
            as_of=as_of,
        )
        if latest is None:
            return ConsentState.UNKNOWN
        if self._has_revocation_at_same_effective_time(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=self._normalize_destination(destination),
            consent_type=consent_type,
            captured_at=latest.captured_at,
            as_of=as_of,
        ):
            return ConsentState.REVOKED
        if latest.status == ConsentState.REVOKED.value:
            return ConsentState.REVOKED
        if latest.status == ConsentState.EXPIRED.value:
            return ConsentState.EXPIRED
        if latest.status == ConsentState.UNKNOWN.value:
            return ConsentState.UNKNOWN
        if latest.expires_at is not None and latest.expires_at <= to_utc(as_of or now_utc()):
            return ConsentState.EXPIRED
        return ConsentState.GRANTED

    def _create_consent_log(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        consent_type: str,
        status: str,
        source: str,
        source_reference: str | None,
        captured_at: datetime,
        revoked_at: datetime | None,
        expires_at: datetime | None,
        metadata: dict[str, Any] | None,
        commit: bool,
    ) -> ConsentLog:
        self._validate_status(status)
        self._validate_scope(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            consent_type=consent_type,
        )
        self._validate_source(source)

        consent_log = ConsentLog(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=self._normalize_destination(destination),
            consent_type=consent_type,
            status=status,
            source=source,
            source_reference=source_reference,
            captured_at=to_utc(captured_at),
            revoked_at=to_utc(revoked_at) if revoked_at is not None else None,
            expires_at=to_utc(expires_at) if expires_at is not None else None,
            metadata_payload=metadata,
        )
        self.db.add(consent_log)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(consent_log)
        return consent_log

    def _base_scope_query(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
    ):
        return self.db.query(ConsentLog).filter(
            ConsentLog.workspace_id == workspace_id,
            ConsentLog.contact_id == contact_id,
            ConsentLog.channel == channel,
            ConsentLog.destination == destination,
        )

    def _order_history(self, query):
        return query.order_by(
            ConsentLog.captured_at.desc(),
            ConsentLog.created_at.desc(),
            ConsentLog.id.desc(),
        )

    def _has_revocation_at_same_effective_time(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        consent_type: str,
        captured_at: datetime,
        as_of: datetime | None,
    ) -> bool:
        query = self._base_scope_query(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
        ).filter(
            ConsentLog.consent_type == consent_type,
            ConsentLog.captured_at == captured_at,
            ConsentLog.status == ConsentState.REVOKED.value,
        )
        if as_of is not None:
            query = query.filter(ConsentLog.captured_at <= to_utc(as_of))
        return query.first() is not None

    def _validate_scope(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        consent_type: str | None,
    ) -> None:
        self._validate_workspace_exists(workspace_id)
        self._validate_contact_in_workspace(contact_id, workspace_id)
        self._validate_channel(channel)
        self._normalize_destination(destination)
        if consent_type is not None:
            self._validate_consent_type(consent_type)

    def _validate_workspace_exists(self, workspace_id: int) -> None:
        exists = self.db.query(Workspace.id).filter(Workspace.id == workspace_id).first()
        if exists is None:
            raise ValueError("Workspace does not exist.")

    def _validate_contact_in_workspace(self, contact_id: int, workspace_id: int) -> None:
        contact = self.db.query(Contact).filter(Contact.id == contact_id).first()
        if contact is None:
            raise ValueError("Contact does not exist.")
        if contact.workspace_id != workspace_id:
            raise ValueError("Contact must belong to the consent workspace.")

    def _validate_channel(self, channel: str) -> None:
        if channel not in ALLOWED_CONSENT_LOG_CHANNELS:
            raise ValueError("Invalid consent channel.")

    def _validate_consent_type(self, consent_type: str) -> None:
        if consent_type not in ALLOWED_CONSENT_LOG_TYPES:
            raise ValueError("Invalid consent type.")

    def _validate_status(self, status: str) -> None:
        if status not in {item.value for item in ConsentState}:
            raise ValueError("Invalid consent status.")

    def _validate_source(self, source: str) -> None:
        if source not in ALLOWED_CONSENT_LOG_SOURCES:
            raise ValueError("Invalid consent source.")

    def _normalize_destination(self, destination: str) -> str:
        normalized = destination.strip()
        if not normalized:
            raise ValueError("Consent destination is required.")
        return normalized
