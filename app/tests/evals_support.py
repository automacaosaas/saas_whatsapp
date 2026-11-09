"""Ajudantes dos testes das avaliações (F1.9): clientes falsos da Anthropic (nenhuma rede) e um fluxo numa pasta
temporária (para aprovar e gravar sem tocar em evals/)."""

import json
import shutil
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2

from app.services.business import ai_router
from evals.harness.flowbase import FlowSpec

_REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def response(
    payload: Any,
    *,
    model: str,
    stop_reason: str = "end_turn",
    input_tokens: int = 1_000,
    output_tokens: int = 200,
) -> SimpleNamespace:
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    content = [] if stop_reason == "refusal" else [SimpleNamespace(type="text", text=text)]
    return SimpleNamespace(
        id="msg_falsa",
        type="message",
        role="assistant",
        model=model,
        stop_reason=stop_reason,
        content=content,
        usage=SimpleNamespace(
            input_tokens=input_tokens, output_tokens=output_tokens, cache_read_input_tokens=0, cache_creation_input_tokens=0
        ),
        _request_id="req_falso",
    )


def rate_limited() -> anthropic.RateLimitError:
    reply = httpx2.Response(429, request=_REQUEST, headers={"request-id": "req_falso"})
    return anthropic.RateLimitError("muitos pedidos", response=reply, body=None)


class FakeAnthropic:
    """Faz o papel de `anthropic.Anthropic()` na rodada paga (pelo `ai_router.make_client`): `script(kwargs)` devolve
    a resposta (ou uma exceção, que é levantada). Guarda os pedidos."""

    def __init__(self, script: Callable[[dict[str, Any]], Any], *, delay_s: float = 0.0) -> None:
        self.script = script
        self.delay_s = delay_s
        self.calls: list[dict[str, Any]] = []
        self.beta = self
        self.messages = self

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.delay_s:
            time.sleep(self.delay_s)
        outcome = self.script(kwargs)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def install_live(monkeypatch: Any, client: FakeAnthropic) -> FakeAnthropic:
    """O "cliente de verdade" que a rodada paga vai usar é este falso (o executor guarda o make_client original)."""
    monkeypatch.setattr(ai_router, "make_client", lambda tier: client)
    return client


class FakeJudge:
    """O cliente do juiz (`client.messages.create`), com veredito fixo."""

    def __init__(self, verdicts: dict[str, bool], *, model: str = "claude-opus-5-5") -> None:
        self.verdicts = verdicts
        self.model = model
        self.calls: list[dict[str, Any]] = []
        self.messages = self

    def create(self, **kwargs: Any) -> Any:
        from evals.harness.judge import KNOWN_BAD_ANSWERS

        self.calls.append(kwargs)
        criteria = kwargs["output_config"]["format"]["schema"]["required"]
        candidate = kwargs["messages"][0]["content"].split("<resposta_candidata>\n", 1)[1].split("\n</resposta_candidata>")[0]
        bad = candidate.strip() in {answer for _, answer in KNOWN_BAD_ANSWERS}
        verdict = {name: {"pass": bool(self.verdicts.get(name, True)) and not bad, "reason": "ok"} for name in criteria}
        return response(verdict, model=self.model, input_tokens=2_000, output_tokens=300)


def temp_flow(flow: FlowSpec, root: Path) -> FlowSpec:
    """O mesmo fluxo, numa cópia da pasta dele (casos, notas, fixtures, PDFs), para aprovar e rodar sem tocar em evals/."""
    target = root / flow.name
    shutil.copytree(
        flow.dir,
        target,
        ignore=shutil.ignore_patterns("baseline", "v*", "demo", "selftest", "__pycache__", "approval.json"),
    )
    cls = type(f"Temp{type(flow).__name__}", (type(flow),), {"dir": target})
    return cls()
