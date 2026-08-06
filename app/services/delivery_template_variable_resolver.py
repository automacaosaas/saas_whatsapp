"""Read-only resolution of allowlisted delivery template variables."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import Enum
import re
import unicodedata
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.contact import Contact
from app.models.event import Event
from app.models.workspace import Workspace
from app.services.delivery_preparation_service import DeliveryPreparationContext


MAX_VARIABLES = 32
MAX_RESOLVED_STRING_LENGTH = 256
MAX_RESOLVED_TEXT_LENGTH = 4096
_SCHEMA_COMPONENTS = ("header", "body", "buttons")
_VARIABLE_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_FORBIDDEN_VARIABLE_NAMES = frozenset(
    {
        "destination",
        "email",
        "event_description",
        "event_title",
        "event_type",
        "job_id",
        "metadata",
        "phone",
        "provider_account_reference",
        "provider_route_key",
        "recipient_role",
        "workspace_id",
    }
)


class DeliveryTemplateVariableType(str, Enum):
    STRING = "string"
    DATE = "date"
    TIME = "time"


class DeliveryTemplateVariableComponent(str, Enum):
    HEADER = "header"
    BODY = "body"
    BUTTONS = "buttons"


class DeliveryTemplateVariableSensitivity(str, Enum):
    PERSONAL = "personal"
    CONTEXTUAL = "contextual"
    ORGANIZATIONAL = "organizational"


class DeliveryTemplateVariableSource(str, Enum):
    CONTACT_NAME = "contact_name"
    EVENT_LOCAL_DATE = "event_local_date"
    EVENT_LOCAL_TIME = "event_local_time"
    WORKSPACE_NAME = "workspace_name"


class DeliveryTemplateVariableResolutionReason(str, Enum):
    CONTEXT_INVALID = "context_invalid"
    VARIABLE_SCHEMA_INVALID = "variable_schema_invalid"
    VARIABLE_UNKNOWN = "variable_unknown"
    VARIABLE_FORBIDDEN = "variable_forbidden"
    VARIABLE_DUPLICATE = "variable_duplicate"
    VARIABLE_TYPE_MISMATCH = "variable_type_mismatch"
    VARIABLE_VALUE_MISSING = "variable_value_missing"
    VARIABLE_VALUE_INVALID = "variable_value_invalid"
    WORKSPACE_NOT_VISIBLE = "workspace_not_visible"
    CONTACT_NOT_VISIBLE = "contact_not_visible"
    EVENT_NOT_VISIBLE = "event_not_visible"
    EVENT_TIMEZONE_MISSING = "event_timezone_missing"
    EVENT_TIMEZONE_INVALID = "event_timezone_invalid"
    EVENT_STARTS_AT_INVALID = "event_starts_at_invalid"
    EVALUATED_AT_INVALID = "evaluated_at_invalid"
    EVALUATED_AT_MISMATCH = "evaluated_at_mismatch"


class DeliveryTemplateVariableResolutionError(RuntimeError):
    """Sanitized fail-closed error for expected variable resolution failures."""

    def __init__(self, reason: DeliveryTemplateVariableResolutionReason) -> None:
        self.reason = reason
        super().__init__(f"Delivery template variable resolution failed: {reason.value}.")


@dataclass(frozen=True)
class DeliveryTemplateVariableDefinition:
    name: str
    value_type: DeliveryTemplateVariableType
    source: DeliveryTemplateVariableSource
    sensitivity: DeliveryTemplateVariableSensitivity


@dataclass(frozen=True)
class ResolvedTemplateVariable:
    name: str
    value_type: DeliveryTemplateVariableType
    component: DeliveryTemplateVariableComponent
    position: int
    required: bool
    sensitivity: DeliveryTemplateVariableSensitivity
    value: str | date | time = field(repr=False)


@dataclass(frozen=True)
class ResolvedTemplateVariables:
    items: tuple[ResolvedTemplateVariable, ...] = field(repr=False)
    evaluated_at: datetime


@dataclass(frozen=True)
class _DeclaredVariable:
    definition: DeliveryTemplateVariableDefinition
    component: DeliveryTemplateVariableComponent
    position: int
    required: bool


VARIABLE_REGISTRY = (
    DeliveryTemplateVariableDefinition(
        name="recipient_name",
        value_type=DeliveryTemplateVariableType.STRING,
        source=DeliveryTemplateVariableSource.CONTACT_NAME,
        sensitivity=DeliveryTemplateVariableSensitivity.PERSONAL,
    ),
    DeliveryTemplateVariableDefinition(
        name="event_date",
        value_type=DeliveryTemplateVariableType.DATE,
        source=DeliveryTemplateVariableSource.EVENT_LOCAL_DATE,
        sensitivity=DeliveryTemplateVariableSensitivity.CONTEXTUAL,
    ),
    DeliveryTemplateVariableDefinition(
        name="event_time",
        value_type=DeliveryTemplateVariableType.TIME,
        source=DeliveryTemplateVariableSource.EVENT_LOCAL_TIME,
        sensitivity=DeliveryTemplateVariableSensitivity.CONTEXTUAL,
    ),
    DeliveryTemplateVariableDefinition(
        name="workspace_name",
        value_type=DeliveryTemplateVariableType.STRING,
        source=DeliveryTemplateVariableSource.WORKSPACE_NAME,
        sensitivity=DeliveryTemplateVariableSensitivity.ORGANIZATIONAL,
    ),
)


class DeliveryTemplateVariableResolver:
    """Resolve typed template values from explicit tenant-scoped projections."""

    def __init__(self, db: Session) -> None:
        if not isinstance(db, Session):
            raise ValueError("A SQLAlchemy Session is required.")
        self.db = db

    def resolve(
        self,
        *,
        context: DeliveryPreparationContext,
        variable_schema: object,
        evaluated_at: datetime,
    ) -> ResolvedTemplateVariables:
        self._validate_context(context)
        self._validate_evaluated_at(context, evaluated_at)
        declarations = self._parse_schema(variable_schema)
        if not declarations:
            return ResolvedTemplateVariables(items=(), evaluated_at=evaluated_at)

        names = frozenset(item.definition.name for item in declarations)
        workspace_name: str | None = None
        recipient_name: str | None = None
        event_values: tuple[date, time] | None = None

        with self.db.no_autoflush:
            if "workspace_name" in names:
                workspace_name = self._load_workspace_name(context)
            if "recipient_name" in names:
                recipient_name = self._load_recipient_name(context)
            if "event_date" in names or "event_time" in names:
                event_values = self._load_event_values(context)

        resolved = tuple(
            ResolvedTemplateVariable(
                name=declaration.definition.name,
                value_type=declaration.definition.value_type,
                component=declaration.component,
                position=declaration.position,
                required=declaration.required,
                sensitivity=declaration.definition.sensitivity,
                value=self._resolved_value(
                    declaration.definition,
                    workspace_name=workspace_name,
                    recipient_name=recipient_name,
                    event_values=event_values,
                ),
            )
            for declaration in declarations
        )
        if sum(len(item.value) for item in resolved if isinstance(item.value, str)) > MAX_RESOLVED_TEXT_LENGTH:
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_VALUE_INVALID)
        return ResolvedTemplateVariables(items=resolved, evaluated_at=evaluated_at)

    def _validate_context(self, context: object) -> None:
        if not isinstance(context, DeliveryPreparationContext):
            self._fail(DeliveryTemplateVariableResolutionReason.CONTEXT_INVALID)
        if not self._is_positive_integer(context.workspace_id):
            self._fail(DeliveryTemplateVariableResolutionReason.CONTEXT_INVALID)

    def _validate_evaluated_at(
        self,
        context: DeliveryPreparationContext,
        evaluated_at: object,
    ) -> None:
        if not self._is_utc_datetime(evaluated_at) or not self._is_utc_datetime(context.evaluated_at):
            self._fail(DeliveryTemplateVariableResolutionReason.EVALUATED_AT_INVALID)
        if evaluated_at != context.evaluated_at:
            self._fail(DeliveryTemplateVariableResolutionReason.EVALUATED_AT_MISMATCH)

    def _parse_schema(self, variable_schema: object) -> tuple[_DeclaredVariable, ...]:
        if variable_schema == {}:
            return ()
        if not isinstance(variable_schema, dict) or set(variable_schema) != set(_SCHEMA_COMPONENTS):
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID)

        declarations: list[_DeclaredVariable] = []
        seen_names: set[str] = set()
        for component_name in _SCHEMA_COMPONENTS:
            component_items = variable_schema[component_name]
            if not isinstance(component_items, list):
                self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID)
            if len(declarations) + len(component_items) > MAX_VARIABLES:
                self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID)

            positions: list[int] = []
            for item in component_items:
                declaration = self._parse_schema_item(component_name, item)
                name = declaration.definition.name
                if name in seen_names:
                    self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_DUPLICATE)
                seen_names.add(name)
                positions.append(declaration.position)
                declarations.append(declaration)
            if sorted(positions) != list(range(1, len(component_items) + 1)):
                self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID)

        declarations.sort(key=lambda item: (_SCHEMA_COMPONENTS.index(item.component.value), item.position))
        return tuple(declarations)

    def _parse_schema_item(self, component_name: str, item: object) -> _DeclaredVariable:
        if not isinstance(item, dict) or set(item) != {"name", "type", "required", "position"}:
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID)
        name = item["name"]
        if not isinstance(name, str):
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID)
        if self._is_forbidden_name(name):
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_FORBIDDEN)
        if _VARIABLE_NAME_PATTERN.fullmatch(name) is None:
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID)

        definition = self._definition_for(name)
        if definition is None:
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_UNKNOWN)
        if item["type"] != definition.value_type.value:
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_TYPE_MISMATCH)
        if item["required"] is not True:
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID)
        position = item["position"]
        if not self._is_positive_integer(position):
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID)
        return _DeclaredVariable(
            definition=definition,
            component=DeliveryTemplateVariableComponent(component_name),
            position=position,
            required=True,
        )

    def _load_workspace_name(self, context: DeliveryPreparationContext) -> str:
        row = self.db.execute(
            select(Workspace.name).where(Workspace.id == context.workspace_id)
        ).one_or_none()
        if row is None:
            self._fail(DeliveryTemplateVariableResolutionReason.WORKSPACE_NOT_VISIBLE)
        return self._normalize_string(row.name)

    def _load_recipient_name(self, context: DeliveryPreparationContext) -> str:
        if not self._is_positive_integer(context.contact_id):
            self._fail(DeliveryTemplateVariableResolutionReason.CONTEXT_INVALID)
        row = self.db.execute(
            select(Contact.name).where(
                Contact.id == context.contact_id,
                Contact.workspace_id == context.workspace_id,
            )
        ).one_or_none()
        if row is None:
            self._fail(DeliveryTemplateVariableResolutionReason.CONTACT_NOT_VISIBLE)
        return self._normalize_string(row.name)

    def _load_event_values(self, context: DeliveryPreparationContext) -> tuple[date, time]:
        if not self._is_positive_integer(context.event_id):
            self._fail(DeliveryTemplateVariableResolutionReason.CONTEXT_INVALID)
        row = self.db.execute(
            select(Event.starts_at, Event.timezone).where(
                Event.id == context.event_id,
                Event.workspace_id == context.workspace_id,
            )
        ).one_or_none()
        if row is None:
            self._fail(DeliveryTemplateVariableResolutionReason.EVENT_NOT_VISIBLE)
        return self._local_event_values(row.starts_at, row.timezone)

    def _local_event_values(self, starts_at: object, timezone_name: object) -> tuple[date, time]:
        if not isinstance(starts_at, datetime) or starts_at.tzinfo is None or starts_at.utcoffset() is None:
            self._fail(DeliveryTemplateVariableResolutionReason.EVENT_STARTS_AT_INVALID)
        if timezone_name is None or timezone_name == "":
            self._fail(DeliveryTemplateVariableResolutionReason.EVENT_TIMEZONE_MISSING)
        if not isinstance(timezone_name, str) or timezone_name != timezone_name.strip():
            self._fail(DeliveryTemplateVariableResolutionReason.EVENT_TIMEZONE_INVALID)
        try:
            event_timezone = ZoneInfo(timezone_name)
        except (ZoneInfoNotFoundError, ValueError):
            self._fail(DeliveryTemplateVariableResolutionReason.EVENT_TIMEZONE_INVALID)
        localized = starts_at.astimezone(event_timezone)
        return localized.date(), localized.time().replace(tzinfo=None)

    def _normalize_string(self, value: object) -> str:
        if value is None:
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_VALUE_MISSING)
        if not isinstance(value, str):
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_TYPE_MISMATCH)
        normalized = unicodedata.normalize("NFC", value.strip())
        if (
            not normalized
            or len(normalized) > MAX_RESOLVED_STRING_LENGTH
            or any(self._is_forbidden_character(character) for character in normalized)
        ):
            self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_VALUE_INVALID)
        return normalized

    def _resolved_value(
        self,
        definition: DeliveryTemplateVariableDefinition,
        *,
        workspace_name: str | None,
        recipient_name: str | None,
        event_values: tuple[date, time] | None,
    ) -> str | date | time:
        if definition.source is DeliveryTemplateVariableSource.WORKSPACE_NAME and workspace_name is not None:
            return workspace_name
        if definition.source is DeliveryTemplateVariableSource.CONTACT_NAME and recipient_name is not None:
            return recipient_name
        if definition.source is DeliveryTemplateVariableSource.EVENT_LOCAL_DATE and event_values is not None:
            return event_values[0]
        if definition.source is DeliveryTemplateVariableSource.EVENT_LOCAL_TIME and event_values is not None:
            return event_values[1]
        self._fail(DeliveryTemplateVariableResolutionReason.VARIABLE_VALUE_MISSING)

    def _definition_for(self, name: str) -> DeliveryTemplateVariableDefinition | None:
        for definition in VARIABLE_REGISTRY:
            if definition.name == name:
                return definition
        return None

    def _is_forbidden_name(self, name: str) -> bool:
        return (
            name in _FORBIDDEN_VARIABLE_NAMES
            or "." in name
            or "__" in name
            or name.startswith("contact_")
            or (name.startswith("event_") and name not in {"event_date", "event_time"})
            or (name.startswith("workspace_") and name != "workspace_name")
        )

    def _is_forbidden_character(self, character: str) -> bool:
        category = unicodedata.category(character)
        return (category == "Cc" and character != "\n") or category == "Cf"

    def _is_positive_integer(self, value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    def _is_utc_datetime(self, value: object) -> bool:
        return (
            isinstance(value, datetime)
            and value.tzinfo is not None
            and value.utcoffset() is not None
            and value.utcoffset() == timedelta(0)
        )

    def _fail(self, reason: DeliveryTemplateVariableResolutionReason) -> None:
        raise DeliveryTemplateVariableResolutionError(reason)
