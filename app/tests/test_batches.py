"""Os lotes da Batch API (docs/MIRA_IA_EVOLUCAO.md, anexo A.6): enfileirar sem repetir, enviar só com a chave mestra e
o orçamento, aplicar cada resultado uma vez só (em qualquer ordem), novas tentativas e fallback na medida certa, custo
sempre registrado (pela metade), nada aplicado do que o dono apagou, apagar na Anthropic o que já foi lido e resolver
o lote cuja resposta de criação se perdeu. Sem rede: o cliente da Anthropic é sempre o falso."""

import logging
from datetime import datetime, timedelta, timezone

import anthropic
import pytest
from sqlalchemy import delete, func, select

from app.core.config import settings
from app.models.account import Account
from app.models.ai_batch import AIBatch, AIBatchItem
from app.models.ai_usage import AISpendCounter, AIUsage
from app.models.workspace import Workspace
from app.services.business import ai_budget, ai_router, batches, pricing
from app.services.scheduler_service import SchedulerService
from app.tests.batch_support import (
    FakeBatchClient,
    FakeHandler,
    background_on,
    connection_error,
    ended,
    errored,
    install_platform,
    status_error,
    succeeded,
    timeout_error,
)
from app.tests.mira_phase1_support import make_company

UTC = timezone.utc
NOW = datetime(2026, 11, 10, 5, 0, tzinfo=UTC)
OPUS = "claude-opus-5-5"
HAIKU = "claude-haiku-5-5"


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def platform(monkeypatch):
    background_on(monkeypatch)
    return install_platform(monkeypatch)


@pytest.fixture()
def handlers(monkeypatch):
    made = {kind: FakeHandler(kind) for kind in batches.KIND_SPECS}
    for kind, handler in made.items():
        monkeypatch.setitem(batches._HANDLERS, kind, handler)
    return made


@pytest.fixture()
def client():
    return FakeBatchClient()


def company(db, email: str = "dono@example.com", plan: str = "pro") -> int:
    workspace_id = make_company(db, email=email, plan=plan).workspace_id
    db.commit()
    return workspace_id


def queue(db, kind: str = "weekly_review", *, workspace_id: int | None, key: str | None = None, ceiling: int = 1_000,
          plan: str | None = "pro", now: datetime = NOW) -> AIBatchItem | None:
    route = ai_router.route(batches.KIND_SPECS[kind].task, plan=plan)
    item = batches.enqueue(
        db, kind=kind, workspace_id=workspace_id, plan=plan, route=route,
        dedupe_key=key or f"{kind}:{workspace_id}:2026-11-10", subject_ref=f"teste:{workspace_id}",
        ceiling_micro_usd=ceiling, now=now,
    )
    db.commit()
    return item


def items(db) -> list[AIBatchItem]:
    db.expire_all()
    return list(db.scalars(select(AIBatchItem).order_by(AIBatchItem.created_at, AIBatchItem.attempt, AIBatchItem.id)))


def only_batch(db) -> AIBatch:
    db.expire_all()
    [batch] = db.scalars(select(AIBatch)).all()
    return batch


def usage_rows(db) -> list[AIUsage]:
    db.expire_all()
    return list(db.scalars(select(AIUsage).order_by(AIUsage.id)))


def submit_and_finish(db, session_factory, client, results_for, *, kind: str = "weekly_review", now: datetime = NOW):
    """Envia o que está pendente do tipo, termina o lote do lado de lá com os resultados de `results_for(custom_ids)` e
    roda o poll."""
    batch = batches.submit_pending(db, kind=kind, client=client, now=now)
    assert batch is not None and batch.status == "submitted"
    remote = batch.anthropic_batch_id
    client.api.finish(remote, results_for(client.api.custom_ids(remote)))
    return batches.poll(session_factory, client=client, now=now + timedelta(minutes=5))


# ---------- enfileirar ----------

def test_enqueue_is_idempotent_and_reserves_the_ceiling(db, platform) -> None:
    wid = company(db)
    first = queue(db, workspace_id=wid, ceiling=1_234)
    again = queue(db, workspace_id=wid, ceiling=9_999)
    assert again.id == first.id and len(items(db)) == 1
    item = items(db)[0]
    assert (item.status, item.kind, item.task, item.model, item.effort) == ("pending", "weekly_review", "weekly_review", OPUS, "medium")
    assert (item.reserved_micro_usd, item.attempt, item.batch_id, item.subject_ref) == (1_234, 0, None, f"teste:{wid}")
    assert batches.custom_id_for(item) == item.id and len(item.id) == 36
    assert platform.allowed_calls == [{"workspace_id": wid, "plan": "pro", "ceiling_micro": 1_234}]  # uma vez só


def test_enqueue_respects_the_kill_switch_and_the_budget(db, platform, monkeypatch, caplog) -> None:
    wid = company(db)
    monkeypatch.setattr(settings, "ai_background_enabled", False)
    assert queue(db, workspace_id=wid) is None
    assert platform.allowed_calls == []  # nem pergunta ao orçamento
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    platform.allowed = False
    with caplog.at_level(logging.INFO, logger="app.services.business.batches"):
        assert queue(db, workspace_id=wid) is None
    assert "reason=daily_cap" in caplog.text and items(db) == []


@pytest.mark.parametrize(
    ("kind", "with_company", "task", "ceiling", "key"),
    [
        ("nao_existe", True, "weekly_review", 1, "k"),
        ("rede_review", True, "rede_review", 1, "k"),  # a Rede roda sem empresa
        ("weekly_review", False, "weekly_review", 1, "k"),  # o resto precisa de empresa
        ("weekly_review", True, "watch", 1, "k"),  # a tarefa é a do tipo
        ("weekly_review", True, "weekly_review", -1, "k"),
        ("weekly_review", True, "weekly_review", 1, "x" * 121),
    ],
)
def test_enqueue_rejects_what_does_not_fit(db, platform, kind, with_company, task, ceiling, key) -> None:
    wid = company(db) if with_company else None
    with pytest.raises(ValueError):
        batches.enqueue(
            db, kind=kind, workspace_id=wid, plan="pro", route=ai_router.route(task), dedupe_key=key,
            subject_ref=None, ceiling_micro_usd=ceiling,
        )


def test_the_ceiling_is_the_batch_price() -> None:
    ceiling = batches.estimate_ceiling_micro_usd(OPUS, input_tokens=10_000, max_tokens=16_000, cache_write_1h_tokens=2_000)
    full = pricing.cost_micro_usd(OPUS, pricing.TokenUsage(input=10_000, output=16_000, cache_write_1h=2_000))
    assert ceiling * 2 == full  # metade do preço normal
    assert batches.estimate_ceiling_micro_usd(HAIKU, input_tokens=1_000, max_tokens=4_000) == 1_050
    with pytest.raises(ValueError):
        batches.estimate_ceiling_micro_usd("modelo-sem-preco", input_tokens=1, max_tokens=1)
    with pytest.raises(ValueError):
        batches.estimate_ceiling_micro_usd(HAIKU, input_tokens=-1, max_tokens=1)


# ---------- enviar ----------

def test_submit_sends_one_batch_per_kind_rebuilt_from_the_database(db, platform, handlers, client) -> None:
    wid = company(db)
    first = queue(db, workspace_id=wid, key="a")
    second = queue(db, workspace_id=wid, key="b")
    other_kind = queue(db, "doc_recheck", workspace_id=wid, key="c")
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    remote = client.api.only()
    assert sorted(client.api.custom_ids(remote.id)) == sorted([first.id, second.id])
    for request in remote.requests:
        params = request["params"]
        assert "fallbacks" not in params and "betas" not in params and "stream" not in params
        assert params["model"] == OPUS and params["max_tokens"] > 0
    assert remote.betas is None  # o beta do fallback não vai num lote
    assert client.options == [{"max_retries": 0}]  # criar nunca se repete sozinho
    assert (batch.status, batch.anthropic_batch_id, batch.kind, batch.request_count) == ("submitted", remote.id, "weekly_review", 2)
    assert (batch.api_key_slot, batch.reserved_micro_usd, batch.submitted_at) == ("main", 2_000, NOW)
    assert batch.expires_at == NOW + timedelta(hours=24)
    sent = {item.id: item for item in items(db)}
    for item_id in (first.id, second.id):
        assert sent[item_id].status == "submitted" and sent[item_id].batch_id == batch.id
        assert len(sent[item_id].request_sha) == 64 and sent[item_id].input_version == "v1"
        assert sent[item_id].prompt_version == "teste@1" and sent[item_id].submitted_at == NOW
    assert sent[other_kind.id].status == "pending" and sent[other_kind.id].batch_id is None


def test_a_full_batch_leaves_the_rest_for_the_next_one(db, platform, handlers, client, monkeypatch) -> None:
    monkeypatch.setattr(batches, "MAX_REQUESTS_PER_BATCH", 2)
    wid = company(db)
    for key in ("a", "b", "c"):
        queue(db, workspace_id=wid, key=key)
    assert batches.submit_pending(db, kind="weekly_review", client=client, now=NOW).request_count == 2
    assert batches.submit_pending(db, kind="weekly_review", client=client, now=NOW).request_count == 1
    assert batches.submit_pending(db, kind="weekly_review", client=client, now=NOW) is None
    assert [len(b.requests) for b in client.api.batches.values()] == [2, 1]
    assert {item.status for item in items(db)} == {"submitted"}


def test_submit_waits_for_the_switch_and_the_budget(db, platform, handlers, client, monkeypatch) -> None:
    wid = company(db)
    queue(db, workspace_id=wid)
    monkeypatch.setattr(settings, "ai_background_enabled", False)
    assert batches.submit_pending(db, kind="weekly_review", client=client, now=NOW) is None
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    platform.level = "soft_stop"
    assert batches.submit_pending(db, kind="weekly_review", client=client, now=NOW) is None
    assert client.api.batches == {} and handlers["weekly_review"].built == []
    platform.level = "ok"
    assert batches.submit_pending(db, kind="weekly_review", client=client, now=NOW).status == "submitted"


def test_a_refused_creation_puts_the_items_back_and_the_spend_limit_pauses(db, platform, handlers, client, caplog) -> None:
    wid = company(db)
    item = queue(db, workspace_id=wid)
    client.api.fail_create = status_error(anthropic.InternalServerError, 500)
    with caplog.at_level(logging.ERROR, logger="app.services.business.batches"):
        failed = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    assert (failed.status, failed.anthropic_batch_id, failed.error) == ("create_failed", None, "500:InternalServerError")
    assert "batch create failed" in caplog.text
    [back] = items(db)
    assert (back.id, back.status, back.batch_id) == (item.id, "pending", None)
    # A próxima tentativa espera (5 minutos depois da primeira recusa), sem chamar a Anthropic.
    assert batches.submit_pending(db, kind="weekly_review", client=client, now=NOW + timedelta(minutes=1)) is None
    client.api.fail_create = status_error(anthropic.EnforcedSpendLimitReachedError, 429, "limite de gasto")
    limited = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW + timedelta(minutes=6))
    assert limited.error == f"{batches.SPEND_LIMIT_ERROR}:429"
    # A chave principal (a mesma da conversa) bateu no limite: tudo pausa.
    assert platform.trips == [(batches.SPEND_LIMIT_PAUSE_MINUTES, "anthropic_spend_limit", "all")]
    # E os lotes dessa chave esperam horas, não minutos: o limite não volta logo.
    assert batches.submit_pending(db, kind="weekly_review", client=client, now=NOW + timedelta(hours=3)) is None
    again = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW + timedelta(hours=6, minutes=7))
    assert again.status == "submitted" and items(db)[0].batch_id == again.id


def test_items_that_cannot_be_built_never_leave(db, platform, handlers, client, monkeypatch) -> None:
    wid = company(db)
    gone, broken, huge, fine = (queue(db, "doc_recheck", workspace_id=wid, key=k) for k in "abcd")
    handler = handlers["doc_recheck"]
    handler.build_none.add(gone.id)
    handler.build_error.add(broken.id)
    original = handler.build
    monkeypatch.setattr(
        handler, "build",
        lambda db_, item: original(db_, item) if item.id != huge.id else batches.BuiltRequest(
            kwargs=original(db_, item).kwargs, estimated_prompt_tokens=95_000),  # Haiku acima de 90 mil tokens
    )
    batch = batches.submit_pending(db, kind="doc_recheck", client=client, now=NOW)
    assert client.api.custom_ids(batch.anthropic_batch_id) == [fine.id]
    status = {item.id: (item.status, item.error_type, item.batch_id) for item in items(db)}
    assert status[gone.id] == ("discarded", None, None)
    assert status[broken.id] == ("failed", "build_error", None)
    assert status[huge.id] == ("failed", "invalid_params", None)
    assert sorted(handler.finished_items) == sorted([(gone.id, "discarded"), (broken.id, "failed"), (huge.id, "failed")])


def test_nothing_buildable_means_no_batch(db, platform, handlers, client) -> None:
    wid = company(db)
    item = queue(db, workspace_id=wid)
    handlers["weekly_review"].build_none.add(item.id)
    assert batches.submit_pending(db, kind="weekly_review", client=client, now=NOW) is None
    assert client.api.batches == {} and db.scalar(select(func.count(AIBatch.id))) == 0


# ---------- resultados ----------

def test_results_in_any_order_reach_the_right_items_at_half_price(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    first = queue(db, workspace_id=wid, key="a")
    second = queue(db, workspace_id=wid, key="b")
    answers = {first.id: "primeiro", second.id: "segundo"}
    report = submit_and_finish(
        db, session_factory, client,
        lambda ids: [succeeded(i, {"answer": answers[i]}, model=OPUS, input_tokens=2_000, output_tokens=500)
                     for i in reversed(ids)],
    )
    assert sorted(handlers["weekly_review"].applied) == sorted([(first.id, "primeiro"), (second.id, "segundo")])
    assert (report.batches_ended, report.items_applied, report.batches_deleted) == (1, 2, 1)
    one_call = pricing.cost_micro_usd(OPUS, pricing.TokenUsage(input=2_000, output=500), batch=True)
    assert one_call * 2 == pricing.cost_micro_usd(OPUS, pricing.TokenUsage(input=2_000, output=500))
    for item in items(db):
        assert (item.status, item.cost_micro_usd, item.stop_reason) == ("applied", one_call, "end_turn")
        assert item.finished_at == NOW + timedelta(minutes=5)
    batch = only_batch(db)
    assert (batch.status, batch.cost_micro_usd) == ("deleted", 2 * one_call)
    assert batch.applied_at is not None and batch.deleted_at is not None
    assert client.api.deleted == [batch.anthropic_batch_id]
    rows = usage_rows(db)
    assert [(r.workspace_id, r.task, r.outcome, r.batch, r.origin) for r in rows] == [
        (wid, "weekly_review", "ok", True, "background")
    ] * 2
    assert [call["effort"] for call in platform.usage_calls] == ["medium", "medium"]


def test_a_refusal_is_sent_again_once_on_the_fallback_model(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    first = queue(db, workspace_id=wid, ceiling=1_000)
    report = submit_and_finish(
        db, session_factory, client, lambda ids: [succeeded(i, model=OPUS, stop_reason="refusal") for i in ids]
    )
    refused, fallback = items(db)
    assert (refused.id, refused.status, refused.stop_reason) == (first.id, "refused", "refusal")
    assert (fallback.model, fallback.attempt, fallback.subject_ref) == ("claude-opus-5", 1, refused.subject_ref)
    assert fallback.dedupe_key == f"{refused.dedupe_key}:fb"
    assert fallback.reserved_micro_usd == 1_250  # o Opus 5 custa 25% mais por token
    assert handlers["weekly_review"].finished_items == []  # o trabalho continua no item novo
    assert (report.items_retried, report.batches_submitted, fallback.status) == (1, 1, "submitted")  # o poll já mandou
    second = client.api.last()
    [sent] = second.requests
    assert sent["custom_id"] == fallback.id and sent["params"]["model"] == "claude-opus-5"
    client.api.finish(second.id, [succeeded(fallback.id, model="claude-opus-5", stop_reason="refusal")])
    batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=10))
    assert [item.status for item in items(db)] == ["refused", "refused"]  # o fallback não tem fallback
    assert handlers["weekly_review"].finished_items == [(fallback.id, "refused")]


def test_haiku_has_no_fallback(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    queue(db, "doc_recheck", workspace_id=wid)
    submit_and_finish(db, session_factory, client, lambda ids: [succeeded(i, model=HAIKU, stop_reason="refusal") for i in ids],
                      kind="doc_recheck")
    [item] = items(db)
    assert item.status == "refused" and handlers["doc_recheck"].finished_items == [(item.id, "refused")]


def test_invalid_request_fails_without_retry_and_warns_the_team(db, session_factory, platform, handlers, client, caplog) -> None:
    wid = company(db)
    queue(db, workspace_id=wid)
    with caplog.at_level(logging.ERROR, logger="app.services.business.batches"):
        submit_and_finish(db, session_factory, client, lambda ids: [errored(i, "invalid_request_error") for i in ids])
    [item] = items(db)
    assert (item.status, item.error_type, item.cost_micro_usd) == ("failed", "invalid_request_error", 0)
    assert "batch item rejected" in caplog.text
    [row] = usage_rows(db)
    assert (row.outcome, row.cost_micro_usd, row.batch) == ("batch_errored", 0, True)


def test_passing_errors_retry_until_the_kind_gives_up(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    queue(db, workspace_id=wid, key="weekly:1")
    batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    outcomes = [lambda i: errored(i, "api_error"), lambda i: ended(i, "expired"), lambda i: errored(i, "overloaded_error")]
    for round_number, outcome in enumerate(outcomes):
        remote = client.api.last()  # a nova tentativa sai no poll seguinte, num lote novo
        client.api.finish(remote.id, [outcome(i) for i in client.api.custom_ids(remote.id)])
        report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5 * (round_number + 1)))
        assert report.items_retried == (1 if round_number < 2 else 0)
    assert len(client.api.batches) == 3
    keys = [(item.dedupe_key, item.attempt, item.status) for item in items(db)]
    assert keys == [("weekly:1", 0, "errored"), ("weekly:1:r1", 1, "expired"), ("weekly:1:r2", 2, "errored")]
    assert handlers["weekly_review"].finished_items == [(items(db)[-1].id, "errored")]  # só no fim
    assert [row.outcome for row in usage_rows(db)] == ["batch_errored", "batch_expired", "batch_errored"]
    assert {row.cost_micro_usd for row in usage_rows(db)} == {0}  # erro, expirado e cancelado não são cobrados


def test_the_night_never_retries(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    queue(db, "sleep", workspace_id=wid)
    submit_and_finish(db, session_factory, client, lambda ids: [errored(i, "api_error") for i in ids], kind="sleep")
    [item] = items(db)
    assert item.status == "errored" and handlers["sleep"].finished_items == [(item.id, "errored")]


@pytest.mark.parametrize(
    ("result", "status", "error_type", "outcome"),
    [
        (lambda i: succeeded(i, model=OPUS, stop_reason="max_tokens"), "failed", None, "truncated"),
        (lambda i: succeeded(i, model=OPUS, stop_reason="pause_turn"), "failed", "pause_turn", "paused"),
        (lambda i: succeeded(i, {"outra": "coisa"}, model=OPUS), "failed", "invalid_output", "invalid"),
        (lambda i: succeeded(i, "não é JSON", model=OPUS), "failed", "invalid_output", "invalid"),
    ],
    ids=["cortada", "pausada", "fora-do-esquema", "sem-json"],
)
def test_unusable_answers_fail_but_are_paid(db, session_factory, platform, handlers, client, result, status, error_type, outcome) -> None:
    wid = company(db)
    queue(db, workspace_id=wid)
    submit_and_finish(db, session_factory, client, lambda ids: [result(i) for i in ids])
    [item] = items(db)
    assert (item.status, item.error_type) == (status, error_type) and item.cost_micro_usd > 0
    assert len(items(db)) == 1 and handlers["weekly_review"].applied == []
    [row] = usage_rows(db)
    assert row.outcome == outcome and row.cost_micro_usd == item.cost_micro_usd


def test_a_repeated_result_is_ignored(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    item = queue(db, workspace_id=wid)
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    raw = succeeded(item.id, model=OPUS)
    assert batches.apply_result(db, batch, raw, now=NOW) == "applied"
    assert batches.apply_result(db, batch, raw, now=NOW) is None
    db.commit()
    assert len(handlers["weekly_review"].applied) == 1 and len(usage_rows(db)) == 1


def test_a_stale_answer_changes_nothing(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    queue(db, workspace_id=wid)
    handler = handlers["weekly_review"]
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    handler.version = "v2"  # o cérebro mudou depois do envio
    client.api.finish(batch.anthropic_batch_id, [succeeded(i, model=OPUS) for i in client.api.custom_ids(batch.anthropic_batch_id)])
    report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    [item] = items(db)
    assert item.status == "stale" and report.items_stale == 1 and handler.applied == []
    assert handler.finished_items == [(item.id, "stale")] and usage_rows(db)[0].outcome == "stale"


def test_a_deleted_company_result_is_discarded_but_its_cost_counts(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    item_id = queue(db, workspace_id=wid).id
    remote_id = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW).anthropic_batch_id
    db.execute(delete(AIBatchItem).where(AIBatchItem.workspace_id == wid))  # como o "apagar a conta" faz
    db.execute(delete(Account).where(Account.workspace_id == wid))
    db.execute(delete(Workspace).where(Workspace.id == wid))
    db.commit()
    client.api.finish(remote_id, [succeeded(item_id, model=OPUS, output_tokens=1_000)])
    report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    cost = pricing.cost_micro_usd(OPUS, pricing.TokenUsage(input=1_000, output=1_000), batch=True)
    [row] = usage_rows(db)
    assert (row.workspace_id, row.outcome, row.cost_micro_usd, row.task) == (None, "discarded", cost, "weekly_review")
    assert db.scalar(select(AISpendCounter.micro_usd).where(AISpendCounter.scope == "all")) == cost
    assert handlers["weekly_review"].applied == [] and report.items_applied == 0
    assert only_batch(db).cost_micro_usd == cost and only_batch(db).status == "deleted"


def test_what_the_owner_forgot_is_never_applied_and_is_paid_once(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    item = queue(db, workspace_id=wid)
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    assert batches.discard_pending(db, wid, now=NOW) == 1
    db.commit()
    raw = succeeded(item.id, model=OPUS)
    assert batches.apply_result(db, batch, raw, now=NOW) is None
    assert batches.apply_result(db, batch, raw, now=NOW) is None
    db.commit()
    [row] = usage_rows(db)
    assert (row.workspace_id, row.outcome) == (wid, "discarded") and row.cost_micro_usd > 0
    [after] = items(db)
    assert (after.status, after.cost_micro_usd) == ("discarded", row.cost_micro_usd)
    assert handlers["weekly_review"].applied == []


def test_an_open_batch_with_nothing_left_is_canceled_then_deleted(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    item = queue(db, workspace_id=wid)
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    batches.discard_pending(db, wid, now=NOW)
    db.commit()
    batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    assert client.api.canceled == [batch.anthropic_batch_id] and only_batch(db).status == "canceling"
    assert only_batch(db).error == "canceled:no_items"
    client.api.finish(batch.anthropic_batch_id, [ended(item.id, "canceled")])
    batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=10))
    assert only_batch(db).status == "deleted" and client.api.deleted == [batch.anthropic_batch_id]
    assert len(items(db)) == 1  # nada volta


def test_with_the_switch_off_the_poll_drains_but_never_sends(db, session_factory, platform, handlers, client, monkeypatch) -> None:
    wid = company(db)
    item = queue(db, workspace_id=wid, key="a")
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    queue(db, workspace_id=wid, key="b")  # pendente, ainda não enviado
    monkeypatch.setattr(settings, "ai_background_enabled", False)
    client.api.finish(batch.anthropic_batch_id, [errored(item.id, "api_error")])
    report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    assert report.items_applied == 0 and report.batches_submitted == 0 and report.items_retried == 0
    assert len(client.api.batches) == 1 and only_batch(db).status == "deleted"  # drenou e apagou
    assert sorted((i.dedupe_key, i.status) for i in items(db)) == [("a", "errored"), ("b", "pending")]  # sem nova tentativa


def test_the_poll_sends_retries_and_leftovers_when_the_switch_is_on(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    item = queue(db, workspace_id=wid)
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    client.api.finish(batch.anthropic_batch_id, [errored(item.id, "overloaded_error")])
    report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    assert (report.items_retried, report.batches_submitted) == (1, 1)
    assert [i.status for i in items(db)] == ["errored", "submitted"] and len(client.api.batches) == 2


def test_a_budget_stop_cancels_open_batches_and_nothing_comes_back(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    item = queue(db, workspace_id=wid)
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    platform.level = "soft_stop"
    report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    assert report.batches_canceled == 1 and client.api.canceled == [batch.anthropic_batch_id]
    assert (only_batch(db).status, only_batch(db).error) == ("canceling", "canceled:soft_stop")
    client.api.finish(batch.anthropic_batch_id, [ended(item.id, "canceled")])
    batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=10))
    [after] = items(db)
    assert after.status == "canceled" and handlers["weekly_review"].finished_items == [(after.id, "canceled")]


def test_a_batch_canceled_outside_the_mira_is_retried(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    item = queue(db, workspace_id=wid)
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    client.api.cancel(batch.anthropic_batch_id)  # alguém cancelou no Console
    batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    assert only_batch(db).status == "canceling"
    client.api.finish(batch.anthropic_batch_id, [ended(item.id, "canceled")])
    report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=10))
    assert report.items_retried == 1 and [i.status for i in items(db)][:1] == ["canceled"]


def test_a_stuck_batch_gives_its_items_back(db, session_factory, platform, handlers, client, caplog) -> None:
    wid = company(db)
    queue(db, workspace_id=wid)
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    assert batches.poll(session_factory, client=client, now=NOW + timedelta(hours=24, minutes=30)).batches_stuck == 0
    with caplog.at_level(logging.ERROR, logger="app.services.business.batches"):
        report = batches.poll(session_factory, client=client, now=NOW + timedelta(hours=25, minutes=5))
    assert report.batches_stuck == 1 and "batch stuck" in caplog.text
    assert client.api.canceled == [batch.anthropic_batch_id]
    first, retry = items(db)
    assert (first.status, first.error_type) == ("expired", "batch_stuck") and retry.status in ("pending", "submitted")
    client.api.batches[batch.anthropic_batch_id].status = "ended"  # o cancelamento terminou lá
    batches.poll(session_factory, client=client, now=NOW + timedelta(hours=25, minutes=10))
    db.expire_all()
    assert db.get(AIBatch, batch.id).status == "deleted"


def test_a_batch_that_vanished_is_stuck_too(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    queue(db, workspace_id=wid)
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    client.api.batches[batch.anthropic_batch_id].deleted = True  # apagado pelo Console
    report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    assert report.batches_stuck == 1 and items(db)[0].status == "expired"


def test_a_lost_creation_is_found_and_adopted(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    item = queue(db, workspace_id=wid)
    client.api.lose_create = timeout_error()  # o lote nasceu lá, e a resposta se perdeu
    lost = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    assert (lost.status, lost.anthropic_batch_id, lost.error) == ("creating", None, "APITimeoutError")
    assert items(db)[0].status == "pending" and items(db)[0].batch_id == lost.id  # preso ao lote, não sai de novo
    assert batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=1)).orphans_removed == 0
    assert client.api.listed == 0  # dentro da folga, ninguém mexe
    report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    remote = client.api.only()
    assert report.orphans_removed == 1 and len(client.api.batches) == 1  # nada foi enviado duas vezes
    batch = only_batch(db)
    assert (batch.status, batch.anthropic_batch_id, batch.error) == ("submitted", remote.id, batches.ADOPTED)
    assert items(db)[0].status == "submitted"
    client.api.finish(remote.id, [succeeded(item.id, model=OPUS)])
    batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=10))
    assert items(db)[0].status == "applied" and only_batch(db).status == "deleted"


def test_a_creation_that_never_happened_goes_back_to_the_queue(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    queue(db, workspace_id=wid)
    client.api.fail_create = connection_error()  # a criação nem chegou lá
    lost = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    assert lost.status == "creating" and client.api.batches == {}
    # Um lote de outra ferramenta na mesma área de trabalho, com outro tamanho: nunca é tocado.
    foreign = client.api.create(requests=[{"custom_id": "x", "params": {}}, {"custom_id": "y", "params": {}}])
    batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    db.expire_all()
    assert db.get(AIBatch, lost.id).status == "creating" and client.api.listed == 1
    report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=16))
    assert report.orphans_removed == 0 and client.api.canceled == [] and client.api.deleted == []
    db.expire_all()
    assert (db.get(AIBatch, lost.id).status, db.get(AIBatch, lost.id).error) == ("create_failed", "lost:APIConnectionError")
    assert report.batches_submitted == 1 and items(db)[0].status == "submitted"  # voltou e saiu num lote novo
    assert client.api.batches[foreign.id].status == "in_progress" and len(client.api.batches) == 2


def test_a_handler_that_breaks_only_fails_its_own_item(db, session_factory, platform, handlers, client, caplog) -> None:
    wid = company(db)
    bad = queue(db, workspace_id=wid, key="a")
    good = queue(db, workspace_id=wid, key="b")
    handler = handlers["weekly_review"]
    handler.apply_error.add(bad.id)
    with caplog.at_level(logging.ERROR, logger="app.services.business.batches"):
        report = submit_and_finish(db, session_factory, client, lambda ids: [succeeded(i, model=OPUS) for i in ids])
    status = {item.id: (item.status, item.error_type) for item in items(db)}
    assert status == {bad.id: ("failed", "apply_error"), good.id: ("applied", None)}
    assert report.items_applied == 1 and "batch result apply failed" in caplog.text
    assert handler.finished_items == [(bad.id, "failed")] and only_batch(db).status == "deleted"
    assert sorted(handler.applied) == [(good.id, "ok")]


def test_a_handler_write_is_undone_when_its_apply_breaks(db, session_factory, platform, handlers, client) -> None:
    wid = company(db)
    bad = queue(db, workspace_id=wid)
    handler = handlers["weekly_review"]
    handler.apply_error.add(bad.id)
    handler.write_on_apply = AISpendCounter(period="2030-01", scope="eval", micro_usd=7)  # gravado antes de quebrar
    submit_and_finish(db, session_factory, client, lambda ids: [succeeded(i, model=OPUS) for i in ids])
    db.expire_all()
    assert db.scalar(select(func.count(AISpendCounter.id)).where(AISpendCounter.period == "2030-01")) == 0
    assert items(db)[0].status == "failed" and usage_rows(db)[0].outcome == "ok"  # a chamada foi paga e registrada


def test_an_item_without_a_result_is_retried(db, session_factory, platform, handlers, client, caplog) -> None:
    wid = company(db)
    queue(db, workspace_id=wid)
    with caplog.at_level(logging.ERROR, logger="app.services.business.batches"):
        report = submit_and_finish(db, session_factory, client, lambda ids: [])
    first, retry = items(db)
    assert (first.status, first.error_type) == ("expired", "missing_result") and report.items_retried == 1
    assert "batch result missing" in caplog.text and retry.attempt == 1


def test_the_network_review_runs_without_a_company(db, session_factory, platform, handlers, client) -> None:
    item = queue(db, "rede_review", workspace_id=None, key="rede_review:2026-W46", plan=None)
    assert item.workspace_id is None and platform.allowed_calls[-1]["workspace_id"] is None
    submit_and_finish(db, session_factory, client, lambda ids: [succeeded(i, model=OPUS) for i in ids], kind="rede_review")
    assert items(db)[0].status == "applied" and usage_rows(db)[0].workspace_id is None


# ---------- o resto do ciclo ----------

def test_a_poll_with_nothing_to_do_never_builds_a_client(session_factory, platform, monkeypatch) -> None:
    monkeypatch.setattr(batches, "make_client", lambda *a, **k: pytest.fail("criou um cliente sem precisar"))
    assert batches.poll(session_factory, now=NOW) == batches.PollReport()


def test_the_client_needs_the_main_key_and_uses_the_batch_key(monkeypatch) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "anthropic_background_api_key", "chave-do-segundo-plano")
    with pytest.raises(RuntimeError):
        batches.make_client()
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-principal")
    assert batches.make_client().api_key == "chave-do-segundo-plano"
    assert batches.make_client("main").api_key == "chave-principal"
    made = batches.make_client("background")
    assert made.max_retries == batches.CLIENT_RETRIES and made.timeout == batches.CLIENT_TIMEOUT


def test_handlers_are_registered_by_kind(monkeypatch) -> None:
    handler = FakeHandler("doc_recheck")
    monkeypatch.setitem(batches._HANDLERS, "doc_recheck", handler)
    assert batches.handler_for("doc_recheck") is handler
    with pytest.raises(ValueError):
        batches.register_handler(FakeHandler("nao_existe"))
    monkeypatch.delitem(batches._HANDLERS, "site_reread", raising=False)
    with pytest.raises(LookupError):
        batches.handler_for("site_reread")


def test_old_rows_are_purged_after_90_days(db, platform) -> None:
    wid = company(db)
    old = NOW - timedelta(days=91)
    final = queue(db, workspace_id=wid, key="velho-final", now=old)
    still_open = queue(db, workspace_id=wid, key="velho-aberto", now=old)
    recent = queue(db, workspace_id=wid, key="novo", now=NOW - timedelta(days=89))
    db.get(AIBatchItem, final.id).status = "applied"
    db.add(AIBatch(id="b" * 36, kind="weekly_review", status="deleted", created_at=old, updated_at=old))
    db.add(AIBatch(id="c" * 36, kind="weekly_review", status="deleted", created_at=NOW, updated_at=NOW))
    db.commit()
    assert batches.purge_old(db, now=NOW) == 2
    db.commit()
    assert sorted(i.id for i in items(db)) == sorted([still_open.id, recent.id])
    assert [b.id for b in db.scalars(select(AIBatch))] == ["c" * 36]


# ---------- o agendador ----------

def test_the_poll_job_is_always_registered_with_the_purge(session_factory, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ai_batch_poll_minutes", 7)
    assert not settings.ai_background_active  # tudo desligado e o poll continua (drena o que já foi pago)
    service = SchedulerService(session_factory=session_factory)
    service.start()
    try:
        poll = service.scheduler.get_job("ai-batches-poll")
        assert poll is not None and poll.trigger.interval == timedelta(minutes=7)
        assert poll.max_instances == 1 and poll.coalesce is True
        purge = service.scheduler.get_job("ai-batches-purge")
        assert purge is not None and purge.trigger.interval == timedelta(hours=24)
        assert timedelta(0) < purge.next_run_time - datetime.now(UTC) <= timedelta(minutes=10)
    finally:
        service.shutdown()


def test_the_scheduler_jobs_never_raise(session_factory, monkeypatch, caplog) -> None:
    monkeypatch.setattr(batches, "poll", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("banco fora do ar")))
    service = SchedulerService(session_factory=session_factory)
    with caplog.at_level(logging.ERROR, logger="app.services.scheduler_service"):
        assert service.poll_ai_batches() == batches.PollReport()
    assert "AI batch poll failed" in caplog.text
    monkeypatch.setattr(batches, "purge_old", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("banco fora do ar")))
    with caplog.at_level(logging.ERROR, logger="app.services.scheduler_service"):
        assert service.purge_ai_batches() == 0
    assert "AI batch purge failed" in caplog.text


def test_the_scheduler_purge_commits(session_factory, caplog) -> None:
    with session_factory() as db:
        old = NOW - timedelta(days=100)
        db.add(AIBatch(id="d" * 36, kind="sleep", status="deleted", created_at=old, updated_at=old))
        db.commit()
    with caplog.at_level(logging.INFO, logger="app.services.scheduler_service"):
        assert SchedulerService(session_factory=session_factory).purge_ai_batches(now=NOW) == 1
    assert "AI batches purged source=scheduler count=1" in caplog.text
    with session_factory() as db:
        assert db.scalar(select(func.count(AIBatch.id))) == 0


# ---------- com a frente A de verdade (rodam quando ela estiver pronta) ----------

def _contracts_ready(db) -> None:
    probe = ai_router.route("weekly_review")
    kwargs = ai_router.request_kwargs(probe, system_fixed="x", context=None, messages=[{"role": "user", "content": "x"}],
                                      schema={"type": "object"})
    try:
        ai_router.batch_params(kwargs, estimated_prompt_tokens=10)
        ai_budget.reset_cache()
        ai_router.record_batch_usage(db, workspace_id=None, task="weekly_review", model_requested=OPUS, effort=None,
                                     message=None, outcome="batch_expired")
    except NotImplementedError as exc:
        db.rollback()
        pytest.skip(f"a frente A ainda não implementou: {exc}")
    db.rollback()


def test_with_the_real_router_and_budget_the_cycle_costs_half(db, session_factory, handlers, client, monkeypatch) -> None:
    _contracts_ready(db)
    background_on(monkeypatch)
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 25.0)
    ai_budget.reset_cache()
    wid = company(db, plan="studio")
    ceiling = batches.estimate_ceiling_micro_usd(OPUS, input_tokens=2_000, max_tokens=500)
    item = queue(db, workspace_id=wid, ceiling=ceiling, plan="studio")
    assert item is not None and item.reserved_micro_usd == ceiling
    batch = batches.submit_pending(db, kind="weekly_review", client=client, now=NOW)
    params = client.api.batches[batch.anthropic_batch_id].requests[0]["params"]
    assert "fallbacks" not in params and "betas" not in params and "stream" not in params
    client.api.finish(batch.anthropic_batch_id, [succeeded(item.id, model=OPUS, input_tokens=2_000, output_tokens=500)])
    batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))
    [row] = usage_rows(db)
    expected = pricing.cost_micro_usd(OPUS, pricing.TokenUsage(input=2_000, output=500), batch=True)
    assert (row.batch, row.origin, row.cost_micro_usd, row.workspace_id) == (True, "background", expected, wid)
    assert items(db)[0].cost_micro_usd == expected
    assert db.scalar(select(AISpendCounter.micro_usd).where(AISpendCounter.scope == "background")) == expected


def test_with_the_real_budget_the_kill_switch_and_the_daily_cap_hold(db, monkeypatch) -> None:
    _contracts_ready(db)
    background_on(monkeypatch)
    ai_budget.reset_cache()
    wid = company(db, plan="free")
    too_much = settings.background_daily_cap_micro_usd("free") + 1
    assert queue(db, workspace_id=wid, ceiling=too_much, plan="free") is None
    monkeypatch.setattr(settings, "ai_background_enabled", False)
    assert queue(db, workspace_id=wid, ceiling=1, plan="free", key="outra") is None
    assert items(db) == []
