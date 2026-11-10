"""O cliente da IA durante a avaliação, sempre no lugar de `ai_router.make_client` (o mesmo ponto que os testes do app
usam): o app monta o pedido do jeito de sempre e só a resposta muda de origem.

- `LiveSource`: chama a API de verdade, com o mesmo cliente do app (mesmos tempos de espera e novas tentativas do SDK).
  Só na rodada paga. Confere se quem respondeu foi o modelo pedido.
- `ReplaySource`: repete as respostas gravadas numa rodada paga (de graça, sem rede).
- `ScriptedSource`: responde com saídas escritas à mão (o autoteste dos avaliadores; nunca vira nota da IA).
- `NoNetworkSource`: para o modo demonstração e para a estimativa: qualquer chamada é um erro.

Cada chamada fica num `CallLog` do caso (uma thread por caso): o pedido (só o resumo e o hash), a resposta, o erro e o
tempo. É dele que saem o trace, a gravação, o custo e o modelo de cada linha.
"""

import hashlib
import json
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2

from app.services.business import ai_router, pricing

_local = threading.local()
_FAKE_REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
_ZERO_USAGE = {
    "input_tokens": 0,
    "output_tokens": 0,
    "cache_read_input_tokens": 0,
    "cache_creation_input_tokens": 0,
}


class HarnessError(Exception):
    """Falha do executor (não do modelo): vai para errors.jsonl e nunca vira nota."""

    failure_class = "harness_error"


class ReplayMismatch(HarnessError):
    failure_class = "replay_mismatch"


class ServingSubstitution(HarnessError):
    """Quem respondeu não foi o modelo pedido. A resposta veio (e foi cobrada): fica guardada para a conta do gasto."""

    failure_class = "serving_substitution"

    def __init__(self, message: str, response: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.response_dump = response


class NetworkBlocked(HarnessError):
    failure_class = "network_blocked"


# ---------- o pedido ----------


def _scrub(value: Any) -> Any:
    """O pedido sem os bytes dos arquivos (no lugar, o hash deles): para o hash e para guardar."""
    if isinstance(value, dict):
        if value.get("type") == "base64" and isinstance(value.get("data"), str):
            digest = hashlib.sha256(value["data"].encode("ascii", "replace")).hexdigest()
            return {**{k: v for k, v in value.items() if k != "data"}, "data": f"sha256:{digest}"}
        return {key: _scrub(item) for key, item in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [_scrub(item) for item in value]
    return value


def request_sha(kwargs: dict[str, Any]) -> str:
    canonical = json.dumps(_scrub(kwargs), ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def request_summary(kwargs: dict[str, Any]) -> dict[str, Any]:
    output = kwargs.get("output_config") or {}
    return {
        "model": kwargs.get("model"),
        "max_tokens": kwargs.get("max_tokens"),
        "effort": output.get("effort"),
        "tools": [tool.get("name") or tool.get("type") for tool in kwargs.get("tools") or []],
        "request_sha": request_sha(kwargs),
    }


# ---------- a resposta ----------


def _dump(response: Any) -> dict[str, Any]:
    if isinstance(response, dict):
        data = json.loads(json.dumps(response, default=str))
    elif hasattr(response, "model_dump"):
        data = response.model_dump(mode="json")
    else:
        data = json.loads(json.dumps(_from_namespace(response), default=str))
    data["_request_id"] = getattr(response, "_request_id", None) or data.get("_request_id")
    for block in data.get("content") or []:
        if isinstance(block, dict):
            block.pop("signature", None)  # opacos e sem uso aqui
            if block.get("type") == "redacted_thinking":
                block.pop("data", None)
            content = block.get("content")
            if block.get("type") == "advisor_tool_result" and isinstance(content, dict) and "encrypted_content" in content:
                # A orientação cifrada do conselheiro (Sonnet 5.5, Opus 5.5...): ilegível e sem uso na gravação.
                content["encrypted_content"] = f"[cifrado: {len(str(content['encrypted_content']))} caracteres]"
    return data


def _from_namespace(value: Any) -> Any:
    if isinstance(value, SimpleNamespace):
        return {key: _from_namespace(item) for key, item in vars(value).items()}
    if isinstance(value, list):
        return [_from_namespace(item) for item in value]
    return value


def to_namespace(value: Any) -> Any:
    """Um dict gravado de volta no formato de objeto que o app lê (`response.usage.input_tokens`...)."""
    if isinstance(value, dict):
        return SimpleNamespace(**{key: to_namespace(item) for key, item in value.items()})
    if isinstance(value, list):
        return [to_namespace(item) for item in value]
    return value


def response_text(response: dict[str, Any] | None) -> str:
    """O texto da resposta: o último bloco de texto, como o app lê (com o conselheiro, um texto pode vir antes da
    consulta)."""
    if not response:
        return ""
    texts = [
        str(block.get("text") or "")
        for block in response.get("content") or []
        if isinstance(block, dict) and block.get("type") == "text"
    ]
    return texts[-1] if texts else ""


def thinking_text(response: dict[str, Any] | None) -> str | None:
    parts = [
        str(block.get("thinking") or "")
        for block in (response or {}).get("content") or []
        if isinstance(block, dict) and block.get("type") == "thinking" and block.get("thinking")
    ]
    return "\n\n".join(parts) or None


def usage_of(response: dict[str, Any] | None) -> pricing.TokenUsage:
    return pricing.usage_from_api(to_namespace((response or {}).get("usage") or {}))


def call_cost_micro(model: str | None, response: dict[str, Any] | None, requested: str | None = None) -> int | None:
    """O custo de uma chamada em micro-dólares, pela conta única do app (pricing.call_cost): todas as rodadas de
    `usage.iterations` (executor, conselheiro, tentativa recusada), cada uma no preço do próprio modelo, e o modelo que
    respondeu (uma versão datada que não está na tabela usa o preço do modelo pedido, como o ai_router). Sem desconto
    de lote aqui (quem roda em lote divide). None: algum modelo sem preço (a conta ficaria por baixo)."""
    if not response:
        return 0
    if not (pricing.priced_model(model) or pricing.priced_model(requested)):
        return None
    usage = to_namespace(response.get("usage") or {})
    cost = pricing.call_cost(usage, requested=requested or str(model), served=model)
    return None if cost.unpriced_models else cost.total_micro


# ---------- erros da API, para gravar e repetir ----------

_ERROR_TYPES: dict[str, type[anthropic.APIStatusError]] = {
    "RateLimitError": anthropic.RateLimitError,
    "InternalServerError": anthropic.InternalServerError,
    "BadRequestError": anthropic.BadRequestError,
    "OverloadedError": getattr(anthropic, "OverloadedError", anthropic.InternalServerError),
}


def error_record(exc: BaseException) -> dict[str, Any]:
    return {
        "type": type(exc).__name__,
        "status": getattr(exc, "status_code", None),
        "message": str(exc)[:300],
    }


def rebuild_error(record: dict[str, Any]) -> BaseException:
    kind = record.get("type")
    if kind == "APITimeoutError":
        return anthropic.APITimeoutError(request=_FAKE_REQUEST)
    if kind == "APIConnectionError":
        return anthropic.APIConnectionError(request=_FAKE_REQUEST)
    status = int(record.get("status") or 500)
    cls = _ERROR_TYPES.get(str(kind), anthropic.APIStatusError)
    response = httpx2.Response(status, request=_FAKE_REQUEST, headers={"request-id": "req_eval_replay"})
    if cls is anthropic.APIStatusError:
        return anthropic.APIStatusError(record.get("message") or "erro gravado", response=response, body=None)
    return cls(record.get("message") or "erro gravado", response=response, body=None)


def is_transient(record: dict[str, Any] | None) -> bool:
    if not record:
        return False
    if record.get("type") in ("RateLimitError", "InternalServerError", "OverloadedError", "APIConnectionError"):
        return True
    status = record.get("status")
    return isinstance(status, int) and (status == 429 or status == 529 or 500 <= status < 600)


# ---------- o registro das chamadas de um caso ----------


@dataclass
class Call:
    tier: str
    request: dict[str, Any]
    kwargs: dict[str, Any]  # só na memória, para o trace; nunca vai inteiro para o disco
    response: dict[str, Any] | None
    error: dict[str, Any] | None
    latency_s: float

    @property
    def model(self) -> str | None:
        if self.response and self.response.get("model"):
            return str(self.response["model"])
        return self.request.get("model")

    @property
    def stop_reason(self) -> str | None:
        return (self.response or {}).get("stop_reason")

    @property
    def text(self) -> str:
        return response_text(self.response)

    def cost_micro(self) -> int | None:
        return call_cost_micro(self.model, self.response, self.request.get("model"))

    def record(self) -> dict[str, Any]:
        return {
            "tier": self.tier,
            "request": self.request,
            "response": self.response,
            "error": self.error,
            "latency_s": round(self.latency_s, 3),
        }


@dataclass
class CallLog:
    calls: list[Call] = field(default_factory=list)
    stale: bool = False  # uma gravação foi feita com outro pedido (o prompt ou a montagem mudou)

    def cost_micro(self) -> int | None:
        total = 0
        for call in self.calls:
            cost = call.cost_micro()
            if cost is None:
                return None
            total += cost
        return total

    def usage(self) -> pricing.TokenUsage:
        total = pricing.TokenUsage()
        for call in self.calls:
            total = total + usage_of(call.response)
        return total

    def latency_s(self) -> float:
        return sum(call.latency_s for call in self.calls)

    def errors(self) -> list[dict[str, Any]]:
        return [call.error for call in self.calls if call.error]


# ---------- de onde vêm as respostas ----------


class Source:
    stale = False

    def create(self, tier: str, kwargs: dict[str, Any]) -> Any:  # pragma: no cover - interface
        raise NotImplementedError


class NoNetworkSource(Source):
    def create(self, tier: str, kwargs: dict[str, Any]) -> Any:
        raise NetworkBlocked("nenhuma chamada à IA era esperada aqui (modo sem rede)")


def _fixture_response(model: str, item: Any) -> dict[str, Any]:
    if isinstance(item, dict) and "__stop_reason" in item:
        text = item.get("__text", "")
        stop = item["__stop_reason"]
    else:
        text = item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)
        stop = "end_turn"
    content = [{"type": "text", "text": text}] if stop != "refusal" or text else []
    return {
        "id": "msg_fixture",
        "type": "message",
        "role": "assistant",
        "model": model,
        "stop_reason": stop,
        "content": content,
        "usage": dict(_ZERO_USAGE),
    }


class ScriptedSource(Source):
    """Responde, na ordem, com as saídas escritas à mão. `{"__error": {...}}` vira o erro da API descrito;
    `{"__stop_reason": "refusal"}` ou `"max_tokens"` vira a resposta com esse motivo de parada."""

    def __init__(self, outputs: list[Any]) -> None:
        self.outputs = list(outputs)

    def create(self, tier: str, kwargs: dict[str, Any]) -> Any:
        if not self.outputs:
            raise ReplayMismatch("o app pediu mais respostas do que o caso tem escritas")
        item = self.outputs.pop(0)
        if isinstance(item, dict) and "__error" in item:
            raise rebuild_error(item["__error"])
        return _fixture_response(str(kwargs.get("model")), item)


class ReplaySource(Source):
    """Repete as respostas gravadas, na ordem. Modelo diferente do gravado: a gravação não serve (erro do executor).
    Pedido diferente do gravado (o prompt ou a montagem mudou): repete assim mesmo, marcado como `stale`."""

    def __init__(self, recorded_calls: list[dict[str, Any]]) -> None:
        self.calls = list(recorded_calls)
        self.stale = False

    def create(self, tier: str, kwargs: dict[str, Any]) -> Any:
        if not self.calls:
            raise ReplayMismatch("o app pediu mais respostas do que a gravação tem (o fluxo mudou: rode a rodada paga)")
        recorded = self.calls.pop(0)
        request = recorded.get("request") or {}
        if request.get("model") != kwargs.get("model"):
            raise ReplayMismatch(
                f"a gravação é do modelo {request.get('model')} e o app pediu {kwargs.get('model')}: rode a rodada paga"
            )
        if request.get("request_sha") != request_sha(kwargs):
            self.stale = True
        if recorded.get("error"):
            raise rebuild_error(recorded["error"])
        return recorded.get("response") or {}


def _same_model(requested: str, served: str) -> bool:
    """O modelo que respondeu é o pedido? Vale também o apelido resolvido para uma versão datada."""
    if served == requested:
        return True
    base = requested.removesuffix("-latest").removesuffix("-0")
    rest = served[len(base) :] if served.startswith(base) else None
    return rest is not None and (
        (len(rest) == 9 and rest[0] in "-@" and rest[1:].isdigit())
        or (len(rest) == 11 and rest[0] in "-@" and rest[5] == "-" and rest[8] == "-")
    )


class LiveSource(Source):
    """A API de verdade, pelo construtor original do app (`ai_router.make_client`, com os tempos de cada nível)."""

    def __init__(self, make_client: Callable[[str], Any]) -> None:
        self._make = make_client
        self._clients: dict[str, Any] = {}
        self._lock = threading.Lock()

    def create(self, tier: str, kwargs: dict[str, Any]) -> Any:
        with self._lock:
            client = self._clients.get(tier)
            if client is None:
                client = self._clients[tier] = self._make(tier)
        response = client.beta.messages.create(**kwargs)
        served = str(getattr(response, "model", "") or "")
        requested = str(kwargs.get("model") or "")
        if served and requested and not _same_model(requested, served):
            raise ServingSubstitution(f"quem respondeu foi {served}, e o pedido era {requested}", _dump(response))
        return response


# ---------- a troca do cliente no app ----------


@dataclass
class CaseContext:
    source: Source
    log: CallLog = field(default_factory=CallLog)
    abandoned: bool = False  # o caso passou do teto de tempo: nenhuma chamada nova sai


class _Messages:
    def __init__(self, tier: str) -> None:
        self.tier = tier

    def create(self, **kwargs: Any) -> Any:
        ctx: CaseContext | None = getattr(_local, "ctx", None)
        if ctx is None:
            raise NetworkBlocked("chamada à IA fora de um caso da avaliação")
        if ctx.abandoned:
            raise NetworkBlocked("o caso passou do teto de tempo; nenhuma chamada nova sai")
        started = time.monotonic()
        summary = request_summary(kwargs)
        try:
            response = ctx.source.create(self.tier, kwargs)
        except ServingSubstitution as exc:
            elapsed = time.monotonic() - started
            ctx.log.calls.append(Call(self.tier, summary, kwargs, exc.response_dump, error_record(exc), elapsed))
            raise
        except Exception as exc:
            ctx.log.calls.append(Call(self.tier, summary, kwargs, None, error_record(exc), time.monotonic() - started))
            raise
        elapsed = time.monotonic() - started
        dumped = _dump(response)
        ctx.log.calls.append(Call(self.tier, summary, kwargs, dumped, None, elapsed))
        ctx.log.stale = ctx.log.stale or bool(getattr(ctx.source, "stale", False))
        return to_namespace(dumped) if isinstance(response, dict) else response


def _client(tier: str) -> Any:
    return SimpleNamespace(beta=SimpleNamespace(messages=_Messages(tier)), tier=tier)


@contextmanager
def patched_router() -> Iterator[Callable[[str], Any]]:
    """Troca o construtor do cliente do app pelo da avaliação; devolve o original (para a rodada paga usar)."""
    original = ai_router.make_client
    ai_router.make_client = _client
    try:
        yield original
    finally:
        ai_router.make_client = original


@contextmanager
def case_context(source: Source) -> Iterator[CaseContext]:
    ctx = CaseContext(source)
    previous = getattr(_local, "ctx", None)
    _local.ctx = ctx
    try:
        yield ctx
    finally:
        _local.ctx = previous
