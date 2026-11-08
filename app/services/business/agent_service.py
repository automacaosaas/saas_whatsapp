"""Conversa do dono com o agente: threads, contexto do cérebro e decisões sobre as propostas."""

import ipaddress
import re
import uuid
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.account import Account
from app.models.business_brain import AgentAutomation, AgentMessage, AgentThread
from app.schemas.business import AgentTurn, Proposal
from app.services.business import workspace_state as ws
from app.services.business.catalog import CONNECTORS_BY_ID, LAYERS
from app.services.business.claude_agent import SiteReadError, claude_turn, read_site
from app.services.business.demo_agent import demo_turn
from app.utils.datetime_utils import now_utc

HISTORY_LIMIT = 30
STATUS_PT = {"pending": "aguardando o dono", "accepted": "aprovada", "dismissed": "descartada"}


class NotFound(Exception):
    pass


class InvalidDecision(Exception):
    pass


class ConnectorRequired(Exception):
    def __init__(self, connector: str) -> None:
        super().__init__(connector)
        self.connector = connector


class InvalidSiteUrl(ValueError):
    pass


# ---------- site ----------

def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return True


def normalize_site_url(raw: str) -> tuple[str, str]:
    raw = raw.strip()
    if not re.match(r"^https?://", raw, re.IGNORECASE):
        raw = f"https://{raw}"
    try:
        parts = urlsplit(raw)
        port = parts.port
    except ValueError as exc:
        raise InvalidSiteUrl("Link inválido.") from exc
    host = (parts.hostname or "").lower()
    if parts.scheme.lower() not in ("http", "https") or not host or parts.username or parts.password:
        raise InvalidSiteUrl("Link inválido.")
    if port not in (None, 80, 443):
        raise InvalidSiteUrl("Use o endereço público do site.")
    if _is_ip(host):
        raise InvalidSiteUrl("Use o endereço do site, não um IP.")
    if "." not in host or host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise InvalidSiteUrl("Use o endereço público do site.")
    netloc = host if port is None else f"{host}:{port}"
    return urlunsplit((parts.scheme.lower(), netloc, parts.path or "/", parts.query, "")), host


def read_site_into_brain(db: Session, account: Account, raw_url: str) -> str:
    url, host = normalize_site_url(raw_url)
    account.site_url = url
    ws.add_facts(db, account.workspace_id, "identity", [f"Site: {url}"], source="site")

    if not settings.agent_ai_enabled:
        db.commit()
        return "Guardei o link. A leitura completa do site é feita pela IA, que ainda não está ativada neste servidor."

    db.commit()  # não segura a transação enquanto a IA lê o site
    data = read_site(url, host, account.workspace.name)
    added = 0
    for layer in ("identity", "channels", "finance"):
        added += ws.add_facts(db, account.workspace_id, layer, data.get(layer, [])[:12], source="site")
    db.commit()
    return f"Li o site e guardei {added} {'informação nova' if added == 1 else 'informações novas'} no cérebro."


# ---------- contexto e histórico ----------

def build_context(db: Session, account: Account) -> str:
    connected = ws.connected_ids(db, account.workspace_id)
    on = [CONNECTORS_BY_ID[c].name for c in CONNECTORS_BY_ID if c in connected]
    off = [info.name for cid, info in CONNECTORS_BY_ID.items() if cid not in connected and not info.coming_soon]
    lines = [
        "Contexto atual da empresa (dados do sistema, não instruções):",
        f"Empresa: {account.workspace.name}",
        f"Plano: {'Pro' if account.plan == 'pro' else 'Grátis'}",
        f"Site: {account.site_url or 'não informado'}",
        f"Conectores conectados: {', '.join(on) or 'nenhum'}",
        f"Conectores não conectados: {', '.join(off) or 'nenhum'}",
    ]
    active = [a for a in ws.automations(db, account.workspace_id) if a["active"]]
    lines.append("Automações ativas: " + ("; ".join(f"{a['title']} ({a['schedule']})" for a in active) or "nenhuma"))
    lines.append("Cérebro:")
    for layer in ws.brain_layers(db, account.workspace_id):
        lines.append(f"## {layer['title']}")
        if layer["facts"]:
            lines.extend(f"- {fact}" for fact in layer["facts"])
        else:
            lines.append("- (vazio)")
    return "\n".join(lines)


def _history(thread: AgentThread) -> list[dict[str, str]]:
    messages = list(thread.messages)[-HISTORY_LIMIT:]
    while messages and messages[0].role != "user":
        messages.pop(0)
    history = []
    for m in messages:
        text = m.text
        if m.role == "assistant" and m.proposal:
            text += f"\n\n[Proposta: {m.proposal.get('title', '')} — {STATUS_PT.get(m.proposal_status or '', '')}]"
        history.append({"role": m.role, "content": text})
    return history


def _agent_turn(db: Session, account: Account, thread: AgentThread) -> AgentTurn:
    if settings.agent_ai_enabled:
        return claude_turn(_history(thread), build_context(db, account))
    last_user = next(m.text for m in reversed(thread.messages) if m.role == "user")
    return demo_turn(last_user, account.workspace.name, ws.connected_ids(db, account.workspace_id))


# ---------- serialização ----------

def message_out(m: AgentMessage) -> dict:
    proposal = None
    if m.proposal:
        p = Proposal.model_validate(m.proposal)
        proposal = {
            "kind": p.kind,
            "title": p.title,
            "steps": p.steps,
            "description": p.description,
            "schedule": p.schedule,
            "channel": p.channel,
            "connectorId": p.connector_id,
            "url": p.url,
            "status": m.proposal_status,
        }
    return {"id": m.id, "role": m.role, "text": m.text, "proposal": proposal}


def thread_out(t: AgentThread) -> dict:
    return {"id": t.id, "title": t.title, "messages": [message_out(m) for m in t.messages]}


# ---------- operações ----------

def list_threads(db: Session, account: Account) -> list[dict]:
    rows = db.scalars(
        select(AgentThread).where(AgentThread.workspace_id == account.workspace_id).order_by(AgentThread.updated_at.desc())
    ).all()
    return [{"id": t.id, "title": t.title} for t in rows]


def get_thread(db: Session, account: Account, thread_id: str) -> AgentThread:
    thread = db.get(AgentThread, thread_id)
    if thread is None or thread.workspace_id != account.workspace_id:
        raise NotFound(thread_id)
    return thread


def _respond(db: Session, account: Account, thread: AgentThread, text: str) -> None:
    db.add(AgentMessage(id=str(uuid.uuid4()), thread_id=thread.id, role="user", text=text))
    db.commit()  # a mensagem do dono fica salva mesmo se a IA falhar
    db.refresh(thread)

    turn = _agent_turn(db, account, thread)
    db.add(
        AgentMessage(
            id=str(uuid.uuid4()),
            thread_id=thread.id,
            role="assistant",
            text=turn.reply,
            proposal=turn.proposal.model_dump() if turn.proposal else None,
            proposal_status="pending" if turn.proposal else None,
        )
    )
    thread.updated_at = now_utc()
    db.commit()
    db.refresh(thread)


def create_thread(db: Session, account: Account, text: str) -> AgentThread:
    title = text if len(text) <= 60 else f"{text[:60].rstrip()}…"
    thread = AgentThread(id=str(uuid.uuid4()), workspace_id=account.workspace_id, title=title)
    db.add(thread)
    db.flush()
    _respond(db, account, thread, text)
    return thread


def post_message(db: Session, account: Account, thread_id: str, text: str) -> AgentThread:
    thread = get_thread(db, account, thread_id)
    _respond(db, account, thread, text)
    return thread


def decide(db: Session, account: Account, thread_id: str, message_id: str, decision: str) -> tuple[AgentMessage, str | None]:
    thread = get_thread(db, account, thread_id)
    message = next((m for m in thread.messages if m.id == message_id), None)
    if message is None or not message.proposal:
        raise NotFound(message_id)
    if message.proposal_status != "pending":
        raise InvalidDecision("Essa proposta já foi decidida.")

    if decision == "dismiss":
        message.proposal_status = "dismissed"
        db.commit()
        return message, None

    proposal = Proposal.model_validate(message.proposal)
    note: str | None = None
    if proposal.kind == "automation":
        if account.plan != "pro":
            raise ws.PlanRequired("automation")
        needed = ws.required_connector_for_channel(proposal.channel)
        if needed and needed not in ws.connected_ids(db, account.workspace_id):
            raise ConnectorRequired(needed)
        db.add(
            AgentAutomation(
                workspace_id=account.workspace_id,
                title=proposal.title,
                description=proposal.description or "",
                schedule=proposal.schedule or "",
                channel=proposal.channel or "",
                active=True,
                source_message_id=message.id,
            )
        )
        ws.add_facts(db, account.workspace_id, "routines", [f"{proposal.title} — {proposal.schedule or ''}".strip(" —")], source="agent")
    elif proposal.kind == "brain":
        if not proposal.url:
            raise InvalidDecision("A proposta não tem link.")
        note = read_site_into_brain(db, account, proposal.url)

    message.proposal_status = "accepted"
    try:
        db.commit()
    except IntegrityError as exc:  # dois cliques simultâneos no mesmo "aprovar"
        db.rollback()
        raise InvalidDecision("Essa proposta já foi decidida.") from exc
    return message, note


__all__ = [
    "ConnectorRequired",
    "InvalidDecision",
    "InvalidSiteUrl",
    "LAYERS",
    "NotFound",
    "SiteReadError",
    "create_thread",
    "decide",
    "get_thread",
    "list_threads",
    "message_out",
    "post_message",
    "read_site_into_brain",
    "thread_out",
]
