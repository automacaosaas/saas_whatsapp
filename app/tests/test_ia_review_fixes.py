"""Os achados da revisão da IA que evolui (V1 a V12), cada um com o comportamento certo: a chave de segundo plano no
limite não para a conversa, as chaves do dono existem de verdade, o orçamento só barra quem espera depois de ter valor,
reservas e pedidos que nunca saem expiram, o interruptor cancela o que está no ar, apagar a conversa leva os cartões da
noite, a varredura nunca fica com o lote de outra ferramenta, dois polls não brigam, a Rede respeita o teto da semana
na nova tentativa, contato de cliente não vai para a noite e a conferência paga do cache pede a trava.

Sem rede: o cliente da Anthropic é sempre o falso (app/tests/batch_support.py) e os clientes de verdade recusam."""

import importlib.util
import json
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import anthropic
import pytest
from pydantic import BaseModel
from sqlalchemy import func, select

from app.core.config import Settings, production_warnings, settings
from app.models.account import Account
from app.models.ai_batch import AIBatch, AIBatchItem
from app.models.ai_usage import AISpendCounter, AIUsage
from app.models.business_brain import AgentMessage, AgentThread
from app.models.learning import LearningRun
from app.models.mira_action import MiraAction
from app.services.business import actions, agent_service, ai_budget, ai_router, batches, brain, learning, rede
from app.services.scheduler_service import SchedulerService
from app.tests.batch_support import (
    FakeBatchAPI,
    FakeBatchClient,
    FakeHandler,
    ended,
    status_error,
    succeeded,
    timeout_error,
)
from app.tests.business_support import ai_response, fake_ai, signup
from app.tests.mira_phase1_support import make_company

UTC = timezone.utc
SP = ZoneInfo("America/Sao_Paulo")
T0 = datetime(2026, 11, 10, 5, 0, tzinfo=UTC)
HAIKU = "claude-haiku-5-5"
ROOT = Path(__file__).resolve().parents[2]
USAGE_LIMIT = "You have reached your specified workspace API usage limits. You will regain access on 2026-12-01."


def _past_tuesday_0210() -> datetime:
    today = datetime.now(SP).date()
    day = today - timedelta(days=(today.weekday() - 1) % 7 or 7)
    return datetime(day.year, day.month, day.day, 2, 10, tzinfo=SP)


NIGHT = _past_tuesday_0210()


class Out(BaseModel):
    answer: str


SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"], "additionalProperties": False}


def _refuse(*_args, **_kwargs):
    raise AssertionError("nenhum cliente de verdade nos testes")


@pytest.fixture()
def bg(monkeypatch):
    """Segundo plano ligado com uma chave de mentira, orçamento definido e um KindHandler falso por tipo."""
    ai_budget.reset_cache()
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-principal-de-mentira")
    monkeypatch.setattr(settings, "anthropic_background_api_key", "")
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 25.0)
    monkeypatch.setattr(batches, "make_client", _refuse)
    monkeypatch.setattr(ai_router, "make_client", _refuse)
    handlers = {kind: FakeHandler(kind) for kind in batches.KIND_SPECS}
    for kind, handler in handlers.items():
        monkeypatch.setitem(batches._HANDLERS, kind, handler)
    yield handlers
    ai_budget.reset_cache()


@pytest.fixture()
def night(monkeypatch):
    """O Sono da Mira de verdade (learning + batches + ai_router + ai_budget); só o lote da Anthropic é falso."""
    ai_budget.reset_cache()
    monkeypatch.setattr(settings, "mira_learning_enabled", True)
    monkeypatch.setattr(settings, "mira_sleep_enabled", True)
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-mentira")
    monkeypatch.setattr(settings, "anthropic_background_api_key", "")
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 25.0)
    monkeypatch.setattr(ai_router, "make_client", _refuse)
    fake = FakeBatchClient(FakeBatchAPI(clock=NIGHT.astimezone(UTC)))
    monkeypatch.setattr(batches, "make_client", lambda *_a, **_k: fake)
    yield fake
    ai_budget.reset_cache()


def company(db, plan: str = "pro") -> int:
    workspace_id = make_company(db, email=f"{uuid.uuid4().hex[:8]}@example.com", plan=plan).workspace_id
    db.commit()
    return workspace_id


def queue(db, *, kind="weekly_review", workspace_id, key=None, ceiling=1_000, plan="pro", now=T0):
    route = ai_router.route(batches.KIND_SPECS[kind].task, plan=plan)
    item = batches.enqueue(
        db, kind=kind, workspace_id=workspace_id, plan=plan, route=route,
        dedupe_key=key or f"{kind}:{workspace_id}:{uuid.uuid4().hex[:6]}", subject_ref=f"t:{workspace_id}",
        ceiling_micro_usd=ceiling, now=now,
    )
    db.commit()
    return item


def pro_company(db, segment: str = "beleza"):
    account = make_company(db, email=f"{uuid.uuid4().hex[:10]}@example.com", plan="pro")
    account.workspace.segment = segment
    db.flush()
    return account


def owner_says(db, workspace_id: int, *texts: str, at: datetime) -> list[AgentMessage]:
    thread = AgentThread(id=str(uuid.uuid4()), workspace_id=workspace_id, title="Conversa do dia")
    db.add(thread)
    db.flush()
    said = []
    for n, text in enumerate(texts):
        message = AgentMessage(id=str(uuid.uuid4()), thread_id=thread.id, role="user", text=text,
                               created_at=at + timedelta(seconds=n))
        db.add(message)
        said.append(message)
    db.flush()
    return said


def sleep_answer(quote: str, text: str) -> dict:
    return {
        "new_facts": [{"message_ref": "M1", "quote": quote, "layer": "identity", "key": None, "text": text}],
        "pairs": [],
        "answered_gaps": [],
    }


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"mira_fix_{name}", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


# ---------- V1: a chave de segundo plano no limite dela só pausa o segundo plano ----------

def test_the_background_key_at_its_limit_pauses_only_the_background(session_factory, bg, monkeypatch) -> None:
    monkeypatch.setattr(settings, "anthropic_background_api_key", "chave-de-segundo-plano")
    assert settings.background_key_slot == "background"
    client = FakeBatchClient(FakeBatchAPI(clock=T0))
    with session_factory() as db:
        queue(db, workspace_id=company(db))
        client.api.fail_create = status_error(anthropic.BadRequestError, 400, USAGE_LIMIT)
        failed = batches.submit_pending(db, kind="weekly_review", client=client, now=T0)
        assert failed.status == "create_failed" and failed.error.startswith(batches.SPEND_LIMIT_ERROR)
    later = T0 + timedelta(minutes=1)
    with session_factory() as db:
        chat = ai_budget.check(db, task="owner_chat", plan="studio", origin="request", now=later)
        work = ai_budget.check(db, task="weekly_review", plan="pro", origin="background", now=later)
    assert chat.allowed and not ai_budget.tripped(later)
    assert (work.allowed, work.reason) == (False, "tripped") and ai_budget.tripped(later, origin="background")


def test_the_main_key_at_its_limit_still_pauses_everything(session_factory, bg) -> None:
    client = FakeBatchClient(FakeBatchAPI(clock=T0))
    with session_factory() as db:
        queue(db, workspace_id=company(db))
        client.api.fail_create = status_error(anthropic.EnforcedSpendLimitReachedError, 429, "limite de gasto")
        batches.submit_pending(db, kind="weekly_review", client=client, now=T0)
    assert ai_budget.tripped(T0 + timedelta(minutes=1))  # a chave principal é a mesma da conversa


def test_a_background_key_at_its_limit_never_blocks_the_chat_and_is_not_hammered(session_factory, bg, monkeypatch) -> None:
    monkeypatch.setattr(settings, "anthropic_background_api_key", "chave-de-segundo-plano-com-limite-baixo")
    api = FakeBatchAPI(clock=T0)
    client = FakeBatchClient(api)
    calls = {"create": 0}

    def create(**_kwargs):
        calls["create"] += 1
        raise status_error(anthropic.BadRequestError, 400, USAGE_LIMIT)

    api.create = create
    with session_factory() as db:
        queue(db, workspace_id=company(db))
    blocked = 0
    for minute in range(0, 75, 5):  # o agendador consulta a cada 5 minutos
        moment = T0 + timedelta(minutes=minute)
        batches.poll(session_factory, client=client, now=moment)
        with session_factory() as db:
            chat = ai_budget.check(db, task="owner_chat", plan="studio", origin="request", now=moment + timedelta(seconds=30))
        blocked += not chat.allowed
    assert blocked == 0
    assert calls["create"] == 1  # o limite da chave não volta em minutos: a Mira espera horas antes de tentar de novo


# ---------- V2: as chaves do dono existem no app e a Rede só conta quem ligou ----------

def test_the_learning_switches_are_routed_in_the_real_app(client) -> None:
    assert client.get("/api/learning/settings").status_code == 401  # existe (pede a sessão), não é 404
    signup(client, email="dona@example.com")
    got = client.get("/api/learning/settings")
    assert got.status_code == 200
    assert got.json()["network"] is False  # até o dono ver a chave e ligar, a empresa fica fora da Rede


def test_the_network_counts_only_owners_who_turned_it_on(session_factory, monkeypatch) -> None:
    monkeypatch.setattr(settings, "mira_learning_enabled", True)
    monkeypatch.setattr(settings, "mira_network_enabled", True)
    now = datetime(2026, 11, 15, 6, 0, tzinfo=UTC)
    with session_factory() as db:
        accounts = []
        for n in range(6):
            account = make_company(db, email=f"c{n}@example.com", plan="free")
            account.workspace.segment = "beleza"
            account.workspace.created_at = now - timedelta(days=30)
            accounts.append(account)
        db.commit()
        assert rede.eligible_workspaces(db, now=now) == []  # ninguém viu a chave ainda
        learning.update_settings(db, accounts[0], sleep=False, now=now)  # mexeu só na noite
        learning.update_settings(db, accounts[1], network=True, now=now)
        db.commit()
        assert [wid for wid, _ in rede.eligible_workspaces(db, now=now)] == [accounts[1].workspace_id]
        assert learning.read_settings(db, accounts[0])["network"] is False
        assert learning.read_settings(db, accounts[1])["network"] is True
        learning.update_settings(db, accounts[1], network=False, now=now)
        db.commit()
        assert rede.eligible_workspaces(db, now=now) == []


# ---------- V3: sem um valor de orçamento, quem espera nunca é barrado; o segundo plano espera o valor ----------

def test_without_a_budget_the_chat_never_stops_and_the_background_waits(session_factory, monkeypatch) -> None:
    ai_budget.reset_cache()
    assert Settings(_env_file=None).ai_monthly_budget_usd == 0  # sai sem valor: o Luiz decide (seção 7)
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 0.0)
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-mentira")
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    fake_ai(monkeypatch, ai_response({"answer": "oi"}))
    now = datetime.now(UTC)
    with session_factory() as db:
        studio = make_company(db, email="studio@example.com", plan="studio").workspace_id
        free = make_company(db, email="free@example.com", plan="free").workspace_id
        db.add(AISpendCounter(period=ai_budget.month_period(now), scope="all", micro_usd=30_000_000, updated_at=now))
        db.commit()
        for wid, plan in ((studio, "studio"), (free, "free")):
            out = ai_router.run_structured(
                "owner_chat", system_fixed="x", context=None, messages=[{"role": "user", "content": "oi"}],
                schema=SCHEMA, model_cls=Out, plan=plan, db=db, workspace_id=wid,
            )
            assert out.answer == "oi"
        work = ai_budget.check(db, task="sleep", plan="pro", origin="background", now=now)
        assert (work.allowed, work.reason) == (False, "no_budget")
        assert ai_budget.background_allowed(db, workspace_id=studio, plan="studio", ceiling_micro=1, now=now).reason == (
            "no_budget"
        )
        monkeypatch.setattr(settings, "ai_monthly_budget_usd", 25.0)  # com valor, os níveis valem para todos
        ai_budget.reset_cache()
        with pytest.raises(ai_router.AIBudgetExceeded):
            ai_router.run_structured(
                "owner_chat", system_fixed="x", context=None, messages=[{"role": "user", "content": "oi"}],
                schema=SCHEMA, model_cls=Out, plan="studio", db=db, workspace_id=studio,
            )
    ai_budget.reset_cache()


def test_production_warns_while_the_monthly_budget_is_not_set() -> None:
    base = {"_env_file": None, "app_env": "production"}
    assert any("AI_MONTHLY_BUDGET_USD" in warning for warning in production_warnings(Settings(**base)))
    assert not any(
        "AI_MONTHLY_BUDGET_USD" in warning for warning in production_warnings(Settings(**base, ai_monthly_budget_usd=50))
    )


# ---------- V4: reservas e pedidos que nunca saem não ficam para sempre ----------

def test_items_that_never_leave_expire_and_free_their_reservation(session_factory, night, monkeypatch) -> None:
    with session_factory() as db:
        account = pro_company(db)
        wid = account.workspace_id
        owner_says(db, wid, "Agora a gente abre aos sábados das 9h às 14h", at=NIGHT - timedelta(hours=6))
        db.commit()
    night.api.fail_create = status_error(anthropic.PermissionDeniedError, 403, "workspace disabled")
    learning.nightly(session_factory, now=NIGHT)
    monkeypatch.setattr(settings, "ai_background_enabled", False)  # e o interruptor foi desligado
    for hours in (1, 24, 37):
        batches.poll(session_factory, client=night, now=NIGHT + timedelta(hours=hours))
    later = NIGHT + timedelta(hours=37)
    with session_factory() as db:
        [item] = db.scalars(select(AIBatchItem)).all()
        assert (item.status, item.error_type) == ("expired", "never_sent")
        run = db.scalar(select(LearningRun).where(LearningRun.workspace_id == wid))
        assert run.status == "expired"
        ai_budget.reset_cache()
        assert ai_budget.month_spent_micro(db, now=later) == 0
        assert ai_budget.background_spent_today_micro(db, wid, now=later) == 0


def test_old_open_reservations_stop_counting(session_factory, monkeypatch) -> None:
    ai_budget.reset_cache()
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 0.02)  # um mês pequeno, para uma linha mostrar o efeito
    now = datetime.now(UTC)
    with session_factory() as db:
        wid = make_company(db, email="free@example.com", plan="free").workspace_id
        old = now - timedelta(days=45)
        db.add(AIBatchItem(id=str(uuid.uuid4()), workspace_id=wid, kind="sleep", task="sleep", model=HAIKU,
                           dedupe_key="sleep:x:2026-10-01", status="pending", reserved_micro_usd=21_000,
                           created_at=old, updated_at=old))
        db.commit()
        assert ai_budget.month_spent_micro(db, now=now) == 0
        assert ai_budget.open_reservations_micro(db, workspace_id=wid, now=now) == 0
        assert ai_budget.check(db, task="owner_chat", plan="free", origin="request", now=now).allowed
    ai_budget.reset_cache()


def test_a_refused_creation_waits_longer_each_time(session_factory, bg) -> None:
    api = FakeBatchAPI(clock=T0)
    client = FakeBatchClient(api)
    real_create = api.create
    calls = {"create": 0}

    def create(**kwargs):
        calls["create"] += 1
        return real_create(**kwargs)

    api.create = create
    with session_factory() as db:
        queue(db, workspace_id=company(db))
        for minutes, fails in ((0, True), (4, None), (5, True), (14, None), (15, True), (34, None), (35, False)):
            if fails:
                api.fail_create = status_error(anthropic.InternalServerError, 500)
            before = calls["create"]
            out = batches.submit_pending(db, kind="weekly_review", client=client, now=T0 + timedelta(minutes=minutes))
            if fails is None:
                assert out is None and calls["create"] == before, minutes  # ainda esperando
            else:
                assert calls["create"] == before + 1 and out.status == ("create_failed" if fails else "submitted")


def test_the_next_night_closes_a_run_whose_item_never_left(session_factory, night) -> None:
    with session_factory() as db:
        account = pro_company(db)
        wid = account.workspace_id
        owner_says(db, wid, "Agora a gente abre aos sábados das 9h às 14h", at=NIGHT - timedelta(hours=6))
        db.commit()
    night.api.fail_create = status_error(anthropic.PermissionDeniedError, 403, "workspace disabled")
    learning.nightly(session_factory, now=NIGHT)
    with session_factory() as db:
        first = db.scalar(select(LearningRun).where(LearningRun.workspace_id == wid))
        assert first.status == "submitted"  # montou o pedido, mas o lote não nasceu
        first_id, first_item = first.id, first.batch_item_id
        owner_says(db, wid, "E no domingo a gente abre das 10h às 13h", at=NIGHT + timedelta(hours=10))
        db.commit()
    learning.nightly(session_factory, now=NIGHT + timedelta(days=1))
    with session_factory() as db:
        old = db.get(LearningRun, first_id)
        assert (old.status, old.skip_reason) == ("canceled", "superseded")
        assert db.get(AIBatchItem, first_item).status == "discarded"


# ---------- V5: desligar a chave mestra cancela o que está no ar ----------

def test_turning_the_switch_off_cancels_what_is_in_flight(session_factory, night, monkeypatch) -> None:
    with session_factory() as db:
        account = pro_company(db)
        wid = account.workspace_id
        owner_says(db, wid, "Agora a gente abre aos sábados das 9h às 14h", at=NIGHT - timedelta(hours=6))
        db.commit()
    learning.nightly(session_factory, now=NIGHT)
    remote = night.api.only()
    monkeypatch.setattr(settings, "ai_background_enabled", False)
    report = batches.poll(session_factory, client=night, now=NIGHT + timedelta(minutes=5))
    assert report.batches_canceled == 1 and night.api.canceled == [remote.id]
    with session_factory() as db:
        row = db.scalar(select(AIBatch))
        assert (row.status, row.error) == ("canceling", f"{batches.CANCELED_PREFIX}kill_switch")
    night.api.finish(remote.id, [ended(remote.requests[0]["custom_id"], "canceled")])
    batches.poll(session_factory, client=night, now=NIGHT + timedelta(minutes=10))
    with session_factory() as db:
        [item] = db.scalars(select(AIBatchItem)).all()
        assert item.status == "canceled"  # cancelado pela Mira: não volta
        assert (db.scalar(select(func.coalesce(func.sum(AIUsage.cost_micro_usd), 0))) or 0) == 0
        assert db.scalar(select(LearningRun.status).where(LearningRun.workspace_id == wid)) == "canceled"
    assert night.api.deleted == [remote.id]


def test_the_background_script_shows_cancels_and_drains(session_factory, bg, capsys) -> None:
    script = _load("ai_background")
    client = FakeBatchClient(FakeBatchAPI(clock=T0))
    with session_factory() as db:
        wid = company(db)
        item_id = queue(db, workspace_id=wid).id
        batches.submit_pending(db, kind="weekly_review", client=client, now=T0)
        queue(db, workspace_id=wid, key="outro")
    assert script.main(["status"], session_factory=session_factory, now=T0) == 0
    out = capsys.readouterr().out
    assert "Lotes abertos: 1" in out and "Pedidos esperando para sair: 1" in out
    assert script.main(["status", "--json"], session_factory=session_factory, now=T0) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["openBatches"] == {"submitted": 1} and report["pendingItems"] == 1
    assert script.main(["cancel"], session_factory=session_factory, client=client, now=T0) == 0
    assert client.api.canceled == [client.api.only().id] and "Cancelei 1 lote" in capsys.readouterr().out
    client.api.finish(client.api.only().id, [ended(item_id, "canceled")])
    assert script.main(["drain"], session_factory=session_factory, client=client, now=T0 + timedelta(minutes=5)) == 0
    assert client.api.deleted == [client.api.only().id]


# ---------- V6: apagar a conversa leva junto os cartões da noite que vieram dela ----------

def test_deleting_the_source_conversation_drops_the_night_card(session_factory, night) -> None:
    with session_factory() as db:
        account = pro_company(db)
        wid, account_id = account.workspace_id, account.id
        [message] = owner_says(db, wid, "Agora abrimos às 8h", at=NIGHT - timedelta(hours=5))
        source_thread = message.thread_id
        db.commit()
    learning.nightly(session_factory, now=NIGHT)
    remote = night.api.only()
    night.api.finish(remote.id, [succeeded(remote.requests[0]["custom_id"], sleep_answer("abrimos às 8h", "Abrimos às 8h"),
                                           model=HAIKU)])
    batches.poll(session_factory, client=night, now=NIGHT + timedelta(hours=1))
    with session_factory() as db:
        account = db.get(Account, account_id)
        cards = db.scalars(select(MiraAction).where(MiraAction.workspace_id == wid, MiraAction.origin == "sleep")).all()
        assert cards and all(card.status == "pending" for card in cards)
        agent_service.delete_thread(db, account, source_thread)
        db.commit()
    with session_factory() as db:
        cards = db.scalars(select(MiraAction).where(MiraAction.workspace_id == wid, MiraAction.origin == "sleep")).all()
        assert cards and all(card.status == "dismissed" and not card.payload.get("text") for card in cards)


def test_deleting_the_review_thread_scrubs_every_card_text(session_factory) -> None:
    with session_factory() as db:
        account = make_company(db)
        wid = account.workspace_id
        thread = AgentThread(id=str(uuid.uuid4()), workspace_id=wid, title="Enquanto você dormia")
        db.add(thread)
        db.flush()
        payload = {"text": "Abre às 8h", "quote": "abrimos às 8h", "texts": ["a", "b"], "factText": "Aceita Pix"}
        card = actions.register(db, wid, thread_id=thread.id, message_id=None, type="remember_fact",
                                payload={"layer": "identity", "key": None, **payload}, level="N2",
                                idempotency_key="k-noite", origin="sleep").action
        db.commit()
        agent_service.delete_thread(db, account, thread.id)
        db.commit()
        db.expire_all()
        card = db.get(MiraAction, card.id)
        assert all(card.payload.get(name) is None for name in payload)


# ---------- V7 e V8: a varredura nunca fica com o lote de outro, e uma criação atrasada não sai duas vezes ----------

def test_the_sweep_adopts_our_own_lost_batch_not_a_foreign_one(session_factory, bg) -> None:
    api = FakeBatchAPI(clock=T0)
    client = FakeBatchClient(api)
    with session_factory() as db:
        mine = queue(db, workspace_id=company(db))
        api.lose_create = timeout_error()  # a criação chegou lá, e a resposta se perdeu
        batches.submit_pending(db, kind="weekly_review", client=client, now=T0)
        mine_id = mine.id
    ours = api.only()
    api.clock = T0 + timedelta(minutes=3)  # outra ferramenta na mesma área de trabalho cria um lote do mesmo tamanho
    foreign = api.create(requests=[{"custom_id": "r1-avaliacao", "params": {"model": HAIKU, "max_tokens": 10}}])
    batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=4))
    with session_factory() as db:
        assert db.scalar(select(AIBatch)).anthropic_batch_id == ours.id
    api.finish(foreign.id, [succeeded("r1-avaliacao", {"answer": "avaliação"}, model=HAIKU)])
    api.finish(ours.id, [succeeded(mine_id, {"answer": "ok"}, model=HAIKU)])
    batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=10))
    with session_factory() as db:
        assert db.get(AIBatchItem, mine_id).status == "applied"
        assert db.scalars(select(AIUsage).where(AIUsage.outcome == "discarded")).all() == []
    assert api.deleted == [ours.id] and foreign.id not in api.deleted


def test_a_wrongly_adopted_batch_is_given_back_and_ours_is_found(session_factory, bg, caplog) -> None:
    api = FakeBatchAPI(clock=T0 - timedelta(minutes=1))
    client = FakeBatchClient(api)
    foreign = api.create(requests=[{"custom_id": "r1-avaliacao", "params": {"model": HAIKU, "max_tokens": 10}}])
    with session_factory() as db:
        mine = queue(db, workspace_id=company(db))
        api.clock = T0 + timedelta(minutes=5)  # a nossa criação demorou: nasceu 5 minutos depois
        api.lose_create = timeout_error()
        batches.submit_pending(db, kind="weekly_review", client=client, now=T0)
        mine_id = mine.id
    ours = api.last()
    batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=6))
    with session_factory() as db:
        assert db.scalar(select(AIBatch)).anthropic_batch_id == foreign.id  # o mais perto no tempo era o de outro
    api.finish(foreign.id, [succeeded("r1-avaliacao", {"answer": "avaliação"}, model=HAIKU)])
    api.finish(ours.id, [succeeded(mine_id, {"answer": "ok"}, model=HAIKU)])
    with caplog.at_level("ERROR", logger="app.services.business.batches"):
        batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=10))
    assert "not ours" in caplog.text
    with session_factory() as db:
        row = db.scalar(select(AIBatch))
        assert row.anthropic_batch_id == ours.id  # devolveu o de outro e achou o nosso
    batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=15))
    with session_factory() as db:
        assert db.get(AIBatchItem, mine_id).status == "applied"
        assert db.scalars(select(AIUsage).where(AIUsage.outcome == "discarded")).all() == []
    assert foreign.id not in api.deleted and ours.id in api.deleted


def test_a_creation_that_lands_after_its_row_was_released_is_canceled_and_cleaned(session_factory, bg) -> None:
    api = FakeBatchAPI(clock=T0)
    client = FakeBatchClient(api)
    with session_factory() as db:
        item = queue(db, workspace_id=company(db))
        item_id = item.id
    real_create = api.create
    state = {"calls": 0}

    def slow_create(**kwargs):
        # A noite começou em T0 e levou 16 minutos até criar; enquanto isso, o poll (outra thread) rodou.
        state["calls"] += 1
        if state["calls"] == 1:
            batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=16))
        api.clock = T0 + timedelta(minutes=16)
        return real_create(**kwargs)

    api.create = slow_create
    with session_factory() as db:
        outer = batches.submit_pending(db, kind="weekly_review", client=client, now=T0)
        outer_id = outer.id
    assert len(api.batches) == 2
    late = next(b for b in api.batches.values() if b.id in api.canceled)
    kept = next(b for b in api.batches.values() if b.id not in api.canceled)
    with session_factory() as db:
        row = db.get(AIBatch, outer_id)
        assert (row.status, row.anthropic_batch_id) == ("canceling", late.id)
    api.finish(late.id, [ended(item_id, "canceled")])
    api.finish(kept.id, [succeeded(item_id, {"answer": "ok"}, model=HAIKU)])
    batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=25))
    with session_factory() as db:
        assert db.get(AIBatchItem, item_id).status == "applied"
        assert [row.outcome for row in db.scalars(select(AIUsage))] == ["ok"]
    assert sorted(api.deleted) == sorted([late.id, kept.id])


# ---------- V9: dois polls ao mesmo tempo nunca trazem de volta um lote apagado ----------

def test_two_pollers_never_bring_a_deleted_batch_back(session_factory, bg) -> None:
    api = FakeBatchAPI(clock=T0)
    client = FakeBatchClient(api)
    with session_factory() as db:
        item = queue(db, workspace_id=company(db))
        batches.submit_pending(db, kind="weekly_review", client=client, now=T0)
        item_id = item.id
    remote = api.only()
    api.finish(remote.id, [succeeded(item_id, {"answer": "ok"}, model=HAIKU)])
    real_retrieve, real_results = api.retrieve, api.results
    nested = {"done": False}

    def retrieve(batch_id, **kwargs):
        view = real_retrieve(batch_id, **kwargs)
        if not nested["done"]:
            nested["done"] = True
            batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=5))  # o poll A roda inteiro
        return view

    def results(batch_id, **kwargs):
        if api.batches[batch_id].deleted:
            raise status_error(anthropic.NotFoundError, 404, "não existe")
        return real_results(batch_id, **kwargs)

    api.retrieve, api.results = retrieve, results
    batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=5))  # o poll B
    with session_factory() as db:
        assert db.scalar(select(AIBatch)).status == "deleted"
        assert db.get(AIBatchItem, item_id).status == "applied"
    checks = len(api.retrieved)
    batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=10))
    assert len(api.retrieved) == checks  # nada mais a consultar


# ---------- V10: a nova tentativa da análise da Rede respeita o teto da semana ----------

class CappedReview(FakeHandler):
    """O tipo "rede_review" falso (o conteúdo do pedido não importa aqui), com a trava de verdade da Rede para a nova
    tentativa."""

    def can_requeue(self, db, *, ceiling_micro: int, now: datetime) -> bool:
        return rede.RedeReviewHandler.can_requeue(self, db, ceiling_micro=ceiling_micro, now=now)


def test_the_network_review_fallback_respects_the_weekly_cap(session_factory, bg, monkeypatch) -> None:
    monkeypatch.setitem(batches._HANDLERS, "rede_review", CappedReview("rede_review"))
    monkeypatch.setattr(settings, "mira_learning_enabled", True)
    monkeypatch.setattr(settings, "mira_network_enabled", True)
    cap = round(settings.mira_network_max_cost_usd_per_week * 1_000_000)
    api = FakeBatchAPI(clock=T0)
    client = FakeBatchClient(api)
    route = ai_router.route("rede_review")
    with session_factory() as db:
        first = batches.enqueue(db, kind="rede_review", workspace_id=None, plan=None, route=route,
                                dedupe_key="rede_review:2026-W46", subject_ref="rede:2026-W46",
                                ceiling_micro_usd=int(cap * 0.9), now=T0)
        db.commit()
        batches.submit_pending(db, kind="rede_review", client=client, now=T0)
        first_id = first.id
    api.finish(api.only().id, [succeeded(first_id, {"answer": "x"}, model=route.model, stop_reason="refusal")])
    batches.poll(session_factory, client=client, now=T0 + timedelta(minutes=30))
    with session_factory() as db:
        rows = db.scalars(select(AIBatchItem)).all()
        assert [(row.model, row.status) for row in rows] == [(route.model, "refused")]  # sem fallback: passaria do teto
        assert rede._week_spend_micro(db, now=T0 + timedelta(minutes=30)) <= cap


# ---------- V11: telefone e e-mail de cliente não vão para a IA da noite ----------

def test_customer_contacts_never_reach_the_night_batch(session_factory, night) -> None:
    with session_factory() as db:
        account = pro_company(db)
        owner_says(
            db, account.workspace_id,
            "A cliente Joana Prado remarcou pra sexta 15h, o zap dela é (11) 98888-7777 e o email joana.prado@gmail.com",
            "O cliente Marcos pediu 2 cortes para sábado",
            "Anota o telefone dela: (21) 97777-6666, confirmar amanhã às 10h",
            "Liga no (31) 3222-1111 amanhã às 9h",
            "Agora a gente abre aos sábados das 9h às 14h",
            "Nossa chave Pix agora é pix@salaobela.com.br",
            at=NIGHT - timedelta(hours=5),
        )
        db.commit()
    learning.nightly(session_factory, now=NIGHT)
    sent = json.dumps(night.api.only().requests[0]["params"], ensure_ascii=False)
    for needle in ("Joana", "98888-7777", "joana.prado@gmail.com", "Marcos", "97777-6666", "3222-1111"):
        assert needle not in sent, needle
    assert "abre aos sábados" in sent
    assert "pix@salaobela.com.br" in sent  # o contato que o dono diz ser da empresa pode ir


def test_the_company_own_contact_still_reaches_the_night(session_factory, night) -> None:
    with session_factory() as db:
        account = pro_company(db)
        brain.learn(db, account.workspace_id, layer="channels", text="WhatsApp da loja: (11) 3333-4444",
                    source_type="owner", actor="owner")
        owner_says(db, account.workspace_id, "O zap da loja continua (11) 3333-4444 e agora atende até as 20h",
                   at=NIGHT - timedelta(hours=5))
        db.commit()
    learning.nightly(session_factory, now=NIGHT)
    sent = json.dumps(night.api.only().requests[0]["params"], ensure_ascii=False)
    assert "atende até as 20h" in sent


# ---------- V12: a conferência paga do cache pede a mesma trava das avaliações pagas ----------

def test_the_paid_cache_check_needs_the_paid_flag(monkeypatch, capsys) -> None:
    check_cache = _load("check_cache")
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-mentira")
    monkeypatch.delenv("MIRA_EVALS_PAID", raising=False)
    monkeypatch.setattr(ai_router, "make_client", lambda tier: pytest.fail("não pode gastar sem a trava"))
    assert check_cache.main([]) == 3
    assert "MIRA_EVALS_PAID=1" in capsys.readouterr().out


# ---------- integração: os trabalhos da Rede no agendador ----------

def test_the_network_jobs_are_registered_only_with_the_network_on(session_factory, monkeypatch) -> None:
    service = SchedulerService(session_factory=session_factory)
    service.start()
    try:
        assert service.scheduler.get_job("rede-rollup") is None and service.scheduler.get_job("rede-review") is None
    finally:
        service.shutdown()
    monkeypatch.setattr(settings, "mira_learning_enabled", True)
    monkeypatch.setattr(settings, "mira_network_enabled", True)
    service = SchedulerService(session_factory=session_factory)
    service.start()
    try:
        rollup = service.scheduler.get_job("rede-rollup")
        review = service.scheduler.get_job("rede-review")
        assert rollup is not None and review is not None
        assert (str(rollup.trigger.fields[4]), str(rollup.trigger.fields[5]), str(rollup.trigger.fields[6])) == (
            "sun", "3", "0"
        )
        assert (str(review.trigger.fields[5]), str(review.trigger.fields[6])) == ("3", "30")
        assert rollup.max_instances == 1 and review.coalesce is True
    finally:
        service.shutdown()
