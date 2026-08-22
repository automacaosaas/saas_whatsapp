# Domain 14I — OperationalDispatchClaimService foundation

## Objetivo

Implementar somente o serviço transacional, read/write database-only e
fail-closed que adquire, valida, renova e libera o operational dispatch claim
da `OutboundDispatchAttempt`, preservando a mesma attempt durante a futura
send-time revalidation.

Base obrigatória:

```text
commit: c7b2485cfd66cb3f4aa8954cd330929125830d88
Alembic: 0018_send_time_dispatch_claim_decision_schema_foundation (head)
normal: 2485 passed, 122 skipped
PostgreSQL: 2607 passed, 0 skipped
produção: não autorizada
```

## Fluxo obrigatório

```text
attempt elegível
-> acquire claim
-> validate owner/token/lease
-> atravessar revalidation com a mesma attempt
-> futura reserva CAS not_started -> in_flight
-> commit obrigatório
-> somente depois futura fronteira de provider
```

A Domain 14I termina no claim operacional. Ela não implementa a reserva
`in_flight`; deve apenas impedir que um claim inválido, expirado, stale ou
unresolved seja tratado como autorização para esse avanço futuro.

## API e DTOs

Implementar contratos frozen e sanitizados equivalentes a:

```text
OperationalDispatchClaimService.acquire(context, claimed_at)
OperationalDispatchClaimService.validate(claim, validated_at)
OperationalDispatchClaimService.renew(claim, renewed_at)
OperationalDispatchClaimService.release_before_invocation(claim, reason, released_at)
```

O service pode também expor DTOs/resultados internos mínimos para dispositions,
reason codes e identidade do claim. Nenhum DTO/repr/error pode conter
destination, conteúdo, provider binding, access token ou credential.

## Aquisição

- tenant-scoped e environment-scoped;
- validar workspace, outbound, environment, owner, lease e timestamps;
- selecionar/bloquear outbox tenant-scoped;
- `FOR UPDATE SKIP LOCKED` em PostgreSQL onde aplicável;
- exigir outbox persistida, completa, não terminal e vinculada ao mesmo
  workspace/environment;
- recusar attempt `active` ou `lost` já existente para a outbox;
- nunca reaproveitar attempt `in_flight` ou `unknown` como se fosse nova;
- gerar `attempt_id`, `provider_request_id` e `dispatch_token` UUID v4 uma vez;
- criar attempt `active/not_started`, decision bundle nulo e lease baseada em
  database time;
- conflito de unique/índice parcial é `already_claimed`, não sucesso;
- nenhum commit/rollback dentro do service; caller controla a transação.

## Validate e renew

Exigir correspondência exata de:

- workspace;
- outbound;
- attempt row id;
- attempt ID;
- owner;
- token;
- environment via outbox;
- claim `active`;
- lease ainda futura;
- provider outcome `not_started`.

`validate` é read-only e fail-closed. `renew` usa CAS fenced e database time,
somente antes de `in_flight`, sem exceder limites configurados de lease. Stale
token, lease expirada, claim inativa ou zero rows nunca são sucesso.

## Release antes da invocação

Release é permitido apenas para claim exato, ativo, lease ainda válida e
`provider_outcome=not_started`. Deve persistir `released`, `claim_ended_at` e
reason code sanitizado por CAS. Attempts `in_flight` ou `unknown` jamais são
released/reclaimed por esta operação.

## Concorrência e transação

- múltiplos workers não podem adquirir claims incompatíveis;
- row locking quando suportado e conditional writes em todos os avanços;
- zero rows é fence/state lost;
- nenhuma decisão depende somente de ORM state previamente carregado;
- rollback do caller remove uma aquisição não commitada e desfaz renew/release;
- service não chama commit, rollback, provider, HTTP, DNS ou filesystem;
- SQLite recebe comportamento conservador compatível, sem fingir a semântica de
  concorrência PostgreSQL.

## Reason codes mínimos

Fechar reason codes estáveis para:

```text
claimed
valid
renewed
released
invalid_request
not_found_or_not_visible
environment_mismatch
outbound_not_dispatchable
already_claimed
unresolved_attempt
ownership_lost
claim_inactive
lease_expired
provider_already_invoked
contention_lost
```

Resultados ambíguos, legacy-invalid ou falha de fonte devem falhar fechado.

## Testes

Adicionar cobertura direcionada para:

- acquire happy path e identidade UUID estável;
- workspace/environment/outbound inválidos ou invisíveis;
- outbox terminal/incompleta;
- active/lost/in_flight/unknown impedindo nova aquisição;
- validate happy path e mismatches de owner/token/attempt/workspace/outbound;
- lease expirada e claim inativa;
- renew por CAS e stale token;
- renew proibido após `in_flight`;
- release antes da invocação e reason sanitizado;
- release proibido para `in_flight/unknown`;
- caller-controlled commit/rollback;
- DTOs frozen e PII-safe;
- PostgreSQL real para `SKIP LOCKED`, unique partial index, CAS e dois workers.

A sprint posterior específica deve ampliar a matriz PostgreSQL de concorrência e
safety antes de integrar o provider invocation boundary.

## Fora de escopo

Não implementar:

- `ProviderInvocationBoundaryService`;
- transição `not_started -> in_flight`;
- provider adapter/client, Meta API, HTTP, DNS ou rede;
- dispatcher, scheduler ou worker operacional;
- callback, reconciliation ou retry automático;
- model, migration ou schema;
- envio real ou produção.

Não alterar parser, webhook, scheduler, outbox legado ou fluxo de produto.

## Critérios de aceite

- somente arquivos da allowlist;
- nenhuma migration ou model;
- claim tenant/environment scoped, owner/token/lease explícitos;
- acquire/validate/renew/release fenced e caller-transaction controlled;
- stale token e lease expirada falham fechado;
- unresolved `active/lost/in_flight/unknown` nunca vira novo claim;
- nenhuma rede, provider, dispatcher, envio ou produção;
- testes direcionados e suítes completas aprovados;
- PostgreSQL real aprovado;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- produção continua não autorizada.

Mensagem de commit recomendada:

```text
Add operational dispatch claim service
```
