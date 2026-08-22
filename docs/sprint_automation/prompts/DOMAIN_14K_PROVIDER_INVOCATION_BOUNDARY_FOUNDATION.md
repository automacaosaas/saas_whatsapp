# Domain 14K — Provider invocation boundary foundation

## Objetivo

Implementar somente a fronteira database-only imediatamente anterior à futura
rede. A operação deve transformar uma `OutboundDispatchAttempt` já claimed e
com revalidation `passed` ainda válida de `not_started` para `in_flight` por CAS
fenced, deixando o commit pré-rede sob responsabilidade exclusiva do caller.

Base obrigatória:

```text
commit: 37eb09e3911d1fc42ceca9bb98a0fdfac95e530a
Alembic: 0018_send_time_dispatch_claim_decision_schema_foundation (head)
normal: 2509 passed, 130 skipped
PostgreSQL: 2639 passed, 0 skipped
produção: não autorizada
```

## Fluxo obrigatório

```text
claim válido
-> revalidation passed + válida
-> fence final
-> CAS not_started -> in_flight
-> persist/flush
-> caller commit
-> boundary pronta para futura provider invocation
```

O princípio permanente é:

```text
marcar in_flight != invocar provider
```

Nenhum adapter ou chamada externa pode ocorrer dentro desta operação.

## API e resultado

Implementar contratos frozen e sanitizados equivalentes a:

```text
ProviderInvocationBoundaryService.reserve_for_invocation(claim, reserved_at)
```

`claim` deve ser a mesma `DispatchClaimIdentity` criada pelo
`OperationalDispatchClaimService`. O resultado pode carregar somente IDs
operacionais, `provider_request_id`, timestamp local da reserva e freshness da
decisão. Destination, conteúdo, token e provider credentials não entram em
`repr`, erro ou log.

Reason codes estáveis devem distinguir ao menos:

```text
reserved
invalid_request
not_found_or_not_visible
environment_mismatch
ownership_lost
claim_inactive
lease_expired
outbound_not_dispatchable
decision_missing
decision_not_passed
decision_invalid
decision_expired
provider_already_reserved
fence_lost
```

## Fence final

Reler e validar na mesma transação:

- workspace/outbound/attempt row exatos;
- `attempt_id` e `provider_request_id` exatos;
- owner e token exatos;
- environment da outbox;
- `claim_status=active`;
- `dispatch_locked_at` e `dispatch_lock_expires_at` iguais à identidade;
- lease ainda futura segundo database time;
- outbox não terminal;
- `provider_outcome=not_started` e outcome bundle ainda vazio;
- revalidation completa, `passed`, não retryable e ainda fresca;
- `revalidation_valid_until` não excede a lease.

O CAS deve repetir os predicados autoritativos e escrever somente:

```text
provider_outcome = in_flight
provider_invoked_at = database time da reserva local
updated_at = database time
```

`provider_invoked_at` representa o instante persistido da reserva pré-rede no
schema atual. Não prova que socket, HTTP ou provider foram acionados.

## Transação, rollback e concorrência

- service nunca chama commit ou rollback;
- caller deve commitar `in_flight` antes de qualquer futura rede;
- rollback restaura `not_started` e não publica permit;
- somente um worker pode vencer o CAS;
- stale token, lease expirada, decisão expirada ou zero rows falham fechado;
- blocked/indeterminate nunca chegam ao estado `in_flight`;
- attempts `in_flight`, `unknown`, `accepted` ou `rejected` não repetem a
  transição;
- PostgreSQL usa database time e row lock/CAS;
- SQLite permanece conservador e compatível, sem simular concorrência real.

## Testes obrigatórios

Cobrir:

- happy path, bundle escrito e DTO frozen/PII-safe;
- caller rollback e commit;
- stale owner/token/attempt/provider request/lease identity;
- lease expirada;
- decisão ausente, blocked, indeterminate, inválida ou expirada;
- outbox terminal e environment incorreto;
- claim inativa;
- provider outcome já `in_flight`, `unknown`, `accepted` ou `rejected`;
- chamada repetida;
- caller timestamp futuro;
- PostgreSQL com dois workers e vencedor único;
- PostgreSQL rollback permitindo nova reserva;
- nenhuma mutation além do bundle local `in_flight`.

## Fora de escopo

Não implementar:

- provider adapter/client, Meta API, HTTP, DNS ou rede;
- dispatcher, scheduler ou worker operacional;
- persistência de accepted/rejected/unknown;
- callback, reconciliation ou retry automático;
- model, migration ou schema;
- envio real ou produção.

Não alterar parser, webhook, scheduler, outbox legado ou fluxo de produto.

## Critérios de aceite

- somente arquivos da allowlist;
- nenhuma migration ou model;
- mesma attempt e mesmo claim atravessam a boundary;
- CAS estrito `not_started -> in_flight` com fence e freshness completos;
- rollback do caller desfaz a reserva;
- concorrência PostgreSQL possui um único vencedor;
- nenhuma chamada externa, provider, HTTP, envio ou produção;
- testes direcionados e suítes completas aprovados;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- produção continua não autorizada.

Mensagem de commit recomendada:

```text
Add provider invocation boundary foundation
```

Próxima sprint recomendada:

```text
Domain 14L — Provider invocation boundary PostgreSQL concurrency and safety
```
