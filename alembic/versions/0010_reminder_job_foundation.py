from alembic import op
import sqlalchemy as sa


revision = "0010_reminder_job_foundation"
down_revision = "0009_reminder_rule_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reminder_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("notification_recipient_id", sa.Integer(), nullable=False),
        sa.Column("reminder_rule_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("channel", sa.String(length=50), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_by", sa.String(length=255), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=True),
        sa.Column("max_attempts", sa.Integer(), nullable=True),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("outbound_message_id", sa.Integer(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=255), nullable=False),
        sa.Column("template_key", sa.String(length=255), nullable=True),
        sa.Column("requires_consent", sa.Boolean(), nullable=True),
        sa.Column("requires_opt_out_check", sa.Boolean(), nullable=True),
        sa.Column("requires_template_approval", sa.Boolean(), nullable=True),
        sa.Column("cancelled_reason", sa.Text(), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'locked', 'ready', 'sent_to_outbox', 'sent', 'skipped', 'cancelled', 'failed', 'expired')",
            name="ck_reminder_jobs_status",
        ),
        sa.CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_reminder_jobs_channel",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"]),
        sa.ForeignKeyConstraint(["notification_recipient_id"], ["notification_recipients.id"]),
        sa.ForeignKeyConstraint(["outbound_message_id"], ["outbound_messages.id"]),
        sa.ForeignKeyConstraint(["reminder_rule_id"], ["reminder_rules.id"]),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_reminder_jobs_id"), "reminder_jobs", ["id"], unique=False)
    op.create_index("ix_reminder_jobs_workspace_id", "reminder_jobs", ["workspace_id"], unique=False)
    op.create_index("ix_reminder_jobs_event_id", "reminder_jobs", ["event_id"], unique=False)
    op.create_index(
        "ix_reminder_jobs_notification_recipient_id",
        "reminder_jobs",
        ["notification_recipient_id"],
        unique=False,
    )
    op.create_index("ix_reminder_jobs_reminder_rule_id", "reminder_jobs", ["reminder_rule_id"], unique=False)
    op.create_index("ix_reminder_jobs_status", "reminder_jobs", ["status"], unique=False)
    op.create_index("ix_reminder_jobs_scheduled_for", "reminder_jobs", ["scheduled_for"], unique=False)
    op.create_index("ix_reminder_jobs_next_attempt_at", "reminder_jobs", ["next_attempt_at"], unique=False)
    op.create_index(
        "ix_reminder_jobs_workspace_status_scheduled",
        "reminder_jobs",
        ["workspace_id", "status", "scheduled_for"],
        unique=False,
    )
    op.create_index("uq_reminder_jobs_idempotency_key", "reminder_jobs", ["idempotency_key"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_reminder_jobs_idempotency_key", table_name="reminder_jobs")
    op.drop_index("ix_reminder_jobs_workspace_status_scheduled", table_name="reminder_jobs")
    op.drop_index("ix_reminder_jobs_next_attempt_at", table_name="reminder_jobs")
    op.drop_index("ix_reminder_jobs_scheduled_for", table_name="reminder_jobs")
    op.drop_index("ix_reminder_jobs_status", table_name="reminder_jobs")
    op.drop_index("ix_reminder_jobs_reminder_rule_id", table_name="reminder_jobs")
    op.drop_index("ix_reminder_jobs_notification_recipient_id", table_name="reminder_jobs")
    op.drop_index("ix_reminder_jobs_event_id", table_name="reminder_jobs")
    op.drop_index("ix_reminder_jobs_workspace_id", table_name="reminder_jobs")
    op.drop_index(op.f("ix_reminder_jobs_id"), table_name="reminder_jobs")
    op.drop_table("reminder_jobs")
