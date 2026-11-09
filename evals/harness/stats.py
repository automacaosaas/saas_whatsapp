"""As contas das notas, do mesmo jeito que o relatório da skill: média por caso (nas repetições com nota), depois
média entre os casos; intervalo de 95% (Wald); diferença pareada entre duas variantes; e o ruído esperado."""

import math
from collections import defaultdict
from typing import Any

Z95 = 1.96


def ok_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [row for row in rows if (row.get("status") or "ok") == "ok"]


def _score(row: dict[str, Any], metric: str) -> float | None:
    grade = row.get("grade")
    if isinstance(grade, dict):
        value = grade.get(metric)
    elif isinstance(grade, (int, float, bool)) and metric == "pass":
        value = grade
    else:
        value = None
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)) and math.isfinite(value):
        return float(value)
    return None


def case_means(rows: list[dict[str, Any]], metric: str) -> dict[str, float]:
    per_case: dict[str, list[float]] = defaultdict(list)
    for row in ok_rows(rows):
        value = _score(row, metric)
        if value is not None:
            per_case[str(row.get("prompt_id"))].append(value)
    return {case: sum(values) / len(values) for case, values in per_case.items()}


def wald(p: float, n: int) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    half = Z95 * math.sqrt(max(p * (1 - p), 0.0) / n)
    return (max(0.0, p - half), min(1.0, p + half))


def summarize(rows: list[dict[str, Any]], metrics: list[str]) -> dict[str, dict[str, Any]]:
    """Para cada métrica: média entre os casos, intervalo de 95% (pelas linhas com nota) e quantos casos e linhas."""
    out: dict[str, dict[str, Any]] = {}
    for metric in metrics:
        means = case_means(rows, metric)
        values = [v for row in ok_rows(rows) if (v := _score(row, metric)) is not None]
        mean = sum(means.values()) / len(means) if means else 0.0
        lo, hi = wald(mean, len(values))
        out[metric] = {"mean": mean, "ci_lo": lo, "ci_hi": hi, "n": len(values), "cases": len(means)}
    return out


def noise_floor(cases: int, reps: int) -> float:
    """O ruído de uma taxa de acerto (meia largura do intervalo de 95%): ~1/√(casos × repetições). 25 × 2 dá ±14
    pontos; 100 × 2, ±7 (seção 2.6 do plano)."""
    total = cases * reps
    return 1 / math.sqrt(total) if total > 0 else 1.0


def paired(reference: list[dict[str, Any]], candidate: list[dict[str, Any]], metric: str) -> dict[str, Any]:
    """Diferença pareada (candidata − referência), caso a caso, nos casos que as duas têm."""
    ref, cand = case_means(reference, metric), case_means(candidate, metric)
    common = sorted(set(ref) & set(cand))
    deltas = [cand[case] - ref[case] for case in common]
    if not deltas:
        return {"mean": 0.0, "ci_lo": 0.0, "ci_hi": 0.0, "n": 0, "significant": False}
    mean = sum(deltas) / len(deltas)
    if len(deltas) > 1:
        sd = math.sqrt(sum((d - mean) ** 2 for d in deltas) / (len(deltas) - 1))
        half = Z95 * sd / math.sqrt(len(deltas))
    else:
        half = 0.0
    lo, hi = mean - half, mean + half
    return {"mean": mean, "ci_lo": lo, "ci_hi": hi, "n": len(deltas), "significant": lo > 0 or hi < 0}


def percentile(values: list[float], p: float) -> float | None:
    clean = sorted(v for v in values if isinstance(v, (int, float)))
    if not clean:
        return None
    rank = max(0, min(len(clean) - 1, math.ceil(p * len(clean)) - 1))
    return float(clean[rank])


def rate(rows: list[dict[str, Any]], metric: str) -> tuple[int, int]:
    """(quantas linhas com nota tiraram 1 nesta métrica, quantas linhas com nota têm a métrica)."""
    values = [v for row in ok_rows(rows) if (v := _score(row, metric)) is not None]
    return (sum(1 for v in values if v >= 0.5), len(values))


def failures(rows: list[dict[str, Any]], metric: str) -> int:
    values = [v for row in ok_rows(rows) if (v := _score(row, metric)) is not None]
    return sum(1 for v in values if v < 0.5)


def cost_per_row(rows: list[dict[str, Any]]) -> float | None:
    costs = [row["cost_usd"] for row in rows if isinstance(row.get("cost_usd"), (int, float))]
    return sum(costs) / len(costs) if costs else None
