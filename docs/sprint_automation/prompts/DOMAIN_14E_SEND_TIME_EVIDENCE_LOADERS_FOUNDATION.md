# Domain 14E — Send-time evidence loaders foundation

## Objetivo

Implementar somente loaders read-only que obtenham evidências atuais para a
revalidação imediatamente anterior ao dispatch. A implementação fornece
evidência para compliance send-time, `DestinationGuard` em fase `SEND` e
`ProviderCapabilityGuard` em fase `SEND`, sem executar a revalidação agregada e
sem autorizar ou iniciar envio.

Base obrigatória:

```text
commit: 7b6b93f4aa2762e188a8a74c8359a974cd4f7fed
Alembic: 0018_send_time_dispatch_claim_decision_schema_foundation (head)
normal: 2424 passed, 109 skipped
PostgreSQL: 2533 passed, 0 skipped
produção: não autorizada
```

## Princípios obrigatórios

```text
outbox preparada != autorização atual para enviar
claim de dispatch != decisão send-time
evidência stale, ausente ou indisponível != passed
outcome unknown -> nenhum retry automático
```

Loaders devem ser read-only, tenant-scoped, deterministic, fail-closed e usar
`Session.no_autoflush`. `evaluated_at` é fornecido pelo chamador, aware e UTC.
Nenhum loader consulta relógio silenciosamente.

## Componentes esperados

Implementar em módulo focado:

```text
SendTimeComplianceEvidenceLoader
SendTimeDestinationPolicyEvidenceLoader
SendTimeProviderCapabilityEvidenceLoader
SendTimeGuardEvidenceLoader
```

O loader composto retorna um bundle frozen de evidências seguras para uma
futura `SendTimeRevalidationService`. Ele não executa guards, não grava decisão
na `OutboundDispatchAttempt` e não chama adapter.

Definir DTOs frozen e PII-safe para:

- contexto comum tenant/environment/outbox/attempt;
- contexto de compliance atual;
- contexto de destination policy em fase `SEND`;
- contexto de provider capability em fase `SEND`;
- records retornados por source ports;
- evidence/result/bundle com `passed | blocked | indeterminate`, reason codes,
  timestamps, `valid_until` e `retryable`;
- source protocols explicitamente injetados e read-only.

## Fontes e comportamento

- compliance relê opt-out, consent, channel policy, contact/recipient e binding;
- destination relê recipient, destination, normalization version, outbox e
  policy atual;
- provider relê binding congelado e materialização atual de capability,
  account/route/template readiness, kill switch, feature flag e rate state;
- fontes recebem `Session`, contexto tenant-scoped e `evaluated_at`;
- nenhum valor `ready`, `allowed` ou `inactive` é sintetizado por default;
- fonte ausente, indisponível, stale, inválida ou conflitante é
  `indeterminate`;
- negação autoritativa explícita e fresca é `blocked`;
- precedência ao compor é `blocked > indeterminate > passed`;
- `valid_until` do bundle é o menor prazo das evidências;
- compliance tem validade máxima de 5 segundos;
- destination policy tem validade máxima de 30 segundos;
- capability tem 30 segundos, switch/feature 5 segundos e rate 10 segundos;
- sem stale-while-revalidate, grace period ou fallback cross-workspace.

## Ownership e side effects

O contexto deve vincular `workspace_id`, `outbound_message_id`,
`dispatch_attempt_id`, `attempt_id` e `dispatch_token`, mas esta sprint não
adquire, renova, libera ou persiste claim. A futura revalidation fará o fence.

Nenhum loader pode:

- mutar sessão, entity ou source;
- flush, commit, rollback ou criar entidade;
- persistir raw evidence ou PII;
- resolver credentials;
- executar Meta, provider, HTTP, DNS ou rede;
- montar payload, renderizar conteúdo ou enviar mensagem.

Destination, account/route/template references, tokens e PII ficam fora de
`repr`, errors, reason codes, logs e reports. DTOs não transportam credential,
header, cookie, secret ou URL autenticada.

## Testes

Adicionar cobertura direcionada para:

- happy path dos três loaders e bundle composto;
- compatibilidade com evidence DTOs dos guards em fase `SEND`;
- precedência `blocked > indeterminate > passed` e reason ordering;
- freshness e menor `valid_until`;
- tenant/environment/outbox/attempt mismatch;
- destination/provider binding conflict sem vazamento;
- blocked, unknown, stale, missing e source exception;
- frozen DTOs e `repr` PII-safe;
- `no_autoflush`, ausência de writes e detecção de source mutante;
- source chamada uma vez, sem fallback ou rede;
- PostgreSQL real para read-only, tenant isolation e unit-of-work preservation.

## Fora de escopo

Não implementar:

- `SendTimeRevalidationService` ou integração com guards;
- service/repository de claim de dispatch;
- dispatcher, scheduler, worker ou adapter;
- provider client, Meta API, HTTP, DNS ou rede;
- callback, retry automático ou reconciliação;
- model, migration ou schema;
- envio real ou produção.

Não alterar parser, webhook, scheduler, outbox ou fluxo de produto.

## Critérios de aceite

- somente arquivos da allowlist;
- nenhum model ou migration;
- loaders read-only, tenant-scoped, deterministic e fail-closed;
- DTOs frozen e PII/credentials fora de `repr` e errors;
- fontes injetadas, autoritativas e sem defaults permissivos;
- testes direcionados e suítes completas aprovados;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- nenhum provider, HTTP, dispatcher, callback, envio ou produção;
- produção continua não autorizada.

Mensagem de commit recomendada:

```text
Add send-time guard evidence loaders
```
