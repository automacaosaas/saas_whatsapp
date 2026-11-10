"""Os números do site de apresentação (scripts/site_metrics.py; docs/MIRA_SITE.md, seção 10 e anexo A.3.8).

- `check`: o metrics.json passa nas regras de exibição (as mesmas de web/src/site/data/metrics.ts) e o plans.json bate
  com plans.catalog().
- `latency`: só números agregados de um banco indicado (aqui, um SQLite novo na pasta temporária, nunca o app.db),
  aberto só para leitura e nunca criado.
"""

import importlib.util
import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.models.ai_usage import AIUsage
from app.models.business_brain import AgentMessage, AgentThread
from app.tests.mira_phase1_support import make_company

ROOT = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("mira_site_metrics", ROOT / "scripts" / "site_metrics.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


site_metrics = _load()

# "Hoje" de verdade: o comando (sem `today`) e os testes olham para a mesma janela.
TODAY = datetime.now(timezone.utc).replace(microsecond=0)
SECRET_TEXT = "texto particular do dono: pagar o Joaquim"
SECRET_REQUEST = "req-nunca-sai-no-resumo"


# ---------- check ----------


def test_check_passes_on_the_site_files() -> None:
    assert site_metrics.metrics_file_problems() == []
    assert site_metrics.plans_problems() == []


def test_plans_json_is_exactly_the_server_catalog() -> None:
    from app.services.business.plans import catalog

    text = site_metrics.PLANS_FILE.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert json.loads(text) == catalog()
    assert text == json.dumps(catalog(), ensure_ascii=False, indent=2) + "\n"


def test_check_command_exit_codes(capsys, tmp_path: Path, monkeypatch) -> None:
    assert site_metrics.main(["check"]) == 0
    assert "Tudo certo." in capsys.readouterr().out

    broken = tmp_path / "plans.json"
    broken.write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr(site_metrics, "PLANS_FILE", broken)
    assert site_metrics.main(["check"]) == 1
    assert "plans --write" in capsys.readouterr().out


def test_plans_command_prints_without_writing(capsys) -> None:
    before = site_metrics.PLANS_FILE.read_bytes()
    assert site_metrics.main(["plans"]) == 0
    assert json.loads(capsys.readouterr().out) == json.loads(before)
    assert site_metrics.PLANS_FILE.read_bytes() == before


def _metric(**changes):
    data = json.loads(site_metrics.METRICS_FILE.read_text(encoding="utf-8"))
    metric = next(m for m in data["metrics"] if m["id"] == "resposta")
    return {**metric, **changes}


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"display": "7 s"}, 'aproximado precisa começar com "~"'),
        ({"measuredOn": None}, "medição sem data válida"),
        ({"measuredOn": "2026-02-30"}, "medição sem data válida"),
        ({"samples": 0}, "medição sem amostras"),
        ({"display": "~7 s em média"}, '"média" só com 10 amostras ou mais'),
        ({"description": "3x mais rápido"}, 'sem porcentagem nem "x vezes"'),
        ({"description": "99% das vezes"}, 'sem porcentagem nem "x vezes"'),
        ({"method": " "}, "method vazio"),
        ({"source": "planilha"}, "source inválido"),
        ({"plan": "enterprise"}, "plano inválido"),
        ({"kind": "chute"}, "kind inválido"),
    ],
)
def test_metric_rules_match_the_site(changes, problem) -> None:
    assert site_metrics.metric_problems(_metric()) == []
    assert problem in site_metrics.metric_problems(_metric(**changes))


def test_a_fact_has_no_date_nor_samples() -> None:
    fact = {
        "id": "x",
        "kind": "fato",
        "label": "X",
        "display": "na hora",
        "description": "d",
        "method": "m",
        "source": "manual",
    }
    assert site_metrics.metric_problems(fact) == []
    assert "fato não leva data nem amostras" in site_metrics.metric_problems({**fact, "samples": 1})
    assert site_metrics.metric_problems({**_metric(), "display": "~7 s em média", "samples": 12}) == []


def test_duplicated_ids_and_wrong_version_fail(tmp_path: Path) -> None:
    data = json.loads(site_metrics.METRICS_FILE.read_text(encoding="utf-8"))
    path = tmp_path / "metrics.json"
    path.write_text(json.dumps({**data, "metrics": data["metrics"] + data["metrics"][:1]}), encoding="utf-8")
    assert "resposta: id repetido" in site_metrics.metrics_file_problems(path)
    path.write_text(json.dumps({**data, "version": 2}), encoding="utf-8")
    assert site_metrics.metrics_file_problems(path)


# ---------- latency: só agregados ----------


def _usage(task: str, latency: int | None, *, ago: timedelta, outcome: str = "ok", **extra) -> AIUsage:
    row = AIUsage(
        workspace_id=extra.pop("workspace_id", None),
        task=task,
        tier="deep",
        model_requested="claude-sonnet-5-5",
        outcome=outcome,
        latency_ms=latency,
        request_id=SECRET_REQUEST,
        created_at=TODAY - ago,
        **extra,
    )
    return row


@pytest.fixture()
def usage_db(session_factory, tmp_path: Path) -> str:
    with session_factory() as db:
        account = make_company(db, email="dono@exemplo.com.br", name="Clínica Exemplo")
        db.add(AgentThread(id="t-1", workspace_id=account.workspace_id, title=SECRET_TEXT))
        day = timedelta(days=1)
        db.add_all(
            [
                # owner_chat: 5 medidas dentro da janela (mediana 7000, p90 = a maior de 5).
                *(
                    _usage("owner_chat", ms, ago=day, workspace_id=account.workspace_id)
                    for ms in (6000, 7000, 9000, 6500, 12000)
                ),
                _usage("watch", 900, ago=2 * day),
                _usage("watch", 1100, ago=3 * day),
                # Fora: deu errado, sem tempo, antiga, em segundo plano ou em lote.
                _usage("owner_chat", 99_000, ago=day, outcome="timeout"),
                _usage("owner_chat", None, ago=day),
                _usage("owner_chat", 50_000, ago=40 * day),
                _usage("owner_chat", 60_000, ago=day, origin="background"),
                _usage("owner_chat", 70_000, ago=day, batch=True),
            ]
        )
        def message(id_: str, text: str, via: str, ago: timedelta) -> AgentMessage:
            return AgentMessage(id=id_, thread_id="t-1", role="user", text=text, via=via, created_at=TODAY - ago)

        db.add_all(
            [
                message("m-1", SECRET_TEXT, "voice", day),
                message("m-2", "oi", "text", day),
                message("m-3", "antigo", "voice", 60 * day),
            ]
        )
        db.commit()
        url = str(db.get_bind().url)
    return url


def test_latency_report_aggregates_only_what_counts(usage_db: str) -> None:
    report = site_metrics.latency_report(usage_db, today=TODAY.date())
    assert report["generatedOn"] == TODAY.date().isoformat()
    assert report["since"] == (TODAY.date() - timedelta(days=30)).isoformat()
    assert report["windowDays"] == 30
    assert report["source"] == "ai_usage"
    assert report["filters"] == {"outcome": "ok", "origin": "request", "batch": False}
    assert report["tasks"] == [
        {"task": "owner_chat", "requests": 5, "medianMs": 7000, "p90Ms": 12000},
        {"task": "watch", "requests": 2, "medianMs": 1000, "p90Ms": 1100},
    ]
    assert report["measuredRequests"] == 7
    assert report["voiceTranscriptions"] == 1


def test_latency_report_never_carries_personal_data(usage_db: str) -> None:
    text = json.dumps(site_metrics.latency_report(usage_db, today=TODAY.date()), ensure_ascii=False)
    for secret in (SECRET_TEXT, SECRET_REQUEST, "dono@exemplo.com.br", "Clínica Exemplo", "Joaquim", "workspace"):
        assert secret not in text
    assert site_metrics.ai_usage_problems(json.loads(text)) == []


def test_latency_filters_by_task_and_date(usage_db: str) -> None:
    only = site_metrics.latency_report(usage_db, task="watch", today=TODAY.date())
    assert [row["task"] for row in only["tasks"]] == ["watch"]
    assert only["filters"]["task"] == "watch"
    old = site_metrics.latency_report(usage_db, since=(TODAY - timedelta(days=45)).date(), today=TODAY.date())
    assert old["windowDays"] == 45
    assert old["tasks"][0] == {"task": "owner_chat", "requests": 6, "medianMs": 8000, "p90Ms": 50000}
    with pytest.raises(site_metrics.MetricsError):
        site_metrics.latency_report(usage_db, task="drop table", today=TODAY.date())


def test_latency_never_creates_a_database(tmp_path: Path, monkeypatch, capsys) -> None:
    missing = tmp_path / "nao-existe.db"
    with pytest.raises(site_metrics.MetricsError):
        site_metrics.latency_report(f"sqlite:///{missing.as_posix()}")
    assert not missing.exists()

    # Pela variável do ambiente (a da suíte aponta para um banco que nenhum teste cria): erro, e nada é criado.
    guard = tmp_path / "guard.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{guard.as_posix()}")
    assert site_metrics.main(["latency"]) == 1
    assert "não existe" in capsys.readouterr().err
    assert not guard.exists()

    monkeypatch.delenv("DATABASE_URL")
    assert site_metrics.main(["latency"]) == 2
    with pytest.raises(site_metrics.MetricsError):
        site_metrics.latency_report("sqlite://")


def test_latency_opens_the_database_read_only(usage_db: str) -> None:
    from sqlalchemy import text

    engine = site_metrics._engine(usage_db)
    try:
        with engine.connect() as conn, pytest.raises(Exception, match="readonly"):
            conn.execute(text("DELETE FROM ai_usage"))
    finally:
        engine.dispose()
    assert site_metrics.latency_report(usage_db, today=TODAY.date())["measuredRequests"] == 7


def test_latency_command_prints_and_writes_the_summary(usage_db: str, tmp_path: Path, capsys) -> None:
    metrics = tmp_path / "metrics.json"
    shutil.copy(site_metrics.METRICS_FILE, metrics)
    before = json.loads(metrics.read_text(encoding="utf-8"))

    assert site_metrics.main(["latency", "--database-url", usage_db, "--json", "--days", "45"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["windowDays"] == 45
    assert site_metrics.main(["latency", "--database-url", usage_db]) == 0
    human = capsys.readouterr().out
    assert "owner_chat" in human and "mediana" in human
    assert usage_db not in human

    assert site_metrics.main(["latency", "--database-url", usage_db, "--write", "--metrics-file", str(metrics)]) == 0
    after = json.loads(metrics.read_text(encoding="utf-8"))
    # O que o site mostra continua igual; o resumo entra ao lado, com a data.
    assert after["metrics"] == before["metrics"]
    assert after["version"] == before["version"]
    assert after["aiUsage"]["measuredRequests"] >= 7
    assert after["aiUsage"]["generatedOn"]
    assert site_metrics.metrics_file_problems(metrics) == []


def test_ai_usage_block_refuses_anything_but_numbers() -> None:
    good = {
        "generatedOn": "2026-11-09",
        "since": "2026-10-10",
        "windowDays": 30,
        "source": "ai_usage",
        "filters": {"outcome": "ok"},
        "measuredRequests": 2,
        "tasks": [{"task": "owner_chat", "requests": 2, "medianMs": 7000, "p90Ms": 9000}],
        "voiceTranscriptions": 0,
    }
    assert site_metrics.ai_usage_problems(good) == []
    assert site_metrics.ai_usage_problems({**good, "email": "x@y.com"})
    assert site_metrics.ai_usage_problems({**good, "tasks": [{**good["tasks"][0], "workspace": 1}]})
    assert site_metrics.ai_usage_problems({**good, "tasks": [{**good["tasks"][0], "medianMs": "rápido"}]})
    assert site_metrics.ai_usage_problems({**good, "measuredRequests": True})


def test_percentile_is_a_value_from_the_sample() -> None:
    assert site_metrics.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.9) == 9
    assert site_metrics.percentile([5], 0.9) == 5
    assert site_metrics.percentile([3, 1, 2], 0.5) == 2
