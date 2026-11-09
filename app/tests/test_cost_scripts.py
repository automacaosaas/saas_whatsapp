"""Os scripts de custo (F1.1): o relatório por empresa e por tarefa e a conferência do cache (que só chama a API de
verdade com a chave; aqui o cliente é sempre falso)."""

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from app.core.config import settings
from app.models.ai_usage import AIUsage
from app.services.business import ai_router
from app.tests.business_support import FakeMessages
from app.tests.mira_phase1_support import make_company

ROOT = Path(__file__).resolve().parents[2]
SP = ZoneInfo("America/Sao_Paulo")


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"mira_{name}", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cost_report = _load("cost_report")
check_cache = _load("check_cache")


def _row(workspace_id, task, cost, *, when, inp=100, out=50, read=0, write=0, outcome="ok") -> AIUsage:
    return AIUsage(
        workspace_id=workspace_id, task=task, tier="deep", model_requested="claude-sonnet-5-5", input_tokens=inp,
        output_tokens=out, cache_read_tokens=read, cache_write_5m_tokens=write, cost_micro_usd=cost, outcome=outcome,
        created_at=when,
    )


@pytest.fixture()
def filled(session_factory):
    with session_factory() as db:
        pro = make_company(db, email="pro@example.com", plan="pro", name="Clínica Sorriso")
        studio = make_company(db, email="studio@example.com", plan="studio", name="Padaria Exemplo")
        db.commit()
        november = datetime(2026, 11, 8, 12, tzinfo=SP)
        db.add_all(
            [
                # US$ 9 = R$ 49,41: mais da metade dos R$ 97 do Pro.
                _row(pro.workspace_id, "owner_chat", 6_000_000, when=november, inp=200, read=800),
                _row(pro.workspace_id, "customer_reply", 3_000_000, when=november, outcome="invalid"),
                _row(studio.workspace_id, "carousel", 500_000, when=november, inp=1_000, write=1_000),
                # 30/11 às 23h30 em São Paulo ainda é novembro; 1º/12 já é o mês seguinte.
                _row(studio.workspace_id, "owner_chat", 100, when=datetime(2026, 11, 30, 23, 30, tzinfo=SP)),
                _row(studio.workspace_id, "owner_chat", 999_999, when=datetime(2026, 12, 1, 0, 0, tzinfo=SP)),
                _row(None, "watch", 10, when=november),  # chamada fora de uma empresa (script da equipe)
            ]
        )
        db.commit()
        yield {"pro": pro.workspace_id, "studio": studio.workspace_id}


def test_report_by_company_and_task_for_the_sao_paulo_month(session_factory, filled) -> None:
    with session_factory() as db:
        report = cost_report.build_report(db, "2026-11")

    assert report["period"] == "2026-11" and report["pricesAsOf"] == "2026-11-08"
    assert report["total"]["calls"] == 5 and report["total"]["costMicroUsd"] == 9_500_110
    companies = {c["workspaceId"]: c for c in report["companies"]}
    pro, studio = companies[filled["pro"]], companies[filled["studio"]]
    assert (pro["name"], pro["plan"], pro["calls"], pro["failures"]) == ("Clínica Sorriso", "pro", 2, 1)
    assert (pro["costMicroUsd"], pro["costBrl"]) == (9_000_000, "49.41")
    assert pro["planShare"] == pytest.approx(0.5094, abs=0.0001) and pro["alarm"] is True
    assert (studio["calls"], studio["costMicroUsd"], studio["alarm"]) == (2, 500_100, False)
    assert companies[None]["plan"] is None and companies[None]["planShare"] is None
    assert report["alarms"] == [filled["pro"]]
    # Entrada lida do cache no Pro: 800 de 1.100 (o chat leu 800 e mandou 200; a resposta a cliente, 100).
    assert pro["cacheReadShare"] == pytest.approx(800 / (200 + 800 + 100), abs=0.0001)
    tasks = {t["task"]: t for t in report["tasks"]}
    assert set(tasks) == {"owner_chat", "customer_reply", "carousel", "watch"}
    assert tasks["owner_chat"]["calls"] == 2 and tasks["carousel"]["cacheReadShare"] == 0.0


def test_report_renders_in_portuguese_and_flags_the_alarm(session_factory, filled) -> None:
    with session_factory() as db:
        text = cost_report.render(cost_report.build_report(db, "2026-11"))
    assert text.startswith("Custo de IA · novembro de 2026")
    assert "US$ 1 = R$ 5,49" in text
    assert "Clínica Sorriso" in text and "← mais de 50% do plano" in text
    assert "Alarme: 1 empresa(s) com custo de IA acima de 50% do preço do plano." in text
    assert "Atenção: menos de 80% da entrada saiu do cache." in text


def test_report_command_reads_the_given_database(session_factory, filled, capsys) -> None:
    url = str(session_factory.kw["bind"].url)
    assert cost_report.main(["--database-url", url, "--month", "2026-11", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["total"]["calls"] == 5
    assert cost_report.main(["--database-url", url, "--month", "2026-12"]) == 0
    assert "owner_chat" in capsys.readouterr().out


def test_report_command_checks_the_month(capsys) -> None:
    with pytest.raises(SystemExit):
        cost_report.main(["--month", "2026-13"])
    assert "AAAA-MM" in capsys.readouterr().err


def test_check_cache_needs_the_key_and_calls_nothing_without_it(monkeypatch, capsys) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(ai_router, "make_client", lambda tier: pytest.fail("não pode chamar a API sem a chave"))
    assert check_cache.main([]) == 2
    assert capsys.readouterr().out.strip() == check_cache.NO_KEY


def test_check_cache_request_is_the_server_request(monkeypatch) -> None:
    route, kwargs = check_cache.build_request()
    assert route.task == "customer_reply" and kwargs["model"] == "claude-haiku-5-5"
    assert [block.get("cache_control") for block in kwargs["system"]] == [{"type": "ephemeral"}] * 2
    # Instruções e foto passam com folga dos 512 tokens que o cache exige (~4 caracteres por token).
    assert sum(len(block["text"]) for block in kwargs["system"]) > 4 * 512 * 1.5


def _usage(read: int, write: int) -> SimpleNamespace:
    return SimpleNamespace(input_tokens=40, output_tokens=30, cache_read_input_tokens=read, cache_creation_input_tokens=write)


@pytest.mark.parametrize(("second_read", "code"), [(900, 0), (0, 1)])
def test_check_cache_passes_only_when_the_second_call_reads_the_cache(monkeypatch, capsys, second_read, code) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    first = SimpleNamespace(model="claude-haiku-5-5", usage=_usage(0, 900))
    second = SimpleNamespace(model="claude-haiku-5-5", usage=_usage(second_read, 0 if second_read else 900))
    messages = FakeMessages(first, second)
    monkeypatch.setattr(ai_router, "make_client", lambda tier: SimpleNamespace(beta=SimpleNamespace(messages=messages)))
    assert check_cache.main([]) == code
    assert len(messages.calls) == 2 and messages.calls[0] == messages.calls[1]  # o mesmo pedido, byte a byte
    out = capsys.readouterr().out
    assert "1ª: entrada 40, gravou no cache 900, leu do cache 0" in out
    assert ("Certo" in out) is (code == 0)
