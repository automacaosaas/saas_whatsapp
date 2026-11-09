"""Rotas da empresa (F1.2): o ramo do negócio e o que vem do roteiro dele (primeiros passos, o que falta saber, o que
falta para cada trabalho) e o ok do dono nas informações propostas do Cérebro.

A empresa vem sempre da sessão (get_current_account), nunca do corpo do pedido.
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_account
from app.core.database import get_db
from app.models.account import Account
from app.services.business import brain, company, first_steps, requirements
from app.services.business import workspace_state as ws

router = APIRouter(prefix="/api", tags=["empresa"])

JOB_NOT_FOUND = "Não conheço esse trabalho."
FACT_NOT_FOUND = "Não achei essa informação no Cérebro."
FACT_NOT_PROPOSED = "Essa informação já não está esperando o seu ok."
FACT_FROM_ROUTINE = "Essa informação vem de uma rotina. Para mudar, use a tela Rotinas."


class SegmentIn(BaseModel):
    segment: Literal["restaurante_delivery", "beleza", "servicos", "generico"]
    # owner: o dono escolheu na lista; mira: o dono confirmou o palpite ("Acertei?"). Só muda a linha do Histórico.
    source: Literal["owner", "mira"] = "owner"


@router.get("/company")
def get_company(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    """O ramo (ou o palpite, enquanto o dono não escolheu), a lista de ramos e os primeiros passos do roteiro."""
    return first_steps.profile(db, account)


@router.put("/company/segment")
def put_segment(
    body: SegmentIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> dict:
    ws.lock_account(db, account.id)  # conta apagada em outra aba no meio do pedido: 401, e nada fica guardado
    company.set_segment(db, account, body.segment, source=body.source)
    db.commit()
    return first_steps.profile(db, account)


@router.get("/brain/gaps")
def brain_gaps(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    """O que eu ainda não sei, na ordem em que vale a pena perguntar, e quanto do essencial do roteiro eu já sei."""
    return brain.report_dict(brain.gap_report(db, account.workspace_id))


@router.get("/company/jobs")
def list_jobs(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    """Cada trabalho do roteiro e o que falta para ele, calculado pelo código (plano, conexões e o que existe)."""
    return {"jobs": [requirements.job_out(job) for job in requirements.all_jobs(db, account)]}


@router.get("/company/jobs/{job_id}")
def get_job(job_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    try:
        return requirements.job_out(requirements.job_status(db, account, job_id))
    except requirements.UnknownJob as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, JOB_NOT_FOUND) from exc


def _decide_fact(db: Session, account: Account, fact_id: int, accept: bool) -> dict:
    ws.lock_account(db, account.id)
    try:
        if accept:
            ws.confirm_fact(db, account.workspace_id, fact_id)
        else:
            ws.reject_fact(db, account.workspace_id, fact_id)
        db.commit()
    except ws.FactNotFound as exc:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, FACT_NOT_FOUND) from exc
    except ws.FactLocked as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, FACT_FROM_ROUTINE) from exc
    except ws.InvalidFactState as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, FACT_NOT_PROPOSED) from exc
    return {"layers": ws.brain_layers(db, account.workspace_id)}


@router.post("/brain/facts/{fact_id}/confirm")
def confirm_fact(fact_id: int, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    """O dono confirma uma informação proposta (uma dedução, um dado de nota fiscal, um valor em conflito)."""
    return _decide_fact(db, account, fact_id, accept=True)


@router.post("/brain/facts/{fact_id}/reject")
def reject_fact(fact_id: int, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    """O dono diz que a informação proposta não está certa: ela sai da tela e fica só no histórico."""
    return _decide_fact(db, account, fact_id, accept=False)
