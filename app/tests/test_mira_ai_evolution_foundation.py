"""A fundação da IA que evolui (docs/MIRA_IA_EVOLUCAO.md): tudo que gasta IA sem ninguém esperando nasce desligado, a
origem de cada chamada vai para o registro de uso, as ações da noite são sempre cartão e os contratos que a equipe
implementa existem com a assinatura combinada. Sem rede: a IA é um cliente falso."""

import inspect
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError
from sqlalchemy import select

from app.core.config import Settings, production_warnings, settings
from app.models.ai_usage import AIUsage
from app.models.learning import LearningRun
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.services.business import actions, ai_budget, ai_router, batches, learning, pricing, rede
from app.tests.business_support import ai_response, fake_ai
from app.tests.mira_phase1_support import make_company
from app.utils.datetime_utils import now_utc

ROOT = Path(__file__).resolve().parents[2]
NEW_VARIABLES = (
    "AI_BACKGROUND_ENABLED",
    "ANTHROPIC_BACKGROUND_API_KEY",
    "AI_MONTHLY_BUDGET_USD",
    "AI_BUDGET_WARN_PERCENT",
    "AI_BUDGET_SOFT_STOP_PERCENT",
    "AI_BUDGET_HARD_STOP_PERCENT",
    "AI_BACKGROUND_DAILY_CAP_USD_FREE",
    "AI_BACKGROUND_DAILY_CAP_USD_PRO",
    "AI_BACKGROUND_DAILY_CAP_USD_STUDIO",
    "AI_BATCH_POLL_MINUTES",
    "AI_CACHE_SHARED_TTL",
    "AI_CACHE_COMPANY_1H_TASKS",
    "AI_ADVISOR_TASKS",
    "AI_ADVISOR_MODEL",
    "AI_ADVISOR_MAX_USES",
    "AI_ADVISOR_MAX_TOKENS",
    "AI_ADVISOR_CACHE_TTL",
    "AI_CUSTOMER_REPLY_CASCADE",
    "MIRA_LEARNING_ENABLED",
    "MIRA_SLEEP_ENABLED",
    "MIRA_WEEKLY_SUMMARY_ENABLED",
    "MIRA_SLEEP_WORKSPACE_ALLOWLIST",
    "MIRA_SLEEP_MAX_ITEMS_PER_NIGHT",
    "MIRA_SLEEP_MAX_COST_USD_PER_NIGHT",
    "MIRA_NETWORK_ENABLED",
    "MIRA_NETWORK_MIN_WORKSPACES",
    "MIRA_NETWORK_MAX_COST_USD_PER_WEEK",
)


# ---------- interruptores e tetos ----------

def test_everything_that_spends_in_the_background_starts_off() -> None:
    defaults = Settings(_env_file=None)
    assert defaults.ai_background_enabled is False and defaults.ai_background_active is False
    assert (defaults.mira_learning_enabled, defaults.mira_sleep_enabled, defaults.mira_weekly_summary_enabled) == (
        False, False, False
    )
    assert defaults.mira_network_enabled is False
    assert defaults.ai_advisor_tasks == "" and defaults.ai_advisor_task_set == frozenset()
    assert (defaults.ai_advisor_model, defaults.ai_advisor_max_uses, defaults.ai_advisor_max_tokens) == (
        "claude-sonnet-5-5", 1, ai_router.ADVISOR_MIN_MAX_TOKENS
    )
    assert defaults.ai_advisor_cache_ttl == "" and defaults.ai_customer_reply_cascade is True
    assert (defaults.ai_cache_shared_ttl, defaults.ai_cache_company_1h_task_set) == ("1h", frozenset({"customer_reply"}))
    assert defaults.ai_monthly_budget_micro_usd == 0  # sem valor até o Luiz decidir (o segundo plano não roda sem ele)
    assert (defaults.ai_budget_warn_percent, defaults.ai_budget_soft_stop_percent, defaults.ai_budget_hard_stop_percent) == (
        80, 100, 120
    )
    assert [defaults.background_daily_cap_micro_usd(plan) for plan in ("free", "pro", "studio", None)] == [
        20_000, 250_000, 400_000, 20_000
    ]
    assert (defaults.mira_sleep_max_items_per_night, defaults.mira_sleep_max_cost_usd_per_night) == (500, 2.0)
    assert defaults.ai_batch_poll_minutes == 5
    # Nos testes (e no app sem a chave), a noite e a Rede nunca rodam.
    assert not learning.sleep_enabled() and not learning.sleep_ai_enabled() and not learning.weekly_summary_enabled()
    assert not rede.network_enabled() and not rede.network_ai_enabled()


def test_switches_need_the_master_key_and_the_background_key(monkeypatch) -> None:
    monkeypatch.setattr(settings, "mira_sleep_enabled", True)
    assert not learning.sleep_enabled()  # sem a chave mestra do aprendizado, nada
    monkeypatch.setattr(settings, "mira_learning_enabled", True)
    assert learning.sleep_enabled() and not learning.sleep_ai_enabled()  # as regras sim; a IA não
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    assert not learning.sleep_ai_enabled()  # sem a chave da API, nenhuma IA
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste")
    assert learning.sleep_ai_enabled()
    monkeypatch.setattr(settings, "mira_network_enabled", True)
    assert rede.network_enabled() and rede.network_ai_enabled()
    monkeypatch.setattr(settings, "mira_weekly_summary_enabled", True)
    assert learning.weekly_summary_enabled()


def test_background_key_never_works_without_the_main_key(monkeypatch) -> None:
    monkeypatch.setenv("ANTHROPIC_BACKGROUND_API_KEY", "chave-do-segundo-plano")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    alone = Settings(_env_file=None)
    assert (alone.background_api_key, alone.background_key_slot) == ("", "main")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-principal")
    both = Settings(_env_file=None)
    assert (both.background_api_key, both.background_key_slot) == ("chave-do-segundo-plano", "background")
    monkeypatch.setenv("ANTHROPIC_BACKGROUND_API_KEY", "")
    main = Settings(_env_file=None)
    assert (main.background_api_key, main.background_key_slot) == ("chave-principal", "main")


def test_network_minimum_never_goes_below_five_and_lists_are_parsed(monkeypatch) -> None:
    monkeypatch.setenv("MIRA_NETWORK_MIN_WORKSPACES", "2")
    monkeypatch.setenv("MIRA_SLEEP_WORKSPACE_ALLOWLIST", " 3, x , 7,,")
    monkeypatch.setenv("AI_ADVISOR_TASKS", "customer_reply, owner_chat")
    custom = Settings(_env_file=None)
    assert custom.network_min_workspaces == 5
    assert custom.mira_sleep_allowlist == frozenset({3, 7})
    assert custom.ai_advisor_task_set == frozenset({"customer_reply", "owner_chat"})
    monkeypatch.setattr(settings, "mira_network_min_workspaces", 1)
    assert rede.min_workspaces() == 5
    monkeypatch.setattr(settings, "mira_network_min_workspaces", 20)
    assert rede.min_workspaces() == 20


@pytest.mark.parametrize(("name", "value"), [("AI_CACHE_SHARED_TTL", "2h"), ("AI_ADVISOR_CACHE_TTL", "1d")])
def test_cache_durations_are_checked(monkeypatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_env_example_lists_every_new_variable() -> None:
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    names = {line.split("=", 1)[0] for line in text.splitlines() if "=" in line and not line.startswith("#")}
    assert set(NEW_VARIABLES) <= names
    assert "AI_BACKGROUND_ENABLED=false" in text and "MIRA_NETWORK_ENABLED=false" in text and "AI_ADVISOR_TASKS=\n" in text


def test_production_warns_about_background_ai_without_its_own_key_and_about_the_advisor() -> None:
    base = {"_env_file": None, "app_env": "production"}
    assert not any("AI_BACKGROUND" in w or "AI_ADVISOR" in w for w in production_warnings(Settings(**base)))
    warned = production_warnings(Settings(**base, ai_background_enabled=True))
    assert any("ANTHROPIC_BACKGROUND_API_KEY" in message for message in warned)
    separate = production_warnings(Settings(**base, ai_background_enabled=True, anthropic_background_api_key="k"))
    assert not any("ANTHROPIC_BACKGROUND_API_KEY" in message for message in separate)
    assert any("AI_ADVISOR_TASKS" in message for message in production_warnings(Settings(**base, ai_advisor_tasks="owner_chat")))


# ---------- o roteador ----------

@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


def test_night_and_network_tasks_have_their_own_routes() -> None:
    sleep = ai_router.route("sleep", plan="free")
    assert (sleep.tier, sleep.model, sleep.effort, sleep.max_tokens) == ("fast", "claude-haiku-5-5", "low", 4000)
    review = ai_router.route("rede_review")
    assert (review.tier, review.model, review.effort, review.max_tokens) == ("deep", "claude-opus-5-5", "medium", 16000)
    assert set(ai_router.CACHE_TTLS) == set(ai_router.ROUTES)  # toda tarefa tem a sua duração de cache


def test_cache_table_never_puts_one_hour_after_five_minutes() -> None:
    rank = {"1h": 0, "5m": 1}
    for task, layers in ai_router.CACHE_TTLS.items():
        marked = [rank[ttl] for ttl in layers if ttl is not None]
        assert marked == sorted(marked), task  # a API recusa uma marca de 1h depois de uma de 5 minutos
        assert all(ttl in (None, "5m", "1h") for ttl in layers), task


def test_every_valid_advisor_pair_is_priced() -> None:
    for executor, advisors in ai_router.VALID_ADVISORS.items():
        assert executor in pricing.PRICES, executor
        assert advisors and advisors <= set(pricing.PRICES), executor
    assert "claude-sonnet-5" not in ai_router.VALID_ADVISORS["claude-sonnet-5-5"]  # a API devolve 400 para esse par


def test_budget_error_is_free_and_friendly() -> None:
    error = ai_router.AIBudgetExceeded()
    assert isinstance(error, ai_router.AIUnavailable) and error.charged is False
    assert "limite de uso" in str(error) and "salvos" in str(error)


ECHO_SCHEMA = {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"], "additionalProperties": False}


class Echo(BaseModel):
    value: str


def _echo(**overrides):
    kwargs = {
        "system_fixed": "Regras fixas",
        "context": None,
        "messages": [{"role": "user", "content": "oi"}],
        "schema": ECHO_SCHEMA,
        "model_cls": Echo,
    }
    kwargs.update(overrides)
    return ai_router.run_structured("watch", **kwargs)


def test_each_usage_row_says_who_was_waiting(monkeypatch, db) -> None:
    wid = make_company(db, plan="pro").workspace_id
    db.commit()
    fake_ai(monkeypatch, ai_response({"value": "ok"}))
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 25.0)  # avaliação e segundo plano só rodam com orçamento

    _echo(db=db, workspace_id=wid)  # alguém esperando: o padrão
    _echo(db=db, workspace_id=wid, origin="eval")
    with ai_router.billing(db, workspace_id=wid, plan="pro", origin="background"):
        with pytest.raises(ai_router.AIBudgetExceeded):
            _echo()  # segundo plano com a chave mestra desligada (o padrão): o freio barra antes da API
        monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
        monkeypatch.setattr(settings, "ai_background_enabled", True)
        _echo()
    with pytest.raises(ValueError):
        _echo(db=db, workspace_id=wid, origin="cron")
    with pytest.raises(ValueError):
        ai_router.bill_to(db, workspace_id=wid, plan="pro", origin="cron")

    db.expire_all()
    rows = list(db.scalars(select(AIUsage).order_by(AIUsage.id)))
    assert [(row.origin, row.advisor_calls, row.advisor_cost_micro_usd, row.iterations) for row in rows] == [
        ("request", 0, 0, None),
        ("eval", 0, 0, None),
        ("background", 0, 0, None),
    ]


# ---------- ações e sinais ----------

def test_night_actions_are_always_cards_and_remember_their_run(db) -> None:
    wid = make_company(db).workspace_id
    run = LearningRun(id="run-1", workspace_id=wid, kind="sleep", run_date=now_utc().date(), as_of=now_utc())
    db.add(run)
    db.flush()
    payload = {"layer": "identity", "key": "hours.sun", "text": "Domingo: fechado", "quote": "domingo fechado"}

    card = actions.register(
        db, wid, thread_id=None, message_id=None, type="remember_fact", payload=payload, level="N2",
        idempotency_key="k-sleep", origin="sleep", run_id=run.id,
    ).action
    assert (card.origin, card.run_id, card.level, card.status) == ("sleep", "run-1", "N2", "pending")
    with pytest.raises(actions.ActionNotAllowed):
        actions.register(
            db, wid, thread_id=None, message_id=None, type="remember_fact", payload=payload, level="N3",
            idempotency_key="k-sleep-n3", origin="sleep",
        )
    with pytest.raises(actions.ActionNotAllowed):
        actions.register(
            db, wid, thread_id=None, message_id=None, type="create_reminder", payload={"title": "x"}, level="N3",
            idempotency_key="k-review-n3", origin="review",
        )
    with pytest.raises(ValueError):
        actions.register(
            db, wid, thread_id=None, message_id=None, type="remember_fact", payload=payload, level="N2",
            idempotency_key="k-bad", origin="cron",  # "whatsapp" virou origem válida na 0027
        )
    chat = actions.register(
        db, wid, thread_id=None, message_id=None, type="create_reminder", payload={"title": "Pagar"}, level="N3",
        idempotency_key="k-chat",
    ).action
    assert (chat.origin, chat.run_id) == ("chat", None)
    db.commit()
    assert {(a.origin, a.level) for a in db.scalars(select(MiraAction))} == {("sleep", "N2"), ("chat", "N3")}


def test_signals_keep_a_closed_topic_and_never_more_than_forty_characters(db) -> None:
    wid = make_company(db).workspace_id
    actions.record_signal(db, wid, kind="gap", reason="knowledge", value="horário de domingo", topic="hours.sun")
    actions.record_signal(db, wid, kind="feature_interest", value="ifood", topic="x" * 60)
    actions.record_signal(db, wid, kind="action_dismissed", reason="not_now")
    db.commit()
    assert [s.topic for s in db.scalars(select(MiraSignal).order_by(MiraSignal.id))] == ["hours.sun", "x" * 40, None]


# ---------- os contratos que a equipe implementa ----------

CONTRACTS = {
    pricing: {"call_cost": ["usage", "requested", "served", "batch", "advisor_model", "advisor_cache_ttl"]},
    ai_router: {
        "advisor_spec": ["task", "executor_model"],
        "advisor_tool": ["spec"],
        "merge_betas": ["groups"],
        "cache_ttls": ["task"],
        "assert_ttl_order": ["kwargs"],
        "batch_params": ["kwargs", "estimated_prompt_tokens"],
        "record_batch_usage": [
            "db", "workspace_id", "task", "model_requested", "effort", "message", "outcome", "prompt_version",
            "playbook_version", "latency_ms",
        ],
        "run_structured": ["task", "origin"],
        "billing": ["db", "workspace_id", "plan", "origin"],
    },
    ai_budget: {
        "month_period": ["now"],
        "add_spend": ["db", "micro_usd", "origin", "now"],
        "open_reservations_micro": ["db", "workspace_id"],
        "month_spent_micro": ["db", "now"],
        "level": ["db", "now"],
        "check": ["db", "task", "plan", "origin", "now"],
        "daily_cap_micro": ["plan", "workspace_cap_micro_usd"],
        "background_spent_today_micro": ["db", "workspace_id", "now"],
        "background_allowed": ["db", "workspace_id", "plan", "ceiling_micro", "now"],
        "trip": ["minutes", "reason", "now"],
        "tripped": ["now"],
        "reset_cache": [],
    },
    batches: {
        "register_handler": ["handler"],
        "handler_for": ["kind"],
        "make_client": [],
        "custom_id_for": ["item"],
        "estimate_ceiling_micro_usd": ["model", "input_tokens", "max_tokens", "cache_write_1h_tokens"],
        "enqueue": [
            "db", "kind", "workspace_id", "plan", "route", "dedupe_key", "subject_ref", "ceiling_micro_usd", "attempt",
            "now",
        ],
        "submit_pending": ["db", "kind", "client", "now"],
        "poll": ["session_factory", "client", "now"],
        "apply_result": ["db", "batch", "raw_result", "now"],
        "delete_finished": ["db", "client", "now"],
        "sweep_orphans": ["db", "client", "now"],
        "cancel_open": ["db", "reason", "client", "now"],
        "purge_old": ["db", "now"],
        "discard_pending": ["db", "workspace_id", "now"],
    },
    learning: {
        "run_date_for": ["now"],
        "nightly": ["session_factory", "now"],
        "skip_reason_for": ["db", "account", "now"],
        "prepare_run": ["db", "account", "run_date", "now"],
        "watermark": ["db", "workspace_id", "now"],
        "detect": ["db", "workspace_id", "now"],
        "collect_inputs": ["db", "account", "since", "now"],
        "input_version": ["db", "workspace_id"],
        "register_cards": ["db", "run", "drafts", "now"],
        "open_review_thread": ["db", "run", "now"],
        "weekly_summary": ["session_factory", "now"],
        "purge_old": ["db", "now"],
        "read_settings": ["db", "account"],
        "update_settings": ["db", "account", "sleep", "network", "now"],
        "cancel_open_runs": ["db", "workspace_id", "reason", "now"],
        "dismiss_stale_cards": ["db", "workspace_id", "now"],
    },
    rede: {
        "iso_week": ["day"],
        "topic_for": ["segment", "gap_kind", "key", "label"],
        "eligible_workspaces": ["db", "now"],
        "rollup": ["db", "period", "now"],
        "aggregates_hash": ["db", "period"],
        "plan_review": ["db", "period", "now"],
        "validate_proposals": ["db", "raw", "period"],
        "privacy_ok": ["text"],
        "decide": ["db", "proposal_id", "decision", "note", "decided_by", "now"],
        "queue": ["db", "statuses"],
    },
}


@pytest.mark.parametrize(("module", "name"), [(m, n) for m, names in CONTRACTS.items() for n in names])
def test_shared_contracts_keep_their_names_and_parameters(module, name: str) -> None:
    function = getattr(module, name)
    assert callable(function)
    parameters = list(inspect.signature(function).parameters)
    expected = CONTRACTS[module][name]
    assert [p for p in parameters if p in expected] == expected, f"{module.__name__}.{name}: {parameters}"


@pytest.mark.parametrize("handler", [learning.SleepHandler, rede.RedeReviewHandler])
def test_kind_handlers_have_the_batch_interface(handler) -> None:
    assert handler.kind in batches.KIND_SPECS
    for method in ("build", "is_fresh", "apply", "finished"):
        assert list(inspect.signature(getattr(handler, method)).parameters) == (
            ["self", "db", "item", "result"] if method == "apply" else ["self", "db", "item"]
        )
    assert batches.KIND_SPECS[handler.kind].task in ai_router.ROUTES


def test_sleep_schema_is_strict_and_matches_its_model() -> None:
    def strict(node) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False and set(node["required"]) == set(node["properties"])
            for value in node.values():
                strict(value)
        elif isinstance(node, list):
            for value in node:
                strict(value)

    strict(learning.SLEEP_SCHEMA)
    parsed = learning.SleepOutput.model_validate(
        {
            "new_facts": [{"message_ref": "M1", "quote": "fecha domingo", "layer": "identity", "key": None, "text": "Domingo: fechado"}],
            "pairs": [{"pair_ref": "P1", "relation": "same"}],
            "answered_gaps": [],
        }
    )
    assert parsed.new_facts[0].layer == "identity"
    with pytest.raises(ValidationError):
        learning.SleepOutput.model_validate({"new_facts": [], "pairs": [], "answered_gaps": [], "extra": 1})
