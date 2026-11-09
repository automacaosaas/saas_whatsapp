"""Rotas da empresa (F1.2): o ramo, os primeiros passos, o que falta saber, o que falta para cada trabalho e o ok do
dono nas informações propostas. A empresa vem sempre da sessão."""

from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models.account import Account
from app.models.business_brain import AgentAutomation, BrainFact
from app.models.owner_reminder import OwnerReminder
from app.services.business import brain
from app.tests.business_support import add_facts, signup
from app.utils.datetime_utils import now_utc

EMAIL = "luiz@example.com"


def workspace_id(session_factory, email: str = EMAIL) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == email))


def history(client: TestClient) -> list[tuple[str, str, str]]:
    items = client.get("/api/activity", params={"limit": 200}).json()["items"]
    return [(i["actor"], i["action"], i["summary"]) for i in reversed(items)]


def steps(client: TestClient) -> dict[str, dict]:
    return {step["id"]: step for step in client.get("/api/company").json()["firstSteps"]["steps"]}


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/api/company", None),
        ("put", "/api/company/segment", {"segment": "beleza"}),
        ("get", "/api/brain/gaps", None),
        ("get", "/api/company/jobs", None),
        ("get", "/api/company/jobs/charge_customers", None),
        ("post", "/api/brain/facts/1/confirm", None),
        ("post", "/api/brain/facts/1/reject", None),
    ],
)
def test_company_routes_need_a_session(client: TestClient, method: str, path: str, body) -> None:
    response = getattr(client, method)(path, json=body) if body is not None else getattr(client, method)(path)
    assert response.status_code == 401


# ---------- o ramo ----------

def test_profile_guesses_by_the_company_name_and_says_where_the_guess_came_from(client: TestClient) -> None:
    signup(client, company="Pizzaria Bella")
    profile = client.get("/api/company").json()

    assert profile["segment"] is None and profile["segmentLabel"] is None
    assert profile["guess"] == {
        "segment": "restaurante_delivery",
        "label": "Restaurante e delivery",
        "basis": "name",
        "question": "Pelo nome da empresa, vocês são um restaurante ou delivery. Acertei?",
    }
    assert [s["id"] for s in profile["segments"]] == ["restaurante_delivery", "beleza", "servicos", "generico"]
    assert all(s["label"] and s["hint"] for s in profile["segments"])
    assert profile["firstSteps"]["segment"] == "generico"  # sem ramo escolhido, o roteiro geral


def test_a_guess_from_the_site_says_so(client: TestClient, session_factory) -> None:
    signup(client, company="Bella")
    add_facts(session_factory, EMAIL, "identity", "Salão de beleza: escova, coloração e manicure")
    with session_factory() as db:
        db.scalar(select(BrainFact).where(BrainFact.text.like("Salão%"))).source = "site"
        db.commit()

    guess = client.get("/api/company").json()["guess"]

    assert guess["segment"] == "beleza" and guess["basis"] == "site"
    assert guess["question"] == "Pelo seu site, vocês são um salão, barbearia ou estética. Acertei?"


def test_no_guess_for_health_or_unknown_businesses(client: TestClient) -> None:
    signup(client)  # Clínica Sorriso: saúde fica fora dos ramos piloto
    assert client.get("/api/company").json()["guess"] is None


def test_owner_sets_the_segment_and_me_shows_it(client: TestClient) -> None:
    signup(client, company="Pizzaria Bella")

    response = client.put("/api/company/segment", json={"segment": "restaurante_delivery", "source": "mira"})

    assert response.status_code == 200
    profile = response.json()
    assert (profile["segment"], profile["segmentLabel"], profile["guess"]) == (
        "restaurante_delivery", "Restaurante e delivery", None
    )
    assert [s["title"] for s in profile["firstSteps"]["steps"]] == [
        "Me mostrar seu cardápio", "Me dizer o WhatsApp dos pedidos", "Me contar como funcionam os pedidos"
    ]
    me = client.get("/api/me").json()["company"]
    assert (me["segment"], me["segmentLabel"]) == ("restaurante_delivery", "Restaurante e delivery")
    assert history(client)[-1] == ("owner", "segment_set", "Ramo confirmado: Restaurante e delivery")

    again = client.put("/api/company/segment", json={"segment": "restaurante_delivery"})
    assert again.status_code == 200 and history(client)[-1][1] == "segment_set"
    assert [a for _, a, _ in history(client)].count("segment_set") == 1  # o mesmo ramo não repete no Histórico
    client.put("/api/company/segment", json={"segment": "servicos"})
    assert history(client)[-1] == ("owner", "segment_set", "Ramo da empresa: Serviços e autônomos")


@pytest.mark.parametrize(
    "body",
    [{"segment": "clinica"}, {"segment": ""}, {}, {"segment": "beleza", "source": "signup"}, {"segment": "beleza", "source": "site"}],
)
def test_segment_must_be_one_of_the_list(client: TestClient, body: dict) -> None:
    signup(client)
    assert client.put("/api/company/segment", json=body).status_code == 422
    assert client.get("/api/me").json()["company"]["segment"] is None


def test_segment_of_one_company_never_touches_another(client: TestClient) -> None:
    signup(client, email="a@example.com", company="Empresa A")
    client.put("/api/company/segment", json={"segment": "beleza"})
    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="Empresa B")

    client.put("/api/company/segment", json={"segment": "servicos"})
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"email": "a@example.com", "password": "senha-segura"})

    assert client.get("/api/me").json()["company"]["segment"] == "beleza"


# ---------- os primeiros passos ----------

def test_first_steps_follow_what_is_stored(client: TestClient, session_factory) -> None:
    signup(client)
    client.put("/api/company/segment", json={"segment": "servicos"})
    current = steps(client)
    assert [s["done"] for s in current.values()] == [False, False, False]
    assert [s["active"] for s in current.values()] == [True, False, False]
    assert current["services"]["action"] == {
        "type": "teach",
        "place": "services.list",
        "layer": "identity",
        "question": "Que serviços você faz e em que tipo de trabalho você é especialista?",
        "label": "o que você faz",
    }

    client.post("/api/brain/facts", json={"layer": "identity", "text": "Faço instalação elétrica", "key": "services.list"})
    current = steps(client)
    assert current["services"]["done"] and current["quote"]["active"]

    wid = workspace_id(session_factory)
    with session_factory() as db:
        db.add(OwnerReminder(id=str(uuid4()), workspace_id=wid, title="Pagar o ajudante", due_at=now_utc() + timedelta(days=2)))
        db.commit()
    current = steps(client)
    assert current["reminder"]["done"] and current["quote"]["active"] and not current["reminder"]["active"]
    assert client.get("/api/company").json()["firstSteps"]["done"] == 2


def test_site_step_is_done_with_the_link_and_is_honest_in_demo_mode(client: TestClient) -> None:
    signup(client)
    site = steps(client)["site"]
    assert site["action"] == {"type": "site"}
    assert site["detail"].startswith("Cole o link do site. Por enquanto eu só guardo o link")  # sem IA, não lê

    client.post("/api/brain/site", json={"url": "https://sorriso.com.br"})

    assert steps(client)["site"]["done"]


def test_routine_and_connector_conditions(client: TestClient, session_factory) -> None:
    from app.services.business import first_steps, playbooks

    signup(client)
    with session_factory() as db:
        account = db.scalar(select(Account).where(Account.email == EMAIL))
        db.add(AgentAutomation(workspace_id=account.workspace_id, title="Cobrar", schedule="Todo dia 5", channel="WhatsApp"))
        db.commit()
        playbook = playbooks.for_segment(None)
        fake = playbooks.Step("x", "Rotina", "d", ("routine",), {"type": "ask", "text": "oi"})
        original = playbook.first_steps
        object.__setattr__(playbook, "first_steps", (fake, *original[1:]))
        try:
            assert first_steps.first_steps(db, account)["steps"][0]["done"] is True
        finally:
            object.__setattr__(playbook, "first_steps", original)


# ---------- o que falta saber ----------

def test_gaps_route_follows_the_segment_and_the_brain(client: TestClient) -> None:
    signup(client)
    client.put("/api/company/segment", json={"segment": "beleza"})

    report = client.get("/api/brain/gaps").json()
    assert report["segment"] == "beleza" and report["playbook"]["name"] == "beleza"
    assert report["gaps"][0] == {
        "key": "services.prices",
        "layer": "finance",
        "question": "Quais serviços vocês fazem, quanto custa cada um e quanto tempo leva?",
        "label": "seus serviços e preços",
        "importance": "high",
        "reason": "playbook",
        "occurrences": 1,
    }
    assert report["known"] == 0 and report["percent"] == 0

    answered = client.post(
        "/api/brain/facts", json={"layer": "finance", "text": "Corte feminino R$ 80", "key": "services.prices"}
    )
    assert answered.status_code == 201 and answered.json()["fact"]["key"] == "services.prices"
    report = client.get("/api/brain/gaps").json()
    assert report["gaps"][0]["key"] == "booking.how" and report["known"] == 1


def test_teaching_a_place_nobody_asked_is_refused(client: TestClient) -> None:
    signup(client)
    for body in (
        {"layer": "identity", "text": "Algo", "key": "nao.perguntei"},
        {"layer": "finance", "text": "Rua das Flores, 120", "key": "address"},  # o endereço mora em Identidade
        {"layer": "identity", "text": "Algo", "key": "Chave Inválida!"},
        {"layer": "identity", "text": "Algo", "key": ""},
    ):
        assert client.post("/api/brain/facts", json=body).status_code == 422, body
    assert "brain_fact_added" not in [a for _, a, _ in history(client)]


def test_gaps_of_another_company_are_invisible(client: TestClient, session_factory) -> None:
    signup(client, email="a@example.com", company="Empresa A")
    with session_factory() as db:
        brain.note_gap(db, workspace_id(session_factory, "a@example.com"), key="hours.sun", question="Abre domingo?", reason="owner_chat")
        db.commit()
    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="Empresa B")

    assert "hours.sun" not in [gap["key"] for gap in client.get("/api/brain/gaps").json()["gaps"]]
    # A resposta só vale para lugares que a própria empresa tem.
    assert client.post("/api/brain/facts", json={"layer": "identity", "text": "Fechado", "key": "hours.sun"}).status_code == 422


# ---------- o que falta para cada trabalho (roteiro de demonstração 2) ----------

def test_charging_on_day_5_shows_payments_and_whatsapp_coming_soon(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})  # simulada

    job = client.get("/api/company/jobs/charge_customers").json()

    assert job["state"] == "soon" and job["notifyWhenReady"] is True
    assert [(r["label"], r["status"], r["detail"]) for r in job["requirements"]] == [
        ("Plano Pro", "ok", "Você já tem"),
        ("Pagamentos", "soon", "Chega em breve"),
        ("WhatsApp Business", "soon", "Chega em breve"),  # ligada, mas a ligação de verdade ainda não existe
    ]
    assert job["summary"] == "Para cobrar seus clientes no dia certo, faltam Pagamentos e WhatsApp Business, que chegam em breve."


def test_free_plan_shows_the_plan_missing_with_the_way_to_plans(client: TestClient) -> None:
    signup(client)
    job = client.get("/api/company/jobs/charge_customers").json()
    plan = job["requirements"][0]
    assert (plan["status"], plan["detail"], plan["href"]) == ("missing", "Você está no Grátis", "/planos?plano=pro")
    assert job["summary"] == (
        "Para cobrar seus clientes no dia certo, falta o plano Pro. Pagamentos e WhatsApp Business chegam em breve."
    )


def test_jobs_list_follows_the_playbook_and_unknown_jobs_are_404(client: TestClient) -> None:
    signup(client)
    client.put("/api/company/segment", json={"segment": "restaurante_delivery"})
    jobs = {job["id"]: job for job in client.get("/api/company/jobs").json()["jobs"]}

    assert "confirm_orders" in jobs and "win_back" not in jobs
    assert jobs["owner_reminders"]["state"] == "ready"
    assert jobs["owner_reminders"]["summary"] == "Já dá para lembrar você de um compromisso ou de uma conta."
    missing = client.get("/api/company/jobs/win_back")  # é do roteiro de beleza
    assert missing.status_code == 404 and missing.json()["detail"] == "Não conheço esse trabalho."


# ---------- o ok do dono no que eu propus ----------

def proposal(session_factory, text: str = "Fornecedor: Distribuidora Boa", email: str = EMAIL) -> int:
    with session_factory() as db:
        wid = workspace_id(session_factory, email)
        fact = brain.learn(db, wid, layer="finance", text=text, source_type="document", actor="agent").fact
        db.commit()
        return fact.id


def test_owner_confirms_a_proposal_and_it_starts_to_count(client: TestClient, session_factory) -> None:
    signup(client)
    fact_id = proposal(session_factory)
    finance = client.get("/api/brain").json()["layers"][3]
    assert finance["facts"] == [] and finance["proposals"][0]["id"] == str(fact_id)
    assert finance["proposals"][0]["status"] == "proposed"

    response = client.post(f"/api/brain/facts/{fact_id}/confirm")

    assert response.status_code == 200
    finance = response.json()["layers"][3]
    assert finance["facts"] == ["Fornecedor: Distribuidora Boa"] and finance["proposals"] == []
    assert finance["items"][0]["source"] == "owner"
    assert history(client)[-1] == ("owner", "brain_fact_confirmed", "Informação confirmada no Cérebro: Financeiro")
    again = client.post(f"/api/brain/facts/{fact_id}/confirm")
    assert again.status_code == 409 and again.json()["detail"] == "Essa informação já não está esperando o seu ok."


def test_owner_rejects_a_proposal_and_it_leaves_the_screen(client: TestClient, session_factory) -> None:
    signup(client)
    fact_id = proposal(session_factory)

    response = client.post(f"/api/brain/facts/{fact_id}/reject")

    assert response.status_code == 200
    assert response.json()["layers"][3]["proposals"] == [] and response.json()["layers"][3]["facts"] == []
    assert client.post(f"/api/brain/facts/{fact_id}/reject").status_code == 404  # já saiu de vez da tela


def test_proposals_of_another_company_are_untouchable(client: TestClient, session_factory) -> None:
    signup(client, email="a@example.com", company="Empresa A")
    fact_id = proposal(session_factory, email="a@example.com")
    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="Empresa B")

    for action in ("confirm", "reject"):
        response = client.post(f"/api/brain/facts/{fact_id}/{action}")
        assert response.status_code == 404 and response.json()["detail"] == "Não achei essa informação no Cérebro."
    assert all(layer["proposals"] == [] for layer in client.get("/api/brain").json()["layers"])
    with session_factory() as db:
        assert db.get(BrainFact, fact_id).status == "proposed"


def test_proposal_ids_must_be_numbers(client: TestClient) -> None:
    signup(client)
    assert client.post("/api/brain/facts/abc/confirm").status_code == 422
    assert client.post("/api/brain/facts/999999/confirm").status_code == 404
