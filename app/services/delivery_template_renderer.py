"""Pure rendering of restricted provider-agnostic template parameters."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, time
from enum import Enum
import re
import unicodedata

from app.services.delivery_template_variable_resolver import (
    DeliveryTemplateVariableComponent,
    DeliveryTemplateVariableType,
    ResolvedTemplateVariable,
    ResolvedTemplateVariables,
    VARIABLE_REGISTRY,
)


SUPPORTED_LANGUAGE = "pt_BR"
SUPPORTED_RENDERING_VERSION = "restricted-components-v1"
MAX_TEMPLATE_VARIABLES = 32
MAX_TEMPLATE_COMPONENTS = 16
MAX_TEMPLATE_PARAMETERS = 32
MAX_PARAMETER_TEXT_LENGTH = 1024
MAX_RENDERED_TEXT_LENGTH = 4096
MAX_PARAMETER_LINES = 20
MAX_STRING_VALUE_LENGTH = 256
_COMPONENT_ORDER = {
    DeliveryTemplateVariableComponent.HEADER: 0,
    DeliveryTemplateVariableComponent.BODY: 1,
    DeliveryTemplateVariableComponent.BUTTONS: 2,
}
_VARIABLE_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_FINGERPRINT_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_REGISTRY_TYPES = {definition.name: definition.value_type for definition in VARIABLE_REGISTRY}


class DeliveryTemplateRenderingReason(str, Enum):
    TEMPLATE_DEFINITION_INVALID = "template_definition_invalid"
    PLACEHOLDER_MALFORMED = "placeholder_malformed"
    PLACEHOLDER_EMPTY = "placeholder_empty"
    PLACEHOLDER_UNKNOWN = "placeholder_unknown"
    VARIABLE_MISSING = "variable_missing"
    VARIABLE_EXTRA = "variable_extra"
    VARIABLE_DUPLICATE = "variable_duplicate"
    VARIABLE_TYPE_INVALID = "variable_type_invalid"
    VARIABLE_VALUE_INVALID = "variable_value_invalid"
    LANGUAGE_MISSING = "language_missing"
    LANGUAGE_UNSUPPORTED = "language_unsupported"
    RENDERING_VERSION_MISSING = "rendering_version_missing"
    RENDERING_VERSION_UNSUPPORTED = "rendering_version_unsupported"
    RENDERED_CONTENT_EMPTY = "rendered_content_empty"
    RENDERED_CONTENT_TOO_LONG = "rendered_content_too_long"
    UNICODE_INVALID = "unicode_invalid"
    CONTROL_CHARACTER_FORBIDDEN = "control_character_forbidden"
    FINGERPRINT_CONTRACT_INVALID = "fingerprint_contract_invalid"


class DeliveryTemplateRenderingError(ValueError):
    """Sanitized fail-closed error for expected rendering failures."""

    def __init__(self, reason: DeliveryTemplateRenderingReason) -> None:
        self.reason = reason
        super().__init__(f"Delivery template rendering failed: {reason.value}.")


@dataclass(frozen=True)
class TemplateParameterDefinition:
    position: int
    value_template: str = field(repr=False)


@dataclass(frozen=True)
class TemplateComponentDefinition:
    component: DeliveryTemplateVariableComponent
    parameters: tuple[TemplateParameterDefinition, ...] = field(repr=False)


@dataclass(frozen=True)
class DeliveryTemplateDefinition:
    language: str
    rendering_version: str
    content_fingerprint: str = field(repr=False)
    components: tuple[TemplateComponentDefinition, ...] = field(repr=False)


@dataclass(frozen=True)
class RenderedTemplateParameter:
    position: int
    value_type: str
    value: str = field(repr=False)


@dataclass(frozen=True)
class RenderedTemplateComponent:
    component: DeliveryTemplateVariableComponent
    parameters: tuple[RenderedTemplateParameter, ...] = field(repr=False)


@dataclass(frozen=True)
class RenderedTemplate:
    language: str
    rendering_version: str
    template_content_fingerprint: str = field(repr=False)
    components: tuple[RenderedTemplateComponent, ...] = field(repr=False)


class DeliveryTemplateRenderer:
    """Render one strict logical template without infrastructure dependencies."""

    @classmethod
    def render(
        cls,
        *,
        template_definition: DeliveryTemplateDefinition,
        resolved_variables: ResolvedTemplateVariables,
        language: str,
        rendering_version: str,
    ) -> RenderedTemplate:
        cls._validate_language(template_definition, language)
        cls._validate_rendering_version(template_definition, rendering_version)
        cls._validate_fingerprint(template_definition)
        components = cls._validate_definition(template_definition)
        variables = cls._validate_variables(resolved_variables)

        used_names: set[str] = set()
        rendered_components: list[RenderedTemplateComponent] = []
        rendered_text_length = 0
        for component, parameters in components:
            rendered_parameters: list[RenderedTemplateParameter] = []
            for position, value_template in parameters:
                rendered_value, parameter_names = cls._render_parameter(
                    value_template=value_template,
                    component=component,
                    position=position,
                    variables=variables,
                )
                used_names.update(parameter_names)
                rendered_text_length += len(rendered_value)
                if rendered_text_length > MAX_RENDERED_TEXT_LENGTH:
                    cls._fail(DeliveryTemplateRenderingReason.RENDERED_CONTENT_TOO_LONG)
                rendered_parameters.append(
                    RenderedTemplateParameter(
                        position=position,
                        value_type="text",
                        value=rendered_value,
                    )
                )
            rendered_components.append(
                RenderedTemplateComponent(
                    component=component,
                    parameters=tuple(rendered_parameters),
                )
            )

        extra_names = set(variables) - used_names
        if extra_names:
            cls._fail(DeliveryTemplateRenderingReason.VARIABLE_EXTRA)
        return RenderedTemplate(
            language=language,
            rendering_version=rendering_version,
            template_content_fingerprint=template_definition.content_fingerprint,
            components=tuple(rendered_components),
        )

    @classmethod
    def _validate_language(cls, definition: object, language: object) -> None:
        if not isinstance(definition, DeliveryTemplateDefinition):
            cls._fail(DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID)
        if language is None or language == "" or definition.language is None or definition.language == "":
            cls._fail(DeliveryTemplateRenderingReason.LANGUAGE_MISSING)
        if (
            not isinstance(language, str)
            or not isinstance(definition.language, str)
            or language != SUPPORTED_LANGUAGE
            or definition.language != language
        ):
            cls._fail(DeliveryTemplateRenderingReason.LANGUAGE_UNSUPPORTED)

    @classmethod
    def _validate_rendering_version(cls, definition: DeliveryTemplateDefinition, version: object) -> None:
        if (
            version is None
            or version == ""
            or definition.rendering_version is None
            or definition.rendering_version == ""
        ):
            cls._fail(DeliveryTemplateRenderingReason.RENDERING_VERSION_MISSING)
        if (
            not isinstance(version, str)
            or not isinstance(definition.rendering_version, str)
            or version != SUPPORTED_RENDERING_VERSION
            or definition.rendering_version != version
        ):
            cls._fail(DeliveryTemplateRenderingReason.RENDERING_VERSION_UNSUPPORTED)

    @classmethod
    def _validate_fingerprint(cls, definition: DeliveryTemplateDefinition) -> None:
        if (
            not isinstance(definition.content_fingerprint, str)
            or _FINGERPRINT_PATTERN.fullmatch(definition.content_fingerprint) is None
        ):
            cls._fail(DeliveryTemplateRenderingReason.FINGERPRINT_CONTRACT_INVALID)

    @classmethod
    def _validate_definition(
        cls,
        definition: DeliveryTemplateDefinition,
    ) -> tuple[
        tuple[
            DeliveryTemplateVariableComponent,
            tuple[tuple[int, str], ...],
        ],
        ...,
    ]:
        if not isinstance(definition.components, tuple):
            cls._fail(DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID)
        if len(definition.components) > MAX_TEMPLATE_COMPONENTS:
            cls._fail(DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID)

        seen_components: set[DeliveryTemplateVariableComponent] = set()
        parameter_count = 0
        validated = []
        for component_definition in definition.components:
            if not isinstance(component_definition, TemplateComponentDefinition):
                cls._fail(DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID)
            component = component_definition.component
            if (
                not isinstance(component, DeliveryTemplateVariableComponent)
                or component is DeliveryTemplateVariableComponent.BUTTONS
                or component in seen_components
                or not isinstance(component_definition.parameters, tuple)
                or not component_definition.parameters
            ):
                cls._fail(DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID)
            seen_components.add(component)
            parameter_count += len(component_definition.parameters)
            if parameter_count > MAX_TEMPLATE_PARAMETERS:
                cls._fail(DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID)

            parameters: list[tuple[int, str]] = []
            positions: list[int] = []
            for parameter in component_definition.parameters:
                if not isinstance(parameter, TemplateParameterDefinition):
                    cls._fail(DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID)
                if not cls._positive_integer(parameter.position):
                    cls._fail(DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID)
                value_template = cls._normalize_text(parameter.value_template)
                if len(value_template) > MAX_PARAMETER_TEXT_LENGTH:
                    cls._fail(DeliveryTemplateRenderingReason.RENDERED_CONTENT_TOO_LONG)
                cls._validate_line_count(value_template)
                positions.append(parameter.position)
                parameters.append((parameter.position, value_template))
            if sorted(positions) != list(range(1, len(parameters) + 1)):
                cls._fail(DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID)
            validated.append((component, tuple(sorted(parameters))))

        validated.sort(key=lambda item: _COMPONENT_ORDER[item[0]])
        return tuple(validated)

    @classmethod
    def _validate_variables(
        cls,
        resolved: object,
    ) -> dict[str, tuple[ResolvedTemplateVariable, str]]:
        if not isinstance(resolved, ResolvedTemplateVariables) or not isinstance(resolved.items, tuple):
            cls._fail(DeliveryTemplateRenderingReason.VARIABLE_VALUE_INVALID)
        if len(resolved.items) > MAX_TEMPLATE_VARIABLES:
            cls._fail(DeliveryTemplateRenderingReason.VARIABLE_EXTRA)

        expected_order = sorted(
            resolved.items,
            key=lambda item: (
                _COMPONENT_ORDER[item.component]
                if isinstance(item, ResolvedTemplateVariable)
                and isinstance(item.component, DeliveryTemplateVariableComponent)
                else MAX_TEMPLATE_COMPONENTS,
                item.position if isinstance(item, ResolvedTemplateVariable) else 0,
            ),
        )
        if list(resolved.items) != expected_order:
            cls._fail(DeliveryTemplateRenderingReason.VARIABLE_VALUE_INVALID)

        variables: dict[str, tuple[ResolvedTemplateVariable, str]] = {}
        for item in resolved.items:
            if (
                not isinstance(item, ResolvedTemplateVariable)
                or not isinstance(item.name, str)
                or _VARIABLE_NAME_PATTERN.fullmatch(item.name) is None
                or not isinstance(item.value_type, DeliveryTemplateVariableType)
                or not isinstance(item.component, DeliveryTemplateVariableComponent)
                or item.component is DeliveryTemplateVariableComponent.BUTTONS
                or not cls._positive_integer(item.position)
                or item.required is not True
            ):
                cls._fail(DeliveryTemplateRenderingReason.VARIABLE_VALUE_INVALID)
            if item.name in variables:
                cls._fail(DeliveryTemplateRenderingReason.VARIABLE_DUPLICATE)
            expected_type = _REGISTRY_TYPES.get(item.name)
            if expected_type is None:
                cls._fail(DeliveryTemplateRenderingReason.VARIABLE_EXTRA)
            if item.value_type is not expected_type:
                cls._fail(DeliveryTemplateRenderingReason.VARIABLE_TYPE_INVALID)
            variables[item.name] = (item, cls._format_value(item))
        return variables

    @classmethod
    def _format_value(cls, item: ResolvedTemplateVariable) -> str:
        value = item.value
        if item.value_type is DeliveryTemplateVariableType.STRING:
            if type(value) is not str:
                cls._fail(DeliveryTemplateRenderingReason.VARIABLE_TYPE_INVALID)
            normalized = cls._normalize_text(value)
            if normalized != normalized.strip() or len(normalized) > MAX_STRING_VALUE_LENGTH:
                cls._fail(DeliveryTemplateRenderingReason.VARIABLE_VALUE_INVALID)
            return normalized
        if item.value_type is DeliveryTemplateVariableType.DATE:
            if type(value) is not date:
                cls._fail(DeliveryTemplateRenderingReason.VARIABLE_TYPE_INVALID)
            return f"{value.day:02d}/{value.month:02d}/{value.year:04d}"
        if item.value_type is DeliveryTemplateVariableType.TIME:
            if type(value) is not time or value.tzinfo is not None:
                cls._fail(DeliveryTemplateRenderingReason.VARIABLE_TYPE_INVALID)
            return f"{value.hour:02d}:{value.minute:02d}"
        cls._fail(DeliveryTemplateRenderingReason.VARIABLE_TYPE_INVALID)

    @classmethod
    def _render_parameter(
        cls,
        *,
        value_template: str,
        component: DeliveryTemplateVariableComponent,
        position: int,
        variables: dict[str, tuple[ResolvedTemplateVariable, str]],
    ) -> tuple[str, frozenset[str]]:
        output: list[str] = []
        used_names: set[str] = set()
        cursor = 0
        while cursor < len(value_template):
            if value_template.startswith("{{", cursor):
                end = value_template.find("}}", cursor + 2)
                if end < 0:
                    cls._fail(DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED)
                name = value_template[cursor + 2 : end]
                if name == "":
                    cls._fail(DeliveryTemplateRenderingReason.PLACEHOLDER_EMPTY)
                if "{" in name or "}" in name or _VARIABLE_NAME_PATTERN.fullmatch(name) is None:
                    cls._fail(DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED)
                variable = variables.get(name)
                if variable is None:
                    reason = (
                        DeliveryTemplateRenderingReason.VARIABLE_MISSING
                        if name in _REGISTRY_TYPES
                        else DeliveryTemplateRenderingReason.PLACEHOLDER_UNKNOWN
                    )
                    cls._fail(reason)
                item, formatted_value = variable
                if item.component is not component or item.position != position:
                    cls._fail(DeliveryTemplateRenderingReason.VARIABLE_EXTRA)
                output.append(formatted_value)
                used_names.add(name)
                cursor = end + 2
                continue
            character = value_template[cursor]
            if character in "{}":
                cls._fail(DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED)
            output.append(character)
            cursor += 1

        rendered = unicodedata.normalize("NFC", "".join(output))
        cls._validate_unicode(rendered)
        if not rendered or not rendered.strip():
            cls._fail(DeliveryTemplateRenderingReason.RENDERED_CONTENT_EMPTY)
        if len(rendered) > MAX_PARAMETER_TEXT_LENGTH:
            cls._fail(DeliveryTemplateRenderingReason.RENDERED_CONTENT_TOO_LONG)
        cls._validate_line_count(rendered)
        return rendered, frozenset(used_names)

    @classmethod
    def _normalize_text(cls, value: object) -> str:
        if not isinstance(value, str):
            cls._fail(DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID)
        cls._validate_unicode(value)
        return unicodedata.normalize("NFC", value)

    @classmethod
    def _validate_unicode(cls, value: str) -> None:
        for character in value:
            category = unicodedata.category(character)
            if category == "Cs":
                cls._fail(DeliveryTemplateRenderingReason.UNICODE_INVALID)
            if (category == "Cc" and character != "\n") or category == "Cf":
                cls._fail(DeliveryTemplateRenderingReason.CONTROL_CHARACTER_FORBIDDEN)

    @classmethod
    def _validate_line_count(cls, value: str) -> None:
        if value.count("\n") + 1 > MAX_PARAMETER_LINES:
            cls._fail(DeliveryTemplateRenderingReason.RENDERED_CONTENT_TOO_LONG)

    @staticmethod
    def _positive_integer(value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    @staticmethod
    def _fail(reason: DeliveryTemplateRenderingReason) -> None:
        raise DeliveryTemplateRenderingError(reason)
