"""O aviso "Um cliente espera sua resposta no WhatsApp" (regra whatsapp_waiting do vigia): enquanto o cartão da
resposta espera o dono, ou enquanto o cliente falou por último, a janela está aberta e não houve cartão. Só textos do
código: nunca o que o cliente escreveu nem o nome dele. Cada empresa vê só os seus."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.account import Account
from app.models.agent_notice import AgentNotice
from app.models.business_brain import AgentThread
from app.models.customer_conversation import CustomerConversation, CustomerMessage
from app.models.mira_action import MiraAction
from app.models.whatsapp_account import WhatsAppAccount
from app.services.business import actions, agent_service, assist, customer_inbox, watch
from app.services.business.ai_router import AIUnavailable
from app.services.whatsapp import outbox
from app.tests.whatsapp_support import bind_number, make_company, no_network, text_payload  # noqa: F401
from app.utils.datetime_utils import now_utc

NUMBER_A = "100200300401"
NUMBER_B = "100200300402"
PHONE = "5511987654321"
TITLE = "Um cliente espera sua resposta no WhatsApp"
DRAFT_BODY = "Preparei uma resposta para você conferir."
NO_DRAFT_BODY = "Ele ainda não teve resposta. Você pode responder pelo celular."

pytestmark = pytest.mark.usefixtures("no_network")


@pytest.fixture(autouse=True)
def quiet(monkeypatch) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "")

    def never(*args, **kwargs):
        raise AssertionError("o vigia nunca envia nada")

    monkeypatch.setattr(outbox, "send_reply", never)


@pytest.fixture()
def world(session_factory):
    with session_factory() as db:
        a = make_company(db, name="Padaria A")
        b = make_company(db, name="Clínica B")
        acc_a = bind_number(db, a.workspace_id, NUMBER_A)
        bind_number(db, b.workspace_id, NUMBER_B)
        return {"a": a.workspace_id, "b": b.workspace_id, "acc_a": acc_a.id}


def deliver(db, account_id: int, wamid: str, body: str = "Oi, tudo bem? Sou a Maria") -> None:
    account = db.get(WhatsAppAccount, account_id)
    message = text_payload(NUMBER_A, wamid=wamid, wa_id=PHONE, text=body)["entry"][0]["changes"][0]["value"]["messages"][0]
    customer_inbox.receive_message(db, account, message, contact_name="Maria", standby=False, received_at=now_utc())


def open_notices(db, wid: int) -> dict[str, AgentNotice]:
    owner = db.scalar(select(Account).where(Account.workspace_id == wid))
    watch.check(db, owner)
    return {
        n.dedupe_key: n
        for n in db.scalars(
            select(AgentNotice).where(
                AgentNotice.workspace_id == wid, AgentNotice.resolved_at.is_(None), AgentNotice.kind == "whatsapp_waiting"
            )
        )
    }


def waiting_notice(db, wid: int, conversation_id: int) -> AgentNotice:
    """O aviso aberto de cliente esperando daquela conversa: um só por conversa. A chave leva também a linha (a
    mensagem do cliente, ou a resposta que não chegou): "whatsapp_waiting:<conversa>:<linha>"."""
    prefix = f"whatsapp_waiting:{conversation_id}:"
    found = [n for key, n in open_notices(db, wid).items() if key.startswith(prefix)]
    assert len(found) == 1, sorted(open_notices(db, wid))
    return found[0]


def conversation_of(db, wid: int) -> CustomerConversation:
    return db.scalar(select(CustomerConversation).where(CustomerConversation.workspace_id == wid))


def test_pending_card_shows_the_notice_and_it_resolves_when_decided(session_factory, world) -> None:
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w1")
        conversation = conversation_of(db, world["a"])
        notice = waiting_notice(db, world["a"], conversation.id)
        assert (notice.severity, notice.title, notice.body) == ("warning", TITLE, DRAFT_BODY)
        assert (notice.action_label, notice.action_href) == ("Conferir", f"/chat/{conversation.owner_thread_id}")
        assert "Maria" not in notice.title + notice.body and "tudo bem" not in notice.body
        card = db.scalars(select(MiraAction).where(MiraAction.workspace_id == world["a"])).one()
        actions.decide(db, world["a"], card.id, decision="dismiss")
        db.commit()
        assert open_notices(db, world["a"]) == {}  # o dono decidiu: o cartão existe, não insiste


def _ai_down(*args, **kwargs):
    raise AIUnavailable()


def test_no_draft_shows_the_no_reply_notice(session_factory, world, monkeypatch) -> None:
    monkeypatch.setattr(assist, "suggest_reply", _ai_down)
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w2")
        conversation = conversation_of(db, world["a"])
        notice = waiting_notice(db, world["a"], conversation.id)
        assert notice.body == NO_DRAFT_BODY
        assert notice.action_href == f"/chat/{conversation.owner_thread_id}"


def test_window_closed_or_an_answer_resolves_it(session_factory, world, monkeypatch) -> None:
    monkeypatch.setattr(assist, "suggest_reply", _ai_down)
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w3")
        conversation = conversation_of(db, world["a"])
        conversation_id = conversation.id
        assert waiting_notice(db, world["a"], conversation_id) is not None
        # A janela fechou.
        conversation.last_customer_message_at = now_utc() - timedelta(hours=25)
        db.commit()
        assert open_notices(db, world["a"]) == {}
        # A janela abriu de novo, mas a última mensagem já é uma resposta que saiu.
        conversation.last_customer_message_at = now_utc()
        db.add(CustomerMessage(workspace_id=world["a"], conversation_id=conversation_id, direction="out",
                               sender="owner", kind="text", route="api", text="Oi!", status="sent",
                               created_at=now_utc() + timedelta(seconds=1)))
        db.commit()
        assert open_notices(db, world["a"]) == {}


def test_standby_does_not_nag(session_factory, world) -> None:
    with session_factory() as db:
        account = db.get(WhatsAppAccount, world["acc_a"])
        message = text_payload(NUMBER_A, wamid="wamid.w4", wa_id=PHONE, text="Oi")["entry"][0]["changes"][0]["value"]["messages"][0]
        customer_inbox.receive_message(db, account, message, contact_name=None, standby=True, received_at=now_utc())
        assert open_notices(db, world["a"]) == {}


def test_each_company_sees_only_its_own(session_factory, world) -> None:
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w5")
        assert open_notices(db, world["a"]) != {}
        assert open_notices(db, world["b"]) == {}


def test_brief_phrase() -> None:
    assert watch.BRIEF_PHRASES["whatsapp_waiting"] == "responder um cliente que espera no WhatsApp"
    notice = AgentNotice(kind="whatsapp_waiting", severity="warning", title=TITLE, body=DRAFT_BODY)
    assert watch.template_brief([notice]) == "Tudo certo por aqui! Só falta responder um cliente que espera no WhatsApp."


# ---------- depois da revisão ----------

def all_open(db, wid: int) -> set[str]:
    owner = db.scalar(select(Account).where(Account.workspace_id == wid))
    watch.check(db, owner)
    return set(
        db.scalars(select(AgentNotice.dedupe_key).where(AgentNotice.workspace_id == wid, AgentNotice.resolved_at.is_(None)))
    )


def test_a_bound_number_does_not_ask_to_connect_whatsapp(session_factory, world) -> None:
    """S9: com o número ligado e ativo, "Falta conectar o WhatsApp" seria mentira."""
    with session_factory() as db:
        assert "whatsapp_missing" not in all_open(db, world["a"])
        loose = make_company(db, name="Sem número")
        assert "whatsapp_missing" in all_open(db, loose.workspace_id)
        account = db.get(WhatsAppAccount, world["acc_a"])
        account.status = "disabled"  # o número foi desligado: o aviso volta
        db.commit()
        assert "whatsapp_missing" in all_open(db, world["a"])


def test_a_pending_card_past_the_window_stops_promising_a_reply(session_factory, world) -> None:
    """G6: a janela de 24 horas fechou com o cartão esperando: o "Enviar" não manda mais nada, e o aviso diz isso."""
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w6")
        conversation = conversation_of(db, world["a"])
        card = db.scalars(select(MiraAction).where(MiraAction.workspace_id == world["a"])).one()
        assert waiting_notice(db, world["a"], conversation.id).body == DRAFT_BODY
        card.payload = {**card.payload, "windowClosesAt": (now_utc() - timedelta(minutes=1)).isoformat()}
        db.commit()
        notice = waiting_notice(db, world["a"], conversation.id)
        assert notice.body == NO_DRAFT_BODY and notice.action_href == f"/chat/{conversation.owner_thread_id}"


def test_a_reply_that_failed_after_meta_accepted_counts_as_a_waiting_customer(session_factory, world) -> None:
    """S1: a última linha da conversa é uma resposta que não chegou: o cliente continua esperando."""
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w7")
        conversation = conversation_of(db, world["a"])
        card = db.scalars(select(MiraAction).where(MiraAction.workspace_id == world["a"])).one()
        card.status = "executed"  # o dono aprovou e a Meta aceitou
        row = CustomerMessage(workspace_id=world["a"], conversation_id=conversation.id, direction="out",
                              sender="luvela", kind="text", route="api", text="Oi!", status="accepted",
                              action_id=card.id, created_at=now_utc() + timedelta(seconds=1))
        db.add(row)
        db.commit()
        assert open_notices(db, world["a"]) == {}
        row.status = "failed"  # depois a Meta avisou que não entregou
        db.commit()
        notice = waiting_notice(db, world["a"], conversation.id)
        assert (notice.title, notice.body) == (TITLE, NO_DRAFT_BODY)
        assert "Maria" not in notice.title + notice.body and "tudo bem" not in notice.body
        assert open_notices(db, world["b"]) == {}


def _failed_card(db, world, wamid: str, error: str) -> CustomerConversation:
    """Uma mensagem do cliente cujo cartão ficou "Não deu" com a frase dada."""
    deliver(db, world["acc_a"], wamid)
    card = db.scalars(select(MiraAction).where(MiraAction.workspace_id == world["a"])).one()
    actions.mark_failed(db, card, error)
    db.commit()
    assert card.status == "failed"
    return conversation_of(db, world["a"])


def test_a_card_that_failed_keeps_the_customer_waiting(session_factory, world) -> None:
    """O cartão da última mensagem do cliente ficou "Não deu" (o envio não saiu, a informação da resposta foi apagada,
    o cartão deixou de valer): ninguém respondeu, e o aviso não pode sumir."""
    with session_factory() as db:
        conversation = _failed_card(db, world, "wamid.w8", actions.WHATSAPP_FACT_ERASED)
        notice = waiting_notice(db, world["a"], conversation.id)
        assert (notice.title, notice.body) == (TITLE, NO_DRAFT_BODY)
        assert notice.action_href == f"/chat/{conversation.owner_thread_id}"
        assert "Maria" not in notice.title + notice.body and "tudo bem" not in notice.body
        assert open_notices(db, world["b"]) == {}
        # A janela de 24 horas fechou: não há mais o que responder por aqui.
        conversation.last_customer_message_at = now_utc() - timedelta(hours=25)
        db.commit()
        assert open_notices(db, world["a"]) == {}


def test_an_unconfirmed_send_asks_to_check_the_phone(session_factory, world) -> None:
    """A Meta não respondeu a tempo: a mensagem pode ter chegado, então "ele ainda não teve resposta" seria um chute."""
    assert watch.WHATSAPP_WAITING_UNSURE == "Um envio ficou sem confirmação. Confira no seu celular se a resposta chegou."
    with session_factory() as db:
        conversation = _failed_card(db, world, "wamid.w9", outbox.SEND_UNCERTAIN)
        notice = waiting_notice(db, world["a"], conversation.id)
        assert (notice.title, notice.body) == (TITLE, watch.WHATSAPP_WAITING_UNSURE)


def test_a_card_the_owner_dismissed_does_not_come_back_as_waiting(session_factory, world) -> None:
    """"Agora não" é uma decisão do dono: diferente do "Não deu", o aviso não insiste."""
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w10")
        card = db.scalars(select(MiraAction).where(MiraAction.workspace_id == world["a"])).one()
        actions.decide(db, world["a"], card.id, decision="dismiss")
        db.commit()
        assert open_notices(db, world["a"]) == {}


# ---------- depois da segunda revisão: um aviso por mensagem, pela última linha que entrou no banco ----------

def visible(db, wid: int) -> list[AgentNotice]:
    """Os avisos de cliente esperando que o dono vê agora (abertos e não fechados no X)."""
    return [n for n in open_notices(db, wid).values() if n.dismissed_at is None]


def owner_of(db, wid: int) -> Account:
    return db.scalar(select(Account).where(Account.workspace_id == wid))


def pending_card(db, wid: int) -> MiraAction:
    return db.scalars(select(MiraAction).where(MiraAction.workspace_id == wid, MiraAction.status == "pending")).one()


def test_a_new_customer_message_is_a_new_notice_even_after_the_owner_closed_the_last_one(session_factory, world) -> None:
    """O cartão ficou "Não deu" e o dono fechou o aviso no X (respondeu pelo celular, por exemplo: isso a Luvela não
    vê). O cliente escreve de novo: é outro aviso, e o X do anterior não o esconde."""
    with session_factory() as db:
        conversation = _failed_card(db, world, "wamid.w11", actions.WHATSAPP_SEND_FAILED)
        first = waiting_notice(db, world["a"], conversation.id)
        first_id, first_key = first.id, first.dedupe_key
        watch.dismiss(db, owner_of(db, world["a"]), first_id)
        assert visible(db, world["a"]) == []  # a mesma mensagem continua sem resposta: o X vale, o aviso não volta
        deliver(db, world["acc_a"], "wamid.w12", "Alô?")
        second = waiting_notice(db, world["a"], conversation.id)
        assert second.id != first_id and second.dedupe_key != first_key
        assert second.dismissed_at is None and second.body == DRAFT_BODY
        assert [n.id for n in visible(db, world["a"])] == [second.id]
        assert db.get(AgentNotice, first_id).resolved_at is not None


def test_closing_the_notice_of_a_pending_card_does_not_hide_the_next_message(session_factory, world) -> None:
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w13")
        conversation = conversation_of(db, world["a"])
        first_id = waiting_notice(db, world["a"], conversation.id).id
        watch.dismiss(db, owner_of(db, world["a"]), first_id)
        assert visible(db, world["a"]) == []
        deliver(db, world["acc_a"], "wamid.w14", "E aí?")
        assert [(n.body, n.id != first_id) for n in visible(db, world["a"])] == [(DRAFT_BODY, True)]


def test_two_cards_waiting_in_one_conversation_are_one_notice(session_factory, world) -> None:
    """Dois cartões esperando na mesma conversa (duas mensagens preparadas ao mesmo tempo): um aviso só, o da mais
    nova."""
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w22")
        deliver(db, world["acc_a"], "wamid.w23", "E aí?")
        older, newer = sorted(
            db.scalars(select(MiraAction).where(MiraAction.workspace_id == world["a"])).all(),
            key=lambda card: card.payload["customerMessageId"],
        )
        older.status, older.result = "pending", None  # como se as duas tivessem ficado esperando
        db.commit()
        conversation = conversation_of(db, world["a"])
        notice = waiting_notice(db, world["a"], conversation.id)
        assert notice.dedupe_key == watch.whatsapp_waiting_key(conversation.id, newer.payload["customerMessageId"])


def _sent_reply(db, world, wamid_in: str, wamid_out: str) -> tuple[CustomerConversation, MiraAction]:
    """Uma mensagem do cliente cujo cartão o dono aprovou e a Meta aceitou (a saída entra na mão: aqui nada envia)."""
    deliver(db, world["acc_a"], wamid_in)
    conversation = conversation_of(db, world["a"])
    card = pending_card(db, world["a"])
    card.status = "executed"
    db.add(CustomerMessage(workspace_id=world["a"], conversation_id=conversation.id, direction="out", sender="luvela",
                           kind="text", route="api", text="Oi!", status="accepted", action_id=card.id,
                           provider_message_id=wamid_out, phone_number_id=NUMBER_A))
    db.commit()
    return conversation, card


def test_a_reply_that_failed_after_the_owner_said_not_now_brings_the_notice_back(session_factory, world) -> None:
    """A resposta saiu, o cliente escreveu de novo, o dono disse "Agora não" ao segundo cartão (a primeira resposta
    parecia ter chegado) e só depois a Meta avisou que ela não foi entregue: o cliente não recebeu nada."""
    with session_factory() as db:
        conversation, first = _sent_reply(db, world, "wamid.w15", "wamid.out.15")
        deliver(db, world["acc_a"], "wamid.w16", "E aí?")
        second = pending_card(db, world["a"])
        actions.decide(db, world["a"], second.id, decision="dismiss")
        second.decided_at = now_utc() - timedelta(minutes=5)  # o relógio do teste: a decisão veio antes da notícia
        db.commit()
        assert open_notices(db, world["a"]) == {}
        account = db.get(WhatsAppAccount, world["acc_a"])
        assert outbox.apply_status(db, account, {"id": "wamid.out.15", "status": "failed"}) is True
        db.commit()
        assert db.get(MiraAction, first.id).status == "failed"
        notice = waiting_notice(db, world["a"], conversation.id)
        assert (notice.title, notice.body) == (TITLE, NO_DRAFT_BODY)
        assert "Maria" not in notice.title + notice.body and "tudo bem" not in notice.body
        assert open_notices(db, world["b"]) == {}
        # A janela fechou: não há mais o que responder por aqui.
        conversation.last_customer_message_at = now_utc() - timedelta(hours=25)
        db.commit()
        assert open_notices(db, world["a"]) == {}


def test_not_now_after_the_owner_knew_the_reply_failed_stays_quiet(session_factory, world) -> None:
    """A ordem contrária: a falha chegou primeiro (o cartão já dizia "Não deu") e depois o dono disse "Agora não" à
    mensagem seguinte. Foi uma decisão dele, sabendo de tudo: o aviso não insiste."""
    with session_factory() as db:
        _sent_reply(db, world, "wamid.w17", "wamid.out.17")
        deliver(db, world["acc_a"], "wamid.w18", "E aí?")
        account = db.get(WhatsAppAccount, world["acc_a"])
        assert outbox.apply_status(db, account, {"id": "wamid.out.17", "status": "failed"}) is True
        db.commit()
        second = pending_card(db, world["a"])
        actions.decide(db, world["a"], second.id, decision="dismiss")
        second.decided_at = now_utc() + timedelta(minutes=5)  # o relógio do teste: a decisão veio depois da notícia
        db.commit()
        assert open_notices(db, world["a"]) == {}


def test_deleting_the_owner_thread_does_not_turn_an_unconfirmed_send_into_a_sure_one(session_factory, world) -> None:
    """"Apagar conversa" tira a frase do "Não deu" do cartão. Sem ela, dizer "ele ainda não teve resposta" seria um
    chute: o dono apagou a conversa, e isso vale como um "Agora não"."""
    with session_factory() as db:
        conversation = _failed_card(db, world, "wamid.w19", outbox.SEND_UNCERTAIN)
        assert waiting_notice(db, world["a"], conversation.id).body == watch.WHATSAPP_WAITING_UNSURE
        agent_service.delete_thread(db, owner_of(db, world["a"]), conversation.owner_thread_id)
        db.commit()
        assert open_notices(db, world["a"]) == {}


def test_deleting_the_owner_thread_closes_the_notice_whatever_left_the_customer_waiting(
    session_factory, world, monkeypatch
) -> None:
    """"Apagar conversa" fecha o aviso daquele cliente em qualquer estado, não só quando havia um cartão: uma resposta
    que não chegou, ou uma mensagem sem resposta preparada. Uma mensagem nova do cliente abre outro aviso."""
    with session_factory() as db:
        # 1. A última linha é uma resposta que a Meta aceitou e depois disse que não entregou. O dono apaga a conversa
        #    antes de qualquer verificação: o aviso ainda nem existia, e não pode nascer aberto depois.
        conversation, _ = _sent_reply(db, world, "wamid.w24", "wamid.out.24")
        account = db.get(WhatsAppAccount, world["acc_a"])
        assert outbox.apply_status(db, account, {"id": "wamid.out.24", "status": "failed"}) is True
        db.commit()
        agent_service.delete_thread(db, owner_of(db, world["a"]), conversation.owner_thread_id)
        db.commit()
        assert visible(db, world["a"]) == []
        assert visible(db, world["a"]) == []  # e continua fechado na verificação seguinte
        # 2. O cliente escreve de novo e a IA está fora: sem cartão, aviso de "sem resposta" (um aviso novo).
        monkeypatch.setattr(assist, "suggest_reply", _ai_down)
        deliver(db, world["acc_a"], "wamid.w25", "Alô?")
        [notice] = visible(db, world["a"])
        assert notice.body == NO_DRAFT_BODY
        db.refresh(conversation)
        agent_service.delete_thread(db, owner_of(db, world["a"]), conversation.owner_thread_id)
        db.commit()
        assert visible(db, world["a"]) == []
        # 3. Outra mensagem: outro aviso, mesmo depois de duas conversas apagadas.
        deliver(db, world["acc_a"], "wamid.w26", "Tem alguém aí?")
        assert [n.body for n in visible(db, world["a"])] == [NO_DRAFT_BODY]
        assert open_notices(db, world["b"]) == {}


def test_deleting_an_ordinary_thread_leaves_the_customer_notices_alone(session_factory, world) -> None:
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w27")
        other = AgentThread(id=str(uuid.uuid4()), workspace_id=world["a"], title="Outra conversa do dono")
        db.add(other)
        db.commit()
        agent_service.delete_thread(db, owner_of(db, world["a"]), other.id)
        db.commit()
        assert [n.body for n in visible(db, world["a"])] == [DRAFT_BODY]


def test_a_failure_learned_after_not_now_is_a_new_notice_even_if_the_old_one_was_closed(session_factory, world) -> None:
    """O dono fechou no X o aviso do segundo cartão e disse "Agora não"; a Meta então avisou que a resposta anterior não
    foi entregue, sem nenhuma verificação no meio. A notícia é outra (a resposta que não chegou): aviso novo, à vista."""
    with session_factory() as db:
        conversation, first = _sent_reply(db, world, "wamid.w28", "wamid.out.28")
        deliver(db, world["acc_a"], "wamid.w29", "E aí?")
        second = pending_card(db, world["a"])
        closed = waiting_notice(db, world["a"], conversation.id)
        closed_id = closed.id
        watch.dismiss(db, owner_of(db, world["a"]), closed_id)
        actions.decide(db, world["a"], second.id, decision="dismiss")
        second.decided_at = now_utc() - timedelta(minutes=5)  # o relógio do teste: a decisão veio antes da notícia
        db.commit()
        account = db.get(WhatsAppAccount, world["acc_a"])
        assert outbox.apply_status(db, account, {"id": "wamid.out.28", "status": "failed"}) is True
        db.commit()
        [notice] = visible(db, world["a"])  # a primeira verificação depois dos dois passos
        reply = db.scalar(select(CustomerMessage).where(CustomerMessage.provider_message_id == "wamid.out.28"))
        assert notice.id != closed_id and notice.body == NO_DRAFT_BODY
        assert notice.dedupe_key == watch.whatsapp_waiting_key(conversation.id, reply.id)


def test_the_moment_luvela_learned_of_the_failure_survives_forgetting_a_fact(session_factory, world) -> None:
    """Apagar uma informação reescreve os textos guardados que a contêm. A hora em que a Luvela soube da falha fica em
    número: uma informação com a data de hoje não a apaga, e o aviso não some por isso."""
    with session_factory() as db:
        conversation, first = _sent_reply(db, world, "wamid.w30", "wamid.out.30")
        deliver(db, world["acc_a"], "wamid.w31", "E aí?")
        second = pending_card(db, world["a"])
        actions.decide(db, world["a"], second.id, decision="dismiss")
        second.decided_at = now_utc() - timedelta(minutes=5)
        db.commit()
        account = db.get(WhatsAppAccount, world["acc_a"])
        assert outbox.apply_status(db, account, {"id": "wamid.out.30", "status": "failed"}) is True
        db.commit()
        learned = db.get(MiraAction, first.id).result["undeliveredAt"]
        assert isinstance(learned, float) and abs(learned - now_utc().timestamp()) < 60
        assert len(visible(db, world["a"])) == 1
        today = now_utc()
        actions.forget_everywhere(
            db, world["a"], [f"Encomenda {today:%Y%m%d} da festa", f"Entrega em {today:%Y-%m-%d}", str(int(learned))]
        )
        db.commit()
        assert db.get(MiraAction, first.id).result["undeliveredAt"] == learned
        assert len(visible(db, world["a"])) == 1


def test_the_latest_message_is_the_last_one_stored_not_the_one_with_the_latest_clock(session_factory, world) -> None:
    """Um áudio é guardado depois de um texto que chegou em seguida (a transcrição demora): fica com a hora mais antiga
    e o id maior. A caixa de entrada decide o cartão que vale pelo id; o aviso tem de seguir o mesmo cartão."""
    with session_factory() as db:
        deliver(db, world["acc_a"], "wamid.w20", "Oi")
        deliver(db, world["acc_a"], "wamid.w21", "Mandei um áudio antes")
        first, second = db.scalars(
            select(CustomerMessage).where(CustomerMessage.direction == "in").order_by(CustomerMessage.id)
        ).all()
        second.created_at = first.created_at - timedelta(seconds=30)  # guardada depois, com a hora de antes
        db.commit()
        conversation = conversation_of(db, world["a"])
        assert waiting_notice(db, world["a"], conversation.id).body == DRAFT_BODY
        card = pending_card(db, world["a"])
        assert card.payload["customerMessageId"] == second.id
        actions.decide(db, world["a"], card.id, decision="dismiss")
        db.commit()
        assert open_notices(db, world["a"]) == {}  # o cartão antigo, que saiu de cena, não traz o aviso de volta
