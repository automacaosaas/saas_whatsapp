"""Cérebro v2 (F1.0): autoridade da fonte, conflito, histórico ao corrigir, apagar de verdade e a foto determinística."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models.account import Account
from app.models.business_brain import AgentThread, BrainFact, BrainGap, BrainSnapshot
from app.services.business import brain
from app.services.business import workspace_state as ws
from app.tests.business_support import signup
from app.tests.mira_phase1_support import activity_lines, make_company


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def wid(db) -> int:
    account = make_company(db)
    db.commit()
    return account.workspace_id


def learn(db, wid: int, text: str, source_type: str = "owner", **kwargs):
    kwargs.setdefault("layer", "identity")
    kwargs.setdefault("actor", "agent")
    return brain.learn(db, wid, text=text, source_type=source_type, **kwargs)


def rows(db, wid: int) -> list[tuple]:
    facts = db.scalars(select(BrainFact).where(BrainFact.workspace_id == wid).order_by(BrainFact.id))
    return [(f.text, f.status, f.source) for f in facts]


# ---------- quem vale mais ----------

def test_owner_fact_is_confirmed_at_once_with_origin_and_evidence(db, wid) -> None:
    result = learn(
        db, wid, "Sábado: 9h às 13h", key="hours.sat", source_ref="thread:t1/message:m1",
        evidence="Nosso horário de sábado agora é das 9h às 13h",
    )
    db.commit()

    assert result.outcome == "confirmed"
    fact = result.fact
    assert (fact.key, fact.status, fact.source, fact.visibility) == ("hours.sat", "confirmed", "owner", "public")
    assert fact.confirmed_at is not None and fact.valid_to is None
    assert fact.source_ref == "thread:t1/message:m1"
    # O Histórico diz a camada, nunca o texto.
    assert activity_lines(db, wid) == [("agent", "brain_fact_added", "Informação nova no Cérebro: Identidade")]


def test_customer_message_never_becomes_a_company_fact(db, wid) -> None:
    result = learn(db, wid, "A pizza custa R$ 10", source_type="customer")
    assert result.outcome == "refused" and result.fact is None
    assert rows(db, wid) == [] and activity_lines(db, wid) == []


def test_weaker_source_conflicting_with_a_confirmed_fact_does_not_overwrite(db, wid) -> None:
    owner = learn(db, wid, "Sábado: 9h às 13h", key="hours.sat").fact

    result = learn(db, wid, "Sábado: 9h às 12h", source_type="site", key="hours.sat", source_ref="https://a.com.br")
    db.commit()

    assert result.outcome == "conflict"
    assert result.conflict_with.id == owner.id
    assert result.fact.status == "proposed"  # fica para a Mira perguntar
    db.refresh(owner)
    assert (owner.status, owner.text, owner.valid_to) == ("confirmed", "Sábado: 9h às 13h", None)
    assert [f["facts"] for f in ws.brain_layers(db, wid) if f["id"] == "identity"] == [["Sábado: 9h às 13h"]]


def test_equal_or_stronger_source_closes_the_old_fact_and_keeps_the_history(db, wid) -> None:
    site = learn(db, wid, "Sábado: 9h às 12h", source_type="site", key="hours.sat").fact
    assert site.status == "confirmed"  # site sem conflito confirma

    result = learn(db, wid, "Sábado: 9h às 13h", key="hours.sat")
    db.commit()

    assert result.outcome == "superseded" and result.replaced.id == site.id
    db.refresh(site)
    assert site.status == "superseded" and site.valid_to is not None
    assert site.superseded_by_id == result.fact.id
    assert rows(db, wid) == [("Sábado: 9h às 12h", "superseded", "site"), ("Sábado: 9h às 13h", "confirmed", "owner")]
    # Site atualizado (mesma força): também encerra o antigo do site.
    again = learn(db, wid, "Domingo: fechado", source_type="site", key="hours.sun").fact
    newer = learn(db, wid, "Domingo: 10h às 14h", source_type="site", key="hours.sun")
    assert newer.outcome == "superseded" and newer.replaced.id == again.id


def test_inference_and_document_deductions_only_propose(db, wid) -> None:
    inferred = learn(db, wid, "Atende delivery", source_type="inference", key="delivery.available")
    deduced = learn(db, wid, "Fornecedor: Distribuidora Boa", source_type="document", layer="finance")
    assert (inferred.outcome, inferred.fact.status, inferred.fact.confirmed_at) == ("proposed", "proposed", None)
    assert (deduced.outcome, deduced.fact.status) == ("proposed", "proposed")
    assert ws.brain_layers(db, wid)[0]["facts"] == []  # proposto não vai para a IA como verdade
    assert ("agent", "brain_fact_proposed", "Informação para confirmar no Cérebro: Identidade") in activity_lines(db, wid)


def test_same_text_is_unchanged_and_a_confirming_source_promotes_a_proposal(db, wid) -> None:
    first = learn(db, wid, "Aceita Pix", layer="finance")
    assert learn(db, wid, "aceita   pix", layer="finance").outcome == "unchanged"

    proposed = learn(db, wid, "Entrega em 40 min", source_type="inference", key="delivery.time").fact
    assert learn(db, wid, "Entrega em 40 min", source_type="inference").outcome == "unchanged"
    promoted = learn(db, wid, "Entrega em 40 min", source_type="owner")
    assert promoted.outcome == "confirmed" and promoted.fact.id == proposed.id
    assert (proposed.status, proposed.source, proposed.key) == ("confirmed", "owner", "delivery.time")
    assert first.fact.status == "confirmed"


def test_promoting_a_keyed_proposal_without_key_still_replaces_the_confirmed_value(db, wid) -> None:
    learn(db, wid, "Sábado: 9h às 12h", source_type="site", key="hours.sat")
    proposal = learn(db, wid, "Sábado: 8h às 12h", source_type="inference", key="hours.sat").fact

    result = learn(db, wid, "Sábado: 8h às 12h")  # o dono diz o mesmo texto, sem chave
    db.commit()

    assert result.outcome == "superseded" and result.fact.id == proposal.id
    confirmed = db.scalars(select(BrainFact).where(BrainFact.key == "hours.sat", BrainFact.status == "confirmed")).all()
    assert [f.text for f in confirmed] == ["Sábado: 8h às 12h"]


def test_unkeyed_fact_gets_its_place_and_replaces_the_keyed_value(db, wid) -> None:
    ws.add_facts(db, wid, "identity", ["Sábado: 9h às 13h"], source="owner")  # da tela Cérebro, sem lugar
    site = learn(db, wid, "Sábado: 9h às 12h", source_type="site", key="hours.sat").fact

    result = learn(db, wid, "Sábado: 9h às 13h", key="hours.sat")

    assert result.outcome == "superseded" and result.replaced.id == site.id
    assert result.fact.key == "hours.sat" and site.superseded_by_id == result.fact.id
    # Fonte mais fraca não tira o lugar de um valor confirmado mais forte.
    ws.add_facts(db, wid, "identity", ["Domingo: fechado"], source="site")
    learn(db, wid, "Domingo: 10h às 14h", key="hours.sun")
    weak = learn(db, wid, "Domingo: fechado", source_type="site", key="hours.sun")
    assert weak.outcome == "unchanged" and weak.fact.key is None


def test_stronger_confirmed_fact_blocks_promoting_a_weaker_proposal(db, wid) -> None:
    learn(db, wid, "Sábado: 9h às 13h", key="hours.sat")
    proposal = learn(db, wid, "Sábado: 9h às 12h", source_type="inference", key="hours.sat").fact
    result = learn(db, wid, "Sábado: 9h às 12h", source_type="site")
    assert result.outcome == "conflict" and result.fact.id == proposal.id and proposal.status == "proposed"


def test_newer_proposal_replaces_older_ones_of_equal_or_weaker_source(db, wid) -> None:
    learn(db, wid, "Sábado: 9h às 13h", key="hours.sat")
    old = learn(db, wid, "Sábado: 9h às 12h", source_type="site", key="hours.sat").fact
    new = learn(db, wid, "Sábado: 8h às 12h", source_type="site", key="hours.sat").fact
    db.refresh(old)
    assert (old.status, old.superseded_by_id) == ("superseded", new.id)
    assert new.status == "proposed"


def test_clientes_and_rotinas_are_always_internal(db, wid) -> None:
    fact = learn(db, wid, "Maria paga todo dia 5", layer="customers", visibility="public").fact
    assert fact.visibility == "internal"
    assert learn(db, wid, "Cardápio de inverno", visibility="internal").fact.visibility == "internal"
    with pytest.raises(brain.FactLocked):
        learn(db, wid, "Cobrar todo dia 5", layer="routines")
    # Nem um INSERT direto consegue pôr um cliente como público.
    db.add(BrainFact(workspace_id=wid, layer="customers", text="João deve", source="owner", visibility="public"))
    with pytest.raises(IntegrityError, match="ck_brain_facts_private_layers"):
        db.flush()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"source_type": "boato"},
        {"key": "Horário de sábado!"},
        {"layer": "outra"},
        {"visibility": "todo mundo"},
        {"text": "   "},
    ],
)
def test_invalid_input_raises_value_error(db, wid, kwargs) -> None:
    params = {"text": "Algo", "source_type": "owner", **kwargs}
    with pytest.raises(ValueError):
        learn(db, wid, **params)


def test_keys_are_normalized(db, wid) -> None:
    assert brain.normalize_key("  Serviço.Corte Masculino.price ") == "servico.corte-masculino.price"
    assert brain.normalize_key("") is None and brain.normalize_key(None) is None
    fact = learn(db, wid, "Corte masculino R$ 45", key="Serviço.Corte.Price").fact
    assert fact.key == "servico.corte.price"


def test_authority_of_stored_sources() -> None:
    assert brain.authority("owner") > brain.authority("connection") > brain.authority("document")
    assert brain.authority("document") > brain.authority("site") == brain.authority("maps") > brain.authority("inference")
    assert brain.authority("signup") == brain.authority("owner_edit") == brain.authority("agent") == brain.authority("owner")
    assert brain.authority("connector:whatsapp") == brain.authority("connection")
    assert brain.authority("test") == brain.authority("inference")  # origem desconhecida vale o mínimo


def test_layer_cap_blocks_new_facts_but_not_updates(db, wid) -> None:
    for number in range(brain.MAX_FACTS_PER_LAYER - 1):
        learn(db, wid, f"Serviço {number}", log=False)
    learn(db, wid, "Sábado: 9h às 12h", key="hours.sat", log=False)
    with pytest.raises(brain.LayerFull):
        learn(db, wid, "Mais um serviço")
    assert learn(db, wid, "Sábado: 9h às 13h", key="hours.sat").outcome == "superseded"


def test_learning_a_key_answers_the_gap(db, wid) -> None:
    gap = brain.note_gap(db, wid, key="hours.sun", question="Vocês abrem no domingo?", reason="playbook")
    assert brain.note_gap(db, wid, key="hours.sun", question="Abre domingo?", reason="owner_chat").occurrences == 2
    learn(db, wid, "Domingo: fechado", key="hours.sun")
    db.refresh(gap)
    assert gap.status == "answered" and brain.open_gaps(db, wid) == []


# ---------- corrigir sem perder o histórico ----------

def test_correct_closes_the_old_fact_and_creates_a_new_one(db, wid) -> None:
    old = learn(db, wid, "Sábado: 9h às 12h", key="hours.sat").fact

    result = brain.correct(db, wid, old.id, text="Sábado: 9h às 13h")
    db.commit()

    assert result.outcome == "superseded" and result.replaced.id == old.id
    new = result.fact
    assert (new.source, new.status, new.key, new.layer) == ("owner_edit", "confirmed", "hours.sat", "identity")
    db.refresh(old)
    assert (old.status, old.superseded_by_id) == ("superseded", new.id) and old.valid_to is not None
    assert ("owner", "brain_fact_corrected", "Informação corrigida no Cérebro: Identidade") in activity_lines(db, wid)
    # O antigo virou histórico: não dá mais para corrigir nem apagar por ele.
    with pytest.raises(brain.FactNotFound):
        brain.correct(db, wid, old.id, text="Sábado: 10h às 13h")
    with pytest.raises(ws.FactNotFound):
        ws.get_fact(db, wid, old.id)
    assert brain.correct(db, wid, new.id, text="Sábado:  9h às 13h").outcome == "unchanged"


def test_correct_refuses_duplicates_other_companies_and_routines(db, wid) -> None:
    learn(db, wid, "Aceita Pix", layer="finance")
    card = learn(db, wid, "Aceita cartão", layer="finance").fact
    with pytest.raises(brain.DuplicateFact):
        brain.correct(db, wid, card.id, text="aceita pix")
    other = make_company(db, email="outra@example.com").workspace_id
    with pytest.raises(brain.FactNotFound):
        brain.correct(db, other, card.id, text="Aceita boleto")
    ws.add_facts(db, wid, "routines", ["Cobrar todo dia 5"], source="agent")
    db.flush()
    routine = db.scalar(select(BrainFact).where(BrainFact.layer == "routines"))
    with pytest.raises(brain.FactLocked):
        brain.correct(db, wid, routine.id, text="Cobrar todo dia 10")


def test_correcting_a_proposal_also_closes_the_confirmed_value_of_the_place(db, wid) -> None:
    learn(db, wid, "Sábado: 9h às 13h", key="hours.sat")
    proposal = learn(db, wid, "Sábado: 9h às 12h", source_type="site", key="hours.sat").fact
    brain.correct(db, wid, proposal.id, text="Sábado: 9h às 14h")
    db.commit()
    current = db.scalars(select(BrainFact).where(BrainFact.key == "hours.sat", BrainFact.status == "confirmed")).all()
    assert [f.text for f in current] == ["Sábado: 9h às 14h"]


def test_confirm_and_reject_a_proposal(db, wid) -> None:
    learn(db, wid, "Sábado: 9h às 13h", key="hours.sat")
    proposal = learn(db, wid, "Sábado: 9h às 12h", source_type="site", key="hours.sat", source_ref="https://a.com").fact

    result = brain.confirm(db, wid, proposal.id)
    assert result.outcome == "superseded"
    assert (proposal.status, proposal.source, proposal.source_ref) == ("confirmed", "owner", "https://a.com")

    other = learn(db, wid, "Atende delivery", source_type="inference").fact
    rejected = brain.reject(db, wid, other.id)
    assert rejected.status == "rejected" and rejected.valid_to is not None
    with pytest.raises(brain.InvalidFactState):
        brain.reject(db, wid, proposal.id)
    # Recusado não volta a valer nem aparece; propor de novo cria uma proposta nova.
    assert learn(db, wid, "Atende delivery", source_type="inference").outcome == "proposed"


# ---------- apagar de verdade ----------

def test_forget_removes_the_fact_its_history_and_the_snapshots_with_the_text(db, wid) -> None:
    old = learn(db, wid, "Maria deve R$ 200", layer="customers").fact
    new = brain.correct(db, wid, old.id, text="Maria deve R$ 150").fact
    keep = learn(db, wid, "Aceita Pix", layer="finance").fact
    thread = AgentThread(id="t-1", workspace_id=wid, title="Oi")
    db.add(thread)
    db.flush()
    frozen = brain.freeze_for_thread(db, thread)
    public = brain.snapshot(db, wid, audience="public")  # não tem o texto do cliente: fica
    db.commit()

    frozen_id, public_id, keep_id = frozen.id, public.id, keep.id

    brain.forget(db, wid, new.id)
    db.commit()
    db.expunge_all()

    assert rows(db, wid) == [("Aceita Pix", "confirmed", "owner")]
    snapshots = set(db.scalars(select(BrainSnapshot.id).where(BrainSnapshot.workspace_id == wid)))
    assert frozen_id not in snapshots and public_id in snapshots
    assert db.get(AgentThread, "t-1").snapshot_id is None  # a próxima mensagem congela outra foto
    assert db.get(BrainFact, keep_id).status == "confirmed"
    assert activity_lines(db, wid)[-1] == ("owner", "brain_fact_deleted", "Informação apagada do Cérebro: Clientes")


def test_wave_a_routes_keep_working_on_top_of_the_new_columns(client: TestClient, session_factory) -> None:
    signup(client)
    created = client.post("/api/brain/facts", json={"layer": "identity", "text": "Sábado: 9h às 12h"})
    assert created.status_code == 201
    fact_id = int(next(i for i in created.json()["layers"][0]["items"] if i["text"].startswith("Sábado"))["id"])
    with session_factory() as db:
        fact = db.get(BrainFact, fact_id)
        assert (fact.status, fact.visibility, fact.source) == ("confirmed", "public", "owner")
        assert fact.confirmed_at is not None
        workspace_id = fact.workspace_id
        new_id = brain.correct(db, workspace_id, fact_id, text="Sábado: 9h às 13h").fact.id
        db.commit()

    identity = client.get("/api/brain").json()["layers"][0]
    # `facts` e `items` só com o que vale, na mesma ordem; o histórico fica de fora.
    assert identity["facts"] == ["Nome: Clínica Sorriso", "Sábado: 9h às 13h"]
    assert [i["text"] for i in identity["items"]] == identity["facts"]
    assert set(identity["items"][1]) == {"id", "text", "source", "createdAt", "key", "sourceRef", "visibility", "status"}
    assert client.patch(f"/api/brain/facts/{fact_id}", json={"text": "Outro"}).status_code == 404
    assert client.delete(f"/api/brain/facts/{fact_id}").status_code == 404
    # O texto antigo (só no histórico) pode ser ensinado de novo.
    assert client.post("/api/brain/facts", json={"layer": "identity", "text": "Sábado: 9h às 12h"}).status_code == 201
    patched = client.patch(f"/api/brain/facts/{new_id}", json={"text": "Sábado: 9h às 14h"})
    assert patched.status_code == 200
    # Pela rota, corrigir também encerra o fato e cria outro (F1.2): o id que vale agora vem em `fact`.
    latest = patched.json()["fact"]["id"]
    assert latest != str(new_id)
    assert client.delete(f"/api/brain/facts/{new_id}").status_code == 404

    assert client.delete(f"/api/brain/facts/{latest}").status_code == 200
    with session_factory() as db:
        texts = db.scalars(select(BrainFact.text).where(BrainFact.workspace_id == workspace_id)).all()
    assert "Sábado: 9h às 13h" not in texts and "Sábado: 9h às 14h" not in texts  # o histórico saiu junto


# ---------- a foto ----------

def fill(db, wid: int, order: list[int]) -> None:
    facts = [
        ("identity", "Sábado: 9h às 13h", "hours.sat", "owner", "public"),
        ("identity", "Corte masculino R$ 45", "service.corte.price", "owner", "public"),
        ("identity", "Atende em Pinheiros", None, "site", "public"),
        ("channels", "WhatsApp (11) 99999-0000", None, "site", "public"),
        ("finance", "Aceita Pix", None, "owner", "public"),
        ("finance", "Margem de 30% no corte", None, "owner", "internal"),
        ("customers", "Maria prefere sábado", None, "owner", "internal"),
    ]
    for index in order:
        layer, text, key, source, visibility = facts[index]
        brain.learn(db, wid, layer=layer, text=text, key=key, source_type=source, visibility=visibility, actor="agent")


def test_same_brain_gives_byte_identical_text_and_hash(db) -> None:
    a = make_company(db, email="a@example.com").workspace_id
    b = make_company(db, email="b@example.com").workspace_id
    fill(db, a, [0, 1, 2, 3, 4, 5, 6])
    fill(db, b, [6, 5, 4, 3, 2, 1, 0])  # outra ordem, outros ids, o mesmo cérebro
    db.commit()

    for audience in ("owner", "public"):
        text_a = brain.render_snapshot(db, a, audience=audience)
        assert text_a == brain.render_snapshot(db, b, audience=audience)
        assert brain.snapshot(db, a, audience=audience).hash == brain.snapshot(db, b, audience=audience).hash
        assert brain.snapshot_hash(text_a) == brain.snapshot(db, a, audience=audience).hash

    first = brain.snapshot(db, a)
    assert brain.snapshot(db, a).id == first.id  # o mesmo cérebro reaproveita a mesma linha
    db.commit()
    brain.learn(db, a, layer="identity", text="Domingo: fechado", key="hours.sun", source_type="owner", actor="agent")
    changed = brain.snapshot(db, a)
    assert changed.id != first.id and changed.hash != first.hash
    assert db.scalar(select(func.count()).select_from(BrainSnapshot).where(BrainSnapshot.workspace_id == a)) == 3


def test_public_snapshot_never_has_internal_facts_customers_routines_or_proposals(db, wid) -> None:
    fill(db, wid, list(range(7)))
    ws.add_facts(db, wid, "routines", ["Cobrar todo dia 5"], source="agent")
    learn(db, wid, "Atende delivery", source_type="inference", key="delivery.available")
    brain.note_gap(db, wid, key="hours.sun", question="Vocês abrem no domingo?", reason="playbook")
    db.commit()

    public = brain.render_snapshot(db, wid, audience="public")
    owner = brain.render_snapshot(db, wid, audience="owner")

    for secret in ("Margem de 30%", "Maria prefere sábado", "Cobrar todo dia 5", "Atende delivery", "domingo",
                   "Clientes", "Rotinas", "[hours.sat]"):
        assert secret not in public
    assert "Sábado: 9h às 13h" in public and "Aceita Pix" in public and "versão pública" in public
    assert "- Sábado: 9h às 13h [hours.sat]" in owner
    assert "## Clientes\n- Maria prefere sábado\n" in owner
    assert "## Para confirmar com o dono (ainda não valem)\n- Atende delivery (Identidade) [delivery.available]" in owner
    # O que falta junta o roteiro do ramo (sem ramo, o geral) e as lacunas anotadas, na ordem de perguntar (F1.2).
    assert (
        "## O que eu ainda não sei\n- Em poucas palavras, o que a empresa vende ou faz? [business.what]\n"
        "- Vocês abrem no domingo? [hours.sun]\n"
    ) in owner
    assert "Ramo: ainda não confirmado pelo dono (vale o roteiro geral)" in owner and "Ramo" not in public
    assert owner.endswith("\n") and "\n\n" not in owner


def test_empty_brain_snapshot_lists_every_layer_as_empty(db, wid) -> None:
    text = brain.render_snapshot(db, wid)
    assert text.splitlines()[0] == "# Cérebro da empresa (foto v1, versão do dono)"
    assert text.count("- (vazio)") == 5
    with pytest.raises(ValueError):
        brain.render_snapshot(db, wid, audience="todos")  # type: ignore[arg-type]


def test_freeze_for_thread_keeps_the_same_snapshot_for_the_whole_conversation(db, wid) -> None:
    learn(db, wid, "Aceita Pix", layer="finance")
    thread = AgentThread(id="thread-1", workspace_id=wid, title="Oi")
    db.add(thread)
    db.commit()

    frozen = brain.freeze_for_thread(db, thread)
    db.commit()
    learn(db, wid, "Aceita cartão", layer="finance")
    db.commit()

    assert thread.snapshot_id == frozen.id
    assert brain.freeze_for_thread(db, thread).id == frozen.id
    assert "Aceita cartão" not in brain.freeze_for_thread(db, thread).text

    other = make_company(db, email="outra@example.com").workspace_id
    foreign = brain.snapshot(db, other)
    thread.snapshot_id = foreign.id  # nunca deveria acontecer; mesmo assim, foto de outra empresa não serve
    refrozen = brain.freeze_for_thread(db, thread)
    assert refrozen.workspace_id == wid and "Aceita cartão" in refrozen.text


def test_gap_counts_reopen_and_stay_dismissed(db, wid) -> None:
    gap = brain.note_gap(db, wid, key="delivery.fee", question="Qual a taxa de entrega?", reason="playbook")
    assert (gap.occurrences, gap.status, gap.reason) == (1, "open", "playbook")
    gap.status = "answered"
    db.flush()
    assert brain.note_gap(db, wid, key="delivery.fee", question="Taxa?", reason="owner_chat").status == "open"
    gap.status = "dismissed"
    db.flush()
    assert brain.note_gap(db, wid, key="delivery.fee", question="Taxa?", reason="owner_chat").status == "dismissed"
    with pytest.raises(ValueError):
        brain.note_gap(db, wid, key="", question="?", reason="x")
    assert db.scalar(select(func.count()).select_from(BrainGap)) == 1


def test_fact_dict_has_every_field(db, wid) -> None:
    fact = learn(db, wid, "Sábado: 9h às 13h", key="hours.sat", evidence="disse no chat").fact
    data = brain.fact_dict(fact)
    assert set(data) == {
        "id", "layer", "key", "text", "source", "sourceRef", "evidence", "status", "visibility", "createdAt",
        "confirmedAt", "verifiedAt", "validTo", "supersededById",
    }
    assert data["evidence"] == "disse no chat" and data["validTo"] is None and data["verifiedAt"] is None


def test_account_lookup_never_comes_from_the_fact(db, wid) -> None:
    # Ler um fato de outra empresa pelo id dá o mesmo erro de "não existe".
    fact = learn(db, wid, "Aceita Pix", layer="finance").fact
    other = make_company(db, email="outra@example.com").workspace_id
    with pytest.raises(brain.FactNotFound):
        brain.get_current_fact(db, other, fact.id)
    with pytest.raises(brain.FactNotFound):
        brain.forget(db, other, fact.id)
    with pytest.raises(brain.FactNotFound):
        brain.get_current_fact(db, wid, 2**70)
    assert db.scalar(select(Account.workspace_id).where(Account.workspace_id == wid)) == wid
