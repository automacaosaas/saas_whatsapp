"""Lugares do Cérebro que são lista (K1): um serviço novo com preço soma aos que já estão lá, em vez de trocar a lista
inteira; o horário (um lugar de um valor só) continua sendo trocado, e a correção de um pedaço dele vai pelo texto
inteiro. O "o que falta saber" continua contando a lista como sabida desde o primeiro item."""

import pytest
from sqlalchemy import select

from app.models.business_brain import BrainFact
from app.schemas.business import TurnAction
from app.services.business import actions, brain, playbooks
from app.services.business import workspace_state as ws
from app.services.business.claude_agent import MIRA_SYSTEM
from app.tests.mira_phase1_support import make_company

OLD_PRICES = "Corte feminino: R$ 90; escova: R$ 60; manicure: R$ 35"
HENNA = "Design de sobrancelha com henna: R$ 45"


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def salon(db):
    account = make_company(db, plan="pro", name="Studio Bella Pele")
    account.workspace.segment = "beleza"
    db.flush()
    learn(db, account, OLD_PRICES, layer="finance", key="services.prices")
    learn(db, account, "Atendemos de terça a sábado, das 9h às 19h", key="hours.week")
    db.commit()
    return account


def learn(db, account, text: str, *, layer: str = "identity", key: str | None = None, source: str = "owner"):
    return brain.learn(db, account.workspace_id, layer=layer, text=text, key=key, source_type=source, actor="owner")


def current(db, account) -> list[tuple[str, str | None, str]]:
    rows = brain.current_facts(db, account.workspace_id, statuses=("proposed", "confirmed"))
    return sorted((fact.text, fact.key, fact.status) for fact in rows)


def test_a_new_service_with_its_price_keeps_the_old_price_list(db, salon) -> None:
    result = learn(db, salon, HENNA, layer="finance", key="services.prices")
    assert result.outcome == "confirmed" and result.replaced is None
    assert current(db, salon) == sorted(
        [
            ("Atendemos de terça a sábado, das 9h às 19h", "hours.week", "confirmed"),
            (OLD_PRICES, "services.prices", "confirmed"),
            (HENNA, "services.prices.2", "confirmed"),
        ]
    )
    third = learn(db, salon, "Limpeza de pele: R$ 120", layer="finance", key="services.prices")
    assert third.fact.key == "services.prices.3"


def test_the_model_answer_with_the_list_key_no_longer_wipes_the_prices(db, salon) -> None:
    """A resposta ruim do caso not-servico-novo-com-preco (evals/owner_chat) agora soma, como o dono pediu."""
    item = TurnAction(type="remember_fact", layer="finance", key="services.prices", text=HENNA)
    payload = actions.payload_from_turn(item)
    registered = actions.register(
        db, salon.workspace_id, thread_id=None, message_id=None, type="remember_fact", payload=payload, level="N3",
        idempotency_key="k1-henna",
    )
    action = actions.execute(db, registered.action)
    db.commit()
    assert action.receipt == f"Anotei no Cérebro: {HENNA}"
    texts = [text for text, _, _ in current(db, salon)]
    assert OLD_PRICES in texts and HENNA in texts


def test_the_same_item_again_is_not_added_twice_even_without_accents(db, salon) -> None:
    learn(db, salon, "Aceitamos Pix e cartão", layer="finance", key="payment.methods")
    again = learn(db, salon, "aceitamos pix e cartao", layer="finance", key="payment.methods")
    assert again.outcome == "unchanged" and again.fact.text == "Aceitamos Pix e cartão"
    assert [t for t, key, _ in current(db, salon) if key and key.startswith("payment.methods")] == ["Aceitamos Pix e cartão"]


def test_a_numbered_item_key_from_the_model_also_adds(db, salon) -> None:
    learn(db, salon, HENNA, layer="finance", key="services.prices")
    copied = learn(db, salon, "Limpeza de pele: R$ 120", layer="finance", key="services.prices.2")
    assert copied.outcome == "confirmed" and copied.fact.key == "services.prices.3"
    assert HENNA in [text for text, _, _ in current(db, salon)]


def test_single_value_places_still_take_the_place_of_the_old_value(db, salon) -> None:
    result = learn(db, salon, "Sábado: das 9h às 13h", key="hours.week")
    assert result.outcome == "superseded" and result.replaced.text == "Atendemos de terça a sábado, das 9h às 19h"


def test_the_list_counts_as_known_from_the_first_item_until_the_last_one_goes(db, salon) -> None:
    learn(db, salon, HENNA, layer="finance", key="services.prices")
    first = db.scalar(select(BrainFact).where(BrainFact.key == "services.prices", BrainFact.status == "confirmed"))
    report = brain.gap_report(db, salon.workspace_id)
    assert "services.prices" not in {gap.key for gap in report.gaps}
    brain.forget(db, salon.workspace_id, first.id)  # o primeiro item sai; o segundo continua
    report = brain.gap_report(db, salon.workspace_id)
    assert "services.prices" not in {gap.key for gap in report.gaps}


def test_confirming_a_proposed_item_keeps_the_other_items(db, salon) -> None:
    proposed = learn(db, salon, "Escova progressiva: R$ 250", layer="finance", key="services.prices", source="inference")
    assert proposed.outcome == "proposed"
    confirmed = brain.confirm(db, salon.workspace_id, proposed.fact.id)
    assert confirmed.replaced is None and confirmed.fact.key == "services.prices.2"
    texts = {text: status for text, _, status in current(db, salon)}
    assert texts[OLD_PRICES] == "confirmed" and texts["Escova progressiva: R$ 250"] == "confirmed"


def test_a_proposed_item_that_the_owner_tells_becomes_one_more_item(db, salon) -> None:
    learn(db, salon, "Escova progressiva: R$ 250", layer="finance", key="services.prices", source="inference")
    told = learn(db, salon, "Escova progressiva: R$ 250", layer="finance", key="services.prices")
    assert told.outcome == "confirmed" and told.replaced is None and told.fact.key == "services.prices.2"
    assert OLD_PRICES in [text for text, _, status in current(db, salon) if status == "confirmed"]


def test_correcting_one_item_keeps_the_other_items_and_their_proposals(db, salon) -> None:
    learn(db, salon, "Escova progressiva: R$ 250", layer="finance", key="services.prices", source="inference")
    old = db.scalar(select(BrainFact).where(BrainFact.key == "services.prices", BrainFact.status == "confirmed"))
    brain.correct(db, salon.workspace_id, old.id, text="Corte feminino: R$ 95; escova: R$ 60; manicure: R$ 35")
    rows = current(db, salon)
    assert ("Escova progressiva: R$ 250", "services.prices", "proposed") in rows
    assert ("Corte feminino: R$ 95; escova: R$ 60; manicure: R$ 35", "services.prices", "confirmed") in rows


def test_teaching_in_the_brain_screen_with_the_list_key_adds(db, salon) -> None:
    fact = ws.teach_fact(db, salon.workspace_id, "finance", HENNA, key="services.prices")
    assert fact.key == "services.prices.2"
    assert OLD_PRICES in [text for text, _, _ in current(db, salon)]


def test_undoing_an_added_item_removes_only_that_item(db, salon) -> None:
    payload = {"layer": "finance", "key": "services.prices", "text": HENNA}
    registered = actions.register(
        db, salon.workspace_id, thread_id=None, message_id=None, type="remember_fact", payload=payload, level="N3",
        idempotency_key="k1-undo",
    )
    action = actions.execute(db, registered.action)
    db.commit()
    actions.undo(db, salon.workspace_id, action.id)
    db.commit()
    assert [text for text, _, _ in current(db, salon)] == sorted([OLD_PRICES, "Atendemos de terça a sábado, das 9h às 19h"])


def test_correcting_by_the_list_key_with_many_items_asks_which_one(db, salon) -> None:
    learn(db, salon, HENNA, layer="finance", key="services.prices")
    payload = {"match": None, "key": "services.prices", "text": "Corte feminino: R$ 100"}
    registered = actions.register(
        db, salon.workspace_id, thread_id=None, message_id=None, type="correct_fact", payload=payload, level="N3",
        idempotency_key="k1-ambiguous",
    )
    action = actions.execute(db, registered.action)
    assert action.status == "failed" and action.result["error"] == actions.FACT_AMBIGUOUS


# ---------- os roteiros dizem quais lugares são lista ----------

def test_list_places_are_marked_in_the_playbooks_and_agree_across_segments() -> None:
    keys = playbooks.list_keys()
    for key in ("services.prices", "payment.methods", "menu.items", "services.list", "prices.main", "prices.base"):
        assert key in keys, key
    for key in ("hours.week", "contact.whatsapp", "address", "order.minimum", "business.what"):
        assert key not in keys, key
    by_key: dict[str, set[bool]] = {}
    for playbook in playbooks.all_playbooks().values():
        for place in playbook.places:
            by_key.setdefault(place.key, set()).add(place.many)
    assert all(len(values) == 1 for values in by_key.values())


def test_the_playbook_block_and_the_owner_prompt_explain_lists_and_whole_text_updates() -> None:
    text = playbooks.prompt_text(playbooks.for_segment("beleza"))
    assert "- [services.prices] " in text and "lista" in text.split("- [services.prices] ", 1)[1].split("\n", 1)[0]
    assert "lista" not in text.split("- [hours.week] ", 1)[1].split("\n", 1)[0]
    assert "texto inteiro" in MIRA_SYSTEM and "lista" in MIRA_SYSTEM
    assert "assistente virtual (uma IA)" in MIRA_SYSTEM  # a Mira continua dizendo que é uma IA


def test_the_loader_refuses_a_key_that_is_a_list_in_one_playbook_and_not_in_another(monkeypatch) -> None:
    loaded = {segment: playbook for segment, playbook in playbooks.all_playbooks().items()}
    beleza = loaded["beleza"]
    flipped = tuple(
        place.__class__(**{**place.__dict__, "many": not place.many}) if place.key == "payment.methods" else place
        for place in beleza.places
    )
    broken = {**loaded, "beleza": beleza.__class__(**{**beleza.__dict__, "places": flipped})}
    with pytest.raises(playbooks.PlaybookError):
        playbooks.check_list_places(broken)
