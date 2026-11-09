"""Onde fica cada coisa das avaliações, e os ids que viram nome de arquivo."""

import hashlib
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = REPO_ROOT / "evals"
FLOWS = ("customer_reply", "owner_chat", "doc_extract")
# O relatório da skill só lê pastas chamadas exatamente `baseline` ou `v<N>`.
VARIANT_RE = re.compile(r"^(baseline|v[1-9]\d*)$")
# Pastas que não são variantes: o autoteste (respostas escritas à mão) e o modo demonstração (sem IA).
SCRATCH_VARIANTS = ("selftest", "demo")
_UNSAFE = re.compile(r"[^\w.-]")


def flow_dir(flow: str) -> Path:
    if flow not in FLOWS:
        raise ValueError(f"fluxo desconhecido: {flow!r} (os fluxos são {', '.join(FLOWS)})")
    return EVALS_DIR / flow


def check_variant(variant: str) -> str:
    if not VARIANT_RE.match(variant) and variant not in SCRATCH_VARIANTS:
        raise ValueError(f"a variante precisa se chamar 'baseline' ou 'v<N>' (v1, v2...); veio {variant!r}")
    return variant


def safe_id(case_id: str) -> str:
    """O id do caso como nome de arquivo (o mesmo nas linhas, nos traces e nas gravações). Um id já seguro passa
    igual; outro ganha um pedaço do hash, para dois ids diferentes nunca virarem o mesmo arquivo."""
    raw = str(case_id)
    cleaned = _UNSAFE.sub("_", raw)
    if cleaned == raw and len(raw) <= 120:
        return raw
    return f"{cleaned[:110]}-{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:8]}"


def relative(path: Path) -> str:
    """O caminho a partir da raiz do repositório, com "/" (para mensagens e para o registro da aprovação)."""
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()
