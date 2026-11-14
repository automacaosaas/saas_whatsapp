"""O relatório da equipe "a Luvela ficou mais inteligente esta semana?" (scripts/rede_mira_report.py): aceite,
desfeito, corrigido, lacunas preenchidas, primeiro valor e "útil", semana contra semana; ids no lugar de nomes; nunca
texto de fato, rótulo ou mensagem; quem desligou "Ajudar a melhorar a Luvela" fora das medianas; e a fila de sugestões
da Rede Luvela."""

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.models.business_brain import BrainFact
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.models.rede import PlaybookProposal, RedeMiraAggregate
from app.models.workspace import Workspace
from app.services.business import rede
from app.tests.mira_phase1_support import make_company

ROOT = Path(__file__).resolve().parents[2]
SP = ZoneInfo("America/Sao_Paulo")
WEEK = "2026-W46"  # 9 a 15 de novembro de 2026
IN_WEEK = datetime(2026, 11, 11, 12, tzinfo=SP)
LAST_WEEK = datetime(2026, 11, 4, 12, tzinfo=SP)
OLD = datetime(2026, 10, 28, 12, tzinfo=SP)  # semana 2026-W44
REPORT_NOW = datetime(2026, 11, 16, 9, tzinfo=SP)
SECRETS = ("João", "Silva", "99999", "cobrar o", "Atendemos")


def _load():
    spec = importlib.util.spec_from_file_location("mira_rede_mira_report", ROOT / "scripts" / "rede_mira_report.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


report_script = _load()


def company(db, n: int, *, created: datetime = datetime(2026, 9, 1, 9, tzinfo=SP), network: bool = True,
            internal: bool = False) -> int:
    account = make_company(db, email=f"dono{n}@example.com", plan="pro", name=f"Salão do João {n}")
    workspace = db.get(Workspace, account.workspace_id)
    workspace.segment, workspace.created_at = "beleza", created
    workspace.learning_network, workspace.internal = network, internal
    workspace.learning_changed_at = created  # o dono viu a seção "Como eu fico melhor"
    db.flush()
    return account.workspace_id


def signal(db, wid: int, kind: str, when: datetime, **fields) -> None:
    db.add(MiraSignal(workspace_id=wid, kind=kind, created_at=when, **fields))


def action(db, wid: int, n: int, when: datetime, *, status: str = "executed", type_: str = "remember_fact",
           level: str = "N3") -> None:
    db.add(
        MiraAction(
            id=f"a{wid}-{n}", workspace_id=wid, type=type_, level=level, status=status, idempotency_key=f"k{wid}-{n}",
            payload={"text": "Atendemos com o João Silva"}, created_at=when, executed_at=when,
        )
    )


def fact(db, wid: int, key: str, text: str, when: datetime) -> None:
    db.add(
        BrainFact(workspace_id=wid, layer="identity" if key == "hours.week" else "finance", key=key, text=text,
                  source="owner", status="confirmed", created_at=when, confirmed_at=when)
    )


@pytest.fixture()
def week(session_factory):
    """Seis salões na conta (um novo nesta semana), um interno e um que desligou "Ajudar a melhorar a Luvela"."""
    with session_factory() as db:
        c1, c2, c3, c4, c5 = (company(db, n) for n in range(1, 6))
        c6 = company(db, 6, created=datetime(2026, 11, 10, 9, tzinfo=SP))
        c7 = company(db, 7, internal=True)
        c8 = company(db, 8, network=False)

        # Aceite: c1 3 de 4, c2 1 de 2, c3 1 de 1, c4 0 de 2 nesta semana; na passada c1 1 de 2, c2 0 de 1, c4 2 de 2.
        for _ in range(3):
            signal(db, c1, "action_accepted", IN_WEEK, value="remember_fact")
        signal(db, c1, "action_dismissed", IN_WEEK, reason="not_now", value="remember_fact")
        signal(db, c2, "proposal_accepted", IN_WEEK, value="brain")
        signal(db, c2, "action_dismissed", IN_WEEK, reason="wrong", value="create_reminder")
        signal(db, c3, "action_accepted", IN_WEEK, value="create_reminder")
        signal(db, c4, "action_dismissed", IN_WEEK, value="remember_fact")
        signal(db, c4, "action_dismissed", IN_WEEK, value="remember_fact")
        signal(db, c1, "action_accepted", LAST_WEEK, value="remember_fact")
        signal(db, c1, "action_dismissed", LAST_WEEK, reason="not_now", value="remember_fact")
        signal(db, c2, "action_dismissed", LAST_WEEK, reason="not_needed", value="remember_fact")
        signal(db, c4, "action_accepted", LAST_WEEK, value="remember_fact")
        signal(db, c4, "action_accepted", LAST_WEEK, value="remember_fact")
        for _ in range(5):  # quem saiu da Rede não pesa na mediana
            signal(db, c8, "action_dismissed", IN_WEEK, reason="wrong", value="remember_fact")
            signal(db, c7, "action_dismissed", IN_WEEK, reason="wrong", value="remember_fact")

        # Desfeito: c1 1 de 4 e c2 0 de 2 nesta semana; c1 1 de 2 na passada. Mostrar algo não é ação da Luvela sozinha.
        for n in range(4):
            action(db, c1, n, IN_WEEK, status="undone" if n == 0 else "executed")
        action(db, c2, 1, IN_WEEK)
        action(db, c2, 2, IN_WEEK)
        action(db, c1, 10, LAST_WEEK, status="undone")
        action(db, c1, 11, LAST_WEEK)
        action(db, c3, 1, IN_WEEK, type_="show_requirements", level="N0")

        # Lacunas: c1 já sabia o horário (W44) e aprendeu preços e pagamento nesta semana; c2 aprendeu o horário na
        # passada. Correção: c1 corrigiu uma informação que a Luvela anotou (e uma que ele mesmo digitou, que não conta).
        fact(db, c1, "hours.week", "Atendemos de terça a sábado com o João Silva, (11) 99999-9999", OLD)
        fact(db, c1, "services.prices", "Corte e escova com o João", IN_WEEK)
        fact(db, c1, "payment.methods", "Aceitamos Pix e cartão", IN_WEEK)
        fact(db, c2, "hours.week", "Atendemos todos os dias das 9h às 18h", LAST_WEEK)
        signal(db, c1, "fact_corrected", IN_WEEK, reason="owner", value="identity", ref="fact:1")
        signal(db, c1, "fact_corrected", IN_WEEK, reason="owner_edit", value="identity", ref="fact:1")
        signal(db, c1, "gap", IN_WEEK, reason="knowledge", value="cobrar o João Silva")
        signal(db, c1, "gap", IN_WEEK, reason="knowledge", value="horário do João")
        signal(db, c2, "gap", IN_WEEK, reason="knowledge", value="preço da escova")
        signal(db, c1, "gap", LAST_WEEK, reason="knowledge", value="endereço")
        signal(db, c3, "gap", IN_WEEK, reason="integration", value="cobrar o João Silva")  # não é falta de informação

        # Primeiro valor: c6 chegou na terça às 9h e a Luvela anotou a primeira coisa às 14h.
        action(db, c6, 1, datetime(2026, 11, 10, 14, tzinfo=SP))

        # Útil: c1 3 de 4 e c2 1 de 1 nesta semana; c1 1 de 2 na passada.
        for value in ("useful", "useful", "useful", "not_useful"):
            signal(db, c1, "message_feedback", IN_WEEK, value=value)
        signal(db, c2, "message_feedback", IN_WEEK, value="useful")
        signal(db, c1, "message_feedback", LAST_WEEK, value="useful")
        signal(db, c1, "message_feedback", LAST_WEEK, value="not_useful")
        db.commit()
        yield {"c1": c1, "c2": c2, "c3": c3, "c4": c4, "c5": c5, "c6": c6, "c7": c7, "c8": c8}


def _rows(report) -> dict:
    return {row["metric"]: row for row in report["smarter"]}


def test_smarter_this_week_compares_the_medians_with_last_week(session_factory, week) -> None:
    with session_factory() as db:
        report = report_script.build_report(db, week=WEEK, now=REPORT_NOW)

    assert (report["week"], report["from"], report["to"]) == (WEEK, "2026-11-09", "2026-11-15")
    assert (report["companies"], report["crossCompanies"]) == (7, 6)  # sem a interna; a que saiu da Rede fica fora
    rows = _rows(report)
    expected = {
        "acceptance": (0.625, 0.5, "✓", 4),
        "undo": (0.0, 0.5, "✓", 3),  # c1 1 de 4, c2 0 de 2 e a primeira anotação de c6
        "correction": (0.125, 0.0, "✗", 2),
        "coverage": (0.0, 0.0, "=", 6),
        "filled": (2.0, 1.0, "✓", 6),
        "missing_info": (3.0, 1.0, "✗", 6),
        "ttfv_hours": (5.0, None, "—", 1),
        "useful": (0.875, 0.5, "✓", 2),
    }
    assert {name: (r["current"], r["previous"], r["verdict"], r["companies"]) for name, r in rows.items()} == expected
    assert rows["ttfv_hours"]["within24h"] == 1.0
    assert report["dismissReasons"] == {"not_now": 1, "sem_motivo": 2, "wrong": 1}

    per = {row["id"]: row for row in report["perCompany"]}
    assert set(per) == {week[c] for c in ("c1", "c2", "c3", "c4", "c5", "c6", "c8")}
    c1 = per[week["c1"]]
    assert (c1["coverage"], c1["acceptance"], c1["undo"], c1["correction"], c1["useful"]) == (0.375, 0.75, 0.25, 0.25, 0.75)
    assert c1["score"] == 56.2 and c1["scoreBefore"] == 43.8 and c1["flags"] == []
    assert per[week["c4"]]["flags"] == ["nota caiu"] and per[week["c8"]]["flags"] == ["fora da Rede"]
    assert per[week["c6"]]["ttfvHours"] == 5.0 and per[week["c6"]]["scoreBefore"] is None
    assert all("name" not in row for row in report["perCompany"])
    trend = report["trend"]
    assert [t["week"] for t in trend] == ["2026-W43", "2026-W44", "2026-W45", WEEK]
    assert (trend[-1]["filled"], trend[-1]["missingInfo"], trend[-2]["filled"]) == (2, 3, 1)


def test_internal_accounts_only_with_the_flag(session_factory, week) -> None:
    with session_factory() as db:
        report = report_script.build_report(db, week=WEEK, include_internal=True, now=REPORT_NOW)
    per = {row["id"]: row for row in report["perCompany"]}
    assert per[week["c7"]]["flags"] == ["interna"] and report["crossCompanies"] == 7
    assert _rows(report)["acceptance"]["current"] == 0.5  # a interna (0 de 5) entra na mediana


def test_segments_and_the_snowball_curve_need_five_companies(session_factory, week) -> None:
    with session_factory() as db:
        report = report_script.build_report(db, week=WEEK, now=REPORT_NOW)
    [beleza] = [s for s in report["segments"] if s.get("segment")]
    assert (beleza["segment"], beleza["companies"], beleza["acceptance"]) == ("beleza", 6, 0.625)
    curve = report["curve"]
    assert len(curve) == 13 and curve[0]["weekSinceSignup"] == 0
    assert curve[0]["companies"] == 5 and curve[0]["coverage"] == 0.0  # a sexta empresa ainda não fechou a semana 0
    assert all(point["coverage"] is None for point in curve if point["companies"] < 5)


def test_the_report_never_shows_content_or_names_unless_asked(session_factory, week, capsys) -> None:
    url = str(session_factory.kw["bind"].url)
    assert report_script.main(["--database-url", url, "--week", WEEK]) == 0
    text = capsys.readouterr().out
    assert text.startswith(f"A Luvela ficou mais inteligente? · semana {WEEK} (9 de novembro de 2026 a 15 de novembro")
    assert "✓ Aceite dos cartões: 62% (antes 50%)" in text and "Rede Luvela" in text
    assert f"#{week['c1']} · beleza · pro" in text
    assert not any(secret in text for secret in SECRETS) and "Salão do" not in text

    assert report_script.main(["--database-url", url, "--week", WEEK, "--json"]) == 0
    raw = capsys.readouterr().out
    assert json.loads(raw)["week"] == WEEK
    assert not any(secret in raw for secret in SECRETS) and "Salão do" not in raw

    assert report_script.main(["--database-url", url, "--week", WEEK, "--names"]) == 0
    assert f"#{week['c1']} Salão do João 1" in capsys.readouterr().out  # o nome da empresa, só a pedido


def test_the_network_section_shows_switches_counts_and_queue(session_factory, week, monkeypatch) -> None:
    monkeypatch.setattr(settings, "mira_learning_enabled", False)
    monkeypatch.setattr(settings, "mira_network_enabled", False)
    monkeypatch.setattr(settings, "mira_network_min_workspaces", 5)
    with session_factory() as db:
        db.add(PlaybookProposal(id="p1", period=WEEK, segment="beleza", kind="routine_idea", dedupe_key="d",
                                payload={"text": "Lembrar o cliente na véspera."}, evidence=[]))
        db.commit()
        network = report_script.build_report(db, week=WEEK, now=REPORT_NOW)["network"]
    assert (network["enabled"], network["aiEnabled"], network["minWorkspaces"]) == (False, False, 5)
    assert network["eligible"] == 5  # c1..c5 (c6 tem menos de 7 dias; c7 é interna; c8 saiu)
    assert (network["period"], network["rows"], network["queue"]["new"], network["lastReview"]) == (None, 0, 1, None)


def test_the_network_counts_in_test_mode_never_write(session_factory, week, capsys, monkeypatch) -> None:
    monkeypatch.setattr(settings, "mira_network_min_workspaces", 5)
    url = str(session_factory.kw["bind"].url)
    assert report_script.main(["contagens", "--week", WEEK, "--database-url", url]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"Contagens da Rede Luvela em modo de teste · semana {WEEK} (nada é gravado)")
    assert "ramos com linhas próprias: beleza" in out and "R1 · beleza" in out
    assert not any(secret in out for secret in SECRETS) and "Salão do" not in out
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(RedeMiraAggregate)) == 0
        assert set(db.scalars(select(MiraSignal.topic))) == {None}  # nem os assuntos completados ficam gravados


def test_the_team_reads_and_decides_the_queue_from_the_command_line(session_factory, capsys) -> None:
    url = str(session_factory.kw["bind"].url)
    with session_factory() as db:
        db.add(
            PlaybookProposal(
                id="p1", period=WEEK, segment="beleza", kind="better_question",
                dedupe_key=rede.proposal_dedupe_key("beleza", "better_question", "hours.week", None),
                payload={"target": "hours.week", "newKey": None, "layer": None, "playbookVersion": "0.1.1",
                         "text": "Perguntar sábado e domingo separado.", "rationale": "A maioria não tem o horário."},
                evidence=[{"ref": "R3", "window": 4, "segment": "beleza", "metric": "place_coverage",
                           "dimension": "hours.week|missing", "n": 8, "denominator": 10, "value": "0.8000"}],
            )
        )
        db.commit()

    assert report_script.main(["fila", "--database-url", url]) == 0
    queue = capsys.readouterr().out
    assert "Sugestões da Rede Luvela para decidir (1)" in queue and "p1 · 2026-W46 · beleza · better_question" in queue

    assert report_script.main(["ver", "p1", "--database-url", url]) == 0
    shown = capsys.readouterr().out
    assert "8 de 10" in shown and "Rascunho da mudança:" in shown and "app/playbooks/beleza/" in shown

    assert report_script.main(["decidir", "p1", "aceitar", "--por", "luiz", "--nota", "Testar", "--database-url", url]) == 0
    assert "aceita" in capsys.readouterr().out
    assert report_script.main(["decidir", "p1", "publicar", "--por", "luiz", "--versao", "0.2.0", "--database-url", url]) == 2
    assert "0.1.1" in capsys.readouterr().err  # a versão 0.2.0 ainda não está no código
    assert report_script.main(["ver", "nada", "--database-url", url]) == 2
    with session_factory() as db:
        stored = db.get(PlaybookProposal, "p1")
        assert (stored.status, stored.decided_by, stored.note) == ("accepted", "luiz", "Testar")


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--week", "2026-46"], "AAAA-Www"),
        (["--week", "2025-W53"], "AAAA-Www"),
        (["--weeks", "0"], "--weeks"),
        (["ver"], "precisa do id"),
        (["decidir", "p1"], "--por"),
    ],
)
def test_the_command_checks_its_arguments(argv, message, capsys) -> None:
    with pytest.raises(SystemExit):
        report_script.main(argv)
    assert message in capsys.readouterr().err


def test_the_default_week_is_the_last_complete_one() -> None:
    assert report_script.last_complete_week(datetime(2026, 11, 16, 10, tzinfo=SP)) == WEEK  # segunda: a semana que acabou
    assert report_script.last_complete_week(datetime(2026, 11, 22, 23, tzinfo=SP)) == WEEK
    assert report_script.previous_week("2026-W01") == "2025-W52"


def test_signals_from_before_signup_or_outside_the_week_do_not_leak(session_factory, week) -> None:
    with session_factory() as db:
        assert db.scalar(select(MiraSignal.id).where(MiraSignal.workspace_id == week["c6"])) is None
        report = report_script.build_report(db, week="2026-W45", now=REPORT_NOW)
    ids = {row["id"] for row in report["perCompany"]}
    assert week["c6"] not in ids  # ainda não existia na semana 2026-W45
    assert _rows(report)["acceptance"]["current"] == 0.5
