"""Tabela de preços (F1.1): o custo de cada chamada em micro-dólares, por modelo, no degrau do Haiku e no lote."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.business import pricing
from app.services.business.pricing import TokenUsage, cost_micro_usd, price_for, usage_from_api

MILLION = 1_000_000


def test_prices_are_dated_and_follow_the_reference() -> None:
    assert pricing.PRICES_AS_OF == date(2026, 11, 9)
    expected = {
        # entrada, saída, ler cache (US$ por milhão de tokens), pela página oficial de 09/11/2026
        "claude-fable-5-1": ("10", "50", "0.25"),  # leitura 0,025×
        "claude-opus-5-5": ("4", "20", "0.20"),  # leitura 0,05×
        "claude-sonnet-5-5": ("2", "10", "0.10"),  # leitura 0,05× (a referência local dizia 0,20)
        "claude-haiku-5-5": ("0.10", "0.50", "0.01"),
        "claude-opus-5": ("5", "25", "0.50"),
        "claude-opus-4-8": ("5", "25", "0.50"),
        "claude-sonnet-5": ("2", "10", "0.20"),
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
        ("claude-sonnet-5-5", "cache_read", 100_000),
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
    # 300×2 + 900×10 + 15.000×0,10 + 1.200×2,5 = 600 + 9.000 + 1.500 + 3.000 micro-dólares
    assert cost_micro_usd("claude-sonnet-5-5", usage) == 14_100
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


# ---------- call_cost: todas as rodadas de usage.iterations, cada uma no preço do próprio modelo ----------


def _usage(inp: int = 0, out: int = 0, read: int = 0, write: int = 0, **extra) -> SimpleNamespace:
    return SimpleNamespace(
        input_tokens=inp, output_tokens=out, cache_read_input_tokens=read, cache_creation_input_tokens=write, **extra
    )


def _item(kind: str, inp: int, out: int, model: str | None = None, read: int = 0, write: int = 0, **extra):
    fields = {"type": kind, **({"model": model} if model else {}), **extra}
    return _usage(inp, out, read, write, **fields)


def _probe(**top_extra) -> SimpleNamespace:
    """A sonda de 09/11/2026: Haiku 5.5 executor, Sonnet 5.5 conselheiro, sem cache."""
    iterations = [
        _item("message", 1_327, 170),
        _item("advisor_message", 3_063, 1_819, model="claude-sonnet-5-5"),
        _item("message", 2_248, 112),
    ]
    return _usage(1_327 + 2_248, 170 + 112, iterations=iterations, **top_extra)


def test_golden_case_from_the_advisor_probe() -> None:
    cost = pricing.call_cost(_probe(), requested="claude-haiku-5-5", served="claude-haiku-5-5")
    assert (cost.total_micro, cost.advisor_micro, cost.executor_micro, cost.other_micro) == (24_815, 24_316, 499, 0)
    assert (cost.advisor_calls, cost.advisor_model) == (1, "claude-sonnet-5-5")
    assert cost.advisor_tokens == TokenUsage(input=3_063, output=1_819)
    assert [(item.type, item.model, item.micro_usd) for item in cost.items] == [
        ("message", "claude-haiku-5-5", 218),  # 1.327 × 0,10 + 170 × 0,50 = 217,7
        ("advisor_message", "claude-sonnet-5-5", 24_316),  # 3.063 × 2 + 1.819 × 10
        ("message", "claude-haiku-5-5", 281),  # 2.248 × 0,10 + 112 × 0,50 = 280,8
    ]
    assert cost.unpriced_models == ()
    # O jeito de antes (só o `usage` de cima) registrava 499 micro-dólares de uma chamada de 24.815.
    assert cost_micro_usd("claude-haiku-5-5", usage_from_api(_probe())) == 499


def test_batch_halves_every_round() -> None:
    cost = pricing.call_cost(_probe(), requested="claude-haiku-5-5", served="claude-haiku-5-5", batch=True)
    assert [item.micro_usd for item in cost.items] == [109, 12_158, 140]
    assert (cost.total_micro, cost.advisor_micro, cost.executor_micro) == (12_407, 12_158, 249)


def test_the_haiku_step_counts_per_round() -> None:
    # A primeira rodada passa de 100 mil tokens (5×); a segunda fica no degrau de baixo.
    iterations = [_item("message", 60_000, 100, read=45_000), _item("message", 1_000, 50)]
    usage = _usage(61_000, 150, read=45_000, iterations=iterations)
    cost = pricing.call_cost(usage, requested="claude-haiku-5-5", served="claude-haiku-5-5")
    assert [item.micro_usd for item in cost.items] == [
        round(60_000 * 0.50 + 100 * 2.50 + 45_000 * 0.05),
        round(1_000 * 0.10 + 50 * 0.50),
    ]


def test_cache_writes_follow_each_round_or_the_top_level_share() -> None:
    # O executor sem detalhe por duração usa a proporção do `usage` de cima (aqui, 3/4 em 1 hora); o conselheiro, a
    # duração configurada para ele.
    iterations = [
        _item("message", 100, 10, write=800),
        _item("advisor_message", 900, 300, model="claude-sonnet-5-5", write=1_000),
    ]
    split = SimpleNamespace(ephemeral_5m_input_tokens=200, ephemeral_1h_input_tokens=600)
    usage = _usage(100, 10, write=800, iterations=iterations, cache_creation=split)
    cost = pricing.call_cost(
        usage,
        requested="claude-haiku-5-5",
        served="claude-haiku-5-5",
        advisor_model="claude-sonnet-5-5",
        advisor_cache_ttl="1h",
    )
    executor, advisor = cost.items
    assert (executor.tokens.cache_write_5m, executor.tokens.cache_write_1h) == (200, 600)
    assert (advisor.tokens.cache_write_5m, advisor.tokens.cache_write_1h) == (0, 1_000)
    assert advisor.micro_usd == 900 * 2 + 300 * 10 + 1_000 * 4
    # Com o detalhe na própria rodada, vale o dela.
    own_split = SimpleNamespace(ephemeral_5m_input_tokens=10, ephemeral_1h_input_tokens=0)
    top_split = SimpleNamespace(ephemeral_5m_input_tokens=0, ephemeral_1h_input_tokens=10)
    usage = _usage(0, 0, write=10, iterations=[_item("message", 0, 0, write=10, cache_creation=own_split)],
                   cache_creation=top_split)
    [item] = pricing.call_cost(usage, requested="claude-haiku-5-5", served=None).items
    assert (item.tokens.cache_write_5m, item.tokens.cache_write_1h) == (10, 0)


def test_the_server_fallback_counts_the_declined_attempt_apart() -> None:
    iterations = [
        _item("message", 1_000, 10, model="claude-opus-5-5"),
        _item("fallback_message", 120, 40, model="claude-opus-5"),
    ]
    cost = pricing.call_cost(_usage(120, 40, iterations=iterations), requested="claude-opus-5-5", served="claude-opus-5")
    assert cost.executor_micro == 120 * 5 + 40 * 25  # quem respondeu
    assert cost.other_micro == 1_000 * 4 + 10 * 20  # a tentativa recusada também foi cobrada
    assert cost.total_micro == cost.executor_micro + cost.other_micro and cost.advisor_calls == 0


def test_never_zero_in_silence(caplog) -> None:
    iterations = [
        _item("message", 100, 10),
        _item("rodada_nova", 50, 5),  # um tipo que ainda não existe: preço do modelo pedido, com aviso
        _item("advisor_message", 200, 20),  # sem modelo: o do conselheiro configurado, com aviso
    ]
    with caplog.at_level("WARNING", logger=pricing.__name__):
        cost = pricing.call_cost(
            _usage(100, 10, iterations=iterations),
            requested="claude-haiku-5-5",
            served=None,
            advisor_model="claude-sonnet-5-5",
        )
    assert [item.micro_usd for item in cost.items] == [15, round(50 * 0.10 + 5 * 0.50), 200 * 2 + 20 * 10]
    assert cost.other_micro == 8 and cost.advisor_micro == 600
    assert "unknown type=rodada_nova" in caplog.text and "advisor iteration without model" in caplog.text
    # Sem preço nenhum: a rodada fica fora da conta, mas o nome do modelo volta para o log avisar.
    unknown = [_item("advisor_message", 200, 20, model="claude-modelo-novo")]
    cost = pricing.call_cost(_usage(0, 0, iterations=unknown), requested="claude-haiku-5-5", served=None)
    assert (cost.total_micro, cost.unpriced_models) == (0, ("claude-modelo-novo",))


def test_rounds_that_do_not_add_up_to_the_top_level_are_logged(caplog) -> None:
    usage = _probe()
    usage.input_tokens = 9_999  # o de cima não bate com a soma das rodadas do executor
    with caplog.at_level("WARNING", logger=pricing.__name__):
        cost = pricing.call_cost(usage, requested="claude-haiku-5-5", served="claude-haiku-5-5")
    assert cost.total_micro == 24_815  # a conta segue pelas rodadas
    assert "ai usage iterations mismatch" in caplog.text
    caplog.clear()
    with caplog.at_level("WARNING", logger=pricing.__name__):
        pricing.call_cost(_probe(), requested="claude-haiku-5-5", served="claude-haiku-5-5")
    assert "mismatch" not in caplog.text


def test_without_rounds_the_top_level_is_priced_on_the_model_that_answered() -> None:
    usage = _usage(120, 40)
    assert pricing.call_cost(usage, requested="claude-opus-5-5", served="claude-opus-5").total_micro == 120 * 5 + 40 * 25
    # Um id datado tem o preço do modelo sem a data; um nome desconhecido cai no modelo pedido.
    dated = pricing.call_cost(usage, requested="claude-opus-5-5", served="claude-haiku-5-5-20261101")
    assert dated.total_micro == round(120 * 0.10 + 40 * 0.50)
    assert pricing.call_cost(usage, requested="claude-opus-5-5", served="served-model").total_micro == 120 * 4 + 40 * 20
    nothing = pricing.call_cost(usage, requested="modelo-do-ambiente", served="served-model")
    assert (nothing.total_micro, nothing.unpriced_models) == (0, ("modelo-do-ambiente",))
    assert pricing.priced_model("claude-sonnet-5-5@20261101") == "claude-sonnet-5-5"
    assert pricing.priced_model(None) is None and pricing.priced_model("gpt") is None


def test_web_search_counts_once_even_with_rounds() -> None:
    iterations = [_item("message", 100, 10), _item("message", 100, 10)]
    usage = _usage(200, 20, iterations=iterations, server_tool_use=SimpleNamespace(web_search_requests=2))
    cost = pricing.call_cost(usage, requested="claude-haiku-5-5", served="claude-haiku-5-5", batch=True)
    assert cost.total_micro == 2 * round((100 * 0.10 + 10 * 0.50) / 2) + 2 * pricing.WEB_SEARCH_MICRO_USD
