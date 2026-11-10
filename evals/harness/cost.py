"""A estimativa de custo impressa antes da rodada paga (nenhuma chamada à IA é feita para estimar).

Como a conta é feita:
- O tamanho de cada pedido é o de verdade: cada caso passa uma vez pelo app, sem rede, com a resposta escrita à mão,
  e o pedido que o app montou (instruções, roteiro, foto da empresa, conversa, arquivo) é medido.
- Tokens de entrada: 1 token a cada 3 caracteres (o lado caro, para pt-BR) e 3.000 tokens por página de PDF.
- "Provável": a entrada pelo preço normal, a saída típica de cada tarefa e o segundo degrau (Sonnet) em 1 de cada 3
  casos que podem subir. "Teto": a entrada como se fosse gravada no cache (1,25×), a saída no teto de tokens de cada
  chamada e o segundo degrau em todos os casos que podem subir.
- Quando já houve uma rodada paga deste fluxo, vale o custo medido nela (mediana e máximo por caso), que é mais certo.
- Os preços são os da tabela do app (app/services/business/pricing.py) e o câmbio, R$ 5,49 por US$.
- Com o conselheiro no pedido (as variantes do estudo, evals/ESTUDO_CONSELHEIRO.md): cada consulta é uma rodada do
  conselheiro, no preço dele, que lê o pedido inteiro mais o prompt dele (~1.600 tokens, pela sonda de 09/11/2026) e
  escreve até o teto da ferramenta, e mais uma rodada do executor, que relê o pedido com a orientação. "Provável":
  metade dos casos com o conselheiro consulta uma vez, ~800 tokens de saída. "Teto": todo caso usa todas as consultas,
  com a saída no teto.
"""

import json
import math
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.services.business import ai_router, pricing
from app.services.fiscal import pdf as fiscal_pdf
from evals.harness.clients import CallLog
from evals.harness.flowbase import Case, FlowSpec
from evals.harness.judge import JUDGE_MAX_TOKENS, JUDGE_SYSTEM, judge_prompt
from evals.harness.store import read_jsonl

CHARS_PER_TOKEN = 3.0
TOKENS_PER_PDF_PAGE = 3_000
TOKENS_PER_IMAGE = 1_600
ESCALATION_SHARE = 1 / 3
TYPICAL_OUTPUT = {"customer_reply": 350, "owner_chat": 1_200, "doc_extract": 900}
JUDGE_TYPICAL_OUTPUT = 500
_MICRO = 1_000_000
# O conselheiro (a sonda de 09/11/2026: 3.063 tokens de entrada para um pedido de 1.327; 1.819 de saída sem teto).
ADVISOR_PROMPT_OVERHEAD = 1_600  # o que ele lê além do pedido do executor (o prompt dele e a definição da ferramenta)
ADVISOR_TYPICAL_OUTPUT = 800  # pensamento + orientação, com o teto de 1.024 tokens
ADVISOR_ADVICE_TOKENS = 500  # a orientação que o executor relê na rodada seguinte
ADVISOR_CONSULT_SHARE = 0.5  # "provável": metade dos casos com o conselheiro no pedido consulta


def advisor_in(kwargs: dict[str, Any]) -> tuple[str, int, int] | None:
    """O conselheiro de um pedido (modelo, teto de tokens por consulta, consultas no máximo), ou None."""
    for tool in kwargs.get("tools") or []:
        if isinstance(tool, dict) and tool.get("type") == ai_router.ADVISOR_TOOL_TYPE:
            return str(tool.get("model")), int(tool.get("max_tokens") or 0), int(tool.get("max_uses") or 1)
    return None


def _text_chars(value: Any) -> int:
    if isinstance(value, str):
        return len(value)
    if isinstance(value, dict):
        if value.get("type") in ("document", "image"):
            return 0
        return sum(_text_chars(item) for key, item in value.items() if key not in ("cache_control", "type"))
    if isinstance(value, list):
        return sum(_text_chars(item) for item in value)
    return 0


def _file_tokens(value: Any) -> int:
    if isinstance(value, dict):
        if value.get("type") == "document":
            data = (value.get("source") or {}).get("data")
            pages = 1
            if isinstance(data, str):
                try:
                    import base64

                    info = fiscal_pdf.inspect_pdf(base64.standard_b64decode(data))
                    pages = info.pages or 1
                except (ValueError, TypeError):
                    pages = 1
            return pages * TOKENS_PER_PDF_PAGE
        if value.get("type") == "image":
            return TOKENS_PER_IMAGE
        return sum(_file_tokens(item) for item in value.values())
    if isinstance(value, list):
        return sum(_file_tokens(item) for item in value)
    return 0


def input_tokens(kwargs: dict[str, Any]) -> int:
    """Tokens de entrada de um pedido, pelo tamanho (para o lado caro)."""
    chars = _text_chars(kwargs.get("system")) + _text_chars(kwargs.get("messages"))
    chars += len(json.dumps((kwargs.get("output_config") or {}).get("format") or {}, ensure_ascii=False))
    chars += len(json.dumps(kwargs.get("tools") or [], ensure_ascii=False))
    return math.ceil(chars / CHARS_PER_TOKEN) + _file_tokens(kwargs.get("messages"))


def _price(model: str, *, fresh: int = 0, cache_write: int = 0, output: int = 0) -> int:
    cost = pricing.cost_micro_usd(model, pricing.TokenUsage(input=fresh, output=output, cache_write_5m=cache_write))
    if cost is None:
        raise ValueError(f"o modelo {model} não está na tabela de preços do app (pricing.py)")
    return cost


@dataclass
class Estimate:
    flow: str
    cases: int
    reps: int
    basis: str
    probable_micro: int = 0
    ceiling_micro: int = 0
    judge_probable_micro: int = 0
    judge_ceiling_micro: int = 0
    calls_ceiling: int = 0
    judge_calls: int = 0
    models: dict[str, int] = field(default_factory=dict)
    judge_model: str | None = None
    notes: list[str] = field(default_factory=list)
    advisor_cases: int = 0  # casos com o conselheiro no pedido (as variantes do estudo)

    @property
    def runs(self) -> int:
        return self.cases * self.reps

    @property
    def total_probable(self) -> int:
        return self.probable_micro + self.judge_probable_micro

    @property
    def total_ceiling(self) -> int:
        return self.ceiling_micro + self.judge_ceiling_micro

    def lines(self) -> list[str]:
        models = ", ".join(f"{model} (até {count} chamadas)" for model, count in sorted(self.models.items()))
        lines = [
            f"Estimativa da rodada paga · {self.flow}",
            f"  {self.cases} casos × {self.reps} repetições = {self.runs} casos rodados; até {self.calls_ceiling} "
            f"chamadas à IA do app",
            f"  Modelos: {models}",
        ]
        if self.judge_model:
            lines.append(f"  Juiz: {self.judge_model} ({self.judge_calls} chamadas, contando a conferência do juiz)")
        lines += [
            f"  Provável: {money(self.total_probable)}   ·   Teto: {money(self.total_ceiling)}",
            f"  Como: {self.basis}",
        ]
        lines += [f"  Obs.: {note}" for note in self.notes]
        return lines


def money(micro: int) -> str:
    usd = micro / _MICRO
    brl = pricing.brl(micro)
    return f"US$ {usd:,.2f} (R$ {brl:,.2f})".replace(",", "X").replace(".", ",").replace("X", ".")


def measured_costs(flow: FlowSpec) -> list[float]:
    """O custo por caso (US$) das rodadas pagas que já existem neste fluxo."""
    costs: list[float] = []
    for vdir in sorted(Path(flow.dir).iterdir()) if flow.dir.exists() else []:
        if not vdir.is_dir():
            continue
        for row in read_jsonl(vdir / "results.jsonl"):
            if (row.get("meta") or {}).get("mode") in ("live", "replay") and isinstance(row.get("cost_usd"), (int, float)):
                costs.append(float(row["cost_usd"]))
    return costs


def estimate(
    flow: FlowSpec,
    cases: list[Case],
    logs: dict[str, CallLog],
    *,
    reps: int,
    judge_model: str | None,
    judge_preflight: bool = True,
) -> Estimate:
    """`logs`: o pedido que o app montou para cada caso (uma passada sem rede, com as respostas escritas à mão)."""
    measured = measured_costs(flow)
    result = Estimate(
        flow=flow.name,
        cases=len(cases),
        reps=reps,
        basis="tamanho real de cada pedido, 1 token a cada 3 caracteres e 3.000 por página de PDF",
        judge_model=judge_model,
    )
    for case in cases:
        log = logs.get(case.id)
        if log is None or not log.calls:
            continue
        first = log.calls[0]
        tokens = input_tokens(first.kwargs)
        model = str(first.kwargs.get("model"))
        typical = min(TYPICAL_OUTPUT.get(flow.tasks[0], 1_000), int(first.kwargs.get("max_tokens") or 1_000))
        ceiling_out = int(first.kwargs.get("max_tokens") or 1_000)
        probable = _price(model, fresh=tokens, output=typical)
        ceiling = _price(model, cache_write=tokens, output=ceiling_out)
        calls = 1
        result.models[model] = result.models.get(model, 0) + reps
        second = flow.escalation(case)
        if second is not None:
            second_model, second_max = second
            step_probable = _price(second_model, fresh=tokens, output=min(typical, second_max))
            probable += round(step_probable * ESCALATION_SHARE)
            ceiling += _price(second_model, cache_write=tokens, output=second_max)
            result.models[second_model] = result.models.get(second_model, 0) + reps
            calls += 1
        advisor = advisor_in(first.kwargs)
        if advisor is not None:
            advisor_model, advisor_max, advisor_uses = advisor
            consult = _price(
                advisor_model, fresh=tokens + ADVISOR_PROMPT_OVERHEAD, output=min(ADVISOR_TYPICAL_OUTPUT, advisor_max)
            ) + _price(model, fresh=tokens + ADVISOR_ADVICE_TOKENS)
            consult_ceiling = _price(
                advisor_model, cache_write=tokens + ADVISOR_PROMPT_OVERHEAD, output=advisor_max
            ) + _price(model, cache_write=tokens + advisor_max)
            probable += round(consult * ADVISOR_CONSULT_SHARE)
            ceiling += consult_ceiling * advisor_uses
            result.models[advisor_model] = result.models.get(advisor_model, 0) + advisor_uses * reps
            result.advisor_cases += 1
            calls += advisor_uses
        result.probable_micro += probable * reps
        result.ceiling_micro += ceiling * reps
        result.calls_ceiling += calls * reps
        if judge_model and flow.judge_criteria:
            judge_in = math.ceil(
                (len(JUDGE_SYSTEM) + len(judge_prompt(flow.judge_criteria, flow.judge_case(case), "x" * 600)))
                / CHARS_PER_TOKEN
            )
            result.judge_probable_micro += _price(judge_model, fresh=judge_in, output=JUDGE_TYPICAL_OUTPUT) * reps
            result.judge_ceiling_micro += _price(judge_model, cache_write=judge_in, output=JUDGE_MAX_TOKENS) * reps
            result.judge_calls += reps
    if judge_model and flow.judge_criteria and judge_preflight and cases:
        per_call = result.judge_ceiling_micro // max(1, result.judge_calls)
        per_call_probable = result.judge_probable_micro // max(1, result.judge_calls)
        result.judge_calls += 3
        result.judge_ceiling_micro += 3 * per_call
        result.judge_probable_micro += 3 * per_call_probable
    if result.advisor_cases:
        result.notes.append(
            f"conselheiro no pedido em {result.advisor_cases} caso(s): cada consulta soma uma rodada no preço dele; "
            f"provável com {ADVISOR_CONSULT_SHARE:.0%} de consulta, teto com todas"
        )
    # As rodadas medidas são das versões sem conselheiro: com ele, vale a conta acima (que não fica por baixo).
    if measured and not result.advisor_cases:
        median = statistics.median(measured)
        highest = max(measured)
        runs = len(cases) * reps
        result.basis = (
            f"medido nas rodadas pagas anteriores ({len(measured)} casos): mediana US$ {median:.4f} e máximo "
            f"US$ {highest:.4f} por caso, já com o juiz"
        )
        result.probable_micro = round(median * runs * _MICRO)
        result.ceiling_micro = round(highest * runs * _MICRO)
        result.judge_probable_micro = 0
        result.judge_ceiling_micro = 0
    result.notes.append(
        "o cache das instruções fixas costuma baratear as chamadas seguintes; a conta acima não conta com isso"
    )
    return result
