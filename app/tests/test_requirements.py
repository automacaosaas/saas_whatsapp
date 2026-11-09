"""O que falta para cada trabalho, calculado por código (F1.2), e a honestidade do catálogo: integração que ainda não
existe é "em breve", nunca "pronto"."""

import pytest

from app.core.config import settings
from app.services.business import actions, catalog, company, requirements
from app.services.business import workspace_state as ws
from app.tests.mira_phase1_support import make_company


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


def account_in(db, segment: str = "generico", plan: str = "free", email: str = "dono@example.com"):
    account = make_company(db, plan=plan, email=email)
    company.set_segment(db, account, segment, source="owner")
    return account


def test_every_job_id_of_the_mira_reply_resolves_in_every_segment(db) -> None:
    """A F1.3 manda o id do trabalho por uma lista fixa (actions.REQUIREMENT_JOBS): todo ramo calcula todos."""
    for segment in company.SEGMENTS:
        account = account_in(db, segment, email=f"{segment}@example.com")
        for job_id in set(actions.REQUIREMENT_JOBS) - {"other"}:
            assert requirements.job_status(db, account, job_id).job.id == job_id
    with pytest.raises(requirements.UnknownJob):
        requirements.job_status(db, account, "other")


def test_action_items_have_the_shape_of_the_show_requirements_card(db) -> None:
    account = account_in(db, plan="free")

    items = requirements.action_items(db, account, "charge_customers")

    assert items == [
        {"id": "plan:pro", "label": "Plano Pro", "status": "plan", "detail": "você está no Grátis", "href": "/planos?plano=pro"},
        {"id": "connector:payments", "label": "Pagamentos", "status": "soon", "detail": "em breve", "href": None},
        {"id": "connector:whatsapp", "label": "WhatsApp Business", "status": "soon", "detail": "em breve", "href": None},
    ]
    assert requirements.action_items(db, account, "owner_reminders") == []  # já funciona: nada falta
    assert requirements.action_items(db, account, "other") == []


def test_places_the_job_needs_point_to_the_question_in_the_brain(db) -> None:
    account = account_in(db, "beleza", plan="pro")

    job = requirements.job_status(db, account, "whatsapp_service")
    places = [line for line in job.requirements if line.kind == "place"]

    assert [(line.id, line.status, line.href) for line in places] == [
        ("services.prices", "missing", "/cerebro?contar=services.prices"),
        ("hours.week", "missing", "/cerebro?contar=hours.week"),
        ("booking.how", "missing", "/cerebro?contar=booking.how"),
    ]
    ws.teach_fact(db, account.workspace_id, "identity", "Terça a sábado, das 9h às 19h", key="hours.week")
    again = requirements.job_status(db, account, "whatsapp_service")
    assert next(line for line in again.requirements if line.id == "hours.week").status == "ok"
    assert again.summary == (
        "Para responder seus clientes no WhatsApp, faltam seus serviços e preços e como o cliente marca horário. "
        "WhatsApp Business chega em breve."
    )


def test_site_reading_needs_the_ai_and_the_link(db, monkeypatch) -> None:
    account = account_in(db)
    demo = requirements.job_status(db, account, "site_brain")
    assert [(line.kind, line.status, line.detail) for line in demo.requirements] == [
        ("feature", "soon", "Precisa da IA ligada"),
        ("site", "missing", "Me passe o link no Cérebro"),
    ]

    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")  # só a chave; nada é chamado
    account.site_url = "https://sorriso.com.br/"
    ready = requirements.job_status(db, account, "site_brain")
    assert ready.state == "ready" and ready.summary == "Já dá para ler seu site e montar o cérebro da empresa."


@pytest.mark.parametrize(
    ("plan", "summary"),
    [
        ("free", "Para criar carrosséis com a sua marca, falta o plano Studio."),
        ("studio", "Já dá para criar carrosséis com a sua marca."),
    ],
)
def test_summary_says_only_what_is_true(db, plan: str, summary: str) -> None:
    assert requirements.job_status(db, account_in(db, plan=plan), "carousels").summary == summary


def test_a_connected_simulated_tool_is_still_coming_soon(db) -> None:
    account = account_in(db, plan="pro")
    ws.set_connection(db, account, "google_maps", True, "read")

    job = requirements.job_status(db, account, "google_reviews")

    assert [(line.label, line.status) for line in job.requirements] == [("Google Maps", "soon")]
    assert job.summary == "Para responder as avaliações do Google, falta Google Maps, que chega em breve."


def test_job_out_for_the_screen(db) -> None:
    out = requirements.job_out(requirements.job_status(db, account_in(db, plan="pro"), "invoices"))
    assert out == {
        "id": "invoices",
        "title": "Ler suas notas fiscais e guardar para o contador",
        "state": "ready",
        "summary": "Já dá para ler suas notas fiscais e guardar para o contador.",
        "notifyWhenReady": False,
        "requirements": [
            {"kind": "plan", "id": "pro", "label": "Plano Pro", "status": "ok", "statusLabel": "pronto",
             "detail": "Você já tem", "href": None},
            {"kind": "feature", "id": "documents", "label": "Leitura de notas fiscais", "status": "ok",
             "statusLabel": "pronto", "detail": "Já funciona", "href": None},
        ],
    }


def test_match_job_uses_the_playbook_of_the_company(db) -> None:
    account = account_in(db, "restaurante_delivery")
    assert requirements.match_job(account, "O que falta para confirmar os pedidos?") == "confirm_orders"
    assert requirements.match_job(account, "Tudo bem?") is None


# ---------- a honestidade do catálogo ----------

def test_no_connector_is_live_yet_and_their_texts_say_so() -> None:
    for connector in catalog.CONNECTORS:
        assert connector.live is False, connector.id
        if connector.id != "site":
            assert "quando a ligação de verdade chegar" in connector.feeds, connector.id
    payments = catalog.CONNECTORS_BY_ID["payments"]
    assert "Asaas, Mercado Pago ou Efí" in payments.description and "Stripe" not in payments.description
    assert payments.description.startswith("Em breve")
    assert catalog.CONNECTORS_BY_ID["google_maps"].description.startswith("Em breve")
    assert "pelo link no Cérebro" in catalog.CONNECTORS_BY_ID["site"].feeds


def test_finance_layer_is_prices_plans_and_payment_methods() -> None:
    finance = next(layer for layer in catalog.LAYERS if layer["id"] == "finance")
    assert finance["description"] == "Preços, planos e formas de pagamento."
    assert "em dia" not in finance["description"] and "Cobranças" not in finance["description"]


def test_features_say_what_already_runs() -> None:
    live = {fid for fid, feature in catalog.FEATURES.items() if feature.live}
    assert live == {"site_read", "owner_reminders", "documents", "carousels"}
    assert catalog.FEATURES["site_read"].needs_ai
    assert not catalog.FEATURES["routines_run"].live  # as rotinas ficam guardadas, ainda não rodam
