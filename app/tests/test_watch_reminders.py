"""Vigia da Mira na F1.4: o lembrete como regra, os avisos de uso em 80% e 100%, a ordem do resumo e os textos
honestos da boas-vindas e do "Ainda sei pouco" (com e sem a IA). Relógio fixo; nada chama a IA."""

from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.models.account import Account
from app.models.agent_notice import AgentNotice
from app.models.business_brain import BrainFact
from app.services.business import brain, plans, quota, reminders, spend, watch
from app.services.business import workspace_state as ws
from app.tests.business_support import ai_response, fake_ai, signup
from app.tests.mira_phase1_support import UTC, sp

EMAIL = "luiz@example.com"


class Clock:
    def __init__(self, start: datetime) -> None:
        self.now = start.astimezone(UTC)

    def __call__(self) -> datetime:
        return self.now

    def at(self, moment: datetime) -> None:
        self.now = moment.astimezone(UTC)


@pytest.fixture()
def clock(monkeypatch) -> Clock:
    fixed = Clock(sp(2026, 11, 9, 14))
    monkeypatch.setattr(watch, "now_utc", fixed)
    monkeypatch.setattr(reminders, "now_utc", fixed)
    return fixed


def workspace_of(session_factory, email: str = EMAIL) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == email))


def overview(client: TestClient) -> dict:
    response = client.get("/api/notices")
    assert response.status_code == 200, response.text
    return response.json()


def by_kind(client: TestClient, kind: str) -> list[dict]:
    return [n for n in overview(client)["notices"] if n["kind"] == kind]


def use(session_factory, clock: Clock, metric: str, amount: int, plan: str, email: str = EMAIL) -> None:
    with session_factory() as db:
        result = quota.consume(db, workspace_of(session_factory, email), metric, amount, plan=plan, now=clock.now)
        assert result.allowed
        db.commit()


# ---------- avisos de uso (80% e 100%, com os textos da F1.1) ----------

def alerts(session_factory, clock: Clock, plan: str, email: str = EMAIL) -> dict[str, plans.UsageAlert]:
    with session_factory() as db:
        return {a.key: a for a in plans.usage_alerts(db, workspace_of(session_factory, email), plan, now=clock.now)}


def same_text(notice: dict, alert: plans.UsageAlert) -> bool:
    shown = (notice["severity"], notice["title"], notice["body"], notice["actionLabel"], notice["actionHref"])
    return shown == (alert.severity, alert.title, alert.body, alert.action_label, alert.action_href)


def moon_alerts(session_factory, clock: Clock, plan: str, email: str = EMAIL) -> dict[str, plans.UsageAlert]:
    with session_factory() as db:
        return {a.key: a for a in spend.alerts(db, workspace_of(session_factory, email), plan, now=clock.now)}


def fill_moon(session_factory, clock: Clock, micro: int, email: str = EMAIL) -> None:
    with session_factory() as db:
        spend.add_cost(
            db, workspace_id=workspace_of(session_factory, email), period=spend.period_for(clock.now), category="chat",
            micro_usd=micro,
        )
        db.commit()


def test_usage_warns_at_80_and_at_100_percent(client: TestClient, session_factory, clock) -> None:
    signup(client)  # Grátis: a lua do mês (o limite é por uso, nunca por contagem)
    fill_moon(session_factory, clock, 38_000)
    assert by_kind(client, "usage_warning") == []  # 76%: ainda não

    fill_moon(session_factory, clock, 2_000)
    [warning] = by_kind(client, "usage_warning")
    assert warning["severity"] == "tip" and warning["reminder"] is None
    assert warning["title"] == "Já usamos 80% do mês"
    assert same_text(warning, moon_alerts(session_factory, clock, "free")["usage_warning:spend"])

    client.post(f"/api/notices/{warning['id']}/dismiss")
    fill_moon(session_factory, clock, 10_000)  # 100%: o Grátis para até o dia 1º
    assert by_kind(client, "usage_warning") == []
    [limit] = by_kind(client, "usage_limit")  # outra chave: a dispensa dos 80% não esconde o limite
    assert limit["severity"] == "warning" and limit["title"] == "O uso grátis do mês acabou"
    assert same_text(limit, moon_alerts(session_factory, clock, "free")["usage_limit:spend"])
    assert (limit["actionLabel"], limit["actionHref"]) == ("Conhecer o Pro", "/planos?plano=pro")

    clock.at(sp(2026, 12, 1, 0, 5))  # mês novo: a contagem zera e o aviso se resolve sozinho
    assert by_kind(client, "usage_limit") == [] and by_kind(client, "usage_warning") == []


def test_usage_notice_for_studio_carousels(client: TestClient, session_factory, clock) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "studio"})
    use(session_factory, clock, "carousels", 20, "studio")
    [limit] = by_kind(client, "usage_limit")
    assert same_text(limit, alerts(session_factory, clock, "studio")["usage_limit:carousels"])


def test_no_usage_notice_for_what_the_screen_does_not_meter(client: TestClient, session_factory, clock) -> None:
    signup(client)
    use(session_factory, clock, "site_reads", 1, "free")  # a leitura do cadastro já usa a única do Grátis
    use(session_factory, clock, "voice_seconds", 600, "free")  # trilho de uso justo: o limite é explicado na hora
    use(session_factory, clock, "owner_requests", 400, "free")  # idem: quem avisa é a lua, nunca uma contagem
    assert not [n for n in overview(client)["notices"] if n["kind"].startswith("usage")]


def test_usage_phrases_in_the_template_brief() -> None:
    warning = SimpleNamespace(kind="usage_warning", severity="tip", title="…")
    assert watch.template_brief([warning]) == "Tudo certo por aqui! Só falta dar uma olhada no uso do mês."
    limit = SimpleNamespace(kind="usage_limit", severity="warning", title="…")
    assert watch.template_brief([warning, limit]) == (
        "Separei 2 avisos para você. O mais importante: ver o que fazer com o uso do mês."
    )


# ---------- o lembrete como regra ----------

def add_reminder(session_factory, clock: Clock, **fields) -> str:
    fields.setdefault("title", "Pagar o freelancer")
    fields.setdefault("due_at", sp(2026, 11, 13, 9))
    with session_factory() as db:
        reminder = reminders.create(db, workspace_of(session_factory), now=clock.now, **fields)
        db.commit()
        return reminder.id


def test_background_watch_also_turns_due_reminders_into_notices(client: TestClient, session_factory, clock) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock)
    clock.at(sp(2026, 11, 13, 9, 30))
    assert watch.scan_all(session_factory) == 1
    with session_factory() as db:
        row = db.scalar(select(AgentNotice).where(AgentNotice.dedupe_key == reminders.notice_key(rid)))
        assert (row.kind, row.severity, row.title, row.resolved_at) == ("reminder", "warning", "Pagar o freelancer", None)


def test_a_dismissed_reminder_notice_stays_hidden_while_the_reminder_is_due(
    client: TestClient, session_factory, clock
) -> None:
    signup(client)
    rid = add_reminder(session_factory, clock)
    clock.at(sp(2026, 11, 13, 9))
    [notice] = by_kind(client, "reminder")
    client.post(f"/api/notices/{notice['id']}/dismiss")
    clock.at(sp(2026, 11, 13, 15))
    assert by_kind(client, "reminder") == []
    assert [r["id"] for r in client.get("/api/reminders").json()["reminders"]] == [rid]  # o lembrete segue aberto

    # Adiar (pela tela Rotinas) faz a condição sumir; quando o adiamento acaba, o aviso volta como novo.
    client.post(f"/api/reminders/{rid}/snooze", json={"until": "2026-11-14T09:00:00"})
    assert by_kind(client, "reminder") == []
    clock.at(sp(2026, 11, 14, 9))
    [back] = by_kind(client, "reminder")
    assert back["id"] == notice["id"] and back["body"] == "Era para ontem às 9h."


def test_the_reminder_notice_never_leaks_to_another_company(client: TestClient, session_factory, clock) -> None:
    signup(client)
    add_reminder(session_factory, clock)
    client.post("/api/auth/logout")
    signup(client, email="b@example.com", company="B")
    clock.at(sp(2026, 11, 13, 9))
    assert by_kind(client, "reminder") == []
    with session_factory() as db:
        other = workspace_of(session_factory, "b@example.com")
        assert db.scalar(select(AgentNotice).where(AgentNotice.workspace_id == other, AgentNotice.kind == "reminder")) is None


def test_template_brief_for_reminders() -> None:
    one = SimpleNamespace(kind="reminder", severity="warning", title="Pagar o freelancer")
    assert watch.template_brief([one]) == "Hora do lembrete: “Pagar o freelancer”."
    whatsapp = SimpleNamespace(kind="whatsapp_missing", severity="warning", title="Falta conectar o WhatsApp")
    tip = SimpleNamespace(kind="plan_upgrade", severity="tip", title="Que tal o plano Pro?")
    # Mesmo depois de outro aviso de atenção na lista, o lembrete é o mais importante.
    assert watch.template_brief([tip, whatsapp, one]) == (
        "Separei 3 avisos para você. O mais importante: o lembrete “Pagar o freelancer”."
    )
    long = SimpleNamespace(kind="reminder", severity="warning", title="Pagar " + "muito " * 30)
    assert len(watch.template_brief([long])) < 100


def test_every_notice_says_whether_it_carries_a_reminder(client: TestClient) -> None:
    signup(client)
    [welcome] = overview(client)["notices"]
    assert set(welcome) == {
        "id", "kind", "severity", "title", "body", "actionLabel", "actionHref", "createdAt", "reminder",
    }
    assert welcome["reminder"] is None


def test_ai_brief_gets_the_notices_in_order_and_is_told_not_to_claim_payments(
    client: TestClient, session_factory, clock, monkeypatch
) -> None:
    signup(client)
    add_reminder(session_factory, clock, kind="payable", amount_cents=80000, payee="João")
    clock.at(sp(2026, 11, 13, 9))
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"brief": "Hora de pagar o freelancer!"}))

    assert overview(client)["brief"] == "Hora de pagar o freelancer!"
    context = messages.calls[0]["system"][1]["text"]
    lines = [line for line in context.splitlines() if line.startswith("- (")]
    # Título e texto entre aspas, como dados (achado A9).
    assert lines[0] == '- (atenção) "Pagar o freelancer": "Você me pediu para lembrar hoje às 9h. R$\u00a0800,00 para João."'
    assert "não paga, não cobra e não manda mensagens" in watch.BRIEF_SYSTEM


# ---------- boas-vindas e "Ainda sei pouco": só o que o código faz ----------

def test_demo_mode_welcome_does_not_promise_to_read_the_site(client: TestClient) -> None:
    signup(client)  # sem a chave da IA: modo demonstração
    data = overview(client)
    [welcome] = data["notices"]
    assert welcome["body"] == watch.WELCOME_DEMO.body and "aprendo" not in welcome["body"]
    assert (welcome["actionLabel"], welcome["actionHref"]) == ("Abrir o Cérebro", "/cerebro")
    assert data["brief"] == "Tudo certo por aqui! Só falta me passar o link do seu site ou me ensinar o básico no Cérebro."


def test_demo_mode_keeps_asking_to_teach_after_only_the_link(client: TestClient) -> None:
    signup(client)
    client.post("/api/brain/site", json={"url": "clinicasorriso.com.br"})  # sem a IA, só o link fica guardado
    data = overview(client)
    assert [n["kind"] for n in data["notices"]] == ["brain_thin"]  # a boas-vindas acabou; falta o básico
    assert data["notices"][0]["body"] == watch.BRAIN_THIN_DEMO.body
    assert "leio" not in data["notices"][0]["body"] and "Ensinar" in data["notices"][0]["body"]
    assert data["brief"] == "Tudo certo por aqui! Só falta me ensinar o básico no Cérebro."


def test_with_the_ai_the_copy_offers_the_site_or_teaching(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, ai_response({"brief": "Resumo."}))
    [welcome] = overview(client)["notices"]
    assert welcome["body"] == watch.WELCOME.body and welcome["actionLabel"] == "Me mostra seu site"
    client.post(f"/api/notices/{welcome['id']}/dismiss")
    [tip] = overview(client)["notices"]
    assert tip["kind"] == "brain_thin" and tip["body"] == watch.BRAIN_THIN.body
    assert "link do seu site" in tip["body"] and "Ensinar" in tip["body"]
    assert watch.template_brief([SimpleNamespace(kind="brain_thin", severity="tip")]) == (
        "Tudo certo por aqui! Só falta me mostrar seu site ou me ensinar no Cérebro."
    )


def test_welcome_ends_once_the_basics_are_taught_and_never_comes_back(client: TestClient, session_factory) -> None:
    signup(client)
    for text in ("Clínica odontológica em Campinas", "Atende de segunda a sexta, das 8h às 18h"):
        assert client.post("/api/brain/facts", json={"layer": "identity", "text": text}).status_code == 201
    assert overview(client)["notices"] == []  # boas-vindas e "Ainda sei pouco" resolvidos

    facts = client.get("/api/brain").json()["layers"][0]["items"]
    client.delete(f"/api/brain/facts/{facts[-1]['id']}")
    assert [n["kind"] for n in overview(client)["notices"]] == ["brain_thin"]  # a boas-vindas não volta


def test_proposals_do_not_count_as_knowing_the_basics(client: TestClient, session_factory) -> None:
    signup(client)
    with session_factory() as db:
        wid = workspace_of(session_factory)
        for text in ("Talvez abra aos domingos", "Talvez aceite cartão"):
            result = brain.learn(db, wid, layer="identity", text=text, source_type="inference", actor="agent")
            assert result.outcome == "proposed"
        db.commit()
    client.post(f"/api/notices/{overview(client)['notices'][0]['id']}/dismiss")
    assert [n["kind"] for n in overview(client)["notices"]] == ["brain_thin"]  # 1 confirmado + 2 propostos


def test_brain_thin_ignores_old_versions_of_a_corrected_fact(client: TestClient, session_factory) -> None:
    signup(client)
    with session_factory() as db:
        wid = workspace_of(session_factory)
        ws.add_facts(db, wid, "identity", ["Abre às 8h"], source="site")
        db.flush()
        fact = db.scalar(select(BrainFact).where(BrainFact.text == "Abre às 8h"))
        brain.correct(db, wid, fact.id, text="Abre às 9h")  # o antigo vira histórico, não informação nova
        db.commit()
    client.post(f"/api/notices/{overview(client)['notices'][0]['id']}/dismiss")
    assert [n["kind"] for n in overview(client)["notices"]] == ["brain_thin"]  # 2 valendo, menos de 3
