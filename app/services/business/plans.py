"""Planos da Mira: preços, franquias do mês e os avisos de uso. Cada plano inclui tudo do anterior: studio ⊃ pro ⊃ free.

Lançamento (docs/MIRA_BRAIN_PLAN.md §6.1; Decisão 1, aprovada em 08/11/2026): R$ 0, R$ 97 e R$ 197 por mês; no anual,
2 meses grátis; os primeiros clientes ficam com o preço de fundador por 12 meses. A assinatura pelo app ainda não
existe (a tela diz "em breve"). Este módulo é a fonte única dos preços; as franquias moram em quota.PLAN_LIMITS, e as
duas saem juntas em GET /api/plans.

Medidas que a tela mostra: só 3 (atendimentos, pedidos e carrosséis). Notas, áudio e leituras do site ficam em "uso
justo", com os limites internos de quota.PLAN_LIMITS. Atendimentos só contam com o WhatsApp de verdade (Fase 2); até
lá, a tela diz "em breve" e as sugestões de resposta da tela Conversas contam como pedidos à Mira.
"""

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy.orm import Session

from app.models.account import PLANS
from app.services.business import quota

PLAN_NAMES = {"free": "Grátis", "pro": "Pro", "studio": "Studio"}
MONTHLY_PRICE_CENTS = {"free": 0, "pro": 9_700, "studio": 19_700}
ANNUAL_MONTHS_FREE = 2  # o anual custa 10 mensalidades
FOUNDER_PRICE_MONTHS = 12  # quem assinar primeiro mantém o preço por 12 meses
SUBSCRIPTION_OPEN = False  # ainda não dá para assinar pelo app
CURRENCY = "BRL"
METERS: tuple[str, ...] = ("customer_replies", "owner_requests", "carousels")
# O que já conta de verdade. Atendimento é uma conversa com um cliente no WhatsApp: só existe na Fase 2.
LIVE_METRICS = frozenset(metric for metric in quota.METRICS if metric != "customer_replies")
WARNING_PERCENT = quota.WARNING_PERCENT
MONTHS_PT = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)


class PlanRequired(Exception):
    def __init__(self, required: str) -> None:
        super().__init__(required)
        self.required = required


def includes(plan: str, required: str) -> bool:
    """O plano `plan` libera o que o plano `required` libera?"""
    return PLANS.index(plan) >= PLANS.index(required)


def require(plan: str, required: str) -> None:
    if not includes(plan, required):
        raise PlanRequired(required)


# ---------- preços e catálogo ----------

def annual_price_cents(plan: str) -> int:
    return MONTHLY_PRICE_CENTS[plan] * (12 - ANNUAL_MONTHS_FREE)


def next_plan(plan: str) -> str | None:
    index = PLANS.index(plan)
    return PLANS[index + 1] if index + 1 < len(PLANS) else None


def catalog() -> dict:
    """Planos, preços e franquias, para a tela Planos (GET /api/plans). Preços em centavos de real."""
    return {
        "currency": CURRENCY,
        "annualMonthsFree": ANNUAL_MONTHS_FREE,
        "founderMonths": FOUNDER_PRICE_MONTHS,
        "subscriptionOpen": SUBSCRIPTION_OPEN,
        "meters": list(METERS),
        "liveMetrics": [metric for metric in quota.METRICS if metric in LIVE_METRICS],
        "plans": [
            {
                "id": plan,
                "name": PLAN_NAMES[plan],
                "monthlyCents": MONTHLY_PRICE_CENTS[plan],
                "annualCents": annual_price_cents(plan),
                "limits": dict(quota.PLAN_LIMITS[plan]),
            }
            for plan in PLANS
        ],
    }


# ---------- mensagens da franquia ----------

def _upgrade_hint(metric: str, plan: str, noun: str) -> str:
    """"; no Pro, são 300 por mês": o próximo plano, quando ele dá mais desta medida."""
    upper = next_plan(plan)
    if upper is None:
        return ""
    current, more = quota.PLAN_LIMITS[plan][metric], quota.PLAN_LIMITS[upper][metric]
    if more is None or current is None or more <= current:
        return ""
    return f"; no {PLAN_NAMES[upper]}, são {more} {noun} por mês"


def limit_message(metric: str, plan: str) -> str:
    """O 429 da franquia do mês, na voz da Mira."""
    limit = quota.limit_for(plan, metric)
    name = PLAN_NAMES[plan]
    if metric == "owner_requests":
        hint = _upgrade_hint(metric, plan, "pedidos")
        return f"Já atendi os {limit} pedidos deste mês no plano {name}. A franquia renova no dia 1º{hint}."
    if metric == "customer_replies":
        hint = _upgrade_hint(metric, plan, "atendimentos")
        return f"Já fiz os {limit} atendimentos deste mês no plano {name}. A franquia renova no dia 1º{hint}."
    if metric == "carousels":
        return (
            f"Já criei os {limit} carrosséis deste mês. A franquia renova no dia 1º, e os que você já tem continuam "
            "aqui para ver e editar."
        )
    if metric == "carousels_premium":
        return (
            f"Já usei os {limit} carrosséis em capricho máximo deste mês. Dá para criar no capricho normal, e o máximo "
            "volta no dia 1º."
        )
    if metric == "documents":
        hint = _upgrade_hint(metric, plan, "notas")
        return f"Já li as {limit} notas deste mês no plano {name}. No dia 1º eu leio mais{hint}."
    if metric == "voice_seconds":
        minutes = (limit or 0) // 60
        return f"Já ouvi os {minutes} minutos de áudio deste mês. Até o dia 1º, me escreve que eu respondo."
    if metric == "site_reads":
        times = "vez" if limit == 1 else "vezes"
        hint = _upgrade_hint(metric, plan, "leituras")
        return (
            f"Já li o site {limit} {times} este mês, que é o que o plano {name} inclui. "
            f"No dia 1º eu leio de novo{hint}."
        )
    raise ValueError(f"medida inválida: {metric!r}")


NOT_INCLUDED = {
    "customer_replies": "Atendimentos pela Mira fazem parte do plano Pro.",
    "carousels": "Carrosséis fazem parte do plano Studio.",
    "carousels_premium": "O capricho máximo faz parte do plano Studio.",
    "documents": "Ler notas fiscais faz parte do plano Pro.",
}


def not_included_message(metric: str) -> str:
    """O 402 de uma medida que o plano não inclui (franquia 0)."""
    return NOT_INCLUDED.get(metric, "Isso faz parte de outro plano.")


# ---------- uso do mês ----------

def month_name(period: str) -> str:
    return MONTHS_PT[int(period[5:7]) - 1]


def resets_on(period: str) -> date:
    """Quando a franquia renova: o dia 1º do mês seguinte (em São Paulo)."""
    year, month = int(period[:4]), int(period[5:7])
    return date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)


def _state(item: dict) -> str:
    """ok, warning (80% ou mais), limit (acabou), not_included (franquia 0) ou soon (ainda não conta: em breve)."""
    if item["metric"] not in LIVE_METRICS:
        return "soon"
    limit = item["limit"]
    if limit is None:
        return "ok"
    if limit == 0:
        return "not_included"
    if item["used"] >= limit:
        return "limit"
    return "warning" if item["percent"] >= WARNING_PERCENT else "ok"


def included_in(metric: str) -> str | None:
    """O primeiro plano que inclui a medida (franquia acima de 0), para a tela dizer "No Studio"."""
    return next((plan for plan in PLANS if quota.PLAN_LIMITS[plan][metric] != 0), None)


def usage_summary(db: Session, workspace_id: int, plan: str, *, now: datetime | None = None) -> dict:
    """O uso do mês em cada medida, para o cartão "Seu uso este mês" (GET /api/usage)."""
    items = quota.usage(db, workspace_id, plan, now=now)
    period = quota.period_for(now)
    return {
        "plan": plan,
        "period": period,
        "resetsOn": resets_on(period).isoformat(),
        "meters": list(METERS),
        "items": [{**item, "state": _state(item), "includedIn": included_in(item["metric"])} for item in items],
    }


@dataclass(frozen=True)
class UsageAlert:
    """Um aviso de uso para o vigia (watch.py). `key` é a dedupe_key: some sozinho quando a condição passa (o mês
    virou ou o plano mudou) e o de 100% nasce separado do de 80%, para não herdar um "dispensar"."""

    key: str
    kind: str  # usage_warning (80%) ou usage_limit (100%)
    severity: str  # tip ou warning
    title: str
    body: str
    action_label: str
    action_href: str
    metric: str
    percent: int
    phrase: str  # pedaço do resumo modelo ("Só falta …")


_NOUNS = {"owner_requests": "pedidos", "customer_replies": "atendimentos", "carousels": "carrosséis"}


def _alert_texts(metric: str, plan: str, used: int, limit: int, month: str, full: bool) -> tuple[str, str]:
    noun = _NOUNS[metric]
    hint = _upgrade_hint(metric, plan, noun)
    if metric == "carousels":
        if full:
            return (
                "Os carrosséis do mês acabaram",
                f"Criei os {limit} carrosséis de {month}. No dia 1º eu volto a criar; os que você já tem continuam aqui.",
            )
        return ("Já usei 80% dos carrosséis do mês", f"Foram {used} de {limit} carrosséis em {month}. A franquia renova no dia 1º.")
    if full:
        return (
            f"Os {noun} do mês acabaram",
            f"Usei os {limit} {noun} de {month}. A franquia renova no dia 1º{hint}.",
        )
    return (f"Já usei 80% dos {noun} do mês", f"Foram {used} de {limit} {noun} em {month}. A franquia renova no dia 1º{hint}.")


def usage_alerts(
    db: Session,
    workspace_id: int,
    plan: str,
    *,
    now: datetime | None = None,
    metrics: tuple[str, ...] = METERS,
) -> list[UsageAlert]:
    """Os avisos de 80% e de 100% das medidas que contam de verdade e fazem parte do plano (a F1.4 liga no vigia)."""
    period = quota.period_for(now)
    month = month_name(period)
    alerts = []
    for item in quota.usage(db, workspace_id, plan, now=now):
        metric, limit, used = item["metric"], item["limit"], item["used"]
        if metric not in metrics or metric not in LIVE_METRICS or not limit:
            continue
        full = used >= limit
        if not full and item["percent"] < WARNING_PERCENT:
            continue
        title, body = _alert_texts(metric, plan, used, limit, month, full)
        alerts.append(
            UsageAlert(
                key=f"{'usage_limit' if full else 'usage_warning'}:{metric}",
                kind="usage_limit" if full else "usage_warning",
                severity="warning" if full else "tip",
                title=title,
                body=body,
                action_label="Ver planos",
                action_href="/planos",
                metric=metric,
                percent=item["percent"],
                phrase=f"ver o que fazer com os {_NOUNS[metric]} do mês" if full else "dar uma olhada no uso do mês",
            )
        )
    return alerts
