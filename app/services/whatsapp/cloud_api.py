"""O cliente da Cloud API da Meta por empresa (docs/research/10-whatsapp-2026.md, seção 6.4).

Cada empresa fala pelo próprio número (`WhatsAppAccount.phone_number_id`). Por enquanto o token vem só do .env
(`credential_source='env'`) e só serve ao número que o .env nomeia (`WHATSAPP_PHONE_NUMBER_ID`): outra empresa, com
outro número, fica sem credencial e nada sai.

Envio:
- Simulado por padrão (`WHATSAPP_MOCK_MODE=true`): devolve um id "mock-..." e não chama a Meta.
- De verdade só com `WHATSAPP_MOCK_MODE=false`, `WHATSAPP_REAL_SEND_ENABLED=true`, a configuração segura
  (`whatsapp_real_send_problems()` vazia), a conta ativa e a credencial do número. Faltou uma: `WhatsAppSendBlocked`.

Baixar mídia (o áudio do cliente) é leitura, não envio: vale também no modo simulado, mas precisa da credencial.

Nos logs, o destinatário sai mascarado (mask_phone). O texto, o token, o cabeçalho Authorization e o corpo da resposta
da Meta nunca aparecem, nem nas mensagens de erro.
"""

import logging
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.core.config import settings, whatsapp_real_send_problems
from app.core.logging import mask_phone
from app.models.whatsapp_account import WhatsAppAccount

logger = logging.getLogger(__name__)

GRAPH_URL = "https://graph.facebook.com"
TIMEOUT_SECONDS = 20.0
TEXT_MAX = 4096  # o limite da Meta para o corpo de uma mensagem de texto
# A URL de uma mídia vem da própria Meta; mesmo assim o token só vai para hosts dela.
MEDIA_HOST_SUFFIXES = ("fbsbx.com", "facebook.com", "fbcdn.net", "whatsapp.net")

BlockCode = str  # 'no_credentials', 'real_send_disabled', 'unsafe_config' ou 'account_disabled'


def make_http_client() -> httpx.Client:
    """O cliente HTTP de cada chamada (os testes trocam por um de mentira, via FakeMeta)."""
    return httpx.Client(timeout=TIMEOUT_SECONDS)


@dataclass(frozen=True)
class ProviderAck:
    provider_message_id: str  # o wamid da Meta, ou "mock-..." no modo simulado
    simulated: bool


@dataclass(frozen=True)
class MediaFile:
    data: bytes
    mime_type: str


class WhatsAppError(Exception):
    """Base dos erros do cliente. A mensagem nunca traz token, texto, telefone inteiro nem o corpo da Meta."""


class WhatsAppSendBlocked(WhatsAppError):
    def __init__(self, code: BlockCode) -> None:
        super().__init__(f"WhatsApp send blocked: {code}")
        self.code = code


class WhatsAppProviderError(WhatsAppError):
    def __init__(self, status_code: int, error_code: str | None) -> None:
        super().__init__(f"WhatsApp Cloud API refused the request (status {status_code}, code {error_code or '-'})")
        self.status_code = status_code
        self.error_code = error_code


class WhatsAppTransportError(WhatsAppError):
    """Sem resposta da Meta (tempo esgotado, rede). Num envio, não dá para saber se a mensagem saiu."""


class WhatsAppMediaTooLarge(WhatsAppError):
    def __init__(self, max_bytes: int) -> None:
        super().__init__(f"WhatsApp media is larger than {max_bytes} bytes")
        self.max_bytes = max_bytes


def _token_for(account: WhatsAppAccount) -> str | None:
    """O token do número da conta: só o do .env, e só para o número que o .env nomeia."""
    if account.credential_source != "env":
        return None
    if not settings.whatsapp_phone_number_id or account.phone_number_id != settings.whatsapp_phone_number_id:
        return None
    return settings.whatsapp_access_token or None


def real_send_blockers(account: WhatsAppAccount) -> list[BlockCode]:
    """Por que um envio de verdade por esta conta não pode sair agora (vazia: pode)."""
    blockers: list[BlockCode] = []
    if not settings.whatsapp_real_send_enabled:
        blockers.append("real_send_disabled")
    if whatsapp_real_send_problems(settings):
        blockers.append("unsafe_config")
    if account.status != "active":
        blockers.append("account_disabled")
    if _token_for(account) is None:
        blockers.append("no_credentials")
    return blockers


def _error_code(response: httpx.Response) -> str | None:
    """O código numérico da Meta ("131047"), sem nada do resto do corpo."""
    try:
        code = response.json().get("error", {}).get("code")
    except (ValueError, AttributeError):
        return None
    return str(code)[:40] if isinstance(code, (int, str)) and not isinstance(code, bool) else None


class CloudApiClient:
    def __init__(self, account: WhatsAppAccount) -> None:
        self.account = account

    @property
    def simulated(self) -> bool:
        return settings.whatsapp_mock_mode

    def send_text(self, to: str, body: str) -> ProviderAck:
        if not body.strip():
            raise ValueError("mensagem vazia")
        if len(body) > TEXT_MAX:
            raise ValueError(f"mensagem com mais de {TEXT_MAX} caracteres")
        text = {"body": body, "preview_url": False}
        payload = {"messaging_product": "whatsapp", "to": to, "type": "text", "text": text}
        return self._send(to, payload, kind="text")

    def send_template(self, to: str, name: str, language: str, components: list | None = None) -> ProviderAck:
        if not name or not language:
            raise ValueError("o modelo precisa de nome e idioma")
        template: dict[str, Any] = {"name": name, "language": {"code": language}}
        if components:
            template["components"] = components
        payload = {"messaging_product": "whatsapp", "to": to, "type": "template", "template": template}
        return self._send(to, payload, kind="template")

    def download_media(self, media_id: str, *, max_bytes: int) -> MediaFile:
        """Baixa uma mídia recebida (o áudio do cliente). Primeiro pergunta à Meta a URL, depois baixa com o token,
        parando assim que passar de `max_bytes`. Os bytes ficam só na memória de quem chama."""
        if self.account.status != "active":
            raise WhatsAppSendBlocked("account_disabled")
        token = _token_for(self.account)
        if token is None:
            raise WhatsAppSendBlocked("no_credentials")
        if not media_id or not media_id.isalnum():
            raise ValueError("id de mídia inválido")
        headers = {"Authorization": f"Bearer {token}"}
        with make_http_client() as client:
            meta = self._json(client.get, f"{self._base_url}/{media_id}", headers=headers, action="media_info")
            url = meta.get("url")
            if not isinstance(url, str) or not _is_meta_media_url(url):
                logger.warning("WhatsApp media lookup returned no usable url")
                raise WhatsAppProviderError(200, "no_media_url")
            size = meta.get("file_size")
            if isinstance(size, int) and not isinstance(size, bool) and size > max_bytes:
                raise WhatsAppMediaTooLarge(max_bytes)
            mime_type = str(meta.get("mime_type") or "application/octet-stream")[:100]
            data = self._download(client, url, headers=headers, max_bytes=max_bytes)
        logger.info("WhatsApp media downloaded bytes=%s", len(data))
        return MediaFile(data=data, mime_type=mime_type)

    # ---------- por dentro ----------

    @property
    def _base_url(self) -> str:
        return f"{GRAPH_URL}/{settings.whatsapp_api_version.strip()}"

    def _send(self, to: str, payload: dict, *, kind: str) -> ProviderAck:
        masked = mask_phone(to)
        if self.simulated:
            logger.info("WhatsApp cloud send mode=mock kind=%s to=%s", kind, masked)
            return ProviderAck(provider_message_id=f"mock-{uuid.uuid4()}", simulated=True)
        blockers = real_send_blockers(self.account)
        if blockers:
            logger.warning("WhatsApp cloud send blocked kind=%s to=%s reasons=%s", kind, masked, ",".join(blockers))
            raise WhatsAppSendBlocked(blockers[0])
        token = _token_for(self.account)
        url = f"{self._base_url}/{self.account.phone_number_id}/messages"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        with make_http_client() as client:
            data = self._json(client.post, url, headers=headers, json=payload, action="send", to=masked)
        messages = data.get("messages")
        first = messages[0] if isinstance(messages, list) and messages else None
        message_id = first.get("id") if isinstance(first, dict) else None
        if not isinstance(message_id, str) or not message_id:
            logger.warning("WhatsApp cloud send without message id kind=%s to=%s", kind, masked)
            raise WhatsAppProviderError(200, "no_message_id")
        logger.info("WhatsApp cloud send accepted kind=%s to=%s", kind, masked)
        return ProviderAck(provider_message_id=message_id[:160], simulated=False)

    def _json(self, call, url: str, *, action: str, to: str = "-", **kwargs) -> dict:
        try:
            response = call(url, **kwargs)
        except httpx.TimeoutException:
            logger.warning("WhatsApp cloud %s timeout to=%s", action, to)
            raise WhatsAppTransportError(f"WhatsApp Cloud API {action} timed out") from None
        except httpx.HTTPError as exc:
            logger.warning("WhatsApp cloud %s transport error=%s to=%s", action, type(exc).__name__, to)
            raise WhatsAppTransportError(f"WhatsApp Cloud API {action} transport error") from None
        if response.status_code >= 400:
            code = _error_code(response)
            logger.warning("WhatsApp cloud %s refused status=%s code=%s to=%s", action, response.status_code, code, to)
            raise WhatsAppProviderError(response.status_code, code)
        try:
            data = response.json()
        except ValueError:
            data = None
        if not isinstance(data, dict):
            logger.warning("WhatsApp cloud %s answered without JSON to=%s", action, to)
            raise WhatsAppProviderError(response.status_code, "invalid_response")
        return data

    def _download(self, client: httpx.Client, url: str, *, headers: dict, max_bytes: int) -> bytes:
        chunks: list[bytes] = []
        total = 0
        try:
            with client.stream("GET", url, headers=headers) as response:
                if response.status_code >= 400:
                    logger.warning("WhatsApp media download refused status=%s", response.status_code)
                    raise WhatsAppProviderError(response.status_code, None)
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > max_bytes:
                        raise WhatsAppMediaTooLarge(max_bytes)
                    chunks.append(chunk)
        except httpx.TimeoutException:
            logger.warning("WhatsApp media download timeout")
            raise WhatsAppTransportError("WhatsApp media download timed out") from None
        except httpx.HTTPError as exc:
            logger.warning("WhatsApp media download transport error=%s", type(exc).__name__)
            raise WhatsAppTransportError("WhatsApp media download transport error") from None
        return b"".join(chunks)


def _is_meta_media_url(url: str) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    meta_host = any(host == suffix or host.endswith(f".{suffix}") for suffix in MEDIA_HOST_SUFFIXES)
    return parts.scheme == "https" and meta_host
