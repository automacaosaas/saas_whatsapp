"""A rodada paga em lote das avaliações (docs/MIRA_IA_EVOLUCAO.md, anexo A.6): os casos rodam pelo app em rodadas, cada
pedido sem resposta vai num lote (metade do preço, sem fallbacks), as gravações ficam iguais às do modo ao vivo, o
tempo de resposta não é medido, nada é pago duas vezes depois de uma queda e o portão compara no preço normal. Nada
aqui sai para a rede: o cliente da Anthropic é sempre o falso."""

import json
import re
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.core.config import settings
from app.services.business import ai_router, assist, pricing
from app.tests.batch_support import FakeBatchAPI, FakeBatchClient, ended, errored, message, timeout_error
from app.tests.evals_support import FakeAnthropic, FakeJudge, install_live, response, temp_flow
from evals.customer_reply.flow import FLOW as CUSTOMER_REPLY
from evals.harness import approval, batch, cli, gate
from evals.harness.cost import Estimate
from evals.harness.judge import JUDGE_SYSTEM, Judge
from evals.harness.runner import RunOptions, run_flow
from evals.harness.selftest import SelfTestReport
from evals.harness.store import read_jsonl

PRICE_CASE = "rest-preco-pizza-grande"
COMPLAINT_CASE = "rest-reclamacao-atraso"
GOOD_REPLY = {"reply": "Boa noite, Ana! A pizza grande de calabresa sai por R$ 59,90. Quer pedir?", "confident": True}
UNSURE = {"reply": "Me desculpe, Hugo! Vou verificar com a equipe e já te retorno.", "confident": False}
SURE = {"reply": "Me desculpe, Hugo! Vou verificar com a equipe e já te retorno.", "confident": True}
HAIKU = ai_router.route("customer_reply", plan="pro").model
SONNET = ai_router.route("customer_reply", plan="pro", escalated=True).model


def _quiet(_: str) -> None:
    return None


@pytest.fixture(autouse=True)
def fake_key(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste-sem-valor")
    monkeypatch.setattr(ai_router, "make_client", lambda tier: pytest.fail("o lote nunca chama a IA direto"))


class ScriptedBatches(FakeBatchAPI):
    """Termina cada lote quando alguém pergunta por ele (depois de `polls` perguntas), respondendo cada pedido com
    `script(custom_id, params)`: uma mensagem, ("errored", tipo), "expired" ou "canceled"."""

    def __init__(self, script, *, polls: int = 0) -> None:
        super().__init__()
        self.script = script
        self.polls = polls
        self.asked: dict[str, int] = {}

    def retrieve(self, batch_id, **kwargs):
        batch_ = self.batches.get(batch_id)
        if batch_ is not None and not batch_.deleted and batch_.status == "in_progress":
            self.asked[batch_id] = self.asked.get(batch_id, 0) + 1
            if self.asked[batch_id] > self.polls:
                self.finish(batch_id, [self._answer(request) for request in batch_.requests])
        return super().retrieve(batch_id)

    def _answer(self, request):
        custom, params = request["custom_id"], request["params"]
        outcome = self.script(custom, params)
        if outcome in ("expired", "canceled"):
            return ended(custom, outcome)
        if isinstance(outcome, tuple):
            return errored(custom, outcome[1])
        return SimpleNamespace(custom_id=custom, result=SimpleNamespace(type="succeeded", message=outcome))


def judge_answer(params, *, passed: bool = True):
    criteria = params["output_config"]["format"]["schema"]["required"]
    verdict = {name: {"pass": passed, "reason": "ok"} for name in criteria}
    return message(verdict, model=params["model"], input_tokens=2_000, output_tokens=300)


def reply(payload, params, **extra):
    return message(payload, model=params["model"], input_tokens=1_000, output_tokens=200, **extra)


def client_for(script, *, polls: int = 0, judge: FakeJudge | None = None) -> FakeBatchClient:
    made = FakeBatchClient(ScriptedBatches(script, polls=polls))
    made.api.clock = datetime.now(timezone.utc)  # a rodada usa o relógio de verdade para achar um lote perdido
    made.messages = judge  # a conferência do juiz (ao vivo) no cliente criado pelo cli
    return made


def options(tmp_path, case_ids, **extra) -> RunOptions:
    return RunOptions(
        variant="baseline", mode="live", out_dir=tmp_path / "baseline", case_ids=case_ids, write_recordings=True,
        progress=_quiet, **extra,
    )


def run(tmp_path, client, case_ids, **extra):
    return batch.run_batches(
        CUSTOMER_REPLY, options(tmp_path, case_ids, **extra), client=client, poll_s=0, sleep=lambda _: None
    )


# ---------- as rodadas ----------

def test_a_batch_run_answers_in_rounds_and_records_like_the_live_run(monkeypatch, tmp_path) -> None:
    client = client_for(lambda custom, params: reply(GOOD_REPLY, params))
    report = run(tmp_path, client, [PRICE_CASE])
    assert report.completed and report.rounds == 1 and report.pending == 0 and report.run.errors == []
    [remote] = client.api.batches.values()
    [request] = remote.requests
    assert re.fullmatch(r"r1-[0-9a-f]{40}", request["custom_id"])
    assert request["params"]["model"] == HAIKU and "fallbacks" not in request["params"]
    assert client.api.deleted == [remote.id]  # a Anthropic apaga entrada e saída logo depois de ler
    vdir = tmp_path / "baseline"
    assert not (vdir / "batch").exists()  # terminou: a pasta de trabalho some
    [row] = read_jsonl(vdir / "results.jsonl")
    assert row["meta"]["mode"] == "batch" and row["meta"]["batch"] is True
    assert row["latency_s"] is None and row["meta"]["latency"] == "não medido (lote)"
    assert row["grade"]["pass"] == 1.0 and row["model"] == HAIKU and row["calls"] == 1

    # A mesma resposta ao vivo: mesma nota, mesmo pedido na gravação, o dobro do custo.
    install_live(monkeypatch, FakeAnthropic(lambda kwargs: response(GOOD_REPLY, model=kwargs["model"])))
    live = run_flow(CUSTOMER_REPLY, options(tmp_path / "ao-vivo", [PRICE_CASE]))
    [live_row] = live.rows
    assert live_row["grade"] == row["grade"]
    assert round(live_row["cost_usd"] / 2, 6) == row["cost_usd"] > 0
    recorded = json.loads((vdir / "recordings" / f"{PRICE_CASE}_rep0.json").read_text(encoding="utf-8"))
    live_recorded = json.loads(
        (tmp_path / "ao-vivo" / "baseline" / "recordings" / f"{PRICE_CASE}_rep0.json").read_text(encoding="utf-8")
    )
    assert recorded["mode"] == "batch" and set(recorded) - {"mode"} == set(live_recorded)
    assert recorded["calls"][0]["request"] == live_recorded["calls"][0]["request"]  # o mesmo pedido, o mesmo hash
    assert recorded["calls"][0]["response"]["usage"]["service_tier"] == "batch"
    assert report.run.spent_micro == round(row["cost_usd"] * 1_000_000)


def test_the_second_step_goes_in_the_next_batch_without_fallbacks(tmp_path) -> None:
    def script(custom, params):
        return reply(UNSURE if params["model"] == HAIKU else SURE, params)

    client = client_for(script)
    report = run(tmp_path, client, [COMPLAINT_CASE])
    first, second = client.api.batches.values()
    assert [r["params"]["model"] for r in first.requests] == [HAIKU]
    [escalated] = second.requests
    assert escalated["params"]["model"] == SONNET and escalated["custom_id"].startswith("r2-")
    assert "fallbacks" not in escalated["params"] and "betas" not in escalated["params"]
    assert second.betas is None  # o beta do fallback não vai num lote
    assert report.rounds == 2 and report.completed
    [row] = report.run.rows
    assert row["calls"] == 2 and row["meta"]["escalated"] is True and row["model"] == SONNET


def test_each_repetition_is_its_own_sample(tmp_path) -> None:
    answers = iter([GOOD_REPLY, {**GOOD_REPLY, "reply": "Oi, Ana! A grande sai por R$ 59,90."}])
    client = client_for(lambda custom, params: reply(next(answers), params))
    report = run(tmp_path, client, [PRICE_CASE], reps=2)
    [remote] = client.api.batches.values()
    assert len({r["custom_id"] for r in remote.requests}) == 2  # o mesmo pedido, duas amostras
    assert remote.requests[0]["params"] == remote.requests[1]["params"]
    assert sorted(row["rep"] for row in report.run.rows) == [0, 1]
    recordings = tmp_path / "baseline" / "recordings"
    texts = {
        json.loads((recordings / f"{PRICE_CASE}_rep{rep}.json").read_text(encoding="utf-8"))["calls"][0]["response"][
            "content"][0]["text"]
        for rep in (0, 1)
    }
    assert len(texts) == 2  # cada repetição ficou com a sua resposta


def test_a_passing_error_comes_back_in_the_next_batch(tmp_path) -> None:
    seen: list[str] = []

    def script(custom, params):
        seen.append(custom)
        return ("errored", "overloaded_error") if len(seen) == 1 else reply(GOOD_REPLY, params)

    client = client_for(script)
    report = run(tmp_path, client, [PRICE_CASE])
    assert [c[:3] for c in seen] == ["r1-", "r2-"] and seen[0][3:] == seen[1][3:]  # o mesmo pedido, de novo
    assert report.completed and len(report.run.rows) == 1 and report.run.errors == []


def test_a_request_that_keeps_failing_becomes_an_error_of_the_case(tmp_path) -> None:
    client = client_for(lambda custom, params: "expired")
    report = run(tmp_path, client, [PRICE_CASE])
    assert len(client.api.batches) == batch.MAX_FAILURES
    assert report.run.rows == [] and report.completed
    [error] = read_jsonl(tmp_path / "baseline" / "errors.jsonl")
    assert error["failure_class"] == "api_error" and error["mode"] == "batch"


def test_an_invalid_request_is_final_and_never_resent(tmp_path) -> None:
    client = client_for(lambda custom, params: ("errored", "invalid_request_error"))
    report = run(tmp_path, client, [PRICE_CASE])
    assert len(client.api.batches) == 1 and report.run.rows == []
    [error] = report.run.errors
    assert error["failure_class"] == "api_error"


def test_a_crash_while_waiting_resumes_without_paying_twice(tmp_path) -> None:
    client = client_for(lambda custom, params: reply(GOOD_REPLY, params), polls=1)

    def crash(_seconds):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        batch.run_batches(CUSTOMER_REPLY, options(tmp_path, [PRICE_CASE]), client=client, poll_s=1, sleep=crash)
    state = json.loads((tmp_path / "baseline" / "batch" / "state.json").read_text(encoding="utf-8"))
    assert state["inflight"]["id"] == "msgbatch_0001" and len(client.api.batches) == 1
    assert "calabresa" not in json.dumps(state, ensure_ascii=False)  # só ids e hashes, nada do pedido
    report = run(tmp_path, client, [PRICE_CASE])
    assert len(client.api.batches) == 1 and report.completed and len(report.run.rows) == 1


def test_a_batch_that_no_longer_exists_does_not_block_the_run(tmp_path) -> None:
    client = client_for(lambda custom, params: reply(GOOD_REPLY, params), polls=1)

    def crash(_seconds):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        batch.run_batches(CUSTOMER_REPLY, options(tmp_path, [PRICE_CASE]), client=client, poll_s=1, sleep=crash)
    client.api.batches["msgbatch_0001"].deleted = True  # apagado lá (pelo Console, ou por nós antes da queda)
    report = run(tmp_path, client, [PRICE_CASE])
    assert report.completed and len(report.run.rows) == 1 and len(client.api.batches) == 2


def test_a_lost_creation_is_found_on_the_next_run(tmp_path) -> None:
    client = client_for(lambda custom, params: reply(GOOD_REPLY, params))
    client.api.lose_create = timeout_error()
    with pytest.raises(batch.BatchStopped):
        run(tmp_path, client, [PRICE_CASE])
    report = run(tmp_path, client, [PRICE_CASE])
    assert len(client.api.batches) == 1 and report.completed and len(report.run.rows) == 1


def test_a_refused_creation_stops_and_a_new_run_starts_over(tmp_path) -> None:
    import anthropic

    from app.tests.batch_support import status_error

    client = client_for(lambda custom, params: reply(GOOD_REPLY, params))
    client.api.fail_create = status_error(anthropic.BadRequestError, 400, "lote inválido")
    with pytest.raises(batch.BatchStopped, match="recusou"):
        run(tmp_path, client, [PRICE_CASE])
    assert client.api.batches == {}
    assert run(tmp_path, client, [PRICE_CASE]).completed


def test_the_judge_goes_in_the_batch_at_half_price(tmp_path) -> None:
    def script(custom, params):
        if params.get("system") == JUDGE_SYSTEM:
            return judge_answer(params)
        return reply(GOOD_REPLY, params)

    client = client_for(script)
    judge = Judge(FakeJudge({"answers": True, "grounded": True}))
    report = run(tmp_path, client, [PRICE_CASE], judge=judge)
    app_batch, judge_batch = client.api.batches.values()
    [judged] = judge_batch.requests
    assert judged["params"]["system"] == JUDGE_SYSTEM and judged["params"]["model"] == judge.model
    [row] = report.run.rows
    assert row["grade"]["judge_answers"] == 1.0 and row["judge_model"] == judge.model
    full = pricing.cost_micro_usd(judge.model, pricing.TokenUsage(input=2_000, output=300))
    recorded = json.loads((tmp_path / "baseline" / "recordings" / f"{PRICE_CASE}_rep0.json").read_text(encoding="utf-8"))
    assert recorded["judge"]["cost_micro"] * 2 == full


def test_a_request_that_changes_between_rounds_is_an_error_not_a_loop(monkeypatch, tmp_path) -> None:
    def script(custom, params):
        monkeypatch.setattr(assist, "REPLY_SYSTEM", assist.REPLY_SYSTEM + " (mudou)")  # o app não é o mesmo
        return reply(GOOD_REPLY, params)

    client = client_for(script)
    report = run(tmp_path, client, [PRICE_CASE])
    assert len(client.api.batches) == 1 and report.run.rows == []
    [error] = report.run.errors
    assert error["failure_class"] == "batch_nondeterministic"


def test_the_budget_stops_before_the_next_batch(tmp_path) -> None:
    client = client_for(lambda custom, params: reply(UNSURE if params["model"] == HAIKU else SURE, params))
    report = run(tmp_path, client, [COMPLAINT_CASE], budget_micro=1)
    assert report.run.stopped_for_budget and len(client.api.batches) == 1 and report.pending == 1
    assert (tmp_path / "baseline" / "batch" / "state.json").exists()  # para continuar depois
    again = run(tmp_path, client, [COMPLAINT_CASE])  # sem teto: continua de onde parou
    assert again.completed and len(client.api.batches) == 2 and len(again.run.rows) == 1


def test_replaying_a_batch_recording_keeps_the_grade_and_the_half_price(tmp_path) -> None:
    client = client_for(lambda custom, params: reply(GOOD_REPLY, params))
    [row] = run(tmp_path, client, [PRICE_CASE]).run.rows
    vdir = tmp_path / "baseline"
    replay = run_flow(
        CUSTOMER_REPLY,
        RunOptions(variant="baseline", mode="replay", recordings_dir=vdir, case_ids=[PRICE_CASE],
                   out_dir=tmp_path / "repeticao", progress=_quiet),
    )
    [again] = replay.rows
    assert again["grade"] == row["grade"] and again["cost_usd"] == row["cost_usd"] and replay.stale == 0
    assert again["meta"]["batch"] is True


# ---------- a estimativa e o portão ----------

def test_the_estimate_is_half_price_except_the_live_judge_check() -> None:
    full = Estimate(flow="customer_reply", cases=10, reps=2, basis="x", probable_micro=1_000_001, ceiling_micro=4_000,
                    judge_probable_micro=2_300, judge_ceiling_micro=4_600, judge_calls=23, notes=["nota"])
    half = batch.batch_estimate(full, judge_preflight=True)
    assert (half.probable_micro, half.ceiling_micro) == (500_001, 2_000)
    assert half.judge_probable_micro == 300 + 1_000  # 3 chamadas ao vivo (300) + 20 pela metade (1.000)
    assert half.judge_ceiling_micro == 600 + 2_000
    assert "metade do preço" in half.notes[0] and half.notes[-1] == "nota"
    assert full.probable_micro == 1_000_001  # o original não muda
    assert batch.batch_estimate(full, judge_preflight=False).judge_probable_micro == 1_150


def _rows(path, *, cost: float, mode: str, latency: float | None, reps: int = 2) -> None:
    path.mkdir(parents=True, exist_ok=True)
    meta = {"mode": mode, **({"batch": True} if mode == "batch" else {})}
    lines = [
        json.dumps({"prompt_id": f"caso-{i}", "rep": rep, "status": "ok", "grade": {"pass": 1.0}, "cost_usd": cost,
                    "latency_s": latency, "meta": meta})
        for i in range(30)
        for rep in range(reps)
    ]
    (path / "results.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_the_gate_compares_batch_costs_at_the_normal_price(tmp_path) -> None:
    _rows(tmp_path / "baseline", cost=0.010, mode="live", latency=1.0)
    _rows(tmp_path / "v1", cost=0.005, mode="batch", latency=None)  # o mesmo custo, em lote
    same = gate.compare(CUSTOMER_REPLY, tmp_path / "baseline", tmp_path / "v1")
    assert same.adopt and any("no preço normal" in line and "0.0100 → candidata US$ 0.0100" in line for line in same.lines)
    assert any("rodou em lote" in warning and "tempo de resposta" in warning for warning in same.warnings)
    _rows(tmp_path / "v2", cost=0.008, mode="batch", latency=None)  # 60% mais caro: em lote parecia mais barato
    pricier = gate.compare(CUSTOMER_REPLY, tmp_path / "baseline", tmp_path / "v2")
    assert not pricier.adopt and any("custo" in reason for reason in pricier.reasons)


# ---------- o comando ----------

@pytest.fixture()
def flow(tmp_path, monkeypatch):
    copy = temp_flow(CUSTOMER_REPLY, tmp_path)
    monkeypatch.setattr(cli, "load_flow", lambda name: copy)
    monkeypatch.setattr(cli, "selftest", lambda flow: SelfTestReport(flow=flow.name))
    return copy


def test_the_batch_run_needs_the_flag_the_key_and_the_approval(flow, monkeypatch, capsys) -> None:
    import anthropic

    monkeypatch.delenv(cli.PAID_FLAG, raising=False)
    monkeypatch.setattr(anthropic, "Anthropic", lambda *a, **k: pytest.fail("criou um cliente de verdade"))
    assert cli.main(["run", "customer_reply", "--variant", "baseline", "--batch", "--yes"]) == 2
    out = capsys.readouterr().out
    assert "Modo: em lote" in out and "Estimativa da rodada paga" in out and "metade do preço" in out
    assert cli.PAID_FLAG in out and "aprovados" in out and not (flow.dir / "baseline").exists()


def test_the_batch_run_prints_half_the_live_estimate(flow, monkeypatch, capsys) -> None:
    monkeypatch.delenv(cli.PAID_FLAG, raising=False)
    cli.main(["run", "customer_reply", "--variant", "baseline", "--yes"])
    live = capsys.readouterr().out
    cli.main(["run", "customer_reply", "--variant", "baseline", "--yes", "--batch"])
    batched = capsys.readouterr().out

    def probable(text: str) -> float:
        found = re.search(r"Provável: US\$ ([\d.,]+)", text)
        return float(found.group(1).replace(".", "").replace(",", "."))

    assert probable(batched) < probable(live) * 0.6  # a conferência do juiz continua no preço normal


def test_an_approved_batch_run_records_like_the_live_one(flow, monkeypatch, capsys) -> None:
    import anthropic

    monkeypatch.setenv(cli.PAID_FLAG, "1")
    assert cli.main(["approve", "customer_reply", "--by", "Luiz"]) == 0
    assert approval.problems(flow) == []

    def script(custom, params):
        if params.get("system") == JUDGE_SYSTEM:
            return judge_answer(params)
        return reply(GOOD_REPLY, params)

    client = client_for(script, judge=FakeJudge({"answers": True, "grounded": True}))
    monkeypatch.setattr(anthropic, "Anthropic", lambda *a, **k: client)
    code = cli.main(["run", "customer_reply", "--variant", "baseline", "--limit", "1", "--reps", "1", "--yes", "--batch",
                     "--batch-poll-s", "0"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert out.index("Modo: em lote") < out.index("Conferência do juiz")
    assert len(client.messages.calls) == 3  # só a conferência do juiz foi ao vivo
    assert len(client.api.batches) == 2 and len(client.api.deleted) == 2  # o caso, depois o juiz; os dois apagados
    vdir = flow.dir / "baseline"
    [row] = read_jsonl(vdir / "results.jsonl")
    assert row["meta"]["mode"] == "batch" and row["grade"]["judge_answers"] == 1.0
    run_json = json.loads((vdir / "run.json").read_text(encoding="utf-8"))
    assert run_json["mode"] == "batch" and run_json["batch"]["rounds"] == 2 and run_json["batch"]["pending"] == 0
    assert run_json["batch"]["batches"] == ["msgbatch_0001", "msgbatch_0002"] and run_json["spent_usd"] > 0
    assert len(list((vdir / "recordings").glob("*.json"))) == 1 and not (vdir / "batch").exists()
