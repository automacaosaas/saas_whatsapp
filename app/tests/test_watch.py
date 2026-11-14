"""Vigia da Luvela: regras dos avisos, resumo (modelo e IA), rotas /api/notices e verificação em segundo plano."""

import itertools
import logging
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import anthropic
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update

from app.api.account import _erase as erase
from app.core.config import settings
from app.models.account import Account
from app.models.agent_notice import AgentNotice
from app.models.business_brain import AgentMessage, BrainFact
from app.services.business import ai_router, watch
from app.services.business import workspace_state as ws
from app.services.scheduler_service import SchedulerService
from app.tests.business_support import add_facts, ai_response, api_error, fake_ai, fake_ai_during, same_browser, signup
from app.tests.test_ai_router import _assert_strict

EMAIL = "luiz@example.com"


def ago(**delta: float) -> datetime:
    return datetime.now(timezone.utc) - timedelta(**delta)


@pytest.fixture()
def ticking_clock(monkeypatch) -> None:
    """Relógio da vigia que anda 1 s a cada leitura (o do Windows só muda de 15 em 15 ms e empataria as horas)."""
    start = datetime.now(timezone.utc)
    steps = itertools.count()
    monkeypatch.setattr(watch, "now_utc", lambda: start + timedelta(seconds=next(steps)))


def overview(client: TestClient) -> dict:
    response = client.get("/api/notices")
    assert response.status_code == 200, response.text
    return response.json()


def kinds(client: TestClient) -> list[str]:
    return [n["kind"] for n in overview(client)["notices"]]


def notice(client: TestClient, kind: str) -> dict:
    return next(n for n in overview(client)["notices"] if n["kind"] == kind)


def dismiss(client: TestClient, kind: str) -> None:
    assert client.post(f"/api/notices/{notice(client, kind)['id']}/dismiss").status_code == 200


def workspace_id(session_factory, email: str = EMAIL) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == email))


def start_routine(client: TestClient) -> str:
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    thread = client.post("/api/threads", json={"text": "Lembre os clientes 1 dia antes do horário"}).json()
    proposal = thread["messages"][-1]
    client.post(f"/api/threads/{thread['id']}/messages/{proposal['id']}/decision", json={"decision": "accept"})
    return client.get("/api/automations").json()["automations"][0]["id"]


# ---------- regras ----------

def test_signup_creates_only_the_welcome_notice(client: TestClient) -> None:
    signup(client)
    data = overview(client)
    assert set(data) == {"brief", "checkedAt", "notices"}
    assert datetime.fromisoformat(data["checkedAt"]).tzinfo is not None
    [welcome] = data["notices"]
    assert set(welcome) == {
        "id", "kind", "severity", "title", "body", "actionLabel", "actionHref", "createdAt", "reminder",
    }
    assert (welcome["kind"], welcome["severity"], welcome["title"]) == (
        "welcome", "info", "Oi! Eu sou a Luvela, uma IA"
    )
    # Modo demonstração (sem a IA): o servidor só guardaria o link, então o pedido é o link ou o básico no Cérebro.
    assert (welcome["actionLabel"], welcome["actionHref"]) == ("Abrir o Cérebro", "/cerebro")
    assert isinstance(welcome["id"], str) and welcome["reminder"] is None
    assert data["brief"] == "Tudo certo por aqui! Só falta me passar o link do seu site ou me ensinar o básico no Cérebro."


def test_welcome_resolves_once_the_site_is_read(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(monkeypatch, ai_response({"brief": "Resumo da IA."}))
    with session_factory() as db:  # o que uma leitura que deu certo deixa (com a IA, o link só fica depois dela)
        db.execute(update(Account).where(Account.email == EMAIL).values(site_url="https://clinicasorriso.com.br/"))
        db.commit()
    data = overview(client)
    assert data["notices"] == []
    assert data["brief"] == "Tudo certo por aqui! Sigo de olho na sua empresa."


def test_thin_brain_tip_creates_resolves_and_respects_dismissal(client: TestClient, session_factory) -> None:
    signup(client)
    dismiss(client, "welcome")  # com a boas-vindas na tela, a dica não aparece: as duas pedem o site
    tip = notice(client, "brain_thin")
    assert (tip["severity"], tip["actionHref"]) == ("tip", "/cerebro")

    client.post(f"/api/notices/{tip['id']}/dismiss")
    assert kinds(client) == []  # dispensada: some mesmo com a condição valendo

    add_facts(session_factory, EMAIL, "identity", "Clínica odontológica", "Atende de segunda a sexta")
    assert kinds(client) == []
    with session_factory() as db:
        assert db.scalar(select(AgentNotice.resolved_at).where(AgentNotice.kind == "brain_thin")) is not None
        db.execute(update(AgentNotice).where(AgentNotice.kind == "brain_thin").values(created_at=ago(days=2)))
        db.execute(delete(BrainFact).where(BrainFact.text == "Atende de segunda a sexta"))
        db.commit()

    back = notice(client, "brain_thin")  # a condição sumiu e voltou: aparece de novo, como aviso novo
    assert back["id"] == tip["id"]
    assert datetime.fromisoformat(back["createdAt"]) > ago(hours=1)


def test_whatsapp_warning_for_pro_and_studio(client: TestClient) -> None:
    signup(client)
    assert "whatsapp_missing" not in kinds(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    warning = notice(client, "whatsapp_missing")
    assert (warning["severity"], warning["actionLabel"], warning["actionHref"]) == ("warning", "Conectar", "/conexoes")

    dismiss(client, "whatsapp_missing")
    assert "whatsapp_missing" not in kinds(client)
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    assert "whatsapp_missing" not in kinds(client)
    client.put("/api/connections/whatsapp", json={"connected": False, "permission": "approve"})
    assert "whatsapp_missing" in kinds(client)  # resolveu e voltou: a dispensa não vale mais

    client.post("/api/account/plan", json={"plan": "studio"})
    assert "whatsapp_missing" in kinds(client)
    client.post("/api/account/plan", json={"plan": "free"})
    assert "whatsapp_missing" not in kinds(client)


def age_messages(session_factory, **delta: float) -> None:
    with session_factory() as db:
        db.execute(update(AgentMessage).values(created_at=ago(**delta)))
        db.commit()


def test_waiting_proposals_warn_once_per_conversation(client: TestClient, session_factory) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    first = client.post("/api/threads", json={"text": "Cobre quem está atrasado todo dia 10"}).json()
    client.post(f"/api/threads/{first['id']}/messages", json={"text": "E lembre os clientes do horário"})
    second = client.post("/api/threads", json={"text": "Leia sorriso.com.br"}).json()
    assert "proposal_waiting" not in kinds(client)  # menos de 1 hora: ainda não é aviso

    age_messages(session_factory, hours=2)
    waiting = [n for n in overview(client)["notices"] if n["kind"] == "proposal_waiting"]
    by_href = {n["actionHref"]: n for n in waiting}
    first_href, second_href = f"/chat/{first['id']}", f"/chat/{second['id']}"
    assert set(by_href) == {first_href, second_href}
    assert by_href[first_href]["body"] == f"Na conversa “{first['title']}”, tenho 2 propostas esperando o seu ok."
    assert by_href[second_href]["body"] == (
        f"Na conversa “{second['title']}”, sugeri “Montar o cérebro a partir do site” e estou esperando o seu ok."
    )
    assert {(n["severity"], n["actionLabel"]) for n in waiting} == {("warning", "Ver proposta")}

    client.post(f"/api/notices/{by_href[second_href]['id']}/dismiss")
    assert kinds(client).count("proposal_waiting") == 1

    pending = client.get(f"/api/threads/{first['id']}").json()["messages"]
    for message in pending:
        if message["proposal"]:
            decision = f"/api/threads/{first['id']}/messages/{message['id']}/decision"
            client.post(decision, json={"decision": "dismiss"})
    assert "proposal_waiting" not in kinds(client)


def test_proposals_the_owner_cannot_approve_now_do_not_warn(client: TestClient, session_factory) -> None:
    signup(client)  # Grátis
    client.put("/api/connections/google_maps", json={"connected": True, "permission": "approve"})
    reviews = client.post("/api/threads", json={"text": "Quero responder as avaliações do Google"}).json()
    assert reviews["messages"][-1]["proposal"]["kind"] == "automation"  # rotina: só se aprova no Pro
    charge = client.post("/api/threads", json={"text": "Cobre quem está atrasado todo dia 10"}).json()
    assert charge["messages"][-1]["proposal"]["kind"] == "connect"  # pedido para conectar o WhatsApp (Pro)

    age_messages(session_factory, hours=2)
    assert "proposal_waiting" not in kinds(client)  # não pedimos um "ok" que o dono não consegue dar

    client.post("/api/account/plan", json={"plan": "pro"})
    waiting = [n for n in overview(client)["notices"] if n["kind"] == "proposal_waiting"]
    assert [n["actionHref"] for n in waiting] == [f"/chat/{reviews['id']}"]  # no Pro, a rotina já pode ser aprovada


def test_paused_routine_notice_per_routine(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    routine = start_routine(client)
    assert "routine_paused" not in kinds(client)

    client.patch(f"/api/automations/{routine}", json={"active": False})
    paused = notice(client, "routine_paused")
    assert (paused["severity"], paused["actionHref"]) == ("info", "/rotinas")
    assert "“Lembrete 1 dia antes do horário”" in paused["body"]

    dismiss(client, "routine_paused")
    assert "routine_paused" not in kinds(client)
    client.patch(f"/api/automations/{routine}", json={"active": True})
    assert "routine_paused" not in kinds(client)
    client.patch(f"/api/automations/{routine}", json={"active": False})
    assert "routine_paused" in kinds(client)


def test_upgrade_tip_after_three_free_conversations(client: TestClient) -> None:
    signup(client)
    for n in range(2):
        client.post("/api/threads", json={"text": f"Oi {n}"})
    assert "plan_upgrade" not in kinds(client)
    client.post("/api/threads", json={"text": "Oi de novo"})
    tip = notice(client, "plan_upgrade")
    assert (tip["severity"], tip["actionHref"]) == ("tip", "/planos")

    dismiss(client, "plan_upgrade")
    assert "plan_upgrade" not in kinds(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    assert "plan_upgrade" not in kinds(client)
    client.post("/api/account/plan", json={"plan": "free"})
    assert "plan_upgrade" in kinds(client)


def test_first_carousel_tip_for_studio(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    assert "first_carousel" not in kinds(client)
    client.post("/api/account/plan", json={"plan": "studio"})
    tip = notice(client, "first_carousel")
    assert (tip["severity"], tip["actionLabel"], tip["actionHref"]) == ("tip", "Criar agora", "/criar")

    dismiss(client, "first_carousel")
    assert "first_carousel" not in kinds(client)
    carousel = client.post("/api/carousels", json={"topic": "5 dicas para cuidar do sorriso", "goal": "teach"}).json()
    assert "first_carousel" not in kinds(client)
    client.delete(f"/api/carousels/{carousel['id']}")
    assert "first_carousel" in kinds(client)


def test_concurrent_check_that_created_the_same_notice_is_retried(
    client: TestClient, session_factory, monkeypatch
) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    original = watch.scan_workspace
    calls = []

    def racing_scan(db, account) -> None:
        original(db, account)
        calls.append(account.id)
        if len(calls) == 1:  # outra verificação grava o mesmo aviso antes desta chegar ao commit
            with session_factory() as other:
                other.add(
                    AgentNotice(
                        workspace_id=account.workspace_id,
                        dedupe_key="whatsapp_missing",
                        kind="whatsapp_missing",
                        severity="warning",
                        title="Falta conectar o WhatsApp",
                        body="corrida",
                    )
                )
                other.commit()

    monkeypatch.setattr(watch, "scan_workspace", racing_scan)
    with session_factory() as db:
        watch.check(db, db.scalar(select(Account).where(Account.email == EMAIL)))
        assert len(calls) == 2
        rows = db.scalars(select(AgentNotice).where(AgentNotice.dedupe_key == "whatsapp_missing")).all()
        assert [row.body for row in rows] == [watch.WHATSAPP_MISSING.body]


def delete_midway(session_factory, monkeypatch, email: str) -> None:
    """A conta `email` é apagada (em outra aba) depois que a verificação leu tudo e antes de ela gravar."""
    original = watch.scan_workspace

    def scan(db, account) -> None:
        original(db, account)
        if account.email == email:
            with session_factory() as other:
                erase(other, other.get(Account, account.id))
                other.commit()

    monkeypatch.setattr(watch, "scan_workspace", scan)


def test_check_writes_nothing_for_an_account_deleted_midway(client: TestClient, session_factory, monkeypatch) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})  # a próxima verificação cria o aviso do WhatsApp
    delete_midway(session_factory, monkeypatch, EMAIL)
    with session_factory() as db:
        with pytest.raises(ws.AccountGone):
            watch.check(db, db.scalar(select(Account).where(Account.email == EMAIL)))
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(AgentNotice)) == 0  # nenhum aviso órfão


def test_background_watch_skips_an_account_deleted_midway(client: TestClient, session_factory, monkeypatch, caplog) -> None:
    for email in ("a@example.com", "b@example.com"):
        signup(client, email=email, company=email)
        client.post("/api/account/plan", json={"plan": "pro"})
        client.post("/api/auth/logout")
    delete_midway(session_factory, monkeypatch, "a@example.com")
    with caplog.at_level(logging.ERROR, logger=watch.__name__):
        assert watch.scan_all(session_factory) == 1
    assert "mira watch failed" not in caplog.text
    with session_factory() as db:
        owners = db.scalars(
            select(Account.email).join(AgentNotice, AgentNotice.workspace_id == Account.workspace_id).distinct()
        ).all()
        assert owners == ["b@example.com"]
        assert db.scalar(select(func.count()).select_from(AgentNotice).where(AgentNotice.workspace_id.not_in(
            select(Account.workspace_id)))) == 0


def test_notice_copy_promises_only_what_works_today() -> None:
    # Pedimos o que funciona com certeza hoje: o link do site (lido pela IA) e o "Ensinar" do Cérebro.
    assert "me conta" not in watch.BRAIN_THIN.body and "link do seu site" in watch.BRAIN_THIN.body
    assert "Ensinar" in watch.BRAIN_THIN.body
    assert watch.BRIEF_PHRASES["brain_thin"] == "me mostrar seu site ou me ensinar no Cérebro"
    # Sem a IA, o servidor só guarda o link: nada de "eu leio" nem "eu aprendo" no modo demonstração.
    for spec in (watch.WELCOME_DEMO, watch.BRAIN_THIN_DEMO):
        words = set(spec.body.replace(",", " ").replace(".", " ").replace(":", " ").split())
        assert not {"leio", "aprendo", "aprender", "organizo"} & words
        assert "Cérebro" in spec.body
    # Nada executa as rotinas nem fala com clientes ainda.
    for spec in (watch.WHATSAPP_MISSING, watch.PLAN_UPGRADE):
        assert not {"atendo", "cobro", "lembro"} & set(spec.body.replace(",", " ").split())


# ---------- resumo ----------

def test_template_brief() -> None:
    def n(kind: str, severity: str) -> SimpleNamespace:
        return SimpleNamespace(kind=kind, severity=severity)

    assert watch.template_brief([]) == "Tudo certo por aqui! Sigo de olho na sua empresa."
    assert watch.template_brief([n("first_carousel", "tip")]) == "Tudo certo por aqui! Só falta criar seu primeiro carrossel."
    several = [n("plan_upgrade", "tip"), n("whatsapp_missing", "warning"), n("routine_paused", "info")]
    assert watch.template_brief(several) == "Separei 3 avisos para você. O mais importante: conectar o WhatsApp."


def test_brief_schema_is_strict() -> None:
    _assert_strict(watch.BRIEF_SCHEMA)


def set_brief_at(session_factory, when: datetime) -> None:
    with session_factory() as db:
        db.execute(update(Account).where(Account.email == EMAIL).values(watch_brief_at=when))
        db.commit()


def test_ai_brief_uses_the_fast_tier_and_is_cached(
    client: TestClient, session_factory, monkeypatch, ticking_clock
) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"brief": "Oi! Me mostra seu site e eu começo a aprender."}))

    assert overview(client)["brief"] == "Oi! Me mostra seu site e eu começo a aprender."
    call = messages.calls[0]
    assert call["model"] == settings.ai_model_fast == "claude-haiku-5-5"
    assert call["output_config"] == {"effort": settings.ai_effort_fast, "format": {"type": "json_schema", "schema": watch.BRIEF_SCHEMA}}
    assert "betas" not in call and "fallbacks" not in call  # o Haiku não tem fallback no servidor
    assert "thinking" not in call and "temperature" not in call and "tool_choice" not in call
    assert 0 < call["max_tokens"] <= ai_router.MAX_TOKENS  # o teto de cada tarefa é da F1.1 (ai_router.ROUTES)
    assert call["system"][0] == {"type": "text", "text": watch.BRIEF_SYSTEM, "cache_control": {"type": "ephemeral"}}
    context = call["system"][1]["text"]
    assert context.startswith(ai_router.CONTEXT_HEADER)
    # Títulos e textos dos avisos vão entre aspas, como dados (achado A9).
    assert "Empresa: Clínica Sorriso" in context and '(informação) "Oi! Eu sou a Luvela, uma IA"' in context
    assert call["messages"] == [{"role": "user", "content": "Escreva o resumo dos avisos de agora."}]

    overview(client)
    assert len(messages.calls) == 1  # nada mudou: o resumo guardado vale

    dismiss(client, "welcome")  # o conjunto mudou (sai a boas-vindas, entra a dica do cérebro)
    data = overview(client)
    assert [n["kind"] for n in data["notices"]] == ["brain_thin"]
    assert data["brief"] == "Tudo certo por aqui! Só falta me mostrar seu site ou me ensinar no Cérebro."  # modelo
    assert len(messages.calls) == 1  # a IA foi chamada há menos de 30 minutos

    set_brief_at(session_factory, ago(minutes=31))
    overview(client)
    assert len(messages.calls) == 2  # passou o intervalo: a IA reescreve para os avisos de agora
    overview(client)
    assert len(messages.calls) == 2

    set_brief_at(session_factory, ago(hours=7))
    overview(client)
    assert len(messages.calls) == 3  # passou de 6 horas


def test_ai_brief_is_written_at_most_once_per_30_minutes(client: TestClient, monkeypatch, ticking_clock) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"brief": "Resumo da IA."}))

    for n in range(10):  # cada troca de plano muda os avisos (o do WhatsApp vai e volta)
        client.post("/api/account/plan", json={"plan": "free" if n % 2 == 0 else "pro"})
        data = overview(client)
        # Depois da primeira escrita, cada mudança mostra o texto modelo dos avisos de agora, sem chamar a IA.
        template = watch.template_brief([SimpleNamespace(**notice) for notice in data["notices"]])
        assert data["brief"] == ("Resumo da IA." if n == 0 else template)
    assert len(messages.calls) == 1


def test_overlapping_polls_write_the_ai_brief_once(client: TestClient, monkeypatch) -> None:
    signup(client)
    other_tab = same_browser(client)
    nested: list[dict] = []
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai_during(
        monkeypatch, lambda: nested.append(overview(other_tab)), ai_response({"brief": "Resumo da IA."})
    )

    assert overview(client)["brief"] == "Resumo da IA."
    assert len(messages.calls) == 1  # a outra aba consultou no meio e não chamou a IA de novo
    assert nested[0]["brief"] == "Tudo certo por aqui! Só falta me mostrar seu site."
    assert overview(other_tab)["brief"] == "Resumo da IA."  # depois, as duas veem o resumo guardado


def test_no_ai_brief_without_open_notices(client: TestClient, monkeypatch) -> None:
    signup(client)
    dismiss(client, "welcome")
    dismiss(client, "brain_thin")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, ai_response({"brief": "Resumo da IA."}))
    data = overview(client)
    assert (data["notices"], data["brief"]) == ([], "Tudo certo por aqui! Sigo de olho na sua empresa.")
    assert messages.calls == []


@pytest.mark.parametrize(
    "outcome",
    [api_error(anthropic.InternalServerError, 500), ai_response("", stop_reason="refusal"), ai_response({"outra": 1})],
)
def test_ai_brief_falls_back_to_the_template(client: TestClient, monkeypatch, outcome) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(monkeypatch, outcome)
    assert overview(client)["brief"] == "Tudo certo por aqui! Só falta me mostrar seu site."
    overview(client)
    assert len(messages.calls) == 1  # guardado: não insiste na IA a cada abertura do app


# ---------- rotas ----------

def test_notices_require_login_and_stay_in_their_company(client: TestClient) -> None:
    assert client.get("/api/notices").status_code == 401
    assert client.post("/api/notices/1/dismiss").status_code == 401

    signup(client, email="a@example.com", company="A")
    a_notice = notice(client, "welcome")
    client.post("/api/auth/logout")

    signup(client, email="b@example.com", company="B")
    b_notices = overview(client)["notices"]
    assert [n["kind"] for n in b_notices] == ["welcome"]
    assert b_notices[0]["id"] != a_notice["id"]
    missing = client.post(f"/api/notices/{a_notice['id']}/dismiss")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Aviso não encontrado."
    assert client.post("/api/notices/999999/dismiss").status_code == 404

    dismissed = client.post(f"/api/notices/{b_notices[0]['id']}/dismiss")
    assert dismissed.json() == {"notices": []}
    client.post("/api/auth/logout")

    client.post("/api/auth/login", json={"email": "a@example.com", "password": "senha-segura"})
    assert [n["id"] for n in overview(client)["notices"]] == [a_notice["id"]]


# ---------- segundo plano ----------

def test_background_watch_isolates_failures(client: TestClient, session_factory, monkeypatch) -> None:
    for email in ("a@example.com", "b@example.com"):
        signup(client, email=email, company=email)
        client.post("/api/account/plan", json={"plan": "pro"})
        client.post("/api/auth/logout")
    original = watch.scan_workspace

    def flaky(db, account) -> None:
        if account.email == "a@example.com":
            raise RuntimeError("falha só desta empresa")
        original(db, account)

    monkeypatch.setattr(watch, "scan_workspace", flaky)
    assert watch.scan_all(session_factory) == 1
    with session_factory() as db:
        keys = db.execute(
            select(Account.email, AgentNotice.kind).join(AgentNotice, AgentNotice.workspace_id == Account.workspace_id)
        ).all()
    assert ("b@example.com", "whatsapp_missing") in keys
    assert ("a@example.com", "whatsapp_missing") not in keys

    def broken_factory():
        raise RuntimeError("banco fora do ar")

    assert watch.scan_all(broken_factory) == 0


def test_scheduler_registers_the_watch_every_30_minutes(session_factory) -> None:
    service = SchedulerService(session_factory=session_factory)
    service.start()
    try:
        job = service.scheduler.get_job("mira-watch")
        assert job.func is watch.scan_all
        assert job.args == (session_factory,)
        assert job.trigger.interval == timedelta(minutes=30)
        # O robô de lembretes antigo fica de fora sem LEGACY_REMINDER_BOT_ENABLED (test_legacy_reminder_flag.py).
        assert service.scheduler.get_job("due-reminders") is None
    finally:
        service.shutdown()
