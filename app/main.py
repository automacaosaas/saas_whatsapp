from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.types import ASGIApp

from app.api.account import router as account_router
from app.api.assist import router as assist_router
from app.api.business import router as business_router
from app.api.carousels import router as carousels_router
from app.api.company import router as company_router
from app.api.deps import account_gone_handler, password_check_busy_handler
from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.learning import router as learning_router
from app.api.mira import router as mira_router
from app.api.notices import router as notices_router
from app.api.reminders import router as reminders_router
from app.api.usage import router as usage_router
from app.api.voice import router as voice_router
from app.api.webhook import router as webhook_router
from app.api.whatsapp_webhook import router as whatsapp_webhook_router
from app.core.config import log_production_warnings, settings
from app.core.database import init_db
from app.core.logging import configure_logging
from app.core.origin_check import OriginCheckMiddleware
from app.core.security import PasswordCheckBusy
from app.core.security_headers import SecurityHeadersMiddleware
from app.core.web_build import WebBuild
from app.services.business.workspace_state import AccountGone
from app.services.scheduler_service import scheduler_service


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    log_production_warnings()  # em produção, avisa no log o que ainda não está pronto (SQLite, WhatsApp...)
    init_db()
    if settings.scheduler_enabled:
        scheduler_service.start()
    try:
        yield
    finally:
        scheduler_service.shutdown()


def api_docs_urls() -> dict[str, str | None]:
    """A documentação da API (/docs, /redoc e /openapi.json) só existe fora de produção: em produção, 404."""
    if settings.is_production:
        return {"docs_url": None, "redoc_url": None, "openapi_url": None}
    return {"docs_url": "/docs", "redoc_url": "/redoc", "openapi_url": "/openapi.json"}


class MiraAPI(FastAPI):
    """O FastAPI com os cabeçalhos de segurança por fora de tudo. Um erro inesperado vira 500 no ServerErrorMiddleware
    do Starlette, que fica por fora dos middlewares do app: sem isto, esse 500 saía sem os cabeçalhos. Assim valem
    para toda resposta (404, 405, 413, 422, 429, o 403 da checagem de origem e o 500)."""

    def build_middleware_stack(self) -> ASGIApp:
        return SecurityHeadersMiddleware(super().build_middleware_stack())


app = MiraAPI(title=settings.app_name, lifespan=lifespan, **api_docs_urls())
app.add_middleware(OriginCheckMiddleware)
app.add_exception_handler(AccountGone, account_gone_handler)
app.add_exception_handler(PasswordCheckBusy, password_check_busy_handler)  # fila das senhas cheia: 429 na hora
app.include_router(health_router)
app.include_router(webhook_router)
app.include_router(whatsapp_webhook_router)  # o webhook multiempresa (/webhooks/whatsapp)
app.include_router(business_router)
app.include_router(account_router)
app.include_router(notices_router)
app.include_router(assist_router)
app.include_router(carousels_router)
# Rotas da Fase 1: cada frente preenche o próprio arquivo, sem mexer aqui.
app.include_router(mira_router)
app.include_router(reminders_router)
app.include_router(documents_router)
app.include_router(voice_router)
app.include_router(usage_router)
app.include_router(company_router)
# A IA que evolui (docs/MIRA_IA_EVOLUCAO.md): as chaves do dono em Privacidade e segurança.
app.include_router(learning_router)
# O que nenhuma rota atendeu vira arquivo do front (web/dist) ou o index.html das rotas do app.
app.router.default = WebBuild(app.router.not_found)
