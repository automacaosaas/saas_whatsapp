"""O mesmo pedido na mesma conversa só reaproveita a ação enquanto o efeito dela ainda vale (revisão B1).

Pedir de novo um lembrete que o dono apagou, uma anotação que ele apagou no Cérebro ou o que falta para um trabalho
depois de trocar de plano não pode devolver o recibo antigo sem fazer nada: o lembrete tem de existir, a informação tem
de voltar e o cartão do que falta é calculado de novo. Enquanto o efeito vale, nada se repete (sem lembrete duplicado).
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.models.business_brain import AgentMessage, AgentThread, BrainFact
from app.models.mira_action import MiraAction
from app.models.owner_reminder import OwnerReminder
from app.schemas.business import TurnAction
from app.services.business import actions
from app.services.business import agent_service as agent
from app.services.business import reminders
from app.services.business import workspace_state as ws
from app.tests.business_support import ai_response, fake_ai, signup
from app.tests.mira_phase1_support import make_company

SP = ZoneInfo("America/Sao_Paulo")


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


def _due(days: int = 3) -> str:
    return (datetime.now(SP) + timedelta(days=days)).strftime("%Y-%m-%dT09:00")


class Conversation:
    """Uma conversa de teste: cada `reply` é uma resposta nova da Mira com as ações da IA."""

    def __init__(self, db, account) -> None:
        self.db, self.account = db, account
        self.thread = AgentThread(id="thread-b1", workspace_id=account.workspace_id, title="Conversa")
        db.add(self.thread)
        db.flush()
        self.count = 0

    def reply(self, *items: TurnAction) -> list[MiraAction]:
        self.count += 1
        # O dono pede com as palavras dele: o que escreve só roda sozinho com esse apoio (decisão D3).
        said = " ".join(filter(None, (item.title or item.text or item.match for item in items)))
        self.db.add(
            AgentMessage(id=f"u-{self.count}", thread_id=self.thread.id, role="user", text=f"{said} daqui a 3 dias às 9h")
        )
        message = AgentMessage(id=f"m-{self.count}", thread_id=self.thread.id, role="assistant", text="ok")
        self.db.add(message)
        self.db.flush()
        ids = agent._apply_actions(self.db, self.account, self.thread, message, list(items), "chat")
        self.db.commit()
        return [self.db.get(MiraAction, action_id) for action_id in ids]


def _reminder_item() -> TurnAction:
    return TurnAction(type="create_reminder", title="Ligar pro contador", due_at=_due(), repeat="none")


def _open_reminders(db, workspace_id: int) -> list[OwnerReminder]:
    return reminders.list_reminders(db, workspace_id)


def test_the_same_reminder_while_it_is_still_open_is_not_duplicated(db) -> None:
    account = make_company(db, plan="pro")
    chat = Conversation(db, account)
    [first] = chat.reply(_reminder_item())
    [second] = chat.reply(_reminder_item())
    assert second.id == first.id
    assert len(_open_reminders(db, account.workspace_id)) == 1


def test_the_same_reminder_after_the_owner_deleted_it_is_created_again(db) -> None:
    account = make_company(db, plan="pro")
    chat = Conversation(db, account)
    [first] = chat.reply(_reminder_item())
    reminders.delete(db, account.workspace_id, first.result["reminderId"])  # DELETE /api/reminders/{id}
    db.commit()

    [second] = chat.reply(_reminder_item())
    assert second.id != first.id and second.status == "executed"
    [reminder] = _open_reminders(db, account.workspace_id)
    assert reminder.id == second.result["reminderId"] and reminder.source_action_id == second.id
    assert second.receipt.startswith("Lembrete marcado: Ligar pro contador · ")


def test_a_one_off_reminder_already_done_is_marked_again_when_asked_again(db) -> None:
    account = make_company(db, plan="pro")
    chat = Conversation(db, account)
    [first] = chat.reply(_reminder_item())
    reminders.complete(db, account.workspace_id, first.result["reminderId"])  # "Feito"
    db.commit()

    [second] = chat.reply(_reminder_item())
    assert second.id != first.id
    assert [r.id for r in _open_reminders(db, account.workspace_id)] == [second.result["reminderId"]]


def test_the_same_fact_after_the_owner_deleted_it_in_the_brain_screen_is_learned_again(db) -> None:
    account = make_company(db, plan="free")
    chat = Conversation(db, account)
    item = TurnAction(type="remember_fact", layer="identity", key=None, text="Abrimos sábado das 9h às 13h")
    [first] = chat.reply(item)
    ws.forget_fact(db, account.workspace_id, first.result["factId"])  # DELETE /api/brain/facts/{id}
    db.commit()

    [second] = chat.reply(item)
    texts = db.scalars(select(BrainFact.text).where(BrainFact.workspace_id == account.workspace_id)).all()
    assert second.id != first.id and second.receipt == "Anotei no Cérebro: Abrimos sábado das 9h às 13h"
    assert texts == ["Abrimos sábado das 9h às 13h"]


def test_the_same_fact_that_still_exists_is_not_noted_twice(db) -> None:
    account = make_company(db, plan="free")
    chat = Conversation(db, account)
    item = TurnAction(type="remember_fact", layer="identity", key=None, text="Abrimos sábado das 9h às 13h")
    [first] = chat.reply(item)
    [second] = chat.reply(item)
    assert second.id == first.id
    assert db.scalar(select(func.count()).select_from(BrainFact)) == 1


def test_forgetting_again_after_the_owner_taught_the_same_fact_again_deletes_it(db) -> None:
    account = make_company(db, plan="free")
    wid = account.workspace_id
    ws.teach_fact(db, wid, "identity", "Entregamos aos domingos")
    db.commit()
    chat = Conversation(db, account)
    forget = TurnAction(type="forget_fact", match="Entregamos aos domingos")
    [first] = chat.reply(forget)
    assert (first.level, first.status) == ("N2", "pending")  # apagar pela conversa é cartão (decisão D1)
    first = actions.decide(db, wid, first.id, decision="accept")
    db.commit()
    assert first.status == "executed"
    [again] = chat.reply(forget)  # já apagada: o mesmo pedido de novo não falha nem apaga outra coisa
    assert again.id == first.id

    ws.teach_fact(db, wid, "identity", "Entregamos aos domingos")  # o dono ensinou de novo no Cérebro
    db.commit()
    [third] = chat.reply(forget)
    assert third.id != first.id and third.status == "pending"
    third = actions.decide(db, wid, third.id, decision="accept")
    db.commit()
    assert third.status == "executed"
    assert db.scalar(select(func.count()).select_from(BrainFact).where(BrainFact.workspace_id == wid)) == 0


def test_the_requirements_card_is_computed_again_after_the_plan_changes(db) -> None:
    account = make_company(db, plan="free")
    chat = Conversation(db, account)
    item = TurnAction(type="show_requirements", job="charge_customers", goal="cobrar meus clientes")
    [first] = chat.reply(item)
    plan_item = next(i for i in first.result["items"] if i["id"].startswith("plan:"))
    assert plan_item["status"] == "plan"

    account.plan = "pro"
    db.commit()
    [second] = chat.reply(item)
    assert second.id != first.id
    plan_item = next(i for i in second.result["items"] if i["id"].startswith("plan:"))
    assert plan_item["status"] == "ok"


def test_the_same_read_only_action_twice_in_one_reply_is_one_card(db) -> None:
    account = make_company(db, plan="free")
    chat = Conversation(db, account)
    item = TurnAction(type="open_screen", screen="cerebro")
    actions_ = chat.reply(item, item)
    assert len(actions_) == 1 and actions_[0].status == "executed"


def test_api_same_reminder_after_delete_is_marked_again(client, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test-not-real")
    turn = {
        "reply": "Entendi: lembrar você de ligar para o contador.",
        "proposal": None,
        "suggestions": [],
        "gap": None,
        "actions": [{"type": "create_reminder", "title": "ligar para o contador", "due_at": _due(), "repeat": "none"}],
    }
    fake_ai(monkeypatch, ai_response(turn))
    thread = client.post("/api/threads", json={"text": "me lembra de ligar pro contador daqui a 3 dias"}).json()
    reminder_id = thread["messages"][-1]["actions"][0]["result"]["reminderId"]
    assert client.delete(f"/api/reminders/{reminder_id}").status_code == 204

    again = client.post(f"/api/threads/{thread['id']}/messages", json={"text": "me lembra de ligar pro contador daqui a 3 dias"}).json()
    card = again["messages"][-1]["actions"][0]
    listed = client.get("/api/reminders").json()["reminders"]
    assert card["status"] == "executed" and [r["id"] for r in listed] == [card["result"]["reminderId"]]
