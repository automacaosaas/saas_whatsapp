"""O orçamento de IA da conta inteira da Anthropic e os freios do que roda em segundo plano (docs/MIRA_IA_EVOLUCAO.md,
anexo A.2). O roteador (ai_router), os lotes (batches) e o aprendizado (learning, rede) usam estas funções.

Níveis do mês (America/Sao_Paulo), contra AI_MONTHLY_BUDGET_USD:
- ok;
- warn (AI_BUDGET_WARN_PERCENT, 80%): ERROR no log no máximo uma vez por hora e uma linha no cost_report;
- soft_stop (100%): nada em segundo plano, nada de avaliação e a IA do plano Grátis pausa; os planos pagos seguem;
- hard_stop (120%): toda tarefa pausa; na resposta a cliente (Fase 2), mensagem fixa e passa para uma pessoa.

Sem valor (AI_MONTHLY_BUDGET_USD=0, o padrão até o Luiz decidir: docs/MIRA_IA_EVOLUCAO.md, seção 7): não há níveis, e
quem está esperando (a conversa do dono, a resposta a cliente) nunca é barrado pelo orçamento; o segundo plano e as
avaliações não rodam ("no_budget"), porque nada gasta sozinho sem um teto do mês.

O gasto do mês vem de ai_spend_counters (somado na mesma transação de cada linha de ai_usage, e que não some quando uma
empresa apaga a conta) mais as reservas dos itens de lote ainda abertos e recentes (RESERVATION_MAX_AGE: um item
esquecido não infla o mês para sempre). Segundo plano só gasta com AI_BACKGROUND_ENABLED, com orçamento definido, abaixo
do soft_stop e dentro do teto diário da empresa (o próprio, ou o do plano).
Os limites da própria Anthropic (429 enforced_spend_limit_reached e 400 "usage limits") viram `trip`: a Mira pausa as
chamadas por alguns minutos em vez de insistir. A pausa tem escopo: o limite da chave principal pausa tudo; o da chave
separada de segundo plano (ANTHROPIC_BACKGROUND_API_KEY) pausa só o segundo plano, e a conversa segue.

Este módulo fica embaixo do roteador: não importa ai_router (quem levanta ai_router.AIBudgetExceeded é o roteador, a
partir de BudgetCheck). Nada aqui chama a rede.
"""

import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.ai_batch import OPEN_ITEM_STATUSES, AIBatchItem
from app.models.ai_usage import AI_ORIGINS, AISpendCounter, AIUsage
from app.models.workspace import Workspace
from app.services.business.insert_once import insert_once
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

TIMEZONE = ZoneInfo("America/Sao_Paulo")
LEVELS = ("ok", "warn", "soft_stop", "hard_stop")
# Por que uma chamada foi barrada (BudgetCheck.reason).
BLOCK_REASONS = (
    "kill_switch", "no_key", "no_budget", "soft_stop", "hard_stop", "tripped", "daily_cap", "workspace_paused"
)
MONTH_CACHE_SECONDS = 60  # a soma do mês é relida no máximo uma vez por minuto em cada processo
WARN_LOG_EVERY_SECONDS = 3600
# Um item de lote aberto há mais que isto não segura mais dinheiro (o poll expira os que nunca saíram em 36 horas, e
# um lote termina em até 25): a reserva dele sai da conta do mês e do teto diário.
RESERVATION_MAX_AGE = timedelta(days=3)
# Escopos do contador além de "all": as origens com teto próprio ("request" só entra no total).
_OWN_SCOPE = frozenset({"background", "eval"})
# A pausa de `trip`: "all" (a chave principal disparou: tudo pausa) ou "background" (só a chave de segundo plano).
TRIP_SCOPES = ("all", "background")

_lock = threading.Lock()
_month_cache: dict[tuple[str, str], tuple[float, int]] = {}  # (banco, mês) -> (quando leu, gasto)
_warned_at: dict[str, float] = {}  # banco -> a última vez que o aviso de 80% foi para o log
_tripped_until: dict[str, datetime] = {}  # escopo -> até quando a pausa vale


@dataclass(frozen=True)
class BudgetCheck:
    """A resposta do freio: pode gastar? Em que nível está o mês? Se não pode, por quê (BLOCK_REASONS)."""

    allowed: bool
    level: str
    reason: str | None = None


def _moment(now: datetime | None) -> datetime:
    moment = now or now_utc()
    if moment.tzinfo is None:
        raise ValueError("data sem fuso horário")
    return moment


def _bind_key(db: Session) -> str:
    return str(db.get_bind().url)


def month_period(now: datetime | None = None) -> str:
    """"AAAA-MM" do mês em America/Sao_Paulo (o mesmo de usage_counters e ai_spend_counters)."""
    return _moment(now).astimezone(TIMEZONE).strftime("%Y-%m")


def add_spend(db: Session, *, micro_usd: int, origin: str, now: datetime | None = None) -> None:
    """Soma o custo de uma chamada em ai_spend_counters do mês: sempre no escopo "all" e também no da origem
    ("background" ou "eval"; "request" só entra em "all"). Atômico (insert_once + UPDATE ... SET micro_usd = micro_usd +
    :valor), na sessão de quem chama e sem commit: vai na mesma transação da linha de ai_usage. Zero não grava nada."""
    if origin not in AI_ORIGINS:
        raise ValueError(f"origem de chamada de IA inválida: {origin!r}")
    if not isinstance(micro_usd, int) or isinstance(micro_usd, bool) or micro_usd < 0:
        raise ValueError("o custo precisa ser um inteiro de micro-dólares, zero ou mais")
    if micro_usd == 0:
        return
    moment = _moment(now)
    period = month_period(moment)
    for scope in ("all", *([origin] if origin in _OWN_SCOPE else [])):
        insert_once(
            db,
            AISpendCounter,
            {"period": period, "scope": scope, "micro_usd": 0, "updated_at": moment},
            ["period", "scope"],
        )
        db.execute(
            update(AISpendCounter)
            .where(AISpendCounter.period == period, AISpendCounter.scope == scope)
            .values(micro_usd=AISpendCounter.micro_usd + micro_usd, updated_at=moment)
            .execution_options(synchronize_session=False)
        )


def open_reservations_micro(db: Session, *, workspace_id: int | None = None, now: datetime | None = None) -> int:
    """A soma de ai_batch_items.reserved_micro_usd dos itens "pending" e "submitted" criados há menos de
    RESERVATION_MAX_AGE (de uma empresa, ou de todas com workspace_id None): o teto do que os lotes abertos ainda podem
    custar. Um item mais velho que isso não vai mais custar o que reservou (o poll o expira)."""
    query = select(func.coalesce(func.sum(AIBatchItem.reserved_micro_usd), 0)).where(
        AIBatchItem.status.in_(OPEN_ITEM_STATUSES),
        AIBatchItem.created_at >= _moment(now) - RESERVATION_MAX_AGE,
    )
    if workspace_id is not None:
        query = query.where(AIBatchItem.workspace_id == workspace_id)
    return int(db.scalar(query) or 0)


def budget_set() -> bool:
    """O Luiz já definiu o orçamento do mês (AI_MONTHLY_BUDGET_USD maior que zero)? Sem ele, não há níveis: quem espera
    segue, e o segundo plano e as avaliações não rodam."""
    return settings.ai_monthly_budget_micro_usd > 0


def month_spent_micro(db: Session, *, now: datetime | None = None) -> int:
    """O gasto do mês da conta inteira: ai_spend_counters ("all") + open_reservations_micro(). Guardado em memória por
    MONTH_CACHE_SECONDS em cada processo, por banco (reset_cache() limpa, nos testes)."""
    period = month_period(now)
    key = (_bind_key(db), period)
    with _lock:
        cached = _month_cache.get(key)
        if cached is not None and time.monotonic() - cached[0] < MONTH_CACHE_SECONDS:
            return cached[1]
    counted = db.scalar(
        select(AISpendCounter.micro_usd).where(AISpendCounter.period == period, AISpendCounter.scope == "all")
    )
    spent = int(counted or 0) + open_reservations_micro(db, now=now)
    with _lock:
        _month_cache[key] = (time.monotonic(), spent)
    return spent


def _level_for(spent: int, budget: int) -> str:
    if budget <= 0:
        return "ok"  # sem orçamento definido não há níveis (quem barra o segundo plano é check/background_allowed)
    percent = spent * 100 / budget
    if percent >= settings.ai_budget_hard_stop_percent:
        return "hard_stop"
    if percent >= settings.ai_budget_soft_stop_percent:
        return "soft_stop"
    if percent >= settings.ai_budget_warn_percent:
        return "warn"
    return "ok"


def level(db: Session, *, now: datetime | None = None) -> str:
    """O nível do mês (LEVELS) contra settings.ai_monthly_budget_micro_usd e os percentuais AI_BUDGET_*. Sem orçamento
    definido (zero): "ok", sem ler o banco (budget_set() diz que não há níveis). Fora do "ok", o ERROR do log sai no
    máximo uma vez por WARN_LOG_EVERY_SECONDS."""
    budget = settings.ai_monthly_budget_micro_usd
    if budget <= 0:
        return "ok"
    spent = month_spent_micro(db, now=now)
    found = _level_for(spent, budget)
    if found != "ok":
        key = _bind_key(db)
        with _lock:
            last = _warned_at.get(key)
            due = last is None or time.monotonic() - last >= WARN_LOG_EVERY_SECONDS
            if due:
                _warned_at[key] = time.monotonic()
        if due:
            logger.error("ai budget level=%s spent_micro_usd=%s budget_micro_usd=%s", found, spent, budget)
    return found


def check(db: Session, *, task: str, plan: str | None, origin: str, now: datetime | None = None) -> BudgetCheck:
    """O freio de toda chamada, antes da API (ai_router.run_structured chama; barrado → AIBudgetExceeded, que não
    gasta a franquia): a pausa de `trip` que vale para esta origem → barra; origin "background" precisa de
    settings.ai_background_active; "background" e "eval" precisam de orçamento definido (budget_set); hard_stop → barra
    tudo; soft_stop → barra "background", "eval" e o plano "free". Sem orçamento definido, quem espera ("request") só
    para na pausa de `trip`."""
    if origin not in AI_ORIGINS:
        raise ValueError(f"origem de chamada de IA inválida: {origin!r}")
    found = level(db, now=now)
    if tripped(now, origin=origin):
        return BudgetCheck(False, found, "tripped")
    if origin == "background":
        blocked = _background_switch()
        if blocked:
            return BudgetCheck(False, found, blocked)
    if origin in _OWN_SCOPE and not budget_set():
        return BudgetCheck(False, found, "no_budget")
    if found == "hard_stop":
        return BudgetCheck(False, found, "hard_stop")
    if found == "soft_stop" and (origin in _OWN_SCOPE or plan == "free"):
        return BudgetCheck(False, found, "soft_stop")
    return BudgetCheck(True, found)


def _background_switch() -> str | None:
    if not settings.ai_background_enabled:
        return "kill_switch"
    if not settings.background_api_key:
        return "no_key"
    return None


def daily_cap_micro(plan: str | None, workspace_cap_micro_usd: int | None = None) -> int:
    """O teto diário de IA em segundo plano de uma empresa: o dela (workspaces.ai_background_daily_cap_micro_usd;
    0 = nada em segundo plano) ou o do plano (settings.background_daily_cap_micro_usd)."""
    if workspace_cap_micro_usd is not None:
        return max(0, int(workspace_cap_micro_usd))
    return settings.background_daily_cap_micro_usd(plan)


def _day_start(now: datetime) -> datetime:
    local = now.astimezone(TIMEZONE)
    return local.replace(hour=0, minute=0, second=0, microsecond=0)


def background_spent_today_micro(db: Session, workspace_id: int, *, now: datetime | None = None) -> int:
    """O que a empresa gastou hoje em segundo plano (ai_usage com origin "background" desde a meia-noite de
    São Paulo) mais as reservas dos itens de lote abertos (e recentes) dela."""
    moment = _moment(now)
    spent = db.scalar(
        select(func.coalesce(func.sum(AIUsage.cost_micro_usd), 0)).where(
            AIUsage.workspace_id == workspace_id,
            AIUsage.origin == "background",
            AIUsage.created_at >= _day_start(moment),
            AIUsage.created_at < _day_start(moment) + timedelta(days=1),
        )
    )
    return int(spent or 0) + open_reservations_micro(db, workspace_id=workspace_id, now=moment)


def background_allowed(
    db: Session,
    *,
    workspace_id: int | None,
    plan: str | None,
    ceiling_micro: int,
    now: datetime | None = None,
) -> BudgetCheck:
    """Pode reservar `ceiling_micro` para um pedido em segundo plano desta empresa (None: trabalho sem empresa, como a
    Rede Mira)? Precisa de: settings.ai_background_active (chave mestra e chave da API), orçamento do mês definido
    (budget_set), nível abaixo de soft_stop, nenhuma pausa de `trip` que valha para o segundo plano, a empresa sem pausa
    (workspaces.learning_paused_until) e, com empresa, gasto de hoje + reservas + `ceiling_micro` dentro do teto diário
    (daily_cap_micro). Uma empresa que não existe mais não gasta."""
    moment = _moment(now)
    blocked = _background_switch()
    found = level(db, now=moment)
    if blocked:
        return BudgetCheck(False, found, blocked)
    if not budget_set():
        return BudgetCheck(False, found, "no_budget")
    if tripped(moment, origin="background"):
        return BudgetCheck(False, found, "tripped")
    if found in ("soft_stop", "hard_stop"):
        return BudgetCheck(False, found, found)
    if workspace_id is None:
        return BudgetCheck(True, found)
    workspace = db.get(Workspace, workspace_id)
    if workspace is None:
        return BudgetCheck(False, found, "workspace_paused")
    paused = workspace.learning_paused_until
    if paused is not None and paused > moment:
        return BudgetCheck(False, found, "workspace_paused")
    cap = daily_cap_micro(plan, workspace.ai_background_daily_cap_micro_usd)
    if background_spent_today_micro(db, workspace_id, now=moment) + max(0, int(ceiling_micro)) > cap:
        return BudgetCheck(False, found, "daily_cap")
    return BudgetCheck(True, found)


def trip(minutes: int, *, reason: str, now: datetime | None = None, scope: str = "all") -> None:
    """Pausa as chamadas deste processo por `minutes` depois que um limite da própria Anthropic disparou (o motivo vai
    para o log, sem conteúdo). `scope` "all" (a chave principal: tudo pausa) ou "background" (a chave separada de
    segundo plano: só o segundo plano pausa; a conversa e a resposta a cliente seguem). Uma pausa mais longa que já
    vale não encurta."""
    if scope not in TRIP_SCOPES:
        raise ValueError(f"escopo de pausa inválido: {scope!r}")
    until = _moment(now) + timedelta(minutes=max(1, int(minutes)))
    with _lock:
        current = _tripped_until.get(scope)
        if current is None or until > current:
            _tripped_until[scope] = until
    logger.warning("ai budget tripped minutes=%s scope=%s reason=%s", minutes, scope, str(reason)[:60])


def tripped(now: datetime | None = None, *, origin: str | None = None) -> bool:
    """A pausa de `trip` ainda vale para esta origem? A pausa "all" vale para todas; a "background", só para
    origin "background" (sem origem: só a pausa "all")."""
    moment = _moment(now)
    with _lock:
        paused = dict(_tripped_until)
    scopes = ("all", "background") if origin == "background" else ("all",)
    return any(paused.get(scope) is not None and moment < paused[scope] for scope in scopes)


def reset_cache() -> None:
    """Esquece a soma do mês guardada em memória, o último aviso e as pausas de `trip` (para os testes)."""
    with _lock:
        _month_cache.clear()
        _warned_at.clear()
        _tripped_until.clear()
