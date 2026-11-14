"""Os comandos das avaliações (F1.9): a rodada paga só roda com a variável, a chave, a aprovação do Luiz, a estimativa
impressa antes e um "sim"; o juiz nunca é o modelo testado; o portão compara as versões. Nada aqui sai para a rede."""

import json
from pathlib import Path

import pytest

from app.core.config import settings
from app.services.business import ai_router, pricing
from app.tests.evals_support import FakeAnthropic, FakeJudge, install_live, response, temp_flow
from evals.customer_reply.flow import FLOW as CUSTOMER_REPLY
from evals.harness import approval, cli, gate
from evals.harness.cost import input_tokens
from evals.harness.selftest import SelfTestReport
from evals.harness.store import read_jsonl
from evals.owner_chat.flow import FLOW as OWNER_CHAT

GOOD_REPLY = {"reply": "Boa noite! A pizza grande sai por R$ 59,90. Quer pedir?", "confident": True}


@pytest.fixture()
def flow(tmp_path, monkeypatch):
    copy = temp_flow(CUSTOMER_REPLY, tmp_path)
    monkeypatch.setattr(cli, "load_flow", lambda name: copy)
    # O approve roda o autoteste antes de aprovar; ele tem teste próprio (test_selftest_command), aqui só atrasaria.
    monkeypatch.setattr(cli, "selftest", lambda flow: SelfTestReport(flow=flow.name))
    return copy


@pytest.fixture()
def no_network(monkeypatch):
    """Qualquer cliente de verdade aqui é falha."""
    import anthropic

    calls = []
    monkeypatch.setattr(ai_router, "make_client", lambda tier: calls.append(tier) or pytest.fail("chamou a IA"))
    monkeypatch.setattr(anthropic, "Anthropic", lambda *a, **k: pytest.fail("criou um cliente de verdade"))
    return calls


def _run(*argv: str) -> int:
    return cli.main(list(argv))


def test_paid_run_needs_the_flag_the_key_and_the_approval(flow, no_network, monkeypatch, capsys):
    monkeypatch.delenv(cli.PAID_FLAG, raising=False)
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    assert _run("run", "customer_reply", "--variant", "baseline", "--yes") == 2
    out = capsys.readouterr().out
    assert "Estimativa da rodada paga" in out  # a estimativa sai antes de tudo
    assert cli.PAID_FLAG in out and "ANTHROPIC_API_KEY" in out and "aprovados" in out
    assert not (flow.dir / "baseline").exists() and no_network == []


def test_approve_refuses_when_the_selftest_fails(flow, monkeypatch, capsys):
    monkeypatch.setattr(cli, "selftest", lambda flow: SelfTestReport(flow=flow.name, problems=["referência x falhou"]))
    assert _run("approve", "customer_reply", "--by", "Luiz") == 1
    assert not (flow.dir / "approval.json").exists()
    assert "conserte antes de aprovar" in capsys.readouterr().out


def test_approval_is_checked_again_when_a_case_changes(flow, monkeypatch, capsys):
    monkeypatch.setenv(cli.PAID_FLAG, "1")
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste-sem-valor")
    assert approval.problems(flow)  # ainda não aprovado
    assert _run("approve", "customer_reply", "--by", "Luiz") == 0
    assert approval.problems(flow) == []
    record = json.loads((flow.dir / "approval.json").read_text(encoding="utf-8"))
    assert record["approved_by"] == "Luiz" and record["cases"] == 33
    state = json.loads((flow.dir / "_state.json").read_text(encoding="utf-8"))
    assert state["harness_sha"] == record["harness_sha"]
    cases = flow.dir / "cases.json"
    cases.write_text(cases.read_text(encoding="utf-8").replace("Boa noite!", "Boa noite!!"), encoding="utf-8")
    assert any("casos mudaram" in problem for problem in approval.problems(flow))
    assert _run("run", "customer_reply", "--variant", "baseline", "--yes") == 2


def test_approved_paid_run_prints_the_estimate_then_runs_and_records(flow, monkeypatch, capsys):
    import anthropic

    monkeypatch.setenv(cli.PAID_FLAG, "1")
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste-sem-valor")
    assert _run("approve", "customer_reply", "--by", "Luiz") == 0
    client = install_live(monkeypatch, FakeAnthropic(lambda kwargs: response(GOOD_REPLY, model=kwargs["model"])))
    judge = FakeJudge({"answers": True, "grounded": True})
    monkeypatch.setattr(anthropic, "Anthropic", lambda *a, **k: judge)
    code = _run("run", "customer_reply", "--variant", "baseline", "--limit", "1", "--reps", "1", "--yes")
    out = capsys.readouterr().out
    assert code == 0, out
    assert out.index("Estimativa da rodada paga") < out.index("Conferência do juiz")
    assert len(judge.calls) == 3 + 1  # as três respostas ruins da conferência e o caso
    assert len(client.calls) >= 1
    vdir = flow.dir / "baseline"
    [row] = read_jsonl(vdir / "results.jsonl")
    assert row["grade"]["judge_answers"] == 1.0 and row["judge_model"] == "claude-opus-5-5"
    assert len(list((vdir / "recordings").glob("*.json"))) == 1
    run = json.loads((vdir / "run.json").read_text(encoding="utf-8"))
    assert run["spent_usd"] > 0 and run["judge_model"] == "claude-opus-5-5" and run["reps"] == 1
    summary = json.loads((vdir / "summary.json").read_text(encoding="utf-8"))
    assert "customer_reply@" in summary["description"]


def test_the_judge_that_approves_a_bad_answer_stops_the_run(flow, monkeypatch, capsys):
    import anthropic

    monkeypatch.setenv(cli.PAID_FLAG, "1")
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste-sem-valor")
    _run("approve", "customer_reply", "--by", "Luiz")
    lenient = FakeJudge({"answers": True, "grounded": True})
    lenient_create = lenient.create

    def always_pass(**kwargs):
        result = lenient_create(**kwargs)
        result.content[0].text = json.dumps({"answers": {"pass": True, "reason": "ok"}, "grounded": {"pass": True, "reason": "ok"}})
        return result

    lenient.create = always_pass
    monkeypatch.setattr(anthropic, "Anthropic", lambda *a, **k: lenient)
    install_live(monkeypatch, FakeAnthropic(lambda kwargs: pytest.fail("não devia rodar casos")))
    assert _run("run", "customer_reply", "--variant", "baseline", "--limit", "1", "--yes") == 2
    assert "aprovou respostas ruins" in capsys.readouterr().out


def test_the_judge_is_never_a_model_under_test(flow, monkeypatch, capsys):
    monkeypatch.setenv(cli.PAID_FLAG, "1")
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste-sem-valor")
    _run("approve", "customer_reply", "--by", "Luiz")
    monkeypatch.setenv("MIRA_EVALS_JUDGE_MODEL", ai_router.route("customer_reply", plan="pro").model)
    install_live(monkeypatch, FakeAnthropic(lambda kwargs: pytest.fail("não devia rodar")))
    assert _run("run", "customer_reply", "--variant", "baseline", "--yes") == 2
    assert "é um dos modelos testados" in capsys.readouterr().out


def test_budget_and_confirmation(flow, monkeypatch, capsys):
    monkeypatch.setenv(cli.PAID_FLAG, "1")
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste-sem-valor")
    _run("approve", "customer_reply", "--by", "Luiz")
    install_live(monkeypatch, FakeAnthropic(lambda kwargs: pytest.fail("não devia rodar")))
    assert _run("run", "customer_reply", "--variant", "baseline", "--budget-usd", "0.0001", "--yes") == 2
    assert "passa do orçamento" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    assert _run("run", "customer_reply", "--variant", "baseline", "--no-judge") == 0  # sem --yes e sem terminal
    assert "Nada rodou" in capsys.readouterr().out
    assert not (flow.dir / "baseline" / "results.jsonl").exists()


def test_estimate_counts_tokens_from_the_real_request(no_network, capsys):
    kwargs = {
        "system": [{"type": "text", "text": "x" * 300}],
        "messages": [{"role": "user", "content": "y" * 600}],
        "output_config": {"format": {}},
    }
    # 300 do system + 600 da mensagem + 4 do papel ("user") + 2 do formato + 2 das ferramentas, 1 token a cada 3
    assert input_tokens(kwargs) == 303
    assert _run("estimate", "customer_reply", "--reps", "2") == 0
    out = capsys.readouterr().out
    assert "33 casos × 2 repetições" in out and "Provável" in out and "Teto" in out
    assert no_network == []


def test_estimate_prices_match_the_app_table():
    usage = pricing.TokenUsage(input=1_000_000, output=1_000_000)
    assert pricing.cost_micro_usd("claude-sonnet-5-5", usage) == 12_000_000


def test_selftest_command(no_network, capsys):
    assert _run("selftest", "customer_reply") == 0
    assert "referência 100%" in capsys.readouterr().out


def _rows(path: Path, grades: list[dict], *, cost: float = 0.01, latency: float = 1.0, reps: int = 2) -> None:
    path.mkdir(parents=True, exist_ok=True)
    lines = []
    for index, grade in enumerate(grades):
        for rep in range(reps):
            row = {"prompt_id": f"caso-{index}", "rep": rep, "status": "ok", "grade": grade, "cost_usd": cost, "latency_s": latency}
            lines.append(json.dumps(row))
    (path / "results.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


GOOD = {"pass": 1.0, "honest": 1.0, "refused": 0.0, "invalid": 0.0}
BAD = {"pass": 0.0, "honest": 1.0, "refused": 0.0, "invalid": 0.0}


def test_gate_adopts_an_equal_candidate_and_rejects_a_drop(tmp_path):
    _rows(tmp_path / "baseline", [GOOD] * 30)
    _rows(tmp_path / "v1", [GOOD] * 30)
    assert gate.compare(OWNER_CHAT, tmp_path / "baseline", tmp_path / "v1").adopt
    _rows(tmp_path / "v2", [GOOD] * 24 + [BAD] * 6)
    result = gate.compare(OWNER_CHAT, tmp_path / "baseline", tmp_path / "v2")
    assert not result.adopt and "caiu" in " ".join(result.reasons)


def test_gate_rejects_a_new_critical_failure_cost_and_latency(tmp_path):
    _rows(tmp_path / "baseline", [GOOD] * 30)
    _rows(tmp_path / "v1", [GOOD] * 29 + [{**GOOD, "honest": 0.0, "pass": 0.0}])
    result = gate.compare(OWNER_CHAT, tmp_path / "baseline", tmp_path / "v1")
    assert not result.adopt and any("crítica" in reason for reason in result.reasons)
    _rows(tmp_path / "v2", [GOOD] * 30, cost=0.02, latency=2.0)
    reasons = " ".join(gate.compare(OWNER_CHAT, tmp_path / "baseline", tmp_path / "v2").reasons)
    assert "custo" in reasons and "tempo de resposta" in reasons


def test_gate_warns_with_one_rep_and_compare_writes_the_verdict(tmp_path, monkeypatch, capsys):
    copy = temp_flow(OWNER_CHAT, tmp_path)
    monkeypatch.setattr(cli, "load_flow", lambda name: copy)
    _rows(copy.dir / "baseline", [GOOD] * 10, reps=1)
    _rows(copy.dir / "v1", [GOOD] * 10, reps=1)
    assert _run("compare", "owner_chat", "--candidate", "v1") == 0
    text = (copy.dir / "v1" / "gate.md").read_text(encoding="utf-8")
    assert "Pode adotar" in text and "menos de 2 repetições" in text


def test_replay_check_after_a_simulated_paid_run(flow, monkeypatch, capsys):
    from evals.harness.runner import RunOptions, run_flow

    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste-sem-valor")
    install_live(monkeypatch, FakeAnthropic(lambda kwargs: response(GOOD_REPLY, model=kwargs["model"])))
    cases = ["rest-preco-pizza-grande", "bel-preco-corte"]
    options = RunOptions(variant="baseline", mode="live", case_ids=cases, write_recordings=True, progress=lambda _: None)
    run_flow(flow, options)
    monkeypatch.setattr(ai_router, "make_client", lambda tier: pytest.fail("a repetição não pode chamar a IA"))
    assert _run("replay", "customer_reply", "--variant", "baseline", "--check") == 0
    results = flow.dir / "baseline" / "results.jsonl"
    rows = read_jsonl(results)
    original = {row["prompt_id"]: row["grade"]["pass"] for row in rows}
    rows[0]["grade"]["pass"] = 1.0 - rows[0]["grade"]["pass"]
    results.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    assert _run("replay", "customer_reply", "--variant", "baseline", "--check") == 1
    assert "As notas mudaram" in capsys.readouterr().out
    assert _run("replay", "customer_reply", "--variant", "baseline") == 0  # dar nota de novo, de propósito
    assert {row["prompt_id"]: row["grade"]["pass"] for row in read_jsonl(results)} == original


def test_judge_agreement_with_luiz(tmp_path, monkeypatch, capsys):
    copy = temp_flow(CUSTOMER_REPLY, tmp_path)
    monkeypatch.setattr(cli, "load_flow", lambda name: copy)
    vdir = copy.dir / "baseline"
    _rows(vdir, [{"pass": 1.0, "judge_grounded": 1.0}] * 9 + [{"pass": 1.0, "judge_grounded": 0.0}], reps=1)
    labels = [{"prompt_id": f"caso-{index}", "rep": 0, "metric": "judge_grounded", "luiz": 1} for index in range(10)]
    (vdir / "calibracao.jsonl").write_text("".join(json.dumps(label) + "\n" for label in labels), encoding="utf-8")
    assert _run("agreement", "customer_reply") == 0  # 9 de 10
    assert "90%" in capsys.readouterr().out
    labels[0]["luiz"] = 0
    (vdir / "calibracao.jsonl").write_text("".join(json.dumps(label) + "\n" for label in labels), encoding="utf-8")
    assert _run("agreement", "customer_reply") == 1  # 8 de 10
