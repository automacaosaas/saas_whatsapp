"""O webhook multiempresa do WhatsApp (/webhooks/whatsapp), herdeiro do /webhook dos lembretes (que fica como está).

- GET: a verificação da Meta (hub.mode=subscribe e o token de verificação). Com o token vazio ou o "change-me" do
  .env.example, recusa sempre: com ele qualquer um passaria.
- POST: confere a assinatura da Meta (X-Hub-Signature-256, HMAC-SHA256 do corpo cru com o segredo do app) sempre que o
  segredo está configurado, e sempre em produção; guarda cada aviso uma vez (app/services/whatsapp/gate.py), responde
  200 na hora e processa depois, numa tarefa de fundo no mesmo banco. A empresa vem só do phone_number_id.
  Sem o segredo (só em desenvolvimento), aceita aviso sem assinatura, mas nunca de um navegador (Origin ou
  Sec-Fetch-Site: 403). Um corpo com mais de gate.MAX_EVENTS_PER_BODY eventos responde 400 e nada é guardado.

O log nunca leva texto de mensagem, token, assinatura nem telefone inteiro: só contagens e os 4 últimos dígitos.

Limites por IP (em memória, por processo, como app/api/limits.py): avisos por minuto (folgado para a Meta, que manda em
rajadas; passou, 429 antes de ler o corpo, e a Meta tenta de novo depois) e tokens de verificação errados (passou, 429
até a janela virar). Assinatura errada não tranca ninguém: atrás de um túnel todo pedido chega do mesmo IP, e quem
mandasse lixo trancaria a própria Meta; adivinhar um HMAC-SHA256 não é um risco que o limite resolveria.
"""

import hashlib
import hmac
import json
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api import limits
from app.core import rate_limit
from app.core.config import DEFAULT_WHATSAPP_VERIFY_TOKEN, settings
from app.core.database import get_db
from app.services.whatsapp import gate
from app.utils.datetime_utils import now_utc

router = APIRouter(tags=["webhook"])
logger = logging.getLogger(__name__)

PATH = "/webhooks/whatsapp"
MAX_BODY_BYTES = 3_000_000  # a Meta manda até 3 MB por aviso
BUSINESS_OBJECT = "whatsapp_business_account"
POSTS_PER_MINUTE = 600  # por IP: bem acima do que o número de teste recebe
FAILURES_PER_WINDOW = 20  # tokens de verificação errados, por IP
FAILURE_WINDOW_SECONDS = 600
TOO_MANY = "Too many requests"


def _failure_key(request: Request) -> str:
    return f"whatsapp_webhook_verify_failed:{limits.client_ip(request)}"


def _refuse_if_failing(request: Request) -> None:
    """Quem já errou demais o token de verificação recebe 429 na hora, sem o servidor conferir de novo."""
    if rate_limit.full(_failure_key(request), FAILURES_PER_WINDOW, FAILURE_WINDOW_SECONDS):
        logger.warning("whatsapp webhook refused reason=too_many_failures")
        raise HTTPException(status_code=429, detail=TOO_MANY)


def _count_failure(request: Request) -> None:
    rate_limit.hit(_failure_key(request), FAILURES_PER_WINDOW, FAILURE_WINDOW_SECONDS)


def _verify_token_usable(token: str) -> bool:
    return token.strip().lower() not in ("", DEFAULT_WHATSAPP_VERIFY_TOKEN)


def signature_for(raw_body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


@router.get(PATH)
def verify_webhook(
    request: Request,
    hub_mode: str | None = Query(default=None, alias="hub.mode", max_length=40),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token", max_length=500),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge", max_length=500),
) -> PlainTextResponse:
    if not hub_mode or hub_verify_token is None or hub_challenge is None:
        raise HTTPException(status_code=400, detail="Missing verification parameters")
    _refuse_if_failing(request)
    configured = settings.whatsapp_verify_token
    if not _verify_token_usable(configured):
        logger.warning("whatsapp webhook verification refused reason=verify_token_not_configured")
        raise HTTPException(status_code=403, detail="Verification refused")
    if hub_mode == "subscribe" and hmac.compare_digest(hub_verify_token.encode("utf-8"), configured.encode("utf-8")):
        logger.info("whatsapp webhook verified")
        return PlainTextResponse(hub_challenge)
    _count_failure(request)
    logger.warning("whatsapp webhook verification refused reason=wrong_token_or_mode")
    raise HTTPException(status_code=403, detail="Verification refused")


async def _read_body(request: Request) -> bytes:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="Payload too large")
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_BODY_BYTES:
            raise HTTPException(status_code=413, detail="Payload too large")
        chunks.append(chunk)
    return b"".join(chunks)


def _from_a_browser(request: Request) -> bool:
    """Um navegador sempre manda Origin ou Sec-Fetch-Site num POST; a Meta, o curl e os testes não mandam nenhum."""
    return bool(request.headers.get("origin") or request.headers.get("sec-fetch-site"))


def _check_signature(request: Request, raw_body: bytes) -> None:
    header = request.headers.get("X-Hub-Signature-256")
    if not settings.whatsapp_signature_enforced:
        # Só em desenvolvimento, sem o segredo: qualquer um que alcance o endereço inventa mensagens de clientes.
        # Uma página aberta no navegador do Luiz (um site qualquer) também alcançaria o localhost: essa fica de fora.
        if _from_a_browser(request):
            logger.warning("whatsapp webhook refused reason=browser_request_without_signature")
            raise HTTPException(status_code=403, detail="Missing webhook signature")
        logger.warning("whatsapp webhook accepted without signature check (set WHATSAPP_APP_SECRET)")
        return
    secret = settings.whatsapp_app_secret
    if not secret:  # produção sem o segredo: nada entra até configurar
        logger.error("whatsapp webhook refused reason=app_secret_missing")
        raise HTTPException(status_code=503, detail="Webhook signature is not configured")
    if not header:
        logger.warning("whatsapp webhook refused reason=missing_signature")
        raise HTTPException(status_code=403, detail="Missing webhook signature")
    if not hmac.compare_digest(signature_for(raw_body, secret).encode("utf-8"), header.strip().encode("utf-8")):
        logger.warning("whatsapp webhook refused reason=invalid_signature")
        raise HTTPException(status_code=403, detail="Invalid webhook signature")


def _store(db: Session, payload: dict) -> gate.GateResult:
    try:
        result = gate.store_payload(db, payload, now=now_utc())
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result


@router.post(PATH)
async def receive_webhook(
    request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)
) -> dict[str, object]:
    if not rate_limit.hit(f"whatsapp_webhook:{limits.client_ip(request)}", POSTS_PER_MINUTE, 60):
        logger.warning("whatsapp webhook refused reason=rate_limited")
        raise HTTPException(status_code=429, detail=TOO_MANY)  # a Meta tenta de novo mais tarde
    raw_body = await _read_body(request)
    _check_signature(request, raw_body)
    try:
        payload = json.loads(raw_body)
    except (UnicodeDecodeError, ValueError, RecursionError):  # RecursionError: JSON aninhado demais
        raise HTTPException(status_code=400, detail="Invalid JSON") from None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid JSON")
    if payload.get("object") != BUSINESS_OBJECT:
        logger.info("whatsapp webhook ignored reason=other_object")
        return {"status": "ignored"}

    try:
        result = await run_in_threadpool(_store, db, payload)
    except gate.TooManyEvents:
        logger.warning("whatsapp webhook refused reason=too_many_events limit=%s", gate.MAX_EVENTS_PER_BODY)
        raise HTTPException(status_code=400, detail="Too many events") from None
    # Também sem nada novo: a tarefa de fundo recolhe os pendentes esquecidos (a de um pedido anterior que caiu).
    background_tasks.add_task(gate.process_events, db.get_bind(), list(result.stored_ids))
    logger.info(
        "whatsapp webhook received stored=%s duplicates=%s ignored=%s",
        len(result.stored_ids),
        result.duplicates,
        result.ignored,
    )
    return {
        "status": "received",
        "stored": len(result.stored_ids),
        "duplicates": result.duplicates,
        "ignored": result.ignored,
    }
