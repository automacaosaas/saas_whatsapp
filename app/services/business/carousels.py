"""Carrosséis do Criar: gerar, listar, editar e apagar. Só a geração exige o plano Studio (a rota confere, e também a
franquia do mês)."""

import uuid
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.account import Account
from app.models.carousel import Carousel
from app.schemas.business import CarouselIn, CarouselPatch
from app.services.business import workspace_state as ws
from app.services.business.activity import log_activity
from app.services.business.assist import public_snapshot
from app.services.business.carousel_writer import write_demo, write_with_ai


class NotFound(Exception):
    pass


def _public_layers(layers: list[dict]) -> list[dict]:
    """As camadas com só o que pode aparecer para clientes: um carrossel é público (o da IA usa a foto pública; o do
    modo demonstração, isto)."""
    return [
        {**layer, "facts": [item["text"] for item in layer["items"] if item.get("visibility") == "public"]}
        for layer in layers
    ]


def create(
    db: Session,
    account: Account,
    request: CarouselIn,
    *,
    premium: bool = False,
    on_downgrade: Callable[[str], None] | None = None,
) -> Carousel:
    """`premium`: o "capricho máximo", com a IA mais capaz (a rota confere o plano e a franquia antes). Se a IA mais
    capaz não estiver disponível e o carrossel sair do modelo comum, `on_downgrade` fica sabendo e o Histórico não
    diz "capricho máximo"."""
    account_id, workspace_id, company, plan = account.id, account.workspace_id, account.workspace.name, account.plan
    downgraded: list[str] = []

    def note_downgrade(model: str) -> None:
        downgraded.append(model)
        if on_downgrade is not None:
            on_downgrade(model)

    if settings.agent_ai_enabled:
        snapshot = public_snapshot(db, workspace_id, company)
        draft = write_with_ai(
            request, snapshot, premium=premium, plan=plan, db=db, workspace_id=workspace_id, on_downgrade=note_downgrade
        )
    else:
        draft = write_demo(request, company, _public_layers(ws.brain_layers(db, workspace_id)))
    ws.lock_account(db, account_id)  # a conta pode ter sido apagada enquanto a IA escrevia
    carousel = Carousel(
        id=str(uuid.uuid4()),
        workspace_id=workspace_id,
        title=draft.title,
        topic=request.topic,
        goal=request.goal,
        style=request.style,
        caption=draft.caption,
        slides=[slide.model_dump() for slide in draft.slides],
    )
    db.add(carousel)
    how = " no capricho máximo" if premium and settings.agent_ai_enabled and not downgraded else ""
    log_activity(db, workspace_id, "agent", "carousel_created", f"Criei o carrossel “{draft.title}”{how}.")
    db.commit()
    return carousel


def list_all(db: Session, account: Account) -> list[Carousel]:
    return list(
        db.scalars(
            select(Carousel).where(Carousel.workspace_id == account.workspace_id).order_by(Carousel.created_at.desc())
        )
    )


def get(db: Session, account: Account, carousel_id: str) -> Carousel:
    carousel = db.get(Carousel, carousel_id)
    if carousel is None or carousel.workspace_id != account.workspace_id:
        raise NotFound(carousel_id)
    return carousel


def update(db: Session, account: Account, carousel_id: str, patch: CarouselPatch) -> Carousel:
    carousel = get(db, account, carousel_id)
    # Só os campos que vieram no pedido; as lâminas vão inteiras (com os padrões), como na criação.
    data = patch.model_dump()
    changes = {field: data[field] for field in patch.model_fields_set if data[field] is not None}
    for field, value in changes.items():
        setattr(carousel, field, value)
    if changes:
        db.commit()
    return carousel


def delete(db: Session, account: Account, carousel_id: str) -> None:
    carousel = get(db, account, carousel_id)
    db.delete(carousel)
    log_activity(db, account.workspace_id, "owner", "carousel_deleted", f"Carrossel apagado: {carousel.title}")
    db.commit()


def summary_out(carousel: Carousel) -> dict:
    return {
        "id": carousel.id,
        "title": carousel.title,
        "style": carousel.style,
        "slideCount": len(carousel.slides),
        "createdAt": carousel.created_at.isoformat(),
    }


def carousel_out(carousel: Carousel) -> dict:
    return {
        "id": carousel.id,
        "title": carousel.title,
        "topic": carousel.topic,
        "goal": carousel.goal,
        "style": carousel.style,
        "caption": carousel.caption,
        "slides": carousel.slides,
        "createdAt": carousel.created_at.isoformat(),
        "updatedAt": carousel.updated_at.isoformat(),
    }
