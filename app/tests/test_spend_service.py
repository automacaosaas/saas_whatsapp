"""A lua do mês (spec "A lua do mês", §2, §3, §6): categorias, o gasto medido, o contador de cada empresa, a admissão
atômica com reserva, o objeto da lua (nunca dinheiro), os avisos e as frases."""

import re
import threading
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.ai_usage import COUNTED_SPEND_CATEGORIES, SPEND_CATEGORIES, WorkspaceSpendCounter
from app.models.workspace import Workspace
from app.services.business import ai_router, plans, pricing, quota, spend
from app.tests.mira_phase1_support import UTC, make_company, sp

NOW = sp(2026, 11, 20, 12)
PERIOD = "2026-11"
PRO = plans.PLAN_ALLOWANCE_MICRO_USD["pro"]  # US$ 3,00 internos
STUDIO = plans.PLAN_ALLOWANCE_MICRO_USD["studio"]
FREE = plans.PLAN_ALLOWANCE_MICRO_USD["free"]
FORBIDDEN_KEY = re.compile(r"usd|micro|(?<!per)cent|brl|price|cost|token|model", re.IGNORECASE)
FORBIDDEN_WORDS = re.compile(
    r"R\$|US\$|\bcusto|\bgasto|\btoken|cr[ée]dito|franquia|energia|excedeu|estourou|bloquead|IA cara|"
    r"voc[eê] usou demais",
    re.IGNORECASE,
)


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def bind(session_factory):
    return session_factory.kw["bind"]


def company(db, plan: str = "pro", email: str = "dono@example.com", *, created=None):
    account = make_company(db, email=email, plan=plan)
    account.workspace.created_at = created or sp(2026, 10, 1)
    db.commit()
    return account


def spent(db, account, micro: int, category: str = "chat", *, period: str = PERIOD, real: int | None = None) -> None:
    spend.add_cost(
        db, workspace_id=account.workspace_id, period=period, category=category, micro_usd=micro, real_micro_usd=real,
        now=NOW,
    )
    db.commit()


def row(db, account, period: str = PERIOD) -> WorkspaceSpendCounter:
    db.expire_all()
    return db.scalar(
        select(WorkspaceSpendCounter).where(
            WorkspaceSpendCounter.workspace_id == account.workspace_id, WorkspaceSpendCounter.period == period
        )
    )


def meter(db, account, now=NOW) -> dict:
    db.expire_all()
    return spend.meter(db, account, now=now)


# ---------- categorias e gasto medido ----------

def test_task_categories_cover_every_route() -> None:
    assert set(spend.TASK_CATEGORY) == set(ai_router.ROUTES)
    assert set(spend.TASK_CATEGORY.values()) <= set(SPEND_CATEGORIES)
    assert COUNTED_SPEND_CATEGORIES == {"chat", "voice", "documents", "site"}
    assert spend.PARTS == ("chat", "voice", "documents", "site")
    # Os carrosséis contam à parte (creation), nunca na lua.
    assert spend.category_for("carousel", "request") == spend.category_for("carousel_premium", "request") == "creation"
    assert not spend.counts("creation") and not spend.counts("system") and not spend.counts("customer")


@pytest.mark.parametrize("origin", ["background", "eval"])
def test_category_for_background_and_eval_is_system(origin) -> None:
    for task in spend.TASK_CATEGORY:
        assert spend.category_for(task, origin) == "system"
        assert spend.category_for(task, origin, explicit="chat") == "system"


def test_a_failed_call_counts_in_the_part_of_the_task_that_failed() -> None:
    """Depois da cortesia do mês, a chamada que falhou conta na parte da tarefa dela; a falha que nunca enche a lua
    (segundo plano, avaliação, o vigia, os carrosséis, o balde da Fase 2) não tem parte nenhuma: vai para system."""
    assert spend.failure_category("owner_chat", "request") == "chat"
    assert spend.failure_category("customer_reply", "request", explicit="chat") == "chat"
    assert spend.failure_category("doc_extract", "request") == "documents"
    assert spend.failure_category("site_read", "request") == "site"
    # A primeira leitura do site é por nossa conta só se der certo: a tentativa que falhou é uma falha de leitura.
    assert spend.failure_category("site_read", "request", explicit="system") == "site"
    for task in ("watch", "sleep", "weekly_review", "rede_review", "carousel", "carousel_premium"):
        assert spend.failure_category(task, "request") is None
        assert spend.failure_category(task, "request", explicit="system") is None
    assert spend.failure_category("customer_reply", "request", explicit="customer") is None
    for origin in ("background", "eval"):
        assert spend.failure_category("owner_chat", origin) is None
        assert spend.failure_category("site_read", origin, explicit="system") is None


def test_watch_and_learning_tasks_are_always_system() -> None:
    for task in ("watch", "sleep", "weekly_review", "rede_review"):
        assert spend.category_for(task, "request") == "system"
        assert spend.category_for(task, "request", explicit="chat") == "system"  # nem com a categoria da sessão


def test_explicit_category_wins_for_calls_that_worked() -> None:
    assert spend.category_for("site_read", "request") == "site"
    assert spend.category_for("site_read", "request", explicit="system") == "system"  # a 1ª leitura do site
    assert spend.category_for("customer_reply", "request", explicit="customer") == "customer"
    assert spend.COUNTED_OUTCOMES == {"ok", "paused"}  # o resto é falha: cortesia do mês e, depois, a lua
    with pytest.raises(ValueError):
        spend.category_for("pizza", "request")
    with pytest.raises(ValueError):
        spend.category_for("owner_chat", "cron")
    with pytest.raises(ValueError):
        spend.category_for("owner_chat", "request", explicit="gasto")
    with pytest.raises(ValueError):
        spend.failure_category("pizza", "request")


def test_shared_cache_writes_are_metered_as_reads(monkeypatch) -> None:
    tokens = pricing.TokenUsage(input=100, output=200, cache_write_1h=9_000, cache_read=1_000)
    cost = pricing.cost_micro_usd("claude-sonnet-5-5", tokens)
    # Sonnet 5.5: a gravação de 1 hora (US$ 4) cobrada como leitura (US$ 0,10): 9.000 × 3,9 = 35.100 a menos.
    assert spend.metered_micro("owner_chat", "claude-sonnet-5-5", tokens, cost) == cost - 35_100
    assert spend.metered_micro("owner_chat", "claude-sonnet-5-5", tokens, cost, batch=True) == cost - 17_550
    assert spend.metered_micro("doc_extract", "claude-haiku-5-5", tokens, 5_000) == 5_000 - 1_710
    # A resposta a cliente grava a foto da empresa em 1 hora: a gravação não é só das camadas comuns.
    assert spend.metered_micro("customer_reply", "claude-sonnet-5-5", tokens, cost) == cost
    assert spend.metered_micro("site_read", "claude-opus-5-5", tokens, cost) == cost
    monkeypatch.setattr(settings, "ai_cache_company_1h_tasks", "customer_reply,owner_chat")
    assert spend.metered_micro("owner_chat", "claude-sonnet-5-5", tokens, cost) == cost
    monkeypatch.setattr(settings, "ai_cache_company_1h_tasks", "customer_reply")
    # Nunca abaixo de zero nem acima do custo; modelo sem preço: o custo inteiro.
    assert spend.metered_micro("owner_chat", "claude-sonnet-5-5", tokens, 100) == 0
    assert spend.metered_micro("owner_chat", "modelo-sem-preco", tokens, 999) == 999
    assert spend.metered_micro("owner_chat", "claude-sonnet-5-5-20261101", tokens, cost) == cost - 35_100


def test_period_is_the_sao_paulo_month_at_the_turn() -> None:
    assert spend.period_for(sp(2026, 11, 30, 23, 30)) == "2026-11"
    assert spend.period_for(sp(2026, 12, 1, 0, 30)) == "2026-12"
    assert spend.period_for(sp(2026, 12, 1, 2, 30).astimezone(UTC)) == "2026-12"


# ---------- o contador ----------

def test_add_cost_counts_only_counted_categories_and_keeps_the_invariants(db) -> None:
    account = company(db, "studio")
    spent(db, account, 1_000, "chat", real=1_400)  # 400 de gravação das camadas comuns: custo da Luvela
    spent(db, account, 300, "voice")
    spent(db, account, 200, "documents")
    spent(db, account, 50, "site")
    spent(db, account, 9_000, "creation")
    spent(db, account, 70, "customer")
    spent(db, account, 33, "system")
    spent(db, account, 0, "chat")  # zero não grava nada
    counter = row(db, account)
    assert counter.counted_micro_usd == 1_550
    assert counter.counted_micro_usd == (
        counter.chat_micro_usd + counter.voice_micro_usd + counter.documents_micro_usd + counter.site_micro_usd
    )
    assert (counter.creation_micro_usd, counter.customer_micro_usd, counter.system_micro_usd) == (9_000, 70, 433)
    real = counter.counted_micro_usd + counter.creation_micro_usd + counter.customer_micro_usd + counter.system_micro_usd
    assert real == 1_400 + 300 + 200 + 50 + 9_000 + 70 + 33
    with pytest.raises(ValueError):
        spend.add_cost(db, workspace_id=account.workspace_id, period=PERIOD, category="pizza", micro_usd=1)
    with pytest.raises(ValueError):
        spend.add_cost(db, workspace_id=account.workspace_id, period=PERIOD, category="chat", micro_usd=-1)


def test_each_company_and_month_has_its_own_counter(db) -> None:
    first = company(db, "pro")
    second = company(db, "pro", email="outra@example.com")
    spent(db, first, 1_500_000)
    spent(db, first, 9, period="2026-12")
    assert meter(db, first)["percent"] == 50
    assert meter(db, second)["percent"] == 0
    assert meter(db, first, now=sp(2026, 12, 2))["percent"] == 0


# ---------- a cortesia das chamadas que falharam (5% do incluído, por empresa e por mês) ----------

COURTESY = {"free": 2_500, "pro": 150_000, "studio": 262_500}


def failed(db, account, micro: int, *, task: str = "owner_chat", outcome: str = "truncated", real: int | None = None,
           category: str | None = None, origin: str = "request", period: str = PERIOD) -> None:
    """Uma chamada do roteador que falhou (cortada no teto de tokens, por padrão) e custou `micro`."""
    spend.add_call_cost(
        db, workspace_id=account.workspace_id, period=period, task=task, origin=origin, outcome=outcome,
        micro_usd=micro, real_micro_usd=real, category=category, plan=account.plan, now=NOW,
    )
    db.commit()


def test_the_courtesy_is_five_percent_of_what_the_company_has_included(db) -> None:
    assert spend.COURTESY_PERCENT == 5
    assert COURTESY == {plan: allowance // 20 for plan, allowance in plans.PLAN_ALLOWANCE_MICRO_USD.items()}
    for index, (plan, limit) in enumerate(COURTESY.items()):
        account = company(db, plan, email=f"{plan}{index}@example.com")
        assert spend.courtesy_limit_for(db, account.workspace_id, plan, PERIOD) == limit
        assert spend.courtesy_limit_for(db, account.workspace_id, None, PERIOD) == limit  # sem plano: o da conta
    account.workspace.ai_allowance_micro_usd = 2_000_000  # o valor da empresa (conta da equipe)
    db.commit()
    assert spend.courtesy_limit_for(db, account.workspace_id, "studio", PERIOD) == 100_000
    spent(db, account, 1)
    counter = row(db, account)
    counter.bonus_micro_usd = 1_000_000  # um pacote do mês aumenta o incluído, e a cortesia junto
    db.commit()
    assert spend.courtesy_limit_for(db, account.workspace_id, "studio", PERIOD) == 150_000
    assert spend.courtesy_limit_for(db, account.workspace_id, "studio", "2026-12") == 100_000  # o bônus é do mês
    assert spend.courtesy_limit_for(db, 987_654, None, PERIOD) is None  # empresa sem conta: nada a medir


@pytest.mark.parametrize("plan", ["free", "pro", "studio"])
def test_failed_calls_are_free_only_up_to_the_monthly_courtesy(db, plan) -> None:
    """A regra inteira, nos três planos: abaixo da cortesia nada conta; a chamada que atravessa a cortesia conta só a
    parte que passou dela; acima, toda chamada que falha conta inteira, na parte da tarefa que falhou. (Antes, toda
    falha ia para `system` sem limite: três respostas cortadas custavam 8,8% do mês do Pro e a lua ficava em 0%.)"""
    account = company(db, plan)
    limit = COURTESY[plan]
    third = limit // 3

    failed(db, account, third)
    failed(db, account, third, outcome="refusal")
    counter = row(db, account)
    assert (counter.counted_micro_usd, counter.chat_micro_usd) == (0, 0)
    assert (counter.system_micro_usd, counter.courtesy_micro_usd) == (2 * third, 2 * third)
    found = meter(db, account)
    assert (found["percent"], found["tiny"], found["state"]) == (0, False, "ok")  # a lua nem se mexeu

    failed(db, account, third + 700, outcome="invalid")  # atravessa: só o que passou da cortesia conta
    beyond = 3 * third + 700 - limit
    counter = row(db, account)
    assert 0 < beyond < third + 700
    assert (counter.counted_micro_usd, counter.chat_micro_usd) == (beyond, beyond)
    assert (counter.system_micro_usd, counter.courtesy_micro_usd) == (limit, limit)

    failed(db, account, 900, task="doc_extract", outcome="invalid")  # acima da cortesia: cada falha conta inteira
    failed(db, account, 400, task="site_read", outcome="unreadable")
    failed(db, account, 250, task="customer_reply", outcome="refusal", category="chat")
    counter = row(db, account)
    assert (counter.chat_micro_usd, counter.documents_micro_usd, counter.site_micro_usd) == (beyond + 250, 900, 400)
    assert counter.counted_micro_usd == beyond + 1_550
    assert counter.counted_micro_usd == (
        counter.chat_micro_usd + counter.voice_micro_usd + counter.documents_micro_usd + counter.site_micro_usd
    )
    assert (counter.system_micro_usd, counter.courtesy_micro_usd) == (limit, limit)  # nada mais por nossa conta
    # O custo de verdade do mês continua fechando: tudo o que as falhas custaram está em algum lugar, uma vez só.
    total = 3 * third + 700 + 900 + 400 + 250
    assert counter.counted_micro_usd + counter.system_micro_usd == total
    found = meter(db, account)
    assert found["percent"] > 0 or found["tiny"]  # agora a lua anda


def test_failed_calls_can_fill_and_pause_the_month(db) -> None:
    """O pior caso tem fim: respostas cortadas (US$ 0,088 cada) deixam de ser de graça depois de 5% do mês e levam a
    lua ao modo econômico e à pausa, como qualquer chamada. O que fica sem contar nunca passa da cortesia."""
    account = company(db, "pro")
    cut = 88_000
    states = []
    for _ in range(50):
        if spend.mode(db, account.workspace_id, "pro", now=NOW) == "stop":
            break
        failed(db, account, cut)
        states.append(meter(db, account)["state"])
    counter = row(db, account)
    assert states[:3] == ["ok", "ok", "ok"] and states[-1] == "paused" and "economy" in states
    assert len(states) == 41  # (115% + 5% de US$ 3,00) / 0,088, para cima: nunca os 3.000 pedidos do trilho
    assert counter.courtesy_micro_usd == COURTESY["pro"]
    assert counter.counted_micro_usd == len(states) * cut - COURTESY["pro"]
    assert counter.system_micro_usd == COURTESY["pro"]


def test_the_courtesy_starts_again_with_the_month(db) -> None:
    account = company(db, "pro")
    failed(db, account, 140_000)
    failed(db, account, 30_000)  # passou: 20.000 contam em novembro
    november = row(db, account)
    assert (november.courtesy_micro_usd, november.counted_micro_usd) == (150_000, 20_000)
    failed(db, account, 30_000, period="2026-12")  # 1º de dezembro, mês de São Paulo: cortesia nova
    december = row(db, account, "2026-12")
    assert (december.courtesy_micro_usd, december.counted_micro_usd, december.system_micro_usd) == (30_000, 0, 30_000)
    november = row(db, account)
    assert (november.courtesy_micro_usd, november.counted_micro_usd) == (150_000, 20_000)  # novembro não mudou
    assert meter(db, account, now=sp(2026, 12, 1, 0, 30))["percent"] == 0
    # A chamada admitida antes da meia-noite conta (e usa a cortesia) no mês em que entrou.
    failed(db, account, 1_000, period=spend.period_for(sp(2026, 11, 30, 23, 59)))
    assert row(db, account).counted_micro_usd == 21_000


def test_calls_that_worked_never_touch_the_courtesy(db) -> None:
    account = company(db, "pro")
    for outcome in ("ok", "paused"):
        spend.add_call_cost(
            db, workspace_id=account.workspace_id, period=PERIOD, task="owner_chat", origin="request", outcome=outcome,
            micro_usd=1_000, real_micro_usd=1_400, plan="pro", now=NOW,
        )
    db.commit()
    counter = row(db, account)
    assert (counter.counted_micro_usd, counter.system_micro_usd, counter.courtesy_micro_usd) == (2_000, 800, 0)


def test_failures_outside_the_moon_stay_with_luvela_and_leave_the_courtesy_alone(db) -> None:
    account = company(db, "studio")
    failed(db, account, 700, origin="background")
    failed(db, account, 700, origin="eval")
    failed(db, account, 700, task="watch")
    failed(db, account, 700, task="carousel_premium", outcome="refusal")
    failed(db, account, 700, task="customer_reply", category="customer")  # o balde da Fase 2
    failed(db, account, 0, task="owner_chat", outcome="timeout")  # sem resposta não há custo medido
    counter = row(db, account)
    assert (counter.counted_micro_usd, counter.courtesy_micro_usd, counter.system_micro_usd) == (0, 0, 3_500)
    assert (counter.creation_micro_usd, counter.customer_micro_usd) == (0, 0)


def test_a_failed_free_first_site_read_follows_the_courtesy(db) -> None:
    """A primeira leitura do site (categoria "system" pedida pela rota) é por nossa conta quando dá certo. A tentativa
    que falha é uma chamada que falhou como outra qualquer: cortesia do mês e, depois dela, a parte "site" da lua."""
    account = company(db, "free")

    def first_read(outcome: str, micro: int) -> None:
        failed(db, account, micro, task="site_read", outcome=outcome, category="system")

    first_read("unreadable", 2_000)
    counter = row(db, account)
    assert (counter.counted_micro_usd, counter.courtesy_micro_usd, counter.system_micro_usd) == (0, 2_000, 2_000)
    first_read("invalid", 2_000)  # atravessa os US$ 0,0025 de cortesia do Grátis: 1.500 contam
    counter = row(db, account)
    assert (counter.counted_micro_usd, counter.site_micro_usd, counter.courtesy_micro_usd) == (1_500, 1_500, 2_500)
    first_read("ok", 9_000)  # deu certo: a leitura grátis nunca enche a lua
    counter = row(db, account)
    assert (counter.counted_micro_usd, counter.site_micro_usd) == (1_500, 1_500)
    assert (counter.courtesy_micro_usd, counter.system_micro_usd) == (2_500, 11_500)


def test_a_failed_call_leaves_the_shared_cache_write_with_luvela(db) -> None:
    account = company(db, "pro")
    failed(db, account, 1_000, real=1_400)  # 400 de gravação das camadas comuns: nunca é da empresa
    counter = row(db, account)
    assert (counter.counted_micro_usd, counter.courtesy_micro_usd, counter.system_micro_usd) == (0, 1_000, 1_400)
    failed(db, account, 149_000)  # a cortesia acabou
    failed(db, account, 1_000, real=1_400)
    counter = row(db, account)
    assert (counter.counted_micro_usd, counter.courtesy_micro_usd) == (1_000, 150_000)
    assert counter.system_micro_usd == 150_000 + 400 + 400
    with pytest.raises(ValueError):  # a cortesia só existe para o que enche a lua
        spend.add_cost(
            db, workspace_id=account.workspace_id, period=PERIOD, category="creation", micro_usd=1, courtesy_limit=10
        )
    with pytest.raises(ValueError):
        spend.add_cost(
            db, workspace_id=account.workspace_id, period=PERIOD, category="chat", micro_usd=1, courtesy_limit=-1
        )


def test_a_plan_change_moves_the_courtesy_with_the_allowance(db) -> None:
    account = company(db, "pro")
    failed(db, account, 100_000)  # dentro da cortesia do Pro
    account.plan = "free"  # desceu: a cortesia do Grátis (2.500) já foi; a próxima falha conta inteira
    db.commit()
    failed(db, account, 3_000)
    counter = row(db, account)
    assert (counter.courtesy_micro_usd, counter.counted_micro_usd) == (100_000, 3_000)
    account.plan = "studio"  # subiu: sobram 162.500 de cortesia
    db.commit()
    failed(db, account, 200_000)
    counter = row(db, account)
    assert (counter.courtesy_micro_usd, counter.counted_micro_usd) == (262_500, 3_000 + 37_500)


def test_simultaneous_failed_calls_never_forgive_more_than_the_courtesy(session_factory) -> None:
    """12 pedidos ao mesmo tempo, 5 falhas de 7.000 cada (420.000 no Pro, cortesia de 150.000): o que fica sem contar
    é exatamente a cortesia, e o resto conta uma vez só, sem falha contada duas vezes nem perdoada duas vezes."""
    with session_factory() as db:
        wid = company(db, "pro").workspace_id
    errors: list[BaseException] = []
    start = threading.Barrier(12)

    def ask() -> None:
        try:
            start.wait()
            for _ in range(5):
                with session_factory() as db:
                    spend.add_call_cost(
                        db, workspace_id=wid, period=PERIOD, task="owner_chat", origin="request", outcome="truncated",
                        micro_usd=7_000, real_micro_usd=7_300, plan="pro", now=NOW,
                    )
                    db.commit()
        except BaseException as exc:  # noqa: BLE001 - o teste mostra qualquer falha da thread
            errors.append(exc)

    workers = [threading.Thread(target=ask) for _ in range(12)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=120)

    assert errors == []
    with session_factory() as db:
        counter = db.scalar(select(WorkspaceSpendCounter).where(WorkspaceSpendCounter.workspace_id == wid))
        assert counter.courtesy_micro_usd == 150_000
        assert (counter.counted_micro_usd, counter.chat_micro_usd) == (270_000, 270_000)
        assert counter.system_micro_usd == 150_000 + 60 * 300  # a cortesia e a gravação das camadas comuns
        assert counter.counted_micro_usd + counter.system_micro_usd == 60 * 7_300


# ---------- o objeto da lua ----------

@pytest.mark.parametrize(
    ("micro", "percent", "tiny", "state"),
    [
        (0, 0, False, "ok"),
        (9_000, 0, True, "ok"),  # 0,3%: "menos de 1%", nunca "1%"
        (2_397_000, 79, False, "ok"),  # 79,9%
        (2_400_000, 80, False, "warning"),
        (2_999_700, 99, False, "warning"),  # 99,99%: o piso
        (3_000_000, 100, False, "economy"),
        (3_449_999, 100, False, "economy"),
        (3_450_000, 100, False, "paused"),  # 115%
    ],
)
def test_meter_rounding_and_states(db, micro, percent, tiny, state) -> None:
    account = company(db, "pro")
    spent(db, account, micro)
    found = meter(db, account)
    assert (found["percent"], found["tiny"], found["state"]) == (percent, tiny, state)


def test_free_pauses_at_100_and_an_allowance_of_zero_is_paused(db) -> None:
    free = company(db, "free")
    spent(db, free, FREE - 1)
    assert meter(db, free)["state"] == "warning"
    spent(db, free, 1)
    found = meter(db, free)
    assert (found["percent"], found["state"], found["economyReserve"]) == (100, "paused", None)
    assert found["paused"] == ["chat", "voice"]

    zero = company(db, "studio", email="zero@example.com")
    zero.workspace.ai_allowance_micro_usd = 0
    db.commit()
    found = meter(db, zero)
    assert (found["percent"], found["state"], found["tiny"]) == (100, "paused", False)


def test_allowance_override_and_bonus(db) -> None:
    account = company(db, "pro")
    spent(db, account, 1_000_000)
    assert meter(db, account)["percent"] == 33
    account.workspace.ai_allowance_micro_usd = 2_000_000  # uma conta da equipe, com o valor dela
    db.commit()
    assert meter(db, account)["percent"] == 50
    counter = row(db, account)
    counter.bonus_micro_usd = 2_000_000  # um pacote do mês (quando existir)
    db.commit()
    assert meter(db, account)["percent"] == 25
    assert spend.limits_for(db, account.workspace_id, "pro", bonus=2_000_000) == (4_000_000, 4_600_000)
    account.workspace.ai_allowance_micro_usd = -5  # negativo vale 0 (mais o bônus)
    db.commit()
    assert spend.limits_for(db, account.workspace_id, "pro") == (0, 0)


def test_meter_parts_sum_to_the_percent_and_to_100_when_full(db) -> None:
    account = company(db, "pro")
    spent(db, account, 918_000, "chat")  # 30,6%
    spent(db, account, 18_000, "voice")  # 0,6%
    spent(db, account, 6_000, "documents")  # 0,2%
    found = meter(db, account)
    assert found["percent"] == 31
    parts = {part["key"]: part for part in found["parts"]}
    assert [part["key"] for part in found["parts"]] == ["chat", "voice", "documents", "site"]
    assert sum(part["percent"] for part in found["parts"]) == 31
    assert parts["documents"] == {"key": "documents", "percent": 0, "tiny": True}
    assert parts["site"] == {"key": "site", "percent": 0, "tiny": False}

    spent(db, account, 2_300_000, "chat")  # 107%: modo econômico
    found = meter(db, account)
    assert found["state"] == "economy" and found["percent"] == 100
    assert sum(part["percent"] for part in found["parts"]) == 100


def test_free_parts_outside_the_plan_are_null_unless_used(db) -> None:
    free = company(db, "free")
    spent(db, free, 10_000, "chat")
    parts = {part["key"]: part["percent"] for part in meter(db, free)["parts"]}
    assert parts == {"chat": 20, "voice": 0, "documents": None, "site": None}
    spent(db, free, 5_000, "documents")  # gasto de quando era Pro (troca de plano no meio do mês)
    parts = {part["key"]: part["percent"] for part in meter(db, free)["parts"]}
    assert parts["documents"] == 10 and parts["site"] is None


def test_economy_reserve_and_what_pauses(db) -> None:
    account = company(db, "pro")
    spent(db, account, 3_180_000)  # 40% da reserva de 15% (450 mil)
    found = meter(db, account)
    assert (found["state"], found["economyReserve"], found["paused"]) == ("economy", 40, ["site"])
    spent(db, account, 270_000)
    found = meter(db, account)
    assert (found["state"], found["economyReserve"], found["paused"]) == (
        "paused", None, ["chat", "voice", "documents", "site"]
    )


def test_carousels_count_apart_in_the_studio(db) -> None:
    studio = company(db, "studio")
    quota.consume(db, studio.workspace_id, "carousels", 7, plan="studio", now=NOW)
    quota.consume(db, studio.workspace_id, "carousels_premium", 2, plan="studio", now=NOW)
    db.commit()
    assert meter(db, studio)["carousels"] == {"used": 7, "limit": 20, "premiumUsed": 2, "premiumLimit": 5}
    assert meter(db, studio)["percent"] == 0  # nenhum carrossel enche a lua
    pro = company(db, "pro", email="pro@example.com")
    assert meter(db, pro)["carousels"] is None
    studio.plan = "pro"  # desceu de plano no meio do mês: o uso do mês continua aparecendo
    db.commit()
    assert meter(db, studio)["carousels"] == {"used": 7, "limit": 0, "premiumUsed": 2, "premiumLimit": 0}


def test_fills_around_only_with_the_guards(db) -> None:
    account = company(db, "pro", created=sp(2026, 10, 1))
    spent(db, account, 1_200_000)  # 40% em 10 dias: enche no dia ~26, antes de renovar
    assert meter(db, account, now=sp(2026, 11, 11))["fillsAround"] == "2026-11-26"
    assert meter(db, account, now=sp(2026, 11, 4))["fillsAround"] is None  # menos de 5 dias no mês
    assert meter(db, account, now=sp(2026, 11, 26))["fillsAround"] is None  # no ritmo, só enche em dezembro

    new = company(db, "pro", email="nova@example.com", created=sp(2026, 11, 9))
    spent(db, new, 1_200_000)
    assert meter(db, new, now=sp(2026, 11, 12))["fillsAround"] is None  # cadastro há 3 dias
    assert meter(db, new, now=sp(2026, 11, 15))["fillsAround"] == "2026-11-24"

    low = company(db, "pro", email="pouco@example.com")
    spent(db, low, 600_000)  # 20%: abaixo de 30%, sem previsão
    assert meter(db, low, now=sp(2026, 11, 11))["fillsAround"] is None


def test_site_read_line(db) -> None:
    pro = company(db, "pro")
    assert meter(db, pro)["siteRead"] == {"firstIsFree": True, "inPlan": True, "percent": 5}
    quota.consume(db, pro.workspace_id, "site_reads", plan="pro", now=sp(2026, 10, 5))  # leu no mês passado
    db.commit()
    assert meter(db, pro)["siteRead"] == {"firstIsFree": False, "inPlan": True, "percent": 5}
    studio = company(db, "studio", email="studio@example.com")
    assert meter(db, studio)["siteRead"]["percent"] == 3
    free = company(db, "free", email="gratis@example.com")
    assert meter(db, free)["siteRead"] == {"firstIsFree": True, "inPlan": True, "percent": None}
    quota.consume(db, free.workspace_id, "site_reads", plan="free", now=NOW)
    db.commit()
    assert meter(db, free)["siteRead"] == {"firstIsFree": False, "inPlan": False, "percent": None}


def _walk(value, path="meter"):
    if isinstance(value, dict):
        for key, item in value.items():
            assert not FORBIDDEN_KEY.search(key), f"{path}.{key}"
            yield from _walk(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _walk(item, f"{path}[{index}]")
    else:
        yield path, value


def assert_no_money(found: dict) -> None:
    assert set(found) == {
        "plan", "period", "resetsOn", "percent", "tiny", "state", "economyReserve", "parts", "paused", "carousels",
        "fillsAround", "siteRead", "demo",
    }
    for path, value in _walk(found):
        if isinstance(value, (int, float)) and not isinstance(value, bool) and ".carousels." not in path:
            assert 0 <= value <= 100, path


@pytest.mark.parametrize("plan", ["free", "pro", "studio"])
def test_meter_never_shows_money(db, plan) -> None:
    account = company(db, plan)
    for micro in (0, 1, 250_000, 6_000_000):
        spent(db, account, micro, "chat")
        spent(db, account, micro, "creation")
        found = meter(db, account)
        assert_no_money(found)
        assert str(plans.PLAN_ALLOWANCE_MICRO_USD[plan]) not in str(found)


def test_meter_follows_plan_changes(db) -> None:
    account = company(db, "pro")
    spent(db, account, 2_700_000)  # 90% do Pro
    assert (meter(db, account)["percent"], meter(db, account)["state"]) == (90, "warning")
    account.plan = "studio"
    db.commit()
    assert (meter(db, account)["percent"], meter(db, account)["state"]) == (51, "ok")
    account.plan = "free"
    db.commit()
    assert (meter(db, account)["percent"], meter(db, account)["state"]) == (100, "paused")


def test_enforcement_switch_off_shows_but_never_pauses(db, monkeypatch) -> None:
    account = company(db, "pro")
    spent(db, account, 3_600_000)  # 120%
    monkeypatch.setattr(settings, "usage_meter_enforced", False)
    found = meter(db, account)
    # Nada está pausado, então a tela nunca pode dizer "mês cheio": o estado para em "warning" e a porcentagem em 99.
    assert (found["percent"], found["state"], found["paused"], found["economyReserve"]) == (99, "warning", [], None)
    assert sum(part["percent"] for part in found["parts"]) == 99
    assert_no_money(found)
    assert spend.mode(db, account.workspace_id, "pro") == "normal"
    [alert] = spend.alerts(db, account.workspace_id, "pro", now=NOW)
    assert (alert.key, alert.percent) == ("usage_warning:spend", 99)
    monkeypatch.setattr(settings, "usage_meter_enforced", True)
    assert spend.mode(db, account.workspace_id, "pro", now=NOW) == "stop"
    found = meter(db, account)
    assert (found["percent"], found["state"]) == (100, "paused")  # ligado de novo, o valor de verdade volta


@pytest.mark.parametrize(
    ("micro", "percent", "state"),
    [
        (2_400_000, 80, "warning"),  # abaixo de cheio, nada muda com o interruptor desligado
        (2_999_999, 99, "warning"),
        (3_000_000, 99, "warning"),  # cheio: seria "economy" e 100
        (3_450_000, 99, "warning"),  # no teto: seria "paused" e 100
        (9_000_000, 99, "warning"),
    ],
)
def test_enforcement_off_caps_the_shown_percent_at_99(db, monkeypatch, micro, percent, state) -> None:
    account = company(db, "pro")
    spent(db, account, micro * 2 // 3, "chat")
    spent(db, account, micro - micro * 2 // 3, "voice")
    monkeypatch.setattr(settings, "usage_meter_enforced", False)
    found = meter(db, account)
    assert (found["percent"], found["state"], found["paused"], found["economyReserve"]) == (percent, state, [], None)
    assert sum(part["percent"] for part in found["parts"]) == percent  # as partes continuam somando a lua
    if micro >= PRO:
        assert found["fillsAround"] is None  # já encheu: nenhuma previsão de "enche por volta de"
    [month] = spend.months_out(db, account)
    assert month["percent"] == percent  # o "baixar meus dados" mostra o mesmo que a tela

    free = company(db, "free", email="gratis@example.com")
    spent(db, free, FREE)
    assert (meter(db, free)["percent"], meter(db, free)["state"]) == (99, "warning")
    zero = company(db, "studio", email="zero@example.com")
    zero.workspace.ai_allowance_micro_usd = 0
    db.commit()
    assert (meter(db, zero)["percent"], meter(db, zero)["state"]) == (99, "warning")


def test_mode_follows_the_settled_spend(db) -> None:
    account = company(db, "pro")
    assert spend.mode(db, account.workspace_id, "pro", now=NOW) == "normal"
    spent(db, account, PRO)
    assert spend.mode(db, account.workspace_id, "pro", now=NOW) == "economy"
    spent(db, account, PRO * 15 // 100)
    assert spend.mode(db, account.workspace_id, "pro", now=NOW) == "stop"
    assert spend.mode(db, account.workspace_id, "pro", now=sp(2026, 12, 1, 0, 1)) == "normal"  # lua nova


# ---------- a admissão ----------

def admit(bind, account, *, task="owner_chat", hold=100_000, economy_hold=None, prefer="auto", escalated=False,
          now=NOW) -> spend.Ticket:
    return spend.admit(
        bind, workspace_id=account.workspace_id, plan=account.plan, task=task, escalated=escalated, normal_hold=hold,
        economy_hold=economy_hold, prefer=prefer, now=now,
    )


def test_admit_normal_below_the_allowance_and_release(db, bind) -> None:
    account = company(db, "pro")
    ticket = admit(bind, account, hold=144_000)
    assert (ticket.mode, ticket.hold_micro, ticket.period) == ("normal", 144_000, PERIOD)
    counter = row(db, account)
    assert counter.reserved_micro_usd == 144_000 and counter.reserved_until > NOW
    assert meter(db, account)["percent"] == 0  # a reserva não aparece na lua
    spend.release(bind, ticket)
    assert row(db, account).reserved_micro_usd == 0


def test_admit_switches_to_economy_at_100_percent(db, bind) -> None:
    account = company(db, "pro")
    spent(db, account, PRO)
    ticket = admit(bind, account, hold=144_000, economy_hold=5_200)
    assert (ticket.mode, ticket.hold_micro) == ("economy", 5_200)
    spend.release(bind, ticket)
    # Quem já montou o pedido para o econômico (a conversa do dono) vai direto para ele.
    assert admit(bind, account, hold=144_000, economy_hold=5_200, prefer="economy").mode == "economy"
    # Abaixo do incluído, a reserva viva de outra chamada também empurra para o econômico (perto da linha).
    other = company(db, "pro", email="outra@example.com")
    spent(db, other, PRO - 100_000)
    first = admit(bind, other, hold=144_000, economy_hold=5_200)
    assert first.mode == "normal"
    assert admit(bind, other, hold=144_000, economy_hold=5_200).mode == "economy"


def test_admit_refuses_paused_tasks_and_escalations_in_economy(db, bind) -> None:
    account = company(db, "pro")
    spent(db, account, PRO + 1)
    for task, escalated in (("site_read", False), ("deep_think", False), ("customer_reply", True), ("doc_extract", True)):
        with pytest.raises(spend.UsagePaused) as raised:
            admit(bind, account, task=task, escalated=escalated)
        assert (raised.value.reason, raised.value.usage_state, raised.value.period) == ("economy", "economy", PERIOD)
    assert row(db, account).reserved_micro_usd == 0  # nada ficou reservado
    # A primeira leitura de quem não está no econômico passa; os carrosséis nem passam por aqui (creation).
    assert admit(bind, account, task="customer_reply").mode == "economy"


def test_admit_stops_at_the_hard_cap_and_free_stops_at_100(db, bind) -> None:
    account = company(db, "pro")
    cap = PRO * 115 // 100
    spent(db, account, cap - 50_000)
    assert admit(bind, account, hold=40_000).mode == "economy"
    # A segunda ainda entra (assentado + reservas vivas abaixo do teto); a terceira, não: as duas em curso seguram o
    # resto. Isso é "ocupado", nunca "o mês acabou": o gasto assentado (a lua) ainda está no modo econômico.
    assert admit(bind, account, hold=40_000).mode == "economy"
    with pytest.raises(spend.UsageBusy):
        admit(bind, account, hold=40_000)
    assert row(db, account).reserved_micro_usd == 80_000  # a recusada não reservou nada
    assert spend.mode(db, account.workspace_id, "pro", now=NOW) == "economy"
    with pytest.raises(spend.UsagePaused) as raised:
        admit(bind, account, task="site_read")
    assert raised.value.reason == "economy"  # o gasto assentado ainda está no modo econômico
    spent(db, account, 50_000)  # chegou ao teto
    for task in ("owner_chat", "site_read"):
        with pytest.raises(spend.UsagePaused) as raised:
            admit(bind, account, task=task, hold=40_000)
        assert raised.value.reason == "stop"  # no teto, a pausa é do mês inteiro
    assert "inclusive o modo econômico" in raised.value.message
    assert spend.mode(db, account.workspace_id, "pro", now=NOW) == "stop"

    free = company(db, "free", email="gratis@example.com")
    spent(db, free, FREE - 1)
    assert admit(bind, free, hold=5_200).mode == "normal"
    with pytest.raises(spend.UsageBusy):
        admit(bind, free, hold=5_200)  # o Grátis não tem modo econômico; com 99% assentados, isso é "ocupado"
    spent(db, free, 1)  # a chamada em curso assentou: agora, sim, o mês grátis acabou
    with pytest.raises(spend.UsagePaused) as raised:
        admit(bind, free, hold=5_200)
    assert raised.value.reason == "stop" and raised.value.message.startswith("O uso grátis de novembro acabou.")


@pytest.mark.parametrize("plan", ["pro", "studio"])
def test_the_economy_band_has_no_dead_zone_before_the_pause(db, bind, plan) -> None:
    """Enquanto a lua diz "modo econômico", uma chamada sozinha sempre entra, mesmo que a reserva dela não caiba
    inteira até o teto; quando a admissão recusa com o mês cheio, a lua já diz "pausado". (Antes, de `teto - reserva`
    até o teto, a lua dizia "modo econômico" e toda chamada era recusada com "o mês acabou", para sempre.)"""
    account = company(db, plan)
    allowance = plans.PLAN_ALLOWANCE_MICRO_USD[plan]
    cap = allowance * 115 // 100
    hold = spend.hold_micro("owner_chat", "claude-haiku-5-5", 4_000)  # 5.200: a conversa no modo econômico
    spent(db, account, cap - hold + 1)  # a reserva já não cabe inteira
    answered = 0
    while True:
        state = meter(db, account)["state"]
        try:
            ticket = admit(bind, account, hold=144_000, economy_hold=hold, prefer="economy")
        except spend.UsagePaused as exc:
            assert (exc.reason, state) == ("stop", "paused")  # a recusa e a lua dizem a mesma coisa
            break
        assert (state, ticket.mode) == ("economy", "economy")
        spent(db, account, 400)  # uma resposta curta no Haiku
        spend.release(bind, ticket)
        answered += 1
        assert answered < 100
    assert answered == 13  # 5.199 micro-dólares de espaço, 400 por resposta
    assert row(db, account).counted_micro_usd == cap + 1  # passou do teto só pelo custo da última chamada
    assert row(db, account).reserved_micro_usd == 0


def test_a_refusal_caused_only_by_calls_in_flight_is_busy_not_month_over(db, bind) -> None:
    """Uma leitura do site em curso (reserva de 24% da lua do Pro) com a lua em 90%: a conversa montada para o modelo
    normal não cabe até o teto. A lua não mudou: é "ocupado", não "o uso de novembro acabou"."""
    account = company(db, "pro")
    spent(db, account, PRO * 90 // 100)
    reading = admit(bind, account, task="site_read", hold=720_000)
    assert reading.mode == "normal"
    with pytest.raises(spend.UsageBusy):
        admit(bind, account, hold=144_000, prefer="normal")
    with pytest.raises(spend.UsageBusy):
        admit(bind, account, task="site_read", hold=720_000)  # nem "modo econômico": o assentado está em 90%
    assert meter(db, account)["state"] == "warning"
    spend.release(bind, reading)
    assert admit(bind, account, hold=144_000, prefer="normal").mode == "normal"


def test_forced_normal_fits_up_to_the_cap(db, bind) -> None:
    account = company(db, "pro")
    spent(db, account, PRO)  # quem montou o pedido para o modelo normal (a rota leu o mês antes de encher)
    ticket = admit(bind, account, hold=144_000, prefer="normal")
    assert ticket.mode == "normal"
    spend.release(bind, ticket)
    spent(db, account, PRO * 15 // 100 - 100_000)
    # O modelo normal já não cabe até o teto, mas o mês não acabou (a lua diz "modo econômico"): a resposta é "tenta
    # de novo", e a nova tentativa já sai montada para o econômico.
    with pytest.raises(spend.UsageBusy):
        admit(bind, account, hold=144_000, prefer="normal")
    assert admit(bind, account, hold=144_000, economy_hold=5_200, prefer="economy").mode == "economy"


def test_stale_holds_expire(db, bind) -> None:
    account = company(db, "pro")
    spent(db, account, PRO - 100_000)
    assert admit(bind, account, hold=150_000).mode == "normal"  # uma chamada que caiu sem soltar a reserva
    assert admit(bind, account, hold=150_000).mode == "economy"
    later = NOW + spend.HOLD_TTL + timedelta(seconds=1)
    ticket = admit(bind, account, hold=150_000, now=later)
    assert ticket.mode == "normal"  # a reserva velha não conta mais
    assert row(db, account).reserved_micro_usd == 150_000


def test_release_never_goes_below_zero(db, bind) -> None:
    account = company(db, "pro")
    ticket = admit(bind, account, hold=10_000)
    spend.release(bind, ticket)
    spend.release(bind, ticket)  # duas vezes: fica em zero
    assert row(db, account).reserved_micro_usd == 0
    spend.release(bind, spend.Ticket(987_654, PERIOD, "normal", 10_000, NOW))  # sem linha: nada acontece
    spend.release(None, ticket)  # banco nenhum: nunca levanta


def test_hold_follows_the_model_price() -> None:
    assert spend.hold_micro("owner_chat", "claude-sonnet-5-5", 8_000) == 144_000
    assert spend.hold_micro("owner_chat", "claude-haiku-5-5", 4_000) == 5_200
    assert spend.hold_micro("customer_reply", "claude-sonnet-5-5", 2_000) == 44_000
    assert spend.hold_micro("doc_extract", "claude-haiku-5-5", 2_000) == 7_400
    assert spend.hold_micro("site_read", "claude-opus-5-5", 8_000) == 720_000
    assert spend.hold_micro("owner_chat", "modelo-do-ambiente", 8_000) == spend.UNPRICED_HOLD_MICRO_USD


def test_simultaneous_admissions_never_pass_the_cap(session_factory) -> None:
    hold = 100_000
    with session_factory() as db:
        account = company(db, "pro")
        spent(db, account, PRO - 3 * hold)
        wid = account.workspace_id
    bind = session_factory.kw["bind"]
    modes: list[str] = []
    paused: list[str] = []
    errors: list[BaseException] = []
    start = threading.Barrier(12)

    def ask() -> None:
        try:
            start.wait()
            for _ in range(4):
                try:
                    ticket = spend.admit(
                        bind, workspace_id=wid, plan="pro", task="customer_reply", normal_hold=hold, now=NOW
                    )
                except spend.UsagePaused as exc:
                    paused.append(exc.reason)
                    continue
                except spend.UsageBusy:
                    paused.append("busy")
                    continue
                with session_factory() as db:
                    # Cada chamada custa exatamente a reserva dela.
                    spend.add_cost(db, workspace_id=wid, period=ticket.period, category="chat", micro_usd=hold, now=NOW)
                    db.commit()
                spend.release(bind, ticket)
                modes.append(ticket.mode)
        except BaseException as exc:  # noqa: BLE001 - o teste mostra qualquer falha da thread
            errors.append(exc)

    workers = [threading.Thread(target=ask) for _ in range(12)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=120)

    assert errors == []
    assert len(modes) + len(paused) == 48 and set(paused) <= {"stop", "busy"}
    cap = PRO * 115 // 100
    with session_factory() as db:
        counter = db.scalar(select(WorkspaceSpendCounter).where(WorkspaceSpendCounter.workspace_id == wid))
        # Nunca passa do teto por mais que o custo de uma chamada (a última a entrar, ainda abaixo dele).
        assert cap <= counter.counted_micro_usd < cap + hold
        assert counter.reserved_micro_usd == 0
        # Sem zona morta: quando nada mais entra, a lua já diz "pausado" (e não "modo econômico").
        assert spend.mode(db, wid, "pro", now=NOW) == "stop"
    # As chamadas no normal nunca passam do incluído mais uma reserva.
    assert PRO - 3 * hold + modes.count("normal") * hold < PRO + hold
    assert modes.count("economy") >= 1 and "stop" in paused


# ---------- avisos e frases ----------

def test_alerts_at_80_100_and_pause_with_distinct_keys(db) -> None:
    pro = company(db, "pro")
    wid = pro.workspace_id
    assert spend.alerts(db, wid, "pro", now=NOW) == []
    spent(db, pro, 2_400_000)
    [warning] = spend.alerts(db, wid, "pro", now=NOW)
    assert (warning.key, warning.kind, warning.severity, warning.metric, warning.percent) == (
        "usage_warning:spend", "usage_warning", "tip", "spend", 80
    )
    assert warning.title == "Já usamos 80% do mês"
    assert warning.body == (
        "Renova em 1º de dezembro. Se encher antes, eu sigo no modo econômico. Os detalhes ficam na lua, ao lado da "
        "caixa de mensagem."
    )
    assert (warning.action_label, warning.action_href) == ("Ver planos", "/planos")
    spent(db, pro, 600_000)
    [full] = spend.alerts(db, wid, "pro", now=NOW)
    assert (full.key, full.kind, full.severity, full.title) == (
        "usage_limit:spend", "usage_limit", "warning", "O mês encheu: modo econômico"
    )
    assert full.body == (
        "Sigo respondendo de um jeito mais simples até 1º de dezembro, e ler o site de novo fica para lá. Para seguir "
        "com tudo agora, veja os planos."
    )
    spent(db, pro, 450_000)
    [stop] = spend.alerts(db, wid, "pro", now=NOW)
    assert (stop.key, stop.title) == ("usage_limit:spend_paused", "Pausei as respostas até 1º de dezembro")
    assert stop.body == (
        "O uso deste mês acabou, inclusive o modo econômico. Seus dados, lembretes e avisos continuam aqui. Para voltar "
        "agora, veja os planos."
    )
    assert spend.alerts(db, wid, "pro", now=sp(2026, 12, 1, 9)) == []  # o mês virou: os avisos se resolvem

    studio = company(db, "studio", email="studio@example.com")
    spent(db, studio, STUDIO)
    [full] = spend.alerts(db, studio.workspace_id, "studio", now=NOW)
    assert full.body == "Sigo respondendo de um jeito mais simples até 1º de dezembro, e ler o site de novo fica para lá."

    free = company(db, "free", email="gratis@example.com")
    spent(db, free, 40_000)
    [warning] = spend.alerts(db, free.workspace_id, "free", now=NOW)
    assert "Se encher antes, eu paro até lá." in warning.body
    assert (warning.action_label, warning.action_href) == ("Conhecer o Pro", "/planos?plano=pro")
    spent(db, free, 10_000)
    [free_full] = spend.alerts(db, free.workspace_id, "free", now=NOW)
    assert (free_full.key, free_full.title, free_full.body) == (
        "usage_limit:spend", "O uso grátis do mês acabou", "Eu volto no dia 1º de dezembro. No Pro, o mês tem bem mais espaço."
    )


def test_messages_speak_as_luvela_without_money() -> None:
    assert spend.stop_message("pro", PERIOD) == (
        "O uso de novembro acabou, inclusive o modo econômico. Eu volto a responder no dia 1º de dezembro; no Studio, o "
        "mês tem quase o dobro de espaço."
    )
    assert spend.stop_message("studio", PERIOD) == (
        "O uso de novembro acabou, inclusive o modo econômico. Eu volto a responder no dia 1º de dezembro."
    )
    assert spend.stop_message("free", "2026-12") == (
        "O uso grátis de dezembro acabou. Eu volto no dia 1º de janeiro; no Pro, o mês tem bem mais espaço."
    )
    assert spend.economy_message("site_read", PERIOD) == (
        "Ler o site de novo fica para 1º de dezembro: o mês encheu e eu estou no modo econômico. O que eu já sei "
        "continua no Cérebro."
    )
    assert plans.fair_use_message(PERIOD) == (
        "Chegamos ao limite de uso justo deste mês. Volta ao normal no dia 1º de dezembro."
    )
    assert plans.SITE_REREAD_PRO_ONLY == "Ler o site de novo faz parte do plano Pro."
    texts = [
        *(spend.stop_message(plan, PERIOD) for plan in ("free", "pro", "studio")),
        *(spend.economy_message(task, PERIOD) for task in ("site_read", "deep_think")),
        plans.fair_use_message(PERIOD),
        plans.SITE_REREAD_PRO_ONLY,
        *(plans.limit_message(metric, "studio", period=PERIOD) for metric in quota.METRICS),
    ]
    for text_value in texts:
        assert not FORBIDDEN_WORDS.search(text_value), text_value


@pytest.mark.parametrize("plan", ["free", "pro", "studio"])
def test_alert_texts_have_no_forbidden_words(db, plan) -> None:
    account = company(db, plan)
    allowance = plans.PLAN_ALLOWANCE_MICRO_USD[plan]
    for target in (allowance * 80 // 100, allowance, allowance * 115 // 100):
        current = row(db, account)
        spent(db, account, target - (current.counted_micro_usd if current else 0))
        for alert in spend.alerts(db, account.workspace_id, plan, now=NOW):
            for text_value in (alert.title, alert.body, alert.action_label):
                assert not FORBIDDEN_WORDS.search(text_value), text_value


def test_usage_vs_previous_in_the_catalog() -> None:
    catalog = plans.catalog()
    assert {plan["id"]: plan["usageVsPrevious"] for plan in catalog["plans"]} == {
        "free": None, "pro": None, "studio": 1.75,
    }
    assert catalog["meters"] == ["carousels"]
    for plan in catalog["plans"]:
        assert "allowance" not in str(plan).lower() and str(plans.PLAN_ALLOWANCE_MICRO_USD[plan["id"]]) not in str(plan)


def test_workspace_spend_counter_is_a_company_table(db) -> None:
    account = company(db, "pro")
    spent(db, account, 10)
    assert db.get(Workspace, account.workspace_id) is not None
    assert row(db, account).workspace_id == account.workspace_id
