"""O conselheiro ("advisor"), o cache de 1 hora por camada e as duas pontas dos lotes no roteador
(docs/MIRA_IA_EVOLUCAO.md, anexo A.3 a A.6). Sem rede: o cliente é falso e devolve as rodadas e os blocos do conselheiro
como a sonda de 09/11/2026 (Haiku 5.5 executor, Sonnet 5.5 conselheiro, conteúdo cifrado)."""

import copy
import json
import logging
from types import SimpleNamespace

import anthropic
import pytest
from pydantic import BaseModel
from sqlalchemy import select

from app.core.config import Settings, settings
from app.models.ai_usage import AIUsage
from app.models.business_brain import AgentMessage
from app.services.business import ai_budget, ai_router, pricing
from app.tests.business_support import FakeMessages, ai_response, api_error, fake_ai, signup
from app.tests.mira_phase1_support import make_company

SECRET = "CONTEUDO-CIFRADO-DO-CONSELHEIRO"  # o `encrypted_content`: nunca pode aparecer no banco nem no log
ADVICE = "TEXTO-DO-CONSELHEIRO"  # o texto de um conselheiro que responde em claro: idem
ONE_HOUR = {"type": "ephemeral", "ttl": "1h"}
FIVE_MINUTES = {"type": "ephemeral"}
SCHEMA = {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"], "additionalProperties": False}


class Echo(BaseModel):
    value: str


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def advisor_on(monkeypatch):
    """O que as variantes do estudo ligam: o conselheiro Sonnet 5.5 na resposta a cliente e na conversa do dono."""
    monkeypatch.setattr(settings, "ai_advisor_tasks", "customer_reply,owner_chat")
    monkeypatch.setattr(settings, "ai_advisor_model", "claude-sonnet-5-5")
    monkeypatch.setattr(settings, "ai_advisor_max_uses", 1)
    monkeypatch.setattr(settings, "ai_advisor_max_tokens", 1024)
    monkeypatch.setattr(settings, "ai_advisor_cache_ttl", "")


def _usage(inp, out, *, iterations=None, **extra):
    fields = {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
    if iterations is not None:
        fields["iterations"] = iterations
    return SimpleNamespace(**fields, **extra)


def _round(kind, inp, out, model=None):
    return _usage(inp, out, type=kind, **({"model": model} if model else {}))


def probe_response(payload, *, result=None, consulted=True, stop_reason="end_turn", model="claude-haiku-5-5"):
    """Uma resposta como a da sonda: thinking, server_tool_use (advisor), advisor_tool_result e o texto."""
    result = result if result is not None else SimpleNamespace(
        type="advisor_redacted_result", encrypted_content=SECRET, stop_reason="end_turn"
    )
    content = [
        SimpleNamespace(type="thinking", thinking="", signature="assinatura"),
        SimpleNamespace(type="server_tool_use", id="srvtoolu_1", name="advisor", input={}),
        SimpleNamespace(type="advisor_tool_result", tool_use_id="srvtoolu_1", content=result),
        SimpleNamespace(type="text", text=json.dumps(payload)),
    ]
    iterations = [_round("message", 1_327, 170)]
    if consulted:
        iterations.append(_round("advisor_message", 3_063, 1_819, model="claude-sonnet-5-5"))
    iterations.append(_round("message", 2_248, 112))
    return SimpleNamespace(
        stop_reason=stop_reason, model=model, content=content, usage=_usage(3_575, 282, iterations=iterations)
    )


def call(task="customer_reply", **overrides):
    kwargs = {
        "system_fixed": "Regras fixas",
        "context": None,
        "messages": [{"role": "user", "content": "Cliente: quero meu dinheiro de volta"}],
        "schema": SCHEMA,
        "model_cls": Echo,
        "plan": "pro",
    }
    kwargs.update(overrides)
    return ai_router.run_structured(task, **kwargs)


def rows(db) -> list[AIUsage]:
    db.expire_all()
    return list(db.scalars(select(AIUsage).order_by(AIUsage.id)))


def _no_secret_in(row: AIUsage) -> None:
    for column in AIUsage.__table__.columns:
        value = getattr(row, column.key)
        dumped = json.dumps(value, default=str, ensure_ascii=False) if value is not None else ""
        assert SECRET not in dumped and ADVICE not in dumped, column.key


# ---------- quando o conselheiro entra ----------


def test_the_advisor_is_off_by_default(monkeypatch) -> None:
    defaults = Settings(_env_file=None)
    assert defaults.ai_advisor_task_set == frozenset()
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    call()
    request = messages.calls[0]
    assert "tools" not in request and "betas" not in request and "timeout" not in request
    assert ai_router.ADVISOR_PROMPT.text not in request["system"][0]["text"]
    for task in ai_router.ROUTES:
        assert ai_router.advisor_spec(task, "claude-haiku-5-5") is None


def test_advisor_spec_follows_the_environment_and_fails_closed(monkeypatch, advisor_on) -> None:
    spec = ai_router.advisor_spec("customer_reply", "claude-haiku-5-5")
    assert spec == ai_router.AdvisorSpec(model="claude-sonnet-5-5", max_uses=1, max_tokens=1024, cache_ttl=None)
    assert ai_router.advisor_spec("watch", "claude-haiku-5-5") is None  # tarefa fora da lista
    # O próprio executor como conselheiro não acrescenta nada (o segundo degrau, no Sonnet): sem conselheiro.
    assert ai_router.advisor_spec("customer_reply", "claude-sonnet-5-5") is None
    monkeypatch.setattr(settings, "ai_advisor_cache_ttl", "1h")
    assert ai_router.advisor_spec("owner_chat", "claude-haiku-5-5").cache_ttl == "1h"
    with pytest.raises(ValueError):
        ai_router.advisor_spec("tarefa-nova", "claude-haiku-5-5")
    with pytest.raises(ValueError):  # um executor que a tabela oficial não conhece
        ai_router.advisor_spec("customer_reply", "modelo-do-ambiente")
    monkeypatch.setattr(settings, "ai_advisor_model", "claude-sonnet-5")
    with pytest.raises(ValueError):  # a API devolve 400 para Sonnet 5.5 → Sonnet 5
        ai_router.advisor_spec("owner_chat", "claude-sonnet-5-5")
    monkeypatch.setattr(settings, "ai_advisor_model", "claude-sonnet-5-5")
    monkeypatch.setattr(settings, "ai_advisor_max_tokens", 1023)
    with pytest.raises(ValueError):
        ai_router.advisor_spec("customer_reply", "claude-haiku-5-5")
    monkeypatch.setattr(settings, "ai_advisor_max_tokens", 1024)
    monkeypatch.setattr(settings, "ai_advisor_max_uses", 0)
    with pytest.raises(ValueError):
        ai_router.advisor_spec("customer_reply", "claude-haiku-5-5")


def test_the_tool_definition_and_the_betas_are_stable() -> None:
    spec = ai_router.AdvisorSpec(model="claude-sonnet-5-5")
    assert list(ai_router.advisor_tool(spec).items()) == [
        ("type", "advisor_20260301"),
        ("name", "advisor"),
        ("model", "claude-sonnet-5-5"),
        ("max_uses", 1),
        ("max_tokens", 1024),
    ]
    cached = ai_router.advisor_tool(ai_router.AdvisorSpec(model="claude-opus-5-5", max_uses=2, max_tokens=2048, cache_ttl="5m"))
    assert cached["caching"] == {"type": "ephemeral", "ttl": "5m"} and list(cached)[-1] == "caching"
    for bad in (
        ai_router.AdvisorSpec(model="claude-sonnet-5-5", max_uses=0),
        ai_router.AdvisorSpec(model="claude-sonnet-5-5", max_tokens=512),
        ai_router.AdvisorSpec(model="claude-sonnet-5-5", cache_ttl="2h"),
    ):
        with pytest.raises(ValueError):
            ai_router.advisor_tool(bad)
    assert ai_router.merge_betas(["server-side-fallback-2026-07-01"], None, ["advisor-tool-2026-03-01", ""], []) == [
        "advisor-tool-2026-03-01",
        "server-side-fallback-2026-07-01",
    ]
    assert ai_router.merge_betas() == []


def test_the_request_with_the_advisor(monkeypatch, advisor_on) -> None:
    messages = fake_ai(monkeypatch, probe_response({"value": "orientado"}))
    web_fetch = {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 1}
    assert call(tools=[web_fetch]).value == "orientado"
    request = messages.calls[0]
    assert request["model"] == "claude-haiku-5-5"
    # A ferramenta vai por último, o beta junto (o Haiku não tem fallback), e nunca um tool_choice forçado.
    assert request["tools"] == [web_fetch, ai_router.advisor_tool(ai_router.AdvisorSpec(model="claude-sonnet-5-5"))]
    assert request["betas"] == ["advisor-tool-2026-03-01"] and "tool_choice" not in request
    # As instruções fixas ganham o lembrete (consultar só em caso difícil), no mesmo bloco em cache.
    assert request["system"][0] == {
        "type": "text",
        "text": f"Regras fixas\n\n{ai_router.ADVISOR_PROMPT.text}",
        "cache_control": ONE_HOUR,
    }
    assert "caso difícil" in ai_router.ADVISOR_PROMPT.text and "80 palavras" in ai_router.ADVISOR_PROMPT.text
    assert "timeout" not in request  # a espera vai no cliente, nunca no pedido (que é o mesmo de um lote)


def test_with_the_advisor_the_client_waits_longer(monkeypatch, advisor_on) -> None:
    # A consulta não vem em streaming: a espera do nível ganha a do conselheiro, numa cópia do cliente do nível.
    asked: list[object] = []
    messages = FakeMessages(probe_response({"value": "ok"}))

    class Client:
        beta = SimpleNamespace(messages=messages)

        def with_options(self, *, timeout):
            asked.append(timeout)
            return self

    original = ai_router.make_client
    monkeypatch.setattr(ai_router, "make_client", lambda tier: Client())
    call()
    assert asked == [ai_router.advisor_timeout("reply")] == [anthropic.Timeout(120.0, connect=5.0)]
    call(advisor=False)
    assert len(asked) == 1  # sem o conselheiro, o cliente do nível como sempre
    # Com o cliente de verdade (nada é chamado): a espera do nível "deep" mais a do conselheiro, as mesmas tentativas.
    monkeypatch.setattr(ai_router, "make_client", original)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    real = ai_router._client_for(ai_router.route("owner_chat"), ai_router.AdvisorSpec(model="claude-opus-5-5"))
    assert real.timeout == anthropic.Timeout(660.0, connect=5.0) and real.max_retries == 1


def test_a_sonnet_executor_keeps_its_server_fallback(monkeypatch, advisor_on) -> None:
    monkeypatch.setattr(settings, "ai_advisor_model", "claude-opus-5-5")
    messages = fake_ai(monkeypatch, probe_response({"value": "ok"}, model="claude-sonnet-5-5"))
    call("owner_chat")
    request = messages.calls[0]
    assert request["model"] == "claude-sonnet-5-5" and request["fallbacks"] == "default"
    assert request["betas"] == ["advisor-tool-2026-03-01", "server-side-fallback-2026-07-01"]
    assert request["tools"][-1]["model"] == "claude-opus-5-5"


@pytest.mark.parametrize(
    ("overrides", "why"),
    [
        ({"plan": "free"}, "o Grátis nunca paga um conselheiro"),
        ({"advisor": False}, "quem chama sabe que o caso é simples"),
        ({"escalated": True}, "o segundo degrau já é o Sonnet: o conselheiro seria ele mesmo"),
    ],
)
def test_when_the_advisor_stays_out(monkeypatch, advisor_on, overrides, why) -> None:
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    call(**overrides)
    request = messages.calls[0]
    assert "tools" not in request and "timeout" not in request, why
    assert ai_router.ADVISOR_PROMPT.text not in request["system"][0]["text"], why


# ---------- a resposta com o conselheiro ----------


def test_the_answer_is_the_last_text_and_the_bill_counts_every_round(monkeypatch, db, advisor_on, caplog) -> None:
    wid = make_company(db, plan="pro").workspace_id
    db.commit()
    fake_ai(monkeypatch, probe_response({"value": "resposta final"}))
    with caplog.at_level(logging.INFO, logger=ai_router.__name__):
        assert call(db=db, workspace_id=wid).value == "resposta final"

    [row] = rows(db)
    # O de cima continua sendo o executor; o custo é o TOTAL (o caso de ouro: 24.815 = 499 + 24.316).
    assert (row.input_tokens, row.output_tokens, row.model_requested) == (3_575, 282, "claude-haiku-5-5")
    assert (row.cost_micro_usd, row.advisor_cost_micro_usd) == (24_815, 24_316)
    assert (row.advisor_model, row.advisor_calls) == ("claude-sonnet-5-5", 1)
    assert (row.advisor_input_tokens, row.advisor_output_tokens) == (3_063, 1_819)
    assert row.iterations == {
        "items": [
            {"type": "message", "model": "claude-haiku-5-5", "in": 1_327, "out": 170, "cr": 0, "cw5": 0, "cw1": 0, "micro": 218},
            {"type": "advisor_message", "model": "claude-sonnet-5-5", "in": 3_063, "out": 1_819, "cr": 0, "cw5": 0,
             "cw1": 0, "micro": 24_316},
            {"type": "message", "model": "claude-haiku-5-5", "in": 2_248, "out": 112, "cr": 0, "cw5": 0, "cw1": 0, "micro": 281},
        ],
        "advisorErrors": {},
        "unpriced": [],
    }
    assert row.outcome == "ok" and row.latency_ms is not None
    _no_secret_in(row)
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("ai call"))
    for part in ("cost_micro_usd=24815", "advisor_calls=1", "advisor_cost_micro_usd=24316", "latency_ms="):
        assert part in line
    assert SECRET not in caplog.text


def test_advisor_errors_and_cut_advice_are_counted_without_failing(monkeypatch, db, advisor_on, caplog) -> None:
    wid = make_company(db, plan="pro").workspace_id
    db.commit()
    error = SimpleNamespace(type="advisor_tool_result_error", error_code="max_uses_exceeded")
    plain = SimpleNamespace(type="advisor_result", text=ADVICE, stop_reason="max_tokens")
    fake_ai(
        monkeypatch,
        probe_response({"value": "sem conselho"}, result=error, consulted=False),
        probe_response({"value": "com conselho cortado"}, result=plain),
    )
    with caplog.at_level(logging.INFO, logger=ai_router.__name__):
        assert call(db=db, workspace_id=wid).value == "sem conselho"  # a consulta falhou; o pedido, não
        assert call(db=db, workspace_id=wid).value == "com conselho cortado"
    failed, cut = rows(db)
    assert (failed.advisor_calls, failed.advisor_cost_micro_usd) == (0, 0)
    assert failed.iterations["advisorErrors"] == {"max_uses_exceeded": 1}
    assert failed.advisor_model == "claude-sonnet-5-5"  # o conselheiro estava no pedido (para a taxa de consulta)
    assert cut.iterations["advisorTruncated"] == 1 and cut.advisor_calls == 1
    assert "ai advisor errors task=customer_reply codes=max_uses_exceeded:1" in caplog.text
    for row in (failed, cut):
        _no_secret_in(row)
    assert ADVICE not in caplog.text


def test_advisor_seen_reads_only_counts() -> None:
    response = probe_response({"value": "x"})
    seen = ai_router.advisor_seen(response)
    assert (seen.requested, seen.results, seen.truncated, dict(seen.errors)) == (1, 1, 0, {})
    # Os blocos podem vir como dict (gravações das avaliações) e com um tipo novo de conteúdo.
    as_dicts = {"content": [{"type": "advisor_tool_result", "content": {"type": "advisor_novo"}}]}
    assert dict(ai_router.advisor_seen(as_dicts).errors) == {"unknown_result": 1}
    assert ai_router.advisor_seen(SimpleNamespace(content=None)) == ai_router.AdvisorSeen()


def test_pause_turn_during_a_consultation_resends_the_blocks_as_they_came(monkeypatch, db, advisor_on) -> None:
    wid = make_company(db, plan="pro").workspace_id
    db.commit()
    dangling = [SimpleNamespace(type="server_tool_use", id="srvtoolu_1", name="advisor", input={})]
    paused = SimpleNamespace(
        stop_reason="pause_turn", model="claude-haiku-5-5", content=dangling,
        usage=_usage(1_327, 170, iterations=[_round("message", 1_327, 170)]),
    )
    messages = fake_ai(monkeypatch, paused, probe_response({"value": "continuou"}))
    assert call(db=db, workspace_id=wid).value == "continuou"
    first, second = messages.calls
    # A API exige o turno pausado como veio, a mesma ferramenta e o mesmo beta (sem eles, 400).
    assert second["messages"][-1] == {"role": "assistant", "content": dangling}
    assert second["tools"] == first["tools"] and second["betas"] == first["betas"]
    assert [(r.outcome, r.advisor_calls) for r in rows(db)] == [("paused", 0), ("ok", 1)]


def test_a_failed_call_with_the_advisor_is_recorded_too(monkeypatch, db, advisor_on) -> None:
    wid = make_company(db, plan="pro").workspace_id
    db.commit()
    fake_ai(monkeypatch, api_error(anthropic.InternalServerError, 500))
    with pytest.raises(ai_router.AIUnavailable):
        call(db=db, workspace_id=wid)
    [row] = rows(db)
    assert (row.outcome, row.cost_micro_usd, row.advisor_model, row.advisor_calls, row.iterations) == (
        "api_error", 0, "claude-sonnet-5-5", 0, None,
    )


def test_slow_calls_are_logged_with_their_time(monkeypatch, caplog) -> None:
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    monkeypatch.setattr(ai_router, "_elapsed_ms", lambda started: 25_000)
    with caplog.at_level(logging.INFO, logger=ai_router.__name__):
        call()
    assert "ai slow call task=customer_reply tier=reply model=claude-haiku-5-5 latency_ms=25000" in caplog.text
    caplog.clear()
    monkeypatch.setattr(ai_router, "_elapsed_ms", lambda started: 900)
    with caplog.at_level(logging.INFO, logger=ai_router.__name__):
        call()
    assert "latency_ms=900" in caplog.text and "ai slow call" not in caplog.text


def test_advisor_blocks_never_reach_the_owner_history(client, session_factory, monkeypatch, advisor_on) -> None:
    # O histórico da Mira guarda só o texto final: nada do conselheiro volta num turno seguinte.
    signup(client)
    client.post("/api/account/plan", json={"plan": "studio"})
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(settings, "ai_model_reply", "claude-haiku-5-5")  # a variante O3: Haiku + conselheiro
    messages = fake_ai(
        monkeypatch,
        probe_response({"reply": "Primeira resposta."}),
        probe_response({"reply": "Segunda resposta."}),
    )
    thread = client.post("/api/threads", json={"text": "Me ajuda a planejar a semana?"}).json()
    client.post(f"/api/threads/{thread['id']}/messages", json={"text": "E o que mais?"})
    second = messages.calls[1]
    assert second["tools"][-1]["type"] == "advisor_20260301"
    sent = json.dumps(second["messages"], ensure_ascii=False, default=str)
    assert "Primeira resposta." in sent
    for leftover in ("advisor_tool_result", "server_tool_use", SECRET, "assinatura"):
        assert leftover not in sent
    with session_factory() as db:
        texts = [m.text for m in db.scalars(select(AgentMessage).order_by(AgentMessage.created_at))]
        assert "Primeira resposta." in texts and all(SECRET not in text for text in texts)


# ---------- o cache por camada ----------


def test_cache_durations_per_layer(monkeypatch) -> None:
    assert ai_router.cache_ttls("owner_chat") == ("1h", "1h", "5m")
    assert ai_router.cache_ttls("customer_reply") == ("1h", None, "1h")
    assert ai_router.cache_ttls("watch") == ("5m", None, None)
    with pytest.raises(ValueError):
        ai_router.cache_ttls("tarefa-nova")
    # A volta atrás: tudo 5 minutos (e a foto nunca fica 1 hora depois de uma camada de 5 minutos).
    monkeypatch.setattr(settings, "ai_cache_shared_ttl", "5m")
    assert ai_router.cache_ttls("owner_chat") == ("5m", "5m", "5m")
    assert ai_router.cache_ttls("customer_reply") == ("5m", None, "5m")
    monkeypatch.setattr(settings, "ai_cache_shared_ttl", "1h")
    # A foto do dono em 1 hora, se as medidas mostrarem que paga; a da resposta a cliente de volta a 5 minutos.
    monkeypatch.setattr(settings, "ai_cache_company_1h_tasks", "owner_chat")
    assert ai_router.cache_ttls("owner_chat") == ("1h", "1h", "1h")
    assert ai_router.cache_ttls("customer_reply") == ("1h", None, "5m")
    assert ai_router.cache_ttls("doc_extract") == ("1h", None, None)  # sem marca na foto continua sem


def test_the_table_and_the_default_company_list_agree() -> None:
    company_1h = Settings(_env_file=None).ai_cache_company_1h_task_set
    for task, (_, _, snapshot) in ai_router.CACHE_TTLS.items():
        assert (snapshot == "1h") == (task in company_1h), task


def test_ttl_order_and_marker_count_are_checked_before_the_api() -> None:
    def system(*ttls):
        return [{"type": "text", "text": "x", **({"cache_control": ai_router.cache_control(t)} if t else {})} for t in ttls]

    ai_router.assert_ttl_order({"system": system("1h", "1h", "5m"), "cache_control": FIVE_MINUTES})
    ai_router.assert_ttl_order({"tools": [{"name": "t", "cache_control": ONE_HOUR}], "system": system("1h", None)})
    with pytest.raises(ValueError):  # 1 hora depois de 5 minutos
        ai_router.assert_ttl_order({"system": system("5m", "1h")})
    with pytest.raises(ValueError):  # a marca automática fica no fim: um 1h ali vem depois do 5m
        ai_router.assert_ttl_order({"system": system("5m"), "cache_control": ONE_HOUR})
    with pytest.raises(ValueError):
        ai_router.assert_ttl_order(
            {"system": system("1h", "1h"), "messages": [{"role": "user", "content": system("5m", "5m")}],
             "cache_control": FIVE_MINUTES}
        )
    with pytest.raises(ValueError):
        ai_router.assert_ttl_order({"system": [{"type": "text", "text": "x", "cache_control": {"type": "ephemeral", "ttl": "2h"}}]})


@pytest.mark.parametrize("task", sorted(ai_router.ROUTES))
@pytest.mark.parametrize("plan", ["free", "pro", "studio"])
@pytest.mark.parametrize("shared", ["1h", "5m"])
def test_every_task_plan_and_step_builds_a_valid_cache_layout(monkeypatch, task, plan, shared) -> None:
    monkeypatch.setattr(settings, "ai_cache_shared_ttl", shared)
    for escalated in ([False, True] if task in ai_router.ESCALATIONS else [False]):
        r = ai_router.route(task, plan=plan, escalated=escalated)
        kwargs = ai_router.request_kwargs(
            r, system_fixed="Regras", context="contexto", messages=[{"role": "user", "content": "oi"}], schema=SCHEMA,
            playbook="Roteiro", snapshot="Foto",
        )
        ai_router.assert_ttl_order(kwargs)  # no máximo 4 marcas, nenhuma 1h depois de 5m


def test_companies_of_the_same_segment_share_the_cached_prefix(monkeypatch) -> None:
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    for photo in ("Foto da empresa A", "Foto da empresa B"):
        call("owner_chat", playbook="Roteiro: restaurante", snapshot=photo, context="contexto")
    a, b = messages.calls
    # As camadas antes da foto (instruções fixas e roteiro do ramo) são as mesmas, byte a byte.
    assert json.dumps(a["system"][:2], ensure_ascii=False) == json.dumps(b["system"][:2], ensure_ascii=False)
    assert a["system"][2] != b["system"][2]


# ---------- as duas pontas dos lotes ----------


def _owner_kwargs(**overrides) -> dict:
    r = ai_router.route("weekly_review", plan="studio")
    kwargs = ai_router.request_kwargs(
        r, system_fixed="Regras", context="contexto", messages=[{"role": "user", "content": "oi"}], schema=SCHEMA,
        playbook="Roteiro", snapshot="Foto",
    )
    kwargs.update(overrides)
    return kwargs


def test_batch_params_strip_what_a_batch_refuses_and_keep_the_original() -> None:
    kwargs = _owner_kwargs()
    kwargs["system"][0]["cache_control"] = dict(FIVE_MINUTES)  # como se o ambiente tivesse voltado a 5 minutos
    original = copy.deepcopy(kwargs)
    spec = ai_router.AdvisorSpec(model="claude-fable-5-1")
    kwargs["tools"] = [ai_router.advisor_tool(spec)]
    kwargs["betas"] = ai_router.merge_betas(kwargs["betas"], [ai_router.ADVISOR_BETA])
    original_with_tools = copy.deepcopy(kwargs)
    built = ai_router.batch_params(kwargs, estimated_prompt_tokens=1_000)
    assert kwargs == original_with_tools and original["system"][0]["cache_control"] == FIVE_MINUTES
    params = built.params
    assert "fallbacks" not in params and "betas" not in params and "stream" not in params
    assert built.betas == ("advisor-tool-2026-03-01",)  # o do fallback sai; o do conselheiro vai no lote
    # As camadas comuns (instruções fixas e roteiro) ficam 1 hora; a foto e o contexto, como estavam.
    assert [block.get("cache_control") for block in params["system"]] == [ONE_HOUR, ONE_HOUR, None, None]
    ai_router.assert_ttl_order(params)


@pytest.mark.parametrize("bad", [{"stream": True}, {"stream": False}, {"max_tokens": 0}])
def test_batch_params_refuse_stream_and_zero_tokens(bad) -> None:
    with pytest.raises(ValueError):
        ai_router.batch_params(_owner_kwargs(**bad), estimated_prompt_tokens=10)


def test_haiku_batches_stay_below_the_long_prompt_step() -> None:
    r = ai_router.route("sleep", plan="pro")
    assert r.model == "claude-haiku-5-5"
    kwargs = ai_router.request_kwargs(
        r, system_fixed="Regras", context=None, messages=[{"role": "user", "content": "x" * 300_000}], schema=SCHEMA,
    )
    with pytest.raises(ValueError):
        ai_router.batch_params(kwargs)  # a estimativa pelo tamanho passa dos 90 mil tokens
    with pytest.raises(ValueError):
        ai_router.batch_params(kwargs, estimated_prompt_tokens=90_001)
    assert ai_router.batch_params(kwargs, estimated_prompt_tokens=90_000).params["model"] == "claude-haiku-5-5"
    assert ai_router.estimate_prompt_tokens({"messages": [{"content": [{"type": "document"}]}]}) == 3_000
    assert ai_router.estimate_prompt_tokens({"system": [{"type": "text", "text": "x" * 30}]}) == 10


def test_batch_usage_is_half_price_background_and_feeds_the_spend_counter(monkeypatch, db) -> None:
    wid = make_company(db, plan="pro").workspace_id
    db.commit()
    spent: list[tuple[int, str]] = []
    monkeypatch.setattr(ai_budget, "add_spend", lambda session, *, micro_usd, origin, now=None: spent.append((micro_usd, origin)))
    message = probe_response({"value": "x"})
    message.id = "msg_lote_1"
    cost = ai_router.record_batch_usage(
        db, workspace_id=wid, task="sleep", model_requested="claude-haiku-5-5", effort="low", message=message,
        outcome="ok", prompt_version="sleep@1:abcd1234",
    )
    assert cost == 12_407 and spent == [(12_407, "background")]  # o caso de ouro, pela metade
    db.flush()
    [row] = db.scalars(select(AIUsage)).all()  # na sessão de quem chama, ainda sem commit
    assert (row.batch, row.origin, row.tier, row.request_id, row.outcome) == (True, "background", "fast", "msg_lote_1", "ok")
    assert (row.cost_micro_usd, row.advisor_cost_micro_usd, row.advisor_calls) == (12_407, 12_158, 1)
    db.rollback()
    assert rows(db) == []  # quem decide o commit é o lote (mesma transação do item)


def test_batch_items_without_an_answer_cost_nothing(monkeypatch, db) -> None:
    spent: list[int] = []
    monkeypatch.setattr(ai_budget, "add_spend", lambda session, *, micro_usd, origin, now=None: spent.append(micro_usd))
    for outcome in ai_router.BATCH_FAILURE_OUTCOMES:
        assert ai_router.record_batch_usage(
            db, workspace_id=None, task="rede_review", model_requested="claude-opus-5-5", effort="medium",
            message=None, outcome=outcome,
        ) == 0
    db.flush()
    assert [(r.outcome, r.cost_micro_usd, r.workspace_id) for r in db.scalars(select(AIUsage))] == [
        ("batch_errored", 0, None), ("batch_expired", 0, None), ("batch_canceled", 0, None),
    ]
    assert spent == []
    with pytest.raises(ValueError):
        ai_router.record_batch_usage(
            db, workspace_id=None, task="sleep", model_requested="m", effort=None, message=None, outcome="ok"
        )
    with pytest.raises(ValueError):
        ai_router.record_batch_usage(
            db, workspace_id=None, task="nova", model_requested="m", effort=None, message=None, outcome="batch_errored"
        )


def test_the_price_table_covers_every_routed_model() -> None:
    # Cada modelo que uma rota pode pedir tem preço (e o conselheiro padrão também).
    defaults = Settings(_env_file=None)
    for model in (defaults.ai_model_fast, defaults.ai_model_reply, defaults.ai_model_deep, defaults.ai_model_creative,
                  defaults.ai_advisor_model):
        assert model in pricing.PRICES, model
