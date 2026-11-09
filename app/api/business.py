"""API do painel web: conta, cérebro, conectores, automações e chat com o agente."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api import limits
from app.api.deps import (
    clear_session_cookie,
    get_current_account,
    get_current_session,
    reject_common_password,
    session_token,
    set_device_cookie,
    set_session_cookie,
    trusted_device,
)
from app.api.usage import charge as spend_franchise  # franquia do mês das rotas de IA (F1.1)
from app.api.usage import refund as refund_franchise
from app.api.usage import refund_if_nothing_ran
from app.core import access_log, rate_limit
from app.core.config import settings
from app.core.database import get_db, valid_id
from app.core.security import (
    PasswordCheckBusy,
    dummy_password_hash,
    hash_password,
    hash_session_token,
    needs_rehash,
    new_session_token,
    password_check_slot,
    verify_password,
)
from app.models.account import Account, AccountSession
from app.models.business_brain import AgentAutomation
from app.models.workspace import Workspace
from app.schemas.business import (
    AutomationPatch,
    ConnectionIn,
    FactIn,
    FactPatch,
    LoginIn,
    PlanIn,
    ProposalDecisionIn,
    SignupIn,
    SiteIn,
)
from app.services.business import agent_service as agent
from app.services.business import plans, watch
from app.services.business import workspace_state as ws
from app.services.business.activity import log_activity
from app.services.business.ai_router import TIER_LABELS
from app.services.business.catalog import CONNECTORS_BY_ID
from app.services.business.company import segment_out
from app.services.voice import messages as voice_messages
from app.services.voice.transcription import voice_status
from app.utils.datetime_utils import now_utc

router = APIRouter(prefix="/api", tags=["painel"])

LOGIN_FAILURES = 5  # por e-mail + IP, dentro da janela
LOGIN_WINDOW_SECONDS = 15 * 60
# Por e-mail, somando todos os IPs, em 1 hora. Não vale para o navegador onde o dono já entrou (cookie de aparelho):
# quem chuta de vários IPs tranca só os outros navegadores, nunca o do dono.
LOGIN_FAILURES_PER_EMAIL = 20
LOGIN_ATTEMPTS_PER_IP = 100  # por IP, somando todos os e-mails, dentro da janela
# Senhas erradas por IP, somando todos os e-mails, dentro da janela: cada conferência custa ~0,3 s de máquina, e uma
# rajada de um IP só não pode ocupar a fila das senhas (a resposta passa a ser 429 na hora, sem conta nenhuma).
LOGIN_FAILURES_PER_IP = 30
SIGNUPS_PER_HOUR = 10  # por IP

# Conversa com o dono e leitura de site usam o nível de IA mais caro (deep): limites por conta, em todos os planos.
OWNER_CHAT_PER_HOUR = 40
SITE_READS_PER_DAY = 10  # pela tela Cérebro ou aprovando uma proposta de leitura do site
OWNER_CHAT_LIMIT = "Conversamos bastante na última hora! Me dá um tempinho e a gente continua daqui a pouco."
SITE_READ_LIMIT = (
    f"Já li sites {SITE_READS_PER_DAY} vezes nas últimas 24 horas, que é o limite por enquanto. "
    "Mais tarde eu leio de novo."
)
ROUTINES_NEED_PRO = "Rotinas automáticas fazem parte do plano Pro."


def _limit_owner_chat(account: Account) -> None:
    key = limits.account_key(limits.OWNER_CHAT, account.id)
    limits.enforce(key, OWNER_CHAT_PER_HOUR, 3600, OWNER_CHAT_LIMIT)


def _limit_site_reads(account: Account) -> None:
    key = limits.account_key(limits.SITE_READ, account.id)
    limits.enforce(key, SITE_READS_PER_DAY, 86400, SITE_READ_LIMIT)


def _give_back_site_read(db: Session, account_id: int, spent) -> None:
    """A decisão não chegou a ler o site (link inválido, proposta já decidida por outro toque): a leitura do mês e a
    do dia voltam."""
    refund_franchise(db, spent)
    rate_limit.refund(limits.account_key(limits.SITE_READ, account_id))


# ---------- conta ----------

def _me(db: Session, account: Account) -> dict:
    return {
        "user": {"name": account.name, "email": account.email},
        # O ramo confirmado pelo dono (ou null) e o nome dele na tela (F1.2).
        "company": {"name": account.workspace.name, "site": account.site_url or "", **segment_out(account.workspace)},
        "plan": account.plan,
        "agentMode": "ai" if settings.agent_ai_enabled else "demo",
        "ai": dict(TIER_LABELS),
        "canSwitchPlan": settings.allow_plan_switch_without_payment and not settings.is_production,
        "voice": voice_status(),  # sem a chave do transcritor, o painel nem mostra o microfone
    }


def _start_session(db: Session, account: Account, response: Response) -> None:
    token = new_session_token()
    ttl = timedelta(days=settings.session_ttl_days)
    db.add(AccountSession(account_id=account.id, token_hash=hash_session_token(token), expires_at=now_utc() + ttl))
    db.commit()
    set_session_cookie(response, token, int(ttl.total_seconds()))


@router.post("/auth/signup", status_code=status.HTTP_201_CREATED)
def signup(body: SignupIn, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    key = f"signup:{limits.client_ip(request)}"
    limits.enforce(key, SIGNUPS_PER_HOUR, 3600, limits.TOO_MANY_ATTEMPTS)
    if db.scalar(select(Account.id).where(Account.email == body.email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com esse e-mail. Tente entrar.")
    reject_common_password(body.password)
    try:
        password_hash = hash_password(body.password)  # antes de gravar: com a fila das senhas cheia, 429 e nada fica
    except PasswordCheckBusy:
        rate_limit.refund(key)  # o cadastro nem começou: não conta no limite
        raise
    workspace = Workspace(name=body.company, type="business")
    db.add(workspace)
    db.flush()
    account = Account(workspace_id=workspace.id, name=body.name, email=body.email, password_hash=password_hash)
    db.add(account)
    ws.add_facts(db, workspace.id, "identity", [f"Nome: {body.company}"], source="signup")
    log_activity(db, workspace.id, "system", "account_created", "Conta criada")
    watch.welcome(db, workspace.id)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com esse e-mail. Tente entrar.") from exc
    access_log.record(db, request, access_log.SIGNUP, account.id)
    _start_session(db, account, response)
    set_device_cookie(response, account)  # este navegador fica marcado como do dono
    return _me(db, account)


@router.post("/auth/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    # Toda tentativa conta; a certa zera a contagem. Assim só as falhas seguidas levam ao bloqueio.
    ip = limits.client_ip(request)
    ip_attempts, ip_failures = f"login_ip:{ip}", f"login_fail_ip:{ip}"
    email_and_ip, email_only = f"login:{body.email}:{ip}", f"login_email:{body.email}"
    # Primeiro os tetos por IP, que são baratos: um IP só não enche a memória com chaves de e-mails inventados, nem
    # ocupa a fila das senhas com chutes (passou do teto, 429 na hora, sem conferir senha nem gravar nada).
    limits.enforce(ip_attempts, LOGIN_ATTEMPTS_PER_IP, LOGIN_WINDOW_SECONDS, limits.TOO_MANY_ATTEMPTS)
    limits.enforce(ip_failures, LOGIN_FAILURES_PER_IP, LOGIN_WINDOW_SECONDS, limits.TOO_MANY_ATTEMPTS)
    limits.enforce(email_and_ip, LOGIN_FAILURES, LOGIN_WINDOW_SECONDS, limits.TOO_MANY_ATTEMPTS)
    failures = [ip_failures, email_and_ip]  # as contagens de falha que esta tentativa abriu
    try:
        # O lugar na fila das senhas vem antes do banco: cada IP ocupa no máximo 2 e a fila inteira tem 6. Cheia, 429 na
        # hora, sem consulta nenhuma (a rajada não disputa o banco com quem está usando o app).
        with limits.password_check_slot(ip), password_check_slot():
            account = db.scalar(select(Account).where(Account.email == body.email))
            # Trocar de IP a cada chute não adianta: o e-mail também tem um teto, somando todos os IPs. Só o navegador
            # onde o dono já entrou (cookie de aparelho, que ninguém mais consegue fazer) fica fora dele: assim quem
            # chuta a senha de vários IPs não tranca o dono do lado de fora.
            if account is None or not trusted_device(request, account):
                limits.enforce(email_only, LOGIN_FAILURES_PER_EMAIL, 3600, limits.TOO_MANY_ATTEMPTS)
                failures.append(email_only)
            # Com e-mail que não existe, a conferência é contra um hash qualquer: o tempo de resposta é o mesmo.
            valid = verify_password(body.password, account.password_hash if account else dummy_password_hash())
    except PasswordCheckBusy:
        # Nada foi conferido: não é falha (a tentativa em si continua contando no teto por IP).
        for key in failures:
            rate_limit.refund(key)
        raise
    if account is None or not valid:
        # Registro de acesso da tentativa (sem o e-mail digitado); o commit vem antes do 401.
        access_log.record(db, request, access_log.LOGIN_FAILED, account.id if account else None)
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    rate_limit.refund(ip_failures)  # senha certa não é falha
    rate_limit.reset(email_and_ip)
    if email_only in failures:
        # Só o login que passou pelo teto do e-mail zera a conta dele: o do navegador do dono não apaga os chutes que
        # vieram de outros IPs (senão cada entrada do dono daria mais 20 chutes a quem ataca).
        rate_limit.reset(email_only)
    if needs_rehash(account.password_hash):
        # Hash de antes (N=2^14): regravado agora com os parâmetros atuais, com a senha que acabou de dar certo. Com a
        # fila das senhas cheia, fica para o próximo login certo (a senha já conferiu: o dono entra do mesmo jeito).
        try:
            account.password_hash = hash_password(body.password)
        except PasswordCheckBusy:
            pass
    access_log.record(db, request, access_log.LOGIN, account.id)
    _start_session(db, account, response)
    set_device_cookie(response, account)  # depois da regravação: a marca vale para o hash de agora
    return _me(db, account)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> None:
    token = session_token(request)
    if token:
        session = db.scalar(select(AccountSession).where(AccountSession.token_hash == hash_session_token(token)))
        if session is not None:
            access_log.record(db, request, access_log.LOGOUT, session.account_id)
            db.delete(session)
            db.commit()
    clear_session_cookie(response)


@router.get("/me")
def me(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    return _me(db, account)


@router.get("/session")
def current_session(request: Request, db: Session = Depends(get_db)) -> dict:
    """Quem está usando o painel, para a tela abrir sem erro no navegador: {"me": {...}} com a sessão e {"me": null}
    sem ela (ou com ela vencida). O GET /me continua respondendo 401 sem sessão."""
    try:
        session = get_current_session(request, db)
    except HTTPException:
        return {"me": None}
    return {"me": _me(db, session.account)}


@router.post("/account/plan")
def set_plan(body: PlanIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    if not settings.allow_plan_switch_without_payment or settings.is_production:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A assinatura é feita pelo checkout.")
    if body.plan != account.plan:
        log_activity(db, account.workspace_id, "owner", "plan_changed", f"Plano alterado para {plans.PLAN_NAMES[body.plan]}")
        account.plan = body.plan
        ws.apply_plan_limits(db, account)  # saindo do Pro: pausa as rotinas e desliga as conexões do Pro
    db.commit()
    return _me(db, account)


# ---------- cérebro ----------

@router.get("/brain")
def brain(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    return {"layers": ws.brain_layers(db, account.workspace_id)}


@router.post("/brain/site")
def brain_site(body: SiteIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    workspace_id = account.workspace_id
    spent = None
    try:
        agent.normalize_site_url(body.url)  # link inválido nem gasta uma das leituras do dia
        _limit_site_reads(account)
        spent = spend_franchise(db, account, "site_reads")  # leituras do mês, só com a IA (402/429 amigáveis)
        read = agent.read_site_for(db, account, body.url)
    except agent.InvalidSiteUrl as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except agent.SiteReadError as exc:
        refund_if_nothing_ran(db, spent, exc)  # a IA nem chegou a ler (fora do ar, sem conexão): a leitura volta
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    # `segment`: o palpite de ramo da leitura (null quando não deu para saber ou o ramo já foi confirmado).
    return {"layers": ws.brain_layers(db, workspace_id), "note": read.note, "segment": read.segment}


FACT_NOT_FOUND = "Não achei essa informação no Cérebro."
FACT_DUPLICATE = "Eu já sei disso: essa informação já está no Cérebro."
FACT_LAYER_FULL = (
    f"Essa camada já tem {ws.MAX_TAUGHT_PER_LAYER} informações, que é o máximo por enquanto. "
    "Corrija ou apague uma antes de me ensinar outra."
)
FACT_FROM_ROUTINE = "Essa informação vem de uma rotina. Para mudar, use a tela Rotinas."
FACT_UNKNOWN_PLACE = "Não reconheço esse lugar do Cérebro. Atualize a página e tente de novo."


def _fact_conflict(db: Session, detail: str) -> HTTPException:
    db.rollback()
    return HTTPException(status.HTTP_409_CONFLICT, detail)


@router.post("/brain/facts", status_code=status.HTTP_201_CREATED)
def teach_fact(body: FactIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    workspace_id = account.workspace_id
    ws.lock_account(db, account.id)  # conta apagada em outra aba no meio do pedido: 401, e nada fica guardado
    try:
        fact = ws.teach_fact(db, workspace_id, body.layer, body.text, key=body.key)
        db.commit()
    except ws.UnknownPlace as exc:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, FACT_UNKNOWN_PLACE) from exc
    except ws.FactLocked as exc:
        raise _fact_conflict(db, FACT_FROM_ROUTINE) from exc
    except ws.LayerFull as exc:
        raise _fact_conflict(db, FACT_LAYER_FULL) from exc
    except (ws.DuplicateFact, IntegrityError) as exc:  # IntegrityError: outro pedido guardou o mesmo texto agora
        raise _fact_conflict(db, FACT_DUPLICATE) from exc
    return {"layers": ws.brain_layers(db, workspace_id), "fact": ws.fact_out(fact)}


@router.patch("/brain/facts/{fact_id}")
def correct_fact(
    fact_id: int, body: FactPatch, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> dict:
    """Corrigir encerra a informação antiga (fica no histórico) e cria outra, com um id novo, que vem em `fact`."""
    workspace_id = account.workspace_id
    try:
        fact = ws.correct_fact(db, workspace_id, fact_id, body.text) or ws.get_fact(db, workspace_id, fact_id)
        db.commit()
    except ws.FactNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, FACT_NOT_FOUND) from exc
    except ws.FactLocked as exc:
        raise _fact_conflict(db, FACT_FROM_ROUTINE) from exc
    except (ws.DuplicateFact, IntegrityError) as exc:
        raise _fact_conflict(db, FACT_DUPLICATE) from exc
    return {"layers": ws.brain_layers(db, workspace_id), "fact": ws.fact_out(fact)}


@router.delete("/brain/facts/{fact_id}")
def forget_fact(fact_id: int, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    workspace_id = account.workspace_id
    try:
        ws.forget_fact(db, workspace_id, fact_id)
        db.commit()
    except ws.FactNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, FACT_NOT_FOUND) from exc
    except ws.FactLocked as exc:
        raise _fact_conflict(db, FACT_FROM_ROUTINE) from exc
    return {"layers": ws.brain_layers(db, workspace_id)}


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
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Essa conexão ainda não está disponível.") from exc
    except plans.PlanRequired as exc:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "Essa conexão faz parte do plano Pro.") from exc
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
    # Um id de 2**63 em diante quebraria no banco (500): essa rotina não existe.
    row = db.get(AgentAutomation, automation_id) if valid_id(automation_id) else None
    if row is None or row.workspace_id != account.workspace_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rotina não encontrada.")
    if body.active and not row.active and not plans.includes(account.plan, "pro"):  # pausar vale em qualquer plano
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, ROUTINES_NEED_PRO)
    if body.active != row.active:
        action, state = ("automation_activated", "ativada") if body.active else ("automation_paused", "pausada")
        log_activity(db, account.workspace_id, "owner", action, f"Rotina {state}: {row.title}")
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
        return voice_messages.with_via(db, agent.thread_out(agent.get_thread(db, account, thread_id)))
    except agent.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversa não encontrada.") from exc


# `via`: o dono escreveu ("text") ou mandou um áudio que virou texto ("voice"); a mensagem dele sai com a marca.
@router.post("/threads", status_code=status.HTTP_201_CREATED)
def new_thread(
    body: voice_messages.OwnerMessageIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> dict:
    _limit_owner_chat(account)  # antes de gravar: no 429 nenhuma conversa nem mensagem fica salva
    voice_messages.expect_owner_message(db, body.via)
    _check_context(db, account, body)  # a coisa aberta na tela é de outra empresa: 404 sem gastar a franquia
    spent = spend_franchise(db, account, "owner_requests")  # pedidos à Mira do mês, só com a IA; no 429 nada fica salvo
    created = agent.create_thread(
        db, account, body.text.strip(), body.context, via=body.via, on_unbilled=lambda: refund_franchise(db, spent)
    )
    return voice_messages.with_via(db, agent.thread_out(created))


@router.post("/threads/{thread_id}/messages")
def send_message(
    thread_id: str,
    body: voice_messages.OwnerMessageIn,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    _limit_owner_chat(account)
    voice_messages.expect_owner_message(db, body.via)
    try:
        agent.get_thread(db, account, thread_id)  # conversa de outra empresa ou inexistente: 404 sem gastar a franquia
        _check_context(db, account, body)
        spent = spend_franchise(db, account, "owner_requests")
        # A IA nem chegou a responder (fora do ar, sem conexão): o pedido do mês volta.
        sent = agent.post_message(
            db,
            account,
            thread_id,
            body.text.strip(),
            body.context,
            via=body.via,
            on_unbilled=lambda: refund_franchise(db, spent),
        )
        return voice_messages.with_via(db, agent.thread_out(sent))
    except agent.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversa não encontrada.") from exc


CONTEXT_NOT_FOUND = "Não achei o que está aberto na tela. Atualize a página e tente de novo."


def _check_context(db: Session, account: Account, body: voice_messages.OwnerMessageIn) -> None:
    """O contexto do painel da Mira: a tela já foi conferida no formato (422); a coisa aberta tem de ser da conta."""
    try:
        agent.resolve_context(db, account, body.context)
    except agent.ContextNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, CONTEXT_NOT_FOUND) from exc


@router.post("/threads/{thread_id}/messages/{message_id}/decision")
def decide_proposal(
    thread_id: str,
    message_id: str,
    body: ProposalDecisionIn,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    spent = None
    reading = False  # gastou a leitura do dia (e a do mês, com a IA)
    account_id = account.id
    try:
        # Aprovar a leitura do site gasta uma das leituras do dia, a mesma conta da tela Cérebro. O link é conferido
        # antes: um link que não dá para ler nem gasta a leitura.
        if body.decision == "accept" and agent.pending_kind(db, account, thread_id, message_id) == "brain":
            agent.check_site_proposal(db, account, thread_id, message_id)
            _limit_site_reads(account)
            reading = True
            spent = spend_franchise(db, account, "site_reads")
        message, note = agent.decide(db, account, thread_id, message_id, body.decision, body.reason)
    except agent.NotFound as exc:
        if reading:
            _give_back_site_read(db, account_id, spent)
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proposta não encontrada.") from exc
    except agent.InvalidDecision as exc:
        if reading:
            _give_back_site_read(db, account_id, spent)
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except plans.PlanRequired as exc:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, ROUTINES_NEED_PRO) from exc
    except agent.ConnectorRequired as exc:
        name = CONNECTORS_BY_ID[exc.connector].name if exc.connector in CONNECTORS_BY_ID else exc.connector
        raise HTTPException(status.HTTP_409_CONFLICT, f"Conecte o {name} antes de ativar.") from exc
    except agent.InvalidSiteUrl as exc:
        if reading:
            _give_back_site_read(db, account_id, spent)
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except agent.SiteReadError as exc:
        refund_if_nothing_ran(db, spent, exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    return {"message": agent.message_out(message), "note": note}
