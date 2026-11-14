"""Pedidos que mudam dados só valem vindos do próprio app (ASVS 5.0, 3.5.1 a 3.5.3).

O cookie de sessão já é SameSite=Lax; esta é a segunda trava, contra outro site tentando agir em nome do dono. Vale
para todo método que não seja GET, HEAD ou OPTIONS, menos os webhooks da Meta (/webhook e /webhooks/whatsapp: servidor
para servidor, conferidos pela assinatura). A regra é a mesma do CrossOriginProtection do Go 1.25:
- com Sec-Fetch-Site (todo navegador atual manda), só "same-origin" ou "none" (a própria pessoa abrindo o endereço);
- sem ele, um Origin com o mesmo host do pedido;
- sem nenhum dos dois não é navegador (curl, testes, servidores): passa, porque sem navegador não vai junto o cookie
  de ninguém;
- APP_BASE_URL (quando configurado) sempre vale como a origem do app.
Recusado: 403 com a mensagem amigável no `detail` e uma linha no log, sem dado pessoal.
"""

import logging
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings

logger = logging.getLogger(__name__)

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
EXEMPT_PREFIXES = ("/webhook", "/webhooks")
SAME_ORIGIN_SITES = frozenset({"same-origin", "none"})
CROSS_ORIGIN = (
    "Por segurança, só aceito pedidos feitos pelo próprio app da Luvela. Recarregue a página e tente de novo."
)
_DEFAULT_PORTS = {"http": 80, "https": 443}


def normalize_origin(value: str) -> str | None:
    """Origem no formato do navegador: esquema, host em minúsculas e porta só quando não é a padrão
    ("https://App.Mira.com:443/x" vira "https://app.mira.com"). "null" e o que não for http(s) viram None."""
    try:
        parts = urlsplit(value.strip())
        port = parts.port
    except ValueError:
        return None
    if parts.scheme not in _DEFAULT_PORTS or not parts.hostname:
        return None
    host = parts.hostname.lower()
    if ":" in host:  # IPv6 volta para os colchetes
        host = f"[{host}]"
    if port is not None and port != _DEFAULT_PORTS[parts.scheme]:
        host = f"{host}:{port}"
    return f"{parts.scheme}://{host}"


def _host_of(origin: str) -> str:
    return origin.split("://", 1)[1]


def _request_host(value: str | None) -> str | None:
    """O Host do pedido como fica no Origin (minúsculas e sem as portas padrão), para comparar os dois."""
    if not value:
        return None
    origin = normalize_origin(f"http://{value}")
    return _host_of(origin).removesuffix(":443") if origin else None


def trusted_origins() -> frozenset[str]:
    origin = normalize_origin(settings.app_base_url) if settings.app_base_url else None
    return frozenset({origin}) if origin else frozenset()


def is_protected(method: str, path: str) -> bool:
    exempt = any(path == prefix or path.startswith(f"{prefix}/") for prefix in EXEMPT_PREFIXES)
    return method.upper() not in SAFE_METHODS and not exempt


def allows(method: str, path: str, headers: Headers) -> bool:
    """O pedido pode seguir? Só os que mudam dados são conferidos."""
    if not is_protected(method, path):
        return True
    raw_origin = headers.get("origin")
    origin = normalize_origin(raw_origin) if raw_origin is not None else None
    if origin is not None and origin in trusted_origins():
        return True
    site = headers.get("sec-fetch-site")
    if site is not None:
        return site.strip().lower() in SAME_ORIGIN_SITES
    if raw_origin is None:
        return True  # nem Sec-Fetch-Site nem Origin: não é um navegador
    return origin is not None and _host_of(origin) == _request_host(headers.get("host"))


class OriginCheckMiddleware:
    """ASGI puro, como o SecurityHeadersMiddleware: não atrapalha respostas em streaming nem tarefas de fundo."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            headers = Headers(scope=scope)
            if not allows(scope["method"], scope["path"], headers):
                raw_origin = headers.get("origin")
                logger.warning(
                    "cross-origin request blocked method=%s path=%s sec_fetch_site=%s origin=%s",
                    scope["method"],
                    scope["path"],
                    headers.get("sec-fetch-site", "-"),
                    "-" if raw_origin is None else normalize_origin(raw_origin) or "invalid",
                )
                response = JSONResponse({"detail": CROSS_ORIGIN}, status_code=403)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
