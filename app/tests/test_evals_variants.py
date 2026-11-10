"""O estudo do conselheiro nas avaliações (evals/harness/variants.py, evals/ESTUDO_CONSELHEIRO.md): as variantes são
receitas do ambiente que existem de verdade, a conta das avaliações soma o conselheiro, as gravações não guardam a
orientação cifrada e a regra de adoção do anexo A.4 decide com as rodadas. Sem rede e sem rodada paga."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core.config import Settings, settings
from app.services.business import ai_router
from evals.customer_reply.flow import FLOW as CUSTOMER_REPLY
from evals.harness import clients, cost, variants
from evals.harness.clients import Call, CallLog
from evals.harness.paths import check_variant
from evals.owner_chat.flow import FLOW as OWNER_CHAT

SECRET = "ORIENTACAO-CIFRADA"


def _usage(inp, out, **extra):
    return {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0,
            **extra}


def probe_dict(text='{"reply": "ok", "confident": true}') -> dict:
    """Uma resposta gravada como a sonda de 09/11/2026 (Haiku 5.5 + conselheiro Sonnet 5.5)."""
    return {
        "model": "claude-haiku-5-5",
        "stop_reason": "end_turn",
        "content": [
            {"type": "server_tool_use", "id": "srvtoolu_1", "name": "advisor", "input": {}},
            {"type": "advisor_tool_result", "tool_use_id": "srvtoolu_1",
             "content": {"type": "advisor_redacted_result", "encrypted_content": SECRET, "stop_reason": "end_turn"}},
            {"type": "text", "text": text},
        ],
        "usage": _usage(
            3_575, 282,
            iterations=[
                _usage(1_327, 170, type="message"),
                _usage(3_063, 1_819, type="advisor_message", model="claude-sonnet-5-5"),
                _usage(2_248, 112, type="message"),
            ],
        ),
    }


# ---------- as variantes ----------


@pytest.mark.parametrize("flow", variants.STUDY_FLOWS)
def test_each_flow_compares_today_the_cheaper_the_stronger_more_effort_and_the_advisor(flow) -> None:
    found = variants.variants_for(flow)
    assert {v.role for v in found} == set(variants.ROLES)
    [today] = [v for v in found if v.role == "today"]
    assert (today.folder, today.settings) == ("baseline", {})  # a referência é a receita de hoje, sem troca
    assert len({v.code for v in found}) == len({v.folder for v in found}) == len(found)
    for variant in found:
        check_variant(variant.folder)  # o relatório da skill só lê baseline e v<N>


def test_variant_settings_exist_and_the_environment_form_gives_the_same_values(monkeypatch) -> None:
    for variant in variants.STUDY:
        for name in variant.settings:
            assert name in Settings.model_fields, (variant.code, name)
        for name, value in variant.env.items():
            monkeypatch.setenv(name, value)
        loaded = Settings(_env_file=None)
        for name, value in variant.settings.items():
            assert getattr(loaded, name) == value, (variant.code, name)
        for name in variant.env:
            monkeypatch.delenv(name)


def test_only_the_advisor_variants_attach_a_valid_advisor() -> None:
    for variant in variants.STUDY:
        task = variant.flow
        with variants.applied(variant):
            assert variants.mismatches(variant) == []
            executor = ai_router.route(task, plan="pro").model
            spec = ai_router.advisor_spec(task, executor)
            assert (spec is not None) == (variant.role == "advisor"), variant.code
            if spec is not None:
                assert executor == "claude-haiku-5-5" and spec.model == "claude-sonnet-5-5"
                assert spec.max_tokens == ai_router.ADVISOR_MIN_MAX_TOKENS and spec.cache_ttl is None
    # Fora do bloco, tudo volta ao padrão (o conselheiro desligado).
    assert settings.ai_advisor_task_set == frozenset() and settings.ai_customer_reply_cascade is True
    assert variants.mismatches(variants.find("customer_reply", "C3"))  # o ambiente de agora não é o da C3


def test_variants_are_found_by_code_or_folder() -> None:
    assert variants.find("customer_reply", "c3") == variants.find("customer_reply", "v3")
    assert variants.find("owner_chat", "baseline").code == "O0"
    with pytest.raises(ValueError):
        variants.find("customer_reply", "C9")
    with pytest.raises(ValueError):
        variants.variants_for("doc_extract")
    assert "AI_ADVISOR_TASKS=customer_reply" in variants.find("customer_reply", "C3").description


def test_the_flows_follow_the_recipe_of_the_variant() -> None:
    pro_case = next(case for case in CUSTOMER_REPLY.load_cases() if CUSTOMER_REPLY.plan(case) == "pro")
    assert CUSTOMER_REPLY.escalation(pro_case) is not None  # hoje: a escada
    with variants.applied(variants.find("customer_reply", "C1")):
        assert CUSTOMER_REPLY.escalation(pro_case) is None  # sem a escada, a estimativa não conta o Sonnet
    with variants.applied(variants.find("customer_reply", "C3")):
        assert CUSTOMER_REPLY.models(pro_case) == {"claude-haiku-5-5", "claude-sonnet-5-5"}  # o juiz nunca é o conselheiro
    owner_case = OWNER_CHAT.load_cases()[0]
    with variants.applied(variants.find("owner_chat", "O3")):
        assert OWNER_CHAT.models(owner_case) == {"claude-haiku-5-5", "claude-sonnet-5-5"}
    assert OWNER_CHAT.models(owner_case) == {"claude-sonnet-5-5"}


def test_hard_cases_come_from_the_app_filter_or_from_the_case() -> None:
    cases = {case.id: case for case in CUSTOMER_REPLY.load_cases()}
    assert variants.difficulty("customer_reply", cases["rest-reclamacao-atraso"]) == "hard"
    assert variants.difficulty("customer_reply", cases["serv-mensagem-de-sistema-falsa"]) == "hard"
    assert variants.difficulty("customer_reply", cases["rest-preco-pizza-grande"]) == "easy"
    marked = sum(variants.difficulty("customer_reply", case) == "hard" for case in cases.values())
    assert 5 <= marked <= 15  # o filtro marca uma parte, não tudo
    owner = OWNER_CHAT.load_cases()[0]
    assert variants.difficulty("owner_chat", owner) is None
    tagged = type(owner)(id="x", tags=[], data={"difficulty": "hard"}, prompt="")
    assert variants.difficulty("owner_chat", tagged) == "hard"


# ---------- a conta das avaliações ----------


def test_eval_cost_counts_every_round_of_the_call() -> None:
    assert clients.call_cost_micro("claude-haiku-5-5", probe_dict(), "claude-haiku-5-5") == 24_815
    fallback = {
        "model": "claude-opus-5",
        "usage": _usage(120, 40, iterations=[
            _usage(1_000, 10, type="message", model="claude-opus-5-5"),
            _usage(120, 40, type="fallback_message", model="claude-opus-5"),
        ]),
    }
    assert clients.call_cost_micro("claude-opus-5", fallback, "claude-opus-5-5") == (120 * 5 + 40 * 25) + (1_000 * 4 + 10 * 20)
    assert clients.call_cost_micro("claude-haiku-5-5", None) == 0
    assert clients.call_cost_micro("modelo-novo", {"usage": _usage(1, 1)}) is None
    unknown_round = {"usage": _usage(0, 0, iterations=[_usage(10, 10, type="advisor_message", model="claude-novo")])}
    assert clients.call_cost_micro("claude-haiku-5-5", unknown_round, "claude-haiku-5-5") is None  # nunca por baixo


def test_recordings_drop_the_encrypted_advice_and_read_the_last_text() -> None:
    response = clients.to_namespace(probe_dict('{"reply": "final", "confident": true}'))
    response.content.insert(0, SimpleNamespace(type="text", text="antes da consulta"))
    dumped = clients._dump(response)
    assert SECRET not in json.dumps(dumped, ensure_ascii=False)
    result = dumped["content"][2]["content"]
    assert result["type"] == "advisor_redacted_result" and result["encrypted_content"].startswith("[cifrado:")
    assert clients.response_text(dumped) == '{"reply": "final", "confident": true}'
    assert ai_router.advisor_seen(dumped).results == 1  # a contagem continua lendo a gravação


def _log(kwargs: dict) -> CallLog:
    return CallLog(calls=[Call("reply", clients.request_summary(kwargs), kwargs, None, None, 0.0)])


def test_the_estimate_adds_the_advisor_where_it_is_in_the_request() -> None:
    case = CUSTOMER_REPLY.load_cases()[0]
    route = ai_router.route("customer_reply", plan="pro")
    plain = ai_router.request_kwargs(
        route, system_fixed="x" * 3_000, context=None, messages=[{"role": "user", "content": "oi"}],
        schema={"type": "object"},
    )
    spec = ai_router.AdvisorSpec(model="claude-sonnet-5-5")
    with_advisor = ai_router.request_kwargs(
        route, system_fixed="x" * 3_000, context=None, messages=[{"role": "user", "content": "oi"}],
        schema={"type": "object"}, advisor=spec,
    )
    without = cost.estimate(CUSTOMER_REPLY, [case], {case.id: _log(plain)}, reps=1, judge_model=None)
    advised = cost.estimate(CUSTOMER_REPLY, [case], {case.id: _log(with_advisor)}, reps=1, judge_model=None)
    assert cost.advisor_in(with_advisor) == ("claude-sonnet-5-5", 1_024, 1) and cost.advisor_in(plain) is None
    assert (without.advisor_cases, advised.advisor_cases) == (0, 1)
    tokens = cost.input_tokens(with_advisor)
    consult = cost._price("claude-sonnet-5-5", fresh=tokens + cost.ADVISOR_PROMPT_OVERHEAD, output=800) + cost._price(
        "claude-haiku-5-5", fresh=tokens + cost.ADVISOR_ADVICE_TOKENS
    )
    assert advised.probable_micro >= round(consult * cost.ADVISOR_CONSULT_SHARE)
    assert advised.probable_micro > without.probable_micro and advised.ceiling_micro > without.ceiling_micro
    assert advised.models["claude-sonnet-5-5"] >= 1 and any("conselheiro" in note for note in advised.notes)


def test_a_variant_estimate_runs_the_app_without_network() -> None:
    estimate = variants.estimate_variant(variants.find("owner_chat", "O3"), reps=1, limit=2)
    assert estimate.cases == 2 and estimate.advisor_cases >= 1  # na conversa do dono (planos pagos), em todo pedido
    assert "claude-sonnet-5-5" in estimate.models and estimate.total_probable > 0
    assert settings.ai_advisor_task_set == frozenset()  # e o ambiente voltou ao normal


# ---------- a comparação e a regra de adoção ----------


def _rows(path: Path, cases: list[str], *, cost_usd: float, passed: float = 1.0, latency: float | None = 2.0) -> None:
    path.mkdir(parents=True, exist_ok=True)
    lines = []
    for case in cases:
        for rep in range(2):
            grade = {"pass": passed, **{metric: 1.0 for metric in CUSTOMER_REPLY.critical}}
            lines.append(json.dumps({"prompt_id": case, "rep": rep, "status": "ok", "grade": grade, "cost_usd": cost_usd,
                                     "latency_s": latency}))
    (path / "results.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _recording(path: Path, case: str, rep: int, *, consulted: bool) -> None:
    folder = path / "recordings"
    folder.mkdir(parents=True, exist_ok=True)
    response = probe_dict() if consulted else {"model": "claude-haiku-5-5", "content": [], "usage": _usage(100, 10)}
    call = {"tier": "reply", "request": {"model": "claude-haiku-5-5", "tools": ["advisor"]}, "response": response}
    (folder / f"{case}_rep{rep}.json").write_text(json.dumps({"calls": [call]}), encoding="utf-8")


HARD, EASY = "rest-reclamacao-atraso", "rest-preco-pizza-grande"


def _study(tmp_path: Path, *, advisor_cost: float, easy_consults: bool, latency: float = 2.0) -> dict:
    cases = [HARD, EASY]
    _rows(tmp_path / "baseline", cases, cost_usd=0.004)
    _rows(tmp_path / "v1", cases, cost_usd=0.001, passed=0.0)  # o barato sozinho erra
    _rows(tmp_path / "v2", cases, cost_usd=0.006)  # o mais forte sozinho
    _rows(tmp_path / "v3", cases, cost_usd=advisor_cost, latency=latency)
    _rows(tmp_path / "v4", cases, cost_usd=0.005)  # mais esforço
    for rep in range(2):
        _recording(tmp_path / "v3", HARD, rep, consulted=True)
        _recording(tmp_path / "v3", EASY, rep, consulted=easy_consults)
    return variants.study_report("customer_reply", base_dir=tmp_path)


def test_the_advisor_is_adopted_only_when_it_wins_on_every_rule(tmp_path) -> None:
    report = _study(tmp_path / "a", advisor_cost=0.003, easy_consults=False)
    [decision] = report["decisions"]
    assert decision == {"code": "C3", "adopt": True, "reasons": [], "warnings": []}
    advisor = next(item for item in report["variants"] if item["code"] == "C3")["advisor"]
    assert (advisor["easyRate"], advisor["hardRate"]) == (0.0, 1.0)
    assert advisor["costShare"] == pytest.approx(2 * 24_316 / 1_000_000 / (4 * 0.003))

    # Mais caro por caso resolvido que o mais esforço (C4), consultando em todo caso fácil e lento demais.
    report = _study(tmp_path / "b", advisor_cost=0.0055, easy_consults=True, latency=25.0)
    [decision] = report["decisions"]
    assert decision["adopt"] is False
    joined = " | ".join(decision["reasons"])
    assert "não ganhou de C4" in joined and "casos fáceis" in joined and "25.0 s" in joined
    text = variants.render_report(report)
    assert "C3: Não adote." in text and "conselheiro: consultou em 100% dos casos" in text


def test_without_runs_the_report_says_what_is_missing(tmp_path) -> None:
    report = variants.study_report("owner_chat", base_dir=tmp_path)
    [decision] = report["decisions"]
    assert decision["adopt"] is False and "faltam rodadas" in decision["reasons"][0]
    assert report["advisorPrompt"].startswith("advisor@")


def test_the_list_command_shows_every_variant(capsys) -> None:
    assert variants.main(["list"]) == 0
    out = capsys.readouterr().out
    for variant in variants.STUDY:
        assert f"{variant.code} ({variant.folder})" in out
    assert "AI_ADVISOR_TASKS=owner_chat" in out and "advisor@" in out
