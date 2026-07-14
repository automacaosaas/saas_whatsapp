from alembic import op
import sqlalchemy as sa


revision = "0004_pending_reminders_multiturn"
down_revision = "0003_pending_reminders"
branch_labels = None
depends_on = None


def _pending_reminder_backfill_sql(dialect_name: str) -> str:
    if dialect_name == "postgresql":
        pending_date_expression = "CAST(remind_at AS DATE)"
        pending_time_expression = "TO_CHAR(remind_at, 'HH24:MI')"
    else:
        pending_date_expression = "date(remind_at)"
        pending_time_expression = "strftime('%H:%M', remind_at)"

    return f"""
        UPDATE pending_reminders
        SET
            pending_date = {pending_date_expression},
            pending_time = {pending_time_expression},
            state = 'awaiting_confirmation'
        WHERE remind_at IS NOT NULL
        """


def upgrade() -> None:
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    existing_columns = {column["name"] for column in inspector.get_columns("pending_reminders")}

    if "pending_date" not in existing_columns:
        op.add_column("pending_reminders", sa.Column("pending_date", sa.Date(), nullable=True))
    if "pending_time" not in existing_columns:
        op.add_column("pending_reminders", sa.Column("pending_time", sa.String(length=5), nullable=True))
    if "state" not in existing_columns:
        op.add_column(
            "pending_reminders",
            sa.Column(
                "state",
                sa.String(length=50),
                nullable=False,
                server_default="awaiting_confirmation",
            ),
        )

    op.execute(_pending_reminder_backfill_sql(connection.dialect.name))

    if connection.dialect.name != "sqlite":
        op.alter_column("pending_reminders", "state", server_default=None)


def downgrade() -> None:
    op.drop_column("pending_reminders", "state")
    op.drop_column("pending_reminders", "pending_time")
    op.drop_column("pending_reminders", "pending_date")
