"""A lua do mês (spec "A lua do mês", §7.1): o uso de IA de cada empresa por gasto, contra o que o plano inclui.

- `workspace_spend_counters`: uma linha por empresa e mês de São Paulo ("AAAA-MM"), em micro-dólares internos: o que
  enche a lua (`counted` = chat + voice + documents + site), as reservas das chamadas em curso (`reserved` até
  `reserved_until`), o bônus do mês (pacotes, quando existirem) e uma coluna por categoria (`creation`, os carrosséis à
  parte; `customer`, o balde da Fase 2; `system`, o custo da Luvela que nunca enche a lua) e a cortesia das chamadas
  que falharam (`courtesy`: o que ficou por nossa conta no mês, já dentro de `system`). Sai com a conta.
- `workspaces.ai_allowance_micro_usd`: o valor incluído de uma empresa (contas da equipe, piloto); nulo, o do plano.
  ALTER TABLE direto (sem recriar `workspaces`: o AUTOINCREMENT da 0023 fica).

O preenchimento usa o que já está guardado, com os preços de 09/11/2026 congelados aqui (nunca o código do app):
- `ai_usage` (90 dias), pelo mês de São Paulo de cada linha (expressão de cada banco; São Paulo não tem horário de verão
  desde 2019, então UTC−3 vale para todas as linhas guardadas). Segundo plano, avaliações, falhas e o vigia vão para
  `system`; carrossel para `creation` (fora de `counted`); na conversa do dono, no "pensar a fundo" e nas notas, a
  gravação de 1 hora das camadas comuns é cobrada como leitura, e a diferença vai para `system`. A regra da primeira
  leitura do site não é refeita aqui (o preenchimento vê só o que já foi gasto). A regra da cortesia também não vale
  para trás: o que as chamadas que falharam já custaram (num pedido de alguém, em tarefa que enche a lua) continua em
  `system` e é anotado inteiro em `courtesy`; se já passou dos 5% do incluído, a próxima falha do mês já conta;
- a voz de `usage_counters` (`voice_seconds`): 5.600 micro-dólares por minuto (o Deepgram com as palavras da empresa),
  arredondado para cima.

O downgrade apaga a coluna e a tabela: o gasto continua em `ai_usage` (pelos 90 dias dele) e os segundos de voz em
`usage_counters`; um novo upgrade refaz os contadores a partir deles.
"""

from alembic import op
import sqlalchemy as sa


revision = "0026_workspace_spend"
down_revision = "0025_mira_ai_evolution"
branch_labels = None
depends_on = None

# A mesma lista do modelo (app/models/ai_usage.py, SPEND_MONEY_COLUMNS).
MONEY = (
    "counted_micro_usd",
    "reserved_micro_usd",
    "bonus_micro_usd",
    "chat_micro_usd",
    "voice_micro_usd",
    "documents_micro_usd",
    "site_micro_usd",
    "creation_micro_usd",
    "customer_micro_usd",
    "system_micro_usd",
    "courtesy_micro_usd",
)

# O mês de São Paulo de cada linha de ai_usage (created_at guardado em UTC).
PERIOD = {
    "sqlite": "strftime('%Y-%m', created_at, '-3 hours')",
    "postgresql": "to_char(created_at AT TIME ZONE 'America/Sao_Paulo', 'YYYY-MM')",
}
CATEGORY = """CASE
    WHEN origin <> 'request' OR outcome NOT IN ('ok', 'paused') THEN 'system'
    WHEN task IN ('owner_chat', 'deep_think', 'customer_reply') THEN 'chat'
    WHEN task = 'doc_extract' THEN 'documents'
    WHEN task = 'site_read' THEN 'site'
    WHEN task IN ('carousel', 'carousel_premium') THEN 'creation'
    ELSE 'system' END"""
# Micro-dólares por token: o preço da gravação de 1 hora menos o da leitura do cache (pricing.py, 09/11/2026).
PRICED = (
    "('claude-fable-5-1', 'claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5', 'claude-opus-5', "
    "'claude-opus-4-8', 'claude-sonnet-5')"
)
RATE = f"""CASE (CASE WHEN model_served IN {PRICED} THEN model_served ELSE model_requested END)
    WHEN 'claude-fable-5-1' THEN 19.75
    WHEN 'claude-opus-5-5' THEN 7.8
    WHEN 'claude-sonnet-5-5' THEN 3.9
    WHEN 'claude-haiku-5-5' THEN 0.19
    WHEN 'claude-opus-5' THEN 9.5
    WHEN 'claude-opus-4-8' THEN 9.5
    WHEN 'claude-sonnet-5' THEN 3.8
    ELSE 0 END"""
DISCOUNT = f"""CASE WHEN task IN ('owner_chat', 'deep_think', 'doc_extract') AND origin = 'request'
    THEN CAST(ROUND(cache_write_1h_tokens * {RATE}) AS BIGINT) ELSE 0 END"""
# Chamada que falhou num pedido de alguém, em tarefa que enche a lua: o medido dela é a cortesia já usada no mês.
FAILED = """CASE WHEN origin = 'request' AND outcome NOT IN ('ok', 'paused')
    AND task IN ('owner_chat', 'deep_think', 'customer_reply', 'doc_extract', 'site_read') THEN 1 ELSE 0 END"""
# Voz: US$ 0,0043 + 0,0013 (palavras da empresa) por minuto = 5.600 micro-dólares por minuto, para cima.
VOICE = "(CAST(used AS BIGINT) * 5600 + 59) / 60"


def _create_table() -> None:
    op.create_table(
        "workspace_spend_counters",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.Integer(),
            sa.ForeignKey("workspaces.id", name="fk_workspace_spend_counters_workspace_id_workspaces"),
            nullable=False,
        ),
        sa.Column("period", sa.String(length=7), nullable=False),
        *[sa.Column(name, sa.BigInteger(), nullable=False, server_default="0") for name in MONEY],
        sa.Column("reserved_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(" AND ".join(f"{name} >= 0" for name in MONEY), name="ck_workspace_spend_counters_amounts"),
        sa.CheckConstraint("period LIKE '____-__'", name="ck_workspace_spend_counters_period"),
        sa.UniqueConstraint("workspace_id", "period", name="uq_workspace_spend_counters_workspace_period"),
    )


def _backfill() -> None:
    period = PERIOD[op.get_context().dialect.name]
    op.execute(
        f"""
        INSERT INTO workspace_spend_counters (
            workspace_id, period, counted_micro_usd, chat_micro_usd, documents_micro_usd, site_micro_usd,
            creation_micro_usd, system_micro_usd, courtesy_micro_usd, created_at, updated_at
        )
        SELECT spent.workspace_id, spent.period,
            SUM(CASE WHEN spent.category IN ('chat', 'documents', 'site') THEN spent.metered ELSE 0 END),
            SUM(CASE WHEN spent.category = 'chat' THEN spent.metered ELSE 0 END),
            SUM(CASE WHEN spent.category = 'documents' THEN spent.metered ELSE 0 END),
            SUM(CASE WHEN spent.category = 'site' THEN spent.metered ELSE 0 END),
            SUM(CASE WHEN spent.category = 'creation' THEN spent.metered ELSE 0 END),
            SUM(CASE WHEN spent.category = 'system' THEN spent.cost ELSE spent.cost - spent.metered END),
            SUM(CASE WHEN spent.failed = 1 THEN spent.metered ELSE 0 END),
            CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        FROM (
            SELECT priced.workspace_id, priced.period, priced.cost, priced.category, priced.failed,
                CASE WHEN priced.cost > priced.discount THEN priced.cost - priced.discount ELSE 0 END AS metered
            FROM (
                SELECT workspace_id, {period} AS period, cost_micro_usd AS cost, {CATEGORY} AS category,
                    {DISCOUNT} AS discount, {FAILED} AS failed
                FROM ai_usage
                WHERE workspace_id IN (SELECT id FROM workspaces) AND cost_micro_usd > 0
            ) AS priced
        ) AS spent
        GROUP BY spent.workspace_id, spent.period
        """
    )
    op.execute(
        f"""
        INSERT INTO workspace_spend_counters (
            workspace_id, period, voice_micro_usd, counted_micro_usd, created_at, updated_at
        )
        SELECT workspace_id, period, {VOICE}, {VOICE}, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        FROM usage_counters
        WHERE metric = 'voice_seconds' AND used > 0 AND workspace_id IN (SELECT id FROM workspaces)
        ON CONFLICT (workspace_id, period) DO UPDATE SET
            voice_micro_usd = workspace_spend_counters.voice_micro_usd + excluded.voice_micro_usd,
            counted_micro_usd = workspace_spend_counters.counted_micro_usd + excluded.voice_micro_usd
        """
    )


def upgrade() -> None:
    _create_table()
    op.add_column("workspaces", sa.Column("ai_allowance_micro_usd", sa.BigInteger(), nullable=True))
    _backfill()


def downgrade() -> None:
    op.drop_column("workspaces", "ai_allowance_micro_usd")
    op.drop_table("workspace_spend_counters")
