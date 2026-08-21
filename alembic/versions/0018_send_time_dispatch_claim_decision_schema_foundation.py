from alembic import op
import sqlalchemy as sa


revision = "0018_send_time_dispatch_claim_decision_schema_foundation"
down_revision = "0017_template_rendering_provider_component_schema_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("outbound_messages") as batch_op:
        batch_op.create_unique_constraint(
            "uq_outbound_messages_workspace_id_id",
            ["workspace_id", "id"],
        )

    op.create_table(
        "outbound_dispatch_attempts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("outbound_message_id", sa.Integer(), nullable=False),
        sa.Column("attempt_id", sa.String(length=36), nullable=False),
        sa.Column("provider_request_id", sa.String(length=255), nullable=False),
        sa.Column("dispatch_owner", sa.String(length=255), nullable=False),
        sa.Column("dispatch_token", sa.String(length=36), nullable=False),
        sa.Column("dispatch_locked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dispatch_lock_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claim_status", sa.String(length=20), nullable=False),
        sa.Column("claim_ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claim_end_reason", sa.String(length=100), nullable=True),
        sa.Column("revalidation_decision", sa.String(length=20), nullable=True),
        sa.Column("revalidation_primary_reason", sa.String(length=100), nullable=True),
        sa.Column("revalidation_reason_codes", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("revalidation_evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revalidation_valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revalidation_retryable", sa.Boolean(), nullable=True),
        sa.Column("provider_outcome", sa.String(length=20), nullable=False),
        sa.Column("provider_invoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("provider_outcome_recorded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("provider_reason_code", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "length(trim(attempt_id)) = 36",
            name="ck_outbound_dispatch_attempts_attempt_id_length",
        ),
        sa.CheckConstraint(
            "length(trim(provider_request_id)) > 0",
            name="ck_outbound_dispatch_attempts_request_id_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(dispatch_owner)) > 0",
            name="ck_outbound_dispatch_attempts_owner_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(dispatch_token)) = 36",
            name="ck_outbound_dispatch_attempts_token_length",
        ),
        sa.CheckConstraint(
            "dispatch_lock_expires_at > dispatch_locked_at",
            name="ck_outbound_dispatch_attempts_lease_window",
        ),
        sa.CheckConstraint(
            "claim_status IN ('active', 'released', 'lost')",
            name="ck_outbound_dispatch_attempts_claim_status",
        ),
        sa.CheckConstraint(
            "(claim_status = 'active' AND claim_ended_at IS NULL AND claim_end_reason IS NULL) OR "
            "(claim_status IN ('released', 'lost') AND claim_ended_at IS NOT NULL AND "
            "claim_end_reason IS NOT NULL AND length(trim(claim_end_reason)) > 0 AND "
            "claim_ended_at >= dispatch_locked_at)",
            name="ck_outbound_dispatch_attempts_claim_end_bundle",
        ),
        sa.CheckConstraint(
            "(revalidation_decision IS NULL AND revalidation_primary_reason IS NULL AND "
            "revalidation_reason_codes IS NULL AND revalidation_evaluated_at IS NULL AND "
            "revalidation_valid_until IS NULL AND revalidation_retryable IS NULL) OR "
            "(revalidation_decision IN ('passed', 'blocked', 'indeterminate') AND "
            "revalidation_primary_reason IS NOT NULL AND "
            "length(trim(revalidation_primary_reason)) > 0 AND "
            "revalidation_reason_codes IS NOT NULL AND revalidation_evaluated_at IS NOT NULL AND "
            "revalidation_valid_until IS NOT NULL AND revalidation_retryable IS NOT NULL AND "
            "revalidation_valid_until > revalidation_evaluated_at)",
            name="ck_outbound_dispatch_attempts_revalidation_bundle",
        ),
        sa.CheckConstraint(
            "provider_outcome IN ('not_started', 'in_flight', 'accepted', 'rejected', 'unknown')",
            name="ck_outbound_dispatch_attempts_provider_outcome",
        ),
        sa.CheckConstraint(
            "(provider_outcome = 'not_started' AND provider_invoked_at IS NULL AND "
            "provider_outcome_recorded_at IS NULL AND provider_message_id IS NULL AND "
            "provider_reason_code IS NULL) OR "
            "(provider_outcome = 'in_flight' AND provider_invoked_at IS NOT NULL AND "
            "provider_outcome_recorded_at IS NULL AND provider_message_id IS NULL AND "
            "provider_reason_code IS NULL) OR "
            "(provider_outcome = 'accepted' AND provider_invoked_at IS NOT NULL AND "
            "provider_outcome_recorded_at IS NOT NULL AND provider_message_id IS NOT NULL AND "
            "length(trim(provider_message_id)) > 0 AND provider_reason_code IS NULL) OR "
            "(provider_outcome IN ('rejected', 'unknown') AND provider_invoked_at IS NOT NULL AND "
            "provider_outcome_recorded_at IS NOT NULL AND provider_message_id IS NULL AND "
            "provider_reason_code IS NOT NULL AND length(trim(provider_reason_code)) > 0)",
            name="ck_outbound_dispatch_attempts_provider_outcome_bundle",
        ),
        sa.CheckConstraint(
            "provider_outcome = 'not_started' OR "
            "(revalidation_decision = 'passed' AND revalidation_valid_until IS NOT NULL AND "
            "provider_invoked_at IS NOT NULL AND provider_invoked_at <= revalidation_valid_until)",
            name="ck_outbound_dispatch_attempts_provider_requires_passed",
        ),
        sa.CheckConstraint(
            "claim_status != 'released' OR provider_outcome NOT IN ('in_flight', 'unknown')",
            name="ck_outbound_dispatch_attempts_release_resolved",
        ),
        sa.CheckConstraint(
            "claim_status != 'lost' OR provider_outcome IN ('in_flight', 'unknown')",
            name="ck_outbound_dispatch_attempts_lost_unresolved",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "outbound_message_id"],
            ["outbound_messages.workspace_id", "outbound_messages.id"],
            name="fk_dispatch_attempts_workspace_outbound",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("attempt_id", name="uq_outbound_dispatch_attempts_attempt_id"),
        sa.UniqueConstraint(
            "provider_request_id",
            name="uq_outbound_dispatch_attempts_provider_request_id",
        ),
        sa.UniqueConstraint(
            "dispatch_token",
            name="uq_outbound_dispatch_attempts_dispatch_token",
        ),
    )
    op.create_index(
        "uq_dispatch_attempts_unresolved_outbound",
        "outbound_dispatch_attempts",
        ["outbound_message_id"],
        unique=True,
        sqlite_where=sa.text("claim_status IN ('active', 'lost')"),
        postgresql_where=sa.text("claim_status IN ('active', 'lost')"),
    )
    op.create_index(
        "ix_dispatch_attempts_workspace_claim_lease",
        "outbound_dispatch_attempts",
        ["workspace_id", "claim_status", "dispatch_lock_expires_at"],
        unique=False,
    )
    op.create_index(
        "ix_dispatch_attempts_workspace_outbound",
        "outbound_dispatch_attempts",
        ["workspace_id", "outbound_message_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_dispatch_attempts_workspace_outbound",
        table_name="outbound_dispatch_attempts",
    )
    op.drop_index(
        "ix_dispatch_attempts_workspace_claim_lease",
        table_name="outbound_dispatch_attempts",
    )
    op.drop_index(
        "uq_dispatch_attempts_unresolved_outbound",
        table_name="outbound_dispatch_attempts",
    )
    op.drop_table("outbound_dispatch_attempts")

    with op.batch_alter_table("outbound_messages") as batch_op:
        batch_op.drop_constraint("uq_outbound_messages_workspace_id_id", type_="unique")
