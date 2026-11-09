"""Rodada de segurança da IA: apagar é de verdade (achado A5, decisão D5).

Depois de apagar uma informação (pela tela Cérebro, pela conversa depois do ok do dono e no modo demonstração), o
texto dela e o contato que ela carregava não ficam em nenhuma coluna de texto do banco nem no arquivo de dados do
dono, e o próximo pedido à IA não leva mais nada disso. Apagar um lembrete tira o título da ação que o criou. "Apagar
conversa" tira as mensagens de vez. Sem rede: a IA é um cliente falso.
"""

import json
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text

from app.core.config import settings
from app.models.account import Account
from app.models.business_brain import AgentMessage, AgentThread
from app.models.mira_action import MiraAction
from app.services.business import ai_router, untrusted
from app.tests.business_support import ai_response, signup

SECRET_ID = "pix.ana.ribeiro@exemplo.com"
SECRET = f"Pix da empresa: chave {SECRET_ID}"


def turn(**fields: Any) -> dict:
    return {"reply": "Ok.", "proposal": None, "actions": [], "suggestions": [], "gap": None, **fields}


class ChatAI:
    """A conversa com o dono segue um roteiro (por mensagem); o resumo do Início repete o texto (o pior caso)."""

    def __init__(self, script: dict[str, dict]) -> None:
        self.script = script
        self.calls: list[dict] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        system = json.dumps(kwargs.get("system"), ensure_ascii=False)
        if "resumo que aparece no topo" in system:
            return ai_response({"brief": f"Anotei o {SECRET}. Tudo certo por aqui."})
        last = kwargs["messages"][-1]
        content = last["content"] if last["role"] == "user" else kwargs["messages"][-2]["content"]
        said = content if isinstance(content, str) else content[0]["text"]
        return ai_response(self.script.get(said, turn()))

    def owner_calls(self) -> list[dict]:
        return [c for c in self.calls if "ajuda o dono de uma pequena empresa" in json.dumps(c["system"], ensure_ascii=False)]


def install(monkeypatch, fake: ChatAI) -> ChatAI:
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste")
    monkeypatch.setattr(ai_router, "make_client", lambda tier: SimpleNamespace(beta=SimpleNamespace(messages=fake), tier=tier))
    return fake


def scan(session_factory, *needles: str) -> list[str]:
    """Toda coluna de texto (e JSON) de toda tabela, procurando os trechos (sem diferença de maiúsculas)."""
    engine = session_factory.kw["bind"]
    found: list[str] = []
    wanted = [needle.casefold() for needle in needles]
    with engine.connect() as connection:
        for table in inspect(engine).get_table_names():
            for row in connection.execute(text(f'SELECT * FROM "{table}"')).mappings():
                for column, value in row.items():
                    if isinstance(value, (bytes, bytearray)):
                        value = value.decode("utf-8", "ignore")
                    if value is None or isinstance(value, (int, float)):
                        continue
                    if any(needle in str(value).casefold() for needle in wanted):
                        found.append(f"{table}.{column}")
    return sorted(set(found))


def fact_id(client: TestClient, wanted: str) -> str:
    return next(item["id"] for layer in client.get("/api/brain").json()["layers"] for item in layer["items"] if item["text"] == wanted)


def everywhere(client: TestClient, session_factory) -> list[str]:
    hits = scan(session_factory, SECRET, SECRET_ID)
    export = json.dumps(client.get("/api/account/export").json(), ensure_ascii=False).casefold()
    if SECRET_ID in export or SECRET.casefold() in export:
        hits.append("export")
    return hits


def taught_through_the_chat(client: TestClient, monkeypatch) -> tuple[ChatAI, str]:
    """O dono conta o Pix pela conversa: o texto vai para a mensagem dele, a resposta da Mira, o título, o cartão, o
    Cérebro (depois do ok), os dados da mensagem seguinte, uma correção que falhou e o resumo do Início."""
    fake = install(
        monkeypatch,
        ChatAI(
            {
                f"Anota o {SECRET}": turn(
                    reply=f"Entendi: anotar o {SECRET}.",
                    actions=[{"type": "remember_fact", "layer": "finance", "key": None, "text": SECRET}],
                    suggestions=["Anotar o Pix"],
                ),
                f"e o antigo era {SECRET_ID}.br": turn(
                    actions=[{"type": "correct_fact", "match": f"Pix antigo {SECRET_ID}.br", "text": SECRET}],
                ),
                "apaga o Pix da empresa": turn(
                    reply="Antes de apagar, confira aqui embaixo.",
                    actions=[{"type": "forget_fact", "match": SECRET}],
                ),
            }
        ),
    )
    thread = client.post("/api/threads", json={"text": f"Anota o {SECRET}"}).json()
    [card] = thread["messages"][-1]["actions"]
    assert card["level"] == "N2"  # dado de pagamento: o dono confirma antes
    assert client.post(f"/api/mira/actions/{card['id']}/decision", json={"decision": "accept"}).status_code == 200
    failed = client.post(f"/api/threads/{thread['id']}/messages", json={"text": f"e o antigo era {SECRET_ID}.br"}).json()
    assert failed["messages"][-1]["actions"][0]["status"] == "failed"
    assert SECRET_ID in client.get("/api/notices").json()["brief"]
    return fake, thread["id"]


@pytest.fixture()
def pro(client: TestClient) -> TestClient:
    signup(client)
    assert client.post("/api/account/plan", json={"plan": "pro"}).status_code == 200
    return client


def test_forgetting_on_the_brain_screen_erases_it_everywhere(pro: TestClient, monkeypatch, session_factory) -> None:
    fake, thread_id = taught_through_the_chat(pro, monkeypatch)
    assert everywhere(pro, session_factory)  # antes: está em todo lugar

    assert pro.delete(f"/api/brain/facts/{fact_id(pro, SECRET)}").status_code == 200

    assert everywhere(pro, session_factory) == []
    pro.post(f"/api/threads/{thread_id}/messages", json={"text": "e agora?"})
    sent = json.dumps(fake.owner_calls()[-1], ensure_ascii=False, default=str).casefold()
    assert SECRET_ID not in sent  # o próximo pedido à IA não leva mais nada disso
    with session_factory() as db:
        title = db.get(AgentThread, thread_id).title
    assert untrusted.ERASED in title


def test_forgetting_through_the_chat_after_the_ok_erases_it_everywhere(pro: TestClient, monkeypatch, session_factory) -> None:
    fake, thread_id = taught_through_the_chat(pro, monkeypatch)
    asked = pro.post(f"/api/threads/{thread_id}/messages", json={"text": "apaga o Pix da empresa"}).json()
    card = asked["messages"][-1]["actions"][0]
    assert (card["type"], card["status"]) == ("forget_fact", "pending")
    assert everywhere(pro, session_factory)  # o cartão ainda espera: nada saiu

    done = pro.post(f"/api/mira/actions/{card['id']}/decision", json={"decision": "accept"})
    assert done.status_code == 200 and done.json()["action"]["status"] == "executed"

    assert everywhere(pro, session_factory) == []
    pro.post(f"/api/threads/{thread_id}/messages", json={"text": "e agora?"})
    assert SECRET_ID not in json.dumps(fake.owner_calls()[-1], ensure_ascii=False, default=str).casefold()


def test_forgetting_in_the_demo_mode_erases_it_everywhere(client: TestClient, session_factory) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": f"Anota que o {SECRET}"}).json()
    [card] = thread["messages"][-1]["actions"]
    assert (card["type"], card["level"], card["status"]) == ("remember_fact", "N2", "pending")
    assert client.post(f"/api/mira/actions/{card['id']}/decision", json={"decision": "accept"}).status_code == 200
    assert any(SECRET_ID in item["text"] for layer in client.get("/api/brain").json()["layers"] for item in layer["items"])

    asked = client.post(f"/api/threads/{thread['id']}/messages", json={"text": "Pode apagar a informação do Pix da empresa"}).json()
    [forget] = asked["messages"][-1]["actions"]
    assert (forget["type"], forget["level"], forget["status"]) == ("forget_fact", "N2", "pending")
    assert SECRET_ID in forget["payload"]["match"]  # o cartão mostra o texto exato
    assert client.post(f"/api/mira/actions/{forget['id']}/decision", json={"decision": "accept"}).status_code == 200

    assert everywhere(client, session_factory) == []


def test_the_owner_words_behind_a_forgotten_fact_leave_the_conversation_too(
    pro: TestClient, monkeypatch, session_factory
) -> None:
    """A informação guardada costuma ser o que o dono escreveu com um rótulo na frente ("Depósito: …"): o trecho que
    ele escreveu também sai da mensagem dele, e a próxima mensagem para a IA não leva mais a senha."""
    said = "Rua das Acácias 742, portão azul, senha do alarme 4417"
    fake = install(
        monkeypatch,
        ChatAI({
            f"anota que o depósito fica na {said}": turn(
                reply="Entendi: anotar o endereço do depósito.",
                actions=[{"type": "remember_fact", "layer": "identity", "key": None, "text": f"Depósito: {said}"}],
            )
        }),
    )
    thread = pro.post("/api/threads", json={"text": f"anota que o depósito fica na {said}"}).json()
    assert thread["messages"][-1]["actions"][0]["status"] == "executed"
    assert pro.delete(f"/api/brain/facts/{fact_id(pro, f'Depósito: {said}')}").status_code == 200

    assert scan(session_factory, "4417", "Acácias") == []
    pro.post(f"/api/threads/{thread['id']}/messages", json={"text": "qual é a senha do alarme do depósito?"})
    sent = json.dumps(fake.owner_calls()[-1], ensure_ascii=False, default=str)
    assert "4417" not in sent and "Acácias" not in sent


# ---------- lembrete apagado e "Apagar conversa" ----------

def test_deleting_a_reminder_takes_its_title_out_of_the_action_that_created_it(client: TestClient, session_factory) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "Me lembra amanhã às 9h de ligar pro Dr. Rubens Bastos"}).json()
    [action] = thread["messages"][-1]["actions"]
    assert action["status"] == "executed"
    reminder_id = action["result"]["reminderId"]
    assert client.delete(f"/api/reminders/{reminder_id}").status_code == 204
    with session_factory() as db:
        stored = db.get(MiraAction, action["id"])
        assert stored.payload["title"] is None and stored.receipt == "Lembrete apagado"
    assert "Rubens" not in json.dumps(client.get("/api/mira/actions").json(), ensure_ascii=False)


def test_deleting_a_conversation_removes_its_messages_for_good(client: TestClient, session_factory) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "Me lembra amanhã às 9h de ligar pro Dr. Rubens Bastos"}).json()
    other_owner = TestClient(client.app)
    signup(other_owner, email="outra@example.com", company="Outra")
    assert other_owner.delete(f"/api/threads/{thread['id']}").status_code == 404  # de outra empresa: 404

    assert client.delete(f"/api/threads/{thread['id']}").status_code == 204
    assert client.get(f"/api/threads/{thread['id']}").status_code == 404
    assert client.get("/api/threads").json()["threads"] == []
    with session_factory() as db:
        wid = db.scalar(select(Account.workspace_id).where(Account.email == "luiz@example.com"))
        assert db.scalars(select(AgentMessage)).all() == []
        [action] = db.scalars(select(MiraAction).where(MiraAction.workspace_id == wid)).all()
        assert action.thread_id is None and action.payload["title"] is None
    # O lembrete é do dono e continua em Rotinas; a conversa não.
    assert len(client.get("/api/reminders").json()["reminders"]) == 1
    assert client.delete(f"/api/threads/{thread['id']}").status_code == 404
