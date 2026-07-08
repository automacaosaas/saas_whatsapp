from alembic import op
import sqlalchemy as sa


revision = "0009_reminder_rule_foundation"
down_revision = "0008_notification_recipient_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reminder_rules",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("notification_recipient_id", sa.Integer(), nullable=True),
        sa.Column("type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("channel", sa.String(length=50), nullable=False),
        sa.Column("offset_minutes", sa.Integer(), nullable=True),
        sa.Column("condition", sa.String(length=50), nullable=True),
        sa.Column("requires_response", sa.Boolean(), nullable=True),
        sa.Column("template_key", sa.String(length=255), nullable=True),
        sa.Column("max_attempts", sa.Integer(), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "type IN ('before_event', 'at_event_time', 'after_event', 'if_no_response', "
            "'if_confirmed', 'if_cancelled', 'if_reschedule_requested', 'custom')",
            name="ck_reminder_rules_type",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'paused', 'cancelled', 'completed', 'failed')",
            name="ck_reminder_rules_status",
        ),
        sa.CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_reminder_rules_channel",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"]),
        sa.ForeignKeyConstraint(["notification_recipient_id"], ["notification_recipients.id"]),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_reminder_rules_id"), "reminder_rules", ["id"], unique=False)
    op.create_index("ix_reminder_rules_workspace_id", "reminder_rules", ["workspace_id"], unique=False)
    op.create_index("ix_reminder_rules_event_id", "reminder_rules", ["event_id"], unique=False)
    op.create_index(
        "ix_reminder_rules_notification_recipient_id",
        "reminder_rules",
        ["notification_recipient_id"],
        unique=False,
    )
    op.create_index("ix_reminder_rules_status", "reminder_rules", ["status"], unique=False)
    op.create_index("ix_reminder_rules_workspace_event", "reminder_rules", ["workspace_id", "event_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_reminder_rules_workspace_event", table_name="reminder_rules")
    op.drop_index("ix_reminder_rules_status", table_name="reminder_rules")
    op.drop_index("ix_reminder_rules_notification_recipient_id", table_name="reminder_rules")
    op.drop_index("ix_reminder_rules_event_id", table_name="reminder_rules")
    op.drop_index("ix_reminder_rules_workspace_id", table_name="reminder_rules")
    op.drop_index(op.f("ix_reminder_rules_id"), table_name="reminder_rules")
    op.drop_table("reminder_rules")
