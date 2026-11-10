"""Preço dos modelos Claude e o custo de cada chamada, em micro-dólares (1 US$ = 1.000.000).

Fonte: a página oficial de preços (platform.claude.com/docs/en/about-claude/pricing), lida em 09/11/2026, a
referência da API do Claude (skill `claude-api` 2.1.317) e o docs/MIRA_BRAIN_PLAN.md §5.1.
Regras que valem para todos os modelos daqui:
- gravar no cache custa 1,25× a entrada (5 minutos) ou 2× (1 hora); ler do cache custa uma fração da entrada, que
  muda por modelo (0,025× no Fable 5.1, 0,05× no Opus 5.5 e no Sonnet 5.5, 0,1× nos outros);
- o lote (Batch API) dá 50% em todos os tokens, inclusive os do cache;
- o Haiku 5.5 tem dois degraus: com o pedido inteiro (entrada + cache) acima de 100 mil tokens, tudo custa 5×,
  inclusive a saída;
- busca na web custa US$ 10 por 1.000 buscas; ler uma página (web_fetch) só custa os tokens;
- o conselheiro ("advisor") é uma rodada à parte, cobrada pelo preço do modelo dele (veja `call_cost`).

A leitura do cache do Sonnet 5.5 era US$ 0,20 na referência local; a página oficial de 09/11/2026 diz US$ 0,10
(0,05× a entrada, como no Opus 5.5). Vale a página oficial. Conferir no Console antes de cobrar (plano §5.1).

Nada aqui chama a rede: é só tabela e conta.
"""

import logging
import re
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

logger = logging.getLogger(__name__)

PRICES_AS_OF = date(2026, 11, 9)
BRL_PER_USD = Decimal("5.49")  # R$ 5,30 + IOF de 3,5% (pesquisa 08, §1.2): o câmbio das contas do plano
HAIKU_LONG_PROMPT_TOKENS = 100_000  # o Haiku 5.5 custa 5× quando o pedido passa disso
WEB_SEARCH_MICRO_USD = 10_000  # US$ 10 por 1.000 buscas = US$ 0,01 por busca
BATCH_DISCOUNT = Decimal("0.5")
MICRO = Decimal(1_000_000)


@dataclass(frozen=True)
class ModelPrice:
    """US$ por milhão de tokens."""

    input: Decimal
    output: Decimal
    cache_read: Decimal
    cache_write_5m: Decimal
    cache_write_1h: Decimal


def _price(input_usd: str, output_usd: str, cache_read_usd: str) -> ModelPrice:
    base = Decimal(input_usd)
    return ModelPrice(
        input=base,
        output=Decimal(output_usd),
        cache_read=Decimal(cache_read_usd),
        cache_write_5m=base * Decimal("1.25"),
        cache_write_1h=base * 2,
    )


# Os modelos que a Mira usa (veja ai_router.py) e os que o servidor pode servir no lugar deles quando um recusa
# (fallback do servidor: o Opus 5.5 e o Sonnet 5.5 caem para o Opus 5 e o Sonnet 5; o Fable 5.1, para o Opus 5 ou o
# Opus 4.8). Modelo fora da tabela não tem custo calculado (o registro guarda 0 e o log avisa).
PRICES: dict[str, ModelPrice] = {
    "claude-fable-5-1": _price("10", "50", "0.25"),
    "claude-opus-5-5": _price("4", "20", "0.20"),
    "claude-sonnet-5-5": _price("2", "10", "0.10"),  # leitura do cache 0,05× (página oficial de 09/11/2026)
    "claude-haiku-5-5": _price("0.10", "0.50", "0.01"),
    # Só como alvo do fallback do servidor. Leitura do cache pela regra geral (0,1× a entrada): a referência dá o preço
    # de entrada e saída desses modelos, mas não a leitura do cache de cada um.
    "claude-opus-5": _price("5", "25", "0.50"),
    "claude-opus-4-8": _price("5", "25", "0.50"),
    "claude-sonnet-5": _price("2", "10", "0.20"),  # "os mesmos preços" do Sonnet 5.5, pela referência
}
# Haiku 5.5 com o pedido acima de 100 mil tokens: tudo 5×.
LONG_PROMPT_PRICES: dict[str, ModelPrice] = {
    "claude-haiku-5-5": _price("0.50", "2.50", "0.05"),
}


@dataclass(frozen=True)
class TokenUsage:
    """Tokens de uma chamada, por tipo. `input` é só a entrada fora do cache (como a API conta)."""

    input: int = 0
    output: int = 0
    cache_read: int = 0
    cache_write_5m: int = 0
    cache_write_1h: int = 0
    web_search_requests: int = 0
    web_fetch_requests: int = 0

    @property
    def prompt_tokens(self) -> int:
        """O tamanho do pedido inteiro: o que veio do cache, o que foi gravado nele e o resto."""
        return self.input + self.cache_read + self.cache_write_5m + self.cache_write_1h

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            input=self.input + other.input,
            output=self.output + other.output,
            cache_read=self.cache_read + other.cache_read,
            cache_write_5m=self.cache_write_5m + other.cache_write_5m,
            cache_write_1h=self.cache_write_1h + other.cache_write_1h,
            web_search_requests=self.web_search_requests + other.web_search_requests,
            web_fetch_requests=self.web_fetch_requests + other.web_fetch_requests,
        )


def _count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def usage_from_api(usage: Any) -> TokenUsage:
    """Lê o `usage` de uma resposta da API (ou de um item de `usage.iterations`). Campos que faltam valem zero.

    A gravação no cache vem separada por duração em `cache_creation`; sem esse detalhe, conta como 5 minutos (a
    duração de todas as marcas da Mira)."""
    if usage is None:
        return TokenUsage()
    created = getattr(usage, "cache_creation", None)
    written = _count(getattr(usage, "cache_creation_input_tokens", 0))
    if created is not None:
        write_5m = _count(getattr(created, "ephemeral_5m_input_tokens", 0))
        write_1h = _count(getattr(created, "ephemeral_1h_input_tokens", 0))
    else:
        write_5m, write_1h = written, 0
    tools = getattr(usage, "server_tool_use", None)
    return TokenUsage(
        input=_count(getattr(usage, "input_tokens", 0)),
        output=_count(getattr(usage, "output_tokens", 0)),
        cache_read=_count(getattr(usage, "cache_read_input_tokens", 0)),
        cache_write_5m=write_5m,
        cache_write_1h=write_1h,
        web_search_requests=_count(getattr(tools, "web_search_requests", 0)),
        web_fetch_requests=_count(getattr(tools, "web_fetch_requests", 0)),
    )


def price_for(model: str, prompt_tokens: int = 0) -> ModelPrice | None:
    """O preço do modelo para um pedido desse tamanho (o degrau de 100 mil tokens do Haiku 5.5)."""
    if prompt_tokens > HAIKU_LONG_PROMPT_TOKENS and model in LONG_PROMPT_PRICES:
        return LONG_PROMPT_PRICES[model]
    return PRICES.get(model)


def cost_micro_usd(model: str, usage: TokenUsage, *, batch: bool = False) -> int | None:
    """Quanto a chamada custou, em micro-dólares, arredondado para o inteiro mais próximo. None: modelo sem preço."""
    price = price_for(model, usage.prompt_tokens)
    if price is None:
        return None
    tokens = (
        usage.input * price.input
        + usage.output * price.output
        + usage.cache_read * price.cache_read
        + usage.cache_write_5m * price.cache_write_5m
        + usage.cache_write_1h * price.cache_write_1h
    )  # tokens × US$ por milhão = micro-dólares
    if batch:
        tokens *= BATCH_DISCOUNT
    total = tokens + usage.web_search_requests * WEB_SEARCH_MICRO_USD
    return int(total.quantize(Decimal(1), rounding=ROUND_HALF_UP))


# ---------- o custo de uma chamada com várias rodadas ----------
#
# O conselheiro ("advisor") e o fallback do servidor deixam o detalhe em `usage.iterations`: cada item é uma rodada,
# com o seu modelo e os seus tokens. O `usage` de cima traz só o executor (no caso do conselheiro) ou só a tentativa que
# respondeu (no caso do fallback). Medido em 09/11/2026: com o conselheiro, somar só o de cima registra US$ 0,0005 de
# uma chamada que custou US$ 0,0248 (docs/MIRA_IA_EVOLUCAO.md, anexo A.3).

ITERATION_TYPES = ("message", "advisor_message", "fallback_message")
# Um id datado ("claude-haiku-5-5-20261101") tem o preço do modelo sem a data.
_DATED = re.compile(r"^(?P<base>.+?)[-@]\d{8}$")


@dataclass(frozen=True)
class IterationCost:
    """Uma rodada de `usage.iterations`, com o preço do modelo dela."""

    type: str  # message, advisor_message, fallback_message ou outro (que é cobrado no modelo pedido, com aviso no log)
    model: str | None  # o modelo usado no preço (None: sem preço conhecido)
    tokens: TokenUsage
    micro_usd: int


@dataclass(frozen=True)
class CallCost:
    """O custo de uma chamada inteira, separado por quem gastou. `total_micro` é o que vai em ai_usage.cost_micro_usd."""

    total_micro: int
    executor_micro: int
    advisor_micro: int = 0
    other_micro: int = 0  # tentativas recusadas (fallback) e tipos novos de rodada
    advisor_calls: int = 0
    advisor_model: str | None = None
    advisor_tokens: TokenUsage = TokenUsage()
    items: tuple[IterationCost, ...] = ()
    unpriced_models: tuple[str, ...] = ()  # modelos sem preço na tabela: o custo deles ficou de fora (log avisa)


def call_cost(
    usage: Any,
    *,
    requested: str,
    served: str | None,
    batch: bool = False,
    advisor_model: str | None = None,
    advisor_cache_ttl: str | None = None,
) -> CallCost:
    """Contrato. A única conta de custo da Mira (ai_router._Meter, o caminho dos lotes e as avaliações usam esta).

    Com `usage.iterations` não vazio, a conta é a soma de TODAS as rodadas, cada uma no preço do próprio modelo:
    message → item.model ou `requested`; advisor_message → item.model ou `advisor_model` (com aviso no log);
    fallback_message → item.model ou `served`; outro tipo → `requested`, com aviso. Nunca zero em silêncio. Sem
    iterations: o `usage` de cima no modelo `served` (ou `requested`), como hoje. A busca na web conta uma vez, pelo
    `server_tool_use` de cima. `batch` divide por 2 todas as rodadas. O degrau de 100 mil tokens do Haiku 5.5 vale por
    rodada. A gravação 5m/1h vem de `cache_creation` de cada rodada; sem ela, o executor usa a proporção do `usage` de
    cima e o conselheiro usa `advisor_cache_ttl`. Quando só há rodadas message e advisor_message, as message precisam
    somar o `usage` de cima; se não somarem, o log avisa "ai usage iterations mismatch" (nunca levanta).

    Caso de ouro (sonda de 09/11/2026, Haiku 5.5 executor + Sonnet 5.5 conselheiro, sem cache): rodadas message
    1.327/170 e 2.248/112 tokens (entrada/saída), advisor_message 3.063/1.819 → total 24.815 micro-dólares, conselheiro
    24.316, executor 499.

    Quem é quem: advisor_message é do conselheiro; message e fallback_message do modelo que respondeu (o `served`, ou
    sem modelo na rodada) são do executor; uma tentativa recusada de outro modelo e um tipo novo de rodada vão para
    `other_micro`. Cada rodada é arredondada sozinha (o `micro` de cada item soma o total)."""
    top = usage_from_api(usage)
    searches = top.web_search_requests * WEB_SEARCH_MICRO_USD  # a busca na web conta uma vez, pelo `usage` de cima
    main = priced_model(served) or priced_model(requested)
    raw_items = list(getattr(usage, "iterations", None) or []) if usage is not None else []
    if not raw_items:
        cost = cost_micro_usd(main, top, batch=batch) if main else None
        if cost is None:
            unknown = requested or served
            return CallCost(total_micro=0, executor_micro=0, unpriced_models=(unknown,) if unknown else ())
        return CallCost(total_micro=cost, executor_micro=cost)

    executor_share = _one_hour_share(usage)
    advisor_share = Decimal(1) if advisor_cache_ttl == "1h" else None
    items: list[IterationCost] = []
    unpriced: set[str] = set()
    executor = advisor = other = advisor_calls = 0
    advisor_name: str | None = None
    advisor_tokens = TokenUsage()
    message_tokens = TokenUsage()
    only_executor_and_advisor = True
    for raw in raw_items:
        kind = getattr(raw, "type", None)
        own = getattr(raw, "model", None)
        own = own if isinstance(own, str) and own else None
        tokens = replace(usage_from_api(raw), web_search_requests=0, web_fetch_requests=0)
        if kind == "advisor_message":
            default = advisor_model
            tokens = _split_writes(raw, tokens, advisor_share)
            if own is None:
                logger.warning("ai usage advisor iteration without model; priced as advisor_model=%s", advisor_model)
        else:
            default = served if kind == "fallback_message" else requested
            tokens = _split_writes(raw, tokens, executor_share)
            if kind not in ITERATION_TYPES:
                logger.warning("ai usage iteration of unknown type=%s; priced as the requested model", kind)
        model = priced_model(own) if own else priced_model(default)
        cost = cost_micro_usd(model, tokens, batch=batch) if model else None
        if cost is None:
            unpriced.add(own or default or "?")
            cost = 0
        items.append(IterationCost(type=str(kind or "?")[:30], model=model, tokens=tokens, micro_usd=cost))
        if kind == "advisor_message":
            advisor += cost
            advisor_calls += 1
            advisor_name = advisor_name or model or own or advisor_model
            advisor_tokens = advisor_tokens + tokens
        elif kind in ("message", "fallback_message") and (own is None or model == main):
            executor += cost
        else:
            other += cost
        if kind == "message":
            message_tokens = message_tokens + tokens
        elif kind != "advisor_message":
            only_executor_and_advisor = False
    if only_executor_and_advisor and _mismatch(message_tokens, top):
        # O `usage` de cima deveria ser a soma das rodadas do executor (docs da ferramenta advisor). Só números no log.
        logger.warning(
            "ai usage iterations mismatch top_in=%s top_out=%s top_read=%s items_in=%s items_out=%s items_read=%s",
            top.input, top.output, top.cache_read, message_tokens.input, message_tokens.output,
            message_tokens.cache_read,
        )
    executor += searches
    return CallCost(
        total_micro=executor + advisor + other,
        executor_micro=executor,
        advisor_micro=advisor,
        other_micro=other,
        advisor_calls=advisor_calls,
        advisor_model=advisor_name,
        advisor_tokens=advisor_tokens,
        items=tuple(items),
        unpriced_models=tuple(sorted(unpriced)),
    )


def priced_model(model: str | None) -> str | None:
    """O nome do modelo na tabela de preços: o próprio ou, num id datado, o mesmo sem a data. None: sem preço."""
    if not isinstance(model, str) or not model:
        return None
    if model in PRICES:
        return model
    match = _DATED.match(model)
    return match.group("base") if match and match.group("base") in PRICES else None


def _one_hour_share(usage: Any) -> Decimal | None:
    """A parte de 1 hora na gravação do cache do `usage` de cima (None: sem o detalhe por duração ou sem gravação)."""
    if getattr(usage, "cache_creation", None) is None:
        return None
    top = usage_from_api(usage)
    written = top.cache_write_5m + top.cache_write_1h
    return Decimal(top.cache_write_1h) / Decimal(written) if written else None


def _split_writes(raw: Any, tokens: TokenUsage, one_hour_share: Decimal | None) -> TokenUsage:
    """A gravação de uma rodada que veio sem o detalhe por duração (usage_from_api pôs tudo em 5 minutos), repartida
    pela parte de 1 hora dada. Com o detalhe na própria rodada, vale o dela."""
    if getattr(raw, "cache_creation", None) is not None or not one_hour_share or not tokens.cache_write_5m:
        return tokens
    one_hour = int((tokens.cache_write_5m * one_hour_share).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return replace(tokens, cache_write_5m=tokens.cache_write_5m - one_hour, cache_write_1h=one_hour)


def _mismatch(items: TokenUsage, top: TokenUsage) -> bool:
    return (items.input, items.output, items.cache_read, items.cache_write_5m + items.cache_write_1h) != (
        top.input,
        top.output,
        top.cache_read,
        top.cache_write_5m + top.cache_write_1h,
    )


def usd(micro_usd: int) -> Decimal:
    return Decimal(micro_usd) / MICRO


def brl(micro_usd: int) -> Decimal:
    """Em reais, no câmbio das contas do plano (R$ 5,49 por US$), com centavos."""
    return (usd(micro_usd) * BRL_PER_USD).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def cache_read_share(usage: TokenUsage) -> float | None:
    """Que parte da entrada saiu do cache (a meta do plano é 80% ou mais). None quando não houve entrada."""
    total = usage.prompt_tokens
    return usage.cache_read / total if total else None
