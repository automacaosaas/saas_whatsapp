from alembic import op
import sqlalchemy as sa


revision = "0020_inbound_processing_claim_schema_foundation"
down_revision = "0019_inbound_event_message_schema_foundation"
branch_labels = None
depends_on = None


CLAIM_BUNDLE = (
    "(processing_locked_by IS NULL AND processing_lock_token IS NULL AND "
    "processing_locked_at IS NULL AND processing_lock_expires_at IS NULL AND "
    "processing_fence IS NULL AND last_attempt_at IS NULL AND "
    "max_attempts IS NULL AND processing_version IS NULL) OR "
    "(processing_fence IS NOT NULL AND max_attempts IS NOT NULL AND "
    "processing_version IS NOT NULL AND length(trim(processing_version)) > 0 AND "
    "attempt_count <= max_attempts AND "
    "((attempt_count = 0 AND processing_fence = 0 AND last_attempt_at IS NULL) OR "
    "(attempt_count > 0 AND processing_fence > 0 AND last_attempt_at IS NOT NULL)) AND "
    "((processing_state = 'processing' AND processing_locked_by IS NOT NULL AND "
    "processing_lock_token IS NOT NULL AND processing_locked_at IS NOT NULL AND "
    "processing_lock_expires_at IS NOT NULL) OR "
    "(processing_state != 'processing' AND processing_locked_by IS NULL AND "
    "processing_lock_token IS NULL AND processing_locked_at IS NULL AND "
    "processing_lock_expires_at IS NULL)))"
)


def upgrade() -> None:
    with op.batch_alter_table("inbound_events") as batch_op:
        batch_op.add_column(sa.Column("processing_locked_by", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("processing_lock_token", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("processing_locked_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("processing_lock_expires_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("processing_fence", sa.BigInteger(), nullable=True))
        batch_op.add_column(sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("max_attempts", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("processing_version", sa.String(length=50), nullable=True))
        batch_op.create_check_constraint(
            "ck_inbound_events_claim_owner_not_blank",
            "processing_locked_by IS NULL OR length(trim(processing_locked_by)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_inbound_events_claim_token_length",
            "processing_lock_token IS NULL OR length(trim(processing_lock_token)) = 36",
        )
        batch_op.create_check_constraint(
            "ck_inbound_events_claim_version_not_blank",
            "processing_version IS NULL OR length(trim(processing_version)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_inbound_events_claim_fence_nonnegative",
            "processing_fence IS NULL OR processing_fence >= 0",
        )
        batch_op.create_check_constraint(
            "ck_inbound_events_claim_max_attempts_positive",
            "max_attempts IS NULL OR max_attempts > 0",
        )
        batch_op.create_check_constraint(
            "ck_inbound_events_claim_attempt_limit",
            "max_attempts IS NULL OR attempt_count <= max_attempts",
        )
        batch_op.create_check_constraint(
            "ck_inbound_events_claim_lease_window",
            "(processing_locked_at IS NULL AND processing_lock_expires_at IS NULL) OR "
            "(processing_locked_at IS NOT NULL AND processing_lock_expires_at IS NOT NULL AND "
            "processing_lock_expires_at > processing_locked_at)",
        )
        batch_op.create_check_constraint(
            "ck_inbound_events_claim_bundle",
            CLAIM_BUNDLE,
        )

    op.create_index(
        "ix_inbound_events_workspace_claim_selection",
        "inbound_events",
        [
            "workspace_id",
            "environment",
            "processing_state",
            "next_attempt_at",
            "received_at",
            "id",
        ],
        unique=False,
    )
    op.create_index(
        "ix_inbound_events_workspace_claim_lease",
        "inbound_events",
        [
            "workspace_id",
            "environment",
            "processing_state",
            "processing_lock_expires_at",
        ],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_inbound_events_workspace_claim_lease", table_name="inbound_events")
    op.drop_index("ix_inbound_events_workspace_claim_selection", table_name="inbound_events")

    with op.batch_alter_table("inbound_events") as batch_op:
        batch_op.drop_constraint("ck_inbound_events_claim_bundle", type_="check")
        batch_op.drop_constraint("ck_inbound_events_claim_lease_window", type_="check")
        batch_op.drop_constraint("ck_inbound_events_claim_attempt_limit", type_="check")
        batch_op.drop_constraint("ck_inbound_events_claim_max_attempts_positive", type_="check")
        batch_op.drop_constraint("ck_inbound_events_claim_fence_nonnegative", type_="check")
        batch_op.drop_constraint("ck_inbound_events_claim_version_not_blank", type_="check")
        batch_op.drop_constraint("ck_inbound_events_claim_token_length", type_="check")
        batch_op.drop_constraint("ck_inbound_events_claim_owner_not_blank", type_="check")
        batch_op.drop_column("processing_version")
        batch_op.drop_column("max_attempts")
        batch_op.drop_column("last_attempt_at")
        batch_op.drop_column("processing_fence")
        batch_op.drop_column("processing_lock_expires_at")
        batch_op.drop_column("processing_locked_at")
        batch_op.drop_column("processing_lock_token")
        batch_op.drop_column("processing_locked_by")
