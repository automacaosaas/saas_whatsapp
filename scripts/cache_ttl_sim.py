"""Vale deixar a foto da empresa 1 hora no cache na conversa com o dono? A conta com os dados de verdade, sem IA.

A foto é congelada por conversa (o mesmo texto do começo ao fim): a entrada dela no cache só volta dentro da mesma
conversa. Com 5 minutos, uma pausa de 5 a 60 minutos entre duas mensagens do dono grava a foto de novo (1,25× a
entrada); com 1 hora, essa pausa lê do cache (0,05× no Sonnet 5.5, 0,1× no Haiku 5.5), mas cada gravação custa 2× (no
começo da conversa e depois de cada pausa de mais de 1 hora). Por conversa, 1 hora paga quando

    pausas de 5 a 60 min × (1,25 − leitura) > 0,75 × (1 + pausas de mais de 1 hora)

(sem pausas longas: 0,63 pausa de 5 a 60 minutos por conversa no Sonnet). Lê só os horários das mensagens do dono
(agent_messages: conversa, papel e hora; nunca o texto). O histórico da conversa fica 5 minutos nos dois casos.

    python scripts/cache_ttl_sim.py                       # últimos 14 dias, no banco do .env (DATABASE_URL)
    python scripts/cache_ttl_sim.py --days 28 --json
    python scripts/cache_ttl_sim.py --database-url sqlite:///caminho/para/outro.db --snapshot-tokens 3000

Decisão (docs/MIRA_IA_EVOLUCAO.md, anexo A.5): com 2 semanas de dados e "1 hora paga", pôr owner_chat em
AI_CACHE_COMPANY_1H_TASKS (sem mexer no código); senão, a foto fica 5 minutos.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models.business_brain import AgentMessage  # noqa: E402
from app.services.business import pricing  # noqa: E402
from app.utils.datetime_utils import now_utc  # noqa: E402

SHORT = timedelta(minutes=5)
LONG = timedelta(hours=1)
WRITE_5M, WRITE_1H = Decimal("1.25"), Decimal("2")
DEFAULT_SNAPSHOT_TOKENS = 2_500  # a foto típica de uma empresa no piloto (estudo de 09/11/2026)
DEFAULT_MODEL = "claude-sonnet-5-5"  # a conversa do dono nos planos pagos


@dataclass
class Result:
    days: int
    conversations: int
    turns: int
    pauses_5_to_60: int
    pauses_over_60: int
    pauses_per_conversation: float
    break_even_per_conversation: float
    snapshot_tokens: int
    model: str
    month_saving_usd: float  # positivo: 1 hora economiza; negativo: custa mais (no ritmo do período)
    one_hour_pays: bool


def owner_turn_times(db: Session, since: datetime) -> dict[str, list[datetime]]:
    """A hora de cada mensagem do dono, por conversa (só conversa, papel e hora: nunca o texto)."""
    rows = db.execute(
        select(AgentMessage.thread_id, AgentMessage.created_at)
        .where(AgentMessage.role == "user", AgentMessage.created_at >= since)
        .order_by(AgentMessage.thread_id, AgentMessage.created_at)
    )
    times: dict[str, list[datetime]] = defaultdict(list)
    for thread_id, created_at in rows:
        if created_at is not None:
            times[thread_id].append(created_at)
    return dict(times)


def simulate(
    times: dict[str, list[datetime]],
    *,
    days: int,
    snapshot_tokens: int = DEFAULT_SNAPSHOT_TOKENS,
    model: str = DEFAULT_MODEL,
) -> Result:
    price = pricing.PRICES[model]
    read = price.cache_read / price.input  # 0,05 no Sonnet 5.5
    mid = long = turns = 0
    for stamps in times.values():
        turns += len(stamps)
        for before, after in zip(stamps, stamps[1:]):
            gap = after - before
            if SHORT < gap <= LONG:
                mid += 1
            elif gap > LONG:
                long += 1
    conversations = len(times)
    # Em unidades da entrada da foto: o que 1 hora economiza menos o que ela custa a mais, no período todo.
    saved = Decimal(mid) * (WRITE_5M - read)
    extra = (WRITE_1H - WRITE_5M) * Decimal(conversations + long)
    per_conversation = mid / conversations if conversations else 0.0
    break_even = 0.0
    if conversations:
        break_even = float((WRITE_1H - WRITE_5M) * (1 + Decimal(long) / conversations) / (WRITE_5M - read))
    net_usd = (saved - extra) * snapshot_tokens * price.input / 1_000_000
    month = float(net_usd * Decimal(30) / Decimal(max(1, days)))
    return Result(
        days=days,
        conversations=conversations,
        turns=turns,
        pauses_5_to_60=mid,
        pauses_over_60=long,
        pauses_per_conversation=round(per_conversation, 3),
        break_even_per_conversation=round(break_even, 3),
        snapshot_tokens=snapshot_tokens,
        model=model,
        month_saving_usd=round(month, 4),
        one_hour_pays=conversations > 0 and saved > extra,
    )


def render(result: Result) -> str:
    if not result.conversations:
        return f"Nenhuma conversa com o dono nos últimos {result.days} dias: nada a decidir (a foto fica 5 minutos)."
    verdict = (
        "1 hora PAGA: ponha owner_chat em AI_CACHE_COMPANY_1H_TASKS."
        if result.one_hour_pays
        else "1 hora NÃO paga: a foto fica 5 minutos."
    )
    saving = result.month_saving_usd
    money = f"economiza ~US$ {saving:.4f}" if saving >= 0 else f"custaria ~US$ {-saving:.4f} a mais"
    return "\n".join(
        [
            f"Foto da empresa na conversa com o dono · últimos {result.days} dias · {result.model}",
            f"  {result.conversations} conversas, {result.turns} mensagens do dono",
            f"  pausas de 5 a 60 min: {result.pauses_5_to_60} ({result.pauses_per_conversation:.2f} por conversa; "
            f"empata em {result.break_even_per_conversation:.2f})",
            f"  pausas de mais de 1 hora: {result.pauses_over_60}",
            f"  com a foto de {result.snapshot_tokens} tokens, 1 hora {money} por mês, no ritmo do período",
            verdict,
        ]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A foto do dono vale 1 hora no cache? (sem IA, só horários)")
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--snapshot-tokens", type=int, default=DEFAULT_SNAPSHOT_TOKENS)
    parser.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(pricing.PRICES))
    parser.add_argument("--database-url", help="banco a ler (padrão: DATABASE_URL do .env)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.days < 1 or args.snapshot_tokens < 1:
        parser.error("use --days e --snapshot-tokens maiores que zero")

    from app.core.config import settings
    from app.core.database import build_engine

    engine = build_engine(args.database_url or settings.database_url)
    try:
        with Session(engine) as db:
            times = owner_turn_times(db, now_utc() - timedelta(days=args.days))
    finally:
        engine.dispose()
    result = simulate(times, days=args.days, snapshot_tokens=args.snapshot_tokens, model=args.model)
    print(json.dumps(asdict(result), ensure_ascii=False, indent=2) if args.json else render(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
