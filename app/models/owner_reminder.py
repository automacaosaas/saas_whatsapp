from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

REMINDER_KINDS = ("reminder", "payable")  # lembrete do dono ou conta a pagar
REMINDER_REPEATS = ("none", "daily", "weekly", "monthly", "yearly")
REMINDER_STATUSES = ("open", "done", "cancelled")


def _in(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({joined})"


class OwnerReminder(Base):
    """Lembrete do próprio dono ("me lembre de pagar o freelancer sexta") ou conta a pagar. As datas ficam em UTC e
    são pensadas em America/Sao_Paulo. Nunca vai para clientes: é a primeira coisa que a Mira executa de verdade."""

    __tablename__ = "owner_reminders"
    __table_args__ = (
        CheckConstraint(_in("kind", REMINDER_KINDS), name="ck_owner_reminders_kind"),
        CheckConstraint(_in("repeat", REMINDER_REPEATS), name="ck_owner_reminders_repeat"),
        CheckConstraint(
            "repeat_day IS NULL OR (repeat_day >= 1 AND repeat_day <= 31)", name="ck_owner_reminders_repeat_day"
        ),
        CheckConstraint(_in("status", REMINDER_STATUSES), name="ck_owner_reminders_status"),
        CheckConstraint("amount_cents IS NULL OR amount_cents >= 0", name="ck_owner_reminders_amount_cents"),
        UniqueConstraint("source_action_id", name="uq_owner_reminders_source_action_id"),
        Index("ix_owner_reminders_workspace_status_due", "workspace_id", "status", "due_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_owner_reminders_workspace_id_workspaces"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(10), nullable=False, default="reminder", server_default="reminder")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    due_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    repeat: Mapped[str] = mapped_column(String(10), nullable=False, default="none", server_default="none")
    # Repetição mensal: o dia combinado ("todo dia 31" cai no último dia dos meses mais curtos e volta ao 31).
    repeat_day: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    amount_cents: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    payee: Mapped[str | None] = mapped_column(String(120), nullable=True)  # favorecido (conta a pagar)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="open", server_default="open")
    snoozed_until: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    source_action_id: Mapped[str | None] = mapped_column(
        ForeignKey("mira_actions.id", ondelete="SET NULL", name="fk_owner_reminders_source_action_id_mira_actions"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
