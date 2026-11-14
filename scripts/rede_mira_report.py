"""A Luvela ficou mais inteligente esta semana? O relatório da equipe sobre a bola de neve e a Rede Luvela (só para a
equipe; nunca para clientes). Sem IA e sem conteúdo: só números, com o id da empresa no lugar do nome.

    python scripts/rede_mira_report.py                          # a última semana completa (ISO, São Paulo)
    python scripts/rede_mira_report.py --week 2026-W46 --weeks 8
    python scripts/rede_mira_report.py --json
    python scripts/rede_mira_report.py --names                  # mostra o nome das empresas no lugar do id
    python scripts/rede_mira_report.py --include-internal       # inclui as contas de teste e da equipe
    python scripts/rede_mira_report.py --database-url sqlite:///caminho/para/outro.db
    python scripts/rede_mira_report.py contagens                # as contagens da Rede em modo de teste (não grava)
    python scripts/rede_mira_report.py fila                     # as sugestões da Rede Luvela para a equipe decidir
    python scripts/rede_mira_report.py ver <id>                 # uma sugestão, a evidência e o rascunho da mudança
    python scripts/rede_mira_report.py decidir <id> aceitar --por luiz [--nota "..."]
    python scripts/rede_mira_report.py decidir <id> publicar --versao 0.2.0 --por luiz

As medidas da semana (mediana entre as empresas; cada empresa conta uma vez):
- Aceite: dos cartões e propostas que o dono decidiu, quantos aprovou (e os motivos do "Agora não").
- Desfeito: do que a Luvela fez sozinha (nível N3), quanto o dono desfez.
- Corrigido: das informações em uso no Cérebro, quantas o dono corrigiu ou apagou (fora as que ele mesmo digitou).
- Lacunas: quanto do roteiro do ramo o Cérebro já cobre, quantos lugares foram preenchidos na semana e quantas vezes
  faltou informação numa conversa.
- Primeiro valor: horas do cadastro até a primeira coisa útil (ação feita, cartão ou proposta aprovada); meta: 24 h.
- Útil: "útil" ÷ ("útil" + "não ajudou").
- Nota do cérebro (v0, interna): 50% cobertura + 25% precisão (1 − corrigido) + 25% aceite.
A curva da bola de neve põe as mesmas medidas por semanas desde o cadastro. Ramos e pontos da curva só aparecem com 5
empresas ou mais. Quem não ligou (ou desligou) "Ajudar a melhorar a Luvela" fica fora das medianas, dos ramos e da curva
(aparece só na lista por empresa, para o atendimento); a chave só vale depois de o dono vê-la (learning.network_on). Nunca sai daqui texto de fato, mensagem, rótulo, citação ou nome de cliente.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models.account import Account  # noqa: E402
from app.models.ai_batch import AIBatchItem  # noqa: E402
from app.models.ai_usage import AIUsage  # noqa: E402
from app.models.business_brain import BrainFact  # noqa: E402
from app.models.mira_action import MiraAction  # noqa: E402
from app.models.mira_signal import MiraSignal  # noqa: E402
from app.models.rede import PROPOSAL_STATUSES, PlaybookProposal, RedeMiraAggregate  # noqa: E402
from app.models.workspace import Workspace  # noqa: E402
from app.services.business import brain, company, playbooks, rede  # noqa: E402
from app.services.business.quota import TIMEZONE  # noqa: E402
from app.utils.datetime_utils import now_utc  # noqa: E402

MIN_GROUP = 5  # ramos e pontos da curva: 5 empresas ou mais (o mínimo da Rede)
CURVE_WEEKS = 12
TTFV_TARGET_HOURS = 24
SCORE_DROP_ALERT = 10.0  # pontos da nota do cérebro de uma semana para a outra
OWNER_TYPED_SOURCES = frozenset({"owner_edit", "signup"})  # o dono digitou: corrigir não é erro da Luvela
FIRST_VALUE_SKIP = frozenset({"show_requirements", "open_screen"})  # mostrar algo não é fazer algo
ACCEPTED = ("action_accepted", "proposal_accepted")
DISMISSED = ("action_dismissed", "proposal_dismissed")
FIX_KINDS = ("fact_corrected", "fact_deleted")
SIGNAL_KINDS = (*ACCEPTED, *DISMISSED, *FIX_KINDS, "gap", "message_feedback")
MONTHS = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro",
    "dezembro",
)
DECISIONS_PT = {"aceitar": "accept", "recusar": "reject", "analisar": "review", "publicar": "ship"}
STATUS_PT = {"new": "nova", "reviewing": "em análise", "accepted": "aceita", "rejected": "recusada", "shipped": "publicada"}
COMMANDS = ("relatorio", "contagens", "fila", "ver", "decidir")


# ---------- os dados (lidos uma vez; o texto dos fatos só é comparado aqui, nunca sai) ----------

@dataclass(frozen=True)
class Company:
    id: int
    name: str
    segment: str
    plan: str
    created_at: datetime
    internal: bool
    network: bool
    paused_until: datetime | None


@dataclass(frozen=True)
class Signal:
    kind: str
    reason: str | None
    value: str | None
    when: datetime


@dataclass(frozen=True)
class Action:
    type: str
    level: str
    status: str
    executed_at: datetime | None


@dataclass(frozen=True)
class Fact:
    layer: str
    key: str | None
    text: str
    status: str
    confirmed_at: datetime
    valid_to: datetime | None


@dataclass
class Data:
    companies: dict[int, Company]
    signals: dict[int, list[Signal]]
    actions: dict[int, list[Action]]
    facts: dict[int, list[Fact]]
    cost: dict[int, int]


def week_range(week: str) -> tuple[datetime, datetime]:
    return rede.window_bounds(week, 1)


def previous_week(week: str) -> str:
    return rede.iso_week(rede.week_start(week) - timedelta(days=7))


def last_complete_week(now: datetime) -> str:
    return rede.iso_week(now.astimezone(TIMEZONE).date() - timedelta(days=7))


def load(db: Session, *, include_internal: bool, until: datetime, cost_range: tuple[datetime, datetime]) -> Data:
    rows = db.execute(
        select(
            Workspace.id, Workspace.name, Workspace.segment, Workspace.created_at, Workspace.internal,
            Workspace.learning_network, Workspace.learning_changed_at, Workspace.learning_paused_until, Account.plan,
        )
        .join(Account, Account.workspace_id == Workspace.id)
        .where(Workspace.created_at < until)
        .order_by(Workspace.id, Account.id)
    ).all()
    companies: dict[int, Company] = {}
    for row in rows:
        if row.id in companies or (row.internal and not include_internal):
            continue
        segment = row.segment if row.segment in company.SEGMENTS else company.DEFAULT_SEGMENT
        companies[row.id] = Company(
            # Na Rede só depois de o dono ter visto a chave (learning.network_on): até salvar a seção, fica fora.
            row.id, row.name, segment, row.plan, row.created_at, bool(row.internal),
            bool(row.learning_network) and row.learning_changed_at is not None, row.learning_paused_until,
        )
    ids = list(companies)
    signals: dict[int, list[Signal]] = defaultdict(list)
    actions: dict[int, list[Action]] = defaultdict(list)
    facts: dict[int, list[Fact]] = defaultdict(list)
    cost: dict[int, int] = defaultdict(int)
    for start in range(0, len(ids), 500):
        chunk = ids[start : start + 500]
        for wid, kind, reason, value, when in db.execute(
            select(MiraSignal.workspace_id, MiraSignal.kind, MiraSignal.reason, MiraSignal.value, MiraSignal.created_at)
            .where(MiraSignal.workspace_id.in_(chunk), MiraSignal.kind.in_(SIGNAL_KINDS), MiraSignal.created_at < until)
        ):
            signals[wid].append(Signal(kind, reason, value, when))
        for wid, kind, level, status, executed_at in db.execute(
            select(MiraAction.workspace_id, MiraAction.type, MiraAction.level, MiraAction.status, MiraAction.executed_at)
            .where(MiraAction.workspace_id.in_(chunk), MiraAction.created_at < until)
        ):
            actions[wid].append(Action(kind, level, status, executed_at))
        for wid, layer, key, text, status, confirmed_at, valid_to in db.execute(
            select(
                BrainFact.workspace_id, BrainFact.layer, BrainFact.key, BrainFact.text, BrainFact.status,
                BrainFact.confirmed_at, BrainFact.valid_to,
            ).where(
                BrainFact.workspace_id.in_(chunk),
                BrainFact.confirmed_at.is_not(None),
                BrainFact.status.in_(("confirmed", "superseded")),
            )
        ):
            facts[wid].append(Fact(layer, key, text, status, confirmed_at, valid_to))
        for wid, spent in db.execute(
            select(AIUsage.workspace_id, func.coalesce(func.sum(AIUsage.cost_micro_usd), 0))
            .where(
                AIUsage.workspace_id.in_(chunk),
                AIUsage.created_at >= cost_range[0],
                AIUsage.created_at < cost_range[1],
            )
            .group_by(AIUsage.workspace_id)
        ):
            cost[wid] = int(spent or 0)
    return Data(companies, signals, actions, facts, cost)


# ---------- as medidas de uma empresa num intervalo ----------

def _in(moment: datetime | None, start: datetime, end: datetime) -> bool:
    return moment is not None and start <= moment < end


def acceptance(data: Data, wid: int, start: datetime, end: datetime) -> float | None:
    accepted = dismissed = 0
    for signal in data.signals.get(wid, ()):
        if _in(signal.when, start, end):
            accepted += signal.kind in ACCEPTED
            dismissed += signal.kind in DISMISSED
    return accepted / (accepted + dismissed) if accepted + dismissed else None


def dismiss_reasons(data: Data, ids: list[int], start: datetime, end: datetime) -> dict[str, int]:
    reasons: Counter = Counter()
    for wid in ids:
        for signal in data.signals.get(wid, ()):
            if signal.kind in DISMISSED and _in(signal.when, start, end):
                code = signal.reason if signal.reason in _dismiss_codes() else ("sem_motivo" if not signal.reason else "outro")
                reasons[code] += 1
    return dict(sorted(reasons.items()))


def _dismiss_codes() -> frozenset[str]:
    from app.services.business import actions

    return frozenset(actions.DISMISS_REASONS)


def undo_rate(data: Data, wid: int, start: datetime, end: datetime) -> float | None:
    """Do que a Luvela fez sozinha (N3) na semana, quanto o dono desfez."""
    done = [
        a for a in data.actions.get(wid, ())
        if a.level == "N3" and a.status in ("executed", "undone") and _in(a.executed_at, start, end)
    ]
    return sum(a.status == "undone" for a in done) / len(done) if done else None


def _facts_at(data: Data, wid: int, moment: datetime) -> list[Fact]:
    return [
        fact for fact in data.facts.get(wid, ())
        if fact.confirmed_at < moment and (fact.valid_to is None or fact.valid_to >= moment)
    ]


def correction_rate(data: Data, wid: int, start: datetime, end: datetime) -> float | None:
    """Das informações em uso, quantas o dono corrigiu ou apagou na semana (fora as que ele mesmo digitou)."""
    fixes = sum(
        1 for s in data.signals.get(wid, ())
        if s.kind in FIX_KINDS and _in(s.when, start, end) and (s.reason or "") not in OWNER_TYPED_SOURCES
    )
    in_use = len(_facts_at(data, wid, end)) + fixes
    return fixes / in_use if in_use else None


def _public_places(segment: str) -> tuple[playbooks.Playbook, set[str]]:
    book = playbooks.for_segment(segment)
    return book, {place.key for place in book.places if place.layer != "customers"}


def known_at(db: Session, data: Data, wid: int, moment: datetime) -> set[str]:
    book, public = _public_places(data.companies[wid].segment)
    return brain.known_places(db, wid, book, _facts_at(data, wid, moment)) & public


def coverage(db: Session, data: Data, wid: int, moment: datetime) -> float:
    _, public = _public_places(data.companies[wid].segment)
    return len(known_at(db, data, wid, moment)) / len(public) if public else 1.0


def filled(db: Session, data: Data, wid: int, start: datetime, end: datetime) -> int:
    return len(known_at(db, data, wid, end) - known_at(db, data, wid, start))


def missing_info(data: Data, wid: int, start: datetime, end: datetime) -> int:
    return sum(
        1 for s in data.signals.get(wid, ()) if s.kind == "gap" and s.reason == "knowledge" and _in(s.when, start, end)
    )


def useful(data: Data, wid: int, start: datetime, end: datetime) -> float | None:
    votes = Counter(
        s.value for s in data.signals.get(wid, ()) if s.kind == "message_feedback" and _in(s.when, start, end)
    )
    total = votes["useful"] + votes["not_useful"]
    return votes["useful"] / total if total else None


def first_value_hours(data: Data, wid: int) -> float | None:
    """Horas do cadastro até a primeira coisa útil: uma ação feita (que não seja só mostrar) ou um "sim" do dono."""
    moments = [
        a.executed_at for a in data.actions.get(wid, ())
        if a.executed_at is not None and a.status in ("executed", "undone") and a.type not in FIRST_VALUE_SKIP
    ]
    moments += [s.when for s in data.signals.get(wid, ()) if s.kind in ACCEPTED]
    if not moments:
        return None
    return max(0.0, (min(moments) - data.companies[wid].created_at).total_seconds() / 3600)


def brain_score(db: Session, data: Data, wid: int, start: datetime, end: datetime) -> float:
    """Nota do cérebro v0: 50% cobertura + 25% precisão + 25% aceite (sem dado de uma parte, as outras dividem o peso)."""
    parts = [(0.5, coverage(db, data, wid, end))]
    correction = correction_rate(data, wid, start, end)
    if correction is not None:
        parts.append((0.25, 1 - correction))
    accepted = acceptance(data, wid, start, end)
    if accepted is not None:
        parts.append((0.25, accepted))
    weight = sum(w for w, _ in parts)
    return round(100 * sum(w * v for w, v in parts) / weight, 1)


# ---------- o relatório ----------

def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 4) if values else None


def _verdict(current: float | None, previous: float | None, better: str) -> str:
    if current is None or previous is None:
        return "—"
    if abs(current - previous) < 1e-9:
        return "="
    return "✓" if (current > previous) == (better == "up") else "✗"


Measure = Callable[[int, datetime, datetime], float | None]


def _metric_row(name: str, label: str, better: str, values: tuple[list[float], list[float]], *, total: bool = False):
    current_values, previous_values = values
    if total:
        current, previous = float(sum(current_values)), float(sum(previous_values))
    else:
        current, previous = _median(current_values), _median(previous_values)
    return {
        "metric": name,
        "label": label,
        "better": better,
        "current": current,
        "previous": previous,
        "companies": len(current_values),
        "verdict": _verdict(current, previous, better),
    }


def _smarter(db: Session, data: Data, cross: list[int], week: str) -> list[dict[str, Any]]:
    weeks = (week_range(week), week_range(previous_week(week)))

    def collect(measure: Measure) -> tuple[list[float], list[float]]:
        out = []
        for start, end in weeks:
            alive = [wid for wid in cross if data.companies[wid].created_at < end]  # quem já existia na semana
            out.append([v for wid in alive if (v := measure(wid, start, end)) is not None])
        return out[0], out[1]

    def ttfv(start: datetime, end: datetime) -> list[float]:
        new = [wid for wid in cross if _in(data.companies[wid].created_at, start, end)]
        return [v for wid in new if (v := first_value_hours(data, wid)) is not None]

    (cur_start, cur_end), (prev_start, prev_end) = weeks
    rows = [
        _metric_row("acceptance", "Aceite dos cartões", "up", collect(lambda w, s, e: acceptance(data, w, s, e))),
        _metric_row("undo", "Desfeito (o que a Luvela fez sozinha)", "down", collect(lambda w, s, e: undo_rate(data, w, s, e))),
        _metric_row(
            "correction", "Corrigido ou apagado pelo dono", "down",
            collect(lambda w, s, e: correction_rate(data, w, s, e)),
        ),
        _metric_row("coverage", "Cobertura do roteiro", "up", collect(lambda w, s, e: coverage(db, data, w, e))),
        _metric_row(
            "filled", "Lugares do roteiro preenchidos", "up",
            collect(lambda w, s, e: float(filled(db, data, w, s, e))), total=True,
        ),
        _metric_row(
            "missing_info", "Vezes que faltou informação", "down",
            collect(lambda w, s, e: float(missing_info(data, w, s, e))), total=True,
        ),
        _metric_row("ttfv_hours", "Primeiro valor (horas, empresas novas)", "down", (
            ttfv(cur_start, cur_end), ttfv(prev_start, prev_end)
        )),
        _metric_row("useful", "Útil", "up", collect(lambda w, s, e: useful(data, w, s, e))),
    ]
    new_values = ttfv(cur_start, cur_end)
    rows[6]["within24h"] = (
        round(sum(v <= TTFV_TARGET_HOURS for v in new_values) / len(new_values), 4) if new_values else None
    )
    return rows


def _trend(db: Session, data: Data, cross: list[int], week: str, weeks: int) -> list[dict[str, Any]]:
    out = []
    current = week
    for _ in range(max(1, weeks)):
        start, end = week_range(current)
        alive = [wid for wid in cross if data.companies[wid].created_at < end]
        out.append(
            {
                "week": current,
                "companies": len(alive),
                "acceptance": _median([v for w in alive if (v := acceptance(data, w, start, end)) is not None]),
                "useful": _median([v for w in alive if (v := useful(data, w, start, end)) is not None]),
                "coverage": _median([coverage(db, data, w, end) for w in alive]),
                "filled": sum(filled(db, data, w, start, end) for w in alive),
                "missingInfo": sum(missing_info(data, w, start, end) for w in alive),
            }
        )
        current = previous_week(current)
    return list(reversed(out))


def _curve(db: Session, data: Data, cross: list[int], until: datetime) -> list[dict[str, Any]]:
    """A curva da bola de neve: as medidas na semana N desde o cadastro de cada empresa (só semanas já completas)."""
    points = []
    for n in range(CURVE_WEEKS + 1):
        accepted, liked, covered = [], [], []
        for wid in cross:
            start = data.companies[wid].created_at + timedelta(weeks=n)
            end = start + timedelta(weeks=1)
            if end > until:
                continue
            covered.append(coverage(db, data, wid, end))
            if (value := acceptance(data, wid, start, end)) is not None:
                accepted.append(value)
            if (value := useful(data, wid, start, end)) is not None:
                liked.append(value)
        enough = len(covered) >= MIN_GROUP
        points.append(
            {
                "weekSinceSignup": n,
                "companies": len(covered),
                "coverage": _median(covered) if enough else None,
                "acceptance": _median(accepted) if len(accepted) >= MIN_GROUP else None,
                "useful": _median(liked) if len(liked) >= MIN_GROUP else None,
            }
        )
    return points


def _segments(db: Session, data: Data, cross: list[int], week: str) -> list[dict[str, Any]]:
    start, end = week_range(week)
    groups: dict[str, list[int]] = defaultdict(list)
    for wid in cross:
        groups[data.companies[wid].segment].append(wid)
    out = []
    for segment, ids in sorted(groups.items()):
        if len(ids) < MIN_GROUP:
            continue
        out.append(
            {
                "segment": segment,
                "companies": len(ids),
                "coverage": _median([coverage(db, data, w, end) for w in ids]),
                "acceptance": _median([v for w in ids if (v := acceptance(data, w, start, end)) is not None]),
                "useful": _median([v for w in ids if (v := useful(data, w, start, end)) is not None]),
                "ttfvHours": _median([v for w in ids if (v := first_value_hours(data, w)) is not None]),
            }
        )
    hidden = sum(1 for ids in groups.values() if len(ids) < MIN_GROUP)
    if hidden:
        out.append({"segment": None, "hiddenSegments": hidden})
    return out


def _per_company(db: Session, data: Data, week: str, now: datetime, names: bool) -> list[dict[str, Any]]:
    start, end = week_range(week)
    prev_start, prev_end = week_range(previous_week(week))
    out = []
    for wid, info in sorted(data.companies.items()):
        score = brain_score(db, data, wid, start, end)
        before = brain_score(db, data, wid, prev_start, prev_end) if info.created_at < prev_end else None
        flags = []
        if before is not None and before - score >= SCORE_DROP_ALERT:
            flags.append("nota caiu")
        if info.paused_until is not None and info.paused_until > now:
            flags.append("noite pausada por qualidade")
        if not info.network:
            flags.append("fora da Rede")
        if info.internal:
            flags.append("interna")
        row = {
            "id": wid,
            "segment": info.segment,
            "plan": info.plan,
            "score": score,
            "scoreBefore": before,
            "coverage": round(coverage(db, data, wid, end), 4),
            "acceptance": _round(acceptance(data, wid, start, end)),
            "undo": _round(undo_rate(data, wid, start, end)),
            "correction": _round(correction_rate(data, wid, start, end)),
            "useful": _round(useful(data, wid, start, end)),
            "ttfvHours": _round(first_value_hours(data, wid), 1),
            "costMicroUsd": data.cost.get(wid, 0),
            "flags": flags,
        }
        if names:
            row["name"] = info.name
        out.append(row)
    return out


def _round(value: float | None, digits: int = 4) -> float | None:
    return None if value is None else round(value, digits)


def _network(db: Session, now: datetime) -> dict[str, Any]:
    period = db.scalar(select(RedeMiraAggregate.period).order_by(RedeMiraAggregate.computed_at.desc()).limit(1))
    by_metric = dict(
        db.execute(
            select(RedeMiraAggregate.metric, func.count()).group_by(RedeMiraAggregate.metric).order_by(RedeMiraAggregate.metric)
        ).all()
    )
    queue = dict(db.execute(select(PlaybookProposal.status, func.count()).group_by(PlaybookProposal.status)).all())
    last = db.scalars(
        select(AIBatchItem)
        .where(AIBatchItem.kind == rede.KIND_REVIEW)
        .order_by(AIBatchItem.created_at.desc(), AIBatchItem.id.desc())
        .limit(1)
    ).first()
    return {
        "enabled": rede.network_enabled(),
        "aiEnabled": rede.network_ai_enabled(),
        "minWorkspaces": rede.min_workspaces(),
        "eligible": len(rede.eligible_workspaces(db, now=now)),
        "period": period,
        "rows": sum(by_metric.values()),
        "rowsByMetric": by_metric,
        "queue": {status: int(queue.get(status, 0)) for status in PROPOSAL_STATUSES},
        "lastReview": None if last is None else {
            "subject": last.subject_ref,
            "status": last.status,
            "costMicroUsd": last.cost_micro_usd or last.reserved_micro_usd,
        },
    }


def build_report(
    db: Session,
    *,
    week: str,
    weeks: int = 4,
    include_internal: bool = False,
    names: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    moment = now or now_utc()
    start, end = week_range(week)
    data = load(db, include_internal=include_internal, until=end, cost_range=(start, end))
    # Quem não ligou (ou desligou) "Ajudar a melhorar a Luvela" fica fora do que é somado entre empresas.
    cross = [wid for wid, info in sorted(data.companies.items()) if info.network]
    return {
        "week": week,
        "from": start.date().isoformat(),
        "to": (end - timedelta(days=1)).date().isoformat(),
        "companies": len(data.companies),
        "crossCompanies": len(cross),
        "includeInternal": include_internal,
        "smarter": _smarter(db, data, cross, week),
        "dismissReasons": dismiss_reasons(data, cross, start, end),
        "trend": _trend(db, data, cross, week, weeks),
        "curve": _curve(db, data, cross, end),
        "segments": _segments(db, data, cross, week),
        "perCompany": _per_company(db, data, week, moment, names),
        "network": _network(db, moment),
    }


# ---------- o texto ----------

def _pct(value: float | None) -> str:
    return "—" if value is None else f"{round(100 * value)}%"


def _num(value: float | None, unit: str = "") -> str:
    if value is None:
        return "—"
    text = f"{value:.1f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{text}{unit}"


def _usd(micro: int) -> str:
    value = (Decimal(micro) / Decimal(1_000_000)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"US$ {value}".replace(".", ",")


def _day(iso: str) -> str:
    year, month, day = (int(part) for part in iso.split("-"))
    return f"{day} de {MONTHS[month - 1]} de {year}"


def _show(row: dict[str, Any]) -> str:
    if row["metric"] in ("acceptance", "undo", "correction", "coverage", "useful"):
        return f"{_pct(row['current'])} (antes {_pct(row['previous'])})"
    if row["metric"] == "ttfv_hours":
        share = f", {_pct(row.get('within24h'))} em até 24 h" if row.get("within24h") is not None else ""
        return f"{_num(row['current'], ' h')} (antes {_num(row['previous'], ' h')}){share}"
    return f"{_num(row['current'])} (antes {_num(row['previous'])})"


def render(report: dict[str, Any]) -> str:
    lines = [
        f"A Luvela ficou mais inteligente? · semana {report['week']} ({_day(report['from'])} a {_day(report['to'])})",
        f"Empresas: {report['companies']} · nas medianas: {report['crossCompanies']}"
        + (" · com as contas internas" if report["includeInternal"] else " · sem as contas internas"),
        "",
        "Mais inteligente esta semana?",
    ]
    for row in report["smarter"]:
        lines.append(f"  {row['verdict']} {row['label']}: {_show(row)} · {row['companies']} empresa(s)")
    reasons = report["dismissReasons"]
    if reasons:
        lines.append("  Motivos do \"Agora não\": " + ", ".join(f"{code} {n}" for code, n in reasons.items()))
    lines += ["", "Últimas semanas (medianas; preenchidos e faltou informação somados)"]
    for row in report["trend"]:
        lines.append(
            f"  {row['week']}: aceite {_pct(row['acceptance'])} · útil {_pct(row['useful'])} · cobertura "
            f"{_pct(row['coverage'])} · preenchidos {row['filled']} · faltou informação {row['missingInfo']} · "
            f"{row['companies']} empresa(s)"
        )
    lines += ["", f"Curva da bola de neve (semanas desde o cadastro; só com {MIN_GROUP}+ empresas)"]
    shown = [p for p in report["curve"] if p["coverage"] is not None]
    if not shown:
        lines.append(f"  ainda sem {MIN_GROUP} empresas em nenhuma semana")
    for point in shown:
        lines.append(
            f"  semana {point['weekSinceSignup']}: cobertura {_pct(point['coverage'])} · aceite "
            f"{_pct(point['acceptance'])} · útil {_pct(point['useful'])} · {point['companies']} empresas"
        )
    lines += ["", f"Ramos ({MIN_GROUP}+ empresas)"]
    segments = [s for s in report["segments"] if s.get("segment")]
    for segment in segments:
        lines.append(
            f"  {segment['segment']}: {segment['companies']} empresas · cobertura {_pct(segment['coverage'])} · aceite "
            f"{_pct(segment['acceptance'])} · útil {_pct(segment['useful'])} · primeiro valor "
            f"{_num(segment['ttfvHours'], ' h')}"
        )
    hidden = next((s["hiddenSegments"] for s in report["segments"] if not s.get("segment")), 0)
    if not segments:
        lines.append(f"  nenhum ramo com {MIN_GROUP}+ empresas")
    if hidden:
        lines.append(f"  {hidden} ramo(s) com menos de {MIN_GROUP} empresas ficam de fora")
    lines += ["", "Por empresa (id no lugar do nome; --names para mostrar)"]
    for row in report["perCompany"]:
        who = f"#{row['id']}" + (f" {row['name']}" if "name" in row else "")
        drop = ""
        if row["scoreBefore"] is not None:
            drop = f" (antes {_num(row['scoreBefore'])})"
        flags = f" ⚠ {', '.join(row['flags'])}" if row["flags"] else ""
        lines.append(
            f"  {who} · {row['segment']} · {row['plan']} · nota {_num(row['score'])}{drop} · cobertura "
            f"{_pct(row['coverage'])} · aceite {_pct(row['acceptance'])} · desfeito {_pct(row['undo'])} · corrigido "
            f"{_pct(row['correction'])} · útil {_pct(row['useful'])} · primeiro valor {_num(row['ttfvHours'], ' h')} · "
            f"{_usd(row['costMicroUsd'])}{flags}"
        )
    network = report["network"]
    queue = network["queue"]
    lines += [
        "",
        "Rede Luvela",
        f"  ligada: {'sim' if network['enabled'] else 'não'} · análise com IA: {'sim' if network['aiEnabled'] else 'não'}"
        f" · mínimo por contagem: {network['minWorkspaces']} empresas · elegíveis agora: {network['eligible']}",
        f"  contagens: {network['period'] or 'nenhuma'} · {network['rows']} linha(s)"
        + (" (" + ", ".join(f"{m} {n}" for m, n in network["rowsByMetric"].items()) + ")" if network["rows"] else ""),
        "  fila: " + ", ".join(f"{STATUS_PT[status]} {queue[status]}" for status in PROPOSAL_STATUSES),
    ]
    last = network["lastReview"]
    if last:
        lines.append(f"  última análise: {last['subject']} · {last['status']} · {_usd(last['costMicroUsd'])}")
    return "\n".join(lines) + "\n"


# ---------- as contagens da Rede em modo de teste ----------

def render_counts(db: Session, week: str, now: datetime) -> str:
    """O que a contagem de domingo gravaria agora (rede.rollup), sem gravar nada: quem chama desfaz a transação."""
    result = rede.rollup(db, period=week, now=now)
    rows = rede.reference_rows(db, week)
    lines = [
        f"Contagens da Rede Luvela em modo de teste · semana {week} (nada é gravado)",
        f"  empresas elegíveis: {result.eligible} · ramos com linhas próprias: {', '.join(result.segments) or 'nenhum'}"
        f" · linhas: {result.rows} (cada uma com {rede.min_workspaces()} empresas ou mais)",
    ]
    for ref, row in rows:
        value = rede.value_text(row.value)
        share = f"{row.n_workspaces} de {row.denominator}" if row.denominator is not None else f"{row.n_workspaces} empresas"
        lines.append(
            f"  {ref} · {row.segment} · {row.window_weeks} semanas · {row.metric} · {row.dimension} · {share} · {value}"
        )
    if result.rows > len(rows):
        lines.append(f"  ... e mais {result.rows - len(rows)} linha(s)")
    return "\n".join(lines) + "\n"


# ---------- a fila de sugestões ----------

def _proposal_line(proposal: PlaybookProposal) -> list[str]:
    payload = proposal.payload or {}
    target = payload.get("newKey") or payload.get("target") or "-"
    return [
        f"  {proposal.id} · {proposal.period} · {proposal.segment} · {proposal.kind} · {target} · "
        f"{STATUS_PT.get(proposal.status, proposal.status)} · {len(proposal.evidence or [])} evidência(s)",
        f"     {payload.get('text', '')}",
    ]


def render_queue(db: Session) -> str:
    proposals = rede.queue(db, statuses=("new", "reviewing", "accepted"))
    lines = [f"Sugestões da Rede Luvela para decidir ({len(proposals)})"]
    for proposal in proposals:
        lines += _proposal_line(proposal)
    if not proposals:
        lines.append("  nenhuma sugestão esperando")
    return "\n".join(lines) + "\n"


def render_proposal(db: Session, proposal_id: str) -> str:
    proposal = rede.get_proposal(db, proposal_id)
    payload = proposal.payload or {}
    lines = [
        f"Sugestão {proposal.id} · {STATUS_PT.get(proposal.status, proposal.status)}",
        f"  semana {proposal.period} · ramo {proposal.segment} · tipo {proposal.kind} · roteiro v"
        f"{payload.get('playbookVersion', '?')} · modelo {proposal.model or '-'} · instruções {proposal.prompt_version or '-'}",
        f"  mudança: {payload.get('text', '')}",
        f"  por quê: {payload.get('rationale', '')}",
        "  evidência (contagens com 5 empresas ou mais):",
    ]
    for item in proposal.evidence or []:
        share = f"{item.get('n')} de {item.get('denominator')}" if item.get("denominator") else f"{item.get('n')} empresas"
        lines.append(
            f"    {item.get('ref')} · {item.get('segment')} · {item.get('window')} semanas · {item.get('metric')} · "
            f"{item.get('dimension')} · {share} · valor {item.get('value')}"
        )
    if proposal.note or proposal.decided_by:
        lines.append(f"  decisão: {proposal.decided_by or '-'} · {proposal.note or ''}".rstrip(" ·"))
    lines += ["", "Rascunho da mudança:", *(f"  {line}" for line in rede.draft_change(proposal))]
    return "\n".join(lines) + "\n"


# ---------- a linha de comando ----------

def _engine(url: str | None):
    from app.core.config import settings
    from app.core.database import build_engine

    return build_engine(url or settings.database_url)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="A Luvela ficou mais inteligente? Relatório da equipe e a fila de sugestões da Rede Luvela."
    )
    parser.add_argument("command", nargs="?", default="relatorio", choices=COMMANDS, help="o que fazer")
    parser.add_argument("proposal", nargs="?", help="o id da sugestão (ver, decidir)")
    parser.add_argument("decision", nargs="?", choices=tuple(DECISIONS_PT), help="a decisão (decidir)")
    parser.add_argument("--week", help="semana ISO AAAA-Www (padrão: a última semana completa, em São Paulo)")
    parser.add_argument("--weeks", type=int, default=4, help="semanas na tendência (padrão: 4)")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    parser.add_argument("--names", action="store_true", help="mostrar o nome das empresas")
    parser.add_argument("--include-internal", action="store_true", help="incluir as contas internas e de teste")
    parser.add_argument("--database-url", help="banco a ler (padrão: DATABASE_URL do .env)")
    parser.add_argument("--por", help="quem decidiu (decidir)")
    parser.add_argument("--nota", help="uma nota curta sobre a decisão (decidir)")
    parser.add_argument("--versao", help="a versão nova do roteiro, já no código (decidir ... publicar)")
    args = parser.parse_args(argv)

    week = args.week or last_complete_week(now_utc())
    try:
        rede.week_start(week)
    except ValueError:
        parser.error("use a semana no formato AAAA-Www (por exemplo, 2026-W46)")
    if not 1 <= args.weeks <= 52:
        parser.error("--weeks vai de 1 a 52")
    if args.command in ("ver", "decidir") and not args.proposal:
        parser.error(f"{args.command} precisa do id da sugestão")
    if args.command == "decidir" and (not args.decision or not args.por):
        parser.error("decidir precisa da decisão (aceitar, recusar, analisar ou publicar) e de --por")

    engine = _engine(args.database_url)
    try:
        with Session(engine) as db:
            if args.command == "contagens":
                try:
                    print(render_counts(db, week, now_utc()), end="")
                finally:
                    db.rollback()  # modo de teste: nem as contagens nem os assuntos completados ficam gravados
            elif args.command == "fila":
                print(render_queue(db), end="")
            elif args.command == "ver":
                print(render_proposal(db, args.proposal), end="")
            elif args.command == "decidir":
                proposal = rede.decide(
                    db, args.proposal, decision=DECISIONS_PT[args.decision], note=args.nota, decided_by=args.por,
                    shipped_version=args.versao,
                )
                db.commit()
                print(f"Sugestão {proposal.id}: {STATUS_PT[proposal.status]}.")
            else:
                report = build_report(
                    db, week=week, weeks=args.weeks, include_internal=args.include_internal, names=args.names
                )
                if args.json:
                    print(json.dumps(report, ensure_ascii=False, indent=2))
                else:
                    print(render(report), end="")
    except rede.ProposalNotFound:
        print(f"Nenhuma sugestão com o id {args.proposal}.", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
