"""Ações tipadas (F1.0): tipos e níveis, registro idempotente, executor com recibo, falha, aprovação e desfazer."""

import pytest
from sqlalchemy import func, select

from app.models.business_brain import AgentMessage, AgentThread, BrainFact
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.services.business import actions, brain, plans
from app.services.business.actions import ActionFailed, ActionSpec, ExecutionResult
from app.tests.mira_phase1_support import activity_lines, make_company


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def wid(db) -> int:
    account = make_company(db)
    db.add(AgentThread(id="thread-1", workspace_id=account.workspace_id, title="Oi"))
    db.flush()
    db.add(AgentMessage(id="message-1", thread_id="thread-1", role="assistant", text="Anotei."))
    db.commit()
    return account.workspace_id


@pytest.fixture()
def remember(monkeypatch):
    """Um executor de verdade para remember_fact (a F1.3 registra os dela), com desfazer."""

    def run(db, action: MiraAction) -> ExecutionResult:
        result = brain.learn(
            db, action.workspace_id, layer=action.payload["layer"], text=action.payload["text"], source_type="owner",
            actor="agent", log=False,
        )
        if action.payload.get("fail"):
            raise ActionFailed("Não consegui anotar agora. Tenta de novo?")
        return ExecutionResult(
            receipt=f"Anotei no Cérebro: {result.fact.text}", summary="Informação nova no Cérebro: Identidade",
            result={"factId": result.fact.id},
        )

    def undo(db, action: MiraAction) -> str:
        fact = db.get(BrainFact, action.result["factId"])
        brain.erase_fact(db, action.workspace_id, fact)
        return "Anotação desfeita"

    monkeypatch.setitem(actions._EXECUTORS, "remember_fact", run)
    monkeypatch.setitem(actions._UNDO, "remember_fact", undo)


def register(db, wid: int, payload: dict | None = None, *, type: str = "remember_fact", level: str = "N3", **kwargs):
    payload = payload if payload is not None else {"layer": "identity", "text": "Sábado: 9h às 13h"}
    kwargs.setdefault("thread_id", "thread-1")
    kwargs.setdefault("message_id", "message-1")
    key = actions.make_idempotency_key(
        thread_id=kwargs["thread_id"], message_id=kwargs["message_id"], type=type, payload=payload
    )
    kwargs.setdefault("idempotency_key", key)
    return actions.register(db, wid, type=type, payload=payload, level=level, **kwargs)


def signals(db, wid: int) -> list[tuple]:
    rows = db.scalars(select(MiraSignal).where(MiraSignal.workspace_id == wid).order_by(MiraSignal.id))
    return [(s.kind, s.reason, s.value) for s in rows]


# ---------- tipos, níveis e registro ----------

def test_catalog_levels_and_never_list() -> None:
    assert actions.LEVELS == ("N0", "N1", "N2", "N3")
    assert actions.LEVEL_LABELS == {"N0": "Só ler", "N1": "Sugerir", "N2": "Agir com aprovação", "N3": "Agir sozinha"}
    assert actions.PERMISSION_LEVELS == {"read": "N0", "suggest": "N1", "approve": "N2", "auto": "N3"}
    assert set(actions.ACTION_TYPES) == {
        "remember_fact", "correct_fact", "forget_fact", "create_reminder", "create_payable", "show_requirements",
        "open_screen", "confirm_segment", "ingest_document", "accountant_package", "whatsapp_reply",
    }
    assert actions.ACTION_TYPES["confirm_segment"].level == "N2"
    assert actions.ACTION_TYPES["show_requirements"].max_level == "N0"
    assert not actions.NEVER_TYPES & set(actions.ACTION_TYPES)
    assert {"transfer_money", "delete_account", "change_password"} <= actions.NEVER_TYPES


def test_register_is_idempotent(db, wid) -> None:
    first = register(db, wid)
    again = register(db, wid, {"layer": "identity", "text": "  sábado: 9H às 13h "})  # mesmo pedido, outra grafia
    db.commit()
    assert first.created and not again.created
    assert again.action.id == first.action.id
    assert first.action.status == "pending" and first.action.level == "N3"
    assert db.scalar(select(func.count()).select_from(MiraAction)) == 1
    other_message = register(db, wid, message_id=None)
    assert other_message.created and other_message.action.id != first.action.id


def test_the_same_key_in_another_company_is_another_action(db, wid) -> None:
    other = make_company(db, email="outra@example.com").workspace_id
    first = register(db, wid, idempotency_key="k" * 64)
    second = register(db, other, thread_id=None, message_id=None, idempotency_key="k" * 64)
    assert first.created and second.created and first.action.workspace_id != second.action.workspace_id


@pytest.mark.parametrize(
    ("type", "level"),
    [("transfer_money", "N2"), ("send_whatsapp", "N2"), ("confirm_segment", "N3"), ("show_requirements", "N1"),
     ("remember_fact", "never")],
)
def test_register_refuses_unknown_never_and_above_the_ceiling(db, wid, type, level) -> None:
    with pytest.raises(actions.ActionNotAllowed):
        register(db, wid, type=type, level=level)


def test_lower_level_than_the_default_is_allowed(db, wid) -> None:
    assert register(db, wid, level="N2").action.level == "N2"


def test_register_checks_the_plan_on_the_server(db, wid, monkeypatch) -> None:
    monkeypatch.setitem(actions.ACTION_TYPES, "create_payable", ActionSpec("N3", "N3", plan="pro"))
    with pytest.raises(plans.PlanRequired):
        register(db, wid, {"title": "Pagar o aluguel"}, type="create_payable")


def test_thread_and_message_must_be_of_the_same_company(db, wid) -> None:
    other = make_company(db, email="outra@example.com").workspace_id
    with pytest.raises(actions.ActionNotFound):
        register(db, other)
    with pytest.raises(actions.ActionNotFound):
        register(db, wid, thread_id="thread-1", message_id="nao-existe")
    with pytest.raises(actions.ActionNotFound):
        register(db, other, thread_id=None, message_id="message-1")


@pytest.mark.parametrize("payload", [["lista"], {"quando": object()}])
def test_register_refuses_payloads_that_are_not_json_objects(db, wid, payload) -> None:
    with pytest.raises(ValueError):
        actions.register(
            db, wid, thread_id=None, message_id=None, type="open_screen", payload=payload, level="N0",
            idempotency_key="k1",
        )


def test_idempotency_key_normalizes_case_and_spaces() -> None:
    key = actions.make_idempotency_key(thread_id="t", message_id="m", type="remember_fact", payload={"text": "Aceita  PIX"})
    same = actions.make_idempotency_key(thread_id="t", message_id="m", type="remember_fact", payload={"text": "aceita pix"})
    other = actions.make_idempotency_key(thread_id="t", message_id="m2", type="remember_fact", payload={"text": "aceita pix"})
    assert key == same != other and len(key) == 64


# ---------- executar, falhar, aprovar, desfazer ----------

def test_execute_writes_the_receipt_the_history_and_runs_only_once(db, wid, remember) -> None:
    action = register(db, wid).action
    done = actions.execute(db, action)
    db.commit()

    assert done.status == "executed" and done.executed_at is not None
    assert done.receipt == "Anotei no Cérebro: Sábado: 9h às 13h"
    assert activity_lines(db, wid) == [("agent", "action_remember_fact", "Informação nova no Cérebro: Identidade")]
    assert actions.execute(db, done).status == "executed"  # já feita: nada roda de novo
    assert db.scalar(select(func.count()).select_from(BrainFact)) == 1
    assert actions.action_out(done)["canUndo"] is True


def test_failed_executor_leaves_nothing_written_and_can_be_retried(db, wid, remember) -> None:
    action = register(db, wid, {"layer": "identity", "text": "Aceita Pix", "fail": True}).action
    failed = actions.execute(db, action)
    db.commit()

    assert failed.status == "failed"
    assert actions.action_out(failed)["error"] == "Não consegui anotar agora. Tenta de novo?"
    assert db.scalar(select(func.count()).select_from(BrainFact)) == 0  # o que o executor gravou saiu
    assert signals(db, wid) == [("action_failed", None, "remember_fact")]
    failed.payload = {"layer": "identity", "text": "Aceita Pix"}
    db.flush()
    assert actions.execute(db, failed).status == "executed"


def test_unexpected_executor_error_rolls_back_its_writes(db, wid, monkeypatch) -> None:
    def broken(db, action):
        brain.learn(db, action.workspace_id, layer="identity", text="Meio feito", source_type="owner", actor="agent")
        raise RuntimeError("bug")

    monkeypatch.setitem(actions._EXECUTORS, "remember_fact", broken)
    action = register(db, wid).action
    with pytest.raises(RuntimeError):
        actions.execute(db, action)
    assert db.scalar(select(func.count()).select_from(BrainFact)) == 0


def test_type_without_executor_is_refused(db, wid, monkeypatch) -> None:
    monkeypatch.delitem(actions._EXECUTORS, "open_screen")  # a F1.3 registrou o dela: aqui, um tipo ainda sem executor
    action = register(db, wid, {"screen": "conexoes"}, type="open_screen", level="N0").action
    with pytest.raises(actions.ActionStateError, match="Ainda não sei fazer isso"):
        actions.execute(db, action)


def test_approve_runs_the_action_and_dismiss_keeps_the_reason(db, wid, remember) -> None:
    approved = register(db, wid, level="N2").action
    result = actions.decide(db, wid, approved.id, decision="accept")
    db.commit()
    assert result.status == "executed" and result.decided_at is not None
    with pytest.raises(actions.ActionStateError, match="já foi decidida"):
        actions.decide(db, wid, approved.id, decision="dismiss")

    dismissed = register(db, wid, {"layer": "identity", "text": "Domingo: fechado"}, level="N2").action
    actions.decide(db, wid, dismissed.id, decision="dismiss", reason="wrong")
    db.commit()
    assert dismissed.status == "dismissed" and dismissed.decided_at is not None
    with pytest.raises(actions.ActionStateError):
        actions.execute(db, dismissed)
    assert signals(db, wid) == [
        ("action_accepted", None, "remember_fact"), ("action_dismissed", "wrong", "remember_fact")
    ]
    lines = [line[1:] for line in activity_lines(db, wid)]
    assert ("action_accepted", "Proposta aprovada") in lines and ("action_dismissed", "Proposta descartada") in lines


def test_decide_validates_and_isolates_companies(db, wid, remember) -> None:
    action = register(db, wid, level="N2").action
    other = make_company(db, email="outra@example.com").workspace_id
    with pytest.raises(actions.ActionNotFound):
        actions.decide(db, other, action.id, decision="accept")
    with pytest.raises(actions.ActionNotFound):
        actions.undo(db, other, action.id)
    with pytest.raises(actions.ActionNotFound):
        actions.get_action(db, wid, "x" * 80)
    with pytest.raises(ValueError):
        actions.decide(db, wid, action.id, decision="talvez")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        actions.decide(db, wid, action.id, decision="dismiss", reason="porque sim")
    assert action.status == "pending"


def test_undo_reverses_the_action(db, wid, remember) -> None:
    action = actions.execute(db, register(db, wid).action)
    db.commit()

    undone = actions.undo(db, wid, action.id)
    db.commit()

    assert undone.status == "undone" and undone.undone_at is not None
    assert db.scalar(select(func.count()).select_from(BrainFact)) == 0
    assert activity_lines(db, wid)[-1] == ("owner", "action_remember_fact_undone", "Anotação desfeita")
    assert signals(db, wid)[-1] == ("action_undone", None, "remember_fact")
    with pytest.raises(actions.ActionStateError):
        actions.undo(db, wid, action.id)
    assert actions.action_out(undone)["canUndo"] is False


def test_undo_failure_keeps_the_action_done(db, wid, remember, monkeypatch) -> None:
    def refuse(db, action):
        raise ActionFailed("Esse lembrete já passou, não dá mais para desfazer.")

    monkeypatch.setitem(actions._UNDO, "remember_fact", refuse)
    action = actions.execute(db, register(db, wid).action)
    with pytest.raises(actions.ActionStateError, match="já passou"):
        actions.undo(db, wid, action.id)
    assert action.status == "executed" and action.undone_at is None


def test_type_without_undo_cannot_be_undone(db, wid, monkeypatch) -> None:
    monkeypatch.setitem(
        actions._EXECUTORS, "open_screen", lambda db, action: ExecutionResult(receipt="Abri Conexões")
    )
    action = actions.execute(db, register(db, wid, {"screen": "conexoes"}, type="open_screen", level="N0").action)
    assert action.status == "executed" and activity_lines(db, wid) == []  # sem summary, sem linha no Histórico
    with pytest.raises(actions.ActionStateError, match="não dá para desfazer"):
        actions.undo(db, wid, action.id)


def test_executor_decorator_only_accepts_known_types() -> None:
    with pytest.raises(ValueError):
        actions.executor("transfer_money")


def test_signal_has_no_free_text_columns(db, wid) -> None:
    signal = actions.record_signal(db, wid, kind="gap", value="integração de pagamentos", channel="chat", reason="x" * 99)
    db.flush()
    assert len(signal.reason) == 40 and signal.release is None
    assert {column.name for column in MiraSignal.__table__.columns} == {
        # topic (migração 0025): id de lista fechada calculado pelo código (rede.topic_for), nunca texto livre.
        "id", "workspace_id", "kind", "ref", "reason", "value", "channel", "release", "topic", "created_at"
    }
