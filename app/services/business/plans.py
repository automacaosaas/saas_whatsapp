"""Planos da Luvela: preços, o uso do mês e os avisos de uso. Cada plano inclui tudo do anterior: studio ⊃ pro ⊃ free.

Lançamento (docs/MIRA_BRAIN_PLAN.md §6.1; Decisão 1, aprovada em 08/11/2026): R$ 0, R$ 97 e R$ 197 por mês; no anual,
2 meses grátis; os primeiros clientes ficam com o preço de fundador por 12 meses. A assinatura pelo app ainda não
existe (a tela diz "em breve"). Este módulo é a fonte única dos preços e do que cada plano inclui; os trilhos moram em
quota.PLAN_LIMITS, e tudo sai junto em GET /api/plans (menos o valor incluído, que é interno).

O limite do mês é a lua (app/services/business/spend.py): o gasto de IA que a empresa pede contra o que o plano inclui
(PLAN_ALLOWANCE_MICRO_USD, em micro-dólares internos, nunca mostrados nem serializados). Cheia, o Pro e o Studio seguem
no modo econômico até ECONOMY_BAND_PERCENT acima; o Grátis para em 100%. As medidas de quota.PLAN_LIMITS viram
trilhos escondidos de uso justo (a lua para antes deles), menos duas regras de produto que a tela mostra: os carrosséis
do Studio (20 por mês, até 5 no capricho máximo, à parte da lua) e as leituras do site. Atendimentos só contam com o
WhatsApp de verdade (Fase 2) e ainda não têm número prometido: `limits.customer_replies` continua saindo em GET
/api/plans (o nome do campo não muda), mas é só um trilho interno; a tela diz "Em breve: WhatsApp Business", sem número.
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
# O que a lua de cada plano inclui por mês (100%), em micro-dólares internos: US$ 0,05, 3,00 e 5,25 (decisão do Luiz,
# 09/11/2026; quem enche a lua ainda deixa 60% ou mais de margem no mensal e no anual). Assinante anual tem a mesma
# lua por mês; workspaces.ai_allowance_micro_usd troca o valor de uma empresa. Nunca vai para a API nem para a tela.
PLAN_ALLOWANCE_MICRO_USD: dict[str, int] = {"free": 50_000, "pro": 3_000_000, "studio": 5_250_000}
# Quanto acima de 100% o modo econômico vai antes da pausa (o Grátis para em 100%).
ECONOMY_BAND_PERCENT: dict[str, int] = {"free": 0, "pro": 15, "studio": 15}
# A única medida que a tela mostra em números: os carrosséis do Studio contam à parte da lua.
METERS: tuple[str, ...] = ("carousels",)
# O Studio dá quase o dobro do uso do Pro. Do Grátis para o Pro a rota muda (Haiku → Sonnet): a razão em dólar
# enganaria, então o Pro fica sem número.
USAGE_RATIO_PLANS = frozenset({"studio"})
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


def allowance_micro(plan: str) -> int:
    """O que a lua do plano inclui por mês, em micro-dólares internos (nunca serializado)."""
    if plan not in PLANS:
        raise ValueError(f"plano inválido: {plan!r}")
    return PLAN_ALLOWANCE_MICRO_USD[plan]


def usage_vs_previous(plan: str) -> float | None:
    """Quantas vezes o uso do plano anterior este plano inclui (Studio: 1.75, "quase o dobro do uso do Pro"), com 2
    casas. None no Grátis e no Pro: entre eles a rota muda, e a razão em dólar enganaria."""
    index = PLANS.index(plan)
    if plan not in USAGE_RATIO_PLANS or index == 0:
        return None
    return round(allowance_micro(plan) / allowance_micro(PLANS[index - 1]), 2)


def catalog() -> dict:
    """Planos, preços e trilhos, para a tela Planos (GET /api/plans). Preços em centavos de real. O valor incluído na
    lua nunca sai daqui: só a razão de uso entre os planos (`usageVsPrevious`)."""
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
                "usageVsPrevious": usage_vs_previous(plan),
            }
            for plan in PLANS
        ],
    }


# ---------- mensagens dos trilhos e das regras de produto ----------

# Os trilhos de uso justo: a lua para antes deles, então só um abuso (ou uma conta errada) chega aqui.
FAIR_USE_METRICS = frozenset({"owner_requests", "documents", "voice_seconds"})
# Releitura do site no Grátis (402): só a primeira leitura, a do cadastro, faz parte do Grátis.
SITE_REREAD_PRO_ONLY = "Ler o site de novo faz parte do plano Pro."


def reset_day(period: str) -> str:
    """"1º de dezembro": o dia em que o mês `period` renova, para as frases."""
    return f"1º de {MONTHS_PT[resets_on(period).month - 1]}"


def fair_use_message(period: str | None = None) -> str:
    """O 429 de um trilho de uso justo (pedidos, notas, áudio), sem número de teto."""
    back = reset_day(period or quota.period_for())
    return f"Chegamos ao limite de uso justo deste mês. Volta ao normal no dia {back}."


def _upgrade_hint(metric: str, plan: str, noun: str) -> str:
    """"; no Pro, são 4 por mês": o próximo plano, quando ele dá mais desta medida."""
    upper = next_plan(plan)
    if upper is None:
        return ""
    current, more = quota.PLAN_LIMITS[plan][metric], quota.PLAN_LIMITS[upper][metric]
    if more is None or current is None or more <= current:
        return ""
    return f"; no {PLAN_NAMES[upper]}, são {more} {noun} por mês"


def limit_message(metric: str, plan: str, *, period: str | None = None) -> str:
    """O 429 de um trilho do mês, na voz da Luvela. Os de uso justo não dizem número; `period` (o mês do pedido; sem
    ele, o de agora) dá a data de volta."""
    limit = quota.limit_for(plan, metric)
    name = PLAN_NAMES[plan]
    if metric in FAIR_USE_METRICS:
        return fair_use_message(period)
    if metric == "customer_replies":
        # O WhatsApp da Fase 2 ainda não tem número prometido (decisão de 12/11/2026: a tela diz só "Em breve: WhatsApp
        # Business", sem "400/800 atendimentos por mês"). O contador continua um trilho interno: a frase nunca diz o
        # teto dele nem o do plano de cima.
        return fair_use_message(period)
    if metric == "carousels":
        return (
            f"Já criei os {limit} carrosséis deste mês. Seu mês renova no dia 1º, e os que você já tem continuam "
            "aqui para ver e editar."
        )
    if metric == "carousels_premium":
        return (
            f"Já usei os {limit} carrosséis em capricho máximo deste mês. Dá para criar no capricho normal, e o máximo "
            "volta no dia 1º."
        )
    if metric == "site_reads":
        times = "vez" if limit == 1 else "vezes"
        hint = _upgrade_hint(metric, plan, "leituras")
        return (
            f"Já li o site {limit} {times} este mês, que é o que o plano {name} inclui. "
            f"No dia 1º eu leio de novo{hint}."
        )
    raise ValueError(f"medida inválida: {metric!r}")


NOT_INCLUDED = {
    "customer_replies": "Atendimentos pela Luvela fazem parte do plano Pro.",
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
    """Quando o mês renova: o dia 1º do mês seguinte (em São Paulo)."""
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
        return ("Já usei 80% dos carrosséis do mês", f"Foram {used} de {limit} carrosséis em {month}. Seu mês renova no dia 1º.")
    if full:
        return (
            f"Os {noun} do mês acabaram",
            f"Usei os {limit} {noun} de {month}. Seu mês renova no dia 1º{hint}.",
        )
    return (f"Já usei 80% dos {noun} do mês", f"Foram {used} de {limit} {noun} em {month}. Seu mês renova no dia 1º{hint}.")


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
