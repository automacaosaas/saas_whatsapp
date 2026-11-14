import anthropic
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.limits import TOO_MANY
from app.core.config import settings
from app.models.account import Account
from app.models.ai_usage import AIUsage
from app.services.business import ai_router, brain, plans, quota
from app.services.business.assist import PROMPT, REPLY_SCHEMA, REPLY_SYSTEM
from app.tests.business_support import (
    add_facts,
    ai_response,
    api_error,
    connection_error,
    fake_ai,
    signup,
    timeout_error,
)

URL = "/api/assist/reply"


def body(*messages: tuple[str, str], name: str = "Ana") -> dict:
    return {"customerName": name, "messages": [{"from": sender, "text": text} for sender, text in messages]}


def test_requires_login(client: TestClient) -> None:
    assert client.post(URL, json=body(("customer", "Oi"))).status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"customerName": "Ana", "messages": []},
        body(*[("customer", "oi")] * 21),
        body(("customer", "x" * 1001)),
        body(("customer", "   ")),
        body(("customer", "Oi"), ("agent", "Olá! Como posso ajudar?")),
        body(("human", "Bom dia")),
        body(("customer", "Oi"), name=""),
        body(("customer", "Oi"), name="   "),
        body(("customer", "Oi"), name="A" * 81),
        {"customerName": "Ana", "messages": [{"from": "bot", "text": "Oi"}]},
        {"messages": [{"from": "customer", "text": "Oi"}]},
    ],
)
def test_validates_the_conversation(client: TestClient, payload: dict) -> None:
    signup(client)
    assert client.post(URL, json=payload).status_code == 422


def test_accepts_limits_at_the_edge(client: TestClient) -> None:
    signup(client)
    history = [("customer", "x" * 1000)] * 20
    assert client.post(URL, json=body(*history, name="A" * 80)).status_code == 200


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Sem o preço no Cérebro, a demonstração não promete passar valores: diz que confirma com a equipe.
        ("Qual o valor da limpeza?", "Vou confirmar o valor com a equipe e já te falo 🙂"),
        ("Tem horário amanhã?", "Vou ver os horários livres e já te passo. Prefere de manhã ou à tarde?"),
        ("Posso pagar no Pix?", "Vou confirmar com a equipe as formas de pagamento e já te falo 😉"),
        ("Vocês parcelam no cartão?", "Vou confirmar com a equipe as condições no cartão e já te falo 💳"),
        ("Onde fica o endereço de vocês?", "Vou confirmar o endereço da Clínica Sorriso com a equipe e já te mando 📍"),
        ("Bom dia!", "Entendi! Já te respondo com todos os detalhes 🙂"),
    ],
)
def test_demo_reply_follows_the_front_rules_without_inventing(client: TestClient, text: str, expected: str) -> None:
    signup(client)
    response = client.post(URL, json=body(("agent", "Olá!"), ("customer", text)))
    assert response.status_code == 200
    assert response.json() == {"reply": expected}


def test_demo_reply_quotes_brain_facts(client: TestClient, session_factory) -> None:
    signup(client)
    add_facts(session_factory, "luiz@example.com", "finance", "Aceita Pix e cartão em até 3x")
    add_facts(session_factory, "luiz@example.com", "identity", "Endereço: Rua das Flores, 120, Campinas")

    def reply(text: str) -> str:
        return client.post(URL, json=body(("customer", text))).json()["reply"]

    assert reply("Posso pagar no pix?") == "Claro! Aceita Pix e cartão em até 3x 😉"
    assert reply("Parcela no cartão?") == "Sobre o cartão: Aceita Pix e cartão em até 3x 💳"
    assert reply("Onde fica?") == "Endereço: Rua das Flores, 120, Campinas 📍"


def pro(client: TestClient) -> None:
    assert client.post("/api/account/plan", json={"plan": "pro"}).status_code == 200


def used(session_factory, email: str, metric: str) -> int:
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == email))
        return next(item["used"] for item in quota.usage(db, workspace_id, "studio") if item["metric"] == metric)


def test_ai_reply_starts_on_haiku_with_the_public_snapshot_only(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    add_facts(session_factory, "luiz@example.com", "identity", "Limpeza a partir de R$ 150", "Tom de voz: leve e próximo")
    add_facts(session_factory, "luiz@example.com", "customers", "Carlos deve duas mensalidades")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(
        monkeypatch, ai_response({"reply": "  Oi, Ana! A limpeza sai a partir de R$ 150 🙂  ", "confident": True})
    )

    response = client.post(
        URL, json=body(("customer", "Oi"), ("human", "Oi, Ana! Tudo bem?"), ("customer", "Qual o valor da limpeza?"))
    )
    assert response.status_code == 200
    assert response.json() == {"reply": "Oi, Ana! A limpeza sai a partir de R$ 150 🙂"}

    [call] = messages.calls
    assert call["model"] == settings.ai_model_fast == "claude-haiku-5-5"
    assert call["max_tokens"] == 2000
    assert call["output_config"] == {"effort": "low", "format": {"type": "json_schema", "schema": REPLY_SCHEMA}}
    assert "fallbacks" not in call and "betas" not in call  # o Haiku 5.5 não tem fallback no servidor
    # Cache em camadas: as instruções fixas e a foto pública da empresa, cada uma com a sua marca de 1 hora (o mesmo
    # prefixo volta várias vezes por hora: ai_router.CACHE_TTLS).
    one_hour = {"type": "ephemeral", "ttl": "1h"}
    assert call["system"][0] == {"type": "text", "text": REPLY_SYSTEM, "cache_control": one_hour}
    snapshot = call["system"][1]
    assert snapshot["cache_control"] == one_hour and len(call["system"]) == 2
    assert snapshot["text"].startswith(ai_router.CONTEXT_HEADER)
    assert "Limpeza a partir de R$ 150" in snapshot["text"] and "Empresa: Clínica Sorriso" in snapshot["text"]
    assert "versão pública" in snapshot["text"]
    assert "Carlos" not in snapshot["text"] and "Clientes" not in snapshot["text"]
    [message] = call["messages"]
    assert message["role"] == "user"
    # A conversa vai em JSON, uma mensagem por item (achado A8): quem escreveu é o campo "de".
    assert 'Nome do cliente: "Ana"' in message["content"]
    assert '{"de": "Cliente", "texto": "Qual o valor da limpeza?"}' in message["content"]
    assert '{"de": "Atendimento (equipe)", "texto": "Oi, Ana! Tudo bem?"}' in message["content"]

    # Cada sugestão é um pedido à Mira (sem WhatsApp de verdade ainda não há atendimento para contar).
    assert used(session_factory, "luiz@example.com", "owner_requests") == 1
    assert used(session_factory, "luiz@example.com", "customer_replies") == 0
    with session_factory() as db:
        [row] = db.scalars(select(AIUsage)).all()
        assert (row.task, row.model_requested, row.prompt_version) == ("customer_reply", "claude-haiku-5-5", PROMPT.ref)


def test_internal_facts_never_reach_customers(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == "luiz@example.com"))
        brain.learn(db, workspace_id, layer="identity", text="Margem de lucro: 40%", source_type="owner",
                    visibility="internal", actor="owner")
        brain.learn(db, workspace_id, layer="identity", text="Corte masculino R$ 45", source_type="owner", actor="owner")
        db.commit()
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"reply": "Oi!", "confident": True}))
    assert client.post(URL, json=body(("customer", "Quanto é o corte?"))).status_code == 200
    snapshot = messages.calls[0]["system"][1]["text"]
    assert "Corte masculino R$ 45" in snapshot
    assert "Margem de lucro" not in snapshot


def test_unsure_haiku_goes_up_to_sonnet_on_paid_plans(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    pro(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(
        monkeypatch,
        ai_response({"reply": "Sinto muito!", "confident": False}),
        ai_response({"reply": "Sinto muito pelo atraso, Ana. Já chamei a equipe para resolver.", "confident": True}),
    )
    response = client.post(URL, json=body(("customer", "Meu pedido atrasou de novo, que absurdo!")))
    assert response.json() == {"reply": "Sinto muito pelo atraso, Ana. Já chamei a equipe para resolver."}
    assert [c["model"] for c in messages.calls] == ["claude-haiku-5-5", "claude-sonnet-5-5"]
    second = messages.calls[1]
    assert second["output_config"]["effort"] == "low" and second["fallbacks"] == "default"
    assert second["system"] == messages.calls[0]["system"] and second["messages"] == messages.calls[0]["messages"]
    assert used(session_factory, "luiz@example.com", "owner_requests") == 1  # uma sugestão, um pedido
    with session_factory() as db:
        rows = db.scalars(select(AIUsage).order_by(AIUsage.id)).all()
        assert [(r.task, r.tier, r.model_requested) for r in rows] == [
            ("customer_reply", "reply", "claude-haiku-5-5"),
            ("customer_reply", "reply", "claude-sonnet-5-5"),
        ]


def test_free_plan_stays_on_haiku(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"reply": "Vou confirmar com a equipe e já te falo.", "confident": False}))
    assert client.post(URL, json=body(("customer", "Dá para negociar?"))).json() == {
        "reply": "Vou confirmar com a equipe e já te falo."
    }
    assert len(messages.calls) == 1


def test_a_failed_escalation_keeps_the_first_draft(client: TestClient, monkeypatch) -> None:
    signup(client)
    pro(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(
        monkeypatch,
        ai_response({"reply": "Vou ver com a equipe agora mesmo.", "confident": False}),
        api_error(anthropic.InternalServerError, 500),
    )
    response = client.post(URL, json=body(("customer", "Quero trocar o pedido e mudar a entrega")))
    assert response.status_code == 200
    assert response.json() == {"reply": "Vou ver com a equipe agora mesmo."}


def test_without_the_cascade_the_first_draft_stays(client: TestClient, monkeypatch) -> None:
    # AI_CUSTOMER_REPLY_CASCADE=false (as variantes do estudo do conselheiro): nunca o segundo degrau.
    signup(client)
    pro(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(settings, "ai_customer_reply_cascade", False)
    messages = fake_ai(monkeypatch, ai_response({"reply": "Sinto muito, Ana. Vou ver com a equipe.", "confident": False}))
    response = client.post(URL, json=body(("customer", "Meu pedido atrasou de novo, que absurdo!")))
    assert response.json() == {"reply": "Sinto muito, Ana. Vou ver com a equipe."}
    assert [c["model"] for c in messages.calls] == ["claude-haiku-5-5"]
    assert "tools" not in messages.calls[0]  # o conselheiro também nasce desligado (AI_ADVISOR_TASKS vazio)


def test_reply_prompt_sets_the_whatsapp_rules() -> None:
    assert "No máximo 1 emoji" in REPLY_SYSTEM
    assert "Nunca prometa preço, data, horário, desconto ou serviço que não esteja lá" in REPLY_SYSTEM
    assert "vai confirmar com a equipe" in REPLY_SYSTEM


@pytest.mark.parametrize(
    ("outcome", "detail", "refunded"),
    [
        (api_error(anthropic.RateLimitError, 429), ai_router.BUSY, True),
        (connection_error(), ai_router.OFFLINE, True),
        (ai_response("", stop_reason="refusal"), ai_router.AIRefused.default, False),
        (ai_response({"reply": "   ", "confident": True}), ai_router.AIInvalidOutput.default, False),
        (timeout_error(), ai_router.SLOW, False),
    ],
)
def test_ai_failures_answer_502_and_give_back_the_request_only_when_nothing_ran(
    client: TestClient, session_factory, monkeypatch, outcome, detail: str, refunded: bool
) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, outcome)
    response = client.post(URL, json=body(("customer", "Oi")))
    assert response.status_code == 502
    assert response.json()["detail"] == detail
    assert used(session_factory, "luiz@example.com", "owner_requests") == (0 if refunded else 1)


def test_the_monthly_franchise_stops_suggestions_with_a_friendly_429(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == "luiz@example.com"))
        assert quota.consume(db, workspace_id, "owner_requests", 400, plan="free").allowed  # o trilho de uso justo
        db.commit()
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"reply": "Oi!", "confident": True}))

    blocked = client.post(URL, json=body(("customer", "Oi")))
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == plans.limit_message("owner_requests", "free") == plans.fair_use_message()
    assert blocked.json()["detail"].startswith("Chegamos ao limite de uso justo deste mês.")
    assert messages.calls == []  # a IA nem foi chamada
    assert used(session_factory, "luiz@example.com", "owner_requests") == 400


def test_demo_mode_does_not_spend_the_franchise(client: TestClient, session_factory) -> None:
    signup(client)
    assert client.post(URL, json=body(("customer", "Oi"))).status_code == 200
    assert used(session_factory, "luiz@example.com", "owner_requests") == 0


def test_rate_limit_is_per_account(client: TestClient) -> None:
    signup(client, email="a@example.com", company="A")
    for _ in range(60):
        assert client.post(URL, json=body(("customer", "Oi"))).status_code == 200
    blocked = client.post(URL, json=body(("customer", "Oi")))
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == TOO_MANY == "Você pediu muitas vezes seguidas. Tente de novo daqui a pouco."

    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="B")
    assert client.post(URL, json=body(("customer", "Oi"))).status_code == 200
