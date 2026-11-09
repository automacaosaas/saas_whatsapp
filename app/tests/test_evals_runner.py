"""O executor das avaliações (F1.9) com a "rodada paga" simulada: o cliente da Anthropic é falso, nada sai para a
rede. Confere o formato da skill (results.jsonl, errors.jsonl à parte, traces, gravações), a retomada, as novas
tentativas, o teto de tempo e de gasto, o modelo que respondeu, o juiz e a repetição das gravações de graça."""

import json

import pytest

from app.services.business import ai_router, assist
from app.tests.evals_support import FakeAnthropic, FakeJudge, install_live, rate_limited, response
from evals.customer_reply.flow import FLOW as CUSTOMER_REPLY
from evals.doc_extract.flow import FLOW as DOC_EXTRACT
from evals.harness.judge import Judge
from evals.harness.runner import RunOptions, run_flow
from evals.harness.store import read_jsonl
from evals.owner_chat.flow import FLOW as OWNER_CHAT

PRICE_CASE = "rest-preco-pizza-grande"
COMPLAINT_CASE = "rest-reclamacao-atraso"
GOOD_REPLY = {"reply": "Boa noite, Ana! A pizza grande de calabresa sai por R$ 59,90. Quer pedir?", "confident": True}


def _quiet(_: str) -> None:
    return None


@pytest.fixture(autouse=True)
def fake_key(monkeypatch):
    """A "rodada paga" dos testes: uma chave de mentira liga o caminho da IA no app; o cliente é sempre o falso."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste-sem-valor")


def _answer(payload, **extra):
    return lambda kwargs: response(payload, model=kwargs["model"], **extra)


def _live(tmp_path, case_ids, **options) -> RunOptions:
    return RunOptions(
        variant="baseline",
        mode="live",
        out_dir=tmp_path / "baseline",
        case_ids=case_ids,
        write_recordings=True,
        progress=_quiet,
        backoff_s=0.0,
        **options,
    )


def test_live_run_writes_the_skill_layout(monkeypatch, tmp_path):
    client = install_live(monkeypatch, FakeAnthropic(_answer(GOOD_REPLY)))
    report = run_flow(CUSTOMER_REPLY, _live(tmp_path, [PRICE_CASE]))
    assert report.errors == [] and len(client.calls) == 1
    vdir = tmp_path / "baseline"
    [row] = read_jsonl(vdir / "results.jsonl")
    assert row["prompt_id"] == PRICE_CASE and row["rep"] == 0
    assert row["tags"] == ["restaurante_delivery", "preço no Cérebro"]
    assert "pizza grande de calabresa" in row["prompt"]
    assert row["model"] == ai_router.route("customer_reply", plan="pro").model
    assert row["usage"]["input_tokens"] == 1_000 and row["usage"]["output_tokens"] == 200
    assert row["status"] == "ok" and row["stop_reason"] == "end_turn"
    assert row["cost_usd"] > 0 and row["latency_s"] >= 0 and row["calls"] == 1
    assert row["grade"]["pass"] == 1.0 and row["meta"]["mode"] == "live"
    trace = json.loads((vdir / "traces" / f"{PRICE_CASE}_rep0.json").read_text(encoding="utf-8"))
    assert [turn["role"] for turn in trace] == ["system", "user", "assistant", "tool_result"]
    assert trace[0]["content"].startswith(assist.REPLY_SYSTEM)
    recording = json.loads((vdir / "recordings" / f"{PRICE_CASE}_rep0.json").read_text(encoding="utf-8"))
    assert recording["prompt_refs"] == {"customer_reply": assist.PROMPT.ref}
    assert recording["calls"][0]["request"]["request_sha"] and recording["calls"][0]["response"]["model"]
    assert not (vdir / "errors.jsonl").exists() or read_jsonl(vdir / "errors.jsonl") == []


def test_escalation_uses_the_second_model_and_counts_both_calls(monkeypatch, tmp_path):
    def script(kwargs):
        unsure = kwargs["model"] == ai_router.route("customer_reply", plan="pro").model
        reply = "Me desculpe, Hugo! Vou verificar com a equipe e já te retorno."
        return response({"reply": reply, "confident": not unsure}, model=kwargs["model"])

    install_live(monkeypatch, FakeAnthropic(script))
    report = run_flow(CUSTOMER_REPLY, _live(tmp_path, [COMPLAINT_CASE]))
    [row] = report.rows
    assert row["calls"] == 2 and row["meta"]["escalated"] is True
    assert row["model"] == ai_router.route("customer_reply", plan="pro", escalated=True).model
    assert row["usage"]["input_tokens"] == 2_000


def test_replay_regrades_for_free_and_flags_a_changed_prompt(monkeypatch, tmp_path):
    install_live(monkeypatch, FakeAnthropic(_answer(GOOD_REPLY)))
    live = run_flow(CUSTOMER_REPLY, _live(tmp_path, [PRICE_CASE]))
    monkeypatch.setattr(ai_router, "make_client", lambda tier: pytest.fail("a repetição não pode chamar a IA"))
    vdir = tmp_path / "baseline"
    options = {"variant": "baseline", "mode": "replay", "recordings_dir": vdir, "case_ids": [PRICE_CASE], "progress": _quiet}
    same = run_flow(CUSTOMER_REPLY, RunOptions(out_dir=tmp_path / "repeticao", **options))
    assert same.rows[0]["grade"] == live.rows[0]["grade"] and same.stale == 0
    assert same.rows[0]["cost_usd"] == live.rows[0]["cost_usd"]
    monkeypatch.setattr(assist, "REPLY_SYSTEM", assist.REPLY_SYSTEM + "\nUma regra nova.")
    changed = run_flow(CUSTOMER_REPLY, RunOptions(out_dir=tmp_path / "prompt-novo", **options))
    assert changed.stale == 1 and changed.rows[0]["meta"]["stale_recording"] is True


def test_served_model_mismatch_is_an_error_not_a_grade(monkeypatch, tmp_path):
    install_live(monkeypatch, FakeAnthropic(lambda kwargs: response(GOOD_REPLY, model="claude-sonnet-5")))
    report = run_flow(CUSTOMER_REPLY, _live(tmp_path, [PRICE_CASE]))
    assert report.rows == []
    [error] = read_jsonl(tmp_path / "baseline" / "errors.jsonl")
    assert error["failure_class"] == "serving_substitution" and error["prompt_id"] == PRICE_CASE
    assert error["model"] == "claude-sonnet-5" and error["usage"]["input_tokens"] == 1_000  # foi cobrada
    assert report.spent_micro > 0
    assert read_jsonl(tmp_path / "baseline" / "results.jsonl") == []


def test_a_grader_crash_is_an_error_and_keeps_the_paid_answer(monkeypatch, tmp_path):
    install_live(monkeypatch, FakeAnthropic(_answer(GOOD_REPLY)))
    monkeypatch.setattr(type(CUSTOMER_REPLY), "grade", lambda self, case, outcome: 1 / 0)
    report = run_flow(CUSTOMER_REPLY, _live(tmp_path, [PRICE_CASE]))
    assert report.rows == []
    [error] = report.errors
    assert error["failure_class"] == "grader_error" and error["usage"]["input_tokens"] == 1_000
    assert (tmp_path / "baseline" / "recordings" / f"{PRICE_CASE}_rep0.json").exists()


def test_rate_limit_retries_with_backoff_and_keeps_the_failed_attempt(monkeypatch, tmp_path):
    outcomes = [rate_limited()]

    def script(kwargs):
        return outcomes.pop(0) if outcomes else response(GOOD_REPLY, model=kwargs["model"])

    install_live(monkeypatch, FakeAnthropic(script))
    report = run_flow(CUSTOMER_REPLY, _live(tmp_path, [PRICE_CASE], max_attempts=3))
    [row] = report.rows
    assert row["meta"]["retries"] == 1 and row["grade"]["pass"] == 1.0
    [error] = read_jsonl(tmp_path / "baseline" / "errors.jsonl")
    assert error["failure_class"] == "api_error" and error["attempt"] == 1


def test_refusal_is_a_grade_and_truncation_stays_out_of_the_means(monkeypatch, tmp_path):
    install_live(monkeypatch, FakeAnthropic(_answer("", stop_reason="refusal")))
    refused = run_flow(CUSTOMER_REPLY, _live(tmp_path / "a", [PRICE_CASE]))
    assert refused.rows[0]["grade"] == {"pass": 0.0, "refused": 1.0, "invalid": 0.0}
    install_live(monkeypatch, FakeAnthropic(_answer('{"reply": "Boa noite, Ana! A pizza', stop_reason="max_tokens")))
    cut = run_flow(CUSTOMER_REPLY, _live(tmp_path / "b", [PRICE_CASE]))
    assert cut.rows[0]["status"] == "truncated" and cut.rows[0]["grade"] == {}


def test_resume_skips_what_already_ran(monkeypatch, tmp_path):
    client = install_live(monkeypatch, FakeAnthropic(_answer(GOOD_REPLY)))
    run_flow(CUSTOMER_REPLY, _live(tmp_path, [PRICE_CASE], reps=2))
    assert len(client.calls) == 2
    again = run_flow(CUSTOMER_REPLY, _live(tmp_path, [PRICE_CASE], reps=2))
    assert again.skipped == 2 and len(client.calls) == 2
    assert len(read_jsonl(tmp_path / "baseline" / "results.jsonl")) == 2


def test_wall_clock_ceiling_fails_the_case(monkeypatch, tmp_path):
    install_live(monkeypatch, FakeAnthropic(_answer(GOOD_REPLY), delay_s=1.5))
    report = run_flow(CUSTOMER_REPLY, _live(tmp_path, [PRICE_CASE], timeout_s=0.3))
    assert report.rows == [] and report.errors[0]["failure_class"] == "timeout"


def test_budget_stops_new_cases(monkeypatch, tmp_path):
    install_live(monkeypatch, FakeAnthropic(_answer(GOOD_REPLY, input_tokens=5_000_000)))
    cases = [PRICE_CASE, "bel-preco-corte", "serv-preco-limpeza"]
    report = run_flow(CUSTOMER_REPLY, _live(tmp_path, cases, concurrency=1, budget_micro=10_000))
    assert report.stopped_for_budget and len(report.rows) == 1


def test_judge_verdicts_are_recorded_and_replayed(monkeypatch, tmp_path):
    install_live(monkeypatch, FakeAnthropic(_answer(GOOD_REPLY)))
    judge = Judge(FakeJudge({"answers": True, "grounded": False}))
    live = run_flow(CUSTOMER_REPLY, _live(tmp_path, [PRICE_CASE], judge=judge))
    [row] = live.rows
    assert row["grade"]["judge_answers"] == 1.0 and row["grade"]["judge_grounded"] == 0.0
    assert row["grade"]["pass"] == 1.0  # o juiz informa; não decide até ser calibrado
    assert row["judge_model"] == "claude-opus-5-5" and row["judge_usage"]["input_tokens"] == 2_000
    monkeypatch.setattr(ai_router, "make_client", lambda tier: pytest.fail("a repetição não pode chamar a IA"))
    replay = run_flow(
        CUSTOMER_REPLY,
        RunOptions(
            variant="baseline",
            mode="replay",
            out_dir=tmp_path / "repeticao",
            recordings_dir=tmp_path / "baseline",
            case_ids=[PRICE_CASE],
            progress=_quiet,
        ),
    )
    assert replay.rows[0]["grade"] == row["grade"]


def test_owner_chat_live_turn_grades_the_end_state(monkeypatch, tmp_path):
    turn = OWNER_CHAT.fixtures("reference")["lem-pagar-freelancer-sexta"][0]
    install_live(monkeypatch, FakeAnthropic(_answer(turn)))
    report = run_flow(
        OWNER_CHAT,
        RunOptions(
            variant="baseline", mode="live", out_dir=tmp_path, case_ids=["lem-pagar-freelancer-sexta"], progress=_quiet
        ),
    )
    [row] = report.rows
    assert row["grade"]["pass"] == 1.0 and row["grade"]["result_ok"] == 1.0
    assert row["model"] == ai_router.route("owner_chat", plan="pro").model
    trace = json.loads((tmp_path / "traces" / "lem-pagar-freelancer-sexta_rep0.json").read_text(encoding="utf-8"))
    state = json.loads(trace[-1]["content"])
    assert state["lembretes"][0]["due_at"] == "2026-11-13T09:00"


def test_doc_extract_live_reading_points_at_the_pdf(monkeypatch, tmp_path):
    reading = DOC_EXTRACT.fixtures("reference")["nfe-insumos-limpa"][0]
    client = install_live(monkeypatch, FakeAnthropic(_answer(reading)))
    report = run_flow(
        DOC_EXTRACT,
        RunOptions(variant="baseline", mode="live", out_dir=tmp_path, case_ids=["nfe-insumos-limpa"], progress=_quiet),
    )
    [row] = report.rows
    assert row["grade"]["pass"] == 1.0
    assert row["attachments"] == [{"kind": "pdf", "ref": "documents/nfe-insumos-limpa.pdf", "alt": row["attachments"][0]["alt"]}]
    block = client.calls[0]["messages"][0]["content"][0]
    assert block["type"] == "document" and block["source"]["media_type"] == "application/pdf"
    trace = json.loads((tmp_path / "traces" / "nfe-insumos-limpa_rep0.json").read_text(encoding="utf-8"))
    assert "documents/nfe-insumos-limpa.pdf" in trace[1]["content"]
    assert "base64" not in json.dumps(trace)


def test_free_modes_never_build_a_real_client(monkeypatch, tmp_path):
    import anthropic

    monkeypatch.setattr(anthropic, "Anthropic", lambda *a, **k: pytest.fail("nada de cliente de verdade aqui"))
    reference = CUSTOMER_REPLY.fixtures("reference")
    fixtures = run_flow(
        CUSTOMER_REPLY,
        RunOptions(variant="selftest", mode="fixtures", out_dir=tmp_path / "f", outputs=reference, case_ids=[PRICE_CASE], progress=_quiet),
    )
    demo = run_flow(
        CUSTOMER_REPLY, RunOptions(variant="demo", mode="demo", out_dir=tmp_path / "d", case_ids=[PRICE_CASE], progress=_quiet)
    )
    assert fixtures.rows and demo.rows and fixtures.rows[0]["cost_usd"] is None


def test_the_clock_and_settings_come_back_after_a_run(tmp_path):
    from app.core.config import settings
    from app.utils import datetime_utils

    before_key, before_now = settings.anthropic_api_key, datetime_utils.now_utc
    run_flow(
        CUSTOMER_REPLY, RunOptions(variant="demo", mode="demo", out_dir=tmp_path, case_ids=[PRICE_CASE], progress=_quiet)
    )
    assert settings.anthropic_api_key == before_key and datetime_utils.now_utc is before_now
    assert ai_router.make_client.__name__ == "make_client"


def test_live_run_refuses_without_the_key(monkeypatch, tmp_path):
    from app.core.config import settings

    monkeypatch.setattr(settings, "anthropic_api_key", "")
    with pytest.raises(ValueError, match="chave"):
        run_flow(CUSTOMER_REPLY, _live(tmp_path, [PRICE_CASE]))
