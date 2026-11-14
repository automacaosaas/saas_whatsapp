"""Os contadores do mês (F1.0): os trilhos de uso justo e as regras de produto (spec "A lua do mês", §3.1), o mês de São
Paulo e o consumo atômico."""

import threading
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app.models.ai_usage import UsageCounter
from app.services.business import quota
from app.tests.mira_phase1_support import make_company, sp

NOW = sp(2026, 11, 8, 12)


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def wid(db) -> int:
    account = make_company(db)
    db.commit()
    return account.workspace_id


def test_plan_limits_are_hidden_rails_and_product_rules() -> None:
    assert quota.PLAN_LIMITS == {
        "free": {
            "owner_requests": 400, "customer_replies": 0, "carousels": 0, "carousels_premium": 0, "documents": 0,
            "voice_seconds": 15 * 60, "site_reads": 1,
        },
        "pro": {
            "owner_requests": 3_000, "customer_replies": 400, "carousels": 0, "carousels_premium": 0,
            "documents": 1_000, "voice_seconds": 300 * 60, "site_reads": 4,
        },
        "studio": {
            "owner_requests": 5_000, "customer_replies": 800, "carousels": 20, "carousels_premium": 5,
            "documents": 2_000, "voice_seconds": 600 * 60, "site_reads": 6,
        },
    }
    assert set(quota.METRICS) == set(quota.PLAN_LIMITS["free"])


def test_period_is_the_sao_paulo_month() -> None:
    # 23h30 do último dia de novembro em São Paulo já é dezembro em UTC: conta para novembro.
    assert quota.period_for(sp(2026, 11, 30, 23, 30)) == "2026-11"
    assert quota.period_for(datetime(2026, 12, 1, 2, 30, tzinfo=ZoneInfo("UTC"))) == "2026-11"
    assert quota.period_for(sp(2026, 12, 1, 0, 0)) == "2026-12"
    with pytest.raises(ValueError):
        quota.period_for(datetime(2026, 11, 8, 12))


def test_consume_until_the_limit_and_then_refuse(db, wid) -> None:
    results = [quota.consume(db, wid, "site_reads", plan="pro", now=NOW) for _ in range(5)]
    db.commit()
    assert [r.allowed for r in results] == [True, True, True, True, False]
    assert [r.used for r in results] == [1, 2, 3, 4, 4]
    assert results[-1] == quota.QuotaResult(False, 4, 4, "site_reads", "2026-11")
    # Outro mês começa do zero.
    assert quota.consume(db, wid, "site_reads", plan="pro", now=sp(2026, 12, 1)).used == 1


def test_amount_must_fit_whole(db, wid) -> None:
    assert quota.consume(db, wid, "voice_seconds", 890, plan="free", now=NOW).allowed
    refused = quota.consume(db, wid, "voice_seconds", 20, plan="free", now=NOW)
    assert (refused.allowed, refused.used, refused.limit) == (False, 890, 900)
    assert quota.consume(db, wid, "voice_seconds", 10, plan="free", now=NOW).used == 900


def test_not_included_in_the_plan_is_always_refused(db, wid) -> None:
    result = quota.consume(db, wid, "carousels", plan="pro", now=NOW)
    assert (result.allowed, result.used, result.limit) == (False, 0, 0)
    assert quota.consume(db, wid, "carousels", plan="studio", now=NOW).allowed


def test_refund_gives_back_and_never_goes_below_zero(db, wid) -> None:
    quota.consume(db, wid, "documents", 3, plan="pro", now=NOW)
    assert quota.refund(db, wid, "documents", now=NOW) == 2
    assert quota.refund(db, wid, "documents", 5, now=NOW) == 0
    assert quota.refund(db, wid, "owner_requests", now=NOW) == 0  # nada gasto, nada a devolver


def test_counters_are_per_company(db, wid) -> None:
    other = make_company(db, email="outra@example.com").workspace_id
    quota.consume(db, wid, "owner_requests", 400, plan="free", now=NOW)
    assert not quota.consume(db, wid, "owner_requests", plan="free", now=NOW).allowed
    assert quota.consume(db, other, "owner_requests", plan="free", now=NOW).allowed


def test_lifetime_used_sums_every_month(db, wid) -> None:
    assert quota.lifetime_used(db, wid, "site_reads") == 0
    quota.consume(db, wid, "site_reads", plan="pro", now=sp(2026, 9, 3))
    quota.consume(db, wid, "site_reads", 2, plan="pro", now=NOW)
    other = make_company(db, email="outra@example.com").workspace_id
    quota.consume(db, other, "site_reads", plan="pro", now=NOW)
    assert quota.lifetime_used(db, wid, "site_reads") == 3
    assert quota.lifetime_used(db, wid, "documents") == 0
    with pytest.raises(ValueError):
        quota.lifetime_used(db, wid, "pizzas")


def test_usage_card(db, wid) -> None:
    quota.consume(db, wid, "owner_requests", 2_400, plan="pro", now=NOW)
    quota.consume(db, wid, "customer_replies", 400, plan="pro", now=NOW)
    items = {item["metric"]: item for item in quota.usage(db, wid, "pro", now=NOW)}
    assert list(items) == list(quota.METRICS)
    assert items["owner_requests"] == {
        "metric": "owner_requests", "used": 2_400, "limit": 3_000, "remaining": 600, "percent": 80, "period": "2026-11"
    }
    assert (items["customer_replies"]["percent"], items["customer_replies"]["remaining"]) == (100, 0)
    assert (items["carousels"]["limit"], items["carousels"]["percent"]) == (0, 100)
    assert items["documents"]["used"] == 0
    # Um mês novo mostra tudo zerado.
    assert all(item["used"] == 0 for item in quota.usage(db, wid, "pro", now=sp(2026, 12, 2)))


@pytest.mark.parametrize(
    ("metric", "amount", "plan"),
    [("pizzas", 1, "pro"), ("owner_requests", 0, "pro"), ("owner_requests", True, "pro"), ("owner_requests", 1, "gold")],
)
def test_invalid_input(db, wid, metric, amount, plan) -> None:
    with pytest.raises(ValueError):
        quota.consume(db, wid, metric, amount, plan=plan, now=NOW)


def test_simultaneous_requests_never_pass_the_limit(session_factory) -> None:
    with session_factory() as db:
        wid = make_company(db).workspace_id
        db.commit()
    answers: list[bool] = []
    errors: list[BaseException] = []
    start = threading.Barrier(12)

    def ask() -> None:
        try:
            start.wait()
            for _ in range(4):
                with session_factory() as db:
                    # Os 20 carrosséis do Studio: a regra de produto que a tela mostra.
                    result = quota.consume(db, wid, "carousels", plan="studio", now=NOW)
                    db.commit()
                    answers.append(result.allowed)
        except BaseException as exc:  # noqa: BLE001 - o teste mostra qualquer falha da thread
            errors.append(exc)

    workers = [threading.Thread(target=ask) for _ in range(12)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=60)

    assert errors == []
    assert len(answers) == 48 and answers.count(True) == 20
    with session_factory() as db:
        counters = db.scalars(select(UsageCounter).where(UsageCounter.workspace_id == wid)).all()
        assert [(c.period, c.metric, c.used) for c in counters] == [("2026-11", "carousels", 20)]
