"""Os comandos das avaliações. Use pelo script: `python scripts/run_evals.py <comando> ...` (ele protege o banco do app
antes de carregar qualquer coisa).

De graça (sem rede, sem chave):
  cases <fluxo|all>        gera o CASOS.md (o que o Luiz lê para aprovar)
  documents                gera de novo os PDFs das notas sintéticas
  selftest <fluxo|all>     confere os avaliadores: referência 100%, resposta vazia baixa, respostas ruins reprovadas
  demo <fluxo|all>         roda os casos no modo demonstração do app (sem IA) e mostra a nota das regras
  estimate <fluxo|all>     imprime a estimativa de custo da rodada paga
  replay <fluxo>           dá nota de novo às respostas gravadas numa rodada paga (com --check, só confere)
  compare <fluxo>          o portão: a versão candidata (vN) contra a atual (baseline)
  agreement <fluxo>        a concordância do juiz com as notas do Luiz (calibracao.jsonl)
  approve <fluxo> --by X   grava a aprovação dos casos, do jeito de dar nota e do executor (é do Luiz)

Pago (só com MIRA_EVALS_PAID=1, a chave da Anthropic, a aprovação do Luiz e a estimativa impressa antes):
  run <fluxo> --variant baseline|vN [--reps 2] [--yes]
  run <fluxo> --variant baseline|vN --batch      em lote (Batch API): metade do preço; a resposta chega em até 24 h
                                                 (quase sempre em menos de 1 h) e o tempo de resposta não é medido.
                                                 Parou no meio? Rode o mesmo comando: ele continua sem pagar de novo.
"""

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.services.business import pricing
from evals.harness import approval, batch, casesdoc, gate, stats
from evals.harness.cost import estimate, money
from evals.harness.flowbase import FlowSpec
from evals.harness.judge import Judge, JudgeError, check_judge_model, judge_model, preflight
from evals.harness.paths import FLOWS, check_variant, relative
from evals.harness.runner import RunOptions, capture, recorded, run_flow, select_cases, summary_line
from evals.harness.selftest import quiet_app_logs, selftest
from evals.harness.store import read_jsonl, write_json

PAID_FLAG = "MIRA_EVALS_PAID"
BUDGET_ENV = "MIRA_EVALS_BUDGET_USD"
DEFAULT_BUDGET_USD = 25.0
_MICRO = 1_000_000


def load_flow(name: str) -> FlowSpec:
    if name == "customer_reply":
        from evals.customer_reply.flow import FLOW
    elif name == "owner_chat":
        from evals.owner_chat.flow import FLOW
    elif name == "doc_extract":
        from evals.doc_extract.flow import FLOW
    else:
        raise SystemExit(f"fluxo desconhecido: {name} (use {', '.join(FLOWS)} ou all)")
    return FLOW


def _flows(name: str) -> list[FlowSpec]:
    return [load_flow(flow) for flow in FLOWS] if name == "all" else [load_flow(name)]


def _say(text: str = "") -> None:
    print(text, flush=True)


# ---------- de graça ----------


PERF_FIELDS = [
    {"id": "cost_usd", "label": "Custo", "unit": "US$"},
    {"id": "latency_s", "label": "Tempo", "unit": "s"},
    {"id": "in_tokens", "label": "Entrada"},
    {"id": "out_tokens", "label": "Saída"},
    {"id": "calls", "label": "Chamadas"},
]


def state_for(flow: FlowSpec) -> dict[str, Any]:
    """O _state.json do fluxo (a configuração do relatório da skill), guardando o que já estava nele
    (harness_sha, divisões de casos)."""
    path = flow.dir / approval.STATE
    state = read_json_safe(path)
    state.update(flow.state_json())
    state["perf_fields"] = PERF_FIELDS
    state["harness_paths"] = [relative(item) for item in approval.harness_files(flow)]
    state.setdefault("harness_sha", None)
    return state


def read_json_safe(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def cmd_cases(args: argparse.Namespace) -> int:
    for flow in _flows(args.flow):
        path = flow.dir / "CASOS.md"
        path.write_text(casesdoc.render(flow), encoding="utf-8", newline="\n")
        write_json(flow.dir / approval.STATE, state_for(flow))
        _say(f"{relative(path)}: {len(flow.load_cases())} casos (e {approval.STATE} em dia)")
    return 0


def cmd_documents(args: argparse.Namespace) -> int:
    flow = load_flow("doc_extract")
    folder = flow.dir / "documents"
    folder.mkdir(exist_ok=True)
    for case in flow.load_cases():
        flow.document_path(case).write_bytes(flow.document_bytes(case))
    _say(f"{relative(folder)}: {len(flow.load_cases())} PDFs gerados")
    return 0


def cmd_selftest(args: argparse.Namespace) -> int:
    ok = True
    for flow in _flows(args.flow):
        report = selftest(flow)
        for line in report.lines():
            _say(line)
        ok = ok and report.ok
    return 0 if ok else 1


def cmd_demo(args: argparse.Namespace) -> int:
    for flow in _flows(args.flow):
        if flow.name == "doc_extract":
            _say("doc_extract: no modo demonstração o app só lê XML; os casos são PDF e precisam da IA. Pulei.")
            continue
        with quiet_app_logs():
            report = run_flow(
                flow, RunOptions(variant="demo", mode="demo", out_dir=flow.dir / "demo", reset=True, progress=_say)
            )
        _say(summary_line(flow, report.rows))
        summary = stats.summarize(report.rows, [metric.id for metric in flow.metrics])
        for metric in flow.metrics:
            item = summary[metric.id]
            if item["n"]:
                _say(f"  {metric.label}: {item['mean'] * 100:.0f}% ({item['n']} linhas)")
        for row in report.rows:
            if (row.get("grade") or {}).get("pass") == 0:
                why = "; ".join(f"{key}: {value}" for key, value in (row.get("explanation") or {}).items())
                _say(f"  ✗ {row['prompt_id']}: {why}")
        _say(f"  linhas em {relative(report.out_dir)}/results.jsonl (fora do git)")
    return 0


def _capture(flow: FlowSpec, cases: list[Any]) -> dict[str, Any]:
    with quiet_app_logs():
        return capture(flow, cases, {k: v for k, v in flow.fixtures("reference").items() if not k.startswith("_")})


def _estimate(flow: FlowSpec, *, reps: int, limit: int | None, use_judge: bool) -> Any:
    cases = select_cases(flow, RunOptions(variant="baseline", mode="fixtures", limit=limit))
    logs = _capture(flow, cases)
    model = judge_model() if use_judge and flow.judge_criteria else None
    return estimate(flow, cases, logs, reps=reps, judge_model=model)


def budget_usd(args: argparse.Namespace) -> float:
    if getattr(args, "budget_usd", None):
        return float(args.budget_usd)
    raw = os.environ.get(BUDGET_ENV, "").strip().replace(",", ".")
    return float(raw) if raw else DEFAULT_BUDGET_USD


def cmd_estimate(args: argparse.Namespace) -> int:
    total = 0
    for flow in _flows(args.flow):
        result = _estimate(flow, reps=args.reps, limit=args.limit, use_judge=not args.no_judge)
        for line in result.lines():
            _say(line)
        _say()
        total += result.total_probable
    if args.flow == "all":
        _say(f"Total provável dos três fluxos: {money(total)} (orçamento por rodada: {money(int(budget_usd(args) * _MICRO))})")
    return 0


def cmd_replay(args: argparse.Namespace) -> int:
    flow = load_flow(args.flow)
    vdir = flow.dir / check_variant(args.variant)
    case_ids, reps = recorded(flow, vdir)
    if not case_ids:
        _say(f"{relative(vdir)} não tem gravações (recordings/): ainda não houve rodada paga desta variante.")
        return 2
    base = {"variant": args.variant, "mode": "replay", "recordings_dir": vdir, "case_ids": case_ids, "reps": reps}
    if not args.check:
        with quiet_app_logs():
            report = run_flow(flow, RunOptions(out_dir=vdir, reset=True, progress=_say, **base))
        _say(summary_line(flow, report.rows))
        if report.stale:
            _say(f"Atenção: {report.stale} linha(s) vêm de gravações feitas com outro pedido (prompt ou montagem mudou).")
        return 0
    graded = {(row["prompt_id"], row["rep"]): row.get("grade") for row in read_jsonl(vdir / "results.jsonl")}
    with tempfile.TemporaryDirectory(prefix="mira-replay-", ignore_cleanup_errors=True) as tmp, quiet_app_logs():
        report = run_flow(flow, RunOptions(out_dir=Path(tmp), progress=_say, **base))
    changed = sorted(
        {row["prompt_id"] for row in report.rows if graded.get((row["prompt_id"], row["rep"])) != row.get("grade")}
    )
    if changed:
        _say(f"As notas mudaram em {len(changed)} caso(s): {', '.join(changed)}")
        _say(
            "Se a mudança no avaliador foi de propósito, rode: "
            f"python scripts/run_evals.py replay {flow.name} --variant {args.variant}"
        )
    if report.stale:
        _say(f"{report.stale} linha(s) vêm de gravações feitas com outro pedido: o prompt ou a montagem mudou.")
    if report.errors:
        _say(f"{len(report.errors)} gravação(ões) não puderam ser repetidas.")
    return 1 if changed or report.stale or report.errors else 0


def cmd_compare(args: argparse.Namespace) -> int:
    flow = load_flow(args.flow)
    reference = flow.dir / check_variant(args.reference)
    candidate = flow.dir / check_variant(args.candidate)
    result = gate.compare(flow, reference, candidate)
    text = gate.render(result, args.reference, args.candidate)
    _say(text)
    if candidate.exists():
        (candidate / "gate.md").write_text(text, encoding="utf-8", newline="\n")
    return 0 if result.adopt else 1


def cmd_agreement(args: argparse.Namespace) -> int:
    flow = load_flow(args.flow)
    vdir = flow.dir / check_variant(args.variant)
    labels = read_jsonl(vdir / "calibracao.jsonl")
    if not labels:
        _say(f"Sem notas do Luiz em {relative(vdir)}/calibracao.jsonl (veja o README, seção do juiz).")
        return 2
    rows = {(row["prompt_id"], row["rep"]): row.get("grade") or {} for row in read_jsonl(vdir / "results.jsonl")}
    same = total = 0
    for label in labels:
        grade = rows.get((label.get("prompt_id"), int(label.get("rep", 0))))
        metric = label.get("metric")
        if grade is None or metric not in grade:
            continue
        total += 1
        same += int(round(grade[metric]) == int(label.get("luiz", -1)))
    if not total:
        _say("Nenhuma nota do Luiz bate com uma linha do results.jsonl.")
        return 2
    share = same / total
    _say(f"Concordância do juiz com o Luiz: {share * 100:.0f}% ({same} de {total}); a meta é ~90% nos casos claros.")
    return 0 if share >= 0.9 else 1


def cmd_approve(args: argparse.Namespace) -> int:
    flow = load_flow(args.flow)
    selfcheck = selftest(flow)
    if not selfcheck.ok:
        for line in selfcheck.lines():
            _say(line)
        _say("O autoteste falhou: conserte antes de aprovar.")
        return 1
    record = approval.approve(flow, by=args.by)
    _say(f"Aprovado por {record['approved_by']} em {record['approved_at']}: {record['cases']} casos de {flow.name}.")
    _say(f"Gravado em {relative(flow.dir / approval.APPROVAL)} e {relative(flow.dir / approval.STATE)}.")
    return 0


# ---------- pago ----------


def _confirm(prompt: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        _say("Para rodar sem perguntar, repita com --yes.")
        return False
    answer = input(f"{prompt} Digite 'sim' para rodar: ").strip().casefold()
    return answer in ("sim", "s", "yes", "y")


def paid_blockers(flow: FlowSpec) -> list[str]:
    found = []
    if os.environ.get(PAID_FLAG) != "1":
        found.append(f"a rodada paga só roda com a variável {PAID_FLAG}=1 (de propósito: ela gasta dinheiro de verdade)")
    if not settings.anthropic_api_key:
        found.append("falta a chave da Anthropic (ANTHROPIC_API_KEY)")
    found += approval.problems(flow)
    return found


def cmd_run(args: argparse.Namespace) -> int:
    flow = load_flow(args.flow)
    variant = check_variant(args.variant)
    if variant in ("selftest", "demo"):
        raise SystemExit("a rodada paga grava em baseline ou v<N>")
    use_judge = bool(flow.judge_criteria) and not args.no_judge
    in_batch = bool(getattr(args, "batch", False))
    result = _estimate(flow, reps=args.reps, limit=args.limit, use_judge=use_judge)
    if in_batch:
        result = batch.batch_estimate(result, judge_preflight=use_judge)
        _say("Modo: em lote (Batch API), pela metade do preço. A resposta chega em até 24 h (quase sempre em menos de 1 h).")
    for line in result.lines():
        _say(line)
    budget = budget_usd(args)
    _say(f"  Orçamento desta rodada: {money(int(budget * _MICRO))} (para no meio se o gasto medido passar disso)")
    blockers = paid_blockers(flow)
    if result.total_probable > budget * _MICRO:
        blockers.append(f"o custo provável passa do orçamento de {money(int(budget * _MICRO))}: reduza --reps ou use --limit")
    if use_judge:
        under_test = set().union(*(flow.models(case) for case in flow.load_cases()))
        try:
            check_judge_model(judge_model(), under_test)
        except JudgeError as exc:
            blockers.append(str(exc))
    if blockers:
        _say("\nA rodada paga não vai rodar:")
        for item in blockers:
            _say(f"  - {item}")
        return 2
    where = " em lote" if in_batch else ""
    if not _confirm(f"\nRodar {result.runs} casos de {flow.name}{where} (provável {money(result.total_probable)})?", args.yes):
        _say("Nada rodou.")
        return 0

    import anthropic

    judge = None
    preflight_micro = 0
    if use_judge:
        judge = Judge(anthropic.Anthropic(api_key=settings.anthropic_api_key, max_retries=2, timeout=120.0))
        first = select_cases(flow, RunOptions(variant=variant, mode="live", limit=1))[0]
        criterion = "answers" if "answers" in flow.judge_criteria else next(iter(flow.judge_criteria))
        approved, preflight_micro = preflight(judge, flow.judge_criteria, flow.judge_case(first), criterion)
        if approved:
            _say(f"O juiz aprovou respostas ruins ({', '.join(approved)}): ajuste o juiz antes de gastar com a rodada.")
            return 2
        _say("Conferência do juiz: reprovou as três respostas ruins.")
    started = datetime.now(timezone.utc)
    options = RunOptions(
        variant=variant,
        mode="live",
        reps=args.reps,
        concurrency=args.concurrency,
        timeout_s=args.timeout_s,
        limit=args.limit,
        budget_micro=int(budget * _MICRO) - preflight_micro,
        judge=judge,
        max_attempts=3,
        write_recordings=True,
        progress=_say,
    )
    batched: batch.BatchReport | None = None
    if in_batch:
        try:
            batched = batch.run_batches(
                flow,
                options,
                client=anthropic.Anthropic(api_key=settings.anthropic_api_key, max_retries=2, timeout=60.0),
                poll_s=args.batch_poll_s,
                max_rounds=args.batch_rounds,
            )
        except batch.BatchStopped as exc:
            _say(f"A rodada em lote parou: {exc}")
            return 1
        report = batched.run
    else:
        report = run_flow(flow, options)
    vdir = report.out_dir
    write_json(
        vdir / "summary.json",
        {
            "description": args.description or f"Versões atuais: {', '.join(flow.prompt_refs().values())}",
            "label": args.label or variant,
            "target": "system_prompt",
        },
    )
    write_json(
        vdir / "run.json",
        {
            "flow": flow.name,
            "variant": variant,
            "mode": "batch" if in_batch else "live",
            "batch": (
                {
                    "rounds": batched.rounds,
                    "batches": batched.batch_ids,
                    "pending": batched.pending,
                    "latency": "não medido",
                }
                if batched is not None
                else None
            ),
            "started_at": started.isoformat(timespec="seconds"),
            "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "reps": args.reps,
            "cases": len(select_cases(flow, RunOptions(variant=variant, mode="live", limit=args.limit))),
            "prompt_refs": flow.prompt_refs(),
            "models": {
                "fast": settings.ai_model_fast,
                "reply": settings.ai_model_reply,
                "deep": settings.ai_model_deep,
                "creative": settings.ai_model_creative,
            },
            "judge_model": judge.model if judge else None,
            "estimate_probable_usd": result.total_probable / _MICRO,
            "estimate_ceiling_usd": result.total_ceiling / _MICRO,
            "spent_usd": (report.spent_micro + preflight_micro) / _MICRO,
            "spent_brl": str(pricing.brl(report.spent_micro + preflight_micro)),
            "judge_preflight_usd": preflight_micro / _MICRO,
            "budget_usd": budget,
            "stopped_for_budget": report.stopped_for_budget,
            "errors": len(report.errors),
            "frozen_now": flow.now.isoformat(),
        },
    )
    _say(summary_line(flow, read_jsonl(vdir / "results.jsonl")))
    _say(f"Gasto medido: {money(report.spent_micro + preflight_micro)} · tentativas sem nota: {len(report.errors)}")
    if report.stopped_for_budget:
        _say("Parei no orçamento: rode de novo o mesmo comando para continuar de onde parou.")
    if batched is not None and batched.pending:
        _say(f"{batched.pending} caso(s) ainda esperam um lote: rode o mesmo comando de novo para continuar.")
    _say(f"Linhas em {relative(vdir)}; para o relatório, veja o README (seção 'O relatório').")
    return 0 if not report.errors else 1


# ---------- argumentos ----------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="run_evals", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def flow_arg(p: argparse.ArgumentParser, allow_all: bool = True) -> None:
        p.add_argument("flow", choices=[*FLOWS, "all"] if allow_all else list(FLOWS))

    p = sub.add_parser("cases", help="gera o CASOS.md")
    flow_arg(p)
    p.set_defaults(func=cmd_cases)
    p = sub.add_parser("documents", help="gera de novo os PDFs das notas sintéticas")
    p.set_defaults(func=cmd_documents)
    p = sub.add_parser("selftest", help="confere os avaliadores (de graça)")
    flow_arg(p)
    p.set_defaults(func=cmd_selftest)
    p = sub.add_parser("demo", help="roda os casos no modo demonstração (sem IA)")
    flow_arg(p)
    p.set_defaults(func=cmd_demo)
    p = sub.add_parser("estimate", help="estimativa de custo da rodada paga")
    flow_arg(p)
    p.add_argument("--reps", type=int, default=2)
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--no-judge", action="store_true")
    p.add_argument("--budget-usd", type=float, default=None)
    p.set_defaults(func=cmd_estimate)
    p = sub.add_parser("replay", help="dá nota de novo às respostas gravadas (de graça)")
    flow_arg(p, allow_all=False)
    p.add_argument("--variant", default="baseline")
    p.add_argument("--check", action="store_true", help="só confere; não regrava")
    p.set_defaults(func=cmd_replay)
    p = sub.add_parser("compare", help="o portão: candidata contra a atual")
    flow_arg(p, allow_all=False)
    p.add_argument("--candidate", required=True)
    p.add_argument("--reference", default="baseline")
    p.set_defaults(func=cmd_compare)
    p = sub.add_parser("agreement", help="concordância do juiz com as notas do Luiz")
    flow_arg(p, allow_all=False)
    p.add_argument("--variant", default="baseline")
    p.set_defaults(func=cmd_agreement)
    p = sub.add_parser("approve", help="grava a aprovação do Luiz (casos, notas e executor)")
    flow_arg(p, allow_all=False)
    p.add_argument("--by", required=True)
    p.set_defaults(func=cmd_approve)
    p = sub.add_parser("run", help=f"a rodada paga (precisa de {PAID_FLAG}=1)")
    flow_arg(p, allow_all=False)
    p.add_argument("--variant", required=True)
    p.add_argument("--reps", type=int, default=2)
    p.add_argument("--limit", type=int, default=None, help="só os N primeiros casos (um piloto)")
    p.add_argument("--concurrency", type=int, default=4)
    p.add_argument("--timeout-s", type=float, default=300.0)
    p.add_argument("--budget-usd", type=float, default=None)
    p.add_argument("--no-judge", action="store_true")
    p.add_argument("--yes", action="store_true", help="não perguntar antes de rodar")
    p.add_argument("--description", default=None, help="o que mudou nesta variante (vai para summary.json)")
    p.add_argument("--label", default=None)
    p.add_argument(
        "--batch", action="store_true", help="em lote (Batch API): metade do preço, resposta em até 24 h, tempo não medido"
    )
    p.add_argument("--batch-poll-s", type=float, default=batch.POLL_SECONDS, help="de quanto em quanto tempo olhar o lote")
    p.add_argument("--batch-rounds", type=int, default=batch.MAX_ROUNDS, help="no máximo quantos lotes desta vez")
    p.set_defaults(func=cmd_run)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)
