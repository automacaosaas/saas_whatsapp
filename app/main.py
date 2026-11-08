from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.business import router as business_router
from app.api.health import router as health_router
from app.api.webhook import router as webhook_router
from app.core.config import settings
from app.core.database import init_db
from app.core.logging import configure_logging
from app.services.scheduler_service import scheduler_service


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    init_db()
    if settings.scheduler_enabled:
        scheduler_service.start()
    try:
        yield
    finally:
        scheduler_service.shutdown()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.include_router(health_router)
app.include_router(webhook_router)
app.include_router(business_router)
