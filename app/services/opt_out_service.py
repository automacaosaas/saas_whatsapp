from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy import case
from sqlalchemy.orm import Session

from app.models.contact import Contact
from app.models.opt_out_log import OptOutLog
from app.models.workspace import Workspace
from app.utils.datetime_utils import now_utc, to_utc


ALLOWED_OPT_OUT_CHANNELS = {
    "whatsapp",
    "sms",
    "email",
    "voice",
    "in_app",
}

ALLOWED_OPT_OUT_SCOPES = {
    "all",
    "transactional",
    "reminder",
    "marketing",
}

ALLOWED_OPT_OUT_SOURCES = {
    "manual",
    "webhook",
    "user_message",
    "import",
    "api",
    "system",
}


class OptOutState(str, Enum):
    OPTED_OUT = "opted_out"
    RESUBSCRIBED = "resubscribed"
    UNKNOWN = "unknown"


class OptOutService:
    """Registers and reads opt-out history without creating delivery authorization or side effects."""

    def __init__(self, db: Session):
        self.db = db

    def register_opt_out(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        scope: str,
        source: str,
        source_reference: str | None = None,
        reason: str | None = None,
        captured_at: datetime | None = None,
        effective_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
        commit: bool = True,
    ) -> OptOutLog:
        return self._create_opt_out_log(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            scope=scope,
            action=OptOutState.OPTED_OUT.value,
            source=source,
            source_reference=source_reference,
            reason=reason,
            captured_at=captured_at,
            effective_at=effective_at,
            metadata=metadata,
            commit=commit,
        )

    def register_resubscription(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        scope: str,
        source: str,
        source_reference: str | None = None,
        reason: str | None = None,
        captured_at: datetime | None = None,
        effective_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
        commit: bool = True,
    ) -> OptOutLog:
        return self._create_opt_out_log(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            scope=scope,
            action=OptOutState.RESUBSCRIBED.value,
            source=source,
            source_reference=source_reference,
            reason=reason,
            captured_at=captured_at,
            effective_at=effective_at,
            metadata=metadata,
            commit=commit,
        )

    def get_opt_out_log_by_id(self, opt_out_log_id: int) -> OptOutLog | None:
        return self.db.query(OptOutLog).filter(OptOutLog.id == opt_out_log_id).first()

    def get_opt_out_log_for_workspace(self, opt_out_log_id: int, workspace_id: int) -> OptOutLog | None:
        return (
            self.db.query(OptOutLog)
            .filter(
                OptOutLog.id == opt_out_log_id,
                OptOutLog.workspace_id == workspace_id,
            )
            .first()
        )

    def list_opt_out_history(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        scope: str,
    ) -> list[OptOutLog]:
        self._validate_scope(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            scope=scope,
        )
        query = self._base_scope_query(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=self._normalize_destination(destination),
            scope=scope,
        )
        return self._order_history(query).all()

    def get_latest_opt_out_log(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        scope: str,
        as_of: datetime | None = None,
    ) -> OptOutLog | None:
        self._validate_scope(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            scope=scope,
        )
        effective_as_of = self._normalize_datetime(as_of) if as_of is not None else now_utc()
        query = self._base_scope_query(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=self._normalize_destination(destination),
            scope=scope,
        ).filter(OptOutLog.effective_at <= effective_as_of)
        return self._order_history(query).first()

    def resolve_opt_out_state(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        scope: str,
        as_of: datetime | None = None,
    ) -> OptOutState:
        latest = self.get_latest_opt_out_log(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            scope=scope,
            as_of=as_of,
        )
        if latest is None:
            return OptOutState.UNKNOWN
        if self._has_opt_out_at_same_effective_time(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=self._normalize_destination(destination),
            scope=scope,
            effective_at=latest.effective_at,
            as_of=as_of,
        ):
            return OptOutState.OPTED_OUT
        return OptOutState(latest.action)

    def _create_opt_out_log(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        scope: str,
        action: str,
        source: str,
        source_reference: str | None,
        reason: str | None,
        captured_at: datetime | None,
        effective_at: datetime | None,
        metadata: dict[str, Any] | None,
        commit: bool,
    ) -> OptOutLog:
        self._validate_scope(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            scope=scope,
        )
        self._validate_source(source)
        self._validate_source_reference(source_reference)
        self._validate_reason(reason)
        self._validate_metadata(metadata)

        normalized_captured_at = self._normalize_datetime(captured_at) if captured_at is not None else now_utc()
        normalized_effective_at = (
            self._normalize_datetime(effective_at) if effective_at is not None else normalized_captured_at
        )
        opt_out_log = OptOutLog(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=self._normalize_destination(destination),
            scope=scope,
            action=action,
            source=source,
            source_reference=source_reference,
            reason=reason,
            captured_at=normalized_captured_at,
            effective_at=normalized_effective_at,
            metadata_payload=metadata,
        )
        self.db.add(opt_out_log)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(opt_out_log)
        return opt_out_log

    def _base_scope_query(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        scope: str,
    ):
        return self.db.query(OptOutLog).filter(
            OptOutLog.workspace_id == workspace_id,
            OptOutLog.contact_id == contact_id,
            OptOutLog.channel == channel,
            OptOutLog.destination == destination,
            OptOutLog.scope == scope,
        )

    def _order_history(self, query):
        return query.order_by(
            OptOutLog.effective_at.desc(),
            OptOutLog.captured_at.desc(),
            OptOutLog.created_at.desc(),
            case((OptOutLog.action == OptOutState.OPTED_OUT.value, 0), else_=1).asc(),
            OptOutLog.id.desc(),
        )

    def _has_opt_out_at_same_effective_time(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        scope: str,
        effective_at: datetime,
        as_of: datetime | None,
    ) -> bool:
        query = self._base_scope_query(
            workspace_id=workspace_id,
            contact_id=contact_id,
            channel=channel,
            destination=destination,
            scope=scope,
        ).filter(
            OptOutLog.effective_at == effective_at,
            OptOutLog.action == OptOutState.OPTED_OUT.value,
        )
        if as_of is not None:
            query = query.filter(OptOutLog.effective_at <= self._normalize_datetime(as_of))
        return query.first() is not None

    def _validate_scope(
        self,
        *,
        workspace_id: int,
        contact_id: int,
        channel: str,
        destination: str,
        scope: str,
    ) -> None:
        self._validate_workspace_exists(workspace_id)
        self._validate_contact_in_workspace(contact_id, workspace_id)
        self._validate_channel(channel)
        self._normalize_destination(destination)
        self._validate_opt_out_scope(scope)

    def _validate_workspace_exists(self, workspace_id: int) -> None:
        exists = self.db.query(Workspace.id).filter(Workspace.id == workspace_id).first()
        if exists is None:
            raise ValueError("Workspace does not exist.")

    def _validate_contact_in_workspace(self, contact_id: int, workspace_id: int) -> None:
        contact = self.db.query(Contact).filter(Contact.id == contact_id).first()
        if contact is None:
            raise ValueError("Contact does not exist.")
        if contact.workspace_id != workspace_id:
            raise ValueError("Contact must belong to the opt-out workspace.")

    def _validate_channel(self, channel: str) -> None:
        if channel not in ALLOWED_OPT_OUT_CHANNELS:
            raise ValueError("Invalid opt-out channel.")

    def _validate_opt_out_scope(self, scope: str) -> None:
        if scope not in ALLOWED_OPT_OUT_SCOPES:
            raise ValueError("Invalid opt-out scope.")

    def _validate_source(self, source: str) -> None:
        if source not in ALLOWED_OPT_OUT_SOURCES:
            raise ValueError("Invalid opt-out source.")

    def _validate_source_reference(self, source_reference: str | None) -> None:
        if source_reference is not None and len(source_reference) > 255:
            raise ValueError("Opt-out source reference must be at most 255 characters.")

    def _validate_reason(self, reason: str | None) -> None:
        if reason is not None and len(reason) > 1000:
            raise ValueError("Opt-out reason must be at most 1000 characters.")

    def _validate_metadata(self, metadata: dict[str, Any] | None) -> None:
        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("Opt-out metadata must be a dictionary.")

    def _normalize_destination(self, destination: str) -> str:
        if not isinstance(destination, str):
            raise ValueError("Opt-out destination is required.")
        normalized = destination.strip()
        if not normalized:
            raise ValueError("Opt-out destination is required.")
        return normalized

    def _normalize_datetime(self, value: datetime) -> datetime:
        if not isinstance(value, datetime):
            raise ValueError("Opt-out timestamp must be a datetime.")
        return to_utc(value)
