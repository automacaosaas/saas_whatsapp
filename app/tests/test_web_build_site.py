"""O "/" do site de apresentação (docs/MIRA_SITE.md, anexo A.1.3) e as versões comprimidas do build.

Sem o cookie de sessão, "/" é o site (site.html); com ele, o app (index.html). As duas respostas levam no-cache,
`Vary: Cookie` e a CSP do app. As rotas do app (/entrar, /criar-conta, /inicio…) continuam no index.html.
"""

import gzip
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import web_build
from app.core.config import settings
from app.core.security_headers import FRAME_ANCESTORS_CSP, SECURITY_HEADERS

INDEX_HTML = "<!doctype html><title>App</title><div id=root></div>"
SITE_HTML = "<!doctype html><title>Site</title><main id=conteudo>A IA que aprende a sua empresa.</main>"
APP_JS = "console.log('app')" * 100
# Conteúdo "comprimido" de mentira: o servidor só escolhe o arquivo, não descomprime nada.
APP_JS_BR = b"br-bytes-do-app"
SITE_BR = b"br-bytes-do-site"


@pytest.fixture()
def site_dist(tmp_path: Path, monkeypatch) -> Path:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    (dist / "site.html").write_text(SITE_HTML, encoding="utf-8")
    (dist / "assets" / "index-Ab12Cd34.js").write_text(APP_JS, encoding="utf-8")
    (dist / "assets" / "index-Ab12Cd34.js.br").write_bytes(APP_JS_BR)
    (dist / "assets" / "index-Ab12Cd34.js.gz").write_bytes(gzip.compress(APP_JS.encode()))
    (dist / "assets" / "so-gzip-Zz99.css").write_text("body{color:red}" * 100, encoding="utf-8")
    (dist / "assets" / "so-gzip-Zz99.css.gz").write_bytes(gzip.compress(b"body{color:red}" * 100))
    (dist / "sw.js").write_text("self.skipWaiting()", encoding="utf-8")
    (tmp_path / "segredo.txt").write_text("não pode sair daqui", encoding="utf-8")
    (tmp_path / "segredo.txt.br").write_text("não pode sair daqui", encoding="utf-8")
    monkeypatch.setattr(settings, "web_dist_dir", str(dist))
    return dist


def assert_page_headers(response) -> None:
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["content-security-policy"] == web_build.CONTENT_SECURITY_POLICY
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value


def vary(response) -> set[str]:
    return {part.strip().lower() for part in response.headers.get("vary", "").split(",") if part.strip()}


# ---------- "/" decide pelo cookie ----------


def test_root_without_session_is_the_site(client: TestClient, site_dist: Path) -> None:
    response = client.get("/", headers={"Accept-Encoding": "identity"})
    assert response.status_code == 200
    assert response.text == SITE_HTML
    assert_page_headers(response)
    assert "cookie" in vary(response)


def test_root_with_session_is_the_app(client: TestClient, site_dist: Path) -> None:
    client.cookies.set(settings.session_cookie, "token-qualquer")
    response = client.get("/")
    assert response.status_code == 200
    assert response.text == INDEX_HTML
    assert_page_headers(response)
    assert "cookie" in vary(response)


def test_empty_or_other_cookies_do_not_count_as_a_session(client: TestClient, site_dist: Path) -> None:
    client.cookies.set(settings.session_cookie, "")
    client.cookies.set("outro", "x")
    assert client.get("/").text == SITE_HTML


def test_in_production_only_the_host_prefixed_cookie_counts(client: TestClient, site_dist: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    assert settings.session_cookie.startswith("__Host-")
    # O nome sem o prefixo (que um subdomínio conseguiria plantar) não vale como sessão, como em app/api/deps.py.
    plain = settings.session_cookie.removeprefix("__Host-")
    assert client.get("/", headers={"Cookie": f"{plain}=x"}).text == SITE_HTML
    assert client.get("/", headers={"Cookie": f"{settings.session_cookie}=x"}).text == INDEX_HTML


def test_root_falls_back_to_the_app_when_the_build_has_no_site(client: TestClient, site_dist: Path) -> None:
    (site_dist / "site.html").unlink()
    response = client.get("/")
    assert response.text == INDEX_HTML
    assert_page_headers(response)
    assert "cookie" in vary(response)


def test_head_root_follows_the_same_rule(client: TestClient, site_dist: Path) -> None:
    head = client.head("/")
    assert head.status_code == 200
    assert head.content == b""
    assert_page_headers(head)
    assert int(head.headers["content-length"]) == len(SITE_HTML.encode())

    client.cookies.set(settings.session_cookie, "token")
    assert int(client.head("/").headers["content-length"]) == len(INDEX_HTML.encode())


def test_site_html_requested_directly_keeps_the_csp_and_no_cache(client: TestClient, site_dist: Path) -> None:
    response = client.get("/site.html")
    assert response.text == SITE_HTML
    assert_page_headers(response)


@pytest.mark.parametrize("path", ["/entrar", "/criar-conta", "/inicio", "/cerebro", "/chat/3f2c", "/index.html"])
def test_app_routes_stay_on_the_app_with_or_without_session(client: TestClient, site_dist: Path, path: str) -> None:
    assert client.get(path).text == INDEX_HTML
    client.cookies.set(settings.session_cookie, "token")
    response = client.get(path)
    assert response.text == INDEX_HTML
    assert_page_headers(response)
    assert "cookie" not in vary(response)  # só o "/" muda com o cookie


def test_revalidation_of_root_uses_only_the_etag(client: TestClient, site_dist: Path) -> None:
    site = client.get("/", headers={"Accept-Encoding": "identity"})
    cached = client.get("/", headers={"If-None-Match": site.headers["etag"], "Accept-Encoding": "identity"})
    assert cached.status_code == 304
    assert cached.headers["cache-control"] == "no-cache"
    assert "cookie" in vary(cached)

    # Entrou: a cópia do site não pode ser confirmada pela data (o site.html é mais novo que o index.html no build).
    client.cookies.set(settings.session_cookie, "token")
    after_login = client.get(
        "/",
        headers={"If-Modified-Since": site.headers["last-modified"], "Accept-Encoding": "identity"},
    )
    assert after_login.status_code == 200
    assert after_login.text == INDEX_HTML
    with_etag = client.get("/", headers={"If-None-Match": site.headers["etag"], "Accept-Encoding": "identity"})
    assert (with_etag.status_code, with_etag.text) == (200, INDEX_HTML)


def test_backend_paths_are_untouched(client: TestClient, site_dist: Path) -> None:
    for method, path in (("GET", "/api/nao-existe"), ("POST", "/api/nao-existe"), ("GET", "/docs/nada"), ("POST", "/")):
        response = client.request(method, path)
        assert response.status_code in (404, 405), (method, path)
        assert response.headers["content-security-policy"] == FRAME_ANCESTORS_CSP
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/me").status_code == 401


# ---------- versões comprimidas ----------


def test_brotli_when_accepted_with_the_same_type_and_cache(client: TestClient, site_dist: Path) -> None:
    response = client.get("/assets/index-Ab12Cd34.js", headers={"Accept-Encoding": "gzip, deflate, br"})
    assert response.status_code == 200
    assert response.headers["content-encoding"] == "br"
    assert response.headers["content-type"].startswith("text/javascript")
    assert response.headers["cache-control"] == web_build.IMMUTABLE
    assert "accept-encoding" in vary(response)
    assert int(response.headers["content-length"]) == len(APP_JS_BR)


def test_gzip_when_brotli_is_not_accepted(client: TestClient, site_dist: Path) -> None:
    response = client.get("/assets/index-Ab12Cd34.js", headers={"Accept-Encoding": "gzip"})
    assert response.headers["content-encoding"] == "gzip"
    assert response.text == APP_JS  # o cliente HTTP do teste descomprime o gzip
    css = client.get("/assets/so-gzip-Zz99.css", headers={"Accept-Encoding": "br, gzip"})
    assert css.headers["content-encoding"] == "gzip"
    assert css.headers["content-type"].startswith("text/css")


def test_identity_when_nothing_is_accepted_or_refused_with_q0(client: TestClient, site_dist: Path) -> None:
    for header in ("identity", "br;q=0, gzip;q=0", ""):
        response = client.get("/assets/index-Ab12Cd34.js", headers={"Accept-Encoding": header})
        assert "content-encoding" not in response.headers, header
        assert response.text == APP_JS
        assert "accept-encoding" in vary(response)


def test_range_requests_get_the_original_file(client: TestClient, site_dist: Path) -> None:
    response = client.get("/assets/index-Ab12Cd34.js", headers={"Accept-Encoding": "br", "Range": "bytes=0-9"})
    assert response.status_code == 206
    assert "content-encoding" not in response.headers
    assert response.content == APP_JS.encode()[:10]


def test_compressed_root_keeps_the_page_headers(client: TestClient, site_dist: Path) -> None:
    (site_dist / "site.html.br").write_bytes(SITE_BR)
    response = client.get("/", headers={"Accept-Encoding": "br"})
    assert response.headers["content-encoding"] == "br"
    assert response.content == SITE_BR
    assert_page_headers(response)
    assert {"cookie", "accept-encoding"} <= vary(response)

    etag = response.headers["etag"]
    assert client.get("/", headers={"Accept-Encoding": "br", "If-None-Match": etag}).status_code == 304
    # A ETag da versão comprimida não confirma a original.
    plain = client.get("/", headers={"Accept-Encoding": "identity", "If-None-Match": etag})
    assert (plain.status_code, plain.text) == (200, SITE_HTML)


def test_compressed_files_are_never_served_by_name(client: TestClient, site_dist: Path) -> None:
    for path in ("/assets/index-Ab12Cd34.js.br", "/assets/index-Ab12Cd34.js.gz", "/site.html.br"):
        response = client.get(path)
        assert response.status_code == 404, path
        assert response.json() == {"detail": "Not Found"}


@pytest.mark.parametrize("path", ["/../segredo.txt", "/%2e%2e/segredo.txt", "/assets/..%2F..%2Fsegredo.txt"])
def test_compressed_lookup_never_leaves_the_build(client: TestClient, site_dist: Path, path: str) -> None:
    response = client.get(path, headers={"Accept-Encoding": "br, gzip"})
    assert "não pode sair daqui" not in response.text
    assert "content-encoding" not in response.headers


def test_accepted_encodings_parser() -> None:
    def parse(value: str) -> set[str]:
        return web_build.accepted_encodings(web_build.Headers({"accept-encoding": value}))

    assert parse("gzip, deflate, br, zstd") == {"gzip", "deflate", "br", "zstd"}
    assert parse("br;q=0, gzip;q=0.5") == {"gzip"}
    assert parse("*;q=0.1") == {"*"}
    assert parse("gzip;q=abc") == set()
    assert parse("") == set()
