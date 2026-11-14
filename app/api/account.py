"""Privacidade e segurança: histórico, baixar os dados, trocar a senha, sair de todos os aparelhos e apagar a conta.

"Baixar os dados" (GET /api/account/export) leva o que é da empresa e serve a ela. Nunca leva dinheiro interno da
Luvela: nem o custo de cada chamada de IA (micro-dólares, tokens), nem o valor que o plano inclui no mês, nem tetos de
gasto. O uso de IA sai como datas, tipo de tarefa, resultado e contagens; o uso de cada mês, como as mesmas
porcentagens que o app mostra. Apagar a conta continua passando por todas as tabelas (WORKSPACE_TABLES).
"""

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.api import limits
from app.api.deps import (
    clear_device_cookie,
    clear_session_cookie,
    get_current_account,
    get_current_session,
    reject_common_password,
    set_device_cookie,
)
from app.core import access_log, rate_limit
from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import PasswordCheckBusy, hash_password, verify_password
from app.models.access_log import AccessLog
from app.models.account import Account, AccountSession
from app.models.agent_activity import AgentActivity
from app.models.agent_notice import AgentNotice
from app.models.ai_batch import AIBatchItem
from app.models.ai_usage import AIUsage, UsageCounter, WorkspaceSpendCounter
from app.models.business_brain import (
    AgentAutomation,
    AgentMessage,
    AgentThread,
    BrainFact,
    BrainGap,
    BrainSnapshot,
    Connection,
)
from app.models.carousel import Carousel
from app.models.customer_conversation import CustomerConversation, CustomerMessage
from app.models.document import Document
from app.models.learning import LearningRun
from app.models.message_usage import USAGE_COUNTERS, MessageUsageDaily
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.models.owner_reminder import OwnerReminder
from app.models.whatsapp_account import WhatsAppAccount, WhatsAppEvent
from app.models.workspace import Workspace
from app.services.business import activity, carousels, learning, spend
from app.services.business import workspace_state as ws
from app.services.business.actions import action_out
from app.services.business.agent_service import message_out
from app.services.business.brain import fact_dict
from app.services.business.reminders import reminder_out
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["painel"])

# Quem só tem a sessão (aparelho esquecido aberto) não pode ficar chutando a senha para trocá-la ou apagar a conta.
PASSWORD_TRIES = 5  # por conta, dentro da janela
PASSWORD_WINDOW_SECONDS = 15 * 60
WRONG_PASSWORD = "Essa não é a sua senha atual. Confira e tente de novo."
# Tabelas da Mira presas à empresa. Não há ON DELETE CASCADE, então a exclusão da conta passa por cada uma. Quem
# aponta para outra da lista vem antes dela: eventos do WhatsApp → mensagens de cliente (→ ação) → conversas com
# cliente (→ conversa do dono) → número do WhatsApp; lembrete → ação → rodada do Sono → item de lote → conversa (e as
# mensagens) → foto do cérebro.
# access_logs fica de fora de propósito: o registro de acesso sobrevive à conta por 6 meses (Marco Civil, art. 15).
# Também ficam de fora as tabelas sem empresa nem dado de empresa: ai_batches (o lote em si), ai_spend_counters (o gasto
# do mês da conta da Anthropic) e as da Rede Mira (contagens com 5+ empresas, refeitas do zero toda semana).
WORKSPACE_TABLES = (
    WhatsAppEvent,
    CustomerMessage,
    CustomerConversation,
    MessageUsageDaily,
    WhatsAppAccount,
    OwnerReminder,
    MiraAction,
    LearningRun,
    AIBatchItem,
    AgentThread,
    BrainSnapshot,
    AgentAutomation,
    Connection,
    BrainFact,
    BrainGap,
    Carousel,
    AgentNotice,
    AgentActivity,
    AIUsage,
    UsageCounter,
    WorkspaceSpendCounter,
    MiraSignal,
    Document,
)


class PasswordChangeIn(BaseModel):
    current_password: str = Field(alias="currentPassword", min_length=1, max_length=200)
    new_password: str = Field(alias="newPassword", min_length=8, max_length=200)


class PasswordConfirmIn(BaseModel):
    password: str = Field(min_length=1, max_length=200)


def _confirm_password(db: Session, request: Request, account: Account, password: str) -> None:
    key = limits.account_key(limits.PASSWORD, account.id)
    limits.enforce(key, PASSWORD_TRIES, PASSWORD_WINDOW_SECONDS, limits.TOO_MANY_ATTEMPTS)
    try:
        valid = verify_password(password, account.password_hash)
    except PasswordCheckBusy:
        rate_limit.refund(key)  # a fila das senhas estava cheia e nada foi conferido: a tentativa não conta (429)
        raise
    if not valid:
        access_log.record(db, request, access_log.PASSWORD_CHECK_FAILED, account.id)
        db.commit()  # o registro de acesso fica, mesmo com o 400
        raise HTTPException(status.HTTP_400_BAD_REQUEST, WRONG_PASSWORD)
    rate_limit.reset(key)


# ---------- histórico ----------

@router.get("/activity")
def activity_history(
    limit: int = Query(default=activity.DEFAULT_LIMIT, ge=1),
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    rows = activity.list_activity(db, account.workspace_id, min(limit, activity.MAX_LIMIT))
    return {"items": [activity.activity_out(row) for row in rows]}


# ---------- baixar os dados ----------

def _rows(db: Session, model: type, workspace_id: int, *order) -> list:
    return list(db.scalars(select(model).where(model.workspace_id == workspace_id).order_by(*order)))


def _iso(moment) -> str | None:
    return moment.isoformat() if moment else None


def _export_phase1(db: Session, account: Account) -> dict:
    """Tabelas da Fase 1 (migração 0024). O histórico de fatos já vai em "brain" (com status e validade)."""
    wid = account.workspace_id
    return {
        # A foto é uma cópia do cérebro (que já vem em "brain"): aqui só quando e para quem foi tirada.
        "brainSnapshots": [
            {"audience": s.audience, "hash": s.hash, "createdAt": s.created_at.isoformat()}
            for s in _rows(db, BrainSnapshot, wid, BrainSnapshot.id)
        ],
        "brainGaps": [
            {
                "key": g.key,
                "question": g.question,
                "reason": g.reason,
                "occurrences": g.occurrences,
                "status": g.status,
                "createdAt": g.created_at.isoformat(),
                "updatedAt": g.updated_at.isoformat(),
            }
            for g in _rows(db, BrainGap, wid, BrainGap.id)
        ],
        "actions": [
            {**action_out(a), "origin": a.origin, "runId": a.run_id}
            for a in _rows(db, MiraAction, wid, MiraAction.created_at, MiraAction.id)
        ],
        "reminders": [
            reminder_out(r) for r in _rows(db, OwnerReminder, wid, OwnerReminder.created_at, OwnerReminder.id)
        ],
        "documents": [
            {
                "id": d.id,
                "kind": d.kind,
                "accessKey": d.access_key,
                "issuerName": d.issuer_name,
                "issuerTaxId": d.issuer_tax_id,
                "totalCents": d.total_cents,
                "issuedOn": _iso(d.issued_on),
                "category": d.category,
                "fileName": d.file_name,
                "contentType": d.content_type,
                "sizeBytes": d.size_bytes,
                "status": d.status,
                "fields": d.fields,
                "uncertain": d.uncertain,
                "source": d.source,
                "createdAt": d.created_at.isoformat(),
                "confirmedAt": _iso(d.confirmed_at),
            }
            for d in _rows(db, Document, wid, Document.created_at, Document.id)
        ],
        "usage": [
            {"period": u.period, "metric": u.metric, "used": u.used}
            for u in _rows(db, UsageCounter, wid, UsageCounter.period, UsageCounter.metric)
        ],
        # O uso de cada mês (a lua), como o app mostra: a porcentagem do mês e a de cada parte (Pedidos, Áudios, Notas
        # fiscais, Leitura do site). Nunca micro-dólares, o valor incluído ou o custo da Luvela (spend.months_out).
        "spend": spend.months_out(db, account),
        # Cada chamada de IA feita para a empresa, sem conteúdo nenhum e sem dinheiro: quando, que tipo de tarefa, o
        # modelo, o resultado, quanto demorou e quantas consultas ao conselheiro. Tokens e custo ficam de fora.
        "aiUsage": [
            {
                "task": u.task,
                "tier": u.tier,
                "effort": u.effort,
                "modelRequested": u.model_requested,
                "modelServed": u.model_served,
                "batch": u.batch,
                "stopReason": u.stop_reason,
                "outcome": u.outcome,
                "latencyMs": u.latency_ms,
                "origin": u.origin,
                "advisorModel": u.advisor_model,
                "advisorCalls": u.advisor_calls,
                "createdAt": u.created_at.isoformat(),
            }
            for u in _rows(db, AIUsage, wid, AIUsage.created_at, AIUsage.id)
        ],
        "signals": [
            {
                "kind": s.kind,
                "ref": s.ref,
                "reason": s.reason,
                "value": s.value,
                "channel": s.channel,
                "topic": s.topic,
                "createdAt": s.created_at.isoformat(),
            }
            for s in _rows(db, MiraSignal, wid, MiraSignal.created_at, MiraSignal.id)
        ],
        "accessLogs": [
            {"event": a.event, "ip": a.ip, "userAgent": a.user_agent, "createdAt": a.created_at.isoformat()}
            for a in db.scalars(
                select(AccessLog).where(AccessLog.account_id == account.id).order_by(AccessLog.created_at, AccessLog.id)
            )
        ],
        # Os avisos da Mira ("A Luvela está de olho"), também os dispensados e os já resolvidos.
        "notices": [
            {
                "kind": n.kind,
                "severity": n.severity,
                "title": n.title,
                "body": n.body,
                "createdAt": n.created_at.isoformat(),
                "dismissedAt": _iso(n.dismissed_at),
                "resolvedAt": _iso(n.resolved_at),
            }
            for n in _rows(db, AgentNotice, wid, AgentNotice.created_at, AgentNotice.id)
        ],
        # O resumo dos avisos que a IA escreveu e ficou guardado (null quando não há nenhum).
        "watchBrief": (
            {"text": account.watch_brief, "writtenAt": _iso(account.watch_brief_at)} if account.watch_brief else None
        ),
        **_export_learning(db, account),
        "whatsapp": _export_whatsapp(db, account),
    }


def _export_whatsapp(db: Session, account: Account) -> dict:
    """O WhatsApp da empresa (migração 0027): o número (nunca um token), as conversas com os clientes, cada mensagem e as
    contagens por dia. Os eventos crus da Meta saem com a conta, mas não vêm aqui: o que eles tinham já está nas mensagens."""
    wid = account.workspace_id
    return {
        "accounts": [
            {
                "phoneNumberId": a.phone_number_id,
                "mode": a.mode,
                "status": a.status,
                "createdAt": a.created_at.isoformat(),
            }
            for a in _rows(db, WhatsAppAccount, wid, WhatsAppAccount.id)
        ],
        "conversations": [
            {
                "id": c.id,
                "channel": c.channel,
                "customerPhone": c.customer_phone,
                "customerName": c.customer_name,
                "ownerThreadId": c.owner_thread_id,
                "lastCustomerMessageAt": _iso(c.last_customer_message_at),
                "lastStandbyAt": _iso(c.last_standby_at),
                "createdAt": c.created_at.isoformat(),
                "updatedAt": c.updated_at.isoformat(),
            }
            for c in _rows(db, CustomerConversation, wid, CustomerConversation.id)
        ],
        "messages": [
            {
                "id": m.id,
                "conversationId": m.conversation_id,
                "direction": m.direction,
                "sender": m.sender,
                "kind": m.kind,
                "route": m.route,
                "text": m.text,
                "mediaSeconds": m.media_seconds,
                "templateName": m.template_name,
                "status": m.status,
                "statusAt": _iso(m.status_at),
                "errorCode": m.error_code,
                "billable": m.billable,
                "pricingCategory": m.pricing_category,
                "actionId": m.action_id,
                "createdAt": m.created_at.isoformat(),
            }
            for m in _rows(db, CustomerMessage, wid, CustomerMessage.created_at, CustomerMessage.id)
        ],
        "usageDaily": [
            {
                "day": u.day.isoformat(),
                "channel": u.channel,
                **{_camel(name): getattr(u, name) for name in USAGE_COUNTERS},
            }
            for u in _rows(db, MessageUsageDaily, wid, MessageUsageDaily.day, MessageUsageDaily.channel)
        ],
    }


def _camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(part.capitalize() for part in rest)


def _export_learning(db: Session, account: Account) -> dict:
    """A IA que evolui (migração 0025): as rodadas do Sono da Mira e os pedidos da empresa em lote. Nenhum dos dois
    guarda texto: só ids, números e estados. O que cada pedido reservou ou custou é dinheiro interno e não sai."""
    wid = account.workspace_id
    return {
        "learningRuns": [
            {
                "id": r.id,
                "kind": r.kind,
                "runDate": r.run_date.isoformat(),
                "status": r.status,
                "skipReason": r.skip_reason,
                "asOf": r.as_of.isoformat(),
                "threadId": r.thread_id,
                "inputRefs": r.input_refs,
                "counts": r.counts,
                "proposals": r.proposals,
                "createdAt": r.created_at.isoformat(),
                "appliedAt": _iso(r.applied_at),
            }
            for r in _rows(db, LearningRun, wid, LearningRun.run_date, LearningRun.id)
        ],
        "aiBatchItems": [
            {
                "kind": i.kind,
                "task": i.task,
                "model": i.model,
                "status": i.status,
                "attempt": i.attempt,
                "stopReason": i.stop_reason,
                "errorType": i.error_type,
                "createdAt": i.created_at.isoformat(),
                "submittedAt": _iso(i.submitted_at),
                "finishedAt": _iso(i.finished_at),
            }
            for i in _rows(db, AIBatchItem, wid, AIBatchItem.created_at, AIBatchItem.id)
        ],
    }


def _export(db: Session, account: Account) -> dict:
    wid = account.workspace_id
    facts = db.scalars(select(BrainFact).where(BrainFact.workspace_id == wid).order_by(BrainFact.id)).all()
    links = db.scalars(select(Connection).where(Connection.workspace_id == wid).order_by(Connection.id)).all()
    routines = db.scalars(
        select(AgentAutomation).where(AgentAutomation.workspace_id == wid).order_by(AgentAutomation.id)
    ).all()
    threads = db.scalars(
        select(AgentThread)
        .where(AgentThread.workspace_id == wid)
        .order_by(AgentThread.created_at)
        .options(selectinload(AgentThread.messages))
    ).all()
    return {
        "exportedAt": now_utc().isoformat(),
        "account": {
            "name": account.name,
            "email": account.email,
            "plan": account.plan,
            "createdAt": account.created_at.isoformat(),
        },
        "company": {
            "name": account.workspace.name,
            "site": account.site_url or "",
            "segment": account.workspace.segment,
            # Como a Mira aprende com a empresa (as chaves de Privacidade e segurança e o que a equipe ajustou).
            "learningSleep": account.workspace.learning_sleep,
            # O que vale de fato: a Rede só conta depois de o dono ver a chave e ligar (learning.network_on).
            "learningNetwork": learning.network_on(account.workspace),
            "learningChangedAt": _iso(account.workspace.learning_changed_at),
            "learningPausedUntil": _iso(account.workspace.learning_paused_until),
            # Os tetos e o valor incluído de IA da empresa (micro-dólares internos) não saem: é dinheiro da Luvela.
            "internal": account.workspace.internal,
        },
        # Todos os fatos, inclusive o histórico (substituídos, recusados) e o que espera o ok do dono.
        "brain": [fact_dict(f) for f in facts],
        "connections": [
            {
                "connector": c.connector,
                "connected": c.connected,
                "permission": c.permission,
                "updatedAt": c.updated_at.isoformat(),
            }
            for c in links
        ],
        "automations": [
            {
                "id": str(r.id),
                "title": r.title,
                "description": r.description,
                "schedule": r.schedule,
                "channel": r.channel,
                "active": r.active,
                "createdAt": r.created_at.isoformat(),
            }
            for r in routines
        ],
        "threads": [
            {
                "id": t.id,
                "title": t.title,
                "createdAt": t.created_at.isoformat(),
                "updatedAt": t.updated_at.isoformat(),
                "messages": [
                    {**message_out(m), "via": m.via, "createdAt": m.created_at.isoformat()} for m in t.messages
                ],
            }
            for t in threads
        ],
        "carousels": [carousels.carousel_out(c) for c in carousels.list_all(db, account)],
        "activity": [activity.activity_out(row) for row in activity.list_activity(db, wid, None)],
        **_export_phase1(db, account),
    }


@router.get("/account/export")
def export_data(
    request: Request, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> JSONResponse:
    data = _export(db, account)
    activity.log_activity(db, account.workspace_id, "owner", "data_exported", "Dados da empresa baixados")
    access_log.record(db, request, access_log.DATA_EXPORTED, account.id)
    db.commit()
    return JSONResponse(
        data,
        headers={"Content-Disposition": 'attachment; filename="luvela-dados.json"', "Cache-Control": "no-store"},
    )


# ---------- senha e sessões ----------

@router.post("/account/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: PasswordChangeIn,
    request: Request,
    response: Response,
    session: AccountSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> None:
    account = session.account
    reject_common_password(body.new_password)  # antes de conferir a atual: não gasta uma das tentativas
    _confirm_password(db, request, account, body.current_password)
    account.password_hash = hash_password(body.new_password)
    # Este aparelho continua dentro; os outros saem, porque podem ser de quem descobriu a senha antiga.
    db.execute(delete(AccountSession).where(AccountSession.account_id == account.id, AccountSession.id != session.id))
    activity.log_activity(
        db, account.workspace_id, "owner", "password_changed", "Senha alterada e outros aparelhos desconectados"
    )
    access_log.record(db, request, access_log.PASSWORD_CHANGED, account.id)
    db.commit()
    # A senha nova invalida as marcas de aparelho de antes (a assinatura sai do hash): este aparelho ganha uma nova.
    set_device_cookie(response, account)


@router.post("/auth/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(
    request: Request, response: Response, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> None:
    db.execute(delete(AccountSession).where(AccountSession.account_id == account.id))
    activity.log_activity(db, account.workspace_id, "owner", "sessions_ended", "Sessões encerradas em todos os aparelhos")
    access_log.record(db, request, access_log.LOGOUT_ALL, account.id)
    db.commit()
    clear_session_cookie(response)


# ---------- apagar a conta ----------

def _workspace_in_use(db: Session, workspace_id: int) -> bool:
    """Outra tabela ainda aponta para a empresa (ex.: dados antigos de lembretes)? Então a linha dela fica."""
    for table in Base.metadata.sorted_tables:
        for fk in table.foreign_keys:
            if fk.column.table.name != Workspace.__tablename__:
                continue
            if db.execute(select(fk.parent).where(fk.parent == workspace_id).limit(1)).first() is not None:
                return True
    return False


def _erase(db: Session, account: Account) -> list[str]:
    """Apaga tudo da empresa e a conta. Devolve os arquivos guardados (relativos a FILES_DIR), que só saem do disco
    depois do commit: se ele falhar, as linhas continuam apontando para arquivos que ainda existem."""
    wid = account.workspace_id
    # Antes de tudo, segura a conta: quem ainda grava o resultado de uma chamada longa (carrossel, leitura do site)
    # termina antes, e o que gravou também sai daqui; ou espera, encontra a conta apagada e não grava nada.
    ws.lock_account(db, account.id)
    files = list(
        db.scalars(select(Document.file_path).where(Document.workspace_id == wid, Document.file_path.is_not(None)))
    )
    for model in WORKSPACE_TABLES:
        if model is AgentThread:  # as mensagens não têm workspace_id: saem pela conversa
            thread_ids = select(AgentThread.id).where(AgentThread.workspace_id == wid)
            db.execute(delete(AgentMessage).where(AgentMessage.thread_id.in_(thread_ids)))
        db.execute(delete(model).where(model.workspace_id == wid))
    db.execute(delete(AccountSession).where(AccountSession.account_id == account.id))
    db.execute(delete(Account).where(Account.id == account.id))
    if _workspace_in_use(db, wid):
        logger.warning("account deleted; workspace kept because other rows still reference it workspace_id=%s", wid)
    else:
        db.execute(delete(Workspace).where(Workspace.id == wid))
    return files


def remove_stored_files(relative_paths: list[str]) -> int:
    """Tira do disco os arquivos guardados (caminhos relativos a FILES_DIR) e as pastas que ficarem vazias. Nunca
    sai de FILES_DIR, mesmo com um caminho estranho no banco. Devolve quantos arquivos saíram."""
    root = settings.files_path.resolve()
    removed = 0
    for relative in relative_paths:
        target = (root / relative).resolve()
        if target == root or not target.is_relative_to(root):
            logger.warning("stored file outside FILES_DIR skipped")
            continue
        try:
            if target.is_file():
                target.unlink()
                removed += 1
            _remove_empty_parents(target.parent, root)
        except OSError:
            logger.warning("stored file could not be removed", exc_info=True)
    return removed


def _remove_empty_parents(folder: Path, root: Path) -> None:
    while folder != root and folder.is_relative_to(root) and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
        folder = folder.parent


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    body: PasswordConfirmIn,
    request: Request,
    response: Response,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> None:
    _confirm_password(db, request, account, body.password)
    account_id, workspace_id = account.id, account.workspace_id
    files = _erase(db, account)
    # Na mesma transação: o registro de acesso sobrevive à conta pelo prazo legal (sem chave estrangeira).
    access_log.record(db, request, access_log.ACCOUNT_DELETED, account_id)
    db.commit()
    remove_stored_files(files)  # notas e comprovantes saem do disco junto com a conta
    limits.forget_account(account_id)  # as contagens de uso da conta saem junto com ela
    logger.info("account deleted account_id=%s workspace_id=%s", account_id, workspace_id)
    clear_session_cookie(response)
    clear_device_cookie(response)  # a marca de aparelho da conta apagada sai do navegador
