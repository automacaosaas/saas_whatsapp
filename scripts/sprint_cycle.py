from __future__ import annotations

import argparse
import hashlib
from fnmatch import fnmatchcase
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence


SCHEMA_VERSION = 1
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
PYTEST_SUMMARY_RE = re.compile(r"(?P<passed>\d+) passed(?:, (?P<skipped>\d+) skipped)?")
ALEMBIC_INDEX_RE = re.compile(r"Index\('([^']+)'")
AUTHENTICATED_URL_RE = re.compile(r"(?i)\b(?:postgresql(?:\+psycopg)?|https?)://[^\s]+")
SENSITIVE_ASSIGNMENT_RE = re.compile(
    r"(?i)(?:access[_-]?token|api[_-]?key|client[_-]?secret|password)"
    r"\s*[:=]\s*[\"']?([^\"'\s,}]+)"
)
PRIVATE_KEY_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
DEFAULT_TIMEOUTS_SECONDS = {
    "git": 30,
    "alembic": 180,
    "tests": 1200,
    "postgresql_tests": 1800,
}
ALLOWED_ALEMBIC_COMMANDS = {
    "alembic_upgrade_command": ("upgrade", "head"),
    "alembic_current_command": ("current",),
    "alembic_heads_command": ("heads",),
    "alembic_check_command": ("check",),
}
PLACEHOLDER_FRAGMENTS = (
    "example",
    "dummy",
    "placeholder",
    "changeme",
    "replace_me",
    "test-only",
    "test_only",
    "${",
    "{{",
    "<",
)


class SprintCycleError(RuntimeError):
    pass


@dataclass(frozen=True)
class CommandResult:
    arguments: tuple[str, ...]
    returncode: int
    output: str


@dataclass(frozen=True)
class GitState:
    branch: str
    head: str
    upstream: str
    upstream_head: str
    status: str


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SprintCycleError(f"Arquivo obrigatorio ausente: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SprintCycleError(f"JSON invalido em {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise SprintCycleError(f"O documento deve ser um objeto JSON: {path}")
    return value


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(content, encoding="utf-8", newline="\n")
    temporary.replace(path)


def atomic_write_json(path: Path, value: Mapping[str, Any]) -> None:
    atomic_write_text(path, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def sanitize_output(output: str) -> str:
    sanitized = AUTHENTICATED_URL_RE.sub("[REDACTED_URL]", output)

    def redact_assignment(match: re.Match[str]) -> str:
        prefix = match.group(0)[: match.start(1) - match.start(0)]
        return prefix + "[REDACTED]"

    sanitized = SENSITIVE_ASSIGNMENT_RE.sub(redact_assignment, sanitized)
    if PRIVATE_KEY_RE.search(sanitized):
        return "[REDACTED_PRIVATE_KEY_OUTPUT]"
    return sanitized


def run_command(
    arguments: Sequence[str],
    *,
    cwd: Path,
    timeout_seconds: int,
    environment: Mapping[str, str] | None = None,
    log_path: Path | None = None,
) -> CommandResult:
    if not arguments or timeout_seconds <= 0:
        raise SprintCycleError("Comando ou timeout invalido.")
    try:
        process = subprocess.run(
            list(arguments),
            cwd=cwd,
            env=dict(environment) if environment is not None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            shell=False,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        raise SprintCycleError(f"Comando excedeu o timeout de {timeout_seconds}s.") from exc
    output = sanitize_output(process.stdout or "")
    if log_path is not None:
        atomic_write_text(log_path, output)
    return CommandResult(tuple(arguments), process.returncode, output)


def require_success(result: CommandResult, label: str) -> str:
    if result.returncode != 0:
        raise SprintCycleError(
            f"{label} falhou com codigo {result.returncode}. Consulte a evidencia local correspondente."
        )
    return result.output.strip()


def git(repo: Path, *arguments: str) -> CommandResult:
    return run_command(
        ("git", *arguments),
        cwd=repo,
        timeout_seconds=DEFAULT_TIMEOUTS_SECONDS["git"],
    )


def git_value(repo: Path, *arguments: str) -> str:
    return require_success(git(repo, *arguments), f"git {' '.join(arguments)}")


def read_git_state(repo: Path) -> GitState:
    status_result = git(repo, "status", "--porcelain=v1", "--untracked-files=all")
    if status_result.returncode != 0:
        require_success(status_result, "git status --porcelain=v1")
    return GitState(
        branch=git_value(repo, "branch", "--show-current"),
        head=git_value(repo, "rev-parse", "HEAD"),
        upstream=git_value(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"),
        upstream_head=git_value(repo, "rev-parse", "@{u}"),
        status=status_result.output.rstrip("\r\n"),
    )


def ensure_repository(repo: Path) -> None:
    if git(repo, "rev-parse", "--is-inside-work-tree").output.strip() != "true":
        raise SprintCycleError(f"Nao e um repositorio Git: {repo}")


def ensure_clean_checkpoint(
    repo: Path,
    spec: Mapping[str, Any],
    *,
    require_starting_commit: bool,
) -> GitState:
    state = read_git_state(repo)
    project = require_mapping(spec, "project")
    checkpoint = require_mapping(spec, "checkpoint")
    expected_branch = require_text(project, "branch")
    expected_upstream = f"{require_text(project, 'remote')}/{expected_branch}"
    starting_commit = require_commit(checkpoint, "starting_commit")

    if state.status:
        raise SprintCycleError("A working tree nao esta limpa; o ciclo foi interrompido sem alterar o repositorio.")
    if state.branch != expected_branch:
        raise SprintCycleError(f"Branch inesperada: {state.branch!r}; esperado {expected_branch!r}.")
    if state.upstream != expected_upstream:
        raise SprintCycleError(f"Upstream inesperado: {state.upstream!r}; esperado {expected_upstream!r}.")
    if state.upstream_head != state.head:
        raise SprintCycleError(
            "HEAD diverge do tracking ref local do upstream. A verificacao nao executa fetch e nao afirma estado remoto em tempo real."
        )
    ancestor = git(repo, "merge-base", "--is-ancestor", starting_commit, state.head)
    if ancestor.returncode != 0:
        raise SprintCycleError(f"O HEAD atual nao descende do checkpoint {starting_commit}.")
    if require_starting_commit:
        validate_effective_base(repo, spec, state.head)

    ensure_production_disabled(project)
    ensure_no_banned_tracked_paths(repo, spec)
    return state


def validate_repository_state(
    repo: Path,
    spec: Mapping[str, Any],
    *,
    allow_bootstrap_dirty: bool,
    allow_sprint_dirty: bool = False,
) -> tuple[GitState, dict[str, Any]]:
    state = read_git_state(repo)
    project = require_mapping(spec, "project")
    checkpoint = require_mapping(spec, "checkpoint")
    safety = require_mapping(spec, "safety")
    if allow_bootstrap_dirty and allow_sprint_dirty:
        raise SprintCycleError("Escolha somente um escopo de working tree suja.")
    allowed_key = "allowed_sprint_paths" if allow_sprint_dirty else "allowed_bootstrap_paths"
    allowed_patterns = require_string_list_allow_empty(safety, allowed_key)
    working_tree = classify_working_tree(state.status, allowed_patterns)
    if not working_tree["clean"]:
        if not allow_bootstrap_dirty and not allow_sprint_dirty:
            raise SprintCycleError(
                "A working tree nao esta limpa; use a operacao de inspecao ou finalize a tarefa atual."
            )
        if working_tree["out_of_scope"]:
            raise SprintCycleError(
                "Arquivos fora do escopo bloqueiam o ciclo: "
                + ", ".join(working_tree["out_of_scope"])
            )
    expected_branch = require_text(project, "branch")
    expected_upstream = f"{require_text(project, 'remote')}/{expected_branch}"
    if state.branch != expected_branch:
        raise SprintCycleError(f"Branch inesperada: {state.branch!r}; esperado {expected_branch!r}.")
    if state.upstream != expected_upstream:
        raise SprintCycleError(f"Upstream inesperado: {state.upstream!r}; esperado {expected_upstream!r}.")
    if state.upstream_head != state.head:
        raise SprintCycleError(
            "HEAD diverge do tracking ref local do upstream; nenhum fetch foi executado."
        )
    starting_commit = require_commit(checkpoint, "starting_commit")
    if git(repo, "merge-base", "--is-ancestor", starting_commit, state.head).returncode != 0:
        raise SprintCycleError(f"O HEAD atual nao descende do checkpoint {starting_commit}.")
    ensure_production_disabled(project)
    ensure_no_banned_tracked_paths(repo, spec)
    return state, working_tree


def validate_effective_base(repo: Path, spec: Mapping[str, Any], effective_base: str) -> None:
    checkpoint = require_mapping(spec, "checkpoint")
    starting_commit = require_commit(checkpoint, "starting_commit")
    if effective_base == starting_commit:
        return
    if not COMMIT_RE.fullmatch(effective_base):
        raise SprintCycleError(f"Base efetiva invalida: {effective_base!r}")
    if git(repo, "merge-base", "--is-ancestor", starting_commit, effective_base).returncode != 0:
        raise SprintCycleError("A base efetiva nao descende do checkpoint canonico.")
    safety = require_mapping(spec, "safety")
    allowed_patterns = require_string_list_allow_empty(safety, "allowed_bootstrap_paths")
    bootstrap_changes = changed_files(repo, starting_commit, effective_base)
    changed = sorted({path for values in bootstrap_changes.values() for path in values})
    unexpected = [
        path
        for path in changed
        if not any(fnmatchcase(path, pattern) for pattern in allowed_patterns)
    ]
    if unexpected:
        raise SprintCycleError(
            "O repositorio avancou alem do checkpoint com mudancas fora do bootstrap permitido: "
            + ", ".join(unexpected)
        )


def ensure_production_disabled(project: Mapping[str, Any]) -> None:
    flag = require_text(project, "production_send_flag")
    value = os.environ.get(flag, "").strip().lower()
    if value in {"1", "true", "yes", "on"}:
        raise SprintCycleError(f"A flag de envio real {flag} esta habilitada no processo.")


def ensure_no_banned_tracked_paths(repo: Path, spec: Mapping[str, Any]) -> None:
    safety = require_mapping(spec, "safety")
    banned = tuple(require_string_list(safety, "banned_tracked_path_patterns"))
    allowed = set(require_string_list_allow_empty(safety, "allowed_tracked_paths"))
    tracked = git_value(repo, "ls-files", "-z").split("\0")
    offenders = sorted(
        path
        for path in tracked
        if path and path not in allowed and any(fnmatchcase(path, pattern) for pattern in banned)
    )
    if offenders:
        raise SprintCycleError("Arquivos proibidos estao versionados: " + ", ".join(offenders))


def ensure_safe_worktree(repo: Path, spec: Mapping[str, Any], state: GitState) -> None:
    safety = require_mapping(spec, "safety")
    banned = tuple(require_string_list(safety, "banned_tracked_path_patterns"))
    allowed = set(require_string_list_allow_empty(safety, "allowed_tracked_paths"))
    paths = paths_from_porcelain(state.status)
    offenders = sorted(
        path
        for path in paths
        if path not in allowed and any(fnmatchcase(path, pattern) for pattern in banned)
    )
    if offenders:
        raise SprintCycleError("Arquivos sensiveis ou proibidos estao no working tree Git: " + ", ".join(offenders))
    findings = scan_changed_files_for_secrets(repo, worktree_changes(state.status))
    if findings:
        raise SprintCycleError("Possiveis secrets detectados (valores ocultos): " + ", ".join(findings))
    require_success(git(repo, "diff", "--check"), "git diff --check")
    require_success(git(repo, "diff", "--cached", "--check"), "git diff --cached --check")


def changed_files(repo: Path, base_commit: str, head: str) -> dict[str, list[str]]:
    output = git_value(repo, "diff", "--name-status", "--find-renames", f"{base_commit}..{head}")
    result = {"created": [], "modified": [], "deleted": []}
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status = parts[0][0]
        if status == "A":
            result["created"].append(parts[1])
        elif status == "D":
            result["deleted"].append(parts[1])
        elif status == "R" and len(parts) >= 3:
            result["deleted"].append(parts[1])
            result["created"].append(parts[2])
        else:
            result["modified"].append(parts[-1])
    return {key: sorted(value) for key, value in result.items()}


def scan_changed_files_for_secrets(repo: Path, changes: Mapping[str, Sequence[str]]) -> list[str]:
    findings: list[str] = []
    candidates = sorted(set(changes.get("created", ())) | set(changes.get("modified", ())))
    for relative in candidates:
        path = repo / relative
        if not path.is_file() or path.stat().st_size > 2_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if PRIVATE_KEY_RE.search(text):
            findings.append(f"{relative}:private-key-material")
        for match in SENSITIVE_ASSIGNMENT_RE.finditer(text):
            value = match.group(1).lower()
            if value in {"none", "null", "false", "0", "''", '""'}:
                continue
            if not any(fragment in value for fragment in PLACEHOLDER_FRAGMENTS):
                line = text.count("\n", 0, match.start()) + 1
                findings.append(f"{relative}:{line}:possible-secret-assignment")
    return findings


def normalize_git_path(path: str) -> str:
    return path.strip().replace("\\", "/")


def paths_from_porcelain(status: str) -> list[str]:
    paths: list[str] = []
    for line in status.splitlines():
        if len(line) < 4:
            continue
        value = line[3:]
        if " -> " in value:
            value = value.split(" -> ", 1)[1]
        paths.append(normalize_git_path(value.strip('"')))
    return sorted(set(paths))


def classify_working_tree(status: str, allowed_patterns: Sequence[str]) -> dict[str, Any]:
    paths = paths_from_porcelain(status)
    out_of_scope = [
        path for path in paths if not any(fnmatchcase(path, pattern) for pattern in allowed_patterns)
    ]
    return {
        "clean": not paths,
        "paths": paths,
        "out_of_scope": out_of_scope,
        "scope_allowed": bool(paths) and not out_of_scope,
    }


def worktree_changes(status: str) -> dict[str, list[str]]:
    paths = paths_from_porcelain(status)
    return {"created": paths, "modified": paths, "deleted": []}


def require_mapping(parent: Mapping[str, Any], key: str) -> dict[str, Any]:
    value = parent.get(key)
    if not isinstance(value, dict):
        raise SprintCycleError(f"Campo obrigatorio deve ser objeto: {key}")
    return value


def require_text(parent: Mapping[str, Any], key: str) -> str:
    value = parent.get(key)
    if not isinstance(value, str) or not value.strip():
        raise SprintCycleError(f"Campo obrigatorio deve ser texto nao vazio: {key}")
    return value.strip()


def require_commit(parent: Mapping[str, Any], key: str) -> str:
    value = require_text(parent, key).lower()
    if not COMMIT_RE.fullmatch(value):
        raise SprintCycleError(f"Commit invalido em {key}: {value!r}")
    return value


def require_string_list(parent: Mapping[str, Any], key: str) -> list[str]:
    value = parent.get(key)
    if not isinstance(value, list) or not value or not all(isinstance(item, str) and item for item in value):
        raise SprintCycleError(f"Campo obrigatorio deve ser lista de textos: {key}")
    return list(value)


def timeout_from_spec(spec: Mapping[str, Any], key: str) -> int:
    validation = require_mapping(spec, "validation")
    configured = validation.get("timeouts_seconds", {})
    if configured is not None and not isinstance(configured, dict):
        raise SprintCycleError("timeouts_seconds deve ser um objeto.")
    value = (configured or {}).get(key, DEFAULT_TIMEOUTS_SECONDS[key])
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0 or value > 7200:
        raise SprintCycleError(f"Timeout invalido para {key}.")
    return value


def validate_command_template(arguments: Sequence[str], key: str) -> None:
    if len(arguments) < 3 or arguments[0] != "{python}" or arguments[1] != "-m":
        raise SprintCycleError(f"Comando nao permitido em {key}.")
    if any("\n" in argument or "\r" in argument or "\x00" in argument for argument in arguments):
        raise SprintCycleError(f"Argumento invalido em {key}.")
    module = arguments[2]
    if key in {"normal_tests", "postgresql_tests"}:
        if module != "pytest":
            raise SprintCycleError(f"Somente pytest e permitido em {key}.")
        return
    expected = ALLOWED_ALEMBIC_COMMANDS.get(key)
    if module != "alembic" or expected is None or tuple(arguments[3:]) != expected:
        raise SprintCycleError(f"Comando Alembic nao permitido em {key}.")


def validate_spec(spec: Mapping[str, Any], spec_path: Path, repo: Path) -> None:
    if spec.get("schema_version") != SCHEMA_VERSION:
        raise SprintCycleError("Versao de schema do sprint spec nao suportada.")
    require_mapping(spec, "project")
    sprint = require_mapping(spec, "sprint")
    checkpoint = require_mapping(spec, "checkpoint")
    validation = require_mapping(spec, "validation")
    require_mapping(spec, "safety")
    require_text(sprint, "id")
    require_text(sprint, "title")
    require_text(sprint, "model")
    require_text(sprint, "reasoning")
    require_commit(checkpoint, "starting_commit")
    require_text(checkpoint, "starting_alembic_head")
    require_text(validation, "expected_final_alembic_head")
    for profile_key in ("normal_tests", "postgresql_tests"):
        profile = require_mapping(validation, profile_key)
        validate_command_template(require_string_list(profile, "command"), profile_key)
    for command_key in ALLOWED_ALEMBIC_COMMANDS:
        validate_command_template(require_string_list(validation, command_key), command_key)
    for timeout_key in DEFAULT_TIMEOUTS_SECONDS:
        timeout_from_spec(spec, timeout_key)
    prompt_template = repo / require_text(sprint, "prompt_template")
    if not prompt_template.is_file():
        raise SprintCycleError(f"Template de prompt ausente: {prompt_template}")
    canonical = require_string_list(spec, "canonical_documents")
    missing = [path for path in canonical if not (repo / path).is_file()]
    if missing:
        raise SprintCycleError("Documentos canonicos ausentes: " + ", ".join(missing))
    if spec_path.resolve().parent == repo.resolve():
        raise SprintCycleError("O sprint spec deve permanecer na pasta versionada docs/sprint_automation/sprints.")


def python_executable(repo: Path) -> str:
    candidates = (
        repo / ".venv" / "Scripts" / "python.exe",
        repo / ".venv" / "bin" / "python",
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def command_from_spec(repo: Path, validation: Mapping[str, Any], key: str) -> list[str]:
    arguments = require_string_list(validation, key)
    return [argument.replace("{python}", python_executable(repo)) for argument in arguments]


def document_digests(repo: Path, paths: Iterable[str]) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    for relative in paths:
        content = (repo / relative).read_bytes()
        records.append({"path": relative, "sha256": hashlib.sha256(content).hexdigest()})
    return records


def render_prompt(repo: Path, spec: Mapping[str, Any], *, base_commit: str) -> str:
    sprint = require_mapping(spec, "sprint")
    checkpoint = require_mapping(spec, "checkpoint")
    template_path = repo / require_text(sprint, "prompt_template")
    replacements = {
        "SPRINT_ID": require_text(sprint, "id"),
        "SPRINT_TITLE": require_text(sprint, "title"),
        "MODEL": require_text(sprint, "model"),
        "REASONING": require_text(sprint, "reasoning"),
        "BASE_COMMIT": base_commit,
        "STARTING_ALEMBIC_HEAD": require_text(checkpoint, "starting_alembic_head"),
        "NORMAL_BASELINE": require_text(checkpoint, "normal_test_baseline"),
        "POSTGRESQL_BASELINE": require_text(checkpoint, "postgresql_test_baseline"),
    }
    rendered = template_path.read_text(encoding="utf-8")
    for key, value in replacements.items():
        rendered = rendered.replace("{{" + key + "}}", value)
    unresolved = sorted(set(re.findall(r"\{\{[A-Z0-9_]+\}\}", rendered)))
    if unresolved:
        raise SprintCycleError("Placeholders nao resolvidos no prompt: " + ", ".join(unresolved))
    sources = document_digests(repo, require_string_list(spec, "canonical_documents"))
    source_block = "\n".join(f"- `{item['path']}` — SHA-256 `{item['sha256']}`" for item in sources)
    return rendered.rstrip() + "\n\n## Integridade das fontes na geração\n\n" + source_block + "\n"


def report_template(spec: Mapping[str, Any], head: str) -> dict[str, Any]:
    sprint = require_mapping(spec, "sprint")
    return {
        "schema_version": SCHEMA_VERSION,
        "sprint": {
            "id": require_text(sprint, "id"),
            "title": require_text(sprint, "title"),
            "base_commit": head,
            "final_commit": "PREENCHER_APOS_COMMIT",
        },
        "summary": "PREENCHER",
        "changes": {"created": [], "modified": [], "deleted": []},
        "decisions": [],
        "gaps_and_risks": [],
        "safety": {
            "production_authorized": False,
            "real_send_enabled": False,
            "external_provider_called": False,
            "secrets_added": False,
        },
        "next_sprint": {
            "id": "PREENCHER",
            "title": "PREENCHER",
            "model": "PREENCHER",
            "reasoning": "PREENCHER",
        },
    }


def validate_report(
    repo: Path,
    report: Mapping[str, Any],
    spec: Mapping[str, Any],
    state: GitState,
    actual_changes: Mapping[str, Sequence[str]],
) -> None:
    if report.get("schema_version") != SCHEMA_VERSION:
        raise SprintCycleError("Versao do completion report nao suportada.")
    report_sprint = require_mapping(report, "sprint")
    expected_sprint = require_mapping(spec, "sprint")
    if require_text(report_sprint, "id") != require_text(expected_sprint, "id"):
        raise SprintCycleError("O report pertence a outra sprint.")
    if require_text(report_sprint, "title") != require_text(expected_sprint, "title"):
        raise SprintCycleError("O titulo do report diverge do sprint spec.")
    report_base = require_commit(report_sprint, "base_commit")
    validate_effective_base(repo, spec, report_base)
    if require_commit(report_sprint, "final_commit") != state.head:
        raise SprintCycleError("O final commit do report diverge do HEAD.")
    require_text(report, "summary")
    changes = require_mapping(report, "changes")
    for key in ("created", "modified", "deleted"):
        declared = sorted(require_string_list_allow_empty(changes, key))
        if declared != sorted(actual_changes[key]):
            raise SprintCycleError(f"A lista {key} do report diverge do Git.")
    for key in ("decisions", "gaps_and_risks"):
        require_string_list_allow_empty(report, key)
    safety = require_mapping(report, "safety")
    for key in ("production_authorized", "real_send_enabled", "external_provider_called", "secrets_added"):
        if safety.get(key) is not False:
            raise SprintCycleError(f"A garantia de seguranca {key} deve ser false.")
    next_sprint = require_mapping(report, "next_sprint")
    for key in ("id", "title", "model", "reasoning"):
        require_text(next_sprint, key)


def validate_checkpoint_document(checkpoint: Mapping[str, Any]) -> None:
    if checkpoint.get("schema_version") != SCHEMA_VERSION:
        raise SprintCycleError("Versao do checkpoint nao suportada.")
    if checkpoint.get("status") not in {"completed", "blocked", "failed"}:
        raise SprintCycleError("Status do checkpoint invalido.")
    require_text(checkpoint, "project")
    require_commit(checkpoint, "initial_commit")
    require_commit(checkpoint, "final_commit")
    require_text(checkpoint, "branch")
    if not isinstance(checkpoint.get("working_tree_clean"), bool):
        raise SprintCycleError("working_tree_clean deve ser booleano.")
    require_text(checkpoint, "alembic_head")
    require_mapping(checkpoint, "tests")
    changes = require_mapping(checkpoint, "changes")
    for key in ("created", "modified", "deleted"):
        require_string_list_allow_empty(changes, key)
    for key in ("decisions", "gaps"):
        require_string_list_allow_empty(checkpoint, key)
    require_mapping(checkpoint, "next_sprint")
    safety = require_mapping(checkpoint, "safety")
    for key in (
        "production_authorized",
        "real_send_enabled",
        "external_provider_called",
        "secrets_added",
    ):
        if safety.get(key) is not False:
            raise SprintCycleError(f"A garantia de seguranca {key} deve ser false.")
    if checkpoint["status"] == "completed" and checkpoint["working_tree_clean"] is not True:
        raise SprintCycleError("Checkpoint completed exige working tree limpa.")


def require_string_list_allow_empty(parent: Mapping[str, Any], key: str) -> list[str]:
    value = parent.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise SprintCycleError(f"Campo deve ser lista de textos: {key}")
    return list(value)


def parse_pytest_summary(output: str, *, min_passed: int, max_skipped: int, label: str) -> dict[str, Any]:
    matches = list(PYTEST_SUMMARY_RE.finditer(output))
    if not matches:
        raise SprintCycleError(f"Nao foi possivel ler o resumo da suite {label}.")
    match = matches[-1]
    passed = int(match.group("passed"))
    skipped = int(match.group("skipped") or 0)
    if passed < min_passed:
        raise SprintCycleError(f"A suite {label} passou {passed} testes; minimo esperado {min_passed}.")
    if skipped > max_skipped:
        raise SprintCycleError(f"A suite {label} pulou {skipped} testes; maximo esperado {max_skipped}.")
    return {"passed": passed, "skipped": skipped}


def run_pytest_profiles(
    repo: Path,
    spec: Mapping[str, Any],
    evidence_dir: Path,
    *,
    skip_postgresql: bool = False,
) -> dict[str, Any]:
    validation = require_mapping(spec, "validation")
    normal = require_mapping(validation, "normal_tests")
    normal_env = os.environ.copy()
    normal_env.pop("DELIVERY_PREPARATION_POSTGRESQL_URL", None)
    normal_env.pop("REQUIRE_DELIVERY_PREPARATION_POSTGRESQL", None)
    normal_result = run_command(
        command_from_spec(repo, normal, "command"),
        cwd=repo,
        timeout_seconds=timeout_from_spec(spec, "tests"),
        environment=normal_env,
        log_path=evidence_dir / "pytest-normal.txt",
    )
    require_success(normal_result, "Suite normal")
    results: dict[str, Any] = {
        "normal": parse_pytest_summary(
            normal_result.output,
            min_passed=int(normal.get("min_passed", 1)),
            max_skipped=int(normal.get("max_skipped", 10_000)),
            label="normal",
        )
    }

    postgresql = require_mapping(validation, "postgresql_tests")
    required = postgresql.get("required") is True
    url_name = require_text(postgresql, "url_environment_variable")
    if skip_postgresql:
        results["postgresql"] = {"status": "not_run", "reason": "explicitly skipped"}
        return results
    if required and not os.environ.get(url_name):
        raise SprintCycleError(
            f"A suite PostgreSQL e obrigatoria e requer {url_name}; a credencial nao e lida nem persistida pelo ciclo."
        )
    if os.environ.get(url_name):
        postgres_env = os.environ.copy()
        postgres_env[require_text(postgresql, "required_environment_variable")] = "1"
        postgres_result = run_command(
            command_from_spec(repo, postgresql, "command"),
            cwd=repo,
            timeout_seconds=timeout_from_spec(spec, "postgresql_tests"),
            environment=postgres_env,
            log_path=evidence_dir / "pytest-postgresql.txt",
        )
        require_success(postgres_result, "Suite PostgreSQL")
        results["postgresql"] = parse_pytest_summary(
            postgres_result.output,
            min_passed=int(postgresql.get("min_passed", 1)),
            max_skipped=int(postgresql.get("max_skipped", 0)),
            label="PostgreSQL",
        )
    else:
        results["postgresql"] = {"status": "not_run", "reason": f"{url_name} ausente"}
    return results


def validate_alembic(
    repo: Path,
    spec: Mapping[str, Any],
    evidence_dir: Path,
    *,
    expected_head_override: str | None = None,
) -> dict[str, Any]:
    validation = require_mapping(spec, "validation")
    expected_head = expected_head_override or require_text(validation, "expected_final_alembic_head")
    allowed_indexes = set(require_string_list(validation, "allowed_alembic_check_indexes"))
    environment = os.environ.copy()
    database_path = evidence_dir / "alembic-validation.db"
    environment["DATABASE_URL"] = f"sqlite:///{database_path.resolve().as_posix()}"

    upgrade = run_command(
        command_from_spec(repo, validation, "alembic_upgrade_command"),
        cwd=repo,
        timeout_seconds=timeout_from_spec(spec, "alembic"),
        environment=environment,
        log_path=evidence_dir / "alembic-upgrade.txt",
    )
    require_success(upgrade, "Alembic upgrade isolado")
    current = run_command(
        command_from_spec(repo, validation, "alembic_current_command"),
        cwd=repo,
        timeout_seconds=timeout_from_spec(spec, "alembic"),
        environment=environment,
        log_path=evidence_dir / "alembic-current.txt",
    )
    current_text = require_success(current, "Alembic current isolado")
    heads = run_command(
        command_from_spec(repo, validation, "alembic_heads_command"),
        cwd=repo,
        timeout_seconds=timeout_from_spec(spec, "alembic"),
        environment=environment,
        log_path=evidence_dir / "alembic-heads.txt",
    )
    heads_text = require_success(heads, "Alembic heads")
    if expected_head not in current_text or expected_head not in heads_text:
        raise SprintCycleError(f"Alembic nao esta na head esperada {expected_head}.")
    if heads_text.count("(head)") != 1:
        raise SprintCycleError("Alembic deve possuir exatamente uma head.")

    check = run_command(
        command_from_spec(repo, validation, "alembic_check_command"),
        cwd=repo,
        timeout_seconds=timeout_from_spec(spec, "alembic"),
        environment=environment,
        log_path=evidence_dir / "alembic-check.txt",
    )
    drift_status: dict[str, Any]
    if check.returncode == 0:
        drift_status = {"status": "clean", "indexes": []}
    else:
        found_indexes = set(ALEMBIC_INDEX_RE.findall(check.output))
        unsafe_markers = ("add_column", "drop_column", "create_table", "drop_table", "ForeignKeyConstraint")
        if found_indexes != allowed_indexes or any(marker in check.output for marker in unsafe_markers):
            raise SprintCycleError("Alembic check encontrou drift alem dos indices historicos permitidos.")
        drift_status = {"status": "known_historical_index_drift", "indexes": sorted(found_indexes)}
    try:
        database_path.unlink()
    except FileNotFoundError:
        pass
    return {"current": expected_head, "head_count": 1, "check": drift_status}


def markdown_report(
    report: Mapping[str, Any],
    checkpoint: Mapping[str, Any],
) -> str:
    sprint = require_mapping(report, "sprint")
    changes = require_mapping(report, "changes")
    lines = [
        f"# Relatorio de conclusao — {require_text(sprint, 'title')}",
        "",
        f"Gerado em: `{checkpoint['generated_at']}`",
        "",
        "## Checkpoint",
        "",
        f"- Base: `{sprint['base_commit']}`",
        f"- Final: `{sprint['final_commit']}`",
        f"- Branch/upstream: `{checkpoint['git']['branch']}` / `{checkpoint['git']['upstream']}`",
        f"- Working tree: `clean`",
        "",
        "## Resumo",
        "",
        str(report["summary"]),
        "",
        "## Validacoes independentes",
        "",
        f"- Pytest normal: `{checkpoint['tests']['normal']}`",
        f"- Pytest PostgreSQL: `{checkpoint['tests']['postgresql']}`",
        f"- Alembic: `{checkpoint['alembic']}`",
        "",
        "## Arquivos",
        "",
    ]
    for label, key in (("Criados", "created"), ("Alterados", "modified"), ("Removidos", "deleted")):
        values = changes[key]
        lines.append(f"### {label}")
        lines.append("")
        lines.extend(f"- `{value}`" for value in values)
        if not values:
            lines.append("- Nenhum.")
        lines.append("")
    lines.extend(("## Decisoes", ""))
    lines.extend(f"- {item}" for item in report["decisions"] or ["Nenhuma decisao adicional."])
    lines.extend(("", "## Gaps e riscos", ""))
    lines.extend(f"- {item}" for item in report["gaps_and_risks"] or ["Nenhum gap adicional declarado."])
    lines.extend(
        (
            "",
            "## Limite de monitoramento",
            "",
            "Este relatorio prova apenas a execucao local concluida e as evidencias coletadas. "
            "Ele nao prova que uma conversa Codex permaneceu ativa, nao observa o VS Code depois que a tarefa termina "
            "e nao confirma o remoto sem um fetch/autenticacao separados.",
            "",
        )
    )
    return "\n".join(lines)


def build_checkpoint_archive(run_dir: Path, files: Sequence[Path], destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(delete=False, dir=destination.parent, suffix=".zip") as temporary:
        temporary_path = Path(temporary.name)
    try:
        with zipfile.ZipFile(temporary_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(files, key=lambda item: item.as_posix()):
                if path.is_file():
                    archive.write(path, path.relative_to(run_dir).as_posix())
        temporary_path.replace(destination)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def inspect_alembic_state(repo: Path, spec: Mapping[str, Any]) -> dict[str, Any]:
    validation = require_mapping(spec, "validation")
    current = run_command(
        command_from_spec(repo, validation, "alembic_current_command"),
        cwd=repo,
        timeout_seconds=timeout_from_spec(spec, "alembic"),
    )
    heads = run_command(
        command_from_spec(repo, validation, "alembic_heads_command"),
        cwd=repo,
        timeout_seconds=timeout_from_spec(spec, "alembic"),
    )
    return {
        "current": require_success(current, "Alembic current"),
        "heads": require_success(heads, "Alembic heads"),
        "head_count": heads.output.count("(head)"),
    }


def command_inspect(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    spec_path = args.spec.resolve()
    ensure_repository(repo)
    spec = load_json(spec_path)
    validate_spec(spec, spec_path, repo)
    state = read_git_state(repo)
    safety = require_mapping(spec, "safety")
    working_tree = classify_working_tree(
        state.status,
        require_string_list_allow_empty(safety, "allowed_bootstrap_paths"),
    )
    payload = {
        "schema_version": SCHEMA_VERSION,
        "git": state.__dict__,
        "working_tree": working_tree,
        "alembic": inspect_alembic_state(repo, spec),
        "production_send_enabled": os.environ.get(
            require_text(require_mapping(spec, "project"), "production_send_flag"), ""
        ).strip().lower()
        in {"1", "true", "yes", "on"},
        "remote_network_verified": False,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def command_validate(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    spec_path = args.spec.resolve()
    ensure_repository(repo)
    spec = load_json(spec_path)
    validate_spec(spec, spec_path, repo)
    state, working_tree = validate_repository_state(
        repo,
        spec,
        allow_bootstrap_dirty=args.bootstrap_working_tree,
        allow_sprint_dirty=args.sprint_working_tree,
    )
    ensure_safe_worktree(repo, spec, state)
    with tempfile.TemporaryDirectory(prefix="sprint-cycle-validation-") as directory:
        evidence_dir = Path(directory)
        tests = run_pytest_profiles(
            repo,
            spec,
            evidence_dir,
            skip_postgresql=args.skip_postgresql,
        )
        expected_head = None
        if args.bootstrap_working_tree:
            expected_head = require_text(require_mapping(spec, "checkpoint"), "starting_alembic_head")
        alembic = validate_alembic(
            repo,
            spec,
            evidence_dir,
            expected_head_override=expected_head,
        )
    payload = {
        "schema_version": SCHEMA_VERSION,
        "status": "passed",
        "git": state.__dict__,
        "working_tree": working_tree,
        "tests": tests,
        "alembic": alembic,
        "remote_network_verified": False,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def command_report(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    spec_path = args.spec.resolve()
    report_path = args.report.resolve()
    ensure_repository(repo)
    spec = load_json(spec_path)
    validate_spec(spec, spec_path, repo)
    state = ensure_clean_checkpoint(repo, spec, require_starting_commit=False)
    report = load_json(report_path)
    base_commit = require_commit(require_mapping(report, "sprint"), "base_commit")
    changes = changed_files(repo, base_commit, state.head)
    validate_report(repo, report, spec, state, changes)
    print(json.dumps({"schema_version": SCHEMA_VERSION, "status": "valid"}, sort_keys=True))
    return 0


def command_next_prompt_context(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    spec_path = args.spec.resolve()
    report_path = args.report.resolve()
    ensure_repository(repo)
    spec = load_json(spec_path)
    validate_spec(spec, spec_path, repo)
    state = ensure_clean_checkpoint(repo, spec, require_starting_commit=False)
    report = load_json(report_path)
    base_commit = require_commit(require_mapping(report, "sprint"), "base_commit")
    changes = changed_files(repo, base_commit, state.head)
    validate_report(repo, report, spec, state, changes)
    context = {
        "schema_version": SCHEMA_VERSION,
        "project": require_text(require_mapping(spec, "project"), "name"),
        "completed_sprint": report["sprint"],
        "next_sprint": report["next_sprint"],
        "summary": report["summary"],
        "gaps_and_risks": report["gaps_and_risks"],
        "git": {
            "branch": state.branch,
            "head": state.head,
            "upstream": state.upstream,
            "upstream_tracking_head": state.upstream_head,
            "working_tree": "clean",
            "remote_network_verified": False,
        },
        "alembic": inspect_alembic_state(repo, spec),
        "canonical_documents": document_digests(repo, require_string_list(spec, "canonical_documents")),
        "limitations": [
            "This context does not approve architecture.",
            "This context does not execute the next sprint.",
            "No network fetch was performed.",
        ],
    }
    serialized = json.dumps(context, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output:
        atomic_write_text(args.output.resolve(), serialized)
        print(args.output.resolve())
    else:
        print(serialized, end="")
    return 0


def command_prepare(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    spec_path = args.spec.resolve()
    ensure_repository(repo)
    spec = load_json(spec_path)
    validate_spec(spec, spec_path, repo)
    state = ensure_clean_checkpoint(repo, spec, require_starting_commit=True)
    sprint_id = require_text(require_mapping(spec, "sprint"), "id")
    run_dir = repo / ".sprint-cycle" / sprint_id
    if run_dir.exists() and any(run_dir.iterdir()) and not args.force:
        raise SprintCycleError(f"Run local ja existe em {run_dir}; use --force somente apos revisar o conteudo.")
    run_dir.mkdir(parents=True, exist_ok=True)
    prompt = render_prompt(repo, spec, base_commit=state.head)
    atomic_write_text(run_dir / "prompt.md", prompt)
    atomic_write_json(run_dir / "completion-report.json", report_template(spec, state.head))
    preflight = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": utc_now(),
        "git": state.__dict__,
        "canonical_documents": document_digests(repo, require_string_list(spec, "canonical_documents")),
        "limitations": [
            "origin tracking ref is checked locally; no git fetch is performed",
            "the process does not monitor or wake a Codex conversation",
            "the prompt must be executed in an interactive, user-visible Codex task",
        ],
    }
    atomic_write_json(run_dir / "preflight.json", preflight)
    print(run_dir)
    return 0


def command_render_prompt(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    spec_path = args.spec.resolve()
    ensure_repository(repo)
    spec = load_json(spec_path)
    validate_spec(spec, spec_path, repo)
    checkpoint = require_mapping(spec, "checkpoint")
    prompt = render_prompt(repo, spec, base_commit=require_commit(checkpoint, "starting_commit"))
    destination = args.output.resolve() if args.output else repo / ".sprint-cycle" / "rendered-prompt.md"
    atomic_write_text(destination, prompt)
    print(destination)
    return 0


def command_finalize(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    spec_path = args.spec.resolve()
    report_path = args.report.resolve()
    ensure_repository(repo)
    spec = load_json(spec_path)
    validate_spec(spec, spec_path, repo)
    state = ensure_clean_checkpoint(repo, spec, require_starting_commit=False)
    report = load_json(report_path)
    report_sprint = require_mapping(report, "sprint")
    base_commit = require_commit(report_sprint, "base_commit")
    validate_effective_base(repo, spec, base_commit)
    if git(repo, "merge-base", "--is-ancestor", base_commit, state.head).returncode != 0:
        raise SprintCycleError("O commit final nao descende da base efetiva da sprint.")
    if state.head == base_commit:
        raise SprintCycleError("A sprint nao produziu um commit final diferente da base efetiva.")
    changes = changed_files(repo, base_commit, state.head)
    secrets = scan_changed_files_for_secrets(repo, changes)
    if secrets:
        raise SprintCycleError("Possiveis secrets detectados (valores ocultos): " + ", ".join(secrets))
    validate_report(repo, report, spec, state, changes)

    sprint_id = require_text(require_mapping(spec, "sprint"), "id")
    run_dir = repo / ".sprint-cycle" / sprint_id
    evidence_dir = run_dir / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    tests = run_pytest_profiles(repo, spec, evidence_dir)
    alembic = validate_alembic(repo, spec, evidence_dir)
    canonical = document_digests(repo, require_string_list(spec, "canonical_documents"))
    checkpoint = {
        "schema_version": SCHEMA_VERSION,
        "project": require_text(require_mapping(spec, "project"), "name"),
        "status": "completed",
        "initial_commit": base_commit,
        "final_commit": state.head,
        "branch": state.branch,
        "working_tree_clean": True,
        "alembic_head": alembic["current"],
        "generated_at": utc_now(),
        "sprint": report["sprint"],
        "git": {
            "branch": state.branch,
            "head": state.head,
            "upstream": state.upstream,
            "upstream_tracking_head": state.upstream_head,
            "working_tree": "clean",
            "remote_network_verified": False,
        },
        "changes": changes,
        "decisions": report["decisions"],
        "gaps": report["gaps_and_risks"],
        "next_sprint": report["next_sprint"],
        "tests": tests,
        "alembic": alembic,
        "safety": {
            "production_authorized": False,
            "real_send_enabled": False,
            "external_provider_called": False,
            "secrets_added": False,
            "secret_scan": "passed",
            "production_send_flag": "disabled",
            "external_provider_evidence": "declarative_only",
        },
        "canonical_documents": canonical,
        "limitations": [
            "No network fetch was performed; upstream equality is against the local tracking ref.",
            "No background process can observe or wake the Codex conversation after this command exits.",
            "Provider/production absence is partly declarative and must remain covered by code review and tests.",
        ],
    }
    validate_checkpoint_document(checkpoint)
    atomic_write_json(run_dir / "checkpoint.json", checkpoint)
    atomic_write_json(run_dir / "completion-report.final.json", report)
    atomic_write_text(run_dir / "completion-report.md", markdown_report(report, checkpoint))
    prompt_path = run_dir / "prompt.md"
    if not prompt_path.exists():
        atomic_write_text(prompt_path, render_prompt(repo, spec, base_commit=base_commit))
    archive_path = run_dir / f"{sprint_id}-{state.head[:12]}-checkpoint.zip"
    files = [
        run_dir / "checkpoint.json",
        run_dir / "completion-report.final.json",
        run_dir / "completion-report.md",
        prompt_path,
        *evidence_dir.glob("*.txt"),
    ]
    build_checkpoint_archive(run_dir, files, archive_path)
    print(archive_path)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ciclo local, fail-closed e auditavel para sprints Codex."
    )
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Raiz do repositorio.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect = subparsers.add_parser("inspect", help="Coleta Git e Alembic sem modificar o repositorio.")
    inspect.add_argument("--spec", required=True, type=Path)
    inspect.set_defaults(handler=command_inspect)

    validate = subparsers.add_parser("validate", help="Executa gates sem commit ou push.")
    validate.add_argument("--spec", required=True, type=Path)
    validate.add_argument(
        "--bootstrap-working-tree",
        action="store_true",
        help="Aceita apenas dirty paths da allowlist de bootstrap e usa a head Alembic inicial.",
    )
    validate.add_argument(
        "--skip-postgresql",
        action="store_true",
        help="Pula PostgreSQL explicitamente; checkpoint/finalize nunca usam esta opcao.",
    )
    validate.add_argument(
        "--sprint-working-tree",
        action="store_true",
        help="Aceita apenas dirty paths da allowlist da sprint; nao faz commit nem push.",
    )
    validate.set_defaults(handler=command_validate)

    prepare = subparsers.add_parser("prepare", help="Valida o checkpoint e prepara prompt/report local.")
    prepare.add_argument("--spec", required=True, type=Path)
    prepare.add_argument("--force", action="store_true")
    prepare.set_defaults(handler=command_prepare)

    render = subparsers.add_parser("render-prompt", help="Renderiza um prompt sem executar a sprint.")
    render.add_argument("--spec", required=True, type=Path)
    render.add_argument("--output", type=Path)
    render.set_defaults(handler=command_render_prompt)

    report = subparsers.add_parser("report", help="Valida o completion report contra o Git.")
    report.add_argument("--spec", required=True, type=Path)
    report.add_argument("--report", required=True, type=Path)
    report.set_defaults(handler=command_report)

    checkpoint = subparsers.add_parser(
        "checkpoint", help="Valida Git/tests/Alembic e empacota o checkpoint."
    )
    checkpoint.add_argument("--spec", required=True, type=Path)
    checkpoint.add_argument("--report", required=True, type=Path)
    checkpoint.set_defaults(handler=command_finalize)

    next_context = subparsers.add_parser(
        "next-prompt-context", help="Prepara contexto; nao gera nem executa codigo de dominio."
    )
    next_context.add_argument("--spec", required=True, type=Path)
    next_context.add_argument("--report", required=True, type=Path)
    next_context.add_argument("--output", type=Path)
    next_context.set_defaults(handler=command_next_prompt_context)

    finalize = subparsers.add_parser(
        "finalize", help="Alias compativel de checkpoint; nao faz commit nem push."
    )
    finalize.add_argument("--spec", required=True, type=Path)
    finalize.add_argument("--report", required=True, type=Path)
    finalize.set_defaults(handler=command_finalize)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args))
    except SprintCycleError as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
