from alembic import op
import sqlalchemy as sa


revision = "0013_message_template_foundation"
down_revision = "0012_opt_out_log_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "message_templates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(length=50), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("template_key", sa.String(length=255), nullable=False),
        sa.Column("provider_template_id", sa.String(length=255), nullable=True),
        sa.Column("provider_template_name", sa.String(length=255), nullable=True),
        sa.Column("language", sa.String(length=20), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("purpose", sa.String(length=100), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("internal_status", sa.String(length=50), nullable=False),
        sa.Column("provider_status", sa.String(length=50), nullable=False),
        sa.Column("environment", sa.String(length=50), nullable=False),
        sa.Column("provider_account_reference", sa.String(length=255), nullable=False),
        sa.Column("content_fingerprint", sa.String(length=255), nullable=True),
        sa.Column("variable_schema", sa.JSON(), nullable=True),
        sa.Column("components", sa.JSON(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_message_templates_channel",
        ),
        sa.CheckConstraint(
            "provider IN ('meta', 'twilio', 'sendgrid', 'internal', 'other')",
            name="ck_message_templates_provider",
        ),
        sa.CheckConstraint(
            "category IN ('utility', 'marketing', 'authentication')",
            name="ck_message_templates_category",
        ),
        sa.CheckConstraint(
            "purpose IN ('appointment_reminder', 'appointment_confirmation', 'reschedule', "
            "'follow_up', 'marketing_campaign', 'authentication')",
            name="ck_message_templates_purpose",
        ),
        sa.CheckConstraint(
            "internal_status IN ('draft', 'active', 'paused', 'disabled', 'archived')",
            name="ck_message_templates_internal_status",
        ),
        sa.CheckConstraint(
            "provider_status IN ('unknown', 'pending', 'approved', 'rejected', 'paused', 'disabled', 'deleted')",
            name="ck_message_templates_provider_status",
        ),
        sa.CheckConstraint(
            "environment IN ('development', 'staging', 'production')",
            name="ck_message_templates_environment",
        ),
        sa.CheckConstraint("version >= 1", name="ck_message_templates_version_positive"),
        sa.CheckConstraint(
            "length(trim(template_key)) > 0",
            name="ck_message_templates_template_key_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(language)) > 0",
            name="ck_message_templates_language_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(provider_account_reference)) > 0",
            name="ck_message_templates_provider_account_reference_not_blank",
        ),
        sa.CheckConstraint(
            "valid_until IS NULL OR valid_from IS NULL OR valid_until >= valid_from",
            name="ck_message_templates_validity_window",
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workspace_id",
            "channel",
            "provider",
            "template_key",
            "language",
            "version",
            "environment",
            "provider_account_reference",
            name="uq_message_templates_logical_identity",
        ),
    )
    op.create_index(op.f("ix_message_templates_id"), "message_templates", ["id"], unique=False)
    op.create_index("ix_message_templates_workspace_id", "message_templates", ["workspace_id"], unique=False)
    op.create_index("ix_message_templates_template_key", "message_templates", ["template_key"], unique=False)
    op.create_index("ix_message_templates_internal_status", "message_templates", ["internal_status"], unique=False)
    op.create_index("ix_message_templates_provider_status", "message_templates", ["provider_status"], unique=False)
    op.create_index(
        "ix_message_templates_workspace_internal_status",
        "message_templates",
        ["workspace_id", "internal_status"],
        unique=False,
    )
    op.create_index(
        "ix_message_templates_workspace_provider_status",
        "message_templates",
        ["workspace_id", "provider_status"],
        unique=False,
    )
    op.create_index(
        "ix_message_templates_workspace_channel_provider",
        "message_templates",
        ["workspace_id", "channel", "provider"],
        unique=False,
    )
    op.create_index(
        "ix_message_templates_workspace_key_language",
        "message_templates",
        ["workspace_id", "template_key", "language"],
        unique=False,
    )
    op.create_index(
        "ix_message_templates_workspace_environment",
        "message_templates",
        ["workspace_id", "environment"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_message_templates_workspace_environment", table_name="message_templates")
    op.drop_index("ix_message_templates_workspace_key_language", table_name="message_templates")
    op.drop_index("ix_message_templates_workspace_channel_provider", table_name="message_templates")
    op.drop_index("ix_message_templates_workspace_provider_status", table_name="message_templates")
    op.drop_index("ix_message_templates_workspace_internal_status", table_name="message_templates")
    op.drop_index("ix_message_templates_provider_status", table_name="message_templates")
    op.drop_index("ix_message_templates_internal_status", table_name="message_templates")
    op.drop_index("ix_message_templates_template_key", table_name="message_templates")
    op.drop_index("ix_message_templates_workspace_id", table_name="message_templates")
    op.drop_index(op.f("ix_message_templates_id"), table_name="message_templates")
    op.drop_table("message_templates")
