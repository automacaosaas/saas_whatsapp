"""Instruções fixas da Luvela, em arquivos com versão e hash.

Cada arquivo `<nome>.md` desta pasta começa por um cabeçalho curto e traz o texto logo depois:

    ---
    name: customer_reply
    version: 2
    ---
    Você é a Luvela, ...

`load(nome)` devolve o texto (sempre os mesmos bytes, em qualquer sistema: as quebras de linha viram "\\n"), a versão e
o hash. `Prompt.ref` ("customer_reply@2:1a2b3c4d") vai para `ai_usage.prompt_version`, para comparar o custo e o
resultado de uma versão com a outra. Mudou o texto, sobe a versão: um teste confere o hash de cada versão.
"""

import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,23}$")  # cabe com a versão e o hash nos 40 caracteres do registro
_FIELD_RE = re.compile(r"^([a-z_]+):\s*(.+?)\s*$")


class PromptError(ValueError):
    """Arquivo de instruções ausente ou fora do formato."""


@dataclass(frozen=True)
class Prompt:
    name: str
    version: int
    text: str
    sha256: str

    @property
    def ref(self) -> str:
        return f"{self.name}@{self.version}:{self.sha256[:8]}"


def parse(raw: str, *, expected_name: str) -> Prompt:
    content = raw.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    if not content.startswith("---\n"):
        raise PromptError(f"{expected_name}: falta o cabeçalho")
    end = content.find("\n---\n", 4)
    if end == -1:
        raise PromptError(f"{expected_name}: cabeçalho sem fim")
    fields: dict[str, str] = {}
    for line in content[4:end].split("\n"):
        match = _FIELD_RE.match(line)
        if match is None:
            raise PromptError(f"{expected_name}: linha do cabeçalho inválida: {line!r}")
        fields[match.group(1)] = match.group(2)
    if fields.get("name") != expected_name:
        raise PromptError(f"{expected_name}: o nome no cabeçalho é diferente do arquivo")
    version = fields.get("version", "")
    if not version.isdigit() or int(version) < 1:
        raise PromptError(f"{expected_name}: versão inválida")
    body = content[end + len("\n---\n") :].strip()
    if not body:
        raise PromptError(f"{expected_name}: texto vazio")
    return Prompt(expected_name, int(version), body, hashlib.sha256(body.encode("utf-8")).hexdigest())


@lru_cache(maxsize=None)
def load(name: str) -> Prompt:
    if not _NAME_RE.match(name):
        raise PromptError(f"nome de instrução inválido: {name!r}")
    path = PROMPTS_DIR / f"{name}.md"
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise PromptError(f"{name}: arquivo não encontrado") from exc
    return parse(raw, expected_name=name)


def available() -> list[str]:
    """Os nomes de todas as instruções desta pasta."""
    return sorted(path.stem for path in PROMPTS_DIR.glob("*.md"))
