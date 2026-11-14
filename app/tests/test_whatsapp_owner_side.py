"""O que a IA do dono e o Histórico veem do WhatsApp depois da revisão: com um número ligado, a foto da empresa diz que
há um número conectado e que só o "Enviar" do cartão manda a resposta (em vez de "chega em breve"); as instruções
tratam isso como a exceção; e apagar a conversa "WhatsApp · cliente final" tira do cartão o texto e o nome do cliente.
Nenhum texto de cliente entra na foto nem no pedido da IA do dono."""

import json

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.account import Account
from app.models.customer_conversation import CustomerConversation
from app.models.mira_action import MiraAction
from app.models.whatsapp_account import WhatsAppAccount
from app.prompts import load
from app.services.business import actions, agent_service, conversation, customer_inbox
from app.tests.business_support import ai_response, fake_ai
from app.tests.conftest import fresh_ai_budget  # noqa: F401
from app.tests.whatsapp_support import FakeMeta, bind_number, make_company, no_network, text_payload  # noqa: F401
from app.utils.datetime_utils import now_utc

NUMBER = "100200300401"
PHONE = "5511987654321"
SECRET_TEXT = "Cadê meu bolo de cenoura do pedido 4455?"
NAME = "Maria Cliente"
GENERIC = (
    "Conexões marcadas como ligadas (por enquanto só a permissão fica guardada; a ligação de verdade com WhatsApp, "
    "pagamentos e Google Maps chega em breve): "
)

pytestmark = pytest.mark.usefixtures("no_network", "fresh_ai_budget")


@pytest.fixture(autouse=True)
def meta(monkeypatch) -> FakeMeta:
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", NUMBER)
    monkeypatch.setattr(settings, "whatsapp_access_token", "TOKEN-FALSO-dono")
    monkeypatch.setattr(settings, "whatsapp_mock_mode", True)
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", False)
    return FakeMeta().install(monkeypatch)


def company_with_a_customer_message(db) -> tuple[Account, CustomerConversation]:
    owner = make_company(db, name="Padaria Pão Quente")
    account = bind_number(db, owner.workspace_id, NUMBER)
    message = text_payload(NUMBER, wamid="wamid.x1", wa_id=PHONE, text=SECRET_TEXT, name=NAME)
    customer_inbox.receive_message(
        db, db.get(WhatsAppAccount, account.id), message["entry"][0]["changes"][0]["value"]["messages"][0],
        contact_name=NAME, standby=False, received_at=now_utc(),
    )
    owner = db.scalar(select(Account).where(Account.workspace_id == owner.workspace_id))
    return owner, db.scalar(select(CustomerConversation).where(CustomerConversation.workspace_id == owner.workspace_id))


# ---------- a foto ----------

def test_the_photo_says_a_test_number_is_connected_and_how_replies_go_out(session_factory) -> None:
    with session_factory() as db:
        owner, _ = company_with_a_customer_message(db)
        photo = conversation.photo(db, owner)
        line = next(line for line in photo.splitlines() if line.startswith("WhatsApp:"))
        assert "a empresa tem um número de WhatsApp conectado, em modo de teste" in line
        assert 'aparece como um cartão na conversa "WhatsApp · cliente final NNNN"' in line
        assert "só o botão Enviar do cartão manda a resposta" in line
        assert "não envia, não edita nem reenvia respostas a clientes" in line
        assert "usar o Enviar do cartão ou responder pelo celular" in line
        # A frase geral não desmente a linha: o WhatsApp sai do "chega em breve".
        assert GENERIC not in photo
        assert "a ligação de verdade com pagamentos e Google Maps chega em breve" in photo
        # Nada do cliente entra na foto: nem o texto, nem o nome, nem o número.
        for secret in ("bolo de cenoura", "4455", NAME, "Maria", PHONE, "4321"):
            assert secret not in photo


def test_the_photo_of_a_live_number_does_not_say_test_mode(session_factory) -> None:
    with session_factory() as db:
        owner = make_company(db, name="Padaria")
        bind_number(db, owner.workspace_id, NUMBER, mode="live")
        line = next(line for line in conversation.photo(db, owner).splitlines() if line.startswith("WhatsApp:"))
        assert "a empresa tem um número de WhatsApp conectado." in line and "modo de teste" not in line


def test_without_an_active_number_the_photo_is_the_same_as_before(session_factory) -> None:
    with session_factory() as db:
        owner = make_company(db, name="Padaria")
        assert GENERIC in conversation.photo(db, owner)
        assert "WhatsApp:" not in conversation.photo(db, owner)
        account = bind_number(db, owner.workspace_id, NUMBER)
        account.status = "disabled"
        db.commit()
        assert GENERIC in conversation.photo(db, owner) and "WhatsApp:" not in conversation.photo(db, owner)


# ---------- as instruções ----------

def test_the_prompt_makes_a_connected_number_the_exception() -> None:
    text = load("owner_chat").text
    block = text[text.index("O que ainda não existe") : text.index("Como responder")]
    assert "A exceção é o WhatsApp quando a foto diz que a empresa tem um número de WhatsApp conectado" in block
    assert "não diga que o WhatsApp chega em breve" in block
    assert "só o botão Enviar do cartão manda a resposta" in block
    assert "diga para ele usar o Enviar do cartão ou responder pelo celular" in block
    assert "- Nunca diga que enviou, cobrou, avisou ou respondeu um cliente." in block


def test_the_owner_ai_request_in_the_whatsapp_thread(session_factory, monkeypatch) -> None:
    """O pedido de verdade que vai para a IA do dono, na conversa que tem o cartão: leva a linha do número conectado e
    nada do que o cliente escreveu."""
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test-fake")
    fake = fake_ai(
        monkeypatch,
        ai_response({"reply": "Oi! Seu bolo sai hoje às 15h.", "confident": True}),
        ai_response({"reply": "Use o Enviar do cartão.", "actions": [], "suggestions": [], "gap": None, "proposal": None}),
    )
    with session_factory() as db:
        owner, conv = company_with_a_customer_message(db)
        drafts = len(fake.calls)
        try:
            agent_service.post_message(db, owner, conv.owner_thread_id, "pode mandar essa resposta pro cliente")
        except Exception:  # noqa: BLE001 - o formato da resposta falsa não importa aqui: importa o pedido
            db.rollback()
        owner_calls = fake.calls[drafts:]
        assert owner_calls, "a IA do dono devia ter sido chamada"
        blob = json.dumps(owner_calls, default=str, ensure_ascii=False)
        assert "a empresa tem um número de WhatsApp conectado, em modo de teste" in blob
        assert "A exceção é o WhatsApp quando a foto diz" in blob
        assert "a ligação de verdade com WhatsApp" not in blob
        for secret in ("bolo de cenoura", "4455", NAME, "Maria", "15h"):
            assert secret not in blob


# ---------- apagar a conversa ----------

def test_deleting_the_whatsapp_thread_takes_the_customer_out_of_the_card(session_factory) -> None:
    with session_factory() as db:
        owner, conv = company_with_a_customer_message(db)
        card = db.scalar(select(MiraAction).where(MiraAction.type == "whatsapp_reply"))
        assert card.payload["customerText"] == SECRET_TEXT and NAME in card.payload["customerLabel"]
        agent_service.delete_thread(db, owner, conv.owner_thread_id)
        db.commit()
        db.refresh(card)
        out = actions.action_out(card)  # o que o Histórico e o arquivo de dados do dono mostram
        assert out["status"] == "dismissed"
        assert out["payload"]["customerText"] is None and out["payload"]["customerLabel"] is None
        assert out["payload"]["text"] is None
        blob = json.dumps(out, ensure_ascii=False)
        for secret in ("bolo de cenoura", "4455", NAME, "Maria"):
            assert secret not in blob
