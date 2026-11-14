"""O medidor do WhatsApp (H1.08): contadores por dia de São Paulo e "clientes atendidos no mês"."""

import importlib.util
import itertools
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app.models.customer_conversation import CustomerConversation, CustomerMessage
from app.models.message_usage import MessageUsageDaily
from app.models.whatsapp_account import WhatsAppAccount
from app.services.whatsapp import meter
from app.tests.mira_phase1_support import make_company

SP = ZoneInfo("America/Sao_Paulo")
_ids = itertools.count(1)


def _company(db, name: str, *, mode: str = "test", phone_number_id: str | None = None):
    owner = make_company(db, email=f"{name.lower()}@example.com", plan="pro", name=name)
    account = WhatsAppAccount(
        workspace_id=owner.workspace_id, phone_number_id=phone_number_id or f"pn-{name}", mode=mode
    )
    db.add(account)
    db.flush()
    return owner.workspace_id, account


def _conversation(db, workspace_id: int, account: WhatsAppAccount, phone: str) -> CustomerConversation:
    conversation = CustomerConversation(workspace_id=workspace_id, whatsapp_account_id=account.id, customer_phone=phone)
    db.add(conversation)
    db.flush()
    return conversation


def _out(db, conversation, *, status="delivered", sender="luvela", route="api", when=None) -> CustomerMessage:
    row = CustomerMessage(
        workspace_id=conversation.workspace_id,
        conversation_id=conversation.id,
        direction="out",
        sender=sender,
        kind="text",
        route=route,
        text="Olá!",
        status=status,
        provider_message_id=f"wamid.meter.{next(_ids)}",
        created_at=when or datetime(2026, 11, 13, 12, tzinfo=SP),
    )
    db.add(row)
    db.flush()
    return row


def test_counters_follow_the_sao_paulo_day_and_month(session_factory):
    with session_factory() as db:
        workspace_id, _ = _company(db, "Padaria")
        late = datetime(2026, 11, 30, 23, 30, tzinfo=SP)  # 02:30 UTC do dia 1º/12, mas ainda 30/11 em São Paulo
        early = datetime(2026, 12, 1, 0, 30, tzinfo=SP)
        meter.record_received(db, workspace_id, "whatsapp", at=late)
        meter.record_received(db, workspace_id, "whatsapp", at=early)
        meter.record_sent(db, workspace_id, "whatsapp", simulated=False, at=late)
        db.commit()

        rows = db.scalars(select(MessageUsageDaily).order_by(MessageUsageDaily.day)).all()
        assert [(row.day, row.received_count, row.sent_count) for row in rows] == [
            (date(2026, 11, 30), 1, 1),
            (date(2026, 12, 1), 1, 0),
        ]
        assert meter.monthly_usage(db, workspace_id, month="2026-11")["received"] == 1
        assert meter.monthly_usage(db, workspace_id, month="2026-12")["received"] == 1


def test_counters_add_up_on_one_row_and_keep_names_apart(session_factory):
    with session_factory() as db:
        workspace_id, _ = _company(db, "Padaria")
        other_id, _ = _company(db, "Clinica")
        when = datetime(2026, 11, 13, 10, tzinfo=SP)
        meter.record_sent(db, workspace_id, "whatsapp", simulated=True, at=when)
        meter.record_sent(db, workspace_id, "whatsapp", simulated=False, template=True, at=when)
        meter.record_status(db, workspace_id, "whatsapp", delivered=1, read=1, billable=1, at=when)
        meter.record_status(db, workspace_id, "whatsapp", failed=1, free=1, at=when)
        meter.record_status(db, workspace_id, "whatsapp", at=when)  # nada a somar: nem cria linha nova
        meter.record_received(db, other_id, "whatsapp", at=when)
        db.commit()

        assert db.scalar(select(MessageUsageDaily.id).where(MessageUsageDaily.workspace_id == workspace_id)) is not None
        assert len(db.scalars(select(MessageUsageDaily)).all()) == 2
        assert meter.monthly_usage(db, workspace_id, month="2026-11") == {
            "received": 0, "sent": 1, "simulated": 1, "templates": 1, "delivered": 1, "read": 1, "failed": 1,
            "billable": 1, "free": 1,
        }
        assert meter.monthly_usage(db, other_id, month="2026-11")["received"] == 1
        assert meter.monthly_usage(db, workspace_id, month="2026-10")["sent"] == 0


def test_meter_refuses_bad_input(session_factory):
    with session_factory() as db:
        workspace_id, _ = _company(db, "Padaria")
        when = datetime(2026, 11, 13, 10, tzinfo=SP)
        with pytest.raises(ValueError):
            meter.record_received(db, workspace_id, "instagram", at=when)
        with pytest.raises(ValueError):
            meter.record_status(db, workspace_id, "whatsapp", delivered=-1, at=when)
        with pytest.raises(ValueError):
            meter.record_received(db, workspace_id, "whatsapp", at=datetime(2026, 11, 13, 10))
        with pytest.raises(ValueError):
            meter.monthly_usage(db, workspace_id, month="2026-13")


def test_same_phone_three_replies_counts_once(session_factory):
    with session_factory() as db:
        workspace_id, account = _company(db, "Padaria")
        conversation = _conversation(db, workspace_id, account, "5511999990001")
        for status in ("delivered", "read", "delivered"):
            _out(db, conversation, status=status)
        db.commit()
        assert meter.customers_served(db, workspace_id, month="2026-11", include_test=True) == 1


def test_only_delivered_luvela_api_messages_count(session_factory):
    with session_factory() as db:
        workspace_id, account = _company(db, "Padaria")
        simulated = _conversation(db, workspace_id, account, "5511999990001")
        _out(db, simulated, status="simulated")
        failed = _conversation(db, workspace_id, account, "5511999990002")
        _out(db, failed, status="failed")
        accepted = _conversation(db, workspace_id, account, "5511999990003")
        _out(db, accepted, status="accepted")
        sent = _conversation(db, workspace_id, account, "5511999990004")
        _out(db, sent, status="sent")
        owner = _conversation(db, workspace_id, account, "5511999990005")
        _out(db, owner, sender="owner", status="delivered")
        served = _conversation(db, workspace_id, account, "5511999990006")
        _out(db, served, status="read")
        db.add(
            CustomerMessage(
                workspace_id=workspace_id, conversation_id=owner.id, direction="in", sender="customer", kind="text",
                route="messages", status="received", created_at=datetime(2026, 11, 13, 12, tzinfo=SP),
            )
        )
        db.commit()
        assert meter.customers_served(db, workspace_id, month="2026-11", include_test=True) == 1


def test_test_number_counts_only_when_asked(session_factory):
    with session_factory() as db:
        test_id, test_account = _company(db, "Teste", mode="test")
        _out(db, _conversation(db, test_id, test_account, "5511999990001"))
        live_id, live_account = _company(db, "Loja", mode="live")
        _out(db, _conversation(db, live_id, live_account, "5511999990001"))
        db.commit()
        assert meter.customers_served(db, test_id, month="2026-11") == 0
        assert meter.customers_served(db, test_id, month="2026-11", include_test=True) == 1
        assert meter.customers_served(db, live_id, month="2026-11") == 1


def test_two_companies_are_counted_apart(session_factory):
    with session_factory() as db:
        first_id, first_account = _company(db, "Padaria", mode="live")
        second_id, second_account = _company(db, "Clinica", mode="live")
        for phone in ("5511999990001", "5511999990002"):
            _out(db, _conversation(db, first_id, first_account, phone))
        # O mesmo cliente nas duas empresas conta uma vez em cada uma.
        _out(db, _conversation(db, second_id, second_account, "5511999990001"))
        db.commit()
        assert meter.customers_served(db, first_id, month="2026-11") == 2
        assert meter.customers_served(db, second_id, month="2026-11") == 1


def test_month_boundary_is_sao_paulo_time(session_factory):
    with session_factory() as db:
        workspace_id, account = _company(db, "Padaria", mode="live")
        november = _conversation(db, workspace_id, account, "5511999990001")
        _out(db, november, when=datetime(2026, 11, 30, 23, 30, tzinfo=SP))
        december = _conversation(db, workspace_id, account, "5511999990002")
        _out(db, december, when=datetime(2026, 12, 1, 0, 30, tzinfo=SP))
        db.commit()
        assert meter.customers_served(db, workspace_id, month="2026-11") == 1
        assert meter.customers_served(db, workspace_id, month="2026-12") == 1
        assert meter.customers_served(db, workspace_id, month="2026-10") == 0
        # Sem mês: o mês de `now` em São Paulo (1º/12 às 01h UTC ainda é novembro lá).
        now = datetime(2026, 12, 1, 1, tzinfo=ZoneInfo("UTC"))
        assert meter.customers_served(db, workspace_id, now=now) == 1
        assert meter.customers_served(db, workspace_id, now=now + timedelta(hours=3)) == 1


def test_month_bounds_are_converted_to_utc():
    start, end = meter.month_bounds_utc("2026-12")
    assert start == datetime(2026, 12, 1, 3, tzinfo=ZoneInfo("UTC"))
    assert end == datetime(2027, 1, 1, 3, tzinfo=ZoneInfo("UTC"))


# ---------- o script de uso e o guia do Luiz ----------

ROOT = Path(__file__).resolve().parents[2]


def _load_usage_script():
    spec = importlib.util.spec_from_file_location("luvela_whatsapp_usage", ROOT / "scripts" / "whatsapp_usage.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_usage_script_prints_counters_without_phone_numbers(session_factory, capsys):
    with session_factory() as db:
        workspace_id, account = _company(db, "Padaria", phone_number_id="1234567890")
        conversation = _conversation(db, workspace_id, account, "5511987654321")
        _out(db, conversation, when=datetime(2026, 11, 13, 12, tzinfo=SP))
        when = datetime(2026, 11, 13, 12, tzinfo=SP)
        meter.record_received(db, workspace_id, "whatsapp", at=when)
        meter.record_sent(db, workspace_id, "whatsapp", simulated=False, at=when)
        meter.record_status(db, workspace_id, "whatsapp", delivered=1, free=1, at=when)
        db.commit()
    url = str(session_factory.kw["bind"].url)
    script = _load_usage_script()

    code = script.main(["--workspace-id", str(workspace_id), "--month", "2026-11", "--database-url", url, "--include-test"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Clientes atendidos no mês" in out and "Entregues" in out
    assert "5511987654321" not in out and "4321" not in out and "1234567890" not in out

    assert "(com o número de teste)" in out

    assert script.main(["--workspace-id", str(workspace_id), "--month", "2026-11", "--database-url", url]) == 0
    out = capsys.readouterr().out
    # Sem --include-test, só os clientes atendidos deixam o número de teste de fora; o cabeçalho não diz mais que isso.
    assert "(clientes atendidos sem o número de teste; as mensagens contam tudo)" in out
    assert "(sem o número de teste)" not in out

    assert script.main(["--workspace-id", str(workspace_id), "--month", "2026-11", "--database-url", url, "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["counters"]["received"] == 1 and report["counters"]["delivered"] == 1
    assert report["customersServed"] == 0  # sem --include-test, o número de teste não conta

    assert script.main(["--workspace-id", "999", "--database-url", url]) == 1
    with pytest.raises(SystemExit):
        script.main(["--workspace-id", str(workspace_id), "--month", "11-2026", "--database-url", url])


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _guide_quotes() -> list[tuple[str, str]]:
    """(de onde vem, a frase) de cada texto que o guia cita: o Luiz compara o que vê na tela com o guia, então cada
    frase tem de ser a do código, letra por letra ("cliente final NNNN" no lugar dos 4 dígitos)."""
    from types import SimpleNamespace

    from app.services.business import actions, customer_inbox, watch
    from app.services.whatsapp import accounts, outbox

    conversation = SimpleNamespace(customer_phone="5511900001234")
    test_number = SimpleNamespace(mode="test")
    sample = lambda text: text.replace("1234", "NNNN")  # noqa: E731
    return [
        ("actions.WHATSAPP_SEND_FAILED", actions.WHATSAPP_SEND_FAILED),
        ("actions.WHATSAPP_NOT_IN_TEST_LIST", actions.WHATSAPP_NOT_IN_TEST_LIST),
        ("outbox.SEND_UNCERTAIN", outbox.SEND_UNCERTAIN),
        ("outbox.NOT_CONFIGURED", outbox.NOT_CONFIGURED),
        ("outbox.MODE_CHANGED", outbox.MODE_CHANGED),
        ("outbox.NEEDS_INTRODUCTION", outbox.NEEDS_INTRODUCTION),
        ("watch.WHATSAPP_WAITING_UNSURE", watch.WHATSAPP_WAITING_UNSURE),
        ("Não deu + customer_inbox.NOT_DELIVERED", "Não deu: " + customer_inbox.NOT_DELIVERED.format(label="cliente final NNNN")),
        ("Não preparei + REASON_AUDIO_CAP", "Não preparei resposta: " + customer_inbox.REASON_AUDIO_CAP),
        ("recibo do número de teste", sample(outbox._receipt(conversation, test_number, simulated=False, template=False))),
        ("recibo simulado", sample(outbox._receipt(conversation, test_number, simulated=True, template=False))),
        ("watch.WHATSAPP_WAITING_TITLE", watch.WHATSAPP_WAITING_TITLE),
        ("accounts.DATABASE_BEHIND_MESSAGE", accounts.DATABASE_BEHIND_MESSAGE.split(". Rode")[0]),
    ]


def test_the_founder_guide_quotes_the_owner_sentences_as_the_code_writes_them():
    guide = _one_line((ROOT / "docs" / "WHATSAPP_TESTE.md").read_text(encoding="utf-8"))
    missing = [where for where, sentence in _guide_quotes() if _one_line(sentence) not in guide]
    assert missing == []
    # O recibo antigo prometia a entrega mais tarde: saiu do código e do guia.
    assert "A entrega aparece quando o WhatsApp confirmar" not in guide
    # As frases da tela e das linhas do terminal que o guia cita também existem como estão.
    card = (ROOT / "web" / "src" / "components" / "ActionCard.tsx").read_text(encoding="utf-8")
    for sentence in (
        "Modo simulado: ao enviar, nada sai de verdade.",
        "A janela de 24 horas fechou: responda pelo celular.",
        "Dá para responder por aqui até",
        "Não deu:",
        "Posso fazer isso?",
    ):
        assert sentence in guide and sentence in card, sentence
    sources = "".join(
        (ROOT / path).read_text(encoding="utf-8")
        for path in (
            "app/webhook_only.py", "app/api/whatsapp_webhook.py", "app/services/whatsapp/gate.py",
            "app/services/whatsapp/cloud_api.py",
        )
    )
    for line in (
        "started CLOSED: WHATSAPP_APP_SECRET is empty",
        "refused reason=app_secret_missing",
        "refused reason=invalid_signature",
        "whatsapp webhook received",
        "whatsapp event for an unknown number",
        "refused status=",
    ):
        assert line in guide and line in sources, line


def test_founder_guide_exists_and_names_the_switches():
    guide = (ROOT / "docs" / "WHATSAPP_TESTE.md").read_text(encoding="utf-8")
    for needed in ("/webhooks/whatsapp", "WHATSAPP_REAL_SEND_ENABLED", "WHATSAPP_APP_SECRET", "--include-test", "--list"):
        assert needed in guide
    # Nenhum segredo de verdade: nada parecido com um token da Meta (EAA...) nem um valor longo colado.
    assert not re.search(r"EAA[A-Za-z0-9]{20,}", guide)
    assert not re.search(r"[A-Za-z0-9_\-]{40,}", guide)
    assert not re.search(r"(TOKEN|SECRET)=\S", guide)
