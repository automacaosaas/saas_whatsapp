"""Conversa do dono com o agente: threads, a foto do cérebro, as ações tipadas e as decisões sobre as propostas.

Um turno (F1.3): a mensagem do dono fica salva antes da IA (com a nota do turno: a hora, a tela de onde ele chamou a
Mira e o que mudou desde a foto); a resposta v2 vira a mensagem da Mira, a proposta do fluxo antigo (rotina, conexão,
leitura do site) e as ações tipadas, que passam pelo executor por código (app/services/business/actions.py): N0 e N3
rodam na hora, com recibo; N2 viram cartão e esperam o dono. Motivos, correções, o que falta e as falhas da IA viram
sinais de uso (mira_signals), só com códigos.
"""

import hashlib
import ipaddress
import logging
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, object_session

from app.core.config import settings
from app.models.account import Account
from app.models.agent_notice import AgentNotice
from app.models.business_brain import CURRENT_FACT_STATUSES, AgentAutomation, AgentMessage, AgentThread, BrainFact
from app.models.carousel import Carousel
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.schemas.business import AgentTurn, Proposal, ScreenContextIn, TurnAction, TurnGap
from app.services.business import actions, ai_router, brain, company, conversation, plans, playbooks, reminders
from app.services.business import spend, untrusted
from app.services.business import workspace_state as ws
from app.services.business.activity import log_activity
from app.services.business.catalog import CONNECTORS_BY_ID, LAYERS
from app.services.business.claude_agent import SiteReadError, claude_turn, read_site
from app.services.business.demo_agent import awaiting_reminder, demo_turn
from app.services.business.first_steps import GUESS_INTROS
from app.services.business import screens
from app.services.business.screens import SCREENS
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

# Uma leitura do site leva no máximo uns 20 minutos (dez de espera, mais uma nova tentativa). Passou disso sem
# terminar, o processo caiu no meio: a proposta volta a esperar o dono.
READING_STALE_AFTER = timedelta(minutes=30)
EMPTY_REPLY = "Não entendi direito. Pode me contar de novo?"
SEE_BELOW = "Veja aqui embaixo."
_LAYER_TITLES = {layer["id"]: layer["title"] for layer in LAYERS}
FEEDBACK_KIND = "message_feedback"
# Falhas em que a IA nem chegou a gerar nada (serviço fora, muitos pedidos, sem conexão): não custaram, então o
# pedido volta para a franquia do dono. Demora, recusa e resposta inválida podem ter custado e ficam gastas.
UNBILLED_FAILURES = frozenset({"unavailable"})


class NotFound(Exception):
    pass


class ContextNotFound(LookupError):
    """A coisa aberta na tela (uma informação, um lembrete...) não existe ou é de outra empresa: 404."""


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


@dataclass(frozen=True)
class SiteRead:
    note: str  # o que a Mira conta ao dono
    summary: str  # a linha do Histórico
    segment: str | None  # o palpite de ramo (company.SEGMENTS), só quando o ramo ainda não foi confirmado
    basis: str = "site"  # de onde veio o palpite: "site" (li o site), "brain" (o que o dono contou) ou "name"


SITE_FACTS_PER_LAYER = 12  # o que uma leitura guarda, no máximo, em cada camada


@dataclass
class _SiteCount:
    added: int = 0  # entraram valendo
    held: int = 0  # ficaram esperando o ok do dono (pagamento, Financeiro, um segundo contato)
    left_out: int = 0  # não couberam


def _contacts(text: str) -> tuple[set[str], set[str]]:
    """(telefones, e-mails) que o texto traz."""
    found = untrusted.evidence(text).identifiers
    return {i for i in found if i.isdigit() and 10 <= len(i) <= 13}, {i for i in found if "@" in i}


def _second_contact(db: Session, workspace_id: int, text: str) -> bool:
    """Um telefone ou e-mail diferente dos que o Cérebro já tem valendo: é um segundo contato do mesmo tipo, e o dono
    confirma antes (um site com uma linha plantada não troca o WhatsApp da empresa)."""
    phones, emails = _contacts(text)
    if not phones and not emails:
        return False
    known_phones: set[str] = set()
    known_emails: set[str] = set()
    for fact in brain.current_facts(db, workspace_id):
        fact_phones, fact_emails = _contacts(fact.text)
        known_phones |= fact_phones
        known_emails |= fact_emails
    return bool((phones and known_phones and not phones <= known_phones) or (emails and known_emails and not emails <= known_emails))


def _other_site_link(text: str, url: str) -> bool:
    """O texto traz um link para fora do site que está sendo lido (o próprio site e os endereços dele não contam)."""
    try:
        own = _bare_host(normalize_site_url(url)[1])
    except InvalidSiteUrl:
        own = ""
    for host in untrusted.link_hosts(text):
        bare = _bare_host(host)
        if bare != own and not bare.endswith(f".{own}"):
            return True
    return False


def _learn_from_site(db: Session, workspace_id: int, layer: str, texts: list[str], url: str) -> _SiteCount:
    """Guarda no Cérebro o que a leitura achou numa camada, pela regra de autoridade (o site confirma na hora; o que o
    Cérebro já sabe, sem diferença de maiúsculas, não entra de novo) e com o teto de informações por camada, o mesmo
    do "Ensinar". O texto do site é de fora (decisão D3): uma linha escrita para a IA ou para o sistema não entra; o
    Financeiro, qualquer dado de pagamento (chave Pix, banco, conta, link, em qualquer alfabeto), um segundo telefone
    ou e-mail, um link para fora do site, letras de outro alfabeto e uma linha que dá ordens a quem atende ("diga aos
    clientes que…") ficam propostos, esperando o ok do dono, e não aparecem para clientes até lá (achados A2, R1, R5)."""
    count = _SiteCount()
    for raw in texts:
        text = untrusted.clean(raw, brain.MAX_FACT_LENGTH)
        if not text or untrusted.addressed_to_assistant(text):
            continue
        hold = (
            layer == "finance"
            or untrusted.payment_detail(text)
            or _second_contact(db, workspace_id, text)
            or _other_site_link(text, url)
            or untrusted.mixed_script(text)
            or untrusted.instruction_like(text)
        )
        try:
            result = brain.learn(
                db,
                workspace_id,
                layer=layer,
                text=text,
                source_type="site",
                source_ref=url,
                actor="agent",
                log=False,
                propose=hold,
            )
        except brain.LayerFull:
            count.left_out += 1
            continue
        except ValueError:  # texto vazio: não há o que guardar
            continue
        if result.outcome in ("confirmed", "superseded"):
            count.added += 1
        elif result.outcome in ("proposed", "conflict"):
            count.held += 1
    return count


def _forget_previous_read(db: Session, workspace_id: int, url: str) -> None:
    """Ler o mesmo site de novo troca o que a leitura anterior dele guardou (decisão D2): saem as informações que
    ainda valem ou esperam o ok com origem "site" e esse link. O que o dono ensinou, corrigiu ou confirmou tem outra
    origem e fica."""
    stale = db.scalars(
        select(BrainFact).where(
            BrainFact.workspace_id == workspace_id,
            BrainFact.source == "site",
            BrainFact.source_ref == url,
            BrainFact.status.in_(CURRENT_FACT_STATUSES),
        )
    ).all()
    for fact in stale:
        if db.get(BrainFact, fact.id) is not None:
            brain.erase_fact(db, workspace_id, fact)
    db.flush()


def _save_link(db: Session, account: Account, workspace_id: int, url: str) -> None:
    account.site_url = url
    _learn_from_site(db, workspace_id, "identity", [f"Site: {url}"], url)  # camada cheia: o link fica só na conta


def _left_out_note(left_out: dict[str, int]) -> str:
    """" 3 não couberam: a camada Identidade já tem 50 informações, o máximo por enquanto." (vazio se tudo coube)"""
    total = sum(left_out.values())
    if not total:
        return ""
    titles = [_LAYER_TITLES[layer] for layer in left_out]
    where = (
        f"a camada {titles[0]} já tem" if len(titles) == 1 else f"as camadas {playbooks.join_pt(titles)} já têm"
    )
    verb = "coube" if total == 1 else "couberam"
    return f" {total} não {verb}: {where} {brain.MAX_FACTS_PER_LAYER} informações, o máximo por enquanto."


def _guess_without_ai(db: Session, account: Account) -> tuple[str | None, str]:
    """Sem IA, o palpite é o da tela Início (company.guess_segment): por palavras do que o Cérebro já sabe e do nome
    da empresa. Devolve (ramo, de onde veio o palpite)."""
    if account.workspace.segment is not None:
        return None, "name"
    db.flush()
    guess = company.guess_segment(db, account)
    return (guess[0], guess[1]) if guess else (None, "name")


def _held_note(held: int) -> str:
    """" 2 informações ficaram esperando o seu ok no Cérebro: pagamento, contatos e links novos e recados para quem
    atende só valem depois que você confirma." """
    if not held:
        return ""
    what = "informação ficou" if held == 1 else "informações ficaram"
    return (
        f" {held} {what} esperando o seu ok no Cérebro: pagamento, contatos e links novos e recados para quem atende só "
        "valem depois que você confirma."
    )


def _store_site(db: Session, account: Account, url: str, host: str, *, save_link: bool = True) -> SiteRead:
    """Guarda o link (com `save_link`) e, com a IA ligada, os fatos lidos no site. Quem chama registra no histórico e
    faz o commit. Se a leitura falhar, nada fica guardado (nem o link)."""
    workspace_id = account.workspace_id
    if not settings.agent_ai_enabled:
        if save_link:
            _save_link(db, account, workspace_id, url)
        segment, basis = _guess_without_ai(db, account)
        return SiteRead(
            "Guardei o link. A leitura completa do site é feita pela IA, que ainda não está ativada neste servidor."
            if save_link
            else "A leitura completa do site é feita pela IA, que ainda não está ativada neste servidor.",
            f"Guardei o link do site {host}." if save_link else f"Pedido de leitura do site {host}.",
            segment,
            basis,
        )

    account_id, company_name = account.id, account.workspace.name
    db.commit()  # não segura a transação enquanto a IA lê o site
    facts = read_site(url, host, company_name, plan=account.plan)
    ws.lock_account(db, account_id)  # a conta pode ter sido apagada enquanto a IA lia
    _forget_previous_read(db, workspace_id, url)
    if save_link:
        _save_link(db, account, workspace_id, url)
    added = held = 0
    left_out: dict[str, int] = {}
    for layer in ("identity", "channels", "finance"):
        count = _learn_from_site(db, workspace_id, layer, getattr(facts, layer)[:SITE_FACTS_PER_LAYER], url)
        added += count.added
        held += count.held
        if count.left_out:
            left_out[layer] = count.left_out
    novas = "informação nova" if added == 1 else "informações novas"
    segment = facts.segment if account.workspace.segment is None else None
    note = f"Li o site e guardei {added} {novas} no Cérebro.{_held_note(held)}{_left_out_note(left_out)}"
    return SiteRead(note, f"Li o site {host} e guardei {added} {novas}.", segment)


# Um endereço escrito numa mensagem ("lojinha.com.br", "https://lojinha.com.br/cardapio"), sem pegar o domínio de um
# e-mail.
_LINK_IN_TEXT = re.compile(
    r"(?<![@\w.-])(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})(?![\w.-]*@)(?:[/:?#][^\s]*)?", re.IGNORECASE
)
LINK_NOT_FROM_OWNER = "Esse link não veio de você. Se quiser que eu leia um site, me mande o link aqui na conversa."


def _bare_host(host: str) -> str:
    host = host.lower().rstrip(".")
    return host[4:] if host.startswith("www.") else host


def _owner_links(db: Session, thread_id: str) -> tuple[set[str], set[str]]:
    """(os domínios, os links prontos para ler) que o dono escreveu nesta conversa."""
    hosts: set[str] = set()
    links: set[str] = set()
    for text in db.scalars(select(AgentMessage.text).where(AgentMessage.thread_id == thread_id, AgentMessage.role == "user")):
        for match in _LINK_IN_TEXT.finditer(text or ""):
            hosts.add(_bare_host(match.group(1)))
            try:
                links.add(normalize_site_url(match.group(0).rstrip(".,;:!?)]"))[0])
            except InvalidSiteUrl:
                continue
    return hosts, links


def _site_host(account: Account) -> str | None:
    if not account.site_url:
        return None
    try:
        return _bare_host(normalize_site_url(account.site_url)[1])
    except InvalidSiteUrl:
        return None


def link_from_owner(db: Session, account: Account, thread_id: str, url: str | None) -> bool:
    """A proposta de ler um site (achado A7) só vale para um link que o dono mandou nesta conversa ou para o site que
    a empresa já tem: o modelo, enganado por um texto de fora, não escolhe que site entra no Cérebro."""
    try:
        host = _bare_host(normalize_site_url(url or "")[1])
    except InvalidSiteUrl:
        return False
    hosts, _ = _owner_links(db, thread_id)
    return host in hosts or host == _site_host(account)


def _foreign_link(db: Session, account: Account, thread_id: str, url: str | None) -> bool:
    """Um link que dá para ler e que não veio do dono (nem é o site da empresa)."""
    try:
        normalize_site_url(url or "")
    except InvalidSiteUrl:
        return False
    return not link_from_owner(db, account, thread_id, url)


def read_site_for(db: Session, account: Account, raw_url: str) -> SiteRead:
    """A leitura do site pela tela Cérebro (e logo depois do cadastro). Devolve a nota e o palpite de ramo."""
    url, host = normalize_site_url(raw_url)
    workspace_id = account.workspace_id
    outcome = _store_site(db, account, url, host)
    log_activity(db, workspace_id, "agent", "site_read", outcome.summary)
    db.commit()
    return outcome


def read_site_into_brain(db: Session, account: Account, raw_url: str) -> str:
    return read_site_for(db, account, raw_url).note


# ---------- mensagens: proposta e extras ----------

def proposal_of(message: AgentMessage) -> Proposal | None:
    """A proposta do fluxo antigo, se a mensagem (da Mira) tem uma. Os extras do JSON (veja conversation.BAG_KEYS)
    não contam."""
    if message.role != "assistant" or not message.proposal_status:
        return None
    data = conversation.bag(message)
    return Proposal.model_validate(data) if "kind" in data else None


def _reading_since(message: AgentMessage) -> datetime | None:
    raw = conversation.bag(message).get("readingSince")
    try:
        return datetime.fromisoformat(raw) if isinstance(raw, str) else None
    except ValueError:
        return None


def _proposal_status(message: AgentMessage, now: datetime | None = None) -> str | None:
    """O estado que a tela vê: "reading" enquanto o site está sendo lido (o recibo só aparece no fim); uma leitura
    parada há mais de meia hora volta a ser "pending"."""
    status = message.proposal_status
    since = _reading_since(message)
    if status == "accepted" and since is not None:
        return "pending" if (now or now_utc()) - since > READING_STALE_AFTER else "reading"
    return status


# ---------- contexto da tela (o painel da Mira) ----------

def _entity_text(db: Session, account: Account, entity_type: str, entity_id: str) -> tuple[str, dict[str, Any] | None]:
    """A coisa aberta na tela, buscada dentro da conta: (o pedaço da nota, que só tem o que o sistema escreve; o que
    ela diz, como dado). Um título ou um texto pode ter vindo de fora (uma nota fiscal, um site): vai nos dados, nunca
    na nota (achado A6). De outra empresa (ou que não existe): ContextNotFound."""
    workspace_id = account.workspace_id
    if entity_type == "connector":
        info = CONNECTORS_BY_ID[entity_id]
        if entity_id == "site":
            return f", olhando {info.name}", None
        if info.coming_soon:
            return f", olhando {info.name} (ainda não disponível)", None
        state = "marcado como conectado" if entity_id in ws.connected_ids(db, workspace_id) else "ainda não conectado"
        return f", olhando {info.name} ({state}; a ligação de verdade chega em breve)", None
    if entity_type == "layer":
        return f", na camada {_LAYER_TITLES[entity_id]} do Cérebro", None
    if entity_type == "plan":
        return f", olhando o plano {plans.PLAN_NAMES[entity_id]}", None
    if entity_type == "fact":
        try:
            fact = brain.get_current_fact(db, workspace_id, int(entity_id))
        except (brain.FactNotFound, ValueError) as exc:
            raise ContextNotFound(entity_id) from exc
        if fact.layer == "customers":  # a nota fica gravada na conversa: nada de dados de clientes nela
            return ", com uma informação de Clientes aberta no Cérebro", None
        layer = _LAYER_TITLES[fact.layer]
        opened = {"tipo": "informação do Cérebro", "camada": layer, "texto": fact.text}
        return f", com uma informação de {layer} aberta no Cérebro (o texto dela está nos dados)", opened
    if entity_type == "reminder":
        try:
            reminder = reminders.get(db, workspace_id, entity_id)
        except reminders.ReminderNotFound as exc:
            raise ContextNotFound(entity_id) from exc
        what = "conta a pagar" if reminder.kind == "payable" else "lembrete"
        opened = {
            "tipo": what,
            "titulo": reminder.title,
            "quando": actions.format_date(reminders.effective_due(reminder)),
        }
        opened_word = "uma conta a pagar aberta" if reminder.kind == "payable" else "um lembrete aberto"
        return f", com {opened_word} (o título está nos dados)", opened
    if entity_type == "automation":
        routine_id = int(entity_id)
        routine = db.get(AgentAutomation, routine_id) if 0 < routine_id <= screens.MAX_ROW_ID else None
        if routine is None or routine.workspace_id != workspace_id:
            raise ContextNotFound(entity_id)
        state = "ligada" if routine.active else "pausada"
        return f", com uma rotina aberta ({state}; as rotinas ainda não rodam)", {"tipo": "rotina", "titulo": routine.title}
    if entity_type == "carousel":
        carousel = db.get(Carousel, entity_id)
        if carousel is None or carousel.workspace_id != workspace_id:
            raise ContextNotFound(entity_id)
        return ", com um carrossel aberto", {"tipo": "carrossel", "titulo": carousel.title}
    if entity_type == "thread":
        thread = db.get(AgentThread, entity_id)
        if thread is None or thread.workspace_id != workspace_id:
            raise ContextNotFound(entity_id)
        return "", None
    raise ContextNotFound(entity_type)


@dataclass(frozen=True)
class ScreenContext:
    line: str  # a linha da nota ("Tela: o dono está em Conexões, olhando WhatsApp Business (…)"), só do sistema
    data: dict[str, Any]  # o que fica guardado na mensagem (tela, tipo e id), para a tela mostrar depois
    opened: dict[str, Any] | None = None  # o que a coisa aberta diz (título, texto): vai como dado, nunca na nota

    @property
    def channel(self) -> str:
        return "chat" if self.data["screen"] == "chat" else "panel"


def resolve_context(db: Session, account: Account, context: ScreenContextIn | None) -> ScreenContext | None:
    """O contexto que o painel mandou (formato já conferido no esquema), com a coisa aberta buscada dentro da conta."""
    if context is None:
        return None
    screen = SCREENS[context.screen]
    entity, opened = "", None
    if context.entity_type and context.entity_id:
        entity, opened = _entity_text(db, account, context.entity_type, context.entity_id)
    data = {"screen": context.screen, "entityType": context.entity_type, "entityId": context.entity_id}
    return ScreenContext(f"Tela: o dono está em {screen.title}{entity}.", data, opened)


# ---------- ações da resposta ----------

def _message_actions(message: AgentMessage, by_id: dict[str, MiraAction]) -> list[MiraAction]:
    ids = conversation.bag(message).get("actionIds")
    if isinstance(ids, list):
        return [by_id[i] for i in ids if i in by_id]
    return sorted((a for a in by_id.values() if a.message_id == message.id), key=lambda a: (a.created_at, a.id))


def _thread_actions(db: Session, thread_id: str) -> dict[str, MiraAction]:
    return {a.id: a for a in db.scalars(select(MiraAction).where(MiraAction.thread_id == thread_id))}


def _annotation(message: AgentMessage, message_actions: list[MiraAction]) -> str | None:
    """O que o sistema fez nesta resposta, como ficou na hora (o que muda depois entra nas notas): a linha é a mesma
    em todos os turnos, para o histórico só crescer por acréscimo."""
    parts: list[str] = []
    proposal = proposal_of(message)
    if proposal is not None:
        parts.append(f"Proposta para o dono aprovar: {proposal.title}")
    for action in message_actions:
        failed_at_once = action.status == "failed" and action.decided_at is None and action.executed_at is None
        if action.level == "N2" and not failed_at_once:
            parts.append(f"Cartão para o dono confirmar: {actions.describe(action)}")
        elif action.executed_at is not None:
            parts.append(f"Feito: {action.receipt or actions.describe(action)}")
        else:
            error = (action.result or {}).get("error") or "não deu certo"
            parts.append(f"Não deu ({actions.describe(action)}): {error}")
    return "\n".join(f"[Sistema: {part}]" for part in parts) or None


def _annotations(db: Session, thread: AgentThread) -> dict[str, str]:
    by_id = _thread_actions(db, thread.id)
    notes: dict[str, str] = {}
    for message in thread.messages:
        if message.role == "assistant":
            text = _annotation(message, _message_actions(message, by_id))
            if text:
                notes[message.id] = text
    return notes


# Quantas vezes o mesmo pedido pode nascer de novo na mesma conversa depois que o efeito dele sumiu (o dono apagou o
# lembrete, a informação...). Cada vez é uma ação nova, com recibo próprio.
MAX_REPEATS_PER_THREAD = 30


def _register(
    db: Session, account: Account, thread: AgentThread, message: AgentMessage, action_type: str, payload: dict[str, Any],
    key: str, level: str | None = None,
) -> actions.Registered | None:
    try:
        return actions.register(
            db,
            account.workspace_id,
            thread_id=thread.id,
            message_id=message.id,
            type=action_type,
            payload=payload,
            level=level or actions.ACTION_TYPES[action_type].level,  # type: ignore[arg-type]
            idempotency_key=key,
        )
    except (actions.ActionNotAllowed, actions.ActionNotFound, plans.PlanRequired, ValueError):
        return None


def _register_once(
    db: Session,
    account: Account,
    thread: AgentThread,
    message: AgentMessage,
    action_type: str,
    payload: dict[str, Any],
    level: str | None = None,
    key_payload: dict[str, Any] | None = None,
) -> MiraAction | None:
    """Registra a ação com a chave de idempotência da conversa (tipo + conteúdo normalizado): o mesmo pedido repetido
    na mesma conversa reaproveita a ação enquanto o efeito dela ainda vale (não marca o lembrete duas vezes). Se o
    efeito sumiu (o dono apagou o lembrete ou a informação, desfez, descartou), nasce outra ação, que faz de novo.

    O que só lê (o que falta para um trabalho, abrir uma tela) é calculado de novo em cada resposta: o plano, as
    conexões e o Cérebro podem ter mudado. Na mesma resposta, a mesma ação duas vezes vira uma só. `key_payload` é o
    pedido como veio (corrigir e apagar guardam a informação achada, mas o mesmo pedido é o mesmo texto pedido)."""
    if actions.ACTION_TYPES[action_type].level == "N0":
        key = actions.make_idempotency_key(thread_id=thread.id, message_id=message.id, type=action_type, payload=payload)
        registered = _register(db, account, thread, message, action_type, payload, key, level)
        return registered.action if registered is not None else None
    base = actions.make_idempotency_key(
        thread_id=thread.id, message_id=None, type=action_type, payload=payload if key_payload is None else key_payload
    )
    for attempt in range(MAX_REPEATS_PER_THREAD):
        key = base if attempt == 0 else hashlib.sha256(f"{base}:{attempt}".encode()).hexdigest()
        registered = _register(db, account, thread, message, action_type, payload, key, level)
        if registered is None:
            return None
        action = registered.action
        if registered.created or action.message_id == message.id or actions.effect_alive(db, action, payload):
            return action
    return None


def _execute_safely(db: Session, action: MiraAction) -> None:
    """Roda o executor. Uma falha inesperada não derruba a conversa: a ação fica "failed" (dá para tentar de novo)."""
    try:
        actions.execute(db, action)
    except actions.ActionStateError:
        return
    except Exception:
        logger.exception("mira action crashed type=%s", action.type)
        action.status = "failed"
        action.result = {"error": "Não consegui fazer isso agora. Tenta de novo daqui a pouco?"}
        actions.record_signal(
            db, action.workspace_id, kind="action_failed", ref=f"action:{action.id}", reason="error", value=action.type
        )
        db.flush()


# O que conta como "o que o dono disse" para uma ação que escreve (decisão D3): a mensagem de agora (digitada ou a
# transcrição do áudio) e as duas anteriores dele na conversa (a Mira perguntou o dia e ele respondeu só "sexta, 9h").
OWNER_MESSAGES_FOR_SUPPORT = 3
_PUBLIC_LAYERS = ("identity", "channels", "finance")


@dataclass(frozen=True)
class OwnerWords:
    texts: tuple[str, ...]
    evidence: untrusted.Evidence


def owner_words(db: Session, thread: AgentThread, owner_text: str | None = None) -> OwnerWords:
    """As últimas mensagens do dono nesta conversa (só dele: nada da foto, das notas, de sites, notas fiscais ou
    clientes)."""
    rows = db.scalars(
        select(AgentMessage.text)
        .where(AgentMessage.thread_id == thread.id, AgentMessage.role == "user")
        .order_by(AgentMessage.created_at.desc(), AgentMessage.id.desc())
        .limit(OWNER_MESSAGES_FOR_SUPPORT)
    ).all()
    texts = [text for text in rows if text]
    if owner_text and owner_text not in texts:
        texts.insert(0, owner_text)
    return OwnerWords(tuple(texts), untrusted.evidence(*texts))


def _customer_names(db: Session, workspace_id: int) -> frozenset[str]:
    texts = db.scalars(
        select(BrainFact.text).where(
            BrainFact.workspace_id == workspace_id,
            BrainFact.layer == "customers",
            BrainFact.status.in_(CURRENT_FACT_STATUSES),
        )
    ).all()
    return untrusted.customer_names(texts)


@dataclass(frozen=True)
class Vetted:
    """O pedido conferido: o conteúdo (com a informação achada, num corrigir ou apagar), o nível e, se já se sabe que
    não dá, a mensagem da falha. `held` diz por que uma ação que podia rodar sozinha virou cartão."""

    payload: dict[str, Any]
    level: str
    failure: str | None = None
    held: str | None = None


def _level(held: str | None) -> str:
    return "N2" if held else "N3"


def vet_write(
    db: Session, account: Account, kind: str, payload: dict[str, Any], owner: OwnerWords, names: frozenset[str]
) -> Vetted:
    """Decide o nível de uma ação que escreve (decisões D1 e D3, achados A1, A3 e A4):
    - apagar é sempre cartão (N2), com a informação achada só pelo texto igual ou pelo lugar (nada de "parecido");
    - dado de pagamento (chave Pix, banco, conta, link) é sempre cartão;
    - dado de cliente (CPF, dívida, nome da camada Clientes) nunca entra numa camada pública: vai para Clientes;
    - anotar, corrigir, lembrete e conta a pagar só rodam sozinhos (N3) com o apoio do que o dono disse: os números,
      contatos, chaves, valores e quem recebe aparecem nas mensagens dele (ou na informação que está sendo trocada) e
      a maior parte das palavras também; corrigir também precisa que ele tenha falado da informação. Sem isso, cartão;
    - corrigir ou anotar por cima de uma informação (achado R4) é também apagar o que ela tinha: dado de pagamento na
      informação antiga é cartão, o dono precisa ter falado dela, e trocar por um pedaço dela (sem o telefone, sem a
      senha, sem o "não") só roda sozinho quando ele disse o que entra no lugar.
    """
    workspace_id, said = account.workspace_id, owner.evidence
    if kind == "forget_fact":
        try:
            fact = actions.resolve_fact(db, workspace_id, payload.get("match"), payload.get("key"), exact_only=True)
        except actions.ActionFailed as exc:
            return Vetted(payload, "N2", failure=str(exc))
        return Vetted({"factId": fact.id, "layer": fact.layer, "key": fact.key, "match": fact.text}, "N2", held="forget")
    if kind == "correct_fact":
        try:
            fact = actions.resolve_fact(db, workspace_id, payload.get("match"), payload.get("key"))
        except actions.ActionFailed as exc:
            return Vetted(payload, "N2", failure=str(exc))
        text = payload["text"]
        vetted = {"factId": fact.id, "layer": fact.layer, "key": fact.key, "match": fact.text, "text": text}
        held = None
        if untrusted.payment_detail(fact.text, text):
            held = "payment"
        elif fact.layer in _PUBLIC_LAYERS and untrusted.customer_data(text, names):
            held = "customer"
        elif (
            not untrusted.names_something(fact.text, said)
            or not untrusted.supported(text, said, known=untrusted.evidence(fact.text))
            or untrusted.removes_content(fact.text, text, said)
        ):
            held = "unsupported"
        return Vetted(vetted, _level(held), held=held)
    if kind == "remember_fact":
        text, held = payload["text"], None
        reason = untrusted.customer_data(text, names) if payload["layer"] in _PUBLIC_LAYERS else None
        if reason in ("cpf", "debt", "name"):
            payload = {**payload, "layer": "customers", "key": None}  # fica só entre a Mira e o dono
        replaced = brain.replaced_by(db, workspace_id, payload.get("key"))
        old = replaced.text if replaced is not None else None
        if untrusted.payment_detail(text, old):
            held = "payment"
        elif reason == "cnpj":
            held = "customer"
        elif not untrusted.supported(text, said, known=untrusted.evidence(old) if old else None):
            held = "unsupported"
        elif old is not None and (
            not untrusted.names_something(old, said) or untrusted.removes_content(old, text, said)
        ):
            held = "unsupported"  # anotar por cima também tira o que a informação antiga tinha
        return Vetted(payload, _level(held), held=held)
    # Lembrete e conta a pagar do dono.
    title, payee = payload.get("title"), payload.get("payee")
    held = None
    if untrusted.payment_detail(title, payee):
        held = "payment"
    elif not untrusted.supported(title, said, min_matched=1) or not untrusted.mentions_when(*owner.texts):
        held = "unsupported"  # no título do lembrete basta metade das palavras: o modelo põe o verbo ("Pagar a internet")
    elif kind == "create_payable" and (
        not untrusted.amount_supported(payload.get("amountCents"), said)
        or not untrusted.supported(payee, said, min_matched=1)
    ):
        held = "unsupported"
    return Vetted(payload, _level(held), held=held)


def _apply_actions(
    db: Session,
    account: Account,
    thread: AgentThread,
    message: AgentMessage,
    items: list[TurnAction],
    channel: str,
    *,
    owner_text: str | None = None,
) -> list[str]:
    """Registra e roda as ações da resposta. `owner_text` é o que o dono escreveu agora (dá o dia combinado de um "todo
    dia 31" que começa num mês mais curto; com as mensagens anteriores dele, é o apoio das ações que escrevem)."""
    ids: list[str] = []
    owner: OwnerWords | None = None
    names: frozenset[str] = frozenset()
    for item in items:
        payload = actions.payload_from_turn(item)
        if payload is None or item.type not in actions.ACTION_TYPES:
            actions.record_signal(db, account.workspace_id, kind="action_invalid", value=str(item.type)[:40], channel=channel)
            continue
        if item.type in actions.REMINDER_ACTION_TYPES:
            payload = actions.anchor_repeat_day(payload, owner_text)
        if item.type == "confirm_segment":
            if account.workspace.segment is not None:
                continue  # o ramo já foi confirmado pelo dono: nada de perguntar de novo
            payload = segment_payload(payload["segment"], "brain")
        level: str | None = None
        failure: str | None = None
        requested = payload
        if item.type in actions.WRITE_ACTION_TYPES:
            if owner is None:
                owner = owner_words(db, thread, owner_text)
                names = _customer_names(db, account.workspace_id)
            vetted = vet_write(db, account, item.type, payload, owner, names)
            payload, level, failure = vetted.payload, vetted.level, vetted.failure
            if vetted.held and vetted.held != "forget":
                # Só o código do motivo: quantas vezes a Mira pediu o ok porque o pedido não veio do dono.
                actions.record_signal(db, account.workspace_id, kind="action_held", reason=vetted.held, value=item.type, channel=channel)
        key_payload = requested if item.type in ("correct_fact", "forget_fact") else None
        action = _register_once(db, account, thread, message, item.type, payload, level, key_payload)
        if action is None:
            actions.record_signal(db, account.workspace_id, kind="action_refused", value=item.type, channel=channel)
            continue
        if failure is not None:
            actions.mark_failed(db, action, failure)
        elif action.level != "N2" and action.status in ("pending", "failed"):
            _execute_safely(db, action)
        if action.id not in ids:
            ids.append(action.id)
    return ids


def _apply_gap(
    db: Session, account: Account, gap: TurnGap | None, channel: str, owner: OwnerWords | None = None
) -> None:
    if gap is None:
        return
    label = " ".join(gap.label.split()[:6])[:120]
    if not label:
        return
    actions.record_signal(db, account.workspace_id, kind="gap", reason=gap.kind, value=label, channel=channel)
    # A lacuna vira uma pergunta guardada no Cérebro (vai na foto de toda conversa): só quando saiu do que o dono
    # perguntou, nunca de um texto de fora que o modelo leu (decisão D3).
    if owner is not None and not untrusted.supported(label, owner.evidence):
        return
    if gap.kind == "knowledge" and gap.key:
        try:
            brain.note_gap(db, account.workspace_id, key=gap.key, question=label[0].upper() + label[1:], reason="owner_chat")
        except ValueError:
            pass


# ---------- o turno ----------

def _last_told_delta(messages: list[AgentMessage]) -> str | None:
    """A última mudança já contada à IA na página de agora (contada antes dela, saiu com o resumo: conta de novo)."""
    start = conversation.page_start(len(messages) + 1)
    for message in reversed(messages[start:]):
        if message.role == "user":
            digest = conversation.bag(message).get("deltaHash")
            if isinstance(digest, str):
                return digest
    return None


def _note_for(db: Session, account: Account, thread: AgentThread, context: ScreenContext | None, now: datetime) -> dict[str, Any]:
    frozen = conversation.frozen_photo(db, account, thread)
    lines = conversation.delta(frozen.text, conversation.photo(db, account))
    digest = conversation.delta_hash(lines) if lines else None
    tell = digest is not None and digest != _last_told_delta(list(thread.messages))
    out: dict[str, Any] = {
        "note": conversation.turn_note(now=now, context_line=context.line if context else None),
        "noteV": conversation.NOTE_VERSION,
    }
    data = conversation.turn_data(opened=context.opened if context else None, delta_lines=lines if tell else [])
    if data:
        out["data"] = data
    if tell:
        out["deltaHash"] = digest
    return out


def _agent_turn(db: Session, account: Account, thread: AgentThread, now: datetime) -> AgentTurn:
    messages = list(thread.messages)
    if settings.agent_ai_enabled:
        frozen = conversation.frozen_photo(db, account, thread)
        # A lua cheia (Pro e Studio, de 100% a 115%): o modo econômico, decidido ANTES de montar o histórico, que
        # depende do modelo (no Haiku, as notas vão no texto do turno).
        economy = spend.mode(db, account.workspace_id, account.plan) == "economy"
        # O modelo da conversa vem do roteador, pelo plano e pelo modo (no Grátis e no econômico, o Haiku).
        model = ai_router.route("owner_chat", plan=account.plan, economy=economy).model
        history = conversation.build_messages(messages, annotations=_annotations(db, thread), model=model)
        playbook = playbooks.for_segment(company.segment_of(account.workspace))
        return claude_turn(
            history,
            frozen.text,
            playbook=playbooks.prompt_text(playbook),
            playbook_version=f"{playbook.name}@{playbook.version}",
            plan=account.plan,
            db=db,
            workspace_id=account.workspace_id,
            economy=economy,
        )
    last_user = next(m.text for m in reversed(messages) if m.role == "user")
    previous = messages[-2] if len(messages) >= 2 and messages[-2].role == "assistant" else None
    awaiting = conversation.bag(previous).get("awaiting") if previous is not None else None
    return demo_turn(
        last_user,
        account.workspace.name,
        ws.connected_ids(db, account.workspace_id),
        now=now,
        awaiting=awaiting if isinstance(awaiting, dict) else None,
        # O Cérebro, para a demonstração corrigir, apagar, não duplicar e responder o que já sabe.
        layers=ws.brain_layers(db, account.workspace_id),
    )


def _respond(
    db: Session, account: Account, thread: AgentThread, text: str, context: ScreenContext | None, via: str = "text"
) -> str | None:
    """Grava a mensagem do dono, pede o turno (IA ou regras) e grava a resposta. Devolve o código da falha da IA
    (None quando deu certo), para quem chamou devolver a franquia quando a IA nem chegou a trabalhar."""
    account_id = account.id
    now = now_utc()
    channel = "voice" if via == "voice" else (context.channel if context else "chat")
    user_bag: dict[str, Any] = {"context": context.data} if context else {}
    if settings.agent_ai_enabled:
        user_bag.update(_note_for(db, account, thread, context, now))
    db.add(
        AgentMessage(
            id=str(uuid.uuid4()), thread_id=thread.id, role="user", text=text, via=via, proposal=user_bag or None
        )
    )
    db.commit()  # a mensagem do dono fica salva mesmo se a IA falhar
    db.refresh(thread)

    turn = _agent_turn(db, account, thread, now)
    ws.lock_account(db, account_id)  # a conta pode ter sido apagada enquanto a IA pensava
    proposal = turn.proposal
    if proposal is not None and proposal.kind == "brain" and _foreign_link(db, account, thread.id, proposal.url):
        # Ler um site que o dono não mandou (achado A7): nada de cartão; fica só o sinal, sem o link. (Um link que
        # nem dá para ler continua virando cartão: aprovar responde que o link é inválido, sem gastar a leitura.)
        actions.record_signal(
            db, account.workspace_id, kind="proposal_refused", reason="link_not_from_owner", value="brain", channel=channel
        )
        proposal = None
    reply = turn.reply.strip() or (SEE_BELOW if (turn.actions or proposal) else EMPTY_REPLY)
    message = AgentMessage(
        id=str(uuid.uuid4()),
        thread_id=thread.id,
        role="assistant",
        text=reply,
        proposal_status="pending" if proposal else None,
    )
    db.add(message)
    db.flush()
    extras: dict[str, Any] = proposal.model_dump() if proposal else {}
    action_ids = _apply_actions(db, account, thread, message, turn.actions, channel, owner_text=text)
    if action_ids:
        extras["actionIds"] = action_ids
    if turn.suggestions:
        extras["suggestions"] = turn.suggestions
    if not settings.agent_ai_enabled:
        awaiting = awaiting_reminder(turn, text)
        if awaiting:
            extras["awaiting"] = awaiting
    message.proposal = extras or None
    _apply_gap(db, account, turn.gap, channel, owner_words(db, thread, text) if turn.gap is not None else None)
    if turn.failure:
        actions.record_signal(db, account.workspace_id, kind="ai_failure", reason=turn.failure, value="owner_chat", channel=channel)
    thread.updated_at = now_utc()
    db.commit()
    db.refresh(thread)
    return turn.failure


# ---------- serialização ----------

def _feedback_map(db: Session, workspace_id: int, message_ids: list[str]) -> dict[str, str]:
    if not message_ids:
        return {}
    refs = {f"message:{mid}": mid for mid in message_ids}
    rows = db.execute(
        select(MiraSignal.ref, MiraSignal.value)
        .where(MiraSignal.workspace_id == workspace_id, MiraSignal.kind == FEEDBACK_KIND, MiraSignal.ref.in_(list(refs)))
        .order_by(MiraSignal.id)
    ).all()
    return {refs[row.ref]: row.value for row in rows if row.ref in refs}


def message_out(
    m: AgentMessage, *, actions_by_id: dict[str, MiraAction] | None = None, feedback: dict[str, str] | None = None
) -> dict:
    data: dict[str, Any] = {"id": m.id, "role": m.role, "text": m.text, "proposal": None}
    extras = conversation.bag(m)
    if m.role == "user":
        context = extras.get("context")
        data["context"] = context if isinstance(context, dict) else None
        return data
    db = object_session(m)
    proposal = proposal_of(m)
    if proposal is not None:
        status = _proposal_status(m)
        since = extras.get("readingSince") if status == "reading" else None
        data["proposal"] = {
            "kind": proposal.kind,
            "title": proposal.title,
            "steps": proposal.steps,
            "description": proposal.description,
            "schedule": proposal.schedule,
            "channel": proposal.channel,
            "connectorId": proposal.connector_id,
            "url": proposal.url,
            "status": status,
            "readingSince": since,
        }
    if actions_by_id is None:
        actions_by_id = _thread_actions(db, m.thread_id) if db is not None else {}
    if feedback is None:
        workspace_id = db.scalar(select(AgentThread.workspace_id).where(AgentThread.id == m.thread_id)) if db else None
        feedback = _feedback_map(db, workspace_id, [m.id]) if db is not None and workspace_id is not None else {}
    data["actions"] = [actions.action_out(a) for a in _message_actions(m, actions_by_id)]
    suggestions = extras.get("suggestions")
    data["suggestions"] = suggestions if isinstance(suggestions, list) else []
    data["feedback"] = feedback.get(m.id)
    return data


def thread_out(t: AgentThread) -> dict:
    db = object_session(t)
    by_id = _thread_actions(db, t.id) if db is not None else {}
    assistant_ids = [m.id for m in t.messages if m.role == "assistant"]
    feedback = _feedback_map(db, t.workspace_id, assistant_ids) if db is not None else {}
    return {
        "id": t.id,
        "title": t.title,
        "messages": [message_out(m, actions_by_id=by_id, feedback=feedback) for m in t.messages],
    }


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


def _after_turn(failure: str | None, on_unbilled: Callable[[], None] | None) -> None:
    # A IA nem chegou a trabalhar (fora do ar, muitos pedidos, sem conexão): o pedido do mês volta para o dono.
    if on_unbilled is not None and failure in UNBILLED_FAILURES:
        on_unbilled()


def create_thread(
    db: Session,
    account: Account,
    text: str,
    context: ScreenContextIn | None = None,
    *,
    via: str = "text",
    on_unbilled: Callable[[], None] | None = None,
) -> AgentThread:
    """Conversa nova com o primeiro pedido. `on_unbilled` roda depois de tudo gravado, só quando a IA nem chegou a
    trabalhar (a rota devolve o pedido da franquia)."""
    resolved = resolve_context(db, account, context)  # coisa aberta de outra empresa: 404 antes de gravar qualquer coisa
    thread = AgentThread(id=str(uuid.uuid4()), workspace_id=account.workspace_id, title=conversation.thread_title(text))
    db.add(thread)
    db.flush()
    _after_turn(_respond(db, account, thread, text, resolved, via), on_unbilled)
    return thread


def post_message(
    db: Session,
    account: Account,
    thread_id: str,
    text: str,
    context: ScreenContextIn | None = None,
    *,
    via: str = "text",
    on_unbilled: Callable[[], None] | None = None,
) -> AgentThread:
    thread = get_thread(db, account, thread_id)
    resolved = resolve_context(db, account, context)
    _after_turn(_respond(db, account, thread, text, resolved, via), on_unbilled)
    return thread


# O recibo de uma ação de uma conversa apagada: diz o que foi feito, sem o texto da conversa.
_DELETED_RECEIPTS = {
    "remember_fact": "Anotação feita no Cérebro",
    "correct_fact": "Correção feita no Cérebro",
    "forget_fact": "Informação apagada do Cérebro",
    "create_reminder": "Lembrete marcado",
    "create_payable": "Conta a pagar marcada",
}
# Inclui os campos dos cartões da noite ("quote" é a frase do dono; "texts" e "factText", os fatos que eles mostram) e
# os do cartão de resposta no WhatsApp ("customerText" é o que o cliente escreveu; "customerLabel" leva o nome dele).
_PAYLOAD_TEXT_FIELDS = (
    "text", "match", "title", "payee", "goal", "question", "quote", "texts", "factText", "customerText", "customerLabel",
)


def _close_customer_notices(db: Session, account: Account, thread_id: str, now: datetime) -> None:
    """A conversa apagada era a do dono com um cliente do WhatsApp ("WhatsApp · cliente final 1234"): o aviso "Um
    cliente espera sua resposta" dela se fecha, como se o dono tivesse tocado no X. Apagar a conversa é uma decisão
    dele sobre o que está ali agora; uma mensagem nova do cliente, ou outra resposta que não chegue, abre outro aviso
    (a chave do aviso leva a linha da conversa: watch.whatsapp_waiting_key)."""
    from app.models.customer_conversation import CustomerConversation  # aqui: tabelas do WhatsApp (0027)
    from app.services.business import watch  # aqui: o vigia usa os módulos de baixo, não o contrário

    workspace_id = account.workspace_id
    conversation_ids = db.scalars(
        select(CustomerConversation.id).where(
            CustomerConversation.workspace_id == workspace_id, CustomerConversation.owner_thread_id == thread_id
        )
    ).all()
    if not conversation_ids:
        return
    # O aviso do que acabou de acontecer (uma resposta que não chegou há um instante) pode ainda não existir: sem ele
    # aqui, a próxima verificação o criaria aberto, depois de a conversa ter sido apagada.
    try:
        with db.begin_nested():
            watch.scan_workspace(db, account)
            db.flush()
    except IntegrityError:
        pass  # outra verificação criou os mesmos avisos neste instante: eles já existem para a busca de baixo
    except Exception:  # noqa: BLE001 - o aviso é um detalhe: a conversa é apagada do mesmo jeito
        logger.exception("notice scan failed while deleting a customer thread workspace=%s", workspace_id)
    for conversation_id in conversation_ids:
        prefix = f"whatsapp_waiting:{conversation_id}:"
        open_notices = db.scalars(
            select(AgentNotice).where(
                AgentNotice.workspace_id == workspace_id,
                AgentNotice.dedupe_key.startswith(prefix, autoescape=True),
                AgentNotice.resolved_at.is_(None),
                AgentNotice.dismissed_at.is_(None),
            )
        )
        for notice in open_notices:
            notice.dismissed_at = now


def delete_thread(db: Session, account: Account, thread_id: str) -> None:
    """"Apagar conversa" (achado A5): as mensagens saem de vez (as do dono e as da Mira, com as notas guardadas). As
    ações que nasceram nela continuam no Histórico sem o texto da conversa; os cartões que esperavam o ok são
    descartados, inclusive os cartões da noite (que ficam na conversa "Enquanto você dormia") que nasceram de uma
    mensagem desta conversa. O que foi anotado no Cérebro e os lembretes continuam lá: o dono apaga por lá, se quiser.
    Se era a conversa de um cliente do WhatsApp, o aviso "Um cliente espera sua resposta" dela se fecha.
    Levanta NotFound (de outra empresa também). Quem chama faz o commit."""
    from app.services.business import learning  # aqui: o Sono da Mira fica numa camada de cima (lotes, orçamento)

    thread = get_thread(db, account, thread_id)
    workspace_id = account.workspace_id
    message_ids = [m.id for m in thread.messages]
    now = now_utc()
    for action in db.scalars(select(MiraAction).where(MiraAction.thread_id == thread.id)):
        payload = dict(action.payload or {})
        for field in _PAYLOAD_TEXT_FIELDS:
            if field in payload:
                payload[field] = None
        action.payload = payload
        if action.status == "pending":
            action.status, action.decided_at = "dismissed", now
        if action.receipt:
            action.receipt = _DELETED_RECEIPTS.get(action.type, "Feito pela conversa")
        if action.result and "error" in action.result:
            action.result = {**action.result, "error": None}
        action.thread_id, action.message_id, action.updated_at = None, None, now
    # Os cartões da noite que vieram destas mensagens saem já, sem o texto (a limpeza da noite faria só depois).
    learning.forget_message_cards(db, workspace_id, message_ids, now=now)
    refs = [f"message:{message_id}" for message_id in message_ids]
    if refs:
        db.execute(delete(MiraSignal).where(MiraSignal.workspace_id == workspace_id, MiraSignal.ref.in_(refs)))
    # O aviso "uma proposta está esperando você" desta conversa guarda o título dela.
    db.execute(
        delete(AgentNotice).where(
            AgentNotice.workspace_id == workspace_id, AgentNotice.dedupe_key == f"proposal_waiting:{thread.id}"
        )
    )
    db.flush()  # os cartões já descartados e sem texto: o vigia, logo abaixo, olha o estado de depois de apagar
    _close_customer_notices(db, account, thread.id, now)
    db.delete(thread)  # as mensagens vão junto (a conversa as leva); as ações ficam sem a conversa
    log_activity(db, workspace_id, "owner", "thread_deleted", "Conversa apagada")
    db.flush()


def set_feedback(db: Session, account: Account, thread_id: str, message_id: str, value: str) -> str:
    """"Útil / não ajudou" numa resposta da Mira: um sinal por resposta (o último toque vale)."""
    thread = get_thread(db, account, thread_id)
    message = next((m for m in thread.messages if m.id == message_id and m.role == "assistant"), None)
    if message is None:
        raise NotFound(message_id)
    ref = f"message:{message.id}"
    db.execute(
        delete(MiraSignal).where(
            MiraSignal.workspace_id == account.workspace_id, MiraSignal.kind == FEEDBACK_KIND, MiraSignal.ref == ref
        )
    )
    actions.record_signal(db, account.workspace_id, kind=FEEDBACK_KIND, ref=ref, value=value, channel="chat")
    db.commit()
    return value


ALREADY_DECIDED = "Essa proposta já foi decidida."
NO_LINK = "A proposta não tem link."


def _find_proposal(db: Session, account: Account, thread_id: str, message_id: str) -> AgentMessage:
    thread = get_thread(db, account, thread_id)
    message = next((m for m in thread.messages if m.id == message_id), None)
    if message is None or proposal_of(message) is None:
        raise NotFound(message_id)
    return message


def _without_reading(message: AgentMessage) -> dict[str, Any]:
    data = conversation.bag(message)
    data.pop("readingSince", None)
    return data


def _release_stale_reading(db: Session, message: AgentMessage) -> None:
    """Uma leitura do site que parou no meio (o processo caiu) não segura a proposta para sempre."""
    if message.proposal_status == "accepted" and _proposal_status(message) == "pending":
        db.execute(
            update(AgentMessage)
            .where(AgentMessage.id == message.id, AgentMessage.proposal_status == "accepted")
            .values(proposal_status="pending", proposal=_without_reading(message))
            .execution_options(synchronize_session=False)
        )
        db.commit()
        db.refresh(message)


def check_site_proposal(db: Session, account: Account, thread_id: str, message_id: str) -> str:
    """O link da proposta de leitura do site, conferido antes de a rota gastar a leitura do mês: sem link, levanta
    InvalidDecision; um link que não dá para ler (sem o domínio, um IP, localhost), InvalidSiteUrl. Devolve o link
    pronto para ler."""
    proposal = proposal_of(_find_proposal(db, account, thread_id, message_id))
    if proposal is None or not proposal.url:
        raise InvalidDecision(NO_LINK)
    url = normalize_site_url(proposal.url)[0]
    if not link_from_owner(db, account, thread_id, proposal.url):
        raise InvalidDecision(LINK_NOT_FROM_OWNER)  # uma proposta de antes da conferência (achado A7)
    return url


def pending_kind(db: Session, account: Account, thread_id: str, message_id: str) -> str | None:
    """Tipo da proposta, se ela ainda espera o dono (None se já foi decidida). A rota usa para aplicar limites antes."""
    message = _find_proposal(db, account, thread_id, message_id)
    proposal = proposal_of(message)
    return proposal.kind if proposal is not None and _proposal_status(message) == "pending" else None


def _set_status(db: Session, message_id: str, current: str, new: str, proposal: dict[str, Any] | None = None) -> bool:
    """Troca o status só se ele ainda for `current`: de dois pedidos ao mesmo tempo, só um ganha."""
    values: dict[str, Any] = {"proposal_status": new}
    if proposal is not None:
        values["proposal"] = proposal
    result = db.execute(
        update(AgentMessage)
        .where(AgentMessage.id == message_id, AgentMessage.proposal_status == current)
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def _claim(db: Session, message: AgentMessage, new: str, proposal: dict[str, Any] | None = None) -> None:
    if not _set_status(db, message.id, "pending", new, proposal):
        db.rollback()
        raise InvalidDecision(ALREADY_DECIDED)


def segment_payload(segment: str, basis: str) -> dict[str, Any]:
    """O conteúdo do cartão "Acertei?": o ramo, de onde veio o palpite e a pergunta (as frases da tela Início)."""
    intro = GUESS_INTROS.get(basis, GUESS_INTROS["brain"])
    phrase = company.SEGMENT_PHRASES.get(segment, company.SEGMENT_LABELS[segment].lower())
    return {"segment": segment, "basis": basis, "question": f"{intro}, vocês são {phrase}. Acertei?"}


def _confirm_segment_card(db: Session, account: Account, message: AgentMessage, segment: str | None, basis: str) -> None:
    """Depois da leitura do site: "Pelo seu site, vocês são … Acertei?" como cartão de um toque (N2) na conversa."""
    if segment is None or account.workspace.segment is not None:
        return
    thread = db.get(AgentThread, message.thread_id)
    if thread is None:
        return
    action = _register_once(db, account, thread, message, "confirm_segment", segment_payload(segment, basis))
    if action is None:
        return
    data = conversation.bag(message)
    ids = [i for i in data.get("actionIds", []) if isinstance(i, str)]
    if action.id not in ids:
        message.proposal = {**data, "actionIds": [*ids, action.id]}


def decide(
    db: Session, account: Account, thread_id: str, message_id: str, decision: str, reason: str | None = None
) -> tuple[AgentMessage, str | None]:
    message = _find_proposal(db, account, thread_id, message_id)
    workspace_id = account.workspace_id
    ref = f"message:{message.id}"
    if decision == "dismiss" and message.proposal_status == "dismissed" and reason is not None:
        actions.add_dismiss_reason(db, workspace_id, ref, "proposal_dismissed", reason)  # o motivo chega depois
        db.commit()
        return message, None
    _release_stale_reading(db, message)
    if message.proposal_status != "pending":
        raise InvalidDecision(ALREADY_DECIDED)
    proposal = proposal_of(message)
    assert proposal is not None
    accepted = ("owner", "proposal_accepted", f"Proposta aprovada: {proposal.title}")

    if decision == "dismiss":
        _claim(db, message, "dismissed")
        log_activity(db, workspace_id, "owner", "proposal_dismissed", f"Proposta descartada: {proposal.title}")
        actions.record_signal(db, workspace_id, kind="proposal_dismissed", ref=ref, reason=reason, value=proposal.kind)
        db.commit()
        db.refresh(message)
        return message, None

    if proposal.kind == "brain":
        if not proposal.url:
            raise InvalidDecision(NO_LINK)
        url, host = normalize_site_url(proposal.url)
        if not link_from_owner(db, account, thread_id, proposal.url):
            raise InvalidDecision(LINK_NOT_FROM_OWNER)
        # O link da empresa só muda para um link que o próprio dono escreveu (nunca um que o modelo montou).
        save_link = url in _owner_links(db, thread_id)[1]
        # Reservada antes da leitura, que é longa: um "descartar" ou um segundo "aprovar" no meio recebe 409. Até a
        # leitura acabar, a tela vê "reading" (nada de recibo antes da hora), mesmo depois de recarregar.
        reading = {**conversation.bag(message), "readingSince": now_utc().isoformat()}
        _claim(db, message, "accepted", reading)
        db.commit()
        try:
            outcome = _store_site(db, account, url, host, save_link=save_link)
        except Exception:
            db.rollback()
            db.refresh(message)
            _set_status(db, message.id, "accepted", "pending", _without_reading(message))  # não leu: volta a esperar
            db.commit()
            raise
        db.refresh(message)
        message.proposal = _without_reading(message)
        # Na ordem em que aconteceu (o relógio pode empatar dentro do mesmo pedido): o dono aprova, depois a Mira age.
        log_activity(db, workspace_id, *accepted)
        log_activity(db, workspace_id, "agent", "site_read", outcome.summary)
        actions.record_signal(db, workspace_id, kind="proposal_accepted", ref=ref, value=proposal.kind)
        _confirm_segment_card(db, account, message, outcome.segment, outcome.basis)
        db.commit()
        db.refresh(message)
        return message, outcome.note

    if proposal.kind == "automation":
        plans.require(account.plan, "pro")
        needed = ws.required_connector_for_channel(proposal.channel)
        if needed and needed not in ws.connected_ids(db, workspace_id):
            raise ConnectorRequired(needed)
    _claim(db, message, "accepted")
    log_activity(db, workspace_id, *accepted)
    actions.record_signal(db, workspace_id, kind="proposal_accepted", ref=ref, value=proposal.kind)
    if proposal.kind == "automation":
        db.add(
            AgentAutomation(
                workspace_id=workspace_id,
                title=proposal.title,
                description=proposal.description or "",
                schedule=proposal.schedule or "",
                channel=proposal.channel or "",
                active=True,
                source_message_id=message.id,
            )
        )
        ws.add_facts(db, workspace_id, "routines", [f"{proposal.title} — {proposal.schedule or ''}".strip(" —")], source="agent")
        # Guardada, não "ativada": ainda não há nada que execute as rotinas.
        log_activity(db, workspace_id, "agent", "automation_created", f"Guardei a rotina “{proposal.title}”.")
    try:
        db.commit()
    except IntegrityError as exc:  # a mesma rotina já foi criada por outro pedido
        db.rollback()
        raise InvalidDecision(ALREADY_DECIDED) from exc
    db.refresh(message)
    return message, None


__all__ = [
    "ConnectorRequired",
    "ContextNotFound",
    "InvalidDecision",
    "InvalidSiteUrl",
    "LAYERS",
    "NotFound",
    "SiteRead",
    "SiteReadError",
    "check_site_proposal",
    "create_thread",
    "decide",
    "delete_thread",
    "get_thread",
    "list_threads",
    "message_out",
    "pending_kind",
    "post_message",
    "read_site_for",
    "read_site_into_brain",
    "resolve_context",
    "set_feedback",
    "thread_out",
]
