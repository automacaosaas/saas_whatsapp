"""A IA que evolui (migração 0025) e a privacidade: as tabelas novas da empresa entram no arquivo de dados do dono, saem
com a conta e não trazem de volta nada que o dono apagou (actions.forget_everywhere). As tabelas sem empresa não guardam
nada da empresa. Sem rede: nenhuma chamada de IA aqui."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, Boolean, Integer, String, Text, func, select

from app.api.account import WORKSPACE_TABLES
from app.core.database import Base
from app.models.account import Account
from app.models.agent_activity import AgentActivity
from app.models.agent_notice import AgentNotice
from app.models.ai_batch import AIBatch, AIBatchItem
from app.models.ai_usage import AISpendCounter, AIUsage, UsageCounter
from app.models.business_brain import (
    AgentAutomation,
    AgentThread,
    BrainFact,
    BrainGap,
    BrainSnapshot,
    Connection,
)
from app.models.carousel import Carousel
from app.models.document import Document
from app.models.learning import LearningRun
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.models.owner_reminder import OwnerReminder
from app.models.rede import PlaybookProposal, RedeMiraAggregate
from app.services.business import actions, brain
from app.tests.business_support import signup
from app.utils.datetime_utils import now_utc

PASSWORD = "senha-segura"  # a de business_support.signup
# Cada tabela da empresa e a chave dela no arquivo de dados do dono: uma tabela nova com workspace_id precisa entrar
# nas duas listas (apagar a conta e baixar os dados) de propósito.
EXPORT_KEYS = {
    OwnerReminder: "reminders",
    MiraAction: "actions",
    LearningRun: "learningRuns",
    AIBatchItem: "aiBatchItems",
    AgentThread: "threads",
    BrainSnapshot: "brainSnapshots",
    AgentAutomation: "automations",
    Connection: "connections",
    BrainFact: "brain",
    BrainGap: "brainGaps",
    Carousel: "carousels",
    AgentNotice: "notices",
    AgentActivity: "activity",
    AIUsage: "aiUsage",
    UsageCounter: "usage",
    MiraSignal: "signals",
    Document: "documents",
}
# Tabelas do motor antigo de lembretes pelo WhatsApp (antes da Mira): a exclusão mantém a empresa quando alguma delas
# ainda aponta para ela (account._workspace_in_use). `accounts` sai no próprio _erase.
LEGACY_WORKSPACE_TABLES = {
    "accounts",
    "channel_policy_rules",
    "consent_logs",
    "contacts",
    "events",
    "inbound_events",
    "inbound_messages",
    "message_templates",
    "notification_recipients",
    "opt_out_logs",
    "outbound_dispatch_attempts",
    "outbound_messages",
    "reminder_jobs",
    "reminder_rules",
    "workspace_members",
}
SYSTEM_TABLES = (AIBatch, AISpendCounter, RedeMiraAggregate, PlaybookProposal)


# ---------- as listas ----------

def test_every_company_table_is_erased_and_exported() -> None:
    covered = {model.__tablename__ for model in WORKSPACE_TABLES}
    with_company = {table.name for table in Base.metadata.sorted_tables if "workspace_id" in table.c}
    assert with_company - covered == LEGACY_WORKSPACE_TABLES
    assert set(EXPORT_KEYS) == set(WORKSPACE_TABLES)
    order = list(WORKSPACE_TABLES)
    # Quem aponta para outra vem antes dela: ação → rodada → item de lote; rodada → conversa.
    assert order.index(MiraAction) < order.index(LearningRun) < order.index(AIBatchItem) < order.index(AgentThread)


def test_system_tables_have_no_company_and_no_company_text() -> None:
    for model in SYSTEM_TABLES:
        assert "workspace_id" not in model.__table__.c, model.__tablename__
        assert model not in WORKSPACE_TABLES
    # As únicas colunas de texto das tabelas sem empresa: ids, códigos, versões e o que a equipe escreve.
    allowed = {
        "ai_batches": {"id", "anthropic_batch_id", "kind", "status", "api_key_slot", "betas", "error"},
        "ai_spend_counters": {"period", "scope"},
        "rede_mira_aggregates": {"period", "segment", "metric", "dimension", "release"},
        "playbook_proposals": {
            "id", "period", "segment", "kind", "dedupe_key", "status", "model", "prompt_version", "note", "decided_by",
            "shipped_version",
        },
    }
    for model in SYSTEM_TABLES:
        texts = {c.name for c in model.__table__.c if isinstance(c.type, (String, Text))}
        assert texts == allowed[model.__tablename__], model.__tablename__


@pytest.mark.parametrize(
    ("model", "strings", "jsons"),
    [
        (
            AIBatchItem,
            {
                "id", "batch_id", "kind", "task", "model", "effort", "subject_ref", "dedupe_key", "status", "stop_reason",
                "error_type", "request_sha", "input_version", "prompt_version", "playbook_version",
            },
            set(),
        ),
        (LearningRun, {"id", "kind", "status", "skip_reason", "batch_item_id", "thread_id"}, {"input_refs", "counts"}),
    ],
)
def test_new_company_tables_never_hold_free_text(model, strings, jsons) -> None:
    columns = model.__table__.c
    assert {c.name for c in columns if isinstance(c.type, (String, Text))} == strings
    assert {c.name for c in columns if isinstance(c.type, JSON)} == jsons
    assert not any(isinstance(c.type, Text) for c in columns)
    assert all(c.type.length <= 120 for c in columns if isinstance(c.type, String))


# ---------- baixar os dados e apagar a conta ----------

def _workspace(session_factory, email: str) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == email))


def fill_learning(session_factory, email: str) -> int:
    """Uma rodada da noite com o seu item de lote e um cartão, uso de IA com conselheiro, um sinal com assunto e um fato
    conferido, para a empresa do e-mail. O lote em si e o gasto do mês não são de empresa nenhuma."""
    wid = _workspace(session_factory, email)
    moment = now_utc()
    with session_factory() as db:
        batch = AIBatch(id=f"batch-{wid}", kind="sleep", status="submitted", anthropic_batch_id=f"msgbatch_{wid}")
        item = AIBatchItem(
            id=f"item-{wid}", batch_id=batch.id, workspace_id=wid, kind="sleep", task="sleep", model="claude-haiku-5-5",
            effort="low", subject_ref=f"learning_run:run-{wid}", dedupe_key=f"sleep:{wid}:2026-11-10", status="submitted",
            reserved_micro_usd=2500,
        )
        run = LearningRun(
            id=f"run-{wid}", workspace_id=wid, kind="sleep", run_date=date(2026, 11, 10), status="submitted", as_of=moment,
            batch_item_id=item.id, input_refs={"M1": "m-1", "F1": 1}, counts={"duplicates": 1},
        )
        db.add_all([batch, item, run])
        db.flush()
        fact = brain.learn(db, wid, layer="identity", text="Sábado: 9h às 13h", key="hours.sat", source_type="owner", actor="owner").fact
        fact.verified_at = moment
        actions.register(
            db, wid, thread_id=None, message_id=None, type="remember_fact",
            payload={"layer": "identity", "key": "hours.sun", "text": "Domingo: fechado", "quote": "domingo fechado"},
            level="N2", idempotency_key=f"sleep-{wid}", origin="sleep", run_id=run.id,
        )
        db.add(
            AIUsage(
                workspace_id=wid, task="customer_reply", tier="reply", model_requested="claude-haiku-5-5", outcome="ok",
                cost_micro_usd=24815, origin="eval", advisor_model="claude-sonnet-5-5", advisor_calls=1,
                advisor_input_tokens=3063, advisor_output_tokens=1819, advisor_cost_micro_usd=24316,
                iterations={"items": [{"type": "advisor_message", "model": "claude-sonnet-5-5", "micro": 24316}]},
            )
        )
        actions.record_signal(db, wid, kind="gap", reason="knowledge", value="horário de domingo", topic="hours.sun")
        db.commit()
    return wid


def fill_system(session_factory) -> None:
    with session_factory() as db:
        db.add(AISpendCounter(period="2026-11", scope="all", micro_usd=24815))
        db.add(
            RedeMiraAggregate(
                period="2026-W46", window_weeks=4, segment="todos", metric="place_coverage", dimension="hours.sat",
                n_workspaces=5,
            )
        )
        db.add(
            PlaybookProposal(
                id="p1", period="2026-W46", segment="beleza", kind="new_place", dedupe_key="h", payload={"text": "x"},
                evidence=["R1"],
            )
        )
        db.commit()


def test_export_has_the_learning_rows_of_the_own_company_only(client: TestClient, session_factory) -> None:
    signup(client, email="b@example.com", company="Outra")
    other = fill_learning(session_factory, "b@example.com")
    client.post("/api/auth/logout")
    signup(client)
    wid = fill_learning(session_factory, "luiz@example.com")

    data = client.get("/api/account/export").json()

    assert set(EXPORT_KEYS.values()) <= set(data)
    [run] = data["learningRuns"]
    assert (run["id"], run["kind"], run["runDate"], run["status"]) == (f"run-{wid}", "sleep", "2026-11-10", "submitted")
    assert (run["inputRefs"], run["counts"], run["proposals"], run["skipReason"]) == (
        {"M1": "m-1", "F1": 1}, {"duplicates": 1}, 0, None
    )
    [item] = data["aiBatchItems"]
    assert (item["kind"], item["task"], item["model"], item["status"], item["reservedMicroUsd"]) == (
        "sleep", "sleep", "claude-haiku-5-5", "submitted", 2500
    )
    assert "dedupeKey" not in item and "requestSha" not in item  # metadados internos ficam de fora
    [card] = [a for a in data["actions"] if a["type"] == "remember_fact"]
    assert (card["origin"], card["runId"], card["level"], card["status"]) == ("sleep", f"run-{wid}", "N2", "pending")
    [usage] = [u for u in data["aiUsage"] if u["task"] == "customer_reply"]
    assert (usage["origin"], usage["advisorModel"], usage["advisorCalls"], usage["advisorCostMicroUsd"]) == (
        "eval", "claude-sonnet-5-5", 1, 24316
    )
    assert usage["costMicroUsd"] == 24815 and usage["iterations"]["items"][0]["type"] == "advisor_message"
    assert [(s["kind"], s["topic"]) for s in data["signals"] if s["kind"] == "gap"] == [("gap", "hours.sun")]
    [fact] = [f for f in data["brain"] if f["key"] == "hours.sat"]
    assert fact["verifiedAt"] is not None
    assert (data["company"]["learningSleep"], data["company"]["learningNetwork"], data["company"]["internal"]) == (
        True, False, False  # a Rede só vale depois de o dono ver a chave e ligar
    )
    assert f"run-{other}" not in str(data) and f"item-{other}" not in str(data)


def test_delete_account_erases_the_learning_rows_and_keeps_the_system_rows(client: TestClient, session_factory) -> None:
    signup(client, email="b@example.com", company="Outra")
    other = fill_learning(session_factory, "b@example.com")
    client.post("/api/auth/logout")
    signup(client)
    wid = fill_learning(session_factory, "luiz@example.com")
    fill_system(session_factory)

    assert client.request("DELETE", "/api/account", json={"password": PASSWORD}).status_code == 204

    with session_factory() as db:
        for model in (LearningRun, AIBatchItem, AIUsage, MiraAction, MiraSignal, BrainFact):
            assert db.scalar(select(func.count()).select_from(model).where(model.workspace_id == wid)) == 0
            assert db.scalar(select(func.count()).select_from(model).where(model.workspace_id == other)) >= 1
        # O lote fica (sem empresa): o ciclo dos lotes cancela e apaga na Anthropic o que ficou sem item.
        assert db.get(AIBatch, f"batch-{wid}") is not None
        assert db.scalar(select(AISpendCounter.micro_usd).where(AISpendCounter.scope == "all")) == 24815
        assert db.scalar(select(func.count()).select_from(RedeMiraAggregate)) == 1
        assert db.scalar(select(func.count()).select_from(PlaybookProposal)) == 1


# ---------- apagar de verdade ----------

def _cards(db, wid: int, fact_ids: dict[str, int]) -> dict[str, str]:
    """Quatro cartões esperando o dono: três da noite e um da conversa."""
    specs = {
        "merge": ("merge_facts", {"factIds": [fact_ids["old"], fact_ids["kept"]], "keep": None}, "sleep"),
        "review": ("review_fact", {"factId": fact_ids["kept"]}, "sleep"),
        "link": ("link_gap", {"factId": str(fact_ids["old"]), "gapKey": "hours.sat"}, "sleep"),
        "chat": ("correct_fact", {"factId": fact_ids["old"], "text": "Sábado: 8h"}, "chat"),
    }
    ids = {}
    for name, (kind, payload, origin) in specs.items():
        action = MiraAction(
            id=f"{name}-{wid}", workspace_id=wid, type=kind, payload=payload, level="N2", status="pending",
            idempotency_key=f"{name}-{wid}", origin=origin,
        )
        db.add(action)
        ids[name] = action.id
    return ids


def _in_flight(db, wid: int, suffix: str) -> None:
    for status in ("pending", "submitted", "applied"):
        db.add(
            AIBatchItem(
                id=f"{status}-{suffix}", workspace_id=wid, kind="sleep", task="sleep", model="claude-haiku-5-5",
                dedupe_key=f"sleep:{suffix}:{status}", status=status,
            )
        )
    for day, status in ((10, "prepared"), (11, "submitted"), (12, "applied")):
        db.add(
            LearningRun(
                id=f"run-{status}-{suffix}", workspace_id=wid, kind="sleep", run_date=date(2026, 11, day), status=status,
                as_of=now_utc(),
            )
        )


def test_forgetting_on_the_brain_screen_stops_what_the_night_could_bring_back(client: TestClient, session_factory) -> None:
    signup(client, email="b@example.com", company="Outra")
    other = _workspace(session_factory, "b@example.com")
    client.post("/api/auth/logout")
    signup(client)
    wid = _workspace(session_factory, "luiz@example.com")
    with session_factory() as db:
        old = brain.learn(db, wid, layer="identity", text="Sábado: 9h às 12h", key="hours.sat", source_type="owner", actor="owner").fact
        kept = brain.learn(db, wid, layer="finance", text="Aceita Pix", source_type="owner", actor="owner").fact
        cards = _cards(db, wid, {"old": old.id, "kept": kept.id})
        _in_flight(db, wid, "a")
        _in_flight(db, other, "b")
        db.commit()
        old_id = old.id

    assert client.delete(f"/api/brain/facts/{old_id}").status_code == 200

    with session_factory() as db:
        items = dict(db.execute(select(AIBatchItem.id, AIBatchItem.status)).all())
        assert items == {
            "pending-a": "discarded", "submitted-a": "discarded", "applied-a": "applied",
            "pending-b": "pending", "submitted-b": "submitted", "applied-b": "applied",  # a outra empresa não muda
        }
        runs = {row.id: (row.status, row.skip_reason) for row in db.scalars(select(LearningRun))}
        assert runs["run-prepared-a"] == runs["run-submitted-a"] == ("canceled", "forgotten")
        assert runs["run-applied-a"] == ("applied", None)
        assert runs["run-prepared-b"] == ("prepared", None) and runs["run-submitted-b"] == ("submitted", None)
        found = {name: db.get(MiraAction, action_id) for name, action_id in cards.items()}
        for name in ("merge", "link"):  # apontavam para a informação apagada
            assert (found[name].status, found[name].result["stale"]) == ("dismissed", "fact_deleted"), name
            assert found[name].decided_at is not None
        assert found["review"].status == "pending"  # aponta só para a que ficou
        assert found["chat"].status == "pending"  # cartão da conversa: segue a regra de antes (o texto sai do pedido)
        # Nada disso vira sinal: não foi o dono que dispensou.
        assert db.scalar(select(func.count()).select_from(MiraSignal).where(MiraSignal.kind == "action_dismissed")) == 0


def test_undoing_a_note_also_stops_the_night_work(session_factory) -> None:
    with session_factory() as db:
        from app.tests.mira_phase1_support import make_company

        wid = make_company(db).workspace_id
        fact = brain.learn(db, wid, layer="identity", text="Abre às 8h", key="hours.mon", source_type="owner", actor="owner").fact
        _cards(db, wid, {"old": fact.id, "kept": fact.id})
        _in_flight(db, wid, "a")
        db.flush()
        brain.erase_fact(db, wid, fact)

        actions.forget_everywhere(db, wid, ["Abre às 8h"], everywhere=False)

        statuses = dict(db.execute(select(AIBatchItem.id, AIBatchItem.status)).all())
        assert statuses == {"pending-a": "discarded", "submitted-a": "discarded", "applied-a": "applied"}
        assert db.get(LearningRun, "run-prepared-a").status == "canceled"
        assert {a.id: a.status for a in db.scalars(select(MiraAction).where(MiraAction.origin == "sleep"))} == {
            f"merge-{wid}": "dismissed", f"review-{wid}": "dismissed", f"link-{wid}": "dismissed"
        }


def test_the_new_workspace_flags_have_safe_types() -> None:
    from app.models.workspace import Workspace

    columns = Workspace.__table__.c
    for name in ("learning_sleep", "learning_network", "internal"):
        assert isinstance(columns[name].type, Boolean) and not columns[name].nullable, name
    assert isinstance(columns["ai_background_daily_cap_micro_usd"].type, Integer)
    assert columns["ai_background_daily_cap_micro_usd"].nullable
