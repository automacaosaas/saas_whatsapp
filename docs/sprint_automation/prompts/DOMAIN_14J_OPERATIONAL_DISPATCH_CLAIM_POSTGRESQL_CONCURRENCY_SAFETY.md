# Domain 14J — OperationalDispatchClaimService PostgreSQL concurrency and safety

## Objetivo

Provar e completar, sob concorrência real em PostgreSQL, a segurança do
`OperationalDispatchClaimService`, sem atravessar a transição
`not_started -> in_flight` e sem qualquer provider, HTTP ou envio.

Base obrigatória:

```text
commit: ec6220efbb9a4760b160931a97d39ae370733073
Alembic: 0018_send_time_dispatch_claim_decision_schema_foundation (head)
normal: 2508 passed, 125 skipped
PostgreSQL: 2633 passed, 0 skipped
produção: não autorizada
```

## Fluxo obrigatório

```text
múltiplos workers
-> acquire concorrente
-> apenas um owner válido
-> token stale rejeitado
-> renew/release fenced
-> lease expiry/reclaim determinísticos
-> rollback seguro
```

## Contrato de reclaim expirado

O schema `0018` é suficiente e nenhuma migration deve ser criada. Sob o lock
tenant-scoped da outbox:

- claim `active/not_started` com lease futura continua `already_claimed`;
- claim `active/not_started` com lease expirada pode ser encerrada como
  `released` por CAS e substituída por uma nova attempt no mesmo transaction;
- a reason persistida do encerramento deve ser estável e sanitizada;
- o commit ou rollback é responsabilidade exclusiva do caller;
- rollback deve restaurar a claim antiga e remover a nova attempt;
- claim `lost`, `in_flight`, `unknown` ou qualquer estado incompatível não pode
  ser reutilizada nem reclamada;
- token/attempt identity da claim encerrada fica stale e nunca autoriza
  validate, renew ou release;
- relógio PostgreSQL é a autoridade para expiração e aquisição.

O reclaim é uma substituição fenced de ownership local antes de qualquer
invocação externa. Ele não representa retry de provider e não pode alterar
`provider_outcome` para `in_flight`.

## Concorrência PostgreSQL

Adicionar testes determinísticos para:

- dois workers disputando a mesma outbox;
- batches concorrentes com conjuntos adquiridos sem interseção;
- `FOR UPDATE SKIP LOCKED` real;
- reclaim somente depois da lease expirar;
- exatamente um vencedor no reclaim concorrente;
- stale token depois do reclaim;
- renew concorrente com CAS exato;
- release concorrente com CAS exato;
- rollback depois de acquire e depois de reclaim;
- isolamento por workspace e environment;
- database time como autoridade;
- attempt incompatível bloqueando aquisição/reclaim;
- ausência de ownership duplicado.

Os testes não devem depender de sleeps arbitrários. Preferir locks explícitos,
barriers/events, database time e timestamps persistidos controlados.

## Transação e fencing

- o service não chama commit nem rollback;
- `FOR UPDATE SKIP LOCKED` é usado onde aplicável;
- conditional writes usam identidade, status, outcome e lease esperados;
- zero rows é falha fechada, nunca sucesso;
- stale ORM state não pode autorizar avanço;
- acquire/reclaim/renew/release revertidos pelo caller não deixam ownership
  persistido;
- múltiplas sessions não podem manter duas claims unresolved para a mesma
  outbox;
- nenhuma operação desta sprint altera `provider_outcome` para `in_flight`.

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
- reclaim expirado seguro, fenced e caller-transaction controlled;
- um único owner válido sob disputa e reclaim concorrente;
- renew e release concorrentes rejeitam stale fence;
- rollback não deixa ownership parcial;
- workspace/environment isolados;
- database time autoritativo;
- attempts incompatíveis falham fechado;
- nenhuma transição para `in_flight`;
- nenhuma rede, provider, dispatcher, envio ou produção;
- testes direcionados e suítes completas aprovados;
- PostgreSQL real aprovado;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- produção continua não autorizada.

Mensagem de commit recomendada:

```text
Harden dispatch claim PostgreSQL concurrency
```

Próxima sprint recomendada:

```text
Domain 14K — Provider invocation boundary foundation
```
