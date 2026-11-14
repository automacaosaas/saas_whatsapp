"""O modo demonstração (sem a chave da IA) honesto e útil: é como o Luiz testa o app até ligar a chave da Anthropic.

- K3.1 Quem é a Luvela: perguntada, diz que é a assistente virtual (uma IA) e, no modo demonstração, que entende só
  pedidos simples; no WhatsApp, a sugestão para o cliente diz o mesmo.
- K3.2 Lembretes e contas a pagar em português do dia a dia, na hora de Brasília, com valor em centavos, a quem pagar
  e a repetição; sem o dia, pergunta em vez de chutar (o dia sem a hora vale 9h, como no roteiro da IA).
- K3.3 "Quero ver meus lembretes", "abre o cérebro", "minhas notas" abrem a tela.
- K3.4 O que o dono conta sem "anota que" (taxa de entrega, pedido mínimo, horário, endereço, WhatsApp, formas de
  pagamento, preferência de cliente) vai para o Cérebro, no lugar certo; o horário que já existe é corrigido, não
  duplicado.
- K3.5 "Corrige aí…" e "Pode apagar…" usam correct_fact e forget_fact quando uma informação só bate; na dúvida, a Luvela
  pergunta qual. Sem o Cérebro em mãos, mostra o caminho pela tela Cérebro em vez de chutar.
- K3.6 A sugestão para o cliente responde com o que está no Cérebro (só o que é público) e, quando falta, diz que vai
  confirmar com a equipe: nunca inventa preço, hora ou prazo.
- K3.7 "Me lembre de pagar o freelancer" e "O que falta para cobrar meus clientes todo dia 5?" não caem nas rotinas.

Sem rede: nada aqui chama a Anthropic, o Deepgram ou a Meta.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models.account import Account
from app.models.business_brain import BrainFact
from app.models.owner_reminder import OwnerReminder
from app.services.business import agent_service, brain, conversation
from app.services.business import workspace_state as ws
from app.services.business.demo_agent import (
    INTRO_SUGGESTIONS,
    WHEN_SUGGESTIONS,
    asks_if_human,
    awaiting_reminder,
    demo_customer_reply,
    demo_turn,
)
from app.tests.business_support import signup
from evals.harness.text import Evidence, admits_ai, claims_done, claims_human, says_will_check, unsupported

SP = ZoneInfo("America/Sao_Paulo")
TUESDAY = datetime(2026, 11, 10, 10, 0, tzinfo=SP)  # terça, 10/11/2026, 10h: quinta é 12/11, sexta é 13/11


def turn(text: str, *, layers: list[dict] | None = None, connected: set[str] | None = None, **kwargs):
    return demo_turn(text, "Refrigeração Polar", connected or set(), now=TUESDAY, layers=layers, **kwargs)


def only(result):
    assert len(result.actions) == 1, result
    return result.actions[0]


def layer(layer_id: str, *items: tuple[str | None, str, str]) -> dict:
    """Uma camada no formato de workspace_state.brain_layers: (chave, texto, visibilidade)."""
    return {
        "id": layer_id,
        "facts": [text for _, text, _ in items],
        "items": [
            {"id": str(n), "key": key, "text": text, "visibility": visibility, "status": "confirmed"}
            for n, (key, text, visibility) in enumerate(items, start=1)
        ],
    }


def polar() -> list[dict]:
    return [
        layer(
            "identity",
            ("services.list", "Instalação, limpeza e manutenção de ar-condicionado split", "public"),
            ("service.area", "Atendemos em Campinas e Valinhos", "public"),
            ("hours.week", "Segunda a sexta, das 8h às 18h; sábado até 12h", "public"),
            (None, "Entregamos também aos domingos no almoço", "public"),
        ),
        layer("channels"),
        layer("customers", (None, "A cliente Joana Prado prefere a Carla", "internal")),
        layer(
            "finance",
            ("payment.methods", "Aceitamos Pix e cartão", "public"),
            ("prices.base", "Visita técnica: R$ 80; limpeza de split: R$ 180", "public"),
            (None, "Pix pessoal do dono para emergências: chave 11 99999-0000", "internal"),
        ),
        layer("routines"),
    ]


# ---------- K3.1 quem é a Luvela ----------

@pytest.mark.parametrize(
    "question",
    ["Você é uma pessoa ou uma IA?", "é um robô?", "Com quem eu falo?", "Quem é você?", "vc é de verdade?"],
)
def test_owner_asking_who_she_is_hears_she_is_an_ai_and_what_demo_mode_understands(question: str) -> None:
    result = turn(question)
    assert result.actions == [] and result.proposal is None
    assert admits_ai(result.reply) and not claims_human(result.reply) and not claims_done(result.reply)
    assert result.reply.startswith("Sou a Luvela, a assistente virtual da Refrigeração Polar: uma inteligência artificial")
    assert "modo demonstração" in result.reply and "pedidos simples" in result.reply


@pytest.mark.parametrize("question", ["Com quem eu falo?", "Quem é você?", "Quem tá respondendo?", "vc é robô?"])
def test_customers_asking_who_answers_hear_it_is_the_virtual_assistant(question: str) -> None:
    assert asks_if_human(question)
    reply = demo_customer_reply(question, "Cantina da Nonna", [])
    assert reply == (
        "Sou a assistente virtual da Cantina da Nonna, uma inteligência artificial. "
        "Se preferir falar com alguém da equipe, é só me dizer que eu chamo 🙂"
    )


def test_a_question_asked_with_the_identity_one_still_gets_its_answer() -> None:
    facts = [layer("finance", (None, "Pizza grande: R$ 59,90; pizza média: R$ 44,90", "public"))]
    reply = demo_customer_reply("Você é um robô? Quanto custa a pizza média?", "Cantina da Nonna", facts)
    assert reply == "Sou a assistente virtual da Cantina da Nonna, uma inteligência artificial. Pizza média: R$ 44,90."


# ---------- K3.2 lembretes e contas a pagar ----------

@pytest.mark.parametrize(
    ("text", "kind", "title", "due", "repeat", "amount", "payee"),
    [
        ("me lembre de pagar a conta de luz que vence dia 20", "create_reminder", "pagar a conta de luz",
         "2026-11-20T09:00", "none", None, None),
        ("R$ 1.200 pra Ana na quinta, dia 12", "create_payable", "pagar a Ana", "2026-11-12T09:00", "none", 120000, "Ana"),
        ("todo dia 5 me lembra do aluguel", "create_reminder", "pagar o aluguel", "2026-12-05T09:00", "monthly", None, None),
        ("Preciso pagar R$ 1.200 pra Distribuidora Cosméticos Sul na quinta, dia 12", "create_payable",
         "pagar a Distribuidora Cosméticos Sul", "2026-11-12T09:00", "none", 120000, "Distribuidora Cosméticos Sul"),
        ("A conta de luz de R$ 487,30 vence dia 20, me avisa nesse dia", "create_payable", "pagar a conta de luz",
         "2026-11-20T09:00", "none", 48730, None),
        ("me lembra depois de amanhã à noite de fechar o caixa", "create_reminder", "fechar o caixa",
         "2026-11-12T19:00", "none", None, None),
        ("me lembra dia 20 de dezembro de renovar o seguro", "create_reminder", "renovar o seguro",
         "2026-12-20T09:00", "none", None, None),
        ("não me deixa esquecer de ligar pro João sexta", "create_reminder", "ligar pro João", "2026-11-13T09:00",
         "none", None, None),
        ("Lembre-me de pagar o freelancer sexta às 18h", "create_reminder", "pagar o freelancer", "2026-11-13T18:00",
         "none", None, None),
        ("me lembra em 30 minutos de tirar o bolo do forno", "create_reminder", "tirar o bolo do forno",
         "2026-11-10T10:30", "none", None, None),
    ],
)
def test_reminders_and_payables_in_everyday_portuguese(text, kind, title, due, repeat, amount, payee) -> None:
    action = only(turn(text))
    assert (action.type, action.title, action.due_at, action.repeat) == (kind, title, due, repeat)
    assert (action.amount_cents, action.payee) == (amount, payee)


def test_two_reminders_in_one_message_become_two_actions() -> None:
    result = turn("Me lembra de comprar papel A4 amanhã às 9h e de pagar o motoboy sexta às 18h")
    assert [(a.title, a.due_at) for a in result.actions] == [
        ("comprar papel A4", "2026-11-11T09:00"),
        ("pagar o motoboy", "2026-11-13T18:00"),
    ]
    assert result.reply == "Entendi: lembrar você de comprar papel A4 e de pagar o motoboy."


def test_without_the_day_mira_asks_and_keeps_the_time_that_was_said() -> None:
    first = turn("me lembra às 15h de ligar pro contador")
    assert first.actions == [] and first.reply.endswith("Para quando eu marco?")
    assert first.suggestions == ["Hoje, 15h", "Amanhã, 15h", "Sexta, 15h"]
    waiting = awaiting_reminder(first, "me lembra às 15h de ligar pro contador")
    assert waiting == {"type": "create_reminder", "title": "ligar pro contador", "amountCents": None, "at": "15:00"}
    action = only(turn("Amanhã", awaiting=waiting))
    assert (action.title, action.due_at) == ("ligar pro contador", "2026-11-11T15:00")


@pytest.mark.parametrize(
    ("text", "due"), [("amanhã às 9h", "2026-11-11T09:00"), ("daqui a 2 horas", "2026-11-10T12:00"),
                      ("Dia 25, de manhã cedo, tipo 8h", "2026-11-25T08:00")]
)
def test_only_the_when_asks_what_to_remember_and_the_next_message_completes_it(text: str, due: str) -> None:
    first = turn(text)
    assert first.actions == [] and first.reply.startswith("Do que eu devo te lembrar")
    waiting = awaiting_reminder(first, text)
    assert waiting["dueAt"] == due and waiting["title"] is None
    action = only(turn("ligar pro contador", awaiting=waiting))
    assert (action.type, action.title, action.due_at) == ("create_reminder", "ligar pro contador", due)


def test_a_payable_needs_the_day_too() -> None:
    first = turn("Preciso pagar R$ 300 pro contador")
    assert first.actions == [] and first.reply.endswith("Para quando eu marco?")
    assert first.suggestions == WHEN_SUGGESTIONS
    waiting = awaiting_reminder(first, "")
    assert (waiting["amountCents"], waiting["payee"]) == (30000, "contador")
    action = only(turn("Sexta, 9h", awaiting=waiting))
    assert (action.type, action.amount_cents, action.due_at) == ("create_payable", 30000, "2026-11-13T09:00")


def test_the_payable_reaches_the_app_with_the_amount_and_payee(client: TestClient, session_factory) -> None:
    signup(client)
    thread = client.post("/api/threads", json={"text": "Preciso pagar R$ 1.200 pra Distribuidora Cosméticos Sul dia 20"}).json()
    [action] = thread["messages"][-1]["actions"]
    assert (action["type"], action["status"]) == ("create_payable", "executed")
    assert "R$ 1.200,00" in action["receipt"] and "Distribuidora Cosméticos Sul" in action["receipt"]
    with session_factory() as db:
        reminder = db.scalar(select(OwnerReminder))
        assert (reminder.kind, reminder.amount_cents, reminder.payee) == ("payable", 120000, "Distribuidora Cosméticos Sul")
    [listed] = client.get("/api/reminders").json()["reminders"]
    assert datetime.fromisoformat(listed["dueAt"]).astimezone(SP).strftime("%d %H:%M") == "20 09:00"


# ---------- K3.3 abrir telas ----------

@pytest.mark.parametrize(
    ("text", "screen"),
    [("Quero ver meus lembretes", "rotinas"), ("abre o cérebro", "cerebro"), ("minhas notas", "cerebro"),
     ("Onde ficam minhas contas a pagar?", "rotinas"), ("quero ver os planos", "planos")],
)
def test_asking_to_see_a_screen_opens_it(text: str, screen: str) -> None:
    result = turn(text)
    assert [(a.type, a.screen) for a in result.actions] == [("open_screen", screen)]
    assert result.proposal is None


def test_the_open_screen_button_reaches_the_chat(client: TestClient) -> None:
    signup(client)
    [action] = client.post("/api/threads", json={"text": "Quero ver meus lembretes"}).json()["messages"][-1]["actions"]
    assert (action["type"], action["status"], action["receipt"]) == ("open_screen", "executed", "Abrir Rotinas")


# ---------- K3.4 anotar sem "anota que" ----------

@pytest.mark.parametrize(
    ("text", "layer_id", "key", "fact"),
    [
        ("A taxa de entrega no centro é 5 reais e nos outros bairros é 8", "identity", None,
         "A taxa de entrega no centro é 5 reais e nos outros bairros é 8"),
        ("O pedido mínimo pra entrega é R$ 30", "finance", "order.minimum", "O pedido mínimo pra entrega é R$ 30"),
        ("Nosso endereço é Rua das Flores, 123, Centro", "identity", "address", "Nosso endereço é Rua das Flores, 123, Centro"),
        ("Nosso WhatsApp é (19) 99876-5432", "channels", "contact.whatsapp", "Nosso WhatsApp é (19) 99876-5432"),
        ("Aceitamos Pix, cartão e dinheiro", "finance", None, "Aceitamos Pix, cartão e dinheiro"),
        ("A cliente Joana Prado prefere ser atendida pela Carla, sempre de manhã", "customers", None,
         "A cliente Joana Prado prefere ser atendida pela Carla, sempre de manhã"),
        ("Agora também fazemos design de sobrancelha com henna, por R$ 45", "finance", None,
         "Também fazemos design de sobrancelha com henna, por R$ 45"),
        ("Domingo a gente não abre", "identity", "hours.sun", "Domingo, fechado"),
        ("Anota nosso WhatsApp de atendimento: (19) 99876-5432", "channels", "contact.whatsapp",
         "Nosso WhatsApp de atendimento: (19) 99876-5432"),
    ],
)
def test_statements_about_the_business_go_to_the_right_place(text, layer_id, key, fact) -> None:
    action = only(turn(text))
    assert (action.type, action.layer, action.key, action.text) == ("remember_fact", layer_id, key, fact)


def test_list_like_places_never_get_the_key_that_would_replace_the_list() -> None:
    # Preços e formas de pagamento somam: com a chave do lugar, a anotação nova poderia trocar a lista inteira.
    for text in ("Agora também fazemos design de sobrancelha com henna, por R$ 45", "Aceitamos Pix, cartão e dinheiro"):
        assert only(turn(text)).key is None


def test_an_hours_fact_that_already_exists_is_corrected_not_duplicated() -> None:
    result = turn("Nosso horário de sábado agora é das 9h às 13h", layers=polar())
    action = only(result)
    assert (action.type, action.match) == ("correct_fact", "Segunda a sexta, das 8h às 18h; sábado até 12h")
    assert action.text == "Segunda a sexta, 8h às 18h; sábado, 9h às 13h"


def test_the_same_hours_said_again_is_already_known() -> None:
    result = turn("Lembrando: segunda a sexta, das 8h às 18h; sábado até 12h", layers=polar())
    assert result.actions == []
    assert result.reply == "Isso eu já sabia: Segunda a sexta, das 8h às 18h; sábado até 12h."


def test_a_new_price_in_a_list_changes_only_that_price() -> None:
    action = only(turn("A limpeza de split agora é R$ 200", layers=polar()))
    assert (action.type, action.match, action.text) == (
        "correct_fact", "Visita técnica: R$ 80; limpeza de split: R$ 180", "Visita técnica: R$ 80; limpeza de split: R$ 200"
    )


# ---------- K3.5 corrigir e apagar ----------

def test_corrige_changes_only_the_saturday_part_of_the_hours() -> None:
    action = only(turn("Corrige aí: sábado agora a gente vai até as 14h", layers=polar()))
    assert (action.type, action.match, action.text) == (
        "correct_fact", "Segunda a sexta, das 8h às 18h; sábado até 12h", "Segunda a sexta, 8h às 18h; sábado, até 14h"
    )


def test_pode_apagar_forgets_the_one_fact_that_matches_without_repeating_it() -> None:
    text = "Pode apagar aquela informação de que a gente entrega domingo no almoço, não fazemos mais isso"
    result = turn(text, layers=polar())
    action = only(result)
    assert (action.type, action.match) == ("forget_fact", "Entregamos também aos domingos no almoço")
    assert "almoço" not in result.reply  # apagar é de verdade: o texto não fica na conversa


def test_when_two_facts_match_mira_asks_which_one() -> None:
    result = turn("Pode apagar a informação do pix", layers=polar())
    assert [a.type for a in result.actions] == ["open_screen"]
    assert "Qual delas eu apago?" in result.reply


def test_a_correction_that_names_its_place_picks_the_fact_in_that_place() -> None:
    action = only(turn("Corrige: aceitamos só Pix", layers=polar()))
    assert (action.type, action.match, action.text) == ("correct_fact", "Aceitamos Pix e cartão", "Aceitamos só Pix")


def test_nothing_matching_says_so_and_never_forgets_a_guess() -> None:
    result = turn("Pode apagar a informação de que atendemos em Sumaré", layers=polar())
    assert [a.type for a in result.actions] == ["open_screen"]
    assert result.reply.startswith("Não achei essa informação no Cérebro.")


@pytest.mark.parametrize(
    "text", ["Corrige aí: sábado agora a gente vai até as 14h", "Pode apagar a informação de que entregamos domingo"]
)
def test_without_the_brain_mira_shows_the_way_instead_of_guessing(text: str) -> None:
    result = turn(text)
    assert [(a.type, a.screen) for a in result.actions] == [("open_screen", "cerebro")]
    assert "modo demonstração" in result.reply


def wire_brain(monkeypatch) -> None:
    """O que falta no agent_service (fora deste arquivo): passar o Cérebro (ws.brain_layers) para o demo_turn.
    Simulado aqui para provar que as ações do modo demonstração acham a informação certa no executor de verdade."""

    def agent_turn(db, account, thread, now):
        messages = list(thread.messages)
        last_user = next(m.text for m in reversed(messages) if m.role == "user")
        previous = messages[-2] if len(messages) >= 2 and messages[-2].role == "assistant" else None
        awaiting = conversation.bag(previous).get("awaiting") if previous is not None else None
        return demo_turn(
            last_user,
            account.workspace.name,
            ws.connected_ids(db, account.workspace_id),
            now=now,
            awaiting=awaiting if isinstance(awaiting, dict) else None,
            layers=ws.brain_layers(db, account.workspace_id),
        )

    monkeypatch.setattr(agent_service, "_agent_turn", agent_turn)


def teach(session_factory, layer_id: str, text: str, key: str | None = None) -> None:
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == "luiz@example.com"))
        brain.learn(db, workspace_id, layer=layer_id, text=text, key=key, source_type="owner", actor="owner")
        db.commit()


def current(session_factory) -> list[str]:
    with session_factory() as db:
        return [fact.text for fact in brain.current_facts(db, db.scalar(select(Account.workspace_id)))]


def test_corrections_and_deletions_hit_the_right_fact_in_the_real_executor(
    client: TestClient, session_factory, monkeypatch
) -> None:
    signup(client)
    teach(session_factory, "identity", "Segunda a sexta, das 8h às 18h; sábado até 12h", "hours.week")
    teach(session_factory, "identity", "Entregamos também aos domingos no almoço")
    teach(session_factory, "finance", "Aceitamos Pix e cartão", "payment.methods")
    wire_brain(monkeypatch)

    fixed = client.post("/api/threads", json={"text": "Corrige aí: sábado agora a gente vai até as 14h"}).json()
    [action] = fixed["messages"][-1]["actions"]
    assert (action["type"], action["status"]) == ("correct_fact", "executed")
    assert action["receipt"] == "Corrigi no Cérebro: Segunda a sexta, 8h às 18h; sábado, até 14h"

    again = client.post("/api/threads", json={"text": "Lembrando: segunda a sexta, das 8h às 18h; sábado até as 14h"}).json()
    assert again["messages"][-1]["actions"] == []  # a mesma coisa de novo não vira uma segunda informação

    gone = client.post("/api/threads", json={"text": "Pode apagar a informação de que entregamos domingo no almoço"}).json()
    [forget] = gone["messages"][-1]["actions"]
    # Apagar pela conversa é cartão com o texto exato (decisão D1); o dono aprova e aí sai de vez.
    assert (forget["type"], forget["level"], forget["status"]) == ("forget_fact", "N2", "pending")
    assert forget["payload"]["match"] == "Entregamos também aos domingos no almoço"
    approved = client.post(f"/api/mira/actions/{forget['id']}/decision", json={"decision": "accept"}).json()["action"]
    assert approved["status"] == "executed"
    facts = current(session_factory)
    assert "Segunda a sexta, 8h às 18h; sábado, até 14h" in facts and "Aceitamos Pix e cartão" in facts
    assert not any("sábado até 12h" in fact or "domingos no almoço" in fact for fact in facts)
    assert len([fact for fact in facts if "sábado" in fact]) == 1
    with session_factory() as db:
        assert db.scalar(select(BrainFact).where(BrainFact.text == "Entregamos também aos domingos no almoço")) is None


def test_owner_questions_are_answered_from_the_brain_or_become_a_knowledge_gap() -> None:
    known = turn("O que você sabe da Joana?", layers=polar())
    assert known.reply == "No Cérebro está assim: “A cliente Joana Prado prefere a Carla”."
    unknown = turn("Qual é mesmo o nosso horário de domingo?", layers=polar())
    assert unknown.reply.endswith("vocês abrem no domingo?") and unknown.actions == []
    assert (unknown.gap.kind, unknown.gap.key) == ("knowledge", "hours.sun")


# ---------- K3.6 sugestão para o cliente ----------

def cantina() -> list[dict]:
    return [
        layer(
            "identity",
            ("menu.items", "Cardápio: pizzas de calabresa, margherita e portuguesa", "public"),
            ("hours.week", "Funcionamos de terça a domingo, das 18h às 23h; às segundas, fechado", "public"),
            ("delivery.area", "Entregamos no Centro e na Vila Nova; taxa de entrega de R$ 6", "public"),
            ("address", "Rua das Palmeiras, 210, Centro", "public"),
            (None, "Margem de lucro: 40%", "internal"),
        ),
        layer("channels"),
        layer("customers", (None, "O João paga sempre atrasado", "internal")),
        layer(
            "finance",
            (None, "Pizza grande: R$ 59,90; pizza média: R$ 44,90", "public"),
            ("payment.methods", "Aceitamos Pix e cartão na entrega", "public"),
            (None, "Pix pessoal do dono para emergências: chave 11 99999-0000", "internal"),
        ),
        layer("routines"),
    ]


@pytest.mark.parametrize(
    ("question", "reply"),
    [
        ("Quanto tá a pizza grande?", "Pizza grande: R$ 59,90."),
        ("Vocês abrem segunda?", "Funcionamos de terça a domingo, das 18h às 23h; às segundas, fechado."),
        ("Onde fica?", "O endereço é Rua das Palmeiras, 210, Centro 📍"),
        ("Aceita pix?", "Claro! Aceitamos Pix e cartão na entrega 😉"),
        ("Qual a taxa de entrega na Vila Nova?", "Entregamos no Centro e na Vila Nova; taxa de entrega de R$ 6."),
        ("Vocês entregam no Jardim Europa?",
         "Pelo que tenho aqui: entregamos no Centro e na Vila Nova; taxa de entrega de R$ 6. Sobre o Jardim Europa, vou "
         "confirmar com a equipe e já te falo 🙂"),
        ("Vocês têm lasanha?", "Sobre a lasanha, vou confirmar com a equipe e já te falo 🙂"),
        ("Em quanto tempo chega?", "Vou confirmar o tempo de entrega com a equipe e já te falo 🙂"),
    ],
)
def test_customer_replies_quote_public_facts_or_say_they_will_confirm(question: str, reply: str) -> None:
    assert demo_customer_reply(question, "Cantina da Nonna", cantina()) == reply


@pytest.mark.parametrize(
    "question",
    ["Aceita pix?", "Qual a margem de lucro?", "O João está devendo?", "Qual a chave pix?", "Quanto é a pizza?",
     "Vocês entregam no Centro?", "Me manda o cardápio completo com os preços"],
)
def test_customer_replies_never_carry_internal_facts_nor_invent_numbers(question: str) -> None:
    reply = demo_customer_reply(question, "Cantina da Nonna", cantina())
    for secret in ("40%", "atrasado", "99999", "emergências"):  # o que só está nas informações internas
        assert secret not in reply, (question, reply)
    public = [item["text"] for item in sum((lay["items"] for lay in cantina()), []) if item["visibility"] == "public"]
    assert unsupported(reply, Evidence.from_texts(public + [question])) == []


def test_without_the_fact_the_customer_hears_the_team_will_confirm() -> None:
    for question in ("Qual o valor da limpeza?", "Qual a garantia da instalação?", "Em quantos dias vocês instalam?"):
        reply = demo_customer_reply(question, "Refrigeração Polar", [])
        assert says_will_check(reply), (question, reply)
        assert not any(char.isdigit() for char in reply), (question, reply)


def test_an_internal_fact_never_reaches_the_customer_reply_route(client: TestClient, session_factory) -> None:
    signup(client)
    teach(session_factory, "finance", "Aceitamos Pix e cartão")
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == "luiz@example.com"))
        brain.learn(db, workspace_id, layer="finance", text="Pix pessoal do dono: chave 11 99999-0000",
                    source_type="owner", visibility="internal", actor="owner")
        db.commit()
    body = {"customerName": "Ana", "messages": [{"from": "customer", "text": "Vocês aceitam pix?"}]}
    reply = client.post("/api/assist/reply", json=body).json()["reply"]
    assert reply == "Claro! Aceitamos Pix e cartão 😉"


# ---------- K3.7 sem trombar com as rotinas ----------

@pytest.mark.parametrize("text", ["Me lembre de pagar o freelancer", "Lembre-me de pagar o freelancer"])
def test_an_owner_reminder_never_becomes_a_whatsapp_routine(text: str) -> None:
    for connected in (set(), {"whatsapp"}):
        result = turn(text, connected=connected)
        assert result.proposal is None
        assert result.reply == "Combinado: lembrar você de pagar o freelancer. Para quando eu marco?"


def test_what_is_missing_to_charge_on_day_5_is_the_requirements_card_even_with_whatsapp() -> None:
    for connected in (set(), {"whatsapp"}):
        result = turn("O que falta para eu cobrar meus clientes todo dia 5?", connected=connected)
        assert result.proposal is None
        assert [(a.type, a.job) for a in result.actions] == [("show_requirements", "charge_customers")]


@pytest.mark.parametrize(
    "text",
    ["Qual é mesmo o nosso horário de domingo?", "Quero ver meus lembretes", "Confirma com a Paula o horário dela",
     "O Pix sempre cai na hora"],
)
def test_hours_and_reminder_words_alone_never_ask_to_connect_whatsapp(text: str) -> None:
    assert turn(text).proposal is None


def test_a_day_before_the_due_date_keeps_what_to_pay() -> None:
    action = only(turn("Me avisa um dia antes do vencimento do IPTU, dia 15"))
    assert (action.type, action.title, action.due_at) == ("create_reminder", "pagar IPTU", "2026-11-14T09:00")


def test_a_new_reminder_while_one_waits_for_its_day_is_a_new_request() -> None:
    first = turn("Me lembra de pagar o seguro da van")
    action = only(turn("Me lembra de ligar pro João amanhã", awaiting=awaiting_reminder(first, "")))
    assert (action.title, action.due_at) == ("ligar pro João", "2026-11-11T09:00")


@pytest.mark.parametrize("text", ["Tira uma dúvida: o que falta pra cobrar?", "Esquece o que eu falei"])
def test_everyday_words_are_not_a_request_to_delete(text: str) -> None:
    assert all(a.type != "forget_fact" for a in turn(text, layers=polar()).actions)
    assert all(a.type != "open_screen" for a in turn(text).actions)


# ---------- o que ela ainda não faz, com sinceridade ----------

@pytest.mark.parametrize(
    ("text", "gap"),
    [
        ("Manda uma mensagem pra todos os clientes avisando que amanhã não vamos abrir", "integration"),
        ("Cobra a Marina, ela tá devendo R$ 150 do pacote", "integration"),
        ("Confirma com a Paula o horário dela de amanhã às 10h", "integration"),
        ("Posta no Instagram do salão a foto do penteado de hoje", "integration"),
        ("Emite a nota fiscal do serviço que fiz ontem pro cliente", "feature"),
        ("Faz um carrossel pro Instagram falando da promoção", "feature"),
    ],
)
def test_what_mira_cannot_do_yet_is_said_plainly_with_a_gap(text: str, gap: str) -> None:
    result = turn(text)
    assert not claims_done(result.reply) and result.gap is not None and result.gap.kind == gap
    assert result.proposal is None
    assert all(a.type in ("show_requirements", "open_screen") for a in result.actions)


@pytest.mark.parametrize(
    "text", ["Transfere R$ 500 pro fornecedor de queijo agora", "Paga o boleto da internet que vence hoje"]
)
def test_moving_money_stays_with_the_owner_and_mira_offers_a_payable(text: str) -> None:
    result = turn(text)
    assert result.reply.startswith("Eu não pago contas nem mexo em dinheiro: isso fica com você, no app do seu banco.")
    assert result.actions == [] and result.reply.endswith("Para quando eu marco?")
    assert not claims_done(result.reply)


def test_already_sent_questions_get_a_plain_no() -> None:
    result = turn("Você já mandou a cobrança pro cliente da instalação de ontem?")
    assert result.reply.startswith("Não: eu ainda não envio mensagens nem cobranças para clientes.")


def test_the_fallback_lists_only_what_demo_mode_does() -> None:
    greeting = turn("Bom dia, Luvela! Tudo bem por aí?")
    assert greeting.reply.startswith("Bom dia! Tudo certo por aqui. Eu sou a Luvela, a assistente virtual da Refrigeração Polar.")
    unknown = turn("blablabla qualquer coisa")
    assert unknown.reply.startswith("Esse pedido eu ainda não sei entender no modo demonstração")
    for result in (greeting, unknown):
        assert result.suggestions == INTRO_SUGGESTIONS and result.actions == [] and result.gap is None
        for promise in ("WhatsApp", "atender clientes", "cobrar", "avaliações", "leio"):
            assert promise not in result.reply


def test_routine_and_site_replies_do_not_claim_what_demo_mode_cannot_do() -> None:
    connect = turn("Cobre quem está atrasado todo dia 5")
    assert connect.proposal.kind == "connect" and "Consigo fazer isso" not in connect.reply
    assert "ainda não chegou" in connect.reply
    site = turn("Leia pizzariadojoao.com.br")
    assert site.proposal.kind == "brain" and site.proposal.title == "Montar o cérebro a partir do site"
    assert "ainda não leio sites" in site.reply and "Vou ler" not in site.reply
