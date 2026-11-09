"""Mira, Fase 1: cérebro v2 (fatos com origem, prova e validade; foto; lacunas), ações tipadas, lembretes do dono,
uso de IA e franquias, sinais, documentos, registros de acesso, ramo da empresa e mensagens por voz.

Uma migração só para a Fase 1 inteira (docs/MIRA_BRAIN_PLAN.md, 8.1 F1.0). As linhas antigas do cérebro viram fatos
confirmados, com a data de confirmação igual à de criação e a visibilidade da camada (Clientes e Rotinas internas,
as outras públicas, como a lista PUBLIC_LAYERS de hoje).

O downgrade apaga o que o esquema antigo não sabe guardar: o histórico de fatos (substituídos ou recusados), os
fatos ainda propostos (não confirmados pelo dono), as tabelas novas, o ramo e a marca de voz das mensagens.
"""

from alembic import op
import sqlalchemy as sa


revision = "0024_mira_brain_v2"
down_revision = "0023_ids_never_reused"
branch_labels = None
depends_on = None

# Iguais às de app/models/business_brain.py: só os fatos vigentes contam para os índices únicos.
CURRENT_FACT_WHERE = "status IN ('proposed', 'confirmed')"
CURRENT_KEY_WHERE = "key IS NOT NULL AND status = 'confirmed'"

BRAIN_FACT_CHECKS = (
    ("ck_brain_facts_status", "status IN ('proposed', 'confirmed', 'superseded', 'rejected')"),
    ("ck_brain_facts_visibility", "visibility IN ('public', 'internal')"),
    ("ck_brain_facts_private_layers", "layer NOT IN ('customers', 'routines') OR visibility = 'internal'"),
    ("ck_brain_facts_closed", "status NOT IN ('superseded', 'rejected') OR valid_to IS NOT NULL"),
    ("ck_brain_facts_confirmed_at", "status <> 'confirmed' OR confirmed_at IS NOT NULL"),
    ("ck_brain_facts_superseded_by", "superseded_by_id IS NULL OR status = 'superseded'"),
)
BRAIN_FACT_COLUMNS = (
    "key",
    "source_ref",
    "evidence",
    "status",
    "visibility",
    "confirmed_at",
    "valid_to",
    "superseded_by_id",
)


def _timestamp(name: str, nullable: bool = False) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def _workspace_fk(table: str, nullable: bool = False) -> sa.Column:
    return sa.Column(
        "workspace_id",
        sa.Integer(),
        sa.ForeignKey("workspaces.id", name=f"fk_{table}_workspace_id_workspaces"),
        nullable=nullable,
    )


def _upgrade_brain_facts() -> None:
    # 1) Colunas novas (no SQLite, um ALTER TABLE ADD COLUMN cada; as linhas antigas ficam "confirmed").
    op.add_column("brain_facts", sa.Column("key", sa.String(length=80), nullable=True))
    op.add_column("brain_facts", sa.Column("source_ref", sa.String(length=500), nullable=True))
    op.add_column("brain_facts", sa.Column("evidence", sa.String(length=300), nullable=True))
    op.add_column(
        "brain_facts", sa.Column("status", sa.String(length=20), nullable=False, server_default="confirmed")
    )
    op.add_column(
        "brain_facts", sa.Column("visibility", sa.String(length=10), nullable=False, server_default="public")
    )
    op.add_column("brain_facts", _timestamp("confirmed_at", nullable=True))
    op.add_column("brain_facts", _timestamp("valid_to", nullable=True))
    op.add_column("brain_facts", sa.Column("superseded_by_id", sa.Integer(), nullable=True))

    # 2) Dados antigos: confirmados desde que entraram; Clientes e Rotinas nunca vão para clientes.
    op.execute("UPDATE brain_facts SET confirmed_at = created_at")
    op.execute("UPDATE brain_facts SET visibility = 'internal' WHERE layer IN ('customers', 'routines')")

    # 3) Regras (no SQLite a tabela é recriada uma vez): o texto único passa a valer só para fatos vigentes.
    with op.batch_alter_table("brain_facts") as batch_op:
        batch_op.drop_constraint("uq_brain_facts_workspace_layer_text", type_="unique")
        batch_op.create_foreign_key(
            "fk_brain_facts_superseded_by_id_brain_facts",
            "brain_facts",
            ["superseded_by_id"],
            ["id"],
            ondelete="CASCADE",
        )
        for name, condition in BRAIN_FACT_CHECKS:
            batch_op.create_check_constraint(name, condition)

    op.create_index(
        "uq_brain_facts_workspace_layer_text_current",
        "brain_facts",
        ["workspace_id", "layer", "text"],
        unique=True,
        sqlite_where=sa.text(CURRENT_FACT_WHERE),
        postgresql_where=sa.text(CURRENT_FACT_WHERE),
    )
    op.create_index(
        "uq_brain_facts_workspace_key_current",
        "brain_facts",
        ["workspace_id", "key"],
        unique=True,
        sqlite_where=sa.text(CURRENT_KEY_WHERE),
        postgresql_where=sa.text(CURRENT_KEY_WHERE),
    )
    op.create_index("ix_brain_facts_superseded_by_id", "brain_facts", ["superseded_by_id"])


def _downgrade_brain_facts() -> None:
    # O esquema antigo só tem fatos que valem: o histórico e o que ainda espera o ok do dono saem.
    # Fatos confirmados não repetem texto na camada (índice parcial), então o UNIQUE antigo volta sem conflito.
    op.execute("DELETE FROM brain_facts WHERE status <> 'confirmed'")
    op.drop_index("ix_brain_facts_superseded_by_id", table_name="brain_facts")
    op.drop_index("uq_brain_facts_workspace_key_current", table_name="brain_facts")
    op.drop_index("uq_brain_facts_workspace_layer_text_current", table_name="brain_facts")
    with op.batch_alter_table("brain_facts") as batch_op:
        for name, _condition in reversed(BRAIN_FACT_CHECKS):
            batch_op.drop_constraint(name, type_="check")
        batch_op.drop_constraint("fk_brain_facts_superseded_by_id_brain_facts", type_="foreignkey")
        for column in reversed(BRAIN_FACT_COLUMNS):
            batch_op.drop_column(column)
        batch_op.create_unique_constraint("uq_brain_facts_workspace_layer_text", ["workspace_id", "layer", "text"])


def upgrade() -> None:
    _upgrade_brain_facts()

    # Mensagem do dono digitada ou por voz (o áudio nunca é guardado; só a marca).
    with op.batch_alter_table("agent_messages") as batch_op:
        batch_op.add_column(sa.Column("via", sa.String(length=10), nullable=False, server_default="text"))
        batch_op.create_check_constraint("ck_agent_messages_via", "via IN ('text', 'voice')")

    # Ramo da empresa; nulo enquanto o dono não confirmou. Coluna simples: workspaces não é recriada.
    op.add_column("workspaces", sa.Column("segment", sa.String(length=30), nullable=True))

    op.create_table(
        "brain_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        _workspace_fk("brain_snapshots"),
        sa.Column("audience", sa.String(length=10), nullable=False),
        sa.Column("hash", sa.String(length=64), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        _timestamp("created_at"),
        sa.CheckConstraint("audience IN ('owner', 'public')", name="ck_brain_snapshots_audience"),
        sa.UniqueConstraint("workspace_id", "audience", "hash", name="uq_brain_snapshots_workspace_audience_hash"),
    )

    with op.batch_alter_table("agent_threads") as batch_op:
        batch_op.add_column(sa.Column("snapshot_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_agent_threads_snapshot_id_brain_snapshots",
            "brain_snapshots",
            ["snapshot_id"],
            ["id"],
            ondelete="SET NULL",
        )
    op.create_index("ix_agent_threads_snapshot_id", "agent_threads", ["snapshot_id"])

    op.create_table(
        "brain_gaps",
        sa.Column("id", sa.Integer(), primary_key=True),
        _workspace_fk("brain_gaps"),
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("question", sa.String(length=300), nullable=False),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("occurrences", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="open"),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        sa.CheckConstraint("status IN ('open', 'answered', 'dismissed')", name="ck_brain_gaps_status"),
        sa.CheckConstraint("occurrences >= 1", name="ck_brain_gaps_occurrences"),
        sa.UniqueConstraint("workspace_id", "key", name="uq_brain_gaps_workspace_key"),
    )

    op.create_table(
        "mira_actions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        _workspace_fk("mira_actions"),
        sa.Column(
            "thread_id",
            sa.String(length=36),
            sa.ForeignKey("agent_threads.id", name="fk_mira_actions_thread_id_agent_threads", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "message_id",
            sa.String(length=36),
            sa.ForeignKey("agent_messages.id", name="fk_mira_actions_message_id_agent_messages", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("type", sa.String(length=40), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("level", sa.String(length=2), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("idempotency_key", sa.String(length=64), nullable=False),
        sa.Column("receipt", sa.String(length=300), nullable=True),
        sa.Column("result", sa.JSON(), nullable=True),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        _timestamp("decided_at", nullable=True),
        _timestamp("executed_at", nullable=True),
        _timestamp("undone_at", nullable=True),
        sa.CheckConstraint("level IN ('N0', 'N1', 'N2', 'N3')", name="ck_mira_actions_level"),
        sa.CheckConstraint(
            "status IN ('pending', 'executing', 'executed', 'failed', 'dismissed', 'undone')",
            name="ck_mira_actions_status",
        ),
        sa.UniqueConstraint("workspace_id", "idempotency_key", name="uq_mira_actions_workspace_idempotency_key"),
    )
    op.create_index("ix_mira_actions_workspace_created", "mira_actions", ["workspace_id", "created_at"])
    op.create_index("ix_mira_actions_thread_id", "mira_actions", ["thread_id"])
    op.create_index("ix_mira_actions_message_id", "mira_actions", ["message_id"])

    op.create_table(
        "owner_reminders",
        sa.Column("id", sa.String(length=36), primary_key=True),
        _workspace_fk("owner_reminders"),
        sa.Column("kind", sa.String(length=10), nullable=False, server_default="reminder"),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        _timestamp("due_at"),
        sa.Column("repeat", sa.String(length=10), nullable=False, server_default="none"),
        sa.Column("repeat_day", sa.SmallInteger(), nullable=True),
        sa.Column("amount_cents", sa.BigInteger(), nullable=True),
        sa.Column("payee", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=10), nullable=False, server_default="open"),
        _timestamp("snoozed_until", nullable=True),
        sa.Column(
            "source_action_id",
            sa.String(length=36),
            sa.ForeignKey(
                "mira_actions.id", name="fk_owner_reminders_source_action_id_mira_actions", ondelete="SET NULL"
            ),
            nullable=True,
        ),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        _timestamp("completed_at", nullable=True),
        sa.CheckConstraint("kind IN ('reminder', 'payable')", name="ck_owner_reminders_kind"),
        sa.CheckConstraint(
            "repeat IN ('none', 'daily', 'weekly', 'monthly', 'yearly')", name="ck_owner_reminders_repeat"
        ),
        sa.CheckConstraint(
            "repeat_day IS NULL OR (repeat_day >= 1 AND repeat_day <= 31)", name="ck_owner_reminders_repeat_day"
        ),
        sa.CheckConstraint("status IN ('open', 'done', 'cancelled')", name="ck_owner_reminders_status"),
        sa.CheckConstraint("amount_cents IS NULL OR amount_cents >= 0", name="ck_owner_reminders_amount_cents"),
        sa.UniqueConstraint("source_action_id", name="uq_owner_reminders_source_action_id"),
    )
    op.create_index(
        "ix_owner_reminders_workspace_status_due", "owner_reminders", ["workspace_id", "status", "due_at"]
    )

    # Uso de IA: sem nenhuma coluna de conteúdo (nem pedido, nem resposta).
    op.create_table(
        "ai_usage",
        sa.Column("id", sa.Integer(), primary_key=True),
        _workspace_fk("ai_usage", nullable=True),
        sa.Column("task", sa.String(length=40), nullable=False),
        sa.Column("tier", sa.String(length=20), nullable=False),
        sa.Column("effort", sa.String(length=10), nullable=True),
        sa.Column("model_requested", sa.String(length=60), nullable=False),
        sa.Column("model_served", sa.String(length=60), nullable=True),
        sa.Column("request_id", sa.String(length=100), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cache_read_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cache_write_5m_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cache_write_1h_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("web_search_requests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("web_fetch_requests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("batch", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("cost_micro_usd", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("prompt_version", sa.String(length=40), nullable=True),
        sa.Column("playbook_version", sa.String(length=40), nullable=True),
        sa.Column("release", sa.String(length=40), nullable=True),
        sa.Column("stop_reason", sa.String(length=30), nullable=True),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        _timestamp("created_at"),
        sa.CheckConstraint("cost_micro_usd >= 0", name="ck_ai_usage_cost_micro_usd"),
    )
    op.create_index("ix_ai_usage_workspace_created", "ai_usage", ["workspace_id", "created_at"])
    op.create_index("ix_ai_usage_created_at", "ai_usage", ["created_at"])

    op.create_table(
        "usage_counters",
        sa.Column("id", sa.Integer(), primary_key=True),
        _workspace_fk("usage_counters"),
        sa.Column("period", sa.String(length=7), nullable=False),
        sa.Column("metric", sa.String(length=40), nullable=False),
        sa.Column("used", sa.Integer(), nullable=False, server_default="0"),
        _timestamp("updated_at"),
        sa.CheckConstraint("used >= 0", name="ck_usage_counters_used"),
        sa.CheckConstraint("period LIKE '____-__'", name="ck_usage_counters_period"),
        sa.UniqueConstraint("workspace_id", "period", "metric", name="uq_usage_counters_workspace_period_metric"),
    )

    op.create_table(
        "mira_signals",
        sa.Column("id", sa.Integer(), primary_key=True),
        _workspace_fk("mira_signals"),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("ref", sa.String(length=80), nullable=True),
        sa.Column("reason", sa.String(length=40), nullable=True),
        sa.Column("value", sa.String(length=120), nullable=True),
        sa.Column("channel", sa.String(length=20), nullable=True),
        sa.Column("release", sa.String(length=40), nullable=True),
        _timestamp("created_at"),
    )
    op.create_index("ix_mira_signals_workspace_created", "mira_signals", ["workspace_id", "created_at"])

    op.create_table(
        "documents",
        sa.Column("id", sa.String(length=36), primary_key=True),
        _workspace_fk("documents"),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("access_key", sa.String(length=60), nullable=True),
        sa.Column("issuer_name", sa.String(length=200), nullable=True),
        sa.Column("issuer_tax_id", sa.String(length=20), nullable=True),
        sa.Column("total_cents", sa.BigInteger(), nullable=True),
        sa.Column("issued_on", sa.Date(), nullable=True),
        sa.Column("category", sa.String(length=60), nullable=True),
        sa.Column("file_path", sa.String(length=500), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=True),
        sa.Column("content_type", sa.String(length=100), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("fields", sa.JSON(), nullable=True),
        sa.Column("uncertain", sa.JSON(), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False, server_default="upload"),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        _timestamp("confirmed_at", nullable=True),
        sa.CheckConstraint("status IN ('pending', 'review', 'saved', 'failed')", name="ck_documents_status"),
        sa.CheckConstraint("total_cents IS NULL OR total_cents >= 0", name="ck_documents_total_cents"),
        sa.CheckConstraint("size_bytes IS NULL OR size_bytes >= 0", name="ck_documents_size_bytes"),
        sa.UniqueConstraint("workspace_id", "access_key", name="uq_documents_workspace_access_key"),
    )
    op.create_index("ix_documents_workspace_issued", "documents", ["workspace_id", "issued_on"])
    op.create_index("ix_documents_workspace_created", "documents", ["workspace_id", "created_at"])

    # Registros de acesso: a conta sem chave estrangeira, para o registro sobreviver à exclusão (Marco Civil, art. 15).
    op.create_table(
        "access_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), nullable=True),
        sa.Column("event", sa.String(length=40), nullable=False),
        sa.Column("ip", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(length=200), nullable=True),
        _timestamp("created_at"),
    )
    op.create_index("ix_access_logs_account_created", "access_logs", ["account_id", "created_at"])
    op.create_index("ix_access_logs_created_at", "access_logs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_access_logs_created_at", table_name="access_logs")
    op.drop_index("ix_access_logs_account_created", table_name="access_logs")
    op.drop_table("access_logs")
    op.drop_index("ix_documents_workspace_created", table_name="documents")
    op.drop_index("ix_documents_workspace_issued", table_name="documents")
    op.drop_table("documents")
    op.drop_index("ix_mira_signals_workspace_created", table_name="mira_signals")
    op.drop_table("mira_signals")
    op.drop_table("usage_counters")
    op.drop_index("ix_ai_usage_created_at", table_name="ai_usage")
    op.drop_index("ix_ai_usage_workspace_created", table_name="ai_usage")
    op.drop_table("ai_usage")
    op.drop_index("ix_owner_reminders_workspace_status_due", table_name="owner_reminders")
    op.drop_table("owner_reminders")
    op.drop_index("ix_mira_actions_message_id", table_name="mira_actions")
    op.drop_index("ix_mira_actions_thread_id", table_name="mira_actions")
    op.drop_index("ix_mira_actions_workspace_created", table_name="mira_actions")
    op.drop_table("mira_actions")
    op.drop_table("brain_gaps")

    op.drop_index("ix_agent_threads_snapshot_id", table_name="agent_threads")
    with op.batch_alter_table("agent_threads") as batch_op:
        batch_op.drop_constraint("fk_agent_threads_snapshot_id_brain_snapshots", type_="foreignkey")
        batch_op.drop_column("snapshot_id")
    op.drop_table("brain_snapshots")

    # No SQLite, workspaces é recriada para tirar a coluna: o AUTOINCREMENT da 0023 continua.
    with op.batch_alter_table("workspaces", table_kwargs={"sqlite_autoincrement": True}) as batch_op:
        batch_op.drop_column("segment")

    with op.batch_alter_table("agent_messages") as batch_op:
        batch_op.drop_constraint("ck_agent_messages_via", type_="check")
        batch_op.drop_column("via")

    _downgrade_brain_facts()
