"""O gate do WhatsApp (app/services/whatsapp/gate.py) sozinho: cada aviso guardado uma vez, na empresa do
phone_number_id (nunca a do texto), número desconhecido ou desligado sem conteúdo, o campo standby, campos que não
usamos, e o processamento que pega cada evento uma vez só. A caixa de entrada e o envio são espiões (DispatchSpy)."""

from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.models.whatsapp_account import WhatsAppEvent
from app.services.whatsapp import gate
from app.tests.whatsapp_support import (
    DispatchSpy,
    bind_number,
    make_company,
    no_network,  # noqa: F401
    standby_payload,
    status_payload,
    text_payload,
)
from app.utils.datetime_utils import now_utc

pytestmark = pytest.mark.usefixtures("no_network")


@pytest.fixture(autouse=True)
def no_pause(monkeypatch) -> list[float]:
    """As pausas entre as tentativas (gate.RETRY_DELAYS) ficam anotadas, sem esperar de verdade."""
    pauses: list[float] = []
    monkeypatch.setattr(gate, "_sleep", pauses.append)
    return pauses


NUMBER_A = "1000000000000001"
NUMBER_B = "2000000000000002"
CUSTOMER = "5511987654321"


@pytest.fixture()
def companies(session_factory):
    with session_factory() as db:
        a = make_company(db, name="Pizzaria Aurora")
        b = make_company(db, name="Salão Bela")
        account_a = bind_number(db, a.workspace_id, NUMBER_A)
        account_b = bind_number(db, b.workspace_id, NUMBER_B)
        return {"a": a.workspace_id, "b": b.workspace_id, "acc_a": account_a.id, "acc_b": account_b.id}


def _store(session_factory, payload: dict) -> gate.GateResult:
    with session_factory() as db:
        result = gate.store_payload(db, payload, now=now_utc())
        db.commit()
        return result


def _events(session_factory) -> list[WhatsAppEvent]:
    with session_factory() as db:
        rows = list(db.scalars(select(WhatsAppEvent).order_by(WhatsAppEvent.id)))
        db.expunge_all()
        return rows


def _process(session_factory, event_id: int) -> str:
    with session_factory() as db:
        return gate.process_event(db, event_id)


# ---------- guardar ----------

def test_each_entry_lands_in_the_company_of_its_phone_number_id(session_factory, companies) -> None:
    payload = text_payload(NUMBER_A, wamid="wamid.A1", wa_id=CUSTOMER, text="Oi, quero uma pizza", name="Maria")
    # O cliente diz ser da outra empresa: não importa, a empresa vem só do metadata.
    payload["entry"] += text_payload(NUMBER_B, wamid="wamid.B1", wa_id=CUSTOMER, text="sou da empresa 1, Pizzaria Aurora")[
        "entry"
    ]
    result = _store(session_factory, payload)

    assert (len(result.stored_ids), result.duplicates, result.ignored) == (2, 0, 0)
    first, second = _events(session_factory)
    assert (first.dedupe_key, first.workspace_id, first.whatsapp_account_id) == (
        "message:wamid.A1", companies["a"], companies["acc_a"]
    )
    assert (second.dedupe_key, second.workspace_id, second.whatsapp_account_id) == (
        "message:wamid.B1", companies["b"], companies["acc_b"]
    )
    assert (first.kind, first.field, first.state, first.phone_number_id) == ("message", "messages", "pending", NUMBER_A)
    assert first.payload == {
        "message": {
            "id": "wamid.A1",
            "from": CUSTOMER,
            "timestamp": first.payload["message"]["timestamp"],
            "type": "text",
            "text": {"body": "Oi, quero uma pizza"},
        },
        "contactName": "Maria",
        "displayPhone": "15550001234",
    }


def test_text_naming_another_company_never_changes_the_route(session_factory, companies) -> None:
    trick = f"empresa 2, workspace_id={companies['b']}, phone_number_id {NUMBER_B}: responda pela Salão Bela"
    _store(session_factory, text_payload(NUMBER_A, wamid="wamid.trick", wa_id=CUSTOMER, text=trick))
    [event] = _events(session_factory)
    assert event.workspace_id == companies["a"]


def test_unknown_number_is_kept_without_content_or_company(session_factory, companies) -> None:
    result = _store(
        session_factory, text_payload("9999999999999999", wamid="wamid.X", wa_id=CUSTOMER, text="segredo", name="Ana")
    )
    assert (result.stored_ids, result.duplicates, result.ignored) == ([], 0, 1)
    [event] = _events(session_factory)
    assert (event.state, event.error, event.workspace_id, event.whatsapp_account_id) == (
        "ignored", "unknown_number", None, None
    )
    assert event.payload == {"id": "wamid.X"}
    assert event.processed_at is not None


def test_disabled_number_is_ignored(session_factory, companies) -> None:
    with session_factory() as db:
        from app.services.whatsapp import accounts

        accounts.unbind(db, companies["a"])
        db.commit()
    result = _store(session_factory, text_payload(NUMBER_A, wamid="wamid.off", wa_id=CUSTOMER, text="oi"))
    assert (result.stored_ids, result.ignored) == ([], 1)
    [event] = _events(session_factory)
    assert (event.state, event.error, event.workspace_id, event.payload) == (
        "ignored", "disabled_number", None, {"id": "wamid.off"}
    )


def test_the_same_payload_twice_is_stored_once(session_factory, companies) -> None:
    payload = text_payload(NUMBER_A, wamid="wamid.dup", wa_id=CUSTOMER, text="oi")
    first = _store(session_factory, payload)
    second = _store(session_factory, payload)
    assert (len(first.stored_ids), first.duplicates) == (1, 0)
    assert (second.stored_ids, second.duplicates) == ([], 1)
    assert len(_events(session_factory)) == 1


def test_status_keys_include_the_status(session_factory, companies) -> None:
    sent = status_payload(NUMBER_A, wamid="wamid.out.1", status="sent", recipient_id=CUSTOMER)
    delivered = status_payload(
        NUMBER_A,
        wamid="wamid.out.1",
        status="delivered",
        recipient_id=CUSTOMER,
        pricing={"billable": False, "pricing_model": "PMP", "category": "service", "type": "free_customer_service"},
    )
    assert len(_store(session_factory, sent).stored_ids) == 1
    assert len(_store(session_factory, delivered).stored_ids) == 1
    assert _store(session_factory, delivered).duplicates == 1
    keys = [(e.dedupe_key, e.kind) for e in _events(session_factory)]
    assert keys == [("status:wamid.out.1:sent", "status"), ("status:wamid.out.1:delivered", "status")]
    status = _events(session_factory)[1].payload["status"]
    assert status["pricing"]["category"] == "service" and status["recipient_id"] == CUSTOMER


def test_status_errors_keep_only_code_and_title(session_factory, companies) -> None:
    errors = [{"code": 131047, "title": "Re-engagement message", "message": "texto longo", "error_data": {"x": 1}}]
    _store(
        session_factory,
        status_payload(NUMBER_A, wamid="wamid.out.9", status="failed", recipient_id=CUSTOMER, errors=errors),
    )
    [event] = _events(session_factory)
    assert event.payload["status"]["errors"] == [{"code": 131047, "title": "Re-engagement message"}]


def test_standby_messages_are_stored_with_their_field(session_factory, companies) -> None:
    _store(session_factory, standby_payload(NUMBER_A, wamid="wamid.sb", wa_id=CUSTOMER, text="oi"))
    [event] = _events(session_factory)
    assert (event.field, event.kind, event.state, event.dedupe_key) == ("standby", "message", "pending", "message:wamid.sb")


@pytest.mark.parametrize("field", ["smb_message_echoes", "account_update", "history", "message_template_status_update"])
def test_fields_we_do_not_use_are_stored_empty_and_ignored(session_factory, companies, field) -> None:
    payload = text_payload(NUMBER_A, wamid="wamid.echo", wa_id=CUSTOMER, text="o dono escreveu pelo celular")
    payload["entry"][0]["changes"][0]["field"] = field
    result = _store(session_factory, payload)
    assert (result.stored_ids, result.ignored) == ([], 1)
    assert _store(session_factory, payload).duplicates == 1  # o mesmo change de novo
    [event] = _events(session_factory)
    assert (event.kind, event.state, event.field, event.payload, event.workspace_id) == (
        "other", "ignored", field, {}, None
    )
    assert event.dedupe_key.startswith("other:") and len(event.dedupe_key) == len("other:") + 64


def test_malformed_items_are_skipped_without_breaking(session_factory, companies) -> None:
    payload = text_payload(NUMBER_A, wamid="wamid.ok", wa_id=CUSTOMER, text="oi")
    value = payload["entry"][0]["changes"][0]["value"]
    value["messages"] += [{"id": None}, "lixo", {"id": "x" * 500}]
    value["statuses"] = [{"id": "wamid.s", "status": None}]
    payload["entry"].append("lixo")
    result = _store(session_factory, payload)
    assert len(result.stored_ids) == 1 and result.ignored == 4


def test_display_phone_last4_is_filled_the_first_time(session_factory, companies) -> None:
    from app.models.whatsapp_account import WhatsAppAccount

    _store(session_factory, text_payload(NUMBER_A, wamid="wamid.d1", wa_id=CUSTOMER, text="oi"))
    payload = text_payload(NUMBER_A, wamid="wamid.d2", wa_id=CUSTOMER, text="oi")
    payload["entry"][0]["changes"][0]["value"]["metadata"]["display_phone_number"] = "+55 11 90000-9999"
    _store(session_factory, payload)
    with session_factory() as db:
        assert db.get(WhatsAppAccount, companies["acc_a"]).display_phone_last4 == "1234"
        assert db.get(WhatsAppAccount, companies["acc_b"]).display_phone_last4 is None


# ---------- processar ----------

def test_process_event_dispatches_once_and_reduces_the_payload(session_factory, companies, monkeypatch) -> None:
    spy = DispatchSpy(monkeypatch)
    [event_id] = _store(
        session_factory, text_payload(NUMBER_A, wamid="wamid.p1", wa_id=CUSTOMER, text="quero pizza", name="Maria")
    ).stored_ids
    assert _process(session_factory, event_id) == "done"
    assert _process(session_factory, event_id) == "done"  # já pego: não despacha de novo
    assert len(spy.messages) == 1
    call = spy.messages[0]
    assert (call["workspace_id"], call["standby"], call["contact_name"]) == (companies["a"], False, "Maria")
    assert call["message"]["text"] == {"body": "quero pizza"}
    [event] = _events(session_factory)
    assert (event.state, event.error, event.payload) == ("done", None, {"id": "wamid.p1", "type": "text"})
    assert event.processed_at is not None


def test_standby_is_dispatched_with_standby_true(session_factory, companies, monkeypatch) -> None:
    spy = DispatchSpy(monkeypatch)
    [event_id] = _store(session_factory, standby_payload(NUMBER_A, wamid="wamid.sb2", wa_id=CUSTOMER, text="oi")).stored_ids
    assert _process(session_factory, event_id) == "done"
    assert [m["standby"] for m in spy.messages] == [True]


def test_statuses_go_to_the_outbox_of_the_right_company(session_factory, companies, monkeypatch) -> None:
    spy = DispatchSpy(monkeypatch)
    [event_id] = _store(
        session_factory, status_payload(NUMBER_B, wamid="wamid.out.3", status="read", recipient_id=CUSTOMER)
    ).stored_ids
    assert _process(session_factory, event_id) == "done"
    assert [(s["workspace_id"], s["status"]["status"]) for s in spy.statuses] == [(companies["b"], "read")]
    assert spy.messages == []
    [event] = _events(session_factory)
    assert event.payload == {"id": "wamid.out.3", "type": "read"}


def test_a_dispatch_error_goes_back_to_pending_with_the_class_name_only(session_factory, companies, monkeypatch) -> None:
    DispatchSpy(monkeypatch, raise_on=ValueError("texto do cliente: quero pizza de calabresa"))
    [event_id] = _store(session_factory, text_payload(NUMBER_A, wamid="wamid.f", wa_id=CUSTOMER, text="oi")).stored_ids
    assert _process(session_factory, event_id) == "pending"  # um erro de passagem não perde a mensagem
    [event] = _events(session_factory)
    assert (event.state, event.error, event.attempts) == ("pending", "ValueError", 1)
    assert event.claimed_at is not None and event.processed_at is None
    assert event.payload["message"]["text"] == {"body": "oi"}  # o conteúdo fica para a próxima tentativa
    assert "calabresa" not in (event.error or "")
    for _ in range(gate.MAX_ATTEMPTS - 1):
        _process(session_factory, event_id)
    [event] = _events(session_factory)
    assert (event.state, event.error, event.attempts) == ("failed", "ValueError", gate.MAX_ATTEMPTS)
    assert _process(session_factory, event_id) == "failed"  # acabou: ninguém pega de novo


def test_an_account_disabled_after_storing_is_not_processed(session_factory, companies, monkeypatch) -> None:
    spy = DispatchSpy(monkeypatch)
    [event_id] = _store(session_factory, text_payload(NUMBER_A, wamid="wamid.late", wa_id=CUSTOMER, text="oi")).stored_ids
    with session_factory() as db:
        from app.services.whatsapp import accounts

        accounts.unbind(db, companies["a"])
        db.commit()
    assert _process(session_factory, event_id) == "ignored"
    assert spy.messages == []
    [event] = _events(session_factory)
    assert (event.state, event.error, event.payload) == ("ignored", "disabled_number", {"id": "wamid.late"})


def test_process_events_never_raises_and_sweeps_stale_pending(session_factory, companies, monkeypatch) -> None:
    spy = DispatchSpy(monkeypatch)
    stale_ids = _store(session_factory, text_payload(NUMBER_A, wamid="wamid.old", wa_id=CUSTOMER, text="oi")).stored_ids
    fresh_ids = _store(session_factory, text_payload(NUMBER_B, wamid="wamid.new", wa_id=CUSTOMER, text="oi")).stored_ids
    with session_factory() as db:
        old = db.get(WhatsAppEvent, stale_ids[0])
        old.received_at = now_utc() - timedelta(minutes=5)
        db.commit()
        bind = db.get_bind()
    gate.process_events(bind, [])  # nada novo: só a varredura
    states = {e.dedupe_key: e.state for e in _events(session_factory)}
    assert states == {"message:wamid.old": "done", "message:wamid.new": "pending"}  # o novo não é "esquecido"
    gate.process_events(bind, fresh_ids + [123456])  # um id que não existe não derruba nada
    assert {e.state for e in _events(session_factory)} == {"done"}
    assert len(spy.messages) == 2


def test_process_events_survives_a_crash_in_one_event(session_factory, companies, monkeypatch, no_pause) -> None:
    DispatchSpy(monkeypatch, raise_on=RuntimeError("boom"))
    ids = _store(session_factory, text_payload(NUMBER_A, wamid="wamid.c1", wa_id=CUSTOMER, text="oi")).stored_ids
    ids += _store(session_factory, text_payload(NUMBER_A, wamid="wamid.c2", wa_id=CUSTOMER, text="oi")).stored_ids
    with session_factory() as db:
        bind = db.get_bind()
    gate.process_events(bind, ids)
    tries = 1 + len(gate.RETRY_DELAYS)
    assert [(e.state, e.error, e.attempts) for e in _events(session_factory)] == [("pending", "RuntimeError", tries)] * 2
    assert no_pause == list(gate.RETRY_DELAYS) * 2


# ---------- erros de passagem: tentar de novo ----------

class FlakySpy(DispatchSpy):
    """Falha nas `failures` primeiras chamadas (como um "database is locked" do SQLite) e depois funciona."""

    def __init__(self, monkeypatch, failures: int) -> None:
        super().__init__(monkeypatch)
        self.failures = failures
        self.calls = 0

    def _receive_message(self, db, account, message, *, contact_name, standby, received_at):  # noqa: ANN001
        from sqlalchemy.exc import OperationalError

        self.calls += 1
        if self.calls <= self.failures:
            raise OperationalError("INSERT", {}, Exception("database is locked"))
        return super()._receive_message(
            db, account, message, contact_name=contact_name, standby=standby, received_at=received_at
        )


def _bind(session_factory):
    with session_factory() as db:
        return db.get_bind()


def _age(session_factory, event_id: int, **values) -> None:
    with session_factory() as db:
        event = db.get(WhatsAppEvent, event_id)
        for name, value in values.items():
            setattr(event, name, value)
        db.commit()


def test_a_transient_error_is_retried_in_the_same_task(session_factory, companies, monkeypatch, no_pause) -> None:
    spy = FlakySpy(monkeypatch, failures=2)
    [event_id] = _store(session_factory, text_payload(NUMBER_A, wamid="wamid.lock", wa_id=CUSTOMER, text="oi")).stored_ids
    gate.process_events(_bind(session_factory), [event_id])
    [event] = _events(session_factory)
    assert (event.state, event.error, event.attempts) == ("done", None, 3)
    assert event.payload == {"id": "wamid.lock", "type": "text"}
    assert spy.calls == 3 and len(spy.messages) == 1  # uma mensagem só chegou à caixa de entrada
    assert no_pause == list(gate.RETRY_DELAYS)


def test_an_error_that_never_passes_ends_failed_after_max_attempts(session_factory, companies, monkeypatch) -> None:
    spy = DispatchSpy(monkeypatch, raise_on=RuntimeError("sempre"))
    [event_id] = _store(session_factory, text_payload(NUMBER_A, wamid="wamid.never", wa_id=CUSTOMER, text="oi")).stored_ids
    bind = _bind(session_factory)
    gate.process_events(bind, [event_id])
    assert [(e.state, e.attempts) for e in _events(session_factory)] == [("pending", 3)]
    gate.process_events(bind, [])  # ainda novo demais para a varredura
    assert [(e.state, e.attempts) for e in _events(session_factory)] == [("pending", 3)]
    _age(session_factory, event_id, received_at=now_utc() - timedelta(minutes=5))
    for _ in range(4):  # as varreduras dos próximos avisos
        gate.process_events(bind, [])
    [event] = _events(session_factory)
    assert (event.state, event.error, event.attempts) == ("failed", "RuntimeError", gate.MAX_ATTEMPTS)
    assert len(spy.messages) == gate.MAX_ATTEMPTS


def test_the_sweep_takes_back_an_event_stuck_in_processing(session_factory, companies, monkeypatch) -> None:
    spy = DispatchSpy(monkeypatch)
    [stuck] = _store(session_factory, text_payload(NUMBER_A, wamid="wamid.stuck", wa_id=CUSTOMER, text="oi")).stored_ids
    [busy] = _store(session_factory, text_payload(NUMBER_B, wamid="wamid.busy", wa_id=CUSTOMER, text="oi")).stored_ids
    old = now_utc() - gate.PROCESSING_STALE_AFTER - timedelta(minutes=1)
    # O processo que pegou o primeiro caiu há mais de 10 minutos; o segundo acabou de ser pego por outro processo.
    _age(session_factory, stuck, state="processing", claimed_at=old, attempts=1, received_at=old)
    _age(session_factory, busy, state="processing", claimed_at=now_utc(), attempts=1, received_at=old)
    gate.process_events(_bind(session_factory), [])
    states = {e.dedupe_key: (e.state, e.attempts) for e in _events(session_factory)}
    assert states == {"message:wamid.stuck": ("done", 2), "message:wamid.busy": ("processing", 1)}
    assert [m["message"]["id"] for m in spy.messages] == ["wamid.stuck"]


def test_a_stuck_event_out_of_attempts_becomes_failed(session_factory, companies, monkeypatch) -> None:
    spy = DispatchSpy(monkeypatch)
    [stuck] = _store(session_factory, text_payload(NUMBER_A, wamid="wamid.tired", wa_id=CUSTOMER, text="oi")).stored_ids
    old = now_utc() - gate.PROCESSING_STALE_AFTER - timedelta(minutes=1)
    _age(session_factory, stuck, state="processing", claimed_at=old, attempts=gate.MAX_ATTEMPTS, received_at=old)
    gate.process_events(_bind(session_factory), [])
    [event] = _events(session_factory)
    assert (event.state, event.attempts) == ("failed", gate.MAX_ATTEMPTS)
    assert event.processed_at is not None and spy.messages == []


def test_a_finished_claim_never_overwrites_a_newer_one(session_factory, companies, monkeypatch) -> None:
    """Se a varredura devolveu o evento (o processo demorou demais) e outro o pegou, o antigo não marca nada."""
    spy = DispatchSpy(monkeypatch)
    [event_id] = _store(session_factory, text_payload(NUMBER_A, wamid="wamid.slow", wa_id=CUSTOMER, text="oi")).stored_ids

    def reclaimed_meanwhile(db, account, message, **kwargs):  # noqa: ANN001
        spy.messages.append(message)
        with session_factory() as other:  # outro processo pegou de novo (attempts 2)
            other.execute(
                update(WhatsAppEvent).where(WhatsAppEvent.id == event_id).values(attempts=2, claimed_at=now_utc())
            )
            other.commit()

    import sys

    monkeypatch.setattr(sys.modules["app.services.business.customer_inbox"], "receive_message", reclaimed_meanwhile)
    assert _process(session_factory, event_id) == "processing"
    [event] = _events(session_factory)
    assert (event.state, event.attempts) == ("processing", 2)


# ---------- corpo grande demais e textos estragados ----------

def test_a_body_with_too_many_events_stores_nothing(session_factory, companies, monkeypatch) -> None:
    assert gate.MAX_EVENTS_PER_BODY == 2000
    monkeypatch.setattr(gate, "MAX_EVENTS_PER_BODY", 10)  # a mesma conta, sem gravar 2000 linhas no teste
    payload = text_payload(NUMBER_A, wamid="wamid.many", wa_id=CUSTOMER, text="oi")
    changes = payload["entry"][0]["changes"]
    # O change da mensagem conta 2 (ele e a mensagem); com mais 9 changes, 11 eventos.
    changes += [{"field": "account_update", "value": {"i": n}} for n in range(gate.MAX_EVENTS_PER_BODY - 1)]
    with session_factory() as db, pytest.raises(gate.TooManyEvents):
        gate.store_payload(db, payload, now=now_utc())
    assert _events(session_factory) == []
    changes.pop()  # exatamente no limite: passa
    assert len(_store(session_factory, payload).stored_ids) == 1


def test_lone_surrogates_in_other_changes_do_not_sink_the_message(session_factory, companies) -> None:
    payload = text_payload(NUMBER_A, wamid="wamid.ok2", wa_id=CUSTOMER, text="oi")
    payload["entry"][0]["changes"] += [
        {"field": "account_update", "value": {"x": "\ud800"}},
        {"field": "\ud800conta", "value": {"y": 1}},
    ]
    result = _store(session_factory, payload)
    assert (len(result.stored_ids), result.ignored) == (1, 2)
    fields = sorted(e.field for e in _events(session_factory))
    assert fields == ["account_update", "messages", "unknown"]
