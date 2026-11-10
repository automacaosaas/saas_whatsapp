"""Ajudantes dos testes dos lotes (Batch API): um cliente falso da Anthropic que guarda os lotes em memória (nada sai
para a rede), resultados no formato da API, um KindHandler de mentira e as pontas da frente A (ai_router.batch_params,
ai_router.record_batch_usage e o orçamento) em versões falsas que seguem o contrato do anexo A.6."""

from __future__ import annotations  # FakeBatchAPI tem um método `list`, como a API

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.ai_batch import AIBatchItem
from app.models.ai_usage import AISpendCounter, AIUsage
from app.services.business import ai_budget, ai_router, batches, pricing
from app.services.business.batches import BuiltRequest, ItemResult
from app.utils.datetime_utils import now_utc

UTC = timezone.utc
_REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages/batches")
SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}},
    "required": ["answer"],
    "additionalProperties": False,
}


# ---------- o cliente falso da Batch API ----------

@dataclass
class RemoteBatch:
    id: str
    requests: list[dict[str, Any]]
    betas: list[str] | None
    created_at: datetime
    status: str = "in_progress"
    results: list[Any] = field(default_factory=list)
    ended_at: datetime | None = None
    deleted: bool = False

    def view(self) -> SimpleNamespace:
        total = len(self.requests)
        done = self.status == "ended"
        return SimpleNamespace(
            id=self.id,
            type="message_batch",
            processing_status=self.status,
            created_at=self.created_at,
            expires_at=self.created_at + timedelta(hours=24),
            ended_at=self.ended_at,
            request_counts=SimpleNamespace(
                processing=0 if done else total, succeeded=total if done else 0, errored=0, canceled=0, expired=0
            ),
        )


def status_error(cls: type[anthropic.APIStatusError], status: int, message: str = "erro") -> anthropic.APIStatusError:
    response = httpx2.Response(status, request=_REQUEST, headers={"request-id": "req_lote"})
    return cls(message, response=response, body=None)


def connection_error() -> anthropic.APIConnectionError:
    return anthropic.APIConnectionError(request=_REQUEST)


def timeout_error() -> anthropic.APITimeoutError:
    return anthropic.APITimeoutError(request=_REQUEST)


class FakeBatchAPI:
    """Faz o papel de client.beta.messages.batches. `fail_create` levanta na próxima criação (e a criação perdida,
    `lose_create`, cria o lote do lado de lá e levanta como se a resposta tivesse sumido)."""

    def __init__(self, clock: datetime | None = None) -> None:
        self.batches: dict[str, RemoteBatch] = {}
        self.clock = clock or datetime(2026, 11, 10, 5, 0, tzinfo=UTC)
        self.fail_create: BaseException | None = None
        self.lose_create: BaseException | None = None
        self.canceled: list[str] = []
        self.deleted: list[str] = []
        self.retrieved: list[str] = []
        self.listed = 0

    # --- a API ---
    def create(self, *, requests: list[dict[str, Any]], betas: list[str] | None = None, **_: Any) -> SimpleNamespace:
        if self.fail_create is not None:
            error, self.fail_create = self.fail_create, None
            raise error
        batch = RemoteBatch(
            id=f"msgbatch_{len(self.batches) + 1:04d}",
            requests=json.loads(json.dumps(list(requests))),
            betas=list(betas) if betas else None,
            created_at=self.clock,
        )
        self.batches[batch.id] = batch
        if self.lose_create is not None:
            error, self.lose_create = self.lose_create, None
            raise error
        return batch.view()

    def retrieve(self, batch_id: str, **_: Any) -> SimpleNamespace:
        self.retrieved.append(batch_id)
        batch = self.batches.get(batch_id)
        if batch is None or batch.deleted:
            raise status_error(anthropic.NotFoundError, 404, "não existe")
        return batch.view()

    def results(self, batch_id: str, **_: Any) -> list[Any]:
        batch = self.batches[batch_id]
        assert batch.status == "ended", "resultados só depois de terminar"
        return list(batch.results)

    def cancel(self, batch_id: str, **_: Any) -> SimpleNamespace:
        batch = self.batches[batch_id]
        self.canceled.append(batch_id)
        if batch.status == "in_progress":
            batch.status = "canceling"
        return batch.view()

    def delete(self, batch_id: str, **_: Any) -> SimpleNamespace:
        batch = self.batches.get(batch_id)
        if batch is None or batch.deleted:
            raise status_error(anthropic.NotFoundError, 404, "não existe")
        if batch.status != "ended":
            raise status_error(anthropic.BadRequestError, 400, "cancele antes de apagar")
        batch.deleted = True
        self.deleted.append(batch_id)
        return SimpleNamespace(id=batch_id, type="message_batch_deleted")

    def list(self, limit: int = 20, **_: Any) -> list[SimpleNamespace]:
        self.listed += 1
        alive = [b for b in self.batches.values() if not b.deleted]
        return [b.view() for b in sorted(alive, key=lambda b: b.created_at, reverse=True)]

    # --- para os testes ---
    def only(self) -> RemoteBatch:
        [batch] = self.batches.values()
        return batch

    def last(self) -> RemoteBatch:
        return list(self.batches.values())[-1]

    def finish(self, batch_id: str, results: list[Any]) -> None:
        batch = self.batches[batch_id]
        batch.status = "ended"
        batch.ended_at = self.clock
        batch.results = list(results)

    def custom_ids(self, batch_id: str) -> list[str]:
        return [request["custom_id"] for request in self.batches[batch_id].requests]


class FakeBatchClient:
    def __init__(self, api: FakeBatchAPI | None = None) -> None:
        self.api = api or FakeBatchAPI()
        self.beta = SimpleNamespace(messages=SimpleNamespace(batches=self.api))
        self.options: list[dict[str, Any]] = []

    def with_options(self, **options: Any) -> "FakeBatchClient":
        self.options.append(options)
        return self


# ---------- resultados no formato da API ----------

def message(
    payload: Any,
    *,
    model: str,
    stop_reason: str = "end_turn",
    input_tokens: int = 1_000,
    output_tokens: int = 200,
    cache_read: int = 0,
    message_id: str = "msg_lote",
) -> SimpleNamespace:
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    content = [] if stop_reason == "refusal" else [SimpleNamespace(type="text", text=text)]
    return SimpleNamespace(
        id=message_id,
        type="message",
        role="assistant",
        model=model,
        stop_reason=stop_reason,
        content=content,
        usage=SimpleNamespace(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_input_tokens=cache_read,
            cache_creation_input_tokens=0,
            service_tier="batch",
        ),
    )


def succeeded(custom_id: str, payload: Any = None, *, model: str, **extra: Any) -> SimpleNamespace:
    body = message({"answer": "ok"} if payload is None else payload, model=model, **extra)
    return SimpleNamespace(custom_id=custom_id, result=SimpleNamespace(type="succeeded", message=body))


def errored(custom_id: str, error_type: str) -> SimpleNamespace:
    error = SimpleNamespace(type="error", error=SimpleNamespace(type=error_type, message="erro do lote"))
    return SimpleNamespace(custom_id=custom_id, result=SimpleNamespace(type="errored", error=error))


def ended(custom_id: str, result_type: str) -> SimpleNamespace:
    """expired ou canceled."""
    return SimpleNamespace(custom_id=custom_id, result=SimpleNamespace(type=result_type))


# ---------- um tipo de lote de mentira ----------

class FakeOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str


class FakeHandler:
    """O KindHandler de um tipo de KIND_SPECS, com o pedido montado pelo ai_router de verdade."""

    output_model = FakeOutput

    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.version = "v1"
        self.fresh = True
        self.build_none: set[str] = set()
        self.build_error: set[str] = set()
        self.apply_error: set[str] = set()
        self.built: list[tuple[str, str]] = []  # (item, modelo pedido pelo ai_router)
        self.applied: list[tuple[str, str]] = []
        self.finished_items: list[tuple[str, str]] = []
        self.write_on_apply: Any = None  # um objeto que o apply grava antes de quebrar (para ver o SAVEPOINT)

    def build(self, db: Session, item: AIBatchItem) -> BuiltRequest | None:
        if item.id in self.build_error:
            raise RuntimeError("quebrou ao montar")
        if item.id in self.build_none:
            return None
        route = ai_router.route(item.task)
        self.built.append((item.id, route.model))
        kwargs = ai_router.request_kwargs(
            route,
            system_fixed="Instruções fixas do teste.",
            context="dados da empresa",
            messages=[{"role": "user", "content": "Organize."}],
            schema=SCHEMA,
        )
        return BuiltRequest(
            kwargs=kwargs, estimated_prompt_tokens=500, input_version=self.version, prompt_version="teste@1"
        )

    def is_fresh(self, db: Session, item: AIBatchItem) -> bool:
        return self.fresh and item.input_version == self.version

    def apply(self, db: Session, item: AIBatchItem, result: ItemResult) -> None:
        if self.write_on_apply is not None:
            db.add(self.write_on_apply)
            db.flush()
        if item.id in self.apply_error:
            raise RuntimeError("quebrou ao aplicar")
        assert result.result_type == "succeeded" and result.parsed is not None
        self.applied.append((item.id, result.parsed.answer))

    def finished(self, db: Session, item: AIBatchItem) -> None:
        self.finished_items.append((item.id, item.status))


# ---------- a frente A, falsa (contrato do anexo A.6) ----------

@dataclass
class FakePlatform:
    """ai_budget e as duas pontas do roteador, como o contrato descreve, com o que o teste quiser mudar."""

    allowed: bool = True
    reason: str = "daily_cap"
    level: str = "ok"
    trips: list[tuple[int, str, str]] = field(default_factory=list)
    usage_calls: list[dict[str, Any]] = field(default_factory=list)
    params_calls: list[dict[str, Any]] = field(default_factory=list)
    allowed_calls: list[dict[str, Any]] = field(default_factory=list)

    def background_allowed(self, db, *, workspace_id, plan, ceiling_micro, now=None) -> ai_budget.BudgetCheck:
        self.allowed_calls.append({"workspace_id": workspace_id, "plan": plan, "ceiling_micro": ceiling_micro})
        if not settings.ai_background_active:
            return ai_budget.BudgetCheck(False, self.level, "kill_switch")
        if self.level in ("soft_stop", "hard_stop"):
            return ai_budget.BudgetCheck(False, self.level, self.level)
        return ai_budget.BudgetCheck(self.allowed, self.level, None if self.allowed else self.reason)

    def check(self, db, *, task, plan, origin, now=None) -> ai_budget.BudgetCheck:
        if origin == "background" and not settings.ai_background_active:
            return ai_budget.BudgetCheck(False, self.level, "kill_switch")
        if self.level in ("soft_stop", "hard_stop"):
            return ai_budget.BudgetCheck(False, self.level, self.level)
        return ai_budget.BudgetCheck(True, self.level)

    def level_of(self, db, *, now=None) -> str:
        return self.level

    def trip(self, minutes, *, reason, now=None, scope="all") -> None:
        self.trips.append((minutes, reason, scope))

    def batch_params(self, kwargs, *, estimated_prompt_tokens=None) -> ai_router.BatchParams:
        self.params_calls.append({"kwargs": kwargs, "estimated_prompt_tokens": estimated_prompt_tokens})
        if kwargs.get("stream") or not kwargs.get("max_tokens"):
            raise ValueError("stream ou max_tokens 0 não vão num lote")
        if kwargs.get("model") == "claude-haiku-5-5" and (estimated_prompt_tokens or 0) > ai_router.HAIKU_BATCH_PROMPT_LIMIT:
            raise ValueError("pedido grande demais para o Haiku num lote")
        params = {key: value for key, value in kwargs.items() if key not in ("fallbacks", "betas", "stream")}
        betas = tuple(beta for beta in kwargs.get("betas") or () if beta != ai_router.FALLBACK_BETA)
        return ai_router.BatchParams(params=params, betas=betas)

    def record_batch_usage(
        self, db, *, workspace_id, task, model_requested, effort, message, outcome, prompt_version=None,
        playbook_version=None, latency_ms=None,
    ) -> int:
        self.usage_calls.append({"workspace_id": workspace_id, "task": task, "model": model_requested,
                                 "effort": effort, "outcome": outcome, "message": message})
        usage = pricing.usage_from_api(getattr(message, "usage", None))
        served = getattr(message, "model", None)
        priced = served if served in pricing.PRICES else model_requested
        cost = (pricing.cost_micro_usd(priced, usage, batch=True) or 0) if message is not None else 0
        db.add(
            AIUsage(
                workspace_id=workspace_id, task=task, tier=ai_router.TASK_TIERS.get(task, "fast"), effort=effort,
                model_requested=model_requested, model_served=served if message is not None else None,
                request_id=getattr(message, "id", None), input_tokens=usage.input, output_tokens=usage.output,
                cache_read_tokens=usage.cache_read, batch=True, cost_micro_usd=cost, prompt_version=prompt_version,
                playbook_version=playbook_version, stop_reason=getattr(message, "stop_reason", None),
                outcome=outcome, latency_ms=latency_ms, origin="background", created_at=now_utc(),
            )
        )
        if cost:
            for scope in ("all", "background"):
                counter = db.query(AISpendCounter).filter_by(period="2026-11", scope=scope).one_or_none()
                if counter is None:
                    db.add(AISpendCounter(period="2026-11", scope=scope, micro_usd=cost))
                else:
                    counter.micro_usd += cost
        db.flush()
        return cost


def install_platform(monkeypatch, platform: FakePlatform | None = None) -> FakePlatform:
    platform = platform or FakePlatform()
    monkeypatch.setattr(ai_budget, "background_allowed", platform.background_allowed)
    monkeypatch.setattr(ai_budget, "check", platform.check)
    monkeypatch.setattr(ai_budget, "level", platform.level_of)
    monkeypatch.setattr(ai_budget, "trip", platform.trip)
    monkeypatch.setattr(ai_router, "batch_params", platform.batch_params)
    monkeypatch.setattr(ai_router, "record_batch_usage", platform.record_batch_usage)
    return platform


def background_on(monkeypatch) -> None:
    """A chave mestra de segundo plano e uma chave de mentira (o cliente é sempre o falso)."""
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste-sem-valor")
    monkeypatch.setattr(settings, "anthropic_background_api_key", "")
    monkeypatch.setattr(batches, "make_client", _no_real_client)


def _no_real_client(*_args: Any, **_kwargs: Any) -> Any:
    raise AssertionError("os testes nunca criam o cliente de verdade da Anthropic")
