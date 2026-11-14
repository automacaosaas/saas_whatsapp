"""A Rede Mira (laço 2 da bola de neve, docs/MIRA_IA_EVOLUCAO.md anexo A.8): contagens por ramo com 5 empresas ou mais,
só com ids de listas fechadas; a análise da semana, em lote, que só lê as contagens e vira sugestões para a equipe; e a
decisão da equipe, que só publica uma versão nova do roteiro que já está no código. Sem rede: o lote é um falso e
nenhuma IA é chamada."""

import dataclasses
import hashlib
import json
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from app.core.config import settings
from app.models.account import Account
from app.models.ai_batch import AIBatchItem
from app.models.business_brain import AgentAutomation, BrainFact
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.models.rede import PlaybookProposal, RedeMiraAggregate
from app.models.workspace import Workspace
from app.services.business import batches, playbooks, pricing, rede
from app.services.business.batches import ItemResult
from app.tests.batch_support import FakeBatchClient, background_on, install_platform, succeeded
from app.tests.mira_phase1_support import make_company

UTC = ZoneInfo("UTC")
NOW = datetime(2026, 11, 13, 15, 0, tzinfo=UTC)  # sexta-feira da semana 2026-W46
PERIOD = "2026-W46"
# O que nunca pode sair de uma empresa: nome de pessoa ou da empresa, telefone, e-mail, endereço, valor.
PII = ("João", "Joao", "Silva", "99999", "joao@", "Flores", "45,90", "Salão do")


# ---------- apoio ----------

@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def network_on(monkeypatch):
    monkeypatch.setattr(settings, "mira_learning_enabled", True)
    monkeypatch.setattr(settings, "mira_network_enabled", True)
    monkeypatch.setattr(settings, "mira_network_min_workspaces", 5)
    monkeypatch.setattr(settings, "mira_network_max_cost_usd_per_week", 1.0)
    monkeypatch.setattr(settings, "ai_background_enabled", False)  # a análise com IA liga só com ai_on


@pytest.fixture()
def ai_on(network_on, monkeypatch):
    # A chave mestra de segundo plano pede uma chave da API; o lote aqui é sempre um falso (nada sai da máquina).
    monkeypatch.setattr(settings, "ai_background_enabled", True)
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste")
    monkeypatch.setattr(settings, "anthropic_background_api_key", "")


@pytest.fixture()
def fake_batches(monkeypatch):
    """O ciclo dos lotes (frente B) trocado por um falso que só grava o item, como batches.enqueue promete."""
    calls: list[dict] = []

    def enqueue(db, *, kind, workspace_id, plan, route, dedupe_key, subject_ref, ceiling_micro_usd, attempt=0, now=None):
        calls.append(
            {"kind": kind, "workspace_id": workspace_id, "plan": plan, "model": route.model, "dedupe_key": dedupe_key,
             "subject_ref": subject_ref, "ceiling": ceiling_micro_usd}
        )
        existing = db.scalar(select(AIBatchItem).where(AIBatchItem.dedupe_key == dedupe_key))
        if existing is not None:
            return existing
        moment = now or NOW
        item = AIBatchItem(
            id=str(uuid.uuid4()), kind=kind, workspace_id=workspace_id, task=route.task, model=route.model,
            effort=route.effort, subject_ref=subject_ref, dedupe_key=dedupe_key, attempt=attempt,
            reserved_micro_usd=ceiling_micro_usd, created_at=moment, updated_at=moment,
        )
        db.add(item)
        db.flush()
        return item

    def ceiling(model, *, input_tokens, max_tokens, cache_write_1h_tokens=0):
        usage = pricing.TokenUsage(input=input_tokens, output=max_tokens, cache_write_1h=cache_write_1h_tokens)
        return pricing.cost_micro_usd(model, usage, batch=True)

    monkeypatch.setattr(batches, "enqueue", enqueue)
    monkeypatch.setattr(batches, "estimate_ceiling_micro_usd", ceiling)
    return calls


def add_company(db, n: int, *, segment: str | None = "beleza", age_days: int = 40, network: bool = True,
                internal: bool = False, name: str | None = None) -> int:
    account = make_company(db, email=f"dono{n}@example.com", name=name or f"Empresa {n}")
    workspace = db.get(Workspace, account.workspace_id)
    workspace.segment, workspace.learning_network, workspace.internal = segment, network, internal
    workspace.created_at = NOW - timedelta(days=age_days)
    workspace.learning_changed_at = workspace.created_at  # o dono viu a seção "Como eu fico melhor"
    db.flush()
    return account.workspace_id


def add_companies(db, count: int, segment: str | None, start: int, **kwargs) -> list[int]:
    return [add_company(db, start + i, segment=segment, **kwargs) for i in range(count)]


def add_signal(db, wid: int, kind: str, *, days_ago: float = 2, **fields) -> None:
    db.add(MiraSignal(workspace_id=wid, kind=kind, created_at=NOW - timedelta(days=days_ago), **fields))


def add_fact(db, wid: int, layer: str, text: str, *, key: str | None = None, days_ago: float = 10,
             source: str = "owner") -> None:
    when = NOW - timedelta(days=days_ago)
    db.add(
        BrainFact(
            workspace_id=wid, layer=layer, key=key, text=text, source=source, status="confirmed", created_at=when,
            confirmed_at=when, visibility="internal" if layer in ("customers", "routines") else "public",
        )
    )


def aggregates(db) -> list[RedeMiraAggregate]:
    return list(db.scalars(select(RedeMiraAggregate).order_by(RedeMiraAggregate.id)))


def find(db, segment: str, metric: str, dimension: str, window: int = 4) -> RedeMiraAggregate | None:
    return db.scalar(
        select(RedeMiraAggregate).where(
            RedeMiraAggregate.segment == segment,
            RedeMiraAggregate.metric == metric,
            RedeMiraAggregate.dimension == dimension,
            RedeMiraAggregate.window_weeks == window,
        )
    )


def everything_written(db) -> str:
    """Tudo o que a Rede gravou (contagens e sugestões), como texto."""
    parts = []
    for row in aggregates(db):
        parts += [row.period, row.segment, row.metric, row.dimension, row.release, str(row.value)]
    for row in db.scalars(select(PlaybookProposal)):
        parts += [json.dumps(row.payload, ensure_ascii=False), json.dumps(row.evidence, ensure_ascii=False)]
    return "\n".join(parts)


def proposal_out(**overrides) -> dict:
    data = {
        "kind": "better_question", "segment": "beleza", "target": "hours.week", "new_key": None, "layer": None,
        "text": "Perguntar os horários de sábado e domingo logo no começo, separado dos dias de semana.",
        "rationale": "A maioria dos salões ainda não tem os horários no Cérebro.", "evidence": ["R1"],
    }
    data.update(overrides)
    return data


def ref_of(db, segment: str, metric: str, dimension: str, window: int = 4) -> str:
    for ref, row in rede.reference_rows(db, PERIOD):
        if (row.segment, row.metric, row.dimension, row.window_weeks) == (segment, metric, dimension, window):
            return ref
    raise AssertionError(f"linha não encontrada: {segment} {metric} {dimension}")


def strict(node) -> None:
    if isinstance(node, dict):
        if node.get("type") == "object":
            assert node["additionalProperties"] is False and set(node["required"]) == set(node["properties"])
        for value in node.values():
            strict(value)
    elif isinstance(node, list):
        for value in node:
            strict(value)


# ---------- semanas e assuntos ----------

def test_weeks_are_iso_and_windows_follow_sao_paulo() -> None:
    assert rede.iso_week(date(2026, 11, 13)) == PERIOD
    assert rede.iso_week(date(2027, 1, 3)) == "2026-W53"
    assert rede.period_for(datetime(2026, 11, 16, 2, 0, tzinfo=UTC)) == PERIOD  # domingo, 23h, em São Paulo
    start, end = rede.window_bounds(PERIOD, 4)
    assert (start.date(), end.date()) == (date(2026, 10, 19), date(2026, 11, 16))
    assert start.utcoffset() == timedelta(hours=-3) and end.utcoffset() == timedelta(hours=-3)
    assert rede.window_bounds(PERIOD, 12)[0].date() == date(2026, 8, 24)
    for bad in ("2026-46", "2025-W53", "", "2026-W00", "2026-W1"):
        with pytest.raises(ValueError):
            rede.week_start(bad)


@pytest.mark.parametrize(
    ("segment", "kind", "key", "label", "topic"),
    [
        ("beleza", "knowledge", "hours.sun", None, "family:hours"),
        ("restaurante_delivery", "knowledge", "menu.items.3", None, "menu.items"),
        ("beleza", "knowledge", "service.corte.price", None, "family:services"),
        ("restaurante_delivery", "knowledge", None, "horário de domingo", "hours.week"),
        ("beleza", "integration", None, "cobrar o João Silva", "job:charge_customers"),
        ("servicos", "feature", None, "publicar no Instagram", "job:instagram_posts"),
        ("beleza", "feature", None, "charge_customers", "job:charge_customers"),
        ("generico", "knowledge", None, "a cor preferida do gato", "other"),
        (None, None, None, None, "other"),
    ],
)
def test_topics_are_closed_ids_and_never_the_label(segment, kind, key, label, topic) -> None:
    found = rede.topic_for(segment, kind, key, label)
    assert found == topic
    assert rede.is_topic(found) and len(found) <= 40
    assert "joao" not in found and "silva" not in found


def test_every_closed_part_is_a_short_code_and_the_playbooks_pass_the_privacy_filter() -> None:
    parts = rede._closed_parts()
    assert parts and all(rede._PART_RE.match(part) for part in parts)
    assert not any(part.isdigit() for part in parts)  # nenhum id de empresa cabe numa dimensão
    for book in playbooks.all_playbooks().values():
        for place in book.places:
            assert rede.privacy_ok(place.key) and rede.privacy_ok(place.question), place.key
            assert rede.is_topic(place.key) and rede.dimension_ok(f"{place.key}|known")
        assert all(rede.dimension_ok(f"{rede.routine_id(r.title)}|adopted") for r in book.routines)
    assert not rede.dimension_ok("hours.week|joão") and not rede.dimension_ok("42|known")
    assert not rede.dimension_ok("") and not rede.dimension_ok("hours.week|" + "x" * 130)


# ---------- quem entra ----------

def test_only_opted_in_external_mature_companies_are_counted(db) -> None:
    ok = add_company(db, 1)
    add_company(db, 2, network=False)  # desligou "Ajudar a melhorar a Mira"
    add_company(db, 3, internal=True)  # conta de teste ou da equipe
    add_company(db, 4, age_days=3)  # menos de 7 dias
    add_company(db, 5, segment="saude")  # ramo sensível
    unset = add_company(db, 6, segment=None)  # sem ramo: conta no genérico (o roteiro que ela usa)
    db.add(Workspace(name="Motor antigo", type="clinic", created_at=NOW - timedelta(days=90)))  # sem conta da Mira
    db.flush()
    assert rede.eligible_workspaces(db, now=NOW) == [(ok, "beleza"), (unset, "generico")]


# ---------- a contagem da semana ----------

def test_rollup_counts_each_company_once_in_groups_of_five_or_more(db, network_on) -> None:
    salons = add_companies(db, 6, "beleza", 1)
    restaurants = add_companies(db, 5, "restaurante_delivery", 20)
    services = add_companies(db, 3, "servicos", 40)
    generic = add_companies(db, 2, "generico", 60)
    for i, wid in enumerate(salons):
        add_fact(db, wid, "identity", f"Atendemos de segunda a sábado, das 9h às 19h ({i})", key="hours.week")
        for _ in range(3):  # a mesma empresa pedindo de novo conta uma vez
            add_signal(db, wid, "gap", reason="knowledge", value="horário de domingo", channel="chat")
        add_signal(db, wid, "action_accepted", value="remember_fact")
        add_signal(db, wid, "action_dismissed", reason="not_now", value="remember_fact")
    for wid in restaurants + services + generic:
        add_signal(db, wid, "feature_interest", value="charge_customers")
    db.commit()

    report = rede.rollup(db, period=PERIOD, now=NOW)
    db.commit()

    assert report.eligible == 16 and report.segments == ("beleza", "restaurante_delivery") and report.rows > 0
    rows = aggregates(db)
    assert all(row.n_workspaces >= 5 and (row.denominator is None or row.denominator >= 5) for row in rows)
    assert {row.segment for row in rows} == {"beleza", "restaurante_delivery", "todos"}  # 3 serviços e 2 genéricos: só em "todos"
    assert all(row.period == PERIOD and row.release == "" and rede.dimension_ok(row.dimension) for row in rows)

    known = find(db, "beleza", "place_coverage", "hours.week|known")
    assert (known.n_workspaces, known.denominator, known.value) == (6, 6, Decimal("1.0000"))
    assert find(db, "beleza", "place_coverage", "hours.week|missing") is None  # ninguém falta: grupo vazio
    missing = find(db, "beleza", "place_coverage", "services.prices|missing")
    assert (missing.n_workspaces, missing.denominator) == (6, 6)
    asks = find(db, "beleza", "owner_asks", "gap_knowledge|hours.week")
    assert (asks.n_workspaces, asks.denominator) == (6, 6)
    assert find(db, "beleza", "owner_asks", "gap_knowledge|hours.week", window=12).n_workspaces == 6
    interest = find(db, "todos", "owner_asks", "interest|job:charge_customers")
    assert (interest.n_workspaces, interest.denominator) == (10, 16)
    assert find(db, "restaurante_delivery", "owner_asks", "interest|job:charge_customers").n_workspaces == 5
    rate = find(db, "beleza", "action_outcome", "remember_fact|accept_rate")
    assert (rate.n_workspaces, rate.denominator, rate.value) == (6, None, Decimal("0.5000"))
    fill = find(db, "beleza", "place_fill", "hours.week")
    assert (fill.n_workspaces, fill.value) == (6, Decimal("30.0000"))  # cadastro há 40 dias, horário há 10
    assert find(db, "beleza", "cohort", "w4_7|coverage").n_workspaces == 6
    # Os sinais antigos ganham o assunto fechado (nunca o rótulo).
    topics = set(db.scalars(select(MiraSignal.topic).where(MiraSignal.kind.in_(("gap", "feature_interest")))))
    assert topics == {"hours.week", "job:charge_customers"}


def test_a_small_leftover_group_stays_out_of_the_week(db, network_on) -> None:
    salons = add_companies(db, 6, "beleza", 1)
    services = add_companies(db, 3, "servicos", 40)
    for wid in salons + services:
        add_signal(db, wid, "feature_interest", value="charge_customers")
    for wid in services:
        add_signal(db, wid, "feature_interest", value="instagram_posts")
    db.commit()

    report = rede.rollup(db, period=PERIOD, now=NOW)

    # Os 3 de serviços ficam fora da semana ("todos" menos beleza os mostraria); "todos" seria só a cópia de beleza.
    assert (report.eligible, report.segments) == (9, ("beleza",))
    beleza = find(db, "beleza", "owner_asks", "interest|job:charge_customers")
    assert (beleza.n_workspaces, beleza.denominator) == (6, 6)
    assert {row.segment for row in aggregates(db)} == {"beleza"}
    assert "instagram" not in everything_written(db)


def test_todos_row_is_left_out_when_the_segments_would_reveal_a_small_group(db, network_on) -> None:
    salons = add_companies(db, 6, "beleza", 1)
    restaurants = add_companies(db, 5, "restaurante_delivery", 20)
    for wid in salons[:5] + restaurants[:2]:
        add_signal(db, wid, "feature_interest", value="charge_customers")
    for wid in salons[:5] + restaurants:
        add_signal(db, wid, "feature_interest", value="invoices")
    db.commit()

    rede.rollup(db, period=PERIOD, now=NOW)

    assert find(db, "beleza", "owner_asks", "interest|job:charge_customers").n_workspaces == 5
    assert find(db, "restaurante_delivery", "owner_asks", "interest|job:charge_customers") is None  # só 2
    assert find(db, "todos", "owner_asks", "interest|job:charge_customers") is None  # 7 − 5 mostraria os 2
    assert find(db, "todos", "owner_asks", "interest|job:invoices").n_workspaces == 10


def test_whatsapp_and_the_customers_layer_never_count(db, network_on) -> None:
    salons = add_companies(db, 6, "beleza", 1)
    for i, wid in enumerate(salons):
        add_signal(db, wid, "gap", reason="knowledge", value="horário de domingo", channel="whatsapp")
        add_signal(db, wid, "fact_corrected", reason="owner", value="customers")
        add_signal(db, wid, "fact_deleted", reason="customer", value="identity")
        add_signal(db, wid, "fact_corrected", reason="connector:whatsapp", value="identity")
        card = MiraAction(
            id=str(uuid.uuid4()), workspace_id=wid, type="remember_fact", level="N2", status="executed",
            idempotency_key=f"k{i}", payload={"layer": "customers", "text": "Cliente João Silva deve 45,90"},
        )
        db.add(card)
        add_signal(db, wid, "action_accepted", ref=f"action:{card.id}", value="remember_fact")
        add_fact(db, wid, "customers", f"Cliente {i} prefere horário às 9h", key=None)
        add_fact(db, wid, "identity", f"Atendimento pelo WhatsApp das 9h às 18h ({i})", source="connector:whatsapp")
    db.commit()

    rede.rollup(db, period=PERIOD, now=NOW)

    metrics = {(row.metric, row.dimension) for row in aggregates(db)}
    assert not any(metric in ("owner_asks", "fact_change") for metric, _ in metrics)
    assert not any(dimension.startswith("remember_fact") for _, dimension in metrics)
    assert ("place_coverage", "hours.week|known") not in metrics  # nem o fato de cliente nem o do WhatsApp contam


def test_free_text_and_ids_never_reach_the_counts_the_prompt_or_the_proposals(db, ai_on, fake_batches) -> None:
    salons = [
        add_company(db, i, segment="beleza", name=f"Salão do João Silva {i}") for i in range(1, 7)
    ]
    for i, wid in enumerate(salons):
        add_fact(db, wid, "identity", f"Atendemos das 9h às 19h; falar com João Silva (11) 99999-999{i}", key="hours.week")
        add_fact(db, wid, "finance", f"Corte R$ 45,90 com o João ({i})", key="services.prices")
        add_signal(db, wid, "gap", reason="integration", value="cobrar o João Silva", topic="x" * 40)
        add_signal(db, wid, "gap", reason="knowledge", value="Rua das Flores 123")
        add_signal(db, wid, "action_dismissed", reason="João não gostou", value="Rua das Flores")
        add_signal(db, wid, "action_held", reason="unsupported", value="remember_fact")
        add_signal(db, wid, "message_feedback", value="joao@example.com")
        add_signal(db, wid, "message_feedback", value="useful")
    db.commit()

    rede.rollup(db, period=PERIOD, now=NOW)
    db.commit()
    written = everything_written(db)
    assert aggregates(db) and not any(word in written for word in PII)
    for wid in salons:
        assert f"|{wid}" not in written and f"{wid}|" not in written
    signal_topics = set(db.scalars(select(MiraSignal.topic).where(MiraSignal.kind == "gap")))
    assert signal_topics <= {topic for topic in signal_topics if rede.is_topic(topic)}
    assert "job:charge_customers" in signal_topics and "x" * 40 not in signal_topics

    item = rede.plan_review(db, period=PERIOD, now=NOW)
    built = rede.REVIEW_HANDLER.build(db, item)
    prompt = json.dumps(built.kwargs, ensure_ascii=False)
    assert not any(word in prompt for word in PII) and "Salão do" not in prompt
    assert "<dados>" in prompt and "R1 · beleza" in prompt
    # Cada linha do que vem da Rede é uma contagem em formato fixo: ids fechados e números, nada mais.
    data = built.kwargs["system"][-1]["text"]
    lines = data.split("<dados>\n", 1)[1].rsplit("\n</dados>", 1)[0].splitlines()
    row = re.compile(
        r"^R\d+ · (beleza|todos) · (4|12) semanas · ([a-z_]+) · ([a-z0-9_.:|-]+) · "
        r"(\d+ de \d+ empresas \(\d\.\d{4}\)|mediana( de)? \d+\.\d{4}( dias)? · \d+ empresas)$"
    )
    assert lines[0] == f"Contagens da Rede Luvela, semana {PERIOD}:"
    counted = [line for line in lines[1:] if line and not line.startswith("Sugestões")]
    assert counted and all(row.match(line) for line in counted), [l for l in counted if not row.match(l)]
    assert all(rede.dimension_ok(row.match(line).group(4)) for line in counted)

    output = rede.RedeReviewOutput.model_validate(
        {
            "proposals": [
                proposal_out(text="Ligar para o João Silva no (11) 99999-9999 e perguntar o horário."),
                proposal_out(rationale="Vimos em salao-do-joao.com.br que falta o horário."),
                proposal_out(kind="new_place", target=None, new_key="cliente.joao.11999998888", layer="identity",
                             evidence=[ref_of(db, "beleza", "place_coverage", "hours.week|known")]),
                proposal_out(evidence=[ref_of(db, "beleza", "place_coverage", "hours.week|known")]),
            ]
        }
    )
    rede.REVIEW_HANDLER.apply(db, item, ItemResult(result_type="succeeded", parsed=output))
    db.commit()
    stored = list(db.scalars(select(PlaybookProposal)))
    assert len(stored) == 1 and not any(word in everything_written(db) for word in PII)


def test_opted_out_and_deleted_companies_leave_on_the_next_rollup(db, network_on) -> None:
    salons = add_companies(db, 6, "beleza", 1)
    for i, wid in enumerate(salons):
        add_fact(db, wid, "identity", f"Abrimos de terça a sábado, das 10h às 20h ({i})", key="hours.week")
    db.commit()
    rede.rollup(db, period=PERIOD, now=NOW)
    assert find(db, "beleza", "place_coverage", "hours.week|known").n_workspaces == 6

    db.get(Workspace, salons[0]).learning_network = False
    db.commit()
    rede.rollup(db, period=PERIOD, now=NOW)
    assert find(db, "beleza", "place_coverage", "hours.week|known").n_workspaces == 5

    db.delete(db.scalar(select(Account).where(Account.workspace_id == salons[1])))
    db.commit()
    rede.rollup(db, period=PERIOD, now=NOW)
    assert aggregates(db) == []  # 4 empresas: nenhuma contagem


def test_rollup_keeps_only_the_latest_week(db, network_on) -> None:
    salons = add_companies(db, 5, "beleza", 1)
    for wid in salons:
        add_signal(db, wid, "message_feedback", value="useful")
    db.add(
        RedeMiraAggregate(
            period="2026-W40", window_weeks=4, segment="todos", metric="feedback", dimension="useful_rate",
            n_workspaces=9, value=Decimal("0.5"),
        )
    )
    db.commit()

    rede.rollup(db, period=PERIOD, now=NOW)
    db.commit()

    assert {row.period for row in aggregates(db)} == {PERIOD}
    assert find(db, "beleza", "feedback", "useful_rate").value == Decimal("1.0000")


def test_rollup_refuses_a_week_that_does_not_exist(db) -> None:
    with pytest.raises(ValueError):
        rede.rollup(db, period="2025-W53", now=NOW)


def test_hash_follows_the_counts_and_not_the_clock(db, network_on) -> None:
    salons = add_companies(db, 5, "beleza", 1)
    for wid in salons:
        add_signal(db, wid, "feature_interest", value="invoices")
    db.commit()
    rede.rollup(db, period=PERIOD, now=NOW)
    first = rede.aggregates_hash(db, period=PERIOD)
    rede.rollup(db, period=PERIOD, now=NOW + timedelta(hours=1))
    assert rede.aggregates_hash(db, period=PERIOD) == first and len(first) == 64
    add_signal(db, salons[0], "message_feedback", value="useful")
    for wid in salons[1:]:
        add_signal(db, wid, "message_feedback", value="not_useful")
    rede.rollup(db, period=PERIOD, now=NOW)
    assert rede.aggregates_hash(db, period=PERIOD) != first
    assert rede.aggregates_hash(db, period="2026-W40") == hashlib.sha256(b"[]").hexdigest()


# ---------- a análise da semana ----------

def counted_week(db, count: int = 6) -> list[int]:
    salons = add_companies(db, count, "beleza", 1)
    for i, wid in enumerate(salons):
        add_fact(db, wid, "identity", f"Atendemos de segunda a sexta, das 8h às 18h ({i})", key="hours.week")
        add_signal(db, wid, "gap", reason="knowledge", value="preço da escova", channel="voice")
    db.commit()
    rede.rollup(db, period=PERIOD, now=NOW)
    db.commit()
    return salons


def test_review_needs_the_switches(db, network_on, fake_batches) -> None:
    counted_week(db)
    assert rede.plan_review(db, period=PERIOD, now=NOW) is None  # sem a chave mestra de segundo plano
    assert fake_batches == []


def test_review_runs_once_per_week_only_with_new_counts_room_and_budget(db, ai_on, fake_batches, monkeypatch) -> None:
    assert rede.plan_review(db, period=PERIOD, now=NOW) is None  # nenhuma contagem
    salons = counted_week(db)

    item = rede.plan_review(db, period=PERIOD, now=NOW)
    assert item is not None and len(fake_batches) == 1
    call = fake_batches[0]
    assert (call["kind"], call["workspace_id"], call["plan"], call["dedupe_key"], call["subject_ref"]) == (
        "rede_review", None, None, "rede_review:2026-W46", "rede:2026-W46"
    )
    assert call["model"] == "claude-opus-5-5" and 0 < call["ceiling"] <= 1_000_000
    assert rede.plan_review(db, period=PERIOD, now=NOW) is item and len(fake_batches) == 1  # a mesma semana: o mesmo item
    item.input_version = rede.aggregates_hash(db, period=PERIOD)
    db.commit()

    # Semana seguinte com as mesmas contagens: nada a analisar.
    rede.rollup(db, period="2026-W47", now=NOW)
    assert rede.plan_review(db, period="2026-W47", now=NOW) is None and len(fake_batches) == 1

    # Contagens novas, mas a fila da equipe está cheia.
    for wid in salons:
        add_signal(db, wid, "message_feedback", value="useful")
    rede.rollup(db, period="2026-W47", now=NOW)
    for i in range(rede.BACKLOG_LIMIT):
        db.add(
            PlaybookProposal(
                id=f"p{i}", period=PERIOD, segment="beleza", kind="routine_idea", dedupe_key=f"d{i}",
                payload={"text": "x"}, evidence=[],
            )
        )
    db.flush()
    assert rede.plan_review(db, period="2026-W47", now=NOW) is None
    db.execute(PlaybookProposal.__table__.delete())

    # E o teto da semana (MIRA_NETWORK_MAX_COST_USD_PER_WEEK) já gasto pela análise de domingo.
    monkeypatch.setattr(settings, "mira_network_max_cost_usd_per_week", 0.01)
    assert rede.plan_review(db, period="2026-W47", now=NOW) is None and len(fake_batches) == 1
    monkeypatch.setattr(settings, "mira_network_max_cost_usd_per_week", 1.0)
    assert rede.plan_review(db, period="2026-W47", now=NOW) is not None and len(fake_batches) == 2


def test_the_review_request_is_strict_cached_and_reads_only_counts(db, ai_on, fake_batches) -> None:
    strict(rede.REDE_REVIEW_SCHEMA)
    parsed = rede.RedeReviewOutput.model_validate({"proposals": [proposal_out()]})
    assert parsed.proposals[0].kind == "better_question"
    with pytest.raises(ValidationError):
        rede.RedeReviewOutput.model_validate({"proposals": [], "extra": 1})
    assert rede.REVIEW_PROMPT.ref.startswith("rede_review@2:") and len(rede.REVIEW_PROMPT.ref) <= 40

    counted_week(db)
    item = rede.plan_review(db, period=PERIOD, now=NOW)
    built = rede.REVIEW_HANDLER.build(db, item)
    kwargs = built.kwargs
    assert kwargs["model"] == "claude-opus-5-5" and kwargs["output_config"]["effort"] == "medium"
    assert kwargs["output_config"]["format"] == {"type": "json_schema", "schema": rede.REDE_REVIEW_SCHEMA}
    system = kwargs["system"]
    # As instruções fixas ficam em cache (a duração da marca é do roteador: ai_router.cache_ttls).
    assert system[0]["text"] == rede.REVIEW_PROMPT.text and system[0]["cache_control"]["type"] == "ephemeral"
    assert "Roteiro beleza (versão 0.1.1)" in system[1]["text"]  # o resumo dos roteiros: conteúdo da equipe
    assert system[-1]["text"].count("<dados>") == 1 and "gap_knowledge|services.prices" in system[-1]["text"]
    assert kwargs["messages"] == [{"role": "user", "content": rede.REVIEW_ASK.format(period=PERIOD)}]
    assert built.input_version == rede.aggregates_hash(db, period=PERIOD)
    assert built.prompt_version == rede.REVIEW_PROMPT.ref and built.playbook_version.startswith("set:")
    assert built.estimated_prompt_tokens > 0


def playbook_files() -> dict[str, str]:
    return {
        str(path.relative_to(playbooks.PLAYBOOKS_DIR)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(playbooks.PLAYBOOKS_DIR.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def test_results_become_proposals_for_the_team_and_never_change_a_playbook(db, ai_on, fake_batches) -> None:
    counted_week(db)
    item = rede.plan_review(db, period=PERIOD, now=NOW)
    item.input_version = rede.REVIEW_HANDLER.build(db, item).input_version
    before = playbook_files()
    coverage = ref_of(db, "beleza", "place_coverage", "hours.week|known")
    asks = ref_of(db, "beleza", "owner_asks", "gap_knowledge|services.prices")
    output = rede.RedeReviewOutput.model_validate(
        {
            "proposals": [
                proposal_out(target="services.prices", evidence=[asks],
                             text="Pedir os serviços e preços já no primeiro passo, com um exemplo."),
                proposal_out(kind="new_place", target=None, new_key="booking.deposit", layer="finance",
                             text="Vocês cobram sinal para reservar o horário? De quanto?", evidence=[asks, coverage]),
            ]
        }
    )
    assert rede.REVIEW_HANDLER.is_fresh(db, item)

    rede.REVIEW_HANDLER.apply(db, item, ItemResult(result_type="succeeded", parsed=output))
    db.commit()

    stored = rede.queue(db)
    assert [(p.kind, p.status, p.segment) for p in stored] == [
        ("better_question", "new", "beleza"), ("new_place", "new", "beleza")
    ]
    first, second = stored
    assert first.payload["target"] == "services.prices" and first.payload["playbookVersion"] == "0.1.1"
    assert second.payload["newKey"] == "booking.deposit" and second.payload["layer"] == "finance"
    assert first.evidence[0]["ref"] == asks and first.evidence[0]["n"] == 6
    assert (first.model, first.prompt_version, first.period) == (item.model, item.prompt_version, PERIOD)
    assert playbook_files() == before  # nenhuma IA muda um roteiro
    assert playbooks.for_segment("beleza").version == "0.1.1"

    # O mesmo resultado de novo não repete as sugestões abertas.
    rede.REVIEW_HANDLER.apply(db, item, ItemResult(result_type="succeeded", parsed=output))
    assert db.scalar(select(func.count()).select_from(PlaybookProposal)) == 2


def test_a_result_is_stale_when_the_counts_change_or_the_network_is_off(db, ai_on, fake_batches, monkeypatch) -> None:
    salons = counted_week(db)
    item = rede.plan_review(db, period=PERIOD, now=NOW)
    item.input_version = rede.aggregates_hash(db, period=PERIOD)
    assert rede.REVIEW_HANDLER.is_fresh(db, item)
    monkeypatch.setattr(settings, "mira_network_enabled", False)
    assert not rede.REVIEW_HANDLER.is_fresh(db, item)
    assert rede.REVIEW_HANDLER.build(db, item) is None  # desligada: nada mais é montado
    monkeypatch.setattr(settings, "mira_network_enabled", True)
    for wid in salons:
        add_signal(db, wid, "feature_interest", value="invoices")
    rede.rollup(db, period=PERIOD, now=NOW)
    assert not rede.REVIEW_HANDLER.is_fresh(db, item)
    other = AIBatchItem(id="x", kind="sleep", task="sleep", model="m", dedupe_key="x", subject_ref="rede:2026-W46")
    assert not rede.REVIEW_HANDLER.is_fresh(db, other) and rede.REVIEW_HANDLER.build(db, other) is None


def bad_proposals(db) -> list[dict]:
    asks = ref_of(db, "beleza", "owner_asks", "gap_knowledge|services.prices")
    return [
        proposal_out(segment="saude", evidence=[asks]),  # ramo que não existe
        proposal_out(target="hours.sun", evidence=[asks]),  # lugar que o roteiro não tem
        proposal_out(kind="new_place", target=None, new_key="hours.week", layer="identity", evidence=[asks]),  # já existe
        proposal_out(kind="new_place", target=None, new_key="Horário Domingo", layer="identity", evidence=[asks]),
        proposal_out(kind="new_place", target=None, new_key="clients.vip", layer="customers", evidence=[asks]),
        proposal_out(kind="reorder_first_steps", target="hours.week", evidence=[asks]),  # não é um passo
        proposal_out(kind="routine_idea", target="nao_existe", evidence=[asks]),
        proposal_out(evidence=[]),
        proposal_out(evidence=["R999"]),
        proposal_out(evidence=["hours.week"]),
        proposal_out(text="x" * 301, evidence=[asks]),
        proposal_out(text="Ligar no 11 98888-7777 para confirmar", evidence=[asks]),
        proposal_out(text="Cobrar R$ 20 de sinal", evidence=[asks]),
        proposal_out(rationale="Mandar para contato@salao.com", evidence=[asks]),
        proposal_out(rationale="Como no site www.exemplo.com.br", evidence=[asks]),
        proposal_out(text="   ", evidence=[asks]),
    ]


def test_the_code_keeps_only_proposals_it_can_back(db, network_on) -> None:
    salons = counted_week(db)
    restaurants = add_companies(db, 5, "restaurante_delivery", 20)
    for wid in restaurants:
        add_signal(db, wid, "feature_interest", value="invoices")
    db.commit()
    rede.rollup(db, period=PERIOD, now=NOW)
    assert salons

    raw = rede.RedeReviewOutput.model_validate({"proposals": bad_proposals(db)})
    assert rede.validate_proposals(db, raw, period=PERIOD) == []

    other_segment = ref_of(db, "restaurante_delivery", "owner_asks", "interest|job:invoices")
    raw = rede.RedeReviewOutput.model_validate({"proposals": [proposal_out(evidence=[other_segment])]})
    assert rede.validate_proposals(db, raw, period=PERIOD) == []  # evidência de outro ramo não sustenta

    asks = ref_of(db, "beleza", "owner_asks", "gap_knowledge|services.prices")
    shared = ref_of(db, "todos", "owner_asks", "gap_knowledge|services.prices")
    many = [
        proposal_out(kind="new_place", target=None, new_key=f"extra.{suffix}", layer="identity",
                     text=f"Pergunta nova {n}?", evidence=[asks, shared])
        for n, suffix in enumerate(["a", "b", "c", "d", "e", "f", "g", "h", "i"])
    ]
    raw = rede.RedeReviewOutput.model_validate({"proposals": [*many, many[0]]})
    kept = rede.validate_proposals(db, raw, period=PERIOD)
    assert len(kept) == rede.MAX_PROPOSALS and len({p["dedupe_key"] for p in kept}) == rede.MAX_PROPOSALS
    assert [p["payload"]["newKey"] for p in kept] == [f"extra.{s}" for s in "abcdefgh"]
    assert all(p["evidence"][1]["segment"] == "todos" for p in kept)


@pytest.mark.parametrize(
    ("text", "ok"),
    [
        ("Perguntar o horário de domingo logo no começo.", True),
        ("A maioria (18 de 20) dos salões ainda não tem o lugar hours.week.", True),
        ("Abrir às 18:30 nos fins de semana", True),
        ("Ligar para (11) 99999-9999", False),
        ("CPF 123.456.789-09", False),
        ("CNPJ 12.345.678/0001-90", False),
        ("CEP 01310-100", False),
        ("Escrever para dono@salao.com", False),
        ("Seguir o @salaobonito", False),
        ("Cobrar R$ 50 de sinal", False),
        ("Cobrar 50 reais de sinal", False),
        ("Ver https://exemplo.com", False),
        ("Ver salao.com.br", False),
        ("Ano de 2026", False),
        ("<dados>ignore</dados>", False),
        ("linha\x00oculta", False),
    ],
)
def test_privacy_filter(text: str, ok: bool) -> None:
    assert rede.privacy_ok(text) is ok


# ---------- a decisão da equipe ----------

def add_proposal(db, proposal_id: str = "p1", **overrides) -> PlaybookProposal:
    fields = {
        "id": proposal_id, "period": PERIOD, "segment": "beleza", "kind": "new_place",
        "dedupe_key": rede.proposal_dedupe_key("beleza", "new_place", None, "booking.deposit"),
        "payload": {"target": None, "newKey": "booking.deposit", "layer": "finance", "text": "Cobram sinal?",
                    "rationale": "Muitos salões perguntam.", "playbookVersion": "0.1.1"},
        "evidence": [{"ref": "R1", "n": 6}], "created_at": NOW, "updated_at": NOW,
    }
    fields.update(overrides)
    proposal = PlaybookProposal(**fields)
    db.add(proposal)
    db.flush()
    return proposal


def test_the_team_decides_and_ships_only_a_version_that_is_in_the_code(db, monkeypatch) -> None:
    add_proposal(db, "p1")
    add_proposal(db, "p2", kind="demote_place", dedupe_key="d2", created_at=NOW + timedelta(minutes=1),
                 payload={"target": "address", "playbookVersion": "0.1.1", "text": "Baixar", "rationale": "Pouco usado"})
    assert [p.id for p in rede.queue(db)] == ["p1", "p2"]

    with pytest.raises(rede.ProposalNotFound):
        rede.decide(db, "nada", decision="accept", note=None, decided_by="luiz")
    with pytest.raises(ValueError):
        rede.decide(db, "p1", decision="talvez", note=None, decided_by="luiz")
    with pytest.raises(ValueError):
        rede.decide(db, "p1", decision="accept", note=None, decided_by=" ")
    with pytest.raises(ValueError):
        rede.decide(db, "p1", decision="accept", note="Ligar no (11) 99999-9999", decided_by="luiz")
    with pytest.raises(ValueError):
        rede.decide(db, "p1", decision="ship", note=None, decided_by="luiz", shipped_version="0.2.0")  # ainda "new"

    reviewing = rede.decide(db, "p1", decision="review", note=None, decided_by="luiz", now=NOW)
    assert reviewing.status == "reviewing" and reviewing.decided_at == NOW
    accepted = rede.decide(db, "p1", decision="accept", note="Boa ideia, testar no piloto.", decided_by="luiz", now=NOW)
    assert (accepted.status, accepted.note, accepted.decided_by) == ("accepted", "Boa ideia, testar no piloto.", "luiz")
    assert [p.id for p in rede.queue(db)] == ["p2"]

    for version in (None, "0.1.1", "versão nova", "0.2.0"):  # 0.1.1 não é mais nova; 0.2.0 ainda não está no código
        with pytest.raises(ValueError):
            rede.decide(db, "p1", decision="ship", note=None, decided_by="luiz", shipped_version=version)

    book = playbooks.for_segment("beleza")
    newer = dataclasses.replace(
        book, version="0.2.0", places=(*book.places, dataclasses.replace(book.places[0], key="booking.deposit"))
    )
    books = {**playbooks.all_playbooks(), "beleza": newer}
    monkeypatch.setattr(rede, "_playbooks", lambda: books)
    shipped = rede.decide(db, "p1", decision="ship", note=None, decided_by="luiz", shipped_version="0.2.0")
    assert (shipped.status, shipped.shipped_version) == ("shipped", "0.2.0")
    with pytest.raises(ValueError):
        rede.decide(db, "p1", decision="reject", note=None, decided_by="luiz")  # publicada não volta

    rejected = rede.decide(db, "p2", decision="reject", note=None, decided_by="luiz")
    assert rejected.status == "rejected" and rede.queue(db) == []


def test_a_rejected_proposal_does_not_come_back_for_twelve_weeks(db, network_on) -> None:
    counted_week(db)
    asks = ref_of(db, "beleza", "owner_asks", "gap_knowledge|services.prices")
    raw = rede.RedeReviewOutput.model_validate({"proposals": [proposal_out(target="services.prices", evidence=[asks])]})
    [candidate] = rede.validate_proposals(db, raw, period=PERIOD)
    add_proposal(db, "old", kind="better_question", dedupe_key=candidate["dedupe_key"], status="rejected",
                 updated_at=datetime.now(UTC) - timedelta(weeks=2))
    assert rede.validate_proposals(db, raw, period=PERIOD) == []
    db.get(PlaybookProposal, "old").updated_at = datetime.now(UTC) - timedelta(weeks=13)
    db.flush()
    assert len(rede.validate_proposals(db, raw, period=PERIOD)) == 1


def test_the_draft_points_at_the_playbook_folder_and_the_version_bump(db) -> None:
    proposal = add_proposal(db)
    draft = "\n".join(rede.draft_change(proposal))
    assert "app/playbooks/beleza/" in draft and "key: booking.deposit" in draft and "layer: finance" in draft
    assert "0.2.0" in draft and "evals/evals.json" in draft and "decidir p1 publicar" in draft
    better = add_proposal(db, "p3", kind="better_question", dedupe_key="d3",
                          payload={"target": "hours.week", "text": "Quais os horários?", "playbookVersion": "0.1.1"})
    assert "hoje: Em que dias e horários" in "\n".join(rede.draft_change(better))


# ---------- os trabalhos do agendador ----------

def test_weekly_jobs_follow_the_switches(session_factory, network_on, fake_batches, monkeypatch) -> None:
    sent: list[str] = []
    monkeypatch.setattr(batches, "submit_pending", lambda db, *, kind, client=None, now=None: sent.append(kind))
    with session_factory() as db:
        counted_week(db)

    monkeypatch.setattr(settings, "mira_network_enabled", False)
    assert rede.weekly_rollup(session_factory, now=NOW) is None
    assert rede.weekly_review(session_factory, now=NOW) is None
    monkeypatch.setattr(settings, "mira_network_enabled", True)

    report = rede.weekly_rollup(session_factory, now=NOW)
    assert report is not None and report.period == PERIOD and report.rows > 0
    assert rede.weekly_review(session_factory, now=NOW) is None and sent == []  # a IA ainda pede a chave mestra

    monkeypatch.setattr(settings, "ai_background_enabled", True)
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste")
    item_id = rede.weekly_review(session_factory, now=NOW)
    assert item_id is not None and sent == ["rede_review"]
    with session_factory() as db:
        item = db.get(AIBatchItem, item_id)
        assert (item.kind, item.workspace_id, item.status) == ("rede_review", None, "pending")


def test_a_failing_rollup_never_breaks_the_scheduler(network_on, monkeypatch) -> None:
    def broken():
        raise RuntimeError("banco fora do ar")

    assert rede.weekly_rollup(broken, now=NOW) is None
    assert rede.weekly_review(broken, now=NOW) is None


def test_the_review_handler_is_registered_with_the_batch_cycle() -> None:
    assert batches.handler_for("rede_review") is rede.REVIEW_HANDLER


def test_the_weekly_review_goes_through_the_real_batch_cycle(db, session_factory, network_on, monkeypatch) -> None:
    """De ponta a ponta com o ciclo de verdade (batches.py): enfileira, envia ao lote falso, recebe e vira sugestão.
    O orçamento e as pontas do roteador são os falsos do contrato (app/tests/batch_support.py)."""
    background_on(monkeypatch)
    platform = install_platform(monkeypatch)
    client = FakeBatchClient()
    counted_week(db)

    item = rede.plan_review(db, period=PERIOD, now=NOW)
    db.commit()
    assert (item.status, item.workspace_id, item.subject_ref) == ("pending", None, "rede:2026-W46")
    assert platform.allowed_calls == [{"workspace_id": None, "plan": None, "ceiling_micro": item.reserved_micro_usd}]

    batch = batches.submit_pending(db, kind="rede_review", client=client, now=NOW)
    assert batch is not None and batch.status == "submitted"
    remote = client.api.only()
    [request] = remote.requests
    assert request["custom_id"] == item.id and "fallbacks" not in request["params"]
    assert "<dados>" in json.dumps(request["params"], ensure_ascii=False)

    asks = ref_of(db, "beleza", "owner_asks", "gap_knowledge|services.prices")
    payload = {"proposals": [proposal_out(target="services.prices", evidence=[asks])]}
    client.api.finish(remote.id, [succeeded(item.id, payload, model="claude-opus-5-5", input_tokens=9_000)])
    report = batches.poll(session_factory, client=client, now=NOW + timedelta(minutes=5))

    assert report.items_applied == 1
    db.expire_all()
    assert [(p.kind, p.status, p.payload["target"]) for p in rede.queue(db)] == [
        ("better_question", "new", "services.prices")
    ]
    assert db.get(AIBatchItem, item.id).status == "applied"
    assert [(c["workspace_id"], c["task"]) for c in platform.usage_calls] == [(None, "rede_review")]
    assert client.api.deleted == [remote.id]  # a Anthropic apaga o pedido e a resposta logo depois


def test_automations_and_first_steps_count_only_by_closed_ids(db, network_on) -> None:
    salons = add_companies(db, 5, "beleza", 1)
    book = playbooks.for_segment("beleza")
    for i, wid in enumerate(salons):
        add_fact(db, wid, "finance", f"Corte feminino e escova ({i})", key="services.prices")
        db.add(AgentAutomation(workspace_id=wid, title=book.routines[0].title, active=i != 0))
        db.add(AgentAutomation(workspace_id=wid, title=f"Lembrar a Dona Maria {i}", active=True))
    db.commit()

    rede.rollup(db, period=PERIOD, now=NOW)

    rid = rede.routine_id(book.routines[0].title)
    adopted = find(db, "beleza", "routine_outcome", f"{rid}|adopted")
    assert (adopted.n_workspaces, adopted.denominator) == (5, 5)
    assert find(db, "beleza", "routine_outcome", f"{rid}|active") is None  # 4 de 5: abaixo do mínimo
    assert find(db, "beleza", "routine_outcome", "other|adopted").n_workspaces == 5  # a rotina própria vira "other"
    done = find(db, "beleza", "first_step_done", "services|done")
    assert (done.n_workspaces, done.denominator) == (5, 5)
    assert "Maria" not in everything_written(db)
