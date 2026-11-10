import dataclasses
import json
import logging
from datetime import timedelta
from types import SimpleNamespace

import anthropic
import pytest
from pydantic import BaseModel, ValidationError
from sqlalchemy import select

from app.core.config import Settings, settings
from app.models.ai_usage import AIUsage
from app.services.business import ai_router, pricing
from app.services.business.ai_router import (
    AIInvalidOutput,
    AIRefused,
    AITimeout,
    AIUnavailable,
    route,
    run_structured,
)
from app.services.business.assist import REPLY_SCHEMA
from app.services.business.carousel_writer import CAROUSEL_SCHEMA
from app.services.business.claude_agent import SITE_SCHEMA, TURN_SCHEMA
from app.tests.business_support import FakeMessages, ai_response, api_error, connection_error, fake_ai, timeout_error
from app.tests.mira_phase1_support import make_company
from app.utils.datetime_utils import now_utc


class Echo(BaseModel):
    value: str


ECHO_SCHEMA = {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"], "additionalProperties": False}
USER_TEXT = "TEXTO-PRIVADO-DO-DONO"
CONTEXT_TEXT = "Empresa: FATO-PRIVADO-DA-EMPRESA"
SNAPSHOT_TEXT = "# Cérebro da empresa\n## Identidade\n- FATO-DA-FOTO"
PLAYBOOK_TEXT = "Roteiro do ramo: ROTEIRO-PRIVADO"
EPHEMERAL = {"type": "ephemeral"}  # 5 minutos
EPHEMERAL_1H = {"type": "ephemeral", "ttl": "1h"}


def call(task: str = "owner_chat", **overrides):
    kwargs = {
        "system_fixed": "Regras fixas da Mira",
        "context": CONTEXT_TEXT,
        "messages": [{"role": "user", "content": USER_TEXT}],
        "schema": ECHO_SCHEMA,
        "model_cls": Echo,
    }
    kwargs.update(overrides)
    return run_structured(task, **kwargs)


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def wid(db) -> int:
    account = make_company(db, plan="pro")
    db.commit()
    return account.workspace_id


def usage_rows(db) -> list[AIUsage]:
    db.expire_all()
    return list(db.scalars(select(AIUsage).order_by(AIUsage.id)))


# ---------- o modelo certo para cada tarefa ----------

@pytest.mark.parametrize(
    ("task", "plan", "tier", "model", "effort", "max_tokens"),
    [
        # Decisão 2: conversa do dono no Sonnet 5.5 nos pagos e no Haiku 5.5 no Grátis.
        ("owner_chat", None, "deep", "claude-sonnet-5-5", "medium", 8000),
        ("owner_chat", "pro", "deep", "claude-sonnet-5-5", "medium", 8000),
        ("owner_chat", "studio", "deep", "claude-sonnet-5-5", "medium", 8000),
        ("owner_chat", "free", "reply", "claude-haiku-5-5", "low", 4000),
        # Opus 5.5 onde é preciso pensar a fundo; a leitura do site no Grátis fica no Sonnet 5.5.
        ("site_read", "pro", "deep", "claude-opus-5-5", "medium", 8000),
        ("site_read", "free", "deep", "claude-sonnet-5-5", "medium", 8000),
        ("deep_think", "studio", "deep", "claude-opus-5-5", "medium", 16000),
        ("weekly_review", "pro", "deep", "claude-opus-5-5", "medium", 16000),
        # Volume no Haiku 5.5.
        ("customer_reply", "free", "reply", "claude-haiku-5-5", "low", 2000),
        ("customer_reply", "studio", "reply", "claude-haiku-5-5", "low", 2000),
        ("watch", None, "fast", "claude-haiku-5-5", "low", 500),
        ("doc_extract", "pro", "fast", "claude-haiku-5-5", "low", 2000),
        # Decisão 3: carrossel no Opus 5.5; capricho máximo no Fable 5.1.
        ("carousel", "studio", "creative", "claude-opus-5-5", "medium", 16000),
        ("carousel_premium", "studio", "creative", "claude-fable-5-1", "medium", 16000),
    ],
)
def test_route_picks_model_effort_and_ceiling_per_task_and_plan(task, plan, tier, model, effort, max_tokens) -> None:
    r = route(task, plan=plan)
    assert (r.tier, r.model, r.effort, r.max_tokens) == (tier, model, effort, max_tokens)
    assert r.label == ai_router.TIER_LABELS[tier]


@pytest.mark.parametrize("task", ["customer_reply", "doc_extract"])
def test_the_second_step_goes_to_sonnet(task: str) -> None:
    r = route(task, plan="pro", escalated=True)
    assert (r.tier, r.model, r.effort, r.max_tokens) == ("reply", "claude-sonnet-5-5", "low", 2000)


def test_only_some_tasks_have_a_second_step_and_names_are_checked() -> None:
    with pytest.raises(ValueError):
        route("watch", escalated=True)
    with pytest.raises(ValueError):
        route("tarefa-nova")
    with pytest.raises(ValueError):
        route("owner_chat", plan="enterprise")


def test_route_follows_settings_and_is_immutable(monkeypatch) -> None:
    monkeypatch.setattr(settings, "ai_model_reply", "claude-sonnet-5")
    monkeypatch.setattr(settings, "ai_effort_deep", "high")
    monkeypatch.setattr(settings, "ai_model_fast", "claude-haiku-4-5")
    r = route("owner_chat")
    assert (r.model, r.effort) == ("claude-sonnet-5", "high")
    assert route("owner_chat", plan="free").model == "claude-haiku-4-5"
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.model = "outro"  # type: ignore[misc]


def test_task_tiers_and_labels_keep_their_meaning() -> None:
    # O /me manda os rótulos dos 4 níveis; a tela usa "deep" no chat, "reply" nas Conversas e "creative" no Criar.
    assert ai_router.TIER_LABELS == {
        "deep": "Pensando a fundo",
        "reply": "Resposta rápida",
        "fast": "Vigia",
        "creative": "Criação",
    }
    assert ai_router.TASK_TIERS["owner_chat"] == "deep"
    assert ai_router.TASK_TIERS["customer_reply"] == "reply"
    assert ai_router.TASK_TIERS["carousel"] == ai_router.TASK_TIERS["carousel_premium"] == "creative"


def test_settings_read_ai_env_vars(monkeypatch) -> None:
    defaults = Settings(_env_file=None)
    assert (defaults.ai_model_fast, defaults.ai_model_reply, defaults.ai_model_deep, defaults.ai_model_creative) == (
        "claude-haiku-5-5",
        "claude-sonnet-5-5",
        "claude-opus-5-5",
        "claude-fable-5-1",
    )
    assert (defaults.ai_effort_fast, defaults.ai_effort_reply, defaults.ai_effort_deep, defaults.ai_effort_creative) == (
        "low",
        "low",
        "medium",
        "medium",
    )
    assert defaults.session_cookie_name == "mira_session"
    assert not hasattr(defaults, "agent_model") and not hasattr(defaults, "agent_effort")

    monkeypatch.setenv("AI_MODEL_REPLY", "claude-sonnet-5")
    monkeypatch.setenv("AI_EFFORT_CREATIVE", "high")
    custom = Settings(_env_file=None)
    assert (custom.ai_model_reply, custom.ai_effort_creative) == ("claude-sonnet-5", "high")

    monkeypatch.setenv("AI_EFFORT_FAST", "turbo")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    ("model", "has_fallback"),
    [
        ("claude-fable-5-1", True),
        ("claude-opus-5-5", True),
        ("claude-opus-5", True),
        ("claude-sonnet-5-5", True),
        ("claude-haiku-5-5", False),
        ("claude-sonnet-5", False),
        ("modelo-do-ambiente", False),
    ],
)
def test_server_fallback_only_on_supported_models(model: str, has_fallback: bool) -> None:
    expected = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"} if has_fallback else {}
    assert ai_router.model_options(model) == expected


@pytest.mark.parametrize(
    ("model", "supported"),
    [("claude-sonnet-5-5", True), ("claude-opus-5-5", True), ("claude-fable-5-1", True), ("claude-haiku-5-5", False),
     ("claude-sonnet-5", False)],
)
def test_mid_conversation_system_messages_only_where_the_model_accepts(model: str, supported: bool) -> None:
    assert ai_router.supports_system_messages(model) is supported


# ---------- o pedido ----------

@pytest.mark.parametrize(
    "task", ["owner_chat", "site_read", "customer_reply", "watch", "carousel", "carousel_premium", "doc_extract"]
)
def test_request_shape_follows_the_model_rules(monkeypatch, task: str) -> None:
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    assert call(task).value == "ok"

    request = messages.calls[0]
    r = route(task)
    assert request["model"] == r.model
    assert request["max_tokens"] == r.max_tokens  # teto por tarefa, no lugar dos 16 mil para tudo
    assert request["output_config"] == {"effort": r.effort, "format": {"type": "json_schema", "schema": ECHO_SCHEMA}}
    # As instruções fixas, iguais para todas as empresas: 1 hora onde o prefixo volta muito, 5 minutos nas raras.
    fixed_marker = EPHEMERAL_1H if ai_router.CACHE_TTLS[task][0] == "1h" else EPHEMERAL
    assert request["system"] == [
        {"type": "text", "text": "Regras fixas da Mira", "cache_control": fixed_marker},
        {"type": "text", "text": f"{ai_router.CONTEXT_HEADER}\n<dados>\n{CONTEXT_TEXT}\n</dados>"},
    ]
    assert request["messages"] == [{"role": "user", "content": USER_TEXT}]
    for forbidden in ("thinking", "temperature", "top_p", "top_k", "tool_choice", "tools"):
        assert forbidden not in request
    assert ("fallbacks" in request) == (r.model != "claude-haiku-5-5")
    # Só a conversa com o dono tem várias rodadas: lá a marca automática põe contexto e histórico em cache.
    assert request.get("cache_control") == (EPHEMERAL if task == "owner_chat" else None)


def _markers(request: dict) -> int:
    return sum("cache_control" in block for block in request["system"]) + ("cache_control" in request)


def test_owner_chat_caches_in_layers_from_stable_to_volatile(monkeypatch) -> None:
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    call("owner_chat", playbook=PLAYBOOK_TEXT, snapshot=SNAPSHOT_TEXT)
    request = messages.calls[0]
    assert request["system"] == [
        {"type": "text", "text": "Regras fixas da Mira", "cache_control": EPHEMERAL_1H},  # marca 1: todas as empresas
        {"type": "text", "text": PLAYBOOK_TEXT, "cache_control": EPHEMERAL_1H},  # marca 2: o mesmo ramo
        {
            "type": "text",
            "text": f"{ai_router.CONTEXT_HEADER}\n<dados>\n{SNAPSHOT_TEXT}\n</dados>",
            "cache_control": EPHEMERAL,
        },  # marca 3: a foto da empresa, congelada por conversa (5 minutos até as medidas mostrarem que 1h paga)
        {"type": "text", "text": f"{ai_router.CONTEXT_HEADER}\n<dados>\n{CONTEXT_TEXT}\n</dados>"},  # sem marca
    ]
    assert request["cache_control"] == EPHEMERAL  # a conversa: marca automática no fim
    assert _markers(request) == 4  # o máximo que a API aceita


def test_customer_reply_caches_the_company_snapshot(monkeypatch) -> None:
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    call("customer_reply", context=None, snapshot=SNAPSHOT_TEXT)
    system = messages.calls[0]["system"]
    # As instruções fixas e a foto pública (que volta várias vezes por hora numa empresa): 1 hora.
    assert [block.get("cache_control") for block in system] == [EPHEMERAL_1H, EPHEMERAL_1H]
    assert system[1]["text"].startswith(ai_router.CONTEXT_HEADER)
    assert "cache_control" not in messages.calls[0]


@pytest.mark.parametrize("task", ["carousel", "carousel_premium", "watch", "site_read"])
def test_rare_or_short_calls_do_not_pay_to_write_the_snapshot_in_the_cache(monkeypatch, task: str) -> None:
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    call(task, context=None, snapshot=SNAPSHOT_TEXT)
    system = messages.calls[0]["system"]
    assert [block.get("cache_control") for block in system] == [EPHEMERAL, None]


def test_the_cached_prefix_is_identical_in_two_calls(monkeypatch) -> None:
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    first = [{"role": "user", "content": "Primeira pergunta"}]
    second = [*first, {"role": "assistant", "content": "Resposta"}, {"role": "user", "content": "Segunda pergunta"}]
    call("owner_chat", messages=first, context=None, playbook=PLAYBOOK_TEXT, snapshot=SNAPSHOT_TEXT)
    call("owner_chat", messages=second, context=None, playbook=PLAYBOOK_TEXT, snapshot=SNAPSHOT_TEXT)
    a, b = messages.calls
    # Byte a byte: o que vem antes da conversa não muda, e a conversa só cresce no fim.
    for key in ("model", "max_tokens", "output_config", "system", "cache_control"):
        assert json.dumps(a[key], ensure_ascii=False) == json.dumps(b[key], ensure_ascii=False), key
    assert b["messages"][: len(a["messages"])] == a["messages"]


def test_tools_are_passed_and_context_is_optional(monkeypatch) -> None:
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    tool = {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 3, "allowed_domains": ["example.com"]}
    call("site_read", context=None, tools=[tool])
    request = messages.calls[0]
    assert request["tools"] == [tool]
    assert len(request["system"]) == 1


# ---------- a chamada ----------

@pytest.mark.parametrize("task", ["owner_chat", "site_read", "customer_reply", "watch", "carousel"])
def test_each_call_uses_the_client_of_its_tier(monkeypatch, task: str) -> None:
    tiers: list[str] = []
    messages = FakeMessages(ai_response({"value": "ok"}))

    def make_client(tier: str) -> SimpleNamespace:
        tiers.append(tier)
        return SimpleNamespace(beta=SimpleNamespace(messages=messages))

    monkeypatch.setattr(ai_router, "make_client", make_client)
    call(task)
    assert tiers == [route(task).tier]


def test_refusal_raises_ai_refused(monkeypatch) -> None:
    fake_ai(monkeypatch, ai_response("", stop_reason="refusal"))
    with pytest.raises(AIRefused):
        call()


def test_pause_turn_sends_partial_content_back(monkeypatch) -> None:
    partial = [SimpleNamespace(type="server_tool_use", id="srvtoolu_1", name="web_fetch")]
    messages = fake_ai(monkeypatch, ai_response("", stop_reason="pause_turn", content=partial), ai_response({"value": "lido"}))
    assert call("site_read").value == "lido"
    assert len(messages.calls) == 2
    assert messages.calls[0]["messages"] == [{"role": "user", "content": USER_TEXT}]
    assert messages.calls[1]["messages"] == [
        {"role": "user", "content": USER_TEXT},
        {"role": "assistant", "content": partial},
    ]


def test_pause_turn_gives_up_after_max_rounds(monkeypatch) -> None:
    messages = fake_ai(monkeypatch, ai_response("", stop_reason="pause_turn", content=[]))
    with pytest.raises(AIInvalidOutput):
        call("site_read")
    assert len(messages.calls) == ai_router.MAX_ROUNDS == 3


@pytest.mark.parametrize(
    "response",
    [
        ai_response("não é json"),
        ai_response({"outro": "campo"}),
        ai_response({"value": "cortado"}, stop_reason="max_tokens"),
        ai_response("", content=[SimpleNamespace(type="thinking", thinking="")]),
    ],
)
def test_invalid_output_raises(monkeypatch, response) -> None:
    messages = fake_ai(monkeypatch, response)
    with pytest.raises(AIInvalidOutput):
        call()
    assert len(messages.calls) == 1  # o teto atingido é falha, e não se repete com o mesmo teto


def test_the_last_text_block_is_the_answer(monkeypatch) -> None:
    # Com o conselheiro, um texto pode vir antes da consulta; a resposta é sempre o último bloco de texto.
    content = [
        SimpleNamespace(type="thinking", thinking=""),
        SimpleNamespace(type="text", text='{"value": "primeiro"}'),
        SimpleNamespace(type="text", text='{"value": "segundo"}'),
    ]
    fake_ai(monkeypatch, ai_response("", content=content))
    assert call().value == "segundo"


def test_premium_retries_once_on_the_deep_model(monkeypatch, caplog) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-ant-segredo")
    messages = fake_ai(monkeypatch, api_error(anthropic.BadRequestError, 400), ai_response({"value": "criado"}))
    with caplog.at_level(logging.INFO, logger=ai_router.__name__):
        assert call("carousel_premium").value == "criado"

    assert [c["model"] for c in messages.calls] == ["claude-fable-5-1", settings.ai_model_deep]
    retry = messages.calls[1]
    assert retry["output_config"]["effort"] == settings.ai_effort_creative
    assert retry["fallbacks"] == "default"
    assert "retrying on deep tier" in caplog.text
    for secret in ("sk-ant-segredo", USER_TEXT, CONTEXT_TEXT, "Regras fixas"):
        assert secret not in caplog.text


def test_the_caller_learns_when_premium_ran_on_the_deep_model(monkeypatch) -> None:
    seen: list[str] = []
    fake_ai(monkeypatch, api_error(anthropic.BadRequestError, 400), ai_response({"value": "criado"}))
    call("carousel_premium", on_downgrade=seen.append)
    assert seen == [settings.ai_model_deep]

    fake_ai(monkeypatch, ai_response({"value": "criado"}))
    call("carousel_premium", on_downgrade=seen.append)
    assert seen == [settings.ai_model_deep]  # sem recusa, nada muda


def test_premium_retry_happens_only_once(monkeypatch) -> None:
    messages = fake_ai(monkeypatch, api_error(anthropic.BadRequestError, 400))
    with pytest.raises(AIUnavailable):
        call("carousel_premium")
    assert len(messages.calls) == 2


@pytest.mark.parametrize("task", ["owner_chat", "customer_reply", "watch", "carousel"])
def test_bad_request_on_other_models_is_not_retried(monkeypatch, task: str) -> None:
    # O carrossel comum já roda no Opus: um 400 ali é erro de verdade, sem nova tentativa.
    messages = fake_ai(monkeypatch, api_error(anthropic.BadRequestError, 400))
    with pytest.raises(AIUnavailable):
        call(task)
    assert len(messages.calls) == 1


@pytest.mark.parametrize(
    ("error", "message", "charged"),
    [
        (api_error(anthropic.RateLimitError, 429), ai_router.BUSY, False),
        (api_error(anthropic.InternalServerError, 500), ai_router.AIError.default, False),
        (api_error(anthropic.AuthenticationError, 401), ai_router.AIError.default, False),
        (connection_error(), ai_router.OFFLINE, False),
        # A espera acabou: não é "sem conexão", e a geração pode ter ido até o fim do outro lado.
        (timeout_error(), ai_router.SLOW, True),
    ],
)
def test_api_errors_become_friendly_unavailable(monkeypatch, error, message: str, charged: bool) -> None:
    messages = fake_ai(monkeypatch, error)
    with pytest.raises(AIUnavailable) as raised:
        call()
    assert str(raised.value) == message
    assert raised.value.charged is charged
    assert isinstance(raised.value, AITimeout) is (message == ai_router.SLOW)
    assert len(messages.calls) == 1  # novas tentativas ficam por conta do SDK, conforme o nível


def test_refusals_and_invalid_outputs_count_as_charged(monkeypatch) -> None:
    fake_ai(monkeypatch, ai_response("", stop_reason="refusal"))
    with pytest.raises(AIRefused) as refused:
        call()
    fake_ai(monkeypatch, ai_response("não é json"))
    with pytest.raises(AIInvalidOutput) as invalid:
        call()
    assert refused.value.charged and invalid.value.charged


def test_status_errors_log_status_and_request_id_only(monkeypatch, caplog) -> None:
    fake_ai(monkeypatch, api_error(anthropic.InternalServerError, 500))
    with caplog.at_level(logging.INFO, logger=ai_router.__name__), pytest.raises(AIUnavailable):
        call()
    assert "status=500 request_id=req_test" in caplog.text
    assert USER_TEXT not in caplog.text and CONTEXT_TEXT not in caplog.text


def test_calls_are_logged_with_usage_and_without_content(monkeypatch, caplog) -> None:
    fake_ai(monkeypatch, ai_response({"value": USER_TEXT}))
    with caplog.at_level(logging.INFO, logger=ai_router.__name__):
        call("customer_reply")
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("ai call"))
    for part in ("task=customer_reply", "tier=reply", "model=claude-haiku-5-5", "served_by=served-model",
                 "stop_reason=end_turn", "input_tokens=120", "output_tokens=40", "cost_micro_usd=32"):
        assert part in line
    assert USER_TEXT not in caplog.text and CONTEXT_TEXT not in caplog.text


@pytest.mark.parametrize(
    ("tier", "seconds", "retries"),
    [("fast", 30.0, 1), ("reply", 60.0, 1), ("deep", 600.0, 1), ("creative", 600.0, 0)],
)
def test_client_timeout_and_retries_per_tier(monkeypatch, tier: str, seconds: float, retries: int) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    client = ai_router.make_client(tier)
    assert isinstance(client, anthropic.Anthropic)
    # Sem streaming, a resposta só chega no fim: deep e creative esperam o pior caso do SDK para 16 mil tokens.
    assert client.timeout == anthropic.Timeout(seconds, connect=5.0)
    assert client.max_retries == retries


# ---------- o registro de cada chamada (ai_usage) ----------

def _no_content(row: AIUsage) -> None:
    for column in AIUsage.__table__.columns:
        value = getattr(row, column.key)
        if isinstance(value, str):
            for secret in (USER_TEXT, CONTEXT_TEXT, "FATO-DA-FOTO", "ROTEIRO-PRIVADO", "Regras fixas"):
                assert secret not in value, column.key


def test_each_call_becomes_one_usage_row_with_cost_and_no_content(monkeypatch, db, wid) -> None:
    monkeypatch.setattr(settings, "app_release", "v1.2.3")
    fake_ai(monkeypatch, ai_response({"value": USER_TEXT}))
    call("owner_chat", db=db, workspace_id=wid, plan="pro", snapshot=SNAPSHOT_TEXT, playbook=PLAYBOOK_TEXT,
         prompt_version="mira@1:abcdef12", playbook_version="restaurante@1")

    [row] = usage_rows(db)
    assert (row.workspace_id, row.task, row.tier, row.effort) == (wid, "owner_chat", "deep", "medium")
    assert (row.model_requested, row.model_served) == ("claude-sonnet-5-5", "served-model")
    assert (row.input_tokens, row.output_tokens, row.cache_read_tokens, row.cache_write_5m_tokens) == (120, 40, 0, 0)
    # Sonnet 5.5: 120 de entrada × US$ 2 + 40 de saída × US$ 10 por milhão = 640 micro-dólares.
    assert row.cost_micro_usd == 640
    assert (row.outcome, row.stop_reason, row.batch) == ("ok", "end_turn", False)
    assert (row.prompt_version, row.playbook_version, row.release) == ("mira@1:abcdef12", "restaurante@1", "v1.2.3")
    assert row.latency_ms is not None and row.latency_ms >= 0
    assert row.created_at is not None
    _no_content(row)


def test_cache_tokens_are_recorded_and_priced(monkeypatch, db, wid) -> None:
    response = ai_response({"value": "ok"})
    response.usage = SimpleNamespace(
        input_tokens=50,
        output_tokens=100,
        cache_read_input_tokens=4_000,
        cache_creation_input_tokens=1_500,
        cache_creation=SimpleNamespace(ephemeral_5m_input_tokens=1_000, ephemeral_1h_input_tokens=500),
    )
    fake_ai(monkeypatch, response)
    call("customer_reply", db=db, workspace_id=wid)
    [row] = usage_rows(db)
    assert (row.cache_read_tokens, row.cache_write_5m_tokens, row.cache_write_1h_tokens) == (4_000, 1_000, 500)
    expected = pricing.cost_micro_usd(
        "claude-haiku-5-5",
        pricing.TokenUsage(input=50, output=100, cache_read=4_000, cache_write_5m=1_000, cache_write_1h=500),
    )
    assert row.cost_micro_usd == expected == round(50 * 0.1 + 100 * 0.5 + 4_000 * 0.01 + 1_000 * 0.125 + 500 * 0.2)


@pytest.mark.parametrize(
    ("error", "outcome"),
    [
        (api_error(anthropic.RateLimitError, 429), "rate_limited"),
        (api_error(anthropic.InternalServerError, 500), "api_error"),
        (api_error(anthropic.BadRequestError, 400), "rejected"),
        (connection_error(), "offline"),
        (timeout_error(), "timeout"),
    ],
)
def test_failed_calls_are_recorded_too(monkeypatch, db, wid, error, outcome: str) -> None:
    fake_ai(monkeypatch, error)
    with pytest.raises(AIUnavailable):
        call("watch", db=db, workspace_id=wid)
    [row] = usage_rows(db)
    assert (row.outcome, row.cost_micro_usd, row.input_tokens, row.model_served) == (outcome, 0, 0, None)
    if outcome not in ("offline", "timeout"):
        assert row.request_id == "req_test"


@pytest.mark.parametrize(
    ("responses", "outcomes", "error"),
    [
        ([ai_response("", stop_reason="refusal")], ["refusal"], AIRefused),
        ([ai_response("não é json")], ["invalid"], AIInvalidOutput),
        ([ai_response({"value": "x"}, stop_reason="max_tokens")], ["truncated"], AIInvalidOutput),
        ([ai_response("", stop_reason="pause_turn", content=[]), ai_response({"value": "x"})], ["paused", "ok"], None),
    ],
)
def test_every_round_is_recorded_with_its_outcome(monkeypatch, db, wid, responses, outcomes, error) -> None:
    fake_ai(monkeypatch, *responses)
    if error is None:
        call("site_read", db=db, workspace_id=wid)
    else:
        with pytest.raises(error):
            call("site_read", db=db, workspace_id=wid)
    rows = usage_rows(db)
    assert [row.outcome for row in rows] == outcomes
    assert all(row.cost_micro_usd > 0 for row in rows)  # a resposta chegou: os tokens contam


def test_premium_fallback_records_both_attempts(monkeypatch, db, wid) -> None:
    fake_ai(monkeypatch, api_error(anthropic.BadRequestError, 400), ai_response({"value": "criado"}))
    call("carousel_premium", db=db, workspace_id=wid)
    rows = usage_rows(db)
    assert [(r.model_requested, r.outcome) for r in rows] == [("claude-fable-5-1", "rejected"), ("claude-opus-5-5", "ok")]
    assert rows[1].cost_micro_usd == 120 * 4 + 40 * 20


def test_cost_follows_the_served_model_and_adds_declined_attempts(monkeypatch, db, wid) -> None:
    # O fallback do servidor: o Opus 5.5 recusou (fica em `iterations`) e o Opus 5 respondeu (o `usage` de cima).
    response = ai_response({"value": "ok"})
    response.model = "claude-opus-5"
    response.usage.iterations = [
        SimpleNamespace(type="message", model="claude-opus-5-5", input_tokens=1_000, output_tokens=10,
                        cache_read_input_tokens=0, cache_creation_input_tokens=0),
        SimpleNamespace(type="fallback_message", model="claude-opus-5", input_tokens=120, output_tokens=40,
                        cache_read_input_tokens=0, cache_creation_input_tokens=0),
    ]
    fake_ai(monkeypatch, response)
    call("site_read", db=db, workspace_id=wid)
    [row] = usage_rows(db)
    assert row.model_served == "claude-opus-5"
    assert row.cost_micro_usd == (120 * 5 + 40 * 25) + (1_000 * 4 + 10 * 20)


def test_batch_tier_is_recorded_at_half_price(monkeypatch, db, wid) -> None:
    response = ai_response({"value": "ok"})
    response.usage.service_tier = "batch"
    fake_ai(monkeypatch, response)
    call("weekly_review", db=db, workspace_id=wid)
    [row] = usage_rows(db)
    assert row.batch is True
    assert row.cost_micro_usd == (120 * 4 + 40 * 20) // 2


def test_unknown_model_is_recorded_with_zero_cost_and_a_warning(monkeypatch, db, wid, caplog) -> None:
    monkeypatch.setattr(settings, "ai_model_fast", "modelo-do-ambiente")
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    with caplog.at_level(logging.WARNING, logger=ai_router.__name__):
        call("watch", db=db, workspace_id=wid)
    [row] = usage_rows(db)
    assert (row.model_requested, row.cost_micro_usd) == ("modelo-do-ambiente", 0)
    assert "ai price unknown model=modelo-do-ambiente" in caplog.text


def test_the_session_company_pays_and_its_plan_picks_the_model(monkeypatch, db, session_factory) -> None:
    free = make_company(db, email="gratis@example.com", plan="free")
    db.commit()
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    with session_factory() as request_db, ai_router.billing(request_db, workspace_id=free.workspace_id, plan="free"):
        assert ai_router.current_billing().workspace_id == free.workspace_id
        call("owner_chat")  # quem chama não diz nada: vale a empresa da sessão
    assert ai_router.current_billing() is None
    assert messages.calls[0]["model"] == "claude-haiku-5-5"
    [row] = usage_rows(db)
    assert (row.workspace_id, row.model_requested, row.tier) == (free.workspace_id, "claude-haiku-5-5", "reply")


def test_explicit_company_and_plan_win_over_the_session(monkeypatch, db, wid, session_factory) -> None:
    other = make_company(db, email="outra@example.com", plan="free")
    db.commit()
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    with session_factory() as request_db, ai_router.billing(request_db, workspace_id=other.workspace_id, plan="free"):
        call("owner_chat", db=db, workspace_id=wid, plan="studio")
    assert messages.calls[0]["model"] == "claude-sonnet-5-5"
    assert [row.workspace_id for row in usage_rows(db)] == [wid]


def test_without_a_database_the_call_only_goes_to_the_log(monkeypatch, db) -> None:
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    assert call("watch").value == "ok"
    assert usage_rows(db) == []


def test_a_company_deleted_during_the_call_does_not_break_the_answer(monkeypatch, db, caplog) -> None:
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    with caplog.at_level(logging.WARNING, logger=ai_router.__name__):
        assert call("watch", db=db, workspace_id=987_654).value == "ok"  # chave estrangeira sem empresa
    assert usage_rows(db) == []
    assert "ai usage not recorded task=watch workspace_id=987654" in caplog.text


def test_usage_rows_older_than_90_days_are_purged(db, wid) -> None:
    now = now_utc()
    for days in (91, 89):
        db.add(AIUsage(workspace_id=wid, task="watch", tier="fast", model_requested="m", outcome="ok",
                       created_at=now - timedelta(days=days)))
    db.commit()
    assert ai_router.purge_old_usage(db, now=now) == 1
    db.commit()
    assert [round((now - row.created_at).days) for row in usage_rows(db)] == [89]


# ---------- esquemas ----------

def _assert_strict(schema) -> None:
    if isinstance(schema, dict):
        if schema.get("type") == "object":
            assert schema.get("additionalProperties") is False
            assert set(schema["required"]) == set(schema["properties"])
        for unsupported in ("minLength", "maxLength", "minItems", "maxItems", "minimum", "maximum"):
            assert unsupported not in schema
        for value in schema.values():
            _assert_strict(value)
    elif isinstance(schema, list):
        for item in schema:
            _assert_strict(item)


@pytest.mark.parametrize("schema", [TURN_SCHEMA, SITE_SCHEMA, REPLY_SCHEMA, CAROUSEL_SCHEMA])
def test_output_schemas_are_strict(schema) -> None:
    _assert_strict(schema)
