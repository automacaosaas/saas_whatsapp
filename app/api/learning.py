"""Rotas do aprendizado da empresa: as chaves do dono em Privacidade e segurança, seção "Como eu fico melhor"
("Organizar meu Cérebro à noite" e "Ajudar a melhorar a Luvela"). Veja app/services/business/learning.py.

A empresa vem sempre da sessão (get_current_account), nunca do corpo do pedido. Mudar uma chave deixa uma linha no
Histórico; desligar a noite cancela a rodada em andamento e descarta o pedido dela que ainda está num lote.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.orm import Session

from app.api.deps import get_current_account
from app.core.database import get_db
from app.models.account import Account
from app.services.business import learning
from app.services.business import workspace_state as ws

router = APIRouter(prefix="/api", tags=["aprendizado"])


class LearningSettingsIn(BaseModel):
    """O que mudar (o que não vem fica como está). Só sim ou não: "true" em texto não vale."""

    model_config = ConfigDict(extra="forbid")

    sleep: StrictBool | None = None
    network: StrictBool | None = None


@router.get("/learning/settings")
def get_learning_settings(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    """As chaves da empresa e se cada recurso está ligado no servidor (a tela só mostra o que está)."""
    return learning.read_settings(db, account)


@router.put("/learning/settings")
def put_learning_settings(
    body: LearningSettingsIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> dict:
    ws.lock_account(db, account.id)  # conta apagada em outra aba no meio do pedido: 401, e nada fica guardado
    learning.update_settings(db, account, sleep=body.sleep, network=body.network)
    db.commit()
    return learning.read_settings(db, account)
