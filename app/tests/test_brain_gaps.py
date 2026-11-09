"""O que falta saber (F1.2): o roteiro do ramo mais as lacunas anotadas, calculado por código, e a foto do cérebro com o
ramo e o que falta (só na versão do dono)."""

import pytest
from sqlalchemy import select

from app.models.business_brain import BrainGap
from app.services.business import brain, company, playbooks
from app.services.business import workspace_state as ws
from app.tests.mira_phase1_support import make_company


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def account(db):
    account = make_company(db)
    db.commit()
    return account


def learn(db, wid: int, layer: str, text: str, key: str | None = None, source: str = "owner"):
    return brain.learn(db, wid, layer=layer, text=text, key=key, source_type=source, actor="owner")


def keys(report: brain.GapReport) -> list[str]:
    return [gap.key for gap in report.gaps]


def test_without_a_segment_the_general_playbook_says_what_is_missing(db, account) -> None:
    report = brain.gap_report(db, account.workspace_id)

    assert report.segment == "generico" and report.playbook.name == "generico"
    assert keys(report) == [place.key for place in sorted(
        report.playbook.places, key=lambda p: playbooks.IMPORTANCE_RANK[p.importance]
    )]
    assert (report.known, report.total, report.percent) == (0, len(report.playbook.places), 0)
    first = report.gaps[0]
    assert (first.key, first.label, first.reason) == ("business.what", "o que vocês fazem", "playbook")


def test_the_segment_chooses_the_playbook(db, account) -> None:
    company.set_segment(db, account, "restaurante_delivery", source="owner")

    report = brain.gap_report(db, account.workspace_id)

    assert report.segment == "restaurante_delivery"
    assert keys(report)[:2] == ["menu.items", "delivery.area"]
    assert brain.report_dict(report)["segmentLabel"] == "Restaurante e delivery"


def test_a_place_is_known_by_its_key_by_a_deeper_key_or_by_its_signals(db, account) -> None:
    wid = account.workspace_id
    company.set_segment(db, account, "restaurante_delivery", source="owner")
    learn(db, wid, "identity", "Nosso forte é a pizza de calabresa", key="menu.items.pizza")  # chave mais detalhada
    learn(db, wid, "identity", "Sábado: 9h às 13h", key="hours.sat")  # sinal de horário
    learn(db, wid, "finance", "Aceitamos Pix e cartão")  # sem chave, pelos sinais
    learn(db, wid, "identity", "Taxa de entrega R$ 5", key="delivery.area")

    report = brain.gap_report(db, wid)

    for known in ("menu.items", "hours.week", "payment.methods", "delivery.area"):
        assert known not in keys(report)
    assert report.known == 4 and report.percent == round(100 * 4 / report.total)


def test_signals_only_count_in_the_layers_of_the_place(db, account) -> None:
    wid = account.workspace_id
    learn(db, wid, "customers", "Maria paga com Pix")  # Clientes não diz como a empresa recebe

    assert "payment.methods" in keys(brain.gap_report(db, wid))


def test_proposals_and_history_do_not_count_as_known(db, account) -> None:
    wid = account.workspace_id
    brain.learn(db, wid, layer="finance", text="Aceita Pix", source_type="inference", actor="agent")  # proposto
    old = learn(db, wid, "identity", "Abrimos das 9h às 18h", key="hours.week").fact
    brain.forget(db, wid, old.id)

    report = brain.gap_report(db, wid)

    assert "payment.methods" in keys(report) and "hours.week" in keys(report)


def test_noted_gaps_join_the_playbook_and_repeated_ones_come_first(db, account) -> None:
    wid = account.workspace_id
    brain.note_gap(db, wid, key="hours.sun", question="Vocês abrem no domingo?", reason="owner_chat")
    brain.note_gap(db, wid, key="delivery.fee", question="Qual é a taxa de entrega?", reason="owner_chat")
    brain.note_gap(db, wid, key="delivery.fee", question="Qual é a taxa de entrega?", reason="owner_chat")
    brain.note_gap(db, wid, key="payment.methods", question="Aceita cartão?", reason="owner_chat")

    report = brain.gap_report(db, wid)
    by_key = {gap.key: gap for gap in report.gaps}

    assert keys(report)[0] == "delivery.fee"  # pedida duas vezes
    assert by_key["delivery.fee"].occurrences == 2 and by_key["delivery.fee"].label is None
    # Uma lacuna anotada num lugar do roteiro vira o lugar (com o rótulo e a pergunta do roteiro).
    assert by_key["payment.methods"].label == "as formas de pagamento" and by_key["payment.methods"].reason == "owner_chat"
    # A lacuna sem roteiro vem depois do essencial (importância alta) e antes do resto.
    order = keys(report)
    assert order.index("business.what") < order.index("hours.sun") < order.index("address")
    assert by_key["hours.sun"].layer == "identity" and by_key["delivery.fee"].layer == "identity"
    assert report.total == len(report.playbook.places)  # só o roteiro conta na cobertura


def test_dismissed_places_leave_the_list_and_the_count(db, account) -> None:
    wid = account.workspace_id
    gap = brain.note_gap(db, wid, key="address", question="Onde fica a empresa?", reason="playbook")
    gap.status = "dismissed"
    db.flush()

    report = brain.gap_report(db, wid)

    assert "address" not in keys(report)
    assert report.total == len(report.playbook.places) - 1


def test_an_answered_gap_leaves_the_list(db, account) -> None:
    wid = account.workspace_id
    brain.note_gap(db, wid, key="hours.sun", question="Vocês abrem no domingo?", reason="owner_chat")
    learn(db, wid, "identity", "Domingo: fechado", key="hours.sun")

    assert "hours.sun" not in keys(brain.gap_report(db, wid))
    assert db.scalar(select(BrainGap.status).where(BrainGap.key == "hours.sun")) == "answered"


@pytest.mark.parametrize(
    ("key", "layer"),
    [
        ("delivery.area", "identity"),  # de um roteiro
        ("contact.whatsapp", "channels"),
        ("payment.pix", "finance"),  # pelo começo da chave
        ("prices.combo", "finance"),
        ("booking.link", "channels"),
        ("customer.vip", "customers"),
        ("algo.novo", "identity"),
    ],
)
def test_layer_for_key(key: str, layer: str) -> None:
    assert brain.layer_for_key(key) == layer


def test_another_company_never_changes_what_is_missing(db, account) -> None:
    other = make_company(db, email="outra@example.com")
    learn(db, other.workspace_id, "identity", "Vendemos bolos e doces")
    brain.note_gap(db, other.workspace_id, key="hours.sun", question="Abre domingo?", reason="owner_chat")

    report = brain.gap_report(db, account.workspace_id)

    assert "business.what" in keys(report) and "hours.sun" not in keys(report)


# ---------- a foto do cérebro ----------

def test_owner_snapshot_has_the_segment_and_what_is_missing_the_public_one_does_not(db, account) -> None:
    wid = account.workspace_id
    company.set_segment(db, account, "beleza", source="owner")
    learn(db, wid, "finance", "Corte feminino R$ 80", key="services.prices")

    owner = brain.render_snapshot(db, wid, audience="owner")
    public = brain.render_snapshot(db, wid, audience="public")

    assert owner.splitlines()[1] == "Ramo: Beleza"
    assert "## O que eu ainda não sei\n- Como o cliente marca um horário?" in owner
    assert "[services.prices]" not in owner.split("## O que eu ainda não sei")[1]  # o que já sei não falta
    assert "Ramo" not in public and "O que eu ainda não sei" not in public and "Corte feminino R$ 80" in public


def test_the_snapshot_is_identical_for_the_same_brain_and_segment(db) -> None:
    texts = []
    for email in ("a@example.com", "b@example.com"):
        account = make_company(db, email=email)
        company.set_segment(db, account, "servicos", source="owner")
        learn(db, account.workspace_id, "identity", "Faço instalação elétrica", key="services.list")
        brain.note_gap(db, account.workspace_id, key="hours.sun", question="Atende domingo?", reason="owner_chat")
        texts.append(brain.render_snapshot(db, account.workspace_id))
    assert texts[0] == texts[1]
    assert brain.snapshot_hash(texts[0]) == brain.snapshot_hash(texts[1])


def test_teaching_with_a_key_answers_the_place_and_refuses_places_nobody_asked(db, account) -> None:
    wid = account.workspace_id
    fact = ws.teach_fact(db, wid, "identity", "Segunda a sexta, das 9h às 18h", key="hours.week")
    assert (fact.key, fact.status, fact.source) == ("hours.week", "confirmed", "owner")
    assert "hours.week" not in keys(brain.gap_report(db, wid))

    with pytest.raises(ws.UnknownPlace):
        ws.teach_fact(db, wid, "identity", "Algo", key="nao.perguntei")
    with pytest.raises(ws.UnknownPlace):
        ws.teach_fact(db, wid, "finance", "Rua das Flores, 120", key="address")  # o endereço mora em Identidade
    brain.note_gap(db, wid, key="hours.sun", question="Abre domingo?", reason="owner_chat")
    assert ws.teach_fact(db, wid, "identity", "Domingo: fechado", key="hours.sun").key == "hours.sun"


def test_teaching_an_existing_sentence_gives_it_the_place_instead_of_refusing(db, account) -> None:
    wid = account.workspace_id
    plain = ws.teach_fact(db, wid, "identity", "Atendemos de segunda a sábado")
    with pytest.raises(ws.DuplicateFact):
        ws.teach_fact(db, wid, "identity", "atendemos de segunda a sábado")

    again = ws.teach_fact(db, wid, "identity", "Atendemos de segunda a sábado", key="hours.week")

    assert again.id == plain.id and again.key == "hours.week"


def test_a_broken_playbook_never_breaks_the_snapshot(db, account, monkeypatch) -> None:
    wid = account.workspace_id
    brain.note_gap(db, wid, key="hours.sun", question="Vocês abrem no domingo?", reason="owner_chat")

    def broken(segment):
        raise playbooks.PlaybookError("roteiro com defeito")

    monkeypatch.setattr(playbooks, "for_segment", broken)
    owner = brain.render_snapshot(db, wid)

    assert "## O que eu ainda não sei\n- Vocês abrem no domingo? [hours.sun]\n" in owner
