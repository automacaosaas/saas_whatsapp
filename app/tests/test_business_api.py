from types import SimpleNamespace

import anthropic
import pytest
from fastapi.testclient import TestClient

from app.api.business import OWNER_CHAT_LIMIT, OWNER_CHAT_PER_HOUR, SITE_READ_LIMIT, SITE_READS_PER_DAY
from app.core import rate_limit
from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.services.business import ai_router, claude_agent, quota
from app.services.business.agent_service import InvalidSiteUrl, normalize_site_url
from app.tests.business_support import (
    ai_response,
    api_error,
    connection_error,
    fake_ai,
    fake_ai_during,
    same_browser,
    signup,
    timeout_error,
)

MIRA_LABELS = {"deep": "Pensando a fundo", "reply": "Resposta rápida", "fast": "Vigia", "creative": "Criação"}
SITE_FACTS = {
    "readable": True,
    "summary": "Clínica odontológica",
    "identity": ["Clínica odontológica em Campinas"],
    "channels": ["WhatsApp (19) 99999-0000"],
    "finance": ["Aceita Pix"],
}


def activity(client: TestClient) -> list[tuple[str, str, str]]:
    items = client.get("/api/activity", params={"limit": 200}).json()["items"]
    return [(i["actor"], i["action"], i["summary"]) for i in reversed(items)]


def site_proposal(client: TestClient, url: str = "sorriso.com.br") -> tuple[str, str]:
    """Conversa (no modo demonstração) com uma proposta de ler o site; devolve (endereço da decisão, id da conversa)."""
    thread = client.post("/api/threads", json={"text": f"Leia {url}"}).json()
    message = thread["messages"][-1]
    assert message["proposal"]["kind"] == "brain"
    return f"/api/threads/{thread['id']}/messages/{message['id']}/decision", thread["id"]


def proposal_status(client: TestClient, thread_id: str) -> str:
    return client.get(f"/api/threads/{thread_id}").json()["messages"][-1]["proposal"]["status"]


def test_password_hash_roundtrip() -> None:
    stored = hash_password("abc12345")
    assert stored.startswith("scrypt$")
    assert verify_password("abc12345", stored)
    assert not verify_password("outra", stored)
    assert not verify_password("abc12345", "lixo")


def test_signup_login_logout_flow(client: TestClient) -> None:
    me = signup(client, email=" Luiz@Example.com ")
    assert me["user"]["email"] == "luiz@example.com"
    assert me["company"]["name"] == "Clínica Sorriso"
    assert me["plan"] == "free"
    assert me["agentMode"] == "demo"
    assert me["ai"] == MIRA_LABELS
    assert client.get("/api/me").status_code == 200

    duplicate = client.post(
        "/api/auth/signup", json={"name": "X", "email": "luiz@example.com", "password": "12345678", "company": "Y"}
    )
    assert duplicate.status_code == 409

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/me").status_code == 401

    wrong = client.post("/api/auth/login", json={"email": "luiz@example.com", "password": "errada"})
    assert wrong.status_code == 401
    unknown = client.post("/api/auth/login", json={"email": "ninguem@example.com", "password": "errada"})
    assert unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"]

    ok = client.post("/api/auth/login", json={"email": "LUIZ@example.com", "password": "senha-segura"})
    assert ok.status_code == 200
    assert client.get("/api/me").status_code == 200


def test_session_cookie_is_http_only(client: TestClient) -> None:
    response = client.post(
        "/api/auth/signup", json={"name": "Luiz", "email": "a@example.com", "password": "senha-segura", "company": "A"}
    )
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("mira_session=")
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def test_endpoints_require_login(client: TestClient) -> None:
    for path in ("/api/me", "/api/brain", "/api/connections", "/api/automations", "/api/threads"):
        assert client.get(path).status_code == 401


def test_short_password_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/auth/signup", json={"name": "Luiz", "email": "a@example.com", "password": "123", "company": "A"}
    )
    assert response.status_code == 422


def test_brain_starts_with_company_name(client: TestClient) -> None:
    signup(client)
    layers = client.get("/api/brain").json()["layers"]
    assert [layer["id"] for layer in layers] == ["identity", "channels", "customers", "finance", "routines"]
    assert layers[0]["facts"] == ["Nome: Clínica Sorriso"]


def test_pro_connectors_need_pro_plan(client: TestClient) -> None:
    signup(client)
    blocked = client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    assert blocked.status_code == 402
    assert blocked.json()["detail"] == "Essa conexão faz parte do plano Pro."

    free_ok = client.put("/api/connections/site", json={"connected": True, "permission": "read"})
    assert free_ok.status_code == 200

    assert client.put("/api/connections/gmail", json={"connected": True, "permission": "read"}).status_code == 404
    assert client.put("/api/connections/unknown", json={"connected": True, "permission": "read"}).status_code == 404

    assert client.post("/api/account/plan", json={"plan": "pro"}).json()["plan"] == "pro"
    connectors = client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"}).json()
    whatsapp = next(c for c in connectors["connectors"] if c["id"] == "whatsapp")
    assert whatsapp == {**whatsapp, "connected": True, "permission": "approve"}

    # Sem a ligação de verdade, conectar só guarda a permissão: o Cérebro não diz que o WhatsApp está conectado (F1.2).
    channels = client.get("/api/brain").json()["layers"][1]["facts"]
    assert "WhatsApp Business conectado" not in channels


def test_plan_switch_accepts_only_known_plans(client: TestClient) -> None:
    signup(client)
    assert client.post("/api/account/plan", json={"plan": "studio"}).json()["plan"] == "studio"
    assert client.get("/api/me").json()["plan"] == "studio"
    assert client.post("/api/account/plan", json={"plan": "enterprise"}).status_code == 422
    assert client.post("/api/account/plan", json={"plan": "free"}).json()["plan"] == "free"


def test_studio_includes_everything_in_pro(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "studio"})
    connected = client.put("/api/connections/payments", json={"connected": True, "permission": "suggest"})
    assert connected.status_code == 200
    assert client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"}).status_code == 200

    thread = client.post("/api/threads", json={"text": "Lembre os clientes 1 dia antes do horário"}).json()
    message = thread["messages"][-1]
    assert message["proposal"]["kind"] == "automation"
    accepted = client.post(f"/api/threads/{thread['id']}/messages/{message['id']}/decision", json={"decision": "accept"})
    assert accepted.status_code == 200
    assert [a["title"] for a in client.get("/api/automations").json()["automations"]] == ["Lembrete 1 dia antes do horário"]


def test_plan_switch_blocked_in_production(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    browser = TestClient(client.app, base_url="https://testserver")  # em produção o cookie é __Host- e Secure (F1.8)
    signup(browser)
    assert browser.post("/api/account/plan", json={"plan": "pro"}).status_code == 403


def test_agent_demo_flow_creates_automation_after_approval(client: TestClient) -> None:
    signup(client)
    first = client.post("/api/threads", json={"text": "Cobre quem está atrasado todo dia 10"})
    assert first.status_code == 201
    thread = first.json()
    assert [m["role"] for m in thread["messages"]] == ["user", "assistant"]
    assert thread["messages"][1]["proposal"]["kind"] == "connect"
    assert thread["messages"][1]["proposal"]["connectorId"] == "whatsapp"

    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})

    second = client.post(f"/api/threads/{thread['id']}/messages", json={"text": "Agora cobre todo dia 10"}).json()
    proposal_message = second["messages"][-1]
    assert proposal_message["proposal"]["kind"] == "automation"
    assert proposal_message["proposal"]["title"] == "Cobrança mensal no dia 10"
    assert proposal_message["proposal"]["status"] == "pending"

    decision_url = f"/api/threads/{thread['id']}/messages/{proposal_message['id']}/decision"
    accepted = client.post(decision_url, json={"decision": "accept"})
    assert accepted.status_code == 200
    assert accepted.json()["message"]["proposal"]["status"] == "accepted"
    assert client.post(decision_url, json={"decision": "accept"}).status_code == 409

    automations = client.get("/api/automations").json()["automations"]
    assert [a["title"] for a in automations] == ["Cobrança mensal no dia 10"]
    routines = client.get("/api/brain").json()["layers"][4]["facts"]
    assert routines == ["Cobrança mensal no dia 10 — Todo dia 10, às 9h"]

    paused = client.patch(f"/api/automations/{automations[0]['id']}", json={"active": False}).json()
    assert paused["automations"][0]["active"] is False

    assert [t["id"] for t in client.get("/api/threads").json()["threads"]] == [thread["id"]]


def test_demo_agent_introduces_itself_as_luvela(client: TestClient) -> None:
    signup(client)
    reply = client.post("/api/threads", json={"text": "Oi"}).json()["messages"][-1]
    assert reply["text"].startswith("Oi! Eu sou a Luvela")
    assert "Clínica Sorriso" in reply["text"]


def test_automation_approval_requires_pro_and_connector(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    thread = client.post("/api/threads", json={"text": "Lembre os clientes 1 dia antes do horário"}).json()
    message = thread["messages"][-1]
    url = f"/api/threads/{thread['id']}/messages/{message['id']}/decision"

    client.put("/api/connections/whatsapp", json={"connected": False, "permission": "approve"})
    assert client.post(url, json={"decision": "accept"}).status_code == 409

    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    client.post("/api/account/plan", json={"plan": "free"})
    blocked = client.post(url, json={"decision": "accept"})
    assert blocked.status_code == 402
    assert blocked.json()["detail"] == "Rotinas automáticas fazem parte do plano Pro."

    assert client.post(url, json={"decision": "dismiss"}).json()["message"]["proposal"]["status"] == "dismissed"
    assert client.get("/api/automations").json()["automations"] == []


def test_threads_are_isolated_between_companies(client: TestClient) -> None:
    signup(client, email="a@example.com", company="A")
    thread = client.post("/api/threads", json={"text": "Oi"}).json()
    client.post("/api/auth/logout")

    signup(client, email="b@example.com", company="B")
    assert client.get(f"/api/threads/{thread['id']}").status_code == 404
    assert client.post(f"/api/threads/{thread['id']}/messages", json={"text": "oi"}).status_code == 404
    assert client.get("/api/threads").json()["threads"] == []


def test_site_reading_in_demo_mode_stores_only_the_link(client: TestClient) -> None:
    signup(client)
    response = client.post("/api/brain/site", json={"url": "clinicasorriso.com.br"})
    assert response.status_code == 200
    identity = response.json()["layers"][0]["facts"]
    assert "Site: https://clinicasorriso.com.br/" in identity
    assert len(identity) == 2  # nome + link, nada inventado
    assert client.get("/api/me").json()["company"]["site"] == "https://clinicasorriso.com.br/"


@pytest.mark.parametrize(
    "url",
    ["http://localhost:8000", "http://127.0.0.1/", "https://10.0.0.1", "ftp://example.com", "https://user:pw@example.com",
     "https://example.com:8443", "intranet", "https://printer.local"],
)
def test_site_url_validation_rejects_internal_targets(url: str) -> None:
    with pytest.raises(InvalidSiteUrl):
        normalize_site_url(url)


def test_site_url_normalization() -> None:
    assert normalize_site_url("Example.com/Servicos#x") == ("https://example.com/Servicos", "example.com")


# ---------- Luvela com IA (cliente falso, sem rede) ----------

def test_ai_agent_parses_structured_reply_and_sends_context(client: TestClient, monkeypatch) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "studio"})
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    payload = {
        "reply": "Posso cuidar disso.",
        "proposal": {
            "kind": "connect",
            "title": "Conectar WhatsApp",
            "steps": ["Autorizar"],
            "description": None,
            "schedule": None,
            "channel": None,
            "connector_id": "whatsapp",
            "url": None,
        },
    }
    messages = fake_ai(monkeypatch, ai_response(payload))

    thread = client.post("/api/threads", json={"text": "Quero cobrar meus clientes"}).json()
    reply = thread["messages"][-1]
    assert reply["text"] == "Posso cuidar disso."
    assert reply["proposal"]["connectorId"] == "whatsapp"

    call = messages.calls[0]
    route = ai_router.route("owner_chat", plan="studio")
    assert call["model"] == route.model
    assert call["output_config"]["effort"] == route.effort
    assert call["fallbacks"] == "default"
    assert call["output_config"]["format"]["schema"] == claude_agent.TURN_SCHEMA
    # F1.3: a mensagem do dono vai como ele escreveu; a nota do turno (a hora de agora) vem logo depois, como
    # mensagem do sistema, fora do prefixo em cache.
    assert call["messages"][0] == {"role": "user", "content": "Quero cobrar meus clientes"}
    assert call["messages"][1]["role"] == "system" and "Agora:" in call["messages"][1]["content"]
    # As instruções fixas são iguais para todas as empresas: ficam 1 hora no cache (ai_router.CACHE_TTLS).
    assert call["system"][0] == {
        "type": "text",
        "text": claude_agent.MIRA_SYSTEM,
        "cache_control": {"type": "ephemeral", "ttl": "1h"},
    }
    assert call["system"][0]["text"].startswith("Você é a Luvela")
    context = next(block["text"] for block in call["system"] if block["text"].startswith(ai_router.CONTEXT_HEADER))
    assert "Clínica Sorriso" in context
    assert "Plano: Studio" in context
    assert "thinking" not in call and "temperature" not in call


def test_mira_persona_explains_the_plans() -> None:
    prompt = claude_agent.MIRA_SYSTEM
    # F1.3: o Pro não promete WhatsApp e pagamentos que ainda não existem.
    assert "Pro: tudo do Grátis, mais rotinas guardadas para o WhatsApp e os pagamentos, que chegam em breve." in prompt
    assert "Studio: tudo do Pro, mais o Criar" in prompt
    assert "carrosséis" in prompt


def test_ai_agent_handles_refusal_and_invalid_output(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")

    fake_ai(monkeypatch, ai_response("", stop_reason="refusal"))
    refused = client.post("/api/threads", json={"text": "algo"}).json()["messages"][-1]
    assert refused["proposal"] is None and "não consigo" in refused["text"]

    fake_ai(monkeypatch, ai_response("não é json"))
    broken = client.post("/api/threads", json={"text": "algo"}).json()["messages"][-1]
    assert broken["proposal"] is None and "repetir" in broken["text"]


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (api_error(anthropic.RateLimitError, 429), ai_router.BUSY),
        (api_error(anthropic.InternalServerError, 500), ai_router.AIError.default),
        (connection_error(), ai_router.OFFLINE),
        (timeout_error(), ai_router.SLOW),
    ],
)
def test_ai_agent_failures_keep_friendly_replies(client: TestClient, monkeypatch, error, expected: str) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, error)
    thread = client.post("/api/threads", json={"text": "Oi, Luvela"})
    assert thread.status_code == 201
    assert thread.json()["messages"][-1]["text"] == expected


def test_ai_site_reading_adds_facts_from_model(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(
        monkeypatch,
        ai_response(
            {
                "readable": True,
                "summary": "Clínica odontológica",
                "identity": ["Clínica odontológica em Campinas", "Atende de seg a sex, 8h às 18h"],
                "channels": ["WhatsApp (19) 99999-0000"],
                "finance": ["Aceita Pix e cartão em até 3x"],
            }
        ),
    )
    response = client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"})
    assert response.status_code == 200
    # O Financeiro que veio do site espera o ok do dono (rodada de segurança da IA, achado A2).
    assert "3 informações novas" in response.json()["note"]
    assert "1 informação ficou esperando o seu ok" in response.json()["note"]
    call = messages.calls[0]
    assert call["tools"] == [
        {
            "type": "web_fetch_20260209",
            "name": "web_fetch",
            "max_uses": 3,
            "allowed_domains": ["sorriso.com.br"],
            "max_content_tokens": 20000,  # teto de conteúdo por página: o custo de uma leitura tem limite
        }
    ]
    # No Grátis, a leitura do site usa o Sonnet; nos planos pagos, o Opus (ai_router.ROUTES, F1.1).
    assert call["model"] == ai_router.route("site_read", plan="free").model == settings.ai_model_reply
    assert call["system"][0]["text"] == claude_agent.SITE_SYSTEM
    assert "https://www.sorriso.com.br/" in call["messages"][0]["content"]

    # Reler o site é do Pro: no Grátis, só a leitura do cadastro (402 antes de chamar a IA).
    reread = client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"})
    assert (reread.status_code, reread.json()["detail"]) == (402, "Ler o site de novo faz parte do plano Pro.")
    assert client.post("/api/account/plan", json={"plan": "pro"}).status_code == 200
    fake_ai(monkeypatch, ai_response({"readable": False, "summary": "Página fora do ar", "identity": [], "channels": [], "finance": []}))
    failed = client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"})
    assert failed.status_code == 502
    assert failed.json()["detail"] == "Página fora do ar"


def test_ai_site_reading_continues_after_pause_turn(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    paused_content = [SimpleNamespace(type="server_tool_use", id="srvtoolu_1", name="web_fetch")]
    facts = {"readable": True, "summary": "Padaria", "identity": ["Padaria artesanal"], "channels": [], "finance": []}
    messages = fake_ai(monkeypatch, ai_response("", stop_reason="pause_turn", content=paused_content), ai_response(facts))

    response = client.post("/api/brain/site", json={"url": "padaria.com.br"})
    assert response.status_code == 200
    assert len(messages.calls) == 2
    assert messages.calls[1]["messages"][-1] == {"role": "assistant", "content": paused_content}


@pytest.mark.parametrize(
    ("outcome", "detail"),
    [
        (ai_response("", stop_reason="refusal"), "Não consegui ler esse site."),
        (ai_response("{}"), "Não consegui entender o conteúdo do site."),
        (connection_error(), "Não consegui ler o site agora. Tente de novo daqui a pouco."),
        (timeout_error(), "Demorei demais lendo o site. Tenta de novo daqui a pouco?"),
    ],
)
def test_ai_site_reading_failures_are_friendly(client: TestClient, monkeypatch, outcome, detail: str) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, outcome)
    failed = client.post("/api/brain/site", json={"url": "sorriso.com.br"})
    assert failed.status_code == 502
    assert failed.json()["detail"] == detail


def test_mira_persona_does_not_promise_what_the_system_cannot_do() -> None:
    prompt = claude_agent.MIRA_SYSTEM
    # F1.3: o que o dono conta no chat agora vai para o Cérebro (por uma ação, com recibo), e os lembretes dele rodam.
    assert "Anotar no Cérebro o que o dono conta sobre a empresa (remember_fact)" in prompt
    assert "Na hora marcada, o aviso aparece no app, no Início. Nada disso manda mensagem para ninguém." in prompt
    # Ainda não há nada que fale com clientes nem que execute as rotinas.
    assert "Você ainda não envia nada para clientes, não cobra ninguém, não mexe em dinheiro" in prompt
    assert "As rotinas aprovadas ficam guardadas na tela Rotinas, mas ainda não rodam." in prompt
    assert "Nunca diga que enviou, cobrou, avisou ou respondeu um cliente." in prompt


# ---------- limites do nível deep (conversa e leitura de site) ----------

def test_owner_chat_is_limited_per_account(client: TestClient, monkeypatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(rate_limit, "_clock", lambda: now[0])
    signup(client)
    # No Studio: aqui só conta o limite por hora (nem a lua nem o trilho de uso justo chegam perto).
    assert client.post("/api/account/plan", json={"plan": "studio"}).status_code == 200
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"reply": "Oi!", "proposal": None}))

    thread = client.post("/api/threads", json={"text": "Oi"}).json()
    for n in range(OWNER_CHAT_PER_HOUR - 1):
        sent = client.post(f"/api/threads/{thread['id']}/messages", json={"text": f"Mensagem {n}"})
        assert sent.status_code == 200
    blocked = client.post(f"/api/threads/{thread['id']}/messages", json={"text": "Mais uma"})
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == OWNER_CHAT_LIMIT
    assert client.post("/api/threads", json={"text": "Outra conversa"}).status_code == 429

    assert OWNER_CHAT_PER_HOUR == 40 and len(messages.calls) == 40  # a IA não foi chamada no 429
    stored = [m["text"] for m in client.get(f"/api/threads/{thread['id']}").json()["messages"]]
    assert len(stored) == 80 and "Mais uma" not in stored  # nem a mensagem do dono ficou salva
    assert len(client.get("/api/threads").json()["threads"]) == 1

    other = same_browser(client)
    signup(other, email="b@example.com", company="B")
    assert other.post("/api/threads", json={"text": "Oi"}).status_code == 201  # o limite é de cada conta

    now[0] += 3600
    assert client.post(f"/api/threads/{thread['id']}/messages", json={"text": "Voltei"}).status_code == 200


def test_site_reads_share_one_daily_limit_with_site_proposals(client: TestClient, monkeypatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(rate_limit, "_clock", lambda: now[0])
    signup(client)
    # No Pro (reler o site é do Pro), com a contagem do mês folgada: aqui só conta o limite de 24 horas.
    assert client.post("/api/account/plan", json={"plan": "pro"}).status_code == 200
    first_url, _ = site_proposal(client, "sorriso.com.br")
    second_url, second_thread = site_proposal(client, "sorriso-dois.com.br")
    monkeypatch.setitem(quota.PLAN_LIMITS["pro"], "site_reads", 100)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response(SITE_FACTS))

    for _ in range(SITE_READS_PER_DAY - 1):
        assert client.post("/api/brain/site", json={"url": "sorriso.com.br"}).status_code == 200
    assert client.post(first_url, json={"decision": "accept"}).status_code == 200  # a 10ª leitura

    blocked = client.post("/api/brain/site", json={"url": "sorriso.com.br"})
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == SITE_READ_LIMIT
    assert client.post(second_url, json={"decision": "accept"}).json()["detail"] == SITE_READ_LIMIT
    assert proposal_status(client, second_thread) == "pending"  # continua esperando, nada foi decidido
    assert client.post("/api/brain/site", json={"url": "localhost"}).status_code == 422  # link inválido nem conta
    assert SITE_READS_PER_DAY == 10 and len(messages.calls) == 10

    assert client.post(second_url, json={"decision": "dismiss"}).status_code == 200  # descartar não lê nada
    now[0] += 86400
    assert client.post("/api/brain/site", json={"url": "sorriso.com.br"}).status_code == 200


# ---------- leitura do site: falhas e corridas ----------

def test_failed_ai_site_read_keeps_nothing_and_the_welcome_notice(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, connection_error())

    failed = client.post("/api/brain/site", json={"url": "clinica.com.br"})
    assert failed.status_code == 502
    assert client.get("/api/me").json()["company"]["site"] == ""  # nem o link ficou: nada foi lido
    assert client.get("/api/brain").json()["layers"][0]["facts"] == ["Nome: Clínica Sorriso"]
    assert activity(client) == [("system", "account_created", "Conta criada")]
    notices = client.get("/api/notices").json()["notices"]
    assert [(n["kind"], n["actionHref"]) for n in notices] == [("welcome", "/cerebro")]  # segue pedindo o site


def test_failed_site_proposal_goes_back_to_waiting(client: TestClient, monkeypatch) -> None:
    signup(client)
    url, thread_id = site_proposal(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, connection_error(), ai_response(SITE_FACTS))

    assert client.post(url, json={"decision": "accept"}).status_code == 502
    assert proposal_status(client, thread_id) == "pending"
    assert client.get("/api/me").json()["company"]["site"] == ""
    accepted = client.post(url, json={"decision": "accept"})  # tentar de novo funciona
    assert accepted.status_code == 200
    assert accepted.json()["message"]["proposal"]["status"] == "accepted"
    assert client.get("/api/me").json()["company"]["site"] == "https://sorriso.com.br/"


def test_dismissing_while_the_site_is_being_read_is_a_conflict(client: TestClient, monkeypatch) -> None:
    signup(client)
    url, thread_id = site_proposal(client)
    other_tab = same_browser(client)
    answers: list[int] = []
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai_during(
        monkeypatch,
        lambda: answers.append(other_tab.post(url, json={"decision": "dismiss"}).status_code),
        ai_response(SITE_FACTS),
    )

    accepted = client.post(url, json={"decision": "accept"})
    assert accepted.status_code == 200
    assert answers == [409]
    assert proposal_status(client, thread_id) == "accepted"
    assert len(messages.calls) == 1
    actions = [action for _, action, _ in activity(client)]
    assert "proposal_dismissed" not in actions
    assert actions[-2:] == ["proposal_accepted", "site_read"]


def test_two_approvals_at_once_read_the_site_only_once(client: TestClient, monkeypatch) -> None:
    signup(client)
    url, _ = site_proposal(client)
    other_tab = same_browser(client)
    answers: list[int] = []
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai_during(
        monkeypatch,
        lambda: answers.append(other_tab.post(url, json={"decision": "accept"}).status_code),
        ai_response(SITE_FACTS),
    )

    assert client.post(url, json={"decision": "accept"}).status_code == 200
    assert answers == [409]
    assert len(messages.calls) == 1
    assert [action for _, action, _ in activity(client)].count("proposal_accepted") == 1


# ---------- propostas para conectar e troca de plano ----------

def test_connecting_the_tool_completes_the_connect_proposal(client: TestClient) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "Cobre quem está atrasado todo dia 10"}).json()
    proposal = thread["messages"][-1]["proposal"]
    assert (proposal["kind"], proposal["connectorId"], proposal["status"]) == ("connect", "whatsapp", "pending")

    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/site", json={"connected": True, "permission": "read"})
    assert proposal_status(client, thread["id"]) == "pending"  # outra ferramenta: nada muda
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    assert proposal_status(client, thread["id"]) == "accepted"
    assert activity(client)[-2:] == [
        ("owner", "connection_on", "Conexão ligada: WhatsApp Business"),
        ("owner", "proposal_accepted", "Proposta aprovada: Conectar WhatsApp"),
    ]


def test_downgrade_pauses_routines_and_disconnects_pro_tools(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    for connector, permission in (("whatsapp", "approve"), ("payments", "suggest"), ("site", "read")):
        client.put(f"/api/connections/{connector}", json={"connected": True, "permission": permission})
    thread = client.post("/api/threads", json={"text": "Lembre os clientes 1 dia antes do horário"}).json()
    message = thread["messages"][-1]
    client.post(f"/api/threads/{thread['id']}/messages/{message['id']}/decision", json={"decision": "accept"})
    [routine] = client.get("/api/automations").json()["automations"]
    assert routine["active"] is True

    client.post("/api/account/plan", json={"plan": "free"})
    assert client.get("/api/automations").json()["automations"][0]["active"] is False
    connected = {c["id"] for c in client.get("/api/connections").json()["connectors"] if c["connected"]}
    assert connected == {"site"}  # só o que é do Grátis continua ligado
    assert activity(client)[-4:] == [
        ("owner", "plan_changed", "Plano alterado para Grátis"),
        ("system", "automation_paused", "Rotina pausada: Lembrete 1 dia antes do horário (plano Grátis)"),
        ("system", "connection_off", "Conexão desligada: Pagamentos (plano Grátis)"),
        ("system", "connection_off", "Conexão desligada: WhatsApp Business (plano Grátis)"),
    ]

    routine_url = f"/api/automations/{routine['id']}"
    blocked = client.patch(routine_url, json={"active": True})
    assert blocked.status_code == 402
    assert blocked.json()["detail"] == "Rotinas automáticas fazem parte do plano Pro."
    assert client.patch(routine_url, json={"active": False}).status_code == 200  # pausar vale sempre
    assert "routine_paused" not in [n["kind"] for n in client.get("/api/notices").json()["notices"]]

    client.post("/api/account/plan", json={"plan": "pro"})
    assert "routine_paused" in [n["kind"] for n in client.get("/api/notices").json()["notices"]]
    assert client.patch(routine_url, json={"active": True}).json()["automations"][0]["active"] is True


def test_demo_routine_reply_does_not_claim_it_already_runs(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    reply = client.post("/api/threads", json={"text": "Cobre quem está atrasado todo dia 5"}).json()["messages"][-1]
    assert reply["text"] == "Montei a rotina de cobrança. Ela começa a rodar quando o WhatsApp estiver conectado de verdade."
    layers = {layer["id"]: layer for layer in client.get("/api/brain").json()["layers"]}
    assert layers["routines"]["description"] == "O que a Luvela vai fazer sozinha, quando você aprovar."


def test_whatsapp_card_does_not_claim_mira_already_serves(client: TestClient) -> None:
    # Conectar o WhatsApp ainda só guarda a permissão; o cartão de Conexões não pode dizer que a Luvela já atende.
    signup(client)
    connectors = {c["id"]: c for c in client.get("/api/connections").json()["connectors"]}
    assert connectors["whatsapp"]["description"] == (
        "Em breve, a Luvela vai atender, confirmar horários e enviar cobranças pelo número oficial."
    )
