from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import hash_session_token
from app.models.account import Account, AccountSession
from app.utils.datetime_utils import now_utc


def get_current_account(request: Request, db: Session = Depends(get_db)) -> Account:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Faça login para continuar.")

    session = db.scalar(select(AccountSession).where(AccountSession.token_hash == hash_session_token(token)))
    if session is None or session.expires_at <= now_utc():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sua sessão expirou. Entre de novo.")
    return session.account
