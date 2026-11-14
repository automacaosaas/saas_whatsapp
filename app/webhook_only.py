"""Só o webhook do WhatsApp (/webhooks/whatsapp): a porta que vai para o túnel no teste com o número da Meta.

A Meta só avisa um endereço público com HTTPS, e no teste esse endereço é um túnel até este computador. Um túnel para
o app inteiro (porta 8000) publicaria também o login, a API e a documentação. Este app tem uma rota só: tudo o mais
responde 404. Ele usa o mesmo banco e as mesmas chaves do .env, então o cartão da resposta aparece no app de sempre.

    python -m uvicorn app.webhook_only:app --host 127.0.0.1 --port 8010 --no-access-log

Quatro diferenças para o app de sempre, todas por ser a porta pública:
- Sem o segredo do app (WHATSAPP_APP_SECRET) ele fica fechado: verificação e avisos respondem 503. Com o segredo, o
  webhook confere a assinatura da Meta em todo aviso. Aqui nunca entra aviso sem assinatura, nem em desenvolvimento.
- O registro de acessos do uvicorn fica desligado mesmo sem o --no-access-log: a Meta manda o token de verificação no
  endereço do pedido de verificação, e essa linha o mostraria inteiro.
- Não cria tabela nem liga o agendador (isso é do app de sempre).
- Confere uma vez, ao subir, se o banco está na migração 0028 ou mais nova (a coluna attempts de whatsapp_events).
  Sem ela, cada aviso daria erro e a Meta acabaria desistindo dele: a porta fica fechada (503) e o log diz para rodar
  "python -m alembic upgrade head" e subir de novo.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from starlette.types import ASGIApp

from app.api.whatsapp_webhook import router as whatsapp_webhook_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.security_headers import SecurityHeadersMiddleware

logger = logging.getLogger(__name__)

CLOSED = "Webhook signature is not configured"
NOT_MIGRATED = "Database is not migrated"
# A coluna que a migração 0028 (0028_whatsapp_retry_and_marks) criou: sem ela, o banco está velho demais.
REQUIRED_TABLE, REQUIRED_COLUMN = "whatsapp_events", "attempts"


def _database_engine() -> Engine:
    """O motor do banco do app (os testes trocam por um de teste: a conferência nunca abre o app.db deles)."""
    from app.core import database

    return database.engine


def database_ready(engine: Engine) -> bool:
    """O banco tem a tabela whatsapp_events com a coluna attempts (migração 0028)? Erro ao olhar conta como não."""
    try:
        inspector = inspect(engine)
        if not inspector.has_table(REQUIRED_TABLE):
            return False
        return any(column["name"] == REQUIRED_COLUMN for column in inspector.get_columns(REQUIRED_TABLE))
    except Exception as exc:  # noqa: BLE001 - banco fora do ar ao subir: fica fechado, com o motivo no log
        logger.error("whatsapp webhook-only app could not inspect the database error=%s", type(exc).__name__)
        return False


def _closed_without_secret() -> None:
    """A porta pública só abre com o segredo do app: sem ele, qualquer um inventaria mensagens de clientes."""
    if not settings.whatsapp_app_secret:
        logger.error("whatsapp webhook-only app refused reason=app_secret_missing (set WHATSAPP_APP_SECRET)")
        raise HTTPException(status_code=503, detail=CLOSED)


def _closed_until_migrated(request: Request) -> None:
    """Com o banco antes da 0028, nenhum aviso entra (a Meta tenta de novo por até 7 dias)."""
    if not getattr(request.app.state, "database_ready", False):
        logger.error("whatsapp webhook-only app refused reason=database_not_migrated")
        raise HTTPException(status_code=503, detail=NOT_MIGRATED)


@asynccontextmanager
async def lifespan(application: FastAPI):
    configure_logging()
    logging.getLogger("uvicorn.access").disabled = True
    application.state.database_ready = database_ready(_database_engine())
    if not application.state.database_ready:
        logger.error(
            "whatsapp webhook-only app started CLOSED: the database is not migrated "
            '(run "python -m alembic upgrade head" and start it again)'
        )
    if settings.whatsapp_app_secret:
        logger.info("whatsapp webhook-only app started (signature check on)")
    else:
        logger.error("whatsapp webhook-only app started CLOSED: WHATSAPP_APP_SECRET is empty")
    yield


class WebhookOnlyAPI(FastAPI):
    """Os mesmos cabeçalhos de segurança do app de sempre, por fora de tudo (veja MiraAPI em app/main.py)."""

    def build_middleware_stack(self) -> ASGIApp:
        return SecurityHeadersMiddleware(super().build_middleware_stack())


app = WebhookOnlyAPI(
    title="luvela-whatsapp-webhook", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
)
app.include_router(
    whatsapp_webhook_router, dependencies=[Depends(_closed_without_secret), Depends(_closed_until_migrated)]
)
