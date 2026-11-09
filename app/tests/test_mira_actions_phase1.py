"""Executores da Fase 1 (F1.3): cada tipo de ação confere o que recebe, grava com recibo e Histórico, e o "Desfazer"
e o "Corrigir" mexem no Cérebro e nos lembretes de verdade. A empresa vem sempre da ação, nunca do conteúdo."""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select

from app.models.business_brain import AgentMessage, AgentThread, BrainFact
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.models.owner_reminder import OwnerReminder
from app.services.business import actions, brain, plans
from app.tests.mira_phase1_support import activity_lines, make_company
from app.utils.datetime_utils import now_utc


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def company(db):
    account = make_company(db, plan="free", name="Pizzaria do João")
    db.add(AgentThread(id="thread-1", workspace_id=account.workspace_id, title="Oi"))
    db.flush()
    db.add(AgentMessage(id="message-1", thread_id="thread-1", role="assistant", text="Entendi."))
    db.commit()
    return account


def item(**fields):
    base = dict.fromkeys(
        ("layer", "key", "text", "match", "title", "due_at", "repeat", "amount_cents", "payee", "job", "goal", "screen", "segment")
    )
    return SimpleNamespace(**{**base, **fields})


def run(db, account, action_type: str, payload: dict, *, key: str | None = None) -> MiraAction:
    spec = actions.ACTION_TYPES[action_type]
    idempotency = key or actions.make_idempotency_key(thread_id="thread-1", message_id=None, type=action_type, payload=payload)
    registered = actions.register(
        db, account.workspace_id, thread_id="thread-1", message_id="message-1", type=action_type, payload=payload,
        level=spec.level, idempotency_key=idempotency,
    )
    action = registered.action
    if spec.level != "N2":
        actions.execute(db, action)
    elif action_type == "forget_fact":
        # Apagar pela conversa é cartão (decisão D1): aqui, o dono aprova e o executor roda.
        action = actions.decide(db, account.workspace_id, action.id, decision="accept")
    db.commit()
    return action


def future(days: int = 30) -> str:
    return (now_utc() + timedelta(days=days)).astimezone(actions.TIMEZONE).strftime("%Y-%m-%dT09:00")


def facts(db, wid: int) -> list[tuple[str, str, str | None]]:
    rows = db.scalars(select(BrainFact).where(BrainFact.workspace_id == wid).order_by(BrainFact.id))
    return [(f.text, f.status, f.key) for f in rows]


def signals(db, wid: int) -> list[tuple]:
    rows = db.scalars(select(MiraSignal).where(MiraSignal.workspace_id == wid).order_by(MiraSignal.id))
    return [(s.kind, s.reason, s.value) for s in rows]


# ---------- cada tipo confere o que recebe ----------

@pytest.mark.parametrize(
    "turn_item",
    [
        item(type="remember_fact", layer="routines", text="Rotina"),  # Rotinas muda na tela Rotinas
        item(type="remember_fact", layer="identity", text="   "),
        item(type="correct_fact", match="Sábado", text=None),
        item(type="forget_fact"),
        item(type="create_reminder", title="Pagar", due_at="sexta"),  # a data tem de vir pronta, em AAAA-MM-DDTHH:MM
        item(type="create_reminder", title=" ", due_at="2027-01-01T09:00"),
        item(type="open_screen", screen="painel"),
        item(type="confirm_segment", segment="generico"),  # o genérico nunca é palpite
        item(type="confirm_segment", segment="clinica"),
        item(type="transfer_money"),
        item(type="whatever"),
    ],
)
def test_invalid_inputs_are_left_out(turn_item) -> None:
    assert actions.payload_from_turn(turn_item) is None


def test_valid_inputs_are_normalized() -> None:
    assert actions.payload_from_turn(item(type="remember_fact", layer="identity", key="Hours.Sat", text=" Sábado,  9h às 13h ")) == {
        "layer": "identity", "key": "hours.sat", "text": "Sábado, 9h às 13h",
    }
    assert actions.payload_from_turn(item(type="remember_fact", layer="identity", key="não é chave!", text="x"))["key"] is None
    assert actions.payload_from_turn(
        item(type="create_payable", title="Aluguel", due_at="2027-01-10T09:00", repeat="sometimes", amount_cents=-5, payee=" Seu Zé ")
    ) == {"title": "Aluguel", "dueAt": "2027-01-10T09:00", "repeat": "none", "amountCents": None, "payee": "Seu Zé"}
    assert actions.payload_from_turn(item(type="show_requirements", job="invented_job", goal="x"))["job"] == "other"
    assert actions.payload_from_turn(item(type="show_requirements", job="charge_customers", goal=None)) == {
        "job": "charge_customers", "goal": None,
    }


def test_the_level_comes_from_the_type_never_from_the_model(db, company) -> None:
    payload = {"title": "Pagar", "dueAt": future(), "repeat": "none"}
    with pytest.raises(actions.ActionNotAllowed):
        actions.register(
            db, company.workspace_id, thread_id="thread-1", message_id="message-1", type="confirm_segment",
            payload={"segment": "beleza"}, level="N3", idempotency_key="k" * 64,
        )
    assert run(db, company, "create_reminder", payload).level == "N3"
    assert run(db, company, "confirm_segment", {"segment": "beleza"}).level == "N2"


def test_free_plan_cannot_register_what_is_pro(db, company, monkeypatch) -> None:
    monkeypatch.setitem(actions.ACTION_TYPES, "create_payable", actions.ActionSpec("N3", "N3", plan="pro"))
    with pytest.raises(plans.PlanRequired):
        run(db, company, "create_payable", {"title": "Aluguel", "dueAt": future(), "repeat": "none", "amountCents": 1, "payee": None})
    assert db.scalar(select(func.count()).select_from(MiraAction)) == 0


# ---------- anotar, corrigir, desfazer, apagar ----------

def test_remember_writes_a_confirmed_fact_with_the_receipt_and_the_history(db, company) -> None:
    wid = company.workspace_id
    action = run(db, company, "remember_fact", {"layer": "identity", "key": "hours.sat", "text": "Sábado, 9h às 13h"})
    assert action.status == "executed"
    assert action.receipt == "Anotei no Cérebro: Sábado, 9h às 13h"
    assert actions.can_undo(action)
    fact = db.get(BrainFact, action.result["factId"])
    assert (fact.text, fact.key, fact.source, fact.status) == ("Sábado, 9h às 13h", "hours.sat", "owner", "confirmed")
    assert fact.source_ref == "thread:thread-1/message:message-1"
    assert activity_lines(db, wid)[-1] == ("agent", "brain_fact_added", "Informação nova no Cérebro: Identidade")


def test_a_known_fact_is_not_written_again_and_has_no_undo(db, company) -> None:
    first = run(db, company, "remember_fact", {"layer": "identity", "key": None, "text": "Aceitamos Pix"})
    # Na mesma conversa, o mesmo pedido é a mesma ação (a chave ignora maiúsculas e espaços).
    assert run(db, company, "remember_fact", {"layer": "identity", "key": None, "text": "aceitamos  pix"}).id == first.id
    # Pedido de outro lugar (outra chave), com o mesmo texto: o Cérebro já sabia.
    again = run(db, company, "remember_fact", {"layer": "identity", "key": None, "text": "aceitamos pix"}, key="b" * 64)
    assert again.receipt == "Isso eu já sabia: Aceitamos Pix"
    assert not actions.can_undo(again)
    assert len(facts(db, company.workspace_id)) == 1


def test_undo_of_an_update_brings_the_old_value_back_and_blanks_the_text(db, company) -> None:
    wid = company.workspace_id
    run(db, company, "remember_fact", {"layer": "identity", "key": "hours.sat", "text": "Sábado, 8h às 12h"})
    update = run(db, company, "remember_fact", {"layer": "identity", "key": "hours.sat", "text": "Sábado, 9h às 13h"})
    assert update.receipt == "Atualizei no Cérebro: Sábado, 9h às 13h"
    assert [(t, s) for t, s, _ in facts(db, wid)] == [("Sábado, 8h às 12h", "superseded"), ("Sábado, 9h às 13h", "confirmed")]

    undone = actions.undo(db, wid, update.id)
    db.commit()
    assert undone.status == "undone"
    assert facts(db, wid) == [("Sábado, 8h às 12h", "confirmed", "hours.sat")]
    # O texto sai do recibo e do pedido guardado: apagar é de verdade.
    assert undone.receipt == "Anotação desfeita" and undone.payload["text"] is None
    assert activity_lines(db, wid)[-1] == ("owner", "action_remember_fact_undone", "Anotação desfeita no Cérebro: Identidade")


def test_correct_from_the_receipt_changes_the_fact_and_the_receipt(db, company) -> None:
    wid = company.workspace_id
    action = run(db, company, "remember_fact", {"layer": "identity", "key": "hours.sat", "text": "Sábado, 9h às 13h"})
    corrected = actions.correct_action(db, wid, action.id, text="Sábado, 9h às 14h")
    db.commit()
    assert corrected.receipt == "Corrigi no Cérebro: Sábado, 9h às 14h"
    assert ("Sábado, 9h às 14h", "confirmed", "hours.sat") in facts(db, wid)
    assert db.get(BrainFact, corrected.result["factId"]).source == "owner_edit"
    assert ("fact_corrected", "owner", "identity") in signals(db, wid)
    # Desfazer depois da correção tira as duas versões (a anotação inteira).
    actions.undo(db, wid, corrected.id)
    db.commit()
    assert facts(db, wid) == []


def test_correct_and_forget_find_the_fact_by_place_or_by_text(db, company) -> None:
    wid = company.workspace_id
    run(db, company, "remember_fact", {"layer": "finance", "key": None, "text": "Aceitamos Pix e cartão"})
    corrected = run(db, company, "correct_fact", {"match": "aceitamos pix e cartão", "key": None, "text": "Aceitamos só Pix"})
    assert corrected.receipt == "Corrigi no Cérebro: Aceitamos só Pix"
    missing = run(db, company, "correct_fact", {"match": "Não existe isso", "key": None, "text": "x"})
    assert (missing.status, missing.result["error"]) == ("failed", actions.FACT_NOT_FOUND)

    forgotten = run(db, company, "forget_fact", {"match": "Aceitamos só Pix", "key": None})
    assert forgotten.receipt == "Apaguei do Cérebro uma informação de Financeiro"
    assert forgotten.payload["match"] is None
    assert not actions.can_undo(forgotten)
    assert facts(db, wid) == []
    # As anotações e correções dessa informação perdem o texto (recibo e pedido).
    for earlier in db.scalars(select(MiraAction).where(MiraAction.type.in_(("remember_fact", "correct_fact")))):
        if earlier.status == "executed":
            assert earlier.receipt == "Informação apagada do Cérebro"
            assert earlier.payload.get("text") is None
    assert ("fact_deleted", "owner_edit", "finance") in signals(db, wid)


def test_a_fact_of_another_company_is_never_touched(db, company) -> None:
    other = make_company(db, email="outra@example.com")
    db.add(BrainFact(workspace_id=other.workspace_id, layer="identity", text="Segredo da outra", source="owner"))
    db.commit()
    failed = run(db, company, "forget_fact", {"match": "Segredo da outra", "key": None})
    assert failed.status == "failed"
    assert db.scalar(select(func.count()).select_from(BrainFact).where(BrainFact.workspace_id == other.workspace_id)) == 1


# ---------- lembretes e contas a pagar ----------

def test_reminder_receipt_undo_and_the_date_rules(db, company) -> None:
    wid = company.workspace_id
    due = future(10)
    action = run(db, company, "create_reminder", {"title": "pagar o freelancer", "dueAt": due, "repeat": "none"})
    reminder = db.get(OwnerReminder, action.result["reminderId"])
    assert (reminder.title, reminder.kind, reminder.status, reminder.source_action_id) == ("pagar o freelancer", "reminder", "open", action.id)
    assert action.receipt.startswith("Lembrete marcado: pagar o freelancer · ")
    assert action.receipt.endswith(", 9h")
    assert activity_lines(db, wid)[-1] == ("agent", "reminder_create", "Lembrete criado")

    actions.undo(db, wid, action.id)
    db.commit()
    db.refresh(reminder)
    assert reminder.status == "cancelled"

    past = run(db, company, "create_reminder", {"title": "ontem", "dueAt": "2020-01-01T09:00", "repeat": "none"})
    assert (past.status, past.result["error"]) == ("failed", "Essa data já passou. Me diz outra?")
    assert ("action_failed", None, "create_reminder") in signals(db, wid)


def test_payable_receipt_has_the_amount_and_the_repeat(db, company) -> None:
    action = run(
        db, company, "create_payable",
        {"title": "pagar o aluguel", "dueAt": future(40), "repeat": "monthly", "amountCents": 150050, "payee": "Seu Zé"},
    )
    reminder = db.get(OwnerReminder, action.result["reminderId"])
    assert (reminder.kind, reminder.amount_cents, reminder.payee, reminder.repeat) == ("payable", 150050, "Seu Zé", "monthly")
    assert action.receipt.startswith("Conta a pagar marcada: pagar o aluguel · R$ 1.500,50 · ")
    assert "· todo dia " in action.receipt


def test_the_same_request_in_the_same_conversation_runs_once(db, company) -> None:
    payload = {"title": "pagar o freelancer", "dueAt": future(), "repeat": "none"}
    first, second = run(db, company, "create_reminder", payload), run(db, company, "create_reminder", dict(payload))
    assert first.id == second.id
    assert db.scalar(select(func.count()).select_from(OwnerReminder)) == 1


# ---------- o que falta, abrir tela, ramo ----------

def test_requirements_are_computed_by_code_for_the_plan(db, company) -> None:
    action = run(db, company, "show_requirements", {"job": "charge_customers", "goal": "cobrar meus clientes todo dia 5"})
    assert action.level == "N0" and action.status == "executed"
    items = {item["id"]: item for item in action.result["items"]}
    assert items["plan:pro"]["status"] == "plan"  # Grátis: o plano Pro falta
    soon = [item for item in action.result["items"] if item["status"] == "soon"]
    assert soon and all(item["detail"] == "em breve" for item in soon)  # pagamentos e WhatsApp ainda não existem
    assert action.result["known"] and not action.result["ready"]
    assert action.result["goal"] == "cobrar meus clientes todo dia 5"
    assert action.receipt == action.result["summary"]


def test_requirements_for_an_unknown_job_say_mira_does_not_know_yet(db, company) -> None:
    action = run(db, company, "show_requirements", {"job": "other", "goal": "emitir boletos pelo banco"})
    assert action.result["known"] is False and action.result["items"] == []
    assert action.receipt == "Ainda não sei fazer isso: emitir boletos pelo banco"


def test_interest_is_a_signal_once_per_card(db, company) -> None:
    wid = company.workspace_id
    action = run(db, company, "show_requirements", {"job": "charge_customers", "goal": None})
    actions.note_interest(db, wid, action.id)
    actions.note_interest(db, wid, action.id)
    db.commit()
    assert action.result["interested"] is True
    assert [s for s in signals(db, wid) if s[0] == "feature_interest"] == [("feature_interest", None, "charge_customers")]


def test_open_screen_is_a_button_to_the_screen(db, company) -> None:
    action = run(db, company, "open_screen", {"screen": "conexoes"})
    assert action.result == {"screen": "conexoes", "path": "/conexoes", "title": "Conexões"}
    assert action.receipt == "Abrir Conexões"


def test_confirm_segment_waits_for_the_owner_and_sets_the_segment_on_yes(db, company) -> None:
    wid = company.workspace_id
    card = run(db, company, "confirm_segment", {"segment": "restaurante_delivery"})
    assert card.status == "pending"
    assert company.workspace.segment is None
    done = actions.decide(db, wid, card.id, decision="accept")
    db.commit()
    assert done.status == "executed" and done.receipt == "Ramo confirmado: Restaurante e delivery"
    db.refresh(company.workspace)
    assert company.workspace.segment == "restaurante_delivery"
    with pytest.raises(actions.ActionStateError):
        actions.decide(db, wid, card.id, decision="accept")


def test_the_reason_can_come_after_now_not_and_only_once(db, company) -> None:
    wid = company.workspace_id
    card = run(db, company, "confirm_segment", {"segment": "beleza"})
    actions.decide(db, wid, card.id, decision="dismiss")
    actions.decide(db, wid, card.id, decision="dismiss", reason="wrong")
    actions.decide(db, wid, card.id, decision="dismiss", reason="not_needed")  # o primeiro motivo vale
    db.commit()
    assert [s for s in signals(db, wid) if s[0] == "action_dismissed"] == [("action_dismissed", "wrong", "confirm_segment")]
    with pytest.raises(actions.ActionStateError):
        actions.decide(db, wid, card.id, decision="accept")


def test_accepting_rechecks_the_plan(db, company, monkeypatch) -> None:
    card = run(db, company, "confirm_segment", {"segment": "beleza"})
    monkeypatch.setitem(actions.ACTION_TYPES, "confirm_segment", actions.ActionSpec("N2", "N2", plan="studio"))
    with pytest.raises(plans.PlanRequired):
        actions.decide(db, company.workspace_id, card.id, decision="accept")


def test_brain_facts_from_actions_keep_the_owner_authority(db, company) -> None:
    wid = company.workspace_id
    brain.learn(db, wid, layer="identity", key="hours.sat", text="Sábado, 8h às 12h", source_type="site", actor="agent")
    db.commit()
    action = run(db, company, "remember_fact", {"layer": "identity", "key": "hours.sat", "text": "Sábado, 9h às 13h"})
    assert action.result["outcome"] == "superseded"  # o dono vale mais que o site
