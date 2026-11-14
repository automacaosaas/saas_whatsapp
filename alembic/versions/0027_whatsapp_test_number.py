"""O número de teste do WhatsApp (docs/WHATSAPP_TESTE.md): o webhook multiempresa, as conversas com clientes e a
contagem de mensagens.

- `whatsapp_accounts`: o número (`phone_number_id` da Meta) de cada empresa; um número numa empresa só. Sem token.
- `whatsapp_events`: cada aviso da Meta guardado uma vez (chave pelos ids dela), para responder 200 na hora e
  processar depois.
- `customer_conversations` e `customer_messages`: as conversas da empresa com os clientes dela e cada mensagem (o texto
  do cliente é dado de fora; áudio guarda só a transcrição).
- `message_usage_daily`: as contagens por empresa, dia de São Paulo e canal (só números).
- `mira_actions.origin` ganha `whatsapp` (o cartão da resposta ao cliente). No SQLite a tabela é recriada (modo batch),
  como na 0025.

Toda tabela nova leva AUTOINCREMENT no SQLite (os ids nunca voltam, como a 0023). O downgrade apaga as tabelas novas e
os cartões de origem `whatsapp` (o esquema 0026 não sabe guardá-los) e volta a regra antiga da origem.
"""

from alembic import op
import sqlalchemy as sa


revision = "0027_whatsapp_test_number"
down_revision = "0026_workspace_spend"
branch_labels = None
depends_on = None

# As mesmas listas dos modelos (app/models/whatsapp_account.py, customer_conversation.py, message_usage.py,
# mira_action.py).
ORIGINS_0026 = "origin IN ('chat', 'sleep', 'document', 'review')"
ORIGINS_0027 = "origin IN ('chat', 'sleep', 'document', 'review', 'whatsapp')"
COUNTERS = (
    "received_count",
    "sent_count",
    "simulated_count",
    "template_count",
    "delivered_count",
    "read_count",
    "failed_count",
    "billable_count",
    "free_count",
)
TABLE_KWARGS = {"sqlite_autoincrement": True}


def _timestamp(name: str, nullable: bool = False) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def _workspace_fk(table: str, nullable: bool = False) -> sa.Column:
    return sa.Column(
        "workspace_id",
        sa.Integer(),
        sa.ForeignKey("workspaces.id", name=f"fk_{table}_workspace_id_workspaces"),
        nullable=nullable,
    )


def _create_whatsapp_tables() -> None:
    op.create_table(
        "whatsapp_accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        _workspace_fk("whatsapp_accounts"),
        sa.Column("phone_number_id", sa.String(length=40), nullable=False),
        sa.Column("waba_id", sa.String(length=40), nullable=True),
        sa.Column("display_phone_last4", sa.String(length=4), nullable=True),
        sa.Column("mode", sa.String(length=10), nullable=False, server_default="test"),
        sa.Column("credential_source", sa.String(length=10), nullable=False, server_default="env"),
        sa.Column("status", sa.String(length=12), nullable=False, server_default="active"),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        sa.UniqueConstraint("phone_number_id", name="uq_whatsapp_accounts_phone_number_id"),
        sa.UniqueConstraint("workspace_id", name="uq_whatsapp_accounts_workspace_id"),
        sa.CheckConstraint("mode IN ('test', 'live')", name="ck_whatsapp_accounts_mode"),
        sa.CheckConstraint("credential_source IN ('env')", name="ck_whatsapp_accounts_credential_source"),
        sa.CheckConstraint("status IN ('active', 'disabled')", name="ck_whatsapp_accounts_status"),
        sa.CheckConstraint("TRIM(phone_number_id) <> ''", name="ck_whatsapp_accounts_phone_number_id_not_blank"),
        **TABLE_KWARGS,
    )

    op.create_table(
        "whatsapp_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dedupe_key", sa.String(length=160), nullable=False),
        sa.Column("field", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("state", sa.String(length=12), nullable=False, server_default="pending"),
        sa.Column("phone_number_id", sa.String(length=40), nullable=True),
        sa.Column(
            "whatsapp_account_id",
            sa.Integer(),
            sa.ForeignKey(
                "whatsapp_accounts.id",
                name="fk_whatsapp_events_whatsapp_account_id_whatsapp_accounts",
                ondelete="SET NULL",
            ),
            nullable=True,
        ),
        _workspace_fk("whatsapp_events", nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("error", sa.String(length=80), nullable=True),
        _timestamp("received_at"),
        _timestamp("processed_at", nullable=True),
        sa.UniqueConstraint("dedupe_key", name="uq_whatsapp_events_dedupe_key"),
        sa.CheckConstraint("kind IN ('message', 'status', 'other')", name="ck_whatsapp_events_kind"),
        sa.CheckConstraint(
            "state IN ('pending', 'processing', 'done', 'ignored', 'failed')", name="ck_whatsapp_events_state"
        ),
        **TABLE_KWARGS,
    )
    op.create_index("ix_whatsapp_events_state_received", "whatsapp_events", ["state", "received_at"])
    op.create_index("ix_whatsapp_events_workspace_id", "whatsapp_events", ["workspace_id"])


def _create_customer_tables() -> None:
    op.create_table(
        "customer_conversations",
        sa.Column("id", sa.Integer(), primary_key=True),
        _workspace_fk("customer_conversations"),
        sa.Column(
            "whatsapp_account_id",
            sa.Integer(),
            sa.ForeignKey(
                "whatsapp_accounts.id", name="fk_customer_conversations_whatsapp_account_id_whatsapp_accounts"
            ),
            nullable=False,
        ),
        sa.Column("channel", sa.String(length=20), nullable=False, server_default="whatsapp"),
        sa.Column("customer_phone", sa.String(length=32), nullable=False),
        sa.Column("customer_name", sa.String(length=80), nullable=True),
        sa.Column(
            "owner_thread_id",
            sa.String(length=36),
            sa.ForeignKey(
                "agent_threads.id",
                name="fk_customer_conversations_owner_thread_id_agent_threads",
                ondelete="SET NULL",
            ),
            nullable=True,
        ),
        _timestamp("last_customer_message_at", nullable=True),
        _timestamp("last_standby_at", nullable=True),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        sa.UniqueConstraint(
            "workspace_id", "channel", "customer_phone", name="uq_customer_conversations_workspace_channel_phone"
        ),
        sa.CheckConstraint("channel IN ('whatsapp')", name="ck_customer_conversations_channel"),
        **TABLE_KWARGS,
    )
    op.create_index(
        "ix_customer_conversations_workspace_updated", "customer_conversations", ["workspace_id", "updated_at"]
    )

    op.create_table(
        "customer_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        _workspace_fk("customer_messages"),
        sa.Column(
            "conversation_id",
            sa.Integer(),
            sa.ForeignKey(
                "customer_conversations.id",
                name="fk_customer_messages_conversation_id_customer_conversations",
                ondelete="CASCADE",
            ),
            nullable=False,
        ),
        sa.Column("direction", sa.String(length=3), nullable=False),
        sa.Column("sender", sa.String(length=10), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("route", sa.String(length=10), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("media_seconds", sa.Integer(), nullable=True),
        sa.Column("template_name", sa.String(length=80), nullable=True),
        sa.Column("provider_message_id", sa.String(length=160), nullable=True),
        sa.Column("status", sa.String(length=12), nullable=False),
        _timestamp("status_at", nullable=True),
        sa.Column("error_code", sa.String(length=40), nullable=True),
        sa.Column("billable", sa.Boolean(), nullable=True),
        sa.Column("pricing_category", sa.String(length=40), nullable=True),
        sa.Column(
            "action_id",
            sa.String(length=36),
            sa.ForeignKey("mira_actions.id", name="fk_customer_messages_action_id_mira_actions", ondelete="SET NULL"),
            nullable=True,
        ),
        _timestamp("created_at"),
        sa.UniqueConstraint("provider_message_id", name="uq_customer_messages_provider_message_id"),
        sa.UniqueConstraint("action_id", name="uq_customer_messages_action_id"),
        sa.CheckConstraint("direction IN ('in', 'out')", name="ck_customer_messages_direction"),
        sa.CheckConstraint("sender IN ('customer', 'luvela', 'owner')", name="ck_customer_messages_sender"),
        sa.CheckConstraint("kind IN ('text', 'audio', 'template', 'other')", name="ck_customer_messages_kind"),
        sa.CheckConstraint("route IN ('messages', 'standby', 'api')", name="ck_customer_messages_route"),
        sa.CheckConstraint(
            "status IN ('received', 'sending', 'simulated', 'accepted', 'sent', 'delivered', 'read', 'failed')",
            name="ck_customer_messages_status",
        ),
        sa.CheckConstraint(
            "(direction = 'in' AND sender = 'customer') OR (direction = 'out' AND sender IN ('luvela', 'owner'))",
            name="ck_customer_messages_direction_sender",
        ),
        **TABLE_KWARGS,
    )
    op.create_index(
        "ix_customer_messages_conversation_created", "customer_messages", ["conversation_id", "created_at"]
    )
    op.create_index(
        "ix_customer_messages_workspace_direction_created",
        "customer_messages",
        ["workspace_id", "direction", "created_at"],
    )

    op.create_table(
        "message_usage_daily",
        sa.Column("id", sa.Integer(), primary_key=True),
        _workspace_fk("message_usage_daily"),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("channel", sa.String(length=20), nullable=False),
        *[sa.Column(name, sa.Integer(), nullable=False, server_default="0") for name in COUNTERS],
        _timestamp("updated_at"),
        sa.UniqueConstraint("workspace_id", "day", "channel", name="uq_message_usage_daily_workspace_day_channel"),
        sa.CheckConstraint("channel IN ('whatsapp')", name="ck_message_usage_daily_channel"),
        **TABLE_KWARGS,
    )


def _replace_origin_check(condition: str) -> None:
    # No SQLite a regra só muda recriando a tabela (modo batch), com os mesmos dados, índices e chaves.
    with op.batch_alter_table("mira_actions") as batch_op:
        batch_op.drop_constraint("ck_mira_actions_origin", type_="check")
        batch_op.create_check_constraint("ck_mira_actions_origin", condition)


def upgrade() -> None:
    _create_whatsapp_tables()
    _create_customer_tables()
    _replace_origin_check(ORIGINS_0027)


def downgrade() -> None:
    op.drop_table("message_usage_daily")
    op.drop_index("ix_customer_messages_workspace_direction_created", table_name="customer_messages")
    op.drop_index("ix_customer_messages_conversation_created", table_name="customer_messages")
    op.drop_table("customer_messages")
    op.drop_index("ix_customer_conversations_workspace_updated", table_name="customer_conversations")
    op.drop_table("customer_conversations")
    op.drop_index("ix_whatsapp_events_workspace_id", table_name="whatsapp_events")
    op.drop_index("ix_whatsapp_events_state_received", table_name="whatsapp_events")
    op.drop_table("whatsapp_events")
    op.drop_table("whatsapp_accounts")
    # Os cartões das respostas ao cliente não cabem na regra antiga (nem fazem sentido sem as conversas).
    op.execute("DELETE FROM mira_actions WHERE origin = 'whatsapp'")
    _replace_origin_check(ORIGINS_0026)
