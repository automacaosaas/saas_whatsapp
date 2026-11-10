"""Mira, a IA que evolui (docs/MIRA_IA_EVOLUCAO.md): a fundação inteira numa migração só.

- Lotes da Batch API: `ai_batches` (sem empresa) e `ai_batch_items` (só metadados por empresa, nunca o texto do pedido
  nem da resposta).
- Custo de verdade: `ai_usage` ganha a origem da chamada (pedido, segundo plano, avaliação) e a parte do conselheiro
  ("advisor"), com o detalhe por rodada em `iterations`; `ai_spend_counters` soma o gasto do mês da conta inteira da
  Anthropic e não some quando uma empresa apaga a conta.
- O "Sono da Mira": `learning_runs`; `mira_actions` ganha a origem (conversa, sono, nota fiscal, revisão) e a rodada;
  `brain_facts` ganha `verified_at` ("Ainda vale").
- As escolhas de cada empresa em `workspaces`: organizar à noite, ajudar a melhorar a Mira, pausa, teto diário de IA em
  segundo plano e a marca de empresa interna (teste ou equipe).
- A Rede Mira: `mira_signals.topic` (lista fechada, nunca texto), `rede_mira_aggregates` (no mínimo 5 empresas por linha,
  o banco recusa menos) e `playbook_proposals`.

No SQLite, `ai_usage` e `mira_actions` são recriadas uma vez cada (modo batch), porque ganham regras novas (CHECK e
chave estrangeira). As colunas simples de `workspaces`, `brain_facts` e `mira_signals` entram e saem com ALTER TABLE
direto (SQLite 3.35+), sem recriar essas tabelas: `workspaces` mantém o AUTOINCREMENT da 0023 e `brain_facts` os índices
parciais da 0024.

As ações que já existiam ficam com origem "chat", menos as nascidas de uma nota fiscal (o conteúdo tem `documentId`),
que viram "document".

O downgrade apaga o que o esquema 0024 não sabe guardar: as tabelas novas (lotes, rodadas, contagens, sugestões, gasto do
mês) e as colunas novas (origem e rodada das ações, parte do conselheiro no uso de IA, verified_at, topic e as escolhas
de aprendizado da empresa).
"""

from alembic import op
import sqlalchemy as sa


revision = "0025_mira_ai_evolution"
down_revision = "0024_mira_brain_v2"
branch_labels = None
depends_on = None

# As mesmas listas dos modelos (app/models/ai_batch.py, learning.py, rede.py, ai_usage.py, mira_action.py).
BATCH_KINDS = "('sleep', 'weekly_review', 'site_reread', 'doc_recheck', 'rede_review')"
BATCH_STATUSES = "('creating', 'create_failed', 'submitted', 'canceling', 'ended', 'applied', 'deleted', 'stuck')"
BATCH_ITEM_STATUSES = (
    "('pending', 'submitted', 'applied', 'stale', 'discarded', 'refused', 'errored', 'expired', 'canceled', 'failed')"
)
RUN_KINDS = "('sleep', 'weekly_summary')"
RUN_STATUSES = "('skipped', 'prepared', 'submitted', 'applied', 'failed', 'expired', 'canceled')"
PROPOSAL_KINDS = "('new_place', 'better_question', 'reorder_first_steps', 'routine_idea', 'demote_place')"
PROPOSAL_STATUSES = "('new', 'reviewing', 'accepted', 'rejected', 'shipped')"

AI_USAGE_CHECKS = (
    ("ck_ai_usage_origin", "origin IN ('request', 'background', 'eval')"),
    ("ck_ai_usage_advisor_calls", "advisor_calls >= 0"),
    (
        "ck_ai_usage_advisor_cost_micro_usd",
        "advisor_cost_micro_usd >= 0 AND advisor_cost_micro_usd <= cost_micro_usd",
    ),
)
AI_USAGE_COUNTERS = (
    "advisor_calls",
    "advisor_input_tokens",
    "advisor_output_tokens",
    "advisor_cache_read_tokens",
    "advisor_cache_write_tokens",
)
AI_USAGE_COLUMNS = ("origin", "advisor_model", *AI_USAGE_COUNTERS, "advisor_cost_micro_usd", "iterations")
WORKSPACE_COLUMNS = (
    "learning_sleep",
    "learning_network",
    "learning_changed_at",
    "learning_paused_until",
    "ai_background_daily_cap_micro_usd",
    "internal",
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


def _money(name: str) -> sa.Column:
    return sa.Column(name, sa.BigInteger(), nullable=False, server_default="0")


def _create_batch_tables() -> None:
    op.create_table(
        "ai_batches",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("anthropic_batch_id", sa.String(length=100), nullable=True),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="creating"),
        sa.Column("api_key_slot", sa.String(length=12), nullable=False, server_default="main"),
        sa.Column("request_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("betas", sa.String(length=200), nullable=True),
        _money("reserved_micro_usd"),
        _money("cost_micro_usd"),
        sa.Column("error", sa.String(length=200), nullable=True),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        _timestamp("submitted_at", nullable=True),
        _timestamp("expires_at", nullable=True),
        _timestamp("ended_at", nullable=True),
        _timestamp("applied_at", nullable=True),
        _timestamp("deleted_at", nullable=True),
        sa.CheckConstraint(f"kind IN {BATCH_KINDS}", name="ck_ai_batches_kind"),
        sa.CheckConstraint(f"status IN {BATCH_STATUSES}", name="ck_ai_batches_status"),
        sa.CheckConstraint("api_key_slot IN ('main', 'background')", name="ck_ai_batches_api_key_slot"),
        sa.CheckConstraint("request_count >= 0", name="ck_ai_batches_request_count"),
        sa.CheckConstraint("reserved_micro_usd >= 0", name="ck_ai_batches_reserved_micro_usd"),
        sa.CheckConstraint("cost_micro_usd >= 0", name="ck_ai_batches_cost_micro_usd"),
        sa.UniqueConstraint("anthropic_batch_id", name="uq_ai_batches_anthropic_batch_id"),
    )
    op.create_index("ix_ai_batches_status", "ai_batches", ["status"])
    op.create_index("ix_ai_batches_created_at", "ai_batches", ["created_at"])

    op.create_table(
        "ai_batch_items",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "batch_id",
            sa.String(length=36),
            sa.ForeignKey("ai_batches.id", name="fk_ai_batch_items_batch_id_ai_batches", ondelete="SET NULL"),
            nullable=True,
        ),
        _workspace_fk("ai_batch_items", nullable=True),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("task", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=60), nullable=False),
        sa.Column("effort", sa.String(length=10), nullable=True),
        sa.Column("subject_ref", sa.String(length=80), nullable=True),
        sa.Column("dedupe_key", sa.String(length=120), nullable=False),
        sa.Column("attempt", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("stop_reason", sa.String(length=30), nullable=True),
        sa.Column("error_type", sa.String(length=40), nullable=True),
        sa.Column("request_sha", sa.String(length=64), nullable=True),
        sa.Column("input_version", sa.String(length=64), nullable=True),
        sa.Column("prompt_version", sa.String(length=40), nullable=True),
        sa.Column("playbook_version", sa.String(length=40), nullable=True),
        _money("reserved_micro_usd"),
        _money("cost_micro_usd"),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        _timestamp("submitted_at", nullable=True),
        _timestamp("finished_at", nullable=True),
        sa.CheckConstraint(f"kind IN {BATCH_KINDS}", name="ck_ai_batch_items_kind"),
        sa.CheckConstraint(f"status IN {BATCH_ITEM_STATUSES}", name="ck_ai_batch_items_status"),
        sa.CheckConstraint("workspace_id IS NOT NULL OR kind IN ('rede_review')", name="ck_ai_batch_items_workspace"),
        sa.CheckConstraint("attempt >= 0", name="ck_ai_batch_items_attempt"),
        sa.CheckConstraint("reserved_micro_usd >= 0", name="ck_ai_batch_items_reserved_micro_usd"),
        sa.CheckConstraint("cost_micro_usd >= 0", name="ck_ai_batch_items_cost_micro_usd"),
        sa.UniqueConstraint("dedupe_key", name="uq_ai_batch_items_dedupe_key"),
    )
    op.create_index("ix_ai_batch_items_status_kind", "ai_batch_items", ["status", "kind"])
    op.create_index("ix_ai_batch_items_workspace_created", "ai_batch_items", ["workspace_id", "created_at"])
    op.create_index("ix_ai_batch_items_batch_id", "ai_batch_items", ["batch_id"])

    op.create_table(
        "ai_spend_counters",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("period", sa.String(length=7), nullable=False),
        sa.Column("scope", sa.String(length=20), nullable=False),
        _money("micro_usd"),
        _timestamp("updated_at"),
        sa.CheckConstraint("micro_usd >= 0", name="ck_ai_spend_counters_micro_usd"),
        sa.CheckConstraint("period LIKE '____-__'", name="ck_ai_spend_counters_period"),
        sa.CheckConstraint("scope IN ('all', 'background', 'eval')", name="ck_ai_spend_counters_scope"),
        sa.UniqueConstraint("period", "scope", name="uq_ai_spend_counters_period_scope"),
    )


def _create_learning_tables() -> None:
    op.create_table(
        "learning_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        _workspace_fk("learning_runs"),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("run_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="prepared"),
        sa.Column("skip_reason", sa.String(length=30), nullable=True),
        _timestamp("as_of"),
        sa.Column(
            "batch_item_id",
            sa.String(length=36),
            sa.ForeignKey(
                "ai_batch_items.id", name="fk_learning_runs_batch_item_id_ai_batch_items", ondelete="SET NULL"
            ),
            nullable=True,
        ),
        sa.Column(
            "thread_id",
            sa.String(length=36),
            sa.ForeignKey("agent_threads.id", name="fk_learning_runs_thread_id_agent_threads", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("input_refs", sa.JSON(), nullable=True),
        sa.Column("counts", sa.JSON(), nullable=True),
        sa.Column("proposals", sa.Integer(), nullable=False, server_default="0"),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        _timestamp("applied_at", nullable=True),
        sa.CheckConstraint(f"kind IN {RUN_KINDS}", name="ck_learning_runs_kind"),
        sa.CheckConstraint(f"status IN {RUN_STATUSES}", name="ck_learning_runs_status"),
        sa.CheckConstraint("proposals >= 0", name="ck_learning_runs_proposals"),
        sa.UniqueConstraint("workspace_id", "kind", "run_date", name="uq_learning_runs_workspace_kind_run_date"),
    )
    op.create_index("ix_learning_runs_status_created", "learning_runs", ["status", "created_at"])
    op.create_index("ix_learning_runs_batch_item_id", "learning_runs", ["batch_item_id"])


def _create_rede_tables() -> None:
    op.create_table(
        "rede_mira_aggregates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("period", sa.String(length=8), nullable=False),
        sa.Column("window_weeks", sa.SmallInteger(), nullable=False),
        sa.Column("segment", sa.String(length=30), nullable=False),
        sa.Column("metric", sa.String(length=40), nullable=False),
        sa.Column("dimension", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("release", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("n_workspaces", sa.Integer(), nullable=False),
        sa.Column("denominator", sa.Integer(), nullable=True),
        sa.Column("value", sa.Numeric(precision=12, scale=4), nullable=True),
        _timestamp("computed_at"),
        sa.CheckConstraint("n_workspaces >= 5", name="ck_rede_mira_aggregates_n_workspaces"),
        sa.CheckConstraint("denominator IS NULL OR denominator >= 5", name="ck_rede_mira_aggregates_denominator"),
        sa.CheckConstraint("window_weeks IN (4, 12)", name="ck_rede_mira_aggregates_window_weeks"),
        sa.CheckConstraint("period LIKE '____-W__'", name="ck_rede_mira_aggregates_period"),
        sa.UniqueConstraint(
            "period", "window_weeks", "segment", "metric", "dimension", "release", name="uq_rede_mira_aggregates_cell"
        ),
    )

    op.create_table(
        "playbook_proposals",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("period", sa.String(length=8), nullable=False),
        sa.Column("segment", sa.String(length=30), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("dedupe_key", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="new"),
        sa.Column("model", sa.String(length=60), nullable=True),
        sa.Column("prompt_version", sa.String(length=40), nullable=True),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("decided_by", sa.String(length=60), nullable=True),
        sa.Column("shipped_version", sa.String(length=20), nullable=True),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        _timestamp("decided_at", nullable=True),
        sa.CheckConstraint(f"kind IN {PROPOSAL_KINDS}", name="ck_playbook_proposals_kind"),
        sa.CheckConstraint(f"status IN {PROPOSAL_STATUSES}", name="ck_playbook_proposals_status"),
    )
    op.create_index("ix_playbook_proposals_status_created", "playbook_proposals", ["status", "created_at"])
    op.create_index("ix_playbook_proposals_dedupe_key", "playbook_proposals", ["dedupe_key"])


def _upgrade_ai_usage() -> None:
    # Linhas antigas: origem "request" e nada de conselheiro (zero), como eram de fato.
    with op.batch_alter_table("ai_usage") as batch_op:
        batch_op.add_column(sa.Column("origin", sa.String(length=12), nullable=False, server_default="request"))
        batch_op.add_column(sa.Column("advisor_model", sa.String(length=60), nullable=True))
        for name in AI_USAGE_COUNTERS:
            batch_op.add_column(sa.Column(name, sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(_money("advisor_cost_micro_usd"))
        batch_op.add_column(sa.Column("iterations", sa.JSON(), nullable=True))
        for name, condition in AI_USAGE_CHECKS:
            batch_op.create_check_constraint(name, condition)


def _backfill_action_origin() -> None:
    # As contas a pagar criadas a partir de uma nota fiscal levam o id da nota no conteúdo.
    if op.get_context().dialect.name == "sqlite":
        op.execute("UPDATE mira_actions SET origin = 'document' WHERE json_extract(payload, '$.documentId') IS NOT NULL")
    else:
        op.execute("UPDATE mira_actions SET origin = 'document' WHERE (payload ->> 'documentId') IS NOT NULL")


def _upgrade_mira_actions() -> None:
    with op.batch_alter_table("mira_actions") as batch_op:
        batch_op.add_column(sa.Column("origin", sa.String(length=20), nullable=False, server_default="chat"))
        batch_op.add_column(sa.Column("run_id", sa.String(length=36), nullable=True))
        batch_op.create_foreign_key(
            "fk_mira_actions_run_id_learning_runs", "learning_runs", ["run_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_check_constraint("ck_mira_actions_origin", "origin IN ('chat', 'sleep', 'document', 'review')")
    op.create_index("ix_mira_actions_workspace_origin_status", "mira_actions", ["workspace_id", "origin", "status"])
    op.create_index("ix_mira_actions_run_id", "mira_actions", ["run_id"])
    _backfill_action_origin()


def upgrade() -> None:
    _create_batch_tables()
    _create_learning_tables()
    _create_rede_tables()
    _upgrade_ai_usage()
    _upgrade_mira_actions()

    # Colunas simples (ALTER TABLE ADD COLUMN, sem recriar as tabelas).
    op.add_column("brain_facts", _timestamp("verified_at", nullable=True))
    op.add_column("mira_signals", sa.Column("topic", sa.String(length=40), nullable=True))
    op.add_column("workspaces", sa.Column("learning_sleep", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("workspaces", sa.Column("learning_network", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("workspaces", _timestamp("learning_changed_at", nullable=True))
    op.add_column("workspaces", _timestamp("learning_paused_until", nullable=True))
    op.add_column("workspaces", sa.Column("ai_background_daily_cap_micro_usd", sa.BigInteger(), nullable=True))
    op.add_column("workspaces", sa.Column("internal", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    # Colunas simples: ALTER TABLE DROP COLUMN (sem recriar workspaces nem brain_facts).
    for column in reversed(WORKSPACE_COLUMNS):
        op.drop_column("workspaces", column)
    op.drop_column("mira_signals", "topic")
    op.drop_column("brain_facts", "verified_at")

    # Os índices que usam as colunas novas saem antes de a tabela ser recriada sem elas.
    op.drop_index("ix_mira_actions_run_id", table_name="mira_actions")
    op.drop_index("ix_mira_actions_workspace_origin_status", table_name="mira_actions")
    with op.batch_alter_table("mira_actions") as batch_op:
        batch_op.drop_constraint("ck_mira_actions_origin", type_="check")
        batch_op.drop_constraint("fk_mira_actions_run_id_learning_runs", type_="foreignkey")
        batch_op.drop_column("run_id")
        batch_op.drop_column("origin")

    with op.batch_alter_table("ai_usage") as batch_op:
        for name, _condition in reversed(AI_USAGE_CHECKS):
            batch_op.drop_constraint(name, type_="check")
        for column in reversed(AI_USAGE_COLUMNS):
            batch_op.drop_column(column)

    op.drop_index("ix_playbook_proposals_dedupe_key", table_name="playbook_proposals")
    op.drop_index("ix_playbook_proposals_status_created", table_name="playbook_proposals")
    op.drop_table("playbook_proposals")
    op.drop_table("rede_mira_aggregates")
    op.drop_index("ix_learning_runs_batch_item_id", table_name="learning_runs")
    op.drop_index("ix_learning_runs_status_created", table_name="learning_runs")
    op.drop_table("learning_runs")
    op.drop_table("ai_spend_counters")
    op.drop_index("ix_ai_batch_items_batch_id", table_name="ai_batch_items")
    op.drop_index("ix_ai_batch_items_workspace_created", table_name="ai_batch_items")
    op.drop_index("ix_ai_batch_items_status_kind", table_name="ai_batch_items")
    op.drop_table("ai_batch_items")
    op.drop_index("ix_ai_batches_created_at", table_name="ai_batches")
    op.drop_index("ix_ai_batches_status", table_name="ai_batches")
    op.drop_table("ai_batches")
