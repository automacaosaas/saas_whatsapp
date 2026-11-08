"""Contas do painel, cérebro da empresa, conectores, automações e chat com o agente."""

from alembic import op
import sqlalchemy as sa


revision = "0021_business_agent_foundation"
down_revision = "0020_inbound_processing_claim_schema_foundation"
branch_labels = None
depends_on = None

LAYERS = "('identity', 'channels', 'customers', 'finance', 'routines')"
CONNECTORS = "('site', 'google_maps', 'whatsapp', 'payments', 'gmail', 'instagram')"
PERMISSIONS = "('read', 'suggest', 'approve', 'auto')"


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("plan", sa.String(length=20), nullable=False, server_default="free"),
        sa.Column("site_url", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("plan IN ('free', 'pro')", name="ck_accounts_plan"),
        sa.UniqueConstraint("workspace_id", name="uq_accounts_workspace_id"),
        sa.UniqueConstraint("email", name="uq_accounts_email"),
    )
    op.create_index("ix_accounts_id", "accounts", ["id"])

    op.create_table(
        "account_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_account_sessions_token_hash"),
    )
    op.create_index("ix_account_sessions_id", "account_sessions", ["id"])
    op.create_index("ix_account_sessions_account_id", "account_sessions", ["account_id"])

    op.create_table(
        "brain_facts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("layer", sa.String(length=20), nullable=False),
        sa.Column("text", sa.String(length=500), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"layer IN {LAYERS}", name="ck_brain_facts_layer"),
        sa.UniqueConstraint("workspace_id", "layer", "text", name="uq_brain_facts_workspace_layer_text"),
    )
    op.create_index("ix_brain_facts_id", "brain_facts", ["id"])
    op.create_index("ix_brain_facts_workspace_id", "brain_facts", ["workspace_id"])

    op.create_table(
        "connections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("connector", sa.String(length=30), nullable=False),
        sa.Column("permission", sa.String(length=20), nullable=False),
        sa.Column("connected", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"connector IN {CONNECTORS}", name="ck_connections_connector"),
        sa.CheckConstraint(f"permission IN {PERMISSIONS}", name="ck_connections_permission"),
        sa.UniqueConstraint("workspace_id", "connector", name="uq_connections_workspace_connector"),
    )
    op.create_index("ix_connections_id", "connections", ["id"])
    op.create_index("ix_connections_workspace_id", "connections", ["workspace_id"])

    op.create_table(
        "agent_automations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=False, server_default=""),
        sa.Column("schedule", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("channel", sa.String(length=50), nullable=False, server_default=""),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("source_message_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_message_id", name="uq_agent_automations_source_message_id"),
    )
    op.create_index("ix_agent_automations_id", "agent_automations", ["id"])
    op.create_index("ix_agent_automations_workspace_id", "agent_automations", ["workspace_id"])

    op.create_table(
        "agent_threads",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_threads_workspace_id", "agent_threads", ["workspace_id"])

    op.create_table(
        "agent_messages",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("thread_id", sa.String(length=36), sa.ForeignKey("agent_threads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("proposal", sa.JSON(), nullable=True),
        sa.Column("proposal_status", sa.String(length=20), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="ck_agent_messages_role"),
        sa.CheckConstraint(
            "proposal_status IS NULL OR proposal_status IN ('pending', 'accepted', 'dismissed')",
            name="ck_agent_messages_proposal_status",
        ),
    )
    op.create_index("ix_agent_messages_thread_id", "agent_messages", ["thread_id"])


def downgrade() -> None:
    op.drop_index("ix_agent_messages_thread_id", table_name="agent_messages")
    op.drop_table("agent_messages")
    op.drop_index("ix_agent_threads_workspace_id", table_name="agent_threads")
    op.drop_table("agent_threads")
    op.drop_index("ix_agent_automations_workspace_id", table_name="agent_automations")
    op.drop_index("ix_agent_automations_id", table_name="agent_automations")
    op.drop_table("agent_automations")
    op.drop_index("ix_connections_workspace_id", table_name="connections")
    op.drop_index("ix_connections_id", table_name="connections")
    op.drop_table("connections")
    op.drop_index("ix_brain_facts_workspace_id", table_name="brain_facts")
    op.drop_index("ix_brain_facts_id", table_name="brain_facts")
    op.drop_table("brain_facts")
    op.drop_index("ix_account_sessions_account_id", table_name="account_sessions")
    op.drop_index("ix_account_sessions_id", table_name="account_sessions")
    op.drop_table("account_sessions")
    op.drop_index("ix_accounts_id", table_name="accounts")
    op.drop_table("accounts")
