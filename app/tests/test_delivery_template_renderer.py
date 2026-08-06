from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime, time, timezone
import ast
import logging
from pathlib import Path

import pytest

from app.services.delivery_template_renderer import (
    DeliveryTemplateDefinition,
    DeliveryTemplateRenderer,
    DeliveryTemplateRenderingError,
    DeliveryTemplateRenderingReason,
    MAX_PARAMETER_LINES,
    MAX_PARAMETER_TEXT_LENGTH,
    MAX_RENDERED_TEXT_LENGTH,
    MAX_STRING_VALUE_LENGTH,
    RenderedTemplate,
    SUPPORTED_LANGUAGE,
    SUPPORTED_RENDERING_VERSION,
    TemplateComponentDefinition,
    TemplateParameterDefinition,
)
from app.services.delivery_template_variable_resolver import (
    DeliveryTemplateVariableComponent,
    DeliveryTemplateVariableSensitivity,
    DeliveryTemplateVariableType,
    ResolvedTemplateVariable,
    ResolvedTemplateVariables,
)


FINGERPRINT = "a" * 64
EVALUATED_AT = datetime(2026, 8, 6, 12, 0, tzinfo=timezone.utc)


def variable(name, value_type, component, position, value, sensitivity=None):
    if sensitivity is None:
        sensitivity = (
            DeliveryTemplateVariableSensitivity.PERSONAL
            if name == "recipient_name"
            else DeliveryTemplateVariableSensitivity.ORGANIZATIONAL
            if name == "workspace_name"
            else DeliveryTemplateVariableSensitivity.CONTEXTUAL
        )
    return ResolvedTemplateVariable(
        name=name,
        value_type=value_type,
        component=component,
        position=position,
        required=True,
        sensitivity=sensitivity,
        value=value,
    )


def resolved(*items):
    return ResolvedTemplateVariables(items=tuple(items), evaluated_at=EVALUATED_AT)


def parameter(position, value_template):
    return TemplateParameterDefinition(position=position, value_template=value_template)


def component(component_type, *parameters):
    return TemplateComponentDefinition(component=component_type, parameters=tuple(parameters))


def definition(*components, language=SUPPORTED_LANGUAGE, version=SUPPORTED_RENDERING_VERSION, fingerprint=FINGERPRINT):
    return DeliveryTemplateDefinition(
        language=language,
        rendering_version=version,
        content_fingerprint=fingerprint,
        components=tuple(components),
    )


def render(template_definition, resolved_variables, *, language=SUPPORTED_LANGUAGE, version=SUPPORTED_RENDERING_VERSION):
    return DeliveryTemplateRenderer.render(
        template_definition=template_definition,
        resolved_variables=resolved_variables,
        language=language,
        rendering_version=version,
    )


def assert_reason(error, reason, *canaries):
    assert error.value.reason is reason
    assert error.value.args == (f"Delivery template rendering failed: {reason.value}.",)
    rendered_error = repr(error.value)
    for canary in canaries:
        assert canary not in rendered_error


def test_template_without_variables_is_valid_and_immutable():
    result = render(definition(), resolved())

    assert result == RenderedTemplate(
        language=SUPPORTED_LANGUAGE,
        rendering_version=SUPPORTED_RENDERING_VERSION,
        template_content_fingerprint=FINGERPRINT,
        components=(),
    )
    assert FINGERPRINT not in repr(result)
    with pytest.raises(FrozenInstanceError):
        result.language = "other"


@pytest.mark.parametrize(
    ("item", "template_text", "expected"),
    [
        (
            variable(
                "recipient_name",
                DeliveryTemplateVariableType.STRING,
                DeliveryTemplateVariableComponent.BODY,
                1,
                "Maria",
            ),
            "Olá, {{recipient_name}}",
            "Olá, Maria",
        ),
        (
            variable(
                "workspace_name",
                DeliveryTemplateVariableType.STRING,
                DeliveryTemplateVariableComponent.HEADER,
                1,
                "Clínica",
            ),
            "{{workspace_name}}",
            "Clínica",
        ),
        (
            variable(
                "event_date",
                DeliveryTemplateVariableType.DATE,
                DeliveryTemplateVariableComponent.BODY,
                1,
                date(2026, 8, 9),
            ),
            "{{event_date}}",
            "09/08/2026",
        ),
        (
            variable(
                "event_time",
                DeliveryTemplateVariableType.TIME,
                DeliveryTemplateVariableComponent.BODY,
                1,
                time(7, 5, 59),
            ),
            "{{event_time}}",
            "07:05",
        ),
    ],
)
def test_each_v1_variable_is_formatted_explicitly(item, template_text, expected):
    result = render(
        definition(component(item.component, parameter(1, template_text))),
        resolved(item),
    )

    assert result.components[0].parameters[0].value == expected
    assert result.components[0].parameters[0].value_type == "text"


def test_all_variables_render_in_canonical_component_and_position_order():
    variables = resolved(
        variable(
            "workspace_name",
            DeliveryTemplateVariableType.STRING,
            DeliveryTemplateVariableComponent.HEADER,
            1,
            "Clínica Saúde",
        ),
        variable(
            "recipient_name",
            DeliveryTemplateVariableType.STRING,
            DeliveryTemplateVariableComponent.BODY,
            1,
            "Ana",
        ),
        variable(
            "event_date",
            DeliveryTemplateVariableType.DATE,
            DeliveryTemplateVariableComponent.BODY,
            2,
            date(2026, 8, 10),
        ),
        variable(
            "event_time",
            DeliveryTemplateVariableType.TIME,
            DeliveryTemplateVariableComponent.BODY,
            3,
            time(14, 30),
        ),
    )
    template_definition = definition(
        component(
            DeliveryTemplateVariableComponent.BODY,
            parameter(3, "{{event_time}}"),
            parameter(1, "{{recipient_name}}"),
            parameter(2, "{{event_date}}"),
        ),
        component(
            DeliveryTemplateVariableComponent.HEADER,
            parameter(1, "{{workspace_name}}"),
        ),
    )

    result = render(template_definition, variables)

    assert tuple(item.component for item in result.components) == (
        DeliveryTemplateVariableComponent.HEADER,
        DeliveryTemplateVariableComponent.BODY,
    )
    assert tuple(item.value for item in result.components[1].parameters) == (
        "Ana",
        "10/08/2026",
        "14:30",
    )


def test_duplicate_placeholder_in_same_parameter_is_single_pass_and_allowed():
    item = variable(
        "recipient_name",
        DeliveryTemplateVariableType.STRING,
        DeliveryTemplateVariableComponent.BODY,
        1,
        "{{event_date}}",
    )
    result = render(
        definition(
            component(
                DeliveryTemplateVariableComponent.BODY,
                parameter(1, "{{recipient_name}} / {{recipient_name}}"),
            )
        ),
        resolved(item),
    )

    assert result.components[0].parameters[0].value == "{{event_date}} / {{event_date}}"


@pytest.mark.parametrize(
    ("template_text", "reason"),
    [
        ("{{}}", DeliveryTemplateRenderingReason.PLACEHOLDER_EMPTY),
        ("{{recipient_name", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
        ("recipient_name}}", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
        ("{recipient_name}", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
        ("{{ recipient_name }}", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
        ("{{contact.name}}", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
        ("{{event_date | format}}", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
        ("{{recipient_name.upper()}}", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
        ("{{items[0]}}", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
        ("{{{{recipient_name}}}}", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
        ("{% if value %}", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
        ("literal { brace", DeliveryTemplateRenderingReason.PLACEHOLDER_MALFORMED),
    ],
)
def test_restricted_parser_rejects_extended_or_malformed_syntax(template_text, reason):
    item = variable(
        "recipient_name",
        DeliveryTemplateVariableType.STRING,
        DeliveryTemplateVariableComponent.BODY,
        1,
        "PII canary",
    )
    with pytest.raises(DeliveryTemplateRenderingError) as error:
        render(
            definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, template_text))),
            resolved(item),
        )

    assert_reason(error, reason, "PII canary", template_text)


def test_unknown_placeholder_and_missing_known_variable_have_distinct_reasons():
    with pytest.raises(DeliveryTemplateRenderingError) as unknown:
        render(
            definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, "{{unknown}}"))),
            resolved(),
        )
    assert_reason(unknown, DeliveryTemplateRenderingReason.PLACEHOLDER_UNKNOWN)

    with pytest.raises(DeliveryTemplateRenderingError) as missing:
        render(
            definition(
                component(DeliveryTemplateVariableComponent.BODY, parameter(1, "{{recipient_name}}"))
            ),
            resolved(),
        )
    assert_reason(missing, DeliveryTemplateRenderingReason.VARIABLE_MISSING)


def test_extra_duplicate_and_wrong_position_variables_fail_closed():
    recipient = variable(
        "recipient_name",
        DeliveryTemplateVariableType.STRING,
        DeliveryTemplateVariableComponent.BODY,
        1,
        "Canary",
    )
    with pytest.raises(DeliveryTemplateRenderingError) as extra:
        render(definition(), resolved(recipient))
    assert_reason(extra, DeliveryTemplateRenderingReason.VARIABLE_EXTRA, "Canary")

    with pytest.raises(DeliveryTemplateRenderingError) as duplicate:
        render(
            definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, "{{recipient_name}}"))),
            resolved(recipient, recipient),
        )
    assert_reason(duplicate, DeliveryTemplateRenderingReason.VARIABLE_DUPLICATE, "Canary")

    with pytest.raises(DeliveryTemplateRenderingError) as wrong_position:
        render(
            definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, "{{recipient_name}}"))),
            resolved(replace(recipient, position=2)),
        )
    assert_reason(wrong_position, DeliveryTemplateRenderingReason.VARIABLE_EXTRA, "Canary")


@pytest.mark.parametrize(
    "items",
    [
        (
            variable(
                "event_date",
                DeliveryTemplateVariableType.STRING,
                DeliveryTemplateVariableComponent.BODY,
                1,
                "2026-08-09",
            ),
        ),
        (
            variable(
                "event_date",
                DeliveryTemplateVariableType.DATE,
                DeliveryTemplateVariableComponent.BODY,
                1,
                datetime(2026, 8, 9, 12, 0),
            ),
        ),
        (
            variable(
                "event_time",
                DeliveryTemplateVariableType.TIME,
                DeliveryTemplateVariableComponent.BODY,
                1,
                time(8, 0, tzinfo=timezone.utc),
            ),
        ),
        (
            variable(
                "recipient_name",
                DeliveryTemplateVariableType.STRING,
                DeliveryTemplateVariableComponent.BODY,
                1,
                123,
            ),
        ),
    ],
)
def test_type_mismatches_and_unsupported_temporal_shapes_fail_closed(items):
    item = items[0]
    with pytest.raises(DeliveryTemplateRenderingError) as error:
        render(
            definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, f"{{{{{item.name}}}}}"))),
            resolved(*items),
        )

    assert error.value.reason is DeliveryTemplateRenderingReason.VARIABLE_TYPE_INVALID


@pytest.mark.parametrize(
    ("language", "definition_language", "reason"),
    [
        (None, SUPPORTED_LANGUAGE, DeliveryTemplateRenderingReason.LANGUAGE_MISSING),
        ("", SUPPORTED_LANGUAGE, DeliveryTemplateRenderingReason.LANGUAGE_MISSING),
        (SUPPORTED_LANGUAGE, "", DeliveryTemplateRenderingReason.LANGUAGE_MISSING),
        ("pt-BR", SUPPORTED_LANGUAGE, DeliveryTemplateRenderingReason.LANGUAGE_UNSUPPORTED),
        ("pt-br", SUPPORTED_LANGUAGE, DeliveryTemplateRenderingReason.LANGUAGE_UNSUPPORTED),
        ("PT_BR", SUPPORTED_LANGUAGE, DeliveryTemplateRenderingReason.LANGUAGE_UNSUPPORTED),
        (SUPPORTED_LANGUAGE, "en_US", DeliveryTemplateRenderingReason.LANGUAGE_UNSUPPORTED),
    ],
)
def test_language_is_exact_and_has_no_fallback(language, definition_language, reason):
    with pytest.raises(DeliveryTemplateRenderingError) as error:
        render(definition(language=definition_language), resolved(), language=language)
    assert_reason(error, reason)


@pytest.mark.parametrize(
    ("version", "definition_version", "reason"),
    [
        (None, SUPPORTED_RENDERING_VERSION, DeliveryTemplateRenderingReason.RENDERING_VERSION_MISSING),
        ("", SUPPORTED_RENDERING_VERSION, DeliveryTemplateRenderingReason.RENDERING_VERSION_MISSING),
        (
            SUPPORTED_RENDERING_VERSION,
            "",
            DeliveryTemplateRenderingReason.RENDERING_VERSION_MISSING,
        ),
        ("latest", SUPPORTED_RENDERING_VERSION, DeliveryTemplateRenderingReason.RENDERING_VERSION_UNSUPPORTED),
        (
            SUPPORTED_RENDERING_VERSION.upper(),
            SUPPORTED_RENDERING_VERSION,
            DeliveryTemplateRenderingReason.RENDERING_VERSION_UNSUPPORTED,
        ),
        (
            SUPPORTED_RENDERING_VERSION,
            "restricted-components-v2",
            DeliveryTemplateRenderingReason.RENDERING_VERSION_UNSUPPORTED,
        ),
    ],
)
def test_rendering_version_is_exact_and_has_no_latest_fallback(version, definition_version, reason):
    with pytest.raises(DeliveryTemplateRenderingError) as error:
        render(definition(version=definition_version), resolved(), version=version)
    assert_reason(error, reason)


@pytest.mark.parametrize("fingerprint", [None, "", "A" * 64, "g" * 64, "a" * 63, "a" * 65])
def test_template_content_fingerprint_is_only_structurally_validated(fingerprint):
    with pytest.raises(DeliveryTemplateRenderingError) as error:
        render(definition(fingerprint=fingerprint), resolved())
    assert_reason(error, DeliveryTemplateRenderingReason.FINGERPRINT_CONTRACT_INVALID)


def test_unicode_is_nfc_and_common_unicode_is_preserved():
    item = variable(
        "recipient_name",
        DeliveryTemplateVariableType.STRING,
        DeliveryTemplateVariableComponent.BODY,
        1,
        "Jose\u0301 👋",
    )
    result = render(
        definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, "Olá, {{recipient_name}}"))),
        resolved(item),
    )
    assert result.components[0].parameters[0].value == "Olá, José 👋"


@pytest.mark.parametrize("forbidden", ["\x00", "\r", "\t", "\u202e"])
def test_control_characters_are_rejected_in_template_and_values(forbidden):
    item = variable(
        "recipient_name",
        DeliveryTemplateVariableType.STRING,
        DeliveryTemplateVariableComponent.BODY,
        1,
        f"Canary{forbidden}",
    )
    with pytest.raises(DeliveryTemplateRenderingError) as value_error:
        render(
            definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, "{{recipient_name}}"))),
            resolved(item),
        )
    assert_reason(value_error, DeliveryTemplateRenderingReason.CONTROL_CHARACTER_FORBIDDEN, "Canary")

    with pytest.raises(DeliveryTemplateRenderingError) as template_error:
        render(
            definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, f"literal{forbidden}"))),
            resolved(),
        )
    assert_reason(template_error, DeliveryTemplateRenderingReason.CONTROL_CHARACTER_FORBIDDEN)


def test_invalid_unicode_surrogate_fails_closed():
    with pytest.raises(DeliveryTemplateRenderingError) as error:
        render(
            definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, "invalid\ud800"))),
            resolved(),
        )
    assert_reason(error, DeliveryTemplateRenderingReason.UNICODE_INVALID)


def test_lf_is_preserved_within_approved_line_limit():
    result = render(
        definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, "linha 1\nlinha 2"))),
        resolved(),
    )
    assert result.components[0].parameters[0].value == "linha 1\nlinha 2"


def test_definition_shape_components_buttons_positions_and_mutability_fail_closed():
    invalid_definitions = [
        None,
        {},
        replace(definition(), components=[]),
        definition(TemplateComponentDefinition(DeliveryTemplateVariableComponent.BODY, ())),
        definition(component(DeliveryTemplateVariableComponent.BUTTONS, parameter(1, "button"))),
        definition(
            component(DeliveryTemplateVariableComponent.BODY, parameter(1, "a")),
            component(DeliveryTemplateVariableComponent.BODY, parameter(1, "b")),
        ),
        definition(component(DeliveryTemplateVariableComponent.BODY, parameter(2, "gap"))),
        definition(component(DeliveryTemplateVariableComponent.BODY, parameter(True, "bool"))),
    ]
    for invalid in invalid_definitions:
        with pytest.raises(DeliveryTemplateRenderingError) as error:
            render(invalid, resolved())
        assert error.value.reason is DeliveryTemplateRenderingReason.TEMPLATE_DEFINITION_INVALID


def test_resolved_variable_shape_order_and_mutability_fail_closed():
    first = variable(
        "recipient_name",
        DeliveryTemplateVariableType.STRING,
        DeliveryTemplateVariableComponent.BODY,
        1,
        "Ana",
    )
    second = variable(
        "event_date",
        DeliveryTemplateVariableType.DATE,
        DeliveryTemplateVariableComponent.BODY,
        2,
        date(2026, 8, 10),
    )
    invalid = [
        None,
        (),
        ResolvedTemplateVariables(items=[first], evaluated_at=EVALUATED_AT),
        resolved(second, first),
        resolved(replace(first, required=False)),
        resolved(replace(first, position=True)),
        resolved(replace(first, component=DeliveryTemplateVariableComponent.BUTTONS)),
    ]
    template_definition = definition(
        component(
            DeliveryTemplateVariableComponent.BODY,
            parameter(1, "{{recipient_name}}"),
            parameter(2, "{{event_date}}"),
        )
    )
    for invalid_resolved in invalid:
        with pytest.raises(DeliveryTemplateRenderingError) as error:
            render(template_definition, invalid_resolved)
        assert error.value.reason is DeliveryTemplateRenderingReason.VARIABLE_VALUE_INVALID


def test_string_value_limits_whitespace_and_empty_values_fail_closed():
    for value in ("", " ", " leading", "trailing ", "x" * (MAX_STRING_VALUE_LENGTH + 1)):
        item = variable(
            "recipient_name",
            DeliveryTemplateVariableType.STRING,
            DeliveryTemplateVariableComponent.BODY,
            1,
            value,
        )
        with pytest.raises(DeliveryTemplateRenderingError) as error:
            render(
                definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, "{{recipient_name}}"))),
                resolved(item),
            )
        assert error.value.reason in {
            DeliveryTemplateRenderingReason.VARIABLE_VALUE_INVALID,
            DeliveryTemplateRenderingReason.RENDERED_CONTENT_EMPTY,
        }


def test_parameter_and_line_limits_are_exact_and_never_truncated():
    at_limit = render(
        definition(
            component(
                DeliveryTemplateVariableComponent.BODY,
                parameter(1, "x" * MAX_PARAMETER_TEXT_LENGTH),
            )
        ),
        resolved(),
    )
    assert len(at_limit.components[0].parameters[0].value) == MAX_PARAMETER_TEXT_LENGTH

    with pytest.raises(DeliveryTemplateRenderingError) as too_long:
        render(
            definition(
                component(
                    DeliveryTemplateVariableComponent.BODY,
                    parameter(1, "x" * (MAX_PARAMETER_TEXT_LENGTH + 1)),
                )
            ),
            resolved(),
        )
    assert_reason(too_long, DeliveryTemplateRenderingReason.RENDERED_CONTENT_TOO_LONG)

    allowed_lines = "\n".join("x" for _ in range(MAX_PARAMETER_LINES))
    render(
        definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, allowed_lines))),
        resolved(),
    )
    with pytest.raises(DeliveryTemplateRenderingError) as too_many_lines:
        render(
            definition(
                component(
                    DeliveryTemplateVariableComponent.BODY,
                    parameter(1, allowed_lines + "\nx"),
                )
            ),
            resolved(),
        )
    assert_reason(too_many_lines, DeliveryTemplateRenderingReason.RENDERED_CONTENT_TOO_LONG)


def test_total_rendered_limit_is_enforced_without_provider_specific_limits():
    parameters = tuple(
        parameter(position, "x" * MAX_PARAMETER_TEXT_LENGTH)
        for position in range(1, MAX_RENDERED_TEXT_LENGTH // MAX_PARAMETER_TEXT_LENGTH + 1)
    )
    render(definition(component(DeliveryTemplateVariableComponent.BODY, *parameters)), resolved())

    too_many = parameters + (parameter(len(parameters) + 1, "x"),)
    with pytest.raises(DeliveryTemplateRenderingError) as error:
        render(definition(component(DeliveryTemplateVariableComponent.BODY, *too_many)), resolved())
    assert_reason(error, DeliveryTemplateRenderingReason.RENDERED_CONTENT_TOO_LONG)


def test_empty_parameter_output_fails_closed_but_zero_component_template_is_valid():
    with pytest.raises(DeliveryTemplateRenderingError) as error:
        render(
            definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, ""))),
            resolved(),
        )
    assert_reason(error, DeliveryTemplateRenderingReason.RENDERED_CONTENT_EMPTY)
    assert render(definition(), resolved()).components == ()


def test_rendered_content_and_template_definition_stay_out_of_repr_and_logs(caplog):
    recipient_canary = "Recipient PII Canary"
    body_canary = "Secret body {{recipient_name}}"
    item = variable(
        "recipient_name",
        DeliveryTemplateVariableType.STRING,
        DeliveryTemplateVariableComponent.BODY,
        1,
        recipient_canary,
    )
    template_definition = definition(
        component(DeliveryTemplateVariableComponent.BODY, parameter(1, body_canary))
    )

    with caplog.at_level(logging.DEBUG):
        result = render(template_definition, resolved(item))

    assert recipient_canary not in repr(result)
    assert body_canary not in repr(template_definition)
    assert recipient_canary not in caplog.text
    assert body_canary not in caplog.text
    with pytest.raises(FrozenInstanceError):
        result.components = ()
    with pytest.raises(FrozenInstanceError):
        result.components[0].parameters[0].value = "changed"


def test_equivalent_inputs_and_repeated_calls_are_deterministic():
    def build_inputs():
        item = variable(
            "recipient_name",
            DeliveryTemplateVariableType.STRING,
            DeliveryTemplateVariableComponent.BODY,
            1,
            "Ana",
        )
        return (
            definition(component(DeliveryTemplateVariableComponent.BODY, parameter(1, "Olá {{recipient_name}}"))),
            resolved(item),
        )

    first_definition, first_variables = build_inputs()
    second_definition, second_variables = build_inputs()
    first = render(first_definition, first_variables)
    assert first == render(first_definition, first_variables)
    assert first == render(second_definition, second_variables)


def test_renderer_module_has_no_infrastructure_or_dynamic_execution_imports():
    module_path = Path(__file__).parents[1] / "services" / "delivery_template_renderer.py"
    source = module_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported_roots = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
    }
    banned_roots = {
        "sqlalchemy",
        "requests",
        "httpx",
        "urllib",
        "os",
        "pathlib",
        "uuid",
        "random",
        "locale",
    }
    assert imported_roots.isdisjoint(banned_roots)
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"eval", "exec", "getattr", "setattr", "open", "str"}
        for node in ast.walk(tree)
    )


def test_reason_catalog_is_stable_and_sanitized():
    assert {reason.value for reason in DeliveryTemplateRenderingReason} == {
        "template_definition_invalid",
        "placeholder_malformed",
        "placeholder_empty",
        "placeholder_unknown",
        "variable_missing",
        "variable_extra",
        "variable_duplicate",
        "variable_type_invalid",
        "variable_value_invalid",
        "language_missing",
        "language_unsupported",
        "rendering_version_missing",
        "rendering_version_unsupported",
        "rendered_content_empty",
        "rendered_content_too_long",
        "unicode_invalid",
        "control_character_forbidden",
        "fingerprint_contract_invalid",
    }
