"""A imagem Docker (K10): a etapa de testes tem o que a suíte lê, e nada de segredo, banco ou arquivo de dono vai junto.

O .dockerignore segue as regras do Docker (moby/patternmatcher), não as do git: "*.db" só pega na raiz, "**/*.db"
pega em qualquer pasta, e uma pasta ignorada leva junto tudo o que tem dentro. Os testes aplicam essas regras sobre os
nomes dos arquivos do repositório (nenhum é aberto, só o Dockerfile e o .dockerignore) e conferem o que iria para o
build. Rodam também dentro da própria imagem de testes, onde só existe o que o .dockerignore deixou passar.
"""

import os
import posixpath
import re
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Pattern:
    exclusion: bool
    cleaned: str
    kind: str  # exact, prefix, suffix ou regexp, como no Docker
    regexp: re.Pattern[str] | None


def read_patterns(text: str) -> list[str]:
    """Como o Docker lê o .dockerignore: comentário só com # no começo da linha, espaços e / inicial saem."""
    patterns = []
    for number, line in enumerate(text.splitlines()):
        if number == 0:
            line = line.removeprefix("﻿")
        if line.startswith("#"):
            continue
        line = line.strip()
        if not line:
            continue
        invert = line.startswith("!")
        if invert:
            line = line[1:].strip()
        if line:
            line = posixpath.normpath(line)
            if len(line) > 1 and line.startswith("/"):
                line = line[1:]
        patterns.append(f"!{line}" if invert else line)
    return patterns


def compile_patterns(patterns: list[str]) -> list[Pattern]:
    """O mesmo algoritmo do moby/patternmatcher: cada padrão vira texto exato, prefixo, sufixo ou expressão regular."""
    compiled = []
    for raw in patterns:
        exclusion = raw.startswith("!")
        cleaned = raw[1:] if exclusion else raw
        regex, kind, index, first = "^", "exact", 0, True
        while index < len(cleaned):
            char = cleaned[index]
            index += 1
            if char == "*":
                if index < len(cleaned) and cleaned[index] == "*":
                    index += 1
                    if index < len(cleaned) and cleaned[index] == "/":
                        index += 1
                    if index >= len(cleaned):
                        if kind == "exact":
                            kind = "prefix"
                        else:
                            regex, kind = regex + ".*", "regexp"
                    else:
                        regex, kind = regex + "(.*/)?", "regexp"
                    if first:
                        kind = "suffix"
                else:
                    regex, kind = regex + "[^/]*", "regexp"
            elif char == "?":
                regex, kind = regex + "[^/]", "regexp"
            elif char in ".+()|{}$":
                regex += "\\" + char
            elif char == "\\":
                if index < len(cleaned):
                    regex, kind = regex + "\\" + cleaned[index], "regexp"
                    index += 1
                else:
                    regex += "\\\\"
            elif char in "[]":
                regex, kind = regex + char, "regexp"
            else:
                regex += char
            first = False
        compiled.append(Pattern(exclusion, cleaned, kind, re.compile(regex + "$") if kind == "regexp" else None))
    return compiled


def _matches(pattern: Pattern, path: str) -> bool:
    if pattern.kind == "exact":
        return path == pattern.cleaned
    if pattern.kind == "prefix":
        return path.startswith(pattern.cleaned[:-2])
    if pattern.kind == "suffix":
        suffix = pattern.cleaned[2:]
        return path.endswith(suffix) or (suffix.startswith("/") and path == suffix[1:])
    return bool(pattern.regexp.match(path))


def excluded(patterns: list[Pattern], path: str) -> bool:
    """MatchesOrParentMatches do Docker: o padrão vale para o arquivo ou para qualquer pasta acima dele, em ordem."""
    matched = False
    parent = posixpath.dirname(path) or "."
    parents = parent.split("/")
    for pattern in patterns:
        if pattern.exclusion != matched:
            continue
        hit = _matches(pattern, path)
        if not hit and parent != ".":
            hit = any(_matches(pattern, "/".join(parents[: depth + 1])) for depth in range(len(parents)))
        if hit:
            matched = not pattern.exclusion
    return matched


def dockerignore() -> list[Pattern]:
    return compile_patterns(read_patterns((ROOT / ".dockerignore").read_text(encoding="utf-8")))


def context_files(patterns: list[Pattern]) -> list[str]:
    """Os arquivos que iriam para o build (só os nomes). Uma pasta ignorada não é percorrida: nenhuma exceção (!) do
    .dockerignore está dentro de uma pasta, então nada lá dentro voltaria."""
    assert all("/" not in p.cleaned and p.kind == "exact" for p in patterns if p.exclusion)
    found = []
    for folder, dirs, files in os.walk(ROOT):
        relative = Path(folder).relative_to(ROOT).as_posix()
        prefix = "" if relative == "." else f"{relative}/"
        dirs[:] = [d for d in dirs if not excluded(patterns, prefix + d)]
        found.extend(prefix + name for name in files if not excluded(patterns, prefix + name))
    return found


# Nomes de segredo, banco ou arquivo de dono: nenhum pode ir para o build, em pasta nenhuma.
SECRET_LIKE = re.compile(r"(^|/)(\.env(\..*)?|[^/]*\.(db|sqlite3?|pem|key)|[^/]*\.db-[^/]*)$|^data/")


@pytest.mark.parametrize(
    ("patterns", "path", "expected"),
    [
        (["*.db"], "app.db", True),
        (["*.db"], "app/tests/x.db", False),  # sem **, só na raiz
        (["**/*.db"], "app/tests/x.db", True),
        (["data"], "data/files/7/documents/a.pdf", True),  # a pasta leva o que tem dentro
        (["/data/"], "data/files/a.pdf", True),
        (["web/dist"], "web/src/dist.ts", False),
        (["**/.env.*", "!.env.example"], ".env.local", True),
        (["**/.env.*", "!.env.example"], "web/.env.production", True),
        (["**/.env.*", "!.env.example"], ".env.example", False),
        (["**/.env"], ".env", True),
        (["evals/*/demo"], "evals/owner_chat/demo/results.jsonl", True),
        (["evals/*/demo"], "evals/owner_chat/cases.json", False),
    ],
)
def test_the_rules_follow_docker_semantics(patterns, path, expected) -> None:
    assert excluded(compile_patterns(read_patterns("\n".join(patterns))), path) is expected


@pytest.mark.parametrize(
    "path",
    [
        ".env",
        ".env.local",
        ".env.production",
        "web/.env",
        "web/.env.local",
        "app/.env",
        "app.db",
        "app.legacy.backup.db",
        "app.db-wal",
        "app/tests/guard.db",
        "evals/x.sqlite3",
        "data/files/7/documents/nota.pdf",
        ".git/config",
        ".venv/pyvenv.cfg",
        "web/node_modules/react/package.json",
        ".claude/settings.local.json",
        "web/e2e/reports/lighthouse/report.html",
        "evals/owner_chat/demo/results.jsonl",
        "evals/owner_chat/report.html",
        "certs/servidor.key",
        "logs/app.log",
    ],
)
def test_secrets_databases_and_owner_files_stay_out_of_the_build(path) -> None:
    assert excluded(dockerignore(), path), path


def test_no_file_that_would_enter_the_build_looks_like_a_secret_or_a_database() -> None:
    """Os arquivos de verdade do repositório (na máquina do desenvolvedor há .env.local e app.db na raiz)."""
    leaking = [path for path in context_files(dockerignore()) if SECRET_LIKE.search(path) and path != ".env.example"]
    assert leaking == []


@pytest.mark.parametrize(
    "path",
    [
        "pytest.ini",
        "Dockerfile",
        "docker-compose.yml",
        ".env.example",
        ".gitignore",
        "alembic.ini",
        "alembic/env.py",
        "app/main.py",
        "app/core/common_passwords.txt",
        "evals/__init__.py",
        "evals/harness/runner.py",
        "scripts/run_evals.py",
        "scripts/sprint_cycle.py",
        "scripts/cost_report.py",
        "web/src/lib/suggestions.ts",
        "web/package-lock.json",
        "web/tsconfig.e2e.json",
    ],
)
def test_every_file_the_suite_and_the_build_read_enters_the_build(path) -> None:
    """A suíte lê esses arquivos além de app/: têm de ir para a imagem."""
    assert (ROOT / path).is_file(), path
    assert not excluded(dockerignore(), path), path


def test_the_panel_build_keeps_its_typescript_sources() -> None:
    """O build do painel (tsc -b) checa os tipos de web/src e do e2e: nenhum .ts ou .tsx dele pode ficar de fora."""
    patterns = dockerignore()
    sources = [
        path.relative_to(ROOT).as_posix()
        for folder in ("web/src", "web/e2e")
        for path in (ROOT / folder).rglob("*.ts*")
        if path.suffix in (".ts", ".tsx") and "reports" not in path.relative_to(ROOT / folder).parts
    ]
    assert sources and [path for path in sources if excluded(patterns, path)] == []


def stages() -> list[tuple[str, str, list[str]]]:
    """As etapas do Dockerfile: (nome, imagem de origem, instruções)."""
    found: list[tuple[str, str, list[str]]] = []
    for line in Path(ROOT / "Dockerfile").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        start = re.match(r"FROM\s+(\S+)(?:\s+AS\s+(\S+))?$", line, re.IGNORECASE)
        if start:
            found.append((start[2] or "", start[1], []))
        elif found:
            found[-1][2].append(line)
    return found


def test_the_default_image_is_the_app_and_the_tests_have_their_own_stage() -> None:
    by_name = {name: (origin, body) for name, origin, body in stages()}
    last_name, _, last_body = stages()[-1]
    # docker build . e o docker compose usam a última etapa: tem de ser a do app, sem root.
    assert last_name == "app" and any("uvicorn app.main:app" in line for line in last_body)
    assert "USER mira" in last_body
    assert {"COPY alembic ./alembic", "COPY app ./app", "COPY scripts ./scripts"} <= set(by_name["base"][1])

    origin, body = by_name["test"]
    assert origin == "base"  # o mesmo Python, as mesmas dependências e o mesmo código do app
    assert "COPY --chown=mira . ." in body  # evals/, scripts/, pytest.ini, web/src e os arquivos da raiz
    assert any("git" in line and "apt-get install" in line for line in body)
    assert any("pytest" in line for line in body if line.startswith(("ENTRYPOINT", "CMD")))
    instructions = "\n".join(body)
    assert "FILES_DIR" not in instructions  # a suíte confere o padrão de FILES_DIR (o app define /data/files)
    for key in ("ANTHROPIC_API_KEY", "DEEPGRAM_API_KEY"):  # vazias: modo demonstração, sem chamada paga
        assert re.search(rf"^(ENV\s+)?{key}=(\s|\\|$)", instructions, re.MULTILINE), key


def test_compose_builds_the_app_stage() -> None:
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert re.search(r"^    build:\n      context: \.\n      target: app$", compose, re.MULTILINE)
