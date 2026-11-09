"""Planos, uso do mês e a trava da franquia (F1.1): GET /api/plans, GET /api/usage, as rotas de IA e os avisos de
80% e 100% para o vigia."""

import threading

import anthropic
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.usage import charge
from app.core.config import settings
from app.models.account import Account
from app.models.ai_usage import AIUsage
from app.models.business_brain import AgentThread
from app.services.business import plans, quota
from app.tests.business_support import ai_response, api_error, connection_error, fake_ai, signup, timeout_error
from app.tests.mira_phase1_support import make_company, sp

NOW = sp(2026, 11, 8, 12)
EMAIL = "luiz@example.com"


def workspace_of(session_factory, email: str = EMAIL) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == email))


def spend(session_factory, metric: str, amount: int, *, plan: str, email: str = EMAIL, now=None) -> None:
    with session_factory() as db:
        assert quota.consume(db, workspace_of(session_factory, email), metric, amount, plan=plan, now=now).allowed
        db.commit()


def used(session_factory, metric: str, email: str = EMAIL) -> int:
    with session_factory() as db:
        items = quota.usage(db, workspace_of(session_factory, email), "studio")
    return next(item["used"] for item in items if item["metric"] == metric)


def set_plan(client: TestClient, plan: str) -> None:
    assert client.post("/api/account/plan", json={"plan": plan}).status_code == 200


# ---------- GET /api/plans ----------

def test_plans_are_public_and_the_single_source_of_prices_and_limits(client: TestClient) -> None:
    response = client.get("/api/plans")  # sem login: são os preços públicos
    assert response.status_code == 200
    data = response.json()
    assert data["currency"] == "BRL" and data["annualMonthsFree"] == 2 and data["founderMonths"] == 12
    assert data["subscriptionOpen"] is False  # a assinatura pelo app ainda não existe
    assert data["meters"] == ["customer_replies", "owner_requests", "carousels"]
    assert "customer_replies" not in data["liveMetrics"]  # atendimento só com o WhatsApp de verdade
    assert [(p["id"], p["name"], p["monthlyCents"], p["annualCents"]) for p in data["plans"]] == [
        ("free", "Grátis", 0, 0),
        ("pro", "Pro", 9_700, 97_000),
        ("studio", "Studio", 19_700, 197_000),
    ]
    assert {p["id"]: p["limits"] for p in data["plans"]} == quota.PLAN_LIMITS

    signup(client)
    assert client.get("/api/plans").json() == data


# ---------- GET /api/usage ----------

def test_usage_requires_login(client: TestClient) -> None:
    assert client.get("/api/usage").status_code == 401


def test_usage_of_a_new_free_company(client: TestClient) -> None:
    signup(client)
    data = client.get("/api/usage").json()
    assert data["plan"] == "free" and data["period"] == quota.period_for()
    assert data["resetsOn"] == plans.resets_on(data["period"]).isoformat()
    assert data["meters"] == ["customer_replies", "owner_requests", "carousels"]
    assert data["demo"] is True  # sem a chave, nada é descontado
    items = {item["metric"]: item for item in data["items"]}
    assert list(items) == list(quota.METRICS)
    assert items["owner_requests"] == {
        "metric": "owner_requests", "used": 0, "limit": 30, "remaining": 30, "percent": 0,
        "period": data["period"], "state": "ok", "includedIn": "free",
    }
    assert (items["customer_replies"]["state"], items["customer_replies"]["includedIn"]) == ("soon", "pro")
    assert (items["carousels"]["state"], items["carousels"]["includedIn"]) == ("not_included", "studio")
    assert (items["documents"]["state"], items["documents"]["includedIn"]) == ("not_included", "pro")


def test_usage_states_follow_the_month(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    spend(session_factory, "owner_requests", 24, plan="free")
    items = {item["metric"]: item for item in client.get("/api/usage").json()["items"]}
    assert (items["owner_requests"]["percent"], items["owner_requests"]["state"]) == (80, "warning")
    spend(session_factory, "owner_requests", 6, plan="free")
    data = client.get("/api/usage").json()
    assert data["demo"] is False
    items = {item["metric"]: item for item in data["items"]}
    assert (items["owner_requests"]["remaining"], items["owner_requests"]["state"]) == (0, "limit")


def test_usage_is_per_company(client: TestClient, session_factory) -> None:
    signup(client, email="a@example.com", company="A")
    spend(session_factory, "owner_requests", 7, plan="free", email="a@example.com")
    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="B")
    items = {item["metric"]: item for item in client.get("/api/usage").json()["items"]}
    assert items["owner_requests"]["used"] == 0


# ---------- a trava da franquia nas rotas de IA ----------

def test_owner_chat_spends_one_request_and_the_session_company_pays(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"reply": "Oi!"}))
    assert client.post("/api/threads", json={"text": "Oi, Mira"}).status_code == 201
    assert used(session_factory, "owner_requests") == 1
    # O Grátis conversa no Haiku 5.5; a chamada fica registrada na empresa da sessão, com custo.
    assert messages.calls[0]["model"] == "claude-haiku-5-5"
    with session_factory() as db:
        rows = db.scalars(select(AIUsage)).all()
    assert [(r.workspace_id, r.task, r.model_requested) for r in rows] == [
        (workspace_of(session_factory), "owner_chat", "claude-haiku-5-5")
    ]
    assert rows[0].cost_micro_usd > 0


def test_paid_plans_chat_on_sonnet(client: TestClient, monkeypatch) -> None:
    signup(client)
    set_plan(client, "studio")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"reply": "Oi!"}))
    client.post("/api/threads", json={"text": "Oi, Mira"})
    call = messages.calls[0]
    assert (call["model"], call["output_config"]["effort"], call["max_tokens"]) == ("claude-sonnet-5-5", "medium", 8000)


def test_owner_chat_stops_at_the_monthly_limit_and_saves_nothing(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    thread_id = client.post("/api/threads", json={"text": "Oi"}).json()["id"]  # no modo demonstração: não gasta
    assert used(session_factory, "owner_requests") == 0
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"reply": "Oi!"}))
    spend(session_factory, "owner_requests", 30, plan="free")

    for response in (
        client.post("/api/threads", json={"text": "Mais uma"}),
        client.post(f"/api/threads/{thread_id}/messages", json={"text": "Mais uma"}),
    ):
        assert response.status_code == 429
        assert response.json()["detail"] == (
            "Já atendi os 30 pedidos deste mês no plano Grátis. A franquia renova no dia 1º; no Pro, são 300 pedidos "
            "por mês."
        )
    assert messages.calls == []
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(AgentThread)) == 1


def test_a_conversation_of_another_company_answers_404_without_spending(
    client: TestClient, session_factory, monkeypatch
) -> None:
    signup(client, email="a@example.com", company="A")
    thread_id = client.post("/api/threads", json={"text": "Oi"}).json()["id"]
    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="B")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, ai_response({"reply": "Oi!"}))
    response = client.post(f"/api/threads/{thread_id}/messages", json={"text": "Oi"})
    assert response.status_code == 404
    assert used(session_factory, "owner_requests", email="b@example.com") == 0


def test_site_reads_have_a_monthly_limit(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"readable": False, "summary": "Fora do ar", "identity": [],
                                                 "channels": [], "finance": []}))
    spend(session_factory, "site_reads", 1, plan="free")
    response = client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"})
    assert response.status_code == 429
    assert response.json()["detail"] == (
        "Já li o site 1 vez este mês, que é o que o plano Grátis inclui. No dia 1º eu leio de novo; no Pro, são 4 "
        "leituras por mês."
    )
    assert messages.calls == []
    # Link inválido não gasta nada (422 antes da franquia).
    assert client.post("/api/brain/site", json={"url": "localhost"}).status_code == 422


def test_a_site_read_spends_one_read(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    set_plan(client, "pro")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"readable": True, "summary": "Clínica", "identity": ["Clínica em Campinas"],
                                                 "channels": [], "finance": []}))
    client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"})
    assert used(session_factory, "site_reads") == 1
    assert messages.calls[0]["model"] == "claude-opus-5-5"  # nos pagos, a leitura que monta o cérebro é no Opus


@pytest.mark.parametrize(
    ("outcome", "kept"),
    [
        (api_error(anthropic.InternalServerError, 529), 0),  # serviço fora: a IA nem leu, a leitura volta
        (connection_error(), 0),
        (timeout_error(), 1),  # demorou: a leitura pode ter ido até o fim do outro lado
        (ai_response({"readable": False, "summary": "Fora do ar", "identity": [], "channels": [], "finance": []}), 1),
    ],
)
def test_a_site_read_that_never_ran_gives_the_read_back(client: TestClient, session_factory, monkeypatch, outcome, kept) -> None:
    signup(client)  # o Grátis tem 1 leitura por mês: perder a única por um serviço fora seria injusto
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, outcome)
    assert client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"}).status_code == 502
    assert used(session_factory, "site_reads") == kept


def test_charge_is_all_or_nothing_even_at_the_same_time(session_factory, monkeypatch) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    with session_factory() as db:
        account_id = make_company(db, plan="studio").id
        db.commit()
    answers: list[int] = []
    errors: list[BaseException] = []
    start = threading.Barrier(10)

    def ask() -> None:
        try:
            start.wait()
            with session_factory() as db:
                account = db.get(Account, account_id)
                try:
                    charge(db, account, "carousels", "carousels_premium")
                    answers.append(200)
                except HTTPException as exc:
                    answers.append(exc.status_code)
        except BaseException as exc:  # noqa: BLE001 - o teste mostra qualquer falha da thread
            errors.append(exc)

    workers = [threading.Thread(target=ask) for _ in range(10)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=60)

    assert errors == []
    assert sorted(answers) == [200] * 5 + [429] * 5  # 5 em capricho máximo por mês
    with session_factory() as db:
        workspace_id = db.get(Account, account_id).workspace_id
        items = {i["metric"]: i["used"] for i in quota.usage(db, workspace_id, "studio")}
    assert (items["carousels"], items["carousels_premium"]) == (5, 5)  # os barrados não gastaram os carrosséis


def test_charge_refuses_what_the_plan_does_not_include(session_factory, monkeypatch) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    with session_factory() as db:
        account = make_company(db, plan="pro")
        db.commit()
        with pytest.raises(HTTPException) as raised:
            charge(db, account, "carousels")
    assert (raised.value.status_code, raised.value.detail) == (402, "Carrosséis fazem parte do plano Studio.")


def test_charge_spends_nothing_in_demo_mode(session_factory) -> None:
    with session_factory() as db:
        account = make_company(db, plan="free")
        db.commit()
        assert charge(db, account, "owner_requests") is None
        assert quota.usage(db, account.workspace_id, "free")[0]["used"] == 0


# ---------- textos e avisos ----------

@pytest.mark.parametrize(
    ("metric", "plan", "text"),
    [
        ("owner_requests", "studio", "Já atendi os 600 pedidos deste mês no plano Studio. A franquia renova no dia 1º."),
        ("customer_replies", "pro",
         "Já fiz os 400 atendimentos deste mês no plano Pro. A franquia renova no dia 1º; no Studio, são 800 "
         "atendimentos por mês."),
        ("documents", "pro", "Já li as 100 notas deste mês no plano Pro. No dia 1º eu leio mais; no Studio, são 200 "
         "notas por mês."),
        ("voice_seconds", "free", "Já ouvi os 10 minutos de áudio deste mês. Até o dia 1º, me escreve que eu respondo."),
        ("site_reads", "studio", "Já li o site 6 vezes este mês, que é o que o plano Studio inclui. No dia 1º eu leio de "
         "novo."),
    ],
)
def test_limit_messages_speak_as_mira(metric: str, plan: str, text: str) -> None:
    assert plans.limit_message(metric, plan) == text


def test_not_included_messages() -> None:
    assert plans.not_included_message("carousels_premium") == "O capricho máximo faz parte do plano Studio."
    assert plans.not_included_message("documents") == "Ler notas fiscais faz parte do plano Pro."


def test_resets_on_the_first_day_of_the_next_month() -> None:
    assert plans.resets_on("2026-11").isoformat() == "2026-12-01"
    assert plans.resets_on("2026-12").isoformat() == "2027-01-01"
    assert plans.month_name("2026-03") == "março"


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


def test_usage_alerts_at_80_and_100_percent(db) -> None:
    wid = make_company(db, plan="free").workspace_id
    db.commit()
    assert plans.usage_alerts(db, wid, "free", now=NOW) == []
    quota.consume(db, wid, "owner_requests", 23, plan="free", now=NOW)
    assert plans.usage_alerts(db, wid, "free", now=NOW) == []  # 76%: ainda não

    quota.consume(db, wid, "owner_requests", 1, plan="free", now=NOW)
    [warning] = plans.usage_alerts(db, wid, "free", now=NOW)
    assert warning == plans.UsageAlert(
        key="usage_warning:owner_requests",
        kind="usage_warning",
        severity="tip",
        title="Já usei 80% dos pedidos do mês",
        body="Foram 24 de 30 pedidos em novembro. A franquia renova no dia 1º; no Pro, são 300 pedidos por mês.",
        action_label="Ver planos",
        action_href="/planos",
        metric="owner_requests",
        percent=80,
        phrase="dar uma olhada no uso do mês",
    )

    quota.consume(db, wid, "owner_requests", 6, plan="free", now=NOW)
    [limit] = plans.usage_alerts(db, wid, "free", now=NOW)
    # Outra chave: um "dispensar" do aviso de 80% não esconde o de 100%.
    assert (limit.key, limit.kind, limit.severity) == ("usage_limit:owner_requests", "usage_limit", "warning")
    assert limit.title == "Os pedidos do mês acabaram"
    assert limit.body == "Usei os 30 pedidos de novembro. A franquia renova no dia 1º; no Pro, são 300 pedidos por mês."

    # O mês virou: a condição some (e o aviso se resolve sozinho no vigia).
    assert plans.usage_alerts(db, wid, "free", now=sp(2026, 12, 1, 9)) == []


def test_usage_alerts_skip_what_does_not_count_yet_or_is_outside_the_plan(db) -> None:
    pro = make_company(db, email="pro@example.com", plan="pro").workspace_id
    studio = make_company(db, email="studio@example.com", plan="studio").workspace_id
    db.commit()
    quota.consume(db, pro, "customer_replies", 400, plan="pro", now=NOW)  # atendimento ainda não conta de verdade
    assert plans.usage_alerts(db, pro, "pro", now=NOW) == []

    quota.consume(db, studio, "carousels", 16, plan="studio", now=NOW)
    [alert] = plans.usage_alerts(db, studio, "studio", now=NOW)
    assert (alert.key, alert.title) == ("usage_warning:carousels", "Já usei 80% dos carrosséis do mês")
    assert alert.body == "Foram 16 de 20 carrosséis em novembro. A franquia renova no dia 1º."
    quota.consume(db, studio, "carousels", 4, plan="studio", now=NOW)
    [alert] = plans.usage_alerts(db, studio, "studio", now=NOW)
    assert alert.body == (
        "Criei os 20 carrosséis de novembro. No dia 1º eu volto a criar; os que você já tem continuam aqui."
    )
