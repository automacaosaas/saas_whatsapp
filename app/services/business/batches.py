"""Os lotes da Batch API: o que roda sem ninguém esperando, pela metade do preço (docs/MIRA_IA_EVOLUCAO.md, anexo A.6).

O banco guarda só metadados (ai_batches, ai_batch_items), nunca o texto do pedido ou da resposta. O ciclo, sempre
idempotente:
1. enqueue — o trabalho de um tipo (KIND_SPECS: sleep, rede_review, ...) reserva o teto de custo e grava um item
   "pending" com uma dedupe_key única. Rodar o trabalho de novo não cria outro. Só com a chave mestra de segundo plano
   e ai_budget.background_allowed (orçamento do mês, teto diário da empresa, pausa).
2. submit_pending — para cada item pendente do tipo, o KindHandler monta o pedido de novo a partir do banco
   (ai_router.request_kwargs → ai_router.batch_params), um lote por tipo, custom_id = id do item. ai_batches nasce
   "creating" (com commit ANTES de chamar a Anthropic) e vira "submitted" com o id da Anthropic (troca condicional: se
   a varredura já tinha soltado a linha, o lote que acabou de nascer é cancelado e apagado pelo ciclo, sem sair duas
   vezes). Se a Anthropic disse não (erro com status), o lote vira "create_failed" e os itens voltam a "pending"; a
   próxima tentativa espera mais a cada recusa (5 minutos, 10, 20... até 6 horas), e o limite de gasto de uma chave
   segura os lotes dela por 6 horas. Se a resposta se perdeu (queda de conexão, tempo esgotado), o lote fica
   "creating" e a varredura resolve (passo 6).
3. poll — a cada AI_BATCH_POLL_MINUTES: lote "ended" → resultados (em qualquer ordem, casados pelo custom_id) →
   apply_result de cada item, tudo numa transação que também marca o lote "applied" (a troca "ended" → "applied" é a
   trava: o mesmo lote nunca é aplicado duas vezes). Lote que passou de expires_at + 1 h sem terminar → "stuck",
   ERROR no log e os itens voltam como expirados.
4. apply_result — troca condicional "submitted" → final (repetir não duplica) e, na mesma transação, o uso de IA
   (ai_router.record_batch_usage, sempre a 50%). Saída validada com o mesmo modelo pydantic do caminho síncrono,
   frescor (KindHandler.is_fresh: senão "stale" e nada é aplicado) e KindHandler.apply, que só cria propostas (N2) ou
   linhas para a equipe (num SAVEPOINT: se quebrar, só aquele item vira "failed"). Recusa → "refused" e um reenvio no
   modelo de fallback (REFUSAL_FALLBACKS; o Haiku não tem). max_tokens, pause_turn ou saída inválida → "failed".
   invalid_request_error → "failed" e ERROR no log. api_error, overloaded_error, rate_limit_error, timeout_error,
   expired e canceled → nova tentativa (attempt + 1, dedupe_key com ":r<n>", até KindSpec.max_attempts; o cancelado
   pela própria Mira não volta). errored, expired e canceled não são cobrados: ai_usage com custo zero. Resultado de
   item descartado (o dono apagou algo) ou de empresa apagada: nada é aplicado, mas o custo é registrado (o dinheiro
   foi gasto).
5. delete_finished — lote resolvido → DELETE /v1/messages/batches/{id} (a Anthropic apaga entrada e saída, que
   ficariam até 29 dias). Lote aberto sem nenhum item esperando (empresa apagada, tudo descartado) → cancelar.
6. sweep_orphans — lote "creating" cuja resposta de criação se perdeu: procura na Anthropic um lote desconhecido com o
   mesmo número de pedidos, criado logo depois, e adota o mais perto no tempo (segue o ciclo normal: aplica e apaga).
   Sem par depois de CREATE_RESOLVE_AFTER: o lote não nasceu, e os itens voltam para a fila. Se, na chegada, nenhum
   resultado do lote adotado for nosso, ele era de outra ferramenta: a Mira o devolve (nunca registra o custo dele
   nem o apaga) e procura de novo o seu. Lote que não casa com um envio nosso nunca é tocado (a área de trabalho da
   chave principal pode ter lotes de outras ferramentas, como as avaliações).

Interruptor: sem settings.ai_background_active nada é enfileirado, enviado nem reenviado, e o poll cancela os lotes que
ainda estão rodando (o que não foi processado não é cobrado); o que já foi pago continua chegando e é registrado.
Orçamento do mês em soft_stop ou hard_stop: o poll também chama cancel_open. Item que nunca saiu em PENDING_MAX_AGE
expira (a reserva dele sai da conta). Os comandos de operação ficam em scripts/ai_background.py (status, cancel, drain).
Privacidade: forget_everywhere chama discard_pending; apagar a conta remove os itens da empresa (o resultado que chegar
depois só tem o custo registrado, sem empresa).
"""

import hashlib
import importlib
import json
import logging
import re
import uuid
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from decimal import ROUND_CEILING, Decimal
from time import monotonic
from typing import Any, Protocol

import anthropic
from pydantic import BaseModel, ValidationError
from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.account import Account
from app.models.ai_batch import OPEN_ITEM_STATUSES, AIBatch, AIBatchItem
from app.services.business import ai_budget, ai_router, pricing
from app.services.business.insert_once import insert_once
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

RETENTION = timedelta(days=90)  # ai_batches e ai_batch_items
ORPHAN_LOOKBACK = timedelta(hours=48)
STUCK_AFTER_EXPIRY = timedelta(hours=1)
BATCH_LIFETIME = timedelta(hours=24)  # o lote expira 24 h depois de criado (quando a Anthropic não diz a hora)
MAX_REQUESTS_PER_BATCH = 100_000  # limite da API
MAX_BATCH_BYTES = 200_000_000  # a API aceita 256 MB por lote: folga para o envelope do pedido
CUSTOM_ID_PATTERN = r"^[a-zA-Z0-9_-]{1,64}$"
MAX_DEDUPE_KEY = 120  # ai_batch_items.dedupe_key
MAX_SUBJECT_REF = 80  # ai_batch_items.subject_ref
# Erros que voltam numa nova tentativa (passageiros); os outros são falha definitiva.
RETRYABLE_ERRORS = frozenset({"api_error", "overloaded_error", "rate_limit_error", "timeout_error"})
INVALID_REQUEST = "invalid_request_error"
# Problema na conta ou na chave: não adianta repetir, e o ERROR no log chama a equipe.
ACCOUNT_ERRORS = frozenset({"authentication_error", "permission_error", "billing_error", "not_found_error"})
# Dentro de um lote não há fallback do servidor: a recusa volta uma vez, à mão, num destes modelos.
REFUSAL_FALLBACKS: dict[str, str] = {
    "claude-fable-5-1": "claude-opus-5",
    "claude-opus-5-5": "claude-opus-5",
    "claude-sonnet-5-5": "claude-sonnet-5",
}
# A resposta da criação se perdeu: até CREATE_GRACE ninguém mexe (a criação pode estar a caminho em outro processo);
# o lote perdido nasce até CREATE_MATCH_WINDOW depois da linha "creating"; sem par até CREATE_RESOLVE_AFTER, não nasceu.
CREATE_GRACE = timedelta(minutes=2)
CREATE_MATCH_WINDOW = timedelta(minutes=10)
CREATE_RESOLVE_AFTER = timedelta(minutes=15)
CLOCK_SKEW = timedelta(minutes=2)
SPEND_LIMIT_PAUSE_MINUTES = 30  # o limite de gasto da própria Anthropic disparou: pausa antes de insistir
# O limite de gasto de uma chave não volta em minutos (a Anthropic diz o dia em que volta): os lotes dessa chave
# esperam isto antes de tentar de novo (a linha "create_failed" é a memória, mesmo depois de reiniciar o servidor).
SPEND_LIMIT_BATCH_PAUSE = timedelta(hours=6)
SPEND_LIMIT_ERROR = "spend_limit"  # começo de ai_batches.error quando a criação bateu no limite de gasto da chave
# Criação recusada (erro com status): a próxima tentativa do mesmo tipo espera 5 minutos, depois 10, 20... até 6 horas
# (contando as recusas das últimas 24 horas).
CREATE_BACKOFF_BASE = timedelta(minutes=5)
CREATE_BACKOFF_MAX = timedelta(hours=6)
CREATE_FAILURE_WINDOW = timedelta(hours=24)
PENDING_MAX_AGE = timedelta(hours=36)  # item que não saiu nesse tempo expira (a noite seguinte lê tudo de novo)
CANCELED_PREFIX = "canceled:"  # ai_batches.error de um lote que a própria Mira cancelou (os itens não voltam)
DUPLICATE = f"{CANCELED_PREFIX}duplicate"  # a criação chegou depois de a linha ser solta: lote repetido, cancelado
ADOPTED = "adopted"  # ai_batches.error de um lote achado pela varredura (a resposta da criação tinha se perdido)
FOREIGN_PREFIX = "foreign:"  # a varredura adotou o lote de outra ferramenta: o id dele fica aqui para não voltar
CLIENT_TIMEOUT = anthropic.Timeout(60.0, connect=5.0)  # os pedidos da Batch API respondem na hora
CLIENT_RETRIES = 2
POLLABLE_STATUSES = ("submitted", "canceling", "ended")
STOP_LEVELS = ("soft_stop", "hard_stop")
# O módulo de cada tipo registra o KindHandler dele ao ser importado (handler_for importa quando falta).
HANDLER_MODULES: dict[str, str] = {
    "sleep": "app.services.business.learning",
    "rede_review": "app.services.business.rede",
}


@dataclass(frozen=True)
class KindSpec:
    """Como um tipo de trabalho roda em lote: a tarefa do ai_router, quantas tentativas no total e se é sem empresa."""

    kind: str
    task: str
    max_attempts: int = 3
    system_level: bool = False  # True: sem workspace_id (a análise da Rede Mira)


KIND_SPECS: dict[str, KindSpec] = {
    # O Sono da Mira não repete na mesma noite: a marca d'água não avança e a próxima noite lê de novo.
    "sleep": KindSpec("sleep", "sleep", max_attempts=1),
    "weekly_review": KindSpec("weekly_review", "weekly_review"),  # Fase 2
    "site_reread": KindSpec("site_reread", "site_read"),  # Fase 2
    "doc_recheck": KindSpec("doc_recheck", "doc_extract"),
    "rede_review": KindSpec("rede_review", "rede_review", max_attempts=1, system_level=True),
}


@dataclass(frozen=True)
class BuiltRequest:
    """O pedido de um item, montado na hora do envio (nunca guardado): os parâmetros de ai_router.request_kwargs, a
    versão do que foi lido (conferida quando a resposta chega) e as versões do prompt e do roteiro (vão para ai_usage)."""

    kwargs: dict[str, Any]
    estimated_prompt_tokens: int
    input_version: str | None = None
    prompt_version: str | None = None
    playbook_version: str | None = None


@dataclass(frozen=True)
class ItemResult:
    """O resultado de um item, já classificado pelo ciclo, para o KindHandler aplicar."""

    result_type: str  # succeeded, errored, expired, canceled
    stop_reason: str | None = None
    message: Any | None = None  # a mensagem da API (succeeded)
    parsed: BaseModel | None = None  # a saída já validada (None quando inválida, cortada ou recusada)
    error_type: str | None = None


class KindHandler(Protocol):
    """O que cada tipo (learning.py para "sleep", rede.py para "rede_review"...) entrega ao ciclo. Registrado uma vez,
    na importação do módulo do tipo, com register_handler."""

    kind: str
    output_model: type[BaseModel]

    def build(self, db: Session, item: AIBatchItem) -> BuiltRequest | None:
        """Monta o pedido de novo, do banco de agora. None: não há mais o que mandar (o item vira "discarded"). Use
        `item.model`: numa recusa, o reenvio vai no modelo de fallback (o ciclo força `model = item.model` de todo
        jeito, porque a reserva de custo foi feita para ele). Roda num SAVEPOINT: se levantar, o item vira "failed"."""
        ...

    def is_fresh(self, db: Session, item: AIBatchItem) -> bool:
        """O que o pedido leu ainda vale (input_version igual à de agora e a empresa ainda existe)?"""
        ...

    def apply(self, db: Session, item: AIBatchItem, result: ItemResult) -> None:
        """Aplica um resultado fresco e válido: só propostas (N2) ou linhas para a equipe. Nunca faz commit. Roda num
        SAVEPOINT: se levantar, o que ele gravou é desfeito e o item vira "failed" (error_type "apply_error")."""
        ...

    def finished(self, db: Session, item: AIBatchItem) -> None:
        """Avisa o tipo quando o item terminou sem nada a aplicar (stale, discarded, refused, failed, expired...). Não
        é chamado quando o ciclo reenviou o pedido (nova tentativa ou fallback): o item novo tem o mesmo subject_ref."""
        ...

    # Opcional: `can_requeue(db, *, ceiling_micro, now) -> bool`. Quando existe, o ciclo pergunta antes de criar a nova
    # tentativa ou o fallback de uma recusa (que pode custar mais por token): False e o item termina como está. A Rede
    # Mira usa para não passar do teto da semana (MIRA_NETWORK_MAX_COST_USD_PER_WEEK).


@dataclass(frozen=True)
class PollReport:
    batches_checked: int = 0
    batches_ended: int = 0
    items_applied: int = 0
    items_stale: int = 0
    items_retried: int = 0
    batches_deleted: int = 0
    orphans_removed: int = 0  # lotes perdidos (resposta da criação perdida) que a varredura adotou
    batches_submitted: int = 0
    batches_canceled: int = 0
    items_failed: int = 0  # refused, failed, errored, expired e canceled sem nova tentativa
    batches_stuck: int = 0


_HANDLERS: dict[str, KindHandler] = {}


def register_handler(handler: KindHandler) -> None:
    """Registra o KindHandler de um tipo de KIND_SPECS (ValueError para tipo desconhecido). Registrar de novo troca."""
    kind = getattr(handler, "kind", None)
    if kind not in KIND_SPECS:
        raise ValueError(f"tipo de lote desconhecido: {kind!r}")
    _HANDLERS[kind] = handler


def handler_for(kind: str) -> KindHandler:
    """O KindHandler registrado do tipo (LookupError se ninguém registrou). Importa o módulo do tipo quando ele ainda
    não foi carregado (o agendador pode chegar aqui antes de qualquer rota importar learning.py ou rede.py)."""
    handler = _HANDLERS.get(kind)
    if handler is None and kind in HANDLER_MODULES:
        importlib.import_module(HANDLER_MODULES[kind])
        handler = _HANDLERS.get(kind)
    if handler is None:
        raise LookupError(f"nenhum KindHandler registrado para o tipo de lote {kind!r}")
    return handler


def _api_key(slot: str) -> str:
    if not settings.anthropic_api_key:
        return ""  # sem a chave principal, nenhuma IA (nem a de segundo plano)
    if slot == "background":
        return settings.anthropic_background_api_key
    return settings.anthropic_api_key


def make_client(slot: str | None = None) -> anthropic.Anthropic:
    """O cliente da Anthropic dos lotes: settings.background_api_key (a chave da área de trabalho de segundo plano, ou a
    principal), com tempo de espera curto (os pedidos da Batch API respondem na hora). `slot` ("main" ou "background")
    escolhe a chave de um lote já criado: o lote só é visto pela área de trabalho que o criou. RuntimeError sem a chave.
    Os testes trocam esta função (ou passam `client=`) por um cliente falso; nunca chamar a API de verdade nos testes."""
    key = _api_key(slot or settings.background_key_slot)
    if not key:
        raise RuntimeError("os lotes precisam da chave da Anthropic (ANTHROPIC_API_KEY)")
    return anthropic.Anthropic(api_key=key, timeout=CLIENT_TIMEOUT, max_retries=CLIENT_RETRIES)


_CUSTOM_ID = re.compile(CUSTOM_ID_PATTERN)


def custom_id_for(item: AIBatchItem) -> str:
    """O custom_id do item na Anthropic: o próprio id (uuid4, opaco, casa com CUSTOM_ID_PATTERN)."""
    if not isinstance(item.id, str) or not _CUSTOM_ID.fullmatch(item.id):
        raise ValueError("o id do item não serve de custom_id")
    return item.id


def estimate_ceiling_micro_usd(
    model: str, *, input_tokens: int, max_tokens: int, cache_write_1h_tokens: int = 0
) -> int:
    """O teto de custo de um item, no preço de lote (pricing.cost_micro_usd(batch=True)): a entrada sem cache
    (`input_tokens`) + o teto de saída + a gravação de 1 hora das camadas comuns (`cache_write_1h_tokens`, à parte da
    entrada). É o que enqueue reserva. O degrau de 100 mil tokens do Haiku entra sozinho. ValueError para número
    negativo ou modelo sem preço (sem preço não há como reservar)."""
    if min(input_tokens, max_tokens, cache_write_1h_tokens) < 0:
        raise ValueError("tokens não podem ser negativos")
    usage = pricing.TokenUsage(input=input_tokens, output=max_tokens, cache_write_1h=cache_write_1h_tokens)
    cost = pricing.cost_micro_usd(model, usage, batch=True)
    if cost is None:
        raise ValueError(f"modelo sem preço na tabela: {model!r}")
    return cost


def _spec(kind: str) -> KindSpec:
    spec = KIND_SPECS.get(kind)
    if spec is None:
        raise ValueError(f"tipo de lote desconhecido: {kind!r}")
    return spec


def _by_dedupe_key(db: Session, dedupe_key: str) -> AIBatchItem | None:
    return db.scalar(select(AIBatchItem).where(AIBatchItem.dedupe_key == dedupe_key))


def enqueue(
    db: Session,
    *,
    kind: str,
    workspace_id: int | None,
    plan: str | None,
    route: ai_router.Route,
    dedupe_key: str,
    subject_ref: str | None,
    ceiling_micro_usd: int,
    attempt: int = 0,
    now: datetime | None = None,
) -> AIBatchItem | None:
    """Grava o item "pending" (id uuid4, tarefa, modelo e esforço da `route`, reserva = `ceiling_micro_usd`) com
    insert_once na dedupe_key. Devolve o item que já existia quando a chave se repete (em qualquer status: quem chama
    confere `item.status`) e None sem gravar quando a chave mestra está desligada ou ai_budget.background_allowed recusa
    (o motivo vai para o log). ValueError para tipo desconhecido, empresa onde não cabe (só "rede_review" roda sem),
    tarefa diferente da do tipo, reserva negativa ou chave longa demais. Sem commit."""
    spec = _spec(kind)
    if spec.system_level != (workspace_id is None):
        raise ValueError(f"o tipo {kind!r} {'roda sem' if spec.system_level else 'precisa de'} empresa")
    if route.task != spec.task:
        raise ValueError(f"o tipo {kind!r} usa a tarefa {spec.task!r}, não {route.task!r}")
    if not isinstance(ceiling_micro_usd, int) or isinstance(ceiling_micro_usd, bool) or ceiling_micro_usd < 0:
        raise ValueError("a reserva de custo precisa ser um inteiro >= 0 (micro-dólares)")
    if not dedupe_key or len(dedupe_key) > MAX_DEDUPE_KEY:
        raise ValueError(f"dedupe_key vazia ou com mais de {MAX_DEDUPE_KEY} caracteres")
    if subject_ref is not None and len(subject_ref) > MAX_SUBJECT_REF:
        raise ValueError(f"subject_ref com mais de {MAX_SUBJECT_REF} caracteres")
    if attempt < 0:
        raise ValueError("attempt precisa ser >= 0")
    existing = _by_dedupe_key(db, dedupe_key)
    if existing is not None:
        return existing
    moment = now or now_utc()
    if not settings.ai_background_active:
        logger.info("batch item not queued kind=%s workspace_id=%s reason=kill_switch", kind, workspace_id)
        return None
    check = ai_budget.background_allowed(
        db, workspace_id=workspace_id, plan=plan, ceiling_micro=ceiling_micro_usd, now=moment
    )
    if not check.allowed:
        logger.info(
            "batch item not queued kind=%s workspace_id=%s reason=%s level=%s",
            kind,
            workspace_id,
            check.reason,
            check.level,
        )
        return None
    insert_once(
        db,
        AIBatchItem,
        {
            "id": str(uuid.uuid4()),
            "batch_id": None,
            "workspace_id": workspace_id,
            "kind": kind,
            "task": route.task,
            "model": route.model[:60],
            "effort": route.effort[:10] if route.effort else None,
            "subject_ref": subject_ref,
            "dedupe_key": dedupe_key,
            "attempt": attempt,
            "status": "pending",
            "reserved_micro_usd": ceiling_micro_usd,
            "cost_micro_usd": 0,
            "created_at": moment,
            "updated_at": moment,
        },
        ["dedupe_key"],
    )
    return _by_dedupe_key(db, dedupe_key)


# ---------- transações e SAVEPOINT ----------

def _begin_real_transaction(db: Session) -> None:
    # No SQLite, o SAVEPOINT só fica dentro da transação de quem chama se ela já começou de verdade (como em actions).
    if db.get_bind().dialect.name != "sqlite":
        return
    connection = db.connection()
    if not connection.connection.driver_connection.in_transaction:
        connection.exec_driver_sql("BEGIN")


@contextmanager
def _isolated(db: Session) -> Iterator[None]:
    """O código de outro módulo (KindHandler) roda num SAVEPOINT: se quebrar, só o que ele gravou é desfeito."""
    _begin_real_transaction(db)
    nested = db.begin_nested()
    try:
        yield
        db.flush()
    except BaseException:
        if nested.is_active:
            nested.rollback()
        raise
    if nested.is_active:
        nested.commit()


def _notify_finished(db: Session, handler: KindHandler | None, item: AIBatchItem) -> None:
    if handler is None:
        return
    try:
        with _isolated(db):
            handler.finished(db, item)
    except Exception:
        logger.exception("batch handler finished failed kind=%s item_id=%s", item.kind, item.id)


# ---------- leitura tolerante (objetos do SDK, dicionários dos testes) ----------

def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _aware(value: Any) -> datetime | None:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if not isinstance(value, datetime):
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _short(value: Any, limit: int) -> str | None:
    return value[:limit] if isinstance(value, str) and value else None


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _request_sha(params: dict[str, Any], betas: Iterable[str]) -> str:
    return hashlib.sha256(_canonical({"params": params, "betas": sorted(betas)}).encode("utf-8")).hexdigest()


def _error_type(result: Any) -> str:
    """O tipo do erro de um resultado "errored": {"type": "error", "error": {"type": "invalid_request_error"}}."""
    error = _get(result, "error")
    for candidate in (_get(_get(error, "error"), "type"), _get(error, "type")):
        if isinstance(candidate, str) and candidate and candidate != "error":
            return candidate[:40]
    return "unknown_error"


def _last_text(message: Any) -> str:
    # Com o conselheiro, o conteúdo vem thinking, server_tool_use, advisor_tool_result e text: vale o último texto.
    texts = [_get(block, "text") for block in _get(message, "content") or [] if _get(block, "type") == "text"]
    return str(texts[-1] or "") if texts else ""


def _request_total(remote: Any) -> int:
    counts = _get(remote, "request_counts")
    return sum(
        value
        for name in ("processing", "succeeded", "errored", "canceled", "expired")
        if isinstance(value := _get(counts, name, 0), int)
    )


def _spend_limit(exc: anthropic.APIStatusError) -> bool:
    """O limite de gasto da própria Anthropic: 429 enforced_spend_limit_reached ou 400 "... usage limits"."""
    if isinstance(exc, anthropic.EnforcedSpendLimitReachedError):
        return True
    return isinstance(exc, anthropic.BadRequestError) and "usage limits" in str(exc).lower()


def _trip_for_spend_limit(slot: str, now: datetime) -> None:
    """O limite de gasto de uma chave disparou. A chave separada de segundo plano ("background") pausa só o segundo
    plano: a conversa e a resposta a cliente usam a principal, que está boa. A principal pausa tudo."""
    scope = "background" if slot == "background" else "all"
    try:
        ai_budget.trip(SPEND_LIMIT_PAUSE_MINUTES, reason="anthropic_spend_limit", now=now, scope=scope)
    except Exception:
        logger.exception("ai budget trip failed reason=anthropic_spend_limit")


class _Clients:
    """Um cliente por chave ("main" ou "background"), criado só quando preciso; o cliente passado (testes) vale para
    todos os lotes."""

    def __init__(self, given: Any | None) -> None:
        self.given = given
        self.made: dict[str, Any] = {}

    def get(self, slot: str | None) -> Any:
        if self.given is not None:
            return self.given
        key = slot or settings.background_key_slot
        if key not in self.made:
            self.made[key] = make_client(key)
        return self.made[key]


def _batches_api(client: Any) -> Any:
    return client.beta.messages.batches


def _without_retries(client: Any) -> Any:
    # Criar o lote não se repete sozinho: uma repetição depois de um tempo esgotado poderia criar dois lotes.
    with_options = getattr(client, "with_options", None)
    return with_options(max_retries=0) if callable(with_options) else client


# ---------- envio ----------

@dataclass(frozen=True)
class _Prepared:
    params: dict[str, Any]
    betas: tuple[str, ...]


def _finish_unsent(
    db: Session, handler: KindHandler | None, item: AIBatchItem, status: str, error_type: str | None, now: datetime
) -> None:
    item.status = status
    item.error_type = error_type
    item.batch_id = None
    item.finished_at = now
    item.updated_at = now
    db.flush()
    _notify_finished(db, handler, item)


def _prepare(db: Session, handler: KindHandler, item: AIBatchItem, now: datetime) -> _Prepared | None:
    """O pedido do item, montado agora. None: o item terminou aqui (discarded ou failed) e não vai no lote."""
    try:
        with _isolated(db):
            built = handler.build(db, item)
    except Exception:
        logger.exception("batch item build failed kind=%s item_id=%s", item.kind, item.id)
        _finish_unsent(db, handler, item, "failed", "build_error", now)
        return None
    if built is None:
        _finish_unsent(db, handler, item, "discarded", None, now)
        return None
    kwargs = {**built.kwargs, "model": item.model}
    try:
        prepared = ai_router.batch_params(kwargs, estimated_prompt_tokens=built.estimated_prompt_tokens)
    except ValueError:
        logger.error("batch item cannot go in a batch kind=%s item_id=%s model=%s", item.kind, item.id, item.model)
        _finish_unsent(db, handler, item, "failed", "invalid_params", now)
        return None
    betas = tuple(sorted(set(prepared.betas)))
    item.request_sha = _request_sha(prepared.params, betas)
    item.input_version = _short(built.input_version, 64)
    item.prompt_version = _short(built.prompt_version, 40)
    item.playbook_version = _short(built.playbook_version, 40)
    item.updated_at = now
    return _Prepared(prepared.params, betas)


def _release(db: Session, batch: AIBatch, *, error: str, now: datetime) -> bool:
    """O lote não nasceu na Anthropic: "create_failed" e os itens dele voltam para a fila. Troca condicional (só uma
    linha "creating" sem id da Anthropic): quem chega depois não solta de novo. Devolve se soltou."""
    released = db.execute(
        update(AIBatch)
        .where(AIBatch.id == batch.id, AIBatch.status == "creating", AIBatch.anthropic_batch_id.is_(None))
        .values(status="create_failed", error=error[:200], updated_at=now)
        .execution_options(synchronize_session="fetch")
    )
    if released.rowcount != 1:
        return False
    db.execute(
        update(AIBatchItem)
        .where(AIBatchItem.batch_id == batch.id, AIBatchItem.status == "pending")
        .values(batch_id=None, updated_at=now)
        .execution_options(synchronize_session="fetch")
    )
    return True


_STATUS_ERROR = re.compile(r"^\d{3}:")  # "500:InternalServerError": a Anthropic respondeu e disse não


@dataclass(frozen=True)
class CreatePause:
    """Por que um tipo não cria lote agora: "spend_limit" (a chave bateu no limite de gasto) ou "backoff" (recusas
    recentes), e até quando."""

    reason: str
    until: datetime


def creation_paused(db: Session, *, kind: str | None, slot: str, now: datetime | None = None) -> CreatePause | None:
    """A criação de lotes da chave `slot` (e do tipo `kind`) espera agora? Lê só as linhas "create_failed" das últimas
    24 horas (a memória sobrevive a reiniciar o servidor): o limite de gasto da chave segura SPEND_LIMIT_BATCH_PAUSE; as
    recusas do tipo seguram CREATE_BACKOFF_BASE × 2^(n-1), até CREATE_BACKOFF_MAX. A resposta perdida ("lost:") não
    conta: talvez nem tenha chegado à Anthropic. `kind` None: só o limite de gasto (para o status)."""
    moment = now or now_utc()
    rows = db.execute(
        select(AIBatch.kind, AIBatch.error, AIBatch.updated_at).where(
            AIBatch.status == "create_failed",
            AIBatch.api_key_slot == slot,
            AIBatch.updated_at >= moment - CREATE_FAILURE_WINDOW,
        )
    ).all()
    limited = [row.updated_at for row in rows if (row.error or "").startswith(SPEND_LIMIT_ERROR)]
    if limited and moment < max(limited) + SPEND_LIMIT_BATCH_PAUSE:
        return CreatePause("spend_limit", max(limited) + SPEND_LIMIT_BATCH_PAUSE)
    refused = [row.updated_at for row in rows if row.kind == kind and _STATUS_ERROR.match(row.error or "")]
    if refused:
        wait = min(CREATE_BACKOFF_BASE * 2 ** (len(refused) - 1), CREATE_BACKOFF_MAX)
        if moment < max(refused) + wait:
            return CreatePause("backoff", max(refused) + wait)
    return None


def _later(moment: datetime, started: float) -> datetime:
    """O `moment` de quem chamou mais o tempo que já passou aqui dentro: montar 500 pedidos leva tempo, e a varredura
    mede a idade da linha "creating" pelo created_at."""
    return moment + timedelta(seconds=max(0.0, monotonic() - started))


def submit_pending(db: Session, *, kind: str, client: Any | None = None, now: datetime | None = None) -> AIBatch | None:
    """Envia num lote só os itens "pending" do tipo (até MAX_REQUESTS_PER_BATCH e ~200 MB), cada um montado agora pelo
    KindHandler.build e passado por ai_router.batch_params (o modelo é sempre o do item). Grava ai_batches ("creating",
    commit, cria na Anthropic, "submitted" com anthropic_batch_id, expires_at e api_key_slot = settings.background_key_
    slot) e muda os itens para "submitted" com request_sha, input_version e as versões. Faz commit (a criação na
    Anthropic não se desfaz). Devolve o lote, inclusive "create_failed" (a Anthropic recusou: os itens voltaram a
    "pending") ou "creating" (a resposta se perdeu: sweep_orphans resolve). Nada pendente, chave mestra desligada,
    orçamento parado ou a criação esperando (creation_paused: recusas recentes, limite de gasto da chave): None."""
    spec = _spec(kind)
    started = monotonic()
    moment = now or now_utc()
    if not settings.ai_background_active:
        logger.debug("batch submit skipped kind=%s reason=kill_switch", kind)
        return None
    gate = ai_budget.check(db, task=spec.task, plan=None, origin="background", now=moment)
    if not gate.allowed:
        logger.info("batch submit paused kind=%s reason=%s level=%s", kind, gate.reason, gate.level)
        return None
    slot = settings.background_key_slot
    paused = creation_paused(db, kind=kind, slot=slot, now=moment)
    if paused is not None:
        logger.info("batch submit waiting kind=%s slot=%s reason=%s until=%s", kind, slot, paused.reason,
                    paused.until.isoformat())
        return None
    candidates = list(
        db.scalars(
            select(AIBatchItem.id)
            .where(AIBatchItem.kind == kind, AIBatchItem.status == "pending", AIBatchItem.batch_id.is_(None))
            .order_by(AIBatchItem.created_at, AIBatchItem.id)
            .limit(MAX_REQUESTS_PER_BATCH)
        )
    )
    if not candidates:
        return None
    handler = handler_for(kind)
    api = client if client is not None else make_client()
    batch_id = str(uuid.uuid4())
    db.add(AIBatch(id=batch_id, kind=kind, status="creating", api_key_slot=slot,
                   created_at=_later(moment, started), updated_at=moment))
    db.flush()
    # Os itens ficam presos a este lote antes de qualquer chamada: outro envio ao mesmo tempo não pega os mesmos.
    db.execute(
        update(AIBatchItem)
        .where(AIBatchItem.id.in_(candidates), AIBatchItem.status == "pending", AIBatchItem.batch_id.is_(None))
        .values(batch_id=batch_id, updated_at=moment)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    batch = db.get(AIBatch, batch_id)
    items = list(
        db.scalars(
            select(AIBatchItem)
            .where(AIBatchItem.batch_id == batch_id, AIBatchItem.status == "pending")
            .order_by(AIBatchItem.created_at, AIBatchItem.id)
        )
    )
    requests: list[dict[str, Any]] = []
    betas: set[str] = set()
    reserved = size = 0
    full = False
    for item in items:
        if full:
            item.batch_id = None  # fica para o próximo lote
            continue
        prepared = _prepare(db, handler, item, moment)
        if prepared is None:
            continue
        entry = {"custom_id": custom_id_for(item), "params": prepared.params}
        entry_size = len(_canonical(entry).encode("utf-8"))
        if requests and size + entry_size > MAX_BATCH_BYTES:
            full = True
            item.batch_id = None
            continue
        size += entry_size
        requests.append(entry)
        betas.update(prepared.betas)
        reserved += item.reserved_micro_usd
    if not requests:
        db.delete(batch)
        db.commit()
        return None
    batch.request_count = len(requests)
    batch.betas = ",".join(sorted(betas))[:200] or None
    batch.reserved_micro_usd = reserved
    batch.created_at = _later(moment, started)  # a hora da criação de verdade: a varredura casa e mede por ela
    batch.updated_at = moment
    db.commit()  # a linha "creating" diz exatamente o que vai sair (a varredura casa por esse número)
    try:
        created = _batches_api(_without_retries(api)).create(
            requests=requests, **({"betas": sorted(betas)} if betas else {})
        )
    except anthropic.APIStatusError as exc:
        # A Anthropic respondeu com erro: o lote não nasceu.
        limited = _spend_limit(exc)
        if limited:
            _trip_for_spend_limit(slot, moment)
        error = f"{SPEND_LIMIT_ERROR}:{exc.status_code}" if limited else f"{exc.status_code}:{type(exc).__name__}"
        _release(db, batch, error=error, now=moment)
        db.commit()
        failures = db.scalar(
            select(func.count(AIBatch.id)).where(
                AIBatch.kind == kind, AIBatch.status == "create_failed", AIBatch.api_key_slot == slot,
                AIBatch.updated_at >= moment - CREATE_FAILURE_WINDOW,
            )
        )
        logger.error(
            "batch create failed kind=%s batch_id=%s slot=%s status=%s error=%s failures_24h=%s",
            kind, batch_id, slot, exc.status_code, type(exc).__name__, failures,
        )
        return batch
    except Exception as exc:  # resposta perdida (conexão, tempo, leitura): talvez tenha nascido
        batch.error = type(exc).__name__[:200]
        batch.updated_at = moment
        db.commit()
        logger.warning(
            "batch create outcome unknown kind=%s batch_id=%s error=%s (sweep_orphans resolves)",
            kind, batch_id, batch.error,
        )
        return batch
    remote_id = str(_get(created, "id"))
    expires = _aware(_get(created, "expires_at")) or moment + BATCH_LIFETIME
    won = db.execute(
        update(AIBatch)
        .where(AIBatch.id == batch_id, AIBatch.status == "creating", AIBatch.anthropic_batch_id.is_(None))
        .values(anthropic_batch_id=remote_id, status="submitted", submitted_at=moment, expires_at=expires, error=None,
                updated_at=moment)
        .execution_options(synchronize_session="fetch")
    )
    if won.rowcount != 1:
        db.rollback()
        return _created_too_late(db, api, batch_id, remote_id, expires, moment)
    db.execute(
        update(AIBatchItem)
        .where(AIBatchItem.batch_id == batch_id, AIBatchItem.status == "pending")
        .values(status="submitted", submitted_at=moment, updated_at=moment)
        .execution_options(synchronize_session="fetch")
    )
    db.commit()
    logger.info(
        "batch submitted kind=%s batch_id=%s anthropic_id=%s requests=%s reserved_micro_usd=%s",
        kind, batch_id, batch.anthropic_batch_id, batch.request_count, reserved,
    )
    return batch


def _created_too_late(
    db: Session, api: Any, batch_id: str, remote_id: str, expires: datetime, now: datetime
) -> AIBatch | None:
    """A criação respondeu depois de a varredura mexer na linha. Se ela adotou este mesmo lote, tudo certo. Se soltou a
    linha (os itens já voltaram para a fila e podem estar noutro lote), este lote é repetido: fica preso à linha como
    "canceling", é cancelado na Anthropic (o que não rodou não é cobrado) e o poll registra o que custou e o apaga."""
    row = db.get(AIBatch, batch_id)
    if row is None or row.anthropic_batch_id == remote_id:
        return row
    attached = db.execute(
        update(AIBatch)
        .where(AIBatch.id == batch_id, AIBatch.status == "create_failed", AIBatch.anthropic_batch_id.is_(None))
        .values(anthropic_batch_id=remote_id, status="canceling", error=DUPLICATE, submitted_at=now,
                expires_at=expires, updated_at=now)
        .execution_options(synchronize_session="fetch")
    )
    db.commit()
    logger.error(
        "batch created after its row was released; canceling the duplicate batch_id=%s anthropic_id=%s tracked=%s",
        batch_id, remote_id, attached.rowcount == 1,
    )
    try:
        _batches_api(api).cancel(remote_id)
    except anthropic.APIError:
        logger.warning("batch cancel of the duplicate failed batch_id=%s anthropic_id=%s", batch_id, remote_id)
    db.refresh(row)
    return row


# ---------- resultados ----------

@dataclass(frozen=True)
class _Applied:
    status: str | None  # o status novo do item; None: nada mudou (item desconhecido, repetido ou descartado)
    retried: bool = False


def _finish(
    db: Session,
    batch: AIBatch,
    item: AIBatchItem,
    status: str,
    *,
    stop_reason: str | None,
    error_type: str | None,
    now: datetime,
) -> bool:
    """A troca condicional "submitted" → final: só quem troca segue (o mesmo resultado duas vezes não duplica)."""
    result = db.execute(
        update(AIBatchItem)
        .where(AIBatchItem.id == item.id, AIBatchItem.status == "submitted", AIBatchItem.batch_id == batch.id)
        .values(
            status=status,
            stop_reason=_short(stop_reason, 30),
            error_type=_short(error_type, 40),
            finished_at=now,
            updated_at=now,
        )
        .execution_options(synchronize_session="fetch")
    )
    return result.rowcount == 1


def _record_usage(
    db: Session,
    *,
    workspace_id: int | None,
    task: str,
    model: str,
    effort: str | None,
    message: Any | None,
    outcome: str,
    prompt_version: str | None = None,
    playbook_version: str | None = None,
) -> int:
    cost = ai_router.record_batch_usage(
        db,
        workspace_id=workspace_id,
        task=task,
        model_requested=model,
        effort=effort,
        message=message,
        outcome=outcome,
        prompt_version=prompt_version,
        playbook_version=playbook_version,
        latency_ms=None,  # o tempo do lote não é o de uma chamada: fica fora das medidas de tempo de resposta
    )
    return int(cost or 0)


def _item_usage(db: Session, item: AIBatchItem, message: Any | None, outcome: str, workspace_id: int | None) -> int:
    return _record_usage(
        db,
        workspace_id=workspace_id,
        task=item.task,
        model=item.model,
        effort=item.effort,
        message=message,
        outcome=outcome,
        prompt_version=item.prompt_version,
        playbook_version=item.playbook_version,
    )


def _handler_or_none(kind: str) -> KindHandler | None:
    try:
        return handler_for(kind)
    except LookupError:
        logger.error("batch kind has no handler kind=%s", kind)
        return None


def _plan_of(db: Session, workspace_id: int | None) -> str | None:
    if workspace_id is None:
        return None
    return db.scalar(select(Account.plan).where(Account.workspace_id == workspace_id).limit(1))


_RETRY_SUFFIX = re.compile(r":r\d+$")


def _root_key(item: AIBatchItem) -> str:
    return _RETRY_SUFFIX.sub("", item.dedupe_key)


def _scaled_ceiling(reserved: int, old_model: str, new_model: str) -> int:
    """A reserva no modelo novo (o fallback pode custar mais por token)."""
    old, new = pricing.PRICES.get(old_model), pricing.PRICES.get(new_model)
    if old_model == new_model or old is None or new is None or not reserved:
        return reserved
    ratio = max(new.input / old.input, new.output / old.output, Decimal(1))
    return int((Decimal(reserved) * ratio).to_integral_value(rounding=ROUND_CEILING))


def _requeue(
    db: Session, item: AIBatchItem, *, model: str, dedupe_key: str, attempt: int, now: datetime
) -> AIBatchItem | None:
    """Um item novo para o mesmo trabalho (mesmo subject_ref). Passa por enqueue: sem chave mestra, fora do orçamento
    ou acima do teto diário, não volta."""
    if len(dedupe_key) > MAX_DEDUPE_KEY or _by_dedupe_key(db, dedupe_key) is not None:
        return None
    plan = _plan_of(db, item.workspace_id)
    try:
        base = ai_router.route(item.task, plan=plan)
    except ValueError:
        logger.error("batch item cannot be requeued kind=%s item_id=%s reason=route", item.kind, item.id)
        return None
    db.flush()  # o item que terminou libera a reserva dele antes da conta do teto diário
    ceiling = _scaled_ceiling(item.reserved_micro_usd, item.model, model)
    guard = getattr(_HANDLERS.get(item.kind), "can_requeue", None)
    if callable(guard):
        try:
            allowed = guard(db, ceiling_micro=ceiling, now=now)
        except Exception:
            logger.exception("batch requeue guard failed kind=%s item_id=%s", item.kind, item.id)
            allowed = False
        if not allowed:
            logger.info("batch item not requeued kind=%s item_id=%s reason=kind_cap", item.kind, item.id)
            return None
    new = enqueue(
        db,
        kind=item.kind,
        workspace_id=item.workspace_id,
        plan=plan,
        route=replace(base, model=model, effort=item.effort or base.effort),
        dedupe_key=dedupe_key,
        subject_ref=item.subject_ref,
        ceiling_micro_usd=ceiling,
        attempt=attempt,
        now=now,
    )
    if new is not None and new.status == "pending" and new.attempt == attempt:
        logger.info(
            "batch item requeued kind=%s item_id=%s new_item_id=%s attempt=%s model=%s",
            item.kind, item.id, new.id, attempt, model,
        )
        return new
    return None


def _requeue_retry(db: Session, item: AIBatchItem, now: datetime) -> AIBatchItem | None:
    spec = KIND_SPECS.get(item.kind)
    attempt = item.attempt + 1
    if spec is None or attempt >= spec.max_attempts:
        return None
    return _requeue(db, item, model=item.model, dedupe_key=f"{_root_key(item)}:r{attempt}", attempt=attempt, now=now)


def _requeue_fallback(db: Session, item: AIBatchItem, now: datetime) -> AIBatchItem | None:
    fallback = REFUSAL_FALLBACKS.get(item.model)
    if fallback is None:
        return None
    return _requeue(db, item, model=fallback, dedupe_key=f"{_root_key(item)}:fb", attempt=item.attempt + 1, now=now)


def _count_unapplied(db: Session, batch: AIBatch, item: AIBatchItem | None, message: Any) -> None:
    """Resultado que ninguém vai aplicar (empresa apagada, item de outro lote): só o custo, que foi gasto."""
    if item is not None:
        cost = _item_usage(db, item, message, "discarded", item.workspace_id)
    else:
        spec = KIND_SPECS.get(batch.kind)
        model = _get(message, "model")
        cost = _record_usage(
            db,
            workspace_id=None,
            task=spec.task if spec else batch.kind,
            model=model if isinstance(model, str) and model else "unknown",
            effort=None,
            message=message,
            outcome="discarded",
        )
    batch.cost_micro_usd = (batch.cost_micro_usd or 0) + cost


def _count_discarded(db: Session, batch: AIBatch, item: AIBatchItem, message: Any, now: datetime) -> None:
    """O dono apagou algo com o pedido no lote: nada é aplicado, o custo é registrado uma vez só (a marca é o
    stop_reason, que o item descartado não tinha)."""
    marked = db.execute(
        update(AIBatchItem)
        .where(AIBatchItem.id == item.id, AIBatchItem.status == "discarded", AIBatchItem.stop_reason.is_(None))
        .values(stop_reason=_short(_get(message, "stop_reason"), 30) or "unknown", updated_at=now)
        .execution_options(synchronize_session="fetch")
    )
    if marked.rowcount != 1:
        return
    cost = _item_usage(db, item, message, "discarded", item.workspace_id)
    item.cost_micro_usd = cost
    batch.cost_micro_usd = (batch.cost_micro_usd or 0) + cost


def _apply_message(db: Session, batch: AIBatch, item: AIBatchItem, message: Any, now: datetime) -> _Applied:
    stop = _get(message, "stop_reason")
    handler = _handler_or_none(item.kind)
    parsed: BaseModel | None = None
    error_type: str | None = None
    outcome = "ok"
    if stop == "refusal":
        status, outcome = "refused", "refusal"
    elif stop == "max_tokens":
        status, outcome = "failed", "truncated"  # teto atingido: falha, e não se repete com o mesmo teto
        logger.warning("batch result truncated kind=%s item_id=%s", item.kind, item.id)
    elif stop == "pause_turn":
        status, outcome, error_type = "failed", "paused", "pause_turn"
        logger.warning("batch result paused kind=%s item_id=%s", item.kind, item.id)
    elif handler is None:
        status, error_type = "failed", "no_handler"
    else:
        try:
            parsed = handler.output_model.model_validate_json(_last_text(message))
        except ValidationError:
            status, outcome, error_type = "failed", "invalid", "invalid_output"
            logger.error("batch result invalid output kind=%s item_id=%s", item.kind, item.id)
        else:
            try:
                fresh = handler.is_fresh(db, item)
            except Exception:
                logger.exception("batch freshness check failed kind=%s item_id=%s", item.kind, item.id)
                status, error_type = "failed", "apply_error"
            else:
                status, outcome = ("applied", "ok") if fresh else ("stale", "stale")
    if not _finish(db, batch, item, status, stop_reason=stop, error_type=error_type, now=now):
        return _Applied(None)
    cost = _item_usage(db, item, message, outcome, item.workspace_id)
    item.cost_micro_usd = cost
    batch.cost_micro_usd = (batch.cost_micro_usd or 0) + cost
    if status == "applied" and handler is not None:
        result = ItemResult("succeeded", stop_reason=stop, message=message, parsed=parsed)
        try:
            with _isolated(db):
                handler.apply(db, item, result)
        except Exception:
            logger.exception("batch result apply failed kind=%s item_id=%s", item.kind, item.id)
            item.status, item.error_type = "failed", "apply_error"
            db.flush()
            _notify_finished(db, handler, item)
            return _Applied("failed")
        return _Applied("applied")
    retried = status == "refused" and _requeue_fallback(db, item, now) is not None
    if not retried:
        _notify_finished(db, handler, item)
    return _Applied(status, retried)


def _apply_failure(
    db: Session, batch: AIBatch, item: AIBatchItem, result_type: str, error_type: str | None, now: datetime
) -> _Applied:
    """errored, expired, canceled (e os casos do ciclo: lote preso, resultado que não veio). Não cobrados."""
    if result_type == "errored":
        retry = error_type in RETRYABLE_ERRORS
        status = "failed" if error_type == INVALID_REQUEST else "errored"
        if error_type == INVALID_REQUEST or error_type in ACCOUNT_ERRORS:
            logger.error("batch item rejected kind=%s item_id=%s error=%s", item.kind, item.id, error_type)
    elif result_type == "expired":
        status, retry = "expired", True
    elif result_type == "canceled":
        # Cancelado pela própria Mira (orçamento, desligar): não volta. Cancelado de fora (Console): nova tentativa.
        status, retry = "canceled", not (batch.error or "").startswith(CANCELED_PREFIX)
    else:
        status, retry, error_type = "errored", False, f"unknown:{result_type}"
    if not _finish(db, batch, item, status, stop_reason=None, error_type=error_type, now=now):
        return _Applied(None)
    _item_usage(db, item, None, f"batch_{'errored' if status == 'failed' else status}", item.workspace_id)
    retried = retry and _requeue_retry(db, item, now) is not None
    if not retried:
        _notify_finished(db, _handler_or_none(item.kind), item)
    return _Applied(status, retried)


def _apply_one(db: Session, batch: AIBatch, raw_result: Any, now: datetime) -> _Applied:
    custom_id = _get(raw_result, "custom_id")
    result = _get(raw_result, "result")
    result_type = _get(result, "type")
    message = _get(result, "message") if result_type == "succeeded" else None
    item = db.get(AIBatchItem, custom_id) if isinstance(custom_id, str) and custom_id else None
    if item is None or item.batch_id != batch.id:
        if message is not None:
            _count_unapplied(db, batch, item, message)
        return _Applied(None)
    if item.status != "submitted":
        if item.status == "discarded" and message is not None:
            _count_discarded(db, batch, item, message, now)
        return _Applied(None)
    if result_type == "succeeded":
        return _apply_message(db, batch, item, message, now)
    error_type = _error_type(result) if result_type == "errored" else None
    return _apply_failure(db, batch, item, str(result_type), error_type, now)


def apply_result(db: Session, batch: AIBatch, raw_result: Any, *, now: datetime | None = None) -> str | None:
    """Aplica um resultado da API (MessageBatchIndividualResponse) ao item de mesmo custom_id dentro do lote.
    custom_id desconhecido (empresa apagada), item de outro lote ou já final: nada é aplicado e devolve None (o custo de
    uma resposta que veio é registrado: uma vez para o item descartado; o resultado de empresa apagada conta a cada
    chamada, e o poll chama uma vez por lote, sob a trava "ended" → "applied"). Senão devolve o novo status do item.
    Sem commit."""
    _begin_real_transaction(db)
    return _apply_one(db, batch, raw_result, now or now_utc()).status


# ---------- o poll ----------

class _Tally:
    def __init__(self) -> None:
        self.counts: Counter[str] = Counter()

    def item(self, applied: _Applied) -> None:
        if applied.status is None:
            return
        if applied.retried:
            self.counts["retried"] += 1
        elif applied.status == "applied":
            self.counts["applied"] += 1
        elif applied.status == "stale":
            self.counts["stale"] += 1
        else:
            self.counts["failed"] += 1

    def report(self) -> PollReport:
        c = self.counts
        return PollReport(
            batches_checked=c["checked"],
            batches_ended=c["ended"],
            items_applied=c["applied"],
            items_stale=c["stale"],
            items_retried=c["retried"],
            batches_deleted=c["deleted"],
            orphans_removed=c["orphans"],
            batches_submitted=c["submitted"],
            batches_canceled=c["canceled"],
            items_failed=c["failed"],
            batches_stuck=c["stuck"],
        )


def _ours(db: Session, batch: AIBatch, results: list[Any]) -> bool:
    """Algum resultado é de um item deste lote? (Um lote adotado sem nenhum é de outra ferramenta.)"""
    ids = {custom_id for raw in results if isinstance(custom_id := _get(raw, "custom_id"), str) and custom_id}
    if not ids:
        return False
    return db.scalar(
        select(exists().where(AIBatchItem.batch_id == batch.id, AIBatchItem.id.in_(ids)))
    ) is True


def _disown(db: Session, batch: AIBatch, now: datetime) -> None:
    """A varredura adotou o lote de outra ferramenta (mesmo tamanho, criado perto): a Mira o devolve sem registrar o
    custo dele e sem apagá-lo, guarda o id dele em `error` (para não adotar de novo) e a linha volta a "creating": a
    varredura procura o nosso de novo (ou devolve os itens à fila)."""
    remote_id = batch.anthropic_batch_id
    given_back = db.execute(
        update(AIBatch)
        .where(AIBatch.id == batch.id, AIBatch.status == "ended", AIBatch.error == ADOPTED)
        .values(status="creating", anthropic_batch_id=None, error=f"{FOREIGN_PREFIX}{remote_id}"[:200],
                submitted_at=None, expires_at=None, ended_at=None, updated_at=now)
        .execution_options(synchronize_session="fetch")
    )
    if given_back.rowcount != 1:
        db.rollback()
        return
    db.execute(
        update(AIBatchItem)
        .where(AIBatchItem.batch_id == batch.id, AIBatchItem.status == "submitted")
        .values(status="pending", submitted_at=None, updated_at=now)
        .execution_options(synchronize_session="fetch")
    )
    db.commit()
    logger.error(
        "batch adopted by mistake: not ours (another tool's batch on the same key); given back kind=%s batch_id=%s "
        "anthropic_id=%s", batch.kind, batch.id, remote_id,
    )


def _apply_batch(db: Session, api: Any, batch: AIBatch, now: datetime, tally: _Tally) -> None:
    # Baixa tudo antes de segurar o banco: a transação que aplica fica só com o trabalho no banco (no SQLite, ela
    # trava as escritas do app inteiro enquanto dura).
    try:
        results = list(_batches_api(api).results(batch.anthropic_batch_id))
    except anthropic.NotFoundError:
        db.rollback()
        db.refresh(batch)
        if batch.status == "ended":  # sumiu da Anthropic antes de a Mira ler os resultados (Console)
            _mark_stuck(db, api, batch, now, "results_not_found", tally)
        return  # senão, outro poll já aplicou e apagou
    if batch.error == ADOPTED and results and not _ours(db, batch, results):
        _disown(db, batch, now)
        return
    claimed = db.execute(
        update(AIBatch)
        .where(AIBatch.id == batch.id, AIBatch.status == "ended")
        .values(status="applied", applied_at=now, updated_at=now)
        .execution_options(synchronize_session="fetch")
    )
    if claimed.rowcount != 1:
        db.rollback()
        return
    _begin_real_transaction(db)
    db.scalars(select(AIBatchItem).where(AIBatchItem.batch_id == batch.id)).all()  # num SELECT só, não um por item
    for raw in results:
        tally.item(_apply_one(db, batch, raw, now))
    missing = db.scalars(
        select(AIBatchItem).where(AIBatchItem.batch_id == batch.id, AIBatchItem.status == "submitted")
    ).all()
    for item in missing:
        logger.error("batch result missing kind=%s batch_id=%s item_id=%s", batch.kind, batch.id, item.id)
        tally.item(_apply_failure(db, batch, item, "expired", "missing_result", now))
    db.commit()
    logger.info(
        "batch applied kind=%s batch_id=%s anthropic_id=%s cost_micro_usd=%s",
        batch.kind, batch.id, batch.anthropic_batch_id, batch.cost_micro_usd,
    )


def _mark_stuck(db: Session, api: Any, batch: AIBatch, now: datetime, reason: str, tally: _Tally) -> None:
    """Passou do prazo (ou sumiu da Anthropic) sem terminar: os itens voltam como expirados (com nova tentativa quando
    o tipo deixa) e a reserva é liberada. Um lote "ended" cujos resultados sumiram ("results_not_found") também."""
    from_statuses = ("submitted", "canceling", "ended") if reason == "results_not_found" else ("submitted", "canceling")
    claimed = db.execute(
        update(AIBatch)
        .where(AIBatch.id == batch.id, AIBatch.status.in_(from_statuses))
        .values(status="stuck", error=reason[:200], updated_at=now)
        .execution_options(synchronize_session="fetch")
    )
    if claimed.rowcount != 1:
        db.rollback()
        return
    logger.error(
        "batch stuck kind=%s batch_id=%s anthropic_id=%s reason=%s", batch.kind, batch.id, batch.anthropic_batch_id, reason
    )
    _begin_real_transaction(db)
    for item in db.scalars(
        select(AIBatchItem).where(AIBatchItem.batch_id == batch.id, AIBatchItem.status == "submitted")
    ).all():
        tally.item(_apply_failure(db, batch, item, "expired", "batch_stuck", now))
    db.commit()
    tally.counts["stuck"] += 1
    if reason not in ("not_found", "results_not_found"):
        try:
            _batches_api(api).cancel(batch.anthropic_batch_id)
        except anthropic.APIError:
            logger.warning("batch cancel after stuck failed batch_id=%s", batch.id)


def _poll_batch(db: Session, clients: _Clients, batch_id: str, now: datetime, tally: _Tally) -> None:
    batch = db.get(AIBatch, batch_id)
    if batch is None or batch.status not in POLLABLE_STATUSES or not batch.anthropic_batch_id:
        return
    api = clients.get(batch.api_key_slot)
    tally.counts["checked"] += 1
    if batch.status != "ended":
        try:
            remote = _batches_api(api).retrieve(batch.anthropic_batch_id)
        except anthropic.NotFoundError:
            _mark_stuck(db, api, batch, now, "not_found", tally)
            return
        processing = _get(remote, "processing_status")
        if processing == "ended":
            # Troca condicional: outro poll (dois servidores numa troca de versão) pode ter aplicado e apagado no meio.
            moved = db.execute(
                update(AIBatch)
                .where(AIBatch.id == batch.id, AIBatch.status.in_(("submitted", "canceling")))
                .values(status="ended", ended_at=_aware(_get(remote, "ended_at")) or now, updated_at=now)
                .execution_options(synchronize_session="fetch")
            )
            if moved.rowcount != 1:
                db.rollback()
                return
            db.commit()
            tally.counts["ended"] += 1
        else:
            if processing == "canceling" and batch.status == "submitted":
                db.execute(  # cancelado de fora (Console)
                    update(AIBatch)
                    .where(AIBatch.id == batch.id, AIBatch.status == "submitted")
                    .values(status="canceling", updated_at=now)
                    .execution_options(synchronize_session="fetch")
                )
                db.commit()
            deadline = batch.expires_at or _aware(_get(remote, "expires_at"))
            if deadline is not None and now > deadline + STUCK_AFTER_EXPIRY:
                _mark_stuck(db, api, batch, now, "expired_unfinished", tally)
            return
    _apply_batch(db, api, batch, now, tally)


def _budget_stop_level(db: Session, now: datetime) -> str | None:
    try:
        level = ai_budget.level(db, now=now)
    except Exception:
        logger.exception("ai budget level failed; open batches kept")
        return None
    return level if level in STOP_LEVELS else None


def expire_unsent(db: Session, *, now: datetime | None = None) -> int:
    """Os itens "pending" que nunca entraram num lote em PENDING_MAX_AGE (chave desligada, criação recusada de novo e
    de novo) viram "expired" (error_type "never_sent"): a reserva deles sai da conta do mês e do teto diário, e o tipo
    fica sabendo (KindHandler.finished: a rodada da noite fecha, e a próxima lê tudo de novo). Nada foi enviado, então
    nada é cobrado nem registrado em ai_usage. Faz commit; devolve quantos expiraram."""
    moment = now or now_utc()
    old = db.scalars(
        select(AIBatchItem)
        .where(AIBatchItem.status == "pending", AIBatchItem.batch_id.is_(None),
               AIBatchItem.created_at < moment - PENDING_MAX_AGE)
        .order_by(AIBatchItem.created_at)
    ).all()
    expired = 0
    for item in old:
        changed = db.execute(
            update(AIBatchItem)
            .where(AIBatchItem.id == item.id, AIBatchItem.status == "pending", AIBatchItem.batch_id.is_(None))
            .values(status="expired", error_type="never_sent", finished_at=moment, updated_at=moment)
            .execution_options(synchronize_session="fetch")
        )
        if changed.rowcount != 1:
            continue
        expired += 1
        _begin_real_transaction(db)
        _notify_finished(db, _handler_or_none(item.kind), item)
    if expired:
        db.commit()
        logger.warning("batch items expired without being sent count=%s", expired)
    return expired


def poll(
    session_factory: Callable[[], Session],
    *,
    client: Any | None = None,
    now: datetime | None = None,
    send: bool = True,
) -> PollReport:
    """O trabalho do agendador 'ai-batches-poll' (a cada AI_BATCH_POLL_MINUTES, max_instances=1, coalesce=True):
    expira o que nunca saiu (expire_unsent), cancela os lotes abertos se a chave mestra foi desligada ou o orçamento do
    mês parou (soft_stop/hard_stop), consulta os lotes abertos, aplica os que terminaram, marca os presos, apaga os
    resolvidos, resolve os lotes perdidos e, com a chave mestra ligada (e `send`), envia o que está pendente (novas
    tentativas, fallback, itens que voltaram de um "create_failed"). Roda mesmo com a chave mestra desligada (drena o
    que já foi pago). Uma transação curta por lote; um lote com problema não para os outros. Sem nada a fazer, nem cria
    o cliente da Anthropic. `send=False` (scripts/ai_background.py drain) só drena."""
    started = monotonic()
    moment = now or now_utc()
    tally = _Tally()
    with session_factory() as db:
        try:
            expire_unsent(db, now=moment)
        except Exception:
            db.rollback()
            logger.exception("batch expiry pass failed")
    with session_factory() as db:
        open_ids = list(
            db.scalars(
                select(AIBatch.id)
                .where(AIBatch.status.in_(POLLABLE_STATUSES), AIBatch.anthropic_batch_id.is_not(None))
                .order_by(AIBatch.created_at)
            )
        )
        to_delete = db.scalar(
            select(exists().where(AIBatch.status.in_(("applied", "stuck")), AIBatch.deleted_at.is_(None),
                                  AIBatch.anthropic_batch_id.is_not(None)))
        )
        lost = db.scalar(
            select(exists().where(AIBatch.status == "creating", AIBatch.anthropic_batch_id.is_(None),
                                  AIBatch.created_at <= moment - CREATE_GRACE))
        )
        pending = send and bool(settings.ai_background_active) and db.scalar(
            select(exists().where(AIBatchItem.status == "pending", AIBatchItem.batch_id.is_(None)))
        )
    if not (open_ids or to_delete or lost or pending):
        return tally.report()
    clients = _Clients(client)
    if open_ids:
        with session_factory() as db:
            # Chave mestra desligada: o que ainda não rodou não deve ser cobrado (o já processado chega e é registrado).
            level = "kill_switch" if not settings.ai_background_active else _budget_stop_level(db, moment)
            if level is not None:
                try:
                    tally.counts["canceled"] += cancel_open(db, reason=level, client=client, now=moment)
                except Exception:
                    db.rollback()
                    logger.exception("batch cancel on stop failed reason=%s", level)
    for batch_id in open_ids:
        with session_factory() as db:
            try:
                _poll_batch(db, clients, batch_id, moment, tally)
            except Exception:
                db.rollback()
                logger.exception("batch poll failed batch_id=%s", batch_id)
    with session_factory() as db:
        try:
            tally.counts["deleted"] += delete_finished(db, client=client, now=moment)
        except Exception:
            db.rollback()
            logger.exception("batch delete pass failed")
    with session_factory() as db:
        try:
            tally.counts["orphans"] += sweep_orphans(db, client=client, now=moment)
        except Exception:
            db.rollback()
            logger.exception("batch orphan sweep failed")
    if send and settings.ai_background_active:
        with session_factory() as db:
            kinds = list(
                db.scalars(
                    select(AIBatchItem.kind)
                    .where(AIBatchItem.status == "pending", AIBatchItem.batch_id.is_(None))
                    .distinct()
                )
            )
        for kind in sorted(kinds):
            with session_factory() as db:
                try:
                    if submit_pending(db, kind=kind, client=client, now=_later(moment, started)) is not None:
                        tally.counts["submitted"] += 1
                except Exception:
                    db.rollback()
                    logger.exception("batch submit failed kind=%s", kind)
    report = tally.report()
    if report != PollReport():
        logger.info("batch poll %s", " ".join(f"{k}={v}" for k, v in vars(report).items() if v))
    return report


# ---------- cancelar, apagar, varrer, limpar ----------

def _cancel_one(db: Session, clients: _Clients, batch: AIBatch, *, reason: str, now: datetime) -> int:
    try:
        _batches_api(clients.get(batch.api_key_slot)).cancel(batch.anthropic_batch_id)
    except (anthropic.APIError, RuntimeError):
        logger.warning("batch cancel failed batch_id=%s anthropic_id=%s", batch.id, batch.anthropic_batch_id)
        return 0
    result = db.execute(
        update(AIBatch)
        .where(AIBatch.id == batch.id, AIBatch.status == "submitted")
        .values(status="canceling", error=f"{CANCELED_PREFIX}{reason}"[:200], updated_at=now)
        .execution_options(synchronize_session="fetch")
    )
    db.commit()
    logger.warning("batch canceled kind=%s batch_id=%s reason=%s", batch.kind, batch.id, reason)
    return result.rowcount or 0


def cancel_open(db: Session, *, reason: str, client: Any | None = None, now: datetime | None = None) -> int:
    """Cancela na Anthropic os lotes abertos ("submitted" → "canceling"): o que ainda não foi processado não é cobrado;
    o que já foi chega no poll e é registrado. Os itens cancelados assim não voltam (a Mira mesma cancelou). Usado no
    soft stop (o poll) e pelo scripts/ai_background.py. Faz commit a cada lote; devolve quantos foram cancelados."""
    moment = now or now_utc()
    clients = _Clients(client)
    batches = db.scalars(
        select(AIBatch)
        .where(AIBatch.status == "submitted", AIBatch.anthropic_batch_id.is_not(None))
        .order_by(AIBatch.created_at)
    ).all()
    return sum(_cancel_one(db, clients, batch, reason=reason, now=moment) for batch in batches)


def delete_finished(db: Session, *, client: Any | None = None, now: datetime | None = None) -> int:
    """DELETE na Anthropic dos lotes resolvidos ("applied", e os "stuck" que já terminaram lá) → "deleted" com
    deleted_at. Antes, cancela os lotes abertos que não têm mais nenhum item esperando (a empresa apagou a conta ou
    descartou tudo): eles terminam, passam pelo poll (o custo do que já rodou é registrado) e são apagados depois.
    Faz commit a cada lote; devolve quantos foram apagados."""
    moment = now or now_utc()
    clients = _Clients(client)
    idle = db.scalars(
        select(AIBatch).where(
            AIBatch.status == "submitted",
            AIBatch.anthropic_batch_id.is_not(None),
            ~exists().where(AIBatchItem.batch_id == AIBatch.id, AIBatchItem.status == "submitted"),
        )
    ).all()
    for batch in idle:
        _cancel_one(db, clients, batch, reason="no_items", now=moment)
    done = db.scalars(
        select(AIBatch)
        .where(AIBatch.status.in_(("applied", "stuck")), AIBatch.deleted_at.is_(None),
               AIBatch.anthropic_batch_id.is_not(None))
        .order_by(AIBatch.created_at)
    ).all()
    deleted = 0
    for batch in done:
        try:
            _batches_api(clients.get(batch.api_key_slot)).delete(batch.anthropic_batch_id)
        except anthropic.NotFoundError:
            pass  # já não existe lá
        except (anthropic.APIError, RuntimeError):
            # Um lote preso ainda processando só se apaga depois de terminar (o cancelamento já foi pedido).
            logger.warning("batch delete failed batch_id=%s status=%s", batch.id, batch.status)
            continue
        batch.status = "deleted"
        batch.deleted_at = moment
        batch.updated_at = moment
        db.commit()
        deleted += 1
    return deleted


def _recent_remote(api: Any, since: datetime) -> list[Any]:
    found = []
    for remote in _batches_api(api).list(limit=100):  # do mais novo para o mais velho, com paginação
        created = _aware(_get(remote, "created_at"))
        if created is not None and created < since:
            break
        found.append(remote)
    return found


def _matches(row: AIBatch, remote: Any) -> bool:
    created = _aware(_get(remote, "created_at"))
    return (
        created is not None
        and row.request_count > 0
        and _request_total(remote) == row.request_count
        and row.created_at - CLOCK_SKEW <= created <= row.created_at + CREATE_MATCH_WINDOW
    )


def _adopt(db: Session, row: AIBatch, remote: Any, now: datetime) -> bool:
    remote_id = str(_get(remote, "id"))
    submitted = _aware(_get(remote, "created_at")) or now
    adopted = db.execute(
        update(AIBatch)
        .where(AIBatch.id == row.id, AIBatch.status == "creating", AIBatch.anthropic_batch_id.is_(None))
        .values(
            anthropic_batch_id=remote_id,
            status="canceling" if _get(remote, "processing_status") == "canceling" else "submitted",
            submitted_at=submitted,
            expires_at=_aware(_get(remote, "expires_at")) or submitted + BATCH_LIFETIME,
            error=ADOPTED,
            updated_at=now,
        )
        .execution_options(synchronize_session="fetch")
    )
    if adopted.rowcount != 1:
        return False
    db.execute(
        update(AIBatchItem)
        .where(AIBatchItem.batch_id == row.id, AIBatchItem.status == "pending")
        .values(status="submitted", submitted_at=submitted, updated_at=now)
        .execution_options(synchronize_session="fetch")
    )
    logger.warning(
        "batch orphan adopted kind=%s batch_id=%s anthropic_id=%s requests=%s",
        row.kind, row.id, remote_id, row.request_count,
    )
    return True


def _known_remote_ids(db: Session) -> set[str]:
    """Os lotes da Anthropic que a varredura nunca adota: os que o banco já conhece e os de outra ferramenta que ela já
    adotou por engano e devolveu (FOREIGN_PREFIX em ai_batches.error)."""
    known = set(db.scalars(select(AIBatch.anthropic_batch_id).where(AIBatch.anthropic_batch_id.is_not(None))))
    for error in db.scalars(select(AIBatch.error).where(AIBatch.error.like(f"%{FOREIGN_PREFIX}%"))):
        known.add(error.split(FOREIGN_PREFIX, 1)[1])  # "foreign:<id>" ou, depois de solto, "lost:foreign:<id>"
    return known


def _distance(row: AIBatch, remote: Any) -> timedelta:
    created = _aware(_get(remote, "created_at"))
    return abs(created - row.created_at) if created is not None else timedelta.max


def sweep_orphans(db: Session, *, client: Any | None = None, now: datetime | None = None) -> int:
    """Resolve os lotes "creating" cuja resposta de criação se perdeu: lista os lotes das últimas ORPHAN_LOOKBACK na
    Anthropic (só quando há um desses) e adota, entre os que o banco não conhece e casam com o envio (mesmo número de
    pedidos, criado até CREATE_MATCH_WINDOW depois), o mais perto da hora da criação: ele segue o ciclo normal (aplica e
    apaga), sem pagar de novo. Mais de um candidato vai para o log; se o adotado não tiver nenhum resultado nosso, o
    ciclo o devolve e a varredura procura de novo. Sem par depois de CREATE_RESOLVE_AFTER, o lote não nasceu:
    "create_failed" e os itens voltam para a fila. Lotes que não casam com um envio nosso nunca são cancelados nem
    apagados. Faz commit; devolve quantos lotes foram adotados."""
    moment = now or now_utc()
    lost = db.scalars(
        select(AIBatch)
        .where(AIBatch.status == "creating", AIBatch.anthropic_batch_id.is_(None),
               AIBatch.created_at <= moment - CREATE_GRACE)
        .order_by(AIBatch.created_at)
    ).all()
    if not lost:
        return 0
    adopted = 0
    recent = [row for row in lost if row.created_at >= moment - ORPHAN_LOOKBACK]
    if recent:
        clients = _Clients(client)
        known = _known_remote_ids(db)
        by_slot: dict[str, list[AIBatch]] = {}
        for row in recent:
            by_slot.setdefault(row.api_key_slot, []).append(row)
        for slot, rows in by_slot.items():
            try:
                remote = _recent_remote(clients.get(slot), min(row.created_at for row in rows) - CLOCK_SKEW)
            except (anthropic.APIError, RuntimeError):
                logger.warning("batch orphan sweep could not list batches slot=%s", slot)
                continue
            candidates = [item for item in remote if str(_get(item, "id")) not in known]
            for row in rows:
                matching = sorted((item for item in candidates if _matches(row, item)), key=lambda r: _distance(row, r))
                if not matching:
                    continue
                if len(matching) > 1:
                    logger.warning(
                        "batch orphan ambiguous kind=%s batch_id=%s candidates=%s (adopting the closest in time)",
                        row.kind, row.id, len(matching),
                    )
                if _adopt(db, row, matching[0], moment):
                    candidates.remove(matching[0])
                    adopted += 1
    for row in lost:
        if row.status == "creating" and row.created_at <= moment - CREATE_RESOLVE_AFTER:
            if _release(db, row, error=f"lost:{row.error or 'unknown'}", now=moment):
                logger.warning("batch creation never confirmed; items back in the queue kind=%s batch_id=%s",
                               row.kind, row.id)
    db.commit()
    return adopted


def purge_old(db: Session, *, now: datetime | None = None) -> int:
    """Apaga os itens finais com mais de RETENTION (90 dias) e os lotes dessa idade que não têm mais item nenhum (os
    pendentes e enviados ficam, para investigar). Sem commit; devolve quantas linhas saíram."""
    cutoff = (now or now_utc()) - RETENTION
    items = db.execute(
        delete(AIBatchItem)
        .where(AIBatchItem.created_at < cutoff, AIBatchItem.status.not_in(OPEN_ITEM_STATUSES))
        .execution_options(synchronize_session=False)
    )
    batches = db.execute(
        delete(AIBatch)
        .where(AIBatch.created_at < cutoff, ~exists().where(AIBatchItem.batch_id == AIBatch.id))
        .execution_options(synchronize_session=False)
    )
    return (items.rowcount or 0) + (batches.rowcount or 0)


def discard_pending(db: Session, workspace_id: int, *, now: datetime | None = None) -> int:
    """Os pedidos desta empresa que ainda não voltaram ("pending" e "submitted") viram "discarded": a resposta que
    chegar depois não é aplicada (só o custo é registrado). Chamado por actions.forget_everywhere: nada do que a empresa
    apagou volta por um pedido feito antes. Sem commit; devolve quantos itens mudaram."""
    moment = now or now_utc()
    result = db.execute(
        update(AIBatchItem)
        .where(AIBatchItem.workspace_id == workspace_id, AIBatchItem.status.in_(OPEN_ITEM_STATUSES))
        .values(status="discarded", finished_at=moment, updated_at=moment)
        .execution_options(synchronize_session="fetch")  # quem já tem o item na sessão vê o estado novo
    )
    count = result.rowcount or 0
    if count:
        logger.info("batch items discarded workspace_id=%s count=%s", workspace_id, count)
    return count
