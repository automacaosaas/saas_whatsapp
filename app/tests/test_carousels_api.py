from datetime import datetime

import anthropic
import pytest
from fastapi.testclient import TestClient

from sqlalchemy import select

from app.api import limits
from app.api.carousels import DAILY_LIMIT
from app.core import rate_limit
from app.core.config import settings
from app.models.account import Account
from app.models.agent_activity import AgentActivity
from app.models.ai_usage import AIUsage
from app.schemas.business import CarouselDraft, Slide
from app.services.business import quota
from app.services.business.carousel_writer import CAROUSEL_SCHEMA, CREATIVE_SYSTEM, PROMPT, normalize
from app.services.business.ai_router import SLOW, AIInvalidOutput
from app.tests.business_support import (
    add_facts,
    ai_response,
    api_error,
    connection_error,
    fake_ai,
    signup,
    timeout_error,
)

URL = "/api/carousels"
TOPIC = "5 dicas para cuidar do sorriso"


def studio(client: TestClient, email: str = "luiz@example.com", company: str = "Clínica Sorriso") -> None:
    signup(client, email=email, company=company)
    assert client.post("/api/account/plan", json={"plan": "studio"}).status_code == 200


def create(client: TestClient, **overrides) -> dict:
    response = client.post(URL, json={"topic": TOPIC, "goal": "teach", **overrides})
    assert response.status_code == 201, response.text
    return response.json()


def used(session_factory, metric: str, email: str = "luiz@example.com") -> int:
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == email))
        return next(item["used"] for item in quota.usage(db, workspace_id, "studio") if item["metric"] == metric)


def slide(kind: str, headline: str, **extra) -> dict:
    return {"kind": kind, "headline": headline, "body": extra.get("body", ""), "bullets": extra.get("bullets", []),
            "emoji": extra.get("emoji")}


def test_requires_login(client: TestClient) -> None:
    assert client.get(URL).status_code == 401
    assert client.post(URL, json={"topic": TOPIC, "goal": "sell"}).status_code == 401
    assert client.get(f"{URL}/qualquer").status_code == 401


@pytest.mark.parametrize("plan", ["free", "pro"])
def test_generation_requires_studio(client: TestClient, plan: str) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": plan})
    response = client.post(URL, json={"topic": TOPIC, "goal": "sell"})
    assert response.status_code == 402
    assert response.json()["detail"] == "Carrosséis fazem parte do plano Studio."
    assert client.get(URL).json() == {"carousels": []}


def test_studio_demo_generation(client: TestClient) -> None:
    studio(client)
    carousel = create(client, slides=6, style="night")

    assert set(carousel) == {"id", "title", "topic", "goal", "style", "caption", "slides", "createdAt", "updatedAt"}
    assert carousel["title"] == f"Exemplo: {TOPIC}"
    assert (carousel["topic"], carousel["goal"], carousel["style"]) == (TOPIC, "teach", "night")
    slides = carousel["slides"]
    assert len(slides) == 6
    assert slides[0]["kind"] == "cover" and slides[0]["headline"] == TOPIC
    assert slides[-1]["kind"] == "cta"
    assert all(set(s) == {"kind", "headline", "body", "bullets", "emoji"} for s in slides)
    assert all(Slide.model_validate(s) for s in slides)
    hashtags = [word for word in carousel["caption"].split() if word.startswith("#")]
    assert 3 <= len(hashtags) <= 6
    assert "#clinicasorriso" in hashtags
    assert datetime.fromisoformat(carousel["createdAt"]).tzinfo is not None

    assert client.get(URL).json() == {
        "carousels": [
            {"id": carousel["id"], "title": carousel["title"], "style": "night", "slideCount": 6,
             "createdAt": carousel["createdAt"]}
        ]
    }
    assert client.get(f"{URL}/{carousel['id']}").json() == carousel


def test_demo_defaults_and_goals(client: TestClient) -> None:
    studio(client)
    default = create(client)
    assert (len(default["slides"]), default["style"]) == (7, "mira")
    for goal, cta in (("sell", "Chama a gente"), ("engage", "Comenta aqui")):
        assert create(client, goal=goal, slides=3)["slides"][-1]["headline"] == cta


def test_demo_uses_only_real_brain_facts(client: TestClient, session_factory) -> None:
    studio(client)
    add_facts(session_factory, "luiz@example.com", "identity", "Clínica odontológica em Campinas", "Atende de seg a sex")
    add_facts(session_factory, "luiz@example.com", "customers", "Carlos deve duas mensalidades")
    slides = create(client, slides=5)["slides"]
    about = slides[-2]
    assert about["kind"] == "list" and about["headline"] == "Quem somos"
    assert about["bullets"] == ["Clínica odontológica em Campinas", "Atende de seg a sex"]  # sem "Nome:" nem clientes
    assert "Carlos" not in str(slides)


@pytest.mark.parametrize(
    "payload",
    [
        {"topic": "ab", "goal": "sell"},
        {"topic": "   abc   x" * 40, "goal": "sell"},
        {"topic": TOPIC, "goal": "vender"},
        {"topic": TOPIC, "goal": "sell", "slides": 2},
        {"topic": TOPIC, "goal": "sell", "slides": 11},
        {"topic": TOPIC, "goal": "sell", "style": "neon"},
        {"goal": "sell"},
    ],
)
def test_create_validation(client: TestClient, payload: dict) -> None:
    studio(client)
    assert client.post(URL, json=payload).status_code == 422


def ai_carousel(slides: list[dict]) -> dict:
    return {"title": "Sorriso em dia", "caption": "Cuide do seu sorriso. #sorriso #saude #dentista", "slides": slides}


def test_ai_generation_uses_opus_with_the_public_snapshot_and_normalizes(
    client: TestClient, session_factory, monkeypatch
) -> None:
    studio(client)
    add_facts(session_factory, "luiz@example.com", "identity", "Tom de voz: leve e acolhedor")
    add_facts(session_factory, "luiz@example.com", "customers", "Carlos deve duas mensalidades")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    generated = [
        slide("content", "Seu sorriso merece cuidado", emoji="😁"),
        slide("content", "Escove 3 vezes ao dia"),
        slide("cover", "Fio dental todo dia"),
        slide("list", "Na escova", bullets=["Macia", "Troque a cada 3 meses"]),
        slide("quote", "Sorrir faz bem"),
        slide("content", "Visite o dentista"),
        slide("content", "Beba água"),
        slide("content", "Evite açúcar"),
        slide("content", "Agende sua avaliação", body="Chama a gente no direct."),
    ]
    messages = fake_ai(monkeypatch, ai_response(ai_carousel(generated)))

    carousel = create(client, slides=5, goal="sell")
    assert carousel["title"] == "Sorriso em dia"
    kinds = [s["kind"] for s in carousel["slides"]]
    assert kinds == ["cover", "content", "content", "list", "cta"]
    assert carousel["slides"][0]["headline"] == "Seu sorriso merece cuidado"
    assert carousel["slides"][-1]["headline"] == "Agende sua avaliação"  # a chamada final do modelo fica

    call = messages.calls[0]
    # Decisão 3: o carrossel comum sai do Opus 5.5 (o Fable 5.1 fica para o capricho máximo).
    assert call["model"] == settings.ai_model_deep == "claude-opus-5-5"
    assert call["max_tokens"] == 16000
    assert call["output_config"] == {"effort": "medium", "format": {"type": "json_schema", "schema": CAROUSEL_SCHEMA}}
    assert call["betas"] == ["server-side-fallback-2026-07-01"] and call["fallbacks"] == "default"
    assert call["system"][0]["text"] == CREATIVE_SYSTEM
    snapshot = call["system"][1]
    assert "cache_control" not in snapshot  # carrossel é raro: gravar a foto no cache custaria mais
    assert "Tom de voz: leve e acolhedor" in snapshot["text"] and "Empresa: Clínica Sorriso" in snapshot["text"]
    assert "Carlos" not in snapshot["text"]
    assert call["messages"] == [
        {"role": "user", "content": f"Tema: {TOPIC}\nObjetivo: vender\nNúmero de lâminas: 5"}
    ]
    assert used(session_factory, "carousels") == 1 and used(session_factory, "carousels_premium") == 0
    with session_factory() as db:
        [row] = db.scalars(select(AIUsage)).all()
        assert (row.task, row.model_requested, row.prompt_version) == ("carousel", "claude-opus-5-5", PROMPT.ref)
        activity = db.scalars(select(AgentActivity.summary).where(AgentActivity.action == "carousel_created")).all()
        assert activity == ["Criei o carrossel “Sorriso em dia”."]


def test_creative_prompt_sets_the_carousel_rules() -> None:
    for rule in ("até 8 palavras", "headline com até 60 caracteres", "body com até 220 caracteres", "kind \"cta\"",
                 "No máximo um emoji por lâmina", "3 a 6 hashtags", "nada de preços, promoções"):
        assert rule in CREATIVE_SYSTEM


def three_slides() -> dict:
    return ai_carousel([slide("cover", "Capa"), slide("content", "Meio"), slide("cta", "Fim")])


def test_premium_uses_fable_and_counts_in_both_franchises(client: TestClient, session_factory, monkeypatch) -> None:
    studio(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response(three_slides()))
    create(client, slides=3, premium=True)
    assert messages.calls[0]["model"] == settings.ai_model_creative == "claude-fable-5-1"
    assert used(session_factory, "carousels") == 1 and used(session_factory, "carousels_premium") == 1
    with session_factory() as db:
        assert db.scalars(select(AIUsage.task)).all() == ["carousel_premium"]
        activity = db.scalars(select(AgentActivity.summary).where(AgentActivity.action == "carousel_created")).all()
        assert activity == ["Criei o carrossel “Sorriso em dia” no capricho máximo."]


def test_premium_falls_back_to_opus_when_fable_is_rejected(client: TestClient, session_factory, monkeypatch) -> None:
    studio(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, api_error(anthropic.BadRequestError, 400), ai_response(three_slides()))
    assert len(create(client, slides=3, premium=True)["slides"]) == 3
    assert [c["model"] for c in messages.calls] == ["claude-fable-5-1", "claude-opus-5-5"]
    # Saiu do modelo comum: conta como carrossel comum, o capricho volta e o Histórico não promete o que não houve.
    assert used(session_factory, "carousels") == 1 and used(session_factory, "carousels_premium") == 0
    with session_factory() as db:
        activity = db.scalars(select(AgentActivity.summary).where(AgentActivity.action == "carousel_created")).all()
    assert activity == ["Criei o carrossel “Sorriso em dia”."]


def test_a_regular_carousel_rejected_by_opus_is_not_retried(client: TestClient, monkeypatch) -> None:
    studio(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, api_error(anthropic.BadRequestError, 400))
    assert client.post(URL, json={"topic": TOPIC, "goal": "teach", "slides": 3}).status_code == 502
    assert [c["model"] for c in messages.calls] == ["claude-opus-5-5"]


def test_only_five_premium_carousels_per_month(client: TestClient, session_factory, monkeypatch) -> None:
    studio(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, ai_response(three_slides()))
    for _ in range(5):
        create(client, slides=3, premium=True)
    blocked = client.post(URL, json={"topic": TOPIC, "goal": "teach", "slides": 3, "premium": True})
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == (
        "Já usei os 5 carrosséis em capricho máximo deste mês. Dá para criar no capricho normal, e o máximo volta no "
        "dia 1º."
    )
    # O pedido barrado não gastou nada; o capricho normal continua.
    assert used(session_factory, "carousels") == 5 and used(session_factory, "carousels_premium") == 5
    create(client, slides=3)
    assert used(session_factory, "carousels") == 6


def test_twenty_carousels_per_month_in_the_studio(client: TestClient, session_factory, monkeypatch) -> None:
    studio(client)
    with session_factory() as db:
        account_id, workspace_id = db.execute(
            select(Account.id, Account.workspace_id).where(Account.email == "luiz@example.com")
        ).one()
        assert quota.consume(db, workspace_id, "carousels", 20, plan="studio").allowed
        db.commit()
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response(three_slides()))
    blocked = client.post(URL, json={"topic": TOPIC, "goal": "teach", "slides": 3})
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == (
        "Já criei os 20 carrosséis deste mês. A franquia renova no dia 1º, e os que você já tem continuam aqui para "
        "ver e editar."
    )
    assert messages.calls == []
    # Barrado pela franquia do mês, o pedido não gastou o limite do dia: ele continua vazio.
    assert rate_limit.hit(limits.account_key(limits.CAROUSEL, account_id), 1, 86400)


@pytest.mark.parametrize("plan", ["free", "pro"])
def test_premium_requires_the_studio_too(client: TestClient, plan: str) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": plan})
    response = client.post(URL, json={"topic": TOPIC, "goal": "sell", "premium": True})
    assert response.status_code == 402
    assert response.json()["detail"] == "Carrosséis fazem parte do plano Studio."


def test_demo_mode_spends_nothing_and_premium_still_makes_an_example(client: TestClient, session_factory) -> None:
    studio(client)
    carousel = create(client, slides=3, premium=True)
    assert carousel["title"] == f"Exemplo: {TOPIC}"
    assert used(session_factory, "carousels") == 0 and used(session_factory, "carousels_premium") == 0


@pytest.mark.parametrize(
    "generated",
    [
        [slide("cover", "Capa"), slide("cta", "Fim")],
        [slide("cover", "x" * 121), slide("content", "Meio"), slide("cta", "Fim")],
        [slide("cover", "Capa", bullets=["a"] * 7), slide("content", "Meio"), slide("cta", "Fim")],
    ],
)
def test_bad_ai_carousels_answer_502_and_store_nothing(client: TestClient, monkeypatch, generated) -> None:
    studio(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, ai_response(ai_carousel(generated)))
    response = client.post(URL, json={"topic": TOPIC, "goal": "teach", "slides": 5})
    assert response.status_code == 502
    assert client.get(URL).json() == {"carousels": []}


def test_normalize_keeps_shorter_carousels_and_fixes_kinds() -> None:
    draft = CarouselDraft(
        title="T",
        caption="C",
        slides=[Slide(kind="quote", headline="A"), Slide(kind="cta", headline="B"), Slide(kind="list", headline="C"),
                Slide(kind="content", headline="D")],
    )
    fixed = normalize(draft, 7)
    assert [s.kind for s in fixed.slides] == ["cover", "content", "list", "cta"]
    with pytest.raises(AIInvalidOutput):
        normalize(draft.model_copy(update={"slides": draft.slides[:2]}), 7)


def test_patch_updates_fields_and_validates_slides(client: TestClient) -> None:
    studio(client)
    carousel = create(client, slides=4)
    url = f"{URL}/{carousel['id']}"

    updated = client.patch(url, json={"title": "  Sorriso em dia  ", "caption": "Nova legenda #a #b #c", "style": "light"})
    assert updated.status_code == 200
    body = updated.json()
    assert (body["title"], body["caption"], body["style"]) == ("Sorriso em dia", "Nova legenda #a #b #c", "light")
    assert body["slides"] == carousel["slides"] and body["topic"] == TOPIC
    assert body["updatedAt"] >= carousel["updatedAt"] and body["createdAt"] == carousel["createdAt"]

    single = client.patch(url, json={"slides": [{"kind": "cover", "headline": "Só uma"}]}).json()
    assert single["slides"] == [{"kind": "cover", "headline": "Só uma", "body": "", "bullets": [], "emoji": None}]
    assert client.get(URL).json()["carousels"][0]["slideCount"] == 1

    unchanged = client.patch(url, json={}).json()
    assert unchanged == single


@pytest.mark.parametrize(
    "payload",
    [
        {"slides": []},
        {"slides": [slide("cover", "x")] * 11},
        {"slides": [slide("cover", "x" * 121)]},
        {"slides": [slide("cover", "   ")]},
        {"slides": [slide("cover", "x", body="y" * 401)]},
        {"slides": [slide("list", "x", bullets=["a"] * 7)]},
        {"slides": [slide("list", "x", bullets=["a" * 121])]},
        {"slides": [slide("cover", "x", emoji="123456789")]},
        {"slides": [slide("intro", "x")]},
        {"style": "neon"},
        {"title": ""},
        {"title": "t" * 201},
        {"caption": "c" * 2201},
    ],
)
def test_patch_rejects_invalid_shapes(client: TestClient, payload: dict) -> None:
    studio(client)
    carousel = create(client, slides=3)
    url = f"{URL}/{carousel['id']}"
    assert client.patch(url, json=payload).status_code == 422
    assert client.get(url).json() == carousel


def test_delete(client: TestClient) -> None:
    studio(client)
    carousel = create(client, slides=3)
    url = f"{URL}/{carousel['id']}"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert client.patch(url, json={"title": "x"}).status_code == 404
    assert client.delete(url).status_code == 404
    assert client.get(URL).json() == {"carousels": []}


def test_carousels_are_isolated_between_workspaces(client: TestClient) -> None:
    studio(client, email="a@example.com", company="A")
    carousel = create(client, slides=3)
    client.post("/api/auth/logout")

    studio(client, email="b@example.com", company="B")
    url = f"{URL}/{carousel['id']}"
    assert client.get(URL).json() == {"carousels": []}
    assert client.get(url).status_code == 404
    assert client.patch(url, json={"title": "Invadido"}).status_code == 404
    assert client.delete(url).status_code == 404
    assert client.get(url).json()["detail"] == "Carrossel não encontrado."
    client.post("/api/auth/logout")

    client.post("/api/auth/login", json={"email": "a@example.com", "password": "senha-segura"})
    assert client.get(url).json() == carousel


def test_generation_rate_limit(client: TestClient) -> None:
    studio(client)
    for _ in range(20):
        create(client, slides=3)
    blocked = client.post(URL, json={"topic": TOPIC, "goal": "teach", "slides": 3})
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == DAILY_LIMIT == (
        "Você já criou 20 carrosséis nas últimas 24 horas, que é o limite por enquanto. Mais tarde eu libero mais."
    )
    assert len(client.get(URL).json()["carousels"]) == 20


@pytest.mark.parametrize("failure", [connection_error(), api_error(anthropic.InternalServerError, 529)])
def test_failures_where_nothing_was_generated_do_not_use_the_daily_quota(client: TestClient, monkeypatch, failure) -> None:
    studio(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    generated = [slide("cover", "Capa"), slide("content", "Meio"), slide("cta", "Fim")]
    messages = fake_ai(monkeypatch, *[failure] * 20, ai_response(ai_carousel(generated)))
    for _ in range(20):
        assert client.post(URL, json={"topic": TOPIC, "goal": "teach", "slides": 3}).status_code == 502
    assert len(create(client, slides=3)["slides"]) == 3
    assert len(messages.calls) == 21


def test_timeouts_count_because_the_generation_may_have_run(client: TestClient, monkeypatch) -> None:
    studio(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, timeout_error())
    for _ in range(20):
        failed = client.post(URL, json={"topic": TOPIC, "goal": "teach", "slides": 3})
        assert failed.status_code == 502
        assert failed.json()["detail"] == SLOW  # demorou: não é "sem conexão"
    assert client.post(URL, json={"topic": TOPIC, "goal": "teach", "slides": 3}).status_code == 429
