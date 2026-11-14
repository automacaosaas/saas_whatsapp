"""Planos e uso do mês (F1.1): os preços de cada plano, a lua do mês da empresa (o uso de IA por gasto) e as travas
que as rotas de IA usam antes de gastar qualquer coisa.

A empresa vem sempre da sessão (get_current_account). GET /plans não depende de login: são os preços públicos. A lua
(GET /usage/meter, e junto de /usage) nunca traz dinheiro: só porcentagens, estados e datas (spend.meter).
"""

from dataclasses import dataclass
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_account
from app.core.config import settings
from app.core.database import get_db
from app.models.account import Account
from app.services.business import ai_router, plans, quota, spend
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
    return {**summary, "demo": demo, "countedInDemo": counted, "meter": spend.meter(db, account)}


@router.get("/usage/meter")
def usage_meter(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    """A lua do mês da empresa da sessão (spec "A lua do mês", §6.2)."""
    return spend.meter(db, account)


# ---------- as travas, para as rotas que chamam a IA ----------

def usage_paused(message: str, state: str) -> HTTPException:
    """O 429 da lua: a frase no `detail` e o estado no cabeçalho X-Usage-State ("paused" ou "economy")."""
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message, headers={spend.USAGE_STATE_HEADER: state})


def check_usage(db: Session, account: Account, *, task: str, category: str | None = None) -> str:
    """Só lê, antes de gastar ou gravar qualquer coisa: 429 quando o mês da empresa encheu (X-Usage-State: paused) ou
    quando a tarefa pausa no modo econômico (economy). Devolve o modo que vale ("normal" ou "economy"). Sem a chave da
    IA, com USAGE_METER_ENFORCED=false ou com uma categoria que não enche a lua (a primeira leitura do site, os
    carrosséis), passa sempre."""
    if not settings.agent_ai_enabled or not settings.usage_meter_enforced:
        return "normal"
    if not spend.counts(spend.category_for(task, "request", explicit=category)):
        return "normal"
    found = spend.mode(db, account.workspace_id, account.plan)
    period = quota.period_for()
    if found == "stop":
        raise usage_paused(spend.stop_message(account.plan, period), "paused")
    if found == "economy" and task in spend.ECONOMY_PAUSED_TASKS:
        raise usage_paused(spend.economy_message(task, period), "economy")
    return found


@dataclass(frozen=True)
class Charge:
    """O que um pedido gastou dos trilhos do mês, para devolver se a IA nem chegou a trabalhar."""

    workspace_id: int
    metrics: tuple[str, ...]
    when: datetime  # o mesmo instante do gasto: a devolução cai no mesmo mês, mesmo na virada


def charge(
    db: Session, account: Account, *metrics: str, task: str | None = None, category: str | None = None
) -> Charge | None:
    """Antes de a rota chamar a IA: confere a lua (`check_usage`, com a tarefa) e gasta 1 de cada trilho (todos ou
    nenhum), e já faz o commit: a escrita não fica segurando o banco durante a chamada. As chamadas de IA do resto do
    pedido ficam na conta desta empresa (o plano dela escolhe o modelo, o uso é registrado em ai_usage e o gasto vai
    para a lua na `category` dada; sem ela, a da tarefa).

    Sem a chave da IA (modo demonstração) nada é gasto e devolve None. Medida fora do plano responde 402; lua cheia ou
    tarefa pausada no modo econômico, 429 com X-Usage-State; trilho no fim, 429 de uso justo, sempre com a mensagem
    amigável. Chame depois das validações (404, 422), logo antes do trabalho, para um pedido recusado nunca gastar."""
    if not settings.agent_ai_enabled:
        return None
    plan, workspace_id = account.plan, account.workspace_id
    if task is not None:
        check_usage(db, account, task=task, category=category)
    when = now_utc()
    for metric in metrics:
        if quota.limit_for(plan, metric) == 0:
            db.rollback()
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, plans.not_included_message(metric))
        if not quota.consume(db, workspace_id, metric, plan=plan, now=when).allowed:
            db.rollback()  # o que já tinha sido gasto neste pedido volta junto
            message = plans.limit_message(metric, plan, period=quota.period_for(when))
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message)
    db.commit()
    ai_router.bill_to(db, workspace_id=workspace_id, plan=plan, category=category)
    return Charge(workspace_id, tuple(metrics), when)


def refund(db: Session, spent: Charge | None) -> None:
    """Devolve o gasto de um pedido em que a IA não chegou a gerar nada (serviço fora, muitos pedidos, sem conexão,
    a lua cheia no meio do caminho)."""
    if spent is None:
        return
    for metric in spent.metrics:
        quota.refund(db, spent.workspace_id, metric, now=spent.when)
    db.commit()


def refund_if_nothing_ran(db: Session, spent: Charge | None, error: BaseException) -> bool:
    """Devolve o gasto quando a falha veio de uma IA que nem chegou a gerar (AIError.charged falso), mesmo que quem
    chamou tenha embrulhado o erro (`raise OutroErro(...) from exc`). Falha que pode ter custado, fica gasta. Devolve
    True quando nada rodou (e o gasto voltou); False quando a IA trabalhou, mesmo sem servir (o site que não deu para
    ler não tem AIError nenhum por trás)."""
    cause: BaseException | None = error
    while cause is not None:
        if isinstance(cause, ai_router.AIError):
            if not cause.charged:
                refund(db, spent)
                return True
            return False
        cause = cause.__cause__
    return False


def paused_cause(error: BaseException) -> ai_router.AIUsagePaused | None:
    """A pausa da lua por trás de um erro embrulhado (a leitura do site que virou SiteReadError), se houver."""
    cause: BaseException | None = error
    while cause is not None:
        if isinstance(cause, ai_router.AIUsagePaused):
            return cause
        cause = cause.__cause__
    return None
