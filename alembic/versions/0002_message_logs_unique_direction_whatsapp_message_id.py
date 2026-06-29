from alembic import op


revision = "0002_message_logs_unique_direction_whatsapp_message_id"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "uq_message_logs_direction_whatsapp_message_id",
        "message_logs",
        ["direction", "whatsapp_message_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "uq_message_logs_direction_whatsapp_message_id",
        table_name="message_logs",
    )
