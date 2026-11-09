"""Confere com a API de verdade que o cache em camadas funciona (F1.1). Só roda com ANTHROPIC_API_KEY.

Monta um pedido de resposta a cliente como o servidor monta (instruções fixas e a foto pública de uma empresa de
exemplo, cada uma com a sua marca de cache), manda duas vezes, idêntico byte a byte, e mostra os quatro medidores de
cada resposta: entrada fora do cache, gravação no cache, leitura do cache e saída. Sai com erro (1) se a segunda
resposta não leu nada do cache. Gasta tokens de verdade: duas respostas curtas do modelo da tarefa (no padrão, o
Haiku 5.5, bem menos de US$ 0,01).

    python scripts/check_cache.py

Sem a chave, não chama nada e sai com 2.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings  # noqa: E402
from app.services.business import ai_router, pricing  # noqa: E402
from app.services.business.assist import REPLY_SCHEMA, REPLY_SYSTEM  # noqa: E402

NO_KEY = "Sem ANTHROPIC_API_KEY: nada a conferir (este teste gasta tokens de verdade e só roda com a chave)."

# Uma empresa de exemplo, inventada: o bastante para o prefixo passar dos 512 tokens que o cache exige.
_EXAMPLE_FACTS = [
    "Padaria e confeitaria de bairro, aberta desde 1998",
    "Pão francês fresquinho a cada 2 horas, das 6h às 18h",
    "Atende de segunda a sábado, das 6h às 20h; domingo, das 7h às 13h",
    "Bolos de aniversário sob encomenda, com 48 horas de antecedência",
    "Sabores de bolo: chocolate, ninho com morango, coco, prestígio e cenoura com chocolate",
    "Salgados para festa: coxinha, quibe, risole de queijo e esfiha de carne",
    "Pedido mínimo de salgados para festa: 50 unidades",
    "Café da manhã no balcão, com pão na chapa, misto quente e café coado",
    "Pães especiais: integral, australiano, de fermentação natural e de queijo",
    "Tem opções sem lactose: pão de forma e dois sabores de bolo",
    "Não tem opções sem glúten",
    "Entrega em até 3 km, das 8h às 18h, pelo WhatsApp",
    "Retirada no balcão sem custo",
    "Aceita Pix, cartão de crédito e débito e dinheiro",
    "Endereço: Rua das Flores, 120, Centro",
    "Tom de voz: acolhedor, simples e animado, sem formalidade",
    "Encomendas de Natal abrem em 1º de dezembro: panetone da casa e chocotone",
    "Kit café da tarde para 4 pessoas, com bolo, pão de queijo e suco",
    "Pão de queijo feito na casa, assado na hora",
    "Sonhos recheados de creme e de doce de leite, às sextas e aos sábados",
    "Torta salgada de frango com catupiry, inteira ou em fatias",
    "Docinhos de festa: brigadeiro, beijinho e cajuzinho, a partir de 100 unidades",
    "Mesa para 12 pessoas no salão, para café da manhã",
    "Estacionamento na rua, em frente à padaria",
]
EXAMPLE_SNAPSHOT = "\n".join(
    [
        "Empresa: Padaria Exemplo",
        "# Cérebro da empresa (foto v1, versão pública)",
        "## Identidade",
        *[f"- {fact}" for fact in _EXAMPLE_FACTS],
        "## Canais",
        "- WhatsApp (11) 90000-0000",
        "## Financeiro",
        "- Aceita Pix, cartão e dinheiro",
    ]
)
EXAMPLE_TURN = (
    "Nome do cliente: Ana\n<conversa>\nCliente: Oi! Vocês fazem bolo de aniversário de ninho com morango?\n</conversa>\n"
    "Escreva a próxima mensagem do atendimento para esse cliente."
)


def build_request() -> tuple[ai_router.Route, dict[str, Any]]:
    route = ai_router.route("customer_reply")
    kwargs = ai_router.request_kwargs(
        route,
        system_fixed=REPLY_SYSTEM,
        context=None,
        snapshot=EXAMPLE_SNAPSHOT,
        messages=[{"role": "user", "content": EXAMPLE_TURN}],
        schema=REPLY_SCHEMA,
    )
    return route, kwargs


def _meters(response: Any) -> pricing.TokenUsage:
    return pricing.usage_from_api(response.usage)


def _line(label: str, model: str, usage: pricing.TokenUsage) -> str:
    cost = pricing.cost_micro_usd(model, usage) or 0
    return (
        f"{label}: entrada {usage.input}, gravou no cache {usage.cache_write_5m + usage.cache_write_1h}, "
        f"leu do cache {usage.cache_read}, saída {usage.output} (US$ {pricing.usd(cost):.6f})"
    )


def main(argv: list[str] | None = None) -> int:
    if not settings.anthropic_api_key:
        print(NO_KEY)
        return 2
    route, kwargs = build_request()
    client = ai_router.make_client(route.tier)
    first = client.beta.messages.create(**kwargs)
    second = client.beta.messages.create(**kwargs)
    model = second.model if isinstance(second.model, str) and second.model in pricing.PRICES else route.model
    print(f"Tarefa customer_reply no modelo {route.model}: duas chamadas idênticas.")
    print(_line("1ª", model, _meters(first)))
    print(_line("2ª", model, _meters(second)))
    if _meters(second).cache_read == 0:
        print("Falhou: a segunda chamada não leu nada do cache. Confira se algo muda no começo do pedido.")
        return 1
    share = pricing.cache_read_share(_meters(second)) or 0
    print(f"Certo: a segunda chamada leu {share * 100:.0f}% da entrada do cache.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
