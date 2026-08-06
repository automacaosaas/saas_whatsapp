import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = PROJECT_ROOT / "scripts" / "sprint_cycle.py"
MODULE_SPEC = importlib.util.spec_from_file_location("sprint_cycle", SCRIPT_PATH)
assert MODULE_SPEC is not None and MODULE_SPEC.loader is not None
sprint_cycle = importlib.util.module_from_spec(MODULE_SPEC)
sys.modules[MODULE_SPEC.name] = sprint_cycle
MODULE_SPEC.loader.exec_module(sprint_cycle)


def run_git(repo: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments],
        cwd=repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stdout
    return result.stdout.strip()


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


@pytest.fixture
def git_project(tmp_path: Path):
    repo = tmp_path / "repo"
    remote = tmp_path / "remote.git"
    repo.mkdir()
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, stdout=subprocess.DEVNULL)
    run_git(repo, "init", "-b", "main")
    run_git(repo, "config", "user.email", "sprint-cycle@example.invalid")
    run_git(repo, "config", "user.name", "Sprint Cycle Test")
    write(repo / ".gitignore", ".sprint-cycle/\n")
    write(repo / "docs" / "canonical.md", "# Canonical\n")
    write(repo / "docs" / "prompt.md", "Sprint {{SPRINT_ID}} at {{BASE_COMMIT}} using {{MODEL}}/{{REASONING}}.\n")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "Initial checkpoint")
    run_git(repo, "remote", "add", "origin", str(remote))
    run_git(repo, "push", "-u", "origin", "main")
    starting_commit = run_git(repo, "rev-parse", "HEAD")

    spec_path = tmp_path / "specs" / "domain-test.json"
    spec = {
        "schema_version": 1,
        "project": {
            "name": "test",
            "branch": "main",
            "remote": "origin",
            "production_send_flag": "SPRINT_CYCLE_TEST_REAL_SEND",
        },
        "sprint": {
            "id": "domain-test",
            "title": "Domain Test",
            "model": "Test Model",
            "reasoning": "High",
            "prompt_template": "docs/prompt.md",
        },
        "checkpoint": {
            "starting_commit": starting_commit,
            "starting_alembic_head": "0001_test",
            "normal_test_baseline": "1 passed",
            "postgresql_test_baseline": "1 passed, 0 skipped",
        },
        "canonical_documents": ["docs/canonical.md"],
        "validation": {
            "expected_final_alembic_head": "0002_test",
            "normal_tests": {"command": ["{python}", "-m", "pytest", "-q"]},
            "postgresql_tests": {
                "command": ["{python}", "-m", "pytest", "-q"],
                "required": True,
                "url_environment_variable": "TEST_POSTGRESQL_URL",
                "required_environment_variable": "TEST_POSTGRESQL_REQUIRED",
            },
            "alembic_upgrade_command": ["{python}", "-m", "alembic", "upgrade", "head"],
            "alembic_current_command": ["{python}", "-m", "alembic", "current"],
            "alembic_heads_command": ["{python}", "-m", "alembic", "heads"],
            "alembic_check_command": ["{python}", "-m", "alembic", "check"],
            "allowed_alembic_check_indexes": ["ix_legacy_id"],
        },
        "safety": {
            "banned_tracked_path_patterns": [".env", ".env.*", "*.db", "*.sqlite3", "*.log"],
            "allowed_tracked_paths": [".env.example"],
            "allowed_bootstrap_paths": ["scripts/sprint_cycle.py", "docs/sprint_automation/**"],
            "allowed_sprint_paths": ["app/allowed.py", "docs/domain/**"],
        },
    }
    write(spec_path, json.dumps(spec))
    return repo, spec_path, spec


def test_prepare_creates_local_prompt_report_and_preflight_without_dirtying_git(git_project):
    repo, spec_path, _spec = git_project

    exit_code = sprint_cycle.main(["--repo", str(repo), "prepare", "--spec", str(spec_path)])

    assert exit_code == 0
    run_dir = repo / ".sprint-cycle" / "domain-test"
    assert "Initial checkpoint" not in (run_dir / "prompt.md").read_text(encoding="utf-8")
    assert run_git(repo, "status", "--porcelain=v1") == ""
    report = json.loads((run_dir / "completion-report.json").read_text(encoding="utf-8"))
    assert report["sprint"]["base_commit"] == run_git(repo, "rev-parse", "HEAD")
    preflight = json.loads((run_dir / "preflight.json").read_text(encoding="utf-8"))
    assert preflight["git"]["upstream"] == "origin/main"
    assert len(preflight["canonical_documents"][0]["sha256"]) == 64


def test_prepare_fails_closed_on_dirty_worktree(git_project, capsys):
    repo, spec_path, _spec = git_project
    write(repo / "unexpected.txt", "dirty\n")

    exit_code = sprint_cycle.main(["--repo", str(repo), "prepare", "--spec", str(spec_path)])

    assert exit_code == 2
    assert "working tree" in capsys.readouterr().err.lower()


def test_bootstrap_descendant_accepts_only_allowlisted_paths(git_project):
    repo, _spec_path, spec = git_project
    write(repo / "scripts" / "sprint_cycle.py", "# bootstrap\n")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "Add sprint automation")
    run_git(repo, "push")
    allowed_head = run_git(repo, "rev-parse", "HEAD")

    sprint_cycle.validate_effective_base(repo, spec, allowed_head)

    write(repo / "docs" / "sprint_automation" / "sprints" / "next.json", "{}\n")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "Add nested sprint automation spec")
    nested_allowed_head = run_git(repo, "rev-parse", "HEAD")
    sprint_cycle.validate_effective_base(repo, spec, nested_allowed_head)

    write(repo / "app" / "domain.py", "changed = True\n")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "Unexpected domain change")
    rejected_head = run_git(repo, "rev-parse", "HEAD")
    with pytest.raises(sprint_cycle.SprintCycleError, match="fora do bootstrap"):
        sprint_cycle.validate_effective_base(repo, spec, rejected_head)


def test_changed_file_secret_scan_redacts_values(tmp_path: Path):
    repo = tmp_path
    secret_value = "super-secret-material-123"
    assignment_name = "api_" + "key"
    write(repo / "config.py", f'{assignment_name} = "{secret_value}"\n')

    findings = sprint_cycle.scan_changed_files_for_secrets(
        repo, {"created": ["config.py"], "modified": [], "deleted": []}
    )

    assert findings == ["config.py:1:possible-secret-assignment"]
    assert secret_value not in repr(findings)


@pytest.mark.parametrize(
    ("output", "minimum", "max_skipped", "expected"),
    (
        ("1825 passed, 80 skipped in 3.2s", 1825, 80, {"passed": 1825, "skipped": 80}),
        ("1905 passed in 4.2s", 1905, 0, {"passed": 1905, "skipped": 0}),
    ),
)
def test_parse_pytest_summary(output, minimum, max_skipped, expected):
    assert sprint_cycle.parse_pytest_summary(
        output,
        min_passed=minimum,
        max_skipped=max_skipped,
        label="test",
    ) == expected


def test_report_rejects_file_list_that_diverges_from_git(git_project):
    repo, _spec_path, spec = git_project
    state = sprint_cycle.read_git_state(repo)
    report = sprint_cycle.report_template(spec, state.head)
    report["sprint"]["final_commit"] = state.head
    report["summary"] = "Concluido"
    report["next_sprint"] = {
        "id": "domain-next",
        "title": "Domain Next",
        "model": "Test Model",
        "reasoning": "High",
    }
    report["changes"]["modified"] = ["wrong.py"]

    with pytest.raises(sprint_cycle.SprintCycleError, match="diverge do Git"):
        sprint_cycle.validate_report(
            repo,
            report,
            spec,
            state,
            {"created": [], "modified": [], "deleted": []},
        )


def test_checkpoint_archive_contains_only_explicit_files(tmp_path: Path):
    run_dir = tmp_path / "run"
    write(run_dir / "checkpoint.json", "{}\n")
    write(run_dir / "secret.patch", "must not be archived\n")
    archive = run_dir / "checkpoint.zip"

    sprint_cycle.build_checkpoint_archive(run_dir, [run_dir / "checkpoint.json"], archive)

    import zipfile

    with zipfile.ZipFile(archive) as package:
        assert package.namelist() == ["checkpoint.json"]


def test_working_tree_classification_handles_clean_and_cross_platform_paths():
    assert sprint_cycle.classify_working_tree("", ["scripts/**"])["clean"] is True

    result = sprint_cycle.classify_working_tree(
        "?? scripts\\sprint_cycle.py\n M docs/SPRINT_CYCLE_AUTOMATION.md\n?? app/domain.py\n",
        ["scripts/**", "docs/SPRINT_CYCLE_AUTOMATION.md"],
    )

    assert result["paths"] == [
        "app/domain.py",
        "docs/SPRINT_CYCLE_AUTOMATION.md",
        "scripts/sprint_cycle.py",
    ]
    assert result["out_of_scope"] == ["app/domain.py"]
    assert result["clean"] is False


def test_read_git_state_preserves_first_porcelain_status_prefix(git_project):
    repo, _spec_path, _spec = git_project
    write(repo / ".gitignore", ".sprint-cycle/\nnew-entry/\n")

    state = sprint_cycle.read_git_state(repo)

    assert state.status.startswith(" M .gitignore")
    assert sprint_cycle.paths_from_porcelain(state.status) == [".gitignore"]


@pytest.mark.parametrize("path", [".env", "app.db", "runtime.log", "cache.sqlite3"])
def test_sensitive_dirty_paths_fail_closed(git_project, path):
    repo, _spec_path, spec = git_project
    state = sprint_cycle.GitState(
        branch="main",
        head=run_git(repo, "rev-parse", "HEAD"),
        upstream="origin/main",
        upstream_head=run_git(repo, "rev-parse", "HEAD"),
        status=f"A  {path}",
    )

    with pytest.raises(sprint_cycle.SprintCycleError, match="sensiveis|proibidos"):
        sprint_cycle.ensure_safe_worktree(repo, spec, state)


def test_wrong_branch_is_rejected(git_project):
    repo, _spec_path, spec = git_project
    run_git(repo, "branch", "-m", "unexpected")

    with pytest.raises(sprint_cycle.SprintCycleError, match="Branch inesperada"):
        sprint_cycle.validate_repository_state(repo, spec, allow_bootstrap_dirty=False)


def test_upstream_head_divergence_is_rejected(git_project):
    repo, _spec_path, spec = git_project
    write(repo / "docs" / "local.md", "local only\n")
    run_git(repo, "add", "docs/local.md")
    run_git(repo, "commit", "-m", "Local commit")

    with pytest.raises(sprint_cycle.SprintCycleError, match="diverge"):
        sprint_cycle.validate_repository_state(repo, spec, allow_bootstrap_dirty=False)


def test_bootstrap_dirty_mode_rejects_unknown_file(git_project):
    repo, _spec_path, spec = git_project
    write(repo / "app" / "domain.py", "unsafe = True\n")

    with pytest.raises(sprint_cycle.SprintCycleError, match="fora do escopo"):
        sprint_cycle.validate_repository_state(repo, spec, allow_bootstrap_dirty=True)


def test_sprint_dirty_mode_accepts_only_declared_scope(git_project):
    repo, _spec_path, spec = git_project
    write(repo / "app" / "allowed.py", "planned = True\n")

    _state, working_tree = sprint_cycle.validate_repository_state(
        repo,
        spec,
        allow_bootstrap_dirty=False,
        allow_sprint_dirty=True,
    )

    assert working_tree["scope_allowed"] is True


def test_run_command_timeout_is_failure(tmp_path: Path, monkeypatch):
    def timeout(*_args, **_kwargs):
        raise subprocess.TimeoutExpired(cmd=["git", "status"], timeout=1)

    monkeypatch.setattr(sprint_cycle.subprocess, "run", timeout)

    with pytest.raises(sprint_cycle.SprintCycleError, match="timeout"):
        sprint_cycle.run_command(["git", "status"], cwd=tmp_path, timeout_seconds=1)


def test_command_failure_never_becomes_success(tmp_path: Path):
    result = sprint_cycle.run_command(
        [sys.executable, "-c", "raise SystemExit(7)"],
        cwd=tmp_path,
        timeout_seconds=10,
    )

    assert result.returncode == 7
    with pytest.raises(sprint_cycle.SprintCycleError, match="codigo 7"):
        sprint_cycle.require_success(result, "command")


def test_arbitrary_commands_are_rejected():
    with pytest.raises(sprint_cycle.SprintCycleError, match="nao permitido"):
        sprint_cycle.validate_command_template(["powershell", "-Command", "whoami"], "normal_tests")
    with pytest.raises(sprint_cycle.SprintCycleError, match="Somente pytest"):
        sprint_cycle.validate_command_template(["{python}", "-m", "http.server"], "normal_tests")


def test_multiple_alembic_heads_fail_closed(git_project, tmp_path: Path, monkeypatch):
    repo, _spec_path, spec = git_project

    def fake_run(arguments, **_kwargs):
        command = tuple(arguments)
        if command[-1] == "current":
            return sprint_cycle.CommandResult(command, 0, "0002_test (head)\n")
        if command[-1] == "heads":
            return sprint_cycle.CommandResult(command, 0, "0002_test (head)\nother (head)\n")
        return sprint_cycle.CommandResult(command, 0, "")

    monkeypatch.setattr(sprint_cycle, "run_command", fake_run)

    with pytest.raises(sprint_cycle.SprintCycleError, match="exatamente uma head"):
        sprint_cycle.validate_alembic(repo, spec, tmp_path)


def test_pytest_failure_is_not_parsed_as_success(git_project, tmp_path: Path, monkeypatch):
    repo, _spec_path, spec = git_project

    def failed(arguments, **_kwargs):
        return sprint_cycle.CommandResult(tuple(arguments), 1, "1 failed in 0.1s")

    monkeypatch.setattr(sprint_cycle, "run_command", failed)

    with pytest.raises(sprint_cycle.SprintCycleError, match="Suite normal"):
        sprint_cycle.run_pytest_profiles(repo, spec, tmp_path, skip_postgresql=True)


def test_output_sanitization_redacts_credentials():
    output = "pass" + "word=real-value postgresql" + "://user:pass@localhost/db"

    sanitized = sprint_cycle.sanitize_output(output)

    assert "real-value" not in sanitized
    assert "user:pass" not in sanitized
    assert "[REDACTED]" in sanitized


def valid_checkpoint(commit: str) -> dict:
    return {
        "schema_version": 1,
        "project": "saas_whatsapp",
        "status": "completed",
        "initial_commit": commit,
        "final_commit": commit,
        "branch": "main",
        "working_tree_clean": True,
        "alembic_head": "0016_test",
        "tests": {"normal": {"passed": 1, "skipped": 0}},
        "changes": {"created": [], "modified": [], "deleted": []},
        "decisions": [],
        "gaps": [],
        "next_sprint": {"id": "next"},
        "safety": {
            "production_authorized": False,
            "real_send_enabled": False,
            "external_provider_called": False,
            "secrets_added": False,
        },
    }


def test_checkpoint_validation_accepts_complete_document(git_project):
    repo, _spec_path, _spec = git_project
    checkpoint = valid_checkpoint(run_git(repo, "rev-parse", "HEAD"))

    sprint_cycle.validate_checkpoint_document(checkpoint)


@pytest.mark.parametrize("missing", ["project", "tests", "next_sprint", "safety"])
def test_checkpoint_validation_rejects_incomplete_document(git_project, missing):
    repo, _spec_path, _spec = git_project
    checkpoint = valid_checkpoint(run_git(repo, "rev-parse", "HEAD"))
    checkpoint.pop(missing)

    with pytest.raises(sprint_cycle.SprintCycleError):
        sprint_cycle.validate_checkpoint_document(checkpoint)


def test_checkpoint_completed_requires_clean_tree(git_project):
    repo, _spec_path, _spec = git_project
    checkpoint = valid_checkpoint(run_git(repo, "rev-parse", "HEAD"))
    checkpoint["working_tree_clean"] = False

    with pytest.raises(sprint_cycle.SprintCycleError, match="working tree limpa"):
        sprint_cycle.validate_checkpoint_document(checkpoint)


def test_atomic_json_serialization_is_deterministic(tmp_path: Path):
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    value = {"z": 1, "a": ["ç", "b"]}

    sprint_cycle.atomic_write_json(first, value)
    sprint_cycle.atomic_write_json(second, value)

    assert first.read_bytes() == second.read_bytes()
    assert first.read_bytes().endswith(b"\n")


def test_cli_exposes_limited_operations(capsys):
    with pytest.raises(SystemExit) as exit_info:
        sprint_cycle.build_parser().parse_args(["--help"])

    output = capsys.readouterr().out
    assert exit_info.value.code == 0
    for operation in ("inspect", "validate", "checkpoint", "report", "next-prompt-context"):
        assert operation in output


def test_script_contains_no_hidden_destructive_or_git_publish_commands():
    source = SCRIPT_PATH.read_text(encoding="utf-8")
    banned = (
        "reset --hard",
        "clean -fd",
        "checkout -- .",
        "restore .",
        "push --force",
        'git(repo, "commit"',
        'git(repo, "push"',
        'git(repo, "fetch"',
        "shell=True",
    )

    assert not [value for value in banned if value in source]
