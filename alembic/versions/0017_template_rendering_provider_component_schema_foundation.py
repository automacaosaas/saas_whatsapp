from alembic import op
import sqlalchemy as sa


revision = "0017_template_rendering_provider_component_schema_foundation"
down_revision = "0016_delivery_preparation_snapshot_schema_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("message_templates") as batch_op:
        batch_op.add_column(sa.Column("rendering_version", sa.String(length=50), nullable=True))
        batch_op.create_check_constraint(
            "ck_message_templates_rendering_version_not_blank",
            "rendering_version IS NULL OR length(trim(rendering_version)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_message_templates_rendering_version_supported",
            "rendering_version IS NULL OR rendering_version = 'restricted-components-v1'",
        )

    with op.batch_alter_table("notification_recipients") as batch_op:
        batch_op.add_column(
            sa.Column("destination_normalization_version", sa.String(length=50), nullable=True)
        )
        batch_op.create_check_constraint(
            "ck_notification_recipients_dest_norm_version_not_blank",
            "destination_normalization_version IS NULL OR "
            "length(trim(destination_normalization_version)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_notification_recipients_dest_norm_version_supported",
            "destination_normalization_version IS NULL OR "
            "(channel = 'whatsapp' AND destination_normalization_version = 'whatsapp-e164-v1')",
        )
        batch_op.create_check_constraint(
            "ck_notification_recipients_destination_normalization_bundle",
            "destination_normalization_version IS NULL OR destination IS NOT NULL",
        )

    with op.batch_alter_table("outbound_messages") as batch_op:
        batch_op.add_column(sa.Column("recipient_role", sa.String(length=50), nullable=True))
        batch_op.add_column(
            sa.Column("destination_normalization_version", sa.String(length=50), nullable=True)
        )
        batch_op.add_column(sa.Column("provider_template_id", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("rendering_version", sa.String(length=50), nullable=True))
        batch_op.add_column(
            sa.Column("rendered_components_fingerprint", sa.String(length=64), nullable=True)
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_recipient_role",
            "recipient_role IS NULL OR recipient_role IN ('primary', 'self', 'patient', 'client', "
            "'reception', 'caregiver', 'family', 'responsible', 'staff', 'admin', 'observer')",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_dest_norm_version_not_blank",
            "destination_normalization_version IS NULL OR "
            "length(trim(destination_normalization_version)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_dest_norm_version_supported",
            "destination_normalization_version IS NULL OR "
            "(channel = 'whatsapp' AND destination_normalization_version = 'whatsapp-e164-v1')",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_destination_normalization_bundle",
            "destination_normalization_version IS NULL OR destination IS NOT NULL",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_provider_template_id_not_blank",
            "provider_template_id IS NULL OR length(trim(provider_template_id)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_rendering_version_not_blank",
            "rendering_version IS NULL OR length(trim(rendering_version)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_rendering_version_supported",
            "rendering_version IS NULL OR rendering_version = 'restricted-components-v1'",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_rendered_components_fingerprint_not_blank",
            "rendered_components_fingerprint IS NULL OR "
            "length(trim(rendered_components_fingerprint)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_rendered_components_fingerprint_length",
            "rendered_components_fingerprint IS NULL OR length(rendered_components_fingerprint) = 64",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_rendering_bundle",
            "(rendering_version IS NULL AND rendered_components_fingerprint IS NULL) OR "
            "(rendering_version IS NOT NULL AND rendered_components_fingerprint IS NOT NULL)",
        )


def downgrade() -> None:
    with op.batch_alter_table("outbound_messages") as batch_op:
        batch_op.drop_constraint("ck_outbound_messages_rendering_bundle", type_="check")
        batch_op.drop_constraint(
            "ck_outbound_messages_rendered_components_fingerprint_length",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_outbound_messages_rendered_components_fingerprint_not_blank",
            type_="check",
        )
        batch_op.drop_constraint("ck_outbound_messages_rendering_version_supported", type_="check")
        batch_op.drop_constraint("ck_outbound_messages_rendering_version_not_blank", type_="check")
        batch_op.drop_constraint("ck_outbound_messages_provider_template_id_not_blank", type_="check")
        batch_op.drop_constraint(
            "ck_outbound_messages_destination_normalization_bundle",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_outbound_messages_dest_norm_version_supported",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_outbound_messages_dest_norm_version_not_blank",
            type_="check",
        )
        batch_op.drop_constraint("ck_outbound_messages_recipient_role", type_="check")
        batch_op.drop_column("rendered_components_fingerprint")
        batch_op.drop_column("rendering_version")
        batch_op.drop_column("provider_template_id")
        batch_op.drop_column("destination_normalization_version")
        batch_op.drop_column("recipient_role")

    with op.batch_alter_table("notification_recipients") as batch_op:
        batch_op.drop_constraint(
            "ck_notification_recipients_destination_normalization_bundle",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_notification_recipients_dest_norm_version_supported",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_notification_recipients_dest_norm_version_not_blank",
            type_="check",
        )
        batch_op.drop_column("destination_normalization_version")

    with op.batch_alter_table("message_templates") as batch_op:
        batch_op.drop_constraint("ck_message_templates_rendering_version_supported", type_="check")
        batch_op.drop_constraint("ck_message_templates_rendering_version_not_blank", type_="check")
        batch_op.drop_column("rendering_version")
