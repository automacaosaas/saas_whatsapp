"""Planos e uso do mês (F1.1): os preços e as franquias de cada plano, os medidores da empresa e a trava da franquia
que as rotas de IA usam.

A empresa vem sempre da sessão (get_current_account). GET /plans não depende de login: são os preços públicos.
"""

from dataclasses import dataclass
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_account
from app.core.config import settings
from app.core.database import get_db
from app.models.account import Account
from app.services.business import ai_router, plans, quota
from app.utils.datetime_utils import now_utc

router = APIRouter(prefix="/api", tags=["uso"])


@router.get("/plans")
def list_plans() -> dict:
    return plans.catalog()


@router.get("/usage")
def month_usage(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    summary = plans.usage_summary(db, account.workspace_id, account.plan)
    demo = not settings.agent_ai_enabled
    # No modo demonstração (sem a chave da IA), a IA não é chamada e os pedidos não são descontados. O áudio é a
    # exceção: com a voz ligada, ele vai para a transcrição de verdade e os minutos contam (`countedInDemo`).
    counted = ["voice_seconds"] if demo and settings.voice_enabled else []
    return {**summary, "demo": demo, "countedInDemo": counted}


# ---------- a trava da franquia, para as rotas que chamam a IA ----------

@dataclass(frozen=True)
class Charge:
    """O que um pedido gastou da franquia, para devolver se a IA nem chegou a trabalhar."""

    workspace_id: int
    metrics: tuple[str, ...]
    when: datetime  # o mesmo instante do gasto: a devolução cai no mesmo mês, mesmo na virada


def charge(db: Session, account: Account, *metrics: str) -> Charge | None:
    """Gasta 1 de cada franquia (todas ou nenhuma) antes de a rota chamar a IA, e já faz o commit: a escrita não fica
    segurando o banco durante a chamada. As chamadas de IA do resto do pedido ficam na conta desta empresa (o plano
    dela escolhe o modelo e o uso é registrado em ai_usage).

    Sem a chave da IA (modo demonstração) nada é gasto e devolve None. Medida fora do plano responde 402; franquia
    do mês no fim, 429, sempre com a mensagem amigável. Chame depois das validações (404, 422), logo antes do
    trabalho, para um pedido recusado nunca gastar."""
    if not settings.agent_ai_enabled:
        return None
    plan, workspace_id = account.plan, account.workspace_id
    when = now_utc()
    for metric in metrics:
        if quota.limit_for(plan, metric) == 0:
            db.rollback()
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, plans.not_included_message(metric))
        if not quota.consume(db, workspace_id, metric, plan=plan, now=when).allowed:
            db.rollback()  # o que já tinha sido gasto neste pedido volta junto
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, plans.limit_message(metric, plan))
    db.commit()
    ai_router.bill_to(db, workspace_id=workspace_id, plan=plan)
    return Charge(workspace_id, tuple(metrics), when)


def refund(db: Session, spent: Charge | None) -> None:
    """Devolve o gasto de um pedido em que a IA não chegou a gerar nada (serviço fora, muitos pedidos, sem conexão)."""
    if spent is None:
        return
    for metric in spent.metrics:
        quota.refund(db, spent.workspace_id, metric, now=spent.when)
    db.commit()


def refund_if_nothing_ran(db: Session, spent: Charge | None, error: BaseException) -> None:
    """Devolve o gasto quando a falha veio de uma IA que nem chegou a gerar (AIError.charged falso), mesmo que quem
    chamou tenha embrulhado o erro (`raise OutroErro(...) from exc`). Falha que pode ter custado, fica gasta."""
    cause: BaseException | None = error
    while cause is not None:
        if isinstance(cause, ai_router.AIError):
            if not cause.charged:
                refund(db, spent)
            return
        cause = cause.__cause__
