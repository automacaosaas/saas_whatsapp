"""Vigia da Mira ("A Mira está de olho"): verifica a empresa e publica avisos curtos, cada um com uma ação.

Cada regra tem uma dedupe_key estável (uma por conversa, por rotina, por lembrete ou por medida de uso, quando é o
caso). O aviso nasce quando a condição aparece e se resolve sozinho quando ela some. Dispensado, fica escondido até a
condição sumir e voltar. Por isso o lembrete do dono é uma regra daqui: "Feito" ou "Adiar" faz a condição sumir e o
aviso se resolve; quando ele vence de novo (repetição ou fim do adiamento), o aviso volta como novo. Dispensar (o X)
o aviso de um lembrete esconde só a vez de agora: num lembrete que se repete, a próxima vez volta a avisar, mesmo que
o dono não tenha tocado em "Feito"; num lembrete de uma vez só, o aviso fica escondido até "Feito", "Adiar" ou apagar.

A verificação só lê do banco os avisos que podem mudar (os que não se resolveram e os das condições de agora): o
histórico de avisos resolvidos, que cresce com cada lembrete feito, não pesa na tela.

Os avisos saem na ordem do resumo (atenção, dica, informação, boa notícia; o lembrete na frente dos outros avisos de
atenção), para a primeira linha da tela ser a de que o resumo fala.
"""

import logging
import textwrap
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import prompts
from app.core.config import settings
from app.models.account import Account
from app.models.agent_notice import AgentNotice
from app.models.business_brain import AgentAutomation, AgentMessage, AgentThread, BrainFact
from app.models.carousel import Carousel
from app.models.mira_action import MiraAction
from app.models.owner_reminder import OwnerReminder
from app.services.business import plans, reminders, untrusted
from app.services.business import workspace_state as ws
from app.services.business.ai_router import AIError, run_structured
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

PROPOSAL_WAIT = timedelta(hours=1)
BRIEF_TTL = timedelta(hours=6)  # o resumo escrito pela IA vale até 6 horas, se os avisos não mudarem
BRIEF_AI_INTERVAL = timedelta(minutes=30)  # e a IA é chamada no máximo uma vez a cada 30 minutos por empresa
REMINDER_LATE_AFTER = timedelta(hours=1)  # passada 1 hora do vencimento, o aviso diz "Era para…"
MIN_IDENTITY_FACTS = 3
THREADS_BEFORE_UPGRADE_TIP = 3
BODY_MAX = 400  # tamanho da coluna
SEVERITY_RANK = {"warning": 0, "tip": 1, "info": 2, "success": 3}
SEVERITY_PT = {"warning": "atenção", "tip": "dica", "info": "informação", "success": "boa notícia"}
# Na mesma severidade, o lembrete que o dono pediu vem antes dos outros avisos.
KIND_RANK = {reminders.NOTICE_KIND: 0}


class NotFound(Exception):
    pass


@dataclass(frozen=True)
class Spec:
    """O que o aviso diz quando a condição vale. O texto é refeito a cada verificação."""

    kind: str
    severity: str
    title: str
    body: str
    action_label: str
    action_href: str


# Com a IA, o link só fica guardado depois de uma leitura que deu certo: dá para prometer que eu leio.
WELCOME = Spec(
    "welcome",
    "info",
    "Oi! Eu sou a Mira",
    "Vou cuidar da sua empresa junto com você. Para começar, me mostra seu site que eu já aprendo o que vocês fazem.",
    "Me mostra seu site",
    "/cerebro",
)
# Sem a IA (modo demonstração), o servidor só guarda o link: o pedido é o link ou o básico ensinado no Cérebro.
WELCOME_DEMO = Spec(
    "welcome",
    "info",
    "Oi! Eu sou a Mira",
    # O pedido vem primeiro: no celular, o aviso mostra só 2 linhas.
    "Para começar, me passe o link do seu site ou me ensine o básico no Cérebro: o que vocês fazem, horários e preços.",
    "Abrir o Cérebro",
    "/cerebro",
)
BRAIN_THIN = Spec(
    "brain_thin",
    "tip",
    "Ainda sei pouco sobre a sua empresa",
    "Me passa o link do seu site (ou de um cardápio ou catálogo público) que eu leio e organizo tudo no Cérebro. "
    "Se preferir, me ensine direto lá, em “Ensinar”.",
    "Abrir o Cérebro",
    "/cerebro",
)
BRAIN_THIN_DEMO = Spec(
    "brain_thin",
    "tip",
    "Ainda sei pouco sobre a sua empresa",
    "Me ensine o básico no Cérebro, em “Ensinar”: o que vocês fazem, os horários e os preços.",
    "Abrir o Cérebro",
    "/cerebro",
)
WHATSAPP_MISSING = Spec(
    "whatsapp_missing",
    "warning",
    "Falta conectar o WhatsApp",
    "Seu plano já inclui o WhatsApp. Conectando, você já deixa pronto o canal por onde eu vou falar com seus clientes.",
    "Conectar",
    "/conexoes",
)
PLAN_UPGRADE = Spec(
    "plan_upgrade",
    "tip",
    "Que tal o plano Pro?",
    "Já conversamos bastante! No Pro entram o WhatsApp, os pagamentos e as rotinas automáticas.",
    "Ver planos",
    "/planos",
)
FIRST_CAROUSEL = Spec(
    "first_carousel",
    "tip",
    "Vamos criar seu primeiro carrossel?",
    "Me diz um tema e eu monto as lâminas e a legenda para o Instagram.",
    "Criar agora",
    "/criar",
)

# Pedaço do resumo modelo ("Só falta …"), por tipo de aviso. O lembrete usa o próprio título.
BRIEF_PHRASES = {
    "welcome": "me mostrar seu site",
    "brain_thin": "me mostrar seu site ou me ensinar no Cérebro",
    "whatsapp_missing": "conectar o WhatsApp",
    "proposal_waiting": "decidir uma proposta que está esperando você",
    "routine_paused": "olhar uma rotina que está pausada",
    "plan_upgrade": "dar uma olhada no plano Pro",
    "first_carousel": "criar seu primeiro carrossel",
    # Os avisos de uso (plans.usage_alerts, da F1.1): o de 80% e o de 100% de cada medida que a tela mostra.
    "usage_warning": "dar uma olhada no uso do mês",
    "usage_limit": "ver o que fazer com o uso do mês",
    # O aprendizado (learning.py): os cartões da noite e o resumo da semana.
    "sleep_review": "conferir o que eu organizei enquanto você dormia",
    "weekly_summary": "ver o resumo da sua semana comigo",
}
BRIEF_PHRASES_DEMO = {
    "welcome": "me passar o link do seu site ou me ensinar o básico no Cérebro",
    "brain_thin": "me ensinar o básico no Cérebro",
}

BRIEF_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"brief": {"type": "string", "description": "Uma frase curta, de até 160 caracteres."}},
    "required": ["brief"],
    "additionalProperties": False,
}

# As instruções do resumo ficam em app/prompts/watch.md (versão e hash vão para o ai_usage).
BRIEF_PROMPT = prompts.load("watch")
BRIEF_SYSTEM = BRIEF_PROMPT.text
BRIEF_PROMPT_VERSION = BRIEF_PROMPT.ref


class WatchBrief(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    brief: str = Field(min_length=1, max_length=300)


# ---------- regras ----------

def _welcome_spec() -> Spec:
    return WELCOME if settings.agent_ai_enabled else WELCOME_DEMO


def _brain_thin_spec() -> Spec:
    return BRAIN_THIN if settings.agent_ai_enabled else BRAIN_THIN_DEMO


def _proposal_spec(thread: AgentThread, titles: list[str]) -> Spec:
    if len(titles) == 1:
        body = f"Na conversa “{thread.title}”, sugeri “{titles[0]}” e estou esperando o seu ok."
    else:
        body = f"Na conversa “{thread.title}”, tenho {len(titles)} propostas esperando o seu ok."
    return Spec(
        "proposal_waiting",
        "warning",
        "Uma proposta está esperando você",
        textwrap.shorten(body, BODY_MAX, placeholder="…"),
        "Ver proposta",
        f"/chat/{thread.id}",
    )


def _paused_spec(automation: AgentAutomation) -> Spec:
    body = f"“{automation.title}” está pausada. Quando quiser, é só ligar de novo na tela Rotinas."
    return Spec(
        "routine_paused",
        "info",
        "Uma rotina está pausada",
        textwrap.shorten(body, BODY_MAX, placeholder="…"),
        "Ver rotinas",
        "/rotinas",
    )


def _reminder_spec(reminder: OwnerReminder, now: datetime) -> Spec:
    """O lembrete que chegou na hora. Na tela, as ações são "Feito" e "Adiar" (o link é para quem não as tem)."""
    return Spec(
        reminders.NOTICE_KIND,
        "warning",
        reminder.title,
        reminders.notice_body(reminder, now=now, late_after=REMINDER_LATE_AFTER),
        "Ver lembretes",
        "/rotinas#lembretes",
    )


def _usage_specs(db: Session, account: Account, now: datetime) -> dict[str, Spec]:
    """Avisos de uso do mês (os textos e as regras são da F1.1, em plans.usage_alerts): em 80% uma dica, em 100% um
    aviso de atenção, cada um com a sua chave (a dispensa de um não esconde o outro). No mês seguinte a conta zera e
    eles se resolvem sozinhos."""
    return {
        alert.key: Spec(alert.kind, alert.severity, alert.title, alert.body, alert.action_label, alert.action_href)
        for alert in plans.usage_alerts(db, account.workspace_id, account.plan, now=now)
    }


def _waiting_proposals(db: Session, account: Account, now: datetime) -> list[tuple[AgentThread, list[str]]]:
    """Propostas paradas há mais de 1 hora que o dono consegue aprovar agora. Pedido para conectar uma ferramenta
    não entra (a tela Conexões e os outros avisos cuidam disso), nem rotina fora do Pro (o aviso dos planos cuida)."""
    can_approve = {"brain", "automation"} if plans.includes(account.plan, "pro") else {"brain"}
    rows = db.execute(
        select(AgentThread, AgentMessage.proposal)
        .join(AgentMessage, AgentMessage.thread_id == AgentThread.id)
        .where(
            AgentThread.workspace_id == account.workspace_id,
            AgentMessage.proposal_status == "pending",
            AgentMessage.created_at <= now - PROPOSAL_WAIT,
        )
        .order_by(AgentMessage.created_at)
    ).all()
    by_thread: dict[str, tuple[AgentThread, list[str]]] = {}
    for thread, proposal in rows:
        if proposal.get("kind") in can_approve:
            by_thread.setdefault(thread.id, (thread, []))[1].append(str(proposal.get("title", "")))
    return list(by_thread.values())


def _count(db: Session, model: Any, workspace_id: int, *conditions: Any) -> int:
    return db.scalar(select(func.count()).select_from(model).where(model.workspace_id == workspace_id, *conditions))


def _conditions(db: Session, account: Account, notices: dict[str, AgentNotice], now: datetime) -> dict[str, Spec]:
    """Avisos que valem agora, pela dedupe_key."""
    wid = account.workspace_id
    holding: dict[str, Spec] = {}

    # Só o que vale agora: nem o histórico de um fato corrigido nem o que ainda espera a confirmação do dono.
    identity = _count(db, BrainFact, wid, BrainFact.layer == "identity", BrainFact.status == "confirmed")
    knows_basics = identity >= MIN_IDENTITY_FACTS

    # Boas-vindas só nasce no cadastro e vale uma vez: até eu ter o site ou o básico ensinado no Cérebro.
    welcome = notices.get("welcome")
    if welcome is not None and welcome.resolved_at is None and not account.site_url and not knows_basics:
        holding["welcome"] = _welcome_spec()

    # Enquanto a boas-vindas está na tela, ela já pede o site; não repetimos o mesmo pedido. Sem a IA, o link só fica
    # guardado (nada é lido), então ele não conta como saber o básico.
    welcome_on_screen = "welcome" in holding and welcome.dismissed_at is None
    site_read = bool(account.site_url) and settings.agent_ai_enabled
    if not site_read and not knows_basics and not welcome_on_screen:
        holding["brain_thin"] = _brain_thin_spec()

    if plans.includes(account.plan, "pro") and "whatsapp" not in ws.connected_ids(db, wid):
        holding["whatsapp_missing"] = WHATSAPP_MISSING

    for thread, titles in _waiting_proposals(db, account, now):
        holding[f"proposal_waiting:{thread.id}"] = _proposal_spec(thread, titles)

    if plans.includes(account.plan, "pro"):  # fora do Pro as rotinas não podem ser ligadas: não insistimos
        paused = db.scalars(
            select(AgentAutomation).where(AgentAutomation.workspace_id == wid, AgentAutomation.active.is_(False))
        )
        for automation in paused:
            holding[f"routine_paused:{automation.id}"] = _paused_spec(automation)

    if account.plan == "free" and _count(db, AgentThread, wid) >= THREADS_BEFORE_UPGRADE_TIP:
        holding["plan_upgrade"] = PLAN_UPGRADE

    if plans.includes(account.plan, "studio") and _count(db, Carousel, wid) == 0:
        holding["first_carousel"] = FIRST_CAROUSEL

    # Lembretes do dono que chegaram na hora (ou cujo adiamento acabou): a primeira coisa que a Mira executa.
    for reminder in reminders.due(db, wid, now=now):
        holding[reminders.notice_key(reminder.id)] = _reminder_spec(reminder, now)

    holding.update(_usage_specs(db, account, now))
    holding.update(_learning_specs(db, account, now))
    return holding


def _learning_specs(db: Session, account: Account, now: datetime) -> dict[str, Spec]:
    """O aprendizado (learning.py): de manhã, os cartões que a noite deixou esperando ("sleep_review:<rodada>", das
    06:00 até tudo decidido) e, de segunda a quarta, "Sua semana com a Mira" ("weekly_summary:<semana>"). Os dois só
    com o código: nenhum texto de mensagem ou de fato entra no aviso."""
    from app.services.business import learning  # aqui: o aprendizado usa os módulos de baixo, não o vigia

    specs: dict[str, Spec] = {}
    review = learning.morning_review(db, account.workspace_id, now=now)
    if review is not None:
        href = f"/chat/{review.thread_id}" if review.thread_id else "/conversas"
        specs[review.key] = Spec(
            "sleep_review", "tip", learning.morning_title(review.count), learning.MORNING_BODY, "Conferir", href
        )
    weekly = learning.weekly_notice(db, account, now=now)
    if weekly is not None:
        specs[weekly.key] = Spec("weekly_summary", "success", weekly.title, weekly.body, "Abrir o Cérebro", "/cerebro")
    return specs


def _apply(notice: AgentNotice, spec: Spec) -> None:
    notice.kind = spec.kind
    notice.severity = spec.severity
    notice.title = spec.title
    notice.body = spec.body
    notice.action_label = spec.action_label
    notice.action_href = spec.action_href


def _new_notice(workspace_id: int, key: str, spec: Spec, now: datetime) -> AgentNotice:
    notice = AgentNotice(workspace_id=workspace_id, dedupe_key=key, created_at=now)
    _apply(notice, spec)
    return notice


# ---------- verificação ----------

def welcome(db: Session, workspace_id: int) -> None:
    """Aviso de boas-vindas, criado junto com a conta. Quem chama faz o commit."""
    db.add(_new_notice(workspace_id, "welcome", _welcome_spec(), now_utc()))


def _next_time_came(
    db: Session, workspace_id: int, notices: dict[str, AgentNotice], holding: dict[str, Spec], now: datetime
) -> set[str]:
    """Os avisos de lembrete dispensados cuja próxima vez já chegou: o X esconde só a vez de agora. Num lembrete que se
    repete, se uma data da repetição chegou depois da dispensa, o aviso volta."""
    dismissed = {
        key: notice
        for key, notice in notices.items()
        if key in holding and notice.dismissed_at is not None and reminders.reminder_id_of(key)
    }
    if not dismissed:
        return set()
    by_id = _reminders_of(db, workspace_id, dismissed.values())
    came: set[str] = set()
    for key, notice in dismissed.items():
        reminder = by_id.get(reminders.reminder_id_of(key) or "")
        if reminder is None or reminder.repeat == "none":
            continue
        if reminders.latest_occurrence(reminder, at=now) > notice.dismissed_at:
            came.add(key)
    return came


def scan_workspace(db: Session, account: Account) -> None:
    """Aplica todas as regras e atualiza os avisos da empresa. Quem chama faz o commit."""
    now = now_utc()
    workspace_id = account.workspace_id
    # Os que ainda não se resolveram (inclusive os dispensados)...
    notices = {
        n.dedupe_key: n
        for n in db.scalars(
            select(AgentNotice).where(AgentNotice.workspace_id == workspace_id, AgentNotice.resolved_at.is_(None))
        )
    }
    holding = _conditions(db, account, notices, now)
    # ... e os das condições de agora que já existiram e se resolveram (vão reaparecer como novos).
    returning = [key for key in holding if key not in notices]
    if returning:
        notices.update(
            {
                n.dedupe_key: n
                for n in db.scalars(
                    select(AgentNotice).where(
                        AgentNotice.workspace_id == workspace_id, AgentNotice.dedupe_key.in_(returning)
                    )
                )
            }
        )
    next_time = _next_time_came(db, workspace_id, notices, holding, now)
    for key, spec in holding.items():
        notice = notices.get(key)
        if notice is None:
            db.add(_new_notice(workspace_id, key, spec, now))
            continue
        # A condição tinha sumido e voltou, ou chegou a próxima vez de um lembrete dispensado: o aviso reaparece
        # como novo.
        if notice.resolved_at is not None or key in next_time:
            notice.resolved_at = None
            notice.dismissed_at = None
            notice.created_at = now
        _apply(notice, spec)
    for key, notice in notices.items():
        if key not in holding and notice.resolved_at is None:
            notice.resolved_at = now


def _has_changes(db: Session) -> bool:
    # _apply reescreve os mesmos textos a cada verificação; só conta o que mudou de fato.
    return bool(db.new) or any(db.is_modified(obj) for obj in db.dirty)


def check(db: Session, account: Account) -> None:
    """Verifica e grava. Se outra verificação da mesma empresa criou o mesmo aviso ao mesmo tempo, refaz uma vez.
    Levanta ws.AccountGone se a conta foi apagada no meio (nada é gravado)."""
    account_id = account.id
    for attempt in range(2):
        scan_workspace(db, account)
        try:
            if _has_changes(db):
                ws.lock_account(db, account_id)
            db.commit()
            return
        except IntegrityError:
            db.rollback()
            if attempt:
                raise


def scan_all(session_factory: Callable[[], Session]) -> int:
    """Vigia em segundo plano (agendador): verifica todas as empresas. A falha de uma não para as outras e nada
    escapa daqui, para não derrubar o agendador. Devolve quantas empresas foram verificadas."""
    checked = 0
    try:
        with session_factory() as db:
            for account_id in db.scalars(select(Account.id).order_by(Account.id)).all():
                try:
                    account = db.get(Account, account_id)
                    if account is not None:
                        check(db, account)
                        checked += 1
                except ws.AccountGone:
                    pass  # apagada enquanto a vigia rodava: não há mais nada para verificar
                except Exception:
                    db.rollback()
                    logger.exception("mira watch failed source=scheduler account_id=%s", account_id)
    except Exception:
        logger.exception("mira watch failed source=scheduler")
    return checked


def _reminders_of(db: Session, workspace_id: int, notices: Iterable[AgentNotice]) -> dict[str, OwnerReminder]:
    """Os lembretes dos avisos de lembrete, pelo id (sempre desta empresa)."""
    ids = {rid for n in notices if (rid := reminders.reminder_id_of(n.dedupe_key))}
    if not ids:
        return {}
    rows = db.scalars(
        select(OwnerReminder).where(OwnerReminder.workspace_id == workspace_id, OwnerReminder.id.in_(ids))
    )
    return {row.id: row for row in rows}


def _rank(notice: Any) -> tuple[int, int]:
    """A regra do resumo: severidade e, nela, o lembrete na frente."""
    return SEVERITY_RANK.get(notice.severity, len(SEVERITY_RANK)), KIND_RANK.get(notice.kind, 1)


def visible(db: Session, workspace_id: int) -> list[AgentNotice]:
    """Avisos na tela, nem resolvidos nem dispensados, na ordem do resumo: atenção, dica, informação e boa notícia;
    na mesma severidade, os lembretes primeiro (o que venceu antes vem antes) e depois os mais novos."""
    notices = list(
        db.scalars(
            select(AgentNotice)
            .where(
                AgentNotice.workspace_id == workspace_id,
                AgentNotice.dismissed_at.is_(None),
                AgentNotice.resolved_at.is_(None),
            )
            .order_by(AgentNotice.created_at.desc(), AgentNotice.id.desc())
        )
    )
    due_at = {rid: r.due_at.timestamp() for rid, r in _reminders_of(db, workspace_id, notices).items()}

    def due_of(notice: AgentNotice) -> float:
        rid = reminders.reminder_id_of(notice.dedupe_key)
        return due_at.get(rid, float("inf")) if rid else 0.0

    # sorted é estável: depois da severidade, do tipo e do vencimento, fica a ordem da busca (mais novos primeiro).
    return sorted(notices, key=lambda n: (*_rank(n), due_of(n)))


def dismiss(db: Session, account: Account, notice_id: int) -> None:
    notice = db.get(AgentNotice, notice_id)
    if notice is None or notice.workspace_id != account.workspace_id:
        raise NotFound(notice_id)
    if notice.dismissed_at is None:
        notice.dismissed_at = now_utc()
        db.commit()


# ---------- resumo ----------

def _phrase(notice: Any) -> str:
    if notice.kind == reminders.NOTICE_KIND:
        return f"o lembrete “{textwrap.shorten(notice.title, 60, placeholder='…')}”"
    phrases = BRIEF_PHRASES if settings.agent_ai_enabled else {**BRIEF_PHRASES, **BRIEF_PHRASES_DEMO}
    return phrases.get(notice.kind, "olhar um aviso")


def template_brief(notices: list[AgentNotice]) -> str:
    """Resumo sem IA (modo demonstração ou quando a IA falha). `notices` vem de visible()."""
    if not notices:
        return "Tudo certo por aqui! Sigo de olho na sua empresa."
    top = min(notices, key=_rank)
    if len(notices) == 1:
        if top.kind == reminders.NOTICE_KIND:
            return f"Hora do lembrete: “{textwrap.shorten(top.title, 60, placeholder='…')}”."
        return f"Tudo certo por aqui! Só falta {_phrase(top)}."
    return f"Separei {len(notices)} avisos para você. O mais importante: {_phrase(top)}."


def _brief_is_fresh(db: Session, account: Account) -> bool:
    since = account.watch_brief_at
    if not account.watch_brief or since is None or now_utc() - since >= BRIEF_TTL:
        return False
    # Algum aviso nasceu, voltou, foi dispensado ou se resolveu depois do resumo? Então o conjunto mudou.
    changed = db.scalar(
        select(AgentNotice.id)
        .where(
            AgentNotice.workspace_id == account.workspace_id,
            or_(AgentNotice.created_at > since, AgentNotice.dismissed_at > since, AgentNotice.resolved_at > since),
        )
        .limit(1)
    )
    return changed is None


def _claim_brief(db: Session, account_id: int, as_of: datetime) -> bool:
    """Reserva a escrita do resumo pela IA: só um pedido ganha, e no máximo uma vez a cada 30 minutos por empresa.
    O resumo guardado sai junto, porque já não fala dos avisos de agora."""
    claimed = db.execute(
        update(Account)
        .where(
            Account.id == account_id,
            or_(Account.watch_brief_at.is_(None), Account.watch_brief_at <= as_of - BRIEF_AI_INTERVAL),
        )
        .values(watch_brief=None, watch_brief_at=as_of)
        .execution_options(synchronize_session=False)
    ).rowcount == 1
    db.commit()  # já vale para os outros pedidos, e não segura a transação enquanto a IA escreve
    return claimed


def _from_document(db: Session, workspace_id: int, notices: list[AgentNotice]) -> bool:
    """Algum aviso de lembrete na tela é de uma conta a pagar que veio de uma nota fiscal? O título dela tem o nome que
    o fornecedor escreveu (texto de fora)."""
    by_id = _reminders_of(db, workspace_id, [n for n in notices if n.kind == reminders.NOTICE_KIND])
    action_ids = {r.source_action_id for r in by_id.values() if r.source_action_id}
    if not action_ids:
        return False
    payloads = db.scalars(
        select(MiraAction.payload).where(MiraAction.workspace_id == workspace_id, MiraAction.id.in_(action_ids))
    )
    return any(isinstance(payload, dict) and payload.get("documentId") for payload in payloads)


def brief(db: Session, account: Account, notices: list[AgentNotice], as_of: datetime) -> str:
    """Uma frase sobre os avisos abertos (`as_of`: quando eles foram lidos). Com IA, escrita pelo nível rápido no
    máximo uma vez a cada 30 minutos por empresa; o texto vale por até 6 horas, enquanto os avisos não mudarem.
    No intervalo, ou se a IA falhar, vai o texto modelo dos avisos de agora. Com um aviso de uma conta a pagar que veio
    de uma nota fiscal, vai sempre o texto modelo: a IA não repete, na voz da Mira, o que um fornecedor escreveu
    (achado A9)."""
    fallback = template_brief(notices)
    if not settings.agent_ai_enabled or not notices:
        return fallback
    account_id, workspace_id, plan = account.id, account.workspace_id, account.plan
    if _from_document(db, workspace_id, notices):
        return fallback
    if _brief_is_fresh(db, account):
        return account.watch_brief
    # Títulos e textos dos avisos vão entre aspas, como dados (um lembrete tem o título que o dono ou a Mira deu).
    lines = [
        f"- ({SEVERITY_PT.get(n.severity, n.severity)}) {untrusted.quote(n.title)}: {untrusted.quote(n.body)}"
        for n in notices
    ]
    context = "\n".join([f"Empresa: {account.workspace.name}", "Avisos abertos, do mais importante para o menos:", *lines])
    if not _claim_brief(db, account_id, as_of):
        return fallback
    try:
        # O uso fica no ai_usage desta empresa (sem conteúdo), como o das outras tarefas.
        text = run_structured(
            "watch",
            system_fixed=BRIEF_SYSTEM,
            context=context,
            messages=[{"role": "user", "content": "Escreva o resumo dos avisos de agora."}],
            schema=BRIEF_SCHEMA,
            model_cls=WatchBrief,
            plan=plan,
            prompt_version=BRIEF_PROMPT_VERSION,
            db=db,
            workspace_id=workspace_id,
        ).brief
    except AIError:
        return fallback  # a próxima tentativa fica para depois do intervalo
    # Só guarda se a reserva ainda é desta escrita (e se a conta não foi apagada enquanto a IA escrevia).
    db.execute(
        update(Account)
        .where(Account.id == account_id, Account.watch_brief_at == as_of)
        .values(watch_brief=text)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return text


# ---------- saída ----------

def notice_out(n: AgentNotice, reminder: OwnerReminder | None = None) -> dict:
    """O aviso para a tela. No aviso de lembrete vai junto o lembrete, para os botões "Feito" e "Adiar"."""
    return {
        "id": str(n.id),
        "kind": n.kind,
        "severity": n.severity,
        "title": n.title,
        "body": n.body,
        "actionLabel": n.action_label,
        "actionHref": n.action_href,
        "createdAt": n.created_at.isoformat(),
        "reminder": reminders.reminder_out(reminder) if reminder is not None else None,
    }


def notices_out(db: Session, workspace_id: int, notices: list[AgentNotice]) -> list[dict]:
    by_id = _reminders_of(db, workspace_id, notices)
    return [notice_out(n, by_id.get(reminders.reminder_id_of(n.dedupe_key) or "")) for n in notices]


def overview(db: Session, account: Account) -> dict:
    """Resposta da tela de avisos: verifica a empresa agora e devolve o resumo e os avisos visíveis."""
    workspace_id = account.workspace_id
    check(db, account)
    checked_at = now_utc()
    notices = visible(db, workspace_id)
    out = notices_out(db, workspace_id, notices)
    return {"brief": brief(db, account, notices, checked_at), "checkedAt": checked_at.isoformat(), "notices": out}
