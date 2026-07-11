from alembic import op
import sqlalchemy as sa


revision = "0012_opt_out_log_foundation"
down_revision = "0011_consent_log_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "opt_out_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("contact_id", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(length=50), nullable=False),
        sa.Column("destination", sa.String(length=255), nullable=False),
        sa.Column("scope", sa.String(length=50), nullable=False),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("source_reference", sa.String(length=255), nullable=True),
        sa.Column("reason", sa.String(length=1000), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "channel IN ('whatsapp', 'sms', 'email', 'voice', 'in_app')",
            name="ck_opt_out_logs_channel",
        ),
        sa.CheckConstraint(
            "scope IN ('all', 'transactional', 'reminder', 'marketing')",
            name="ck_opt_out_logs_scope",
        ),
        sa.CheckConstraint(
            "action IN ('opted_out', 'resubscribed')",
            name="ck_opt_out_logs_action",
        ),
        sa.CheckConstraint(
            "source IN ('manual', 'webhook', 'user_message', 'import', 'api', 'system')",
            name="ck_opt_out_logs_source",
        ),
        sa.CheckConstraint(
            "length(trim(destination)) > 0",
            name="ck_opt_out_logs_destination_not_blank",
        ),
        sa.ForeignKeyConstraint(["contact_id"], ["contacts.id"]),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_opt_out_logs_id"), "opt_out_logs", ["id"], unique=False)
    op.create_index("ix_opt_out_logs_workspace_id", "opt_out_logs", ["workspace_id"], unique=False)
    op.create_index("ix_opt_out_logs_contact_id", "opt_out_logs", ["contact_id"], unique=False)
    op.create_index("ix_opt_out_logs_channel", "opt_out_logs", ["channel"], unique=False)
    op.create_index("ix_opt_out_logs_destination", "opt_out_logs", ["destination"], unique=False)
    op.create_index("ix_opt_out_logs_action", "opt_out_logs", ["action"], unique=False)
    op.create_index("ix_opt_out_logs_captured_at", "opt_out_logs", ["captured_at"], unique=False)
    op.create_index("ix_opt_out_logs_effective_at", "opt_out_logs", ["effective_at"], unique=False)
    op.create_index(
        "ix_opt_out_logs_workspace_action",
        "opt_out_logs",
        ["workspace_id", "action"],
        unique=False,
    )
    op.create_index(
        "ix_opt_out_logs_workspace_contact_channel_destination_scope",
        "opt_out_logs",
        ["workspace_id", "contact_id", "channel", "destination", "scope"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_opt_out_logs_workspace_contact_channel_destination_scope", table_name="opt_out_logs")
    op.drop_index("ix_opt_out_logs_workspace_action", table_name="opt_out_logs")
    op.drop_index("ix_opt_out_logs_effective_at", table_name="opt_out_logs")
    op.drop_index("ix_opt_out_logs_captured_at", table_name="opt_out_logs")
    op.drop_index("ix_opt_out_logs_action", table_name="opt_out_logs")
    op.drop_index("ix_opt_out_logs_destination", table_name="opt_out_logs")
    op.drop_index("ix_opt_out_logs_channel", table_name="opt_out_logs")
    op.drop_index("ix_opt_out_logs_contact_id", table_name="opt_out_logs")
    op.drop_index("ix_opt_out_logs_workspace_id", table_name="opt_out_logs")
    op.drop_index(op.f("ix_opt_out_logs_id"), table_name="opt_out_logs")
    op.drop_table("opt_out_logs")
