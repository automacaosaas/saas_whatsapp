"""O roteiro de demonstração da Fase 1 (docs/MIRA_BRAIN_PLAN.md, 8.1), de ponta a ponta pela API, no modo demonstração
(sem a chave da Anthropic nem a do Deepgram) e com o relógio parado: o que o Luiz vê funcionando no fim da fase.

1. Cadastro com o link do site: a Mira guarda o link e pergunta o ramo ("Acertei?"); o dono confirma e aparecem os
   "Primeiros passos" do roteiro de restaurante, mais o que ela ainda não sabe.
2. Do painel aberto em Conexões: "o que falta para eu cobrar meus clientes todo dia 5?" vira o cartão calculado pelo
   código (Plano Pro pronto, Pagamentos e WhatsApp "em breve"), com "Quero quando ficar pronto".
3. "Contratei um freelancer hoje, me lembre de pagar ele sexta" vira o lembrete com recibo; na sexta às 9h ele é um
   aviso com "Feito" e "Adiar".
4. "Nosso horário de sábado agora é das 9h às 13h" fica no Cérebro com a origem (o chat) e, corrigido, o antigo fica no
   histórico.
5. O XML de uma NF-e é lido por código, guardado para o contador, sai no ZIP do mês e as parcelas viram contas a pagar.
6. Sem a chave do Deepgram, a voz fica desligada; com ela (transcritor falso), o áudio vira uma mensagem "por voz".
7. Planos e "Seu uso este mês" vêm do servidor.
8. A sugestão de resposta para o cliente diz que é a assistente virtual quando perguntam (e, com a IA, o Haiku vai
   primeiro e sobe para o Sonnet quando não tem certeza).

Nada aqui chama a Anthropic, o Deepgram, a Meta ou um provedor de pagamento: a IA e o transcritor são falsos.
"""

import csv
import io
import sys
import zipfile
from datetime import date, datetime, timedelta
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.models.account import Account
from app.models.agent_activity import AgentActivity
from app.models.business_brain import BrainFact
from app.models.owner_reminder import OwnerReminder
from app.services.voice import transcription
from app.services.voice.fake import FakeSpeechToText
from app.tests.business_support import ai_response, fake_ai
from app.tests.fiscal_support import SUPPLIER_NAME, nfe_key, nfe_xml
from app.tests.mira_phase1_support import UTC, sp
from app.utils import datetime_utils

EMAIL = "luiz@bellanapoli.com.br"
COMPANY = "Pizzaria Bella Napoli"


class Clock:
    """O relógio do app inteiro, parado: só anda quando o roteiro manda."""

    def __init__(self, start: datetime) -> None:
        self.now = start.astimezone(UTC)

    def __call__(self) -> datetime:
        return self.now

    def at(self, moment: datetime) -> None:
        self.now = moment.astimezone(UTC)


@pytest.fixture()
def clock(monkeypatch) -> Clock:
    """Segunda, 9 de novembro de 2026, 10h em São Paulo. Todo módulo do app que lê a hora por `now_utc` passa a ler
    este relógio (os padrões de coluna dos modelos continuam com a hora de verdade, o que não muda o roteiro)."""
    fixed = Clock(sp(2026, 11, 9, 10))
    original = datetime_utils.now_utc
    for name, module in list(sys.modules.items()):
        if (name == "app" or name.startswith("app.")) and getattr(module, "now_utc", None) is original:
            monkeypatch.setattr(module, "now_utc", fixed)
    return fixed


@pytest.fixture()
def files_root(tmp_path, monkeypatch):
    root = tmp_path / "files"
    monkeypatch.setattr(settings, "files_dir", str(root))
    return root


def ok(response, status: int = 200) -> dict:
    assert response.status_code == status, response.text
    return response.json()


def last(thread: dict) -> dict:
    return thread["messages"][-1]


def history(session_factory) -> list[str]:
    with session_factory() as db:
        return [row.summary for row in db.scalars(select(AgentActivity).order_by(AgentActivity.id))]


def workspace_id(session_factory) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == EMAIL))


def signup_with_site(client: TestClient) -> dict:
    """Passo 1 do cadastro: a conta e, logo depois (sem esperar), o link do site, como o painel faz."""
    me = ok(
        client.post(
            "/api/auth/signup", json={"name": "Luiz", "email": EMAIL, "password": "senha-segura", "company": COMPANY}
        ),
        201,
    )
    assert me["agentMode"] == "demo" and me["company"]["segment"] is None
    return me


# ---------- o roteiro inteiro ----------

def test_the_phase1_demo_script_end_to_end(client: TestClient, session_factory, clock: Clock, files_root, monkeypatch) -> None:
    monkeypatch.setattr(settings, "deepgram_api_key", "")
    step1_signup_reads_the_site_and_guesses_the_segment(client, session_factory)
    step2_what_is_missing_to_charge_customers_on_day_5(client)
    reminder_id = step3_the_freelancer_reminder_becomes_a_due_notice(client, session_factory, clock)
    step4_saturday_hours_are_noted_with_the_source_and_corrected_with_history(client, session_factory)
    step5_an_nfe_xml_is_read_saved_and_exported(client, session_factory)
    step6_voice_is_off_without_the_key_and_ready_with_it(client, monkeypatch)
    step7_plans_and_this_month_usage(client)
    step8_the_customer_reply_admits_it_is_a_virtual_assistant(client)
    # No fim do roteiro, o lembrete do freelancer ficou concluído e as duas parcelas da nota esperam o dia delas.
    open_reminders = ok(client.get("/api/reminders"))["reminders"]
    assert [r["kind"] for r in open_reminders] == ["payable", "payable"]
    done = ok(client.get("/api/reminders", params={"status": "done"}))["reminders"]
    assert [r["id"] for r in done] == [reminder_id]


def step1_signup_reads_the_site_and_guesses_the_segment(client: TestClient, session_factory) -> None:
    signup_with_site(client)
    site = ok(client.post("/api/brain/site", json={"url": "bellanapoli.com.br"}))
    # Sem a IA, a Mira não finge que leu: só guarda o link, e o palpite vem do nome da empresa.
    assert site["note"] == (
        "Guardei o link. A leitura completa do site é feita pela IA, que ainda não está ativada neste servidor."
    )
    assert site["segment"] == "restaurante_delivery"

    profile = ok(client.get("/api/company"))
    assert profile["segment"] is None
    assert profile["guess"] == {
        "segment": "restaurante_delivery",
        "label": "Restaurante e delivery",
        "basis": "name",
        "question": "Pelo nome da empresa, vocês são um restaurante ou delivery. Acertei?",
    }

    # "Sim, acertou": o ramo fica gravado e os Primeiros passos passam a ser os do roteiro de restaurante.
    chosen = ok(client.put("/api/company/segment", json={"segment": "restaurante_delivery", "source": "mira"}))
    assert (chosen["segment"], chosen["guess"]) == ("restaurante_delivery", None)
    steps = chosen["firstSteps"]
    assert (steps["segment"], steps["done"], steps["total"]) == ("restaurante_delivery", 1, 3)
    assert [(s["id"], s["done"], s["active"]) for s in steps["steps"]] == [
        ("menu", True, False),  # o link do cardápio (o site) já está guardado
        ("whatsapp", False, True),
        ("orders", False, False),
    ]
    assert steps["steps"][1]["action"]["type"] == "teach" and steps["steps"][1]["action"]["place"] == "contact.whatsapp"
    assert "Ramo confirmado: Restaurante e delivery" in history(session_factory)
    me = ok(client.get("/api/me"))
    assert (me["company"]["segment"], me["company"]["segmentLabel"]) == ("restaurante_delivery", "Restaurante e delivery")
    assert me["company"]["site"] == "https://bellanapoli.com.br/"

    # O que ela ainda não sabe, na ordem de perguntar (calculado pelo roteiro do ramo).
    gaps = ok(client.get("/api/brain/gaps"))
    assert gaps["segment"] == "restaurante_delivery" and gaps["percent"] < 100
    keys = [gap["key"] for gap in gaps["gaps"]]
    assert {"hours.week", "contact.whatsapp", "delivery.area", "payment.methods"} <= set(keys)
    hours = next(gap for gap in gaps["gaps"] if gap["key"] == "hours.week")
    assert hours["question"] == "Em que dias e horários vocês atendem, inclusive no fim de semana?"


def step2_what_is_missing_to_charge_customers_on_day_5(client: TestClient) -> None:
    assert ok(client.post("/api/account/plan", json={"plan": "pro"}))["plan"] == "pro"
    # O painel aberto em Conexões manda a tela junto da mensagem (contexto de tela inválido é 422, sem gravar nada).
    assert client.post("/api/threads", json={"text": "oi", "context": {"screen": "nada"}}).status_code == 422
    thread = ok(
        client.post(
            "/api/threads",
            json={"text": "o que falta para eu cobrar meus clientes todo dia 5?", "context": {"screen": "conexoes"}},
        ),
        201,
    )
    assert thread["messages"][0]["context"]["screen"] == "conexoes"
    [card] = last(thread)["actions"]
    assert (card["type"], card["level"], card["status"]) == ("show_requirements", "N0", "executed")
    items = {item["id"]: (item["status"], item["detail"]) for item in card["result"]["items"]}
    # "Plano Pro ✓ · Pagamentos: em breve · WhatsApp: em breve", calculado pelo código, nunca pelo modelo.
    assert items["plan:pro"] == ("ok", None)
    assert items["connector:payments"] == ("soon", "em breve")
    assert items["connector:whatsapp"] == ("soon", "em breve")
    assert card["result"]["ready"] is False
    # "Quero quando ficar pronto": fica anotado (uma vez), sem prometer aviso automático.
    interested = ok(client.post(f"/api/mira/actions/{card['id']}/interest"))["action"]
    assert interested["result"]["interested"] is True
    # A Mira nunca diz que enviou ou cobrou alguém.
    assert "cobrei" not in last(thread)["text"].lower() and "enviei" not in last(thread)["text"].lower()


def step3_the_freelancer_reminder_becomes_a_due_notice(client: TestClient, session_factory, clock: Clock) -> str:
    thread = ok(client.post("/api/threads", json={"text": "Contratei um freelancer hoje, me lembre de pagar ele sexta"}), 201)
    [action] = last(thread)["actions"]
    assert (action["type"], action["status"], action["canUndo"]) == ("create_reminder", "executed", True)
    assert action["receipt"] == "Lembrete marcado: pagar o freelancer · sex., 13 nov, 9h"
    reminder_id = action["result"]["reminderId"]
    [reminder] = ok(client.get("/api/reminders"))["reminders"]
    assert (reminder["id"], reminder["title"], reminder["status"]) == (reminder_id, "pagar o freelancer", "open")
    due_at = datetime.fromisoformat(reminder["dueAt"])
    assert due_at == sp(2026, 11, 13, 9)

    # Antes da hora, nada de aviso.
    assert not [n for n in ok(client.get("/api/notices"))["notices"] if n["kind"] == "reminder"]

    # Sexta, 9h15: o aviso aparece primeiro (o resumo fala dele), com o lembrete para os botões Feito e Adiar.
    clock.at(sp(2026, 11, 13, 9, 15))
    overview = ok(client.get("/api/notices"))
    first = overview["notices"][0]
    assert (first["kind"], first["severity"], first["title"]) == ("reminder", "warning", "pagar o freelancer")
    assert first["body"] == "Você me pediu para lembrar hoje às 9h."
    assert first["reminder"]["id"] == reminder_id
    assert "pagar o freelancer" in overview["brief"]

    # "Adiar" → "Em 1 hora (10h15)": o aviso sai e volta na hora nova, como um aviso novo.
    snoozed = ok(client.post(f"/api/reminders/{reminder_id}/snooze", json={"until": sp(2026, 11, 13, 10, 15).isoformat()}))
    assert datetime.fromisoformat(snoozed["reminder"]["remindAt"]) == sp(2026, 11, 13, 10, 15)
    assert not [n for n in ok(client.get("/api/notices"))["notices"] if n["kind"] == "reminder"]
    clock.at(sp(2026, 11, 13, 10, 16))
    [back] = [n for n in ok(client.get("/api/notices"))["notices"] if n["kind"] == "reminder"]
    assert back["body"] == "Era para hoje às 9h."

    # "Feito": manda a vez que a tela mostrou; repetir o toque não muda nada, e o aviso some.
    done = ok(client.post(f"/api/reminders/{reminder_id}/done", json={"dueAt": reminder["dueAt"]}))["reminder"]
    assert done["status"] == "done"
    assert ok(client.post(f"/api/reminders/{reminder_id}/done", json={"dueAt": reminder["dueAt"]}))["reminder"]["status"] == "done"
    assert not [n for n in ok(client.get("/api/notices"))["notices"] if n["kind"] == "reminder"]
    lines = history(session_factory)
    assert {"Lembrete criado", "Lembrete adiado", "Lembrete concluído"} <= set(lines)
    return reminder_id


def step4_saturday_hours_are_noted_with_the_source_and_corrected_with_history(client: TestClient, session_factory) -> None:
    thread = ok(client.post("/api/threads", json={"text": "Nosso horário de sábado agora é das 9h às 13h"}), 201)
    [note] = last(thread)["actions"]
    assert (note["type"], note["status"]) == ("remember_fact", "executed")
    assert note["receipt"] == "Anotei no Cérebro: Sábado, 9h às 13h"

    identity = {layer["id"]: layer for layer in ok(client.get("/api/brain"))["layers"]}["identity"]
    [fact] = [item for item in identity["items"] if item["text"] == "Sábado, 9h às 13h"]
    # A origem que o Cérebro mostra: "Você me contou no chat · Ver a conversa" (a resposta em que anotei).
    assert (fact["source"], fact["key"], fact["status"]) == ("owner", "hours.sat", "confirmed")
    assert fact["sourceRef"] == f"thread:{thread['id']}/message:{last(thread)['id']}"

    # Corrigir no Cérebro: a informação ganha um id novo e a antiga fica no histórico (encerrada, não apagada).
    corrected = ok(client.patch(f"/api/brain/facts/{fact['id']}", json={"text": "Sábado, 9h às 14h"}))["fact"]
    assert corrected["text"] == "Sábado, 9h às 14h" and corrected["id"] != fact["id"]
    identity = {layer["id"]: layer for layer in ok(client.get("/api/brain"))["layers"]}["identity"]
    assert "Sábado, 9h às 14h" in identity["facts"] and "Sábado, 9h às 13h" not in identity["facts"]
    with session_factory() as db:
        old = db.get(BrainFact, int(fact["id"]))
        assert (old.status, old.superseded_by_id) == ("superseded", int(corrected["id"]))
        assert old.valid_to is not None
    assert client.patch(f"/api/brain/facts/{fact['id']}", json={"text": "outra"}).status_code == 404


def _nfe() -> bytes:
    issued = date(2026, 11, 5)
    return nfe_xml(
        when=issued,
        installments=(("001", date(2026, 12, 5), 62_500), ("002", date(2027, 1, 5), 62_500)),
    )


def step5_an_nfe_xml_is_read_saved_and_exported(client: TestClient, session_factory) -> None:
    uploaded = ok(
        client.post(
            "/api/documents",
            content=_nfe(),
            headers={"Content-Type": "text/xml", "X-File-Name": quote("NF 123 Distribuidora.xml")},
        ),
        201,
    )
    # O XML é lido por código (sem IA): emitente, CNPJ, número, data, valor e categoria, nada para conferir.
    assert (uploaded["kind"], uploaded["readFrom"], uploaded["status"]) == ("nfe", "xml", "review")
    assert (uploaded["issuerName"], uploaded["issuerTaxId"]) == (SUPPLIER_NAME, "11222333000181")
    assert (uploaded["number"], uploaded["issuedOn"], uploaded["totalCents"]) == ("123", "2026-11-05", 125_000)
    assert uploaded["accessKey"] == nfe_key(when=date(2026, 11, 5)) and uploaded["category"] == "compras"
    assert uploaded["uncertain"] == []

    # "Guardar para o contador".
    saved = ok(client.patch(f"/api/documents/{uploaded['id']}", json={"confirm": True}))
    assert saved["status"] == "saved"
    # "Quer que eu te lembre das 2 parcelas?" → sim: duas contas a pagar, às 9h do dia de cada uma.
    assert saved["payables"]["status"] == "proposed" and len(saved["payables"]["items"]) == 2
    accepted = ok(client.post(f"/api/documents/{uploaded['id']}/payables", json={"decision": "accept"}))
    assert accepted["payables"]["status"] == "created" and len(accepted["payables"]["reminderIds"]) == 2
    with session_factory() as db:
        payables = db.scalars(select(OwnerReminder).where(OwnerReminder.kind == "payable").order_by(OwnerReminder.due_at)).all()
        assert [(p.amount_cents, p.payee) for p in payables] == [(62_500, SUPPLIER_NAME), (62_500, SUPPLIER_NAME)]
        assert [p.due_at.astimezone(UTC) for p in payables] == [
            sp(2026, 12, 5, 9).astimezone(UTC),
            sp(2027, 1, 5, 9).astimezone(UTC),
        ]

    # Cérebro › Financeiro › "Notas de novembro" → "Baixar para o contador" (ZIP com o arquivo, a planilha e o LEIA-ME).
    month = ok(client.get("/api/documents", params={"month": "2026-11"}))
    assert (month["label"], month["savedCount"], month["savedTotalCents"]) == ("novembro", 1, 125_000)
    package = client.get("/api/documents/export", params={"month": "2026-11"})
    assert package.status_code == 200 and package.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(package.content)) as archive:
        names = archive.namelist()
        assert "notas-2026-11.csv" in names and "LEIA-ME.txt" in names
        [xml_name] = [name for name in names if name.startswith("notas/") and name.endswith(".xml")]
        assert archive.read(xml_name) == _nfe()
        rows = list(csv.reader(io.StringIO(archive.read("notas-2026-11.csv").decode("utf-8-sig")), delimiter=";"))
    assert len(rows) == 2 and SUPPLIER_NAME in rows[1]
    assert "Nota guardada para o contador" in history(session_factory)


def step6_voice_is_off_without_the_key_and_ready_with_it(client: TestClient, monkeypatch) -> None:
    # Sem a chave do Deepgram, o microfone nem aparece, e a rota diz por quê.
    assert ok(client.get("/api/me"))["voice"]["enabled"] is False
    off = client.post("/api/voice/transcriptions", params={"seconds": "3"}, content=b"\x1aE\xdf\xa3", headers={"Content-Type": "audio/webm"})
    assert off.status_code == 503
    assert off.json()["detail"] == "A voz ainda não está ligada. Por enquanto, é só escrever pra mim."

    # Com a chave (o transcritor é falso: nada vai ao Deepgram), o áudio vira texto e a mensagem sai "por voz".
    fake = FakeSpeechToText("Anota que aceitamos Pix e cartão", duration_seconds=3.1, confidence=0.95)
    monkeypatch.setattr(settings, "deepgram_api_key", "dg-chave-de-teste")
    monkeypatch.setattr(transcription, "make_provider", lambda: fake)
    assert ok(client.get("/api/me"))["voice"]["enabled"] is True
    heard = ok(
        client.post(
            "/api/voice/transcriptions",
            params={"seconds": "3.2"},
            content=b"\x1aE\xdf\xa3 webm de mentira",
            headers={"Content-Type": "audio/webm;codecs=opus"},
        )
    )
    assert (heard["text"], heard["confident"]) == ("Anota que aceitamos Pix e cartão", True)
    thread = ok(client.post("/api/threads", json={"text": heard["text"], "via": "voice"}), 201)
    assert thread["messages"][0]["via"] == "voice" and last(thread)["via"] == "text"
    [note] = last(thread)["actions"]
    assert note["receipt"] == "Anotei no Cérebro: Aceitamos Pix e cartão"


def step7_plans_and_this_month_usage(client: TestClient) -> None:
    catalog = ok(client.get("/api/plans"))
    plans = {plan["id"]: plan for plan in catalog["plans"]}
    assert [plans[p]["monthlyCents"] for p in ("free", "pro", "studio")] == [0, 9700, 19700]
    # O limite do mês é a lua (por uso); os pedidos viraram um trilho de uso justo, escondido da tela.
    assert [plans[p]["limits"]["owner_requests"] for p in ("free", "pro", "studio")] == [400, 3_000, 5_000]
    assert [plans[p]["usageVsPrevious"] for p in ("free", "pro", "studio")] == [None, None, 1.75]
    assert catalog["subscriptionOpen"] is False and catalog["annualMonthsFree"] == 2

    usage = ok(client.get("/api/usage"))
    assert usage["plan"] == "pro" and usage["demo"] is True
    assert usage["meters"] == ["carousels"]
    assert usage["meter"]["plan"] == "pro" and usage["meter"]["demo"] is True
    items = {item["metric"]: item for item in usage["items"]}
    # No modo demonstração nada conta na franquia; atendimentos só contam com o WhatsApp de verdade.
    assert items["owner_requests"]["used"] == 0 and items["owner_requests"]["limit"] == 3_000
    assert items["customer_replies"]["state"] == "soon"


def step8_the_customer_reply_admits_it_is_a_virtual_assistant(client: TestClient) -> None:
    reply = ok(
        client.post(
            "/api/assist/reply",
            json={"customerName": "Ana", "messages": [{"from": "customer", "text": "Oi! Você é um robô ou uma pessoa?"}]},
        )
    )["reply"]
    assert reply == (
        f"Sou a assistente virtual da {COMPANY}, uma inteligência artificial. "
        "Se preferir falar com alguém da equipe, é só me dizer que eu chamo 🙂"
    )
    # Pergunta comum segue a regra de sempre: o preço não está no Cérebro, então confirma com a equipe em vez de
    # inventar (antes: "Te passo os valores agora mesmo!", uma promessa que o modo demonstração não cumpria).
    price = ok(
        client.post("/api/assist/reply", json={"customerName": "Ana", "messages": [{"from": "customer", "text": "Qual o valor da pizza grande?"}]})
    )["reply"]
    assert price == "Vou confirmar o valor com a equipe e já te falo 🙂"


# ---------- o passo 8 com a IA (cliente falso) ----------

def test_step8_with_ai_haiku_first_then_sonnet_and_the_prompt_discloses_the_ai(
    client: TestClient, session_factory, monkeypatch
) -> None:
    ok(client.post("/api/auth/signup", json={"name": "Luiz", "email": EMAIL, "password": "senha-segura", "company": COMPANY}), 201)
    ok(client.post("/api/account/plan", json={"plan": "pro"}))
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    messages = fake_ai(
        monkeypatch,
        ai_response({"reply": "Sou a assistente virtual.", "confident": False}),
        ai_response({"reply": "Sou a assistente virtual da pizzaria, uma IA. Quer que eu chame alguém da equipe?", "confident": True}),
    )
    reply = ok(
        client.post("/api/assist/reply", json={"customerName": "Ana", "messages": [{"from": "customer", "text": "Você é um robô?"}]})
    )["reply"]
    assert reply == "Sou a assistente virtual da pizzaria, uma IA. Quer que eu chame alguém da equipe?"
    assert [call["model"] for call in messages.calls] == ["claude-haiku-5-5", "claude-sonnet-5-5"]
    fixed = messages.calls[0]["system"][0]["text"]
    assert "assistente virtual (uma IA)" in fixed and "Nunca diga nem dê a entender que é uma pessoa" in fixed


# ---------- o passo 1 com a IA (cliente falso): "Pelo seu site…" ----------

def test_step1_with_ai_the_site_read_gives_the_segment_question_from_the_site(
    client: TestClient, monkeypatch
) -> None:
    signup_with_site(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    fake_ai(
        monkeypatch,
        ai_response(
            {
                "readable": True,
                "summary": "Pizzaria com delivery.",
                "identity": ["Pizzaria com delivery no centro", "Cardápio: pizzas de 8 fatias"],
                "channels": [],
                "finance": [],
                "segment": "restaurante_delivery",
            }
        ),
    )
    site = ok(client.post("/api/brain/site", json={"url": "bellanapoli.com.br"}))
    assert site["segment"] == "restaurante_delivery"
    assert site["note"] == "Li o site e guardei 2 informações novas no Cérebro."
    guess = ok(client.get("/api/company"))["guess"]
    assert (guess["basis"], guess["question"]) == ("site", "Pelo seu site, vocês são um restaurante ou delivery. Acertei?")


def test_the_clock_fixture_reaches_every_module_that_reads_the_time(clock: Clock) -> None:
    from app.services.business import quota, reminders, watch

    assert reminders.now_utc() == sp(2026, 11, 9, 10).astimezone(UTC)
    clock.at(sp(2026, 11, 13, 9, 15))
    assert watch.now_utc() == quota.now_utc() == sp(2026, 11, 13, 9, 15).astimezone(UTC)
    assert quota.period_for(watch.now_utc()) == "2026-11"
    assert clock.now - sp(2026, 11, 9, 10).astimezone(UTC) == timedelta(days=3, hours=23, minutes=15)
