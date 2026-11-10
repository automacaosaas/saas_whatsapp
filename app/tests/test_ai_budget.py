"""O orçamento de IA do mês e os freios do segundo plano (app/services/business/ai_budget.py, anexo A.2 do
docs/MIRA_IA_EVOLUCAO.md) e o freio no roteador: antes da API, no registro de cada chamada e nos limites da própria
Anthropic. Sem rede: a IA é um cliente falso."""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import anthropic
import httpx2
import pytest
from pydantic import BaseModel
from sqlalchemy import select

from app.core.config import settings
from app.models.ai_batch import AIBatchItem
from app.models.ai_usage import AISpendCounter, AIUsage
from app.models.workspace import Workspace
from app.services.business import ai_budget, ai_router
from app.tests.business_support import ai_response, fake_ai
from app.tests.mira_phase1_support import make_company

SP = ZoneInfo("America/Sao_Paulo")
UTC = ZoneInfo("UTC")
NOW = datetime(2026, 11, 20, 15, tzinfo=SP)
SCHEMA = {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"], "additionalProperties": False}
_REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


class Echo(BaseModel):
    value: str


@pytest.fixture(autouse=True)
def fresh_budget(monkeypatch):
    ai_budget.reset_cache()
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 25.0)
    yield
    ai_budget.reset_cache()


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


def counter(db, micro_usd: int, *, scope: str = "all", period: str = "2026-11") -> None:
    db.add(AISpendCounter(period=period, scope=scope, micro_usd=micro_usd))
    db.commit()
    ai_budget.reset_cache()


def counted(db, scope: str = "all") -> int | None:
    db.expire_all()
    return db.scalar(select(AISpendCounter.micro_usd).where(AISpendCounter.scope == scope))


def background_on(monkeypatch) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(settings, "ai_background_enabled", True)


def item(db, workspace_id, reserved: int, status: str, key: str) -> None:
    kind = "sleep" if workspace_id is not None else "rede_review"  # só a Rede Mira não tem empresa
    db.add(AIBatchItem(id=key, workspace_id=workspace_id, kind=kind, task=kind, model="claude-haiku-5-5",
                       dedupe_key=key, status=status, reserved_micro_usd=reserved, created_at=NOW, updated_at=NOW))
    db.commit()


# ---------- o gasto do mês ----------


def test_the_month_is_the_sao_paulo_month() -> None:
    assert ai_budget.month_period(datetime(2026, 12, 1, 1, tzinfo=UTC)) == "2026-11"  # 22h de 30/11 em São Paulo
    assert ai_budget.month_period(datetime(2026, 12, 1, 3, tzinfo=UTC)) == "2026-12"
    with pytest.raises(ValueError):
        ai_budget.month_period(datetime(2026, 12, 1))


def test_spend_goes_to_the_total_and_to_the_scope_of_its_origin(db) -> None:
    ai_budget.add_spend(db, micro_usd=1_000, origin="request", now=NOW)
    ai_budget.add_spend(db, micro_usd=500, origin="background", now=NOW)
    ai_budget.add_spend(db, micro_usd=200, origin="eval", now=NOW)
    ai_budget.add_spend(db, micro_usd=0, origin="background", now=NOW)  # zero não grava nada
    db.commit()
    assert (counted(db, "all"), counted(db, "background"), counted(db, "eval")) == (1_700, 500, 200)
    ai_budget.add_spend(db, micro_usd=999, origin="request", now=NOW)
    db.rollback()  # na transação de quem chama: sem o commit, nada fica
    assert counted(db, "all") == 1_700
    for bad in ({"micro_usd": 1, "origin": "cron"}, {"micro_usd": -1, "origin": "request"}):
        with pytest.raises(ValueError):
            ai_budget.add_spend(db, now=NOW, **bad)


@pytest.mark.parametrize(
    ("spent", "expected"),
    [(0, "ok"), (19_999_999, "ok"), (20_000_000, "warn"), (25_000_000, "soft_stop"), (30_000_000, "hard_stop")],
)
def test_four_levels_against_the_monthly_budget(db, spent, expected) -> None:
    counter(db, spent)
    assert ai_budget.level(db, now=NOW) == expected


def test_without_a_budget_the_waiting_owner_goes_on_and_the_background_waits(db, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 0.0)  # o padrão até o Luiz decidir o valor
    background_on(monkeypatch)
    counter(db, 900_000_000)
    assert ai_budget.level(db, now=NOW) == "ok" and not ai_budget.budget_set()  # sem valor, sem níveis

    def verdict(plan="pro", origin="request"):
        found = ai_budget.check(db, task="owner_chat", plan=plan, origin=origin, now=NOW)
        return (found.allowed, found.reason)

    assert verdict() == (True, None) and verdict(plan="free") == (True, None)
    assert verdict(origin="background") == (False, "no_budget") and verdict(origin="eval") == (False, "no_budget")
    found = ai_budget.background_allowed(db, workspace_id=None, plan=None, ceiling_micro=1, now=NOW)
    assert (found.allowed, found.reason) == (False, "no_budget")


def test_the_warning_is_logged_once_an_hour(db, caplog) -> None:
    counter(db, 21_000_000)
    with caplog.at_level(logging.ERROR, logger=ai_budget.__name__):
        ai_budget.level(db, now=NOW)
        ai_budget.level(db, now=NOW)
    assert caplog.text.count("ai budget level=warn") == 1


def test_open_batch_items_count_as_already_spent(db) -> None:
    wid = make_company(db).workspace_id
    db.commit()
    item(db, wid, 1_000_000, "pending", "a")
    item(db, wid, 2_000_000, "submitted", "b")
    item(db, wid, 5_000_000, "applied", "c")  # já virou custo de verdade (ou não vai custar)
    item(db, None, 400_000, "pending", "d")  # um item sem empresa (Rede Mira)
    counter(db, 10_000_000)
    assert ai_budget.open_reservations_micro(db) == 3_400_000
    assert ai_budget.open_reservations_micro(db, workspace_id=wid) == 3_000_000
    assert ai_budget.month_spent_micro(db, now=NOW) == 13_400_000


def test_the_month_sum_is_read_at_most_once_a_minute(db, monkeypatch) -> None:
    clock = [1_000.0]
    monkeypatch.setattr(ai_budget.time, "monotonic", lambda: clock[0])
    counter(db, 1_000)
    assert ai_budget.month_spent_micro(db, now=NOW) == 1_000
    ai_budget.add_spend(db, micro_usd=5_000, origin="request", now=NOW)
    db.commit()
    clock[0] += 59
    assert ai_budget.month_spent_micro(db, now=NOW) == 1_000  # ainda a soma guardada
    clock[0] += 2
    assert ai_budget.month_spent_micro(db, now=NOW) == 6_000


# ---------- o freio de cada chamada ----------


def test_check_follows_the_level_the_plan_and_the_origin(db, monkeypatch) -> None:
    def verdict(plan="pro", origin="request"):
        found = ai_budget.check(db, task="owner_chat", plan=plan, origin=origin, now=NOW)
        return (found.allowed, found.reason)

    assert verdict() == (True, None)
    assert verdict(origin="background") == (False, "kill_switch")  # a chave mestra nasce desligada
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    assert verdict(origin="background") == (False, "no_key")  # sem a chave da API, nada em segundo plano
    background_on(monkeypatch)
    assert verdict(origin="background") == (True, None)
    counter(db, 25_000_000)  # 100%: parada parcial
    assert verdict() == (True, None)
    assert verdict(plan="free") == (False, "soft_stop")
    assert verdict(origin="eval") == (False, "soft_stop")
    assert verdict(origin="background") == (False, "soft_stop")
    counter(db, 6_000_000, period="2026-12")  # outro mês não conta
    ai_budget.reset_cache()
    db.query(AISpendCounter).filter_by(period="2026-11").update({"micro_usd": 30_000_000})
    db.commit()
    assert verdict() == (False, "hard_stop")
    with pytest.raises(ValueError):
        verdict(origin="cron")


def test_a_trip_pauses_everything_for_a_while(db) -> None:
    ai_budget.trip(5, reason="anthropic_spend_limit", now=NOW)
    assert ai_budget.tripped(NOW + timedelta(minutes=4)) and not ai_budget.tripped(NOW + timedelta(minutes=6))
    assert ai_budget.check(db, task="watch", plan="pro", origin="request", now=NOW).reason == "tripped"
    ai_budget.trip(1, reason="outro", now=NOW)  # uma pausa mais curta não encurta a que já vale
    assert ai_budget.tripped(NOW + timedelta(minutes=4))
    ai_budget.reset_cache()
    assert not ai_budget.tripped(NOW)


def test_a_background_key_trip_pauses_only_the_background(db, monkeypatch) -> None:
    # A chave separada de segundo plano bateu no limite dela: a conversa (chave principal) segue.
    background_on(monkeypatch)
    ai_budget.trip(30, reason="anthropic_spend_limit", now=NOW, scope="background")
    later = NOW + timedelta(minutes=1)
    assert not ai_budget.tripped(later) and ai_budget.tripped(later, origin="background")
    assert ai_budget.check(db, task="owner_chat", plan="pro", origin="request", now=later).allowed
    assert ai_budget.check(db, task="sleep", plan="pro", origin="background", now=later).reason == "tripped"
    found = ai_budget.background_allowed(db, workspace_id=None, plan=None, ceiling_micro=1, now=later)
    assert (found.allowed, found.reason) == (False, "tripped")
    with pytest.raises(ValueError):
        ai_budget.trip(1, reason="outro", scope="eval")


def test_the_daily_cap_counts_today_and_the_open_reservations(db, monkeypatch) -> None:
    background_on(monkeypatch)
    account = make_company(db, plan="pro")
    wid = account.workspace_id
    db.add_all(
        [
            AIUsage(workspace_id=wid, task="sleep", tier="fast", model_requested="m", outcome="ok", origin="background",
                    cost_micro_usd=200_000, created_at=NOW - timedelta(hours=2)),
            # Ontem e o que alguém esperava não contam no teto de hoje.
            AIUsage(workspace_id=wid, task="sleep", tier="fast", model_requested="m", outcome="ok", origin="background",
                    cost_micro_usd=900_000, created_at=NOW - timedelta(days=1)),
            AIUsage(workspace_id=wid, task="owner_chat", tier="deep", model_requested="m", outcome="ok",
                    cost_micro_usd=900_000, created_at=NOW),
        ]
    )
    db.commit()
    item(db, wid, 30_000, "pending", "r1")
    assert ai_budget.daily_cap_micro("pro") == 250_000 and ai_budget.daily_cap_micro("free") == 20_000
    assert ai_budget.daily_cap_micro("studio", 0) == 0  # o teto da própria empresa vale (0: nada em segundo plano)
    assert ai_budget.background_spent_today_micro(db, wid, now=NOW) == 230_000

    def allowed(ceiling, workspace=wid, plan="pro"):
        found = ai_budget.background_allowed(db, workspace_id=workspace, plan=plan, ceiling_micro=ceiling, now=NOW)
        return (found.allowed, found.reason)

    assert allowed(20_000) == (True, None)
    assert allowed(20_001) == (False, "daily_cap")
    assert allowed(10_000_000, workspace=None) == (True, None)  # sem empresa (Rede Mira): só os freios gerais
    assert allowed(1, workspace=987_654) == (False, "workspace_paused")  # a empresa já não existe
    workspace = db.get(Workspace, wid)
    workspace.ai_background_daily_cap_micro_usd = 0
    db.commit()
    assert allowed(1) == (False, "daily_cap")
    workspace.ai_background_daily_cap_micro_usd = None
    workspace.learning_paused_until = NOW + timedelta(days=3)
    db.commit()
    assert allowed(1) == (False, "workspace_paused")
    workspace.learning_paused_until = None
    db.commit()
    monkeypatch.setattr(settings, "ai_background_enabled", False)
    assert allowed(1) == (False, "kill_switch")
    background_on(monkeypatch)
    counter(db, 25_000_000)
    assert allowed(1) == (False, "soft_stop")


# ---------- o freio no roteador ----------


def call(task: str = "watch", **overrides):
    kwargs = {
        "system_fixed": "Regras",
        "context": None,
        "messages": [{"role": "user", "content": "oi"}],
        "schema": SCHEMA,
        "model_cls": Echo,
    }
    kwargs.update(overrides)
    return ai_router.run_structured(task, **kwargs)


def test_the_router_stops_before_the_api_and_gives_the_request_back(db, monkeypatch) -> None:
    wid = make_company(db, plan="pro").workspace_id
    counter(db, 30_000_000)
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    with pytest.raises(ai_router.AIBudgetExceeded) as blocked:
        call(db=db, workspace_id=wid, plan="pro")
    assert blocked.value.charged is False and "limite de uso" in str(blocked.value)
    assert db.scalars(select(AIUsage)).all() == [] and messages.calls == []


def test_soft_stop_pauses_the_free_plan_and_the_evals_only(db, monkeypatch) -> None:
    wid = make_company(db, plan="pro").workspace_id
    counter(db, 25_000_000)
    messages = fake_ai(monkeypatch, ai_response({"value": "ok"}))
    assert call(db=db, workspace_id=wid, plan="pro").value == "ok"
    for blocked in ({"plan": "free"}, {"plan": "pro", "origin": "eval"}):
        with pytest.raises(ai_router.AIBudgetExceeded):
            call(db=db, workspace_id=wid, **blocked)
    assert len(messages.calls) == 1  # as barradas nem chegaram à API


def test_each_call_adds_its_cost_to_the_month_counter(db, monkeypatch) -> None:
    wid = make_company(db, plan="pro").workspace_id
    db.commit()
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    call(db=db, workspace_id=wid)  # Haiku: 120 × 0,10 + 40 × 0,50 = 32 micro-dólares
    call(db=db, workspace_id=wid, origin="eval")
    assert (counted(db, "all"), counted(db, "eval"), counted(db, "background")) == (64, 32, None)
    # A empresa sumiu no meio da chamada: a linha se perde, mas o dinheiro gasto ainda conta no mês.
    call(db=db, workspace_id=987_654)
    assert counted(db, "all") == 96 and len(db.scalars(select(AIUsage)).all()) == 2


def _spend_limit_429() -> anthropic.APIStatusError:
    response = httpx2.Response(429, request=_REQUEST, headers={"request-id": "req_limit"})
    body = {"type": "error", "error": {"type": "rate_limit_error", "message": "limite de gasto",
                                       "details": {"error_code": "enforced_spend_limit_reached"}}}
    return anthropic.EnforcedSpendLimitReachedError("limite de gasto", response=response, body=body)


def _usage_limit_400() -> anthropic.APIStatusError:
    response = httpx2.Response(400, request=_REQUEST, headers={"request-id": "req_400"})
    message = "You have reached your specified API usage limits. You will regain access on 2026-12-01 at 00:00 UTC."
    return anthropic.BadRequestError(message, response=response, body=None)


def test_the_anthropic_spend_limit_pauses_the_calls_and_answers_with_the_budget_message(db, monkeypatch) -> None:
    wid = make_company(db, plan="pro").workspace_id
    db.commit()
    messages = fake_ai(monkeypatch, _spend_limit_429())
    with pytest.raises(ai_router.AIBudgetExceeded) as raised:
        call(db=db, workspace_id=wid)
    assert raised.value.charged is False and ai_budget.tripped()
    [row] = db.scalars(select(AIUsage)).all()
    assert (row.outcome, row.cost_micro_usd) == ("spend_limit", 0)
    with pytest.raises(ai_router.AIBudgetExceeded):
        call()  # sem banco: a pausa vale do mesmo jeito, e a API nem é chamada
    assert len(messages.calls) == 1


def test_the_creative_retry_never_catches_the_usage_limit_error(monkeypatch) -> None:
    messages = fake_ai(monkeypatch, _usage_limit_400())
    with pytest.raises(ai_router.AIBudgetExceeded):
        call("carousel_premium")
    assert len(messages.calls) == 1  # sem a nova tentativa no modelo deep: seria barrada do mesmo jeito
    assert ai_router.spend_limit_error(_usage_limit_400()) and ai_router.spend_limit_error(_spend_limit_429())
    plain_429 = anthropic.RateLimitError("muitos pedidos", response=httpx2.Response(429, request=_REQUEST), body=None)
    assert not ai_router.spend_limit_error(plain_429)
