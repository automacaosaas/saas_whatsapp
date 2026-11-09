"""Os arquivos de uma rodada, no formato da skill oficial de avaliações:

    evals/<fluxo>/<variante>/
      results.jsonl         uma linha por (caso, repetição) com nota, modelo, tokens, custo e tempo
      errors.jsonl          as tentativas que não deram nota (erro da API, tempo esgotado, gravação que não bate)
      traces/<id>_rep<k>.json   a conversa inteira do caso (fica fora do git: é grande e se refaz)
      recordings/<id>_rep<k>.json   as respostas da IA, como vieram (ficam no git: é delas que o CI repete de graça)
      summary.json, run.json

Cada linha entra assim que o caso termina (uma queda no meio não perde o que já rodou) e a retomada pula exatamente
os (caso, repetição) que já têm linha. Nada aqui segue link simbólico: a pasta do fluxo recebe texto de modelo.
"""

import json
import os
import threading
from pathlib import Path
from typing import Any

from evals.harness.paths import EVALS_DIR, safe_id

RESULTS = "results.jsonl"
ERRORS = "errors.jsonl"
TRACES = "traces"
RECORDINGS = "recordings"


class UnsafePath(Exception):
    pass


def _refuse_links(path: Path) -> None:
    """Recusa o arquivo e as pastas dele até a pasta `evals/` (ou até 3 níveis acima, fora dela) se algum for link."""
    try:
        path.resolve().relative_to(EVALS_DIR.resolve())
        inside = True
    except ValueError:
        inside = False
    levels = 0
    for part in (path, *path.parents):
        if part.exists() and part.is_symlink():
            raise UnsafePath(f"recusei usar {part}: é um link simbólico (a pasta da avaliação só guarda arquivos comuns)")
        levels += 1
        if (inside and part == EVALS_DIR) or (not inside and levels > 3) or part == part.parent:
            break


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """As linhas de um .jsonl (uma linha quebrada no fim, de uma queda, fica de fora)."""
    if not path.exists():
        return []
    _refuse_links(path)
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            rows.append(value)
    return rows


def read_json(path: Path) -> Any:
    _refuse_links(path)
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _refuse_links(path)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


class RunStore:
    """Grava os arquivos de uma variante. Seguro entre threads (um caso por vez escreve cada arquivo)."""

    def __init__(self, vdir: Path) -> None:
        self.vdir = vdir
        self._lock = threading.Lock()
        vdir.mkdir(parents=True, exist_ok=True)
        _refuse_links(vdir)
        for name in (RESULTS, ERRORS):
            path = vdir / name
            if path.exists():
                _refuse_links(path)
                data = path.read_bytes()
                if data and not data.endswith(b"\n"):  # uma linha cortada por queda: isola antes de acrescentar
                    with path.open("ab") as handle:
                        handle.write(b"\n")

    @property
    def results_path(self) -> Path:
        return self.vdir / RESULTS

    @property
    def errors_path(self) -> Path:
        return self.vdir / ERRORS

    def done(self) -> set[tuple[str, int]]:
        return {(str(row.get("prompt_id")), int(row.get("rep", 0))) for row in read_jsonl(self.results_path)}

    def _append(self, path: Path, row: dict[str, Any]) -> None:
        line = json.dumps(row, ensure_ascii=False, sort_keys=False) + "\n"
        with self._lock:
            _refuse_links(path)
            with path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(line)

    def append_result(self, row: dict[str, Any]) -> None:
        self._append(self.results_path, row)

    def append_error(self, row: dict[str, Any]) -> None:
        self._append(self.errors_path, row)

    def _file(self, folder: str, case_id: str, rep: int) -> Path:
        return self.vdir / folder / f"{safe_id(case_id)}_rep{rep}.json"

    def write_trace(self, case_id: str, rep: int, turns: list[dict[str, Any]]) -> None:
        write_json(self._file(TRACES, case_id, rep), turns)

    def write_recording(self, case_id: str, rep: int, recording: dict[str, Any]) -> None:
        write_json(self._file(RECORDINGS, case_id, rep), recording)

    def read_recording(self, case_id: str, rep: int) -> dict[str, Any] | None:
        path = self._file(RECORDINGS, case_id, rep)
        return read_json(path) if path.exists() else None

    def reset(self) -> None:
        """Apaga as notas e os traces da variante (para dar nota de novo às gravações); as gravações ficam."""
        with self._lock:
            for name in (RESULTS, ERRORS):
                path = self.vdir / name
                if path.exists():
                    _refuse_links(path)
                    path.unlink()
            traces = self.vdir / TRACES
            if traces.exists():
                _refuse_links(traces)
                for item in traces.glob("*.json"):
                    item.unlink()


def read_recording(vdir: Path, case_id: str, rep: int) -> dict[str, Any] | None:
    """A gravação de um (caso, repetição), sem mexer em nada da pasta (só leitura)."""
    path = vdir / RECORDINGS / f"{safe_id(case_id)}_rep{rep}.json"
    return read_json(path) if path.exists() else None


def recordings_in(vdir: Path) -> dict[tuple[str, int], Path]:
    folder = vdir / RECORDINGS
    found: dict[tuple[str, int], Path] = {}
    if not folder.exists():
        return found
    for path in sorted(folder.glob("*_rep*.json")):
        stem = path.stem
        case_part, _, rep_part = stem.rpartition("_rep")
        if rep_part.isdigit():
            found[(case_part, int(rep_part))] = path
    return found
