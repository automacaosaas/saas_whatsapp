"""O cartão "Primeiros passos" do Início (MIRA_UI_REFERENCES, IN3): os 3 passos do roteiro do ramo, com o que já
foi feito calculado pelo código a partir do que está guardado (o link do site, o Cérebro, os lembretes, as rotinas e
as conexões). Nada aqui grava: dispensar o cartão ("Agora não") fica no aparelho.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.account import Account
from app.models.business_brain import AgentAutomation
from app.models.owner_reminder import OwnerReminder
from app.services.business import brain, company, playbooks
from app.services.business import workspace_state as ws

# Sem a IA, o servidor só guarda o link: o passo do site não promete uma leitura que não acontece.
SITE_DETAIL_DEMO = "Cole o link do site. Por enquanto eu só guardo o link: para ler o site, eu preciso da IA ligada."
GUESS_INTROS = {"site": "Pelo seu site", "brain": "Pelo que você me contou", "name": "Pelo nome da empresa"}


def _exists(db: Session, model: Any, workspace_id: int) -> bool:
    return db.scalar(select(model.id).where(model.workspace_id == workspace_id).limit(1)) is not None


def _action(step: playbooks.Step, playbook: playbooks.Playbook) -> dict[str, str]:
    action = dict(step.action)
    if action["type"] == "teach":
        place = playbook.place(action["place"])
        if place is not None:  # o roteiro é conferido ao carregar
            action.update(layer=place.layer, question=place.question, label=place.label)
    return action


def first_steps(db: Session, account: Account) -> dict[str, Any]:
    """Os 3 passos do ramo da empresa (o genérico, sem ramo). `active` é o primeiro que ainda falta."""
    workspace_id = account.workspace_id
    segment = company.segment_of(account.workspace)
    playbook = playbooks.for_segment(segment)
    known = brain.known_places(db, workspace_id, playbook)
    facts = {
        "site": bool(account.site_url),
        "reminder": _exists(db, OwnerReminder, workspace_id),
        "routine": _exists(db, AgentAutomation, workspace_id),
    }
    connected = ws.connected_ids(db, workspace_id)

    def holds(condition: str) -> bool:
        kind, _, target = condition.partition(":")
        if kind == "place":
            return target in known
        if kind == "connector":
            return target in connected
        return facts.get(condition, False)

    steps = []
    active_taken = False
    for step in playbook.first_steps:
        done = any(holds(condition) for condition in step.done_when)
        active = not done and not active_taken
        active_taken = active_taken or active
        action = _action(step, playbook)
        detail = SITE_DETAIL_DEMO if action["type"] == "site" and not settings.agent_ai_enabled else step.detail
        steps.append(
            {"id": step.id, "title": step.title, "detail": detail, "done": done, "active": active, "action": action}
        )
    return {
        "segment": segment,
        "segmentLabel": company.SEGMENT_LABELS[segment],
        "done": sum(1 for step in steps if step["done"]),
        "total": len(steps),
        "steps": steps,
    }


def guess_out(db: Session, account: Account) -> dict[str, str] | None:
    """O palpite de ramo para o cartão perguntar "Acertei?", só enquanto o dono não escolheu. A frase diz de onde
    veio o palpite: "Pelo seu site" só quando ele veio mesmo do que eu li no site."""
    if account.workspace.segment in company.SEGMENTS:
        return None
    guess = company.guess_segment(db, account)
    if guess is None:
        return None
    segment, basis = guess
    return {
        "segment": segment,
        "label": company.SEGMENT_LABELS[segment],
        "basis": basis,
        "question": f"{GUESS_INTROS[basis]}, vocês são {company.SEGMENT_PHRASES[segment]}. Acertei?",
    }


def profile(db: Session, account: Account) -> dict[str, Any]:
    """O que GET /api/company devolve: o ramo (ou o palpite), a lista para escolher e os primeiros passos."""
    return {
        **company.segment_out(account.workspace),
        "guess": guess_out(db, account),
        "segments": [
            {"id": segment, "label": company.SEGMENT_LABELS[segment], "hint": company.SEGMENT_HINTS[segment]}
            for segment in company.SEGMENTS
        ],
        "firstSteps": first_steps(db, account),
    }
