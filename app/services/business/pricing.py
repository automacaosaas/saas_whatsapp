"""Preço dos modelos Claude e o custo de cada chamada, em micro-dólares (1 US$ = 1.000.000).

Fonte: a referência oficial da API do Claude (skill `claude-api` 2.1.317: `shared/models.md`,
`shared/prompt-caching.md` e `shared/cost-optimization.md`), lida em 08/11/2026, e o docs/MIRA_BRAIN_PLAN.md §5.1.
Regras que valem para todos os modelos daqui:
- gravar no cache custa 1,25× a entrada (5 minutos) ou 2× (1 hora); ler do cache custa uma fração da entrada, que
  muda por modelo (0,025× no Fable 5.1, 0,05× no Opus 5.5, 0,1× nos outros);
- o lote (Batch API) dá 50% em todos os tokens, inclusive os do cache;
- o Haiku 5.5 tem dois degraus: com o pedido inteiro (entrada + cache) acima de 100 mil tokens, tudo custa 5×,
  inclusive a saída;
- busca na web custa US$ 10 por 1.000 buscas; ler uma página (web_fetch) só custa os tokens.

Divergência conhecida: a referência local diz US$ 0,20 para ler o cache do Sonnet 5.5; a página oficial que a pesquisa
08 leu diz US$ 0,10. Aqui vale a referência (o lado mais caro: o custo medido nunca fica abaixo do real). Conferir no
Console antes de cobrar (plano §5.1).

Nada aqui chama a rede: é só tabela e conta.
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

PRICES_AS_OF = date(2026, 11, 8)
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
    "claude-sonnet-5-5": _price("2", "10", "0.20"),  # leitura do cache: veja a divergência no topo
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


def usd(micro_usd: int) -> Decimal:
    return Decimal(micro_usd) / MICRO


def brl(micro_usd: int) -> Decimal:
    """Em reais, no câmbio das contas do plano (R$ 5,49 por US$), com centavos."""
    return (usd(micro_usd) * BRL_PER_USD).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def cache_read_share(usage: TokenUsage) -> float | None:
    """Que parte da entrada saiu do cache (a meta do plano é 80% ou mais). None quando não houve entrada."""
    total = usage.prompt_tokens
    return usage.cache_read / total if total else None
