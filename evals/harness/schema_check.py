"""Confere uma saída contra o JSON Schema estrito que o app manda para a API (o pedaço do padrão que os esquemas da
Luvela usam: object, array, string, integer, number, boolean, null, enum, anyOf, required e additionalProperties).

O autoteste usa isto para garantir que as respostas escritas à mão são respostas que a API poderia devolver: uma
referência fora do esquema testaria o avaliador com algo que nunca acontece.
"""

from typing import Any


def problems(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    if "anyOf" in schema:
        if any(not problems(value, option, path) for option in schema["anyOf"]):
            return []
        return [f"{path}: não bate com nenhuma das opções (anyOf)"]
    found: list[str] = []
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            return [f"{path}: devia ser objeto"]
        properties = schema.get("properties") or {}
        for name in schema.get("required") or []:
            if name not in value:
                found.append(f"{path}.{name}: falta")
        if schema.get("additionalProperties") is False:
            found += [f"{path}.{name}: campo a mais" for name in value if name not in properties]
        for name, item in value.items():
            if name in properties:
                found += problems(item, properties[name], f"{path}.{name}")
    elif kind == "array":
        if not isinstance(value, list):
            return [f"{path}: devia ser lista"]
        for index, item in enumerate(value):
            found += problems(item, schema.get("items") or {}, f"{path}[{index}]")
    elif kind == "string":
        if not isinstance(value, str):
            found.append(f"{path}: devia ser texto")
    elif kind == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            found.append(f"{path}: devia ser inteiro")
    elif kind == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            found.append(f"{path}: devia ser número")
    elif kind == "boolean":
        if not isinstance(value, bool):
            found.append(f"{path}: devia ser verdadeiro ou falso")
    elif kind == "null":
        if value is not None:
            found.append(f"{path}: devia ser null")
    if "enum" in schema and value not in schema["enum"]:
        found.append(f"{path}: {value!r} fora da lista")
    return found
