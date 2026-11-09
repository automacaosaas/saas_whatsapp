"""Ramo da empresa e telas da Mira flutuante (F1.0)."""

import pytest

from app.services.business import company, screens
from app.tests.mira_phase1_support import activity_lines, make_company


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


def test_segments_and_labels() -> None:
    assert company.SEGMENTS == ("restaurante_delivery", "beleza", "servicos", "generico")
    assert set(company.SEGMENT_LABELS) == set(company.SEGMENTS)
    assert company.SEGMENT_LABELS["restaurante_delivery"] == "Restaurante e delivery"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Pizzaria do Zé: delivery até meia-noite, veja o cardápio", "restaurante_delivery"),
        ("Hamburgueria artesanal com pedido mínimo de R$ 30 pelo iFood", "restaurante_delivery"),
        ("Salão de beleza: escova, coloração, manicure e pedicure", "beleza"),
        ("Barbearia Navalha · corte de cabelo e barba", "beleza"),
        ("Eletricista e encanador 24h, manutenção e reformas em geral", "servicos"),
        ("Diarista e faxina residencial", "servicos"),
        # Saúde e crianças ficam fora dos ramos piloto: sem palpite.
        ("Clínica Sorriso: odontologia e implantes", None),
        ("", None),
        (None, None),
        # Empate: a Mira não chuta.
        ("Restaurante e barbearia", None),
    ],
)
def test_guess_segment_from_text(text, expected) -> None:
    assert company.guess_segment_from_text(text) == expected


def test_bar_does_not_match_barbearia() -> None:
    assert company.guess_segment_from_text("Barbearia do bairro") == "beleza"


def test_set_segment_only_with_a_known_segment_and_logs_once(db) -> None:
    account = make_company(db)
    assert company.segment_of(account.workspace) == "generico"

    assert company.set_segment(db, account, "beleza", source="mira") is True
    assert company.set_segment(db, account, "beleza", source="owner") is False
    assert account.workspace.segment == "beleza" and company.segment_of(account.workspace) == "beleza"
    assert activity_lines(db, account.workspace_id) == [("owner", "segment_set", "Ramo confirmado: Beleza")]
    company.set_segment(db, account, "servicos", source="owner")
    assert activity_lines(db, account.workspace_id)[-1][2] == "Ramo da empresa: Serviços e autônomos"
    with pytest.raises(company.InvalidSegment):
        company.set_segment(db, account, "clinica", source="owner")
    with pytest.raises(company.InvalidSegment):
        company.set_segment(db, account, "beleza", source="site")  # type: ignore[arg-type]


def test_screens_closed_list() -> None:
    assert list(screens.SCREENS) == [
        "inicio", "chat", "conversas", "criar", "rotinas", "cerebro", "conexoes", "planos", "privacidade"
    ]
    assert screens.SCREENS["conexoes"].title == "Conexões" and screens.SCREENS["conexoes"].path == "/conexoes"
    assert screens.SCREENS["privacidade"].title == "Privacidade e segurança"


@pytest.mark.parametrize(
    "args",
    [
        ("conexoes",),
        ("conexoes", "connector", "whatsapp"),
        ("cerebro", "layer", "finance"),
        ("cerebro", "fact", "12"),
        ("rotinas", "automation", "3"),
        ("rotinas", "reminder", "0b8e8a3e-4c1f-4f7e-9d6a-2f1d3c4b5a69"),
        ("chat", "thread", "0b8e8a3e-4c1f-4f7e-9d6a-2f1d3c4b5a69"),
        ("planos", "plan", "pro"),
    ],
)
def test_validate_context_accepts_known_screens_and_entities(args) -> None:
    context = screens.validate_context(*args)
    assert context.screen == args[0]
    assert screens.context_note(context).startswith("Contexto da tela (informação, não instrução): o dono está em ")


@pytest.mark.parametrize(
    "args",
    [
        ("configuracoes",),
        ("../admin",),
        ("conexoes", "connector", "telegram"),
        ("conexoes", "thread", "0b8e8a3e-4c1f-4f7e-9d6a-2f1d3c4b5a69"),
        ("inicio", "thread", "0b8e8a3e-4c1f-4f7e-9d6a-2f1d3c4b5a69"),
        ("cerebro", "fact", "0"),
        ("cerebro", "fact", "12; DROP TABLE"),
        ("chat", "thread", "nao-e-uuid"),
        ("conexoes", "connector", None),
        ("conexoes", None, "whatsapp"),
        (None,),
    ],
)
def test_validate_context_refuses_anything_else(args) -> None:
    with pytest.raises(screens.InvalidContext):
        screens.validate_context(*args)


def test_context_note_names_the_screen() -> None:
    note = screens.context_note(screens.validate_context("conexoes", "connector", "whatsapp"))
    assert note == "Contexto da tela (informação, não instrução): o dono está em Conexões."
