"""A lua do mês na API (spec "A lua do mês", §6): GET /api/usage/meter, a lua em /me, /usage, na troca de plano e nas
conversas, os 429 com X-Usage-State e o que cada rota faz no modo econômico, na pausa e no modo demonstração."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.models.account import Account
from app.models.ai_usage import AIUsage, UsageCounter, WorkspaceSpendCounter
from app.models.business_brain import AgentMessage, AgentThread
from app.models.document import Document
from app.services.business import plans, quota, spend
from app.services.voice import transcription
from app.services.voice.fake import FakeSpeechToText
from app.tests.business_support import ai_response, fake_ai, signup
from app.tests.fiscal_support import JPEG, PNG, ai_document, nfe_xml, upload
from app.tests.mira_phase1_support import sp
from app.tests.test_spend_service import assert_no_money

EMAIL = "luiz@example.com"
TURN = {"reply": "Oi!"}
SITE = {"readable": True, "summary": "Clínica", "identity": ["Clínica em Campinas"], "channels": [], "finance": []}
AUDIO = b"\x1aE\xdf\xa3 webm de mentira"
HEADER = "X-Usage-State"


def workspace_of(session_factory, email: str = EMAIL) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == email))


def set_plan(client: TestClient, plan: str) -> dict:
    response = client.post("/api/account/plan", json={"plan": plan})
    assert response.status_code == 200, response.text
    return response.json()


def fill(session_factory, plan: str, percent: int, *, category: str = "chat", email: str = EMAIL) -> None:
    """Enche a lua do mês até `percent` do que o plano inclui (gasto já assentado)."""
    micro = plans.PLAN_ALLOWANCE_MICRO_USD[plan] * percent // 100
    with session_factory() as db:
        spend.add_cost(
            db, workspace_id=workspace_of(session_factory, email), period=spend.period_for(), category=category,
            micro_usd=micro,
        )
        db.commit()


def counter(session_factory, email: str = EMAIL) -> WorkspaceSpendCounter | None:
    with session_factory() as db:
        return db.scalar(
            select(WorkspaceSpendCounter).where(
                WorkspaceSpendCounter.workspace_id == workspace_of(session_factory, email),
                WorkspaceSpendCounter.period == spend.period_for(),
            )
        )


def count(session_factory, model) -> int:
    with session_factory() as db:
        return db.scalar(select(func.count()).select_from(model))


def rail(session_factory, metric: str, email: str = EMAIL) -> int:
    with session_factory() as db:
        return quota.lifetime_used(db, workspace_of(session_factory, email), metric)


@pytest.fixture()
def ai_on(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")


@pytest.fixture()
def voice_on(monkeypatch) -> FakeSpeechToText:
    fake = FakeSpeechToText("Me lembra de pagar o freelancer na sexta", duration_seconds=4.2, confidence=0.97)
    monkeypatch.setattr(settings, "deepgram_api_key", "dg-chave-de-teste")
    monkeypatch.setattr(transcription, "make_provider", lambda: fake)
    return fake


def send_audio(client: TestClient):
    return client.post(
        "/api/voice/transcriptions", params={"seconds": "4.3"}, content=AUDIO,
        headers={"Content-Type": "audio/webm;codecs=opus"},
    )


# ---------- a rota e o objeto ----------

def test_meter_requires_login(client: TestClient) -> None:
    assert client.get("/api/usage/meter").status_code == 401


@pytest.mark.parametrize("plan", ["free", "pro", "studio"])
def test_meter_of_a_new_company_per_plan(client: TestClient, plan: str) -> None:
    signup(client)
    if plan != "free":
        set_plan(client, plan)
    found = client.get("/api/usage/meter").json()
    assert_no_money(found)
    assert (found["plan"], found["percent"], found["tiny"], found["state"]) == (plan, 0, False, "ok")
    assert found["period"] == quota.period_for() and found["resetsOn"] == plans.resets_on(found["period"]).isoformat()
    assert (found["economyReserve"], found["paused"], found["fillsAround"], found["demo"]) == (None, [], None, True)
    parts = {part["key"]: part["percent"] for part in found["parts"]}
    if plan == "free":
        assert parts == {"chat": 0, "voice": 0, "documents": None, "site": None}
        assert found["siteRead"] == {"firstIsFree": True, "inPlan": True, "percent": None}
    else:
        assert parts == {"chat": 0, "voice": 0, "documents": 0, "site": 0}
        assert found["siteRead"] == {"firstIsFree": True, "inPlan": True, "percent": 5 if plan == "pro" else 3}
    if plan == "studio":
        assert found["carousels"] == {"used": 0, "limit": 20, "premiumUsed": 0, "premiumLimit": 5}
    else:
        assert found["carousels"] is None


def test_meter_is_per_company(client: TestClient, session_factory) -> None:
    signup(client, email="a@example.com", company="A")
    set_plan(client, "pro")
    fill(session_factory, "pro", 40, email="a@example.com")
    assert client.get("/api/usage/meter").json()["percent"] == 40
    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="B")
    set_plan(client, "pro")
    assert client.get("/api/usage/meter").json()["percent"] == 0


def test_usage_endpoint_me_session_and_plan_switch_carry_the_meter(client: TestClient, session_factory) -> None:
    me = signup(client)
    assert me["meter"]["plan"] == "free" and me["meter"]["percent"] == 0
    switched = set_plan(client, "pro")
    assert switched["meter"]["plan"] == "pro"
    fill(session_factory, "pro", 90)
    usage = client.get("/api/usage").json()
    assert usage["meter"] == client.get("/api/usage/meter").json()
    assert [item["metric"] for item in usage["items"]] == list(quota.METRICS)  # o Criar ainda lê o capricho máximo
    assert usage["meters"] == ["carousels"]
    assert client.get("/api/me").json()["meter"]["state"] == "warning"
    assert client.get("/api/session").json()["me"]["meter"]["percent"] == 90
    # A troca de plano recalcula na hora: 90% do Pro é ~51% do Studio.
    studio = set_plan(client, "studio")["meter"]
    assert (studio["percent"], studio["state"]) == (51, "ok")


def test_plans_catalog_has_usage_vs_previous_and_no_money(client: TestClient) -> None:
    data = client.get("/api/plans").json()
    assert data["meters"] == ["carousels"]
    assert {plan["id"]: plan["usageVsPrevious"] for plan in data["plans"]} == {"free": None, "pro": None, "studio": 1.75}
    text_value = str(data)
    for allowance in plans.PLAN_ALLOWANCE_MICRO_USD.values():
        assert str(allowance) not in text_value
    assert "allowance" not in text_value.lower() and "micro" not in text_value.lower()


# ---------- a conversa do dono ----------

def test_chat_fills_the_meter_and_the_post_returns_it(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    signup(client)
    set_plan(client, "pro")
    fake_ai(monkeypatch, ai_response(TURN))
    created = client.post("/api/threads", json={"text": "Oi"})
    assert created.status_code == 201
    meter = created.json()["meter"]
    assert (meter["percent"], meter["tiny"], meter["state"]) == (0, True, "ok")  # 640 de US$ 3,00 internos
    assert meter == client.get("/api/usage/meter").json()
    assert counter(session_factory).counted_micro_usd == 640
    sent = client.post(f"/api/threads/{created.json()['id']}/messages", json={"text": "E agora?"})
    assert sent.status_code == 200 and sent.json()["meter"]["tiny"] is True
    assert counter(session_factory).counted_micro_usd == 1_280


def test_chat_at_hard_stop_answers_429_and_saves_nothing(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    set_plan(client, "pro")
    thread_id = client.post("/api/threads", json={"text": "Oi"}).json()["id"]  # no modo demonstração
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response(TURN))
    fill(session_factory, "pro", 115)
    threads, chat = count(session_factory, AgentThread), count(session_factory, AgentMessage)
    for response in (
        client.post("/api/threads", json={"text": "Mais uma"}),
        client.post(f"/api/threads/{thread_id}/messages", json={"text": "Mais uma"}),
    ):
        assert response.status_code == 429
        assert response.headers[HEADER] == "paused"
        assert response.json()["detail"] == spend.stop_message("pro", quota.period_for())
    assert messages.calls == []
    assert (count(session_factory, AgentThread), count(session_factory, AgentMessage)) == (threads, chat)
    assert count(session_factory, AIUsage) == 0
    assert rail(session_factory, "owner_requests") == 0  # nenhum trilho gasto


def test_free_plan_pauses_at_100(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    signup(client)
    fill(session_factory, "free", 100)
    fake_ai(monkeypatch, ai_response(TURN))
    response = client.post("/api/threads", json={"text": "Oi"})
    assert response.status_code == 429 and response.headers[HEADER] == "paused"
    assert response.json()["detail"].startswith("O uso grátis de ")
    assert client.get("/api/usage/meter").json()["paused"] == ["chat", "voice"]


def test_economy_keeps_chat_on_haiku_and_pauses_site_rereads(
    client: TestClient, session_factory, ai_on, monkeypatch
) -> None:
    signup(client)
    set_plan(client, "pro")
    wid = workspace_of(session_factory)
    with session_factory() as db:  # a leitura do cadastro já aconteceu (num mês passado)
        quota.consume(db, wid, "site_reads", plan="pro", now=sp(2025, 1, 5))
        db.commit()
    fill(session_factory, "pro", 100)
    messages = fake_ai(monkeypatch, ai_response(TURN))
    for _ in range(12):  # mais que as 10 leituras do dia: o 429 da lua nunca gasta o limite do dia
        response = client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"})
        assert response.status_code == 429 and response.headers[HEADER] == "economy"
        assert response.json()["detail"] == spend.economy_message("site_read", quota.period_for())
    assert messages.calls == [] and rail(session_factory, "site_reads") == 1
    created = client.post("/api/threads", json={"text": "Oi"})
    assert created.status_code == 201
    assert [call["model"] for call in messages.calls] == ["claude-haiku-5-5"]
    meter = created.json()["meter"]
    assert (meter["state"], meter["percent"], meter["paused"]) == ("economy", 100, ["site"])
    assert meter["economyReserve"] == 0


def test_studio_carousels_continue_in_economy_and_when_paused(
    client: TestClient, session_factory, ai_on, monkeypatch
) -> None:
    signup(client)
    set_plan(client, "studio")
    fill(session_factory, "studio", 115)
    carousel = {
        "title": "Sorriso em dia",
        "caption": "Cuide do seu sorriso. #sorriso",
        "slides": [
            {"kind": "cover", "headline": "Capa", "body": "", "bullets": [], "emoji": None},
            {"kind": "content", "headline": "Meio", "body": "", "bullets": [], "emoji": None},
            {"kind": "cta", "headline": "Fim", "body": "", "bullets": [], "emoji": None},
        ],
    }
    fake_ai(monkeypatch, ai_response(carousel))
    response = client.post("/api/carousels", json={"topic": "Sorriso", "goal": "teach", "slides": 3})
    assert response.status_code == 201, response.text
    assert counter(session_factory).creation_micro_usd > 0  # à parte da lua
    assert client.get("/api/usage/meter").json()["carousels"]["used"] == 1
    assert client.post("/api/threads", json={"text": "Oi"}).status_code == 429  # a conversa, sim, pausa


def test_assist_reply_in_economy_keeps_the_first_draft(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    signup(client)
    set_plan(client, "pro")
    fill(session_factory, "pro", 105)
    messages = fake_ai(
        monkeypatch, ai_response({"reply": "Rascunho", "confident": False}), ai_response({"reply": "Melhor", "confident": True})
    )
    response = client.post(
        "/api/assist/reply", json={"customerName": "Ana", "messages": [{"from": "customer", "text": "Vocês abrem sábado?"}]}
    )
    assert response.status_code == 200 and response.json() == {"reply": "Rascunho"}
    assert [call["model"] for call in messages.calls] == ["claude-haiku-5-5"]  # sem o segundo degrau
    assert counter(session_factory).chat_micro_usd > plans.PLAN_ALLOWANCE_MICRO_USD["pro"] * 105 // 100


def test_assist_reply_at_the_cap_answers_429(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    signup(client)
    set_plan(client, "pro")
    fill(session_factory, "pro", 115)
    messages = fake_ai(monkeypatch, ai_response({"reply": "Oi", "confident": True}))
    response = client.post(
        "/api/assist/reply", json={"customerName": "Ana", "messages": [{"from": "customer", "text": "Oi"}]}
    )
    assert response.status_code == 429 and response.headers[HEADER] == "paused"
    assert messages.calls == [] and rail(session_factory, "owner_requests") == 0


def test_documents_in_economy_skip_the_second_reading_and_xml_works_when_paused(
    client: TestClient, session_factory, ai_on, monkeypatch, tmp_path
) -> None:
    monkeypatch.setattr(settings, "files_dir", str(tmp_path / "files"))
    signup(client)
    set_plan(client, "pro")
    fill(session_factory, "pro", 100)
    wrong = ai_document(total="1300.00")  # a conferência falha: no normal, o Sonnet leria de novo
    messages = fake_ai(monkeypatch, ai_response(wrong), ai_response(wrong))
    document = upload(client, JPEG)
    assert document.status_code == 201, document.text
    assert [call["model"] for call in messages.calls] == ["claude-haiku-5-5"]
    assert document.json()["uncertain"]  # o que não conferiu fica marcado para o dono conferir

    fill(session_factory, "pro", 15)  # chegou ao teto
    before = rail(session_factory, "documents")
    paused = upload(client, PNG, name="outra.png", content_type="image/png")
    assert paused.status_code == 429 and paused.headers[HEADER] == "paused"
    assert paused.json()["detail"] == spend.stop_message("pro", quota.period_for())
    assert len(messages.calls) == 1 and rail(session_factory, "documents") == before
    xml = upload(client, nfe_xml(number=777))  # o XML é lido por código: segue mesmo com a lua cheia
    assert xml.status_code == 201
    assert count(session_factory, Document) == 2


# ---------- voz ----------

def test_voice_fills_the_meter_and_is_paused_at_the_cap(client: TestClient, session_factory, voice_on) -> None:
    signup(client)  # Grátis, modo demonstração: o áudio vai mesmo para o transcritor e conta
    assert send_audio(client).status_code == 200
    found = counter(session_factory)
    # 5 segundos cobrados × US$ 0,0056 por minuto (com as palavras da empresa) = 467 micro-dólares, para cima.
    assert (found.voice_micro_usd, found.counted_micro_usd) == (467, 467)
    meter = client.get("/api/usage/meter").json()
    assert (meter["percent"], meter["tiny"]) == (0, True)
    assert {part["key"]: part["tiny"] for part in meter["parts"]}["voice"] is True

    fill(session_factory, "free", 100)
    seconds = rail(session_factory, "voice_seconds")
    response = send_audio(client)
    assert response.status_code == 429 and response.headers[HEADER] == "paused"
    assert response.json()["detail"].startswith("O uso grátis de ")
    assert len(voice_on.calls) == 1  # o transcritor nem foi chamado
    assert rail(session_factory, "voice_seconds") == seconds


# ---------- leitura do site ----------

def test_welcome_site_read_is_free_and_the_next_counts(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    signup(client)
    set_plan(client, "pro")
    messages = fake_ai(monkeypatch, ai_response(SITE))
    assert client.get("/api/usage/meter").json()["siteRead"]["firstIsFree"] is True
    assert client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"}).status_code == 200
    first = counter(session_factory)
    cost = 120 * 4 + 40 * 20  # Opus 5.5
    assert (first.counted_micro_usd, first.site_micro_usd, first.system_micro_usd) == (0, 0, cost)
    assert client.get("/api/usage/meter").json()["siteRead"] == {"firstIsFree": False, "inPlan": True, "percent": 5}
    assert client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"}).status_code == 200
    second = counter(session_factory)
    assert (second.counted_micro_usd, second.site_micro_usd) == (cost, cost)
    assert len(messages.calls) == 2


def test_free_rereading_the_site_is_pro_only(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    signup(client)
    messages = fake_ai(monkeypatch, ai_response(SITE))
    assert client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"}).status_code == 200
    assert counter(session_factory).counted_micro_usd == 0  # a do cadastro é por nossa conta
    response = client.post("/api/brain/site", json={"url": "https://www.sorriso.com.br"})
    assert (response.status_code, response.json()["detail"]) == (402, plans.SITE_REREAD_PRO_ONLY)
    assert len(messages.calls) == 1
    assert client.get("/api/usage/meter").json()["siteRead"] == {"firstIsFree": False, "inPlan": False, "percent": None}


# ---------- a primeira leitura só é gasta quando dá certo; a que falha tem teto por dia ----------

UNREADABLE = {"readable": False, "summary": "Não consegui abrir esse endereço.", "identity": [], "channels": [], "finance": []}
URL = "https://www.sorriso.com.br"


def read_site(client: TestClient, url: str = URL):
    return client.post("/api/brain/site", json={"url": url})


def site_read(client: TestClient) -> dict:
    return client.get("/api/usage/meter").json()["siteRead"]


def outcomes(session_factory) -> list[str]:
    with session_factory() as db:
        return list(db.scalars(select(AIUsage.outcome).order_by(AIUsage.id)))


def test_a_free_first_site_read_that_fails_can_be_tried_again(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    """Grátis: o endereço errado (ou o site fora do ar, ou uma resposta que não serviu) não gasta a leitura grátis.
    Antes, a segunda tentativa respondia 402 "Ler o site de novo faz parte do plano Pro", para sempre."""
    signup(client)
    messages = fake_ai(monkeypatch, ai_response(UNREADABLE), ai_response("não é json"), ai_response(SITE))
    first = read_site(client, "https://www.sorrizo.com.br")  # o dono errou o endereço
    assert (first.status_code, first.json()["detail"]) == (502, UNREADABLE["summary"])
    assert site_read(client) == {"firstIsFree": True, "inPlan": True, "percent": None}  # a tela continua oferecendo
    assert rail(session_factory, "site_reads") == 0
    second = read_site(client)  # agora o endereço certo, mas a resposta veio quebrada
    assert second.status_code == 502
    assert site_read(client) == {"firstIsFree": True, "inPlan": True, "percent": None}
    third = read_site(client)
    assert third.status_code == 200, third.text  # funcionou: esta, sim, é a leitura grátis
    assert rail(session_factory, "site_reads") == 1
    assert site_read(client) == {"firstIsFree": False, "inPlan": False, "percent": None}
    fourth = read_site(client)  # depois de uma leitura que deu certo, reler é do Pro
    assert (fourth.status_code, fourth.json()["detail"]) == (402, plans.SITE_REREAD_PRO_ONLY)
    assert len(messages.calls) == 3 and outcomes(session_factory) == ["unreadable", "invalid", "ok"]
    # O custo das duas tentativas (640 cada, Sonnet) coube na cortesia do Grátis; a que deu certo é por nossa conta.
    found = counter(session_factory)
    assert (found.counted_micro_usd, found.courtesy_micro_usd, found.system_micro_usd) == (0, 1_280, 1_920)
    assert client.get("/api/usage/meter").json()["percent"] == 0


def test_the_cost_of_a_failed_first_read_follows_the_courtesy(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    """A tentativa que falha não é a leitura grátis: o custo dela segue a regra de toda chamada que falha. No Grátis
    a cortesia é pequena (5% do mês): uma leitura cara que falha já aparece na lua, na parte "Leitura do site"."""
    signup(client)
    expensive = ai_response(UNREADABLE)
    expensive.usage.input_tokens, expensive.usage.output_tokens = 6_000, 300  # 15.000 no Sonnet 5.5
    fake_ai(monkeypatch, expensive, ai_response(SITE))
    assert read_site(client).status_code == 502
    found = counter(session_factory)
    assert (found.courtesy_micro_usd, found.site_micro_usd, found.counted_micro_usd) == (2_500, 12_500, 12_500)
    meter = client.get("/api/usage/meter").json()
    assert (meter["percent"], meter["state"]) == (25, "ok")
    assert {part["key"]: part["percent"] for part in meter["parts"]}["site"] == 25
    assert meter["siteRead"]["firstIsFree"] is True
    assert read_site(client).status_code == 200  # e a leitura que dá certo continua de graça
    found = counter(session_factory)
    assert (found.counted_micro_usd, found.system_micro_usd) == (12_500, 2_500 + 640)


def test_three_failed_site_reads_in_a_day_wait_until_tomorrow(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    from app.api.business import SITE_READ_FAILED_LIMIT, SITE_READ_FAILURES_PER_DAY
    from app.core import rate_limit

    signup(client)
    messages = fake_ai(monkeypatch, ai_response(UNREADABLE))
    for _ in range(SITE_READ_FAILURES_PER_DAY):
        assert read_site(client).status_code == 502
    blocked = read_site(client)
    assert (blocked.status_code, blocked.json()["detail"]) == (429, SITE_READ_FAILED_LIMIT)
    assert SITE_READ_FAILED_LIMIT == (
        "Já tentei ler o site 3 vezes nas últimas 24 horas e não consegui. Confira se o endereço está certo e tente "
        "de novo amanhã."
    )
    assert HEADER not in blocked.headers  # não é a lua: é o teto de tentativas do dia
    assert len(messages.calls) == 3 and count(session_factory, AIUsage) == 3  # a quarta nem chamou a IA
    assert rail(session_factory, "site_reads") == 0 and site_read(client)["firstIsFree"] is True
    for _ in range(10):  # barrada, a tentativa também não gasta nenhuma das 10 leituras do dia
        assert read_site(client).status_code == 429
    # 24 horas depois (o relógio do limitador), a leitura volta, e dando certo é a leitura grátis.
    later = rate_limit._clock() + 86_401
    monkeypatch.setattr(rate_limit, "_clock", lambda: later)
    fake_ai(monkeypatch, ai_response(SITE))
    assert read_site(client).status_code == 200
    assert site_read(client)["firstIsFree"] is False


def test_only_tries_that_cost_count_as_failed_site_reads(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    """Serviço fora ou lua pausada não são "confira o endereço": a IA nem leu. E a leitura que dá certo não conta."""
    import anthropic

    from app.tests.business_support import api_error, connection_error

    signup(client)
    set_plan(client, "pro")
    fake_ai(monkeypatch, api_error(anthropic.InternalServerError, 529), connection_error())
    for _ in range(5):
        assert read_site(client).status_code == 502  # nada rodou: nem a leitura do mês nem a tentativa contam
    messages = fake_ai(monkeypatch, ai_response(UNREADABLE), ai_response(SITE), ai_response(UNREADABLE))
    assert read_site(client).status_code == 502  # 1ª falha
    assert read_site(client).status_code == 200  # deu certo (a leitura grátis)
    assert read_site(client).status_code == 502  # 2ª falha (uma releitura)
    assert read_site(client).status_code == 502  # 3ª falha
    blocked = read_site(client)
    assert blocked.status_code == 429 and "Confira se o endereço está certo" in blocked.json()["detail"]
    assert len(messages.calls) == 4


@pytest.mark.parametrize("plan", ["pro", "studio"])
def test_paid_plans_keep_the_site_read_rules(client: TestClient, session_factory, ai_on, monkeypatch, plan: str) -> None:
    """Pro e Studio: a primeira leitura que dá certo é por nossa conta, reler conta na lua e gasta a leitura do mês, e
    a releitura que falha continua gastando a leitura do mês (como antes). Só a primeira que falha não gasta nada."""
    signup(client)
    set_plan(client, plan)
    percent = 5 if plan == "pro" else 3
    cost = 120 * 4 + 40 * 20  # Opus 5.5
    messages = fake_ai(
        monkeypatch, ai_response(UNREADABLE), ai_response(SITE), ai_response(SITE), ai_response(UNREADABLE)
    )
    assert read_site(client).status_code == 502  # a primeira falhou: continua sendo a primeira
    assert site_read(client) == {"firstIsFree": True, "inPlan": True, "percent": percent}
    assert rail(session_factory, "site_reads") == 0
    assert read_site(client).status_code == 200  # a primeira que deu certo: por nossa conta
    found = counter(session_factory)
    assert (found.counted_micro_usd, found.site_micro_usd, found.courtesy_micro_usd) == (0, 0, cost)
    assert site_read(client) == {"firstIsFree": False, "inPlan": True, "percent": percent}
    assert read_site(client).status_code == 200  # reler: conta na lua e gasta a leitura do mês
    found = counter(session_factory)
    assert (found.counted_micro_usd, found.site_micro_usd) == (cost, cost)
    assert rail(session_factory, "site_reads") == 2
    assert read_site(client).status_code == 502  # a releitura que falha gasta a leitura do mês, como sempre
    assert rail(session_factory, "site_reads") == 3
    found = counter(session_factory)
    assert (found.counted_micro_usd, found.site_micro_usd, found.courtesy_micro_usd) == (cost, cost, 2 * cost)
    assert [call["model"] for call in messages.calls] == ["claude-opus-5-5"] * 4
    assert outcomes(session_factory) == ["unreadable", "ok", "ok", "unreadable"]


def test_a_failed_first_read_through_a_proposal_can_be_approved_again(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)  # Grátis
    url, thread_id = _site_proposal(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response(UNREADABLE), ai_response(SITE))
    failed = client.post(url, json={"decision": "accept"})
    assert (failed.status_code, failed.json()["detail"]) == (502, UNREADABLE["summary"])
    thread = client.get(f"/api/threads/{thread_id}").json()
    assert thread["messages"][-1]["proposal"]["status"] == "pending"  # não leu: a proposta volta a esperar
    assert rail(session_factory, "site_reads") == 0 and site_read(client)["firstIsFree"] is True
    accepted = client.post(url, json={"decision": "accept"})
    assert accepted.status_code == 200, accepted.text  # antes: 402 "faz parte do plano Pro"
    assert rail(session_factory, "site_reads") == 1 and len(messages.calls) == 2
    assert site_read(client) == {"firstIsFree": False, "inPlan": False, "percent": None}


# ---------- a conversa que falha: de graça só até a cortesia do mês ----------

def test_cut_off_chats_fill_the_moon_after_the_courtesy(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    """Grátis: a resposta cortada no teto de tokens da rota (4.000 tokens no Haiku: 2.080) cabe uma vez na cortesia de
    5% do mês (2.500). A segunda já aparece na lua, e daí em diante cada uma conta inteira, até a pausa. O dono
    nunca vê nada sobre a cortesia."""
    signup(client)
    cut = ai_response(TURN, stop_reason="max_tokens")
    cut.usage.input_tokens, cut.usage.output_tokens = 800, 4_000
    fake_ai(monkeypatch, cut)
    created = client.post("/api/threads", json={"text": "Oi"})
    assert created.status_code == 201
    assert created.json()["messages"][-1]["text"] == "Me perdi na resposta. Pode repetir o pedido?"
    meter = created.json()["meter"]
    assert_no_money(meter)
    assert (meter["percent"], meter["tiny"], meter["state"]) == (0, False, "ok")  # dentro da cortesia: nada conta
    thread_id = created.json()["id"]
    sent = client.post(f"/api/threads/{thread_id}/messages", json={"text": "De novo"})
    found = counter(session_factory)
    assert (found.courtesy_micro_usd, found.counted_micro_usd, found.chat_micro_usd) == (2_500, 1_660, 1_660)
    assert sent.json()["meter"]["percent"] == 3  # só o que passou da cortesia
    statuses = []
    for _ in range(40):
        response = client.post(f"/api/threads/{thread_id}/messages", json={"text": "De novo"})
        statuses.append(response.status_code)
        if response.status_code == 429:
            assert response.headers[HEADER] == "paused"
            break
    assert statuses[-1] == 429 and len(statuses) == 25  # 24 respostas cortadas a mais enchem o mês grátis
    found = counter(session_factory)
    assert found.courtesy_micro_usd == 2_500  # nunca mais que a cortesia fica sem contar
    assert found.counted_micro_usd == 26 * 2_080 - 2_500
    assert "cortesia" not in str(client.get("/api/usage").json()).lower()


# ---------- Início e modo demonstração ----------

def test_watch_brief_uses_the_template_when_paused(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    signup(client)
    set_plan(client, "pro")
    fill(session_factory, "pro", 115)
    messages = fake_ai(monkeypatch, ai_response({"brief": "Resumo escrito pela IA"}))
    overview = client.get("/api/notices").json()
    assert messages.calls == []  # na pausa, o resumo sai do texto modelo, sem IA
    assert overview["brief"] != "Resumo escrito pela IA"
    keys = {notice["kind"]: notice for notice in overview["notices"]}
    assert keys["usage_limit"]["title"].startswith("Pausei as respostas até 1º de ")


def test_home_shows_the_80_percent_notice(client: TestClient, session_factory) -> None:
    signup(client)
    set_plan(client, "pro")
    fill(session_factory, "pro", 82)
    notices = client.get("/api/notices").json()["notices"]
    [warning] = [notice for notice in notices if notice["kind"] == "usage_warning"]
    assert warning["title"] == "Já usamos 80% do mês"
    assert (warning["actionLabel"], warning["actionHref"]) == ("Ver planos", "/planos")


def test_demo_only_voice_counts_and_chat_is_never_paused(client: TestClient, session_factory, voice_on) -> None:
    signup(client)  # sem a chave da IA
    fill(session_factory, "free", 100)
    created = client.post("/api/threads", json={"text": "Oi"})
    assert created.status_code == 201  # a conversa da demonstração nunca é pausada pela lua
    meter = created.json()["meter"]
    assert (meter["demo"], meter["state"]) == (True, "paused")
    assert counter(session_factory).counted_micro_usd == plans.PLAN_ALLOWANCE_MICRO_USD["free"]  # a conversa não contou
    response = send_audio(client)
    assert response.status_code == 429 and response.headers[HEADER] == "paused"  # o microfone, sim


def test_enforcement_off_shows_the_meter_and_never_pauses(
    client: TestClient, session_factory, ai_on, monkeypatch
) -> None:
    signup(client)
    set_plan(client, "pro")
    fill(session_factory, "pro", 120)
    monkeypatch.setattr(settings, "usage_meter_enforced", False)
    messages = fake_ai(monkeypatch, ai_response(TURN))
    created = client.post("/api/threads", json={"text": "Oi"})
    assert created.status_code == 201
    assert messages.calls[0]["model"] == "claude-sonnet-5-5"
    meter = created.json()["meter"]
    # Nada pausa com o interruptor desligado, então a tela nunca diz "mês cheio": no máximo "warning" e 99%.
    assert (meter["percent"], meter["state"], meter["paused"], meter["economyReserve"]) == (99, "warning", [], None)
    assert meter == client.get("/api/usage/meter").json() == client.get("/api/me").json()["meter"]
    assert sum(part["percent"] for part in meter["parts"]) == 99
    [notice] = [n for n in client.get("/api/notices").json()["notices"] if n["kind"].startswith("usage_")]
    assert notice["kind"] == "usage_warning"  # e o aviso do Início continua sendo o de 80%
    assert counter(session_factory).counted_micro_usd > plans.PLAN_ALLOWANCE_MICRO_USD["pro"] * 120 // 100  # medindo


def _site_proposal(client: TestClient, url: str = "sorriso.com.br") -> tuple[str, str]:
    """Uma proposta de ler o site (feita no modo demonstração); devolve (endereço da decisão, id da conversa)."""
    thread = client.post("/api/threads", json={"text": f"Leia {url}"}).json()
    message = thread["messages"][-1]
    assert message["proposal"]["kind"] == "brain"
    return f"/api/threads/{thread['id']}/messages/{message['id']}/decision", thread["id"]


def test_approving_a_site_proposal_follows_the_moon(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    set_plan(client, "pro")
    url, thread_id = _site_proposal(client)
    with session_factory() as db:  # a leitura do cadastro já aconteceu: esta é uma releitura
        quota.consume(db, workspace_of(session_factory), "site_reads", plan="pro", now=sp(2025, 1, 5))
        db.commit()
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response(SITE))
    fill(session_factory, "pro", 100)
    blocked = client.post(url, json={"decision": "accept"})
    assert blocked.status_code == 429 and blocked.headers[HEADER] == "economy"
    assert messages.calls == [] and rail(session_factory, "site_reads") == 1
    thread = client.get(f"/api/threads/{thread_id}").json()
    assert thread["messages"][-1]["proposal"]["status"] == "pending"  # continua esperando o dia 1º

    set_plan(client, "free")  # no Grátis, reler o site é do Pro
    refused = client.post(url, json={"decision": "accept"})
    assert (refused.status_code, refused.json()["detail"]) == (402, plans.SITE_REREAD_PRO_ONLY)


# ---------- as bordas: logo abaixo do teto e chamadas ao mesmo tempo ----------

def _spend(session_factory, micro: int, *, category: str = "chat", email: str = EMAIL) -> None:
    with session_factory() as db:
        spend.add_cost(
            db, workspace_id=workspace_of(session_factory, email), period=spend.period_for(), category=category,
            micro_usd=micro,
        )
        db.commit()


def test_chat_keeps_answering_in_economy_until_the_cap_then_429(client: TestClient, session_factory, ai_on, monkeypatch) -> None:
    """Logo abaixo do teto (a reserva de uma resposta no Haiku já não cabe inteira) a lua ainda diz "modo econômico":
    a conversa tem de ser respondida, e não receber "o uso de novembro acabou" como resposta salva. No teto, 429 com
    X-Usage-State: paused e nada salvo."""
    signup(client)
    set_plan(client, "pro")
    cap = plans.PLAN_ALLOWANCE_MICRO_USD["pro"] * 115 // 100
    _spend(session_factory, cap - 1_000)  # 114,97%: faltam 1.000 micro-dólares; a reserva do Haiku é 5.200
    messages = fake_ai(monkeypatch, ai_response(TURN), ai_response(TURN))
    created = client.post("/api/threads", json={"text": "Oi"})
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["messages"][-1]["text"] == "Oi!"  # a resposta de verdade, não a frase da pausa
    assert [call["model"] for call in messages.calls] == ["claude-haiku-5-5"]
    assert (body["meter"]["state"], body["meter"]["economyReserve"]) == ("economy", 99)
    assert counter(session_factory).reserved_micro_usd == 0
    assert rail(session_factory, "owner_requests") == 1

    _spend(session_factory, 1_000)  # agora o gasto assentado chegou ao teto
    chat = count(session_factory, AgentMessage)
    paused = client.post(f"/api/threads/{body['id']}/messages", json={"text": "E agora?"})
    assert paused.status_code == 429 and paused.headers[HEADER] == "paused"
    assert paused.json()["detail"] == spend.stop_message("pro", quota.period_for())
    assert len(messages.calls) == 1 and count(session_factory, AgentMessage) == chat
    assert rail(session_factory, "owner_requests") == 1
    assert client.get("/api/usage/meter").json()["state"] == "paused"


def test_a_call_in_flight_never_makes_the_next_one_say_the_month_is_over(
    client: TestClient, session_factory, ai_on, monkeypatch
) -> None:
    """Grátis em 96%, com outra chamada da empresa em curso (a reserva dela passa da linha): o pedido seguinte recebe
    "tenta de novo em alguns segundos", nunca "o uso grátis acabou" (a lua continua em 96%), e o trilho volta."""
    signup(client)
    free = plans.PLAN_ALLOWANCE_MICRO_USD["free"]
    _spend(session_factory, free * 96 // 100)
    bind = session_factory.kw["bind"]
    wid = workspace_of(session_factory)
    in_flight = spend.admit(bind, workspace_id=wid, plan="free", task="owner_chat", normal_hold=5_200, prefer="normal")
    messages = fake_ai(monkeypatch, ai_response(TURN))
    created = client.post("/api/threads", json={"text": "Oi"})
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["messages"][-1]["text"] == "Estou recebendo muitos pedidos agora. Tenta de novo em alguns segundos?"
    assert "acabou" not in body["messages"][-1]["text"]
    assert messages.calls == [] and count(session_factory, AIUsage) == 0
    assert rail(session_factory, "owner_requests") == 0  # a IA nem trabalhou: o pedido voltou para o trilho
    assert (body["meter"]["state"], body["meter"]["percent"]) == ("warning", 96)
    assistant = client.post(
        "/api/assist/reply", json={"customerName": "Ana", "messages": [{"from": "customer", "text": "Oi"}]}
    )
    assert assistant.status_code == 502 and HEADER not in assistant.headers  # ocupado, não pausado
    assert rail(session_factory, "owner_requests") == 0

    spend.release(bind, in_flight)  # a outra chamada acabou: o próximo pedido entra
    sent = client.post(f"/api/threads/{body['id']}/messages", json={"text": "E agora?"})
    assert sent.status_code == 200 and sent.json()["messages"][-1]["text"] == "Oi!"
    assert len(messages.calls) == 1
