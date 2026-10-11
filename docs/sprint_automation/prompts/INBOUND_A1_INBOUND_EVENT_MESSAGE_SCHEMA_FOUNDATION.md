# Inbound A1 — Inbound event and message schema foundation

## Objetivo

Implementar somente a fundação persistente e tenant-scoped de `InboundEvent` e
`InboundMessage`, conforme o design canônico da Domain 14K.1. A sprint deve
preservar o envelope recebido antes do processamento e materializar mensagens
idempotentes sem introduzir endpoint, Inbox, IA ou respostas automáticas.

Base obrigatória:

```text
commit: 790cbb1dc5c48543a017f75d0dfd9e998bb2f07c
Alembic: 0018_send_time_dispatch_claim_decision_schema_foundation (head)
normal: 2534 passed, 133 skipped
PostgreSQL: 2667 passed, 0 skipped
produção: não autorizada
```

## Escopo funcional

Criar:

- model e tabela `InboundEvent`;
- model e tabela `InboundMessage`;
- migration Alembic `0019_inbound_event_message_schema_foundation`;
- testes SQLite e PostgreSQL da fundação.

Não criar `Conversation` nesta sprint. Como o agregado ainda não existe,
`InboundMessage` não deve possuir FK incompleta ou referência textual que simule
uma conversa. Essa ligação pertence à futura Fase B.

## Contrato de `InboundEvent`

O envelope deve conter somente metadados persistentes e referências protegidas:

```text
workspace_id
environment
provider
provider_account_reference
provider_event_id
event_kind
schema_version
authenticity_result
received_at
provider_occurred_at
payload_reference
payload_fingerprint
processing_state
attempt_count
next_attempt_at
processed_at
last_failure_code
created_at
updated_at
```

A identidade externa confiável e deduplicável é:

```text
(workspace_id, environment, provider, provider_account_reference,
 provider_event_id)
```

Não deduplicar por texto, telefone ou hash frágil de conteúdo.

## Contrato de `InboundMessage`

A mensagem materializada deve conter:

```text
workspace_id
environment
provider
provider_account_reference
inbound_event_id
provider_message_id
channel
sender_external_id
sender_identity_normalization_version
message_type
provider_occurred_at
received_at
ordering_key
provider_sequence
content_reference
content_fingerprint
processing_state
processing_version
processed_at
reply_to_provider_message_id
created_at
updated_at
```

A identidade externa confiável e deduplicável é:

```text
(workspace_id, environment, provider, provider_account_reference,
 provider_message_id)
```

Uma FK composta deve impedir que uma mensagem referencie evento de outro
workspace, environment, provider ou provider account.

## Estados e invariantes

- `environment`: `development`, `staging` ou `production`;
- `authenticity_result`: `verified`, `failed` ou `indeterminate`;
- `processing_state`: `pending`, `processing`, `processed`,
  `retryable_failed`, `manual_review` ou `dead_letter`;
- `attempt_count` não pode ser negativo;
- fingerprints, quando presentes, usam SHA-256 hexadecimal de 64 caracteres;
- `processed_at` só pode existir em estado `processed`;
- estado `processed` exige `processed_at`;
- `last_failure_code` só pode existir em estado de falha/revisão;
- payload e conteúdo brutos não entram nas tabelas;
- credenciais, secrets e tokens não entram nas tabelas.

O schema não deve possuir campos `read`, `read_at`, `attended` ou
`attended_at`. Recebimento, leitura e atendimento são fatos diferentes; leitura
futura pertence a cursor por membro/conversa.

## Compatibilidade e transação

- tabelas existentes não recebem backfill semântico;
- `MessageLog` permanece legado e não vira source of truth inbound;
- migration deve ser reversível;
- nenhum service chama commit/rollback nesta sprint porque nenhum service novo
  será criado;
- FKs e uniques devem funcionar em SQLite e PostgreSQL;
- defaults de domínio devem ser explícitos no model, sem inventar eventos
  históricos durante migration.

## Testes obrigatórios

Cobrir:

- colunas, constraints, índices e ausência de PII/payload bruto;
- criação mínima válida dos dois models;
- required fields e estados inválidos;
- deduplicação de evento e mensagem;
- isolamento por workspace/environment/provider account;
- FK composta entre mensagem e evento;
- rollback sem resíduos;
- upgrade preservando dados legados sem backfill;
- downgrade/re-upgrade e `alembic check`;
- concorrência PostgreSQL para as duas chaves de deduplicação;
- compatibilidade dos fluxos e testes existentes.

## Fora de escopo

Não implementar:

- webhook ou endpoint inbound;
- authenticity verification funcional;
- repositories, services, claim worker ou retry;
- `Conversation`, Inbox, read cursor, assignment, SLA ou notifications;
- parser, IA, automação, resposta automática ou handoff;
- provider client, HTTP, Meta API ou tráfego real;
- integrações financeiras/fiscais;
- dispatcher outbound ou Domain 14L.

## Critérios de aceite

- somente arquivos da allowlist;
- migration única `0019` e dois models;
- isolamento tenant/environment reforçado no banco;
- deduplicação por identidade externa confiável;
- nenhum estado de leitura/atendimento inferido;
- testes direcionados e suítes completas aprovados;
- PostgreSQL obrigatório aprovado;
- Alembic em `0019_inbound_event_message_schema_foundation (head)`;
- nenhuma chamada externa, envio ou produção.

Mensagem de commit recomendada:

```text
Add inbound event and message schema foundation
```

Próxima sprint recomendada:

```text
Inbound A2 — Inbound persistence services foundation
```

Domain 14L permanece independente e não deve ser iniciada nesta execução.
