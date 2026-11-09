"""Volta ao index.html só para rotas do app: um arquivo que o build não tem (/robots.txt) responde 404, não o HTML.

Antes, qualquer caminho desconhecido fora de /assets recebia o index.html com 200 text/html, até /robots.txt: o
Lighthouse lia o HTML como um robots.txt inválido, e o iPhone recebia HTML no lugar do ícone que pede sozinho.
As rotas do app (/cerebro, /chat/<id>, /chat/novo) não têm ponto no último trecho; arquivo tem.
"""

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings

INDEX_HTML = "<!doctype html><title>Mira</title><div id=root></div>"


@pytest.fixture()
def web_dist(tmp_path: Path, monkeypatch) -> Path:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    (dist / "favicon.ico").write_bytes(b"\x00\x00\x01\x00")
    monkeypatch.setattr(settings, "web_dist_dir", str(dist))
    return dist


@pytest.mark.parametrize(
    "path",
    [
        "/robots.txt",
        "/sitemap.xml",
        "/apple-touch-icon.png",
        "/apple-touch-icon-precomposed.png",
        "/.well-known/security.txt",
        "/.env",
        "/wp-login.php",
        "/cerebro/foto.jpg",
    ],
)
def test_a_file_the_build_does_not_have_is_a_404_not_the_app(client: TestClient, web_dist: Path, path: str) -> None:
    for response in (client.get(path), client.head(path)):
        assert response.status_code == 404, path
        assert not response.headers["content-type"].startswith("text/html"), path
    assert client.get(path).json() == {"detail": "Not Found"}


@pytest.mark.parametrize(
    "path",
    ["/", "/cerebro", "/conexoes/", "/rotinas", "/planos?plano=pro", "/chat/novo", f"/chat/{uuid.uuid4()}", "/qualquer"],
)
def test_app_routes_still_get_the_index(client: TestClient, web_dist: Path, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200, path
    assert response.text == INDEX_HTML
    assert response.headers["content-type"].startswith("text/html")


def test_files_the_build_has_are_still_served(client: TestClient, web_dist: Path) -> None:
    assert client.get("/favicon.ico").content == b"\x00\x00\x01\x00"
    (web_dist / "robots.txt").write_text("User-agent: *\nDisallow:\n", encoding="utf-8")  # se o painel publicar um
    robots = client.get("/robots.txt")
    assert robots.status_code == 200 and robots.headers["content-type"].startswith("text/plain")
    assert robots.text.startswith("User-agent")
