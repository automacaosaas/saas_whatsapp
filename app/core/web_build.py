"""Front da Mira (build do Vite) servido pelo próprio FastAPI, para publicar tudo como uma unidade só.

Entra como `default` do roteador, ou seja, só para o que nenhuma rota atendeu: entrega o arquivo do build ou, nas
rotas do app (/cerebro, /chat/…), o index.html. Caminhos do backend nunca caem aqui, então uma rota desconhecida
da API continua respondendo 404 em JSON.
"""

import mimetypes
from pathlib import Path

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_PREFIXES = ("/api", "/webhook", "/health", "/docs", "/redoc", "/openapi.json")
INDEX = "index.html"
# Sem hash no nome: o navegador revalida sempre para pegar a versão nova do app.
NO_CACHE = {INDEX, "sw.js", "registerSW.js", "manifest.webmanifest"}
IMMUTABLE = "public, max-age=31536000, immutable"  # /assets tem hash no nome, que muda a cada build
CONTENT_SECURITY_POLICY = "; ".join(
    (
        "default-src 'self'",
        "img-src 'self' data: blob:",
        "media-src 'self' blob:",  # o áudio que o dono acabou de gravar toca de um blob: antes de ir para a Mira
        "style-src 'self' 'unsafe-inline'",
        "font-src 'self' data:",
        "connect-src 'self'",
        "worker-src 'self'",
        "manifest-src 'self'",
        "object-src 'none'",  # ASVS 5.0, 3.4.3: nada de plugin
        "frame-ancestors 'none'",
        "base-uri 'none'",  # o app não usa <base>; ninguém consegue trocar de onde vêm os scripts relativos
        "form-action 'self'",
    )
)

# O registro do Windows e imagens enxutas de Linux nem sempre conhecem esses tipos; com nosniff, tipo errado quebra o app.
for _extension, _media_type in (
    (".js", "text/javascript"),
    (".webmanifest", "application/manifest+json"),
    (".woff2", "font/woff2"),
):
    mimetypes.add_type(_media_type, _extension)


def dist_dir() -> Path:
    path = Path(settings.web_dist_dir)
    return path if path.is_absolute() else PROJECT_ROOT / path


def is_backend_path(path: str) -> bool:
    return any(path == prefix or path.startswith(f"{prefix}/") for prefix in BACKEND_PREFIXES)


def _set_headers(response: Response, served: str) -> None:
    name = Path(served).as_posix()
    if name in NO_CACHE:
        response.headers["Cache-Control"] = "no-cache"
    elif name.startswith("assets/"):
        response.headers["Cache-Control"] = IMMUTABLE
    if name == INDEX:
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY


class WebBuild:
    def __init__(self, not_found: ASGIApp) -> None:
        self.not_found = not_found

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        dist = dist_dir()  # lido a cada pedido: um build novo vale sem reiniciar o servidor
        if (
            scope["type"] != "http"
            or scope["method"] not in ("GET", "HEAD")
            or is_backend_path(scope["path"])
            or not (dist / INDEX).is_file()
        ):
            await self.not_found(scope, receive, send)
            return

        files = StaticFiles(directory=dist)
        served = files.get_path(scope)
        try:
            response = await files.get_response(served, scope)
        except (HTTPException, ValueError):  # ValueError: caminho apontando para outro disco, no Windows
            missing = Path(served)
            if missing.parts[:1] == ("assets",) or "." in missing.name:
                # Arquivo do build que já não existe (aba aberta numa versão antiga) ou que o build nunca teve
                # (/robots.txt, o ícone que o iPhone pede sozinho): 404, nunca o HTML do app no lugar. As rotas do app
                # (/cerebro, /chat/<id>) não têm ponto no último trecho.
                await self.not_found(scope, receive, send)
                return
            served = INDEX
            response = await files.get_response(served, scope)
        _set_headers(response, served)
        await response(scope, receive, send)
