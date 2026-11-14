"""Front da Mira (build do Vite) servido pelo próprio FastAPI, para publicar tudo como uma unidade só.

Entra como `default` do roteador, ou seja, só para o que nenhuma rota atendeu: entrega o arquivo do build ou, nas
rotas do app (/cerebro, /chat/…, /entrar, /criar-conta, /inicio), o index.html. Caminhos do backend nunca caem aqui,
então uma rota desconhecida da API continua respondendo 404 em JSON.

O "/" depende de quem pede (docs/MIRA_SITE.md, anexo A.1.3): com o cookie de sessão, o app (index.html); sem ele, o
site de apresentação (site.html, pré-renderizado no build), ou o app se o build não tiver o site. Só a presença do
cookie conta (sem ir ao banco): um cookie vencido cai no app, que mostra "Entrar". As duas respostas levam
`Vary: Cookie`, `no-cache` e a CSP do app.

O build também grava versões comprimidas do que é texto (`arquivo.br` e `arquivo.gz`, web/vite-plugin-site.ts): quem
aceita recebe a menor, com o mesmo tipo e os mesmos cabeçalhos de cache.
"""

import mimetypes
import stat
from pathlib import Path

import anyio
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.requests import HTTPConnection
from starlette.responses import FileResponse, Response
from starlette.staticfiles import NotModifiedResponse, StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_PREFIXES = ("/api", "/webhook", "/webhooks", "/health", "/docs", "/redoc", "/openapi.json")
INDEX = "index.html"
SITE = "site.html"
# Sem hash no nome: o navegador revalida sempre para pegar a versão nova do app e do site.
NO_CACHE = {INDEX, SITE, "sw.js", "registerSW.js", "manifest.webmanifest"}
# As páginas: a CSP completa vale para as duas, também quando o site.html é pedido direto.
PAGES = {INDEX, SITE}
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
# As versões comprimidas do build, na ordem de preferência (a menor primeiro).
ENCODINGS = (("br", ".br"), ("gzip", ".gz"))
COMPRESSED_SUFFIXES = tuple(suffix for _, suffix in ENCODINGS)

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


def has_session_cookie(scope: Scope) -> bool:
    """O cookie de sessão com o nome desta configuração (em produção, __Host-mira_session; um "mira_session" sem o
    prefixo não conta, como em app/api/deps.py) e com valor. Não confere a sessão no banco."""
    return bool(HTTPConnection(scope).cookies.get(settings.session_cookie))


def accepted_encodings(headers: Headers) -> set[str]:
    """As codificações que quem pede aceita (Accept-Encoding), sem as recusadas com q=0."""
    accepted: set[str] = set()
    for part in headers.get("accept-encoding", "").split(","):
        token, *params = (piece.strip() for piece in part.split(";"))
        quality = 1.0
        for param in params:
            name, _, value = param.partition("=")
            if name.strip().lower() == "q":
                try:
                    quality = float(value)
                except ValueError:
                    quality = 0.0
        if token and quality > 0:
            accepted.add(token.lower())
    return accepted


def _set_headers(response: Response, served: str) -> None:
    name = Path(served).as_posix()
    if name in NO_CACHE:
        response.headers["Cache-Control"] = "no-cache"
    elif name.startswith("assets/"):
        response.headers["Cache-Control"] = IMMUTABLE
    if name in PAGES:
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY


def _without_if_modified_since(scope: Scope) -> Scope:
    """O "/" tem duas versões (site e app): a revalidação vale só pela ETag, que é de cada arquivo. A data poderia
    confirmar a cópia da outra versão (o site.html é gravado depois do index.html no build)."""
    headers = [(key, value) for key, value in scope["headers"] if key.lower() != b"if-modified-since"]
    return {**scope, "headers": headers}


async def _lookup(files: StaticFiles, path: str):
    """O arquivo dentro do build (a mesma conferência do StaticFiles: nada fora da pasta), ou None."""
    try:
        full_path, stat_result = await anyio.to_thread.run_sync(files.lookup_path, path)
    except (OSError, ValueError):  # ValueError: caminho apontando para outro disco, no Windows
        return None
    if stat_result is None or not stat.S_ISREG(stat_result.st_mode):
        return None
    return full_path, stat_result


async def _respond(files: StaticFiles, served: str, scope: Scope) -> Response:
    """O arquivo do build, comprimido quando quem pede aceita e o build tem a versão comprimida."""
    request = Headers(scope=scope)
    variants = [(encoding, f"{served}{suffix}") for encoding, suffix in ENCODINGS]
    found = [(encoding, await _lookup(files, name)) for encoding, name in variants]
    available = [(encoding, hit) for encoding, hit in found if hit is not None]
    accepted = accepted_encodings(request)
    # Pedido de um pedaço do arquivo (Range): sempre o original.
    if "range" not in request:
        for encoding, (full_path, stat_result) in available:
            if encoding in accepted or "*" in accepted:
                media_type = mimetypes.guess_type(served)[0] or "text/plain"
                response = FileResponse(
                    full_path, stat_result=stat_result, media_type=media_type, headers={"Content-Encoding": encoding}
                )
                response.headers.add_vary_header("Accept-Encoding")
                if files.is_not_modified(response.headers, request):
                    return NotModifiedResponse(response.headers)
                return response
    response = await files.get_response(served, scope)
    if available:
        response.headers.add_vary_header("Accept-Encoding")
    return response


class WebBuild:
    def __init__(self, not_found: ASGIApp) -> None:
        self.not_found = not_found

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        dist = dist_dir()  # lido a cada pedido: um build novo vale sem reiniciar o servidor
        if (
            scope["type"] != "http"
            or scope["method"] not in ("GET", "HEAD")
            or is_backend_path(scope["path"])
            or scope["path"].endswith(COMPRESSED_SUFFIXES)  # as versões comprimidas só saem pelo Accept-Encoding
            or not (dist / INDEX).is_file()
        ):
            await self.not_found(scope, receive, send)
            return

        files = StaticFiles(directory=dist)
        root = scope["path"] == "/"
        if root:
            served = INDEX if has_session_cookie(scope) or not (dist / SITE).is_file() else SITE
            scope = _without_if_modified_since(scope)
        else:
            served = files.get_path(scope)
        try:
            response = await _respond(files, served, scope)
        except (HTTPException, ValueError):  # ValueError: caminho apontando para outro disco, no Windows
            missing = Path(served)
            if missing.parts[:1] == ("assets",) or "." in missing.name:
                # Arquivo do build que já não existe (aba aberta numa versão antiga) ou que o build nunca teve
                # (/robots.txt, o ícone que o iPhone pede sozinho): 404, nunca o HTML do app no lugar. As rotas do app
                # (/cerebro, /chat/<id>) não têm ponto no último trecho.
                await self.not_found(scope, receive, send)
                return
            served = INDEX
            response = await _respond(files, served, scope)
        _set_headers(response, served)
        if root:
            # A mesma URL com duas respostas: nenhum cache pode entregar a de quem entrou para quem não entrou.
            response.headers.add_vary_header("Cookie")
        await response(scope, receive, send)
