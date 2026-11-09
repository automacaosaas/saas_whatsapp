"""Login sob ataque (rodada de segurança): a fila das senhas não trava o app e quem chuta não tranca o dono do lado de fora.

- C1: o scrypt roda numa fila própria (2 linhas e 4 lugares de espera). Fila cheia, ou um IP com 2 conferências na
  fila, vira 429 na hora ("Muitas tentativas agora"), sem consultar o banco nem contar falha; senhas erradas também têm
  teto por IP. A prova com um uvicorn de verdade (95 logins errados) fica no relatório da rodada.
- C3: o navegador onde o dono já entrou guarda um cookie de aparelho assinado; ele não sofre o teto de falhas por e-mail.
- C4: os limites por IP contam o IPv6 pela rede /64, e produção avisa quando FORWARDED_ALLOW_IPS confia em qualquer um.
"""

import hashlib
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api import account as account_api
from app.api import business, limits
from app.api.deps import PASSWORD_CHECK_BUSY
from app.core import security
from app.core.config import Settings, production_warnings, settings
from app.core.security import (
    DEVICE_TOKEN_TTL_SECONDS,
    PasswordCheckBusy,
    device_token_valid,
    hash_password,
    new_device_token,
    verify_password,
)
from app.core.security_headers import SECURITY_HEADERS
from app.main import app
from app.models.account import Account
from app.models.workspace import Workspace
from app.tests.business_support import signup
from app.tests.security_support import PASSWORD, SIGNUP, access_events, https_client, set_cookies

EMAIL = "luiz@example.com"
NEW_PASSWORD = "uma frase nova e longa"


def from_ip(ip: str, cookies=None) -> TestClient:
    """Outro navegador, num IP escolhido (o mesmo app; o IP vem do ASGI, como o uvicorn entrega)."""

    async def asgi(scope, receive, send):
        await app({**scope, "client": (ip, 50000)}, receive, send)

    return TestClient(asgi, cookies=cookies)


def login(client: TestClient, password: str = PASSWORD, email: str = EMAIL):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def cookie_attributes(header: str) -> set[str]:
    return {part.strip().lower() for part in header.split(";")[1:]}


@pytest.fixture()
def fast_scrypt(monkeypatch):
    """Um scrypt de mentira, rápido e determinístico, que anota em que linha rodou e quantos rodaram juntos."""
    lock = threading.Lock()
    seen = {"threads": set(), "running": 0, "peak": 0, "delay": 0.0}

    def scrypt(secret, *, salt, n, r, p, dklen, maxmem):
        with lock:
            seen["threads"].add(threading.current_thread().name)
            seen["running"] += 1
            seen["peak"] = max(seen["peak"], seen["running"])
        time.sleep(seen["delay"])
        with lock:
            seen["running"] -= 1
        return hashlib.sha512(salt + secret).digest()[:dklen]

    monkeypatch.setattr(security.hashlib, "scrypt", scrypt)
    return seen


@contextmanager
def full_queue() -> Iterator[None]:
    """Ocupa todos os lugares da fila das senhas, como uma rajada de logins em andamento."""
    total = security.HASH_WORKERS + security.HASH_WAITING
    holding, release = threading.Barrier(total + 1), threading.Event()

    def hold() -> None:
        with security.password_check_slot():
            holding.wait(5)
            release.wait(5)

    threads = [threading.Thread(target=hold) for _ in range(total)]
    for thread in threads:
        thread.start()
    holding.wait(5)
    try:
        yield
    finally:
        release.set()
        for thread in threads:
            thread.join(5)


# ---------- C1: a fila das senhas ----------

def test_the_hash_runs_in_its_own_pool_and_not_in_the_callers_thread(fast_scrypt) -> None:
    stored = hash_password("uma frase de teste")
    assert verify_password("uma frase de teste", stored)
    assert fast_scrypt["threads"] and all(name.startswith("mira-senha") for name in fast_scrypt["threads"])


def test_a_full_queue_refuses_at_once_and_frees_up_afterwards(fast_scrypt) -> None:
    stored = hash_password("uma frase de teste")
    with full_queue():
        started = time.perf_counter()
        with pytest.raises(PasswordCheckBusy):
            verify_password("uma frase de teste", stored)
        with pytest.raises(PasswordCheckBusy):
            hash_password("outra frase de teste")
        assert time.perf_counter() - started < 0.5  # recusado na hora, sem esperar a vez
    assert verify_password("uma frase de teste", stored)  # a fila andou: tudo volta ao normal


def test_login_with_a_full_queue_is_429_at_once_and_nothing_counts(client: TestClient, session_factory, fast_scrypt):
    signup(client)
    browser = TestClient(client.app)  # outro navegador, sem a marca do aparelho
    with full_queue():
        response = login(browser, "errada")

    assert response.status_code == 429
    assert response.json() == {"detail": "Muitas tentativas agora. Tente de novo em alguns segundos."}
    assert response.headers["retry-after"] == "2"
    assert {name.lower() for name in SECURITY_HEADERS} <= set(response.headers)
    assert access_events(session_factory) == ["signup"]  # nenhum login_failed: a senha nem foi conferida
    for _ in range(business.LOGIN_FAILURES):  # a tentativa recusada não gastou nenhuma das 5 falhas
        assert login(browser, "errada").status_code == 401
    assert login(browser).status_code == 429


def test_one_ip_holds_at_most_two_checks_and_other_ips_still_get_in(client: TestClient, fast_scrypt, monkeypatch):
    signup(client)
    monkeypatch.setitem(limits._checking, "203.0.113.9", limits.PASSWORD_CHECKS_PER_IP)  # 2 conferências em andamento

    busy = login(from_ip("203.0.113.9"))
    assert busy.status_code == 429 and busy.json()["detail"] == PASSWORD_CHECK_BUSY
    assert login(from_ip("198.51.100.4")).status_code == 200


def test_a_burst_from_one_ip_never_runs_more_than_two_hashes_and_the_app_keeps_answering(
    client: TestClient, fast_scrypt
) -> None:
    signup(client)
    fast_scrypt["delay"] = 0.2  # cada conferência leva 0,2 s, como o scrypt de verdade

    def guess(n: int) -> int:
        # O mesmo cliente do teste: o mesmo laço de eventos e as mesmas 40 linhas do servidor que o /api/me usa.
        return login(client, "errada", email=f"chute{n}@example.com").status_code

    with ThreadPoolExecutor(max_workers=48) as pool:
        futures = [pool.submit(guess, n) for n in range(48)]
        time.sleep(0.05)
        started = time.perf_counter()
        me = client.get("/api/me")
        me_seconds = time.perf_counter() - started
        statuses = [future.result() for future in futures]

    # Antes, as 40 linhas ficavam presas na fila das senhas e o /api/me esperava a rajada inteira (~5 s).
    assert me.status_code == 200 and me_seconds < 1.5
    assert set(statuses) <= {401, 429} and statuses.count(429) >= 30
    assert fast_scrypt["peak"] <= limits.PASSWORD_CHECKS_PER_IP


def test_wrong_passwords_are_capped_per_ip_across_emails(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(business, "LOGIN_FAILURES_PER_IP", 3)
    signup(client)
    attacker = from_ip("203.0.113.20")
    for n in range(3):
        assert login(attacker, "errada", email=f"inventado{n}@example.com").status_code == 401
    blocked = login(attacker, "errada", email="mais-um@example.com")
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == limits.TOO_MANY_ATTEMPTS

    owner = from_ip("198.51.100.30")
    for _ in range(5):  # login certo não é falha: o mesmo IP entra quantas vezes precisar
        assert login(owner).status_code == 200


def test_signup_with_a_full_queue_saves_nothing_and_does_not_spend_the_hourly_signup(
    client: TestClient, session_factory, fast_scrypt, monkeypatch
) -> None:
    monkeypatch.setattr(business, "SIGNUPS_PER_HOUR", 1)
    with full_queue():
        busy = client.post("/api/auth/signup", json=SIGNUP)
    assert busy.status_code == 429 and busy.json()["detail"] == PASSWORD_CHECK_BUSY
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Account)) == 0
        assert db.scalar(select(func.count()).select_from(Workspace)) == 0
    assert client.post("/api/auth/signup", json=SIGNUP).status_code == 201


def test_password_confirmation_with_a_full_queue_does_not_spend_a_try(
    client: TestClient, fast_scrypt, monkeypatch
) -> None:
    signup(client)
    monkeypatch.setattr(account_api, "PASSWORD_TRIES", 1)
    body = {"currentPassword": PASSWORD, "newPassword": NEW_PASSWORD}
    with full_queue():
        busy = client.post("/api/account/password", json=body)
    assert busy.status_code == 429 and busy.json()["detail"] == PASSWORD_CHECK_BUSY
    assert client.post("/api/account/password", json=body).status_code == 204


def test_an_old_hash_waits_for_the_next_login_when_the_queue_is_full(client: TestClient, monkeypatch) -> None:
    signup(client)
    client.post("/api/auth/logout")
    calls = []

    def busy_rehash(password: str) -> str:
        calls.append(1)
        raise PasswordCheckBusy()

    monkeypatch.setattr(business, "needs_rehash", lambda stored: True)
    monkeypatch.setattr(business, "hash_password", busy_rehash)
    assert login(client).status_code == 200  # a senha conferiu: o dono entra mesmo sem regravar o hash agora
    assert calls == [1]


# ---------- C3: o navegador do dono não fica trancado ----------

def lock_the_email_from_many_ips() -> None:
    for n in range(business.LOGIN_FAILURES_PER_EMAIL):
        assert login(from_ip(f"198.51.100.{n}"), "errada").status_code == 401


def test_guesses_from_many_ips_do_not_lock_the_owners_browser_out(client: TestClient) -> None:
    signup(client)  # este navegador ganha a marca do aparelho
    client.post("/api/auth/logout")
    lock_the_email_from_many_ips()

    assert login(from_ip("203.0.113.50")).status_code == 429  # navegador nunca usado: o teto do e-mail vale
    owner = from_ip("203.0.113.51", cookies=client.cookies)  # o navegador do dono, até de outro IP
    assert login(owner).status_code == 200
    # O login do dono não apaga os chutes: os outros navegadores continuam trancados.
    assert login(from_ip("203.0.113.52")).status_code == 429


def test_the_owners_browser_still_has_the_per_email_and_ip_limit(client: TestClient) -> None:
    signup(client)
    for _ in range(business.LOGIN_FAILURES):
        assert login(client, "errada").status_code == 401
    assert login(client).status_code == 429


def test_a_device_mark_from_another_account_or_a_forged_one_does_not_help(client: TestClient, session_factory) -> None:
    signup(client, email="b@example.com", company="Outra")  # a marca deste navegador é da conta B
    signup(TestClient(client.app))  # a conta do Luiz, em outro navegador
    with session_factory() as db:
        luiz_id = db.scalar(select(Account.id).where(Account.email == EMAIL))
    lock_the_email_from_many_ips()

    assert login(from_ip("203.0.113.60", cookies=client.cookies)).status_code == 429
    forged = {"mira_device": f"{luiz_id}.{int(time.time())}.AAAAAAAAAAAA.{'B' * 43}"}
    assert login(from_ip("203.0.113.61", cookies=forged)).status_code == 429


def test_changing_the_password_replaces_every_device_mark(client: TestClient) -> None:
    signup(client)
    phone = TestClient(client.app)
    assert login(phone).status_code == 200
    old_phone_mark = {"mira_device": phone.cookies.get("mira_device")}

    response = client.post("/api/account/password", json={"currentPassword": PASSWORD, "newPassword": NEW_PASSWORD})
    assert response.status_code == 204
    assert any(c.startswith("mira_device=") for c in set_cookies(response))  # este aparelho ganha uma marca nova
    lock_the_email_from_many_ips()

    assert login(from_ip("203.0.113.70", cookies=client.cookies), NEW_PASSWORD).status_code == 200
    assert login(from_ip("203.0.113.71", cookies=old_phone_mark), NEW_PASSWORD).status_code == 429


def test_device_cookie_attributes_in_development_and_production(client: TestClient, monkeypatch) -> None:
    [device] = [c for c in set_cookies(client.post("/api/auth/signup", json=SIGNUP)) if c.startswith("mira_device=")]
    attributes = cookie_attributes(device)
    assert {"httponly", "path=/", "samesite=strict", f"max-age={DEVICE_TOKEN_TTL_SECONDS}"} <= attributes
    assert "secure" not in attributes

    monkeypatch.setattr(settings, "app_env", "production")
    browser = https_client(client)
    response = browser.post("/api/auth/signup", json={**SIGNUP, "email": "b@example.com"})
    [device] = [c for c in set_cookies(response) if c.startswith("__Host-mira_device=")]
    attributes = cookie_attributes(device)
    assert {"secure", "httponly", "path=/", "samesite=strict"} <= attributes
    assert not any(attribute.startswith("domain=") for attribute in attributes)


def test_logout_keeps_the_device_mark_and_deleting_the_account_removes_it(client: TestClient) -> None:
    signup(client)
    logout = client.post("/api/auth/logout")
    assert not any(c.startswith("mira_device=") for c in set_cookies(logout))
    assert client.cookies.get("mira_device")

    assert login(client).status_code == 200
    deleted = client.request("DELETE", "/api/account", json={"password": PASSWORD})
    assert deleted.status_code == 204
    [cleared] = [c for c in set_cookies(deleted) if c.startswith("mira_device=")]
    assert "max-age=0" in cookie_attributes(cleared)


def test_the_device_token_is_signed_with_the_current_password_and_expires() -> None:
    token = new_device_token(7, "scrypt$atual", now=1_000_000)
    assert device_token_valid(token, 7, "scrypt$atual", now=1_000_000)
    assert device_token_valid(token, 7, "scrypt$atual", now=1_000_000 + DEVICE_TOKEN_TTL_SECONDS)
    assert not device_token_valid(token, 7, "scrypt$atual", now=1_000_001 + DEVICE_TOKEN_TTL_SECONDS)  # venceu
    assert not device_token_valid(token, 8, "scrypt$atual", now=1_000_000)  # outra conta
    assert not device_token_valid(token, 7, "scrypt$nova", now=1_000_000)  # a senha mudou
    account, issued, nonce, signature = token.split(".")
    tampered = ".".join((account, str(int(issued) + 1), nonce, signature))
    for junk in (None, "", "lixo", tampered, token + "x", token.replace("7.", "７.", 1), f"7.1.{nonce}.{'A' * 43}"):
        assert not device_token_valid(junk, 7, "scrypt$atual", now=1_000_000)


# ---------- C4: o IP dos limites ----------

@pytest.mark.parametrize(
    ("host", "key"),
    [
        ("203.0.113.7", "203.0.113.7"),
        ("2001:db8:abcd:12:1:2:3:4", "2001:db8:abcd:12::/64"),
        ("2001:db8:abcd:12:ffff:ffff:ffff:ffff", "2001:db8:abcd:12::/64"),  # o mesmo cliente, outro endereço da rede
        ("::ffff:198.51.100.9", "198.51.100.9"),
        ("fe80::1%eth0", "fe80::/64"),
        ("testclient", "testclient"),
        ("", "desconhecido"),
    ],
)
def test_the_limit_key_groups_an_ipv6_client_by_its_64_network(host: str, key: str) -> None:
    assert limits.limit_ip(host) == key


def test_rotating_ipv6_addresses_inside_one_network_does_not_escape_the_login_limit(client: TestClient) -> None:
    signup(client)
    for n in range(business.LOGIN_FAILURES):
        assert login(from_ip(f"2001:db8:1:2::{n + 1:x}"), "errada").status_code == 401
    assert login(from_ip("2001:db8:1:2::ffff")).status_code == 429
    assert login(from_ip("2001:db8:1:3::1")).status_code == 200  # outra rede /64 segue normal


def test_production_warns_when_any_proxy_is_trusted() -> None:
    warned = production_warnings(Settings(_env_file=None, app_env="production", forwarded_allow_ips="*"))
    assert any("FORWARDED_ALLOW_IPS" in message for message in warned)
    pinned = production_warnings(Settings(_env_file=None, app_env="production", forwarded_allow_ips="10.0.0.5"))
    assert not any("FORWARDED_ALLOW_IPS" in message for message in pinned)
    assert production_warnings(Settings(_env_file=None, forwarded_allow_ips="*")) == []  # fora de produção, nada
