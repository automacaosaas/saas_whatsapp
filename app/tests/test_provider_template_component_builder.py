from dataclasses import FrozenInstanceError, fields, replace
import ast
import hashlib
import json
import logging
from pathlib import Path

import pytest

from app.services.delivery_template_renderer import (
    DeliveryTemplateVariableComponent,
    MAX_PARAMETER_LINES,
    MAX_PARAMETER_TEXT_LENGTH,
    MAX_RENDERED_TEXT_LENGTH,
    RenderedTemplate,
    RenderedTemplateComponent,
    RenderedTemplateParameter,
    SUPPORTED_LANGUAGE,
    SUPPORTED_RENDERING_VERSION,
)
from app.services.provider_template_component_builder import (
    COMPONENTS_CONTRACT_VERSION,
    ProviderTemplateComponent,
    ProviderTemplateComponentBuilder,
    ProviderTemplateComponentError,
    ProviderTemplateComponentReason,
    ProviderTemplateComponents,
    ProviderTemplateIdentity,
    ProviderTemplateParameter,
    SUPPORTED_PROVIDERS,
)


TEMPLATE_FINGERPRINT = "a" * 64
PII_CANARY = "Maria 👩🏽"
TEMPLATE_NAME_CANARY = "appointment_private"
TEMPLATE_ID_CANARY = "provider-secret-template-id"


def parameter(position=1, value="Olá, Maria", value_type="text"):
    return RenderedTemplateParameter(position=position, value_type=value_type, value=value)


def component(component_type=DeliveryTemplateVariableComponent.BODY, *parameters):
    if not parameters:
        parameters = (parameter(),)
    return RenderedTemplateComponent(component=component_type, parameters=tuple(parameters))


def rendered(*components, language=SUPPORTED_LANGUAGE, version=SUPPORTED_RENDERING_VERSION, fingerprint=TEMPLATE_FINGERPRINT):
    if not components:
        components = (component(),)
    return RenderedTemplate(
        language=language,
        rendering_version=version,
        template_content_fingerprint=fingerprint,
        components=tuple(components),
    )


def identity(**changes):
    values = {
        "internal_message_template_id": 17,
        "provider": "meta",
        "provider_template_name": TEMPLATE_NAME_CANARY,
        "provider_template_id": TEMPLATE_ID_CANARY,
        "language": SUPPORTED_LANGUAGE,
        "template_version": 3,
        "template_content_fingerprint": TEMPLATE_FINGERPRINT,
        "rendering_version": SUPPORTED_RENDERING_VERSION,
    }
    values.update(changes)
    return ProviderTemplateIdentity(**values)


def build(template=None, provider_identity=None, *, language=SUPPORTED_LANGUAGE, version=SUPPORTED_RENDERING_VERSION):
    return ProviderTemplateComponentBuilder.build(
        rendered_template=template or rendered(),
        provider_template_identity=provider_identity or identity(),
        language=language,
        rendering_version=version,
    )


def assert_reason(error, reason, *canaries):
    assert error.value.reason is reason
    assert error.value.args == (f"Provider template component build failed: {reason.value}.",)
    rendered_error = repr(error.value)
    for canary in canaries:
        assert canary not in rendered_error


def test_builds_body_only_components_as_frozen_typed_tuples():
    result = build(rendered(component(DeliveryTemplateVariableComponent.BODY, parameter(value=PII_CANARY))))

    assert result == ProviderTemplateComponents(
        internal_message_template_id=17,
        provider="meta",
        provider_template_name=TEMPLATE_NAME_CANARY,
        provider_template_id=TEMPLATE_ID_CANARY,
        language=SUPPORTED_LANGUAGE,
        template_version=3,
        template_content_fingerprint=TEMPLATE_FINGERPRINT,
        rendering_version=SUPPORTED_RENDERING_VERSION,
        components=(
            ProviderTemplateComponent(
                component_type=DeliveryTemplateVariableComponent.BODY,
                parameters=(ProviderTemplateParameter(position=1, parameter_type="text", value=PII_CANARY),),
            ),
        ),
        rendered_components_fingerprint=result.rendered_components_fingerprint,
    )
    assert isinstance(result.components, tuple)
    assert isinstance(result.components[0].parameters, tuple)
    with pytest.raises(FrozenInstanceError):
        result.provider = "other"


def test_preserves_canonical_header_body_and_parameter_order_without_rerendering():
    template = rendered(
        component(DeliveryTemplateVariableComponent.HEADER, parameter(value="Clínica 🏥")),
        component(
            DeliveryTemplateVariableComponent.BODY,
            parameter(1, "09/08/2026"),
            parameter(2, "07:05"),
        ),
    )

    result = build(template)

    assert tuple(item.component_type for item in result.components) == (
        DeliveryTemplateVariableComponent.HEADER,
        DeliveryTemplateVariableComponent.BODY,
    )
    assert tuple(item.value for item in result.components[1].parameters) == ("09/08/2026", "07:05")


@pytest.mark.parametrize("provider", sorted(SUPPORTED_PROVIDERS))
def test_accepts_only_structurally_supported_providers(provider):
    assert build(provider_identity=identity(provider=provider)).provider == provider


@pytest.mark.parametrize("provider", [None, ""])
def test_missing_provider_fails_closed(provider):
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(provider_identity=identity(provider=provider))
    assert_reason(error, ProviderTemplateComponentReason.PROVIDER_MISSING)


@pytest.mark.parametrize("provider", ["META", "unknown", 1])
def test_unknown_or_malformed_provider_fails_closed(provider):
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(provider_identity=identity(provider=provider))
    assert_reason(error, ProviderTemplateComponentReason.PROVIDER_UNSUPPORTED)


@pytest.mark.parametrize(
    ("field_name", "reason"),
    [
        ("provider_template_name", ProviderTemplateComponentReason.PROVIDER_TEMPLATE_NAME_MISSING),
        ("provider_template_id", ProviderTemplateComponentReason.PROVIDER_TEMPLATE_ID_MISSING),
    ],
)
@pytest.mark.parametrize("value", [None, "", "   ", "x" * 256, "e\u0301"])
def test_provider_template_identity_text_is_required_and_canonical(field_name, reason, value):
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(provider_identity=identity(**{field_name: value}))
    assert_reason(error, reason, TEMPLATE_NAME_CANARY, TEMPLATE_ID_CANARY)


@pytest.mark.parametrize("value", [None, "", "pt-BR", "en_US", 1])
def test_language_must_be_exact_functional_pt_br(value):
    provider_identity = identity(language=value)
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(provider_identity=provider_identity)
    expected = (
        ProviderTemplateComponentReason.LANGUAGE_MISSING
        if value in {None, ""}
        else ProviderTemplateComponentReason.LANGUAGE_MISMATCH
    )
    assert_reason(error, expected)


def test_language_argument_and_rendered_template_must_match_identity():
    for template, language in (
        (rendered(language="pt-BR"), SUPPORTED_LANGUAGE),
        (rendered(), "pt-BR"),
    ):
        with pytest.raises(ProviderTemplateComponentError) as error:
            build(template, language=language)
        assert_reason(error, ProviderTemplateComponentReason.LANGUAGE_MISMATCH)


@pytest.mark.parametrize("value", [None, "", "v2", 1])
def test_rendering_version_must_be_exact_supported_contract(value):
    provider_identity = identity(rendering_version=value)
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(provider_identity=provider_identity)
    expected = (
        ProviderTemplateComponentReason.RENDERING_VERSION_MISSING
        if value in {None, ""}
        else ProviderTemplateComponentReason.RENDERING_VERSION_MISMATCH
    )
    assert_reason(error, expected)


def test_rendering_version_argument_and_rendered_template_must_match_identity():
    for template, version in (
        (rendered(version="v2"), SUPPORTED_RENDERING_VERSION),
        (rendered(), "v2"),
    ):
        with pytest.raises(ProviderTemplateComponentError) as error:
            build(template, version=version)
        assert_reason(error, ProviderTemplateComponentReason.RENDERING_VERSION_MISMATCH)


@pytest.mark.parametrize("value", [None, 0, -1, True, "1"])
def test_template_version_must_be_positive_integer(value):
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(provider_identity=identity(template_version=value))
    assert_reason(error, ProviderTemplateComponentReason.TEMPLATE_VERSION_INVALID)


@pytest.mark.parametrize("value", [None, "", "A" * 64, "a" * 63, "g" * 64, 1])
def test_template_content_fingerprint_must_be_lowercase_sha256(value):
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(provider_identity=identity(template_content_fingerprint=value))
    assert_reason(error, ProviderTemplateComponentReason.TEMPLATE_FINGERPRINT_INVALID)


def test_rendered_template_fingerprint_is_validated_and_must_match_identity():
    with pytest.raises(ProviderTemplateComponentError) as malformed:
        build(rendered(fingerprint="bad"))
    assert_reason(malformed, ProviderTemplateComponentReason.TEMPLATE_FINGERPRINT_INVALID)

    with pytest.raises(ProviderTemplateComponentError) as mismatch:
        build(rendered(fingerprint="b" * 64))
    assert_reason(mismatch, ProviderTemplateComponentReason.TEMPLATE_FINGERPRINT_MISMATCH)


@pytest.mark.parametrize("template", [None, object(), "invalid"])
def test_rendered_template_type_is_required(template):
    with pytest.raises(ProviderTemplateComponentError) as error:
        ProviderTemplateComponentBuilder.build(
            rendered_template=template,
            provider_template_identity=identity(),
            language=SUPPORTED_LANGUAGE,
            rendering_version=SUPPORTED_RENDERING_VERSION,
        )
    assert_reason(error, ProviderTemplateComponentReason.RENDERED_TEMPLATE_INVALID)


def test_identity_type_and_internal_id_are_validated():
    with pytest.raises(ProviderTemplateComponentError) as wrong_type:
        ProviderTemplateComponentBuilder.build(
            rendered_template=rendered(),
            provider_template_identity=object(),
            language=SUPPORTED_LANGUAGE,
            rendering_version=SUPPORTED_RENDERING_VERSION,
        )
    assert_reason(wrong_type, ProviderTemplateComponentReason.PROVIDER_IDENTITY_INVALID)

    for value in (None, 0, -1, True, "17"):
        with pytest.raises(ProviderTemplateComponentError) as error:
            build(provider_identity=identity(internal_message_template_id=value))
        assert_reason(error, ProviderTemplateComponentReason.PROVIDER_IDENTITY_INVALID)


def test_body_is_required_and_header_is_optional():
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(rendered(component(DeliveryTemplateVariableComponent.HEADER)))
    assert_reason(error, ProviderTemplateComponentReason.BODY_MISSING)


def test_buttons_fail_closed():
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(rendered(component(DeliveryTemplateVariableComponent.BUTTONS)))
    assert_reason(error, ProviderTemplateComponentReason.BUTTON_NOT_SUPPORTED)


def test_duplicate_component_and_noncanonical_order_fail_closed():
    duplicate = rendered(component(), component())
    with pytest.raises(ProviderTemplateComponentError) as duplicate_error:
        build(duplicate)
    assert_reason(duplicate_error, ProviderTemplateComponentReason.COMPONENT_DUPLICATE)

    wrong_order = rendered(
        component(DeliveryTemplateVariableComponent.BODY),
        component(DeliveryTemplateVariableComponent.HEADER),
    )
    with pytest.raises(ProviderTemplateComponentError) as order_error:
        build(wrong_order)
    assert_reason(order_error, ProviderTemplateComponentReason.COMPONENT_ORDER_INVALID)


@pytest.mark.parametrize(
    "parameters",
    [
        (parameter(0),),
        (parameter(2),),
        (parameter(1), parameter(3)),
        (parameter(2), parameter(1)),
    ],
)
def test_positions_must_be_positive_contiguous_and_ordered(parameters):
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(rendered(component(DeliveryTemplateVariableComponent.BODY, *parameters)))
    assert_reason(error, ProviderTemplateComponentReason.COMPONENT_POSITION_INVALID)


def test_duplicate_parameter_position_fails_as_duplicate():
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(rendered(component(DeliveryTemplateVariableComponent.BODY, parameter(1), parameter(1))))
    assert_reason(error, ProviderTemplateComponentReason.COMPONENT_DUPLICATE)


@pytest.mark.parametrize("value_type", [None, "date", "TEXT", 1])
def test_only_text_parameter_type_is_supported(value_type):
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(rendered(component(DeliveryTemplateVariableComponent.BODY, parameter(value_type=value_type))))
    assert_reason(error, ProviderTemplateComponentReason.COMPONENT_TYPE_INVALID)


@pytest.mark.parametrize("value", [None, "", "   ", 1])
def test_missing_or_non_text_value_fails_closed_without_leaking(value):
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(rendered(component(DeliveryTemplateVariableComponent.BODY, parameter(value=value))))
    assert_reason(error, ProviderTemplateComponentReason.COMPONENT_VALUE_MISSING)


@pytest.mark.parametrize("value", ["e\u0301", "bad\rvalue", "bad\u202evalue", "bad\ud800value"])
def test_non_nfc_controls_bidi_and_surrogates_fail_closed(value):
    with pytest.raises(ProviderTemplateComponentError) as error:
        build(rendered(component(DeliveryTemplateVariableComponent.BODY, parameter(value=value))))
    assert_reason(error, ProviderTemplateComponentReason.COMPONENT_VALUE_INVALID, value)


def test_size_and_line_limits_are_fail_closed():
    values = (
        "x" * (MAX_PARAMETER_TEXT_LENGTH + 1),
        "\n".join("x" for _ in range(MAX_PARAMETER_LINES + 1)),
        "x" * (MAX_RENDERED_TEXT_LENGTH // 4),
    )
    for value in values[:2]:
        with pytest.raises(ProviderTemplateComponentError) as error:
            build(rendered(component(DeliveryTemplateVariableComponent.BODY, parameter(value=value))))
        assert_reason(error, ProviderTemplateComponentReason.RENDERED_COMPONENTS_TOO_LARGE, value)

    many = tuple(parameter(index, values[2]) for index in range(1, 6))
    with pytest.raises(ProviderTemplateComponentError) as aggregate_error:
        build(rendered(component(DeliveryTemplateVariableComponent.BODY, *many)))
    assert_reason(aggregate_error, ProviderTemplateComponentReason.RENDERED_COMPONENTS_TOO_LARGE)


def test_fingerprint_matches_explicit_canonical_json_contract():
    result = build(rendered(component(DeliveryTemplateVariableComponent.BODY, parameter(value="Olá 👋"))))
    canonical_material = {
        "components": [
            {
                "component_type": "body",
                "parameters": [{"parameter_type": "text", "position": 1, "value": "Olá 👋"}],
            }
        ],
        "components_contract_version": COMPONENTS_CONTRACT_VERSION,
        "language": SUPPORTED_LANGUAGE,
        "provider": "meta",
        "provider_template_id": TEMPLATE_ID_CANARY,
        "provider_template_name": TEMPLATE_NAME_CANARY,
        "rendering_version": SUPPORTED_RENDERING_VERSION,
        "template_content_fingerprint": TEMPLATE_FINGERPRINT,
        "template_version": 3,
    }
    canonical_json = json.dumps(
        canonical_material,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    expected = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    assert result.rendered_components_fingerprint == expected
    assert len(expected) == 64
    assert expected == expected.lower()


def test_fingerprint_is_deterministic_and_changes_for_semantic_material():
    baseline = build()
    assert build() == baseline
    assert build().rendered_components_fingerprint == baseline.rendered_components_fingerprint

    variants = (
        build(provider_identity=identity(provider="twilio")),
        build(provider_identity=identity(provider_template_name="other-name")),
        build(provider_identity=identity(provider_template_id="other-id")),
        build(provider_identity=identity(template_version=4)),
        build(
            rendered(component(DeliveryTemplateVariableComponent.BODY, parameter(value="Outro texto")))
        ),
    )
    assert all(
        item.rendered_components_fingerprint != baseline.rendered_components_fingerprint
        for item in variants
    )


def test_internal_database_identity_is_excluded_from_fingerprint_material():
    first = build(provider_identity=identity(internal_message_template_id=17))
    second = build(provider_identity=identity(internal_message_template_id=999))

    assert first.internal_message_template_id != second.internal_message_template_id
    assert first.rendered_components_fingerprint == second.rendered_components_fingerprint


def test_identity_contract_excludes_destination_route_account_credentials_and_retry():
    field_names = {item.name for item in fields(ProviderTemplateIdentity)}
    forbidden = {
        "workspace_id",
        "job_id",
        "destination",
        "provider_account_reference",
        "provider_route_key",
        "credentials",
        "token",
        "retry_count",
        "owner",
        "lease",
    }
    assert field_names.isdisjoint(forbidden)


def test_sensitive_values_are_hidden_from_repr_errors_and_logs(caplog):
    result = build(
        rendered(component(DeliveryTemplateVariableComponent.BODY, parameter(value=PII_CANARY)))
    )
    rendered_repr = repr(result)
    for canary in (
        PII_CANARY,
        TEMPLATE_NAME_CANARY,
        TEMPLATE_ID_CANARY,
        TEMPLATE_FINGERPRINT,
        result.rendered_components_fingerprint,
    ):
        assert canary not in rendered_repr

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(ProviderTemplateComponentError) as error:
            build(
                rendered(component(DeliveryTemplateVariableComponent.BODY, parameter(value=PII_CANARY + "\r")))
            )
    assert_reason(error, ProviderTemplateComponentReason.COMPONENT_VALUE_INVALID, PII_CANARY)
    assert PII_CANARY not in caplog.text


def test_module_is_pure_and_has_no_infrastructure_or_effect_calls():
    source_path = Path("app/services/provider_template_component_builder.py")
    source = source_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported_roots = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    imported_modules = {
        (node.module or "").split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    }
    forbidden_imports = {
        "sqlalchemy",
        "requests",
        "httpx",
        "socket",
        "os",
        "pathlib",
        "random",
        "uuid",
        "datetime",
    }
    assert (imported_roots | imported_modules).isdisjoint(forbidden_imports)
    assert "Session" not in source
    assert "OutboundMessage" not in source
    assert "MessageTemplate" not in source
    assert "open(" not in source
    assert "getenv" not in source


def test_output_is_conceptually_compatible_with_future_snapshot_without_persistence():
    result = build()

    assert result.internal_message_template_id == 17
    assert result.template_version == 3
    assert result.template_content_fingerprint == TEMPLATE_FINGERPRINT
    assert result.provider_template_id == TEMPLATE_ID_CANARY
    assert result.rendering_version == SUPPORTED_RENDERING_VERSION
    assert len(result.rendered_components_fingerprint) == 64
    assert not hasattr(result, "destination")
    assert not hasattr(result, "provider_account_reference")
    assert not hasattr(result, "provider_route_key")


def test_input_and_output_are_not_mutated_or_aliased():
    input_parameter = parameter(value=PII_CANARY)
    input_template = rendered(component(DeliveryTemplateVariableComponent.BODY, input_parameter))
    original = replace(input_template)

    result = build(input_template)

    assert input_template == original
    assert result.components[0].parameters[0] is not input_parameter
    assert result.components[0].parameters[0].value == input_parameter.value
