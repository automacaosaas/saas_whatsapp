from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import access_log
from app.core.config import SESSION_COOKIE_PREFIX, settings
from app.core.database import get_db
from app.core.security import (
    DEVICE_TOKEN_TTL_SECONDS,
    device_token_valid,
    hash_session_token,
    is_common_password,
    new_device_token,
)
from app.models.account import Account, AccountSession
from app.utils.datetime_utils import now_utc

ACCOUNT_GONE = "Essa conta foi apagada."
COMMON_PASSWORD = (
    "Essa senha está entre as mais usadas e é fácil de adivinhar. Escolha outra: uma frase com três palavras "
    "funciona bem."
)
PASSWORD_CHECK_BUSY = "Muitas tentativas agora. Tente de novo em alguns segundos."
PASSWORD_CHECK_RETRY_AFTER = "2"  # segundos: a fila das senhas anda ~6 cálculos por segundo


def reject_common_password(password: str) -> None:
    """Cadastro e troca de senha: 422 com a mensagem amigável quando a senha está na lista das mais usadas."""
    if is_common_password(password):
        # 422 em número: o nome da constante mudou entre as versões do Starlette (…_ENTITY virou …_CONTENT).
        raise HTTPException(status_code=422, detail=COMMON_PASSWORD)


async def account_gone_handler(_request: Request, _exc: Exception) -> JSONResponse:
    """workspace_state.AccountGone: a conta foi apagada (em outra aba, por exemplo) enquanto este pedido rodava, e
    nada dele foi gravado."""
    return JSONResponse({"detail": ACCOUNT_GONE}, status_code=status.HTTP_401_UNAUTHORIZED)


async def password_check_busy_handler(_request: Request, _exc: Exception) -> JSONResponse:
    """security.PasswordCheckBusy: a fila das senhas está cheia (uma rajada de logins, por exemplo). 429 na hora, sem
    esperar a vez, e nada do pedido foi gravado: as linhas do servidor ficam livres para o resto do app."""
    return JSONResponse(
        {"detail": PASSWORD_CHECK_BUSY},
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        headers={"Retry-After": PASSWORD_CHECK_RETRY_AFTER},
    )


# ---------- cookie de sessão ----------
# httpOnly, SameSite=Lax, Path=/ e sem Domain. Em produção também Secure, com o nome __Host-mira_session
# (settings.session_cookie); em desenvolvimento, mira_session, que funciona em http://localhost.


def session_token(request: Request) -> str | None:
    """O token só vale no cookie com o nome desta configuração: em produção, um "mira_session" sem o prefixo (que um
    subdomínio conseguiria plantar) é ignorado."""
    return request.cookies.get(settings.session_cookie) or None


def _drop_unprefixed_cookie(response: Response) -> None:
    """Em produção, tira do navegador o cookie sem prefixo de antes do __Host- (ele já não vale nada)."""
    unprefixed = settings.session_cookie_name.removeprefix(SESSION_COOKIE_PREFIX)
    if unprefixed != settings.session_cookie:
        response.delete_cookie(unprefixed, path="/", secure=True, httponly=True, samesite="lax")


def set_session_cookie(response: Response, token: str, max_age: int) -> None:
    response.set_cookie(
        settings.session_cookie,
        token,
        max_age=max_age,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
    )
    _drop_unprefixed_cookie(response)


def clear_session_cookie(response: Response) -> None:
    # O navegador só aceita apagar um cookie __Host- com os mesmos Secure e Path=/ (e sem Domain).
    response.delete_cookie(
        settings.session_cookie, path="/", secure=settings.is_production, httponly=True, samesite="lax"
    )
    _drop_unprefixed_cookie(response)


# ---------- cookie de aparelho ----------
# O navegador onde o dono já entrou (cadastro, login ou troca de senha) fica marcado por 180 dias. O cookie não abre
# sessão: só livra esse navegador do teto de falhas por e-mail (app/api/business.py), para quem chuta a senha de vários
# IPs não trancar o dono do lado de fora. Sair da conta não apaga a marca (é do aparelho); trocar a senha invalida
# todas, e este aparelho ganha uma nova. httpOnly, SameSite=Strict e, em produção, __Host- com Secure.


def set_device_cookie(response: Response, account: Account) -> None:
    response.set_cookie(
        settings.device_cookie,
        new_device_token(account.id, account.password_hash),
        max_age=DEVICE_TOKEN_TTL_SECONDS,
        httponly=True,
        secure=settings.is_production,
        samesite="strict",
        path="/",
    )


def clear_device_cookie(response: Response) -> None:
    response.delete_cookie(
        settings.device_cookie, path="/", secure=settings.is_production, httponly=True, samesite="strict"
    )


def trusted_device(request: Request, account: Account) -> bool:
    """Este navegador já entrou nesta conta, com a senha de agora (cookie de aparelho válido)?"""
    return device_token_valid(request.cookies.get(settings.device_cookie), account.id, account.password_hash)


# ---------- quem está pedindo ----------


def get_current_session(request: Request, db: Session = Depends(get_db)) -> AccountSession:
    token = session_token(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Faça login para continuar.")

    session = db.scalar(select(AccountSession).where(AccountSession.token_hash == hash_session_token(token)))
    if session is None or session.expires_at <= now_utc():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sua sessão expirou. Entre de novo.")
    # Registro de acesso (Marco Civil): a primeira vez do dia em cada IP. Grava antes da rota começar.
    access_log.note_session_seen(db, request, session)
    return session


def get_current_account(session: AccountSession = Depends(get_current_session)) -> Account:
    return session.account
