# Operational Dispatch and Provider Invocation Boundary Design

## Domain 14K — provider invocation boundary foundation

`ProviderInvocationBoundaryService.reserve_for_invocation()` recebe a mesma
`DispatchClaimIdentity`, relê attempt e outbox sob lock, valida owner, token,
lease, environment e decisão send-time `passed` ainda fresca, e executa um CAS
estrito de `not_started` para `in_flight`.

O service escreve somente `provider_outcome`, `provider_invoked_at` e
`updated_at`; não faz commit, adapter, HTTP ou provider call. No schema atual,
`provider_invoked_at` registra a reserva local pré-rede. Portanto:

```text
marcar in_flight != invocar provider
resultado reserved != autorização para chamar antes do commit
```

O caller deve commitar a reserva antes de qualquer futura rede. Rollback restaura
`not_started`. Próxima sprint: Domain 14L — concorrência PostgreSQL e safety da
provider invocation boundary.

Validação: `25 passed` no contrato unitário; `3 passed` no PostgreSQL
direcionado; suíte normal `2534 passed, 133 skipped`; PostgreSQL completo
`2667 passed, 0 skipped`; Alembic `0018 (head)`.

## Domain 14J — concorrência e reclaim operacional

O `OperationalDispatchClaimService` agora substitui uma claim
`active/not_started` somente quando a lease já expirou segundo o relógio do
banco. Sob o mesmo lock tenant-scoped da outbox, um CAS encerra a attempt antiga
como `released/lease_expired_reclaimed` e cria uma nova attempt com owner, token
e IDs próprios. As duas escritas pertencem à transação do caller.

PostgreSQL comprova disputa entre workers, `SKIP LOCKED`, batches sem
interseção, reclaim com um vencedor, stale fence, renew/release concorrentes e
rollback. Attempts `lost`, `in_flight`, `unknown` ou estruturalmente inválidas
continuam unresolved e nunca são recicladas. Nenhuma operação atravessa
`not_started -> in_flight`.

Validação: suíte normal `2509 passed, 130 skipped`; PostgreSQL
`2639 passed, 0 skipped`; Alembic `0018 (head)`.

Próxima sprint: Domain 14K — provider invocation boundary foundation.

## Domain 14I — OperationalDispatchClaimService foundation

`app/services/operational_dispatch_claim_service.py` implementa o lifecycle
database-only do claim operacional:

```text
acquire -> validate -> renew -> release_before_invocation
```

A aquisição bloqueia a outbox tenant/environment-scoped e usa `FOR UPDATE SKIP
LOCKED` em PostgreSQL. A attempt nasce `active/not_started`, com owner, token,
lease, attempt ID e provider request ID imutáveis. Validate é read-only; renew e
release usam CAS com fence completo e database time. O caller mantém controle
de commit/rollback.

Attempts `active`, `lost`, `in_flight` ou `unknown` não são reutilizadas. A
foundation não implementa `not_started -> in_flight`, dispatcher, provider,
HTTP ou envio. Próxima sprint recomendada: Domain 14J — concorrência PostgreSQL
e safety do `OperationalDispatchClaimService`.

## 1. Status e decisão

Documento canônico da Domain 14H. Natureza exclusivamente documental.

Checkpoint de referência:

```text
commit funcional anterior: 95f39ab5583378c1aa6b84e6ae2967b58016643a
Alembic: 0018_send_time_dispatch_claim_decision_schema_foundation (head)
suíte normal: 2485 passed, 122 skipped
PostgreSQL: 2607 passed, 0 skipped
produção: não autorizada
```

Decisão de schema:

```text
schema gap bloqueador: não
```

O schema 0018 já contém a fundação mínima para claim operacional, fencing,
decisão send-time, reserva `in_flight` e outcomes conhecidos ou ambíguos. Os
gaps restantes são operacionais ou de reconciliação futura e não bloqueiam a
foundation do claim service.

Próxima sprint recomendada:

```text
Domain 14I — OperationalDispatchClaimService foundation
```

## 2. Princípio central

`revalidation passed` não é envio e não cria um segundo claim. A revalidation
da Domain 14G já exige uma `OutboundDispatchAttempt` com claim ativo. Portanto,
o fluxo canônico é:

```text
adquirir operational dispatch claim
-> carregar evidências send-time
-> persistir revalidation fenced
-> validar novamente o mesmo claim
-> reservar provider invocation por CAS: not_started -> in_flight
-> commit
-> somente então entrar no provider adapter
```

Após `passed`, o dispatcher revalida e avança o claim existente; ele não cria
uma attempt concorrente ou troca owner/token/request identity.

## 3. Objetivo

Fechar com precisão:

- lifecycle do claim operacional;
- último fence antes de qualquer rede;
- estado commitado antes da chamada externa;
- comando e resultado normalizado do provider adapter;
- persistência pós-invocação;
- crash, timeout, conexão interrompida e outcome `unknown`;
- concorrência, callbacks tardios e reconciliação futura;
- classificação dos gaps do schema 0018.

## 4. Fora de escopo

Não implementar nesta sprint:

- service, repository, model, migration, query ou teste;
- dispatcher, scheduler ou worker operacional;
- provider adapter/client;
- Meta API, DNS, socket ou HTTP;
- callback ou reconciliação executável;
- retry automático;
- envio real ou produção.

## 5. Componentes e responsabilidades

### Future Dispatcher

Orquestra unidades transacionais curtas, chama componentes na ordem canônica e
entrega ao adapter somente um permit commitado e ainda dentro do deadline. Não
implementa SQL, política de provider ou retry cego.

### OperationalDispatchClaimService

Componente database-only responsável por adquirir, renovar, validar, liberar
ou declarar perdido o claim de dispatch. Não carrega evidência, não renderiza e
não chama provider.

### SendTimeRevalidationIntegrationService

Componente já existente. Carrega evidências atuais, executa compliance e guards
`SEND`, persiste decisão fenced e valida a continuação da mesma attempt.

### ProviderInvocationBoundaryService

Componente futuro database-only. Executa o último CAS
`not_started -> in_flight`, persiste o instante da fronteira e retorna um permit
sanitizado. Não chama provider e não controla commit.

### Provider Adapter

Componente futuro sem `Session` ou acesso ao banco. Recebe comando frozen,
executa no máximo uma invocação externa e retorna resultado normalizado. Não
decide retry, não persiste estado e não troca bindings congelados.

### ProviderOutcomeRecorder

Componente futuro database-only. Persiste um único outcome para a attempt
exata por compare-and-set. Não chama provider e não interpreta política de
retry.

### Callback e Reconciliation

Componentes futuros e separados. Podem enriquecer ou reconciliar outcome com
evidência externa autoritativa, mas nunca reabrem retry automaticamente.

## 6. Ordem operacional canônica

```text
Transaction A — claim
  lock/select outbox candidata
  create OutboundDispatchAttempt(active, not_started)
  persist owner/token/lease/request identity
  commit

Transaction B — send-time revalidation
  load current evidence
  compliance -> DestinationGuard SEND -> ProviderCapabilityGuard SEND
  persist blocked | indeterminate | passed under same fence
  commit or rollback

Transaction C — provider invocation reservation
  lock same attempt
  final ownership/token/lease/decision/outbox fence
  CAS not_started -> in_flight
  persist provider_invoked_at = database time
  commit

No database transaction
  provider adapter -> external network

Transaction D — outcome
  CAS exact in_flight attempt/request identity
  accepted | rejected | unknown
  finalize claim when safe
  commit
```

Nenhuma transação de banco permanece aberta durante DNS, socket ou HTTP.

## 7. Identidades imutáveis

Uma attempt preserva durante todo o lifecycle:

- `workspace_id`;
- `outbound_message_id`;
- row id interno;
- `attempt_id` UUID;
- `provider_request_id` estável;
- `dispatch_owner`;
- `dispatch_token` UUID;
- provider/account/route/template binding congelado na outbox;
- idempotency key da outbox.

Owner e token são capabilities internas de fencing, não credenciais do
provider. Nenhuma identidade pode ser regenerada entre `in_flight` e outcome.

## 8. API conceitual do claim service

```text
OperationalDispatchClaimService.acquire(
    context: DispatchClaimContext,
    claimed_at: datetime,
) -> DispatchClaimResult

OperationalDispatchClaimService.renew(
    claim: DispatchClaimIdentity,
    renewed_at: datetime,
) -> DispatchClaimResult

OperationalDispatchClaimService.release_before_invocation(
    claim: DispatchClaimIdentity,
    reason: DispatchClaimReleaseReason,
    released_at: datetime,
) -> DispatchClaimResult

OperationalDispatchClaimService.mark_lost(
    claim: DispatchClaimIdentity,
    reason: DispatchClaimLossReason,
    observed_at: datetime,
) -> DispatchClaimResult
```

Todos os métodos são tenant-scoped, usam database time para decisões de lease,
não chamam `commit()`/`rollback()` e retornam DTOs frozen sem destination,
components ou secrets.

## 9. Aquisição do claim

O claim é adquirido antes da revalidation, em transação curta:

1. selecionar e bloquear a outbox tenant-scoped;
2. exigir outbox não terminal, completa e ainda elegível para dispatch;
3. confirmar ausência de attempt `active` ou `lost` para a mesma outbox;
4. gerar `attempt_id`, `provider_request_id`, owner e token uma vez;
5. criar `OutboundDispatchAttempt` com:
   - `claim_status=active`;
   - `provider_outcome=not_started`;
   - lease baseada em database time;
   - decision bundle ainda nulo;
6. ajustar o estado interno da outbox por CAS conforme contrato futuro;
7. commit controlado pelo dispatcher.

Conflito no índice parcial de attempt não resolvida significa `already_claimed`,
nunca sucesso ou substituição do owner existente.

## 10. Renovação e heartbeat

Renewal é permitido somente quando:

- attempt, workspace, outbox, owner e token coincidem;
- claim está `active`;
- lease ainda não expirou;
- provider outcome ainda é `not_started`;
- não existe transição de invocação em andamento.

O heartbeat pode estender a lease durante carregamento/revalidation, mas deve
parar antes da reserva `in_flight`. Depois de `in_flight`, a exclusão deixa de
depender de manter uma lease renovável: a própria attempt não resolvida bloqueia
novo envio.

Stale worker nunca renova claim novo ou attempt diferente. Zero rows no CAS é
`ownership_lost`.

## 11. Revalidation e margem operacional

Antes da reserva externa, o dispatcher exige:

- decisão `passed` da attempt exata;
- `revalidation_valid_until` ainda futuro;
- lease ainda futura;
- margem mínima para executar o CAS e iniciar o adapter;
- provider outcome ainda `not_started`;
- outbox/bindings ainda exatos.

Freshness e lease são limites independentes. O deadline operacional é:

```text
invocation_deadline = min(revalidation_valid_until, dispatch_lock_expires_at)
```

Se a margem mínima não existe, não reservar `in_flight`; revalidar ou finalizar
a attempt conforme política, sempre sem chamar provider.

## 12. API conceitual da fronteira de invocação

```text
ProviderInvocationBoundaryService.reserve(
    claim: DispatchClaimIdentity,
    reserved_at: datetime,
) -> ProviderInvocationReservationResult
```

Resultados:

```text
reserved
invalid_request
attempt_not_found
ownership_lost
claim_inactive
lease_expired
decision_missing
decision_not_passed
decision_expired
insufficient_invocation_margin
outbox_not_dispatchable
outbox_binding_mismatch
provider_already_invoked
fence_lost
```

Somente `reserved` permite construir o futuro comando do adapter.

## 13. Último fence antes do provider

O boundary service executa row lock quando suportado e um CAS final equivalente
a:

```text
UPDATE outbound_dispatch_attempts
SET provider_outcome = 'in_flight',
    provider_invoked_at = database_time,
    updated_at = database_time
WHERE id = :dispatch_attempt_id
  AND workspace_id = :workspace_id
  AND outbound_message_id = :outbound_message_id
  AND attempt_id = :attempt_id
  AND dispatch_owner = :dispatch_owner
  AND dispatch_token = :dispatch_token
  AND claim_status = 'active'
  AND dispatch_lock_expires_at > database_time + :minimum_margin
  AND revalidation_decision = 'passed'
  AND revalidation_evaluated_at <= database_time
  AND revalidation_valid_until > database_time + :minimum_margin
  AND provider_outcome = 'not_started'
  AND outbox is nonterminal and still exactly bound
RETURNING attempt identity, provider request identity, invocation deadline
```

Zero rows é falha fechada. Não existe fallback baseado em estado ORM antigo.

## 14. Significado de `in_flight`

`in_flight` significa:

```text
uma invocação externa foi autorizada e pode ter começado
```

Não significa que bytes certamente saíram nem que o provider aceitou. O estado
é commitado antes da rede para que crash entre commit e socket seja tratado
conservadoramente. Depois desse commit, voltar para `not_started` é proibido,
mesmo quando o processo acredita que ainda não chamou o provider.

Essa escolha prioriza evitar duplicidade em troca de possível intervenção para
uma mensagem que talvez não tenha saído.

## 15. ProviderInvocationPermit

DTO conceitual frozen e sanitizado:

```text
ProviderInvocationPermit
  workspace_id
  outbound_message_id
  dispatch_attempt_id
  attempt_id
  provider_request_id
  provider
  environment
  channel
  invocation_reserved_at
  invocation_deadline
  command_fingerprint
```

O permit não contém credential, header, URL autenticada ou raw provider
payload. Destination e components podem existir apenas em um comando protegido
com `repr=False`; nunca em reason code, log ou métrica.

O permit só é emitido após o caller commitar a Transaction C. Resultado ainda
não commitado não entra no adapter.

## 16. ProviderInvocationCommand

Contrato conceitual entre dispatcher e adapter:

```text
ProviderInvocationCommand
  provider_request_id
  provider/account/route binding
  provider template identity
  language
  destination (repr=False)
  ordered components (repr=False)
  connect_timeout
  response_timeout
```

O comando é construído exclusivamente da outbox congelada e do permit da
attempt exata. O adapter não pode re-renderizar, selecionar nova route/template,
normalizar destination novamente ou resolver política de domínio.

## 17. API conceitual do provider adapter

```text
ProviderAdapter.invoke(
    command: ProviderInvocationCommand,
) -> ProviderInvocationResult
```

O adapter:

- não recebe `Session`;
- não abre transação local;
- não persiste outbox/attempt;
- não decide retry ou backoff;
- não cria nova idempotency key após erro;
- faz no máximo uma chamada externa por invocação do método;
- sanitiza exception e resposta antes de retornar.

## 18. Resultado normalizado

```text
ProviderInvocationResult
  outcome: accepted | rejected | unknown
  provider_request_id
  provider_message_id: optional
  reason_code: optional sanitized code
  completed_at
  retry_hint: none | policy_review
```

Classificação:

| Situação | Outcome |
| --- | --- |
| provider confirma aceitação e retorna message id | `accepted` |
| provider responde definitivamente que não aceitou | `rejected` |
| timeout após possível envio | `unknown` |
| conexão caiu após request parcial/completo | `unknown` |
| resposta inválida sem prova de rejeição | `unknown` |
| exception local após abrir transporte | `unknown` |
| processo cai sem persistir resultado | permanece `in_flight` |

`unknown` nunca é traduzido para `rejected` apenas para habilitar retry.

## 19. Persistência pós-invocação

```text
ProviderOutcomeRecorder.record(
    claim: DispatchClaimIdentity,
    result: ProviderInvocationResult,
    recorded_at: datetime,
) -> ProviderOutcomeRecordResult
```

O recorder exige:

- workspace/outbox/attempt/attempt_id exatos;
- dispatch token da attempt original;
- `provider_request_id` idêntico ao persistido;
- provider outcome atual `in_flight`;
- ausência de outcome final conflitante;
- timestamps UTC e reason codes sanitizados.

Ele não exige lease ainda válida para registrar a resposta real da attempt
exata. A lease pode expirar durante HTTP; isso não invalida evidência externa
já obtida. O fence passa a ser attempt + token + request identity + current
`in_flight` outcome.

## 20. Transições pós-invocação

### Accepted

```text
in_flight -> accepted
claim active -> released
provider_message_id obrigatório
provider_reason_code nulo
```

### Rejected

```text
in_flight -> rejected
claim active -> released
provider_message_id nulo
provider_reason_code obrigatório
```

Uma política futura pode criar nova attempt após rejeição definitivamente
retryable, sempre com nova attempt/request identity e a mesma outbox congelada.

### Unknown

```text
in_flight -> unknown
claim active -> lost
provider_message_id nulo enquanto desconhecido
provider_reason_code obrigatório e sanitizado
```

`lost + unknown` permanece não resolvido e bloqueia nova attempt.

### Crash sem resultado persistido

```text
in_flight + active até lease expirar
-> in_flight + lost por recovery fenced
-> nenhuma nova attempt
-> reconciliação obrigatória
```

## 21. State machine canônica

```text
new attempt
  -> active / not_started / no decision
  -> active / not_started / blocked|indeterminate|passed

passed + fresh + valid fence
  -> active / in_flight

active / in_flight
  -> released / accepted
  -> released / rejected
  -> lost / unknown
  -> lost / in_flight       (crash/lease recovery)

blocked|indeterminate before invocation
  -> released / not_started
```

Estados provider `accepted` e `rejected` são finais. `unknown` e `lost/in_flight`
são unresolved e finais para retry automático, mas podem ser enriquecidos por
reconciliação explícita futura.

## 22. Transições proibidas

Devem ser impossíveis por constraints atuais quando expressáveis e por CAS de
service quando dependem do estado anterior:

- `accepted|rejected|unknown -> not_started`;
- `accepted|rejected|unknown -> in_flight`;
- overwrite de outcome final por outro outcome;
- `not_started -> accepted|rejected|unknown` sem reserva `in_flight` no service;
- `in_flight` sem decisão `passed` e timestamp dentro do `valid_until`;
- claim `released` com `in_flight` ou `unknown`;
- claim `lost` com `not_started`, `accepted` ou `rejected`;
- segundo claim enquanto existe attempt `active` ou `lost`;
- response recorder de outro workspace, attempt, token ou request identity;
- reuse da mesma `provider_request_id` em nova attempt.

Checks de linha não conseguem provar transição histórica. Imutabilidade de
outcome final e passagem obrigatória por `in_flight` exigem updates condicionais
do service, não inferência permissiva.

## 23. Matriz de crash

| Ponto do crash | Estado durável | Recuperação segura |
| --- | --- | --- |
| antes de adquirir claim | nenhuma attempt nova | outro worker pode adquirir |
| após insert, antes do commit A | rollback | outro worker pode adquirir |
| após commit A, antes da revalidation | `active/not_started` | renovar/revalidar ou liberar após lease/policy |
| após decisão, antes do commit B | decisão não durável | repetir revalidation sob fence |
| após commit de blocked/indeterminate | `active/not_started` + decisão | liberar/finalizar sem provider |
| após commit de passed, antes da reserva | `active/not_started/passed` | validar freshness novamente |
| após CAS in_flight, antes do commit C | rollback para `not_started` | nenhuma rede foi autorizada |
| após commit C, antes do socket | `active/in_flight` | unresolved; nunca voltar para not_started |
| durante DNS/socket/HTTP | `active/in_flight` | aguardar result; crash vira lost/in_flight |
| timeout/conexão interrompida tratado | `active/in_flight` | gravar `lost/unknown` |
| resposta aceita, antes de persistir | `active/in_flight` | result recorder/reconciliação; sem resend |
| após commit accepted/rejected | `released/final` | nenhuma nova invocação da outbox aceita |
| após commit unknown | `lost/unknown` | reconciliação; zero retry cego |

## 24. Lease expirada durante provider call

A lease autoriza trabalho local antes da invocação; não revoga uma request que
já pode estar no provider. Se expirar durante HTTP:

- nenhum worker pode criar nova attempt porque a attempt não resolvida permanece;
- response da attempt exata ainda pode ser persistida por CAS de identity;
- um sweeper pode marcar claim `lost`, preservando `in_flight`;
- owner antigo não pode iniciar segunda chamada;
- callback/reconciliation pode resolver o outcome posteriormente.

Renovar lease durante provider HTTP não é requisito e não substitui o estado
`in_flight`.

## 25. Concorrência e múltiplos workers

1. índice parcial permite no máximo uma attempt `active|lost` por outbox;
2. aquisição usa row lock/CAS tenant-scoped;
3. renewal exige owner/token atuais;
4. revalidation pertence à attempt exata;
5. somente um CAS muda `not_started -> in_flight`;
6. somente um recorder muda `in_flight -> outcome`;
7. zero rows nunca é tratado como sucesso;
8. stale worker não cria nova request identity;
9. worker que perdeu lease não chama provider;
10. resultado real da request exata não é descartado apenas por lease expirada.

## 26. Idempotência e provider request identity

Existem duas identidades distintas:

- `outbound_messages.idempotency_key`: unicidade interna da mensagem preparada;
- `outbound_dispatch_attempts.provider_request_id`: identidade estável da
  tentativa externa.

Se o provider oferecer idempotência real, o adapter deve mapear
`provider_request_id` ao mecanismo oficial suportado. Se não oferecer, o sistema
não finge exactly-once: `in_flight/unknown` bloqueia resend.

Nunca incluir token de acesso na URL, idempotency key ou request identity.

## 27. Retry

- `accepted`: nunca retry;
- `unknown`: nunca retry automático;
- `lost/in_flight`: nunca retry automático;
- `rejected` definitivo: sem retry;
- `rejected` operacional explicitamente retryable: policy futura pode criar
  nova attempt depois de release seguro;
- blocked/indeterminate pré-invocação: não incrementa provider send attempt;
- qualquer retry relê compliance, destination e provider capability;
- nenhuma nova attempt altera destination, template, route, account ou payload
  congelado.

## 28. Callbacks tardios

Contrato futuro:

- callback é tenant/provider-account scoped;
- correlation usa provider message identity quando conhecida;
- callback de outro workspace/account falha fechado;
- callback duplicado é idempotente;
- callback conflitante não sobrescreve outcome sem regra de reconciliação;
- callback nunca converte `unknown` em autorização de retry;
- callback sem correlation forte é armazenado/quarentenado fora do fluxo de
  envio futuro.

Quando o response inicial foi perdido e `provider_message_id` é desconhecido,
um callback pode não ser correlacionável automaticamente. Isso é limitação
operacional, não justificativa para resend.

## 29. Reconciliação futura

Reconciliation poderá usar, quando o provider suportar:

- provider request identity;
- provider message identity;
- callbacks autoritativos;
- consulta externa explícita fora de qualquer transação local;
- revisão manual auditável.

Resultados permitidos devem ser monotônicos e nunca apagar a história ambígua.
O design detalhado de reconciliation fica fora da 14H.

## 30. Commit e rollback

| Componente | Commit/Rollback |
| --- | --- |
| dispatcher | abre e encerra cada UoW curta |
| claim service | nunca chama commit/rollback |
| revalidation integration | nunca chama commit/rollback |
| invocation boundary | nunca chama commit/rollback |
| provider adapter | não recebe Session |
| outcome recorder | nunca chama commit/rollback |
| callback/reconciliation | contratos futuros com UoW própria |

Um permit não commitado é inválido. Um resultado externo não pode ser perdido
por rollback silencioso; se a persistência falhar, a attempt continua
`in_flight` e entra em reconciliação, nunca em resend cego.

## 31. Reason codes conceituais

Claim:

```text
dispatch_claim_acquired
dispatch_already_claimed
dispatch_claim_conflict
dispatch_claim_renewed
dispatch_claim_inactive
dispatch_lease_expired
dispatch_ownership_lost
dispatch_claim_released_before_invocation
dispatch_claim_lost_unresolved
```

Boundary:

```text
provider_invocation_reserved
provider_invocation_fence_lost
provider_invocation_decision_missing
provider_invocation_decision_not_passed
provider_invocation_decision_expired
provider_invocation_margin_insufficient
provider_invocation_outbox_mismatch
provider_invocation_already_started
```

Outcome:

```text
provider_accepted
provider_rejected
provider_outcome_unknown
provider_response_identity_mismatch
provider_outcome_already_recorded
provider_outcome_conflict
provider_outcome_persistence_failed
```

Reason code é enum estável e sanitizado; nunca contém destination, body,
component, credential, URL ou raw response.

## 32. Observabilidade e PII

Eventos futuros mínimos:

```text
dispatch_claim_acquired
dispatch_claim_renewed
send_time_revalidation_completed
provider_invocation_reserved
provider_invocation_started
provider_invocation_completed
provider_invocation_unknown
dispatch_claim_released
dispatch_claim_lost
provider_reconciliation_required
```

Logs e métricas podem conter IDs internos, environment, provider, outcome,
reason e duração. Proibido expor destination, components, token, account/route
reference completa, access token, header, URL autenticada ou provider payload.

## 33. Tenant, environment e account isolation

Toda query e CAS exige `workspace_id`. O permit preserva environment/provider e
deve corresponder ao binding congelado da outbox. Provider account/route não
possui fallback cross-workspace ou cross-environment. Callback futuro exige o
mesmo scope antes de correlacionar outcome.

## 34. Avaliação do schema 0018

| Capacidade | Estado | Bloqueador |
| --- | --- | ---: |
| attempt identity | presente e única | não |
| provider request identity | presente e única | não |
| owner/token/lease | presentes | não |
| claim active/released/lost | presente e constrained | não |
| uma attempt não resolvida por outbox | índice parcial presente | não |
| decisão/reasons/freshness | presentes | não |
| not_started/in_flight/accepted/rejected/unknown | presentes | não |
| provider outcome bundle | constrained | não |
| provider exige passed válido no instante de invocação | constraint presente | não |
| release/lost coerente com unresolved | constraints presentes | não |
| transições históricas monotônicas | exige CAS de service | não |
| callback correlation quando message id é conhecido | campos presentes, service futuro | não |
| callback correlation quando message id é desconhecido | limitada pelo provider | não para claim/boundary |
| reconciliation audit detalhado | ausente | não para claim/boundary |
| counter separado de provider invocations | inferível por attempts; legado não autoritativo | não |
| retry schedule por attempt | outbox parcial; policy futura | não para claim/boundary |

## 35. Decisão sobre schema gap

```text
schema gap bloqueador: não
```

Justificativa:

- claim e fencing possuem campos e exclusão concorrente;
- a decisão send-time é persistida na attempt;
- `in_flight` é representável antes do HTTP;
- known e unknown outcomes são representáveis;
- recovery pode preservar states não resolvidos sem backfill;
- transições monotônicas podem ser protegidas por CAS sem migration.

Não criar migration preventiva para callbacks/reconciliation ainda não
desenhados. Se uma sprint futura provar necessidade de correlation/audit
adicional, ela deverá justificar schema separado sem inferir dados legados.

## 36. Próxima sequência

```text
Domain 14I — OperationalDispatchClaimService foundation
Domain 14J — ProviderInvocationBoundaryService foundation
Domain 14K — ProviderOutcomeRecorder foundation
Domain 14L — Operational dispatch integration safety
Provider adapter design
```

Cada sprint exige autorização separada. Nenhuma delas é iniciada
automaticamente.

## 37. Critérios futuros de teste

- aquisição concorrente permite exatamente um owner;
- stale token não renova, libera ou reserva invocação;
- lease expirada antes da reserva bloqueia;
- decisão expirada nunca muda para `in_flight`;
- exatamente um worker faz CAS para `in_flight`;
- rollback pré-commit preserva `not_started`;
- commit `in_flight` bloqueia resend após crash;
- accepted/rejected/unknown são registrados uma vez;
- response exata pode ser gravada após lease expirar;
- outcome conflitante falha fechado;
- PostgreSQL prova locks, índices e CAS;
- nenhum teste chama provider ou rede.

## 38. Segurança operacional

`docs/PROJECT_MAP.md` possui encoding legado inválido e permanece intocado. A
correção deve ocorrer em sprint separada e controlada, não como efeito lateral
do design 14H.

Nenhum secret, URL autenticada, credential, provider payload ou tráfego foi
adicionado por este documento.

## 39. Produção

Produção não está autorizada. Este design não cria dispatcher, adapter, Meta
API, HTTP, callback, reconciliation executável ou envio real.
