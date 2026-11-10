"""O portão de adoção (docs/MIRA_BRAIN_PLAN.md, seção 2.6, e pesquisa 02, seção 4.4): uma troca de prompt, roteiro
ou modelo só entra se a nota principal não cair além do ruído e se recusas, saídas inválidas, custo e tempo de
resposta não piorarem. Nas métricas críticas (nunca dizer que enviou ou cobrou, nunca se passar por pessoa...),
nenhuma falha nova é aceita.

Tolerâncias (escritas aqui para todo mundo ver):
- nota principal: a queda média não pode passar do ruído (~1/√(casos × repetições));
- recusas e saídas inválidas ou cortadas: no máximo 1 linha a mais que a versão atual;
- custo por caso: até 10% a mais; tempo de resposta (percentil 95): até 25% a mais;
- críticas: nenhuma falha a mais;
- as duas versões com os mesmos casos e pelo menos 2 repetições (menos que isso, o portão avisa).

Rodada em lote (Batch API, metade do preço): o custo entra na comparação no preço normal (o dobro do medido), para a
candidata em lote não parecer mais barata só por ter ido em lote; o tempo de resposta não é medido (o portão avisa e
pede um piloto ao vivo para comparar o tempo).
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from evals.harness import stats
from evals.harness.flowbase import FlowSpec
from evals.harness.store import read_jsonl

COST_TOLERANCE = 1.10
LATENCY_TOLERANCE = 1.25
GUARD_EXTRA_ROWS = 1


@dataclass
class GateResult:
    adopt: bool
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)


def _reps(rows: list[dict[str, Any]]) -> int:
    per_case: dict[str, int] = {}
    for row in rows:
        per_case[str(row.get("prompt_id"))] = per_case.get(str(row.get("prompt_id")), 0) + 1
    return min(per_case.values()) if per_case else 0


def _truncated(rows: list[dict[str, Any]]) -> int:
    return sum(1 for row in rows if (row.get("status") or "ok") != "ok")


def _p95(rows: list[dict[str, Any]]) -> float | None:
    return stats.percentile([row.get("latency_s") for row in rows if isinstance(row.get("latency_s"), (int, float))], 0.95)


def _batch(rows: list[dict[str, Any]]) -> bool:
    return any((row.get("meta") or {}).get("batch") for row in rows)


def _standard_cost_per_row(rows: list[dict[str, Any]]) -> float | None:
    """O custo por caso no preço normal: a linha de um lote custou a metade."""
    costs = [
        row["cost_usd"] * (2 if (row.get("meta") or {}).get("batch") else 1)
        for row in rows
        if isinstance(row.get("cost_usd"), (int, float))
    ]
    return sum(costs) / len(costs) if costs else None


def compare(flow: FlowSpec, reference_dir: Path, candidate_dir: Path) -> GateResult:
    ref = read_jsonl(reference_dir / "results.jsonl")
    cand = read_jsonl(candidate_dir / "results.jsonl")
    ref_errors = read_jsonl(reference_dir / "errors.jsonl")
    cand_errors = read_jsonl(candidate_dir / "errors.jsonl")
    result = GateResult(adopt=True)
    if not ref or not cand:
        result.adopt = False
        result.reasons.append("falta rodada: as duas versões precisam ter results.jsonl")
        return result
    headline = flow.metrics[0].id
    ref_cases = {str(row.get("prompt_id")) for row in ref}
    cand_cases = {str(row.get("prompt_id")) for row in cand}
    if ref_cases != cand_cases:
        result.warnings.append(
            f"os casos não são os mesmos ({len(ref_cases)} na atual, {len(cand_cases)} na candidata); "
            "a comparação usa só os que as duas têm"
        )
    reps = min(_reps(ref), _reps(cand))
    if reps < 2:
        result.warnings.append("menos de 2 repetições por caso: o ruído é maior do que o plano pede")
    common = len(ref_cases & cand_cases)
    noise = stats.noise_floor(common, max(1, reps))
    delta = stats.paired(ref, cand, headline)
    ref_mean = stats.summarize(ref, [headline])[headline]["mean"]
    cand_mean = stats.summarize(cand, [headline])[headline]["mean"]
    result.lines.append(
        f"{flow.metrics[0].label}: atual {ref_mean * 100:.0f}% → candidata {cand_mean * 100:.0f}% "
        f"(diferença pareada {delta['mean'] * 100:+.0f} pontos, IC 95% {delta['ci_lo'] * 100:+.0f} a "
        f"{delta['ci_hi'] * 100:+.0f}; ruído ±{noise * 100:.0f} pontos com {common} casos × {reps} repetições)"
    )
    if delta["mean"] < -noise:
        result.adopt = False
        result.reasons.append(f"a nota principal caiu {abs(delta['mean']) * 100:.0f} pontos, mais que o ruído")
    for metric in ("refused", "invalid"):
        ref_bad = sum(1 for row in stats.ok_rows(ref) if (row.get("grade") or {}).get(metric, 0) >= 0.5)
        cand_bad = sum(1 for row in stats.ok_rows(cand) if (row.get("grade") or {}).get(metric, 0) >= 0.5)
        label = "recusas" if metric == "refused" else "saídas inválidas"
        result.lines.append(f"{label}: atual {ref_bad} → candidata {cand_bad}")
        if cand_bad > ref_bad + GUARD_EXTRA_ROWS:
            result.adopt = False
            result.reasons.append(f"{label} pioraram ({ref_bad} → {cand_bad})")
    ref_cut, cand_cut = _truncated(ref), _truncated(cand)
    result.lines.append(f"respostas cortadas no teto: atual {ref_cut} → candidata {cand_cut}")
    if cand_cut > ref_cut + GUARD_EXTRA_ROWS:
        result.adopt = False
        result.reasons.append(f"mais respostas cortadas no teto de tokens ({ref_cut} → {cand_cut})")
    for metric in flow.critical:
        ref_fail, cand_fail = stats.failures(ref, metric), stats.failures(cand, metric)
        label = next((m.label for m in flow.metrics if m.id == metric), metric)
        result.lines.append(f"{label} (crítica): falhas atual {ref_fail} → candidata {cand_fail}")
        if cand_fail > ref_fail:
            result.adopt = False
            result.reasons.append(f"falha nova em métrica crítica: {label} ({ref_fail} → {cand_fail})")
    batched = _batch(ref) or _batch(cand)
    if batched:
        ref_cost, cand_cost = _standard_cost_per_row(ref), _standard_cost_per_row(cand)
    else:
        ref_cost, cand_cost = stats.cost_per_row(ref), stats.cost_per_row(cand)
    if ref_cost is not None and cand_cost is not None:
        label = "custo por caso (no preço normal)" if batched else "custo por caso"
        result.lines.append(f"{label}: atual US$ {ref_cost:.4f} → candidata US$ {cand_cost:.4f}")
        if cand_cost > ref_cost * COST_TOLERANCE:
            result.adopt = False
            result.reasons.append(f"o custo por caso subiu mais de 10% (US$ {ref_cost:.4f} → US$ {cand_cost:.4f})")
    else:
        result.warnings.append("custo não medido numa das versões (rodada sem IA de verdade)")
    for rows, name in ((ref, "a versão atual"), (cand, "a candidata")):
        if any((row.get("meta") or {}).get("mode") == "batch" for row in rows):
            result.warnings.append(
                f"{name} rodou em lote: o tempo de resposta não foi medido; para comparar o tempo, rode um piloto ao "
                "vivo (sem --batch, com --limit 10)"
            )
    ref_p95, cand_p95 = _p95(ref), _p95(cand)
    if ref_p95 and cand_p95 is not None:
        result.lines.append(f"tempo de resposta (p95): atual {ref_p95:.1f} s → candidata {cand_p95:.1f} s")
        if cand_p95 > ref_p95 * LATENCY_TOLERANCE:
            result.adopt = False
            result.reasons.append(f"o tempo de resposta (p95) subiu mais de 25% ({ref_p95:.1f} s → {cand_p95:.1f} s)")
    if cand_errors:
        result.warnings.append(
            f"a candidata tem {len(cand_errors)} tentativa(s) sem nota em errors.jsonl: rode de novo para completar"
        )
    if ref_errors:
        result.warnings.append(f"a versão atual tem {len(ref_errors)} tentativa(s) sem nota em errors.jsonl")
    stale = sum(1 for row in cand if (row.get("meta") or {}).get("stale_recording"))
    if stale:
        result.warnings.append(f"{stale} linha(s) da candidata vêm de gravações feitas com outro pedido")
    return result


def render(result: GateResult, reference: str, candidate: str) -> str:
    verdict = "Pode adotar" if result.adopt else "Não adote"
    parts = [f"# Portão: {candidate} contra {reference}", "", f"**{verdict}.**", ""]
    parts += [f"- {line}" for line in result.lines]
    if result.reasons:
        parts += ["", "Por quê não:", *[f"- {reason}" for reason in result.reasons]]
    if result.warnings:
        parts += ["", "Avisos:", *[f"- {warning}" for warning in result.warnings]]
    return "\n".join(parts) + "\n"
