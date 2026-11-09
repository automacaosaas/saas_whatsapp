from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

PLANS = ("free", "pro", "studio")  # em ordem: cada plano inclui tudo do anterior


class Account(Base):
    """Dono do negócio que entra no painel. Cada conta é dona de um workspace (a empresa)."""

    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("plan IN ('free', 'pro', 'studio')", name="ck_accounts_plan"),
        UniqueConstraint("workspace_id", name="uq_accounts_workspace_id"),
        UniqueConstraint("email", name="uq_accounts_email"),
        # No SQLite, o id de uma conta apagada nunca volta para outro cadastro (migração 0023).
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    plan: Mapped[str] = mapped_column(String(20), nullable=False, default="free")
    site_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Resumo de uma frase dos avisos ("vigia"), reescrito no máximo a cada poucas horas.
    watch_brief: Mapped[str | None] = mapped_column(Text, nullable=True)
    watch_brief_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    workspace = relationship("Workspace")
    sessions = relationship("AccountSession", back_populates="account", cascade="all, delete-orphan")


class AccountSession(Base):
    """Sessão de login. Guardamos só o hash do token; o token fica no cookie httpOnly."""

    __tablename__ = "account_sessions"
    __table_args__ = (UniqueConstraint("token_hash", name="uq_account_sessions_token_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)

    account = relationship("Account", back_populates="sessions")
