from alembic import op
import sqlalchemy as sa


revision = "0011_consent_log_foundation"
down_revision = "0010_reminder_job_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "consent_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("contact_id", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(length=50), nullable=False),
        sa.Column("destination", sa.String(length=255), nullable=False),
        sa.Column("consent_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("source_reference", sa.String(length=255), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_consent_logs_channel",
        ),
        sa.CheckConstraint(
            "consent_type IN ('transactional', 'marketing', 'reminder', 'confirmation', 'caregiver', 'support')",
            name="ck_consent_logs_consent_type",
        ),
        sa.CheckConstraint(
            "status IN ('granted', 'revoked', 'expired', 'unknown')",
            name="ck_consent_logs_status",
        ),
        sa.CheckConstraint(
            "source IN ('manual', 'web_form', 'whatsapp_reply', 'import', 'api', 'system')",
            name="ck_consent_logs_source",
        ),
        sa.ForeignKeyConstraint(["contact_id"], ["contacts.id"]),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_consent_logs_id"), "consent_logs", ["id"], unique=False)
    op.create_index("ix_consent_logs_workspace_id", "consent_logs", ["workspace_id"], unique=False)
    op.create_index("ix_consent_logs_contact_id", "consent_logs", ["contact_id"], unique=False)
    op.create_index("ix_consent_logs_channel", "consent_logs", ["channel"], unique=False)
    op.create_index("ix_consent_logs_destination", "consent_logs", ["destination"], unique=False)
    op.create_index("ix_consent_logs_status", "consent_logs", ["status"], unique=False)
    op.create_index(
        "ix_consent_logs_workspace_contact_channel_destination",
        "consent_logs",
        ["workspace_id", "contact_id", "channel", "destination"],
        unique=False,
    )
    op.create_index(
        "ix_consent_logs_workspace_contact_channel_destination_status",
        "consent_logs",
        ["workspace_id", "contact_id", "channel", "destination", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_consent_logs_workspace_contact_channel_destination_status", table_name="consent_logs")
    op.drop_index("ix_consent_logs_workspace_contact_channel_destination", table_name="consent_logs")
    op.drop_index("ix_consent_logs_status", table_name="consent_logs")
    op.drop_index("ix_consent_logs_destination", table_name="consent_logs")
    op.drop_index("ix_consent_logs_channel", table_name="consent_logs")
    op.drop_index("ix_consent_logs_contact_id", table_name="consent_logs")
    op.drop_index("ix_consent_logs_workspace_id", table_name="consent_logs")
    op.drop_index(op.f("ix_consent_logs_id"), table_name="consent_logs")
    op.drop_table("consent_logs")
