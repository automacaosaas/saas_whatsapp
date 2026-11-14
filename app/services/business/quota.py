"""Os contadores do mês por plano: trilhos de uso justo e duas regras de produto (docs/MIRA_BRAIN_PLAN.md, seção 6).

O limite do mês de verdade é a lua (app/services/business/spend.py, por gasto). Estes contadores continuam contando e
virando relatório, mas com tetos altos e escondidos, que a lua alcança antes: só um abuso (ou uma conta errada) chega
neles. Regras de produto, que a tela mostra: os carrosséis do Studio (20 por mês, até 5 no capricho máximo) e as
leituras do site.

O mês é o de America/Sao_Paulo ("AAAA-MM"). `consume` é atômico no banco: com pedidos ao mesmo tempo, o contador
nunca passa do limite (um UPDATE condicional: só soma se ainda couber). Os limites por hora de app/api/limits.py
continuam, só contra abuso.

Quem chama faz o commit, e deve fazê-lo logo depois de `consume`, antes de uma chamada longa de IA: no SQLite a
escrita segura o banco até o commit. Se o trabalho falhar sem ter custado nada, `refund` devolve.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session

from app.models.account import PLANS
from app.models.ai_usage import UsageCounter
from app.services.business.insert_once import insert_once
from app.utils.datetime_utils import now_utc

TIMEZONE = ZoneInfo("America/Sao_Paulo")
Metric = Literal[
    "owner_requests",  # mensagens do dono (texto ou áudio) e sugestões de resposta: trilho de uso justo
    "customer_replies",  # atendimentos a clientes (WhatsApp, Fase 2)
    "carousels",  # carrosséis do Studio (o "capricho máximo" conta aqui também): regra de produto
    "carousels_premium",  # carrosséis "capricho máximo" (Fable), parte dos 20: regra de produto
    "documents",  # notas fiscais lidas: trilho de uso justo
    "voice_seconds",  # áudio do dono transcrito, em segundos: trilho de uso justo (o Deepgram)
    "site_reads",  # leituras do site: regra de produto
]
METRICS: tuple[str, ...] = (
    "owner_requests",
    "customer_replies",
    "carousels",
    "carousels_premium",
    "documents",
    "voice_seconds",
    "site_reads",
)
# None = sem teto mensal (uso justo, com os limites por hora contra abuso); 0 = não faz parte do plano
# (na tabela do plano: "demonstração", "exemplo" ou "—"). Os trilhos (pedidos, notas e áudio) ficam bem acima do que a
# lua deixa usar (spec "A lua do mês", §3.1); no Grátis, a leitura do site é só a do cadastro, na vida da conta (a
# releitura é do Pro: app/api/business.py).
PLAN_LIMITS: dict[str, dict[str, int | None]] = {
    "free": {
        "owner_requests": 400,
        "customer_replies": 0,
        "carousels": 0,
        "carousels_premium": 0,
        "documents": 0,
        "voice_seconds": 15 * 60,
        "site_reads": 1,
    },
    "pro": {
        "owner_requests": 3_000,
        "customer_replies": 400,
        "carousels": 0,
        "carousels_premium": 0,
        "documents": 1_000,
        "voice_seconds": 300 * 60,
        "site_reads": 4,
    },
    "studio": {
        "owner_requests": 5_000,
        "customer_replies": 800,
        "carousels": 20,
        "carousels_premium": 5,
        "documents": 2_000,
        "voice_seconds": 600 * 60,
        "site_reads": 6,
    },
}
WARNING_PERCENT = 80  # o aviso de uso nasce em 80% e o de limite em 100% (a regra fica no vigia)


@dataclass(frozen=True)
class QuotaResult:
    allowed: bool
    used: int  # quanto já foi usado no mês, contando este pedido quando ele coube
    limit: int | None  # None = sem teto mensal
    metric: str
    period: str


def period_for(now: datetime | None = None) -> str:
    """O mês de agora em America/Sao_Paulo, como "AAAA-MM"."""
    moment = now or now_utc()
    if moment.tzinfo is None:
        raise ValueError("data sem fuso horário")
    return moment.astimezone(TIMEZONE).strftime("%Y-%m")


def limit_for(plan: str, metric: str) -> int | None:
    if plan not in PLANS:
        raise ValueError(f"plano inválido: {plan!r}")
    if metric not in METRICS:
        raise ValueError(f"medida inválida: {metric!r}")
    return PLAN_LIMITS[plan][metric]


def _check_amount(amount: int) -> None:
    if not isinstance(amount, int) or isinstance(amount, bool) or amount < 1:
        raise ValueError("a quantidade deve ser um inteiro a partir de 1")


def _counter_filter(workspace_id: int, period: str, metric: str):
    return (
        UsageCounter.workspace_id == workspace_id,
        UsageCounter.period == period,
        UsageCounter.metric == metric,
    )


def _ensure_counter(db: Session, workspace_id: int, period: str, metric: str) -> None:
    insert_once(
        db,
        UsageCounter,
        {"workspace_id": workspace_id, "period": period, "metric": metric, "used": 0, "updated_at": now_utc()},
        ["workspace_id", "period", "metric"],
    )


def _used(db: Session, workspace_id: int, period: str, metric: str) -> int:
    return db.scalar(select(UsageCounter.used).where(*_counter_filter(workspace_id, period, metric))) or 0


def consume(
    db: Session, workspace_id: int, metric: str, amount: int = 1, *, plan: str, now: datetime | None = None
) -> QuotaResult:
    """Gasta `amount` da franquia do mês, se couber inteira. Não cabendo, nada muda e `allowed` vem False."""
    limit = limit_for(plan, metric)
    _check_amount(amount)
    period = period_for(now)
    _ensure_counter(db, workspace_id, period, metric)
    statement = (
        update(UsageCounter)
        .where(*_counter_filter(workspace_id, period, metric))
        .values(used=UsageCounter.used + amount, updated_at=now_utc())
        .execution_options(synchronize_session=False)
    )
    if limit is not None:
        statement = statement.where(UsageCounter.used + amount <= limit)
    allowed = db.execute(statement).rowcount == 1
    return QuotaResult(allowed, _used(db, workspace_id, period, metric), limit, metric, period)


def refund(db: Session, workspace_id: int, metric: str, amount: int = 1, *, now: datetime | None = None) -> int:
    """Devolve o que foi gasto num trabalho que falhou sem custar nada (nunca abaixo de zero). Devolve o uso de agora.
    Use o mesmo `now` do consume quando o trabalho pode ter atravessado a virada do mês."""
    if metric not in METRICS:
        raise ValueError(f"medida inválida: {metric!r}")
    _check_amount(amount)
    period = period_for(now)
    used = UsageCounter.used
    db.execute(
        update(UsageCounter)
        .where(*_counter_filter(workspace_id, period, metric))
        .values(used=case((used >= amount, used - amount), else_=0), updated_at=now_utc())
        .execution_options(synchronize_session=False)
    )
    return _used(db, workspace_id, period, metric)


def lifetime_used(db: Session, workspace_id: int, metric: str) -> int:
    """Quanto a empresa já usou da medida em todos os meses, na vida da conta (usage_counters nunca é apagado enquanto
    a conta existe). Zero leituras do site quer dizer que a próxima é a primeira, a do cadastro."""
    if metric not in METRICS:
        raise ValueError(f"medida inválida: {metric!r}")
    total = db.scalar(
        select(func.coalesce(func.sum(UsageCounter.used), 0)).where(
            UsageCounter.workspace_id == workspace_id, UsageCounter.metric == metric
        )
    )
    return int(total or 0)


def usage(db: Session, workspace_id: int, plan: str, *, now: datetime | None = None) -> list[dict]:
    """O uso do mês em cada medida, para o cartão "Seu uso este mês" e para os avisos de 80% e 100%.

    Cada item: {metric, used, limit, remaining, percent, period}; `limit`, `remaining` e `percent` são None quando
    a medida não tem teto; `percent` é inteiro (0 a 100, arredondado para baixo) e 100 quando o limite é 0."""
    if plan not in PLANS:
        raise ValueError(f"plano inválido: {plan!r}")
    period = period_for(now)
    rows = db.execute(
        select(UsageCounter.metric, UsageCounter.used).where(
            UsageCounter.workspace_id == workspace_id, UsageCounter.period == period
        )
    ).all()
    used_by_metric = {row.metric: row.used for row in rows}
    items = []
    for metric in METRICS:
        used = used_by_metric.get(metric, 0)
        limit = PLAN_LIMITS[plan][metric]
        if limit is None:
            remaining = percent = None
        else:
            remaining = max(limit - used, 0)
            percent = 100 if limit == 0 else min(100, used * 100 // limit)
        items.append(
            {
                "metric": metric,
                "used": used,
                "limit": limit,
                "remaining": remaining,
                "percent": percent,
                "period": period,
            }
        )
    return items
