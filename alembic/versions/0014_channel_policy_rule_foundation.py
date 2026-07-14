from alembic import op
import sqlalchemy as sa


revision = "0014_channel_policy_rule_foundation"
down_revision = "0013_message_template_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "channel_policy_rules",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(length=50), nullable=False),
        sa.Column("purpose", sa.String(length=100), nullable=False),
        sa.Column("recipient_role", sa.String(length=50), nullable=False),
        sa.Column("environment", sa.String(length=50), nullable=False),
        sa.Column("effect", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("effective_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(length=100), nullable=True),
        sa.Column("reason", sa.String(length=1000), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_channel_policy_rules_channel",
        ),
        sa.CheckConstraint(
            "purpose IN ('appointment_reminder', 'appointment_confirmation', 'reschedule', "
            "'follow_up', 'marketing_campaign', 'authentication', 'all')",
            name="ck_channel_policy_rules_purpose",
        ),
        sa.CheckConstraint(
            "recipient_role IN ('primary', 'self', 'patient', 'client', 'reception', 'caregiver', "
            "'family', 'responsible', 'staff', 'admin', 'observer', 'all')",
            name="ck_channel_policy_rules_recipient_role",
        ),
        sa.CheckConstraint(
            "environment IN ('development', 'staging', 'production')",
            name="ck_channel_policy_rules_environment",
        ),
        sa.CheckConstraint("effect IN ('allow', 'deny')", name="ck_channel_policy_rules_effect"),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'disabled', 'archived')",
            name="ck_channel_policy_rules_status",
        ),
        sa.CheckConstraint(
            "length(trim(channel)) > 0",
            name="ck_channel_policy_rules_channel_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(purpose)) > 0",
            name="ck_channel_policy_rules_purpose_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(recipient_role)) > 0",
            name="ck_channel_policy_rules_recipient_role_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(environment)) > 0",
            name="ck_channel_policy_rules_environment_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(effect)) > 0",
            name="ck_channel_policy_rules_effect_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(status)) > 0",
            name="ck_channel_policy_rules_status_not_blank",
        ),
        sa.CheckConstraint(
            "source IS NULL OR length(trim(source)) > 0",
            name="ck_channel_policy_rules_source_not_blank",
        ),
        sa.CheckConstraint(
            "reason IS NULL OR length(reason) <= 1000",
            name="ck_channel_policy_rules_reason_length",
        ),
        sa.CheckConstraint(
            "effective_until IS NULL OR effective_from IS NULL OR effective_until >= effective_from",
            name="ck_channel_policy_rules_effective_period",
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_channel_policy_rules_id"), "channel_policy_rules", ["id"], unique=False)
    op.create_index(
        "ix_channel_policy_rules_workspace_id",
        "channel_policy_rules",
        ["workspace_id"],
        unique=False,
    )
    op.create_index(
        "ix_channel_policy_rules_workspace_channel_environment",
        "channel_policy_rules",
        ["workspace_id", "channel", "environment"],
        unique=False,
    )
    op.create_index(
        "ix_channel_policy_rules_workspace_status",
        "channel_policy_rules",
        ["workspace_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_channel_policy_rules_workspace_match",
        "channel_policy_rules",
        ["workspace_id", "channel", "purpose", "recipient_role", "environment"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_channel_policy_rules_workspace_match", table_name="channel_policy_rules")
    op.drop_index("ix_channel_policy_rules_workspace_status", table_name="channel_policy_rules")
    op.drop_index(
        "ix_channel_policy_rules_workspace_channel_environment",
        table_name="channel_policy_rules",
    )
    op.drop_index("ix_channel_policy_rules_workspace_id", table_name="channel_policy_rules")
    op.drop_index(op.f("ix_channel_policy_rules_id"), table_name="channel_policy_rules")
    op.drop_table("channel_policy_rules")
