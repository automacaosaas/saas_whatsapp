"""Ações tipadas da Mira: a IA propõe, o código confere e executa (docs/MIRA_BRAIN_PLAN.md, seção 2.4).

Níveis de autonomia (a regra vale no servidor, nunca no modelo):
- N0 "Só ler": consultar, explicar, abrir telas.
- N1 "Sugerir": preparar um rascunho sem efeito.
- N2 "Agir com aprovação": vira um cartão; o dono aprova com um toque; o código executa e devolve o recibo.
- N3 "Agir sozinha": só no que é do próprio dono (lembrete, anotação), com recibo e, quando der, "Desfazer".
- never: mover ou sacar dinheiro, apagar a conta, trocar plano ou senha, marketing sem opt-in, pedir senha ou
  documento, decidir crédito. `register` recusa.
Tudo que sai da empresa ou mexe com dinheiro começa em N2 (Fase 2).

Fluxo: `register` grava a ação como "pending" (repetir o mesmo pedido devolve a mesma ação: a chave de idempotência
é única por empresa). Quem chama roda `execute` na hora para N0, N1 e N3; para N2, espera `decide`. Depois:
"executed" (com recibo e uma linha no Histórico, sem conteúdo), "failed" (dá para tentar de novo), "dismissed"
("Agora não", com o motivo de um toque) ou "undone" ("Desfazer").

Cada tipo ganha o seu executor com `@executor("tipo", undo=...)`; a F1.3 registra os da Fase 1. A empresa vem sempre
da sessão de quem chama, nunca do modelo nem do corpo do pedido. Quem chama faz o commit.
"""

import calendar
import hashlib
import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, NamedTuple

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, object_session

from app.core.config import settings
from app.models.account import Account
from app.models.business_brain import CURRENT_FACT_STATUSES, AgentMessage, AgentThread, BrainFact, BrainSnapshot
from app.models.mira_action import ACTION_LEVELS, ACTION_ORIGINS, MiraAction
from app.models.mira_signal import MiraSignal
from app.models.owner_reminder import REMINDER_REPEATS, OwnerReminder
from app.models.workspace import Workspace
from app.services.business import brain, company, phrasing, plans, reminders, untrusted
from app.services.business.activity import Actor, log_activity
from app.services.business.catalog import LAYERS
from app.services.business.insert_once import insert_once
from app.services.business.screens import SCREENS
from app.utils.datetime_utils import now_utc

Level = Literal["N0", "N1", "N2", "N3"]
LEVELS: tuple[str, ...] = ACTION_LEVELS
NEVER = "never"
# Os mesmos nomes da tela Conexões (web/src/lib/permissions.ts).
LEVEL_LABELS: dict[str, str] = {"N0": "Só ler", "N1": "Sugerir", "N2": "Agir com aprovação", "N3": "Agir sozinha"}
# Permissão escolhida numa conexão -> o nível mais alto que a Mira pode usar com ela.
PERMISSION_LEVELS: dict[str, str] = {"read": "N0", "suggest": "N1", "approve": "N2", "auto": "N3"}
# Motivos de um toque no "Agora não" (o código vai para os sinais; o rótulo, para a tela).
DISMISS_REASONS: dict[str, str] = {
    "not_now": "Agora não",
    "wrong": "Está errado",
    "already_doing": "Já faço isso",
    "not_needed": "Não preciso",
}
MAX_KEY_LENGTH = 64
MAX_RECEIPT_LENGTH = 300
# Origens de ações criadas sem ninguém esperando (o dono não está na conversa): só cartão, nunca "Agir sozinha".
# "whatsapp": a resposta a um cliente que a Luvela preparou (customer_inbox.py) só sai com o ok do dono.
BACKGROUND_ORIGINS = frozenset({"sleep", "review", "whatsapp"})
# Os sinais das ações que nasceram de uma conversa com cliente levam o canal: a Rede (rede.EXCLUDED_CHANNELS) os deixa
# de fora.
WHATSAPP_ORIGIN = "whatsapp"

ALREADY_DECIDED = "Essa proposta já foi decidida."
UNDELIVERED_SUMMARY = "Resposta não entregue no WhatsApp"  # a linha do Histórico de mark_undelivered
IN_PROGRESS = "Já estou fazendo isso. Um instante."
CANNOT_UNDO = "Essa ação não dá para desfazer."
NO_EXECUTOR = "Ainda não sei fazer isso por aqui."


@dataclass(frozen=True)
class ActionSpec:
    level: Level  # nível padrão do tipo
    max_level: Level  # o mais alto que o servidor aceita para o tipo
    plan: str = "free"  # plano mínimo


# Tipos da Fase 1 (a F1.3 completa os executores). Os antigos (rotina, conectar, ler o site) seguem no fluxo de
# proposta das mensagens, fora daqui.
#
# As que escrevem (anotar, corrigir, lembrete, conta a pagar) só ficam em N3 quando o que gravam saiu das mensagens do
# dono naquele turno (agent_service._vet_write, decisão D3); senão, e sempre que levam dado de pagamento, viram cartão
# (N2). Apagar pela conversa é sempre N2 (decisão D1): o dono vê o texto exato e confirma.
ACTION_TYPES: dict[str, ActionSpec] = {
    "remember_fact": ActionSpec("N3", "N3"),  # anota o que o dono contou; recibo com "Corrigir"
    "correct_fact": ActionSpec("N3", "N3"),
    "forget_fact": ActionSpec("N2", "N3"),  # o cartão mostra o texto exato; aprovado, apaga de vez (sem "Desfazer")
    "create_reminder": ActionSpec("N3", "N3"),  # recibo com "Desfazer"
    "create_payable": ActionSpec("N3", "N3"),
    "show_requirements": ActionSpec("N0", "N0"),  # o que falta para um trabalho, calculado por código
    "open_screen": ActionSpec("N0", "N0"),
    "confirm_segment": ActionSpec("N2", "N2"),  # "Pelo seu site, vocês são um restaurante. Acertei?"
    "ingest_document": ActionSpec("N3", "N3"),  # ler a nota; guardar só depois da conferência
    "accountant_package": ActionSpec("N3", "N3"),  # baixar o pacote do mês (enviar por e-mail será N2, Fase 2)
    # A resposta que a Luvela preparou para um cliente no WhatsApp: sempre cartão; aprovado, sai o texto exato do cartão.
    "whatsapp_reply": ActionSpec("N2", "N2"),
}
# O que a Mira nunca faz, em nível nenhum.
NEVER_TYPES = frozenset(
    {
        "transfer_money",
        "withdraw_money",
        "delete_account",
        "change_plan",
        "change_password",
        "send_marketing_without_opt_in",
        "request_secret",
        "decide_credit",
    }
)


class ActionNotAllowed(Exception):
    """Tipo desconhecido, proibido ("never") ou nível acima do que o tipo aceita."""


class ActionNotFound(LookupError):
    """Não existe ou é de outra empresa (as duas coisas respondem igual, 404)."""


class ActionStateError(Exception):
    """A ação não está num estado que permite isso. A mensagem já vem em pt-BR, para o dono."""


class ActionFailed(Exception):
    """Um executor não conseguiu. A mensagem vem em pt-BR, para o dono ("Essa data já passou. Me diz outra?")."""


class _FactMissing(ActionFailed):
    """Nenhuma informação do Cérebro bate com o pedido (a mensagem é FACT_NOT_FOUND)."""


@dataclass(frozen=True)
class ExecutionResult:
    receipt: str  # a linha do recibo no chat: "Lembrete marcado: pagar o freelancer · sex., 14 nov, 9h"
    summary: str | None = None  # a linha do Histórico, sem conteúdo ("Lembrete criado"); None = nenhuma linha
    result: dict[str, Any] | None = None  # o que o desfazer precisa (ids criados)


class Registered(NamedTuple):
    action: MiraAction
    created: bool  # False: o mesmo pedido já tinha virado esta ação


Executor = Callable[[Session, MiraAction], ExecutionResult]
# Desfaz o que o executor fez e devolve a linha do Histórico (ou None). Levanta ActionFailed se não der.
UndoHook = Callable[[Session, MiraAction], str | None]
_EXECUTORS: dict[str, Executor] = {}
_UNDO: dict[str, UndoHook] = {}


def executor(action_type: str, *, undo: UndoHook | None = None) -> Callable[[Executor], Executor]:
    """Registra o executor (e, se houver, o desfazer) de um tipo de ACTION_TYPES."""
    if action_type not in ACTION_TYPES:
        raise ValueError(f"tipo de ação desconhecido: {action_type!r}")

    def wrap(fn: Executor) -> Executor:
        _EXECUTORS[action_type] = fn
        if undo is not None:
            _UNDO[action_type] = undo
        return fn

    return wrap


def _rank(level: str) -> int:
    return LEVELS.index(level)


def _normalize(value: Any) -> Any:
    if isinstance(value, str):
        return " ".join(value.split()).casefold()
    if isinstance(value, dict):
        return {str(k): _normalize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize(v) for v in value]
    return value


def make_idempotency_key(*, thread_id: str | None, message_id: str | None, type: str, payload: dict[str, Any]) -> str:
    """A chave de idempotência padrão: conversa, mensagem, tipo e conteúdo normalizado (sem diferença de
    maiúsculas e espaços), em sha256. O mesmo pedido dá sempre a mesma chave."""
    canonical = json.dumps(
        {"thread": thread_id, "message": message_id, "type": type, "payload": _normalize(payload)},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _workspace_plan(db: Session, workspace_id: int) -> str:
    plan = db.scalar(select(Account.plan).where(Account.workspace_id == workspace_id))
    return plan or "free"


def _check_origin(db: Session, workspace_id: int, thread_id: str | None, message_id: str | None) -> None:
    """Conversa e mensagem vêm do servidor, mas mesmo assim têm de ser desta empresa."""
    if thread_id is not None:
        thread = db.get(AgentThread, thread_id)
        if thread is None or thread.workspace_id != workspace_id:
            raise ActionNotFound(thread_id)
    if message_id is not None:
        message = db.get(AgentMessage, message_id)
        if message is None or (thread_id is not None and message.thread_id != thread_id):
            raise ActionNotFound(message_id)
        thread = db.get(AgentThread, message.thread_id)
        if thread is None or thread.workspace_id != workspace_id:
            raise ActionNotFound(message_id)


def register(
    db: Session,
    workspace_id: int,
    *,
    thread_id: str | None,
    message_id: str | None,
    type: str,
    payload: dict[str, Any],
    level: Level,
    idempotency_key: str,
    origin: str = "chat",
    run_id: str | None = None,
) -> Registered:
    """Grava a ação como "pending" e devolve (ação, criada). Repetir a mesma chave devolve a ação que já existe.

    `origin` diz de onde ela veio (ACTION_ORIGINS: chat, sleep, document, review, whatsapp) e `run_id`, a rodada do Sono da
    Mira que a propôs. O que nasce em segundo plano (BACKGROUND_ORIGINS) é sempre cartão: nível acima de N2 é recusado.

    Levanta ActionNotAllowed (tipo desconhecido ou proibido, nível acima do teto do tipo ou da origem), plans.PlanRequired
    (o plano não inclui o tipo), ActionNotFound (conversa ou mensagem de outra empresa) e ValueError (conteúdo, chave
    ou origem inválidos)."""
    spec = ACTION_TYPES.get(type)
    if type in NEVER_TYPES or spec is None:
        raise ActionNotAllowed(type)
    if level not in LEVELS or _rank(level) > _rank(spec.max_level):
        raise ActionNotAllowed(f"{type}:{level}")
    if origin not in ACTION_ORIGINS:
        raise ValueError("origem da ação inválida")
    if origin in BACKGROUND_ORIGINS and _rank(level) > _rank("N2"):
        # O Sono da Mira e a revisão semanal só propõem: quem decide é o dono (docs/MIRA_IA_EVOLUCAO.md).
        raise ActionNotAllowed(f"{type}:{level}:{origin}")
    if run_id is not None and (not isinstance(run_id, str) or not 0 < len(run_id) <= 36):
        raise ValueError("rodada inválida")
    if not isinstance(payload, dict):
        raise ValueError("o conteúdo da ação deve ser um objeto")
    try:
        json.dumps(payload)  # só o que vira JSON entra no banco
    except (TypeError, ValueError) as exc:
        raise ValueError("o conteúdo da ação não vira JSON") from exc
    if not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key) <= MAX_KEY_LENGTH:
        raise ValueError("chave de idempotência inválida")
    plans.require(_workspace_plan(db, workspace_id), spec.plan)
    _check_origin(db, workspace_id, thread_id, message_id)
    now = now_utc()
    created = insert_once(
        db,
        MiraAction,
        {
            "id": str(uuid.uuid4()),
            "workspace_id": workspace_id,
            "thread_id": thread_id,
            "message_id": message_id,
            "type": type,
            "payload": payload,
            "level": level,
            "status": "pending",
            "idempotency_key": idempotency_key,
            "origin": origin,
            "run_id": run_id,
            "created_at": now,
            "updated_at": now,
        },
        ["workspace_id", "idempotency_key"],
    )
    action = db.scalar(
        select(MiraAction).where(MiraAction.workspace_id == workspace_id, MiraAction.idempotency_key == idempotency_key)
    )
    assert action is not None
    return Registered(action, created)


def get_action(db: Session, workspace_id: int, action_id: str) -> MiraAction:
    action = db.get(MiraAction, action_id) if isinstance(action_id, str) and 0 < len(action_id) <= 36 else None
    if action is None or action.workspace_id != workspace_id:
        raise ActionNotFound(action_id)
    return action


def _transition(db: Session, action: MiraAction, from_statuses: tuple[str, ...], to_status: str, **values: Any) -> bool:
    """Troca o estado só se ele ainda for um de `from_statuses` (dois pedidos ao mesmo tempo: só um consegue)."""
    db.flush()  # o refresh abaixo descartaria o que ainda não foi gravado
    changed = db.execute(
        update(MiraAction)
        .where(MiraAction.id == action.id, MiraAction.status.in_(from_statuses))
        .values(status=to_status, updated_at=now_utc(), **values)
        .execution_options(synchronize_session=False)
    ).rowcount
    db.refresh(action)
    return changed == 1


def _materialize_transaction(db: Session) -> None:
    # No SQLite, o SAVEPOINT só fica dentro da transação de quem chama se ela já começou de verdade.
    if db.get_bind().dialect.name != "sqlite":
        return
    connection = db.connection()
    if not connection.connection.driver_connection.in_transaction:
        connection.exec_driver_sql("BEGIN")


def record_signal(
    db: Session,
    workspace_id: int,
    *,
    kind: str,
    ref: str | None = None,
    reason: str | None = None,
    value: str | None = None,
    channel: str | None = None,
    topic: str | None = None,
) -> MiraSignal:
    """Guarda um sinal de uso dentro da empresa. Só códigos e rótulos genéricos: nunca texto de mensagem, nome ou
    valor. `topic` é o assunto de uma lista fechada, calculado por código (rede.topic_for), nunca o rótulo."""
    signal = MiraSignal(
        workspace_id=workspace_id,
        kind=kind[:40],
        ref=ref[:80] if ref else None,
        reason=reason[:40] if reason else None,
        value=value[:120] if value else None,
        channel=channel[:20] if channel else None,
        release=settings.app_release[:40] or None,
        topic=topic[:40] if topic else None,
    )
    db.add(signal)
    return signal


def signal_channel(action: MiraAction) -> str | None:
    """O canal dos sinais da ação: "whatsapp" para o que nasceu de uma conversa com cliente (fica fora da Rede)."""
    return "whatsapp" if action.origin == WHATSAPP_ORIGIN else None


def execute(db: Session, action: MiraAction, *, actor: Actor = "agent") -> MiraAction:
    """Roda o executor do tipo. Já feita: devolve como está. Falhou com ActionFailed: o que o executor gravou é
    desfeito, a ação fica "failed" com a mensagem em `result["error"]` (dá para tentar de novo). Outro erro sobe,
    sem deixar nada do executor gravado."""
    if not _claim(db, action, ("pending", "failed")):
        return action
    return _run(db, action, actor)


def _claim(db: Session, action: MiraAction, from_statuses: tuple[str, ...], **values: Any) -> bool:
    """Pega a ação para rodar (um UPDATE que só passa se o estado no banco ainda for um de `from_statuses`; `values`
    vai junto, como a hora da decisão). True: é desta chamada. False: já estava feita. Levanta ActionStateError quando
    outro pedido está rodando ou já decidiu de outro jeito. O ok do dono num cartão (`decide`) só vale a partir de
    "pending": um cartão que acabou de sair (o cliente escreveu de novo, a informação foi apagada) nunca é enviado."""
    if action.status == "executed":
        return False
    if action.type not in _EXECUTORS:
        raise ActionStateError(NO_EXECUTOR)
    _materialize_transaction(db)
    if _transition(db, action, from_statuses, "executing", **values):
        return True
    if action.status == "executed":
        return False
    raise ActionStateError(IN_PROGRESS if action.status == "executing" else ALREADY_DECIDED)


def _run(db: Session, action: MiraAction, actor: Actor) -> MiraAction:
    """Roda o executor de uma ação que `_claim` já pegou ("executing")."""
    fn = _EXECUTORS[action.type]
    savepoint = db.begin_nested()
    try:
        outcome = fn(db, action)
        db.flush()
        savepoint.commit()
    except ActionFailed as exc:
        savepoint.rollback()
        db.refresh(action)
        action.status = "failed"
        action.result = {"error": str(exc)}
        record_signal(
            db, action.workspace_id, kind="action_failed", ref=f"action:{action.id}", value=action.type,
            channel=signal_channel(action),
        )
        db.flush()
        return action
    except BaseException:
        if savepoint.is_active:
            savepoint.rollback()
        raise
    action.status = "executed"
    action.receipt = " ".join(outcome.receipt.split())[:MAX_RECEIPT_LENGTH] or None
    action.result = outcome.result
    action.executed_at = now_utc()
    if outcome.summary:
        log_activity(db, action.workspace_id, actor, f"action_{action.type}", outcome.summary)
    db.flush()
    return action


def mark_failed(db: Session, action: MiraAction, message: str) -> MiraAction:
    """Uma ação que nem chegou a rodar porque já se sabe que não dá (a informação a apagar não está no Cérebro, por
    exemplo): fica "failed", com a mensagem para o dono, sem passar pelo executor.

    Só a partir de "pending", e num UPDATE que confere o estado no banco: quem leu o cartão esperando e demorou (a
    caixa de entrada, enquanto a IA escrevia outra resposta) não desfaz um cartão que o dono aprovou nesse meio-tempo.
    O sinal só nasce quando o cartão mudou mesmo."""
    if action.status != "pending":
        return action
    if not _transition(db, action, ("pending",), "failed", result={"error": message}):
        return action
    record_signal(
        db, action.workspace_id, kind="action_failed", ref=f"action:{action.id}", value=action.type,
        channel=signal_channel(action),
    )
    db.flush()
    return action


def mark_undelivered(db: Session, action: MiraAction, message: str) -> bool:
    """Uma resposta que saiu ("executed") e que o canal depois avisou que não entregou: o cartão passa a "failed" com a
    frase para o dono (a tela mostra "Não deu: ...") e o recibo "Resposta enviada" sai, para nada continuar dizendo o
    que não aconteceu. Só a partir de "executed", uma vez (devolve False quando não mudou). Só flush: quem chama faz o
    commit."""
    kept = {key: value for key, value in (action.result or {}).items() if key != "error"}
    # "undeliveredAt": quando a Luvela soube (o relógio daqui, não o carimbo da Meta). O vigia usa para saber se um
    # "Agora não" do dono veio antes ou depois dessa notícia. Em segundos, um número: apagar uma informação
    # (forget_everywhere) só reescreve textos, e uma data escrita podia ser trocada por "[apagado a seu pedido]".
    result = {**kept, "error": message, "undeliveredAt": now_utc().timestamp()}
    if not _transition(db, action, ("executed",), "failed", result=result, receipt=None):
        return False
    log_activity(db, action.workspace_id, "agent", f"action_{action.type}_undelivered", UNDELIVERED_SUMMARY)
    record_signal(
        db, action.workspace_id, kind="action_failed", ref=f"action:{action.id}", value=action.type,
        channel=signal_channel(action),
    )
    db.flush()
    return True


def decide(
    db: Session,
    workspace_id: int,
    action_id: str,
    *,
    decision: Literal["accept", "dismiss"],
    reason: str | None = None,
) -> MiraAction:
    """O dono aprova ("accept": executa na hora) ou descarta ("dismiss", com o motivo de um toque de
    DISMISS_REASONS) uma ação que espera. Levanta ActionNotFound, ActionStateError (já decidida) e ValueError."""
    if decision not in ("accept", "dismiss"):
        raise ValueError(f"decisão inválida: {decision!r}")
    if reason is not None and reason not in DISMISS_REASONS:
        raise ValueError(f"motivo inválido: {reason!r}")
    action = get_action(db, workspace_id, action_id)
    if action.status == "dismissed" and decision == "dismiss" and reason is not None:
        # O motivo de um toque vem depois do "Agora não": só completa o sinal do descarte, uma vez.
        add_dismiss_reason(db, workspace_id, f"action:{action.id}", "action_dismissed", reason)
        return action
    if action.status != "pending":
        raise ActionStateError(ALREADY_DECIDED)
    spec = ACTION_TYPES.get(action.type)
    if decision == "accept" and spec is not None:
        plans.require(_workspace_plan(db, workspace_id), spec.plan)  # o plano pode ter mudado desde o cartão
    ref = f"action:{action.id}"
    if decision == "dismiss":
        if not _transition(db, action, ("pending",), "dismissed", decided_at=now_utc()):
            raise ActionStateError(ALREADY_DECIDED)
        log_activity(db, workspace_id, "owner", "action_dismissed", "Proposta descartada")
        record_signal(
            db, workspace_id, kind="action_dismissed", ref=ref, reason=reason, value=action.type,
            channel=signal_channel(action),
        )
        db.flush()
        return action
    # O ok só vale se o cartão ainda espera no banco (não só na memória deste pedido): `_claim` confere isso no UPDATE
    # que pega a ação. Sem ele nada roda, e nem o Histórico nem o sinal dizem "aprovada".
    if not _claim(db, action, ("pending",), decided_at=now_utc()):
        return action  # outro pedido igual aprovou primeiro: já está feita
    log_activity(db, workspace_id, "owner", "action_accepted", "Proposta aprovada")
    record_signal(db, workspace_id, kind="action_accepted", ref=ref, value=action.type, channel=signal_channel(action))
    db.flush()
    return _run(db, action, "agent")


def add_dismiss_reason(db: Session, workspace_id: int, ref: str, kind: str, reason: str) -> bool:
    """Completa o sinal do "Agora não" com o motivo tocado depois. Só o primeiro motivo vale."""
    if reason not in DISMISS_REASONS:
        raise ValueError(f"motivo inválido: {reason!r}")
    db.flush()
    changed = db.execute(
        update(MiraSignal)
        .where(
            MiraSignal.workspace_id == workspace_id,
            MiraSignal.kind == kind,
            MiraSignal.ref == ref,
            MiraSignal.reason.is_(None),
        )
        .values(reason=reason)
        .execution_options(synchronize_session=False)
    ).rowcount
    return changed > 0


def can_undo(action: MiraAction) -> bool:
    # Um executor pode dizer que aquela execução não se desfaz (ex.: "Isso eu já sabia": nada foi gravado).
    undoable = (action.result or {}).get("undoable", True) is not False
    return action.status == "executed" and action.type in _UNDO and undoable


def undo(db: Session, workspace_id: int, action_id: str, *, actor: Actor = "owner") -> MiraAction:
    """"Desfazer": roda o desfazer do tipo e marca a ação como "undone". Levanta ActionNotFound e ActionStateError
    (o tipo não desfaz, a ação não está feita, ou o desfazer não conseguiu)."""
    action = get_action(db, workspace_id, action_id)
    hook = _UNDO.get(action.type)
    if hook is None:
        raise ActionStateError(CANNOT_UNDO)
    _materialize_transaction(db)
    if not _transition(db, action, ("executed",), "undone", undone_at=now_utc()):
        raise ActionStateError(CANNOT_UNDO)
    savepoint = db.begin_nested()
    try:
        summary = hook(db, action)
        db.flush()
        savepoint.commit()
    except ActionFailed as exc:
        savepoint.rollback()
        db.refresh(action)
        action.status, action.undone_at = "executed", None
        db.flush()
        raise ActionStateError(str(exc)) from exc
    except BaseException:
        if savepoint.is_active:
            savepoint.rollback()
        raise
    log_activity(db, workspace_id, actor, f"action_{action.type}_undone", summary or "Ação desfeita")
    record_signal(
        db, workspace_id, kind="action_undone", ref=f"action:{action.id}", value=action.type,
        channel=signal_channel(action),
    )
    db.flush()
    return action


def action_out(action: MiraAction) -> dict[str, Any]:
    """A ação para a tela (cartão, recibo, Desfazer) e para o arquivo de dados do dono."""
    error = (action.result or {}).get("error") if action.status == "failed" else None
    result = {key: value for key, value in (action.result or {}).items() if key != "error"}
    return {
        "id": action.id,
        "type": action.type,
        "level": action.level,
        "status": action.status,
        "payload": action.payload,
        "receipt": action.receipt,
        "error": error,
        "result": result or None,
        "canUndo": can_undo(action),
        "threadId": action.thread_id,
        "messageId": action.message_id,
        "createdAt": action.created_at.isoformat(),
        "decidedAt": action.decided_at.isoformat() if action.decided_at else None,
        "executedAt": action.executed_at.isoformat() if action.executed_at else None,
        "undoneAt": action.undone_at.isoformat() if action.undone_at else None,
    }


# =====================================================================================================================
# Fase 1 (F1.3): o que cada tipo faz. Tudo aqui roda dentro do SAVEPOINT de `execute` ou `undo`; a empresa vem da
# ação (que veio da sessão), nunca do conteúdo. Os textos para o dono são curtos, em pt-BR e só dizem o que aconteceu.
# =====================================================================================================================

TIMEZONE = phrasing.TIMEZONE
TEACHABLE_LAYERS = ("identity", "channels", "customers", "finance")
LAYER_TITLES = {layer["id"]: layer["title"] for layer in LAYERS}
FACT_ACTION_TYPES = ("remember_fact", "correct_fact")
REMINDER_ACTION_TYPES = ("create_reminder", "create_payable")
# As que gravam alguma coisa: só rodam sozinhas com o apoio do que o dono disse (decisão D3).
WRITE_ACTION_TYPES = (*FACT_ACTION_TYPES, "forget_fact", *REMINDER_ACTION_TYPES)
# O cartão (N2) que o dono aprovou: a informação vale como dele, e a origem diz que foi pelo cartão.
APPROVED_SUFFIX = "/approved"

FACT_NOT_FOUND = "Não achei essa informação no Cérebro."
FACT_AMBIGUOUS = "Achei mais de uma informação parecida no Cérebro. Me diz qual delas?"
FACT_FROM_ROUTINE = "Essa informação vem de uma rotina. Para mudar, use a tela Rotinas."
FACT_DUPLICATE = "Eu já sei disso: essa informação já está no Cérebro."
FACT_LAYER_FULL = "Essa parte do Cérebro já está cheia. Apague uma informação antes de me contar outra?"
FACT_CHANGED = "Essa informação já mudou no Cérebro. Para mexer nela, use a tela Cérebro."
FACT_GONE = "Essa informação já saiu do Cérebro."
BAD_DATE = "Não entendi a data. Me diz de novo?"
REMINDER_NOT_OPEN = "Esse lembrete já foi concluído."

# Os trabalhos que todo roteiro de ramo tem (playbooks.COMMON_JOBS), com o jeito de dizer cada um quando o dono não
# disse o pedido nas palavras dele. Quem calcula o que falta é requirements.py (F1.2), pelo roteiro, pelo plano e pelo
# que existe de verdade no app; o modelo nunca decide isso. Um ramo pode ter trabalhos próprios (ex.: confirm_orders).
REQUIREMENT_JOBS: dict[str, str] = {
    "charge_customers": "cobrar seus clientes",
    "whatsapp_service": "atender seus clientes no WhatsApp",
    "customer_reminders": "lembrar seus clientes dos horários",
    "google_reviews": "responder as avaliações do Google",
    "instagram_posts": "publicar no Instagram",
    "carousels": "criar carrosséis",
    "invoices": "guardar as notas para o contador",
    "owner_reminders": "lembrar você das suas coisas",
    "site_brain": "aprender pelo seu site",
    "connect_tools": "conectar suas ferramentas",
    "other": "isso",
}


def known_job(job: Any) -> str:
    """O id do trabalho, se algum roteiro o tem (senão, "other": a Mira diz que ainda não sabe fazer)."""
    if not isinstance(job, str) or not job:
        return "other"
    if job in REQUIREMENT_JOBS:
        return job
    from app.services.business import playbooks  # só aqui: os roteiros são lidos uma vez por processo

    return job if job in playbooks.all_job_ids() else "other"


def _clean(raw: Any, limit: int) -> str | None:
    text = " ".join(raw.split())[:limit] if isinstance(raw, str) else ""
    return text or None


def _account(db: Session, workspace_id: int) -> Account:
    account = db.scalar(select(Account).where(Account.workspace_id == workspace_id))
    if account is None:
        raise ActionFailed("Não achei a sua conta.")
    return account


# Datas, horas, valores e repetições: a fonte única é phrasing.py (os nomes de sempre continuam valendo aqui).
_local = phrasing.to_local
format_when = phrasing.describe_when  # recibo: "sex., 14 nov, 9h" ("seg., 1 fev de 2027, 14h30")
format_date = phrasing.absolute_text  # notas da IA: "sex., 14/11/2026, 9h"
format_brl = phrasing.money_text  # "R$ 1.500,50"


def parse_due(raw: Any) -> datetime | None:
    """"2026-11-14T09:00" (hora de Brasília quando vem sem fuso) para datetime com fuso; o resto é None."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        moment = datetime.fromisoformat(raw.strip())
    except ValueError:
        return None
    return _local(moment)


def repeat_label(repeat: str, moment: datetime, repeat_day: int | None = None) -> str | None:
    """A repetição em palavras ("todo dia 5", "todo ano em 14 nov"); `repeat_day` é o dia combinado, quando há."""
    return phrasing.repeat_phrase(repeat, moment, repeat_day)


# ---------- conteúdo das ações vindas da conversa (o que não serve fica de fora) ----------

def _key_of(item: Any) -> str | None:
    try:
        return brain.normalize_key(getattr(item, "key", None))
    except ValueError:
        return None


def payload_from_turn(item: Any) -> dict[str, Any] | None:
    """O conteúdo de uma ação da resposta (TurnAction), conferido e normalizado por código. None: a ação não serve
    (tipo desconhecido, campo que falta, data que não dá para ler) e fica de fora."""
    kind = getattr(item, "type", None)
    if kind == "remember_fact":
        text = brain.clean_text(getattr(item, "text", None))
        layer = getattr(item, "layer", None)
        if not text or layer not in TEACHABLE_LAYERS:
            return None
        return {"layer": layer, "key": _key_of(item), "text": text}
    if kind in ("correct_fact", "forget_fact"):
        match, key = brain.clean_text(getattr(item, "match", None)), _key_of(item)
        if not match and not key:
            return None
        if kind == "forget_fact":
            return {"match": match or None, "key": key}
        text = brain.clean_text(getattr(item, "text", None))
        return {"match": match or None, "key": key, "text": text} if text else None
    if kind in REMINDER_ACTION_TYPES:
        title = _clean(getattr(item, "title", None), reminders.MAX_TITLE_LENGTH)
        due = parse_due(getattr(item, "due_at", None))
        if not title or due is None:
            return None
        repeat = getattr(item, "repeat", None)
        payload: dict[str, Any] = {
            "title": title,
            "dueAt": due.strftime("%Y-%m-%dT%H:%M"),
            "repeat": repeat if repeat in REMINDER_REPEATS else "none",
        }
        if kind == "create_payable":
            amount = getattr(item, "amount_cents", None)
            valid = isinstance(amount, int) and not isinstance(amount, bool) and amount >= 0
            payload["amountCents"] = amount if valid else None
            payload["payee"] = _clean(getattr(item, "payee", None), reminders.MAX_PAYEE_LENGTH)
        return payload
    if kind == "show_requirements":
        return {"job": known_job(getattr(item, "job", None)), "goal": _clean(getattr(item, "goal", None), 120)}
    if kind == "open_screen":
        screen = getattr(item, "screen", None)
        return {"screen": screen} if screen in SCREENS else None
    if kind == "confirm_segment":
        segment = getattr(item, "segment", None)
        return {"segment": segment} if segment in company.SEGMENTS and segment != company.DEFAULT_SEGMENT else None
    return None


def anchor_repeat_day(payload: dict[str, Any], owner_text: str | None) -> dict[str, Any]:
    """"Todo dia 31" pedido num mês sem dia 31: a IA manda a primeira vez no último dia do mês (28/02) e o dia combinado
    só está no que o dono escreveu. Ele entra no pedido ("repeatDay") quando bate com a data: a primeira vez caiu no
    último dia de um mês mais curto que o dia pedido. Sem isso, o lembrete passaria a ser "todo dia 28"."""
    if payload.get("repeat") != "monthly" or not owner_text:
        return payload
    repeat, day = reminders.repeat_from_text(owner_text)
    due = parse_due(payload.get("dueAt"))
    if repeat != "monthly" or day is None or due is None:
        return payload
    last = calendar.monthrange(due.year, due.month)[1]
    return {**payload, "repeatDay": day} if due.day == last and day > last else payload


def describe(action: MiraAction) -> str:
    """A ação numa frase curta, sem estado (para o histórico da conversa que vai para a IA)."""
    payload = action.payload or {}
    if action.type in ("remember_fact", "correct_fact"):
        verb = "anotar" if action.type == "remember_fact" else "corrigir"
        return f"{verb} no Cérebro: {payload.get('text') or 'uma informação'}"
    if action.type == "forget_fact":
        return "apagar uma informação do Cérebro"
    if action.type in REMINDER_ACTION_TYPES:
        due = parse_due(payload.get("dueAt"))
        what = "conta a pagar do dono" if action.type == "create_payable" else "lembrete do dono"
        return f"{what}: {payload.get('title', '')} ({format_date(due) if due else 'sem data'})"
    if action.type == "show_requirements":
        return f"mostrar o que falta para {payload.get('goal') or REQUIREMENT_JOBS.get(payload.get('job', ''), 'isso')}"
    if action.type == "open_screen":
        screen = SCREENS.get(payload.get("screen", ""))
        return f"abrir a tela {screen.title}" if screen else "abrir uma tela"
    if action.type == "confirm_segment":
        return f"confirmar o ramo: {company.SEGMENT_LABELS.get(payload.get('segment', ''), '')}"
    if action.type == "whatsapp_reply":
        # Nunca o texto nem o nome do cliente (texto de fora): só o rótulo feito pelo código a partir do número.
        return f"Responder no WhatsApp ao {_whatsapp_label(action)}"
    return action.type


def _whatsapp_label(action: MiraAction) -> str:
    """"cliente final 1234", pela conversa da ação (sempre desta empresa); sem ela, "cliente"."""
    from app.models.customer_conversation import CustomerConversation  # aqui: o WhatsApp é da migração 0027
    from app.services.whatsapp import accounts

    db = object_session(action)
    conversation_id = (action.payload or {}).get("conversationId")
    if db is None or not isinstance(conversation_id, int) or isinstance(conversation_id, bool):
        return "cliente"
    conversation = db.get(CustomerConversation, conversation_id)
    if conversation is None or conversation.workspace_id != action.workspace_id:
        return "cliente"
    return accounts.customer_label(conversation.customer_phone)


def effect_alive(db: Session, action: MiraAction, payload: dict[str, Any] | None = None) -> bool:
    """O que a ação fez ainda vale? Decide se o mesmo pedido, repetido na mesma conversa, reaproveita a ação (sem fazer
    nada de novo) ou vira outra ação, que faz de novo. `payload` é o do pedido de agora (o guardado perde o texto
    quando a informação é apagada).

    Desfeita ou descartada: não vale. Esperando o dono, em andamento ou com falha: vale (o cartão é o mesmo; a falha é
    tentada de novo). Feita: o lembrete continua aberto; a informação anotada continua no Cérebro (nem apagada nem
    trocada); a informação apagada continua fora; o ramo confirmado continua o mesmo."""
    if action.status in ("undone", "dismissed"):
        return False
    if action.status == "failed" and action.level == "N2" and action.decided_at is None:
        return False  # o cartão nem nasceu (a informação não estava lá): o pedido de agora é conferido de novo
    if action.status != "executed":
        return True
    result = action.result or {}
    if action.type in REMINDER_ACTION_TYPES:
        reminder_id = result.get("reminderId")
        reminder = db.get(OwnerReminder, reminder_id) if isinstance(reminder_id, str) else None
        return reminder is not None and reminder.workspace_id == action.workspace_id and reminder.status == "open"
    if action.type in FACT_ACTION_TYPES:
        fact_id = result.get("factId")
        fact = db.get(BrainFact, fact_id) if isinstance(fact_id, int) and not result.get("redacted") else None
        return fact is not None and fact.workspace_id == action.workspace_id and fact.status in CURRENT_FACT_STATUSES
    if action.type == "forget_fact":
        wanted = payload if payload is not None else (action.payload or {})
        fact_id = wanted.get("factId")
        if isinstance(fact_id, int) and not isinstance(fact_id, bool):
            fact = db.get(BrainFact, fact_id)
            # O pedido de agora achou uma informação que existe: ela voltou (o dono ensinou de novo), apagar de novo.
            return not (fact is not None and fact.workspace_id == action.workspace_id and fact.status == "confirmed")
        try:
            _find_fact(db, action.workspace_id, wanted.get("match"), wanted.get("key"), exact_only=True)
        except _FactMissing:
            return True  # continua fora do Cérebro
        except ActionFailed:
            return False
        return False  # a informação voltou (o dono ensinou de novo): apagar de novo
    if action.type == "confirm_segment":
        workspace = db.get(Workspace, action.workspace_id)
        return workspace is not None and workspace.segment == (action.payload or {}).get("segment")
    return True


# ---------- Cérebro: anotar, corrigir, apagar ----------

def _source_ref(action: MiraAction) -> str | None:
    if action.thread_id and action.message_id:
        ref = f"thread:{action.thread_id}/message:{action.message_id}"
        # Cartão aprovado: a informação não saiu das palavras do dono; ele aprovou o texto que a Mira mostrou.
        return f"{ref}{APPROVED_SUFFIX}" if action.level == "N2" and action.decided_at is not None else ref
    return None


def _plain_text(text: str) -> str:
    return " ".join(untrusted.fold(text).split())


def _find_fact(
    db: Session, workspace_id: int, match: str | None, key: str | None, *, exact_only: bool = False
) -> BrainFact:
    """A informação que o dono quer mudar: pelo lugar (key) ou pelo texto igual ao do Cérebro (ou pelo parecido,
    quando só um parece). Num lugar que é lista, o lugar só basta quando a lista tem um item; com mais, vale o texto
    (e, sem ele, a Mira pergunta qual). `exact_only` (apagar): só o lugar ou o texto igual, sem diferença de acento,
    maiúsculas e espaços; nada de "parecido"."""
    facts = brain.current_facts(db, workspace_id, statuses=("confirmed",))
    found: BrainFact | None = None
    if key:
        place = brain.list_place(key)
        if place == key:
            keyed = [fact for fact in facts if brain.list_place(fact.key) == place]
        else:
            keyed = [fact for fact in facts if fact.key == key]
        if len(keyed) == 1:
            found = keyed[0]
        elif len(keyed) > 1 and not match:
            raise ActionFailed(FACT_AMBIGUOUS)
    if found is None and match:
        target = match.casefold()
        exact = [fact for fact in facts if fact.text.casefold() == target]
        if not exact:
            plain = _plain_text(match)
            exact = [fact for fact in facts if _plain_text(fact.text) == plain]
        if len(exact) > 1:
            raise ActionFailed(FACT_AMBIGUOUS)
        if exact_only:
            near = exact
        else:
            near = exact or [fact for fact in facts if target in fact.text.casefold() or fact.text.casefold() in target]
        if len(near) > 1:
            raise ActionFailed(FACT_AMBIGUOUS)
        found = near[0] if near else None
    if found is None:
        raise _FactMissing(FACT_NOT_FOUND)
    if found.layer not in TEACHABLE_LAYERS:
        raise ActionFailed(FACT_FROM_ROUTINE)
    return found


def resolve_fact(
    db: Session, workspace_id: int, match: str | None, key: str | None, *, exact_only: bool = False
) -> BrainFact:
    """A informação de um pedido de corrigir ou apagar, achada antes de o cartão nascer (o cartão mostra o texto exato
    e o executor mexe só nela). Levanta ActionFailed com a mensagem para o dono."""
    return _find_fact(db, workspace_id, match, key, exact_only=exact_only)


def _target_fact(db: Session, action: MiraAction, *, exact_only: bool) -> BrainFact:
    """A informação de uma ação de corrigir ou apagar: a que o cartão mostrou (factId e o texto dela), se o pedido
    guardou; senão (ações de antes), pelo texto ou pelo lugar."""
    payload = action.payload or {}
    fact_id = payload.get("factId")
    if isinstance(fact_id, int) and not isinstance(fact_id, bool):
        fact = db.get(BrainFact, fact_id)
        if fact is None or fact.workspace_id != action.workspace_id:
            raise _FactMissing(FACT_NOT_FOUND)
        if fact.status != "confirmed" or (payload.get("match") and fact.text != payload["match"]):
            raise ActionFailed(FACT_CHANGED)
        if fact.layer not in TEACHABLE_LAYERS:
            raise ActionFailed(FACT_FROM_ROUTINE)
        return fact
    return _find_fact(db, action.workspace_id, payload.get("match"), payload.get("key"), exact_only=exact_only)


def _learned_result(outcome: brain.LearnResult) -> dict[str, Any]:
    fact = outcome.fact
    assert fact is not None
    result: dict[str, Any] = {"factId": fact.id, "layer": fact.layer, "outcome": outcome.outcome}
    if outcome.replaced is not None:
        result["replacedId"] = outcome.replaced.id
    if outcome.outcome == "unchanged":
        result["undoable"] = False  # nada foi gravado: desfazer apagaria o que já existia antes
    return result


@executor("remember_fact")
def _remember_fact(db: Session, action: MiraAction) -> ExecutionResult:
    payload = action.payload or {}
    try:
        outcome = brain.learn(
            db,
            action.workspace_id,
            layer=payload.get("layer", ""),
            text=payload.get("text", ""),
            key=payload.get("key"),
            source_type="owner",  # o dono contou: vale como dele e confirma na hora
            source_ref=_source_ref(action),
            actor="agent",
        )
    except brain.FactLocked as exc:
        raise ActionFailed(FACT_FROM_ROUTINE) from exc
    except brain.LayerFull as exc:
        raise ActionFailed(FACT_LAYER_FULL) from exc
    except ValueError as exc:
        raise ActionFailed("Não entendi o que anotar. Me conta de novo?") from exc
    fact = outcome.fact
    assert fact is not None
    if outcome.outcome == "unchanged":
        receipt = f"Isso eu já sabia: {fact.text}"
    elif outcome.outcome == "superseded":
        receipt = f"Atualizei no Cérebro: {fact.text}"
    else:
        receipt = f"Anotei no Cérebro: {fact.text}"
    return ExecutionResult(receipt=receipt, result=_learned_result(outcome))


def _record_correction(db: Session, workspace_id: int, old_source: str, fact: BrainFact) -> None:
    record_signal(db, workspace_id, kind="fact_corrected", ref=f"fact:{fact.id}", reason=old_source, value=fact.layer)


@executor("correct_fact")
def _correct_fact(db: Session, action: MiraAction) -> ExecutionResult:
    payload = action.payload or {}
    old = _target_fact(db, action, exact_only=False)
    old_source = old.source
    try:
        outcome = brain.correct(
            db, action.workspace_id, old.id, text=payload.get("text", ""), actor="agent", source_ref=_source_ref(action)
        )
    except brain.FactLocked as exc:
        raise ActionFailed(FACT_FROM_ROUTINE) from exc
    except brain.DuplicateFact as exc:
        raise ActionFailed(FACT_DUPLICATE) from exc
    except (brain.FactNotFound, ValueError) as exc:
        raise ActionFailed(FACT_NOT_FOUND) from exc
    fact = outcome.fact
    assert fact is not None
    if outcome.outcome == "unchanged":
        return ExecutionResult(receipt=f"Já estava assim no Cérebro: {fact.text}", result=_learned_result(outcome))
    _record_correction(db, action.workspace_id, old_source, fact)
    return ExecutionResult(receipt=f"Corrigi no Cérebro: {fact.text}", result=_learned_result(outcome))


@executor("forget_fact")
def _forget_fact(db: Session, action: MiraAction) -> ExecutionResult:
    payload = dict(action.payload or {})
    fact = _target_fact(db, action, exact_only=True)
    layer, source = fact.layer, fact.source
    texts = _texts_of(db, fact)
    try:
        brain.forget(db, action.workspace_id, fact.id, actor="owner" if action.decided_at else "agent")
    except brain.FactLocked as exc:
        raise ActionFailed(FACT_FROM_ROUTINE) from exc
    except brain.FactNotFound as exc:
        raise ActionFailed(FACT_NOT_FOUND) from exc
    # Apagar é de verdade (decisão D5): o texto sai do pedido guardado, dos recibos e cartões, das mensagens e dos
    # títulos das conversas, das notas guardadas para a IA, dos avisos e do resumo do Início.
    payload["match"] = None
    action.payload = payload
    record_signal(db, action.workspace_id, kind="fact_deleted", reason=source, value=layer)
    forget_everywhere(db, action.workspace_id, texts)
    return ExecutionResult(
        receipt=f"Apaguei do Cérebro uma informação de {LAYER_TITLES[layer]}",
        result={"layer": layer, "undoable": False},
    )


def _blank_fact_text(action: MiraAction, receipt: str) -> None:
    payload = dict(action.payload or {})
    for field in ("text", "match"):
        if field in payload:
            payload[field] = None
    action.payload = payload
    action.receipt = receipt


def _undo_fact(db: Session, action: MiraAction) -> str | None:
    """Desfaz a anotação (ou a correção): a informação nova sai do Cérebro e, se ela tinha tomado o lugar de outra,
    a antiga volta a valer. O texto sai do recibo e do pedido guardado."""
    result = action.result or {}
    fact_id, replaced_id = result.get("factId"), result.get("replacedId")
    fact = db.get(BrainFact, fact_id) if isinstance(fact_id, int) else None
    if fact is None or fact.workspace_id != action.workspace_id:
        raise ActionFailed(FACT_GONE)
    if fact.status not in CURRENT_FACT_STATUSES:
        raise ActionFailed(FACT_CHANGED)
    layer = fact.layer
    restored = db.get(BrainFact, replaced_id) if isinstance(replaced_id, int) else None
    if restored is not None and (
        restored.workspace_id != action.workspace_id
        or restored.status != "superseded"
        or restored.superseded_by_id != fact.id
    ):
        restored = None
    if restored is not None:
        restored.superseded_by_id = None  # solta do novo antes de apagá-lo (apagar leva junto as versões antigas)
        db.flush()
    texts = [text for text in _texts_of(db, fact) if restored is None or text != restored.text]
    brain.erase_fact(db, action.workspace_id, fact)
    if restored is not None:
        restored.status, restored.valid_to = "confirmed", None
        db.flush()
    _blank_fact_text(action, "Anotação desfeita")
    forget_everywhere(db, action.workspace_id, texts, everywhere=False)
    return f"Anotação desfeita no Cérebro: {LAYER_TITLES[layer]}"


_UNDO["remember_fact"] = _undo_fact
_UNDO["correct_fact"] = _undo_fact


def _texts_of(db: Session, fact: BrainFact) -> list[str]:
    """O texto da informação e o das versões antigas dela (tudo que apagar leva junto)."""
    older = db.scalars(select(BrainFact.text).where(BrainFact.superseded_by_id == fact.id))
    return [fact.text, *older]


def forget_everywhere(db: Session, workspace_id: int, texts: list[str], *, everywhere: bool = True) -> None:
    """Depois de apagar informações do Cérebro (decisão D5): o texto delas (e os contatos, chaves e números longos que
    ele carregava) sai de todo lugar onde a IA ou o arquivo de dados do dono ainda o veriam. Os recibos e pedidos das
    anotações dela perdem o texto; nas outras ações (em qualquer estado, as que falharam também), nas mensagens do dono
    e da Mira, nos títulos e nas notas das conversas, nos avisos, nos lembretes, nas rotinas, nas lacunas, nos sinais e
    no Histórico, o trecho vira "[apagado a seu pedido]"; o resumo guardado do Início sai. Quem apaga por outro caminho
    (a tela Cérebro) deve chamar isto com os textos apagados.

    `everywhere=False` (o "Desfazer" de uma anotação, que não é um pedido de apagar): só os pedidos e recibos das
    anotações e as notas e dados guardados para a IA perdem o texto; as mensagens da conversa ficam como estão.

    Nos dois casos, o aprendizado não traz de volta o que saiu (docs/MIRA_IA_EVOLUCAO.md): os pedidos da empresa que
    ainda estão num lote são descartados (a resposta que chegar não é aplicada), a rodada do Sono da Mira em andamento
    é cancelada e os cartões da noite que apontam para uma informação que não vale mais são dispensados."""
    from app.services.business import conversation  # aqui: conversation usa os formatos deste módulo

    redact_forgotten(db, workspace_id)
    _forget_in_learning(db, workspace_id)
    patterns = untrusted.erase_patterns(texts, pieces=everywhere)
    if not patterns:
        return
    if not everywhere:
        conversation.scrub_conversations(db, workspace_id, patterns, saved_data_only=True)
        return
    _erase_in_actions(db, workspace_id, patterns)
    conversation.scrub_conversations(db, workspace_id, patterns)
    _erase_in_records(db, workspace_id, patterns)
    _drop_photos(db, workspace_id, patterns)


def _forget_in_learning(db: Session, workspace_id: int) -> None:
    """Pedidos em lote, rodadas do Sono da Mira e cartões da noite (tabelas da migração 0025). Nenhum deles guarda
    texto: o que podia voltar era a resposta de um pedido feito antes de a informação sair."""
    from app.services.business import batches, learning  # aqui: o aprendizado registra cartões por este módulo

    batches.discard_pending(db, workspace_id)
    learning.cancel_open_runs(db, workspace_id, reason="forgotten")
    learning.dismiss_stale_cards(db, workspace_id)


def _drop_photos(db: Session, workspace_id: int, patterns: list[Any]) -> None:
    """As fotos guardadas do Cérebro que ainda têm um pedaço do que foi apagado (o telefone num lembrete, numa foto de
    antes da informação) saem: a conversa que tinha uma delas congelada tira outra na próxima mensagem, e o arquivo de
    dados do dono não as leva."""
    stale = [
        snapshot.id
        for snapshot in db.scalars(select(BrainSnapshot).where(BrainSnapshot.workspace_id == workspace_id))
        if untrusted.has_any(snapshot.text, patterns)
    ]
    if not stale:
        return
    db.execute(
        update(AgentThread)
        .where(AgentThread.workspace_id == workspace_id, AgentThread.snapshot_id.in_(stale))
        .values(snapshot_id=None)
    )
    db.execute(delete(BrainSnapshot).where(BrainSnapshot.workspace_id == workspace_id, BrainSnapshot.id.in_(stale)))
    db.flush()


def _retire_reply_with_erased_fact(db: Session, action: MiraAction, patterns: list[Any]) -> None:
    """Um cartão de resposta a cliente que ainda espera o dono e cujo texto usa a informação apagada: trocar o trecho
    por "[apagado a seu pedido]" e deixar o "Enviar" valendo mandaria ao cliente um texto que o dono nunca viu. O
    cartão sai antes ("failed", com WHATSAPP_FACT_ERASED), num UPDATE que só passa se ele ainda espera no banco; quem
    chama só limpa o texto depois disso, quando nenhum envio pode mais sair dele. Se o cartão já não esperava (o dono
    aprovou nesse meio-tempo), fica como sempre foi: o texto guardado perde o trecho."""
    if action.type != "whatsapp_reply" or action.status != "pending":
        return
    if not untrusted.has_any((action.payload or {}).get("text"), patterns):
        return
    mark_failed(db, action, WHATSAPP_FACT_ERASED)


def _erase_in_actions(db: Session, workspace_id: int, patterns: list[Any]) -> None:
    for action in db.scalars(select(MiraAction).where(MiraAction.workspace_id == workspace_id)):
        _retire_reply_with_erased_fact(db, action, patterns)
        payload, receipt, result = action.payload, action.receipt, action.result
        if untrusted.has_any(payload, patterns):
            action.payload = untrusted.erase_in(dict(payload or {}), patterns)
        if receipt and untrusted.has_any(receipt, patterns):
            action.receipt = untrusted.erase_in(receipt, patterns)[:MAX_RECEIPT_LENGTH]
        if result and untrusted.has_any(result, patterns):
            action.result = untrusted.erase_in(dict(result), patterns)
    db.flush()


def _erase_in_records(db: Session, workspace_id: int, patterns: list[Any]) -> None:
    """O que mais pode ter guardado o texto: avisos, lembretes, rotinas, lacunas, sinais, Histórico e o resumo do
    Início (este sai inteiro: a próxima abertura escreve outro)."""
    from app.models.agent_activity import AgentActivity
    from app.models.agent_notice import AgentNotice
    from app.models.business_brain import AgentAutomation, BrainGap

    columns: list[tuple[Any, tuple[str, ...]]] = [
        (AgentNotice, ("title", "body")),
        (OwnerReminder, ("title", "payee", "note")),
        (AgentAutomation, ("title", "description", "schedule")),
        (BrainGap, ("question",)),
        (MiraSignal, ("value", "ref")),
        (AgentActivity, ("summary",)),
    ]
    for model, names in columns:
        for row in db.scalars(select(model).where(model.workspace_id == workspace_id)):
            for name in names:
                value = getattr(row, name)
                if isinstance(value, str) and untrusted.has_any(value, patterns):
                    column = model.__table__.columns[name]
                    limit = getattr(column.type, "length", None)
                    new = untrusted.erase_in(value, patterns)
                    setattr(row, name, new[:limit] if limit else new)
    account = db.scalar(select(Account).where(Account.workspace_id == workspace_id))
    if account is not None and account.watch_brief:
        account.watch_brief = None
        account.watch_brief_at = None
    db.flush()


def redact_forgotten(db: Session, workspace_id: int) -> int:
    """Tira o texto dos pedidos e recibos de anotações cuja informação já não existe no Cérebro (o dono apagou).
    Quem apaga uma informação por outro caminho (a tela Cérebro) deve chamar isto também."""
    db.flush()
    rows = list(
        db.scalars(
            select(MiraAction).where(MiraAction.workspace_id == workspace_id, MiraAction.type.in_(FACT_ACTION_TYPES))
        )
    )
    # As desfeitas já perderam o texto no próprio "Desfazer" (e o recibo delas diz "Anotação desfeita").
    pending = [
        row
        for row in rows
        if row.status != "undone"
        and isinstance((row.result or {}).get("factId"), int)
        and not (row.result or {}).get("redacted")
    ]
    if not pending:
        return 0
    alive = set(db.scalars(select(BrainFact.id).where(BrainFact.id.in_({row.result["factId"] for row in pending}))))
    redacted = 0
    for row in pending:
        result = row.result or {}
        if result["factId"] not in alive:
            _blank_fact_text(row, "Informação apagada do Cérebro")
            row.result = {**result, "redacted": True, "undoable": False}
            redacted += 1
    db.flush()
    return redacted


def correct_action(db: Session, workspace_id: int, action_id: str, *, text: str) -> MiraAction:
    """O "Corrigir" do recibo de uma anotação: corrige a informação no Cérebro (a antiga vira histórico) e o recibo
    passa a dizer o texto certo. Levanta ActionNotFound e ActionStateError (mensagem em pt-BR)."""
    action = get_action(db, workspace_id, action_id)
    if action.type not in FACT_ACTION_TYPES or action.status != "executed":
        raise ActionStateError("Essa ação não tem o que corrigir.")
    result = action.result or {}
    fact_id = result.get("factId")
    fact = db.get(BrainFact, fact_id) if isinstance(fact_id, int) else None
    if fact is None or fact.workspace_id != workspace_id:
        raise ActionStateError(FACT_GONE)
    if fact.status not in CURRENT_FACT_STATUSES:
        raise ActionStateError(FACT_CHANGED)
    old_source = fact.source
    try:
        outcome = brain.correct(db, workspace_id, fact.id, text=text, actor="owner")
    except brain.FactLocked as exc:
        raise ActionStateError(FACT_FROM_ROUTINE) from exc
    except brain.DuplicateFact as exc:
        raise ActionStateError(FACT_DUPLICATE) from exc
    except (brain.FactNotFound, ValueError) as exc:
        raise ActionStateError(FACT_NOT_FOUND) from exc
    if outcome.outcome == "unchanged" or outcome.fact is None:
        return action
    _record_correction(db, workspace_id, old_source, outcome.fact)
    # "Desfazer" continua valendo: tira a versão corrigida (e a anotada) e devolve o que havia antes da anotação.
    action.result = {**result, "factId": outcome.fact.id, "outcome": "corrected", "undoable": True}
    action.payload = {**(action.payload or {}), "text": outcome.fact.text}
    action.receipt = f"Corrigi no Cérebro: {outcome.fact.text}"[:MAX_RECEIPT_LENGTH]
    action.updated_at = now_utc()
    db.flush()
    return action


# ---------- lembretes e contas a pagar do dono ----------

def _reminder_receipt(reminder: Any) -> str:
    when = format_when(reminder.due_at)
    repeat = repeat_label(reminder.repeat, reminder.due_at, reminder.repeat_day)
    tail = f" · {repeat}" if repeat else ""
    if reminder.kind == "payable":
        amount = f" · {format_brl(reminder.amount_cents)}" if reminder.amount_cents is not None else ""
        return f"Conta a pagar marcada: {reminder.title}{amount} · {when}{tail}"
    return f"Lembrete marcado: {reminder.title} · {when}{tail}"


def _create_reminder(db: Session, action: MiraAction, kind: str) -> ExecutionResult:
    payload = action.payload or {}
    due = parse_due(payload.get("dueAt"))
    if due is None:
        raise ActionFailed(BAD_DATE)
    try:
        reminder = reminders.create(
            db,
            action.workspace_id,
            title=payload.get("title", ""),
            due_at=due,
            kind=kind,
            repeat=payload.get("repeat") or "none",
            repeat_day=payload.get("repeatDay"),
            amount_cents=payload.get("amountCents"),
            payee=payload.get("payee"),
            source_action_id=action.id,
            actor="agent",
        )
    except reminders.InvalidReminder as exc:
        raise ActionFailed(str(exc)) from exc
    except ValueError as exc:
        raise ActionFailed("Não consegui marcar esse lembrete. Me conta de novo?") from exc
    return ExecutionResult(
        receipt=_reminder_receipt(reminder), result={"reminderId": reminder.id, "dueAt": reminder.due_at.isoformat()}
    )


def _undo_reminder(db: Session, action: MiraAction) -> str | None:
    reminder_id = (action.result or {}).get("reminderId")
    try:
        reminder = reminders.get(db, action.workspace_id, reminder_id)
    except reminders.ReminderNotFound as exc:
        raise ActionFailed("Esse lembrete já foi apagado.") from exc
    if reminder.status != "open":
        raise ActionFailed(REMINDER_NOT_OPEN)
    reminders.cancel(db, action.workspace_id, reminder.id)
    return "Conta a pagar desfeita" if reminder.kind == "payable" else "Lembrete desfeito"


@executor("create_reminder", undo=_undo_reminder)
def _create_owner_reminder(db: Session, action: MiraAction) -> ExecutionResult:
    return _create_reminder(db, action, "reminder")


@executor("create_payable", undo=_undo_reminder)
def _create_owner_payable(db: Session, action: MiraAction) -> ExecutionResult:
    return _create_reminder(db, action, "payable")


# ---------- o que falta, abrir tela, confirmar o ramo ----------

def _job_requirements(db: Session, account: Account, job: str) -> tuple[list[dict[str, Any]], str | None, str | None]:
    """(itens do cartão, a frase do que falta, o título do trabalho), pelo roteiro do ramo da empresa (F1.2)."""
    if job == "other":
        return [], None, None
    from app.services.business import requirements as job_requirements

    try:
        status = job_requirements.job_status(db, account, job)
    except job_requirements.UnknownJob:
        return [], None, None
    return job_requirements.action_items(db, account, job), status.summary, status.job.title


@executor("show_requirements")
def _show_requirements(db: Session, action: MiraAction) -> ExecutionResult:
    payload = action.payload or {}
    job = known_job(payload.get("job"))
    items, summary, title = _job_requirements(db, _account(db, action.workspace_id), job)
    known = title is not None
    goal = payload.get("goal") or (title[:1].lower() + title[1:] if title else REQUIREMENT_JOBS.get(job, "isso"))
    return ExecutionResult(
        receipt=summary if known and summary else f"Ainda não sei fazer isso: {goal}",
        result={
            "job": job,
            "goal": goal,
            "title": title,
            "items": items,
            "summary": summary,
            "ready": known and all(item["status"] == "ok" for item in items),
            "known": known,
        },
    )


@executor("open_screen")
def _open_screen(db: Session, action: MiraAction) -> ExecutionResult:
    screen = SCREENS.get((action.payload or {}).get("screen", ""))
    if screen is None:
        raise ActionFailed("Não achei essa tela.")
    return ExecutionResult(
        receipt=f"Abrir {screen.title}", result={"screen": screen.id, "path": screen.path, "title": screen.title}
    )


@executor("confirm_segment")
def _confirm_segment(db: Session, action: MiraAction) -> ExecutionResult:
    segment = (action.payload or {}).get("segment", "")
    try:
        company.set_segment(db, _account(db, action.workspace_id), segment, source="mira")
    except company.InvalidSegment as exc:
        raise ActionFailed("Não conheço esse ramo.") from exc
    label = company.SEGMENT_LABELS[segment]
    return ExecutionResult(receipt=f"Ramo confirmado: {label}", result={"segment": segment, "label": label})


def note_interest(db: Session, workspace_id: int, action_id: str) -> MiraAction:
    """"Quero quando ficar pronto" no cartão do que falta: um sinal (só o código do trabalho), uma vez por cartão.
    A equipe usa esses sinais para decidir o que vem primeiro; nada avisa o dono sozinho."""
    action = get_action(db, workspace_id, action_id)
    if action.type != "show_requirements" or action.status != "executed":
        raise ActionStateError("Esse cartão não tem esse pedido.")
    result = action.result or {}
    if result.get("interested"):
        return action
    record_signal(db, workspace_id, kind="feature_interest", ref=f"action:{action.id}", value=result.get("job"))
    action.result = {**result, "interested": True}
    action.updated_at = now_utc()
    db.flush()
    return action


# ---------- WhatsApp: a resposta a um cliente, depois do ok do dono ----------

# As frases do "Não deu" do cartão (docs/WHATSAPP_TESTE.md cita cada uma como está aqui). Um cartão que falhou não é
# enviado de novo: nenhuma promete "tente mais tarde".
WHATSAPP_SEND_FAILED = "Não consegui enviar pelo WhatsApp. Responda pelo celular."
WHATSAPP_NOT_IN_TEST_LIST = (
    "O WhatsApp recusou o envio: no número de teste, só recebe quem está na lista de destinatários. "
    "Responda pelo celular."
)
WHATSAPP_FACT_ERASED = "Essa resposta usava uma informação que você apagou. Responda pelo celular."
WHATSAPP_BAD_CARD = "Não achei essa resposta. Responda pelo celular."
# O código da Meta para "o destinatário não está na lista permitida" (o número de teste só fala com quem está nela;
# um celular cadastrado sem o nono dígito cai aqui também).
META_NOT_IN_ALLOWED_LIST = "131030"
# Respostas da Meta que não dizem se a mensagem saiu (cloud_api: 200 sem o id da mensagem, ou sem JSON).
META_UNCLEAR_ANSWERS = ("no_message_id", "invalid_response")


def _provider_failure(exc: Any) -> str:
    """A frase para o dono quando a Meta respondeu com erro. Erro do lado dela (5xx) ou resposta sem o id: ela pode
    ter aceitado a mensagem, então "não enviei" seria mentira e mandar de novo, duplicar."""
    if exc.status_code >= 500 or exc.error_code in META_UNCLEAR_ANSWERS:
        from app.services.whatsapp import outbox  # aqui: o WhatsApp é um pacote à parte

        return outbox.SEND_UNCERTAIN
    if exc.error_code == META_NOT_IN_ALLOWED_LIST:
        return WHATSAPP_NOT_IN_TEST_LIST
    return WHATSAPP_SEND_FAILED


@executor("whatsapp_reply")
def _whatsapp_reply(db: Session, action: MiraAction) -> ExecutionResult:
    """Manda exatamente o texto do cartão que o dono aprovou, pela saída do WhatsApp desta empresa (outbox.py: a janela
    de 24 horas, a conta e as chaves de envio de verdade são conferidas lá). Não tem "Desfazer": mensagem enviada não
    volta."""
    from app.services.whatsapp import cloud_api, outbox  # aqui: o WhatsApp é um pacote à parte

    payload = action.payload or {}
    conversation_id, text = payload.get("conversationId"), payload.get("text")
    if not isinstance(conversation_id, int) or isinstance(conversation_id, bool) or not isinstance(text, str):
        raise ActionFailed(WHATSAPP_BAD_CARD)
    if not text.strip():
        raise ActionFailed(WHATSAPP_BAD_CARD)
    try:
        sent = outbox.send_reply(
            db, workspace_id=action.workspace_id, conversation_id=conversation_id, text=text, action_id=action.id,
            # O que o cartão avisou ao dono: se dizia "Modo simulado" e agora sairia de verdade, a saída recusa.
            card_said_simulated=payload.get("simulated") is True,
        )
    except outbox.SendRefused as exc:
        raise ActionFailed(str(exc)) from exc
    except cloud_api.WhatsAppTransportError as exc:
        # Sem resposta da Meta, a mensagem pode ter saído: dizer "não enviei" seria mentir, e mandar de novo, duplicar.
        raise ActionFailed(outbox.SEND_UNCERTAIN) from exc
    except cloud_api.WhatsAppProviderError as exc:
        raise ActionFailed(_provider_failure(exc)) from exc
    except cloud_api.WhatsAppError as exc:
        raise ActionFailed(WHATSAPP_SEND_FAILED) from exc
    return ExecutionResult(
        receipt=sent.receipt,
        summary="Resposta simulada no WhatsApp" if sent.simulated else "Resposta enviada no WhatsApp",
        result={"customerMessageId": sent.customer_message_id, "simulated": sent.simulated, "undoable": False},
    )
