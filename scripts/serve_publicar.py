"""Serve a pasta de publicação do site (tmp/publicar/site) neste computador, do jeito que o nginx do servidor entrega.

Uso, na pasta do projeto:

    .venv/Scripts/python.exe scripts/serve_publicar.py [porta]

A porta padrão é 8174 e o servidor só atende em 127.0.0.1. Serve para conferir a pasta antes de mandar para o servidor:
os cabeçalhos de segurança e de cache vêm de tmp/publicar/cabecalhos.json, o mesmo arquivo que gerou o bloco do nginx
(tmp/publicar/nginx-luvela.conf), então o que passa aqui passa lá. Como o nginx (gzip_static), entrega a cópia .gz de um
arquivo quando o navegador aceita e ela existe.
"""

from __future__ import annotations

import json
import re
import sys
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "tmp" / "publicar"
ROOT = BASE / "site"
DEFAULT_PORT = 8174

# O Windows às vezes registra ".js" como texto puro. Os tipos ficam fixos aqui, como os do nginx.
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".woff2": "font/woff2",
    ".webm": "video/webm",
    ".mp4": "video/mp4",
    ".txt": "text/plain; charset=utf-8",
    ".xml": "text/xml; charset=utf-8",
}


def load_headers() -> tuple[dict[str, str], list[tuple[re.Pattern[str], str]], str]:
    data = json.loads((BASE / "cabecalhos.json").read_text(encoding="utf-8"))
    cache = [(re.compile(item["regex"]), item["valor"]) for item in data["cache"]]
    return data["cabecalhos"], cache, data["padrao"]


class Handler(SimpleHTTPRequestHandler):
    security: dict[str, str] = {}
    cache: list[tuple[re.Pattern[str], str]] = []
    cache_default = "no-cache"

    def cache_control(self, path: str) -> str:
        for pattern, value in self.cache:  # a primeira regra que casa vale, como no `map` do nginx
            if pattern.search(path):
                return value
        return self.cache_default

    def end_headers(self) -> None:
        path = self.path.split("?", 1)[0]
        if path.endswith("/"):
            path += "index.html"
        self.send_header("Cache-Control", self.cache_control(path))
        for name, value in self.security.items():
            self.send_header(name, value)
        super().end_headers()

    def guess_type(self, path: str) -> str:
        return CONTENT_TYPES.get(Path(str(path)).suffix.lower(), "application/octet-stream")

    def send_head(self):  # noqa: ANN201 - a assinatura é a da classe de base
        """Como o gzip_static do nginx: a cópia .gz, com o tipo do arquivo de verdade, para quem aceita gzip."""
        path = self.path.split("?", 1)[0]
        if path.endswith("/"):
            path += "index.html"
        target = (ROOT / path.lstrip("/")).resolve()
        packed = Path(str(target) + ".gz")
        accepts = "gzip" in self.headers.get("Accept-Encoding", "")
        if accepts and target.is_file() and packed.is_file() and ROOT.resolve() in packed.parents:
            body = packed.open("rb")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", self.guess_type(str(target)))
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(packed.stat().st_size))
            self.end_headers()
            return body
        return super().send_head()

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - nome da classe de base
        pass  # silêncio: quem confere é o navegador de teste


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    if not (ROOT / "index.html").is_file():
        raise SystemExit("Não achei tmp/publicar/site/index.html. Gere a pasta primeiro (tools/publicar.mjs da versão C).")
    Handler.security, Handler.cache, Handler.cache_default = load_headers()
    server = ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(ROOT)))
    print(f"Pasta de publicação em http://127.0.0.1:{port}/ (Ctrl+C para parar)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
