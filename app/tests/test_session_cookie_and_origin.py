"""Sessão e origem (F1.8): cookie __Host-mira_session em produção e a checagem de Origin/Sec-Fetch-Site nos pedidos
que mudam dados."""

import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from starlette.datastructures import Headers

from app.core import origin_check
from app.core.config import Settings, settings
from app.core.origin_check import CROSS_ORIGIN, allows, normalize_origin
from app.core.security_headers import FRAME_ANCESTORS_CSP
from app.models.account import Account
from app.tests.business_support import signup
from app.tests.security_support import (
    CROSS_SITE,
    PASSWORD,
    SAME_ORIGIN,
    SIGNUP,
    access_rows,
    https_client,
    set_cookies,
)

LOGIN = {"email": "luiz@example.com", "password": PASSWORD}


def cookie_attributes(header: str) -> set[str]:
    return {part.strip().lower() for part in header.split(";")[1:]}


# ---------- o nome e os atributos do cookie ----------

def test_cookie_name_depends_on_the_environment() -> None:
    assert Settings(_env_file=None).session_cookie == "mira_session"
    assert Settings(_env_file=None, app_env="production").session_cookie == "__Host-mira_session"
    # Um nome já com o prefixo no .env não ganha outro.
    assert Settings(_env_file=None, app_env="production", session_cookie_name="__Host-x").session_cookie == "__Host-x"
    assert Settings(_env_file=None, session_cookie_name="__Host-x").session_cookie == "x"


def test_development_keeps_the_plain_cookie_that_works_on_localhost(client: TestClient) -> None:
    response = client.post("/api/auth/signup", json=SIGNUP)
    cookies = set_cookies(response)
    # A sessão e a marca do aparelho (cookie de aparelho, contra o bloqueio do dono); nada de apagar outro nome.
    assert sorted(c.split("=", 1)[0] for c in cookies) == ["mira_device", "mira_session"]
    assert not any("max-age=0" in cookie_attributes(c) for c in cookies)
    [cookie] = [c for c in cookies if c.startswith("mira_session=")]
    attributes = cookie_attributes(cookie)
    assert {"httponly", "path=/", "samesite=lax"} <= attributes
    assert "secure" not in attributes
    assert client.get("/api/me").status_code == 200


def test_production_cookie_is_host_prefixed_secure_and_without_domain(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    browser = https_client(client)
    response = browser.post("/api/auth/signup", json=SIGNUP)
    assert response.status_code == 201

    cookies = set_cookies(response)
    [session] = [c for c in cookies if c.startswith("__Host-mira_session=")]
    attributes = cookie_attributes(session)
    assert {"secure", "httponly", "path=/", "samesite=lax"} <= attributes
    assert not any(attribute.startswith("domain=") for attribute in attributes)
    # O cookie sem prefixo de antes desta versão sai do navegador.
    [old] = [c for c in cookies if c.startswith("mira_session=")]
    assert "max-age=0" in cookie_attributes(old)

    assert browser.get("/api/me").status_code == 200


def test_production_ignores_a_session_in_the_unprefixed_cookie(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    browser = https_client(client)
    browser.post("/api/auth/signup", json=SIGNUP)
    token = browser.cookies.get("__Host-mira_session")
    assert token

    planted = https_client(client)  # outro navegador, com o token num cookie que um subdomínio conseguiria plantar
    assert planted.get("/api/me", headers={"Cookie": f"mira_session={token}"}).status_code == 401
    assert planted.get("/api/me", headers={"Cookie": f"__Host-mira_session={token}"}).status_code == 200


def test_production_logout_clears_the_host_cookie_with_the_same_attributes(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    browser = https_client(client)
    browser.post("/api/auth/signup", json=SIGNUP)

    response = browser.post("/api/auth/logout")
    assert response.status_code == 204
    cookies = set_cookies(response)
    [cleared] = [c for c in cookies if c.startswith("__Host-mira_session=")]
    assert {"max-age=0", "secure", "path=/"} <= cookie_attributes(cleared)
    assert any(c.startswith("mira_session=") and "max-age=0" in cookie_attributes(c) for c in cookies)
    assert browser.get("/api/me").status_code == 401


# ---------- a regra de origem ----------

def headers(**values: str) -> Headers:
    return Headers(headers={name.replace("_", "-"): value for name, value in values.items()})


@pytest.mark.parametrize(
    ("method", "path", "given", "expected"),
    [
        ("POST", "/api/auth/login", headers(sec_fetch_site="same-origin"), True),
        ("POST", "/api/auth/login", headers(sec_fetch_site="none"), True),  # a pessoa abriu o endereço
        ("POST", "/api/auth/login", headers(sec_fetch_site="cross-site", origin="https://golpe.example"), False),
        ("POST", "/api/auth/login", headers(sec_fetch_site="same-site", origin="https://outro.mira.app"), False),
        ("DELETE", "/api/account", headers(sec_fetch_site="Cross-Site"), False),
        ("PATCH", "/api/brain/facts/1", headers(sec_fetch_site="cross-site"), False),
        ("PUT", "/api/connections/site", headers(sec_fetch_site="cross-site"), False),
        # Sem Sec-Fetch-Site (navegador antigo): vale o Origin comparado com o Host.
        ("POST", "/api/threads", headers(origin="https://app.mira.app", host="app.mira.app"), True),
        ("POST", "/api/threads", headers(origin="http://localhost:5173", host="localhost:5173"), True),
        ("POST", "/api/threads", headers(origin="https://APP.mira.app:443", host="app.mira.app"), True),
        ("POST", "/api/threads", headers(origin="https://golpe.example", host="app.mira.app"), False),
        ("POST", "/api/threads", headers(origin="null", host="app.mira.app"), False),
        ("POST", "/api/threads", headers(origin="file://", host="app.mira.app"), False),
        ("POST", "/api/threads", headers(origin="https://app.mira.app:8443", host="app.mira.app"), False),
        # Sem nenhum dos dois não é navegador (curl, testes, servidores).
        ("POST", "/api/threads", headers(), True),
        # Ler nunca é barrado; o webhook da Meta tem a assinatura dele.
        ("GET", "/api/me", headers(sec_fetch_site="cross-site"), True),
        ("HEAD", "/", headers(sec_fetch_site="cross-site"), True),
        ("OPTIONS", "/api/threads", headers(sec_fetch_site="cross-site"), True),
        ("POST", "/webhook", headers(sec_fetch_site="cross-site", origin="https://golpe.example"), True),
        ("POST", "/qualquer-outra", headers(sec_fetch_site="cross-site"), False),
    ],
)
def test_origin_rule(method: str, path: str, given: Headers, expected: bool) -> None:
    assert allows(method, path, given) is expected


def test_app_base_url_is_always_a_trusted_origin(monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_base_url", "https://app.mira.app/")
    assert origin_check.trusted_origins() == {"https://app.mira.app"}
    assert allows("POST", "/api/threads", headers(sec_fetch_site="same-site", origin="https://app.mira.app"))
    assert not allows("POST", "/api/threads", headers(sec_fetch_site="same-site", origin="https://api.mira.app"))
    monkeypatch.setattr(settings, "app_base_url", "")
    assert origin_check.trusted_origins() == frozenset()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://App.Mira.app", "https://app.mira.app"),
        ("https://app.mira.app:443/qualquer/caminho", "https://app.mira.app"),
        ("http://localhost:5173", "http://localhost:5173"),
        ("http://[::1]:8000", "http://[::1]:8000"),
        ("null", None),
        ("ftp://app.mira.app", None),
        ("https://app.mira.app:99999", None),
        ("", None),
    ],
)
def test_origins_are_compared_in_the_browser_format(raw: str, expected: str | None) -> None:
    assert normalize_origin(raw) == expected


# ---------- a regra aplicada na API ----------

def test_a_cross_site_login_is_refused_before_anything_runs(client: TestClient, session_factory, caplog) -> None:
    signup(client)
    client.post("/api/auth/logout")
    before = access_rows(session_factory)

    with caplog.at_level(logging.WARNING, logger=origin_check.__name__):
        response = client.post("/api/auth/login", json=LOGIN, headers=CROSS_SITE)

    assert response.status_code == 403
    assert response.json() == {"detail": CROSS_ORIGIN}
    assert "set-cookie" not in response.headers
    # Os cabeçalhos de segurança valem também para o 403.
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["content-security-policy"] == FRAME_ANCESTORS_CSP
    assert access_rows(session_factory) == before  # nem o registro de acesso: o pedido nem chegou na rota
    assert "cross-origin request blocked method=POST path=/api/auth/login" in caplog.text
    assert "origin=https://golpe.example" in caplog.text and PASSWORD not in caplog.text

    assert client.post("/api/auth/login", json=LOGIN, headers=SAME_ORIGIN).status_code == 200


def test_a_cross_site_signup_creates_nothing(client: TestClient, session_factory) -> None:
    response = client.post("/api/auth/signup", json=SIGNUP, headers=CROSS_SITE)
    assert response.status_code == 403
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Account)) == 0
    assert client.post("/api/auth/signup", json=SIGNUP, headers=SAME_ORIGIN).status_code == 201


def test_another_site_cannot_delete_the_account_even_with_the_cookie(client: TestClient, session_factory) -> None:
    signup(client)
    response = client.request("DELETE", "/api/account", json={"password": PASSWORD}, headers=CROSS_SITE)
    assert response.status_code == 403
    assert client.get("/api/me").status_code == 200
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Account)) == 1


def test_old_browsers_are_checked_by_the_origin_header(client: TestClient) -> None:
    signup(client)
    for origin in ("https://golpe.example", "null", "http://testserver.golpe.example"):
        assert client.post("/api/auth/logout", headers={"Origin": origin}).status_code == 403, origin
    assert client.get("/api/me").status_code == 200  # ninguém de fora encerrou a sessão
    assert client.post("/api/auth/logout", headers={"Origin": "http://testserver"}).status_code == 204
    assert client.get("/api/me").status_code == 401


def test_reading_and_the_meta_webhook_are_never_blocked(client: TestClient) -> None:
    assert client.get("/api/me", headers=CROSS_SITE).status_code == 401  # 401 da sessão, não 403
    webhook = client.post("/webhook", content=b"{}", headers={**CROSS_SITE, "Content-Type": "application/json"})
    assert webhook.status_code == 200
