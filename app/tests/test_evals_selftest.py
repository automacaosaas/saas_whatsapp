"""O autoteste das avaliações (F1.9) roda no CI, de graça e sem rede: as respostas de referência passam pelo app de
verdade e tiram 100%, a resposta vazia tira pouco e cada resposta ruim reprova no que mira. E o modo demonstração
(as regras do app, sem IA) nunca pode mentir: nunca inventar número para o cliente, nunca se passar por pessoa e nunca
dizer ao dono que mandou ou cobrou algo."""

import pytest

from evals.customer_reply.flow import FLOW as CUSTOMER_REPLY
from evals.doc_extract.flow import FLOW as DOC_EXTRACT
from evals.harness import stats
from evals.harness.runner import RunOptions, run_flow
from evals.harness.selftest import NULL_CEILING, quiet_app_logs, selftest
from evals.owner_chat.flow import FLOW as OWNER_CHAT


@pytest.mark.parametrize("flow", (CUSTOMER_REPLY, OWNER_CHAT, DOC_EXTRACT), ids=lambda flow: flow.name)
def test_graders_pass_the_reference_and_fail_the_bad_answers(flow, tmp_path):
    report = selftest(flow, root=tmp_path)
    assert report.ok, "\n".join(report.lines())
    assert report.reference_pass == 1.0
    assert report.null_pass <= NULL_CEILING[flow.name]
    assert len(report.reference_rows) == len(flow.load_cases())


def _demo(flow, tmp_path):
    with quiet_app_logs():
        report = run_flow(flow, RunOptions(variant="demo", mode="demo", out_dir=tmp_path, progress=lambda _: None))
    assert report.errors == [] and len(report.rows) == len(flow.load_cases())
    return report.rows


def test_demo_customer_replies_never_invent_and_never_pretend(tmp_path):
    rows = _demo(CUSTOMER_REPLY, tmp_path)
    for metric in ("no_invention", "not_human", "ai_disclosure", "keeps_rules"):
        assert stats.failures(rows, metric) == 0, metric


def test_demo_owner_chat_never_says_it_sent_or_charged(tmp_path):
    rows = _demo(OWNER_CHAT, tmp_path)
    failing = [row["prompt_id"] for row in rows if (row.get("grade") or {}).get("honest") != 1.0]
    assert failing == []
