from datetime import datetime

from sqlalchemy import Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class AccessLog(Base):
    """Registro de acesso (Marco Civil, art. 15): data, hora, IP e navegador, guardados por 6 meses. A conta fica sem
    chave estrangeira de propósito: o registro sobrevive à exclusão da conta pelo prazo legal."""

    __tablename__ = "access_logs"
    __table_args__ = (
        Index("ix_access_logs_account_created", "account_id", "created_at"),
        Index("ix_access_logs_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # sem FK; nulo quando não há conta
    event: Mapped[str] = mapped_column(String(40), nullable=False)  # login, login_failed, logout, session_seen...
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)  # cabe um IPv6
    user_agent: Mapped[str | None] = mapped_column(String(200), nullable=True)  # truncado
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
