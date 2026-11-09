"""Relatório de custo de IA da Mira (F1.1): por empresa, por tarefa e quanto da entrada saiu do cache.

Lê só a tabela ai_usage (que nunca guarda o conteúdo das conversas) com o plano e o nome de cada empresa.

    python scripts/cost_report.py                        # mês de agora (São Paulo), no banco do .env (DATABASE_URL)
    python scripts/cost_report.py --month 2026-11
    python scripts/cost_report.py --database-url sqlite:///caminho/para/outro.db --json

Valores em US$ (preços da tabela de app/services/business/pricing.py) e em R$ no câmbio das contas do plano. O
alarme marca a empresa cujo custo de IA no mês passou de 50% do preço do plano (docs/MIRA_BRAIN_PLAN.md §5.4). A meta
de cache é ler 80% ou mais da entrada do cache; abaixo disso, algo está quebrando o prefixo.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import case, func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models.account import Account  # noqa: E402
from app.models.ai_usage import AIUsage  # noqa: E402
from app.models.workspace import Workspace  # noqa: E402
from app.services.business import plans, pricing, quota  # noqa: E402

ALARM_SHARE = Decimal("0.5")  # custo de IA acima de 50% do preço do plano
CACHE_TARGET = 0.8


def month_bounds(period: str) -> tuple[datetime, datetime]:
    """Começo e fim (exclusivo) do mês "AAAA-MM" em São Paulo."""
    year, month = int(period[:4]), int(period[5:7])
    start = datetime(year, month, 1, tzinfo=quota.TIMEZONE)
    end = datetime(year + (month == 12), month % 12 + 1, 1, tzinfo=quota.TIMEZONE)
    return start, end


def _tokens(row: Any) -> pricing.TokenUsage:
    return pricing.TokenUsage(
        input=int(row.input_tokens or 0),
        output=int(row.output_tokens or 0),
        cache_read=int(row.cache_read or 0),
        cache_write_5m=int(row.cache_write_5m or 0),
        cache_write_1h=int(row.cache_write_1h or 0),
    )


def _sums() -> list[Any]:
    return [
        func.count(AIUsage.id).label("calls"),
        func.coalesce(func.sum(AIUsage.cost_micro_usd), 0).label("cost"),
        func.coalesce(func.sum(AIUsage.input_tokens), 0).label("input_tokens"),
        func.coalesce(func.sum(AIUsage.output_tokens), 0).label("output_tokens"),
        func.coalesce(func.sum(AIUsage.cache_read_tokens), 0).label("cache_read"),
        func.coalesce(func.sum(AIUsage.cache_write_5m_tokens), 0).label("cache_write_5m"),
        func.coalesce(func.sum(AIUsage.cache_write_1h_tokens), 0).label("cache_write_1h"),
        func.coalesce(func.sum(case((AIUsage.outcome != "ok", 1), else_=0)), 0).label("failures"),
    ]


def _share(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


def build_report(db: Session, period: str) -> dict:
    start, end = month_bounds(period)
    in_month = (AIUsage.created_at >= start, AIUsage.created_at < end)

    accounts = (
        select(AIUsage.workspace_id, Workspace.name, Account.plan, *_sums())
        .outerjoin(Workspace, Workspace.id == AIUsage.workspace_id)
        .outerjoin(Account, Account.workspace_id == AIUsage.workspace_id)
        .where(*in_month)
        .group_by(AIUsage.workspace_id, Workspace.name, Account.plan)
        .order_by(func.sum(AIUsage.cost_micro_usd).desc())
    )
    companies = []
    for row in db.execute(accounts):
        price_cents = plans.MONTHLY_PRICE_CENTS.get(row.plan or "", 0)
        cost_brl = pricing.brl(int(row.cost))
        share = (cost_brl * 100 / Decimal(price_cents)) if price_cents else None  # fração do preço do plano
        companies.append(
            {
                "workspaceId": row.workspace_id,
                "name": row.name,
                "plan": row.plan,
                "calls": int(row.calls),
                "failures": int(row.failures),
                "costMicroUsd": int(row.cost),
                "costBrl": str(cost_brl),
                "planShare": None if share is None else float(share.quantize(Decimal("0.0001"), ROUND_HALF_UP)),
                "cacheReadShare": _share(pricing.cache_read_share(_tokens(row))),
                "alarm": share is not None and share >= ALARM_SHARE,
            }
        )

    by_task = (
        select(AIUsage.task, *_sums()).where(*in_month).group_by(AIUsage.task).order_by(AIUsage.task)
    )
    tasks = []
    for row in db.execute(by_task):
        tasks.append(
            {
                "task": row.task,
                "calls": int(row.calls),
                "failures": int(row.failures),
                "costMicroUsd": int(row.cost),
                "costBrl": str(pricing.brl(int(row.cost))),
                "cacheReadShare": _share(pricing.cache_read_share(_tokens(row))),
            }
        )

    total_row = db.execute(select(*_sums()).where(*in_month)).one()
    return {
        "period": period,
        "pricesAsOf": pricing.PRICES_AS_OF.isoformat(),
        "brlPerUsd": str(pricing.BRL_PER_USD),
        "total": {
            "calls": int(total_row.calls),
            "failures": int(total_row.failures),
            "costMicroUsd": int(total_row.cost),
            "costBrl": str(pricing.brl(int(total_row.cost))),
            "cacheReadShare": _share(pricing.cache_read_share(_tokens(total_row))),
        },
        "companies": companies,
        "tasks": tasks,
        "alarms": [c["workspaceId"] for c in companies if c["alarm"]],
    }


def _usd(micro: int) -> str:
    return f"{pricing.usd(micro):.4f}"


def _pct(share: float | None) -> str:
    return "—" if share is None else f"{share * 100:.0f}%"


def render(report: dict) -> str:
    month = f"{plans.month_name(report['period'])} de {report['period'][:4]}"
    lines = [
        f"Custo de IA · {month}",
        f"(preços de {report['pricesAsOf']}; US$ 1 = R$ {report['brlPerUsd'].replace('.', ',')})",
        "",
        "Por empresa",
        f"  {'Empresa':<28} {'Plano':<7} {'Chamadas':>8} {'Falhas':>6} {'US$':>10} {'R$':>9} {'% plano':>8} {'Cache':>6}",
    ]
    for c in report["companies"]:
        name = f"#{c['workspaceId']} {c['name'] or '(sem empresa)'}"[:28]
        plan = plans.PLAN_NAMES.get(c["plan"] or "", "—")
        flag = "  ← mais de 50% do plano" if c["alarm"] else ""
        lines.append(
            f"  {name:<28} {plan:<7} {c['calls']:>8} {c['failures']:>6} {_usd(c['costMicroUsd']):>10} "
            f"{c['costBrl'].replace('.', ','):>9} {_pct(c['planShare']):>8} "
            f"{_pct(c['cacheReadShare']):>6}{flag}"
        )
    if not report["companies"]:
        lines.append("  Nenhuma chamada de IA neste mês.")
    lines += ["", "Por tarefa", f"  {'Tarefa':<18} {'Chamadas':>8} {'Falhas':>6} {'US$':>10} {'R$':>9} {'Cache':>6}"]
    for t in report["tasks"]:
        lines.append(
            f"  {t['task']:<18} {t['calls']:>8} {t['failures']:>6} {_usd(t['costMicroUsd']):>10} "
            f"{t['costBrl'].replace('.', ','):>9} {_pct(t['cacheReadShare']):>6}"
        )
    total = report["total"]
    cache = total["cacheReadShare"]
    lines += [
        "",
        f"Total: {total['calls']} chamadas, US$ {_usd(total['costMicroUsd'])} (R$ {total['costBrl'].replace('.', ',')}); "
        f"entrada lida do cache: {_pct(cache)}.",
    ]
    if cache is not None and cache < CACHE_TARGET:
        lines.append("Atenção: menos de 80% da entrada saiu do cache. Algo pode estar quebrando o prefixo.")
    if report["alarms"]:
        lines.append(f"Alarme: {len(report['alarms'])} empresa(s) com custo de IA acima de 50% do preço do plano.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Custo de IA da Mira por empresa e por tarefa.")
    parser.add_argument("--month", help="mês AAAA-MM (padrão: o mês de agora em São Paulo)")
    parser.add_argument("--database-url", help="banco a ler (padrão: DATABASE_URL do .env)")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    args = parser.parse_args(argv)

    period = args.month or quota.period_for()
    if len(period) != 7 or period[4] != "-" or not (period[:4] + period[5:]).isdigit() or not 1 <= int(period[5:]) <= 12:
        parser.error("use o mês no formato AAAA-MM")

    from app.core.config import settings
    from app.core.database import build_engine

    engine = build_engine(args.database_url or settings.database_url)
    try:
        with Session(engine) as db:
            report = build_report(db, period)
    finally:
        engine.dispose()
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
