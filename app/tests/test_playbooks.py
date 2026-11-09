"""Roteiros por ramo (F1.2): formato aberto Agent Skills, conferido por inteiro, e os cenários que dá para dar nota por
código (o que falta para cada trabalho) rodando de verdade contra o cálculo do sistema."""

import json
import shutil
from pathlib import Path

import pytest
import yaml

from app.services.business import actions, brain, company, playbooks, requirements
from app.tests.mira_phase1_support import make_company

PLAYBOOK_DIRS = sorted(p for p in playbooks.PLAYBOOKS_DIR.iterdir() if p.is_dir() and (p / "SKILL.md").exists())


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


def test_there_is_one_playbook_per_segment_with_the_folder_named_after_it() -> None:
    found = playbooks.all_playbooks()
    assert set(found) == set(company.SEGMENTS)
    assert sorted(p.name for p in PLAYBOOK_DIRS) == sorted(playbooks.folder_for(s) for s in company.SEGMENTS)
    for segment, playbook in found.items():
        assert playbook.name == playbook.path.name == playbooks.folder_for(segment)
        assert playbook.label == company.SEGMENT_LABELS[segment]


@pytest.mark.parametrize("path", PLAYBOOK_DIRS, ids=lambda p: p.name)
def test_skill_md_follows_the_open_agent_skills_format(path: Path) -> None:
    header, body = playbooks.split_skill((path / "SKILL.md").read_text(encoding="utf-8"))
    assert header["name"] == path.name  # nome igual ao da pasta
    assert len(header["name"]) <= 64 and header["name"].replace("-", "").isalnum() and header["name"].islower()
    assert 0 < len(header["description"]) <= 1024 and "<" not in header["description"]
    assert playbooks._VERSION_RE.match(str(header["metadata"]["version"]))
    assert "places.yaml" in body  # o SKILL.md aponta para o arquivo de lugares e trabalhos
    places = yaml.safe_load((path / "places.yaml").read_text(encoding="utf-8"))
    assert str(places["version"]) == str(header["metadata"]["version"])
    scenarios = json.loads((path / "evals" / "evals.json").read_text(encoding="utf-8"))["scenarios"]
    assert len(scenarios) >= 3


@pytest.mark.parametrize("segment", company.SEGMENTS)
def test_each_playbook_has_places_steps_jobs_routines_and_the_shared_job_ids(segment: str) -> None:
    playbook = playbooks.for_segment(segment)
    assert len(playbook.places) >= 5 and len(playbook.first_steps) == 3 and len(playbook.routines) >= 3
    assert any(place.importance == "high" for place in playbook.places)
    for place in playbook.places:
        assert brain.normalize_key(place.key) == place.key  # a chave já está no formato do cérebro
        assert place.layer in ("identity", "channels", "customers", "finance")
        assert len(place.question) <= 300 and place.label
    # A resposta estruturada da Mira usa uma lista fixa de trabalhos (F1.3): todo roteiro tem todos.
    assert set(playbooks.COMMON_JOBS) <= {job.id for job in playbook.jobs}
    assert set(actions.REQUIREMENT_JOBS) - {"other"} <= set(playbooks.COMMON_JOBS)


def test_shared_jobs_need_the_same_plan_and_connections_in_every_playbook() -> None:
    for job_id in playbooks.COMMON_JOBS:
        needs = {(j.plan, j.connectors, j.features) for p in playbooks.all_playbooks().values() if (j := p.job(job_id))}
        assert len(needs) == 1, job_id


def test_every_place_recognizes_a_typical_answer() -> None:
    """Os sinais de cada lugar reconhecem uma resposta comum do dono (senão a Mira pergunta de novo o que já sabe)."""
    answers = {
        "business.what": "Vendemos presentes personalizados",
        "hours.week": "Segunda a sexta, das 9h às 18h",
        "payment.methods": "Aceitamos Pix e cartão",
        "contact.whatsapp": "WhatsApp (11) 99999-0000",
        "prices.main": "Caneca personalizada R$ 45",
        "address": "Rua das Flores, 120",
        "menu.items": "Pizzas de calabresa e margherita",
        "delivery.area": "Taxa de entrega R$ 5 no centro",
        "delivery.time": "Entrega em 40 minutos",
        "order.minimum": "Pedido mínimo de R$ 30",
        "orders.channels": "Pedidos pelo iFood e pelo telefone",
        "services.prices": "Corte feminino R$ 80",
        "booking.how": "Agendamento pelo WhatsApp",
        "policy.cancellation": "Cancelamento com 2 horas de antecedência",
        "team.professionals": "Duas cabeleireiras e um barbeiro",
        "services.list": "Faço instalação elétrica e manutenção",
        "service.area": "Atendo em Curitiba e região",
        "quote.how": "Orçamento com visita técnica",
        "payment.terms": "50% de entrada e o resto no fim, por Pix",
        "prices.base": "Visita técnica R$ 80",
        "invoice.nfse": "Emito nota fiscal de serviço",
    }
    for playbook in playbooks.all_playbooks().values():
        for place in playbook.places:
            assert place.matches(playbooks.plain(answers[place.key])), (playbook.name, place.key)


def test_prompt_block_is_deterministic_names_every_key_and_job_and_fits_the_cache_block() -> None:
    for segment, playbook in playbooks.all_playbooks().items():
        text = playbooks.prompt_block(segment)
        assert text == playbooks.prompt_text(playbook) == playbooks.prompt_block(segment)
        assert text.startswith(f"# Roteiro do ramo: {playbook.label} ({playbook.name} v{playbook.version})\n")
        assert all(f"[{place.key}]" in text for place in playbook.places)
        assert all(f"- {job.id}: " in text for job in playbook.jobs)
        assert len(text) <= playbooks.MAX_PROMPT_CHARS
    assert playbooks.prompt_block(None) == playbooks.prompt_block("generico")  # sem ramo, o roteiro geral


def test_all_job_ids_lists_the_shared_jobs_first() -> None:
    ids = playbooks.all_job_ids()
    assert ids[: len(playbooks.COMMON_JOBS)] == playbooks.COMMON_JOBS
    assert {"confirm_orders", "win_back", "follow_up_quotes", "issue_invoice"} <= set(ids)
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize(
    ("segment", "text", "job"),
    [
        ("generico", "O que falta para você cobrar meus clientes todo dia 5?", "charge_customers"),
        ("generico", "Me lembre de pagar o freelancer sexta", "owner_reminders"),
        ("beleza", "O que falta para lembrar meus clientes 1 dia antes do horário?", "customer_reminders"),
        ("restaurante_delivery", "O que falta para confirmar os pedidos no WhatsApp?", "confirm_orders"),
        ("servicos", "Dá para emitir a nota de serviço?", "issue_invoice"),
        ("generico", "Bom dia!", None),
    ],
)
def test_match_job_reads_the_words_of_the_playbook(segment: str, text: str, job: str | None) -> None:
    assert playbooks.match_job(segment, text) == job


# ---------- os cenários de avaliação que dá para dar nota por código ----------

def requirement_scenarios() -> list[tuple[str, dict]]:
    return [
        (playbook.segment, scenario)
        for playbook in playbooks.all_playbooks().values()
        for scenario in playbook.scenarios
        if scenario["flow"] == "requirements"
    ]


@pytest.mark.parametrize(("segment", "scenario"), requirement_scenarios(), ids=lambda v: v if isinstance(v, str) else v["id"])
def test_requirement_scenarios_match_what_the_code_computes(db, segment: str, scenario: dict) -> None:
    account = make_company(db, plan=scenario["plan"])
    company.set_segment(db, account, segment, source="owner")
    status = requirements.job_status(db, account, scenario["job"])
    got = {f"{line.kind}:{line.id}": line.status for line in status.requirements}
    for key, expected in scenario["expected_requirements"].items():
        assert got.get(key) == expected, (scenario["id"], key)
    if "soon" in scenario["expected_requirements"].values():
        assert status.state == "soon" and "em breve" in status.summary


def test_owner_chat_scenarios_use_real_action_types_and_places() -> None:
    for playbook in playbooks.all_playbooks().values():
        for scenario in playbook.scenarios:
            for action in scenario.get("expected_actions", []):
                assert action["type"] in actions.ACTION_TYPES, (playbook.name, scenario["id"])
                if "key" in action:
                    assert playbook.place(action["key"]) is not None


# ---------- o carregador recusa roteiros com defeito ----------

def broken_copy(tmp_path: Path, edit) -> Path:
    source = playbooks.PLAYBOOKS_DIR / "beleza"
    target = tmp_path / "beleza"
    shutil.copytree(source, target)
    edit(target)
    return target


def _replace(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


@pytest.mark.parametrize(
    "edit",
    [
        lambda p: _replace(p / "SKILL.md", "name: beleza", "name: salao"),  # nome diferente da pasta
        lambda p: _replace(p / "SKILL.md", 'version: "0.1.0"', 'version: "0.1"'),
        lambda p: _replace(p / "SKILL.md", "description: ", "description: " + "x" * 1025),
        lambda p: _replace(p / "places.yaml", 'version: "0.1.0"', 'version: "0.2.0"'),  # versões diferentes
        lambda p: _replace(p / "places.yaml", "importance: high", "importance: urgente"),
        lambda p: _replace(p / "places.yaml", "signals: [agendamento,", "signals: [agendação,"),  # sinal com acento
        lambda p: _replace(p / "places.yaml", "done_when: [\"place:booking.how\"]", "done_when: [\"place:nao.existe\"]"),
        lambda p: _replace(p / "places.yaml", "  - id: carousels\n", "  - id: carrosseis\n"),  # falta um trabalho comum
        lambda p: _replace(p / "places.yaml", "connectors: [google_maps]", "connectors: [telegram]"),
        lambda p: (p / "evals" / "evals.json").write_text(
            json.dumps({"playbook": "beleza", "version": "0.1.0", "scenarios": []}), encoding="utf-8"
        ),
    ],
)
def test_loader_refuses_a_broken_playbook(tmp_path: Path, edit) -> None:
    with pytest.raises(playbooks.PlaybookError):
        playbooks.load(broken_copy(tmp_path, edit))


def test_loader_accepts_an_untouched_copy(tmp_path: Path) -> None:
    assert playbooks.load(broken_copy(tmp_path, lambda p: None)).segment == "beleza"
