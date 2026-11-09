"""Tabela de preços (F1.1): o custo de cada chamada em micro-dólares, por modelo, no degrau do Haiku e no lote."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.business import pricing
from app.services.business.pricing import TokenUsage, cost_micro_usd, price_for, usage_from_api

MILLION = 1_000_000


def test_prices_are_dated_and_follow_the_reference() -> None:
    assert pricing.PRICES_AS_OF == date(2026, 11, 8)
    expected = {
        # entrada, saída, ler cache (US$ por milhão de tokens)
        "claude-fable-5-1": ("10", "50", "0.25"),
        "claude-opus-5-5": ("4", "20", "0.20"),
        "claude-sonnet-5-5": ("2", "10", "0.20"),
        "claude-haiku-5-5": ("0.10", "0.50", "0.01"),
    }
    for model, (input_usd, output_usd, read_usd) in expected.items():
        price = pricing.PRICES[model]
        assert (price.input, price.output, price.cache_read) == (Decimal(input_usd), Decimal(output_usd), Decimal(read_usd))
        # Gravar no cache: 1,25× a entrada (5 minutos) e 2× (1 hora).
        assert price.cache_write_5m == price.input * Decimal("1.25")
        assert price.cache_write_1h == price.input * 2
    long = pricing.LONG_PROMPT_PRICES["claude-haiku-5-5"]
    assert (long.input, long.output, long.cache_read, long.cache_write_5m, long.cache_write_1h) == tuple(
        Decimal(v) for v in ("0.50", "2.50", "0.05", "0.625", "1.00")
    )


@pytest.mark.parametrize(
    ("model", "kind", "micro_per_million"),
    [
        ("claude-opus-5-5", "input", 4_000_000),
        ("claude-opus-5-5", "output", 20_000_000),
        ("claude-opus-5-5", "cache_read", 200_000),
        ("claude-opus-5-5", "cache_write_5m", 5_000_000),
        ("claude-opus-5-5", "cache_write_1h", 8_000_000),
        ("claude-sonnet-5-5", "input", 2_000_000),
        ("claude-sonnet-5-5", "output", 10_000_000),
        ("claude-sonnet-5-5", "cache_read", 200_000),
        ("claude-sonnet-5-5", "cache_write_5m", 2_500_000),
        ("claude-fable-5-1", "input", 10_000_000),
        ("claude-fable-5-1", "output", 50_000_000),
        ("claude-fable-5-1", "cache_read", 250_000),
        ("claude-fable-5-1", "cache_write_1h", 20_000_000),
        ("claude-haiku-5-5", "output", 500_000),
        ("claude-haiku-5-5", "cache_write_5m", 125_000),
    ],
)
def test_one_million_tokens_of_each_kind_costs_the_list_price(model: str, kind: str, micro_per_million: int) -> None:
    # Fora do degrau do Haiku (o pedido inteiro fica em até 100 mil tokens), um milhão de saída: o preço de lista.
    tokens = {kind: MILLION} if kind == "output" else {kind: 50_000}
    expected = micro_per_million if kind == "output" else micro_per_million // 20
    assert cost_micro_usd(model, TokenUsage(**tokens)) == expected


def test_a_typical_owner_turn_on_sonnet() -> None:
    # Pesquisa 08 §4.1: lê 15.000 do cache, grava 1.200, 300 sem cache e 900 de saída.
    usage = TokenUsage(input=300, output=900, cache_read=15_000, cache_write_5m=1_200)
    # 300×2 + 900×10 + 15.000×0,20 + 1.200×2,5 = 600 + 9.000 + 3.000 + 3.000 micro-dólares
    assert cost_micro_usd("claude-sonnet-5-5", usage) == 15_600
    assert cost_micro_usd("claude-opus-5-5", usage) == 300 * 4 + 900 * 20 + 15_000 * 0.2 + 1_200 * 5


def test_haiku_costs_five_times_above_one_hundred_thousand_tokens() -> None:
    at_limit = TokenUsage(input=40_000, cache_read=60_000, output=1_000)
    assert at_limit.prompt_tokens == 100_000
    assert cost_micro_usd("claude-haiku-5-5", at_limit) == round(40_000 * 0.10 + 60_000 * 0.01 + 1_000 * 0.50)

    above = TokenUsage(input=40_002, cache_read=60_000, output=1_000)
    # Tudo 5×, inclusive a saída e a leitura do cache: 40.002×0,50 + 60.000×0,05 + 1.000×2,50.
    assert cost_micro_usd("claude-haiku-5-5", above) == 20_001 + 3_000 + 2_500
    assert price_for("claude-haiku-5-5", 100_001) is pricing.LONG_PROMPT_PRICES["claude-haiku-5-5"]
    # O degrau é só do Haiku.
    assert price_for("claude-sonnet-5-5", 900_000) is pricing.PRICES["claude-sonnet-5-5"]


def test_the_cache_write_counts_in_the_haiku_step() -> None:
    usage = TokenUsage(input=1_000, cache_write_5m=99_001)
    assert usage.prompt_tokens == 100_001
    assert cost_micro_usd("claude-haiku-5-5", usage) == round(1_000 * 0.50 + 99_001 * 0.625)


def test_batch_halves_every_token_but_not_web_search() -> None:
    usage = TokenUsage(input=10_000, output=2_000, cache_read=5_000, cache_write_1h=1_000, web_search_requests=3)
    normal = cost_micro_usd("claude-opus-5-5", usage)
    batch = cost_micro_usd("claude-opus-5-5", usage, batch=True)
    searches = 3 * 10_000  # US$ 10 por 1.000 buscas
    assert normal == 10_000 * 4 + 2_000 * 20 + 5_000 * 0.2 + 1_000 * 8 + searches
    assert batch == (normal - searches) / 2 + searches


def test_rounds_to_the_nearest_micro_dollar() -> None:
    assert cost_micro_usd("claude-haiku-5-5", TokenUsage(cache_read=149)) == 1  # 1,49
    assert cost_micro_usd("claude-haiku-5-5", TokenUsage(cache_read=150)) == 2  # 1,50 sobe
    assert cost_micro_usd("claude-haiku-5-5", TokenUsage()) == 0


def test_unknown_model_has_no_price() -> None:
    assert cost_micro_usd("modelo-do-ambiente", TokenUsage(input=10)) is None


def test_reads_the_api_usage_by_kind_and_tolerates_missing_fields() -> None:
    full = SimpleNamespace(
        input_tokens=100,
        output_tokens=50,
        cache_read_input_tokens=1_000,
        cache_creation_input_tokens=300,
        cache_creation=SimpleNamespace(ephemeral_5m_input_tokens=200, ephemeral_1h_input_tokens=100),
        server_tool_use=SimpleNamespace(web_search_requests=2, web_fetch_requests=3),
    )
    assert usage_from_api(full) == TokenUsage(
        input=100, output=50, cache_read=1_000, cache_write_5m=200, cache_write_1h=100, web_search_requests=2,
        web_fetch_requests=3,
    )
    # Sem o detalhe por duração, a gravação conta como 5 minutos (a duração das marcas da Mira).
    bare = SimpleNamespace(input_tokens=120, output_tokens=40, cache_read_input_tokens=None, cache_creation_input_tokens=7)
    assert usage_from_api(bare) == TokenUsage(input=120, output=40, cache_write_5m=7)
    assert usage_from_api(None) == TokenUsage()


def test_brl_uses_the_plan_exchange_rate() -> None:
    assert pricing.BRL_PER_USD == Decimal("5.49")
    assert pricing.brl(1_000_000) == Decimal("5.49")
    assert pricing.brl(40_000) == Decimal("0.22")  # o pedido no Opus da pesquisa 08: US$ 0,040 ≈ R$ 0,22


def test_cache_read_share() -> None:
    assert pricing.cache_read_share(TokenUsage(input=200, cache_read=800)) == 0.8
    assert pricing.cache_read_share(TokenUsage(output=10)) is None
