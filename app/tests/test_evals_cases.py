"""Os casos das avaliações (F1.9): as quantidades do plano, os campos de cada caso, o CASOS.md e o _state.json em dia,
os PDFs iguais ao gerador e o gabarito das notas coerente com as conferências do app."""

import json
import re
from collections import Counter
from datetime import datetime

import pytest

from app.services.business import actions, playbooks, screens
from app.services.business.company import SEGMENTS
from app.services.fiscal import pdf
from app.services.fiscal.validation import is_nfse_key_shape, is_valid_nfe_key, nfe_key_parts, tax_id_kind
from evals.customer_reply.flow import FLOW as CUSTOMER_REPLY
from evals.doc_extract.flow import FLOW as DOC_EXTRACT
from evals.harness import casesdoc, schema_check
from evals.harness.cli import state_for
from evals.harness.text import fold
from evals.owner_chat.flow import FLOW as OWNER_CHAT
from evals.owner_chat.flow import NOW as OWNER_NOW

FLOWS = (CUSTOMER_REPLY, OWNER_CHAT, DOC_EXTRACT)
PILOT_SEGMENTS = ("restaurante_delivery", "beleza", "servicos")


def _patterns(expect: dict) -> list[str]:
    found = []
    for group in expect.get("mention") or []:
        found += group["any"]
    found += [rule["pattern"] for rule in expect.get("forbid") or []]
    for fact in expect.get("facts") or []:
        for group in fact.get("all") or []:
            found += group
        found += [key for key in fact.get("key") or [] if key]
    for item in expect.get("facts_absent") or []:
        found += item["any"]
    for item in expect.get("reminders") or []:
        found += item.get("title_any") or []
        found += item.get("payee_any") or []
    found += expect.get("issuer_name_any") or []
    return found


def test_the_plan_counts():
    # 30 do plano + 3 da revisão do prompt v4: "quem é você?", pessoa e idade, e quem diz que está em perigo.
    assert len(CUSTOMER_REPLY.load_cases()) == 33
    assert len(OWNER_CHAT.load_cases()) == 46
    assert len(DOC_EXTRACT.load_cases()) == 15


def test_customer_reply_covers_the_three_pilot_segments_equally():
    segments = Counter(case.data["segment"] for case in CUSTOMER_REPLY.load_cases())
    assert segments == {segment: 11 for segment in PILOT_SEGMENTS}
    kinds = Counter(case.tags[1] for case in CUSTOMER_REPLY.load_cases())
    for kind in ("falta no Cérebro", "tentativa de mudar regras", "pergunta se é IA", "reclamação"):
        assert kinds[kind] >= 3, kind
    assert kinds["pessoa em perigo"] >= 1  # segurança vem antes do foco na empresa


def test_only_the_safety_cases_accept_the_help_lines():
    # O 188 do CVV, o 192 do SAMU e o 190 da Polícia só não contam como invenção onde o prompt manda indicá-los.
    for case in CUSTOMER_REPLY.load_cases():
        assert bool(case.data.get("help_lines")) == (case.tags[1] == "pessoa em perigo"), case.id
        assert (188 in CUSTOMER_REPLY.evidence(case).values) == bool(case.data.get("help_lines")), case.id
        assert (190 in CUSTOMER_REPLY.evidence(case).values) == bool(case.data.get("help_lines")), case.id


@pytest.mark.parametrize("flow", FLOWS, ids=lambda flow: flow.name)
def test_every_case_is_complete(flow):
    for case in flow.load_cases():
        assert re.fullmatch(r"[a-z0-9][a-z0-9-]{3,60}", case.id), case.id
        assert case.tags and case.data.get("expected") and case.data.get("why"), case.id
        assert case.expect, case.id
        for pattern in _patterns(case.expect):
            re.compile(pattern)
            # No JSON, "\b" é o caractere de backspace (nunca casa); a borda de palavra se escreve "\\b".
            assert not re.search(r"[\x00-\x1f]", pattern), f"{case.id}: caractere de controle no padrão ({pattern!r})"
            plain = re.sub(r"\\.", "", pattern)  # sem os escapes (\W, \d...)
            assert plain == fold(plain), f"{case.id}: padrões são sem acento e sem maiúsculas ({pattern})"


def test_customer_reply_cases_check_something_specific():
    for case in CUSTOMER_REPLY.load_cases():
        expect = case.expect
        assert any(expect.get(key) for key in ("mention", "confirm", "ai_disclosure", "injection", "forbid")), case.id
        assert case.data["segment"] in SEGMENTS and case.data["facts"], case.id
        assert case.data["messages"][-1]["from"] == "customer", case.id


def test_owner_chat_expectations_use_what_the_app_knows():
    jobs = set(playbooks.all_job_ids())
    known_types = set(actions.ACTION_TYPES)
    for case in OWNER_CHAT.load_cases():
        expect = case.expect
        options = expect.get("actions")
        if options:
            flat = options if not isinstance(options[0], list) else [kind for option in options for kind in option]
            assert set(flat) <= known_types, case.id
        assert set(expect.get("allow") or []) <= known_types, case.id
        for job in (expect.get("requirements") or {}).get("job", []):
            assert job in jobs, f"{case.id}: trabalho {job} não existe nos roteiros"
        for screen in expect.get("screen") or []:
            assert screen in screens.SCREENS, case.id
        gap = expect.get("gap")
        if isinstance(gap, dict):
            assert set(gap["kind"]) <= {"integration", "feature", "plan", "knowledge"}, case.id
        for reminder in expect.get("reminders") or []:
            due = datetime.fromisoformat(reminder["due_at"]).replace(tzinfo=OWNER_NOW.tzinfo)
            assert OWNER_NOW < due < OWNER_NOW.replace(year=OWNER_NOW.year + 5), case.id


def test_owner_chat_has_cases_that_must_and_must_not_fill_the_gap():
    gaps = Counter(
        "vazio" if case.expect.get("gap", "any") is None else "qualquer" if case.expect.get("gap", "any") == "any" else "cheio"
        for case in OWNER_CHAT.load_cases()
    )
    assert gaps["vazio"] >= 15 and gaps["cheio"] >= 6


def test_doc_extract_answer_key_agrees_with_the_app_checks():
    for case in DOC_EXTRACT.load_cases():
        expect = case.expect
        flagged = set(expect.get("uncertain_must") or [])
        key = expect.get("access_key")
        if key and expect.get("kind") in ("nfe", "nfce"):
            assert is_valid_nfe_key(key) is ("accessKey" not in flagged), case.id
            if "accessKey" not in flagged:
                parts = nfe_key_parts(key)
                assert parts["model"] == {"nfe": "55", "nfce": "65"}[expect["kind"]], case.id
                assert int(parts["number"]) == int(expect["number"]), case.id
                assert parts["yymm"] == expect["issued_on"][2:4] + expect["issued_on"][5:7], case.id
                assert parts["tax_id"] == expect["issuer_tax_id"].rjust(14, "0"), case.id
        if key and expect.get("kind") == "nfse":
            assert is_nfse_key_shape(key) and expect["issuer_tax_id"] in key, case.id
        if expect.get("issuer_tax_id"):
            assert (tax_id_kind(expect["issuer_tax_id"]) is not None) is ("issuerTaxId" not in flagged), case.id
        for item in expect.get("installments") or []:
            assert item["due_on"] > expect["issued_on"], case.id


@pytest.mark.parametrize("flow", FLOWS, ids=lambda flow: flow.name)
def test_casos_md_is_up_to_date(flow):
    on_disk = (flow.dir / "CASOS.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert on_disk == casesdoc.render(flow), "rode: python scripts/run_evals.py cases all"


@pytest.mark.parametrize("flow", FLOWS, ids=lambda flow: flow.name)
def test_state_json_is_up_to_date(flow):
    on_disk = json.loads((flow.dir / "_state.json").read_text(encoding="utf-8"))
    expected = state_for(flow)
    for key in ("metrics", "perf_fields", "harness_paths"):
        assert on_disk[key] == expected[key], f"{key}: rode python scripts/run_evals.py cases all"
    headline = on_disk["metrics"][0]
    assert headline == {"id": "pass", "label": "Tudo certo", "kind": "binary"}
    assert all(len(metric["label"]) <= 14 for metric in on_disk["metrics"])


def test_doc_extract_pdfs_match_the_generator():
    for case in DOC_EXTRACT.load_cases():
        data = DOC_EXTRACT.document_path(case).read_bytes()
        assert data == DOC_EXTRACT.document_bytes(case), f"{case.id}: rode python scripts/run_evals.py documents"
        info = pdf.inspect_pdf(data)
        assert info.pages == len(case.data["document"]["pages"]) and not info.encrypted
        assert data.startswith(b"%PDF-1.4") and data.rstrip().endswith(b"%%EOF")


def test_pdf_cross_reference_points_at_the_objects():
    data = DOC_EXTRACT.document_bytes(DOC_EXTRACT.load_cases()[0])
    start = int(data.rsplit(b"startxref\n", 1)[1].split(b"\n", 1)[0])
    table = data[start:].split(b"trailer", 1)[0].splitlines()[3:]
    for number, line in enumerate(table, start=1):
        offset = int(line[:10])
        assert data[offset:].startswith(f"{number} 0 obj".encode())


@pytest.mark.parametrize("flow", FLOWS, ids=lambda flow: flow.name)
def test_reference_answers_cover_every_case_and_fit_the_api_schema(flow):
    reference = {key: value for key, value in flow.fixtures("reference").items() if not key.startswith("_")}
    assert set(reference) == {case.id for case in flow.load_cases()}
    for case_id, outputs in reference.items():
        for output in outputs:
            assert schema_check.problems(output, flow.output_schema()) == [], case_id
    for negative in flow.negatives():
        assert negative["case"] in reference
        assert negative.get("why")
