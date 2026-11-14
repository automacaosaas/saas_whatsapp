"""Avisos ("A Luvela está de olho"). A verificação roda a cada consulta, antes de responder."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_account
from app.core.database import get_db, valid_id
from app.models.account import Account
from app.services.business import watch

router = APIRouter(prefix="/api", tags=["painel"])
NOTICE_NOT_FOUND = "Aviso não encontrado."


@router.get("/notices")
def notices(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    return watch.overview(db, account)


@router.post("/notices/{notice_id}/dismiss")
def dismiss_notice(notice_id: int, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    if not valid_id(notice_id):  # 2**63 e acima quebrariam no banco (500): esse aviso não existe
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOTICE_NOT_FOUND)
    try:
        watch.dismiss(db, account, notice_id)
    except watch.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOTICE_NOT_FOUND) from exc
    workspace_id = account.workspace_id
    return {"notices": watch.notices_out(db, workspace_id, watch.visible(db, workspace_id))}
