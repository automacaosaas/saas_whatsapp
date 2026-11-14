"""Modo demonstração (F1.3): "me lembre de…", "anota que…" e "o que falta para…" por regras, com as datas do motor
antigo, e as mesmas ações tipadas da IA. As rotinas e o link do site continuam como antes."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.services.business.demo_agent import INTRO_SUGGESTIONS, WHEN_SUGGESTIONS, awaiting_reminder, demo_turn, when_from_text

SP = ZoneInfo("America/Sao_Paulo")
MONDAY = datetime(2027, 3, 1, 10, 0, tzinfo=SP)  # segunda-feira, 10h


def turn(text: str, now: datetime = MONDAY, **kwargs):
    return demo_turn(text, "Pizzaria do João", set(), now=now, **kwargs)


def only_action(result):
    assert len(result.actions) == 1, result
    return result.actions[0]


# ---------- lembretes ----------

def test_the_demo_script_reminder_becomes_a_reminder_on_friday_at_nine() -> None:
    result = turn("Contratei um freelancer hoje, me lembre de pagar ele sexta")
    action = only_action(result)
    assert (action.type, action.title, action.due_at, action.repeat) == (
        "create_reminder", "pagar o freelancer", "2027-03-05T09:00", "none"
    )
    # O texto diz o que entendeu; quem diz que foi feito é o recibo do sistema.
    assert result.reply == "Entendi: lembrar você de pagar o freelancer."
    assert result.proposal is None


@pytest.mark.parametrize(
    ("text", "title", "due", "repeat"),
    [
        ("Me avisa amanhã às 15h de buscar as caixas", "buscar as caixas", "2027-03-02T15:00", "none"),
        ("me lembra daqui a 2 horas de ligar pro João", "ligar pro João", "2027-03-01T12:00", "none"),
        ("me lembre toda sexta de fechar o caixa", "fechar o caixa", "2027-03-05T09:00", "weekly"),
        ("Sexta, me lembre de ligar pro contador", "ligar pro contador", "2027-03-05T09:00", "none"),
        ("me lembre de renovar o alvará dia 20 às 8h30", "renovar o alvará", "2027-03-20T08:30", "none"),
    ],
)
def test_reminder_dates_titles_and_repeats(text: str, title: str, due: str, repeat: str) -> None:
    action = only_action(turn(text))
    assert (action.type, action.title, action.due_at, action.repeat) == ("create_reminder", title, due, repeat)


def test_an_amount_makes_it_a_payable_with_cents_and_monthly_repeat() -> None:
    action = only_action(turn("me lembre de pagar o aluguel de R$ 1.500,50 todo dia 10"))
    assert (action.type, action.title, action.amount_cents, action.repeat, action.due_at) == (
        "create_payable", "pagar o aluguel", 150050, "monthly", "2027-03-10T09:00"
    )


def test_without_a_day_mira_asks_and_the_quick_reply_completes_the_reminder() -> None:
    first = turn("Me lembre de renovar o alvará")
    assert first.actions == []
    assert first.reply == "Combinado: lembrar você de renovar o alvará. Para quando eu marco?"
    assert first.suggestions == WHEN_SUGGESTIONS
    waiting = awaiting_reminder(first, "Me lembre de renovar o alvará")
    assert waiting == {"type": "create_reminder", "title": "renovar o alvará", "amountCents": None}

    second = turn("Sexta, 9h", awaiting=waiting)
    action = only_action(second)
    assert (action.title, action.due_at) == ("renovar o alvará", "2027-03-05T09:00")


def test_a_day_said_after_its_time_rolls_to_the_next_week() -> None:
    late_friday = datetime(2027, 3, 5, 18, 0, tzinfo=SP)
    moment, repeat = when_from_text("sexta", late_friday)
    assert moment == datetime(2027, 3, 12, 9, 0, tzinfo=SP) and repeat == "none"


def test_today_in_the_past_is_kept_so_the_executor_says_it_already_passed() -> None:
    action = only_action(turn("me lembre hoje às 8h de abrir o caixa"))
    assert action.due_at == "2027-03-01T08:00"  # o executor responde "Essa data já passou. Me diz outra?"


# ---------- anotações ----------

def test_the_demo_script_hours_become_a_fact_in_its_place() -> None:
    action = only_action(turn("Nosso horário de sábado agora é das 9h às 13h"))
    assert (action.type, action.layer, action.key, action.text) == ("remember_fact", "identity", "hours.sat", "Sábado, 9h às 13h")


@pytest.mark.parametrize(
    ("text", "layer", "fact"),
    [
        ("anota que aceitamos Pix e cartão", "finance", "Aceitamos Pix e cartão"),
        ("Anota que o estacionamento é grátis", "identity", "O estacionamento é grátis"),
        ("anota que o João paga sempre dia 10", "customers", "O João paga sempre dia 10"),
        ("Guarda que nosso Instagram é @pizzariadojoao", "channels", "Nosso Instagram é @pizzariadojoao"),
    ],
)
def test_notes_keep_the_owner_words_and_pick_a_layer(text: str, layer: str, fact: str) -> None:
    action = only_action(turn(text))
    assert (action.type, action.layer, action.text) == ("remember_fact", layer, fact)


def test_week_ranges_get_their_own_place() -> None:
    action = only_action(turn("Abrimos de segunda a sexta das 8h às 18h"))
    assert (action.key, action.text) == ("hours.mon-fri", "Segunda a sexta, 8h às 18h")


# ---------- o que falta ----------

@pytest.mark.parametrize(
    ("text", "job", "goal"),
    [
        ("o que falta para eu cobrar meus clientes todo dia 5?", "charge_customers", "cobrar meus clientes todo dia 5"),
        ("O que falta eu conectar?", "connect_tools", None),
        ("Do que preciso para responder as avaliações do Google?", "google_reviews", "responder as avaliações do Google"),
    ],
)
def test_what_is_missing_becomes_a_requirements_card(text: str, job: str, goal: str | None) -> None:
    result = turn(text)
    action = only_action(result)
    assert (action.type, action.job, action.goal) == ("show_requirements", job, goal)
    assert result.reply == "Fiz a conta do que falta:"


# ---------- o que continua como antes ----------

def test_routine_ideas_still_become_proposals_not_reminders() -> None:
    assert turn("Lembre os clientes 1 dia antes do horário").proposal.kind == "connect"
    assert turn("Cobre quem está atrasado todo dia 5").proposal.kind == "connect"
    assert demo_turn("Cobre quem está atrasado todo dia 5", "X", {"whatsapp"}, now=MONDAY).proposal.kind == "automation"


def test_site_links_still_become_a_reading_proposal() -> None:
    result = turn("Leia pizzariadojoao.com.br")
    assert result.proposal.kind == "brain" and result.actions == []


def test_the_intro_only_claims_what_works_today_and_offers_quick_replies() -> None:
    result = turn("Oi")
    assert result.reply.startswith("Oi! Eu sou a Luvela") and "Pizzaria do João" in result.reply
    for promise in ("atender clientes", "cobrar mensalidades", "WhatsApp", "avaliações"):
        assert promise not in result.reply
    assert "ainda não rodam" in result.reply
    assert result.suggestions == INTRO_SUGGESTIONS
    # Cada resposta rápida da apresentação leva a uma ação de verdade no modo demonstração.
    assert [only_action(turn(text)).type for text in INTRO_SUGGESTIONS] == [
        "create_reminder", "remember_fact", "show_requirements"
    ]
