"""Ajudantes dos testes do painel: cadastro rápido, fatos no cérebro e cliente de IA falso (sem rede)."""

import json
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.models.account import Account
from app.services.business import ai_router
from app.services.business import workspace_state as ws

_API_REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def signup(client: TestClient, email: str = "luiz@example.com", company: str = "Clínica Sorriso") -> dict:
    response = client.post(
        "/api/auth/signup", json={"name": "Luiz", "email": email, "password": "senha-segura", "company": company}
    )
    assert response.status_code == 201, response.text
    return response.json()


def same_browser(client: TestClient) -> TestClient:
    """Outra aba do mesmo navegador: outro cliente, com o mesmo cookie de sessão, falando com a mesma API."""
    return TestClient(client.app, cookies=client.cookies)


def add_facts(session_factory: sessionmaker, email: str, layer: str, *facts: str) -> None:
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == email))
        ws.add_facts(db, workspace_id, layer, list(facts), source="test")
        db.commit()


def ai_response(payload: Any, stop_reason: str = "end_turn", content: list | None = None) -> SimpleNamespace:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return SimpleNamespace(
        stop_reason=stop_reason,
        model="served-model",
        content=content if content is not None else [SimpleNamespace(type="text", text=text)],
        usage=SimpleNamespace(
            input_tokens=120, output_tokens=40, cache_read_input_tokens=0, cache_creation_input_tokens=0
        ),
    )


def api_error(cls: type[anthropic.APIStatusError], status_code: int) -> anthropic.APIStatusError:
    response = httpx2.Response(status_code, request=_API_REQUEST, headers={"request-id": "req_test"})
    return cls("erro da API", response=response, body=None)


def connection_error() -> anthropic.APIConnectionError:
    return anthropic.APIConnectionError(request=_API_REQUEST)


class FakeMessages:
    """Faz o papel de client.beta.messages: entrega as respostas (ou erros) na ordem; a última se repete."""

    def __init__(self, *outcomes: Any) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[dict] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def timeout_error() -> anthropic.APITimeoutError:
    return anthropic.APITimeoutError(request=_API_REQUEST)


class FakeMessagesDuring(FakeMessages):
    """Como FakeMessages, mas na primeira chamada roda `action` antes de responder: o que outra aba faz enquanto a
    IA ainda trabalha (apagar a conta, descartar a proposta...)."""

    def __init__(self, action: Callable[[], None], *outcomes: Any) -> None:
        super().__init__(*outcomes)
        self.action: Callable[[], None] | None = action

    def create(self, **kwargs: Any) -> Any:
        if self.action is not None:
            action, self.action = self.action, None
            action()
        return super().create(**kwargs)


def _install(monkeypatch, messages: FakeMessages) -> FakeMessages:
    monkeypatch.setattr(
        ai_router, "make_client", lambda tier: SimpleNamespace(beta=SimpleNamespace(messages=messages), tier=tier)
    )
    return messages


def fake_ai(monkeypatch, *outcomes: Any) -> FakeMessages:
    return _install(monkeypatch, FakeMessages(*outcomes))


def fake_ai_during(monkeypatch, action: Callable[[], None], *outcomes: Any) -> FakeMessages:
    return _install(monkeypatch, FakeMessagesDuring(action, *outcomes))
