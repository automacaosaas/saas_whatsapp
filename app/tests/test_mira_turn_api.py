"""A conversa com a Mira que age (F1.3), pela API: a resposta v2 vira ações com recibo (ou cartão), as rotas de
decidir, desfazer, corrigir e "útil / não ajudou", o contexto da tela do painel, a foto congelada com as notas de cada
mensagem e o histórico por páginas. Sem rede: a IA é sempre um cliente falso."""

import json
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.models.account import Account
from app.models.business_brain import AgentMessage, BrainFact, BrainGap
from app.models.mira_signal import MiraSignal
from app.models.owner_reminder import OwnerReminder
from app.services.business import actions, ai_router, claude_agent, conversation
from app.tests.business_support import ai_response, connection_error, fake_ai, fake_ai_during, same_browser, signup
from app.utils.datetime_utils import now_utc

FUTURE = (now_utc() + timedelta(days=60)).astimezone(actions.TIMEZONE).strftime("%Y-%m-%dT09:00")


def last(thread: dict) -> dict:
    return thread["messages"][-1]


def ai_turn(**fields) -> dict:
    return {"reply": "Entendi.", "proposal": None, "actions": [], "suggestions": [], "gap": None, **fields}


def signals(session_factory, kind: str | None = None) -> list[tuple]:
    with session_factory() as db:
        query = select(MiraSignal).order_by(MiraSignal.id)
        if kind:
            query = query.where(MiraSignal.kind == kind)
        return [(s.kind, s.reason, s.value, s.channel) for s in db.scalars(query)]


def use_ai(monkeypatch, client: TestClient, plan: str = "pro") -> None:
    client.post("/api/account/plan", json={"plan": plan})
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")


# ---------- modo demonstração, de ponta a ponta ----------

def test_demo_reminder_has_a_receipt_and_undo(client: TestClient, session_factory) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "Contratei um freelancer hoje, me lembre de pagar ele sexta"}).json()
    [action] = last(thread)["actions"]
    assert (action["type"], action["status"], action["level"], action["canUndo"]) == ("create_reminder", "executed", "N3", True)
    assert action["receipt"].startswith("Lembrete marcado: pagar o freelancer · sex., ")
    assert last(thread)["text"] == "Entendi: lembrar você de pagar o freelancer."

    undone = client.post(f"/api/mira/actions/{action['id']}/undo")
    assert undone.status_code == 200 and undone.json()["action"]["status"] == "undone"
    assert client.post(f"/api/mira/actions/{action['id']}/undo").status_code == 409
    with session_factory() as db:
        assert db.scalar(select(OwnerReminder.status)) == "cancelled"
    # O recibo desfeito continua na conversa quando ela é aberta de novo.
    reopened = client.get(f"/api/threads/{thread['id']}").json()
    assert last(reopened)["actions"][0]["status"] == "undone"


def test_demo_note_goes_to_the_brain_and_corrigir_changes_it(client: TestClient) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "Nosso horário de sábado agora é das 9h às 13h"}).json()
    [action] = last(thread)["actions"]
    assert action["receipt"] == "Anotei no Cérebro: Sábado, 9h às 13h"
    identity = {layer["id"]: layer for layer in client.get("/api/brain").json()["layers"]}["identity"]
    assert "Sábado, 9h às 13h" in identity["facts"]

    corrected = client.post(f"/api/mira/actions/{action['id']}/correct", json={"text": "Sábado, 9h às 14h"})
    assert corrected.status_code == 200
    assert corrected.json()["action"]["receipt"] == "Corrigi no Cérebro: Sábado, 9h às 14h"
    identity = {layer["id"]: layer for layer in client.get("/api/brain").json()["layers"]}["identity"]
    assert "Sábado, 9h às 14h" in identity["facts"] and "Sábado, 9h às 13h" not in identity["facts"]
    assert client.post(f"/api/mira/actions/{action['id']}/correct", json={"text": " "}).status_code == 422


def test_demo_requirements_card_and_interest(client: TestClient, session_factory) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "o que falta para eu cobrar meus clientes todo dia 5?"}).json()
    [card] = last(thread)["actions"]
    assert (card["type"], card["level"], card["status"]) == ("show_requirements", "N0", "executed")
    statuses = {item["id"]: item["status"] for item in card["result"]["items"]}
    assert statuses["plan:pro"] == "plan"
    assert "soon" in statuses.values()
    interested = client.post(f"/api/mira/actions/{card['id']}/interest").json()["action"]
    assert interested["result"]["interested"] is True
    client.post(f"/api/mira/actions/{card['id']}/interest")
    assert signals(session_factory, "feature_interest") == [("feature_interest", None, "charge_customers", None)]


def test_the_same_request_twice_in_a_conversation_does_not_duplicate(client: TestClient, session_factory) -> None:
    signup(client)
    text = "me lembre de pagar o aluguel de R$ 1.500 todo dia 10"
    thread = client.post("/api/threads", json={"text": text}).json()
    again = client.post(f"/api/threads/{thread['id']}/messages", json={"text": text}).json()
    first_id, second_id = thread["messages"][1]["actions"][0]["id"], last(again)["actions"][0]["id"]
    assert first_id == second_id
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(OwnerReminder)) == 1


def test_a_reminder_without_a_day_waits_for_the_quick_reply(client: TestClient) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "Me lembre de renovar o alvará"}).json()
    assert last(thread)["actions"] == []
    assert last(thread)["suggestions"] == ["Amanhã, 9h", "Sexta, 9h", "Segunda, 9h"]
    answered = client.post(f"/api/threads/{thread['id']}/messages", json={"text": "Sexta, 9h"}).json()
    [action] = last(answered)["actions"]
    assert action["payload"]["title"] == "renovar o alvará"
    assert action["receipt"].startswith("Lembrete marcado: renovar o alvará · sex., ")


# ---------- com a IA (cliente falso) ----------

def test_ai_turn_runs_owner_actions_keeps_cards_and_at_most_three(client: TestClient, monkeypatch) -> None:
    signup(client, company="Salão da Ana")
    use_ai(monkeypatch, client)
    payload = ai_turn(
        reply="Entendi: lembrar você de pagar o freelancer e anotar o horário de sábado.",
        actions=[
            {"type": "create_reminder", "title": "pagar o freelancer", "due_at": FUTURE, "repeat": "none"},
            {"type": "remember_fact", "layer": "identity", "key": "hours.sat", "text": "Sábado, 9h às 13h"},
            {"type": "confirm_segment", "segment": "beleza"},
            {"type": "open_screen", "screen": "cerebro"},  # a quarta fica de fora
        ],
        suggestions=["Sim", "Não", "Depois", "Talvez"],
    )
    fake_ai(monkeypatch, ai_response(payload))
    thread = client.post(
        "/api/threads", json={"text": "Me lembre de pagar o freelancer e anota o sábado: das 9h às 13h"}
    ).json()
    reply = last(thread)
    assert [(a["type"], a["status"]) for a in reply["actions"]] == [
        ("create_reminder", "executed"),
        ("remember_fact", "executed"),
        ("confirm_segment", "pending"),
    ]
    assert reply["suggestions"] == ["Sim", "Não", "Depois"]
    card = reply["actions"][2]
    assert card["payload"]["question"] == "Pelo que você me contou, vocês são um salão, barbearia ou estética. Acertei?"
    # Recarregar mostra o mesmo.
    assert last(client.get(f"/api/threads/{thread['id']}").json())["suggestions"] == ["Sim", "Não", "Depois"]

    accepted = client.post(f"/api/mira/actions/{card['id']}/decision", json={"decision": "accept"})
    assert accepted.status_code == 200 and accepted.json()["action"]["receipt"] == "Ramo confirmado: Beleza"
    assert client.get("/api/me").json()["company"]["segment"] == "beleza"
    assert client.post(f"/api/mira/actions/{card['id']}/decision", json={"decision": "dismiss"}).status_code == 409


def test_ai_gap_failure_and_invalid_actions_become_signals(client: TestClient, monkeypatch, session_factory) -> None:
    signup(client)
    use_ai(monkeypatch, client)
    payload = ai_turn(
        reply="Ainda não sei o horário de domingo. Vocês abrem?",
        actions=[{"type": "create_reminder", "title": "x", "due_at": "amanhã", "repeat": "none"}],
        gap={"kind": "knowledge", "label": "horário de domingo da loja hoje", "key": "hours.sun"},
    )
    fake_ai(monkeypatch, ai_response(payload), connection_error())
    thread = client.post("/api/threads", json={"text": "Que horas abrimos domingo?"}).json()
    assert last(thread)["actions"] == []
    client.post(f"/api/threads/{thread['id']}/messages", json={"text": "E agora?"})
    kinds = signals(session_factory)
    assert ("gap", "knowledge", "horário de domingo da loja hoje", "chat") in kinds
    assert ("action_invalid", None, "create_reminder", "chat") in kinds
    assert ("ai_failure", "unavailable", "owner_chat", "chat") in kinds
    with session_factory() as db:
        gap = db.scalar(select(BrainGap))
        assert (gap.key, gap.reason, gap.status) == ("hours.sun", "owner_chat", "open")


def test_turn_schema_is_strict_and_within_the_union_limit() -> None:
    def unions(schema) -> int:
        if isinstance(schema, dict):
            own = 1 if "anyOf" in schema or isinstance(schema.get("type"), list) else 0
            return own + sum(unions(value) for value in schema.values())
        if isinstance(schema, list):
            return sum(unions(value) for value in schema)
        return 0

    def strict(schema) -> None:
        if isinstance(schema, dict):
            if schema.get("type") == "object":
                assert schema["additionalProperties"] is False
                assert set(schema["required"]) == set(schema["properties"])
            for unsupported in ("minItems", "maxItems", "minLength", "maxLength", "minimum", "maximum"):
                assert unsupported not in schema
            for value in schema.values():
                strict(value)
        elif isinstance(schema, list):
            for value in schema:
                strict(value)

    # Limite das saídas estruturadas (documentação oficial, 09/11/2026): até 16 campos com anyOf no pedido.
    assert unions(claude_agent.TURN_SCHEMA) <= 16
    strict(claude_agent.TURN_SCHEMA)
    strict(claude_agent.SITE_SCHEMA)
    variants = {v["properties"]["type"]["enum"][0] for v in claude_agent.ACTION_SCHEMA["anyOf"]}
    assert variants <= set(actions.ACTION_TYPES) and not variants & actions.NEVER_TYPES


def test_the_prompt_says_only_true_things() -> None:
    prompt = claude_agent.MIRA_SYSTEM
    assert "Você é uma IA: nunca diga nem dê a entender que é uma pessoa." in prompt
    assert "WhatsApp, pagamentos e Google Maps ainda não estão ligados de verdade: chegam em breve." in prompt
    assert "sem dizer que já fez: o recibo do sistema mostra o resultado" in prompt
    assert claude_agent.OWNER_PROMPT.ref.startswith("owner_chat@")


# ---------- contexto da tela (painel da Mira) ----------

@pytest.mark.parametrize(
    "context",
    [
        {"screen": "painel"},
        {"screen": "conexoes", "entityType": "connector"},
        {"screen": "conexoes", "entityType": "fact", "entityId": "1"},
        {"screen": "conexoes", "entityType": "connector", "entityId": "telegram"},
        {"screen": "rotinas", "entityType": "reminder", "entityId": "não-é-uuid"},
    ],
)
def test_invalid_context_is_422_and_saves_nothing(client: TestClient, context: dict) -> None:
    signup(client)
    assert client.post("/api/threads", json={"text": "Oi", "context": context}).status_code == 422
    assert client.get("/api/threads").json()["threads"] == []


def test_context_with_something_of_another_company_is_404(client: TestClient, session_factory) -> None:
    signup(client, email="b@example.com", company="B")
    with session_factory() as db:
        other = db.scalar(select(Account).where(Account.email == "b@example.com"))
        fact = BrainFact(workspace_id=other.workspace_id, layer="identity", text="Só da B", source="owner")
        db.add(fact)
        db.commit()
        fact_id = fact.id
    client.post("/api/auth/logout")
    signup(client, email="a@example.com", company="A")
    context = {"screen": "cerebro", "entityType": "fact", "entityId": str(fact_id)}
    blocked = client.post("/api/threads", json={"text": "Isso está certo?", "context": context})
    assert blocked.status_code == 404
    assert client.get("/api/threads").json()["threads"] == []
    thread = client.post("/api/threads", json={"text": "Oi"}).json()
    assert client.post(f"/api/threads/{thread['id']}/messages", json={"text": "E isso?", "context": context}).status_code == 404


def test_context_note_is_a_system_message_replayed_byte_for_byte(client: TestClient, monkeypatch) -> None:
    signup(client)
    use_ai(monkeypatch, client, plan="pro")  # Sonnet 5.5: aceita mensagem do sistema no meio da conversa
    calls = fake_ai(monkeypatch, ai_response(ai_turn(reply="O WhatsApp chega em breve.")))
    context = {"screen": "conexoes", "entityType": "connector", "entityId": "whatsapp"}
    thread = client.post("/api/threads", json={"text": "O que falta eu conectar?", "context": context}).json()
    assert thread["messages"][0]["context"] == context
    client.post(f"/api/threads/{thread['id']}/messages", json={"text": "Obrigado"})

    first, second = calls.calls
    assert ai_router.supports_system_messages(first["model"])
    user, note = first["messages"]
    assert user == {"role": "user", "content": "O que falta eu conectar?"}
    assert note["role"] == "system"
    assert note["content"].startswith(conversation.NOTE_HEADER)
    assert "Tela: o dono está em Conexões, olhando WhatsApp Business (ainda não conectado" in note["content"]
    # A segunda chamada repete o começo igualzinho (o cache só cresce por acréscimo) e a foto congelada não muda.
    assert second["messages"][:2] == first["messages"]
    assert second["messages"][2]["role"] == "assistant"
    assert [b["text"] for b in second["system"]] == [b["text"] for b in first["system"]]
    assert "Tela:" not in second["messages"][-1]["content"]


def test_the_photo_stays_frozen_and_changes_come_as_a_note(client: TestClient, monkeypatch) -> None:
    signup(client)
    use_ai(monkeypatch, client, plan="pro")
    calls = fake_ai(monkeypatch, ai_response(ai_turn()))
    thread = client.post("/api/threads", json={"text": "Oi"}).json()
    client.post("/api/brain/facts", json={"layer": "identity", "text": "Estacionamento grátis"})
    client.post(f"/api/threads/{thread['id']}/messages", json={"text": "Tem estacionamento?"})
    client.post(f"/api/threads/{thread['id']}/messages", json={"text": "E mais?"})

    first, second, third = calls.calls
    photo = [b["text"] for b in first["system"] if b["text"].startswith(ai_router.CONTEXT_HEADER)]
    assert photo and "Estacionamento grátis" not in photo[0]
    assert [b["text"] for b in second["system"]] == [b["text"] for b in first["system"]]
    # A mudança tem texto do Cérebro: vai no turno do dono, num bloco de dados, nunca na nota do sistema (A6).
    owner_turn, note = second["messages"][-2], second["messages"][-1]
    assert owner_turn["role"] == "user" and note["role"] == "system"
    data = owner_turn["content"][1]["text"]
    assert data.startswith(conversation.DATA_HEADER) and "+ Identidade: Estacionamento grátis" in data
    assert "Estacionamento" not in note["content"]
    # Já contado: a mudança não se repete na mensagem seguinte, mas a anterior volta igualzinha no histórico.
    assert "mudancas_na_empresa" not in json.dumps(third["messages"][-2]["content"], ensure_ascii=False)
    assert third["messages"][: len(second["messages"])] == second["messages"]


def test_free_plan_model_gets_the_note_inside_the_owner_turn(client: TestClient, monkeypatch) -> None:
    signup(client)
    use_ai(monkeypatch, client, plan="free")
    calls = fake_ai(monkeypatch, ai_response(ai_turn()))
    client.post("/api/threads", json={"text": "Oi", "context": {"screen": "inicio"}})
    [call] = calls.calls
    assert not ai_router.supports_system_messages(call["model"])
    [message] = call["messages"]
    assert message["role"] == "user"
    assert message["content"][0] == {"type": "text", "text": "Oi"}
    assert message["content"][1]["text"].startswith(conversation.NOTE_HEADER)
    assert "Tela: o dono está em Início." in message["content"][1]["text"]


def test_customer_facts_never_go_into_the_saved_notes(client: TestClient, monkeypatch, session_factory) -> None:
    signup(client)
    use_ai(monkeypatch, client, plan="pro")
    calls = fake_ai(monkeypatch, ai_response(ai_turn()))
    thread = client.post("/api/threads", json={"text": "Oi"}).json()
    client.post("/api/brain/facts", json={"layer": "customers", "text": "Maria paga sempre atrasado"})
    client.post(f"/api/threads/{thread['id']}/messages", json={"text": "E aí?"})
    sent = json.dumps(calls.calls[1]["messages"], ensure_ascii=False)
    assert "Maria" not in sent and "* Clientes: 1 mudança(s)" in sent
    with session_factory() as db:
        stored = json.dumps([m.proposal for m in db.scalars(select(AgentMessage))], ensure_ascii=False)
    assert "Maria" not in stored


def test_forgetting_a_fact_scrubs_it_from_the_saved_notes(client: TestClient, monkeypatch, session_factory) -> None:
    signup(client)
    taught = client.post("/api/brain/facts", json={"layer": "identity", "text": "Estacionamento grátis"}).json()
    fact_id = next(item["id"] for item in taught["layers"][0]["items"] if item["text"] == "Estacionamento grátis")
    use_ai(monkeypatch, client, plan="pro")
    forget = ai_turn(reply="Entendi: apagar essa informação.", actions=[{"type": "forget_fact", "match": "Estacionamento grátis"}])
    fake_ai(monkeypatch, ai_response(ai_turn()), ai_response(forget))
    context = {"screen": "cerebro", "entityType": "fact", "entityId": fact_id}
    thread = client.post("/api/threads", json={"text": "Isso está certo?", "context": context}).json()
    with session_factory() as db:
        saved = db.get(AgentMessage, thread["messages"][0]["id"]).proposal
        assert saved["data"]["aberto_na_tela"]["texto"] == "Estacionamento grátis"
        assert "Estacionamento" not in saved["note"]

    done = client.post(f"/api/threads/{thread['id']}/messages", json={"text": "Esquece isso"}).json()
    [card] = last(done)["actions"]
    assert (card["type"], card["level"], card["status"]) == ("forget_fact", "N2", "pending")
    assert card["payload"]["match"] == "Estacionamento grátis"
    approved = client.post(f"/api/mira/actions/{card['id']}/decision", json={"decision": "accept"}).json()["action"]
    assert approved["receipt"] == "Apaguei do Cérebro uma informação de Identidade"
    with session_factory() as db:
        bags = [m.proposal for m in db.scalars(select(AgentMessage)) if isinstance(m.proposal, dict)]
    stored = json.dumps(bags, ensure_ascii=False)
    assert bags and "Estacionamento grátis" not in stored and conversation.ERASED in stored


# ---------- histórico por páginas ----------

def _messages(count: int) -> list[AgentMessage]:
    return [
        AgentMessage(id=f"m{n}", thread_id="t", role="user" if n % 2 == 0 else "assistant", text=f"mensagem {n}")
        for n in range(count)
    ]


def test_page_start_moves_in_steps_of_thirty() -> None:
    assert [conversation.page_start(n) for n in (1, 40, 41, 70, 71, 100, 101)] == [0, 0, 30, 30, 60, 60, 90]


def test_history_turns_old_messages_into_a_stable_summary() -> None:
    whole = conversation.build_messages(_messages(40), annotations={}, model="claude-sonnet-5-5")
    assert len(whole) == 40 and whole[0] == {"role": "user", "content": "mensagem 0"}

    paged = conversation.build_messages(_messages(45), annotations={"m31": "[Sistema: Feito: algo]"}, model="claude-sonnet-5-5")
    assert len(paged) == 15
    summary, first_kept = paged[0]["content"]
    assert summary["text"].startswith(conversation.SUMMARY_HEADER)
    assert "Dono: mensagem 0" in summary["text"] and "Luvela: mensagem 29" in summary["text"]
    assert first_kept == {"type": "text", "text": "mensagem 30"}
    assert paged[1] == {"role": "assistant", "content": "mensagem 31\n\n[Sistema: Feito: algo]"}
    # A mesma página dá sempre o mesmo resumo (o prefixo não muda de um turno para o outro).
    more = conversation.build_messages(_messages(47), annotations={"m31": "[Sistema: Feito: algo]"}, model="claude-sonnet-5-5")
    assert more[: len(paged)] == paged


def test_history_merges_a_question_without_answer_so_roles_alternate() -> None:
    rows = _messages(3)
    rows.insert(2, AgentMessage(id="extra", thread_id="t", role="user", text="mais uma"))
    built = conversation.build_messages(rows, annotations={}, model="claude-sonnet-5-5")
    assert [m["role"] for m in built] == ["user", "assistant", "user"]
    assert built[2]["content"] == [{"type": "text", "text": "mais uma"}, {"type": "text", "text": "mensagem 2"}]


# ---------- leitura do site: lendo, recibo e o ramo ----------

SITE_FACTS = {
    "readable": True,
    "summary": "Pizzaria",
    "identity": ["Pizzaria com delivery no centro"],
    "channels": ["WhatsApp (11) 99999-0000"],
    "finance": ["Aceita Pix"],
    "segment": "restaurante_delivery",
}


def test_site_proposal_shows_reading_until_done_then_the_segment_card(client: TestClient, monkeypatch) -> None:
    signup(client, company="Casa Nova")
    use_ai(monkeypatch, client, plan="pro")
    proposal = {
        "kind": "brain", "title": "Montar o cérebro a partir do site", "steps": ["Ler"], "description": None,
        "schedule": None, "channel": None, "connector_id": None, "url": "https://casanova.com.br",
    }
    fake_ai(monkeypatch, ai_response(ai_turn(reply="Posso ler o site.", proposal=proposal)))
    thread = client.post("/api/threads", json={"text": "Lê o casanova.com.br"}).json()
    message = last(thread)
    url = f"/api/threads/{thread['id']}/messages/{message['id']}/decision"
    seen: list[dict] = []
    other_tab = same_browser(client)
    fake_ai_during(monkeypatch, lambda: seen.append(last(other_tab.get(f"/api/threads/{thread['id']}").json())), ai_response(SITE_FACTS))

    accepted = client.post(url, json={"decision": "accept"})
    assert accepted.status_code == 200
    # Recarregar no meio da leitura não mostra o recibo antes da hora.
    assert seen[0]["proposal"]["status"] == "reading" and seen[0]["proposal"]["readingSince"]
    done = accepted.json()
    assert done["message"]["proposal"]["status"] == "accepted" and done["message"]["proposal"]["readingSince"] is None
    # O Financeiro que veio do site espera o ok do dono (achado A2).
    assert done["note"] == (
        "Li o site e guardei 2 informações novas no Cérebro. 1 informação ficou esperando o seu ok no Cérebro: "
        "pagamento, contatos e links novos e recados para quem atende só valem depois que você confirma."
    )
    [card] = done["message"]["actions"]
    assert (card["type"], card["status"]) == ("confirm_segment", "pending")
    assert card["payload"]["question"] == "Pelo seu site, vocês são um restaurante ou delivery. Acertei?"


def test_demo_site_read_guesses_from_the_name_and_says_so(client: TestClient) -> None:
    signup(client, company="Pizzaria do João")
    read = client.post("/api/brain/site", json={"url": "pizzariadojoao.com.br"}).json()
    assert read["segment"] == "restaurante_delivery"
    thread = client.post("/api/threads", json={"text": "Leia pizzariadojoao.com.br"}).json()
    message = last(thread)
    done = client.post(f"/api/threads/{thread['id']}/messages/{message['id']}/decision", json={"decision": "accept"}).json()
    [card] = done["message"]["actions"]
    assert card["payload"]["question"] == "Pelo nome da empresa, vocês são um restaurante ou delivery. Acertei?"


# ---------- rotas: isolamento, motivo, útil / não ajudou ----------

def test_actions_and_messages_of_another_company_are_404(client: TestClient) -> None:
    signup(client, email="a@example.com", company="A")
    thread = client.post("/api/threads", json={"text": "me lembre de pagar o aluguel sexta"}).json()
    action_id, message_id = last(thread)["actions"][0]["id"], last(thread)["id"]
    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="B")
    assert client.post(f"/api/mira/actions/{action_id}/decision", json={"decision": "dismiss"}).status_code == 404
    assert client.post(f"/api/mira/actions/{action_id}/undo").status_code == 404
    assert client.post(f"/api/mira/actions/{action_id}/correct", json={"text": "x"}).status_code == 404
    assert client.post(f"/api/mira/actions/{action_id}/interest").status_code == 404
    feedback = f"/api/threads/{thread['id']}/messages/{message_id}/feedback"
    assert client.post(feedback, json={"value": "useful"}).status_code == 404
    assert client.get("/api/mira/actions").json()["actions"] == []


def test_mira_routes_need_a_session(client: TestClient) -> None:
    assert client.post("/api/mira/actions/x/decision", json={"decision": "accept"}).status_code == 401
    assert client.post("/api/mira/actions/x/undo").status_code == 401
    assert client.get("/api/mira/actions").status_code == 401
    assert client.post("/api/threads/t/messages/m/feedback", json={"value": "useful"}).status_code == 401


def test_feedback_keeps_only_the_last_tap(client: TestClient, session_factory) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "Oi"}).json()
    user_id, reply_id = thread["messages"][0]["id"], last(thread)["id"]
    url = f"/api/threads/{thread['id']}/messages/{reply_id}/feedback"
    assert client.post(url, json={"value": "useful"}).json() == {"feedback": "useful"}
    assert client.post(url, json={"value": "not_useful"}).json() == {"feedback": "not_useful"}
    assert last(client.get(f"/api/threads/{thread['id']}").json())["feedback"] == "not_useful"
    assert signals(session_factory, "message_feedback") == [("message_feedback", None, "not_useful", "chat")]
    assert client.post(url, json={"value": "ótimo"}).status_code == 422
    assert client.post(f"/api/threads/{thread['id']}/messages/{user_id}/feedback", json={"value": "useful"}).status_code == 404


def test_proposal_now_not_takes_a_reason_once(client: TestClient, session_factory) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "Cobre quem está atrasado todo dia 10"}).json()
    url = f"/api/threads/{thread['id']}/messages/{last(thread)['id']}/decision"
    assert client.post(url, json={"decision": "dismiss"}).status_code == 200
    assert client.post(url, json={"decision": "dismiss", "reason": "already_doing"}).status_code == 200
    assert client.post(url, json={"decision": "dismiss", "reason": "nope"}).status_code == 422
    assert client.post(url, json={"decision": "dismiss"}).status_code == 409
    assert signals(session_factory, "proposal_dismissed") == [("proposal_dismissed", "already_doing", "connect", None)]


def test_pending_cards_are_listed_and_filtered(client: TestClient, monkeypatch) -> None:
    signup(client)
    use_ai(monkeypatch, client)
    fake_ai(monkeypatch, ai_response(ai_turn(actions=[{"type": "confirm_segment", "segment": "servicos"}])))
    client.post("/api/threads", json={"text": "Sou eletricista"})
    pending = client.get("/api/mira/actions", params={"status": "pending"}).json()["actions"]
    assert [a["type"] for a in pending] == ["confirm_segment"]
    assert client.get("/api/mira/actions", params={"status": "esperando"}).status_code == 422
