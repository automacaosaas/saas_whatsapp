"""Entrega: cabeçalhos de segurança em tudo e o front (build do Vite) servido pelo FastAPI, com volta ao index.html."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import web_build
from app.core.config import settings
from app.core.security_headers import FRAME_ANCESTORS_CSP, SECURITY_HEADERS

INDEX_HTML = "<!doctype html><title>Mira</title><div id=root></div>"
APP_JS = "console.log('mira')"


@pytest.fixture()
def web_dist(tmp_path: Path, monkeypatch) -> Path:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    (dist / "assets" / "index-Ab12Cd34.js").write_text(APP_JS, encoding="utf-8")
    (dist / "assets" / "fonte-x1.woff2").write_bytes(b"wOF2")
    (dist / "sw.js").write_text("self.skipWaiting()", encoding="utf-8")
    (dist / "workbox-9c191d2f.js").write_text("// workbox", encoding="utf-8")
    (dist / "manifest.webmanifest").write_text('{"name": "Mira"}', encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    (tmp_path / "segredo.txt").write_text("não pode sair daqui", encoding="utf-8")
    monkeypatch.setattr(settings, "web_dist_dir", str(dist))
    return dist


def assert_security_headers(response) -> None:
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value


# ---------- cabeçalhos de segurança ----------

def test_security_headers_on_api_errors_and_docs(client: TestClient) -> None:
    for path in ("/health", "/api/me", "/docs", "/openapi.json", "/api/nao-existe"):
        response = client.get(path)
        assert_security_headers(response)
        # Só frame-ancestors (F1.8): não restringe o que a página carrega, e a documentação lê o Swagger de uma CDN.
        assert response.headers["content-security-policy"] == FRAME_ANCESTORS_CSP
        assert "strict-transport-security" not in response.headers  # fora de produção pode não haver HTTPS


def test_hsts_on_every_response_in_production(client: TestClient, web_dist: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    for path in ("/health", "/api/me", "/api/nao-existe", "/cerebro", "/assets/index-Ab12Cd34.js"):
        response = client.get(path)
        assert response.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"
        assert_security_headers(response)


# ---------- front ----------

@pytest.mark.parametrize("path", ["/", "/cerebro", "/chat/3f2c-thread", "/conexoes/", "/index.html"])
def test_app_routes_get_the_index_with_csp(client: TestClient, web_dist: Path, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert response.text == INDEX_HTML
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["content-security-policy"] == web_build.CONTENT_SECURITY_POLICY
    assert "frame-ancestors 'none'" in web_build.CONTENT_SECURITY_POLICY
    assert_security_headers(response)


def test_head_and_revalidation_of_the_index(client: TestClient, web_dist: Path) -> None:
    head = client.head("/rotinas")
    assert head.status_code == 200
    assert head.content == b""
    assert head.headers["content-type"].startswith("text/html")

    etag = client.get("/").headers["etag"]
    cached = client.get("/criar", headers={"If-None-Match": etag})
    assert cached.status_code == 304
    assert cached.headers["cache-control"] == "no-cache"


def test_build_files_are_served_with_the_right_cache(client: TestClient, web_dist: Path) -> None:
    script = client.get("/assets/index-Ab12Cd34.js")
    assert script.status_code == 200
    assert script.text == APP_JS
    assert script.headers["content-type"].startswith("text/javascript")
    assert script.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert script.headers["content-security-policy"] == FRAME_ANCESTORS_CSP  # a CSP do app é só do index.html
    assert client.get("/assets/fonte-x1.woff2").headers["content-type"] == "font/woff2"

    for path in ("/sw.js", "/manifest.webmanifest"):
        assert client.get(path).headers["cache-control"] == "no-cache"
    assert client.get("/manifest.webmanifest").headers["content-type"].startswith("application/manifest+json")
    assert client.get("/favicon.svg").headers["content-type"].startswith("image/svg+xml")
    assert client.get("/workbox-9c191d2f.js").text == "// workbox"


def test_missing_build_asset_is_a_real_404(client: TestClient, web_dist: Path) -> None:
    response = client.get("/assets/index-versao-antiga.js")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_backend_paths_never_fall_back_to_the_app(client: TestClient, web_dist: Path, monkeypatch) -> None:
    for method, path in (
        ("GET", "/api/nao-existe"),
        ("POST", "/api/nao-existe"),
        ("GET", "/api/threads/1/nada"),
        ("GET", "/docs/nada"),
        ("GET", "/webhook/nada"),
        ("POST", "/cerebro"),
    ):
        response = client.request(method, path)
        assert response.status_code == 404, (method, path)
        assert response.json() == {"detail": "Not Found"}

    monkeypatch.setattr(settings, "whatsapp_verify_token", "token-de-teste")
    verify = client.get(
        "/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "token-de-teste", "hub.challenge": "4242"}
    )
    assert (verify.status_code, verify.text) == (200, "4242")
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/openapi.json").json()["openapi"]
    assert "swagger" in client.get("/docs").text.lower()
    assert client.get("/api/me").status_code == 401
    assert client.put("/health").status_code == 405  # rota existente com outro método continua 405


@pytest.mark.parametrize("path", ["/../segredo.txt", "/%2e%2e/segredo.txt", "/assets/..%2F..%2Fsegredo.txt"])
def test_files_outside_the_build_are_never_served(client: TestClient, web_dist: Path, path: str) -> None:
    response = client.get(path)
    assert "não pode sair daqui" not in response.text


def test_nothing_is_served_without_a_build(client: TestClient, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "web_dist_dir", str(tmp_path / "sem-build"))
    for path in ("/", "/cerebro"):
        response = client.get(path)
        assert response.status_code == 404
        assert response.json() == {"detail": "Not Found"}


def test_relative_dist_dir_starts_at_the_repository_root(monkeypatch) -> None:
    monkeypatch.setattr(settings, "web_dist_dir", "web/dist")
    assert web_build.dist_dir() == Path(__file__).resolve().parents[2] / "web" / "dist"
