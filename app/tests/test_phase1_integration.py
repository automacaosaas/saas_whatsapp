"""Onde as frentes da Fase 1 se encontram (integração): o que cada uma deixou para a outra e foi ligado aqui.

- Conversa com o dono: quando a IA nem chegou a trabalhar, o pedido do mês volta (F1.1 + F1.3).
- Apagar uma informação pela tela Cérebro tira o texto dos recibos da Mira e das notas das conversas, como apagar
  pelo chat já fazia (F1.2 + F1.3).
- O resumo dos avisos com a IA fica no ai_usage da empresa, com a versão das instruções em app/prompts (F1.1 + F1.4).
- O agendador apaga o uso da IA com mais de 90 dias, uma vez por dia (F1.1).
- A sugestão de resposta do modo demonstração admite que é a assistente virtual quando o cliente pergunta (F1.1).
- Os erros do banco que vão para o log não levam os valores do comando (F1.8).
Sem rede: a IA é sempre um cliente falso.
"""

import logging
from datetime import datetime, timedelta, timezone

import anthropic
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.core.database import build_engine
from app.models.account import Account
from app.models.ai_usage import AIUsage
from app.models.mira_action import MiraAction
from app.services.business import ai_router, quota, watch
from app.services.business.demo_agent import asks_if_human, demo_customer_reply
from app.services.scheduler_service import SchedulerService
from app.tests.business_support import ai_response, api_error, connection_error, fake_ai, signup

EMAIL = "luiz@example.com"
UTC = timezone.utc


def workspace_id(session_factory, email: str = EMAIL) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == email))


def owner_requests_used(session_factory) -> int:
    with session_factory() as db:
        return next(item["used"] for item in quota.usage(db, workspace_id(session_factory), "pro") if item["metric"] == "owner_requests")


# ---------- a franquia da conversa volta quando a IA nem trabalhou ----------

@pytest.mark.parametrize(
    ("outcome", "used"),
    [
        (connection_error(), 0),  # sem conexão: nada foi gerado, o pedido volta
        (api_error(anthropic.InternalServerError, 500), 0),  # serviço fora do ar
        (ai_response("{}"), 1),  # resposta inválida: pode ter custado, fica gasta
    ],
    ids=["sem-conexao", "servico-fora", "resposta-invalida"],
)
def test_owner_chat_gives_the_request_back_only_when_the_ai_never_ran(
    client: TestClient, session_factory, monkeypatch, outcome, used: int
) -> None:
    signup(client)
    assert client.post("/api/account/plan", json={"plan": "pro"}).status_code == 200
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, outcome)

    thread = client.post("/api/threads", json={"text": "Oi, Mira"})
    assert thread.status_code == 201  # a falha vira a resposta da Mira, e a mensagem do dono fica
    assert owner_requests_used(session_factory) == used

    again = client.post(f"/api/threads/{thread.json()['id']}/messages", json={"text": "Tenta de novo?"})
    assert again.status_code == 200
    assert owner_requests_used(session_factory) == used * 2


def test_owner_chat_that_worked_spends_one_request(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, ai_response({"reply": "Oi!", "proposal": None, "actions": [], "suggestions": [], "gap": None}))
    assert client.post("/api/threads", json={"text": "Oi"}).status_code == 201
    assert owner_requests_used(session_factory) == 1


# ---------- apagar pela tela Cérebro apaga também dos recibos ----------

def test_forgetting_on_the_brain_screen_erases_the_text_from_the_mira_receipt(client: TestClient, session_factory) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "Anota que o João paga sempre no dia 10"}).json()
    [action] = thread["messages"][-1]["actions"]
    assert action["receipt"] == "Anotei no Cérebro: O João paga sempre no dia 10"
    customers = {layer["id"]: layer for layer in client.get("/api/brain").json()["layers"]}["customers"]
    [fact] = [item for item in customers["items"] if item["text"] == "O João paga sempre no dia 10"]

    assert client.delete(f"/api/brain/facts/{fact['id']}").status_code == 200

    reopened = client.get(f"/api/threads/{thread['id']}").json()
    [receipt] = reopened["messages"][-1]["actions"]
    assert receipt["receipt"] == "Informação apagada do Cérebro"
    assert receipt["payload"]["text"] is None and receipt["canUndo"] is False
    with session_factory() as db:
        stored = db.scalars(select(MiraAction)).all()
        assert all("João" not in (row.receipt or "") and "João" not in str(row.payload) for row in stored)


# ---------- o resumo dos avisos com a IA, no ai_usage da empresa ----------

def test_the_ai_brief_is_billed_to_the_company_with_the_prompt_version(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, ai_response({"brief": "Oi! Me mostra seu site e eu começo a aprender."}))

    assert client.get("/api/notices").json()["brief"] == "Oi! Me mostra seu site e eu começo a aprender."
    with session_factory() as db:
        [row] = db.scalars(select(AIUsage)).all()
        assert (row.task, row.workspace_id, row.outcome) == ("watch", workspace_id(session_factory), "ok")
        assert row.prompt_version == watch.BRIEF_PROMPT_VERSION
    assert watch.BRIEF_PROMPT_VERSION.startswith("watch@3:")  # v2: títulos entre aspas são dados (A9); v3: Luvela


# ---------- a limpeza diária do uso da IA ----------

def test_the_scheduler_purges_ai_usage_older_than_90_days(session_factory, caplog) -> None:
    now = datetime(2026, 11, 9, 3, 0, tzinfo=UTC)
    with session_factory() as db:
        for days in (120, 91, 89, 1):
            db.add(
                AIUsage(
                    workspace_id=None, task="watch", tier="fast", model_requested="claude-haiku-5-5",
                    input_tokens=1, output_tokens=1, cost_micro_usd=1, outcome="ok",
                    created_at=now - timedelta(days=days),
                )
            )
        db.commit()

    service = SchedulerService(session_factory=session_factory)
    with caplog.at_level(logging.INFO, logger="app.services.scheduler_service"):
        assert service.purge_ai_usage(now=now) == 2
    assert "AI usage purged source=scheduler count=2" in caplog.text
    assert service.purge_ai_usage(now=now) == 0
    with session_factory() as db:
        assert len(db.scalars(select(AIUsage)).all()) == 2


def test_the_ai_usage_purge_runs_soon_after_start_and_daily(session_factory) -> None:
    service = SchedulerService(session_factory=session_factory)
    service.start()
    try:
        job = service.scheduler.get_job("ai-usage-purge")
        assert job is not None and job.trigger.interval == timedelta(hours=24)
        assert timedelta(0) < job.next_run_time - datetime.now(UTC) <= timedelta(minutes=5)
    finally:
        service.shutdown()


def test_a_failed_ai_usage_purge_is_logged_and_does_not_break_the_scheduler(caplog) -> None:
    class Broken:
        def execute(self, *_args, **_kwargs):
            raise RuntimeError("banco fora do ar")

        def rollback(self) -> None:
            self.rolled_back = True

        def close(self) -> None:
            self.closed = True

    broken = Broken()
    with caplog.at_level(logging.ERROR, logger="app.services.scheduler_service"):
        assert SchedulerService(session_factory=lambda: broken).purge_ai_usage() == 0
    assert broken.rolled_back and broken.closed and "AI usage purge failed" in caplog.text


# ---------- a Mira nunca se passa por pessoa, nem no modo demonstração ----------

@pytest.mark.parametrize(
    "question",
    [
        "Você é um robô?",
        "É um bot?",
        "Estou falando com quem?",
        "vc é uma pessoa de verdade?",
        "Isso é IA?",
        "É uma IA que responde?",
        "Você é humano?",
        "Tô falando com um robo ou com alguém de verdade?",
    ],
)
def test_demo_reply_says_it_is_the_virtual_assistant_when_asked(question: str) -> None:
    assert asks_if_human(question)
    reply = demo_customer_reply(question, "Clínica Sorriso", [])
    assert reply == (
        "Sou a assistente virtual da Clínica Sorriso, uma inteligência artificial. "
        "Se preferir falar com alguém da equipe, é só me dizer que eu chamo 🙂"
    )


@pytest.mark.parametrize(
    "text",
    ["Aceitam a máquina de cartão?", "Quanto é por pessoa?", "O botão do site não funciona", "Vocês atendem aos sábados?"],
)
def test_ordinary_questions_do_not_trigger_the_ai_answer(text: str) -> None:
    # As mesmas frases do teste do painel (web/src/lib/agent.test.ts): as duas regras andam juntas.
    assert not asks_if_human(text)


def test_the_demo_reply_route_discloses_the_ai(client: TestClient) -> None:
    signup(client)
    response = client.post(
        "/api/assist/reply", json={"customerName": "Ana", "messages": [{"from": "customer", "text": "É um robô?"}]}
    )
    assert response.status_code == 200
    assert response.json()["reply"].startswith("Sou a assistente virtual da Clínica Sorriso, uma inteligência artificial.")


# ---------- os logs do banco sem os valores ----------

def test_database_errors_in_logs_do_not_carry_the_values(tmp_path) -> None:
    engine = build_engine(f"sqlite:///{tmp_path / 'logs.db'}")
    try:
        assert engine.hide_parameters is True
    finally:
        engine.dispose()


def test_the_router_keeps_the_watch_on_the_fast_tier() -> None:
    assert ai_router.route("watch", plan="free").model == ai_router.route("watch", plan="studio").model == settings.ai_model_fast
