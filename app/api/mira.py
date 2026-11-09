"""Rotas da Mira que age: decidir, desfazer e corrigir ações tipadas, "útil / não ajudou" (F1.3).

A empresa vem sempre da sessão (get_current_account), nunca do corpo do pedido nem do modelo. Ação ou mensagem de
outra empresa responde 404, igual à que não existe.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_account
from app.core.database import get_db
from app.models.account import Account
from app.models.mira_action import ACTION_STATUSES, MiraAction
from app.schemas.business import ActionCorrectIn, ActionDecisionIn, FeedbackIn
from app.services.business import actions, plans
from app.services.business import agent_service as agent
from app.services.business import workspace_state as ws

router = APIRouter(prefix="/api", tags=["mira"])

ACTION_NOT_FOUND = "Não achei essa ação."
MESSAGE_NOT_FOUND = "Não achei essa resposta."


def _plan_needed(exc: plans.PlanRequired) -> HTTPException:
    name = plans.PLAN_NAMES.get(exc.required, exc.required)
    return HTTPException(status.HTTP_402_PAYMENT_REQUIRED, f"Isso faz parte do plano {name}.")


@router.get("/mira/actions")
def list_actions(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    """As ações da empresa, das mais novas para as mais antigas (`status=pending`: os cartões esperando o dono)."""
    if status_filter is not None and status_filter not in ACTION_STATUSES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Estado de ação desconhecido.")
    query = select(MiraAction).where(MiraAction.workspace_id == account.workspace_id)
    if status_filter is not None:
        query = query.where(MiraAction.status == status_filter)
    rows = db.scalars(query.order_by(MiraAction.created_at.desc(), MiraAction.id).limit(limit))
    return {"actions": [actions.action_out(row) for row in rows]}


@router.post("/mira/actions/{action_id}/decision")
def decide_action(
    action_id: str, body: ActionDecisionIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> dict:
    """Aprovar executa na hora (o executor por código confere tudo de novo); "Agora não" guarda o motivo de um toque,
    se vier. Descartar de novo uma ação já descartada só acrescenta o motivo."""
    ws.lock_account(db, account.id)
    try:
        action = actions.decide(db, account.workspace_id, action_id, decision=body.decision, reason=body.reason)
        db.commit()
    except actions.ActionNotFound as exc:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, ACTION_NOT_FOUND) from exc
    except actions.ActionStateError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except plans.PlanRequired as exc:
        db.rollback()
        raise _plan_needed(exc) from exc
    return {"action": actions.action_out(action)}


@router.post("/mira/actions/{action_id}/undo")
def undo_action(action_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    ws.lock_account(db, account.id)
    try:
        action = actions.undo(db, account.workspace_id, action_id)
        db.commit()
    except actions.ActionNotFound as exc:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, ACTION_NOT_FOUND) from exc
    except actions.ActionStateError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return {"action": actions.action_out(action)}


@router.post("/mira/actions/{action_id}/correct")
def correct_action(
    action_id: str, body: ActionCorrectIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> dict:
    """O "Corrigir" do recibo de uma anotação: o Cérebro passa a dizer o texto certo (o antigo fica no histórico)."""
    ws.lock_account(db, account.id)
    try:
        action = actions.correct_action(db, account.workspace_id, action_id, text=body.text)
        db.commit()
    except actions.ActionNotFound as exc:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, ACTION_NOT_FOUND) from exc
    except actions.ActionStateError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return {"action": actions.action_out(action)}


@router.post("/mira/actions/{action_id}/interest")
def note_interest(action_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    """"Quero quando ficar pronto", no cartão do que falta: vira um sinal para a equipe (uma vez por cartão)."""
    try:
        action = actions.note_interest(db, account.workspace_id, action_id)
        db.commit()
    except actions.ActionNotFound as exc:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, ACTION_NOT_FOUND) from exc
    except actions.ActionStateError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return {"action": actions.action_out(action)}


THREAD_NOT_FOUND = "Não achei essa conversa."


@router.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_thread(thread_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> Response:
    """"Apagar conversa": as mensagens saem de vez. O que a Mira anotou no Cérebro e os lembretes continuam lá."""
    ws.lock_account(db, account.id)
    try:
        agent.delete_thread(db, account, thread_id)
    except agent.NotFound as exc:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, THREAD_NOT_FOUND) from exc
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/threads/{thread_id}/messages/{message_id}/feedback")
def message_feedback(
    thread_id: str,
    message_id: str,
    body: FeedbackIn,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    """"Útil / não ajudou" numa resposta da Mira. Só o código vai para os sinais; o último toque vale."""
    try:
        value = agent.set_feedback(db, account, thread_id, message_id, body.value)
    except agent.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, MESSAGE_NOT_FOUND) from exc
    return {"feedback": value}
