from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import event

from app.models.workspace import Workspace
from app.services.delivery_template_variable_resolver import (
    DeliveryTemplateVariableComponent,
    DeliveryTemplateVariableResolutionError,
    DeliveryTemplateVariableResolutionReason,
    DeliveryTemplateVariableResolver,
    DeliveryTemplateVariableSensitivity,
    DeliveryTemplateVariableType,
    ResolvedTemplateVariables,
    VARIABLE_REGISTRY,
)
from app.tests.test_delivery_preparation_context_resolver import (
    EVALUATED_AT,
    create_resolvable_graph,
    database,
    resolve,
)
from app.utils.datetime_utils import UTC


EVENT_STARTS_AT = datetime(2026, 7, 23, 12, 30, tzinfo=UTC)
EVENT_TIMEZONE = "America/Sao_Paulo"
CANONICAL_EMPTY_SCHEMA = {"header": [], "body": [], "buttons": []}


def variable(name, value_type, position, *, required=True):
    return {
        "name": name,
        "type": value_type,
        "required": required,
        "position": position,
    }


def schema_for(*body, header=(), buttons=()):
    return {
        "header": list(header),
        "body": list(body),
        "buttons": list(buttons),
    }


def all_variables_schema():
    return schema_for(
        variable("recipient_name", "string", 1),
        variable("event_date", "date", 2),
        variable("event_time", "time", 3),
        header=(variable("workspace_name", "string", 1),),
    )


def create_context(database, suffix="variables", *, starts_at=EVENT_STARTS_AT, timezone_name=EVENT_TIMEZONE):
    graph = create_resolvable_graph(database.db, suffix)
    graph.event.starts_at = starts_at
    graph.event.timezone = timezone_name
    database.db.commit()
    return graph, resolve(database.db, graph)


def resolve_variables(database, context, variable_schema, *, evaluated_at=EVALUATED_AT):
    return DeliveryTemplateVariableResolver(database.db).resolve(
        context=context,
        variable_schema=variable_schema,
        evaluated_at=evaluated_at,
    )


def assert_reason(error, reason, *canaries):
    assert error.value.reason is reason
    assert error.value.args == (f"Delivery template variable resolution failed: {reason.value}.",)
    rendered = repr(error.value)
    for canary in canaries:
        assert canary not in rendered


def test_registry_is_closed_typed_and_contains_only_domain_13q_variables():
    assert tuple(item.name for item in VARIABLE_REGISTRY) == (
        "recipient_name",
        "event_date",
        "event_time",
        "workspace_name",
    )
    assert tuple(item.value_type for item in VARIABLE_REGISTRY) == (
        DeliveryTemplateVariableType.STRING,
        DeliveryTemplateVariableType.DATE,
        DeliveryTemplateVariableType.TIME,
        DeliveryTemplateVariableType.STRING,
    )


@pytest.mark.parametrize("empty_schema", ({}, CANONICAL_EMPTY_SCHEMA))
def test_empty_schema_returns_immutable_empty_result_with_zero_queries(database, empty_schema):
    _graph, context = create_context(database, "empty")
    statements = []

    @event.listens_for(database.engine, "before_cursor_execute")
    def capture(_connection, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    try:
        result = resolve_variables(database, context, empty_schema)
    finally:
        event.remove(database.engine, "before_cursor_execute", capture)

    assert result == ResolvedTemplateVariables(items=(), evaluated_at=EVALUATED_AT)
    assert result.items == ()
    assert statements == []
    with pytest.raises(FrozenInstanceError):
        result.evaluated_at = EVALUATED_AT + timedelta(seconds=1)


@pytest.mark.parametrize(
    ("declaration", "expected_name", "expected_type"),
    (
        (variable("recipient_name", "string", 1), "recipient_name", DeliveryTemplateVariableType.STRING),
        (variable("event_date", "date", 1), "event_date", DeliveryTemplateVariableType.DATE),
        (variable("event_time", "time", 1), "event_time", DeliveryTemplateVariableType.TIME),
        (variable("workspace_name", "string", 1), "workspace_name", DeliveryTemplateVariableType.STRING),
    ),
)
def test_resolves_each_allowlisted_variable_with_its_native_type(
    database,
    declaration,
    expected_name,
    expected_type,
):
    graph, context = create_context(database, expected_name)

    result = resolve_variables(database, context, schema_for(declaration))

    item = result.items[0]
    localized = EVENT_STARTS_AT.astimezone(ZoneInfo(EVENT_TIMEZONE))
    expected_values = {
        "recipient_name": graph.contact.name,
        "event_date": localized.date(),
        "event_time": localized.time().replace(tzinfo=None),
        "workspace_name": graph.workspace.name,
    }
    assert item.name == expected_name
    assert item.value_type is expected_type
    assert item.value == expected_values[expected_name]
    assert type(item.value) in {str, date, time}
    assert item.component is DeliveryTemplateVariableComponent.BODY
    assert item.position == 1
    assert item.required is True


def test_resolves_all_variables_in_component_position_order_and_hides_pii(database):
    graph, context = create_context(database, "all")

    result = resolve_variables(database, context, all_variables_schema())

    assert tuple(item.name for item in result.items) == (
        "workspace_name",
        "recipient_name",
        "event_date",
        "event_time",
    )
    assert result.evaluated_at is EVALUATED_AT
    assert graph.contact.name not in repr(result)
    assert graph.contact.name not in repr(result.items[1])
    assert result.items[1].sensitivity is DeliveryTemplateVariableSensitivity.PERSONAL
    with pytest.raises(FrozenInstanceError):
        result.items[1].value = "changed"


@pytest.mark.parametrize(
    ("variable_schema", "reason"),
    (
        (None, DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID),
        ([], DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID),
        ({"header": [], "body": []}, DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID),
        (
            {"header": [], "body": [], "buttons": [], "version": 1},
            DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID,
        ),
        (
            {"header": (), "body": [], "buttons": []},
            DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID,
        ),
        (
            schema_for({"name": "recipient_name", "type": "string", "required": True}),
            DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID,
        ),
        (
            schema_for(
                {
                    "name": "recipient_name",
                    "type": "string",
                    "required": True,
                    "position": 1,
                    "extra": "forbidden",
                }
            ),
            DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID,
        ),
        (
            schema_for(variable("recipient_name", "string", 1, required=False)),
            DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID,
        ),
        (
            schema_for(variable("recipient_name", "string", 2)),
            DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID,
        ),
        (
            schema_for(variable("recipient_name", "string", True)),
            DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID,
        ),
        (
            schema_for(variable("unknown_value", "string", 1)),
            DeliveryTemplateVariableResolutionReason.VARIABLE_UNKNOWN,
        ),
        (
            schema_for(variable("destination", "string", 1)),
            DeliveryTemplateVariableResolutionReason.VARIABLE_FORBIDDEN,
        ),
        (
            schema_for(variable("contact.anything", "string", 1)),
            DeliveryTemplateVariableResolutionReason.VARIABLE_FORBIDDEN,
        ),
        (
            schema_for(variable("Recipient_Name", "string", 1)),
            DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID,
        ),
        (
            schema_for(variable("event_date", "string", 1)),
            DeliveryTemplateVariableResolutionReason.VARIABLE_TYPE_MISMATCH,
        ),
        (
            schema_for(
                variable("recipient_name", "string", 1),
                header=(variable("recipient_name", "string", 1),),
            ),
            DeliveryTemplateVariableResolutionReason.VARIABLE_DUPLICATE,
        ),
        (
            schema_for(*[variable("recipient_name", "string", index + 1) for index in range(33)]),
            DeliveryTemplateVariableResolutionReason.VARIABLE_SCHEMA_INVALID,
        ),
    ),
)
def test_variable_schema_is_strict_and_fail_closed(database, variable_schema, reason):
    graph, context = create_context(database, f"schema-{reason.value}")

    with pytest.raises(DeliveryTemplateVariableResolutionError) as error:
        resolve_variables(database, context, variable_schema)

    assert_reason(error, reason, graph.contact.name, graph.contact.phone)


@pytest.mark.parametrize(
    ("value", "reason"),
    (
        (None, DeliveryTemplateVariableResolutionReason.VARIABLE_VALUE_MISSING),
        (123, DeliveryTemplateVariableResolutionReason.VARIABLE_TYPE_MISMATCH),
        ("", DeliveryTemplateVariableResolutionReason.VARIABLE_VALUE_INVALID),
        ("   ", DeliveryTemplateVariableResolutionReason.VARIABLE_VALUE_INVALID),
        ("a" * 257, DeliveryTemplateVariableResolutionReason.VARIABLE_VALUE_INVALID),
        ("unsafe\x00name", DeliveryTemplateVariableResolutionReason.VARIABLE_VALUE_INVALID),
        ("unsafe\u202ename", DeliveryTemplateVariableResolutionReason.VARIABLE_VALUE_INVALID),
    ),
)
def test_string_values_reject_missing_wrong_type_blank_oversize_and_controls(database, value, reason):
    resolver = DeliveryTemplateVariableResolver(database.db)

    with pytest.raises(DeliveryTemplateVariableResolutionError) as error:
        resolver._normalize_string(value)

    canaries = (value,) if isinstance(value, str) and value.strip() else ()
    assert_reason(error, reason, *canaries)


def test_recipient_and_workspace_names_are_trimmed_and_normalized_to_nfc(database):
    graph, context = create_context(database, "unicode")
    graph.contact.name = "  Jose\u0301  "
    graph.workspace.name = "  Cli\u0301nica  "
    database.db.commit()

    result = resolve_variables(database, context, all_variables_schema())
    values = {item.name: item.value for item in result.items}

    assert values["recipient_name"] == "José"
    assert values["workspace_name"] == "Clínica"


@pytest.mark.parametrize(
    ("context_field", "entity_field", "reason"),
    (
        ("contact_id", "contact", DeliveryTemplateVariableResolutionReason.CONTACT_NOT_VISIBLE),
        ("event_id", "event", DeliveryTemplateVariableResolutionReason.EVENT_NOT_VISIBLE),
    ),
)
def test_contact_and_event_queries_are_tenant_scoped(database, context_field, entity_field, reason):
    _graph, context = create_context(database, "tenant-a")
    other, _other_context = create_context(database, "tenant-b")
    cross_tenant_id = getattr(other, entity_field).id
    tampered = replace(context, **{context_field: cross_tenant_id})
    selected_schema = (
        schema_for(variable("recipient_name", "string", 1))
        if context_field == "contact_id"
        else schema_for(variable("event_date", "date", 1))
    )

    with pytest.raises(DeliveryTemplateVariableResolutionError) as error:
        resolve_variables(database, tampered, selected_schema)

    assert_reason(error, reason, other.contact.name)


@pytest.mark.parametrize(
    ("context", "evaluated_at", "reason"),
    (
        (None, EVALUATED_AT, DeliveryTemplateVariableResolutionReason.CONTEXT_INVALID),
        ("invalid", EVALUATED_AT, DeliveryTemplateVariableResolutionReason.CONTEXT_INVALID),
    ),
)
def test_invalid_context_types_fail_before_queries(database, context, evaluated_at, reason):
    with pytest.raises(DeliveryTemplateVariableResolutionError) as error:
        resolve_variables(database, context, CANONICAL_EMPTY_SCHEMA, evaluated_at=evaluated_at)
    assert_reason(error, reason)


def test_invalid_context_ids_and_invisible_workspace_fail_closed(database):
    _graph, context = create_context(database, "context")
    resolver = DeliveryTemplateVariableResolver(database.db)

    with pytest.raises(DeliveryTemplateVariableResolutionError) as invalid:
        resolver.resolve(
            context=replace(context, workspace_id=0),
            variable_schema=CANONICAL_EMPTY_SCHEMA,
            evaluated_at=EVALUATED_AT,
        )
    assert_reason(invalid, DeliveryTemplateVariableResolutionReason.CONTEXT_INVALID)

    with pytest.raises(DeliveryTemplateVariableResolutionError) as invisible:
        resolver.resolve(
            context=replace(context, workspace_id=999999),
            variable_schema=schema_for(variable("workspace_name", "string", 1)),
            evaluated_at=EVALUATED_AT,
        )
    assert_reason(invisible, DeliveryTemplateVariableResolutionReason.WORKSPACE_NOT_VISIBLE)


@pytest.mark.parametrize(
    ("evaluated_at", "context_evaluated_at", "reason"),
    (
        (
            EVALUATED_AT.replace(tzinfo=None),
            EVALUATED_AT,
            DeliveryTemplateVariableResolutionReason.EVALUATED_AT_INVALID,
        ),
        (
            EVALUATED_AT,
            EVALUATED_AT.replace(tzinfo=None),
            DeliveryTemplateVariableResolutionReason.EVALUATED_AT_INVALID,
        ),
        (
            EVALUATED_AT + timedelta(seconds=1),
            EVALUATED_AT,
            DeliveryTemplateVariableResolutionReason.EVALUATED_AT_MISMATCH,
        ),
    ),
)
def test_evaluated_at_must_be_aware_utc_and_match_context(
    database,
    evaluated_at,
    context_evaluated_at,
    reason,
):
    _graph, context = create_context(database, "evaluated")

    with pytest.raises(DeliveryTemplateVariableResolutionError) as error:
        resolve_variables(
            database,
            replace(context, evaluated_at=context_evaluated_at),
            CANONICAL_EMPTY_SCHEMA,
            evaluated_at=evaluated_at,
        )

    assert_reason(error, reason)


@pytest.mark.parametrize(
    ("timezone_name", "reason"),
    (
        (None, DeliveryTemplateVariableResolutionReason.EVENT_TIMEZONE_MISSING),
        ("", DeliveryTemplateVariableResolutionReason.EVENT_TIMEZONE_MISSING),
        ("   ", DeliveryTemplateVariableResolutionReason.EVENT_TIMEZONE_INVALID),
        ("Invalid/Timezone", DeliveryTemplateVariableResolutionReason.EVENT_TIMEZONE_INVALID),
    ),
)
def test_event_timezone_missing_or_invalid_fails_closed(database, timezone_name, reason):
    _graph, context = create_context(database, f"timezone-{reason.value}", timezone_name=timezone_name)

    with pytest.raises(DeliveryTemplateVariableResolutionError) as error:
        resolve_variables(database, context, schema_for(variable("event_time", "time", 1)))

    assert_reason(error, reason)


def test_naive_or_invalid_event_starts_at_fails_closed(database):
    resolver = DeliveryTemplateVariableResolver(database.db)
    for starts_at in (EVENT_STARTS_AT.replace(tzinfo=None), "2026-07-23T12:30:00Z", None):
        with pytest.raises(DeliveryTemplateVariableResolutionError) as error:
            resolver._local_event_values(starts_at, EVENT_TIMEZONE)
        assert_reason(error, DeliveryTemplateVariableResolutionReason.EVENT_STARTS_AT_INVALID)


def test_event_date_and_time_follow_iana_dst_transition(database):
    starts_at = datetime(2026, 3, 8, 7, 30, tzinfo=UTC)
    _graph, context = create_context(
        database,
        "dst",
        starts_at=starts_at,
        timezone_name="America/New_York",
    )

    result = resolve_variables(
        database,
        context,
        schema_for(
            variable("event_date", "date", 1),
            variable("event_time", "time", 2),
        ),
    )

    assert result.items[0].value == date(2026, 3, 8)
    assert result.items[1].value == time(3, 30)


@pytest.mark.parametrize(
    ("variable_schema", "expected_queries", "expected_tables"),
    (
        ({}, 0, ()),
        (schema_for(variable("workspace_name", "string", 1)), 1, ("workspaces",)),
        (schema_for(variable("recipient_name", "string", 1)), 1, ("contacts",)),
        (
            schema_for(variable("event_date", "date", 1), variable("event_time", "time", 2)),
            1,
            ("events",),
        ),
        (all_variables_schema(), 3, ("workspaces", "contacts", "events")),
    ),
)
def test_query_plan_loads_each_required_entity_once_without_job_outbox_or_locks(
    database,
    variable_schema,
    expected_queries,
    expected_tables,
):
    _graph, context = create_context(database, f"queries-{expected_queries}")
    statements = []

    @event.listens_for(database.engine, "before_cursor_execute")
    def capture(_connection, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement.lower())

    try:
        resolve_variables(database, context, variable_schema)
    finally:
        event.remove(database.engine, "before_cursor_execute", capture)

    selects = [statement for statement in statements if statement.lstrip().startswith("select")]
    assert len(selects) == expected_queries
    assert tuple(next(table for table in expected_tables if f"from {table}" in statement) for statement in selects) == expected_tables
    assert not any("reminder_jobs" in statement or "outbound_messages" in statement for statement in selects)
    assert not any("for update" in statement or "for share" in statement for statement in selects)
    assert not any("description" in statement or "phone" in statement or "email" in statement for statement in selects)


def test_no_autoflush_and_no_transaction_or_write_control(database, monkeypatch):
    graph, context = create_context(database, "readonly")
    pending = Workspace(name="Pending workspace", type="business")
    database.db.add(pending)
    graph.contact.phone = "+5511777777777"
    flushes = []

    event.listen(database.db, "before_flush", lambda *_args: flushes.append(True))
    for method_name in ("add", "delete", "flush", "commit", "rollback", "close", "begin_nested"):
        monkeypatch.setattr(
            database.db,
            method_name,
            lambda *_args, _method=method_name, **_kwargs: pytest.fail(f"unexpected {_method}"),
        )

    result = resolve_variables(
        database,
        context,
        schema_for(variable("recipient_name", "string", 1)),
    )

    assert result.items[0].value == graph.contact.name
    assert flushes == []
    assert pending in database.db.new
    assert graph.contact in database.db.dirty


def test_resolver_does_not_log_or_expose_prohibited_canaries(database, caplog):
    graph, context = create_context(database, "canary")
    graph.event.description = "clinical-diagnosis-canary"
    graph.event.title = "private-event-title-canary"
    graph.contact.phone = "+5511000000000"
    graph.contact.email = "private-canary@example.test"
    database.db.commit()
    statements = []

    @event.listens_for(database.engine, "before_cursor_execute")
    def capture(_connection, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement.lower())

    try:
        result = resolve_variables(database, context, all_variables_schema())
    finally:
        event.remove(database.engine, "before_cursor_execute", capture)

    rendered = repr(result)
    for canary in (
        graph.contact.name,
        graph.event.description,
        graph.event.title,
        graph.contact.phone,
        graph.contact.email,
        context.destination,
        context.provider_account_reference,
    ):
        assert canary not in rendered
        assert canary not in caplog.text
    combined_sql = "\n".join(statements)
    assert "description" not in combined_sql
    assert "title" not in combined_sql
    assert "phone" not in combined_sql
    assert "email" not in combined_sql


def test_repeated_resolution_is_structurally_deterministic(database):
    _graph, context = create_context(database, "deterministic")
    resolver = DeliveryTemplateVariableResolver(database.db)

    first = resolver.resolve(
        context=context,
        variable_schema=all_variables_schema(),
        evaluated_at=EVALUATED_AT,
    )
    second = resolver.resolve(
        context=context,
        variable_schema=all_variables_schema(),
        evaluated_at=EVALUATED_AT,
    )

    assert first == second


def test_infrastructure_errors_propagate_without_domain_conversion(database, monkeypatch):
    _graph, context = create_context(database, "infrastructure")
    resolver = DeliveryTemplateVariableResolver(database.db)

    def fail_execute(*_args, **_kwargs):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(database.db, "execute", fail_execute)
    with pytest.raises(RuntimeError, match="database unavailable"):
        resolver.resolve(
            context=context,
            variable_schema=schema_for(variable("workspace_name", "string", 1)),
            evaluated_at=EVALUATED_AT,
        )


def test_constructor_and_reason_catalog_are_explicit_and_sanitized():
    with pytest.raises(ValueError, match="SQLAlchemy Session"):
        DeliveryTemplateVariableResolver(object())

    assert {reason.value for reason in DeliveryTemplateVariableResolutionReason} == {
        "context_invalid",
        "variable_schema_invalid",
        "variable_unknown",
        "variable_forbidden",
        "variable_duplicate",
        "variable_type_mismatch",
        "variable_value_missing",
        "variable_value_invalid",
        "workspace_not_visible",
        "contact_not_visible",
        "event_not_visible",
        "event_timezone_missing",
        "event_timezone_invalid",
        "event_starts_at_invalid",
        "evaluated_at_invalid",
        "evaluated_at_mismatch",
    }
