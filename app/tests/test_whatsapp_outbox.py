"""A saída do WhatsApp: a janela de 24 horas, uma ação manda uma vez só, recibos honestos, status só para a frente e
cada empresa só mexe no que é dela. A Meta é sempre a falsa (FakeMeta)."""

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.models.customer_conversation import CustomerConversation, CustomerMessage
from app.models.message_usage import MessageUsageDaily
from app.models.mira_action import MiraAction
from app.services.whatsapp import meter, outbox
from app.services.whatsapp.cloud_api import WhatsAppProviderError
from app.services.whatsapp.outbox import SendRefused
from app.tests.whatsapp_support import FakeMeta, bind_number, make_company, meta_error, no_network  # noqa: F401

SP = ZoneInfo("America/Sao_Paulo")
NUMBER_A = "100200300401"
NUMBER_B = "100200300402"
NUMBER_C = "100200300403"
PHONE = "5511987654321"
NOW = datetime(2026, 11, 13, 15, tzinfo=SP)
# A primeira resposta que sai de verdade por um número começa pela frase de que a Luvela é uma IA.
HELLO = "Sou a Luvela, assistente virtual (uma IA) da Padaria A.\n\n"
REPLY = HELLO + "Saiu do forno!"

pytestmark = pytest.mark.usefixtures("no_network")


@pytest.fixture()
def meta(monkeypatch) -> FakeMeta:
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", NUMBER_A)
    monkeypatch.setattr(settings, "whatsapp_access_token", "TOKEN-SENTINELA-outbox")
    monkeypatch.setattr(settings, "whatsapp_mock_mode", True)
    return FakeMeta().install(monkeypatch)


@pytest.fixture()
def real(monkeypatch, meta) -> FakeMeta:
    monkeypatch.setattr(settings, "whatsapp_mock_mode", False)
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", True)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "SEGREDO-SENTINELA-outbox")
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_verify_token", "um-token-de-verificacao-longo-e-aleatorio")
    return meta


@pytest.fixture()
def world(session_factory):
    """Duas empresas, cada uma com o seu número e uma conversa aberta com o mesmo cliente."""
    with session_factory() as db:
        owner_a = make_company(db, name="Padaria A")
        owner_b = make_company(db, name="Clinica B")
        account_a = bind_number(db, owner_a.workspace_id, NUMBER_A)
        account_b = bind_number(db, owner_b.workspace_id, NUMBER_B)
        conversation_a = _conversation(db, owner_a.workspace_id, account_a.id, last=NOW - timedelta(hours=1))
        conversation_b = _conversation(db, owner_b.workspace_id, account_b.id, last=NOW - timedelta(hours=1))
        action_ids = {name: _action(db, workspace_id) for name, workspace_id in (
            ("a1", owner_a.workspace_id), ("a2", owner_a.workspace_id), ("a3", owner_a.workspace_id),
            ("b1", owner_b.workspace_id),
        )}
        db.commit()
        yield {
            "a": owner_a.workspace_id, "b": owner_b.workspace_id, "account_a": account_a.id,
            "account_b": account_b.id, "conv_a": conversation_a.id, "conv_b": conversation_b.id, "actions": action_ids,
        }


def _conversation(db, workspace_id, account_id, *, last) -> CustomerConversation:
    conversation = CustomerConversation(
        workspace_id=workspace_id, whatsapp_account_id=account_id, customer_phone=PHONE, last_customer_message_at=last
    )
    db.add(conversation)
    db.flush()
    return conversation


def _action(db, workspace_id) -> str:
    """Um cartão de resposta qualquer, só para a chave estrangeira do action_id."""
    action = MiraAction(
        id=str(uuid.uuid4()), workspace_id=workspace_id, type="whatsapp_reply", payload={}, level="N2",
        idempotency_key=uuid.uuid4().hex, origin="whatsapp",
    )
    db.add(action)
    db.flush()
    return action.id


def _rows(db, workspace_id=None):
    statement = select(CustomerMessage).order_by(CustomerMessage.id)
    if workspace_id is not None:
        statement = statement.where(CustomerMessage.workspace_id == workspace_id)
    return db.scalars(statement).all()


def _send(db, world, *, action="a1", workspace="a", conversation="conv_a", now=NOW, text=REPLY, said_simulated=False):
    return outbox.send_reply(
        db, workspace_id=world[workspace], conversation_id=world[conversation], text=text,
        action_id=world["actions"][action], now=now, card_said_simulated=said_simulated,
    )


# ---------- a janela de 24 horas ----------

def test_inside_the_window_the_reply_is_simulated_by_default(session_factory, world, meta):
    with session_factory() as db:
        result = _send(db, world, now=NOW - timedelta(hours=1) + timedelta(hours=23, minutes=59))
        db.commit()
        assert result.simulated is True
        assert result.receipt == "Modo simulado: a resposta para cliente final 4321 não saiu de verdade."
        (row,) = _rows(db)
        assert (row.direction, row.sender, row.kind, row.route, row.status) == ("out", "luvela", "text", "api", "simulated")
        assert row.provider_message_id.startswith("mock-")
        assert row.action_id == world["actions"]["a1"]
        assert row.phone_number_id == NUMBER_A
        assert meta.requests == []
        usage = meter.monthly_usage(db, world["a"], month="2026-11")
        assert (usage["simulated"], usage["sent"]) == (1, 0)


def test_one_second_after_24_hours_the_window_is_closed(session_factory, world, real):
    with session_factory() as db:
        late = NOW - timedelta(hours=1) + timedelta(hours=24, seconds=1)
        with pytest.raises(SendRefused) as caught:
            _send(db, world, now=late)
        assert str(caught.value) == outbox.WINDOW_CLOSED
        db.rollback()
        assert _rows(db) == []
        assert real.requests == []


@pytest.mark.parametrize("text", ["   ", "a" * 4097])
def test_an_empty_or_too_long_reply_is_refused_before_any_row_or_call(session_factory, world, real, text):
    with session_factory() as db:
        with pytest.raises(SendRefused) as refused:
            _send(db, world, text=text)
        assert str(refused.value) == outbox.TEXT_UNUSABLE
        assert _rows(db) == []
    assert real.requests == []


def test_conversation_without_customer_message_has_no_window(session_factory, world, meta):
    with session_factory() as db:
        conversation = db.get(CustomerConversation, world["conv_a"])
        conversation.last_customer_message_at = None
        assert outbox.window_open(conversation, NOW) is False


def test_template_goes_out_outside_the_window(session_factory, world, real):
    with session_factory() as db:
        result = outbox.send_template(
            db, workspace_id=world["a"], conversation_id=world["conv_a"], template_name="hello_world",
            language="en_US", now=NOW + timedelta(days=3),
        )
        db.commit()
        assert result.simulated is False
        assert result.receipt == "Modelo enviado para cliente final 4321 pelo número de teste."
        (row,) = _rows(db)
        assert (row.kind, row.template_name, row.text, row.status) == (
            "template", "hello_world", "[modelo hello_world]", "accepted",
        )
        assert row.phone_number_id == NUMBER_A
        assert real.sent[0]["type"] == "template" and real.sent[0]["to"] == PHONE
        usage = meter.monthly_usage(db, world["a"], month="2026-11")
        assert (usage["sent"], usage["templates"]) == (1, 1)


# ---------- envio de verdade ----------

def test_real_send_records_the_meta_id_and_an_honest_receipt(session_factory, world, real):
    with session_factory() as db:
        result = _send(db, world)
        db.commit()
        assert result.simulated is False
        # O recibo não promete a entrega: ela só existe quando o status chega (e a falha avisa o dono).
        assert result.receipt == "Resposta enviada para cliente final 4321 pelo número de teste."
        (row,) = _rows(db)
        assert (row.status, row.provider_message_id) == ("accepted", "wamid.out.1")
        assert row.phone_number_id == NUMBER_A  # a apresentação como IA vale por número
        assert real.sent == [
            {"messaging_product": "whatsapp", "to": PHONE, "type": "text",
             "text": {"body": REPLY, "preview_url": False}},
        ]


def test_live_account_receipt(session_factory, world, real):
    with session_factory() as db:
        from app.models.whatsapp_account import WhatsAppAccount

        db.get(WhatsAppAccount, world["account_a"]).mode = "live"
        db.flush()
        assert _send(db, world).receipt == "Resposta enviada para cliente final 4321 pelo WhatsApp."


def test_receipts_never_carry_the_customer_name_or_text(session_factory, world, meta):
    with session_factory() as db:
        db.get(CustomerConversation, world["conv_a"]).customer_name = "Maria Segredo"
        result = _send(db, world, text="Texto do cartão aprovado")
        assert "Maria" not in result.receipt and "Texto do cartão" not in result.receipt
        assert PHONE not in result.receipt


def test_real_send_blocked_gives_not_configured(session_factory, world, real, monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", False)
    with session_factory() as db:
        with pytest.raises(SendRefused) as caught:
            _send(db, world)
        assert str(caught.value) == outbox.NOT_CONFIGURED
        assert real.requests == []


def test_provider_error_propagates_and_leaves_no_row(session_factory, world, real):
    real.fail("send", meta_error(131047))
    with session_factory() as db:
        with pytest.raises(WhatsAppProviderError):
            _send(db, world)
        assert _rows(db) == []
        db.commit()
        assert _rows(db) == []
        assert db.scalar(select(func.count()).select_from(MessageUsageDaily)) == 0


def test_disabled_account_is_not_configured(session_factory, world, meta):
    with session_factory() as db:
        from app.models.whatsapp_account import WhatsAppAccount

        db.get(WhatsAppAccount, world["account_a"]).status = "disabled"
        db.flush()
        with pytest.raises(SendRefused) as caught:
            _send(db, world)
        assert str(caught.value) == outbox.NOT_CONFIGURED


# ---------- na hora de mandar de verdade, o cartão ainda diz a verdade ----------

def test_a_card_that_said_simulated_never_goes_out_for_real(session_factory, world, real):
    """O cartão nasceu com o envio simulado (avisava "nada sai de verdade") e o envio de verdade foi ligado depois: o
    dono tocaria em Enviar achando que nada chegaria ao cliente."""
    assert outbox.MODE_CHANGED == "Este cartão dizia que nada sairia de verdade, e agora sairia. Responda pelo celular."
    with session_factory() as db:
        with pytest.raises(SendRefused) as refused:
            _send(db, world, said_simulated=True)
        assert str(refused.value) == outbox.MODE_CHANGED
        assert _rows(db) == []
        assert db.scalar(select(func.count()).select_from(MessageUsageDaily)) == 0
    assert real.requests == []


def test_a_card_that_said_simulated_stays_simulated_in_mock_mode(session_factory, world, meta):
    with session_factory() as db:
        result = _send(db, world, said_simulated=True)
        assert result.simulated is True and _rows(db)[0].status == "simulated"
    assert meta.requests == []


def test_a_card_that_said_real_but_is_blocked_now_says_not_configured(session_factory, world, real, monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", False)
    with session_factory() as db:
        with pytest.raises(SendRefused) as refused:
            _send(db, world, said_simulated=True)
        assert str(refused.value) == outbox.NOT_CONFIGURED  # nada sai: o cartão não mentiu
    assert real.requests == []


def test_the_first_real_reply_never_goes_out_without_the_ai_sentence(session_factory, world, real):
    assert outbox.NEEDS_INTRODUCTION == (
        "Essa resposta sairia sem eu avisar o cliente de que sou uma IA. Responda pelo celular."
    )
    with session_factory() as db:
        with pytest.raises(SendRefused) as refused:
            _send(db, world, text="Saiu do forno!")
        assert str(refused.value) == outbox.NEEDS_INTRODUCTION
        assert _rows(db) == [] and real.requests == []
        # Com a frase, sai.
        assert _send(db, world, action="a1").simulated is False
        db.commit()
        # A Meta só aceitou: a resposta ainda pode não chegar, então a seguinte não sai sem a frase.
        with pytest.raises(SendRefused) as early:
            _send(db, world, action="a2", text="Até as 18h.")
        assert str(early.value) == outbox.NEEDS_INTRODUCTION
        assert len(real.sent) == 1 and len(_rows(db)) == 1
        # O WhatsApp confirmou a entrega da que se apresentava: daí em diante, pelo mesmo número, a frase não é exigida.
        outbox.apply_status(db, _account_row(db, world, "account_a"), _status("wamid.out.1", "delivered"))
        db.commit()
        assert _send(db, world, action="a2", text="Até as 18h.").simulated is False
        assert [item["text"]["body"] for item in real.sent] == [REPLY, "Até as 18h."]


def test_in_mock_mode_the_ai_sentence_is_not_demanded(session_factory, world, meta):
    """Nada sai de verdade: a regra é sobre o que o cliente recebe."""
    with session_factory() as db:
        assert _send(db, world, text="Saiu do forno!").simulated is True
    assert meta.requests == []


def test_a_reply_drafted_before_the_introduction_failed_does_not_go_out(session_factory, world, real, notices):
    """A resposta que se apresentava foi dada como entregue, o cartão seguinte nasceu sem a frase e, antes de o dono
    aprovar, a Meta avisou que a primeira falhou: a apresentação deixou de valer, e o cartão sem a frase não sai."""
    with session_factory() as db:
        _send(db, world, action="a1")
        db.commit()
        account = _account_row(db, world, "account_a")
        outbox.apply_status(db, account, _status("wamid.out.1", "delivered"))
        db.commit()
        outbox.apply_status(db, account, _status("wamid.out.1", "failed"))
        db.commit()
        assert _rows(db)[0].status == "failed"
        with pytest.raises(SendRefused) as refused:
            _send(db, world, action="a2", text="Até as 18h.")
        assert str(refused.value) == outbox.NEEDS_INTRODUCTION
        assert len(real.sent) == 1 and len(_rows(db)) == 1
        assert _send(db, world, action="a3").simulated is False  # um cartão novo, com a frase, sai


def test_a_reply_drafted_before_a_number_change_does_not_go_out(session_factory, world, real, monkeypatch):
    """A empresa passou a atender por outro número: para o cliente é uma conversa nova."""
    with session_factory() as db:
        _send(db, world, action="a1")
        db.commit()
        account = _account_row(db, world, "account_a")
        outbox.apply_status(db, account, _status("wamid.out.1", "delivered"))  # pelo número A, ela já se apresentou
        account.phone_number_id = NUMBER_C
        db.commit()
        monkeypatch.setattr(settings, "whatsapp_phone_number_id", NUMBER_C)
        with pytest.raises(SendRefused) as refused:
            _send(db, world, action="a2", text="Até as 18h.")
        assert str(refused.value) == outbox.NEEDS_INTRODUCTION
        assert len(real.sent) == 1
        assert _send(db, world, action="a3").simulated is False
        db.commit()
        assert [row.phone_number_id for row in _rows(db)] == [NUMBER_A, NUMBER_C]


def test_only_a_reply_that_carried_the_sentence_counts_as_the_introduction(session_factory, world, real):
    """Uma resposta sem a frase que chegou a sair (aprovada um instante antes de a apresentação falhar) não vale como
    apresentação: a próxima ainda precisa dela."""
    with session_factory() as db:
        db.add(CustomerMessage(
            workspace_id=world["a"], conversation_id=world["conv_a"], direction="out", sender="luvela", kind="text",
            route="api", text="Até as 18h.", status="delivered", phone_number_id=NUMBER_A, created_at=NOW,
        ))
        db.commit()
        with pytest.raises(SendRefused) as refused:
            _send(db, world, text="Pode vir!")
        assert str(refused.value) == outbox.NEEDS_INTRODUCTION
    assert real.requests == []


def test_the_introduction_of_one_company_never_counts_for_another(session_factory, world, real):
    """A empresa A já se apresentou a esse cliente; a B, com o mesmo cliente e pelo número dela, ainda não."""
    from app.services.business import customer_inbox

    with session_factory() as db:
        conversation_a = db.get(CustomerConversation, world["conv_a"])
        conversation_b = db.get(CustomerConversation, world["conv_b"])
        account_a, account_b = _account_row(db, world, "account_a"), _account_row(db, world, "account_b")
        assert customer_inbox.said_hello(db, conversation_a, account_a) is False
        _send(db, world, action="a1")
        db.commit()
        assert customer_inbox.said_hello(db, conversation_a, account_a) is False  # aceita pela Meta ainda não é entregue
        outbox.apply_status(db, account_a, _status("wamid.out.1", "sent"))
        db.commit()
        assert customer_inbox.said_hello(db, conversation_a, account_a) is False  # enviada também não
        outbox.apply_status(db, account_a, _status("wamid.out.1", "delivered"))
        db.commit()
        assert customer_inbox.said_hello(db, conversation_a, account_a) is True
        assert customer_inbox.said_hello(db, conversation_b, account_b) is False
        outbox.apply_status(db, account_a, _status("wamid.out.1", "read"))
        db.commit()
        assert customer_inbox.said_hello(db, conversation_a, account_a) is True
        # Começa pela frase mesmo: sem espaço nem linha antes (é assim que said_hello procura no banco).
        assert customer_inbox.introduces_luvela(REPLY) and not customer_inbox.introduces_luvela("\n  " + REPLY)
        assert not customer_inbox.introduces_luvela("Oi! Sou a Luvela, assistente virtual (uma IA).")


# ---------- uma ação, um envio ----------

def test_same_action_sends_once(session_factory, world, real):
    with session_factory() as db:
        first = _send(db, world)
        db.commit()
        second = _send(db, world, now=NOW + timedelta(days=2))  # mesmo com a janela fechada: devolve o que já fez
        assert second == first
        assert len(_rows(db)) == 1
        assert len(real.sent) == 1


def test_action_stuck_in_sending_is_not_resent(session_factory, world, real):
    with session_factory() as db:
        _send(db, world)
        db.scalars(select(CustomerMessage)).one().status = "sending"
        db.commit()
        with pytest.raises(SendRefused) as caught:
            _send(db, world)
        assert str(caught.value) == outbox.SEND_UNCERTAIN
        assert len(real.sent) == 1


# ---------- cada empresa no seu canto ----------

def test_other_company_conversation_is_gone(session_factory, world, meta):
    with session_factory() as db:
        with pytest.raises(SendRefused) as caught:
            _send(db, world, workspace="b", conversation="conv_a", action="b1")
        assert str(caught.value) == outbox.CONVERSATION_GONE
        with pytest.raises(SendRefused):
            outbox.send_template(
                db, workspace_id=world["b"], conversation_id=world["conv_a"], template_name="hello_world",
                language="en_US",
            )
        assert _rows(db) == []


def test_missing_conversation_is_gone(session_factory, world, meta):
    with session_factory() as db:
        with pytest.raises(SendRefused) as caught:
            outbox.send_reply(db, workspace_id=world["a"], conversation_id=999_999, text="oi", action_id="x", now=NOW)
        assert str(caught.value) == outbox.CONVERSATION_GONE


def test_account_of_another_company_is_refused(session_factory, world, real):
    """Uma conversa de A presa (por erro) ao número de B: nada sai pelo número de outra empresa."""
    with session_factory() as db:
        db.get(CustomerConversation, world["conv_a"]).whatsapp_account_id = world["account_b"]
        db.flush()
        with pytest.raises(SendRefused) as caught:
            _send(db, world)
        assert str(caught.value) == outbox.NOT_CONFIGURED
        assert real.requests == []


def test_action_id_from_another_company_is_refused(session_factory, world, meta):
    with session_factory() as db:
        _send(db, world, action="a1")
        db.commit()
        with pytest.raises(SendRefused) as caught:
            _send(db, world, workspace="b", conversation="conv_b", action="a1")
        assert str(caught.value) == outbox.CONVERSATION_GONE


# ---------- status da Meta ----------

def _status(wamid, status, *, pricing=None, errors=None, when=NOW):
    item = {"id": wamid, "status": status, "timestamp": str(int(when.timestamp())), "recipient_id": PHONE}
    if pricing is not None:
        item["pricing"] = pricing
    if errors is not None:
        item["errors"] = errors
    return item


def _account_row(db, world, key):
    from app.models.whatsapp_account import WhatsAppAccount

    return db.get(WhatsAppAccount, world[key])


@pytest.fixture()
def sent(session_factory, world, real):
    with session_factory() as db:
        _send(db, world)
        db.commit()
    return "wamid.out.1"


def test_status_from_another_company_changes_nothing(session_factory, world, sent):
    with session_factory() as db:
        assert outbox.apply_status(db, _account_row(db, world, "account_b"), _status(sent, "delivered")) is False
        db.commit()
        assert _rows(db)[0].status == "accepted"
        assert meter.monthly_usage(db, world["b"], month="2026-11")["delivered"] == 0
        assert meter.monthly_usage(db, world["a"], month="2026-11")["delivered"] == 0


def test_unknown_or_strange_status_returns_false(session_factory, world, sent):
    with session_factory() as db:
        account = _account_row(db, world, "account_a")
        assert outbox.apply_status(db, account, _status("wamid.desconhecido", "delivered")) is False
        assert outbox.apply_status(db, account, _status(sent, "deleted")) is False
        assert outbox.apply_status(db, account, {"status": "read"}) is False


def test_delivered_before_sent_ends_delivered(session_factory, world, sent):
    with session_factory() as db:
        account = _account_row(db, world, "account_a")
        assert outbox.apply_status(db, account, _status(sent, "delivered")) is True
        assert outbox.apply_status(db, account, _status(sent, "sent")) is True
        db.commit()
        assert _rows(db)[0].status == "delivered"
        usage = meter.monthly_usage(db, world["a"], month="2026-11")
        assert (usage["delivered"], usage["read"]) == (1, 0)


def test_read_then_late_delivered_stays_read_and_counts_once(session_factory, world, sent):
    with session_factory() as db:
        account = _account_row(db, world, "account_a")
        outbox.apply_status(db, account, _status(sent, "read"))
        outbox.apply_status(db, account, _status(sent, "delivered"))
        outbox.apply_status(db, account, _status(sent, "read"))
        db.commit()
        assert _rows(db)[0].status == "read"
        usage = meter.monthly_usage(db, world["a"], month="2026-11")
        assert (usage["delivered"], usage["read"]) == (1, 1)  # lida também foi entregue, uma vez só
        assert meter.customers_served(db, world["a"], month="2026-11", include_test=True) == 1


@pytest.fixture()
def notices(monkeypatch):
    """Espião no aviso ao dono (customer_inbox.reply_not_delivered): guarda a empresa, a linha e o status que a linha
    tem no banco na hora do aviso."""
    from app.services.business import customer_inbox

    calls = []

    def spy(db, account, row):
        calls.append((account.workspace_id, row.id, row.status, row.action_id))

    # Sem raising=False: se a função mudar de nome, o espião não pode ficar escondendo isso.
    monkeypatch.setattr(customer_inbox, "reply_not_delivered", spy)
    return calls


def test_failed_keeps_only_the_code_and_is_terminal(session_factory, world, sent, notices):
    with session_factory() as db:
        account = _account_row(db, world, "account_a")
        errors = [{"code": 131047, "title": "Re-engagement message", "message": "Texto longo da Meta"}]
        outbox.apply_status(db, account, _status(sent, "failed", errors=errors))
        outbox.apply_status(db, account, _status(sent, "failed", errors=errors))
        outbox.apply_status(db, account, _status(sent, "delivered"))
        db.commit()
        row = _rows(db)[0]
        assert (row.status, row.error_code) == ("failed", "131047")
        usage = meter.monthly_usage(db, world["a"], month="2026-11")
        assert (usage["failed"], usage["delivered"]) == (1, 0)
        assert meter.customers_served(db, world["a"], month="2026-11", include_test=True) == 0


# ---------- a falha de uma resposta avisa o dono (uma vez) ----------

def test_first_failure_of_a_card_reply_warns_the_owner_once(session_factory, world, sent, notices):
    with session_factory() as db:
        account = _account_row(db, world, "account_a")
        assert outbox.apply_status(db, account, _status(sent, "failed", errors=[{"code": 131030}])) is True
        assert outbox.apply_status(db, account, _status(sent, "failed", errors=[{"code": 131030}])) is True
        db.commit()
        row = _rows(db)[0]
        assert notices == [(world["a"], row.id, "failed", world["actions"]["a1"])]
        assert row.error_code == "131030"


def test_failure_after_delivered_still_warns_once(session_factory, world, sent, notices):
    with session_factory() as db:
        account = _account_row(db, world, "account_a")
        outbox.apply_status(db, account, _status(sent, "delivered"))
        outbox.apply_status(db, account, _status(sent, "failed"))
        outbox.apply_status(db, account, _status(sent, "read"))
        db.commit()
        assert _rows(db)[0].status == "failed"
        assert len(notices) == 1


def test_failure_of_a_row_without_action_does_not_warn(session_factory, world, real, notices):
    with session_factory() as db:
        outbox.send_template(
            db, workspace_id=world["a"], conversation_id=world["conv_a"], template_name="hello_world",
            language="en_US", now=NOW,
        )
        db.commit()
        account = _account_row(db, world, "account_a")
        assert outbox.apply_status(db, account, _status("wamid.out.1", "failed")) is True
        db.commit()
        assert _rows(db)[0].status == "failed"
        assert meter.monthly_usage(db, world["a"], month="2026-11")["failed"] == 1
        assert notices == []


def test_failure_sent_by_another_company_number_does_not_warn(session_factory, world, sent, notices):
    with session_factory() as db:
        assert outbox.apply_status(db, _account_row(db, world, "account_b"), _status(sent, "failed")) is False
        db.commit()
        assert _rows(db)[0].status == "accepted"
        assert notices == []
        assert meter.monthly_usage(db, world["b"], month="2026-11")["failed"] == 0


# ---------- dois status da mesma mensagem ao mesmo tempo (duas sessões) ----------

def _race(session_factory, world, wamid, *, late, early, pricing=None):
    """A sessão A lê a linha primeiro (como o gate faz); a B aplica `early` e faz commit; só então a A aplica `late`.
    É o que acontece quando dois avisos de status da Meta são processados ao mesmo tempo."""
    a, b = session_factory(), session_factory()
    try:
        stale = a.scalar(select(CustomerMessage).where(CustomerMessage.provider_message_id == wamid))
        assert stale.status == "accepted"
        assert outbox.apply_status(b, _account_row(b, world, "account_a"), _status(wamid, early, pricing=pricing))
        b.commit()
        assert outbox.apply_status(a, _account_row(a, world, "account_a"), _status(wamid, late, pricing=pricing))
        a.commit()
    finally:
        a.close()
        b.close()


def _state(session_factory, world):
    with session_factory() as db:
        return _rows(db)[0].status, meter.monthly_usage(db, world["a"], month="2026-11")


def test_race_sent_after_delivered_never_moves_back(session_factory, world, sent):
    _race(session_factory, world, sent, late="sent", early="delivered")
    status, usage = _state(session_factory, world)
    assert (status, usage["delivered"]) == ("delivered", 1)
    with session_factory() as db:
        outbox.apply_status(db, _account_row(db, world, "account_a"), _status(sent, "read"))
        db.commit()
    status, usage = _state(session_factory, world)
    assert (status, usage["delivered"], usage["read"]) == ("read", 1, 1)


def test_race_delivered_after_read_counts_once(session_factory, world, sent):
    _race(session_factory, world, sent, late="delivered", early="read")
    status, usage = _state(session_factory, world)
    assert (status, usage["delivered"], usage["read"]) == ("read", 1, 1)


def test_race_pricing_counts_once(session_factory, world, sent):
    free = {"billable": False, "pricing_model": "PMP", "category": "service"}
    _race(session_factory, world, sent, late="delivered", early="sent", pricing=free)
    status, usage = _state(session_factory, world)
    assert (status, usage["free"], usage["billable"], usage["delivered"]) == ("delivered", 1, 0, 1)


def test_race_delivered_after_failed_stays_failed(session_factory, world, sent, notices):
    _race(session_factory, world, sent, late="delivered", early="failed")
    status, usage = _state(session_factory, world)
    assert (status, usage["failed"], usage["delivered"]) == ("failed", 1, 0)
    assert len(notices) == 1


def test_race_two_failures_count_and_warn_once(session_factory, world, sent, notices):
    _race(session_factory, world, sent, late="failed", early="failed")
    status, usage = _state(session_factory, world)
    assert (status, usage["failed"]) == ("failed", 1)
    assert len(notices) == 1


def test_pricing_free_and_billable_count_once(session_factory, world, real):
    with session_factory() as db:
        _send(db, world, action="a1")
        _send(db, world, action="a2")
        db.commit()
        account = _account_row(db, world, "account_a")
        free = {"billable": False, "pricing_model": "PMP", "category": "service"}
        paid = {"billable": True, "pricing_model": "PMP", "category": "utility"}
        outbox.apply_status(db, account, _status("wamid.out.1", "sent", pricing=free))
        outbox.apply_status(db, account, _status("wamid.out.1", "delivered", pricing=free))
        outbox.apply_status(db, account, _status("wamid.out.2", "sent", pricing=paid))
        outbox.apply_status(db, account, _status("wamid.out.2", "sent", pricing=paid))  # repetido
        db.commit()
        first, second = _rows(db)
        assert (first.billable, first.pricing_category) == (False, "service")
        assert (second.billable, second.pricing_category) == (True, "utility")
        usage = meter.monthly_usage(db, world["a"], month="2026-11")
        assert (usage["free"], usage["billable"]) == (1, 1)


def test_status_day_is_the_sao_paulo_day_of_its_timestamp(session_factory, world, sent):
    with session_factory() as db:
        account = _account_row(db, world, "account_a")
        late = datetime(2026, 10, 31, 23, 30, tzinfo=SP)  # 02:30 UTC de 1º/11; um status do futuro vira "agora"
        outbox.apply_status(db, account, _status(sent, "delivered", when=late))
        db.commit()
        day = db.scalar(
            select(MessageUsageDaily.day).where(
                MessageUsageDaily.workspace_id == world["a"], MessageUsageDaily.delivered_count == 1
            )
        )
        assert str(day) == "2026-10-31"


def test_simulated_reply_never_counts_as_served(session_factory, world, meta):
    with session_factory() as db:
        _send(db, world)
        db.commit()
        assert meter.customers_served(db, world["a"], month="2026-11", include_test=True) == 0


def test_rows_use_real_action_ids(session_factory, world, meta):
    """O action_id gravado aponta para um cartão de verdade da empresa (a chave estrangeira vale)."""
    with session_factory() as db:
        _send(db, world)
        db.commit()
        row = _rows(db)[0]
        assert db.get(MiraAction, row.action_id).workspace_id == world["a"]
