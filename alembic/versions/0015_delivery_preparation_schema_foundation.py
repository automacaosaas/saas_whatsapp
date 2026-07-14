from alembic import op
import sqlalchemy as sa


revision = "0015_delivery_preparation_schema_foundation"
down_revision = "0014_channel_policy_rule_foundation"
branch_labels = None
depends_on = None


def _count(statement: str) -> int:
    return int(op.get_bind().execute(sa.text(statement)).scalar_one())


def _fail_if(statement: str, message: str) -> None:
    conflict_count = _count(statement)
    if conflict_count:
        raise RuntimeError(f"{message} Conflicting rows: {conflict_count}.")


def _validate_upgrade_data() -> None:
    _fail_if(
        """
        SELECT COUNT(*)
        FROM reminder_jobs AS job
        LEFT JOIN outbound_messages AS outbound ON outbound.id = job.outbound_message_id
        WHERE job.outbound_message_id IS NOT NULL AND outbound.id IS NULL
        """,
        "Cannot backfill delivery preparation schema: reminder job references a missing outbound message.",
    )
    _fail_if(
        """
        SELECT COUNT(*)
        FROM (
            SELECT outbound_message_id
            FROM reminder_jobs
            WHERE outbound_message_id IS NOT NULL
            GROUP BY outbound_message_id
            HAVING COUNT(*) > 1
        ) AS duplicate_outbound_links
        """,
        "Cannot backfill delivery preparation schema: more than one reminder job references the same outbound message.",
    )
    _fail_if(
        """
        SELECT COUNT(*)
        FROM reminder_jobs
        WHERE (locked_at IS NULL AND locked_by IS NOT NULL)
           OR (locked_at IS NOT NULL AND locked_by IS NULL)
           OR (locked_by IS NOT NULL AND length(trim(locked_by)) = 0)
        """,
        "Cannot add lease foundation: legacy lock metadata is partial or blank.",
    )
    _fail_if(
        """
        SELECT COUNT(*)
        FROM reminder_jobs
        WHERE attempt_count IS NULL
          AND (
              locked_at IS NOT NULL
              OR last_attempt_at IS NOT NULL
              OR failure_reason IS NOT NULL
              OR outbound_message_id IS NOT NULL
          )
        """,
        "Cannot backfill attempt_count: legacy processing evidence prevents a deterministic zero value.",
    )
    _fail_if(
        "SELECT COUNT(*) FROM reminder_jobs WHERE attempt_count IS NOT NULL AND attempt_count < 0",
        "Cannot add attempt constraints: a reminder job has a negative attempt_count.",
    )
    _fail_if(
        "SELECT COUNT(*) FROM reminder_jobs WHERE max_attempts IS NOT NULL AND max_attempts <= 0",
        "Cannot add attempt constraints: a reminder job has a non-positive max_attempts.",
    )


def _backfill_upgrade_data() -> None:
    op.execute(
        sa.text(
            """
            UPDATE reminder_jobs
            SET attempt_count = 0
            WHERE attempt_count IS NULL
              AND locked_at IS NULL
              AND last_attempt_at IS NULL
              AND failure_reason IS NULL
              AND outbound_message_id IS NULL
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE reminder_jobs
            SET max_attempts = (
                SELECT rule.max_attempts
                FROM reminder_rules AS rule
                WHERE rule.id = reminder_jobs.reminder_rule_id
            )
            WHERE max_attempts IS NULL
              AND EXISTS (
                  SELECT 1
                  FROM reminder_rules AS rule
                  WHERE rule.id = reminder_jobs.reminder_rule_id
                    AND rule.max_attempts > 0
              )
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE outbound_messages
            SET destination = phone_number
            WHERE destination IS NULL
              AND phone_number IS NOT NULL
              AND length(trim(phone_number)) > 0
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE outbound_messages
            SET reminder_job_id = (
                    SELECT job.id
                    FROM reminder_jobs AS job
                    WHERE job.outbound_message_id = outbound_messages.id
                ),
                workspace_id = (
                    SELECT job.workspace_id
                    FROM reminder_jobs AS job
                    WHERE job.outbound_message_id = outbound_messages.id
                )
            WHERE EXISTS (
                SELECT 1
                FROM reminder_jobs AS job
                WHERE job.outbound_message_id = outbound_messages.id
            )
            """
        )
    )


def upgrade() -> None:
    _validate_upgrade_data()

    with op.batch_alter_table("reminder_jobs") as batch_op:
        batch_op.add_column(sa.Column("environment", sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column("lock_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("lock_token", sa.String(length=255), nullable=True))
        batch_op.create_check_constraint(
            "ck_reminder_jobs_environment",
            "environment IS NULL OR environment IN ('development', 'staging', 'production')",
        )
        batch_op.create_check_constraint(
            "ck_reminder_jobs_attempt_count_non_negative",
            "attempt_count IS NULL OR attempt_count >= 0",
        )
        batch_op.create_check_constraint(
            "ck_reminder_jobs_max_attempts_positive",
            "max_attempts IS NULL OR max_attempts > 0",
        )
        batch_op.create_check_constraint(
            "ck_reminder_jobs_lease_transition",
            "(locked_at IS NULL AND locked_by IS NULL AND lock_expires_at IS NULL AND lock_token IS NULL) OR "
            "(locked_at IS NOT NULL AND locked_by IS NOT NULL AND length(trim(locked_by)) > 0 AND "
            "((lock_expires_at IS NULL AND lock_token IS NULL) OR "
            "(lock_expires_at IS NOT NULL AND lock_token IS NOT NULL AND length(trim(lock_token)) > 0 "
            "AND lock_expires_at > locked_at)))",
        )
        batch_op.create_unique_constraint(
            "uq_reminder_jobs_workspace_id_id",
            ["workspace_id", "id"],
        )

    op.create_index(
        "ix_reminder_jobs_workspace_status_schedule_retry",
        "reminder_jobs",
        ["workspace_id", "status", "scheduled_for", "next_attempt_at"],
        unique=False,
    )
    op.create_index(
        "ix_reminder_jobs_workspace_status_lock_expires",
        "reminder_jobs",
        ["workspace_id", "status", "lock_expires_at"],
        unique=False,
    )

    with op.batch_alter_table("outbound_messages") as batch_op:
        batch_op.add_column(sa.Column("workspace_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("reminder_job_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("destination", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("environment", sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column("purpose", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("provider", sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column("provider_account_reference", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("provider_route_key", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("eligibility_evaluated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column("phone_number", existing_type=sa.String(length=50), nullable=True)
        batch_op.create_foreign_key(
            "fk_outbound_messages_workspace_id_workspaces",
            "workspaces",
            ["workspace_id"],
            ["id"],
        )
        batch_op.create_foreign_key(
            "fk_outbound_messages_workspace_reminder_job",
            "reminder_jobs",
            ["workspace_id", "reminder_job_id"],
            ["workspace_id", "id"],
        )
        batch_op.create_unique_constraint(
            "uq_outbound_messages_reminder_job_id",
            ["reminder_job_id"],
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_environment",
            "environment IS NULL OR environment IN ('development', 'staging', 'production')",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_purpose",
            "purpose IS NULL OR purpose IN ('appointment_reminder', 'appointment_confirmation', 'reschedule', "
            "'follow_up', 'marketing_campaign', 'authentication')",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_provider",
            "provider IS NULL OR provider IN ('meta', 'twilio', 'sendgrid', 'internal', 'other')",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_job_workspace",
            "reminder_job_id IS NULL OR workspace_id IS NOT NULL",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_destination_not_blank",
            "destination IS NULL OR length(trim(destination)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_provider_account_reference_not_blank",
            "provider_account_reference IS NULL OR length(trim(provider_account_reference)) > 0",
        )
        batch_op.create_check_constraint(
            "ck_outbound_messages_provider_route_key_not_blank",
            "provider_route_key IS NULL OR length(trim(provider_route_key)) > 0",
        )

    op.create_index(
        "ix_outbound_messages_workspace_id",
        "outbound_messages",
        ["workspace_id"],
        unique=False,
    )
    op.create_index(
        "ix_outbound_messages_workspace_status_next_attempt",
        "outbound_messages",
        ["workspace_id", "status", "next_attempt_at"],
        unique=False,
    )

    _backfill_upgrade_data()


def _validate_and_backfill_downgrade_data() -> None:
    _fail_if(
        """
        SELECT COUNT(*)
        FROM outbound_messages
        WHERE reminder_job_id IS NOT NULL
          AND (user_id IS NULL OR phone_number IS NULL)
        """,
        "Cannot downgrade delivery preparation schema: a job outbox lacks legacy user_id or phone_number.",
    )
    _fail_if(
        """
        SELECT COUNT(*)
        FROM outbound_messages AS outbound
        JOIN reminder_jobs AS job ON job.id = outbound.reminder_job_id
        WHERE outbound.reminder_job_id IS NOT NULL
          AND job.outbound_message_id IS NOT NULL
          AND job.outbound_message_id <> outbound.id
        """,
        "Cannot downgrade delivery preparation schema: canonical and legacy job/outbox links diverge.",
    )
    op.execute(
        sa.text(
            """
            UPDATE reminder_jobs
            SET outbound_message_id = (
                SELECT outbound.id
                FROM outbound_messages AS outbound
                WHERE outbound.reminder_job_id = reminder_jobs.id
            )
            WHERE outbound_message_id IS NULL
              AND EXISTS (
                  SELECT 1
                  FROM outbound_messages AS outbound
                  WHERE outbound.reminder_job_id = reminder_jobs.id
              )
            """
        )
    )


def downgrade() -> None:
    _validate_and_backfill_downgrade_data()

    op.drop_index("ix_outbound_messages_workspace_status_next_attempt", table_name="outbound_messages")
    op.drop_index("ix_outbound_messages_workspace_id", table_name="outbound_messages")

    with op.batch_alter_table("outbound_messages") as batch_op:
        batch_op.drop_constraint("ck_outbound_messages_provider_route_key_not_blank", type_="check")
        batch_op.drop_constraint("ck_outbound_messages_provider_account_reference_not_blank", type_="check")
        batch_op.drop_constraint("ck_outbound_messages_destination_not_blank", type_="check")
        batch_op.drop_constraint("ck_outbound_messages_job_workspace", type_="check")
        batch_op.drop_constraint("ck_outbound_messages_provider", type_="check")
        batch_op.drop_constraint("ck_outbound_messages_purpose", type_="check")
        batch_op.drop_constraint("ck_outbound_messages_environment", type_="check")
        batch_op.drop_constraint("uq_outbound_messages_reminder_job_id", type_="unique")
        batch_op.drop_constraint("fk_outbound_messages_workspace_reminder_job", type_="foreignkey")
        batch_op.drop_constraint("fk_outbound_messages_workspace_id_workspaces", type_="foreignkey")
        batch_op.alter_column("phone_number", existing_type=sa.String(length=50), nullable=False)
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=False)
        batch_op.drop_column("eligibility_evaluated_at")
        batch_op.drop_column("provider_route_key")
        batch_op.drop_column("provider_account_reference")
        batch_op.drop_column("provider")
        batch_op.drop_column("purpose")
        batch_op.drop_column("environment")
        batch_op.drop_column("destination")
        batch_op.drop_column("reminder_job_id")
        batch_op.drop_column("workspace_id")

    op.drop_index("ix_reminder_jobs_workspace_status_lock_expires", table_name="reminder_jobs")
    op.drop_index("ix_reminder_jobs_workspace_status_schedule_retry", table_name="reminder_jobs")

    with op.batch_alter_table("reminder_jobs") as batch_op:
        batch_op.drop_constraint("uq_reminder_jobs_workspace_id_id", type_="unique")
        batch_op.drop_constraint("ck_reminder_jobs_lease_transition", type_="check")
        batch_op.drop_constraint("ck_reminder_jobs_max_attempts_positive", type_="check")
        batch_op.drop_constraint("ck_reminder_jobs_attempt_count_non_negative", type_="check")
        batch_op.drop_constraint("ck_reminder_jobs_environment", type_="check")
        batch_op.drop_column("lock_token")
        batch_op.drop_column("lock_expires_at")
        batch_op.drop_column("environment")
