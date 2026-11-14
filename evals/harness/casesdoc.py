"""O CASOS.md de cada fluxo: todos os casos, em pt-BR simples, para o Luiz ler e aprovar (a primeira assinatura que
a skill de avaliações pede). É gerado a partir do cases.json; um teste confere que está em dia."""

import re

from evals.harness.flowbase import Case, FlowSpec


def fence(text: str) -> str:
    """Um bloco de texto com cerca maior que qualquer sequência de crases dentro dele."""
    longest = max((len(match) for match in re.findall(r"`+", text)), default=0)
    marks = "`" * max(3, longest + 1)
    return f"{marks}text\n{text}\n{marks}"


def cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def render(flow: FlowSpec) -> str:
    cases = flow.load_cases()
    groups: dict[str, int] = {}
    for case in cases:
        groups[case.tags[0] if case.tags else "-"] = groups.get(case.tags[0] if case.tags else "-", 0) + 1
    lines = [
        f"# Casos da avaliação · {flow.title}",
        "",
        "> Gerado de `cases.json` por `python scripts/run_evals.py cases "
        f"{flow.name}`. Não edite à mão: mude o `cases.json` e gere de novo.",
        "",
        f"São {len(cases)} casos **sintéticos** (inventados para o teste, nunca conversas reais de clientes). Foram "
        "escritos pelo Claude a partir do código, dos roteiros por ramo e do plano; antes da primeira rodada paga o "
        "Luiz lê todos, corta o que não faz sentido e, de preferência, acrescenta alguns escritos por ele.",
        "",
        "Grupos: " + ", ".join(f"{name} ({count})" for name, count in groups.items()) + ".",
        "",
        "O jeito de dar nota está em `metrics.md`, na mesma pasta.",
        "",
        "| # | Caso | Grupo | O que se espera |",
        "|---|---|---|---|",
    ]
    for index, case in enumerate(cases, start=1):
        lines.append(
            f"| {index} | `{case.id}` | {cell(', '.join(case.tags))} | {cell(flow.summary(case))} |"
        )
    for index, case in enumerate(cases, start=1):
        lines += ["", f"## {index}. `{case.id}`", "", *section(flow, case)]
    lines += [
        "",
        "## Como aprovar",
        "",
        "1. Leia os casos acima e o `metrics.md`. Para cada caso, a pergunta é: *é isso mesmo que a Luvela deveria "
        "fazer, e é um caso que acontece de verdade?*",
        "2. O que estiver errado ou faltando, diga ao Claude no chat (pelo número do caso) ou edite o `cases.json`.",
        "3. Quando estiver de acordo, rode (ou peça ao Claude para rodar, com essas palavras: \"aprovo os casos e o "
        f"jeito de dar nota de {flow.name}\"):",
        "",
        f'       python scripts/run_evals.py approve {flow.name} --by "Luiz"',
        "",
        "Se um caso ou uma nota mudar depois, a rodada paga recusa até aprovar de novo.",
    ]
    return "\n".join(lines) + "\n"


def section(flow: FlowSpec, case: Case) -> list[str]:
    lines = [f"**Grupo:** {', '.join(case.tags)}"]
    why = case.data.get("why")
    if why:
        lines += ["", f"**Por que este caso existe:** {why}"]
    lines += ["", *flow.describe(case)]
    return lines
