"""Criar: carrosséis do Instagram. Gerar exige o plano Studio e cabe na contagem do mês (20 carrosséis, até 5 em
"capricho máximo"), que é à parte da lua: nem o modo econômico nem a lua cheia param os carrosséis. Ver, editar e
apagar valem sempre."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api import limits
from app.api.deps import get_current_account
from app.api.usage import Charge, charge, refund
from app.core import rate_limit
from app.core.database import get_db
from app.models.account import Account
from app.schemas.business import CarouselIn, CarouselPatch
from app.services.business import carousels, plans
from app.services.business.ai_router import AIError

router = APIRouter(prefix="/api", tags=["painel"])

CAROUSELS_PER_DAY = 20  # contam os criados e as falhas que podem ter custado (ex.: a IA demorou demais)
DAILY_LIMIT = (
    f"Você já criou {CAROUSELS_PER_DAY} carrosséis nas últimas 24 horas, que é o limite por enquanto. "
    "Mais tarde eu libero mais."
)
NOT_FOUND = "Carrossel não encontrado."
STUDIO_ONLY = "Carrosséis fazem parte do plano Studio."


class CarouselCreateIn(CarouselIn):
    # "Capricho máximo": a IA mais capaz, só no Studio e até 5 por mês (contam também nos 20 do mês).
    premium: bool = False


@router.get("/carousels")
def list_carousels(account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    return {"carousels": [carousels.summary_out(c) for c in carousels.list_all(db, account)]}


@router.post("/carousels", status_code=status.HTTP_201_CREATED)
def create_carousel(
    body: CarouselCreateIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)
) -> dict:
    if not plans.includes(account.plan, "studio"):
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, STUDIO_ONLY)
    key = limits.account_key(limits.CAROUSEL, account.id)
    limits.enforce(key, CAROUSELS_PER_DAY, 86400, DAILY_LIMIT)
    try:
        # Os carrosséis contam à parte da lua (a contagem 20/5 é o limite): a conferência da lua deixa passar.
        metrics = ("carousels", "carousels_premium") if body.premium else ("carousels",)
        spent = charge(db, account, *metrics, task="carousel_premium" if body.premium else "carousel")
    except HTTPException:
        rate_limit.refund(key)  # barrado pela franquia do mês: a tentativa não gasta o limite do dia
        raise
    downgraded: list[str] = []
    try:
        carousel = carousels.create(db, account, body, premium=body.premium, on_downgrade=downgraded.append)
    except AIError as exc:
        if not exc.charged:
            rate_limit.refund(key)  # a IA nem chegou a gerar: a tentativa não gasta a cota do dia nem a do mês
            refund(db, spent)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    if downgraded and spent is not None:
        # O capricho máximo saiu do modelo comum (a organização não tem a retenção que a IA mais capaz exige):
        # conta como um carrossel comum, e o capricho volta para a franquia.
        refund(db, Charge(spent.workspace_id, ("carousels_premium",), spent.when))
    return carousels.carousel_out(carousel)


@router.get("/carousels/{carousel_id}")
def get_carousel(carousel_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    try:
        return carousels.carousel_out(carousels.get(db, account, carousel_id))
    except carousels.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from exc


@router.patch("/carousels/{carousel_id}")
def patch_carousel(
    carousel_id: str,
    body: CarouselPatch,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return carousels.carousel_out(carousels.update(db, account, carousel_id, body))
    except carousels.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from exc


@router.delete("/carousels/{carousel_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_carousel(carousel_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> None:
    try:
        carousels.delete(db, account, carousel_id)
    except carousels.NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from exc
