"""API do painel web: conta, cérebro, conectores, automações e chat com o agente."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_account
from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    hash_session_token,
    new_session_token,
    verify_password,
)
from app.models.account import Account, AccountSession
from app.models.business_brain import AgentAutomation
from app.models.workspace import Workspace
from app.schemas.business import (
    AutomationPatch,
    ConnectionIn,
    LoginIn,
    PlanIn,
    ProposalDecisionIn,
    SignupIn,
    SiteIn,
    TextIn,
)
from app.services.business import agent_service as agent
from app.services.business import workspace_state as ws
from app.services.business.catalog import CONNECTORS_BY_ID
from app.utils.datetime_utils import now_utc

router = APIRouter(prefix="/api", tags=["painel"])


# ---------- conta ----------

def _me(db: Session, account: Account) -> dict:
    return {
        "user": {"name": account.name, "email": account.email},
        "company": {"name": account.workspace.name, "site": account.site_url or ""},
        "plan": account.plan,
        "agentMode": "ai" if settings.agent_ai_enabled else "demo",
        "canSwitchPlan": settings.allow_plan_switch_without_payment and not settings.is_production,
    }


def _start_session(db: Session, account: Account, response: Response) -> None:
    token = new_session_token()
    ttl = timedelta(days=settings.session_ttl_days)
    db.add(AccountSession(account_id=account.id, token_hash=hash_session_token(token), expires_at=now_utc() + ttl))
    db.commit()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=int(ttl.total_seconds()),
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
    )


@router.post("/auth/signup", status_code=status.HTTP_201_CREATED)
def signup(body: SignupIn, response: Response, db: Session = Depends(get_db)) -> dict:
    if db.scalar(select(Account.id).where(Account.email == body.email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com esse e-mail. Tente entrar.")
    workspace = Workspace(name=body.company, type="business")
    db.add(workspace)
    db.flush()
    account = Account(
        workspace_id=workspace.id, name=body.name, email=body.email, password_hash=hash_password(body.password)
    )
    db.add(account)
    ws.add_facts(db, workspace.id, "identity", [f"Nome: {body.company}"], source="signup")
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com esse e-mail. Tente entrar.") from exc
    _start_session(db, account, response)
    return _me(db, account)


@router.post("/auth/login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)) -> dict:
    account = db.scalar(select(Account).where(Account.email == body.email))
    valid = verify_password(body.password, account.password_hash if account else DUMMY_PASSWORD_HASH)
    if account is None or not valid:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    _start_session(db, account, response)
    return _me(db, account)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> None:
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        session = db.scalar(select(AccountSession).where(AccountSession.token_hash == hash_session_token(token)))
        if session is not None:
            db.delete(session)
            db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")


@router.get("/me")
def me(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    return _me(db, account)


@router.post("/account/plan")
def set_plan(body: PlanIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    if not settings.allow_plan_switch_without_payment or settings.is_production:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A assinatura é feita pelo checkout.")
    account.plan = body.plan
    db.commit()
    return _me(db, account)


# ---------- cérebro ----------

@router.get("/brain")
def brain(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    return {"layers": ws.brain_layers(db, account.workspace_id)}


@router.post("/brain/site")
def brain_site(body: SiteIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    try:
        note = agent.read_site_into_brain(db, account, body.url)
    except agent.InvalidSiteUrl as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except agent.SiteReadError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    return {"layers": ws.brain_layers(db, account.workspace_id), "note": note}


# ---------- conectores e automações ----------

@router.get("/connections")
def list_connections(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    return {"connectors": ws.connections(db, account.workspace_id)}


@router.put("/connections/{connector}")
def update_connection(
    connector: str,
    body: ConnectionIn,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    try:
        ws.set_connection(db, account, connector, body.connected, body.permission)
    except ws.ConnectorUnavailable as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esse conector ainda não está disponível.") from exc
    except ws.PlanRequired as exc:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "Esse conector faz parte do plano Pro.") from exc
    db.commit()
    return {"connectors": ws.connections(db, account.workspace_id)}


@router.get("/automations")
def list_automations(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    return {"automations": ws.automations(db, account.workspace_id)}


@router.patch("/automations/{automation_id}")
def patch_automation(
    automation_id: int,
    body: AutomationPatch,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    row = db.get(AgentAutomation, automation_id)
    if row is None or row.workspace_id != account.workspace_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Automação não encontrada.")
    row.active = body.active
    db.commit()
    return {"automations": ws.automations(db, account.workspace_id)}


# ---------- chat com o agente ----------

@router.get("/threads")
def threads(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    return {"threads": agent.list_threads(db, account)}


@router.get("/threads/{thread_id}")
def thread(thread_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    try:
        return agent.thread_out(agent.get_thread(db, account, thread_id))
    except agent.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversa não encontrada.") from exc


@router.post("/threads", status_code=status.HTTP_201_CREATED)
def new_thread(body: TextIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    return agent.thread_out(agent.create_thread(db, account, body.text.strip()))


@router.post("/threads/{thread_id}/messages")
def send_message(
    thread_id: str, body: TextIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> dict:
    try:
        return agent.thread_out(agent.post_message(db, account, thread_id, body.text.strip()))
    except agent.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversa não encontrada.") from exc


@router.post("/threads/{thread_id}/messages/{message_id}/decision")
def decide_proposal(
    thread_id: str,
    message_id: str,
    body: ProposalDecisionIn,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    try:
        message, note = agent.decide(db, account, thread_id, message_id, body.decision)
    except agent.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proposta não encontrada.") from exc
    except agent.InvalidDecision as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except ws.PlanRequired as exc:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "Automações fazem parte do plano Pro.") from exc
    except agent.ConnectorRequired as exc:
        name = CONNECTORS_BY_ID[exc.connector].name if exc.connector in CONNECTORS_BY_ID else exc.connector
        raise HTTPException(status.HTTP_409_CONFLICT, f"Conecte o {name} antes de ativar.") from exc
    except agent.InvalidSiteUrl as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except agent.SiteReadError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    return {"message": agent.message_out(message), "note": note}
