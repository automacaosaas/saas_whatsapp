# Inbound A4 — Inbound processing claim schema foundation

## Objetivo

Implementar somente a fundação persistente de ownership e fencing para o claim
de processamento de `InboundEvent`, conforme
`docs/INBOUND_PROCESSING_CLAIM_DESIGN.md`.

Base obrigatória:

```text
commit: 72a21fb32d7c86f0cd0ade8f83fd0a4211658911
Alembic: 0019_inbound_event_message_schema_foundation (head)
normal: 2575 passed, 144 skipped
PostgreSQL: 2719 passed, 0 skipped
produção: não autorizada
```

## Escopo funcional

Alterar somente `InboundEvent` e criar uma migration Alembic `0020` reversível.
Adicionar a fundação nullable e legada-compatível para:

```text
processing_locked_by
processing_lock_token
processing_locked_at
processing_lock_expires_at
processing_fence
last_attempt_at
max_attempts
processing_version
```

`InboundEvent` continua sendo a unidade canônica de claim. Não adicionar esse
bundle a `InboundMessage` e não reutilizar claims outbound.

## Tipos e invariantes

- owner é string não vazia quando presente;
- token usa identidade opaca de 36 caracteres quando presente;
- locked-at e expires-at são UTC-aware e `expires_at > locked_at`;
- fence é monotônico conceitualmente e não negativo no banco;
- claim ativo exige fence positivo;
- `max_attempts` é positivo quando presente;
- `attempt_count <= max_attempts` em bundle inicializado;
- `processing_version` é não vazia quando presente;
- attempt zero exige fence zero e `last_attempt_at` ausente;
- attempt positivo exige fence positivo e `last_attempt_at` presente;
- estado `processing` inicializado exige owner, token, locked-at e expires-at;
- estado fora de `processing` exige os quatro campos ativos nulos;
- o conjunto all-null dos novos campos continua permitido para compatibilidade;
- qualquer bundle parcialmente inicializado falha fechado.

Não criar default ou server default semântico para ownership, token, lease,
fence, max attempts ou processing version.

## Compatibilidade legada

- migration não inventa owner, token, lease, fence, attempts ou version;
- linhas `0019` permanecem com os novos campos nulos;
- linhas all-null continuam legíveis pelos fluxos A1/A2;
- service futuro deverá normalizar/adquirir atomicamente e falhar fechado para
  bundle parcial;
- nenhum backfill semântico;
- nenhuma mudança em `InboundMessage`, `MessageLog` ou claims outbound.

## Índices

Criar índices tenant/environment-scoped para:

- seleção determinística de pending/due por state, next attempt, received-at e
  id;
- inspeção/reclaim de lease por state e expires-at.

Preservar os índices existentes e evitar índice global cross-tenant.

## Migration

Criar:

```text
0020_inbound_processing_claim_schema_foundation
```

Requisitos:

- `down_revision` igual a `0019_inbound_event_message_schema_foundation`;
- upgrade e downgrade reversíveis em SQLite e PostgreSQL;
- constraints nomeadas e coerentes com o model;
- downgrade remove índices, constraints e colunas da A4 sem tocar `0019`;
- upgrade preserva linhas existentes sem inferência ou backfill;
- um único Alembic head.

## Testes obrigatórios

Cobrir em SQLite/model/migration:

- colunas, tipos, nulabilidade, constraints e índices;
- all-null legado válido e preservado pelo upgrade;
- bundle ativo completo válido;
- bundle inicializado inativo válido;
- rejeição de owner/token/version vazios;
- rejeição de lease parcial ou janela inválida;
- rejeição de processing sem claim completo;
- rejeição de claim ativo fora de processing;
- rejeição de fence/attempt/history/max attempts incompatíveis;
- downgrade/re-upgrade e `alembic check`;
- `InboundMessage` sem campos de claim;
- regressão dos persistence services A2.

Cobrir em PostgreSQL real:

- migration upgrade/downgrade/re-upgrade;
- introspecção de constraints e índices;
- linhas legadas preservadas sem backfill;
- constraints rejeitando bundles parciais e inválidos;
- bundles válidos aceitos com isolamento workspace/environment;
- zero skips quando o gate PostgreSQL é obrigatório.

Concorrência operacional, acquire, renew, release e worker pertencem a A5/A6 e
não devem ser implementados nesta sprint.

## Atualização documental

Atualizar checkpoints, backlog, riscos, roadmap e handoff com:

- migration `0020`;
- campos e constraints adicionados;
- compatibilidade all-null/fail-closed;
- ausência de service/worker/provider/HTTP;
- próxima sprint recomendada: Inbound A5 — InboundProcessingClaimService
  foundation;
- Domain 14L preservada e não iniciada;
- produção não autorizada.

## Fora de escopo

Não implementar:

- repository, claim service, worker ou processing loop;
- acquire, renew, release, reclaim ou finalize operacional;
- idempotency store de efeitos;
- webhook, endpoint, HTTP, provider ou acknowledgment real;
- Conversation, Inbox, notifications, SLA ou read/attended state;
- IA, workflow, resposta automática ou integração outbound;
- Domain 14L ou produção.

## Critérios de aceite

- somente arquivos da allowlist;
- uma migration nova `0020` e somente `InboundEvent` alterado;
- nenhum backfill semântico;
- constraints fail-closed e índices tenant/environment-scoped;
- testes direcionados, suíte normal e PostgreSQL completos aprovados;
- Alembic em `0020_inbound_processing_claim_schema_foundation (head)`;
- nenhum secret, provider, HTTP, envio ou produção.

Mensagem de commit recomendada:

```text
Add inbound processing claim schema foundation
```

Não iniciar A5, A6 ou Domain 14L automaticamente.
