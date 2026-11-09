from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import UTCDateTime
from app.utils.datetime_utils import now_utc

# pending: chegou e ainda não foi lida; review: lida, esperando o dono conferir ("Confira");
# saved: conferida e guardada para o contador; failed: não deu para ler.
DOCUMENT_STATUSES = ("pending", "review", "saved", "failed")


def _in(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({joined})"


class Document(Base):
    """Nota fiscal ou comprovante que o dono mandou, com os campos lidos e conferidos. O arquivo fica no disco, em
    `file_path`, relativo a FILES_DIR; exportar e apagar a conta cuidam dele também."""

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(_in("status", DOCUMENT_STATUSES), name="ck_documents_status"),
        CheckConstraint("total_cents IS NULL OR total_cents >= 0", name="ck_documents_total_cents"),
        CheckConstraint("size_bytes IS NULL OR size_bytes >= 0", name="ck_documents_size_bytes"),
        UniqueConstraint("workspace_id", "access_key", name="uq_documents_workspace_access_key"),
        Index("ix_documents_workspace_issued", "workspace_id", "issued_on"),
        Index("ix_documents_workspace_created", "workspace_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", name="fk_documents_workspace_id_workspaces"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # nfe, nfse, nfce, receipt, other
    access_key: Mapped[str | None] = mapped_column(String(60), nullable=True)  # chave de acesso (NF-e: 44 dígitos)
    issuer_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    issuer_tax_id: Mapped[str | None] = mapped_column(String(20), nullable=True)  # CNPJ (também alfanumérico) ou CPF
    total_cents: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    issued_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    category: Mapped[str | None] = mapped_column(String(60), nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)  # relativo a FILES_DIR, com "/"
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", server_default="pending")
    fields: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)  # campos lidos (parcelas inclusive)
    uncertain: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)  # campos marcados "Confira"
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="upload", server_default="upload")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=now_utc, onupdate=now_utc)
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
