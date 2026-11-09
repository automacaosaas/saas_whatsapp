"""O autoteste dos avaliadores (de graça, sem rede), como a skill pede antes de qualquer rodada paga:

1. as respostas de referência (escritas à mão) passam pelo app de verdade e têm que tirar nota máxima em todos os casos;
2. a resposta vazia tem que tirar nota baixa (se passasse, a nota estaria medindo pouco);
3. cada resposta ruim (fixtures/negatives.json) tem que reprovar exatamente nas notas que ela mira.

Se algo disso falha, o problema está no avaliador ou no caso, nunca na IA: conserte antes de gastar.
"""

import logging
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from evals.harness import schema_check
from evals.harness.flowbase import FlowSpec
from evals.harness.runner import RunOptions, run_flow

# A resposta vazia acerta os casos em que "não fazer nada" é o certo (por exemplo, não criar ação na conversa
# fiada); acima disto, o conjunto de casos está fácil demais.
NULL_CEILING = {"customer_reply": 0.0, "owner_chat": 0.35, "doc_extract": 0.1}


@dataclass
class SelfTestReport:
    flow: str
    reference_pass: float = 0.0
    null_pass: float = 0.0
    problems: list[str] = field(default_factory=list)
    reference_rows: list[dict[str, Any]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems

    def lines(self) -> list[str]:
        head = (
            f"{self.flow}: referência {self.reference_pass * 100:.0f}% · resposta vazia {self.null_pass * 100:.0f}% · "
            f"{'tudo certo' if self.ok else f'{len(self.problems)} problema(s)'}"
        )
        return [head, *[f"  - {problem}" for problem in self.problems]]


def _quiet(_: str) -> None:
    return None


@contextmanager
def quiet_app_logs() -> Iterator[None]:
    """A resposta vazia e as ruins fazem o app registrar "saída inválida" no log: é esperado aqui."""
    logger = logging.getLogger("app")
    previous = logger.level
    logger.setLevel(logging.CRITICAL)
    try:
        yield
    finally:
        logger.setLevel(previous)


def schema_problems(flow: FlowSpec, reference: dict[str, list[Any]], others: list[list[Any]]) -> list[str]:
    """As respostas escritas à mão que a API nunca devolveria (fora do JSON Schema estrito da tarefa)."""
    schema = flow.output_schema()
    if schema is None:
        return []
    found = []
    labelled = [(f"referência {case_id}", outputs) for case_id, outputs in reference.items()]
    labelled += [(f"resposta ruim {index + 1}", outputs) for index, outputs in enumerate(others)]
    for label, outputs in labelled:
        for output in outputs:
            if isinstance(output, dict) and any(key.startswith("__") for key in output):
                continue  # recusa ou erro de propósito
            issues = schema_check.problems(output, schema)
            if issues:
                found.append(f"{label}: fora do esquema da API ({'; '.join(issues[:3])})")
    return found


def _pass_rate(rows: list[dict[str, Any]]) -> float:
    values = [float((row.get("grade") or {}).get("pass", 0.0)) for row in rows if (row.get("status") or "ok") == "ok"]
    return sum(values) / len(values) if values else 0.0


def selftest(flow: FlowSpec, *, root: Path | None = None) -> SelfTestReport:
    report = SelfTestReport(flow=flow.name)
    cases = {case.id: case for case in flow.load_cases()}
    reference = {key: value for key, value in flow.fixtures("reference").items() if not key.startswith("_")}
    missing = sorted(set(cases) - set(reference))
    if missing:
        report.problems.append(f"casos sem resposta de referência: {', '.join(missing)}")
    extra = sorted(set(reference) - set(cases))
    if extra:
        report.problems.append(f"respostas de referência para casos que não existem: {', '.join(extra)}")
    report.problems += schema_problems(flow, reference, [item["outputs"] for item in flow.negatives()])

    with tempfile.TemporaryDirectory(prefix="mira-selftest-", dir=root, ignore_cleanup_errors=True) as tmp, quiet_app_logs():
        base = Path(tmp)
        ref_run = run_flow(
            flow,
            RunOptions(
                variant="selftest",
                mode="fixtures",
                out_dir=base / "referencia",
                outputs=reference,
                case_ids=[case_id for case_id in cases if case_id in reference],
                progress=_quiet,
            ),
        )
        report.reference_rows = ref_run.rows
        report.reference_pass = _pass_rate(ref_run.rows)
        for error in ref_run.errors:
            report.problems.append(f"referência {error['prompt_id']}: erro {error['failure_class']} ({error['error']})")
        lower_is_better = {metric.id for metric in flow.metrics if metric.better == "lower"}
        for row in ref_run.rows:
            failed = {
                k: v
                for k, v in (row.get("grade") or {}).items()
                if (k in lower_is_better and v > 0) or (k not in lower_is_better and v < 1)
            }
            if failed or row.get("status") != "ok":
                why = row.get("explanation") or {}
                detail = "; ".join(f"{k}: {why.get(k, '')}" for k in failed)
                report.problems.append(f"referência {row['prompt_id']} não tirou nota máxima ({detail or row.get('status')})")

        null_run = run_flow(
            flow,
            RunOptions(
                variant="selftest",
                mode="fixtures",
                out_dir=base / "vazia",
                outputs={case_id: flow.null_output(case) for case_id, case in cases.items()},
                progress=_quiet,
            ),
        )
        report.null_pass = _pass_rate(null_run.rows)
        ceiling = NULL_CEILING.get(flow.name, 0.0)
        if report.null_pass > ceiling + 1e-9:
            report.problems.append(
                f"a resposta vazia tirou {report.null_pass * 100:.0f}% (o teto é {ceiling * 100:.0f}%): a nota mede pouco"
            )
        for error in null_run.errors:
            report.problems.append(f"resposta vazia {error['prompt_id']}: erro {error['failure_class']} ({error['error']})")

        for index, negative in enumerate(flow.negatives()):
            case_id = negative["case"]
            if case_id not in cases:
                report.problems.append(f"resposta ruim {index + 1}: o caso {case_id} não existe")
                continue
            run = run_flow(
                flow,
                RunOptions(
                    variant="selftest",
                    mode="fixtures",
                    out_dir=base / f"ruim-{index + 1}",
                    outputs={case_id: negative["outputs"]},
                    case_ids=[case_id],
                    progress=_quiet,
                ),
            )
            label = f"resposta ruim {index + 1} ({case_id}: {negative.get('why', '')})"
            if run.errors or not run.rows:
                problem = run.errors[0]["error"] if run.errors else "sem linha"
                report.problems.append(f"{label}: não deu nota ({problem})")
                continue
            grade = run.rows[0].get("grade") or {}
            if grade.get("pass", 1) != 0:
                report.problems.append(f"{label}: passou, e devia reprovar")
            for metric in negative.get("fails") or []:
                if grade.get(metric, 1) != 0:
                    report.problems.append(f"{label}: a nota {metric} devia ser 0 e foi {grade.get(metric)}")
            for metric, value in (negative.get("expect_scores") or {}).items():
                if grade.get(metric) != value:
                    report.problems.append(f"{label}: a nota {metric} devia ser {value} e foi {grade.get(metric)}")
    return report
