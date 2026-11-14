"""A caixa de entrada do WhatsApp depois da revisão: receber de novo continua de onde parou (sem guardar, contar, ouvir
nem gastar duas vezes); duas mensagens preparadas ao mesmo tempo deixam só o cartão da mais nova; o áudio do cliente
tem teto de tamanho, de quantidade por dia e não é ouvido em standby nem no plano sem atendimentos; a frase de que é
uma IA vale por número da empresa; o cartão diz se o envio é simulado; e uma resposta que a Meta aceitou e depois não
entregou é dita ao dono. A Meta, a IA e o transcritor são sempre os falsos."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.models.ai_usage import WorkspaceSpendCounter
from app.models.business_brain import AgentMessage, AgentThread
from app.models.customer_conversation import CustomerConversation, CustomerMessage
from app.models.message_usage import MessageUsageDaily
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.models.whatsapp_account import WhatsAppAccount
from app.models.workspace import Workspace
from app.services.business import actions, agent_service, assist, customer_inbox, quota
from app.services.voice import transcription
from app.services.voice.fake import FakeSpeechToText
from app.services.whatsapp import accounts
from app.tests.whatsapp_support import (  # noqa: F401
    FakeMeta,
    audio_payload,
    bind_number,
    make_company,
    no_network,
    standby_payload,
    text_payload,
)
from app.utils.datetime_utils import now_utc

NUMBER_A = "100200300401"
NUMBER_B = "100200300402"
NUMBER_C = "100200300403"
PHONE = "5511987654321"
LABEL = "cliente final 4321"
NAME = "Maria Cliente"
OGG = b"OggS\x00\x02" + b"\x00" * 3_000
DISCLOSURE = "Sou a Luvela, assistente virtual (uma IA) da Padaria Pão Quente.\n\n"
DRAFT_LINE = f"Um cliente ({LABEL}) escreveu no WhatsApp. Preparei uma resposta: confira antes de enviar."

pytestmark = pytest.mark.usefixtures("no_network")


@pytest.fixture(autouse=True)
def meta(monkeypatch) -> FakeMeta:
    """Modo simulado, o número A como o do .env (com um token falso) e a Meta falsa."""
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", NUMBER_A)
    monkeypatch.setattr(settings, "whatsapp_access_token", "TOKEN-FALSO-correcoes")
    monkeypatch.setattr(settings, "whatsapp_mock_mode", True)
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", False)
    return FakeMeta().install(monkeypatch)


@pytest.fixture()
def real_send(monkeypatch, meta) -> FakeMeta:
    """Envio "de verdade" (para a Meta falsa): a configuração segura inteira, como o guia do número de teste pede."""
    monkeypatch.setattr(settings, "whatsapp_app_secret", "segredo-do-app-de-teste-0123456789")
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    monkeypatch.setattr(settings, "whatsapp_verify_token", "verificacao-longa-de-teste-abcdef")
    monkeypatch.setattr(settings, "whatsapp_api_version", "v26.0")
    monkeypatch.setattr(settings, "whatsapp_mock_mode", False)
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", True)
    return meta


@pytest.fixture()
def world(session_factory):
    with session_factory() as db:
        owner_a = make_company(db, name="Padaria Pão Quente")
        owner_b = make_company(db, name="Clínica Sorriso")
        account_a = bind_number(db, owner_a.workspace_id, NUMBER_A)
        account_b = bind_number(db, owner_b.workspace_id, NUMBER_B)
        return {"a": owner_a.workspace_id, "b": owner_b.workspace_id, "acc_a": account_a.id, "acc_b": account_b.id}


@pytest.fixture()
def voice(monkeypatch, meta) -> FakeSpeechToText:
    monkeypatch.setattr(settings, "deepgram_api_key", "dg-chave-de-teste")
    fake = FakeSpeechToText("Queria encomendar um bolo para sábado", duration_seconds=6.6, confidence=0.9)
    monkeypatch.setattr(transcription, "make_provider", lambda: fake)
    return fake


def deliver(db, account_id: int, payload: dict, *, standby: bool = False):
    value = payload["entry"][0]["changes"][0]["value"]
    contacts = value.get("contacts") or [{}]
    name = (contacts[0].get("profile") or {}).get("name")
    return customer_inbox.receive_message(
        db, db.get(WhatsAppAccount, account_id), value["messages"][0], contact_name=name, standby=standby,
        received_at=now_utc(),
    )


def text(number: str, wamid: str, body: str, *, wa_id: str = PHONE) -> dict:
    return text_payload(number, wamid=wamid, wa_id=wa_id, text=body, name=NAME)


def audio(wamid: str, media_id: str, *, wa_id: str = PHONE) -> dict:
    return audio_payload(NUMBER_A, wamid=wamid, wa_id=wa_id, media_id=media_id)


def cards(db, wid: int) -> list[MiraAction]:
    return list(db.scalars(select(MiraAction).where(MiraAction.workspace_id == wid).order_by(MiraAction.created_at)))


def owner_lines(db, wid: int) -> list[str]:
    rows = db.scalars(
        select(AgentMessage).join(AgentThread).where(AgentThread.workspace_id == wid).order_by(AgentMessage.created_at)
    )
    return [row.text for row in rows]


def replies_used(db, wid: int, plan: str = "pro") -> int:
    return next(i["used"] for i in quota.usage(db, wid, plan) if i["metric"] == "customer_replies")


def inbound_rows(db) -> list[CustomerMessage]:
    return list(db.scalars(select(CustomerMessage).where(CustomerMessage.direction == "in").order_by(CustomerMessage.id)))


def received_count(db, wid: int) -> int:
    return db.scalar(select(func.sum(MessageUsageDaily.received_count)).where(MessageUsageDaily.workspace_id == wid)) or 0


def fail_once(monkeypatch, name: str, error: Exception) -> dict:
    """Faz `customer_inbox.<name>` levantar `error` só na primeira chamada."""
    real = getattr(customer_inbox, name)
    calls = {"n": 0}

    def flaky(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise error
        return real(*args, **kwargs)

    monkeypatch.setattr(customer_inbox, name, flaky)
    return calls


def locked() -> OperationalError:
    return OperationalError("INSERT", {}, Exception("database is locked"))


# ---------- S5: receber de novo continua de onde parou ----------

def test_a_crash_after_storing_is_resumed_once(session_factory, world, monkeypatch) -> None:
    fail_once(monkeypatch, "_owner_thread", locked())
    payload = text(NUMBER_A, "wamid.in.r1", "Que horas vocês abrem?")
    with session_factory() as db:
        with pytest.raises(OperationalError):
            deliver(db, world["acc_a"], payload)
        db.rollback()
    with session_factory() as db:
        [row] = inbound_rows(db)
        assert row.owner_notified_at is None  # guardada, mas o dono ainda não soube
        assert cards(db, world["a"]) == [] and owner_lines(db, world["a"]) == []
    with session_factory() as db:
        inbound = deliver(db, world["acc_a"], payload)
        assert inbound is not None
        [row] = inbound_rows(db)
        assert row.id == inbound.id and row.owner_notified_at is not None
        assert received_count(db, world["a"]) == 1
        [card] = cards(db, world["a"])
        assert card.status == "pending" and card.payload["customerMessageId"] == row.id
        assert owner_lines(db, world["a"]) == [DRAFT_LINE]
        assert replies_used(db, world["a"]) == 1
    with session_factory() as db:
        assert deliver(db, world["acc_a"], payload) is None  # agora sim: já foi inteira
        assert len(inbound_rows(db)) == 1 and len(cards(db, world["a"])) == 1
        assert owner_lines(db, world["a"]) == [DRAFT_LINE]
        assert received_count(db, world["a"]) == 1 and replies_used(db, world["a"]) == 1


def test_resuming_an_audio_does_not_listen_again(session_factory, world, meta, voice, monkeypatch) -> None:
    meta.add_media("media1", OGG, "audio/ogg")
    fail_once(monkeypatch, "_owner_thread", locked())
    payload = audio("wamid.in.ra", "media1")
    with session_factory() as db:
        with pytest.raises(OperationalError):
            deliver(db, world["acc_a"], payload)
        db.rollback()
    assert len(voice.calls) == 1
    with session_factory() as db:
        assert deliver(db, world["acc_a"], payload) is not None
        [card] = cards(db, world["a"])
        assert card.payload["customerText"] == "[áudio] Queria encomendar um bolo para sábado"
        [row] = inbound_rows(db)
        assert row.media_seconds == 7 and row.owner_notified_at is not None
    assert len(voice.calls) == 1  # o áudio não foi baixado nem transcrito de novo


def test_resuming_a_standby_message_posts_the_quiet_note_once(session_factory, world, monkeypatch) -> None:
    fail_once(monkeypatch, "_owner_thread", locked())
    payload = standby_payload(NUMBER_A, wamid="wamid.in.rs", wa_id=PHONE, text="Oi")
    with session_factory() as db:
        with pytest.raises(OperationalError):
            deliver(db, world["acc_a"], payload, standby=True)
        db.rollback()
    with session_factory() as db:
        assert deliver(db, world["acc_a"], payload, standby=True) is not None
        assert deliver(db, world["acc_a"], payload, standby=True) is None
        assert owner_lines(db, world["a"]) == [f"O agente de IA da Meta está atendendo {LABEL}; eu fiquei quieta."]
        assert cards(db, world["a"]) == []
        [row] = inbound_rows(db)
        assert row.owner_notified_at is not None


def test_every_owner_facing_branch_marks_the_message(session_factory, world, monkeypatch) -> None:
    with session_factory() as db:
        # Sem rascunho (tipo que não é texto).
        payload = text(NUMBER_A, "wamid.in.img", "")
        message = payload["entry"][0]["changes"][0]["value"]["messages"][0]
        message.pop("text")
        message["type"] = "image"
        assert deliver(db, world["acc_a"], payload).owner_notified_at is not None
        # Empresa sem dono: a mensagem fica guardada e não é tentada para sempre.
        orphan = Workspace(name="Sem dono", type="business")
        db.add(orphan)
        db.commit()
        account = bind_number(db, orphan.id, NUMBER_C)
        stored = deliver(db, account.id, text(NUMBER_C, "wamid.in.orf", "Oi"))
        assert stored is not None and stored.owner_notified_at is not None
        assert deliver(db, account.id, text(NUMBER_C, "wamid.in.orf", "Oi")) is None


def test_an_unexpected_error_while_drafting_gives_the_unit_back(session_factory, world, monkeypatch) -> None:
    real = assist.suggest_reply
    calls = {"n": 0}

    def flaky(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("falha que não é da IA")
        return real(*args, **kwargs)

    monkeypatch.setattr(assist, "suggest_reply", flaky)
    payload = text(NUMBER_A, "wamid.in.q1", "Oi")
    with session_factory() as db:
        with pytest.raises(RuntimeError):
            deliver(db, world["acc_a"], payload)
        db.rollback()
    with session_factory() as db:
        assert replies_used(db, world["a"]) == 0  # devolvido: a IA nem chegou a cobrar
        assert cards(db, world["a"]) == []
    with session_factory() as db:
        assert deliver(db, world["acc_a"], payload) is not None
        assert replies_used(db, world["a"]) == 1 and len(cards(db, world["a"])) == 1


def test_a_crash_after_the_draft_does_not_spend_two_units(session_factory, world, monkeypatch) -> None:
    fail_once(monkeypatch, "_supersede", locked())
    payload = text(NUMBER_A, "wamid.in.q2", "Oi")
    with session_factory() as db:
        with pytest.raises(OperationalError):
            deliver(db, world["acc_a"], payload)
        db.rollback()
    with session_factory() as db:
        assert replies_used(db, world["a"]) == 0 and cards(db, world["a"]) == []
    with session_factory() as db:
        assert deliver(db, world["acc_a"], payload) is not None
        assert replies_used(db, world["a"]) == 1
        assert len(cards(db, world["a"])) == 1 and owner_lines(db, world["a"]) == [DRAFT_LINE]


# ---------- S3: duas mensagens preparadas ao mesmo tempo ----------

def test_the_older_draft_finishing_last_never_cancels_the_newer_card(session_factory, world, monkeypatch) -> None:
    real = assist.suggest_reply
    state = {"done": False}

    def slow(db, account, name, messages, **kwargs):
        if not state["done"]:  # enquanto a primeira resposta é escrita, o cliente manda outra (em outra sessão)
            state["done"] = True
            with session_factory() as other:
                deliver(other, world["acc_a"], text(NUMBER_A, "wamid.in.novo", "Quanto custa o bolo?"))
        return real(db, account, name, messages, **kwargs)

    monkeypatch.setattr(assist, "suggest_reply", slow)
    with session_factory() as db:
        older = deliver(db, world["acc_a"], text(NUMBER_A, "wamid.in.velho", "Oi"))
        assert older is not None
    with session_factory() as db:
        first, second = inbound_rows(db)
        assert (first.text, second.text) == ("Oi", "Quanto custa o bolo?")
        [card] = cards(db, world["a"])  # só o da mensagem mais nova, e esperando
        assert card.status == "pending" and card.payload["customerMessageId"] == second.id
        assert owner_lines(db, world["a"]) == [DRAFT_LINE]  # um aviso só: o rascunho antigo não ganhou outro
        assert replies_used(db, world["a"]) == 1  # o atendimento do rascunho descartado voltou
        assert first.owner_notified_at is not None and second.owner_notified_at is not None


def test_supersede_only_fails_cards_of_older_messages(session_factory, world) -> None:
    with session_factory() as db:
        first = deliver(db, world["acc_a"], text(NUMBER_A, "wamid.in.s1", "Oi"))
        second = deliver(db, world["acc_a"], text(NUMBER_A, "wamid.in.s2", "Vocês entregam?"))
        conversation = db.get(CustomerConversation, first.conversation_id)
        old, new = cards(db, world["a"])
        assert (old.status, new.status) == ("failed", "pending")
        # A mensagem antiga, processada de novo por último, não derruba o cartão da nova.
        customer_inbox._supersede(db, conversation, first, customer_inbox.SUPERSEDED)
        db.commit()
        assert db.get(MiraAction, new.id).status == "pending"
        assert new.payload["customerMessageId"] == second.id


# ---------- S6: o custo do áudio do cliente ----------

def spent_on_customers(db, wid: int) -> int:
    counter = db.scalar(select(WorkspaceSpendCounter).where(WorkspaceSpendCounter.workspace_id == wid))
    return counter.customer_micro_usd if counter is not None else 0


def test_a_three_megabyte_audio_is_refused_before_any_cost(session_factory, world, meta, voice) -> None:
    assert transcription.CUSTOMER_AUDIO_MAX_BYTES == 2_000_000
    voice.duration_seconds = 1500.0
    meta.add_media("grande", b"OggS\x00\x02" + b"\x00" * 3_000_000, "audio/ogg")
    with session_factory() as db:
        inbound = deliver(db, world["acc_a"], audio("wamid.in.big", "grande"))
        assert (inbound.kind, inbound.text) == ("audio", None)
        assert spent_on_customers(db, world["a"]) == 0
        assert cards(db, world["a"]) == []
        assert customer_inbox.REASON_AUDIO_LONG in owner_lines(db, world["a"])[-1]
    assert voice.calls == []
    assert all(request.url.host != "lookaside.fbsbx.com" for request in meta.requests)  # nem baixou os bytes


def test_the_ninth_audio_of_the_day_is_not_downloaded(session_factory, world, meta, voice) -> None:
    cap = customer_inbox.MAX_AUDIOS_PER_CONVERSATION_DAY
    assert cap == 8
    assert customer_inbox.REASON_AUDIO_CAP == "já ouvi 8 áudios dessa conversa hoje"
    for n in range(cap + 1):
        meta.add_media(f"m{n}", OGG, "audio/ogg")
    with session_factory() as db:
        for n in range(cap):
            deliver(db, world["acc_a"], audio(f"wamid.in.a{n}", f"m{n}"))
        assert len(voice.calls) == cap
        requests_before = len(meta.requests)
        ninth = deliver(db, world["acc_a"], audio(f"wamid.in.a{cap}", f"m{cap}"))
        assert (ninth.kind, ninth.text) == ("audio", None)
        assert len(voice.calls) == cap and len(meta.requests) == requests_before
        assert owner_lines(db, world["a"])[-1] == (
            f"Um cliente ({LABEL}) escreveu no WhatsApp. Não preparei resposta: já ouvi 8 áudios dessa conversa hoje. "
            "Você pode responder pelo celular."
        )
        # Outro cliente da mesma empresa tem a conta dele.
        other = deliver(db, world["acc_a"], audio("wamid.in.outro", "m0", wa_id="5511900001111"))
        assert other.text == "Queria encomendar um bolo para sábado"


def test_standby_audio_is_not_downloaded(session_factory, world, meta, voice) -> None:
    meta.add_media("media1", OGG, "audio/ogg")
    with session_factory() as db:
        inbound = deliver(db, world["acc_a"], audio("wamid.in.sb", "media1"), standby=True)
        assert (inbound.kind, inbound.text, inbound.route) == ("audio", None, "standby")
        assert owner_lines(db, world["a"]) == [f"O agente de IA da Meta está atendendo {LABEL}; eu fiquei quieta."]
    assert voice.calls == [] and meta.requests == []


def test_free_plan_audio_is_not_downloaded(session_factory, meta, voice) -> None:
    meta.add_media("media1", OGG, "audio/ogg")
    with session_factory() as db:
        owner = make_company(db, name="Loja Grátis", plan="free")
        account = bind_number(db, owner.workspace_id, NUMBER_A)
        inbound = deliver(db, account.id, audio("wamid.in.free", "media1"))
        assert (inbound.kind, inbound.text) == ("audio", None)
        assert owner_lines(db, owner.workspace_id) == [
            f"Um cliente ({LABEL}) escreveu no WhatsApp. Não preparei resposta: {customer_inbox.REASON_PLAN}. "
            "Você pode responder pelo celular."
        ]
        assert spent_on_customers(db, owner.workspace_id) == 0
    assert voice.calls == [] and meta.requests == []


# ---------- a frase de que é uma IA vale por número da empresa ----------

def test_inbound_rows_keep_the_business_number(session_factory, world) -> None:
    with session_factory() as db:
        inbound = deliver(db, world["acc_a"], text(NUMBER_A, "wamid.in.n1", "Oi"))
        assert inbound.phone_number_id == NUMBER_A


def test_a_new_business_number_introduces_itself_again(session_factory, world) -> None:
    with session_factory() as db:
        first = deliver(db, world["acc_a"], text(NUMBER_A, "wamid.in.h1", "Oi"))
        assert cards(db, world["a"])[-1].payload["text"].startswith(DISCLOSURE)
        # A resposta que se apresenta saiu de verdade pelo número A: a próxima, pelo mesmo número, não repete a frase.
        db.add(CustomerMessage(workspace_id=world["a"], conversation_id=first.conversation_id, direction="out",
                               sender="luvela", kind="text", route="api", text=DISCLOSURE + "Olá!", status="delivered",
                               provider_message_id="wamid.out.h1", phone_number_id=NUMBER_A))
        db.commit()
        deliver(db, world["acc_a"], text(NUMBER_A, "wamid.in.h2", "Tem pão?"))
        assert not cards(db, world["a"])[-1].payload["text"].startswith("Sou a Luvela")
        # A empresa passa a atender por outro número: para o cliente é um número novo, e a Luvela diz de novo que é IA.
        accounts.bind_test_number(db, world["a"], NUMBER_C)
        db.commit()
        deliver(db, world["acc_a"], text(NUMBER_C, "wamid.in.h3", "E bolo?"))
        assert cards(db, world["a"])[-1].payload["text"].startswith(DISCLOSURE)
        assert inbound_rows(db)[-1].phone_number_id == NUMBER_C


# ---------- o cartão diz se o envio é simulado ----------

def test_the_card_says_simulated_in_mock_mode(session_factory, world) -> None:
    with session_factory() as db:
        deliver(db, world["acc_a"], text(NUMBER_A, "wamid.in.m1", "Oi"))
        assert cards(db, world["a"])[0].payload["simulated"] is True


def test_the_card_says_real_only_when_a_real_send_can_go_out(session_factory, world, real_send, monkeypatch) -> None:
    with session_factory() as db:
        deliver(db, world["acc_a"], text(NUMBER_A, "wamid.in.m2", "Oi"))
        assert cards(db, world["a"])[-1].payload["simulated"] is False
        # Sem a chave de envio de verdade, aprovar não mandaria nada: o cartão não promete.
        monkeypatch.setattr(settings, "whatsapp_real_send_enabled", False)
        deliver(db, world["acc_a"], text(NUMBER_A, "wamid.in.m3", "Oi de novo"))
        assert cards(db, world["a"])[-1].payload["simulated"] is True
        # A empresa B não tem a credencial do número dela.
        deliver(db, world["acc_b"], text(NUMBER_B, "wamid.in.m4", "Oi"))
        assert cards(db, world["b"])[-1].payload["simulated"] is True


# ---------- S1: a Meta aceitou e depois não entregou ----------

def sent_card(db, wid: int, account_id: int, number: str, wamid: str) -> tuple[MiraAction, CustomerMessage]:
    """Um cartão aprovado e a mensagem que saiu por ele."""
    deliver(db, account_id, text(number, wamid, "Vocês abrem sábado?"))
    card = db.scalars(select(MiraAction).where(MiraAction.workspace_id == wid, MiraAction.status == "pending")).one()
    done = actions.decide(db, wid, card.id, decision="accept")
    db.commit()
    assert done.status == "executed"
    row = db.scalars(select(CustomerMessage).where(CustomerMessage.action_id == card.id)).one()
    return done, row


def test_a_reply_meta_did_not_deliver_is_told_to_the_owner(session_factory, world, real_send, monkeypatch) -> None:
    assert customer_inbox.NOT_DELIVERED == "A resposta para {label} não foi entregue pelo WhatsApp. Responda pelo celular."
    sentence = f"A resposta para {LABEL} não foi entregue pelo WhatsApp. Responda pelo celular."
    with session_factory() as db:
        monkeypatch.setattr(settings, "whatsapp_mock_mode", True)  # a empresa B não tem credencial: simulado
        other_card, _ = sent_card(db, world["b"], world["acc_b"], NUMBER_B, "wamid.in.f2")
        monkeypatch.setattr(settings, "whatsapp_mock_mode", False)
        card, row = sent_card(db, world["a"], world["acc_a"], NUMBER_A, "wamid.in.f1")
        assert "Resposta enviada" in card.receipt
        lines_b = owner_lines(db, world["b"])
        row.status = "failed"
        customer_inbox.reply_not_delivered(db, db.get(WhatsAppAccount, world["acc_a"]), row)
        db.commit()

        card = db.get(MiraAction, card.id)
        out = actions.action_out(card)
        assert (out["status"], out["error"]) == ("failed", sentence)
        assert out["receipt"] is None  # o recibo "Resposta enviada" não fica dizendo o que não aconteceu
        assert owner_lines(db, world["a"])[-1] == sentence
        thread = db.get(AgentThread, card.thread_id)
        seen = "\n".join(agent_service._annotations(db, thread).values()) + "\n".join(owner_lines(db, world["a"]))
        assert "enviada" not in seen and NAME not in seen and "sábado" not in seen
        signal = db.scalars(
            select(MiraSignal).where(MiraSignal.workspace_id == world["a"], MiraSignal.kind == "action_failed")
        ).one()
        assert (signal.channel, signal.value) == ("whatsapp", "whatsapp_reply")
        # A outra empresa segue como estava.
        assert db.get(MiraAction, other_card.id).status == "executed"
        assert owner_lines(db, world["b"]) == lines_b


def test_reply_not_delivered_only_flushes_and_ignores_other_companies(session_factory, world, real_send) -> None:
    with session_factory() as db:
        card, row = sent_card(db, world["a"], world["acc_a"], NUMBER_A, "wamid.in.f3")
        card_id = card.id
        before = owner_lines(db, world["a"])
        # A conta de outra empresa nunca mexe na mensagem desta.
        customer_inbox.reply_not_delivered(db, db.get(WhatsAppAccount, world["acc_b"]), row)
        db.flush()
        assert db.get(MiraAction, card_id).status == "executed" and owner_lines(db, world["a"]) == before
        # Só flush: quem chama (o portão) decide o commit. Um rollback desfaz tudo.
        customer_inbox.reply_not_delivered(db, db.get(WhatsAppAccount, world["acc_a"]), row)
        db.rollback()
    with session_factory() as db:
        assert db.get(MiraAction, card_id).status == "executed"
        assert owner_lines(db, world["a"]) == before
