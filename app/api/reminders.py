"""Rotas dos lembretes e contas a pagar do dono (F1.4): listar, concluir, adiar e apagar.

A empresa vem sempre da sessão (get_current_account); lembrete de outra empresa responde 404. As datas que chegam sem
fuso são hora de São Paulo, e o servidor confere que estão no futuro. Quem cria os lembretes é a Mira, pelo chat
(ações create_reminder e create_payable, F1.3); estas rotas são o "Feito", o "Adiar" e o "Apagar" do dono.
"""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_account
from app.core.database import get_db
from app.models.account import Account
from app.services.business import reminders
from app.services.business import workspace_state as ws

router = APIRouter(prefix="/api", tags=["lembretes"])

NOT_FOUND = "Não achei esse lembrete."


class DoneIn(BaseModel):
    """`dueAt`: o vencimento que a tela mostrava. Repetir o mesmo "Feito" não pula uma vez de um lembrete repetido."""

    model_config = ConfigDict(populate_by_name=True)

    due_at: datetime | None = Field(default=None, alias="dueAt")


class SnoozeIn(BaseModel):
    """`until`: até quando adiar (ISO 8601; sem fuso, hora de São Paulo)."""

    until: datetime


@router.get("/reminders")
def list_reminders(
    state: Literal["open", "done"] = Query("open", alias="status"),
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    """Abertos na ordem em que eu vou avisar; concluídos, do mais recente para o mais antigo."""
    workspace_id = account.workspace_id
    rows = reminders.by_remind_time(db, workspace_id) if state == "open" else reminders.done_recently(db, workspace_id)
    return {"reminders": [reminders.reminder_out(r) for r in rows]}


@router.post("/reminders/{reminder_id}/done")
def complete_reminder(
    reminder_id: str,
    body: DoneIn | None = None,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    ws.lock_account(db, account.id)  # conta apagada em outra aba no meio do pedido: 401, e nada fica guardado
    try:
        reminder = reminders.complete(db, account.workspace_id, reminder_id, occurrence=body.due_at if body else None)
    except reminders.ReminderNotFound as exc:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from exc
    except reminders.ReminderNotOpen as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    db.commit()
    return {"reminder": reminders.reminder_out(reminder)}


@router.post("/reminders/{reminder_id}/snooze")
def snooze_reminder(
    reminder_id: str,
    body: SnoozeIn,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    ws.lock_account(db, account.id)
    try:
        reminder = reminders.snooze(db, account.workspace_id, reminder_id, until=body.until)
    except reminders.ReminderNotFound as exc:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from exc
    except reminders.ReminderNotOpen as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except reminders.InvalidReminder as exc:  # já passou, longe demais ou antes do vencimento
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    db.commit()
    return {"reminder": reminders.reminder_out(reminder)}


@router.delete("/reminders/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reminder(
    reminder_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> Response:
    ws.lock_account(db, account.id)
    try:
        reminders.delete(db, account.workspace_id, reminder_id)
    except reminders.ReminderNotFound as exc:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from exc
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
