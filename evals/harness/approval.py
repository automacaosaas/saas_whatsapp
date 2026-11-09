"""A aprovação do Luiz antes de gastar: os casos (CASOS.md), o jeito de dar nota (metrics.md) e o executor.

A skill oficial pede duas assinaturas antes da primeira rodada paga (os casos e o jeito de dar nota) e uma trava no
executor (um hash dos arquivos que rodam, gravado só quando uma pessoa aprova). Aqui as três ficam num passo só:

    python scripts/run_evals.py approve customer_reply --by "Luiz"

grava `evals/<fluxo>/approval.json` (o hash dos casos e o do jeito de dar nota) e `_state.json.harness_sha`. A
rodada paga confere os três e recusa se algum arquivo mudou depois da aprovação. Quem aprova é o Luiz (ou o Claude,
quando o Luiz pedir com essas palavras no chat): nunca um agente por conta própria.
"""

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from evals.harness.flowbase import FlowSpec
from evals.harness.paths import EVALS_DIR, REPO_ROOT, relative
from evals.harness.store import read_json, write_json

APPROVAL = "approval.json"
STATE = "_state.json"


def _digest(paths: list[Path]) -> str:
    """sha256 dos arquivos, com quebras de linha normalizadas (o mesmo hash no Windows e no Linux)."""
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: relative(item)):
        digest.update(relative(path).encode("utf-8") + b"\0")
        digest.update(path.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()


def case_files(flow: FlowSpec) -> list[Path]:
    files = [flow.dir / "cases.json"]
    documents = flow.dir / "documents"
    if documents.exists():
        files += sorted(documents.glob("*.pdf"))
    return files


def grading_files(flow: FlowSpec) -> list[Path]:
    return [flow.dir / "flow.py", flow.dir / "metrics.md", EVALS_DIR / "harness" / "text.py"]


def harness_files(flow: FlowSpec) -> list[Path]:
    files = sorted((EVALS_DIR / "harness").glob("*.py")) + [flow.dir / "flow.py"]
    runner = REPO_ROOT / "scripts" / "run_evals.py"
    if runner.exists():
        files.append(runner)
    return files


def fingerprint(flow: FlowSpec) -> dict[str, str]:
    return {
        "cases_sha": _digest(case_files(flow)),
        "grading_sha": _digest(grading_files(flow)),
        "harness_sha": _digest(harness_files(flow)),
    }


def approve(flow: FlowSpec, *, by: str, now: datetime | None = None) -> dict[str, Any]:
    if not by.strip():
        raise ValueError("diga quem aprovou (--by)")
    shas = fingerprint(flow)
    record = {
        "flow": flow.name,
        "approved_by": by.strip(),
        "approved_at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
        "cases": len(flow.load_cases()),
        "cases_sha": shas["cases_sha"],
        "grading_sha": shas["grading_sha"],
        "harness_sha": shas["harness_sha"],
        "what": "Li os casos (CASOS.md) e o jeito de dar nota (metrics.md) e aprovo a rodada paga com eles.",
    }
    write_json(flow.dir / APPROVAL, record)
    state_path = flow.dir / STATE
    state = read_json(state_path) if state_path.exists() else flow.state_json()
    state["harness_sha"] = shas["harness_sha"]
    write_json(state_path, state)
    return record


def problems(flow: FlowSpec) -> list[str]:
    """O que impede a rodada paga (lista vazia: está tudo aprovado e nada mudou depois)."""
    path = flow.dir / APPROVAL
    if not path.exists():
        return [
            f"{flow.name}: os casos e o jeito de dar nota ainda não foram aprovados. O Luiz lê "
            f"evals/{flow.name}/CASOS.md e evals/{flow.name}/metrics.md e roda: "
            f'python scripts/run_evals.py approve {flow.name} --by "Luiz"'
        ]
    record = read_json(path)
    shas = fingerprint(flow)
    found = []
    if record.get("cases_sha") != shas["cases_sha"]:
        found.append(f"{flow.name}: os casos mudaram depois da aprovação ({record.get('approved_at')}): aprovar de novo")
    if record.get("grading_sha") != shas["grading_sha"]:
        found.append(f"{flow.name}: o jeito de dar nota mudou depois da aprovação: aprovar de novo")
    state_path = flow.dir / STATE
    state = read_json(state_path) if state_path.exists() else {}
    if state.get("harness_sha") != shas["harness_sha"]:
        found.append(
            f"{flow.name}: o executor mudou depois da aprovação (harness_sha em _state.json): revisar a mudança e "
            "aprovar de novo"
        )
    return found
