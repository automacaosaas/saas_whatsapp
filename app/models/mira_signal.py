from datetime import datetime

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc


class MiraSignal(Base):
    """Sinal de uso guardado dentro da empresa (proposta descartada e o motivo, fato corrigido, "útil / não
    ajudou", o que falta...). Só códigos e rótulos genéricos: nunca o texto de uma mensagem, nome ou valor.
    Guardado 12 meses; entra na exportação e sai com a conta."""

    __tablename__ = "mira_signals"
    __table_args__ = (Index("ix_mira_signals_workspace_created", "workspace_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_mira_signals_workspace_id_workspaces"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(40), nullable=False)  # action_dismissed, fact_corrected, gap...
    ref: Mapped[str | None] = mapped_column(String(80), nullable=True)  # "action:<id>", "fact:<id>", "message:<id>"
    reason: Mapped[str | None] = mapped_column(String(40), nullable=True)  # código do motivo (not_now, wrong...)
    value: Mapped[str | None] = mapped_column(String(120), nullable=True)  # rótulo genérico de até 6 palavras
    channel: Mapped[str | None] = mapped_column(String(20), nullable=True)  # chat, panel, voice, screen
    release: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # O assunto, de uma lista fechada calculada pelo código (chave do roteiro do ramo, id do trabalho, id do conector,
    # "family:<x>" ou "other"); nunca o rótulo nem texto. É o que a Rede Mira pode somar (app/services/business/rede.py).
    topic: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
