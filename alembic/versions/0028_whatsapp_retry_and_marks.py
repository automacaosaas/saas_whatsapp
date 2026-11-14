"""As novas tentativas dos avisos da Meta e as marcas das mensagens dos clientes (docs/WHATSAPP_TESTE.md).

- `whatsapp_events.attempts` e `claimed_at`: quantas vezes um trabalhador pegou o aviso e quando pegou da última vez.
  Um erro passageiro devolve o aviso para `pending` (até 5 tentativas) e um aviso preso em `processing` (o processo
  caiu no meio) volta para a fila depois de um tempo, em vez de sumir.
- `customer_messages.owner_notified_at`: quando o passo do dono (o cartão, a nota ou o aviso do standby) terminou para
  uma mensagem de entrada. Nulo quer dizer "guardada, mas o dono ainda não soube": o reprocessamento continua dali sem
  guardar, contar nem ouvir de novo. O que já estava guardado ganha a hora em que chegou (o passo já tinha acontecido).
- `customer_messages.phone_number_id`: o número da EMPRESA que recebeu ou mandou a mensagem, para a Luvela se apresentar
  como IA na primeira resposta que sai de cada número. O que já estava guardado ganha o número da conta da conversa.

Só colunas novas (ALTER TABLE direto, como a 0026): as tabelas da 0027 não são recriadas, então o AUTOINCREMENT, as
regras nomeadas e os índices ficam como estão. O downgrade tira as quatro colunas; um novo upgrade as preenche de novo.
"""

from alembic import op
import sqlalchemy as sa


revision = "0028_whatsapp_retry_and_marks"
down_revision = "0027_whatsapp_test_number"
branch_labels = None
depends_on = None


def _add_columns() -> None:
    op.add_column("whatsapp_events", sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("whatsapp_events", sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("customer_messages", sa.Column("owner_notified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("customer_messages", sa.Column("phone_number_id", sa.String(length=40), nullable=True))


def _backfill() -> None:
    # Entrada já guardada: o passo do dono aconteceu junto, na hora em que chegou.
    op.execute("UPDATE customer_messages SET owner_notified_at = created_at WHERE direction = 'in'")
    # O número da empresa vem da conta ligada à conversa (subconsulta: vale no SQLite e no PostgreSQL).
    op.execute(
        """
        UPDATE customer_messages SET phone_number_id = (
            SELECT whatsapp_accounts.phone_number_id
            FROM customer_conversations
            JOIN whatsapp_accounts ON whatsapp_accounts.id = customer_conversations.whatsapp_account_id
            WHERE customer_conversations.id = customer_messages.conversation_id
        )
        """
    )


def upgrade() -> None:
    _add_columns()
    _backfill()


def downgrade() -> None:
    op.drop_column("customer_messages", "phone_number_id")
    op.drop_column("customer_messages", "owner_notified_at")
    op.drop_column("whatsapp_events", "claimed_at")
    op.drop_column("whatsapp_events", "attempts")
