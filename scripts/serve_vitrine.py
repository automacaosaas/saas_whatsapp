"""Serve a vitrine (web/dist-vitrine) neste computador, com os mesmos cabeçalhos do nginx de produção.

Uso, na pasta do projeto:

    .venv/Scripts/python.exe scripts/serve_vitrine.py [porta]

A porta padrão é 8170 e o servidor só atende em 127.0.0.1. Serve para conferir a pasta antes de publicar; em produção
quem entrega os arquivos é o nginx (docs/PUBLICAR_VITRINE.md, passo 6). Os cabeçalhos abaixo têm de ficar iguais aos
de lá: se mudar um, mude o outro.
"""

from __future__ import annotations

import sys
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "web" / "dist-vitrine"
DEFAULT_PORT = 8170

CONTENT_SECURITY_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'"
)

SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "Cross-Origin-Opener-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

# O Windows às vezes registra ".js" como texto puro, e o navegador recusa o módulo. Os tipos ficam fixos aqui.
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
    ".xml": "application/xml",
}


def cache_control(path: str) -> str:
    """O mesmo `map` do nginx: a página sempre confere, os arquivos com hash ficam um ano, os ícones um dia."""
    if path.startswith("/assets/"):
        return "public, max-age=31536000, immutable"
    if path.endswith((".png", ".ico", ".svg")):
        return "public, max-age=86400"
    return "no-cache"


class VitrineHandler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, **CONTENT_TYPES}

    def end_headers(self) -> None:
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        self.send_header("Cache-Control", cache_control(self.path.split("?", 1)[0]))
        super().end_headers()

    def list_directory(self, path):  # noqa: ANN001, ANN201 - assinatura da biblioteca padrão
        # O nginx não lista pastas; aqui também não.
        self.send_error(HTTPStatus.NOT_FOUND)
        return None


def main(argv: list[str]) -> int:
    port = int(argv[1]) if len(argv) > 1 else DEFAULT_PORT
    if not (ROOT / "index.html").is_file():
        print(f"Não achei {ROOT / 'index.html'}. Gere a pasta antes: npm --prefix web run build:vitrine")
        return 1
    handler = partial(VitrineHandler, directory=str(ROOT))
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(f"Vitrine em http://localhost:{port}/ (Ctrl+C para parar)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
