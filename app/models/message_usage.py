"""As contagens de mensagens de cada empresa por dia de São Paulo e canal (migração 0027): só números, nunca texto nem
telefone. Quem soma é app/services/whatsapp/meter.py; daqui sai o uso do mês e o "clientes atendidos no mês" junto com
customer_messages. Sai com a conta e vai no arquivo de dados do dono."""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

USAGE_CHANNELS = ("whatsapp",)
# Os contadores, na ordem da migração.
USAGE_COUNTERS = (
    "received_count",
    "sent_count",
    "simulated_count",
    "template_count",
    "delivered_count",
    "read_count",
    "failed_count",
    "billable_count",
    "free_count",
)


def _counter() -> Mapped[int]:
    return mapped_column(Integer, nullable=False, default=0, server_default="0")


class MessageUsageDaily(Base):
    """Uma linha por empresa, dia (São Paulo) e canal."""

    __tablename__ = "message_usage_daily"
    __table_args__ = (
        UniqueConstraint("workspace_id", "day", "channel", name="uq_message_usage_daily_workspace_day_channel"),
        CheckConstraint("channel IN ('whatsapp')", name="ck_message_usage_daily_channel"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_message_usage_daily_workspace_id_workspaces"), nullable=False
    )
    day: Mapped[date] = mapped_column(Date, nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    received_count: Mapped[int] = _counter()
    sent_count: Mapped[int] = _counter()
    simulated_count: Mapped[int] = _counter()
    template_count: Mapped[int] = _counter()
    delivered_count: Mapped[int] = _counter()
    read_count: Mapped[int] = _counter()
    failed_count: Mapped[int] = _counter()
    billable_count: Mapped[int] = _counter()
    free_count: Mapped[int] = _counter()
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)
