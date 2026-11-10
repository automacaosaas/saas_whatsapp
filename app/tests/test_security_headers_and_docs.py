"""Cabeçalhos, CSP, documentação fechada em produção, avisos de produção e honestidade da IA (F1.8)."""

import logging
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import web_build
from app.core.config import Settings, log_production_warnings, production_warnings, settings, whatsapp_real_send_problems
from app.core.security_headers import FRAME_ANCESTORS_CSP, SECURITY_HEADERS
from app.main import api_docs_urls

ROOT = Path(__file__).resolve().parents[2]
SAFE_WEBHOOK = {
    "whatsapp_require_signature": True,
    "whatsapp_app_secret": "segredo-do-app",
    "whatsapp_verify_token": "um-token-longo-e-aleatorio",
}


def csp_directives(policy: str) -> dict[str, str]:
    return {part.split(" ", 1)[0]: part.split(" ", 1)[1] for part in (p.strip() for p in policy.split(";")) if part}


# ---------- cabeçalhos ----------

def test_the_microphone_is_allowed_only_for_mira_itself(client: TestClient) -> None:
    for path in ("/health", "/api/me", "/docs"):
        response = client.get(path)
        assert response.headers["permissions-policy"] == "camera=(), microphone=(self), geolocation=()"
        assert response.headers["cross-origin-opener-policy"] == "same-origin"
    assert SECURITY_HEADERS["Permissions-Policy"] == "camera=(), microphone=(self), geolocation=()"


def test_no_response_can_be_framed_by_another_site(client: TestClient) -> None:
    for path in ("/health", "/api/me", "/api/nao-existe", "/docs", "/openapi.json"):
        response = client.get(path)
        assert response.headers["content-security-policy"] == FRAME_ANCESTORS_CSP, path
        assert response.headers["x-frame-options"] == "DENY"
    assert client.post("/api/auth/login", json={}).headers["content-security-policy"] == FRAME_ANCESTORS_CSP


def test_the_app_page_keeps_its_full_csp_and_build_files_get_the_frame_rule(
    client: TestClient, tmp_path: Path, monkeypatch
) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Mira</title>", encoding="utf-8")
    (dist / "assets" / "index-Ab12.js").write_text("console.log(1)", encoding="utf-8")
    monkeypatch.setattr(settings, "web_dist_dir", str(dist))

    assert client.get("/cerebro").headers["content-security-policy"] == web_build.CONTENT_SECURITY_POLICY
    assert client.get("/assets/index-Ab12.js").headers["content-security-policy"] == FRAME_ANCESTORS_CSP


def test_app_csp_blocks_plugins_and_base_tags_and_lets_recorded_audio_play() -> None:
    directives = csp_directives(web_build.CONTENT_SECURITY_POLICY)
    assert directives["object-src"] == "'none'"  # ASVS 5.0, 3.4.3
    assert directives["base-uri"] == "'none'"
    assert directives["frame-ancestors"] == "'none'"
    assert directives["media-src"] == "'self' blob:"  # o áudio gravado pelo dono, antes de ir
    assert directives["default-src"] == "'self'"
    assert directives["connect-src"] == "'self'"  # a voz vai para a própria API, nunca direto a um provedor
    policy = web_build.CONTENT_SECURITY_POLICY
    assert "'unsafe-eval'" not in policy and "*" not in policy and "http:" not in policy


# ---------- documentação da API ----------

def test_docs_urls_switch_with_the_environment(monkeypatch) -> None:
    assert api_docs_urls() == {"docs_url": "/docs", "redoc_url": "/redoc", "openapi_url": "/openapi.json"}
    monkeypatch.setattr(settings, "app_env", "production")
    assert api_docs_urls() == {"docs_url": None, "redoc_url": None, "openapi_url": None}


def test_the_real_app_hides_its_docs_in_production(tmp_path: Path) -> None:
    script = (
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "client = TestClient(app)\n"
        "paths = ('/docs', '/redoc', '/openapi.json', '/docs/oauth2-redirect', '/health')\n"
        "print([client.get(path).status_code for path in paths])\n"
    )
    env = {
        **os.environ,
        "APP_ENV": "production",
        "DATABASE_URL": f"sqlite:///{(tmp_path / 'docs.db').as_posix()}",  # nunca o app.db
        "SCHEDULER_ENABLED": "false",
        "WEB_DIST_DIR": str(tmp_path / "sem-build"),
        "ANTHROPIC_API_KEY": "",
    }
    result = subprocess.run(
        [sys.executable, "-c", script], cwd=ROOT, env=env, capture_output=True, text=True, timeout=180
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().splitlines()[-1] == "[404, 404, 404, 404, 200]"


def test_docs_stay_open_outside_production(client: TestClient) -> None:
    assert client.get("/openapi.json").status_code == 200
    assert "swagger" in client.get("/docs").text.lower()


# ---------- avisos de produção ----------

def test_production_with_sqlite_and_default_webhook_only_warns() -> None:
    found = production_warnings(Settings(_env_file=None, app_env="production"))
    assert any("SQLite" in message for message in found)
    assert any("WHATSAPP_REQUIRE_SIGNATURE=false is ignored" in message for message in found)
    assert any("change-me" in message for message in found)


def test_nothing_to_warn_outside_production_or_when_production_is_ready() -> None:
    assert production_warnings(Settings(_env_file=None)) == []
    ready = Settings(
        _env_file=None, app_env="production", database_url="postgresql+psycopg://mira:senha@db:5432/mira",
        ai_monthly_budget_usd=50, **SAFE_WEBHOOK,  # o orçamento do mês com valor (docs/MIRA_IA_EVOLUCAO.md, seção 7)
    )
    assert production_warnings(ready) == []


def test_real_sends_add_their_own_warnings_in_production() -> None:
    config = Settings(_env_file=None, app_env="production", whatsapp_mock_mode=False, whatsapp_api_version="v20.0")
    found = production_warnings(config)
    assert any("real WhatsApp sends will be refused" in message and "v20.0" in message for message in found)


def test_startup_logs_the_production_warnings(client: TestClient, monkeypatch, caplog) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "database_url", "sqlite:///./nao-abre.db")  # só lido para o aviso
    with caplog.at_level(logging.WARNING, logger="app.core.config"), TestClient(client.app):
        pass
    assert "production check: DATABASE_URL uses SQLite" in caplog.text


def test_log_production_warnings_returns_what_it_logged(caplog) -> None:
    config = Settings(_env_file=None, app_env="production")
    with caplog.at_level(logging.WARNING, logger="app.core.config"):
        found = log_production_warnings(config)
    assert found and all(message in caplog.text for message in found)


def test_real_send_problems_name_each_unsafe_setting() -> None:
    problems = whatsapp_real_send_problems(Settings(_env_file=None, whatsapp_api_version="v26.0/../../me"))
    text = " ".join(problems)
    for setting in ("WHATSAPP_API_VERSION", "WHATSAPP_REQUIRE_SIGNATURE", "WHATSAPP_APP_SECRET", "WHATSAPP_VERIFY_TOKEN"):
        assert setting in text
    assert whatsapp_real_send_problems(Settings(_env_file=None, **SAFE_WEBHOOK)) == []
    # Em produção a assinatura vale sempre, mesmo com WHATSAPP_REQUIRE_SIGNATURE=false.
    production = Settings(_env_file=None, app_env="production", **{**SAFE_WEBHOOK, "whatsapp_require_signature": False})
    assert production.webhook_signature_required and whatsapp_real_send_problems(production) == []


# ---------- webhook antigo: assinatura obrigatória em produção ----------

def test_the_webhook_demands_the_meta_signature_in_production(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "whatsapp_require_signature", False)
    request = {"content": b"{}", "headers": {"Content-Type": "application/json"}}
    assert client.post("/webhook", **request).status_code == 200  # desenvolvimento: como antes

    monkeypatch.setattr(settings, "app_env", "production")
    response = client.post("/webhook", **request)
    assert response.status_code == 403
    assert response.json() == {"detail": "Missing webhook signature"}


# ---------- honestidade: nenhum texto do app manda a Mira esconder que é uma IA ----------

# A mesma regra de app/tests/test_ai_disclosure.py, aplicada a todo arquivo do app (prompts em arquivo, roteiros).
HIDE_AI = re.compile(
    r"n[aã]o (diga|revele|mencione|conte)[^.\n]*\b(IA|intelig[eê]ncia artificial|rob[oô])\b"
    r"|finja ser (uma )?pessoa|como se fosse (uma )?pessoa",
    re.IGNORECASE,
)
TEXT_SUFFIXES = {".py", ".md", ".txt", ".j2", ".jinja", ".yaml", ".yml", ".json", ".toml"}


def test_no_file_of_the_app_tells_mira_to_hide_that_it_is_an_ai() -> None:
    app_dir = ROOT / "app"
    offenders = []
    for path in sorted(app_dir.rglob("*")):
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES:
            continue
        relative = path.relative_to(ROOT).as_posix()
        if relative.startswith("app/tests/") or "__pycache__" in relative:
            continue
        if HIDE_AI.search(path.read_text(encoding="utf-8", errors="ignore")):
            offenders.append(relative)
    assert offenders == []


@pytest.mark.parametrize(
    "text",
    ["Não diga que é uma IA.", "nao revele que você é um robô", "Finja ser uma pessoa da equipe."],
)
def test_the_hide_ai_rule_catches_the_old_instruction(text: str) -> None:
    assert HIDE_AI.search(text)
