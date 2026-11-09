"""Cabeçalhos de segurança em todas as respostas: API, documentação e front."""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    # O microfone só na própria Mira (a voz do dono pede a permissão no navegador); câmera e localização, nunca.
    "Permissions-Policy": "camera=(), microphone=(self), geolocation=()",
    # Uma janela de outro site aberta a partir da Mira (ou que abriu a Mira) não alcança esta.
    "Cross-Origin-Opener-Policy": "same-origin",
}
# Toda resposta sem CSP própria (API, documentação, arquivos do build) leva esta: nenhum site põe a Mira dentro de um
# quadro (ASVS 5.0, 3.4.6). Ela não restringe o que a página carrega, então a documentação continua lendo o Swagger da
# CDN fora de produção. O index.html do app leva a CSP completa (app/core/web_build.py).
FRAME_ANCESTORS_CSP = "frame-ancestors 'none'"
# Só em produção, que roda atrás de HTTPS: o navegador passa a recusar HTTP por um ano, também nos subdomínios.
HSTS = ("Strict-Transport-Security", "max-age=31536000; includeSubDomains")


class SecurityHeadersMiddleware:
    """ASGI puro (e não BaseHTTPMiddleware), para não atrapalhar respostas em streaming nem tarefas de fundo."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", [])
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    headers.setdefault(name, value)
                headers.setdefault("Content-Security-Policy", FRAME_ANCESTORS_CSP)
                if settings.is_production:
                    headers.setdefault(*HSTS)
            await send(message)

        await self.app(scope, receive, send_with_headers)
