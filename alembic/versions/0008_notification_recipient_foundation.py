from alembic import op
import sqlalchemy as sa


revision = "0008_notification_recipient_foundation"
down_revision = "0007_event_model_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notification_recipients",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("contact_id", sa.Integer(), nullable=True),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("channel", sa.String(length=50), nullable=False),
        sa.Column("destination", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=True),
        sa.Column("requires_response", sa.Boolean(), nullable=False),
        sa.Column("response_status", sa.String(length=50), nullable=False),
        sa.Column("last_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "role IN ('primary', 'self', 'patient', 'client', 'reception', 'caregiver', 'family', "
            "'responsible', 'staff', 'admin', 'observer')",
            name="ck_notification_recipients_role",
        ),
        sa.CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_notification_recipients_channel",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'paused', 'cancelled', 'completed', 'failed')",
            name="ck_notification_recipients_status",
        ),
        sa.CheckConstraint(
            "response_status IN ('not_required', 'awaiting_response', 'confirmed', 'declined', "
            "'reschedule_requested', 'no_response', 'unknown')",
            name="ck_notification_recipients_response_status",
        ),
        sa.ForeignKeyConstraint(["contact_id"], ["contacts.id"]),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"]),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_notification_recipients_id"), "notification_recipients", ["id"], unique=False)
    op.create_index("ix_notification_recipients_workspace_id", "notification_recipients", ["workspace_id"], unique=False)
    op.create_index("ix_notification_recipients_event_id", "notification_recipients", ["event_id"], unique=False)
    op.create_index("ix_notification_recipients_contact_id", "notification_recipients", ["contact_id"], unique=False)
    op.create_index("ix_notification_recipients_status", "notification_recipients", ["status"], unique=False)
    op.create_index(
        "ix_notification_recipients_workspace_event",
        "notification_recipients",
        ["workspace_id", "event_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_notification_recipients_workspace_event", table_name="notification_recipients")
    op.drop_index("ix_notification_recipients_status", table_name="notification_recipients")
    op.drop_index("ix_notification_recipients_contact_id", table_name="notification_recipients")
    op.drop_index("ix_notification_recipients_event_id", table_name="notification_recipients")
    op.drop_index("ix_notification_recipients_workspace_id", table_name="notification_recipients")
    op.drop_index(op.f("ix_notification_recipients_id"), table_name="notification_recipients")
    op.drop_table("notification_recipients")
