"""Mira: plano Studio, resumo do vigia, carrosséis, avisos e histórico do agente."""

from alembic import op
import sqlalchemy as sa


revision = "0022_mira_foundation"
down_revision = "0021_business_agent_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("accounts") as batch_op:
        batch_op.drop_constraint("ck_accounts_plan", type_="check")
        batch_op.create_check_constraint("ck_accounts_plan", "plan IN ('free', 'pro', 'studio')")
        batch_op.add_column(sa.Column("watch_brief", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("watch_brief_at", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "carousels",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("topic", sa.String(length=300), nullable=False),
        sa.Column("goal", sa.String(length=10), nullable=False),
        sa.Column("style", sa.String(length=10), nullable=False),
        sa.Column("caption", sa.Text(), nullable=False),
        sa.Column("slides", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("goal IN ('sell', 'teach', 'engage')", name="ck_carousels_goal"),
        sa.CheckConstraint("style IN ('mira', 'light', 'night')", name="ck_carousels_style"),
    )
    op.create_index("ix_carousels_workspace_id", "carousels", ["workspace_id"])

    op.create_table(
        "agent_notices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("severity", sa.String(length=10), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("body", sa.String(length=400), nullable=False),
        sa.Column("action_label", sa.String(length=40), nullable=True),
        sa.Column("action_href", sa.String(length=200), nullable=True),
        sa.Column("dedupe_key", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("severity IN ('info', 'tip', 'warning', 'success')", name="ck_agent_notices_severity"),
        sa.UniqueConstraint("workspace_id", "dedupe_key", name="uq_agent_notices_workspace_dedupe_key"),
    )
    op.create_index("ix_agent_notices_workspace_id", "agent_notices", ["workspace_id"])

    op.create_table(
        "agent_activity",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("actor", sa.String(length=10), nullable=False),
        sa.Column("action", sa.String(length=60), nullable=False),
        sa.Column("summary", sa.String(length=300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("actor IN ('owner', 'agent', 'system')", name="ck_agent_activity_actor"),
    )
    op.create_index("ix_agent_activity_workspace_created", "agent_activity", ["workspace_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_agent_activity_workspace_created", table_name="agent_activity")
    op.drop_table("agent_activity")
    op.drop_index("ix_agent_notices_workspace_id", table_name="agent_notices")
    op.drop_table("agent_notices")
    op.drop_index("ix_carousels_workspace_id", table_name="carousels")
    op.drop_table("carousels")

    # O Studio não existe antes desta revisão; quem estava nele fica com o Pro, que é o que sobra dele.
    op.execute("UPDATE accounts SET plan = 'pro' WHERE plan = 'studio'")
    with op.batch_alter_table("accounts") as batch_op:
        batch_op.drop_column("watch_brief_at")
        batch_op.drop_column("watch_brief")
        batch_op.drop_constraint("ck_accounts_plan", type_="check")
        batch_op.create_check_constraint("ck_accounts_plan", "plan IN ('free', 'pro')")
