"""Ajudantes dos testes do WhatsApp multiempresa: empresas, números ligados, os corpos que a Meta manda no webhook, a
assinatura, uma Meta falsa (sem rede) e uma trava que faz qualquer chamada HTTP de verdade falhar.

Nada aqui fala com a Meta: o FakeMeta responde pelo httpx.MockTransport, e o no_network derruba o resto."""

import hashlib
import hmac
import json
import sys
import time
import uuid
from types import ModuleType
from typing import Any

import httpx
import pytest
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.whatsapp_account import WhatsAppAccount
from app.models.workspace import Workspace

BUSINESS_OBJECT = "whatsapp_business_account"
DISPLAY_PHONE = "15550001234"
GRAPH_HOST = "graph.facebook.com"
MEDIA_HOST = "lookaside.fbsbx.com"


# ---------- empresas e números ----------

def make_company(db: Session, *, name: str, plan: str = "pro") -> Account:
    """Uma empresa com o dono (conta), gravada (commit): as tarefas de fundo usam outra sessão."""
    workspace = Workspace(name=name, type="business")
    db.add(workspace)
    db.flush()
    account = Account(
        workspace_id=workspace.id,
        name=f"Dono {name}",
        email=f"dono-{uuid.uuid4().hex[:12]}@example.com",
        password_hash="hash-de-teste",
        plan=plan,
    )
    db.add(account)
    db.commit()
    return account


def bind_number(db: Session, workspace_id: int, phone_number_id: str, *, mode: str = "test") -> WhatsAppAccount:
    """Liga o número à empresa direto no banco (o caminho da equipe é accounts.bind_test_number), gravado (commit)."""
    account = WhatsAppAccount(
        workspace_id=workspace_id, phone_number_id=phone_number_id, mode=mode, credential_source="env", status="active"
    )
    db.add(account)
    db.commit()
    return account


# ---------- os corpos do webhook ----------

def _now_epoch() -> str:
    return str(int(time.time()))


def _envelope(phone_number_id: str, field: str, value: dict[str, Any]) -> dict[str, Any]:
    return {
        "object": BUSINESS_OBJECT,
        "entry": [
            {
                "id": "WABA-ID-TESTE",
                "changes": [
                    {
                        "field": field,
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {"display_phone_number": DISPLAY_PHONE, "phone_number_id": phone_number_id},
                            **value,
                        },
                    }
                ],
            }
        ],
    }


def _contacts(wa_id: str, name: str | None) -> list[dict[str, Any]]:
    contact: dict[str, Any] = {"wa_id": wa_id}
    if name is not None:
        contact["profile"] = {"name": name}
    return [contact]


def text_payload(
    phone_number_id: str, *, wamid: str, wa_id: str, text: str, name: str | None = None, timestamp: str | None = None
) -> dict[str, Any]:
    message = {"from": wa_id, "id": wamid, "timestamp": timestamp or _now_epoch(), "type": "text", "text": {"body": text}}
    return _envelope(phone_number_id, "messages", {"contacts": _contacts(wa_id, name), "messages": [message]})


def audio_payload(
    phone_number_id: str, *, wamid: str, wa_id: str, media_id: str, mime_type: str = "audio/ogg; codecs=opus"
) -> dict[str, Any]:
    message = {
        "from": wa_id,
        "id": wamid,
        "timestamp": _now_epoch(),
        "type": "audio",
        "audio": {"mime_type": mime_type, "sha256": "c2hhMjU2LWRlLXRlc3Rl", "id": media_id, "voice": True},
    }
    return _envelope(phone_number_id, "messages", {"contacts": _contacts(wa_id, None), "messages": [message]})


def standby_payload(phone_number_id: str, *, wamid: str, wa_id: str, text: str) -> dict[str, Any]:
    """Mensagem que chegou enquanto o agente de IA da Meta atendia (campo standby): a Luvela fica quieta."""
    message = {"from": wa_id, "id": wamid, "timestamp": _now_epoch(), "type": "text", "text": {"body": text}}
    return _envelope(phone_number_id, "standby", {"contacts": _contacts(wa_id, None), "messages": [message]})


def status_payload(
    phone_number_id: str,
    *,
    wamid: str,
    status: str,
    recipient_id: str,
    pricing: dict[str, Any] | None = None,
    errors: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {"id": wamid, "status": status, "timestamp": _now_epoch(), "recipient_id": recipient_id}
    if pricing is not None:
        item["pricing"] = pricing
    if errors is not None:
        item["errors"] = errors
    return _envelope(phone_number_id, "messages", {"statuses": [item]})


def sign(body: bytes, secret: str) -> str:
    """O cabeçalho X-Hub-Signature-256 que a Meta mandaria para este corpo cru."""
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


# ---------- a Meta falsa ----------

def meta_error(code: int = 131047, message: str = "Re-engagement message", status_code: int = 400) -> httpx.Response:
    return httpx.Response(
        status_code,
        json={"error": {"message": message, "type": "OAuthException", "code": code, "fbtrace_id": "trace-teste"}},
    )


class FakeMeta:
    """A Graph API da Meta, em memória. Guarda cada pedido (requests) e o corpo de cada envio (sent).

    - POST /{versão}/{phone_number_id}/messages → {"messages": [{"id": "wamid.out.N"}]}
    - GET /{versão}/{media_id} → {"url": "https://lookaside.fbsbx.com/...", "mime_type": ...}
    - GET da url → os bytes da mídia
    Erros: fail("send" | "media" | "download", resposta) faz o próximo pedido daquele tipo (ou todos, com always=True)
    responder com ela (meta_error() monta uma resposta de erro da Meta)."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.sent: list[dict[str, Any]] = []
        self.media: dict[str, tuple[bytes, str]] = {}
        self._errors: dict[str, list[tuple[httpx.Response, bool]]] = {}
        self._counter = 0

    def add_media(self, media_id: str, data: bytes, mime_type: str = "audio/ogg") -> None:
        self.media[media_id] = (data, mime_type)

    def fail(self, step: str, response: httpx.Response | None = None, *, always: bool = False) -> None:
        self._errors.setdefault(step, []).append((response or meta_error(), always))

    def _error_for(self, step: str) -> httpx.Response | None:
        queued = self._errors.get(step)
        if not queued:
            return None
        response, always = queued[0]
        if not always:
            queued.pop(0)
        return response

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        parts = [part for part in request.url.path.split("/") if part]
        if request.url.host == MEDIA_HOST:
            error = self._error_for("download")
            if error is not None:
                return error
            media_id = request.url.params.get("mid", "")
            if media_id not in self.media:
                return meta_error(100, "Unsupported get request", 404)
            data, mime_type = self.media[media_id]
            return httpx.Response(200, content=data, headers={"Content-Type": mime_type})
        if request.url.host != GRAPH_HOST:
            return httpx.Response(599, text="FakeMeta: host desconhecido")
        if request.method == "POST" and len(parts) == 3 and parts[2] == "messages":
            error = self._error_for("send")
            if error is not None:
                return error
            self.sent.append(json.loads(request.content or b"{}"))
            self._counter += 1
            return httpx.Response(
                200,
                json={
                    "messaging_product": "whatsapp",
                    "contacts": [{"input": self.sent[-1].get("to"), "wa_id": self.sent[-1].get("to")}],
                    "messages": [{"id": f"wamid.out.{self._counter}"}],
                },
            )
        if request.method == "GET" and len(parts) == 2:
            error = self._error_for("media")
            if error is not None:
                return error
            media_id = parts[1]
            if media_id not in self.media:
                return meta_error(100, "Unsupported get request", 404)
            data, mime_type = self.media[media_id]
            return httpx.Response(
                200,
                json={
                    "messaging_product": "whatsapp",
                    "url": f"https://{MEDIA_HOST}/whatsapp_business/attachments/?mid={media_id}",
                    "mime_type": mime_type,
                    "file_size": len(data),
                    "id": media_id,
                },
            )
        return meta_error(100, "Unknown path", 404)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handler), timeout=20.0)

    def install(self, monkeypatch: pytest.MonkeyPatch) -> "FakeMeta":
        monkeypatch.setattr("app.services.whatsapp.cloud_api.make_http_client", self.client, raising=False)
        return self


@pytest.fixture()
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Qualquer chamada HTTP de verdade (httpx) falha na hora. O MockTransport do FakeMeta continua valendo."""

    def refuse(self, request: httpx.Request):  # noqa: ANN001
        raise AssertionError(f"chamada de rede de verdade num teste: {request.method} {request.url.host}")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", refuse)


# ---------- o despacho do gate, sem a caixa de entrada e sem o envio ----------

class DispatchSpy:
    """Troca customer_inbox.receive_message e outbox.apply_status por espiões, para testar o webhook e o gate sozinhos.
    `raise_on` faz o espião levantar essa exceção."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *, raise_on: Exception | None = None) -> None:
        self.messages: list[dict[str, Any]] = []
        self.statuses: list[dict[str, Any]] = []
        self.raise_on = raise_on
        inbox = ModuleType("app.services.business.customer_inbox")
        inbox.receive_message = self._receive_message
        outbox = ModuleType("app.services.whatsapp.outbox")
        outbox.apply_status = self._apply_status
        import app.services.business as business_package
        import app.services.whatsapp as whatsapp_package

        monkeypatch.setitem(sys.modules, "app.services.business.customer_inbox", inbox)
        monkeypatch.setitem(sys.modules, "app.services.whatsapp.outbox", outbox)
        monkeypatch.setattr(business_package, "customer_inbox", inbox, raising=False)
        monkeypatch.setattr(whatsapp_package, "outbox", outbox, raising=False)

    def _receive_message(self, db, account, message, *, contact_name, standby, received_at):  # noqa: ANN001
        self.messages.append(
            {
                "workspace_id": account.workspace_id,
                "account_id": account.id,
                "message": message,
                "contact_name": contact_name,
                "standby": standby,
                "received_at": received_at,
            }
        )
        if self.raise_on is not None:
            raise self.raise_on
        return None

    def _apply_status(self, db, account, status):  # noqa: ANN001
        self.statuses.append({"workspace_id": account.workspace_id, "status": status})
        if self.raise_on is not None:
            raise self.raise_on
        return True
