"""Categorias das notas para o contador: uma lista curta, que o dono troca no cartão de conferência.

A categoria é uma sugestão (do código, para o XML; da IA, para foto e PDF), nunca um dado lido da nota: por isso não
leva "Confira". A mesma lista está em web/src/lib/documents.ts (um teste confere).
"""

import re
import unicodedata

CATEGORIES: dict[str, str] = {
    "compras": "Compras (mercadorias e insumos)",
    "servicos": "Serviços contratados",
    "contas": "Contas de consumo (energia, água, internet)",
    "aluguel": "Aluguel",
    "transporte": "Combustível e transporte",
    "equipamentos": "Equipamentos e manutenção",
    "impostos": "Impostos e taxas",
    "outros": "Outros",
}

# Palavras inteiras, sem acento, no nome de quem emitiu ou na descrição.
_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("transporte", ("posto", "combustivel", "combustiveis", "gasolina", "diesel", "etanol", "pedagio", "estacionamento")),
    ("contas", ("energia", "eletrica", "eletricidade", "saneamento", "telecom", "telefonia", "internet")),
    ("aluguel", ("aluguel", "condominio", "imobiliaria")),
    ("impostos", ("imposto", "impostos", "tributo", "tributos", "darf", "simples nacional")),
    ("equipamentos", ("manutencao", "conserto", "reparo", "equipamento", "equipamentos")),
)


def _plain(text: str | None) -> str:
    decomposed = unicodedata.normalize("NFKD", text or "")
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).lower().split())


def _mentions(text: str, words: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(word)}\b", text) for word in words)


def suggest(kind: str, *, issuer_name: str | None, description: str | None, ncm: list[str] | None = None) -> str:
    """A categoria mais provável, por regra: serviço é serviço; combustível pelo NCM 2710; senão, pelas palavras."""
    if kind == "nfse":
        return "servicos"
    codes = [code for code in (ncm or []) if code]
    if codes and all(code.startswith("2710") for code in codes):
        return "transporte"
    text = f"{_plain(issuer_name)} {_plain(description)}"
    for category, words in _KEYWORDS:
        if _mentions(text, words):
            return category
    return "compras" if kind in ("nfe", "nfce") else "outros"


def is_category(value: object) -> bool:
    return isinstance(value, str) and value in CATEGORIES
