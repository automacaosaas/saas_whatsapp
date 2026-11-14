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


# ---------- a lua do mês da empresa (spend.py) ----------

PRO_ALLOWANCE = 3_000_000  # plans.PLAN_ALLOWANCE_MICRO_USD["pro"], interno


def _counter(db, workspace_id: int):
    from app.models.ai_usage import WorkspaceSpendCounter

    db.expire_all()
    return db.scalar(select(WorkspaceSpendCounter).where(WorkspaceSpendCounter.workspace_id == workspace_id))


def _fill(db, workspace_id: int, micro: int, category: str = "chat") -> None:
    from app.services.business import spend

    spend.add_cost(db, workspace_id=workspace_id, period=spend.period_for(), category=category, micro_usd=micro)
    db.commit()


def test_each_call_fills_the_company_moon_in_the_same_transaction(monkeypatch, db, wid) -> None:
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    call("owner_chat", db=db, workspace_id=wid, plan="pro")
    counter = _counter(db, wid)
    assert (counter.counted_micro_usd, counter.chat_micro_usd, counter.system_micro_usd) == (640, 640, 0)
    assert counter.reserved_micro_usd == 0  # a reserva saiu no fim
    call("watch", db=db, workspace_id=wid, plan="pro")  # o vigia nunca enche a lua
    counter = _counter(db, wid)
    assert (counter.counted_micro_usd, counter.system_micro_usd) == (640, 32)


def test_shared_layer_writes_are_metered_as_reads_in_the_router(monkeypatch, db, wid) -> None:
    response = ai_response({"value": "ok"})
    response.usage = SimpleNamespace(
        input_tokens=100,
        output_tokens=50,
        cache_read_input_tokens=0,
        cache_creation_input_tokens=9_000,
        cache_creation=SimpleNamespace(ephemeral_5m_input_tokens=0, ephemeral_1h_input_tokens=9_000),
    )
    fake_ai(monkeypatch, response)
    call("owner_chat", db=db, workspace_id=wid, plan="pro")
    [row] = usage_rows(db)
    counter = _counter(db, wid)
    # A gravação de 1 hora das camadas comuns é da plataforma: a empresa paga como leitura, o resto vai para system.
    assert row.cost_micro_usd == 100 * 2 + 50 * 10 + 9_000 * 4
    assert counter.chat_micro_usd == row.cost_micro_usd - 9_000 * 39 // 10
    assert counter.chat_micro_usd + counter.system_micro_usd == row.cost_micro_usd


def test_economy_mode_routes_owner_chat_to_haiku(monkeypatch, db, wid) -> None:
    _fill(db, wid, PRO_ALLOWANCE)  # a lua do Pro cheia: modo econômico
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    call("owner_chat", db=db, workspace_id=wid, plan="pro")
    call("owner_chat", db=db, workspace_id=wid, plan="pro", economy=True)  # o histórico já montado para o Haiku
    assert [(c["model"], c["output_config"]["effort"], c["max_tokens"]) for c in messages.calls] == [
        ("claude-haiku-5-5", "low", 4_000)
    ] * 2
    assert [row.model_requested for row in usage_rows(db)] == ["claude-haiku-5-5"] * 2
    assert _counter(db, wid).counted_micro_usd == PRO_ALLOWANCE + 2 * 32


def test_economy_refuses_the_second_step_and_site_reads(monkeypatch, db, wid) -> None:
    _fill(db, wid, PRO_ALLOWANCE + 1)
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    for task, extra in (("customer_reply", {"escalated": True}), ("site_read", {}), ("deep_think", {})):
        with pytest.raises(ai_router.AIUsagePaused) as raised:
            call(task, db=db, workspace_id=wid, plan="pro", **extra)
        assert raised.value.reason == "economy" and raised.value.usage_state == "economy"
        assert raised.value.charged is False
    assert messages.calls == [] and usage_rows(db) == []
    assert call("customer_reply", db=db, workspace_id=wid, plan="pro").value == "ok"  # o primeiro degrau segue


def test_hard_stop_never_calls_the_api_and_charges_nothing(monkeypatch, db, wid) -> None:
    _fill(db, wid, PRO_ALLOWANCE * 115 // 100)
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    with pytest.raises(ai_router.AIUsagePaused) as raised:
        call("owner_chat", db=db, workspace_id=wid, plan="pro")
    assert raised.value.charged is False and raised.value.usage_state == "paused"
    assert str(raised.value).startswith("O uso de ")
    assert messages.calls == [] and usage_rows(db) == []
    assert _counter(db, wid).reserved_micro_usd == 0
    # Os carrosséis contam à parte: a lua cheia não para o Criar.
    assert call("carousel", db=db, workspace_id=wid, plan="studio").value == "ok"


def test_economy_answers_right_up_to_the_cap_and_only_then_pauses(monkeypatch, db, wid) -> None:
    """Logo abaixo do teto a reserva de uma resposta no Haiku (5.200) já não cabe inteira, mas a lua ainda diz "modo
    econômico": a chamada entra. Só com o gasto assentado no teto vem a pausa (e a API não é mais chamada)."""
    cap = PRO_ALLOWANCE * 115 // 100
    _fill(db, wid, cap - 40)
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}), ai_response({"value": "ok"}))
    assert call("owner_chat", db=db, workspace_id=wid, plan="pro").value == "ok"
    assert [c["model"] for c in messages.calls] == ["claude-haiku-5-5"]
    counter = _counter(db, wid)
    assert (counter.counted_micro_usd, counter.reserved_micro_usd) == (cap - 8, 0)  # 32 micro-dólares no Haiku
    assert call("owner_chat", db=db, workspace_id=wid, plan="pro", economy=True).value == "ok"
    assert _counter(db, wid).counted_micro_usd == cap + 24  # passou do teto só pelo custo da última chamada
    with pytest.raises(ai_router.AIUsagePaused) as raised:
        call("owner_chat", db=db, workspace_id=wid, plan="pro", economy=True)
    assert raised.value.usage_state == "paused" and len(messages.calls) == 2


def test_calls_in_flight_make_the_next_one_busy_never_month_over(monkeypatch, db, wid) -> None:
    """Outra chamada da empresa em curso segura o espaço que falta: a recusa é "muitos pedidos agora" (nada gerado, o
    trilho volta), nunca "o uso do mês acabou": o gasto assentado, que é o que a lua mostra, não chegou à linha."""
    from app.services.business import spend

    _fill(db, wid, PRO_ALLOWANCE * 90 // 100)
    reading = spend.admit(
        db.get_bind(), workspace_id=wid, plan="pro", task="site_read", normal_hold=720_000, prefer="auto"
    )
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    for task, extra in (("owner_chat", {"economy": False}), ("site_read", {})):
        with pytest.raises(AIUnavailable) as raised:
            call(task, db=db, workspace_id=wid, plan="pro", **extra)
        assert not isinstance(raised.value, ai_router.AIUsagePaused)
        assert (str(raised.value), raised.value.charged) == (ai_router.BUSY, False)
    assert messages.calls == [] and usage_rows(db) == []
    assert _counter(db, wid).reserved_micro_usd == 720_000  # só a reserva da leitura em curso
    spend.release(db.get_bind(), reading)
    assert call("owner_chat", db=db, workspace_id=wid, plan="pro", economy=False).value == "ok"
    assert [c["model"] for c in messages.calls] == ["claude-sonnet-5-5"]


@pytest.mark.parametrize(
    ("start", "line", "cost"),
    [
        # Na borda de 100%: a última chamada no modelo normal (640) pode passar do incluído; as outras vão no Haiku.
        (PRO_ALLOWANCE - 500, PRO_ALLOWANCE, 640),
        # Na borda de 115%: só chamadas no Haiku (32 cada); a última a entrar passa do teto pelo custo dela.
        (PRO_ALLOWANCE * 115 // 100 - 500, PRO_ALLOWANCE * 115 // 100, 32),
    ],
)
def test_many_calls_at_once_never_pass_a_line_by_more_than_one_call(
    monkeypatch, session_factory, db, wid, start, line, cost
) -> None:
    """12 pedidos ao mesmo tempo, 5 vezes cada, pela porta de verdade (run_structured): o gasto assentado nunca passa
    da linha (o incluído ou o teto) por mais que o custo de uma chamada, nenhuma reserva sobra, e quem não entrou
    recebeu "ocupado" ou a pausa, nunca um erro."""
    import threading
    import time

    from app.services.business import spend

    _fill(db, wid, start)
    cap = PRO_ALLOWANCE * 115 // 100
    lock = threading.Lock()
    models: list[str] = []

    class Slow:
        def create(self, **kwargs):
            time.sleep(0.02)  # as chamadas se cruzam
            with lock:
                models.append(kwargs["model"])
            return ai_response({"value": "ok"})

    monkeypatch.setattr(ai_router, "make_client", lambda tier: SimpleNamespace(beta=SimpleNamespace(messages=Slow())))
    bind = session_factory.kw["bind"]
    refused: list[str] = []
    errors: list[BaseException] = []
    barrier = threading.Barrier(12)

    def ask() -> None:
        try:
            barrier.wait()
            for _ in range(5):
                try:
                    with session_factory() as session:
                        call("owner_chat", db=session, workspace_id=wid, plan="pro")
                except ai_router.AIUsagePaused as exc:
                    refused.append(exc.usage_state)
                except AIUnavailable as exc:
                    assert str(exc) == ai_router.BUSY
                    refused.append("busy")
        except BaseException as exc:  # noqa: BLE001 - o teste mostra qualquer falha da thread
            errors.append(exc)

    workers = [threading.Thread(target=ask) for _ in range(12)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=180)

    assert errors == [] and bind is not None
    assert len(models) + len(refused) == 60 and set(refused) <= {"busy", "paused"}
    counter = _counter(db, wid)
    assert counter.reserved_micro_usd == 0  # toda reserva saiu
    spent_now = start + sum(640 if model == "claude-sonnet-5-5" else 32 for model in models)
    assert counter.counted_micro_usd == spent_now  # cada chamada que gerou foi medida, e só elas
    assert len(usage_rows(db)) == len(models)
    if line == PRO_ALLOWANCE:
        # No modelo normal só entra quem encontrou o assentado + as reservas abaixo do incluído: no máximo uma passa.
        normal = models.count("claude-sonnet-5-5")
        assert normal >= 1 and start + normal * 640 < PRO_ALLOWANCE + 640
        assert counter.counted_micro_usd < cap and "paused" not in refused
    else:
        assert set(models) == {"claude-haiku-5-5"}
        assert counter.counted_micro_usd < cap + cost  # nunca além do teto mais o custo de uma chamada
        assert ("paused" in refused) == (counter.counted_micro_usd >= cap)  # pausa só com o assentado no teto
        # Depois da correria, um pedido por vez: responde até o assentado chegar ao teto (sem zona morta) e só
        # então vem a pausa, com a lua já dizendo "pausado".
        for _ in range(40):
            try:
                call("owner_chat", db=db, workspace_id=wid, plan="pro")
            except ai_router.AIUsagePaused as exc:
                assert exc.usage_state == "paused"
                break
        else:
            raise AssertionError("o mês nunca pausou")
        counter = _counter(db, wid)
        assert cap <= counter.counted_micro_usd < cap + cost  # passou do teto só pelo custo da última
        assert counter.reserved_micro_usd == 0 and spend.mode(db, wid, "pro") == "stop"


def test_hold_is_released_after_success_errors_and_the_budget_gate(monkeypatch, db, wid) -> None:
    from app.services.business import ai_budget

    for outcome, error in (
        (ai_response({"value": "ok"}), None),
        (api_error(anthropic.InternalServerError, 500), AIUnavailable),
        (ai_response("", stop_reason="refusal"), AIRefused),
        (timeout_error(), AITimeout),
    ):
        fake_ai(monkeypatch, outcome)
        if error is None:
            call("owner_chat", db=db, workspace_id=wid, plan="pro")
        else:
            with pytest.raises(error):
                call("owner_chat", db=db, workspace_id=wid, plan="pro")
        assert _counter(db, wid).reserved_micro_usd == 0
    ai_budget.trip(30, reason="test")
    with pytest.raises(ai_router.AIBudgetExceeded):
        call("owner_chat", db=db, workspace_id=wid, plan="pro")
    counter = _counter(db, wid)
    assert counter.reserved_micro_usd == 0
    # A recusa fica por nossa conta (dentro da cortesia do mês das chamadas que falharam), fora da lua da empresa.
    assert counter.counted_micro_usd == 640 and counter.system_micro_usd == 640
    assert counter.courtesy_micro_usd == 640


# ---------- a chamada que falha: por nossa conta só até a cortesia do mês (5% do incluído) ----------

PRO_COURTESY = PRO_ALLOWANCE // 20


def _cut_off(output_tokens: int = 8_000) -> SimpleNamespace:
    """Uma resposta cortada no teto de tokens: a saída inteira foi gerada (e cobrada), e nada serve."""
    response = ai_response({"value": "x"}, stop_reason="max_tokens")
    response.usage = SimpleNamespace(
        input_tokens=800, output_tokens=output_tokens, cache_read_input_tokens=0, cache_creation_input_tokens=0
    )
    return response


def test_cut_off_answers_are_free_only_up_to_the_courtesy(monkeypatch, db, wid) -> None:
    """O achado da revisão: três conversas cortadas no teto (8.000 tokens do Sonnet) custavam 8% do mês do Pro, a lua
    ficava em 0% e nada limitava a quarta, a centésima, a milésima. Agora a primeira (81.600) cabe na cortesia de 150.000 e a segunda já
    enche a lua."""
    cost = 800 * 2 + 8_000 * 10  # Sonnet 5.5
    fake_ai(monkeypatch, _cut_off())
    with pytest.raises(AIInvalidOutput):
        call("owner_chat", db=db, workspace_id=wid, plan="pro")
    counter = _counter(db, wid)
    assert cost < PRO_COURTESY < 2 * cost
    assert (counter.counted_micro_usd, counter.courtesy_micro_usd) == (0, cost)  # abaixo da cortesia
    with pytest.raises(AIInvalidOutput):
        call("owner_chat", db=db, workspace_id=wid, plan="pro")
    counter = _counter(db, wid)
    beyond = 2 * cost - PRO_COURTESY
    assert (counter.counted_micro_usd, counter.chat_micro_usd) == (beyond, beyond)  # só o que passou da cortesia
    assert (counter.courtesy_micro_usd, counter.system_micro_usd) == (PRO_COURTESY, PRO_COURTESY)
    for more in (1, 2, 3):
        with pytest.raises(AIInvalidOutput):
            call("owner_chat", db=db, workspace_id=wid, plan="pro")
        counter = _counter(db, wid)
        assert counter.counted_micro_usd == beyond + more * cost  # acima da cortesia, cada falha conta inteira
    assert (counter.courtesy_micro_usd, counter.reserved_micro_usd) == (PRO_COURTESY, 0)
    assert [row.outcome for row in usage_rows(db)] == ["truncated"] * 5
    assert sum(row.cost_micro_usd for row in usage_rows(db)) == counter.counted_micro_usd + counter.system_micro_usd


def test_failed_calls_reach_the_economy_mode_and_the_pause_like_any_call(monkeypatch, db, wid) -> None:
    """O pior caso tem fim: com a cortesia gasta, as respostas cortadas levam a lua ao teto e a admissão passa a
    recusar (AIUsagePaused, sem chamar a API). Antes, a conta seguia de graça até o trilho de 3.000 pedidos."""
    from app.services.business import spend

    cap = PRO_ALLOWANCE * 115 // 100
    spend.add_call_cost(
        db, workspace_id=wid, period=spend.period_for(), task="owner_chat", origin="request", outcome="truncated",
        micro_usd=PRO_COURTESY, plan="pro",
    )
    db.commit()
    _fill(db, wid, PRO_ALLOWANCE - 100_000)
    messages = fake_ai(monkeypatch, _cut_off())
    models: list[str] = []
    for _ in range(200):
        try:
            call("owner_chat", db=db, workspace_id=wid, plan="pro")
        except AIInvalidOutput:
            models.append(messages.calls[-1]["model"])
        except ai_router.AIUsagePaused as exc:
            assert exc.usage_state == "paused"
            break
    else:
        raise AssertionError("as falhas nunca pausaram o mês")
    counter = _counter(db, wid)
    # Duas no Sonnet (81.600 cada) passam de 100%; daí em diante o modo econômico (Haiku: 4.080 cada) até o teto.
    assert models[:2] == ["claude-sonnet-5-5"] * 2 and set(models[2:]) == {"claude-haiku-5-5"}
    assert cap <= counter.counted_micro_usd < cap + 4_080
    assert (counter.courtesy_micro_usd, counter.reserved_micro_usd) == (PRO_COURTESY, 0)
    assert spend.mode(db, wid, "pro") == "stop" and len(messages.calls) == len(models)


@pytest.mark.parametrize(
    ("task", "response", "error", "outcome", "column"),
    [
        ("owner_chat", ai_response("", stop_reason="refusal"), AIRefused, "refusal", "chat_micro_usd"),
        ("customer_reply", ai_response("não é json"), AIInvalidOutput, "invalid", "chat_micro_usd"),
        ("doc_extract", ai_response({"value": "x"}, stop_reason="max_tokens"), AIInvalidOutput, "truncated",
         "documents_micro_usd"),
        ("site_read", ai_response("não é json"), AIInvalidOutput, "invalid", "site_micro_usd"),
    ],
)
def test_every_kind_of_failure_uses_the_courtesy_and_then_counts_in_its_own_part(
    monkeypatch, db, wid, task, response, error, outcome, column
) -> None:
    from app.services.business import spend

    fake_ai(monkeypatch, response)
    with pytest.raises(error):
        call(task, db=db, workspace_id=wid, plan="pro")
    [row] = usage_rows(db)
    counter = _counter(db, wid)
    assert row.outcome == outcome and row.cost_micro_usd > 0
    assert (counter.counted_micro_usd, counter.courtesy_micro_usd) == (0, row.cost_micro_usd)

    spend.add_call_cost(  # a cortesia do mês acaba
        db, workspace_id=wid, period=spend.period_for(), task="owner_chat", origin="request", outcome="truncated",
        micro_usd=PRO_COURTESY, plan="pro",
    )
    db.commit()
    before = _counter(db, wid)
    chat_before, part_before = before.counted_micro_usd, getattr(before, column)
    with pytest.raises(error):
        call(task, db=db, workspace_id=wid, plan="pro")
    counter = _counter(db, wid)
    assert getattr(counter, column) == part_before + row.cost_micro_usd  # conta na parte da tarefa que falhou
    assert counter.counted_micro_usd == chat_before + row.cost_micro_usd
    assert counter.courtesy_micro_usd == PRO_COURTESY and counter.reserved_micro_usd == 0


@pytest.mark.parametrize("plan", ["free", "studio"])
def test_the_courtesy_follows_the_plan_of_the_company(monkeypatch, db, plan) -> None:
    account = make_company(db, email=f"{plan}@example.com", plan=plan)
    db.commit()
    wid = account.workspace_id
    limit = {"free": 2_500, "studio": 262_500}[plan]
    fake_ai(monkeypatch, _cut_off(2_000))
    with pytest.raises(AIInvalidOutput):
        call("owner_chat", db=db, workspace_id=wid, plan=plan)
    [row] = usage_rows(db)
    counter = _counter(db, wid)
    forgiven = min(row.cost_micro_usd, limit)
    # Grátis (Haiku, 1.080 por resposta cortada): cabe na cortesia de 2.500. Studio (Sonnet, 21.600): cabe em 262.500.
    assert (counter.courtesy_micro_usd, counter.counted_micro_usd) == (forgiven, row.cost_micro_usd - forgiven)
    for _ in range(5):
        with pytest.raises(AIInvalidOutput):
            call("owner_chat", db=db, workspace_id=wid, plan=plan)
    counter = _counter(db, wid)
    total = sum(row.cost_micro_usd for row in usage_rows(db))
    assert counter.courtesy_micro_usd == min(total, limit)
    assert counter.counted_micro_usd == total - min(total, limit)
    assert (counter.counted_micro_usd > 0) == (plan == "free")  # no Grátis, a terceira falha já passa da cortesia


def test_failures_without_an_answer_and_failures_outside_the_moon_leave_the_courtesy_alone(
    monkeypatch, db, wid
) -> None:
    for outcome, error in (
        (api_error(anthropic.InternalServerError, 500), AIUnavailable),
        (timeout_error(), AITimeout),
        (connection_error(), AIUnavailable),
    ):
        fake_ai(monkeypatch, outcome)
        with pytest.raises(error):
            call("owner_chat", db=db, workspace_id=wid, plan="pro")
    assert _counter(db, wid) is None or _counter(db, wid).courtesy_micro_usd == 0  # sem resposta, sem custo medido
    fake_ai(monkeypatch, ai_response("", stop_reason="refusal"))
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 50.0)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    with pytest.raises(AIRefused):
        call("carousel", db=db, workspace_id=wid, plan="studio")  # os carrosséis contam à parte
    with pytest.raises(AIRefused):
        call("watch", db=db, workspace_id=wid, plan="pro")  # o vigia nunca enche a lua
    with pytest.raises(AIRefused):
        call("owner_chat", db=db, workspace_id=wid, plan="pro", origin="background")
    counter = _counter(db, wid)
    assert (counter.counted_micro_usd, counter.courtesy_micro_usd, counter.creation_micro_usd) == (0, 0, 0)
    assert counter.system_micro_usd == sum(row.cost_micro_usd for row in usage_rows(db)) > 0


def test_outcome_of_turns_a_valid_answer_that_did_not_serve_into_a_failed_call(monkeypatch, db, wid) -> None:
    """A leitura que não conseguiu ler o site devolve uma resposta válida (readable=false): quem chama diz que ela
    não serviu, a linha de ai_usage guarda o resultado e o gasto segue a regra das chamadas que falham."""
    fake_ai(monkeypatch, ai_response({"value": "nada"}), ai_response({"value": "serviu"}))
    verdict = lambda echo: "unreadable" if echo.value == "nada" else None  # noqa: E731
    assert call("site_read", db=db, workspace_id=wid, plan="pro", outcome_of=verdict).value == "nada"  # a resposta volta
    assert call("site_read", db=db, workspace_id=wid, plan="pro", outcome_of=verdict).value == "serviu"
    cost = 120 * 4 + 40 * 20  # Opus 5.5
    assert [(row.outcome, row.cost_micro_usd) for row in usage_rows(db)] == [("unreadable", cost), ("ok", cost)]
    counter = _counter(db, wid)
    assert (counter.courtesy_micro_usd, counter.system_micro_usd) == (cost, cost)  # a que não serviu: cortesia
    assert (counter.counted_micro_usd, counter.site_micro_usd) == (cost, cost)  # a que serviu: a lua


def test_a_failed_first_site_read_is_not_the_free_read(monkeypatch, db, wid, session_factory) -> None:
    """A rota passa category="system" na primeira leitura (por nossa conta). Só vale para a leitura que dá certo: a
    que falha usa a cortesia e, depois dela, conta na parte "site" da lua."""
    from app.services.business import spend

    cost = 120 * 4 + 40 * 20
    verdict = lambda echo: "unreadable"  # noqa: E731
    fake_ai(monkeypatch, ai_response({"value": "fora do ar"}))
    with session_factory() as request_db, ai_router.billing(request_db, workspace_id=wid, plan="pro", category="system"):
        call("site_read", outcome_of=verdict)
    counter = _counter(db, wid)
    assert (counter.counted_micro_usd, counter.courtesy_micro_usd, counter.system_micro_usd) == (0, cost, cost)
    spend.add_call_cost(
        db, workspace_id=wid, period=spend.period_for(), task="owner_chat", origin="request", outcome="truncated",
        micro_usd=PRO_COURTESY, plan="pro",
    )
    db.commit()
    with session_factory() as request_db, ai_router.billing(request_db, workspace_id=wid, plan="pro", category="system"):
        call("site_read", outcome_of=verdict)
        call("site_read")  # e a que dá certo continua por nossa conta, sem encher a lua
    counter = _counter(db, wid)
    # (A chamada que gastou o resto da cortesia passou dela pelos 1.280 da primeira falha: esses contaram em "chat".)
    assert (counter.site_micro_usd, counter.chat_micro_usd, counter.counted_micro_usd) == (cost, cost, 2 * cost)
    assert (counter.courtesy_micro_usd, counter.system_micro_usd) == (PRO_COURTESY, PRO_COURTESY + cost)


def test_many_failed_calls_at_once_forgive_exactly_the_courtesy(monkeypatch, session_factory, db, wid) -> None:
    """12 pedidos ao mesmo tempo, 2 respostas cortadas cada, pela porta de verdade: o que fica sem contar é exatamente
    a cortesia do mês, o resto enche a lua uma vez só e nenhuma reserva sobra."""
    import threading
    import time

    cost = 800 * 2 + 8_000 * 10

    class Slow:
        def create(self, **kwargs):
            time.sleep(0.02)  # as chamadas se cruzam
            return _cut_off()

    monkeypatch.setattr(ai_router, "make_client", lambda tier: SimpleNamespace(beta=SimpleNamespace(messages=Slow())))
    outcomes: list[str] = []
    errors: list[BaseException] = []
    lock = threading.Lock()
    barrier = threading.Barrier(12)

    def ask() -> None:
        try:
            barrier.wait()
            for _ in range(2):
                try:
                    with session_factory() as session:
                        call("owner_chat", db=session, workspace_id=wid, plan="pro", economy=False)
                except AIInvalidOutput:
                    result = "cut"
                except AIUnavailable as exc:  # ocupado: outra chamada segura o espaço perto da linha
                    assert str(exc) == ai_router.BUSY
                    result = "busy"
                with lock:
                    outcomes.append(result)
        except BaseException as exc:  # noqa: BLE001 - o teste mostra qualquer falha da thread
            errors.append(exc)

    workers = [threading.Thread(target=ask) for _ in range(12)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=180)

    assert errors == [] and len(outcomes) == 24
    cut = outcomes.count("cut")
    rows = usage_rows(db)
    counter = _counter(db, wid)
    assert cut == len(rows) >= 4 and all(row.outcome == "truncated" for row in rows)
    assert counter.reserved_micro_usd == 0
    assert counter.courtesy_micro_usd == PRO_COURTESY  # nem um micro-dólar a mais sem contar
    assert counter.counted_micro_usd == counter.chat_micro_usd == cut * cost - PRO_COURTESY
    assert counter.system_micro_usd == PRO_COURTESY


def test_workspace_spend_rides_the_usage_row_transaction(monkeypatch, db, wid) -> None:
    from sqlalchemy.exc import IntegrityError

    from app.services.business import spend

    real_add_cost = spend.add_cost

    def broken(*args, **kwargs):
        real_add_cost(*args, **kwargs)
        raise IntegrityError("INSERT", {}, Exception("quebrou"))

    monkeypatch.setattr(spend, "add_cost", broken)
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    assert call("owner_chat", db=db, workspace_id=wid, plan="pro").value == "ok"  # a resposta segue
    assert usage_rows(db) == []  # nem a linha de ai_usage...
    counter = _counter(db, wid)
    assert counter is None or counter.counted_micro_usd == 0  # ...nem o gasto da empresa


@pytest.mark.parametrize("origin", ["background", "eval"])
def test_background_and_eval_skip_the_company_gate_and_go_to_system(monkeypatch, db, wid, origin) -> None:
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 50.0)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    _fill(db, wid, PRO_ALLOWANCE * 2)  # a lua cheia não para o trabalho da Luvela
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    assert call("owner_chat", db=db, workspace_id=wid, plan="pro", origin=origin).value == "ok"
    counter = _counter(db, wid)
    assert (counter.counted_micro_usd, counter.system_micro_usd) == (PRO_ALLOWANCE * 2, 640)


def test_batch_usage_goes_to_system_spend(db, wid) -> None:
    message = SimpleNamespace(
        id="msg_1", model="claude-haiku-5-5", stop_reason="end_turn",
        usage=SimpleNamespace(input_tokens=1_000, output_tokens=200, cache_read_input_tokens=0,
                              cache_creation_input_tokens=0, service_tier="batch"),
    )
    total = ai_router.record_batch_usage(
        db, workspace_id=wid, task="sleep", model_requested="claude-haiku-5-5", effort="low", message=message,
        outcome="ok",
    )
    db.commit()
    counter = _counter(db, wid)
    assert total == (1_000 * 0.1 + 200 * 0.5) / 2
    assert (counter.counted_micro_usd, counter.system_micro_usd) == (0, total)


def test_billing_category_from_charge_is_recorded(monkeypatch, db, wid, session_factory) -> None:
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    # A primeira leitura do site (cadastro) é por nossa conta: a rota passa category="system".
    with session_factory() as request_db, ai_router.billing(request_db, workspace_id=wid, plan="pro", category="system"):
        call("site_read")
    counter = _counter(db, wid)
    assert (counter.counted_micro_usd, counter.site_micro_usd, counter.system_micro_usd) == (0, 0, 120 * 4 + 40 * 20)
    with session_factory() as request_db, ai_router.billing(request_db, workspace_id=wid, plan="pro"):
        call("site_read")
    assert _counter(db, wid).site_micro_usd == 120 * 4 + 40 * 20
    with pytest.raises(ValueError):
        ai_router.bill_to(db, workspace_id=wid, plan="pro", category="gasto")


def test_admission_unreadable_fails_open_for_requests(monkeypatch, db, wid, caplog) -> None:
    from sqlalchemy.exc import OperationalError

    from app.services.business import spend

    def unreadable(*args, **kwargs):
        raise OperationalError("UPDATE", {}, Exception("database is locked"))

    monkeypatch.setattr(spend, "admit", unreadable)
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    with caplog.at_level(logging.ERROR, logger=ai_router.__name__):
        assert call("owner_chat", db=db, workspace_id=wid, plan="pro").value == "ok"
    assert messages.calls[0]["model"] == "claude-sonnet-5-5"
    assert f"ai spend admission unreadable task=owner_chat workspace_id={wid}" in caplog.text


def test_enforcement_switch_off_never_pauses(monkeypatch, db, wid) -> None:
    monkeypatch.setattr(settings, "usage_meter_enforced", False)
    _fill(db, wid, PRO_ALLOWANCE * 2)
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    assert call("owner_chat", db=db, workspace_id=wid, plan="pro").value == "ok"
    assert call("site_read", db=db, workspace_id=wid, plan="pro").value == "ok"
    assert [c["model"] for c in messages.calls] == ["claude-sonnet-5-5", "claude-opus-5-5"]
    assert _counter(db, wid).counted_micro_usd > PRO_ALLOWANCE * 2  # a lua continua medindo


def test_unpriced_model_is_metered_at_the_hold(monkeypatch, db, wid) -> None:
    from app.services.business import spend

    monkeypatch.setattr(settings, "ai_model_reply", "modelo-do-ambiente")  # a conversa do dono no Pro
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    call("owner_chat", db=db, workspace_id=wid, plan="pro")
    [row] = usage_rows(db)
    assert row.cost_micro_usd == 0  # sem preço, o registro guarda 0...
    assert _counter(db, wid).counted_micro_usd == spend.UNPRICED_HOLD_MICRO_USD  # ...e a lua nunca fica de graça


def test_a_call_across_midnight_counts_in_the_month_it_was_admitted(monkeypatch, db, wid) -> None:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from app.models.ai_usage import WorkspaceSpendCounter
    from app.services.business import spend

    sao_paulo = ZoneInfo("America/Sao_Paulo")
    monkeypatch.setattr(spend, "now_utc", lambda: datetime(2026, 11, 30, 23, 59, 50, tzinfo=sao_paulo))
    monkeypatch.setattr(ai_router, "now_utc", lambda: datetime(2026, 12, 1, 0, 0, 30, tzinfo=sao_paulo))
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    call("owner_chat", db=db, workspace_id=wid, plan="pro")
    db.expire_all()
    rows = db.scalars(select(WorkspaceSpendCounter).where(WorkspaceSpendCounter.workspace_id == wid)).all()
    assert {(r.period, r.counted_micro_usd, r.reserved_micro_usd) for r in rows} == {("2026-11", 640, 0)}


def test_economy_routes_exist_only_for_the_owner_chat() -> None:
    assert ai_router.ECONOMY_ROUTES == {"owner_chat": ai_router.FREE_ROUTES["owner_chat"]}
    assert route("owner_chat", plan="studio", economy=True).model == "claude-haiku-5-5"
    assert route("customer_reply", plan="pro", economy=True) == route("customer_reply", plan="pro")
    assert route("carousel", plan="studio", economy=True).model == "claude-opus-5-5"
