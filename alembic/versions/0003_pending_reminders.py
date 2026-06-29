from alembic import op
import sqlalchemy as sa


revision = "0003_pending_reminders"
down_revision = "0002_message_logs_unique_direction_whatsapp_message_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pending_reminders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("remind_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False, server_default="text"),
        sa.Column("original_message", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="pending"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("pending_reminders")
