"""Respostas de erro (rodada de segurança, C2): toda resposta leva os cabeçalhos de segurança, até o 500 de um erro
inesperado, e um id gigante na rota é 404, nunca 500. A documentação da API segue fechada em produção (processo novo)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.database import MAX_ID, valid_id
from app.core.security_headers import SECURITY_HEADERS, SecurityHeadersMiddleware
from app.main import MiraAPI, app
from app.services.business import watch
from app.tests.business_support import signup
from app.tests.security_support import CROSS_SITE, PASSWORD

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {name.lower() for name in SECURITY_HEADERS} | {"content-security-policy"}


def missing_headers(response) -> set[str]:
    return EXPECTED - set(response.headers)


# ---------- ids gigantes ----------

@pytest.mark.parametrize("value", [MAX_ID + 1, 2**70, 9999999999999999999, MAX_ID, 0, -1])
def test_an_id_the_database_cannot_hold_is_404_with_the_headers(client: TestClient, value: int) -> None:
    signup(client)
    responses = {
        "automation": client.patch(f"/api/automations/{value}", json={"active": False}),
        "notice": client.post(f"/api/notices/{value}/dismiss"),
    }
    assert {name: r.status_code for name, r in responses.items()} == {"automation": 404, "notice": 404}
    assert responses["automation"].json() == {"detail": "Rotina não encontrada."}
    assert responses["notice"].json() == {"detail": "Aviso não encontrado."}
    assert all(not missing_headers(r) for r in responses.values())


def test_valid_id_is_the_range_of_a_signed_64_bit_column() -> None:
    assert MAX_ID == 2**63 - 1
    assert [valid_id(v) for v in (-1, 0, 1, MAX_ID, MAX_ID + 1, 2**70)] == [False, False, True, True, False, False]


def test_dismissing_a_real_notice_still_works(client: TestClient) -> None:
    signup(client)
    notices = client.get("/api/notices").json()["notices"]
    assert notices
    response = client.post(f"/api/notices/{notices[0]['id']}/dismiss")
    assert response.status_code == 200
    assert notices[0]["id"] not in [n["id"] for n in response.json()["notices"]]


# ---------- cabeçalhos em todo erro ----------

def test_an_unexpected_error_is_a_500_with_the_security_headers(client: TestClient, monkeypatch) -> None:
    signup(client)

    def broken(*_args, **_kwargs):
        raise RuntimeError("defeito de propósito")

    monkeypatch.setattr(watch, "overview", broken)
    browser = TestClient(client.app, cookies=client.cookies, raise_server_exceptions=False)
    response = browser.get("/api/notices")

    assert response.status_code == 500
    assert response.text == "Internal Server Error"  # sem traço do erro
    assert not missing_headers(response)


def test_the_security_headers_wrap_the_whole_app_even_the_server_error_layer() -> None:
    assert isinstance(app, MiraAPI)
    assert isinstance(app.build_middleware_stack(), SecurityHeadersMiddleware)


def test_every_kind_of_error_carries_the_security_headers(client: TestClient, monkeypatch) -> None:
    signup(client)
    from app.core.config import settings

    monkeypatch.setattr(settings, "document_max_bytes", 10)
    responses = {
        404: client.get("/api/nao-existe"),
        405: client.delete("/api/me"),
        413: client.post("/api/documents", content=b"x" * 11, headers={"X-File-Name": "nota.xml"}),
        422: client.post("/api/brain/facts", json={"layer": "nada"}),
        403: client.post("/api/auth/login", json={"email": "luiz@example.com", "password": PASSWORD}, headers=CROSS_SITE),
    }
    for _ in range(6):
        client.post("/api/account/password", json={"currentPassword": "errada", "newPassword": "uma frase nova longa"})
    responses[429] = client.post(
        "/api/account/password", json={"currentPassword": "errada", "newPassword": "uma frase nova longa"}
    )
    assert {code: r.status_code for code, r in responses.items()} == {code: code for code in responses}
    assert {code: missing_headers(r) for code, r in responses.items()} == {code: set() for code in responses}


# ---------- documentação fechada em produção, num processo novo ----------

def test_a_fresh_production_process_hides_the_docs_and_keeps_the_headers_on_every_answer(tmp_path: Path) -> None:
    script = (
        "from fastapi import APIRouter\n"
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "boom = APIRouter()\n"
        "@boom.get('/api/_erro-de-proposito')\n"
        "def erro():\n"
        "    raise RuntimeError('de proposito')\n"
        "app.include_router(boom)\n"
        "client = TestClient(app, raise_server_exceptions=False)\n"
        f"want = {sorted(EXPECTED | {'strict-transport-security'})!r}\n"
        "for path in ('/docs', '/redoc', '/openapi.json', '/docs/oauth2-redirect', '/api/_erro-de-proposito', '/health'):\n"
        "    r = client.get(path)\n"
        "    print(path, r.status_code, sorted(h for h in want if h not in r.headers))\n"
    )
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT),
        "APP_ENV": "production",
        "DATABASE_URL": f"sqlite:///{(tmp_path / 'docs.db').as_posix()}",  # nunca o app.db
        "SCHEDULER_ENABLED": "false",
        "WEB_DIST_DIR": str(tmp_path / "sem-build"),
        "ANTHROPIC_API_KEY": "",
        "DEEPGRAM_API_KEY": "",
    }
    # cwd fora do repositório: o processo novo nem lê o .env.
    result = subprocess.run(
        [sys.executable, "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=180
    )
    assert result.returncode == 0, result.stderr
    lines = [line for line in result.stdout.splitlines() if line.startswith("/")]
    assert lines == [
        "/docs 404 []",
        "/redoc 404 []",
        "/openapi.json 404 []",
        "/docs/oauth2-redirect 404 []",
        "/api/_erro-de-proposito 500 []",
        "/health 200 []",
    ]
