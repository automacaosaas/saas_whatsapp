from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, String, false, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class Workspace(Base):
    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint(
            "type IN ('personal', 'clinic', 'business', 'caregiver')",
            name="ck_workspaces_type",
        ),
        # No SQLite, o id de uma empresa apagada nunca volta para outro cadastro (migração 0023).
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    # Ramo da Mira (restaurante_delivery, beleza, servicos, generico), sempre confirmado pelo dono. Nulo: ainda não sei.
    segment: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # Como a Mira aprende com esta empresa (docs/MIRA_IA_EVOLUCAO.md). As chaves do dono, em Privacidade e segurança:
    # "Organizar meu Cérebro à noite" e "Ajudar a melhorar a Luvela". Nada acontece enquanto o recurso estiver desligado
    # no servidor (MIRA_SLEEP_ENABLED, MIRA_NETWORK_ENABLED).
    learning_sleep: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    learning_network: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    learning_changed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    # Pausa do aprendizado da noite: o código pausa sozinho quando o dono marca "Está errado" demais; a equipe também.
    learning_paused_until: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    # Teto diário de IA em segundo plano desta empresa, em micro-dólares. Nulo: o do plano (AI_BACKGROUND_DAILY_CAP_*);
    # 0: nada em segundo plano.
    ai_background_daily_cap_micro_usd: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # O que a lua do mês inclui para esta empresa, em micro-dólares internos (contas da equipe, piloto). Nulo: o do
    # plano (plans.PLAN_ALLOWANCE_MICRO_USD). Só a equipe muda (script ou SQL), nunca pela API; negativo vale 0.
    ai_allowance_micro_usd: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # Empresa de teste ou da equipe: fica fora da Rede Mira e das medidas gerais.
    internal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, onupdate=now_utc)

    members = relationship("WorkspaceMember", back_populates="workspace")
    contacts = relationship("Contact", back_populates="workspace")
    events = relationship("Event", back_populates="workspace")
    notification_recipients = relationship("NotificationRecipient", back_populates="workspace")
    reminder_rules = relationship("ReminderRule", back_populates="workspace")
    reminder_jobs = relationship("ReminderJob", back_populates="workspace")
    consent_logs = relationship("ConsentLog", back_populates="workspace")
    opt_out_logs = relationship("OptOutLog", back_populates="workspace")
    message_templates = relationship("MessageTemplate", back_populates="workspace")
    channel_policy_rules = relationship("ChannelPolicyRule", back_populates="workspace")
