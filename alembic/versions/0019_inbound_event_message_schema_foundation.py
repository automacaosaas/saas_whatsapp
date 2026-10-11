from alembic import op
import sqlalchemy as sa


revision = "0019_inbound_event_message_schema_foundation"
down_revision = "0018_send_time_dispatch_claim_decision_schema_foundation"
branch_labels = None
depends_on = None


PROCESSING_STATES = (
    "'pending', 'processing', 'processed', 'retryable_failed', "
    "'manual_review', 'dead_letter'"
)


def upgrade() -> None:
    op.create_table(
        "inbound_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("environment", sa.String(length=20), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("provider_account_reference", sa.String(length=255), nullable=False),
        sa.Column("provider_event_id", sa.String(length=255), nullable=False),
        sa.Column("event_kind", sa.String(length=100), nullable=False),
        sa.Column("schema_version", sa.String(length=50), nullable=False),
        sa.Column("authenticity_result", sa.String(length=20), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("provider_occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload_reference", sa.String(length=500), nullable=True),
        sa.Column("payload_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("processing_state", sa.String(length=30), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_failure_code", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "environment IN ('development', 'staging', 'production')",
            name="ck_inbound_events_environment",
        ),
        sa.CheckConstraint(
            "length(trim(provider)) > 0",
            name="ck_inbound_events_provider_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(provider_account_reference)) > 0",
            name="ck_inbound_events_account_reference_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(provider_event_id)) > 0",
            name="ck_inbound_events_provider_event_id_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(event_kind)) > 0",
            name="ck_inbound_events_event_kind_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(schema_version)) > 0",
            name="ck_inbound_events_schema_version_not_blank",
        ),
        sa.CheckConstraint(
            "authenticity_result IN ('verified', 'failed', 'indeterminate')",
            name="ck_inbound_events_authenticity_result",
        ),
        sa.CheckConstraint(
            "payload_reference IS NULL OR length(trim(payload_reference)) > 0",
            name="ck_inbound_events_payload_reference_not_blank",
        ),
        sa.CheckConstraint(
            "payload_fingerprint IS NULL OR length(trim(payload_fingerprint)) = 64",
            name="ck_inbound_events_payload_fingerprint_length",
        ),
        sa.CheckConstraint(
            f"processing_state IN ({PROCESSING_STATES})",
            name="ck_inbound_events_processing_state",
        ),
        sa.CheckConstraint(
            "attempt_count >= 0",
            name="ck_inbound_events_attempt_count_nonnegative",
        ),
        sa.CheckConstraint(
            "(processing_state = 'processed' AND processed_at IS NOT NULL AND "
            "next_attempt_at IS NULL AND last_failure_code IS NULL) OR "
            "(processing_state = 'retryable_failed' AND processed_at IS NULL AND "
            "next_attempt_at IS NOT NULL AND last_failure_code IS NOT NULL AND "
            "length(trim(last_failure_code)) > 0) OR "
            "(processing_state IN ('manual_review', 'dead_letter') AND "
            "processed_at IS NULL AND next_attempt_at IS NULL AND "
            "last_failure_code IS NOT NULL AND length(trim(last_failure_code)) > 0) OR "
            "(processing_state IN ('pending', 'processing') AND processed_at IS NULL AND "
            "next_attempt_at IS NULL AND last_failure_code IS NULL)",
            name="ck_inbound_events_processing_bundle",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_inbound_events_workspace_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workspace_id",
            "environment",
            "provider",
            "provider_account_reference",
            "provider_event_id",
            name="uq_inbound_events_external_identity",
        ),
        sa.UniqueConstraint(
            "workspace_id",
            "environment",
            "provider",
            "provider_account_reference",
            "id",
            name="uq_inbound_events_scope_id",
        ),
    )
    op.create_index(
        "ix_inbound_events_workspace_processing_due",
        "inbound_events",
        ["workspace_id", "environment", "processing_state", "next_attempt_at"],
        unique=False,
    )
    op.create_index(
        "ix_inbound_events_workspace_received_at",
        "inbound_events",
        ["workspace_id", "environment", "received_at"],
        unique=False,
    )

    op.create_table(
        "inbound_messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("environment", sa.String(length=20), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("provider_account_reference", sa.String(length=255), nullable=False),
        sa.Column("inbound_event_id", sa.Integer(), nullable=False),
        sa.Column("provider_message_id", sa.String(length=255), nullable=False),
        sa.Column("channel", sa.String(length=50), nullable=False),
        sa.Column("sender_external_id", sa.String(length=255), nullable=False),
        sa.Column("sender_identity_normalization_version", sa.String(length=50), nullable=True),
        sa.Column("message_type", sa.String(length=50), nullable=False),
        sa.Column("provider_occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ordering_key", sa.String(length=255), nullable=True),
        sa.Column("provider_sequence", sa.String(length=255), nullable=True),
        sa.Column("content_reference", sa.String(length=500), nullable=True),
        sa.Column("content_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("processing_state", sa.String(length=30), nullable=False),
        sa.Column("processing_version", sa.String(length=50), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reply_to_provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "environment IN ('development', 'staging', 'production')",
            name="ck_inbound_messages_environment",
        ),
        sa.CheckConstraint(
            "length(trim(provider)) > 0",
            name="ck_inbound_messages_provider_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(provider_account_reference)) > 0",
            name="ck_inbound_messages_account_reference_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(provider_message_id)) > 0",
            name="ck_inbound_messages_provider_message_id_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(channel)) > 0",
            name="ck_inbound_messages_channel_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(sender_external_id)) > 0",
            name="ck_inbound_messages_sender_external_id_not_blank",
        ),
        sa.CheckConstraint(
            "sender_identity_normalization_version IS NULL OR "
            "length(trim(sender_identity_normalization_version)) > 0",
            name="ck_inbound_messages_sender_norm_version_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(message_type)) > 0",
            name="ck_inbound_messages_message_type_not_blank",
        ),
        sa.CheckConstraint(
            "ordering_key IS NULL OR length(trim(ordering_key)) > 0",
            name="ck_inbound_messages_ordering_key_not_blank",
        ),
        sa.CheckConstraint(
            "provider_sequence IS NULL OR length(trim(provider_sequence)) > 0",
            name="ck_inbound_messages_provider_sequence_not_blank",
        ),
        sa.CheckConstraint(
            "content_reference IS NULL OR length(trim(content_reference)) > 0",
            name="ck_inbound_messages_content_reference_not_blank",
        ),
        sa.CheckConstraint(
            "content_fingerprint IS NULL OR length(trim(content_fingerprint)) = 64",
            name="ck_inbound_messages_content_fingerprint_length",
        ),
        sa.CheckConstraint(
            f"processing_state IN ({PROCESSING_STATES})",
            name="ck_inbound_messages_processing_state",
        ),
        sa.CheckConstraint(
            "length(trim(processing_version)) > 0",
            name="ck_inbound_messages_processing_version_not_blank",
        ),
        sa.CheckConstraint(
            "(processing_state = 'processed' AND processed_at IS NOT NULL) OR "
            "(processing_state != 'processed' AND processed_at IS NULL)",
            name="ck_inbound_messages_processing_bundle",
        ),
        sa.CheckConstraint(
            "reply_to_provider_message_id IS NULL OR "
            "length(trim(reply_to_provider_message_id)) > 0",
            name="ck_inbound_messages_reply_to_not_blank",
        ),
        sa.ForeignKeyConstraint(
            [
                "workspace_id",
                "environment",
                "provider",
                "provider_account_reference",
                "inbound_event_id",
            ],
            [
                "inbound_events.workspace_id",
                "inbound_events.environment",
                "inbound_events.provider",
                "inbound_events.provider_account_reference",
                "inbound_events.id",
            ],
            name="fk_inbound_messages_scoped_event",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workspace_id",
            "environment",
            "provider",
            "provider_account_reference",
            "provider_message_id",
            name="uq_inbound_messages_external_identity",
        ),
    )
    op.create_index(
        "ix_inbound_messages_event_id",
        "inbound_messages",
        ["inbound_event_id"],
        unique=False,
    )
    op.create_index(
        "ix_inbound_messages_workspace_processing",
        "inbound_messages",
        ["workspace_id", "environment", "processing_state"],
        unique=False,
    )
    op.create_index(
        "ix_inbound_messages_workspace_received_at",
        "inbound_messages",
        ["workspace_id", "environment", "received_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_inbound_messages_workspace_received_at", table_name="inbound_messages")
    op.drop_index("ix_inbound_messages_workspace_processing", table_name="inbound_messages")
    op.drop_index("ix_inbound_messages_event_id", table_name="inbound_messages")
    op.drop_table("inbound_messages")

    op.drop_index("ix_inbound_events_workspace_received_at", table_name="inbound_events")
    op.drop_index("ix_inbound_events_workspace_processing_due", table_name="inbound_events")
    op.drop_table("inbound_events")
