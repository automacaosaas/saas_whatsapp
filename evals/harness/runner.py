"""Roda os casos de um fluxo pelo código de verdade do app e grava o resultado no formato da skill.

Modos (de onde vêm as respostas da IA):
- "live": a API de verdade (só a rodada paga; quem libera é o `cli`, com a variável e a aprovação);
- "batch": a API de verdade pela Batch API, pela metade do preço (evals/harness/batch.py roda as rodadas: o caso que
  ainda não tem resposta fica adiado para o lote seguinte; o tempo de resposta não é medido);
- "replay": as respostas gravadas numa rodada paga (de graça);
- "fixtures": saídas escritas à mão (o autoteste dos avaliadores);
- "demo": sem IA (as regras do modo demonstração do app).

Custo: a resposta que veio de um lote (usage.service_tier "batch") custa a metade, também no replay das gravações.

Propriedades que a skill de avaliações pede e que estão aqui: linha gravada quando o caso termina, retomada por (caso,
repetição), teto de tempo por caso, novas tentativas com espera aleatória só na rodada paga (contadas na linha),
falha do executor em errors.jsonl (nunca como nota zero), recusa e saída inválida como nota (não como erro), resposta
cortada no teto como "truncated" (contada, fora das médias) e o modelo que respondeu conferido em cada chamada.
"""

import random
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings
from evals.harness import clients
from evals.harness.clients import (
    CallLog,
    HarnessError,
    LiveSource,
    NoNetworkSource,
    ReplaySource,
    ScriptedSource,
    Source,
    case_context,
    is_transient,
    patched_router,
)
from evals.harness.flowbase import Case, FlowSpec, Outcome
from evals.harness.judge import Judge, JudgeError, JudgeVerdict
from evals.harness.store import RunStore, read_jsonl, read_recording, recordings_in
from evals.harness.world import World, app_settings, frozen_clock

MODES = ("live", "replay", "fixtures", "demo", "batch")
OFFLINE_KEY = "avaliacao-sem-rede"  # liga o caminho da IA no app; nenhuma chamada sai (o cliente é o da avaliação)
_MICRO = 1_000_000
ABANDONED_WAIT_S = 30.0
DEFERRED = "batch_deferred"  # evals.harness.batch.BatchDeferred: o caso espera o lote da rodada (não é erro)
LATENCY_NOT_MEASURED = "não medido (lote)"


class AttemptFailed(Exception):
    def __init__(self, failure_class: str, message: str, log: CallLog | None = None) -> None:
        super().__init__(message)
        self.failure_class = failure_class
        self.log = log


@dataclass
class RunOptions:
    variant: str
    mode: str
    reps: int = 1
    concurrency: int = 4
    timeout_s: float = 300.0
    case_ids: list[str] | None = None
    limit: int | None = None
    out_dir: Path | None = None
    budget_micro: int | None = None
    judge: Judge | None = None
    outputs: dict[str, list[Any]] | None = None  # modo "fixtures": id do caso -> saídas, na ordem
    recordings_dir: Path | None = None  # modo "replay": de onde vêm as gravações (padrão: a própria variante)
    max_attempts: int = 1
    backoff_s: float = 2.0
    write_recordings: bool = False
    reset: bool = False  # apaga notas e traces antes (dar nota de novo às gravações)
    progress: Callable[[str], None] | None = None
    batch: Any | None = None  # modo "batch": a rodada (evals.harness.batch.BatchRound) que guarda o que vai no lote
    tasks: set[tuple[str, int]] | None = None  # só estes (id seguro do caso, repetição): os adiados da rodada anterior


@dataclass
class RunReport:
    out_dir: Path
    rows: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    spent_micro: int = 0
    stopped_for_budget: bool = False
    skipped: int = 0
    stale: int = 0
    deferred: int = 0  # modo "batch": (caso, repetição) que esperam o lote desta rodada


def _say(options: RunOptions, message: str) -> None:
    (options.progress or (lambda text: print(text, file=sys.stderr)))(message)


def select_cases(flow: FlowSpec, options: RunOptions) -> list[Case]:
    cases = flow.load_cases()
    if options.case_ids:
        wanted = set(options.case_ids)
        unknown = wanted - {case.id for case in cases}
        if unknown:
            raise ValueError(f"casos que não existem em {flow.name}: {', '.join(sorted(unknown))}")
        cases = [case for case in cases if case.id in wanted]
    if options.limit:
        cases = round_robin(cases, options.limit)
    return cases


def round_robin(cases: list[Case], limit: int) -> list[Case]:
    """Os primeiros `limit` casos, alternando entre os grupos (tags[0]): o piloto vê um pouco de cada grupo."""
    groups: dict[str, list[Case]] = {}
    for case in cases:
        groups.setdefault(case.tags[0] if case.tags else "", []).append(case)
    picked: list[Case] = []
    while len(picked) < limit and any(groups.values()):
        for key in list(groups):
            if groups[key] and len(picked) < limit:
                picked.append(groups[key].pop(0))
    order = {case.id: index for index, case in enumerate(cases)}
    return sorted(picked, key=lambda case: order[case.id])


# ---------- uma tentativa ----------


def _source_for(options: RunOptions, case: Case, rep: int, store: RunStore, live: Source | None) -> Source:
    if options.mode == "live":
        assert live is not None
        return live
    if options.mode == "demo":
        return NoNetworkSource()
    if options.mode == "batch":
        if options.batch is None:
            raise AttemptFailed("harness_error", "o modo lote precisa da rodada (evals.harness.batch.run_batches)")
        return options.batch.source(case, rep)
    if options.mode == "fixtures":
        outputs = (options.outputs or {}).get(case.id)
        if outputs is None:
            raise AttemptFailed("harness_error", f"o caso {case.id} não tem resposta escrita para o autoteste")
        return ScriptedSource(outputs)
    recording = read_recording(options.recordings_dir or store.vdir, case.id, rep)
    if recording is None:
        raise AttemptFailed("replay_mismatch", f"não há gravação de {case.id} (repetição {rep})")
    return ReplaySource(recording.get("calls") or [])


def _classify(log: CallLog, outcome: Outcome) -> str | None:
    """A falha que impede dar nota (vai para errors.jsonl), ou None quando o caso tem nota."""
    for error in log.errors():
        if error.get("type") == "APITimeoutError":
            return "timeout"
        if is_transient(error):
            return "api_error"
    if outcome.meta.get("ai_error") and outcome.status == "ok" and not outcome.refused and not outcome.invalid:
        return "api_error"
    return None


def _attempt(
    flow: FlowSpec, case: Case, source: Source, tmp_root: Path, holder: dict[str, Any] | None = None
) -> tuple[Outcome, CallLog]:
    with World(tmp_root) as world, case_context(source) as ctx:
        if holder is not None:
            holder["ctx"] = ctx  # para o teto de tempo poder bloquear as chamadas de um caso abandonado
        db = world.session()
        try:
            account = flow.setup(case, db)
            outcome = flow.run(case, db, account, ctx.log)
        except HarnessError as exc:
            raise AttemptFailed(exc.failure_class, str(exc), ctx.log) from exc
        except AttemptFailed:
            raise
        except Exception as exc:  # um erro do app ou do executor: nunca vira nota
            raise AttemptFailed("harness_error", f"{type(exc).__name__}: {exc}", ctx.log) from exc
        finally:
            db.close()
        failure = _classify(ctx.log, outcome)
        if failure:
            raise AttemptFailed(failure, f"a IA falhou ({failure})", ctx.log)
        return outcome, ctx.log


def _with_ceiling(
    seconds: float, fn: Callable[[], Any], holder: dict[str, Any], abandoned: list[threading.Thread]
) -> Any:
    """Roda `fn` com um teto de tempo total. Passou do teto: o caso falha, as próximas chamadas à IA dele ficam
    bloqueadas e a thread entra na lista de abandonadas (a chamada que já saiu pode terminar do lado de lá)."""
    if seconds <= 0:
        return fn()
    box: dict[str, Any] = {}

    def target() -> None:
        try:
            box["value"] = fn()
        except BaseException as exc:  # noqa: BLE001 - devolvido para quem esperava
            box["error"] = exc

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(seconds)
    if thread.is_alive():
        ctx = holder.get("ctx")
        if ctx is not None:
            ctx.abandoned = True
        abandoned.append(thread)
        raise AttemptFailed("timeout", f"o caso passou de {seconds:.0f} s")
    if "error" in box:
        raise box["error"]
    return box["value"]


# ---------- a linha do results.jsonl ----------


def _usage_dict(log: CallLog) -> dict[str, int]:
    usage = log.usage()
    return {
        "input_tokens": usage.input,
        "output_tokens": usage.output,
        "cache_read_input_tokens": usage.cache_read,
        "cache_creation_input_tokens": usage.cache_write_5m + usage.cache_write_1h,
    }


def _final_call(log: CallLog) -> clients.Call | None:
    answered = [call for call in log.calls if call.response]
    return answered[-1] if answered else (log.calls[-1] if log.calls else None)


def batch_priced(response: dict[str, Any] | None) -> bool:
    """A resposta veio de um lote (a API marca usage.service_tier = "batch")?"""
    usage = (response or {}).get("usage")
    return isinstance(usage, dict) and usage.get("service_tier") == "batch"


def priced_cost(model: str | None, response: dict[str, Any] | None, requested: str | None = None) -> int | None:
    """O custo de uma chamada em micro-dólares (clients.call_cost_micro); a de um lote, pela metade. A conta da
    metade tira a marca do lote antes e divide depois: fica certa com ou sem a tabela já tratando o lote."""
    if not batch_priced(response):
        return clients.call_cost_micro(model, response, requested)
    assert response is not None
    plain = {**response, "usage": {k: v for k, v in response["usage"].items() if k != "service_tier"}}
    full = clients.call_cost_micro(model, plain, requested)
    return None if full is None else (full + 1) // 2


def log_cost(log: CallLog) -> int | None:
    """O custo de todas as chamadas de um caso (None: um modelo sem preço na tabela)."""
    total = 0
    for call in log.calls:
        cost = priced_cost(call.model, call.response, call.request.get("model"))
        if cost is None:
            return None
        total += cost
    return total


def build_row(
    flow: FlowSpec,
    case: Case,
    rep: int,
    outcome: Outcome,
    log: CallLog,
    options: RunOptions,
    *,
    attempts: int,
    verdict: JudgeVerdict | None,
) -> dict[str, Any]:
    grade = flow.grade(case, outcome) if outcome.status == "ok" else None
    scores = dict(grade.scores) if grade else {}
    explanation = dict(grade.explanation) if grade else {}
    if verdict is not None and grade is not None:
        for criterion, (passed, reason) in verdict.verdicts.items():
            scores[f"judge_{criterion}"] = 1.0 if passed else 0.0
            explanation[f"judge_{criterion}"] = reason
    final = _final_call(log)
    usage = log.usage()
    measured = options.mode in ("live", "replay", "batch")
    cost = log_cost(log) if measured else None
    if cost is not None and verdict is not None and verdict.cost_micro is not None:
        cost += verdict.cost_micro
    meta: dict[str, Any] = {"mode": options.mode, **outcome.meta}
    if attempts > 1:
        meta["retries"] = attempts - 1
    if log.stale:
        meta["stale_recording"] = True
    if any(batch_priced(call.response) for call in log.calls):
        meta["batch"] = True  # custo pela metade: o portão compara no preço normal
    if options.mode == "batch":
        meta["latency"] = LATENCY_NOT_MEASURED
    if case.safe_id != case.id:
        meta["original_id"] = case.id
    row: dict[str, Any] = {
        "prompt_id": case.safe_id,
        "rep": rep,
        "prompt": case.prompt,
        "tags": case.tags,
    }
    if case.attachments:
        row["attachments"] = case.attachments
    row.update(
        {
            "meta": meta,
            "model": final.model if final else None,
            "usage": _usage_dict(log),
            "stop_reason": final.stop_reason if final else None,
            "status": outcome.status,
            # No lote, o tempo é o da fila da Anthropic, não o de uma resposta: fica fora (o portão avisa).
            "latency_s": None if options.mode == "batch" else round(log.latency_s(), 3),
            "calls": len(log.calls),
            "cost_usd": round(cost / _MICRO, 6) if cost is not None else None,
            "in_tokens": usage.prompt_tokens,
            "out_tokens": usage.output,
        }
    )
    if verdict is not None:
        row["judge_model"] = verdict.model
        row["judge_usage"] = verdict.usage
    row["grade"] = scores
    if explanation:
        row["explanation"] = explanation
    return row


def build_recording(
    flow: FlowSpec, case: Case, rep: int, log: CallLog, verdict: JudgeVerdict | None, mode: str | None = None
) -> dict[str, Any]:
    recording = {
        "flow": flow.name,
        "case_id": case.id,
        "rep": rep,
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "frozen_now": flow.now.isoformat(),
        "prompt_refs": flow.prompt_refs(),
        "calls": [call.record() for call in log.calls],
        "judge": verdict.record() if verdict else None,
    }
    if mode == "batch":
        recording["mode"] = "batch"  # o resto é igual ao ao vivo (o replay não muda); o tempo de cada chamada não vale
    return recording


# ---------- a rodada ----------


def _files_dir(tmp_root: Path) -> Path:
    """A pasta dos arquivos da rodada (as notas que o app guarda). Cada caso tem um banco novo, onde a empresa é
    sempre a 1: a pasta dela já nasce criada, porque no Windows duas primeiras gravações ao mesmo tempo na pasta de
    uma empresa podem falhar no app (LocalStorage, "caminho fora da pasta dos arquivos")."""
    files_dir = tmp_root / "arquivos"
    (files_dir / "1" / "documents").mkdir(parents=True)
    return files_dir


def run_flow(flow: FlowSpec, options: RunOptions) -> RunReport:
    if options.mode not in MODES:
        raise ValueError(f"modo desconhecido: {options.mode}")
    if options.mode == "live" and not settings.anthropic_api_key:
        # Sem a chave o app cai nas regras do modo demonstração: a rodada "paga" mediria outra coisa.
        raise ValueError("a rodada paga precisa da chave da Anthropic (ANTHROPIC_API_KEY)")
    out_dir = options.out_dir or (flow.dir / options.variant)
    store = RunStore(out_dir)
    if options.reset:
        store.reset()
    report = RunReport(out_dir=out_dir)
    cases = select_cases(flow, options)
    done = store.done()
    tasks = [
        (case, rep)
        for case in cases
        for rep in range(options.reps)
        if (case.safe_id, rep) not in done and (options.tasks is None or (case.safe_id, rep) in options.tasks)
    ]
    report.skipped = len(cases) * options.reps - len(tasks)
    _say(options, f"[{flow.name}/{options.variant}] {len(tasks)} de {len(cases) * options.reps} (caso, repetição) para rodar")
    if not tasks:
        return report

    key = {"live": None, "demo": "", "replay": OFFLINE_KEY, "fixtures": OFFLINE_KEY, "batch": OFFLINE_KEY}[options.mode]
    abandoned: list[threading.Thread] = []
    lock = threading.Lock()
    stop = threading.Event()
    counters = {"done": 0, "failed": 0}
    started = time.monotonic()
    last_progress = [started]

    with tempfile.TemporaryDirectory(prefix="mira-evals-", ignore_cleanup_errors=True) as tmp:
        tmp_root = Path(tmp)
        files_dir = _files_dir(tmp_root)
        overrides: dict[str, Any] = {"files_dir": str(files_dir), "app_release": f"eval-{options.variant}"}
        if key is not None:
            overrides["anthropic_api_key"] = key
        with app_settings(**overrides), frozen_clock(flow.now), patched_router() as original_make:
            live = LiveSource(original_make) if options.mode == "live" else None

            def work(case: Case, rep: int) -> None:
                if stop.is_set():
                    return
                attempts = 0
                spent = 0
                outcome: Outcome | None = None
                log: CallLog | None = None
                failure: AttemptFailed | None = None
                while True:
                    attempts += 1
                    outcome, log, failure = None, None, None
                    holder: dict[str, Any] = {}
                    try:
                        source = _source_for(options, case, rep, store, live)
                        outcome, log = _with_ceiling(
                            options.timeout_s,
                            lambda: _attempt(flow, case, source, tmp_root, holder),  # noqa: B023
                            holder,
                            abandoned,
                        )
                    except AttemptFailed as exc:
                        failure, log = exc, exc.log
                        if log is None and holder.get("ctx") is not None:
                            log = holder["ctx"].log  # o que a tentativa abandonada já gastou
                    if options.mode == "live" and log is not None:
                        spent += log.cost_micro() or 0  # tentativa que falhou também foi paga
                    if failure is None:
                        break
                    if failure.failure_class == DEFERRED:  # o pedido vai no lote desta rodada: não é erro
                        with lock:
                            report.deferred += 1
                        return
                    _record_failure(store, report, lock, case, rep, failure, attempts, options, log)
                    retry = (
                        options.mode == "live"
                        and failure.failure_class in ("api_error", "timeout")
                        and attempts < options.max_attempts
                        and not stop.is_set()
                    )
                    if not retry:
                        break
                    time.sleep(options.backoff_s * (2 ** (attempts - 1)) * (0.5 + random.random()))
                row: dict[str, Any] | None = None
                if failure is None and outcome is not None and log is not None:
                    try:
                        verdict = _judge(flow, case, rep, outcome, options, store)
                    except HarnessError as exc:  # modo lote: o juiz também vai no lote (ou o pedido dele mudou)
                        if exc.failure_class == DEFERRED:
                            with lock:
                                report.deferred += 1
                            return
                        judged = AttemptFailed(exc.failure_class, str(exc), log)
                        _record_failure(store, report, lock, case, rep, judged, attempts, options, log)
                        with lock:
                            counters["failed"] += 1
                        return
                    if verdict is not None and verdict.cost_micro and options.mode == "live":
                        spent += verdict.cost_micro
                    try:
                        row = build_row(flow, case, rep, outcome, log, options, attempts=attempts, verdict=verdict)
                    except Exception as exc:  # o avaliador quebrou: erro do executor, nunca nota zero
                        grader = AttemptFailed("grader_error", f"{type(exc).__name__}: {exc}", log)
                        _record_failure(store, report, lock, case, rep, grader, attempts, options, log)
                    if options.write_recordings:
                        # A resposta foi paga: a gravação fica mesmo se o avaliador quebrou (dá para dar nota depois).
                        recording = build_recording(flow, case, rep, log, verdict, mode=options.mode)
                        store.write_recording(case.id, rep, recording)
                if row is not None and log is not None and outcome is not None:
                    store.append_result(row)
                    store.write_trace(case.id, rep, flow.trace(case, log, outcome))
                    with lock:
                        report.rows.append(row)
                        report.stale += 1 if log.stale else 0
                        counters["done"] += 1
                else:
                    with lock:
                        counters["failed"] += 1
                with lock:
                    report.spent_micro += spent or 0
                    if options.budget_micro is not None and report.spent_micro >= options.budget_micro:
                        if not stop.is_set():
                            report.stopped_for_budget = True
                            stop.set()
                    now = time.monotonic()
                    total = counters["done"] + counters["failed"]
                    if now - last_progress[0] >= 30 or total == len(tasks):
                        last_progress[0] = now
                        line = (
                            f"[{flow.name}/{options.variant}] {total}/{len(tasks)} feitos "
                            f"({counters['done']} com nota, {counters['failed']} com erro), {now - started:.0f} s"
                        )
                        _say(options, line)
                        try:
                            (out_dir / "progress.txt").write_text(line + "\n", encoding="utf-8")
                        except OSError:
                            pass

            workers = max(1, options.concurrency if options.mode == "live" else min(options.concurrency, 8))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for future in [pool.submit(work, case, rep) for case, rep in tasks]:
                    future.result()
            # Casos abandonados no teto de tempo: o cliente da avaliação continua no lugar (e bloqueando) até eles
            # terminarem, para nenhuma chamada sair pelo cliente de verdade depois da rodada.
            for thread in abandoned:
                thread.join(ABANDONED_WAIT_S)
    return report


def _record_failure(
    store: RunStore,
    report: RunReport,
    lock: threading.Lock,
    case: Case,
    rep: int,
    failure: AttemptFailed,
    attempts: int,
    options: RunOptions,
    log: CallLog | None = None,
) -> None:
    log = log or failure.log
    row = {
        "prompt_id": case.safe_id,
        "rep": rep,
        "failure_class": failure.failure_class,
        "error": str(failure)[:500],
        "attempt": attempts,
        "mode": options.mode,
        "model": _final_call(log).model if log and _final_call(log) else None,
        "usage": _usage_dict(log) if log else None,
        "latency_s": round(log.latency_s(), 3) if log else None,
    }
    store.append_error(row)
    with lock:
        report.errors.append(row)


def _judge(
    flow: FlowSpec, case: Case, rep: int, outcome: Outcome, options: RunOptions, store: RunStore
) -> JudgeVerdict | None:
    if not flow.judgeable(case, outcome):
        return None
    if options.mode == "replay":
        recording = read_recording(options.recordings_dir or store.vdir, case.id, rep) or {}
        return JudgeVerdict.from_record(recording.get("judge"))
    if options.mode not in ("live", "batch") or options.judge is None:
        return None
    judge = options.judge
    if options.mode == "batch" and options.batch is not None:
        judge = options.batch.judge_for(case, rep, judge)  # o mesmo juiz, pelo lote (BatchDeferred sobe daqui)
    try:
        return judge.grade(flow.judge_criteria, flow.judge_case(case), outcome.output_text)
    except JudgeError as exc:
        outcome.meta["judge_error"] = str(exc)[:200]
        return None


def recorded(flow: FlowSpec, vdir: Path) -> tuple[list[str], int]:
    """Os casos que têm gravação nesta variante e quantas repetições (uma rodada parcial, como um piloto com
    --limit, só grava parte dos casos)."""
    found = recordings_in(vdir)
    safe_ids = {case_id for case_id, _ in found}
    reps = 1 + max((rep for _, rep in found), default=0)
    return [case.id for case in flow.load_cases() if case.safe_id in safe_ids], reps


def capture(flow: FlowSpec, cases: list[Case], outputs: dict[str, list[Any]]) -> dict[str, CallLog]:
    """O pedido que o app monta para cada caso, sem rede (respostas escritas à mão): a base da estimativa de custo."""
    logs: dict[str, CallLog] = {}
    with tempfile.TemporaryDirectory(prefix="mira-evals-medida-", ignore_cleanup_errors=True) as tmp:
        tmp_root = Path(tmp)
        files_dir = _files_dir(tmp_root)
        with app_settings(anthropic_api_key=OFFLINE_KEY, files_dir=str(files_dir)), frozen_clock(flow.now):
            with patched_router():
                for case in cases:
                    script = outputs.get(case.id) or flow.null_output(case)
                    try:
                        _, log = _attempt(flow, case, ScriptedSource(script), tmp_root)
                    except AttemptFailed as exc:
                        log = exc.log or CallLog()
                    logs[case.id] = log
    return logs


def summary_line(flow: FlowSpec, rows: list[dict[str, Any]]) -> str:
    from evals.harness import stats

    headline = flow.metrics[0].id
    summary = stats.summarize(rows, [headline])[headline]
    if summary["n"] == 0:
        return f"{flow.name}: nenhuma linha com nota"
    return (
        f"{flow.name}: {flow.metrics[0].label} = {summary['mean'] * 100:.0f}% "
        f"(IC 95%: {summary['ci_lo'] * 100:.0f}% a {summary['ci_hi'] * 100:.0f}%, {summary['n']} linhas)"
    )


def load_rows(vdir: Path) -> list[dict[str, Any]]:
    return read_jsonl(vdir / "results.jsonl")
