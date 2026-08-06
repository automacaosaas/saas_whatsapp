"""Pure construction of provider-agnostic rendered template components."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json
import re
import unicodedata

from app.services.delivery_template_renderer import (
    DeliveryTemplateVariableComponent,
    MAX_PARAMETER_LINES,
    MAX_PARAMETER_TEXT_LENGTH,
    MAX_RENDERED_TEXT_LENGTH,
    MAX_TEMPLATE_COMPONENTS,
    MAX_TEMPLATE_PARAMETERS,
    RenderedTemplate,
    RenderedTemplateComponent,
    RenderedTemplateParameter,
    SUPPORTED_LANGUAGE,
    SUPPORTED_RENDERING_VERSION,
)


COMPONENTS_CONTRACT_VERSION = "restricted-components-v1"
SUPPORTED_PROVIDERS = frozenset({"meta", "twilio", "sendgrid", "internal", "other"})
_FINGERPRINT_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_COMPONENT_ORDER = {
    DeliveryTemplateVariableComponent.HEADER: 0,
    DeliveryTemplateVariableComponent.BODY: 1,
}


class ProviderTemplateComponentReason(str, Enum):
    RENDERED_TEMPLATE_INVALID = "rendered_template_invalid"
    PROVIDER_IDENTITY_INVALID = "provider_identity_invalid"
    PROVIDER_MISSING = "provider_missing"
    PROVIDER_UNSUPPORTED = "provider_unsupported"
    PROVIDER_TEMPLATE_NAME_MISSING = "provider_template_name_missing"
    PROVIDER_TEMPLATE_ID_MISSING = "provider_template_id_missing"
    LANGUAGE_MISSING = "language_missing"
    LANGUAGE_MISMATCH = "language_mismatch"
    RENDERING_VERSION_MISSING = "rendering_version_missing"
    RENDERING_VERSION_MISMATCH = "rendering_version_mismatch"
    TEMPLATE_VERSION_INVALID = "template_version_invalid"
    TEMPLATE_FINGERPRINT_INVALID = "template_fingerprint_invalid"
    TEMPLATE_FINGERPRINT_MISMATCH = "template_fingerprint_mismatch"
    COMPONENT_TYPE_INVALID = "component_type_invalid"
    COMPONENT_POSITION_INVALID = "component_position_invalid"
    COMPONENT_DUPLICATE = "component_duplicate"
    COMPONENT_ORDER_INVALID = "component_order_invalid"
    COMPONENT_VALUE_MISSING = "component_value_missing"
    COMPONENT_VALUE_INVALID = "component_value_invalid"
    HEADER_NOT_SUPPORTED = "header_not_supported"
    BODY_MISSING = "body_missing"
    BUTTON_NOT_SUPPORTED = "button_not_supported"
    RENDERED_COMPONENTS_TOO_LARGE = "rendered_components_too_large"
    FINGERPRINT_GENERATION_FAILED = "fingerprint_generation_failed"


class ProviderTemplateComponentError(ValueError):
    """Sanitized fail-closed error for expected component build failures."""

    def __init__(self, reason: ProviderTemplateComponentReason) -> None:
        self.reason = reason
        super().__init__(f"Provider template component build failed: {reason.value}.")


@dataclass(frozen=True)
class ProviderTemplateIdentity:
    internal_message_template_id: int = field(repr=False)
    provider: str
    provider_template_name: str = field(repr=False)
    provider_template_id: str = field(repr=False)
    language: str
    template_version: int
    template_content_fingerprint: str = field(repr=False)
    rendering_version: str


@dataclass(frozen=True)
class ProviderTemplateParameter:
    position: int
    parameter_type: str
    value: str = field(repr=False)


@dataclass(frozen=True)
class ProviderTemplateComponent:
    component_type: DeliveryTemplateVariableComponent
    parameters: tuple[ProviderTemplateParameter, ...] = field(repr=False)


@dataclass(frozen=True)
class ProviderTemplateComponents:
    internal_message_template_id: int = field(repr=False)
    provider: str
    provider_template_name: str = field(repr=False)
    provider_template_id: str = field(repr=False)
    language: str
    template_version: int
    template_content_fingerprint: str = field(repr=False)
    rendering_version: str
    components: tuple[ProviderTemplateComponent, ...] = field(repr=False)
    rendered_components_fingerprint: str = field(repr=False)


class ProviderTemplateComponentBuilder:
    """Build immutable logical components without provider or infrastructure access."""

    @classmethod
    def build(
        cls,
        *,
        rendered_template: RenderedTemplate,
        provider_template_identity: ProviderTemplateIdentity,
        language: str,
        rendering_version: str,
    ) -> ProviderTemplateComponents:
        cls._validate_identity(provider_template_identity)
        cls._validate_contract(
            rendered_template=rendered_template,
            identity=provider_template_identity,
            language=language,
            rendering_version=rendering_version,
        )
        components = cls._build_components(rendered_template)
        fingerprint = cls._build_fingerprint(
            identity=provider_template_identity,
            language=language,
            rendering_version=rendering_version,
            components=components,
        )
        return ProviderTemplateComponents(
            internal_message_template_id=provider_template_identity.internal_message_template_id,
            provider=provider_template_identity.provider,
            provider_template_name=provider_template_identity.provider_template_name,
            provider_template_id=provider_template_identity.provider_template_id,
            language=language,
            template_version=provider_template_identity.template_version,
            template_content_fingerprint=provider_template_identity.template_content_fingerprint,
            rendering_version=rendering_version,
            components=components,
            rendered_components_fingerprint=fingerprint,
        )

    @classmethod
    def _validate_identity(cls, identity: object) -> None:
        if not isinstance(identity, ProviderTemplateIdentity):
            cls._fail(ProviderTemplateComponentReason.PROVIDER_IDENTITY_INVALID)
        if not cls._positive_integer(identity.internal_message_template_id):
            cls._fail(ProviderTemplateComponentReason.PROVIDER_IDENTITY_INVALID)
        if identity.provider is None or identity.provider == "":
            cls._fail(ProviderTemplateComponentReason.PROVIDER_MISSING)
        if not isinstance(identity.provider, str) or identity.provider not in SUPPORTED_PROVIDERS:
            cls._fail(ProviderTemplateComponentReason.PROVIDER_UNSUPPORTED)
        cls._validate_required_identity_text(
            identity.provider_template_name,
            reason=ProviderTemplateComponentReason.PROVIDER_TEMPLATE_NAME_MISSING,
        )
        cls._validate_required_identity_text(
            identity.provider_template_id,
            reason=ProviderTemplateComponentReason.PROVIDER_TEMPLATE_ID_MISSING,
        )
        if not cls._positive_integer(identity.template_version):
            cls._fail(ProviderTemplateComponentReason.TEMPLATE_VERSION_INVALID)
        if (
            not isinstance(identity.template_content_fingerprint, str)
            or _FINGERPRINT_PATTERN.fullmatch(identity.template_content_fingerprint) is None
        ):
            cls._fail(ProviderTemplateComponentReason.TEMPLATE_FINGERPRINT_INVALID)

    @classmethod
    def _validate_contract(
        cls,
        *,
        rendered_template: object,
        identity: ProviderTemplateIdentity,
        language: object,
        rendering_version: object,
    ) -> None:
        if not isinstance(rendered_template, RenderedTemplate):
            cls._fail(ProviderTemplateComponentReason.RENDERED_TEMPLATE_INVALID)
        if language is None or language == "" or identity.language is None or identity.language == "":
            cls._fail(ProviderTemplateComponentReason.LANGUAGE_MISSING)
        if (
            not isinstance(language, str)
            or not isinstance(identity.language, str)
            or not isinstance(rendered_template.language, str)
            or language != SUPPORTED_LANGUAGE
            or identity.language != language
            or rendered_template.language != language
        ):
            cls._fail(ProviderTemplateComponentReason.LANGUAGE_MISMATCH)
        if (
            rendering_version is None
            or rendering_version == ""
            or identity.rendering_version is None
            or identity.rendering_version == ""
        ):
            cls._fail(ProviderTemplateComponentReason.RENDERING_VERSION_MISSING)
        if (
            not isinstance(rendering_version, str)
            or not isinstance(identity.rendering_version, str)
            or not isinstance(rendered_template.rendering_version, str)
            or rendering_version != SUPPORTED_RENDERING_VERSION
            or identity.rendering_version != rendering_version
            or rendered_template.rendering_version != rendering_version
        ):
            cls._fail(ProviderTemplateComponentReason.RENDERING_VERSION_MISMATCH)
        if (
            not isinstance(rendered_template.template_content_fingerprint, str)
            or _FINGERPRINT_PATTERN.fullmatch(rendered_template.template_content_fingerprint) is None
        ):
            cls._fail(ProviderTemplateComponentReason.TEMPLATE_FINGERPRINT_INVALID)
        if rendered_template.template_content_fingerprint != identity.template_content_fingerprint:
            cls._fail(ProviderTemplateComponentReason.TEMPLATE_FINGERPRINT_MISMATCH)

    @classmethod
    def _build_components(
        cls,
        rendered_template: RenderedTemplate,
    ) -> tuple[ProviderTemplateComponent, ...]:
        if not isinstance(rendered_template.components, tuple):
            cls._fail(ProviderTemplateComponentReason.RENDERED_TEMPLATE_INVALID)
        if len(rendered_template.components) > MAX_TEMPLATE_COMPONENTS:
            cls._fail(ProviderTemplateComponentReason.RENDERED_COMPONENTS_TOO_LARGE)

        seen_components: set[DeliveryTemplateVariableComponent] = set()
        built_components: list[ProviderTemplateComponent] = []
        total_parameters = 0
        total_text_length = 0
        prior_order = -1
        for rendered_component in rendered_template.components:
            if not isinstance(rendered_component, RenderedTemplateComponent):
                cls._fail(ProviderTemplateComponentReason.RENDERED_TEMPLATE_INVALID)
            component_type = rendered_component.component
            if not isinstance(component_type, DeliveryTemplateVariableComponent):
                cls._fail(ProviderTemplateComponentReason.COMPONENT_TYPE_INVALID)
            if component_type is DeliveryTemplateVariableComponent.BUTTONS:
                cls._fail(ProviderTemplateComponentReason.BUTTON_NOT_SUPPORTED)
            if component_type not in _COMPONENT_ORDER:
                cls._fail(ProviderTemplateComponentReason.COMPONENT_TYPE_INVALID)
            if component_type in seen_components:
                cls._fail(ProviderTemplateComponentReason.COMPONENT_DUPLICATE)
            component_order = _COMPONENT_ORDER[component_type]
            if component_order <= prior_order:
                cls._fail(ProviderTemplateComponentReason.COMPONENT_ORDER_INVALID)
            prior_order = component_order
            seen_components.add(component_type)
            if not isinstance(rendered_component.parameters, tuple):
                cls._fail(ProviderTemplateComponentReason.RENDERED_TEMPLATE_INVALID)
            if not rendered_component.parameters:
                reason = (
                    ProviderTemplateComponentReason.HEADER_NOT_SUPPORTED
                    if component_type is DeliveryTemplateVariableComponent.HEADER
                    else ProviderTemplateComponentReason.COMPONENT_VALUE_MISSING
                )
                cls._fail(reason)

            built_parameters: list[ProviderTemplateParameter] = []
            expected_position = 1
            seen_positions: set[int] = set()
            for rendered_parameter in rendered_component.parameters:
                if not isinstance(rendered_parameter, RenderedTemplateParameter):
                    cls._fail(ProviderTemplateComponentReason.RENDERED_TEMPLATE_INVALID)
                if rendered_parameter.position in seen_positions:
                    cls._fail(ProviderTemplateComponentReason.COMPONENT_DUPLICATE)
                if rendered_parameter.position != expected_position:
                    cls._fail(ProviderTemplateComponentReason.COMPONENT_POSITION_INVALID)
                seen_positions.add(rendered_parameter.position)
                expected_position += 1
                if rendered_parameter.value_type != "text":
                    cls._fail(ProviderTemplateComponentReason.COMPONENT_TYPE_INVALID)
                value = rendered_parameter.value
                cls._validate_component_value(value)
                total_parameters += 1
                total_text_length += len(value)
                if total_parameters > MAX_TEMPLATE_PARAMETERS or total_text_length > MAX_RENDERED_TEXT_LENGTH:
                    cls._fail(ProviderTemplateComponentReason.RENDERED_COMPONENTS_TOO_LARGE)
                built_parameters.append(
                    ProviderTemplateParameter(
                        position=rendered_parameter.position,
                        parameter_type="text",
                        value=value,
                    )
                )
            built_components.append(
                ProviderTemplateComponent(
                    component_type=component_type,
                    parameters=tuple(built_parameters),
                )
            )

        if DeliveryTemplateVariableComponent.BODY not in seen_components:
            cls._fail(ProviderTemplateComponentReason.BODY_MISSING)
        return tuple(built_components)

    @classmethod
    def _validate_component_value(cls, value: object) -> None:
        if not isinstance(value, str) or value == "" or not value.strip():
            cls._fail(ProviderTemplateComponentReason.COMPONENT_VALUE_MISSING)
        if not unicodedata.is_normalized("NFC", value):
            cls._fail(ProviderTemplateComponentReason.COMPONENT_VALUE_INVALID)
        for character in value:
            category = unicodedata.category(character)
            if category in {"Cs", "Cf"} or (category == "Cc" and character != "\n"):
                cls._fail(ProviderTemplateComponentReason.COMPONENT_VALUE_INVALID)
        if len(value) > MAX_PARAMETER_TEXT_LENGTH or value.count("\n") + 1 > MAX_PARAMETER_LINES:
            cls._fail(ProviderTemplateComponentReason.RENDERED_COMPONENTS_TOO_LARGE)

    @classmethod
    def _build_fingerprint(
        cls,
        *,
        identity: ProviderTemplateIdentity,
        language: str,
        rendering_version: str,
        components: tuple[ProviderTemplateComponent, ...],
    ) -> str:
        canonical_material = {
            "components": [
                {
                    "component_type": component.component_type.value,
                    "parameters": [
                        {
                            "parameter_type": parameter.parameter_type,
                            "position": parameter.position,
                            "value": parameter.value,
                        }
                        for parameter in component.parameters
                    ],
                }
                for component in components
            ],
            "components_contract_version": COMPONENTS_CONTRACT_VERSION,
            "language": language,
            "provider": identity.provider,
            "provider_template_id": identity.provider_template_id,
            "provider_template_name": identity.provider_template_name,
            "rendering_version": rendering_version,
            "template_content_fingerprint": identity.template_content_fingerprint,
            "template_version": identity.template_version,
        }
        try:
            canonical_json = json.dumps(
                canonical_material,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
            return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()
        except (TypeError, ValueError, UnicodeEncodeError):
            cls._fail(ProviderTemplateComponentReason.FINGERPRINT_GENERATION_FAILED)

    @classmethod
    def _validate_required_identity_text(
        cls,
        value: object,
        *,
        reason: ProviderTemplateComponentReason,
    ) -> None:
        if not isinstance(value, str) or value == "" or not value.strip() or len(value) > 255:
            cls._fail(reason)
        if value != unicodedata.normalize("NFC", value):
            cls._fail(reason)
        for character in value:
            category = unicodedata.category(character)
            if category in {"Cs", "Cf"} or category == "Cc":
                cls._fail(reason)

    @staticmethod
    def _positive_integer(value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    @staticmethod
    def _fail(reason: ProviderTemplateComponentReason) -> None:
        raise ProviderTemplateComponentError(reason)
