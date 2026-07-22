from alembic import op
import sqlalchemy as sa


revision = "0016_delivery_preparation_snapshot_schema_foundation"
down_revision = "0015_delivery_preparation_schema_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("message_templates") as batch_op:
        batch_op.create_unique_constraint(
            "uq_message_templates_workspace_id_id",
            ["workspace_id", "id"],
        )

    with op.batch_alter_table("reminder_jobs") as batch_op:
        batch_op.add_column(sa.Column("purpose", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("message_template_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("provider", sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column("provider_account_reference", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("provider_route_key", sa.String(length=255), nullable=True))
        batch_op.create_check_constraint(
            "ck_reminder_jobs_purpose",
            "purpose IS NULL OR purpose IN ('appointment_reminder', 'appointment_confirmation', 'reschedule', "
            "'follow_up', 'marketing_campaign')",
        )
        batch_op.create_check_constraint(
            "ck_reminder_jobs_provider",
            "provider IS NULL OR provider IN ('meta', 'twilio', 'sendgrid', 'internal', 'other')",
        )
        batch_op.create_check_constraint(
            "ck_reminder_jobs_provider_account_reference_not_blank",
            "provider_account_reference IS NULL OR length(trim(provider_account_reference)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_reminder_jobs_provider_route_key_not_blank",
            "provider_route_key IS NULL OR length(trim(provider_route_key)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_reminder_jobs_provider_route_bundle",
            "(provider IS NULL AND provider_account_reference IS NULL AND provider_route_key IS NULL) OR "
            "(provider IS NOT NULL AND provider_account_reference IS NOT NULL AND "
            "provider_route_key IS NOT NULL AND environment IS NOT NULL)",
        )
        batch_op.create_foreign_key(
            "fk_reminder_jobs_workspace_message_template",
            "message_templates",
            ["workspace_id", "message_template_id"],
            ["workspace_id", "id"],
        )

    op.create_index(
        "ix_reminder_jobs_workspace_message_template",
        "reminder_jobs",
        ["workspace_id", "message_template_id"],
        unique=False,
    )

    with op.batch_alter_table("outbound_messages") as batch_op:
        batch_op.add_column(sa.Column("message_template_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("template_version", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("template_content_fingerprint", sa.String(length=255), nullable=True))
        batch_op.create_check_constraint(
            "ck_outbound_messages_template_workspace",
            "message_template_id IS NULL OR workspace_id IS NOT NULL",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_template_version_positive",
            "template_version IS NULL OR template_version >= 1",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_template_content_fingerprint_not_blank",
            "template_content_fingerprint IS NULL OR length(trim(template_content_fingerprint)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_template_snapshot_bundle",
            "(message_template_id IS NULL AND template_version IS NULL AND template_content_fingerprint IS NULL) OR "
            "(message_template_id IS NOT NULL AND template_version IS NOT NULL AND "
            "template_content_fingerprint IS NOT NULL)",
        )
        batch_op.create_foreign_key(
            "fk_outbound_messages_workspace_message_template",
            "message_templates",
            ["workspace_id", "message_template_id"],
            ["workspace_id", "id"],
        )

    op.create_index(
        "ix_outbound_messages_workspace_message_template",
        "outbound_messages",
        ["workspace_id", "message_template_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_outbound_messages_workspace_message_template", table_name="outbound_messages")

    with op.batch_alter_table("outbound_messages") as batch_op:
        batch_op.drop_constraint("fk_outbound_messages_workspace_message_template", type_="foreignkey")
        batch_op.drop_constraint("ck_outbound_messages_template_snapshot_bundle", type_="check")
        batch_op.drop_constraint(
            "ck_outbound_messages_template_content_fingerprint_not_blank",
            type_="check",
        )
        batch_op.drop_constraint("ck_outbound_messages_template_version_positive", type_="check")
        batch_op.drop_constraint("ck_outbound_messages_template_workspace", type_="check")
        batch_op.drop_column("template_content_fingerprint")
        batch_op.drop_column("template_version")
        batch_op.drop_column("message_template_id")

    op.drop_index("ix_reminder_jobs_workspace_message_template", table_name="reminder_jobs")

    with op.batch_alter_table("reminder_jobs") as batch_op:
        batch_op.drop_constraint("fk_reminder_jobs_workspace_message_template", type_="foreignkey")
        batch_op.drop_constraint("ck_reminder_jobs_provider_route_bundle", type_="check")
        batch_op.drop_constraint("ck_reminder_jobs_provider_route_key_not_blank", type_="check")
        batch_op.drop_constraint(
            "ck_reminder_jobs_provider_account_reference_not_blank",
            type_="check",
        )
        batch_op.drop_constraint("ck_reminder_jobs_provider", type_="check")
        batch_op.drop_constraint("ck_reminder_jobs_purpose", type_="check")
        batch_op.drop_column("provider_route_key")
        batch_op.drop_column("provider_account_reference")
        batch_op.drop_column("provider")
        batch_op.drop_column("message_template_id")
        batch_op.drop_column("purpose")

    with op.batch_alter_table("message_templates") as batch_op:
        batch_op.drop_constraint("uq_message_templates_workspace_id_id", type_="unique")
