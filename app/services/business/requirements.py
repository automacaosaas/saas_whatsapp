"""O que falta para cada trabalho da Mira, calculado por código (docs/MIRA_BRAIN_PLAN.md, 2.4, "Dizer o que falta").

Junta o roteiro do ramo (o que o trabalho precisa), o plano da conta, as conexões ligadas, o que o cérebro já sabe e
o que existe de verdade no app (catalog.py). Integração ou recurso que ainda não existe é "soon" ("em breve"), mesmo
com a conexão ligada: hoje conectar só guarda a permissão. O modelo nunca decide isso.

Para a F1.3: `action_items(db, account, job)` devolve os itens no formato do cartão "o que falta" da ação
show_requirements ({id, label, status: ok|plan|soon|missing, detail, href}) e troca a tabela provisória `_JOB_NEEDS`
de actions.py; os ids de trabalho são os de `actions.REQUIREMENT_JOBS` (todo roteiro tem os mesmos, veja
playbooks.COMMON_JOBS). `match_job` reconhece o trabalho pelas palavras do roteiro (modo demonstração). A empresa vem
sempre da conta da sessão.
"""

from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.models.account import Account
from app.services.business import brain, company, plans, playbooks
from app.services.business import workspace_state as ws
from app.services.business.catalog import CONNECTORS_BY_ID, FEATURES, is_live

RequirementStatus = Literal["ok", "missing", "soon"]
JobState = Literal["ready", "missing", "soon"]
STATUS_LABELS: dict[str, str] = {"ok": "pronto", "missing": "falta", "soon": "em breve"}
SOON = "Chega em breve"
NEEDS_AI = "Precisa da IA ligada"


class UnknownJob(LookupError):
    """O roteiro do ramo da empresa não tem esse trabalho."""


@dataclass(frozen=True)
class Requirement:
    kind: Literal["plan", "connector", "feature", "place", "site"]
    id: str
    label: str  # para a linha do cartão ("Plano Pro", "Pagamentos", "Seus horários")
    status: RequirementStatus
    detail: str  # "Você já tem", "Chega em breve", a pergunta do lugar...
    phrase: str  # para a frase do resumo ("o plano Pro", "Pagamentos", "seus horários")
    href: str | None = None  # onde o dono resolve o que falta agora (só nos itens "missing")


@dataclass(frozen=True)
class JobStatus:
    job: playbooks.Job
    state: JobState
    requirements: tuple[Requirement, ...]
    summary: str


@dataclass(frozen=True)
class _Company:
    playbook: playbooks.Playbook
    plan: str
    site: bool
    connected: set[str]
    known: set[str]


def _capitalized(text: str) -> str:
    return text[:1].upper() + text[1:]


def _lowered(text: str) -> str:
    return text[:1].lower() + text[1:]


def _requirements(job: playbooks.Job, ctx: _Company) -> list[Requirement]:
    lines: list[Requirement] = []
    if job.plan != "free":
        name = plans.PLAN_NAMES[job.plan]
        if plans.includes(ctx.plan, job.plan):
            lines.append(Requirement("plan", job.plan, f"Plano {name}", "ok", "Você já tem", f"o plano {name}"))
        else:
            lines.append(
                Requirement(
                    "plan", job.plan, f"Plano {name}", "missing", f"Você está no {plans.PLAN_NAMES[ctx.plan]}",
                    f"o plano {name}", f"/planos?plano={job.plan}",
                )
            )
    for connector_id in job.connectors:
        info = CONNECTORS_BY_ID[connector_id]
        if not info.live:
            lines.append(Requirement("connector", connector_id, info.name, "soon", SOON, info.name))
        elif connector_id in ctx.connected:
            lines.append(Requirement("connector", connector_id, info.name, "ok", "Conectado", info.name))
        else:
            lines.append(
                Requirement(
                    "connector", connector_id, info.name, "missing", "Falta conectar", f"conectar {info.name}",
                    "/conexoes",
                )
            )
    for feature_id in job.features:
        feature = FEATURES[feature_id]
        if is_live(feature):
            phrase = _lowered(feature.label)
            lines.append(Requirement("feature", feature_id, feature.label, "ok", "Já funciona", phrase))
        else:
            detail = NEEDS_AI if feature.live and feature.needs_ai else SOON
            lines.append(Requirement("feature", feature_id, feature.label, "soon", detail, _lowered(feature.label)))
    if "site" in job.needs:
        if ctx.site:
            lines.append(Requirement("site", "site", "Seu site", "ok", "Já tenho o link", "o link do seu site"))
        else:
            lines.append(
                Requirement(
                    "site", "site", "Seu site", "missing", "Me passe o link no Cérebro", "o link do seu site",
                    "/cerebro",
                )
            )
    for key in job.places:
        place = ctx.playbook.place(key)
        if place is None:  # o roteiro é conferido ao carregar; não acontece
            continue
        if key in ctx.known:
            lines.append(Requirement("place", key, _capitalized(place.label), "ok", "Já sei", place.label))
        else:
            lines.append(
                Requirement(
                    "place", key, _capitalized(place.label), "missing", place.question, place.label,
                    f"/cerebro?contar={key}",
                )
            )
    return lines


def _verb(items: list[str], one: str, many: str) -> str:
    return one if len(items) == 1 else many


def summary(job: playbooks.Job, lines: list[Requirement]) -> str:
    """Uma frase, na voz da Mira: o que falta agora e o que chega em breve (nunca "já dá" sem estar pronto)."""
    title = _lowered(job.title)
    missing = [line.phrase for line in lines if line.status == "missing"]
    soon = [line.phrase for line in lines if line.status == "soon"]
    if not missing and not soon:
        return f"Já dá para {title}."
    now = f"{_verb(missing, 'falta', 'faltam')} {playbooks.join_pt(missing)}" if missing else ""
    later = playbooks.join_pt(soon)
    if not soon:
        return f"Para {title}, {now}."
    if not missing:
        return f"Para {title}, {_verb(soon, 'falta', 'faltam')} {later}, que {_verb(soon, 'chega', 'chegam')} em breve."
    return f"Para {title}, {now}. {_capitalized(later)} {_verb(soon, 'chega', 'chegam')} em breve."


def _context(db: Session, account: Account) -> _Company:
    playbook = playbooks.for_segment(company.segment_of(account.workspace))
    return _Company(
        playbook=playbook,
        plan=account.plan,
        site=bool(account.site_url),
        connected=ws.connected_ids(db, account.workspace_id),
        known=brain.known_places(db, account.workspace_id, playbook),
    )


def _status(job: playbooks.Job, ctx: _Company) -> JobStatus:
    lines = _requirements(job, ctx)
    state: JobState = (
        "soon" if any(line.status == "soon" for line in lines)
        else "missing" if any(line.status == "missing" for line in lines)
        else "ready"
    )
    return JobStatus(job, state, tuple(lines), summary(job, lines))


def job_status(db: Session, account: Account, job_id: str) -> JobStatus:
    """O que falta para um trabalho do roteiro do ramo da empresa. Levanta UnknownJob."""
    ctx = _context(db, account)
    job = ctx.playbook.job(job_id)
    if job is None:
        raise UnknownJob(job_id)
    return _status(job, ctx)


def all_jobs(db: Session, account: Account) -> list[JobStatus]:
    """Todos os trabalhos do roteiro do ramo, na ordem do roteiro."""
    ctx = _context(db, account)
    return [_status(job, ctx) for job in ctx.playbook.jobs]


def match_job(account: Account, text: str) -> str | None:
    """O trabalho de que o pedido do dono fala (modo demonstração: por palavras do roteiro). None: a Mira pergunta."""
    return playbooks.match_job(company.segment_of(account.workspace), text)


def requirement_out(line: Requirement) -> dict[str, Any]:
    return {
        "kind": line.kind,
        "id": line.id,
        "label": line.label,
        "status": line.status,
        "statusLabel": STATUS_LABELS[line.status],
        "detail": line.detail,
        "href": line.href,
    }


def job_out(status: JobStatus) -> dict[str, Any]:
    """O que vai para a tela. `notifyWhenReady`: o cartão pode oferecer "Me avise quando ficar pronto" (há algo em
    breve)."""
    return {
        "id": status.job.id,
        "title": status.job.title,
        "state": status.state,
        "summary": status.summary,
        "notifyWhenReady": status.state == "soon",
        "requirements": [requirement_out(line) for line in status.requirements],
    }


def action_items(db: Session, account: Account, job_id: str) -> list[dict[str, Any]]:
    """Os itens do cartão "o que falta" no formato da ação show_requirements (F1.3): {id: "kind:id" (ou "site"),
    label, status: ok|plan|soon|missing, detail, href}. O plano que falta vem como "plan". Recurso que já funciona
    não vira item: o cartão mostra só o que importa. Trabalho fora do roteiro: lista vazia."""
    try:
        status = job_status(db, account, job_id)
    except UnknownJob:
        return []
    items = []
    for line in status.requirements:
        if line.kind == "feature" and line.status == "ok":
            continue
        state = "plan" if line.kind == "plan" and line.status == "missing" else line.status
        detail = None if line.status == "ok" else "em breve" if line.detail == SOON else _lowered(line.detail)
        items.append(
            {
                "id": "site" if line.kind == "site" else f"{line.kind}:{line.id}",
                "label": line.label,
                "status": state,
                "detail": detail,
                "href": line.href,
            }
        )
    return items
