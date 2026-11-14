"""O cartão "whatsapp_reply" depois do ok do dono: o executor manda exatamente o texto aprovado pela saída do WhatsApp
(outbox.send_reply), uma vez só; a recusa e a falha da Meta viram "Não deu" em pt-BR; o recibo é o que a saída disse;
não tem "Desfazer"; os sinais levam o canal (a Rede os deixa de fora). A Meta é sempre a falsa."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.models.account import Account
from app.models.agent_activity import AgentActivity
from app.models.customer_conversation import CustomerConversation, CustomerMessage
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.models.whatsapp_account import WhatsAppAccount
from app.services.business import actions, customer_inbox, rede
from app.services.whatsapp import cloud_api, outbox
from app.tests.business_support import signup
from app.tests.whatsapp_support import FakeMeta, bind_number, make_company, no_network, text_payload  # noqa: F401
from app.utils.datetime_utils import now_utc

NUMBER = "100200300401"
PHONE = "5511987654321"
LABEL = "cliente final 4321"

pytestmark = pytest.mark.usefixtures("no_network")


@pytest.fixture(autouse=True)
def meta(monkeypatch) -> FakeMeta:
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", NUMBER)
    monkeypatch.setattr(settings, "whatsapp_access_token", "TOKEN-FALSO-acao")
    monkeypatch.setattr(settings, "whatsapp_mock_mode", True)
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", False)
    return FakeMeta().install(monkeypatch)


class SendSpy:
    """Troca outbox.send_reply: anota cada chamada e devolve um resultado (ou levanta o erro escolhido)."""

    def __init__(self, monkeypatch, *, error: Exception | None = None, simulated: bool = True) -> None:
        self.calls: list[dict] = []
        self.error = error
        self.simulated = simulated
        monkeypatch.setattr(outbox, "send_reply", self)

    def __call__(self, db, **kwargs):
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return outbox.SendResult(customer_message_id=99, simulated=self.simulated, receipt="RECIBO DA SAÍDA")


def wid_of(owner: Account | int) -> int:
    """A empresa: o fixture `owner` já é o id (a conta fecha com a sessão); a conta do teste da API é o objeto."""
    return owner if isinstance(owner, int) else owner.workspace_id


def make_card(db, owner: Account | int, wamid: str = "wamid.in.1", body: str = "Vocês abrem sábado?") -> MiraAction:
    account = db.scalar(select(WhatsAppAccount).where(WhatsAppAccount.workspace_id == wid_of(owner)))
    if account is None:
        account = bind_number(db, wid_of(owner), NUMBER)
    message = text_payload(NUMBER, wamid=wamid, wa_id=PHONE, text=body)["entry"][0]["changes"][0]["value"]["messages"][0]
    customer_inbox.receive_message(db, account, message, contact_name="Maria", standby=False, received_at=now_utc())
    return db.scalars(
        select(MiraAction).where(MiraAction.workspace_id == wid_of(owner), MiraAction.status == "pending")
    ).one()


@pytest.fixture()
def owner(session_factory) -> int:
    with session_factory() as db:
        return make_company(db, name="Padaria Pão Quente").workspace_id


def test_approving_sends_exactly_the_card_text(session_factory, owner, monkeypatch) -> None:
    spy = SendSpy(monkeypatch)
    with session_factory() as db:
        card = make_card(db, owner)
        text, conversation_id = card.payload["text"], card.payload["conversationId"]
        done = actions.decide(db, wid_of(owner), card.id, decision="accept")
        db.commit()
        assert card.payload["simulated"] is True  # o cartão nasceu com o envio simulado e avisou isso ao dono
        assert spy.calls == [
            {"workspace_id": wid_of(owner), "conversation_id": conversation_id, "text": text, "action_id": card.id,
             "card_said_simulated": True}
        ]
        assert done.status == "executed" and done.receipt == "RECIBO DA SAÍDA"
        assert done.result == {"customerMessageId": 99, "simulated": True, "undoable": False}
        assert actions.action_out(done)["canUndo"] is False
        assert db.scalar(select(AgentActivity.summary).where(AgentActivity.action == "action_whatsapp_reply")) == (
            "Resposta simulada no WhatsApp"
        )
        with pytest.raises(actions.ActionStateError):
            actions.undo(db, wid_of(owner), card.id)


def test_a_real_send_logs_the_real_summary(session_factory, owner, monkeypatch) -> None:
    SendSpy(monkeypatch, simulated=False)
    with session_factory() as db:
        card = make_card(db, owner)
        actions.decide(db, wid_of(owner), card.id, decision="accept")
        db.commit()
        assert db.scalar(select(AgentActivity.summary).where(AgentActivity.action == "action_whatsapp_reply")) == (
            "Resposta enviada no WhatsApp"
        )


def test_refused_send_fails_with_the_outbox_message(session_factory, owner, monkeypatch) -> None:
    SendSpy(monkeypatch, error=outbox.SendRefused(outbox.WINDOW_CLOSED))
    with session_factory() as db:
        card = make_card(db, owner)
        done = actions.decide(db, wid_of(owner), card.id, decision="accept")
        db.commit()
        assert done.status == "failed" and actions.action_out(done)["error"] == outbox.WINDOW_CLOSED


@pytest.mark.parametrize(
    "error",
    [
        cloud_api.WhatsAppProviderError(400, "131047"),
        cloud_api.WhatsAppSendBlocked("real_send_disabled"),
    ],
)
def test_provider_errors_give_the_generic_message(session_factory, owner, monkeypatch, error) -> None:
    SendSpy(monkeypatch, error=error)
    with session_factory() as db:
        card = make_card(db, owner)
        done = actions.decide(db, wid_of(owner), card.id, decision="accept")
        db.commit()
        assert done.status == "failed"
        assert actions.action_out(done)["error"] == actions.WHATSAPP_SEND_FAILED
        assert "131047" not in done.result["error"]


def test_a_send_without_an_answer_from_meta_is_reported_as_uncertain(session_factory, owner, monkeypatch) -> None:
    """Tempo esgotado: a Meta pode ter entregue. O dono não ouve "não enviei" (seria mentira): ouve para conferir no
    celular antes de mandar de novo."""
    SendSpy(monkeypatch, error=cloud_api.WhatsAppTransportError("timeout"))
    with session_factory() as db:
        card = make_card(db, owner)
        done = actions.decide(db, wid_of(owner), card.id, decision="accept")
        db.commit()
        assert done.status == "failed"
        assert actions.action_out(done)["error"] == outbox.SEND_UNCERTAIN


def test_a_card_without_text_never_reaches_the_outbox(session_factory, owner, monkeypatch) -> None:
    spy = SendSpy(monkeypatch)
    with session_factory() as db:
        card = make_card(db, owner)
        card.payload = {**card.payload, "text": "   "}
        db.commit()
        done = actions.decide(db, wid_of(owner), card.id, decision="accept")
        assert done.status == "failed" and spy.calls == []


def test_with_the_real_outbox_in_mock_mode_one_row_and_an_honest_receipt(session_factory, owner, meta) -> None:
    with session_factory() as db:
        card = make_card(db, owner)
        done = actions.decide(db, wid_of(owner), card.id, decision="accept")
        db.commit()
        assert done.status == "executed"
        assert done.receipt == f"Modo simulado: a resposta para {LABEL} não saiu de verdade."
        [row] = db.scalars(select(CustomerMessage).where(CustomerMessage.direction == "out")).all()
        assert (row.sender, row.route, row.status, row.action_id) == ("luvela", "api", "simulated", card.id)
        assert row.text == card.payload["text"]
        assert done.result["customerMessageId"] == row.id and done.result["simulated"] is True
    assert meta.sent == []  # modo simulado: nada foi para a Meta


def _switch_to_real_send(monkeypatch) -> None:
    """Todas as chaves do envio de verdade, como no .env depois da seção 6 do guia."""
    monkeypatch.setattr(settings, "whatsapp_mock_mode", False)
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", True)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "SEGREDO-FALSO-acao")
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_verify_token", "um-token-de-verificacao-longo-e-aleatorio")


def _out_rows(db) -> int:
    return db.scalar(select(func.count()).select_from(CustomerMessage).where(CustomerMessage.direction == "out"))


def test_a_card_made_in_simulated_mode_does_not_send_after_the_switch_to_real(
    session_factory, owner, meta, monkeypatch
) -> None:
    """O cartão avisava "Modo simulado: ao enviar, nada sai de verdade". Com o envio de verdade ligado depois, tocar em
    Enviar não pode mandar nada ao cliente: o cartão fica "Não deu" e um cartão novo (outra mensagem) vale."""
    with session_factory() as db:
        old = make_card(db, owner)
        assert old.payload["simulated"] is True
        _switch_to_real_send(monkeypatch)
        done = actions.decide(db, wid_of(owner), old.id, decision="accept")
        db.commit()
        assert done.status == "failed" and done.receipt is None
        assert actions.action_out(done)["error"] == outbox.MODE_CHANGED
        assert _out_rows(db) == 0 and meta.sent == []
        with pytest.raises(actions.ActionStateError):
            actions.decide(db, wid_of(owner), old.id, decision="accept")
        # A próxima mensagem do cliente nasce com o envio de verdade: o cartão diz isso e sai.
        new = make_card(db, owner, "wamid.in.2", "E domingo?")
        assert new.payload["simulated"] is False
        sent = actions.decide(db, wid_of(owner), new.id, decision="accept")
        db.commit()
        assert sent.status == "executed" and sent.receipt == f"Resposta enviada para {LABEL} pelo número de teste."
        assert [item["text"]["body"] for item in meta.sent] == [new.payload["text"]]
        assert customer_inbox.introduces_luvela(new.payload["text"])


def test_a_card_drafted_without_the_ai_sentence_does_not_send_when_it_is_needed_again(
    session_factory, owner, meta, monkeypatch
) -> None:
    """A primeira resposta (com a frase de que é uma IA) foi dada como entregue; o cliente escreveu de novo e o segundo
    cartão nasceu sem a frase; antes do "Enviar", a Meta avisou que a primeira falhou. O segundo cartão não sai sem a
    frase."""
    _switch_to_real_send(monkeypatch)
    with session_factory() as db:
        first = make_card(db, owner)
        assert customer_inbox.introduces_luvela(first.payload["text"])
        actions.decide(db, wid_of(owner), first.id, decision="accept")
        db.commit()
        account = db.scalar(select(WhatsAppAccount).where(WhatsAppAccount.workspace_id == wid_of(owner)))
        assert outbox.apply_status(db, account, {"id": "wamid.out.1", "status": "delivered"}) is True
        db.commit()
        second = make_card(db, owner, "wamid.in.2", "E domingo?")
        assert not customer_inbox.introduces_luvela(second.payload["text"])
        assert outbox.apply_status(db, account, {"id": "wamid.out.1", "status": "failed"}) is True
        db.commit()
        done = actions.decide(db, wid_of(owner), second.id, decision="accept")
        db.commit()
        assert done.status == "failed" and actions.action_out(done)["error"] == outbox.NEEDS_INTRODUCTION
        assert len(meta.sent) == 1 and _out_rows(db) == 1
        # O cliente escreve de novo: a resposta nova volta a se apresentar e sai.
        third = make_card(db, owner, "wamid.in.3", "Oi?")
        assert customer_inbox.introduces_luvela(third.payload["text"])
        assert actions.decide(db, wid_of(owner), third.id, decision="accept").status == "executed"
        assert len(meta.sent) == 2


def test_until_the_delivery_is_confirmed_every_reply_introduces_luvela(session_factory, owner, meta, monkeypatch) -> None:
    """A Meta aceitou a primeira resposta, mas a entrega ainda não foi confirmada quando o cliente escreve de novo: a
    segunda resposta também se apresenta. Se a primeira falhar depois, a que chegou ao cliente diz que a Luvela é uma
    IA. Confirmada a entrega, a frase para de se repetir."""
    _switch_to_real_send(monkeypatch)
    with session_factory() as db:
        first = make_card(db, owner)
        actions.decide(db, wid_of(owner), first.id, decision="accept")
        db.commit()
        second = make_card(db, owner, "wamid.in.2", "E domingo?")
        assert customer_inbox.introduces_luvela(second.payload["text"])  # a Meta só aceitou a primeira
        assert actions.decide(db, wid_of(owner), second.id, decision="accept").status == "executed"
        db.commit()
        account = db.scalar(select(WhatsAppAccount).where(WhatsAppAccount.workspace_id == wid_of(owner)))
        assert outbox.apply_status(db, account, {"id": "wamid.out.1", "status": "failed"}) is True
        db.commit()
        bodies = [item["text"]["body"] for item in meta.sent]
        assert len(bodies) == 2 and all(customer_inbox.introduces_luvela(body) for body in bodies)
        assert outbox.apply_status(db, account, {"id": "wamid.out.2", "status": "delivered"}) is True
        db.commit()
        third = make_card(db, owner, "wamid.in.3", "Obrigada")
        assert not customer_inbox.introduces_luvela(third.payload["text"])
        assert actions.decide(db, wid_of(owner), third.id, decision="accept").status == "executed"
        assert len(meta.sent) == 3


def test_closed_window_with_the_real_outbox(session_factory, owner) -> None:
    with session_factory() as db:
        card = make_card(db, owner)
        conversation = db.get(CustomerConversation, card.payload["conversationId"])
        conversation.last_customer_message_at = now_utc() - timedelta(hours=25)
        db.commit()
        done = actions.decide(db, wid_of(owner), card.id, decision="accept")
        db.commit()
        assert done.status == "failed" and actions.action_out(done)["error"] == outbox.WINDOW_CLOSED
        assert db.scalar(select(func.count()).select_from(CustomerMessage).where(CustomerMessage.direction == "out")) == 0


def test_double_approval_sends_once(client: TestClient, session_factory, monkeypatch) -> None:
    spy = SendSpy(monkeypatch)
    signup(client, email="dona@example.com", company="Padaria")
    with session_factory() as db:
        owner = db.scalar(select(Account).where(Account.email == "dona@example.com"))
        owner.plan = "pro"
        db.commit()
        card_id = make_card(db, owner).id
    first = client.post(f"/api/mira/actions/{card_id}/decision", json={"decision": "accept"})
    second = client.post(f"/api/mira/actions/{card_id}/decision", json={"decision": "accept"})
    assert first.status_code == 200 and first.json()["action"]["status"] == "executed"
    assert first.json()["action"]["receipt"] == "RECIBO DA SAÍDA"
    assert second.status_code == 409
    assert len(spy.calls) == 1


def test_signals_carry_the_whatsapp_channel_and_stay_out_of_the_rede(session_factory, owner, monkeypatch) -> None:
    SendSpy(monkeypatch)
    with session_factory() as db:
        accepted = make_card(db, owner, "wamid.in.s1")
        actions.decide(db, wid_of(owner), accepted.id, decision="accept")
        db.commit()
        dismissed = make_card(db, owner, "wamid.in.s2", "E domingo?")
        actions.decide(db, wid_of(owner), dismissed.id, decision="dismiss", reason="wrong")
        db.commit()
        rows = db.scalars(
            select(MiraSignal).where(MiraSignal.kind.in_(("action_accepted", "action_dismissed")))
        ).all()
        assert {(row.kind, row.channel) for row in rows} == {
            ("action_accepted", "whatsapp"), ("action_dismissed", "whatsapp")
        }
        assert "whatsapp" in rede.EXCLUDED_CHANNELS


def test_other_origins_keep_no_channel(session_factory, owner) -> None:
    with session_factory() as db:
        registered = actions.register(
            db, wid_of(owner), thread_id=None, message_id=None, type="confirm_segment",
            payload={"segment": "beleza"}, level="N2", idempotency_key="k-seg",
        )
        db.commit()
        actions.decide(db, wid_of(owner), registered.action.id, decision="dismiss")
        db.commit()
        signal = db.scalar(select(MiraSignal).where(MiraSignal.kind == "action_dismissed"))
        assert signal.channel is None


def test_describe_uses_only_the_code_label(session_factory, owner) -> None:
    with session_factory() as db:
        card = make_card(db, owner, body="Meu nome é Maria e meu CPF é 123")
        assert actions.describe(card) == f"Responder no WhatsApp ao {LABEL}"
        card.payload = {**card.payload, "conversationId": 999_999}
        assert actions.describe(card) == "Responder no WhatsApp ao cliente"
