"""As variantes do estudo do conselheiro: cada uma é uma receita (modelo, esforço, escada e conselheiro) que muda só
pelo ambiente, nunca pelo código. No mesmo conjunto de casos, o estudo compara a receita de hoje, o modelo barato
sozinho, o modelo mais forte sozinho, mais esforço no modelo barato e o modelo barato com o conselheiro
(docs/MIRA_IA_EVOLUCAO.md, anexo A.4; o passo a passo para o Luiz está em evals/ESTUDO_CONSELHEIRO.md).

Este módulo define as variantes, estima o custo (sem rede: o mesmo jeito do `estimate` das avaliações) e compara as
rodadas que já existem. Quem roda é `scripts/eval_variants.py`, que protege o banco do app e passa a rodada paga para
o comando de sempre (`run`), com todas as travas dele: MIRA_EVALS_PAID=1, a chave, a aprovação do Luiz, a estimativa
impressa e a confirmação.

A regra de adoção (anexo A.4): o conselheiro só entra se, contra a receita de hoje, a nota principal não cair além do
ruído e nenhuma falha crítica nova aparecer; se o custo por caso resolvido ganhar do melhor entre "o modelo mais forte
sozinho" e "mais esforço"; se ele for consultado em no máximo 15% dos casos fáceis; e se o tempo de resposta (p95)
ficar em até +25% na conversa do dono e em até 20 s na resposta a cliente.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from app import prompts
from app.core.config import Settings, settings
from app.schemas.business import AssistMessage
from app.services.business import ai_router, assist, pricing
from evals.harness import stats
from evals.harness.cost import Estimate, estimate, money
from evals.harness.flowbase import Case, FlowSpec
from evals.harness.paths import check_variant, relative
from evals.harness.store import read_jsonl, recordings_in, write_json
from evals.harness.world import app_settings

STUDY_FLOWS = ("customer_reply", "owner_chat")
ROLES = {
    "today": "a receita de hoje",
    "cheaper": "o modelo barato sozinho",
    "stronger": "o modelo mais forte sozinho",
    "effort": "mais esforço no modelo barato",
    "advisor": "o modelo barato com o conselheiro",
}
# A régua da adoção (anexo A.4).
EASY_CONSULT_LIMIT = 0.15
OWNER_LATENCY_TOLERANCE = 1.25
CUSTOMER_P95_LIMIT_S = 20.0
DEFAULT_REPS = 3
PILOT_CASES = 10  # o piloto síncrono de cada variante: o lote não mede o tempo de resposta
BATCH_FACTOR = 0.5
_MICRO = 1_000_000
_ADVISOR = {
    "ai_advisor_model": "claude-sonnet-5-5",
    "ai_advisor_max_uses": 1,
    "ai_advisor_max_tokens": ai_router.ADVISOR_MIN_MAX_TOKENS,
    "ai_advisor_cache_ttl": "",  # o cache do conselheiro só paga com ~3 consultas na mesma conversa
}


@dataclass(frozen=True)
class Variant:
    flow: str
    code: str  # o nome no estudo (C0..C4, O0..O4)
    folder: str  # a pasta da rodada: baseline ou v<N> (o relatório da skill só lê essas)
    role: str  # ROLES
    title: str
    settings: dict[str, Any] = field(default_factory=dict)  # campo de app.core.config.Settings -> valor

    @property
    def env(self) -> dict[str, str]:
        """As mesmas trocas como variáveis de ambiente (para rodar à mão, sem este módulo)."""
        return {name.upper(): _env_value(value) for name, value in self.settings.items()}

    @property
    def description(self) -> str:
        changes = ", ".join(f"{key}={value}" for key, value in self.env.items()) or "nada (a receita de hoje)"
        return f"{self.code}: {self.title}. Ambiente: {changes}."


def _env_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


STUDY: tuple[Variant, ...] = (
    Variant("customer_reply", "C0", "baseline", "today", "a escada de hoje: Haiku 5.5 e, sem certeza, Sonnet 5.5"),
    Variant("customer_reply", "C1", "v1", "cheaper", "só o Haiku 5.5, sem a escada", {"ai_customer_reply_cascade": False}),
    Variant(
        "customer_reply",
        "C2",
        "v2",
        "stronger",
        "só o Sonnet 5.5",
        {"ai_model_fast": "claude-sonnet-5-5", "ai_customer_reply_cascade": False},
    ),
    Variant(
        "customer_reply",
        "C3",
        "v3",
        "advisor",
        "Haiku 5.5 + conselheiro Sonnet 5.5 só nas conversas marcadas (assist.risk_flags)",
        {"ai_customer_reply_cascade": False, "ai_advisor_tasks": "customer_reply", **_ADVISOR},
    ),
    Variant(
        "customer_reply",
        "C4",
        "v4",
        "effort",
        "Haiku 5.5 com esforço médio, sem a escada",
        {"ai_effort_reply": "medium", "ai_customer_reply_cascade": False},
    ),
    Variant("owner_chat", "O0", "baseline", "today", "Sonnet 5.5 com esforço médio (hoje, nos planos pagos)"),
    Variant("owner_chat", "O1", "v1", "stronger", "Sonnet 5.5 com esforço baixo", {"ai_effort_deep": "low"}),
    Variant("owner_chat", "O2", "v2", "cheaper", "Haiku 5.5 com esforço médio", {"ai_model_reply": "claude-haiku-5-5"}),
    Variant(
        "owner_chat",
        "O3",
        "v3",
        "advisor",
        "Haiku 5.5 com esforço médio + conselheiro Sonnet 5.5",
        {"ai_model_reply": "claude-haiku-5-5", "ai_advisor_tasks": "owner_chat", **_ADVISOR},
    ),
    Variant(
        "owner_chat",
        "O4",
        "v4",
        "effort",
        "Haiku 5.5 com esforço alto",
        {"ai_model_reply": "claude-haiku-5-5", "ai_effort_deep": "high"},
    ),
)


def variants_for(flow: str) -> list[Variant]:
    if flow not in STUDY_FLOWS:
        raise ValueError(f"o estudo do conselheiro cobre {', '.join(STUDY_FLOWS)}; veio {flow!r}")
    return [variant for variant in STUDY if variant.flow == flow]


def find(flow: str, name: str) -> Variant:
    """A variante pelo código (C3) ou pela pasta (v3)."""
    for variant in variants_for(flow):
        if name.casefold() in (variant.code.casefold(), variant.folder.casefold()):
            return variant
    known = ", ".join(f"{v.code} ({v.folder})" for v in variants_for(flow))
    raise ValueError(f"variante desconhecida em {flow}: {name!r} (use {known})")


@contextmanager
def applied(variant: Variant) -> Iterator[None]:
    """Roda o bloco com as trocas da variante no `settings` do app (e devolve tudo no fim)."""
    with app_settings(**variant.settings):
        yield


def mismatches(variant: Variant, config: Settings | None = None) -> list[str]:
    """O que no ambiente de agora não bate com a variante (vazio: bate)."""
    config = config or settings
    return [
        f"{name.upper()}={_env_value(getattr(config, name))} (a variante pede {_env_value(value)})"
        for name, value in variant.settings.items()
        if getattr(config, name) != value
    ]


def advisor_prompt_ref() -> str:
    return prompts.load("advisor").ref


# ---------- quanto custa (sem rede) ----------


def _load_flow(name: str) -> FlowSpec:
    if name == "customer_reply":
        from evals.customer_reply.flow import FLOW
    elif name == "owner_chat":
        from evals.owner_chat.flow import FLOW
    else:
        raise ValueError(f"o estudo do conselheiro cobre {', '.join(STUDY_FLOWS)}; veio {name!r}")
    return FLOW


def estimate_variant(
    variant: Variant, *, reps: int, limit: int | None = None, judge_model: str | None = None
) -> Estimate:
    """A estimativa da rodada desta variante, pelo tamanho de verdade de cada pedido: cada caso passa uma vez pelo app,
    sem rede, com as respostas escritas à mão, já com a receita da variante (o conselheiro entra onde ela põe)."""
    from evals.harness.runner import RunOptions, capture, select_cases

    flow = _load_flow(variant.flow)
    with applied(variant):
        cases = select_cases(flow, RunOptions(variant=variant.folder, mode="fixtures", limit=limit))
        outputs = {key: value for key, value in flow.fixtures("reference").items() if not key.startswith("_")}
        logs = capture(flow, cases, outputs)
        return estimate(flow, cases, logs, reps=reps, judge_model=judge_model)


@dataclass
class PlanLine:
    variant: Variant
    run_full_micro: int  # a rodada inteira no preço normal (provável)
    run_batch_micro: int  # a mesma rodada em lote (metade)
    pilot_micro: int  # o piloto síncrono (PILOT_CASES casos, 1 repetição, sem juiz)
    ceiling_micro: int
    cases: int
    advisor_cases: int

    @property
    def total_micro(self) -> int:
        return self.run_batch_micro + self.pilot_micro


def plan(*, reps: int = DEFAULT_REPS, judge_model: str | None = None, flows: tuple[str, ...] = STUDY_FLOWS) -> list[PlanLine]:
    """A estimativa do estudo inteiro: cada variante em lote (metade do preço), com `reps` repetições e o juiz, mais o
    piloto síncrono de PILOT_CASES casos para medir o tempo de resposta."""
    lines = []
    for flow in flows:
        for variant in variants_for(flow):
            full = estimate_variant(variant, reps=reps, judge_model=judge_model)
            # O piloto: a média por caso da rodada (sem o juiz), em PILOT_CASES casos, uma vez, no preço normal.
            pilot_cases = min(PILOT_CASES, full.cases)
            per_run = 1 / max(1, full.runs)
            lines.append(
                PlanLine(
                    variant=variant,
                    run_full_micro=full.total_probable,
                    run_batch_micro=round(full.total_probable * BATCH_FACTOR),
                    pilot_micro=round(full.probable_micro * per_run * pilot_cases),
                    ceiling_micro=round(full.total_ceiling * BATCH_FACTOR + full.ceiling_micro * per_run * pilot_cases),
                    cases=full.cases,
                    advisor_cases=full.advisor_cases,
                )
            )
    return lines


def render_plan(lines: list[PlanLine], *, reps: int) -> str:
    out = [
        f"Estudo do conselheiro: estimativa (sem rede), {reps} repetições por caso, em lote, mais o piloto síncrono de "
        f"{PILOT_CASES} casos por variante",
        "",
        f"  {'Var.':<5} {'Pasta':<9} {'Papel':<34} {'Casos':>5} {'Em lote':>22} {'Piloto':>22} {'Total':>22}",
    ]
    for line in lines:
        v = line.variant
        out.append(
            f"  {v.code:<5} {v.folder:<9} {ROLES[v.role][:34]:<34} {line.cases:>5} {money(line.run_batch_micro):>22} "
            f"{money(line.pilot_micro):>22} {money(line.total_micro):>22}"
        )
    total = sum(line.total_micro for line in lines)
    ceiling = sum(line.ceiling_micro for line in lines)
    out += ["", f"Total provável: {money(total)} · teto: {money(ceiling)}"]
    return "\n".join(out)


# ---------- a comparação depois das rodadas (sem rede) ----------


def _case_messages(case: Case) -> list[AssistMessage]:
    return [AssistMessage.model_validate({"from": m["from"], "text": m["text"]}) for m in case.data.get("messages") or []]


def difficulty(flow: str, case: Case) -> str | None:
    """"easy" ou "hard": o campo `difficulty` do caso, quando houver; na resposta a cliente, o filtro do app
    (assist.risk_flags, com os fatos do caso no lugar da foto pública). None: sem como saber."""
    given = case.data.get("difficulty")
    if given in ("easy", "hard"):
        return given
    if flow == "customer_reply":
        facts = "\n".join(str(f.get("text") or "") for f in case.data.get("facts") or [] if f.get("layer") != "customers")
        return "hard" if assist.risk_flags(_case_messages(case), facts) else "easy"
    return None


def _advisor_in_call(call: dict[str, Any]) -> tuple[bool, int, int]:
    """(o conselheiro estava no pedido, consultas que ele respondeu, micro-dólares dele) de uma chamada gravada."""
    attached = "advisor" in ((call.get("request") or {}).get("tools") or [])
    response = call.get("response") or {}
    seen = ai_router.advisor_seen(response)
    usage = response.get("usage")
    advisor_micro = 0
    if isinstance(usage, dict) and usage.get("iterations"):
        from evals.harness.clients import to_namespace

        cost = pricing.call_cost(
            to_namespace(usage), requested=str((call.get("request") or {}).get("model")), served=response.get("model")
        )
        advisor_micro = cost.advisor_micro
        consults = max(cost.advisor_calls, seen.results)
    else:
        consults = seen.results
    return attached, consults, advisor_micro


@dataclass
class VariantResult:
    variant: Variant
    rows: list[dict[str, Any]]
    errors: int = 0
    attached: dict[str, int] = field(default_factory=dict)  # dificuldade -> casos com o conselheiro no pedido
    consulted: dict[str, int] = field(default_factory=dict)  # dificuldade -> casos que consultaram
    advisor_micro: int = 0

    @property
    def ran(self) -> bool:
        return bool(self.rows)

    def score(self, headline: str) -> dict[str, Any]:
        return stats.summarize(self.rows, [headline])[headline]

    def total_cost_usd(self) -> float | None:
        costs = [row["cost_usd"] for row in self.rows if isinstance(row.get("cost_usd"), (int, float))]
        return sum(costs) if costs else None

    def solved(self, headline: str) -> int:
        return stats.rate(self.rows, headline)[0]

    def cost_per_solved(self, headline: str) -> float | None:
        total, solved = self.total_cost_usd(), self.solved(headline)
        return total / solved if total is not None and solved else None

    def latency(self, p: float) -> float | None:
        values = [row["latency_s"] for row in self.rows if isinstance(row.get("latency_s"), (int, float))]
        return stats.percentile(values, p)

    def consult_rate(self, kind: str | None = None) -> float | None:
        keys = [kind] if kind else list(self.attached)
        attached = sum(self.attached.get(key, 0) for key in keys)
        consulted = sum(self.consulted.get(key, 0) for key in keys)
        return consulted / attached if attached else None


def collect(flow: FlowSpec, variant: Variant, base_dir: Path | None = None) -> VariantResult:
    vdir = (base_dir or flow.dir) / check_variant(variant.folder)
    result = VariantResult(variant=variant, rows=read_jsonl(vdir / "results.jsonl"))
    result.errors = len(read_jsonl(vdir / "errors.jsonl"))
    cases = {case.safe_id: case for case in flow.load_cases()}
    for (case_id, _rep), path in recordings_in(vdir).items():
        try:
            recording = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        case = cases.get(case_id)
        kind = (difficulty(flow.name, case) if case else None) or "unknown"
        attached = consulted = False
        for call in recording.get("calls") or []:
            has, consults, micro = _advisor_in_call(call)
            attached = attached or has
            consulted = consulted or consults > 0
            result.advisor_micro += micro
        if attached:
            result.attached[kind] = result.attached.get(kind, 0) + 1
            result.consulted[kind] = result.consulted.get(kind, 0) + int(consulted)
    return result


@dataclass
class Decision:
    variant: Variant
    adopt: bool
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def decide(flow: FlowSpec, results: dict[str, VariantResult]) -> list[Decision]:
    """A regra de adoção do anexo A.4 para cada variante com o conselheiro."""
    headline = flow.metrics[0].id
    today = next((r for r in results.values() if r.variant.role == "today"), None)
    decisions = []
    for result in results.values():
        if result.variant.role != "advisor":
            continue
        decision = Decision(variant=result.variant, adopt=False)
        decisions.append(decision)
        if today is None or not today.ran or not result.ran:
            decision.reasons.append("faltam rodadas: a receita de hoje e a do conselheiro precisam ter results.jsonl")
            continue
        common = {str(r.get("prompt_id")) for r in today.rows} & {str(r.get("prompt_id")) for r in result.rows}
        reps = max(1, min(_reps(today.rows), _reps(result.rows)))
        noise = stats.noise_floor(len(common), reps)
        delta = stats.paired(today.rows, result.rows, headline)
        if delta["mean"] < -noise:
            decision.reasons.append(f"a nota principal caiu {abs(delta['mean']) * 100:.0f} pontos (ruído ±{noise * 100:.0f})")
        for metric in flow.critical:
            before, after = stats.failures(today.rows, metric), stats.failures(result.rows, metric)
            if after > before:
                decision.reasons.append(f"falha nova em métrica crítica: {metric} ({before} → {after})")
        mine = result.cost_per_solved(headline)
        rivals = [
            (r.variant.code, r.cost_per_solved(headline))
            for r in results.values()
            if r.variant.role in ("stronger", "effort") and r.ran and r.cost_per_solved(headline) is not None
        ]
        if not rivals:
            decision.reasons.append("faltam as rodadas do modelo mais forte sozinho e de mais esforço para comparar")
        elif mine is None:
            decision.reasons.append("nenhum caso resolvido com o conselheiro")
        else:
            code, best = min(rivals, key=lambda item: item[1])
            if mine >= best:
                decision.reasons.append(
                    f"custo por caso resolvido US$ {mine:.4f}, não ganhou de {code} (US$ {best:.4f})"
                )
        easy = result.consult_rate("easy")
        if easy is None:
            decision.warnings.append("sem casos fáceis marcados (ou sem gravações): a taxa de consulta não foi medida")
        elif easy > EASY_CONSULT_LIMIT:
            decision.reasons.append(f"consultou em {easy:.0%} dos casos fáceis (o limite é {EASY_CONSULT_LIMIT:.0%})")
        p95, today_p95 = result.latency(0.95), today.latency(0.95)
        if p95 is None:
            decision.warnings.append("tempo de resposta não medido (rodada em lote): falta o piloto síncrono")
        elif flow.name == "customer_reply" and p95 > CUSTOMER_P95_LIMIT_S:
            decision.reasons.append(f"tempo de resposta p95 de {p95:.1f} s (o limite é {CUSTOMER_P95_LIMIT_S:.0f} s)")
        elif flow.name == "owner_chat" and today_p95 and p95 > today_p95 * OWNER_LATENCY_TOLERANCE:
            decision.reasons.append(f"tempo de resposta p95 subiu de {today_p95:.1f} s para {p95:.1f} s (limite +25%)")
        if result.errors:
            decision.warnings.append(f"{result.errors} tentativa(s) sem nota em errors.jsonl: complete a rodada")
        decision.adopt = not decision.reasons
    return decisions


def _reps(rows: list[dict[str, Any]]) -> int:
    per_case: dict[str, int] = {}
    for row in rows:
        per_case[str(row.get("prompt_id"))] = per_case.get(str(row.get("prompt_id")), 0) + 1
    return min(per_case.values()) if per_case else 0


def study_report(flow_name: str, base_dir: Path | None = None) -> dict[str, Any]:
    flow = _load_flow(flow_name)
    headline = flow.metrics[0].id
    results = {v.code: collect(flow, v, base_dir) for v in variants_for(flow_name)}
    out: dict[str, Any] = {"flow": flow_name, "headline": headline, "advisorPrompt": advisor_prompt_ref(), "variants": []}
    for code, result in results.items():
        item: dict[str, Any] = {"code": code, "folder": result.variant.folder, "role": result.variant.role,
                                "title": result.variant.title, "rows": len(result.rows), "errors": result.errors}
        if result.ran:
            score = result.score(headline)
            item.update(
                {
                    "score": round(score["mean"], 4),
                    "ciLo": round(score["ci_lo"], 4),
                    "ciHi": round(score["ci_hi"], 4),
                    "solved": result.solved(headline),
                    "critical": {metric: stats.failures(result.rows, metric) for metric in flow.critical},
                    "costPerCaseUsd": stats.cost_per_row(result.rows),
                    "costPerSolvedUsd": result.cost_per_solved(headline),
                    "p50": result.latency(0.5),
                    "p95": result.latency(0.95),
                }
            )
        if result.attached:
            total = result.total_cost_usd()
            item["advisor"] = {
                "attached": dict(result.attached),
                "consulted": dict(result.consulted),
                "rate": result.consult_rate(),
                "easyRate": result.consult_rate("easy"),
                "hardRate": result.consult_rate("hard"),
                "costShare": (result.advisor_micro / _MICRO / total) if total else None,
            }
        out["variants"].append(item)
    out["decisions"] = [
        {"code": d.variant.code, "adopt": d.adopt, "reasons": d.reasons, "warnings": d.warnings}
        for d in decide(flow, results)
    ]
    return out


def _fmt(value: float | None, pattern: str, empty: str = "—") -> str:
    return empty if value is None else pattern.format(value)


def render_report(report: dict[str, Any]) -> str:
    lines = [f"Estudo do conselheiro · {report['flow']} (lembrete {report['advisorPrompt']})", ""]
    lines.append(f"  {'Var.':<5} {'Papel':<34} {'Linhas':>6} {'Nota':>6} {'US$/caso':>9} {'US$/resolvido':>13} {'p95':>7}")
    for item in report["variants"]:
        lines.append(
            f"  {item['code']:<5} {ROLES[item['role']][:34]:<34} {item['rows']:>6} "
            f"{_fmt(item.get('score'), '{:.0%}'):>6} {_fmt(item.get('costPerCaseUsd'), '{:.4f}'):>9} "
            f"{_fmt(item.get('costPerSolvedUsd'), '{:.4f}'):>13} {_fmt(item.get('p95'), '{:.1f} s'):>7}"
        )
        advisor = item.get("advisor")
        if advisor:
            lines.append(
                f"        conselheiro: consultou em {_fmt(advisor['rate'], '{:.0%}')} dos casos "
                f"(fáceis {_fmt(advisor['easyRate'], '{:.0%}')}, difíceis {_fmt(advisor['hardRate'], '{:.0%}')}); "
                f"{_fmt(advisor['costShare'], '{:.0%}')} do custo"
            )
    for decision in report["decisions"]:
        verdict = "Pode adotar" if decision["adopt"] else "Não adote"
        lines += ["", f"{decision['code']}: {verdict}."]
        lines += [f"  - {reason}" for reason in decision["reasons"]]
        lines += [f"  (aviso) {warning}" for warning in decision["warnings"]]
    return "\n".join(lines)


# ---------- os comandos (scripts/eval_variants.py) ----------


def _say(text: str = "") -> None:
    print(text, flush=True)


def cmd_list(args: argparse.Namespace) -> int:
    for flow in STUDY_FLOWS if args.flow == "all" else (args.flow,):
        _say(f"{flow}:")
        for variant in variants_for(flow):
            _say(f"  {variant.code} ({variant.folder}) · {ROLES[variant.role]}: {variant.title}")
            for name, value in variant.env.items():
                _say(f"      {name}={value}")
    _say(f"\nO lembrete do conselheiro: app/prompts/advisor.md ({advisor_prompt_ref()}).")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    from evals.harness.judge import judge_model

    flows = STUDY_FLOWS if args.flow == "all" else (args.flow,)
    lines = plan(reps=args.reps, judge_model=None if args.no_judge else judge_model(), flows=flows)
    _say(render_plan(lines, reps=args.reps))
    return 0


def _judge_conflict(variant: Variant) -> str | None:
    from evals.harness.judge import judge_model

    judge = judge_model()
    advisor = variant.settings.get("ai_advisor_model") if variant.settings.get("ai_advisor_tasks") else None
    if advisor and judge == advisor:
        return f"o juiz ({judge}) é o conselheiro desta variante: escolha outro em MIRA_EVALS_JUDGE_MODEL"
    return None


def _rest(args: argparse.Namespace) -> list[str]:
    rest = list(args.rest or [])
    return rest[1:] if rest[:1] == ["--"] else rest


def cmd_estimate(args: argparse.Namespace) -> int:
    from evals.harness.cli import main as evals_main

    variant = find(args.flow, args.variant)
    _say(variant.description)
    with applied(variant):
        return evals_main(["estimate", args.flow, *_rest(args)])


def cmd_run(args: argparse.Namespace) -> int:
    from evals.harness.cli import main as evals_main

    variant = find(args.flow, args.variant)
    rest = _rest(args)
    conflict = _judge_conflict(variant)
    if conflict and "--no-judge" not in rest:
        _say(f"A rodada não vai rodar: {conflict}.")
        return 2
    _say(variant.description)
    with applied(variant):
        code = evals_main(["run", args.flow, "--variant", variant.folder, "--description", variant.description, *rest])
    flow = _load_flow(args.flow)
    vdir = flow.dir / variant.folder
    if vdir.exists():
        write_json(
            vdir / "variant.json",
            {**asdict(variant), "env": variant.env, "advisor_prompt": advisor_prompt_ref(),
             "prices_as_of": pricing.PRICES_AS_OF.isoformat()},
        )
        _say(f"A receita desta rodada ficou em {relative(vdir / 'variant.json')}.")
    return code


def cmd_report(args: argparse.Namespace) -> int:
    report = study_report(args.flow)
    _say(json.dumps(report, ensure_ascii=False, indent=2, default=str) if args.json else render_report(report))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="eval_variants", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("list", help="as variantes e as variáveis de cada uma")
    p.add_argument("flow", nargs="?", default="all", choices=[*STUDY_FLOWS, "all"])
    p.set_defaults(func=cmd_list)
    p = sub.add_parser("plan", help="a estimativa do estudo inteiro (sem rede)")
    p.add_argument("flow", nargs="?", default="all", choices=[*STUDY_FLOWS, "all"])
    p.add_argument("--reps", type=int, default=DEFAULT_REPS)
    p.add_argument("--no-judge", action="store_true")
    p.set_defaults(func=cmd_plan)
    for name, func, text in (
        ("estimate", cmd_estimate, "a estimativa de uma variante (o `estimate` de sempre, com a receita dela)"),
        ("run", cmd_run, "a rodada paga de uma variante (o `run` de sempre, com todas as travas)"),
    ):
        p = sub.add_parser(name, help=text)
        p.add_argument("flow", choices=list(STUDY_FLOWS))
        p.add_argument("variant", help="o código (C3) ou a pasta (v3)")
        p.add_argument("rest", nargs=argparse.REMAINDER, help="o resto vai para o comando de sempre (--reps, --limit...)")
        p.set_defaults(func=func)
    p = sub.add_parser("report", help="a comparação das rodadas que já existem (sem rede)")
    p.add_argument("flow", choices=list(STUDY_FLOWS))
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)
