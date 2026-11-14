"""O WhatsApp da empresa (migração 0027) e a privacidade: as cinco tabelas novas saem com a conta (só as da empresa;
as da outra empresa e os eventos sem empresa ficam) e o arquivo de dados do dono traz o bloco "whatsapp" (número,
conversas, mensagens e contagens), nunca um token. Os eventos crus da Meta saem com a conta, mas não vão no arquivo."""

import uuid
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.account import WORKSPACE_TABLES
from app.core.config import settings
from app.models.account import Account
from app.models.business_brain import AgentThread
from app.models.customer_conversation import CustomerConversation, CustomerMessage
from app.models.message_usage import MessageUsageDaily
from app.models.mira_action import MiraAction
from app.models.whatsapp_account import WhatsAppAccount, WhatsAppEvent
from app.tests.business_support import signup
from app.utils.datetime_utils import now_utc

PASSWORD = "senha-segura"  # a de business_support.signup
WHATSAPP_TABLES = (WhatsAppEvent, CustomerMessage, CustomerConversation, MessageUsageDaily, WhatsAppAccount)
TOKEN = "EAAG-token-sentinela-export"


def _workspace(session_factory, email: str) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == email))


def fill_whatsapp(session_factory, email: str, number: str, phone: str, text: str) -> int:
    """Um número ligado, uma conversa com a conversa do dono, uma mensagem de entrada e uma de saída (do cartão), dois
    eventos (um processado, um ignorado sem empresa) e as contagens do dia."""
    wid = _workspace(session_factory, email)
    moment = now_utc()
    with session_factory() as db:
        account = WhatsAppAccount(workspace_id=wid, phone_number_id=number, display_phone_last4="1234")
        thread = AgentThread(id=str(uuid.uuid4()), workspace_id=wid, title="WhatsApp · cliente final 4321")
        db.add_all([account, thread])
        db.flush()
        action = MiraAction(
            id=str(uuid.uuid4()), workspace_id=wid, thread_id=thread.id, type="whatsapp_reply", payload={"text": "Oi!"},
            level="N2", idempotency_key=f"wa-{wid}", origin="whatsapp", status="executed",
        )
        conversation = CustomerConversation(
            workspace_id=wid, whatsapp_account_id=account.id, customer_phone=phone, customer_name="Maria",
            owner_thread_id=thread.id, last_customer_message_at=moment,
        )
        db.add_all([action, conversation])
        db.flush()
        db.add_all(
            [
                CustomerMessage(
                    workspace_id=wid, conversation_id=conversation.id, direction="in", sender="customer", kind="text",
                    route="messages", text=text, provider_message_id=f"wamid.in.{wid}", status="received",
                ),
                CustomerMessage(
                    workspace_id=wid, conversation_id=conversation.id, direction="out", sender="luvela", kind="text",
                    route="api", text="Oi! Sou a Luvela, uma IA.", provider_message_id=f"wamid.out.{wid}",
                    status="delivered", billable=False, pricing_category="service", action_id=action.id,
                ),
                WhatsAppEvent(
                    dedupe_key=f"message:wamid.in.{wid}", field="messages", kind="message", state="done",
                    phone_number_id=number, whatsapp_account_id=account.id, workspace_id=wid,
                    payload={"id": f"wamid.in.{wid}", "type": "text"}, received_at=moment, processed_at=moment,
                ),
                WhatsAppEvent(
                    dedupe_key=f"message:wamid.unknown.{wid}", field="messages", kind="message", state="ignored",
                    phone_number_id="9999999999999999", payload={"id": f"wamid.unknown.{wid}"}, error="unknown_number",
                    received_at=moment,
                ),
                MessageUsageDaily(
                    workspace_id=wid, day=date(2026, 11, 13), channel="whatsapp", received_count=1, sent_count=1,
                    delivered_count=1, free_count=1,
                ),
            ]
        )
        db.commit()
    return wid


def _count(session_factory, model, wid: int | None) -> int:
    with session_factory() as db:
        column = model.workspace_id
        condition = column.is_(None) if wid is None else column == wid
        return db.scalar(select(func.count()).select_from(model).where(condition))


def test_the_whatsapp_tables_come_first_in_the_erase_order() -> None:
    order = list(WORKSPACE_TABLES)
    assert order[:5] == list(WHATSAPP_TABLES)
    # Quem aponta para outra vem antes dela.
    assert order.index(CustomerMessage) < order.index(CustomerConversation) < order.index(WhatsAppAccount)
    assert order.index(CustomerMessage) < order.index(MiraAction)
    assert order.index(CustomerConversation) < order.index(AgentThread)


def test_export_has_the_whatsapp_block_of_the_own_company_and_no_token(
    client: TestClient, session_factory, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "whatsapp_access_token", TOKEN)
    signup(client, email="b@example.com", company="Outra")
    fill_whatsapp(session_factory, "b@example.com", "2000000000000002", "5521999990000", "texto da outra empresa")
    client.post("/api/auth/logout")
    signup(client)
    wid = fill_whatsapp(session_factory, "luiz@example.com", "1000000000000001", "5511987654321", "quero uma pizza")

    response = client.get("/api/account/export")
    assert response.status_code == 200
    data = response.json()
    block = data["whatsapp"]
    assert set(block) == {"accounts", "conversations", "messages", "usageDaily"}
    [account] = block["accounts"]
    assert set(account) == {"phoneNumberId", "mode", "status", "createdAt"}
    assert (account["phoneNumberId"], account["mode"], account["status"]) == ("1000000000000001", "test", "active")
    [conversation] = block["conversations"]
    assert (conversation["customerPhone"], conversation["customerName"], conversation["channel"]) == (
        "5511987654321", "Maria", "whatsapp"
    )
    assert [(m["direction"], m["sender"], m["text"], m["status"]) for m in block["messages"]] == [
        ("in", "customer", "quero uma pizza", "received"),
        ("out", "luvela", "Oi! Sou a Luvela, uma IA.", "delivered"),
    ]
    assert block["messages"][1]["pricingCategory"] == "service" and block["messages"][1]["billable"] is False
    [usage] = block["usageDaily"]
    assert usage == {
        "day": "2026-11-13", "channel": "whatsapp", "receivedCount": 1, "sentCount": 1, "simulatedCount": 0,
        "templateCount": 0, "deliveredCount": 1, "readCount": 0, "failedCount": 0, "billableCount": 0, "freeCount": 1,
    }
    raw = response.text
    assert TOKEN not in raw
    assert "token" not in str(block).lower() and "secret" not in str(block).lower()
    # Nada da outra empresa, e os eventos crus da Meta não vêm.
    assert "texto da outra empresa" not in raw and "5521999990000" not in raw and "2000000000000002" not in raw
    assert "wamid.unknown" not in raw and "dedupe" not in raw
    assert {a["origin"] for a in data["actions"]} == {"whatsapp"}
    assert _count(session_factory, WhatsAppAccount, wid) == 1


def test_delete_account_erases_the_five_tables_of_that_company_only(client: TestClient, session_factory) -> None:
    signup(client, email="b@example.com", company="Outra")
    other = fill_whatsapp(session_factory, "b@example.com", "2000000000000002", "5521999990000", "outra")
    client.post("/api/auth/logout")
    signup(client)
    wid = fill_whatsapp(session_factory, "luiz@example.com", "1000000000000001", "5511987654321", "minha")
    for model in WHATSAPP_TABLES:
        assert _count(session_factory, model, wid) >= 1, model.__tablename__

    response = client.request("DELETE", "/api/account", json={"password": PASSWORD})
    assert response.status_code == 204

    for model in WHATSAPP_TABLES:
        assert _count(session_factory, model, wid) == 0, model.__tablename__
        assert _count(session_factory, model, other) >= 1, model.__tablename__
    assert _count(session_factory, WhatsAppEvent, None) == 2  # os ignorados, sem empresa, de antes
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(CustomerMessage)) == 2
        assert db.scalar(select(func.count()).select_from(WhatsAppAccount)) == 1
        assert db.scalar(select(Account.workspace_id).where(Account.email == "luiz@example.com")) is None
