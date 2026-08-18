"""Explicit integration of variable resolution, rendering, and components."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from enum import Enum

from app.services.delivery_preparation_service import DeliveryPreparationContext
from app.services.delivery_template_renderer import (
    DeliveryTemplateDefinition,
    DeliveryTemplateRenderer,
    TemplateComponentDefinition,
    TemplateParameterDefinition,
)
from app.services.delivery_template_variable_resolver import (
    DeliveryTemplateVariableComponent,
    DeliveryTemplateVariableResolver,
)
from app.services.provider_template_component_builder import (
    ProviderTemplateComponentBuilder,
    ProviderTemplateComponents,
    ProviderTemplateIdentity,
)


class DeliveryTemplateRenderingPipelineReason(str, Enum):
    CONTEXT_INVALID = "context_invalid"
    TEMPLATE_DEFINITION_INVALID = "template_definition_invalid"
    TEMPLATE_BINDING_INCOMPLETE = "template_binding_incomplete"


class DeliveryTemplateRenderingPipelineError(ValueError):
    """Sanitized fail-closed error for integration contract failures."""

    def __init__(self, reason: DeliveryTemplateRenderingPipelineReason) -> None:
        self.reason = reason
        super().__init__(f"Delivery template rendering pipeline failed: {reason.value}.")


class DeliveryTemplateRenderingPipeline:
    """Compose the three rendering stages without transactions or providers."""

    def __init__(
        self,
        *,
        variable_resolver: DeliveryTemplateVariableResolver,
        renderer: DeliveryTemplateRenderer,
        component_builder: ProviderTemplateComponentBuilder,
    ) -> None:
        if not callable(getattr(variable_resolver, "resolve", None)):
            raise ValueError("A delivery template variable resolver is required.")
        if not callable(getattr(renderer, "render", None)):
            raise ValueError("A delivery template renderer is required.")
        if not callable(getattr(component_builder, "build", None)):
            raise ValueError("A provider template component builder is required.")
        self._variable_resolver = variable_resolver
        self._renderer = renderer
        self._component_builder = component_builder

    def build(
        self,
        *,
        context: DeliveryPreparationContext,
        evaluated_at: datetime,
    ) -> ProviderTemplateComponents:
        if not isinstance(context, DeliveryPreparationContext):
            self._fail(DeliveryTemplateRenderingPipelineReason.CONTEXT_INVALID)
        definition = self._definition(context)
        variable_schema = self._thaw_mapping(context.template_variable_schema)
        resolved_variables = self._variable_resolver.resolve(
            context=context,
            variable_schema=variable_schema,
            evaluated_at=evaluated_at,
        )
        rendered_template = self._renderer.render(
            template_definition=definition,
            resolved_variables=resolved_variables,
            language=context.template_language,
            rendering_version=context.rendering_version,
        )
        return self._component_builder.build(
            rendered_template=rendered_template,
            provider_template_identity=ProviderTemplateIdentity(
                internal_message_template_id=context.message_template_id,
                provider=context.template_provider,
                provider_template_name=context.provider_template_name,
                provider_template_id=context.provider_template_id,
                language=context.template_language,
                template_version=context.template_version,
                template_content_fingerprint=context.template_content_fingerprint,
                rendering_version=context.rendering_version,
            ),
            language=context.template_language,
            rendering_version=context.rendering_version,
        )

    def _definition(self, context: DeliveryPreparationContext) -> DeliveryTemplateDefinition:
        if (
            not isinstance(context.template_component_definitions, tuple)
            or not isinstance(context.template_variable_schema, Mapping)
            or not isinstance(context.message_template_id, int)
            or not isinstance(context.provider_template_name, str)
            or not isinstance(context.provider_template_id, str)
            or not isinstance(context.rendering_version, str)
            or not isinstance(context.template_content_fingerprint, str)
        ):
            self._fail(DeliveryTemplateRenderingPipelineReason.TEMPLATE_BINDING_INCOMPLETE)

        components: list[TemplateComponentDefinition] = []
        for raw_component in context.template_component_definitions:
            if not isinstance(raw_component, Mapping) or set(raw_component) != {"type", "parameters"}:
                self._fail(DeliveryTemplateRenderingPipelineReason.TEMPLATE_DEFINITION_INVALID)
            try:
                component_type = DeliveryTemplateVariableComponent(raw_component["type"])
            except (TypeError, ValueError):
                self._fail(DeliveryTemplateRenderingPipelineReason.TEMPLATE_DEFINITION_INVALID)
            raw_parameters = raw_component["parameters"]
            if not isinstance(raw_parameters, tuple):
                self._fail(DeliveryTemplateRenderingPipelineReason.TEMPLATE_DEFINITION_INVALID)
            parameters: list[TemplateParameterDefinition] = []
            for raw_parameter in raw_parameters:
                if not isinstance(raw_parameter, Mapping) or set(raw_parameter) != {
                    "position",
                    "value_template",
                }:
                    self._fail(DeliveryTemplateRenderingPipelineReason.TEMPLATE_DEFINITION_INVALID)
                parameters.append(
                    TemplateParameterDefinition(
                        position=raw_parameter["position"],
                        value_template=raw_parameter["value_template"],
                    )
                )
            components.append(
                TemplateComponentDefinition(
                    component=component_type,
                    parameters=tuple(parameters),
                )
            )
        return DeliveryTemplateDefinition(
            language=context.template_language,
            rendering_version=context.rendering_version,
            content_fingerprint=context.template_content_fingerprint,
            components=tuple(components),
        )

    @classmethod
    def _thaw_mapping(cls, value: object) -> dict[str, object]:
        if not isinstance(value, Mapping):
            cls._fail(DeliveryTemplateRenderingPipelineReason.TEMPLATE_BINDING_INCOMPLETE)
        return {str(key): cls._thaw_value(item) for key, item in value.items()}

    @classmethod
    def _thaw_value(cls, value: object) -> object:
        if isinstance(value, Mapping):
            return {str(key): cls._thaw_value(item) for key, item in value.items()}
        if isinstance(value, tuple):
            return [cls._thaw_value(item) for item in value]
        return value

    @staticmethod
    def _fail(reason: DeliveryTemplateRenderingPipelineReason) -> None:
        raise DeliveryTemplateRenderingPipelineError(reason)
