"""Cérebro: cada fato mostra de onde veio, e o dono ensina, corrige e apaga informações pela tela Cérebro."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.api.business import FACT_DUPLICATE, FACT_FROM_ROUTINE, FACT_LAYER_FULL, FACT_NOT_FOUND
from app.models.account import Account
from app.models.business_brain import BrainFact
from app.services.business import workspace_state as ws
from app.tests.business_support import signup

EMAIL = "luiz@example.com"


def layer(client: TestClient, layer_id: str, layers: list[dict] | None = None) -> dict:
    layers = layers if layers is not None else client.get("/api/brain").json()["layers"]
    return next(item for item in layers if item["id"] == layer_id)


def item_for(client: TestClient, layer_id: str, text: str) -> dict:
    return next(item for item in layer(client, layer_id)["items"] if item["text"] == text)


def teach(client: TestClient, layer_id: str, text: str):
    return client.post("/api/brain/facts", json={"layer": layer_id, "text": text})


def activity(client: TestClient) -> list[tuple[str, str, str]]:
    items = client.get("/api/activity", params={"limit": 200}).json()["items"]
    return [(i["actor"], i["action"], i["summary"]) for i in reversed(items)]


def seed(session_factory: sessionmaker, layer_id: str, text: str, source: str, email: str = EMAIL) -> None:
    """Um fato que veio de outro lugar (site, conexão, rotina aprovada...), gravado direto no banco."""
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == email))
        ws.add_facts(db, workspace_id, layer_id, [text], source=source)
        db.commit()


# ---------- de onde veio cada fato ----------

def test_brain_keeps_the_plain_facts_and_adds_items_with_id_source_and_date(client: TestClient, session_factory) -> None:
    signup(client)
    seed(session_factory, "identity", "Site: https://sorriso.com.br/", "site")
    seed(session_factory, "channels", "WhatsApp Business conectado", "connector:whatsapp")

    layers = client.get("/api/brain").json()["layers"]
    identity = layer(client, "identity", layers)
    # `facts` continua só com os textos, como antes (a IA, o Privacidade e as respostas leem daqui).
    assert identity["facts"] == ["Nome: Clínica Sorriso", "Site: https://sorriso.com.br/"]
    assert [item["text"] for item in identity["items"]] == identity["facts"]
    assert [item["source"] for item in identity["items"]] == ["signup", "site"]
    assert layer(client, "channels", layers)["items"][0]["source"] == "connector:whatsapp"
    for item in identity["items"]:
        assert item["id"].isdigit()
        assert datetime.fromisoformat(item["createdAt"]).utcoffset() is not None  # com fuso, como o resto da API
    assert [len(item["items"]) for item in layers] == [len(item["facts"]) for item in layers]


def test_fact_routes_need_a_session(client: TestClient) -> None:
    assert client.post("/api/brain/facts", json={"layer": "identity", "text": "Oi"}).status_code == 401
    assert client.patch("/api/brain/facts/1", json={"text": "Oi"}).status_code == 401
    assert client.delete("/api/brain/facts/1").status_code == 401


# ---------- ensinar ----------

def test_owner_teaches_a_fact_in_one_line_and_history_keeps_only_the_layer(client: TestClient) -> None:
    signup(client)
    response = teach(client, "finance", "  Aceitamos   Pix\ne cartão em até 3x  ")

    assert response.status_code == 201
    finance = layer(client, "finance", response.json()["layers"])
    assert finance["facts"] == ["Aceitamos Pix e cartão em até 3x"]
    assert finance["items"][0]["source"] == "owner"
    assert activity(client)[-1] == ("owner", "brain_fact_added", "Informação nova no Cérebro: Financeiro")


def test_teaching_what_mira_already_knows_is_a_conflict(client: TestClient) -> None:
    signup(client)
    assert teach(client, "identity", "Atendemos de segunda a sexta").status_code == 201

    again = teach(client, "identity", "  atendemos DE segunda   a sexta ")
    assert again.status_code == 409
    assert again.json()["detail"] == FACT_DUPLICATE
    assert teach(client, "customers", "Atendemos de segunda a sexta").status_code == 201  # outra camada, outro fato
    assert [action for _, action, _ in activity(client)].count("brain_fact_added") == 2


@pytest.mark.parametrize(
    "body",
    [
        {"layer": "identity", "text": ""},
        {"layer": "identity", "text": "   \n  "},
        {"layer": "identity", "text": "x" * 501},
        {"layer": "routines", "text": "Cobrar todo dia 5"},  # Rotinas nasce das rotinas aprovadas no chat
        {"layer": "segredos", "text": "Algo"},
        {"text": "Sem camada"},
        {"layer": "identity"},
    ],
)
def test_teaching_checks_the_layer_and_the_length(client: TestClient, body: dict) -> None:
    signup(client)
    assert client.post("/api/brain/facts", json=body).status_code == 422
    assert [action for _, action, _ in activity(client)] == ["account_created"]


def test_a_fact_can_fill_the_whole_column(client: TestClient) -> None:
    signup(client)
    assert teach(client, "identity", "x" * 500).status_code == 201


def test_each_layer_has_a_ceiling_for_teaching(client: TestClient, session_factory) -> None:
    signup(client)
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == EMAIL))
        texts = [f"Cliente {n} prefere o período da manhã" for n in range(ws.MAX_TAUGHT_PER_LAYER)]
        ws.add_facts(db, workspace_id, "customers", texts, source="site")
        db.commit()

    full = teach(client, "customers", "Mais um cliente")
    assert full.status_code == 409
    assert full.json()["detail"] == FACT_LAYER_FULL
    assert teach(client, "finance", "Aceitamos Pix").status_code == 201  # o teto é por camada


def test_teaching_identity_facts_settles_the_thin_brain_notice(client: TestClient) -> None:
    """Quem não tem site também consegue alimentar o Cérebro: o aviso "Ainda sei pouco" se resolve."""
    signup(client)
    welcome = next(n for n in client.get("/api/notices").json()["notices"] if n["kind"] == "welcome")
    client.post(f"/api/notices/{welcome['id']}/dismiss")

    def kinds() -> list[str]:
        return [n["kind"] for n in client.get("/api/notices").json()["notices"]]

    assert "brain_thin" in kinds()
    teach(client, "identity", "Clínica odontológica em Campinas")
    teach(client, "identity", "Atende de segunda a sexta, das 8h às 18h")
    assert "brain_thin" not in kinds()


def test_customer_facts_stay_between_mira_and_the_owner(client: TestClient, session_factory) -> None:
    """A tela Cérebro promete que o que o dono conta sobre clientes não vai para respostas a clientes nem carrosséis."""
    signup(client)
    teach(client, "customers", "Carlos prefere ser atendido à tarde")
    teach(client, "finance", "Aceitamos Pix")

    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == EMAIL))
        layers = ws.brain_layers(db, workspace_id)
    public = "\n".join(ws.brain_lines(layers, ws.PUBLIC_LAYERS))
    assert "Aceitamos Pix" in public
    assert "Carlos" not in public
    assert "Carlos prefere ser atendido à tarde" in "\n".join(ws.brain_lines(layers))  # o chat com o dono vê tudo


# ---------- corrigir ----------

def test_owner_corrects_a_fact_read_from_the_site(client: TestClient, session_factory) -> None:
    signup(client)
    seed(session_factory, "identity", "Atende até 18h", "site")
    seed(session_factory, "identity", "Atende em Pinheiros", "site")
    before = item_for(client, "identity", "Atende até 18h")

    response = client.patch(f"/api/brain/facts/{before['id']}", json={"text": "  Atende até 19h  "})

    assert response.status_code == 200
    identity = layer(client, "identity", response.json()["layers"])
    after = item_for(client, "identity", "Atende até 19h")
    # Corrigir encerra o fato antigo e cria outro, com id novo (que a rota devolve em `fact`)...
    assert after["id"] != before["id"] and response.json()["fact"]["id"] == after["id"]
    assert after["source"] == "owner_edit"  # quem disse o texto de agora foi o dono
    assert datetime.fromisoformat(after["createdAt"]) >= datetime.fromisoformat(before["createdAt"])
    assert "Atende até 18h" not in identity["facts"]
    # ...no mesmo lugar da tela (antes de "Atende em Pinheiros"), e o antigo fica no histórico, apontando para o novo.
    assert identity["facts"] == ["Nome: Clínica Sorriso", "Atende até 19h", "Atende em Pinheiros"]
    with session_factory() as db:
        old = db.get(BrainFact, int(before["id"]))
        assert (old.text, old.status, str(old.superseded_by_id)) == ("Atende até 18h", "superseded", after["id"])
        assert old.valid_to is not None
    assert activity(client)[-1] == ("owner", "brain_fact_corrected", "Informação corrigida no Cérebro: Identidade")
    # O id antigo já não vale: corrigir ou apagar por ele dá 404.
    assert client.patch(f"/api/brain/facts/{before['id']}", json={"text": "Outra"}).status_code == 404


def test_saving_the_same_text_changes_nothing(client: TestClient) -> None:
    signup(client)
    teach(client, "identity", "Atende de segunda a sexta")
    item = item_for(client, "identity", "Atende de segunda a sexta")

    response = client.patch(f"/api/brain/facts/{item['id']}", json={"text": "Atende  de segunda a sexta "})

    assert response.status_code == 200
    assert item_for(client, "identity", "Atende de segunda a sexta") == item
    assert "brain_fact_corrected" not in [action for _, action, _ in activity(client)]


def test_a_correction_cannot_repeat_another_fact_of_the_layer(client: TestClient) -> None:
    signup(client)
    teach(client, "finance", "Aceitamos Pix")
    teach(client, "finance", "Aceitamos boleto")
    item = item_for(client, "finance", "Aceitamos boleto")

    clash = client.patch(f"/api/brain/facts/{item['id']}", json={"text": "aceitamos pix"})
    assert clash.status_code == 409
    assert clash.json()["detail"] == FACT_DUPLICATE
    # Só a própria informação com outras maiúsculas é uma correção válida.
    fixed = client.patch(f"/api/brain/facts/{item['id']}", json={"text": "Aceitamos Boleto"})
    assert fixed.status_code == 200
    assert layer(client, "finance", fixed.json()["layers"])["facts"] == ["Aceitamos Pix", "Aceitamos Boleto"]


@pytest.mark.parametrize("text", ["", "   ", "x" * 501])
def test_a_correction_checks_the_length(client: TestClient, text: str) -> None:
    signup(client)
    teach(client, "identity", "Atende de segunda a sexta")
    item = item_for(client, "identity", "Atende de segunda a sexta")
    assert client.patch(f"/api/brain/facts/{item['id']}", json={"text": text}).status_code == 422
    assert client.patch(f"/api/brain/facts/{item['id']}", json={}).status_code == 422


# ---------- apagar ----------

def test_owner_deletes_a_fact_and_the_text_leaves_for_real(client: TestClient) -> None:
    signup(client)
    teach(client, "customers", "Carlos deve duas mensalidades")
    item = item_for(client, "customers", "Carlos deve duas mensalidades")

    response = client.delete(f"/api/brain/facts/{item['id']}")

    assert response.status_code == 200
    assert layer(client, "customers", response.json()["layers"])["facts"] == []
    history = activity(client)
    assert history[-1] == ("owner", "brain_fact_deleted", "Informação apagada do Cérebro: Clientes")
    assert all("Carlos" not in summary for _, _, summary in history)  # o histórico guarda a camada, nunca o texto
    again = client.delete(f"/api/brain/facts/{item['id']}")
    assert again.status_code == 404
    assert again.json()["detail"] == FACT_NOT_FOUND


# ---------- conexões ----------

@pytest.mark.parametrize("connector", ["site", "google_maps", "whatsapp", "payments"])
def test_connecting_a_simulated_tool_writes_nothing_in_the_brain(client: TestClient, connector: str) -> None:
    """Sem a ligação de verdade, conectar só guarda a permissão: "WhatsApp Business conectado" seria mentira."""
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    before = client.get("/api/brain").json()["layers"]

    response = client.put(f"/api/connections/{connector}", json={"connected": True, "permission": "read"})

    assert response.status_code == 200
    tool = next(c for c in response.json()["connectors"] if c["id"] == connector)
    assert tool["connected"] is True and tool["live"] is False
    assert client.get("/api/brain").json()["layers"] == before


def test_disconnecting_removes_the_connected_sentence_older_versions_wrote(client: TestClient, session_factory) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    seed(session_factory, "channels", "WhatsApp Business conectado", "connector:whatsapp")  # gravada por versão antiga
    assert "WhatsApp Business conectado" in layer(client, "channels")["facts"]

    client.put("/api/connections/whatsapp", json={"connected": False, "permission": "approve"})
    assert "WhatsApp Business conectado" not in layer(client, "channels")["facts"]

    # Também sai ao mexer de novo na conexão (ligar ou trocar a permissão) e ao voltar para o Grátis.
    seed(session_factory, "finance", "Gateway de pagamento conectado", "connector:payments")
    client.put("/api/connections/payments", json={"connected": True, "permission": "suggest"})
    assert "Gateway de pagamento conectado" not in layer(client, "finance")["facts"]
    seed(session_factory, "finance", "Gateway de pagamento conectado", "connector:payments")
    client.post("/api/account/plan", json={"plan": "free"})
    assert "Gateway de pagamento conectado" not in layer(client, "finance")["facts"]
    with session_factory() as db:
        texts = db.scalars(select(BrainFact.text)).all()
    assert "WhatsApp Business conectado" not in texts and "Gateway de pagamento conectado" not in texts


def test_a_sentence_the_owner_rewrote_stays_after_disconnecting(client: TestClient, session_factory) -> None:
    signup(client)
    client.put("/api/connections/site", json={"connected": True, "permission": "read"})
    seed(session_factory, "channels", "Site oficial conectado", "connector:site")  # gravada por versão antiga
    item = item_for(client, "channels", "Site oficial conectado")
    client.patch(f"/api/brain/facts/{item['id']}", json={"text": "Site oficial conectado (sorriso.com.br)"})

    client.put("/api/connections/site", json={"connected": False, "permission": "read"})

    assert layer(client, "channels")["facts"] == ["Site oficial conectado (sorriso.com.br)"]


# ---------- rotinas, outras empresas e ids estranhos ----------

def test_routine_facts_change_only_on_the_routines_screen(client: TestClient, session_factory) -> None:
    signup(client)
    seed(session_factory, "routines", "Cobrança mensal no dia 5 — Todo dia 5, às 9h", "agent")
    item = item_for(client, "routines", "Cobrança mensal no dia 5 — Todo dia 5, às 9h")

    for response in (
        client.patch(f"/api/brain/facts/{item['id']}", json={"text": "Outra coisa"}),
        client.delete(f"/api/brain/facts/{item['id']}"),
    ):
        assert response.status_code == 409
        assert response.json()["detail"] == FACT_FROM_ROUTINE
    assert item_for(client, "routines", "Cobrança mensal no dia 5 — Todo dia 5, às 9h") == item
    assert [action for _, action, _ in activity(client)] == ["account_created"]


def test_facts_of_another_company_are_invisible_and_untouchable(client: TestClient, session_factory) -> None:
    signup(client, email="a@example.com", company="Empresa A")
    teach(client, "customers", "Cliente VIP da empresa A")
    secret = item_for(client, "customers", "Cliente VIP da empresa A")
    client.post("/api/auth/logout")

    signup(client, email="b@example.com", company="Empresa B")
    assert all(item["text"] != "Cliente VIP da empresa A" for lay in client.get("/api/brain").json()["layers"] for item in lay["items"])
    patched = client.patch(f"/api/brain/facts/{secret['id']}", json={"text": "Mudei"})
    assert patched.status_code == 404
    assert patched.json()["detail"] == FACT_NOT_FOUND
    assert client.delete(f"/api/brain/facts/{secret['id']}").status_code == 404
    assert [action for _, action, _ in activity(client)] == ["account_created"]

    with session_factory() as db:
        assert db.get(BrainFact, int(secret["id"])).text == "Cliente VIP da empresa A"


@pytest.mark.parametrize("fact_id", ["999999", "0", "-1", str(2**63), str(2**70)])
def test_unknown_fact_ids_are_not_found(client: TestClient, fact_id: str) -> None:
    signup(client)
    assert client.patch(f"/api/brain/facts/{fact_id}", json={"text": "Oi"}).status_code == 404
    assert client.delete(f"/api/brain/facts/{fact_id}").status_code == 404


def test_fact_ids_must_be_numbers(client: TestClient) -> None:
    signup(client)
    assert client.patch("/api/brain/facts/abc", json={"text": "Oi"}).status_code == 422
    assert client.delete("/api/brain/facts/abc").status_code == 422
