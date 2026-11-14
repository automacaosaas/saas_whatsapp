"""Os scripts de custo (F1.1): o relatório por empresa e por tarefa e a conferência do cache (que só chama a API de
verdade com a chave; aqui o cliente é sempre falso)."""

import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from app.core.config import settings
from app.models.ai_batch import AIBatchItem
from app.models.ai_usage import AISpendCounter, AIUsage, WorkspaceSpendCounter
from app.models.business_brain import AgentMessage, AgentThread
from app.services.business import ai_router
from app.tests.business_support import FakeMessages
from app.tests.mira_phase1_support import make_company
from app.utils.datetime_utils import now_utc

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

    assert report["period"] == "2026-11" and report["pricesAsOf"] == "2026-11-09"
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


def test_report_shows_the_advisor_the_cascade_the_batch_the_origins_and_the_budget(session_factory, filled, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 25.0)  # o orçamento já com valor (o Luiz decidiu)
    november = datetime(2026, 11, 8, 12, tzinfo=SP)

    def reply(model: str, cost: int, **extra) -> AIUsage:
        return AIUsage(workspace_id=filled["pro"], task="customer_reply", tier="reply", model_requested=model,
                       cost_micro_usd=cost, outcome="ok", created_at=november, **extra)

    with session_factory() as db:
        db.add_all(
            [
                # O conselheiro no pedido duas vezes; consultado uma (o custo dele é a maior parte daquela chamada).
                reply("claude-haiku-5-5", 25_000, advisor_model="claude-sonnet-5-5", advisor_calls=1,
                      advisor_cost_micro_usd=24_000),
                reply("claude-haiku-5-5", 500, advisor_model="claude-sonnet-5-5"),
                reply("claude-sonnet-5-5", 4_000),  # um segundo degrau
                AIUsage(workspace_id=filled["studio"], task="sleep", tier="fast", model_requested="claude-haiku-5-5",
                        cost_micro_usd=1_000, batch=True, origin="background", outcome="ok", created_at=november),
                AISpendCounter(period="2026-11", scope="all", micro_usd=22_000_000),
                AIBatchItem(id="item-1", workspace_id=filled["studio"], kind="sleep", task="sleep",
                            model="claude-haiku-5-5", dedupe_key="sleep:x:2026-11-09", reserved_micro_usd=300),
            ]
        )
        db.commit()
        report = cost_report.build_report(db, "2026-11")
        text = cost_report.render(report)

    advisor = report["advisor"]
    assert (advisor["callsWithAdvisor"], advisor["callsThatConsulted"], advisor["consultations"]) == (2, 1, 1)
    assert advisor["consultRate"] == 0.5 and advisor["costMicroUsd"] == 24_000
    assert advisor["shareOfThoseCalls"] == pytest.approx(24_000 / 25_500, abs=1e-4)
    # A escada pelos modelos de hoje: 2 no Haiku, 2 no Sonnet (o de `filled` e o daqui).
    assert {k: report["cascade"][k] for k in ("first", "second", "rate")} == {"first": 2, "second": 2, "rate": 1.0}
    assert report["batch"] == {"calls": 1, "costMicroUsd": 1_000, "share": pytest.approx(1_000 / 9_530_610, abs=1e-4)}
    assert report["origins"]["background"] == {"calls": 1, "costMicroUsd": 1_000}
    assert report["origins"]["eval"] == {"calls": 0, "costMicroUsd": 0}
    assert report["origins"]["request"]["calls"] == 8
    budget = report["budget"]
    assert (budget["source"], budget["spentMicroUsd"], budget["level"]) == ("ai_spend_counters", 22_000_000, "warn")
    assert budget["openReservationsMicroUsd"] == 300 and budget["share"] == 0.88
    for part in (
        "Conselheiro: 2 chamada(s) com ele no pedido, 1 consultaram (50%)",
        "Escada da resposta a cliente: 2 de 2 subiram para o segundo degrau (100%).",
        "Em lote (metade do preço): 1 chamada(s)",
        "Por origem: pedido US$",
        "Orçamento do mês: US$ 22.0000 de US$ 25.0000 (88%), nível: aviso.",
        "Reservado agora por lotes abertos: US$ 0.0003.",
        'Atenção: o orçamento do mês está no nível "aviso"',
    ):
        assert part in text, part


def test_report_shows_each_company_moon_and_the_paid_moons_against_the_budget(session_factory, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", 2.0)
    november = datetime(2026, 11, 8, 12, tzinfo=SP)
    with session_factory() as db:
        pro = make_company(db, email="pro@example.com", plan="pro", name="Clínica Sorriso")
        studio = make_company(db, email="studio@example.com", plan="studio", name="Padaria Exemplo")
        make_company(db, email="free@example.com", plan="free", name="Grátis")
        db.commit()
        pro_id, studio_id = pro.workspace_id, studio.workspace_id
        db.add_all(
            [
                _row(pro.workspace_id, "owner_chat", 3_000_000, when=november),
                # A lua do mês: o que enche (chat + voz), o custo da Luvela; a Padaria só usou áudio (fora de ai_usage).
                WorkspaceSpendCounter(workspace_id=pro.workspace_id, period="2026-11", counted_micro_usd=3_100_000,
                                      chat_micro_usd=3_000_000, voice_micro_usd=100_000, system_micro_usd=50_000),
                WorkspaceSpendCounter(workspace_id=studio.workspace_id, period="2026-11", counted_micro_usd=56_000,
                                      voice_micro_usd=56_000),
            ]
        )
        db.commit()
        report = cost_report.build_report(db, "2026-11")
        text = cost_report.render(report)

    companies = {c["workspaceId"]: c for c in report["companies"]}
    moon = companies[pro_id]["moon"]
    assert (moon["percent"], moon["state"], moon["realMicroUsd"], moon["overCap"]) == (103, "economy", 3_150_000, False)
    assert (moon["allowanceMicroUsd"], moon["hardCapMicroUsd"]) == (3_000_000, 3_450_000)
    assert companies[pro_id]["realCostMicroUsd"] == 3_150_000  # o custo de verdade inclui a voz
    assert companies[pro_id]["alarm"] is False
    padaria = companies[studio_id]  # só voz: entra pelo contador da lua
    assert (padaria["calls"], padaria["costMicroUsd"], padaria["moon"]["percent"]) == (0, 0, 1)
    moons = report["moons"]
    assert (moons["paidCompanies"], moons["paidAllowanceMicroUsd"]) == (2, 8_250_000)
    assert (moons["expectedLowMicroUsd"], moons["expectedHighMicroUsd"]) == (3_300_000, 4_125_000)
    assert moons["budgetCoversExpected"] is False
    assert "passou do teto" not in text
    for part in (
        "Lua do mês por empresa",
        "lua  103% (modo econômico); custo de verdade US$ 3.1500",
        "Soma das luas pagas: US$ 8.2500 em 2 empresa(s)",
        "Atenção: AI_MONTHLY_BUDGET_USD está abaixo do uso esperado das luas pagas",
    ):
        assert part in text, part


def test_report_flags_a_moon_only_when_it_passes_the_cap_by_more_than_the_last_call(session_factory) -> None:
    """A última chamada do mês entra com o gasto assentado abaixo do teto e passa dele pelo custo dela (uma resposta no
    Haiku, uma nota, um áudio): isso é o esperado, não um alarme. "Passou do teto" é mais que isso."""
    cap = 3_450_000
    with session_factory() as db:
        usual = make_company(db, email="usual@example.com", plan="pro", name="Pausou no teto").workspace_id
        odd = make_company(db, email="odd@example.com", plan="pro", name="Passou de verdade").workspace_id
        db.add_all(
            [
                WorkspaceSpendCounter(workspace_id=usual, period="2026-11", counted_micro_usd=cap + 5_000,
                                      chat_micro_usd=cap + 5_000),
                WorkspaceSpendCounter(workspace_id=odd, period="2026-11", counted_micro_usd=cap + 300_000,
                                      site_micro_usd=cap + 300_000),
            ]
        )
        db.commit()
        report = cost_report.build_report(db, "2026-11")
        text = cost_report.render(report)
    moons = {c["workspaceId"]: c["moon"] for c in report["companies"]}
    assert (moons[usual]["state"], moons[usual]["overCap"]) == ("paused", False)
    assert (moons[odd]["state"], moons[odd]["overCap"]) == ("paused", True)
    assert text.count("← passou do teto") == 1


def test_report_shows_how_much_of_the_failure_courtesy_each_company_used(session_factory) -> None:
    """As chamadas que falharam ficam por nossa conta só até 5% do incluído no mês: o operador vê, por empresa, quanto
    dessa cortesia já foi (dentro do custo da Luvela) e quando ela acabou (daí em diante as falhas contam na lua)."""
    from app.services.business import spend

    with session_factory() as db:
        some = make_company(db, email="some@example.com", plan="pro", name="Algumas falhas").workspace_id
        gone = make_company(db, email="gone@example.com", plan="studio", name="Cortesia no fim").workspace_id
        none = make_company(db, email="none@example.com", plan="free", name="Sem falhas").workspace_id
        own = make_company(db, email="own@example.com", plan="pro", name="Valor proprio")
        own.workspace.ai_allowance_micro_usd = 1_000_000  # a cortesia acompanha o incluído da empresa: 50.000
        own = own.workspace_id
        db.commit()
        for workspace_id, plan, micro in ((some, "pro", 88_000), (gone, "studio", 600_000), (own, "pro", 40_000)):
            spend.add_call_cost(
                db, workspace_id=workspace_id, period="2026-11", task="owner_chat", origin="request",
                outcome="truncated", micro_usd=micro, plan=plan,
            )
        spend.add_cost(db, workspace_id=none, period="2026-11", category="chat", micro_usd=10_000)
        db.commit()
        report = cost_report.build_report(db, "2026-11")
        text = cost_report.render(report)

    moons = {c["workspaceId"]: c["moon"] for c in report["companies"]}
    assert (moons[some]["courtesyMicroUsd"], moons[some]["courtesyLimitMicroUsd"]) == (88_000, 150_000)
    assert (moons[some]["courtesyShare"], moons[some]["courtesyUsedUp"]) == (0.5867, False)
    assert (moons[some]["countedMicroUsd"], moons[some]["systemMicroUsd"], moons[some]["percent"]) == (0, 88_000, 0)
    # Passou da cortesia do Studio (262.500): o resto (337.500) já encheu a lua da empresa.
    assert (moons[gone]["courtesyMicroUsd"], moons[gone]["courtesyLimitMicroUsd"]) == (262_500, 262_500)
    assert (moons[gone]["courtesyShare"], moons[gone]["courtesyUsedUp"]) == (1.0, True)
    assert (moons[gone]["countedMicroUsd"], moons[gone]["percent"]) == (337_500, 6)
    assert (moons[none]["courtesyMicroUsd"], moons[none]["courtesyLimitMicroUsd"]) == (0, 2_500)
    assert (moons[none]["courtesyShare"], moons[none]["courtesyUsedUp"]) == (0.0, False)
    assert (moons[own]["courtesyMicroUsd"], moons[own]["courtesyLimitMicroUsd"], moons[own]["courtesyShare"]) == (
        40_000, 50_000, 0.8
    )
    # O custo de verdade não soma a cortesia de novo: ela já está dentro do custo da Luvela.
    assert moons[gone]["realMicroUsd"] == 600_000 and moons[some]["realMicroUsd"] == 88_000
    for part in (
        "falhas por nossa conta (cortesia do mês): US$ 0.0880 de US$ 0.1500 (59%)",
        "falhas por nossa conta (cortesia do mês): US$ 0.2625 de US$ 0.2625 (100%): acabou, as próximas falhas contam na lua",
        "falhas por nossa conta (cortesia do mês): US$ 0.0400 de US$ 0.0500 (80%)",
    ):
        assert part in text, part
    assert text.count("falhas por nossa conta (cortesia do mês)") == 3  # quem não teve falha não ganha a linha


def test_report_keeps_the_real_moon_percent_when_the_meter_is_not_enforced(session_factory, monkeypatch) -> None:
    """Com USAGE_METER_ENFORCED=false a tela para em "perto do limite" e 99%; o relatório continua com o valor de
    verdade (120%, pausada pelo gasto), que é o que o operador precisa ver enquanto o interruptor está desligado."""
    from app.services.business import spend

    monkeypatch.setattr(settings, "usage_meter_enforced", False)
    with session_factory() as db:
        account = make_company(db, email="cheia@example.com", plan="pro", name="Lua cheia")
        db.commit()
        spend.add_cost(db, workspace_id=account.workspace_id, period="2026-11", category="chat", micro_usd=3_600_000)
        db.commit()
        shown = spend.meter_for(db, account.workspace_id, "pro", now=datetime(2026, 11, 20, 12, tzinfo=SP))
        report = cost_report.build_report(db, "2026-11")
        text = cost_report.render(report)
    assert (shown["percent"], shown["state"]) == (99, "warning")
    [company] = report["companies"]
    assert (company["moon"]["percent"], company["moon"]["state"], company["moon"]["overCap"]) == (120, "paused", True)
    assert "lua  120% (pausada)" in text


def test_budget_levels_follow_the_brake_thresholds(monkeypatch) -> None:
    budget = 25_000_000
    assert [cost_report.budget_level(spent, budget) for spent in (0, 19_999_999, 20_000_000, 25_000_000, 30_000_000)] == [
        "ok", "ok", "warn", "soft_stop", "hard_stop",
    ]
    assert cost_report.budget_level(0, 0) == "unset"  # sem valor: sem níveis (como o freio)


def test_report_without_a_spend_counter_uses_the_usage_rows(session_factory, filled) -> None:
    with session_factory() as db:
        report = cost_report.build_report(db, "2026-11")
        text = cost_report.render(report)
    assert report["budget"]["source"] == "ai_usage" and report["budget"]["spentMicroUsd"] == 9_500_110
    assert report["advisor"]["consultRate"] is None and "Conselheiro: desligado" in text
    assert "ainda sem o contador do mês" in text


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


ONE_HOUR = {"type": "ephemeral", "ttl": "1h"}


def test_check_cache_request_is_the_server_request(monkeypatch) -> None:
    route, kwargs = check_cache.build_request()
    assert route.task == "customer_reply" and kwargs["model"] == "claude-haiku-5-5"
    # As duas camadas da resposta a cliente ficam 1 hora (ai_router.CACHE_TTLS); com --ttl 5m, o jeito de antes.
    assert [block.get("cache_control") for block in kwargs["system"]] == [ONE_HOUR] * 2
    _, short = check_cache.build_request("5m")
    assert [block.get("cache_control") for block in short["system"]] == [{"type": "ephemeral"}] * 2
    assert settings.ai_cache_shared_ttl == "1h"  # e o ambiente voltou ao que era
    # Instruções e foto passam com folga dos 512 tokens que o cache exige (~4 caracteres por token).
    assert sum(len(block["text"]) for block in kwargs["system"]) > 4 * 512 * 1.5


def _usage(read: int, write: int, one_hour: int | None = None) -> SimpleNamespace:
    usage = SimpleNamespace(input_tokens=40, output_tokens=30, cache_read_input_tokens=read, cache_creation_input_tokens=write)
    if one_hour is not None:
        usage.cache_creation = SimpleNamespace(ephemeral_5m_input_tokens=write - one_hour, ephemeral_1h_input_tokens=one_hour)
    return usage


def _fake_calls(monkeypatch, first: SimpleNamespace, second: SimpleNamespace) -> FakeMessages:
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setenv(check_cache.PAID_FLAG, "1")  # a trava das rodadas pagas (com o ok do Luiz)
    messages = FakeMessages(first, second)
    monkeypatch.setattr(ai_router, "make_client", lambda tier: SimpleNamespace(beta=SimpleNamespace(messages=messages)))
    return messages


@pytest.mark.parametrize(("second_read", "code"), [(900, 0), (0, 1)])
def test_check_cache_passes_only_when_the_second_call_reads_the_cache(monkeypatch, capsys, second_read, code) -> None:
    first = SimpleNamespace(model="claude-haiku-5-5", usage=_usage(0, 900))
    second = SimpleNamespace(model="claude-haiku-5-5", usage=_usage(second_read, 0 if second_read else 900))
    messages = _fake_calls(monkeypatch, first, second)
    assert check_cache.main([]) == code
    assert len(messages.calls) == 2 and messages.calls[0] == messages.calls[1]  # o mesmo pedido, byte a byte
    out = capsys.readouterr().out
    assert "1ª: entrada 40, gravou no cache 900 (5 min: 900, 1 hora: 0), leu do cache 0" in out
    assert ("Certo" in out) is (code == 0)


@pytest.mark.parametrize(
    ("first_usage", "code", "expected"),
    [
        (_usage(0, 900, one_hour=900), 0, "Certo"),  # gravou 1 hora, a segunda leu
        (_usage(0, 900, one_hour=0), 1, "não de 1 hora"),  # a marca saiu de 5 minutos
        (_usage(900, 0, one_hour=0), 0, "já leu do cache"),  # rodada de menos de 1 hora atrás: só a leitura
    ],
)
def test_check_cache_one_hour(monkeypatch, capsys, first_usage, code, expected) -> None:
    second = SimpleNamespace(model="claude-haiku-5-5", usage=_usage(900, 0, one_hour=0))
    messages = _fake_calls(monkeypatch, SimpleNamespace(model="claude-haiku-5-5", usage=first_usage), second)
    assert check_cache.main(["--ttl", "1h"]) == code
    assert [block["cache_control"] for block in messages.calls[0]["system"]] == [ONE_HOUR] * 2
    assert expected in capsys.readouterr().out


# ---------- a foto do dono: 5 minutos ou 1 hora? (sem IA, só os horários) ----------

cache_ttl_sim = _load("cache_ttl_sim")


def _times(*conversations: list[int]) -> dict[str, list[datetime]]:
    start = datetime(2026, 11, 3, 9, tzinfo=SP)
    return {f"t{i}": [start + timedelta(minutes=m) for m in minutes] for i, minutes in enumerate(conversations)}


def test_one_hour_for_the_owner_snapshot_pays_only_with_pauses_inside_the_hour() -> None:
    few = cache_ttl_sim.simulate(_times([0, 2, 20], [0, 1]), days=14)
    assert (few.conversations, few.turns, few.pauses_5_to_60, few.pauses_over_60) == (2, 5, 1, 0)
    # Sem pausas longas, empata em 0,75 / (1,25 − 0,05) = 0,625 pausa de 5 a 60 minutos por conversa.
    assert few.break_even_per_conversation == 0.625 and not few.one_hour_pays and few.month_saving_usd < 0
    many = cache_ttl_sim.simulate(_times([0, 2, 20], [0, 30]), days=14)
    assert many.one_hour_pays and many.month_saving_usd > 0
    # Depois de mais de 1 hora a foto é gravada de novo, a 2×: o empate sobe.
    late = cache_ttl_sim.simulate(_times([0, 20, 200], [0, 30]), days=14)
    assert late.pauses_over_60 == 1 and late.break_even_per_conversation == 0.938
    assert "1 hora PAGA" in cache_ttl_sim.render(many) and "NÃO paga" in cache_ttl_sim.render(few)
    assert "Nenhuma conversa" in cache_ttl_sim.render(cache_ttl_sim.simulate({}, days=14))


def test_the_simulation_reads_only_the_owner_message_times(session_factory, capsys) -> None:
    now = now_utc()
    with session_factory() as db:
        workspace_id = make_company(db).workspace_id
        db.add(AgentThread(id="thread-1", workspace_id=workspace_id, title="Conversa"))
        for index, (role, minutes) in enumerate([("user", 0), ("assistant", 1), ("user", 30), ("user", 31)]):
            db.add(AgentMessage(id=f"m{index}", thread_id="thread-1", role=role, text="TEXTO-PRIVADO",
                                created_at=now - timedelta(minutes=60 - minutes)))
        db.add(AgentMessage(id="old", thread_id="thread-1", role="user", text="x", created_at=now - timedelta(days=30)))
        db.commit()
        times = cache_ttl_sim.owner_turn_times(db, now - timedelta(days=14))
    assert list(times) == ["thread-1"] and len(times["thread-1"]) == 3  # só o dono, só no período
    url = str(session_factory.kw["bind"].url)
    assert cache_ttl_sim.main(["--database-url", url, "--json"]) == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert (data["conversations"], data["pauses_5_to_60"]) == (1, 1) and "TEXTO-PRIVADO" not in out
