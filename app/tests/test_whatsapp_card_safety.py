"""O cartão "whatsapp_reply" depois da revisão: aprovar e o cliente escrever de novo ao mesmo tempo não desfaz um
envio nem manda um cartão já cancelado; apagar uma informação do Cérebro não troca o texto de um cartão que espera (ele
sai, e nada é enviado); cada recusa da Meta vira a frase certa para o dono; e uma resposta aceita que depois falhou
deixa de dizer "enviada". A Meta é sempre a falsa."""

import threading
import time

import httpx
import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.models.agent_activity import AgentActivity
from app.models.customer_conversation import CustomerMessage
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.models.whatsapp_account import WhatsAppAccount
from app.services.business import actions, assist, customer_inbox
from app.services.whatsapp import outbox
from app.tests.whatsapp_support import FakeMeta, bind_number, make_company, meta_error, no_network, text_payload  # noqa: F401
from app.utils.datetime_utils import now_utc

NUMBER = "100200300401"
NUMBER_B = "100200300402"
PHONE = "5511987654321"
LABEL = "cliente final 4321"

pytestmark = pytest.mark.usefixtures("no_network")


@pytest.fixture(autouse=True)
def meta(monkeypatch) -> FakeMeta:
    """Envio "de verdade" para a Meta falsa: a configuração segura inteira e o número como o do .env."""
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "whatsapp_app_secret", "segredo-do-app-de-teste-0123456789")
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_verify_token", "verificacao-longa-de-teste-abcdef")
    monkeypatch.setattr(settings, "whatsapp_api_version", "v26.0")
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", NUMBER)
    monkeypatch.setattr(settings, "whatsapp_access_token", "TOKEN-FALSO-cartao")
    monkeypatch.setattr(settings, "whatsapp_mock_mode", False)
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", True)
    return FakeMeta().install(monkeypatch)


@pytest.fixture()
def wid(session_factory) -> int:
    with session_factory() as db:
        workspace_id = make_company(db, name="Padaria").workspace_id
        bind_number(db, workspace_id, NUMBER)
        return workspace_id


def receive(db, wid: int, wamid: str, body: str):
    account = db.scalar(select(WhatsAppAccount).where(WhatsAppAccount.workspace_id == wid))
    message = text_payload(NUMBER, wamid=wamid, wa_id=PHONE, text=body)["entry"][0]["changes"][0]["value"]["messages"][0]
    return customer_inbox.receive_message(db, account, message, contact_name="Maria", standby=False, received_at=now_utc())


def pending_card(db, wid: int) -> MiraAction:
    return db.scalars(select(MiraAction).where(MiraAction.workspace_id == wid, MiraAction.status == "pending")).one()


def out_rows(db) -> list[CustomerMessage]:
    return list(db.scalars(select(CustomerMessage).where(CustomerMessage.direction == "out")))


def failed_signals(db) -> int:
    return db.scalar(select(func.count()).select_from(MiraSignal).where(MiraSignal.kind == "action_failed"))


# ---------- S2: aprovar e o cliente escrever de novo ao mesmo tempo ----------

def test_mark_failed_never_overwrites_a_card_that_was_just_sent(session_factory, wid) -> None:
    with session_factory() as db:
        receive(db, wid, "wamid.in.1", "Vocês abrem sábado?")
        card_id = pending_card(db, wid).id
    with session_factory() as stale, session_factory() as owner:
        seen_pending = stale.get(MiraAction, card_id)  # quem vai cancelar leu o cartão ainda esperando
        assert seen_pending.status == "pending"
        done = actions.decide(owner, wid, card_id, decision="accept")
        owner.commit()
        assert done.status == "executed"
        actions.mark_failed(stale, seen_pending, customer_inbox.SUPERSEDED)
        stale.commit()
    with session_factory() as db:
        card = db.get(MiraAction, card_id)
        assert card.status == "executed" and "Resposta enviada" in card.receipt
        assert (card.result or {}).get("error") is None
        assert failed_signals(db) == 0  # o sinal só nasce quando o cartão mudou mesmo


def test_mark_failed_still_fails_a_pending_card_once(session_factory, wid) -> None:
    with session_factory() as db:
        receive(db, wid, "wamid.in.1", "Oi")
        card = pending_card(db, wid)
        assert actions.mark_failed(db, card, "Não deu.").status == "failed"
        assert actions.mark_failed(db, card, "Outra frase.").result == {"error": "Não deu."}
        db.commit()
        assert failed_signals(db) == 1


def test_approving_a_card_that_was_just_cancelled_sends_nothing(session_factory, wid, meta) -> None:
    with session_factory() as db:
        receive(db, wid, "wamid.in.1", "Vocês abrem sábado?")
        card_id = pending_card(db, wid).id
    with session_factory() as owner, session_factory() as inbox:
        seen_pending = owner.get(MiraAction, card_id)  # o pedido do dono leu o cartão ainda esperando
        assert seen_pending.status == "pending"
        actions.mark_failed(inbox, inbox.get(MiraAction, card_id), customer_inbox.SUPERSEDED)
        inbox.commit()  # o cliente escreveu de novo: o cartão saiu
        with pytest.raises(actions.ActionStateError) as refused:
            actions.decide(owner, wid, card_id, decision="accept")
        owner.rollback()
        assert str(refused.value) == actions.ALREADY_DECIDED
    with session_factory() as db:
        card = db.get(MiraAction, card_id)
        assert card.status == "failed" and card.result == {"error": customer_inbox.SUPERSEDED}
        assert out_rows(db) == [] and meta.sent == []
        assert db.scalar(select(func.count()).select_from(AgentActivity).where(AgentActivity.action == "action_accepted")) == 0


def test_two_real_threads_approval_and_a_new_message(session_factory, wid, meta, monkeypatch) -> None:
    """Duas linhas de execução de verdade no mesmo arquivo SQLite: o dono aprova enquanto o cliente escreve de novo. O
    envio que saiu continua "enviado" (o cartão não vira "Não deu") e sai uma vez só."""
    with session_factory() as db:
        receive(db, wid, "wamid.in.1", "Vocês abrem sábado?")
        card_id = pending_card(db, wid).id

    drafting, sending = threading.Event(), threading.Event()
    real_handler = meta.handler

    def slow_handler(request):
        if request.method == "POST":
            sending.set()
            time.sleep(1.5)
        return real_handler(request)

    monkeypatch.setattr(meta, "handler", slow_handler)
    real_reply = assist.suggest_reply

    def waiting_reply(db, account, name, messages, **kwargs):
        drafting.set()
        assert sending.wait(10)
        return real_reply(db, account, name, messages, **kwargs)

    monkeypatch.setattr(assist, "suggest_reply", waiting_reply)
    errors: dict[str, str] = {}

    def new_message() -> None:
        try:
            with session_factory() as db:
                receive(db, wid, "wamid.in.2", "E domingo?")
        except Exception as exc:  # noqa: BLE001 - o teste olha o que cada linha de execução disse
            errors["inbox"] = repr(exc)

    def approval() -> None:
        try:
            with session_factory() as db:
                actions.decide(db, wid, card_id, decision="accept")
                db.commit()
        except Exception as exc:  # noqa: BLE001
            errors["owner"] = repr(exc)

    inbox_thread = threading.Thread(target=new_message)
    inbox_thread.start()
    assert drafting.wait(10)
    owner_thread = threading.Thread(target=approval)
    owner_thread.start()
    owner_thread.join(30)
    inbox_thread.join(30)

    with session_factory() as db:
        card = db.get(MiraAction, card_id)
        assert "owner" not in errors, errors
        assert len(meta.sent) == 1
        assert [row.status for row in out_rows(db)] == ["accepted"]
        assert card.status == "executed" and "Resposta enviada" in card.receipt
        assert (card.result or {}).get("error") is None


# ---------- S4: apagar uma informação não troca o texto de um cartão que espera ----------

FACT = "Telefone: (11) 91234-5678"
# Como todo primeiro rascunho de uma conversa, começa pela frase de que a Luvela é uma IA (sem ela, não sairia).
DRAFT_WITH_FACT = customer_inbox.DISCLOSURE.format(empresa="Padaria") + "Pode ligar no (11) 91234-5678, das 8h às 18h."


def card_with_the_fact(db, wid: int) -> MiraAction:
    receive(db, wid, "wamid.in.1", "Qual o telefone?")
    card = pending_card(db, wid)
    card.payload = {**card.payload, "text": DRAFT_WITH_FACT, "customerText": "É o (11) 91234-5678?"}
    db.commit()
    return card


def test_forgetting_a_fact_fails_the_pending_card_instead_of_rewriting_it(session_factory, wid, meta) -> None:
    assert actions.WHATSAPP_FACT_ERASED == "Essa resposta usava uma informação que você apagou. Responda pelo celular."
    with session_factory() as db:
        card_id = card_with_the_fact(db, wid).id
    with session_factory() as db:
        actions.forget_everywhere(db, wid, [FACT])
        db.commit()
    with session_factory() as db:
        card = db.get(MiraAction, card_id)
        out = actions.action_out(card)
        assert (out["status"], out["error"]) == ("failed", actions.WHATSAPP_FACT_ERASED)
        # Apagar é de verdade: depois que o cartão saiu (e nenhum envio pode mais sair dele), o texto guardado perde
        # a informação, no rascunho e no que o cliente escreveu.
        assert "91234" not in card.payload["text"] and "91234" not in card.payload["customerText"]
        with pytest.raises(actions.ActionStateError):
            actions.decide(db, wid, card_id, decision="accept")
        db.rollback()
        assert out_rows(db) == [] and meta.sent == []  # nenhum texto que o dono não viu foi para o cliente


def test_forgetting_keeps_todays_behaviour_for_cards_already_decided(session_factory, wid, meta) -> None:
    with session_factory() as db:
        card_id = card_with_the_fact(db, wid).id
        actions.decide(db, wid, card_id, decision="accept")
        db.commit()
        assert meta.sent[0]["text"]["body"] == DRAFT_WITH_FACT  # saiu o texto exato que o dono aprovou
    with session_factory() as db:
        actions.forget_everywhere(db, wid, [FACT])
        db.commit()
    with session_factory() as db:
        card = db.get(MiraAction, card_id)
        assert card.status == "executed"
        assert "91234" not in card.payload["text"] and "apagado a seu pedido" in card.payload["text"]


def test_forgetting_leaves_other_pending_cards_alone(session_factory, wid) -> None:
    with session_factory() as db:
        receive(db, wid, "wamid.in.1", "Oi")
        card = pending_card(db, wid)
        text_before = card.payload["text"]
        actions.forget_everywhere(db, wid, [FACT])
        db.commit()
        assert card.status == "pending" and card.payload["text"] == text_before


# ---------- S8: cada recusa da Meta vira a frase certa ----------

def test_the_owner_facing_strings_are_the_ones_the_guide_quotes() -> None:
    assert actions.WHATSAPP_SEND_FAILED == "Não consegui enviar pelo WhatsApp. Responda pelo celular."
    assert actions.WHATSAPP_NOT_IN_TEST_LIST == (
        "O WhatsApp recusou o envio: no número de teste, só recebe quem está na lista de destinatários. "
        "Responda pelo celular."
    )
    assert outbox.SEND_UNCERTAIN == "Esse envio ficou sem confirmação. Confira no seu celular antes de mandar de novo."


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (httpx.Response(502, text="bad gateway"), "uncertain"),  # a Meta pode ter aceitado antes de cair
        (httpx.Response(200, json={"messaging_product": "whatsapp", "messages": []}), "uncertain"),
        (httpx.Response(200, text="<html>ok</html>"), "uncertain"),
        (meta_error(190, "token expired", 401), "failed"),
        (meta_error(131047, "Re-engagement message", 400), "failed"),
        (meta_error(131030, "Recipient phone number not in allowed list", 400), "not_in_list"),
    ],
)
def test_each_answer_from_meta_becomes_the_right_sentence(session_factory, wid, meta, answer, expected) -> None:
    sentences = {
        "uncertain": outbox.SEND_UNCERTAIN,
        "failed": actions.WHATSAPP_SEND_FAILED,
        "not_in_list": actions.WHATSAPP_NOT_IN_TEST_LIST,
    }
    meta.fail("send", answer)
    with session_factory() as db:
        receive(db, wid, "wamid.in.1", "Oi")
        done = actions.decide(db, wid, pending_card(db, wid).id, decision="accept")
        db.commit()
        out = actions.action_out(done)
        assert (out["status"], out["error"]) == ("failed", sentences[expected])
        assert out["receipt"] is None
        assert "131030" not in out["error"] and "190" not in out["error"]


# ---------- S1: a resposta aceita que depois falhou ----------

def test_mark_undelivered_only_moves_an_executed_card(session_factory, wid) -> None:
    sentence = f"A resposta para {LABEL} não foi entregue pelo WhatsApp. Responda pelo celular."
    with session_factory() as db:
        receive(db, wid, "wamid.in.1", "Oi")
        card = pending_card(db, wid)
        assert actions.mark_undelivered(db, card, sentence) is False  # ainda espera o dono: nada a desdizer
        assert card.status == "pending"
        done = actions.decide(db, wid, card.id, decision="accept")
        db.commit()
        assert done.status == "executed" and done.receipt
        assert actions.mark_undelivered(db, done, sentence) is True
        assert actions.mark_undelivered(db, done, "outra frase") is False  # uma vez só
        db.commit()
        out = actions.action_out(db.get(MiraAction, card.id))
        assert (out["status"], out["error"], out["receipt"]) == ("failed", sentence, None)
        assert out["result"]["customerMessageId"] == out_rows(db)[0].id  # o que saiu continua apontado
        assert failed_signals(db) == 1
        summaries = db.scalars(select(AgentActivity.summary).where(AgentActivity.workspace_id == wid)).all()
        assert "Resposta não entregue no WhatsApp" in summaries
