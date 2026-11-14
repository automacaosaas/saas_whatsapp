"""Senhas (F1.8): scrypt com N=2^17 (o mínimo da OWASP), regravação no login e a lista de senhas comuns."""

import hashlib
import threading
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.deps import COMMON_PASSWORD
from app.core import security
from app.core.security import (
    COMMON_PASSWORDS_FILE,
    dummy_password_hash,
    hash_password,
    is_common_password,
    needs_rehash,
    verify_password,
)
from app.models.access_log import AccessLog
from app.models.account import Account
from app.tests.business_support import signup
from app.tests.security_support import PASSWORD, legacy_hash

CURRENT_PREFIX = "scrypt$131072$8$1$"


def stored_hash(session_factory, email: str = "luiz@example.com") -> str:
    with session_factory() as db:
        return db.scalar(select(Account.password_hash).where(Account.email == email))


def login(client: TestClient, password: str, email: str = "luiz@example.com"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


# ---------- o hash ----------

def test_new_hashes_use_scrypt_with_n_2_17_r_8_p_1() -> None:
    stored = hash_password("frase longa de teste")
    scheme, n, r, p, salt, digest = stored.split("$")
    assert (scheme, int(n), int(r), int(p)) == ("scrypt", 2**17, 8, 1)
    assert stored.startswith(CURRENT_PREFIX)
    assert len(security.base64.b64decode(salt)) == 16 and len(security.base64.b64decode(digest)) == 64
    assert verify_password("frase longa de teste", stored)
    assert not verify_password("frase longa de test", stored)
    assert not needs_rehash(stored)
    assert hash_password("frase longa de teste") != stored  # sal novo a cada vez


def test_hashes_from_before_still_work_and_ask_to_be_rewritten() -> None:
    old = legacy_hash("minha frase antiga")
    assert verify_password("minha frase antiga", old)
    assert not verify_password("outra frase", old)
    assert needs_rehash(old)


@pytest.mark.parametrize(
    "stored",
    [
        "lixo",
        "",
        "bcrypt$12$abc",
        "scrypt$abc$8$1$c2FsdA==$ZGlnZXN0",
        "scrypt$1000$8$1$c2FsdGRlMTZieXRlcyE=$" + "A" * 88,  # N que não é potência de 2
        f"scrypt${2**22}$8$1$c2FsdGRlMTZieXRlcyE=$" + "A" * 88,  # pediria 4 GiB de memória
        "scrypt$16384$8$1$não-é-base64$" + "A" * 88,
        "scrypt$16384$8$1$c2FsdGRlMTZieXRlcyE=$QUJD",  # resumo curto demais
    ],
)
def test_strange_hashes_never_verify_and_ask_to_be_rewritten(stored: str, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(security.hashlib, "scrypt", lambda *a, **k: calls.append(1) or b"x" * 64)
    assert verify_password("qualquer coisa", stored) is False
    assert needs_rehash(stored) is True
    assert calls == []  # nada foi calculado: um valor estranho no banco não gasta memória nem tempo


def test_a_text_with_an_invalid_character_still_hashes_the_same_way() -> None:
    stored = hash_password("frase com \ud800 no meio")
    assert verify_password("frase com \ud800 no meio", stored)
    assert not verify_password("frase com  no meio", stored)


def test_the_dummy_hash_is_made_once_with_the_current_parameters() -> None:
    first = dummy_password_hash()
    assert first is dummy_password_hash()
    assert first.startswith(CURRENT_PREFIX) and not needs_rehash(first)


def test_at_most_two_hashes_run_at_the_same_time(monkeypatch) -> None:
    lock = threading.Lock()
    state = {"running": 0, "peak": 0}

    def slow_scrypt(secret, *, salt, n, r, p, dklen, maxmem):
        assert maxmem > 128 * r * n  # o padrão do OpenSSL (32 MiB) não caberia o N=2^17
        with lock:
            state["running"] += 1
            state["peak"] = max(state["peak"], state["running"])
        time.sleep(0.05)
        with lock:
            state["running"] -= 1
        return hashlib.sha512(salt + secret).digest()[:dklen]

    monkeypatch.setattr(security.hashlib, "scrypt", slow_scrypt)
    threads = [threading.Thread(target=hash_password, args=(f"senha número {i}",)) for i in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert state["peak"] == 2


# ---------- regravar no login ----------

def test_login_rewrites_an_old_hash_with_the_current_parameters(client: TestClient, session_factory) -> None:
    signup(client)
    client.post("/api/auth/logout")
    with session_factory() as db:
        account = db.scalar(select(Account).where(Account.email == "luiz@example.com"))
        account.password_hash = legacy_hash(PASSWORD)
        db.commit()

    assert login(client, "senha-errada").status_code == 401
    assert stored_hash(session_factory) == legacy_hash(PASSWORD)  # senha errada não mexe em nada

    assert login(client, PASSWORD).status_code == 200
    rewritten = stored_hash(session_factory)
    assert rewritten.startswith(CURRENT_PREFIX) and verify_password(PASSWORD, rewritten)

    client.post("/api/auth/logout")
    assert login(client, PASSWORD).status_code == 200
    assert stored_hash(session_factory) == rewritten  # já está no atual: não regrava de novo


# ---------- senhas comuns ----------

def test_the_list_has_at_least_the_3000_most_common_passwords() -> None:
    lines = COMMON_PASSWORDS_FILE.read_text(encoding="utf-8").splitlines()
    entries = [line for line in lines if line.strip() and not line.startswith("#")]
    assert len([entry for entry in entries if len(entry) >= 8]) >= 3000  # ASVS 5.0, 6.2.4
    assert len(entries) == len(set(entries))
    assert all(entry == entry.strip().casefold() for entry in entries)


@pytest.mark.parametrize(
    "password",
    ["12345678", "password", "Senha123", " senha123 ", "QWERTY123", "1q2w3e4r", "flamengo123", "mira2026", "123mudar",
     "minhasenha", "Brasil2026", "maria123", "luvela2026", "Luvela@123"],
)
def test_common_passwords_are_recognized_without_caring_about_case_or_spaces(password: str) -> None:
    assert is_common_password(password)


@pytest.mark.parametrize(
    "password",
    ["senha-segura", "senha-nova-123", "outra-senha-forte", "mais-uma-senha", "cavalo correto bateria grampo",
     "Mira, guarde isso: 7 bananas azuis", "Luvela, guarde isso: 7 bananas azuis"],
)
def test_other_passwords_pass(password: str) -> None:
    assert not is_common_password(password)


def test_signup_refuses_a_common_password_and_saves_nothing(client: TestClient, session_factory) -> None:
    response = client.post(
        "/api/auth/signup", json={"name": "Luiz", "email": "a@example.com", "password": "Senha123 ", "company": "A"}
    )
    assert response.status_code == 422
    assert response.json() == {"detail": COMMON_PASSWORD}
    assert "set-cookie" not in response.headers
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Account)) == 0
        assert db.scalar(select(func.count()).select_from(AccessLog)) == 0


def test_an_email_already_in_use_is_answered_before_the_password_rule(client: TestClient) -> None:
    signup(client)
    response = client.post(
        "/api/auth/signup", json={"name": "X", "email": "luiz@example.com", "password": "12345678", "company": "Y"}
    )
    assert response.status_code == 409


def test_changing_to_a_common_password_is_refused_without_spending_an_attempt(client: TestClient) -> None:
    signup(client)
    for _ in range(6):  # mais que as 5 tentativas da janela: nenhuma conta
        response = client.post(
            "/api/account/password", json={"currentPassword": PASSWORD, "newPassword": "Flamengo123"}
        )
        assert response.status_code == 422
        assert response.json() == {"detail": COMMON_PASSWORD}

    client.post("/api/auth/logout")
    assert login(client, PASSWORD).status_code == 200  # a senha não mudou
    changed = client.post(
        "/api/account/password", json={"currentPassword": PASSWORD, "newPassword": "uma frase só minha"}
    )
    assert changed.status_code == 204
