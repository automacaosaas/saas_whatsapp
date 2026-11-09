"""Ids de empresa e de conta que nunca se repetem no SQLite (AUTOINCREMENT)."""

from alembic import op


revision = "0023_ids_never_reused"
down_revision = "0022_mira_foundation"
branch_labels = None
depends_on = None

# Sem AUTOINCREMENT, o SQLite devolve o maior id apagado ao próximo cadastro: o que ainda estivesse preso a ele
# (um carrossel gravado no meio da exclusão, um limite de uso em memória) passaria para outra empresa.
# No PostgreSQL as sequências já nunca repetem ids, então nada muda lá.
TABLES = ("workspaces", "accounts")


def _recreate(autoincrement: bool) -> None:
    if op.get_bind().dialect.name != "sqlite":
        return
    # O SQLite não altera isso no lugar: a tabela é recriada com os mesmos dados, índices e restrições.
    for table in TABLES:
        with op.batch_alter_table(table, recreate="always", table_kwargs={"sqlite_autoincrement": autoincrement}):
            pass


def upgrade() -> None:
    _recreate(True)


def downgrade() -> None:
    _recreate(False)
