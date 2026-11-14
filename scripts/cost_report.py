"""Relatório de custo de IA da Luvela (F1.1): por empresa, por tarefa e quanto da entrada saiu do cache.

Lê só as tabelas ai_usage (que nunca guarda o conteúdo das conversas), ai_spend_counters e ai_batch_items (só números),
com o plano e o nome de cada empresa.

    python scripts/cost_report.py                        # mês de agora (São Paulo), no banco do .env (DATABASE_URL)
    python scripts/cost_report.py --month 2026-11
    python scripts/cost_report.py --database-url sqlite:///caminho/para/outro.db --json

Valores em US$ (preços da tabela de app/services/business/pricing.py) e em R$ no câmbio das contas do plano. O
alarme marca a empresa cujo custo de IA no mês passou de 50% do preço do plano (docs/MIRA_BRAIN_PLAN.md §5.4). A meta
de cache é ler 80% ou mais da entrada do cache; abaixo disso, algo está quebrando o prefixo.

A IA que evolui (docs/MIRA_IA_EVOLUCAO.md, anexo A.9) acrescenta: a parte do conselheiro e a taxa de consulta (das
chamadas que tinham o conselheiro no pedido, quantas consultaram), a taxa da escada na resposta a cliente (quantas
subiram do Haiku para o Sonnet), quanto foi em lote, o gasto por origem (pedido, segundo plano, avaliação) e o nível do
orçamento do mês (os mesmos limites de AI_BUDGET_*_PERCENT que o freio usa).

A lua do mês (app/services/business/spend.py, tabela workspace_spend_counters): por empresa, quanto da lua já foi
(pode passar de 100% no modo econômico), o custo de verdade do mês (o que enche a lua + carrosséis + atendimentos +
o custo da Luvela, com a voz do Deepgram) contra o preço do plano (o alarme de 50% usa este custo quando a empresa tem
o contador do mês) e a soma das luas pagas contra AI_MONTHLY_BUDGET_USD (que precisa cobrir o uso esperado delas, de
40% a 50%, mais o aquecimento do cache e o segundo plano). Só para a equipe: aqui aparece dinheiro.

As chamadas que falharam (recusa, saída inválida ou cortada, site que não deu para ler) ficam por nossa conta só até a
cortesia do mês de cada empresa, 5% do incluído dela; depois disso contam na lua. O relatório mostra, por empresa,
quanto da cortesia já foi usado (o cliente nunca vê isso). A porcentagem da lua aqui é sempre a de verdade, mesmo com
USAGE_METER_ENFORCED=false (a tela, nesse caso, para em 99%).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import case, func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.models.account import Account  # noqa: E402
from app.models.ai_usage import AI_ORIGINS, AISpendCounter, AIUsage, WorkspaceSpendCounter  # noqa: E402
from app.models.workspace import Workspace  # noqa: E402
from app.services.business import ai_budget, ai_router, plans, pricing, quota, spend  # noqa: E402

ALARM_SHARE = Decimal("0.5")  # custo de IA acima de 50% do preço do plano
CACHE_TARGET = 0.8
# O uso esperado das luas pagas no mês (o perfil típico enche ~54% a 59%; a média das contas fica em 40% a 50%).
EXPECTED_MOON_USE = (40, 50)
PAID_PLANS = ("pro", "studio")
ORIGIN_NAMES = {"request": "pedido", "background": "segundo plano", "eval": "avaliação"}
LEVEL_NAMES = {
    "ok": "ok", "warn": "aviso", "soft_stop": "parada parcial", "hard_stop": "parada total", "unset": "sem valor",
}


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


def _advisor_sums() -> list[Any]:
    """O conselheiro: as chamadas com ele no pedido (advisor_model preenchido), as que consultaram, as consultas e o
    custo (o dele e o total dessas chamadas)."""
    attached = AIUsage.advisor_model.is_not(None)
    batch = AIUsage.batch.is_(True)
    return [
        func.coalesce(func.sum(case((attached, 1), else_=0)), 0).label("attached"),
        func.coalesce(func.sum(case((AIUsage.advisor_calls > 0, 1), else_=0)), 0).label("consulted"),
        func.coalesce(func.sum(AIUsage.advisor_calls), 0).label("consultations"),
        func.coalesce(func.sum(AIUsage.advisor_cost_micro_usd), 0).label("advisor_cost"),
        func.coalesce(func.sum(case((attached, AIUsage.cost_micro_usd), else_=0)), 0).label("attached_cost"),
        func.coalesce(func.sum(case((batch, AIUsage.cost_micro_usd), else_=0)), 0).label("batch_cost"),
        func.coalesce(func.sum(case((batch, 1), else_=0)), 0).label("batch_calls"),
    ]


def _share(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


def _ratio(part: int, whole: int) -> float | None:
    return _share(part / whole) if whole else None


def budget_level(spent_micro: int, budget_micro: int) -> str:
    """O nível do mês pelos mesmos limites do freio (AI_BUDGET_WARN/SOFT_STOP/HARD_STOP_PERCENT). Orçamento zero (o
    padrão até o Luiz decidir): "unset", sem níveis (como app/services/business/ai_budget.py: quem espera segue; o
    segundo plano e as avaliações não rodam)."""
    if budget_micro <= 0:
        return "unset"
    percent = spent_micro * 100 / budget_micro
    if percent >= settings.ai_budget_hard_stop_percent:
        return "hard_stop"
    if percent >= settings.ai_budget_soft_stop_percent:
        return "soft_stop"
    if percent >= settings.ai_budget_warn_percent:
        return "warn"
    return "ok"


def _budget(db: Session, period: str, usage_total: int) -> dict[str, Any]:
    """O gasto do mês contra AI_MONTHLY_BUDGET_USD. A fonte é ai_spend_counters (que continua certo depois que uma
    empresa apaga a conta); sem contador ainda, a soma de ai_usage. As reservas dos lotes abertos são as de agora."""
    counter = db.scalar(
        select(AISpendCounter.micro_usd).where(AISpendCounter.period == period, AISpendCounter.scope == "all")
    )
    spent = int(counter) if counter is not None else usage_total
    reserved = ai_budget.open_reservations_micro(db)  # os itens abertos e recentes (os esquecidos não seguram nada)
    budget = settings.ai_monthly_budget_micro_usd
    return {
        "budgetMicroUsd": budget,
        "spentMicroUsd": spent,
        "source": "ai_spend_counters" if counter is not None else "ai_usage",
        "openReservationsMicroUsd": reserved,
        "share": _ratio(spent, budget),
        "level": budget_level(spent, budget),
    }


def _cascade(db: Session, in_month: tuple[Any, ...]) -> dict[str, Any]:
    """A escada da resposta a cliente: quantas respostas subiram do primeiro degrau para o segundo (pelos modelos que
    o ambiente usa agora)."""
    first = ai_router.route("customer_reply").model
    second = ai_router.route("customer_reply", escalated=True).model
    counts = dict(
        db.execute(
            select(AIUsage.model_requested, func.count(AIUsage.id))
            .where(*in_month, AIUsage.task == "customer_reply", AIUsage.model_requested.in_([first, second]))
            .group_by(AIUsage.model_requested)
        ).all()
    )
    firsts = int(counts.get(first, 0))
    seconds = int(counts.get(second, 0)) if second != first else 0
    return {
        "firstModel": first,
        "secondModel": second,
        "first": firsts,
        "second": seconds,
        "rate": _ratio(seconds, firsts),
    }


def _moon(db: Session, counter: WorkspaceSpendCounter, plan: str | None) -> dict[str, Any]:
    """A lua do mês de uma empresa, pela linha do contador: quanto já foi (sem o teto de 100% da tela), o estado e o
    custo de verdade do mês (counted + creation + customer + system)."""
    real = counter.counted_micro_usd + counter.creation_micro_usd + counter.customer_micro_usd + counter.system_micro_usd
    moon: dict[str, Any] = {
        "countedMicroUsd": counter.counted_micro_usd,
        "voiceMicroUsd": counter.voice_micro_usd,
        "creationMicroUsd": counter.creation_micro_usd,
        "customerMicroUsd": counter.customer_micro_usd,
        "systemMicroUsd": counter.system_micro_usd,
        "realMicroUsd": real,
        "allowanceMicroUsd": None,
        "hardCapMicroUsd": None,
        "percent": None,
        "state": None,
        "overCap": False,
        # A cortesia das chamadas que falharam: o que ficou por nossa conta no mês (já dentro de systemMicroUsd), o
        # limite (5% do incluído) e a fração usada. Usada inteira: a próxima falha da empresa já conta na lua.
        "courtesyMicroUsd": counter.courtesy_micro_usd,
        "courtesyLimitMicroUsd": None,
        "courtesyShare": None,
        "courtesyUsedUp": False,
    }
    if plan in plans.PLAN_ALLOWANCE_MICRO_USD:
        allowance, hard_cap = spend.limits_for(db, counter.workspace_id, plan, bonus=counter.bonus_micro_usd)
        state = spend.state_for(counter.counted_micro_usd, allowance, hard_cap)
        moon.update(
            allowanceMicroUsd=allowance,
            hardCapMicroUsd=hard_cap,
            percent=counter.counted_micro_usd * 100 // allowance if allowance else None,
            state=state,
            # A última chamada do mês entra com o assentado ainda abaixo do teto e pode passar dele pelo custo dela
            # (spec §11.9: "incluído × 1,15 (+ uma reserva)"): o alarme é só para o que passa disso.
            overCap=counter.counted_micro_usd > hard_cap + spend.CAP_SLACK_MICRO_USD,
        )
        limit = spend.courtesy_limit(allowance)
        moon.update(
            courtesyLimitMicroUsd=limit,
            courtesyShare=_ratio(counter.courtesy_micro_usd, limit),
            courtesyUsedUp=counter.courtesy_micro_usd >= limit,
        )
    return moon


def _moons(db: Session, period: str) -> dict[str, Any]:
    """A soma das luas pagas do mês (o valor incluído de cada empresa paga, com o bônus do mês) contra o orçamento da
    conta inteira, que precisa cobrir o uso esperado delas (EXPECTED_MOON_USE)."""
    bonuses = dict(
        db.execute(
            select(WorkspaceSpendCounter.workspace_id, WorkspaceSpendCounter.bonus_micro_usd).where(
                WorkspaceSpendCounter.period == period
            )
        ).all()
    )
    paid = db.execute(select(Account.workspace_id, Account.plan).where(Account.plan.in_(PAID_PLANS))).all()
    total = sum(spend.limits_for(db, wid, plan, bonus=int(bonuses.get(wid, 0)))[0] for wid, plan in paid)
    low, high = (total * share // 100 for share in EXPECTED_MOON_USE)
    budget = settings.ai_monthly_budget_micro_usd
    return {
        "paidCompanies": len(paid),
        "paidAllowanceMicroUsd": total,
        "expectedLowMicroUsd": low,
        "expectedHighMicroUsd": high,
        "budgetMicroUsd": budget,
        "budgetCoversExpected": None if budget <= 0 else budget >= high,
    }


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
    counters = {
        counter.workspace_id: counter
        for counter in db.scalars(select(WorkspaceSpendCounter).where(WorkspaceSpendCounter.period == period))
    }
    rows: list[Any] = list(db.execute(accounts))
    seen = {row.workspace_id for row in rows}
    # Empresas com gasto só fora de ai_usage (a voz do Deepgram) também entram.
    only_counter = [wid for wid in counters if wid not in seen]
    if only_counter:
        extra_rows = db.execute(
            select(Workspace.id.label("workspace_id"), Workspace.name, Account.plan)
            .outerjoin(Account, Account.workspace_id == Workspace.id)
            .where(Workspace.id.in_(only_counter))
        ).all()
        for row in extra_rows:
            rows.append(
                {
                    "workspace_id": row.workspace_id, "name": row.name, "plan": row.plan, "calls": 0, "cost": 0,
                    "failures": 0, "input_tokens": 0, "output_tokens": 0, "cache_read": 0, "cache_write_5m": 0,
                    "cache_write_1h": 0,
                }
            )
    companies = []
    for raw in rows:
        row = SimpleNamespace(**raw) if isinstance(raw, dict) else raw
        counter = counters.get(row.workspace_id)
        moon = _moon(db, counter, row.plan) if counter is not None else None
        # O custo de verdade do mês: o do contador da lua (com a voz) quando a empresa tem; senão, a soma de ai_usage.
        real = moon["realMicroUsd"] if moon is not None else int(row.cost)
        price_cents = plans.MONTHLY_PRICE_CENTS.get(row.plan or "", 0)
        cost_brl = pricing.brl(int(row.cost))
        real_brl = pricing.brl(real)
        share = (real_brl * 100 / Decimal(price_cents)) if price_cents else None  # fração do preço do plano
        companies.append(
            {
                "workspaceId": row.workspace_id,
                "name": row.name,
                "plan": row.plan,
                "calls": int(row.calls),
                "failures": int(row.failures),
                "costMicroUsd": int(row.cost),
                "costBrl": str(cost_brl),
                "realCostMicroUsd": real,
                "realCostBrl": str(real_brl),
                "planShare": None if share is None else float(share.quantize(Decimal("0.0001"), ROUND_HALF_UP)),
                "cacheReadShare": _share(pricing.cache_read_share(_tokens(row))),
                "alarm": share is not None and share >= ALARM_SHARE,
                "moon": moon,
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
    extra = db.execute(select(*_advisor_sums()).where(*in_month)).one()
    total_cost = int(total_row.cost)
    origin_rows = db.execute(
        select(
            AIUsage.origin,
            func.count(AIUsage.id).label("calls"),
            func.coalesce(func.sum(AIUsage.cost_micro_usd), 0).label("cost"),
        )
        .where(*in_month)
        .group_by(AIUsage.origin)
    )
    by_origin = {row.origin: {"calls": int(row.calls), "costMicroUsd": int(row.cost)} for row in origin_rows}
    return {
        "period": period,
        "pricesAsOf": pricing.PRICES_AS_OF.isoformat(),
        "brlPerUsd": str(pricing.BRL_PER_USD),
        "total": {
            "calls": int(total_row.calls),
            "failures": int(total_row.failures),
            "costMicroUsd": total_cost,
            "costBrl": str(pricing.brl(total_cost)),
            "cacheReadShare": _share(pricing.cache_read_share(_tokens(total_row))),
        },
        "companies": companies,
        "tasks": tasks,
        "alarms": [c["workspaceId"] for c in companies if c["alarm"]],
        "advisor": {
            "callsWithAdvisor": int(extra.attached),
            "callsThatConsulted": int(extra.consulted),
            "consultations": int(extra.consultations),
            "consultRate": _ratio(int(extra.consulted), int(extra.attached)),
            "costMicroUsd": int(extra.advisor_cost),
            "shareOfThoseCalls": _ratio(int(extra.advisor_cost), int(extra.attached_cost)),
        },
        "cascade": _cascade(db, in_month),
        "batch": {
            "calls": int(extra.batch_calls),
            "costMicroUsd": int(extra.batch_cost),
            "share": _ratio(int(extra.batch_cost), total_cost),
        },
        "origins": {origin: by_origin.get(origin, {"calls": 0, "costMicroUsd": 0}) for origin in AI_ORIGINS},
        "budget": _budget(db, period, total_cost),
        "moons": _moons(db, period),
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
    lines += ["", *_moon_lines(report), "", *_evolution_lines(report)]
    return "\n".join(lines)


STATE_NAMES = {"ok": "ok", "warning": "perto do limite", "economy": "modo econômico", "paused": "pausada"}


def _moon_lines(report: dict) -> list[str]:
    """A lua do mês de cada empresa (o que já foi do incluído e o custo de verdade) e a soma das luas pagas."""
    lines = [
        "Lua do mês por empresa (custo de verdade = lua + carrosséis + atendimentos + custo da Luvela; as falhas ficam "
        "por nossa conta até 5% do incluído no mês)"
    ]
    with_moon = [c for c in report["companies"] if c["moon"] is not None]
    for c in with_moon:
        moon = c["moon"]
        name = f"#{c['workspaceId']} {c['name'] or '(sem empresa)'}"[:28]
        plan = plans.PLAN_NAMES.get(c["plan"] or "", "—")
        percent = "—" if moon["percent"] is None else f"{moon['percent']}%"
        state = STATE_NAMES.get(moon["state"] or "", "—")
        flag = "  ← passou do teto" if moon["overCap"] else ""
        lines.append(
            f"  {name:<28} {plan:<7} lua {percent:>5} ({state}); custo de verdade US$ {_usd(c['realCostMicroUsd'])} "
            f"(R$ {c['realCostBrl'].replace('.', ',')}, {_pct(c['planShare'])} do plano){flag}"
        )
        if moon["courtesyMicroUsd"] or moon["courtesyUsedUp"]:
            limit = moon["courtesyLimitMicroUsd"]
            of_limit = "" if limit is None else f" de US$ {_usd(limit)} ({_pct(moon['courtesyShare'])})"
            used_up = ": acabou, as próximas falhas contam na lua" if moon["courtesyUsedUp"] else ""
            lines.append(
                f"  {'':<28} {'':<7} falhas por nossa conta (cortesia do mês): US$ {_usd(moon['courtesyMicroUsd'])}"
                f"{of_limit}{used_up}"
            )
    if not with_moon:
        lines.append("  Nenhuma empresa com a lua do mês ainda.")
    moons = report["moons"]
    total = moons["paidAllowanceMicroUsd"]
    lines.append(
        f"Soma das luas pagas: US$ {_usd(total)} em {moons['paidCompanies']} empresa(s); uso esperado "
        f"({EXPECTED_MOON_USE[0]}% a {EXPECTED_MOON_USE[1]}%): US$ {_usd(moons['expectedLowMicroUsd'])} a "
        f"US$ {_usd(moons['expectedHighMicroUsd'])}."
    )
    if moons["budgetCoversExpected"] is False:
        lines.append(
            "Atenção: AI_MONTHLY_BUDGET_USD está abaixo do uso esperado das luas pagas (some ainda o aquecimento do "
            "cache e o segundo plano)."
        )
    return lines


def _brl(micro: int) -> str:
    return str(pricing.brl(micro)).replace(".", ",")


def _evolution_lines(report: dict) -> list[str]:
    """As linhas da IA que evolui: conselheiro, escada, lote, origem e orçamento."""
    lines: list[str] = []
    advisor = report["advisor"]
    if advisor["callsWithAdvisor"]:
        lines.append(
            f"Conselheiro: {advisor['callsWithAdvisor']} chamada(s) com ele no pedido, {advisor['callsThatConsulted']} "
            f"consultaram ({_pct(advisor['consultRate'])}); custo dele US$ {_usd(advisor['costMicroUsd'])} "
            f"({_pct(advisor['shareOfThoseCalls'])} do custo dessas chamadas)."
        )
    else:
        lines.append("Conselheiro: desligado (nenhuma chamada com ele neste mês).")
    cascade = report["cascade"]
    if cascade["first"]:
        lines.append(
            f"Escada da resposta a cliente: {cascade['second']} de {cascade['first']} subiram para o segundo degrau "
            f"({_pct(cascade['rate'])})."
        )
    batch = report["batch"]
    lines.append(
        f"Em lote (metade do preço): {batch['calls']} chamada(s), US$ {_usd(batch['costMicroUsd'])} "
        f"({_pct(batch['share'])} do total)."
    )
    origins = ", ".join(
        f"{ORIGIN_NAMES[origin]} US$ {_usd(item['costMicroUsd'])} ({item['calls']})"
        for origin, item in report["origins"].items()
    )
    lines.append(f"Por origem: {origins}.")
    budget = report["budget"]
    level = LEVEL_NAMES[budget["level"]]
    source = "" if budget["source"] == "ai_spend_counters" else " (pela soma de ai_usage: ainda sem o contador do mês)"
    if budget["level"] == "unset":
        lines.append(
            f"Orçamento do mês: sem valor (AI_MONTHLY_BUDGET_USD=0); gasto até agora US$ {_usd(budget['spentMicroUsd'])}"
            f"{source}. A conversa e a resposta a cliente não param pelo orçamento; o segundo plano e as avaliações não "
            "rodam até ele ter um valor."
        )
    else:
        lines.append(
            f"Orçamento do mês: US$ {_usd(budget['spentMicroUsd'])} de US$ {_usd(budget['budgetMicroUsd'])} "
            f"({_pct(budget['share'])}), nível: {level}{source}."
        )
    if budget["openReservationsMicroUsd"]:
        lines.append(f"Reservado agora por lotes abertos: US$ {_usd(budget['openReservationsMicroUsd'])}.")
    if budget["level"] not in ("ok", "unset"):
        lines.append(f'Atenção: o orçamento do mês está no nível "{level}" (R$ {_brl(budget["spentMicroUsd"])}).')
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Custo de IA da Luvela por empresa e por tarefa.")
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
