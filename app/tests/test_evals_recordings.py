"""As gravações das rodadas pagas (F1.9), conferidas de graça no CI. Até a primeira rodada paga não há gravação e os
testes ficam pulados (com o motivo). Depois:

- repetir as respostas gravadas tem que dar as mesmas notas que estão no results.jsonl (o avaliador não mudou sem
  ninguém perceber);
- o portão: a rodada mais nova de cada fluxo tem que ter sido feita com os prompts de hoje. Mudou um prompt, um
  roteiro ou a montagem do pedido? Rode a candidata (`run <fluxo> --variant vN`) e o `compare` antes de adotar.
"""

import pytest

from evals.customer_reply.flow import FLOW as CUSTOMER_REPLY
from evals.doc_extract.flow import FLOW as DOC_EXTRACT
from evals.harness.paths import VARIANT_RE
from evals.harness.runner import RunOptions, recorded, run_flow
from evals.harness.selftest import quiet_app_logs
from evals.harness.store import read_json, read_jsonl, recordings_in
from evals.owner_chat.flow import FLOW as OWNER_CHAT

FLOWS = (CUSTOMER_REPLY, OWNER_CHAT, DOC_EXTRACT)


def _variants(flow):
    found = [
        path
        for path in sorted(flow.dir.iterdir())
        if path.is_dir() and VARIANT_RE.match(path.name) and recordings_in(path)
    ]
    return sorted(found, key=lambda path: (path.name != "baseline", int(path.name[1:]) if path.name != "baseline" else 0))


@pytest.mark.parametrize("flow", FLOWS, ids=lambda flow: flow.name)
def test_replaying_the_recordings_gives_the_same_grades(flow, tmp_path):
    variants = _variants(flow)
    if not variants:
        pytest.skip(f"{flow.name}: ainda não houve rodada paga (sem recordings/)")
    for vdir in variants:
        graded = {(row["prompt_id"], row["rep"]): row.get("grade") for row in read_jsonl(vdir / "results.jsonl")}
        case_ids, reps = recorded(flow, vdir)
        with quiet_app_logs():
            report = run_flow(
                flow,
                RunOptions(
                    variant=vdir.name,
                    mode="replay",
                    out_dir=tmp_path / vdir.name,
                    recordings_dir=vdir,
                    case_ids=case_ids,
                    reps=reps,
                    progress=lambda _: None,
                ),
            )
        changed = [row["prompt_id"] for row in report.rows if graded.get((row["prompt_id"], row["rep"])) != row["grade"]]
        assert changed == [], f"{vdir.name}: as notas mudaram; se foi de propósito, rode replay {flow.name} --variant {vdir.name}"


@pytest.mark.parametrize("flow", FLOWS, ids=lambda flow: flow.name)
def test_the_newest_run_used_todays_prompts(flow):
    variants = _variants(flow)
    if not variants:
        pytest.skip(f"{flow.name}: ainda não houve rodada paga (sem recordings/)")
    newest = variants[-1]
    recordings = recordings_in(newest)
    recorded = read_json(next(iter(recordings.values()))).get("prompt_refs")
    assert recorded == flow.prompt_refs(), (
        f"{flow.name}: o prompt ou o roteiro mudou desde a rodada {newest.name}. Antes de adotar a mudança, rode "
        f"`python scripts/run_evals.py run {flow.name} --variant v<N>` e `compare` (o portão da seção 2.6 do plano)."
    )
