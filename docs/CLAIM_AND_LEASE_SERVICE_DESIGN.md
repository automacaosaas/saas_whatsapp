# Claim and lease service design

## Implementação Domain 14K — último fence antes da futura rede

A mesma claim operacional atravessa a boundary. Não existe claim secundária:
`ProviderInvocationBoundaryService` exige a identidade exata e lease futura,
relê a linha e reserva `in_flight` por CAS. Depois dessa transição, renew,
release, reclaim e nova reserva permanecem proibidos.

O claim continua `active` durante a reserva. Outcome posterior e eventual loss
pertencem a services futuros; a Domain 14K não chama provider nem interpreta
resposta externa.

## Implementação Domain 14J — reclaim e concorrência PostgreSQL

`acquire()` também é a única API de reclaim. Uma claim
`active/not_started` com lease futura retorna `already_claimed`; com lease
expirada pelo database time, ela é encerrada por CAS como
`released/lease_expired_reclaimed` e substituída na mesma transação por uma nova
attempt. Rollback restaura integralmente a claim anterior e remove a nova.

O lock da outbox com `FOR UPDATE SKIP LOCKED` serializa aquisição e reclaim por
outbound. Token/attempt identity antigos falham fechado após o commit do
reclaim. `lost`, `in_flight`, `unknown`, bundles inválidos e zero rows nunca são
interpretados como reclaim autorizado. Renew e release concorrentes mantêm
fence exato, com somente um vencedor.

Validação final: `24 passed` no contrato unitário, `8 passed` no conjunto
PostgreSQL direcionado, suíte normal `2509 passed, 130 skipped` e PostgreSQL
completo `2639 passed, 0 skipped`.

## Implementação Domain 14I — operational dispatch claim

`OperationalDispatchClaimService` agora cria e mantém a mesma
`OutboundDispatchAttempt` durante a futura revalidation. A API oferece
`acquire`, `validate`, `renew` e `release_before_invocation`, sempre
tenant/environment-scoped, com DTOs frozen e token omitido de `repr`.

Aquisição usa database time e `SKIP LOCKED` no PostgreSQL. Renewal e release
exigem attempt/workspace/outbox/owner/token/provider request exatos, claim
`active`, lease futura e outcome `not_started`; zero rows falha fechado. O
service não faz commit/rollback e não altera outcome para `in_flight`.

## Atualização Domain 14H — lifecycle operacional do dispatch claim

O claim operacional nasce antes da revalidation em uma
`OutboundDispatchAttempt` própria. O futuro `OperationalDispatchClaimService`
será database-only e controlará aquisição, renewal pré-invocação, release seguro
e loss sem abrir provider network.

Depois de decisão `passed`, não existe segundo claim. O boundary reserva a
invocação na mesma attempt por CAS `not_started -> in_flight` e commit. Renewal
para antes desse CAS. Se a lease expira durante a chamada, outro worker continua
impedido de enviar e uma resposta da attempt exata ainda pode ser persistida por
attempt/token/request identity.

`active/not_started` pode ser liberado antes da rede. `in_flight/unknown`
unresolved vira `lost` e bloqueia retry cego. O contrato completo está em
`docs/OPERATIONAL_DISPATCH_AND_PROVIDER_INVOCATION_BOUNDARY_DESIGN.md`.

## Atualização Domain 14G — gate final do fence de dispatch

`FencedSendTimeRevalidationService.validate_continuation()` relê a mesma
`OutboundDispatchAttempt` imediatamente após a decisão e antes da futura
fronteira de provider. No PostgreSQL, a leitura usa row lock; em todos os
bancos, o caller continua responsável pela transação.

O gate exige claim `active`, owner/token/attempt exatos, lease ainda futura,
provider outcome `not_started`, outbox não terminal, binding completo e decisão
`passed` ainda fresca. Decisão ausente, bloqueada, indeterminada, inválida ou
expirada falha fechado. Nenhum lock é convertido em provider invocation nesta
sprint.

Permanece obrigatório:

```text
claim de preparation != claim de dispatch
revalidation passed != provider invoked
```

## Atualização Domain 14F — fence da decisão send-time

`FencedSendTimeRevalidationService` não adquire, renova nem libera claim. Ele
aceita somente uma `OutboundDispatchAttempt` já `active`, com owner, token,
attempt identity e lease exatos. O row lock protege a avaliação transacional e
o update final repete todos os predicados de ownership e freshness.

Essa decisão preserva a separação permanente:

```text
claim de preparation != claim de dispatch
```

Commit e rollback continuam responsabilidade do caller. Perda de ownership,
lease expirada, provider já iniciado ou zero rows no fence falham fechado e não
alteram provider outcome.

## 1. Sumario

1. Status, objetivo e escopo
2. Fontes de verdade e estado atual
3. Terminologia
4. Invariantes
5. Componente e fronteira
6. Configuracao
7. APIs
8. Resultados
9. Status claimable
10. Condicoes atomicas
11. Claim individual
12. Claim em lote
13. Relogio
14. PostgreSQL
15. SQLite
16. Lease, owner e token
17. Attempts
18. Renewal e heartbeat
19. Release e abandono
20. Expiracao, reclaim e sweeper
21. Stale worker
22. Transacoes
23. Eligibility, guard, outbox e dual-FK
24. Tenant e environment
25. Falhas, observabilidade e seguranca
26. Maquinas de estado e pseudocodigo
27. Testes e implementacao futura
28. Criterios de aceite

## 2. Status

Status: design canonico concluido na Domain 13D e foundation implementada na Domain 13E.

`ReminderJobClaimService` agora implementa ownership temporario, claim individual, batch, renewal, release e validacao read-only. O componente continua sem orquestrador, heartbeat automatico, scheduler, outbox, guard, provider ou envio.

Producao continua nao autorizada.

## 3. Objetivo

Fechar o contrato de aquisicao, renovacao, validacao, liberacao e recuperacao de ownership temporario sobre `ReminderJob`, sem delegar decisoes essenciais para a implementacao.

O claim existe para reduzir processamento concorrente e proteger mutacoes internas. Ele nao substitui eligibility, guardrails, constraints, outbox ou autorizacao de envio.

## 4. Escopo

O design cobre:

- claim individual e tenant-scoped;
- claim em lote tenant-scoped;
- lease limitada;
- owner tecnico e token de ownership;
- attempts de preparacao;
- clock autoritativo;
- PostgreSQL e SQLite;
- renewal, release e reclaim;
- stale-worker protection;
- fronteiras transacionais;
- resultados, erros, logs, metricas e testes futuros.

## 5. Nao escopo

O `ReminderJobClaimService` nao:

- avalia consentimento, opt-out, template ou Channel Policy;
- executa `DeliveryEligibilityService` ou `DeliveryGuard`;
- cria, reutiliza ou altera `OutboundMessage`;
- renderiza conteudo ou seleciona provider;
- chama provider ou envia WhatsApp;
- implementa scheduler, backoff, dead-letter ou dispatch retry;
- faz commit ou rollback;
- corrige dados legados silenciosamente;
- autoriza producao.

## 6. Fontes de verdade atuais

Campos reais de `ReminderJob` usados pelo contrato:

- identidade e tenant: `id`, `workspace_id`;
- execucao: `status`, `channel`, `scheduled_for`, `environment`;
- lease: `locked_at`, `locked_by`, `lock_token`, `lock_expires_at`;
- tentativas: `attempt_count`, `max_attempts`, `last_attempt_at`, `next_attempt_at`;
- idempotencia: `idempotency_key`;
- compatibilidade: `outbound_message_id`;
- relacao canonica: `prepared_outbound_message`, derivada de `OutboundMessage.reminder_job_id`.

Status reais:

```text
pending
locked
ready
sent_to_outbox
sent
skipped
cancelled
failed
expired
```

A migration atual e `0015_delivery_preparation_schema_foundation`. A constraint de lease ainda aceita o par legado `locked_at`/`locked_by`; esse par nao representa uma lease operacional valida.

## 7. Definicao canonica de claim

Claim e a aquisicao atomica e temporaria do direito exclusivo de um worker tentar processar um `ReminderJob`, durante uma lease limitada e sob um token de ownership especifico.

```text
claim obtido
!= eligibility positiva
!= DeliveryGuard aprovado
!= outbox criada
!= envio autorizado
!= entrega realizada
```

Um claim bem-sucedido somente permite iniciar trabalho interno de preparacao.

## 8. Definicao canonica de lease

A lease operacional e o conjunto completo:

```text
locked_at
locked_by
lock_token
lock_expires_at
```

Estados canonicos:

- ausente: os quatro campos nulos;
- ativa: os quatro preenchidos, owner/token nao vazios e `lock_expires_at > database_now`;
- expirada: os quatro preenchidos e `lock_expires_at <= database_now`;
- legado/indeterminado: qualquer par antigo sem token/expiracao ou qualquer combinacao parcial.

A lease nunca e infinita, nunca autoriza envio e nunca pode ser manipulada somente pelo owner.

## 9. Invariantes

1. Toda mutacao usa `workspace_id` e `job_id` juntos.
2. Environment e obrigatorio e deve corresponder exatamente.
3. Apenas um claim confirmado incrementa `attempt_count`.
4. Renewal nao incrementa attempts.
5. Cada aquisicao ou reclaim gera token novo.
6. Cada job de um batch recebe token diferente.
7. Token antigo nunca altera lease nova.
8. Lease ativa e requisito para renewal, release e futura persistencia de resultado.
9. Estado parcial, nulo ou desconhecido falha de forma fechada.
10. Outbox canonica ou link legado existente impede nova preparacao normal.
11. O service executa SQL/flush, mas nao commit ou rollback.
12. `UNIQUE(outbound_messages.reminder_job_id)` continua sendo a garantia atomica final de uma outbox por job.

## 10. Componente canonico

Nome aprovado:

```text
ReminderJobClaimService
```

Responsabilidades:

- adquirir um claim;
- adquirir claims devidos em lote;
- renovar lease;
- liberar lease;
- validar ownership para diagnostico;
- fazer reclaim atomico de lease expirada pelas mesmas APIs de claim;
- atualizar metadata de tentativa definida neste documento;
- retornar resultados estruturados.

O service recebe uma `Session` existente e dependencias explicitas de configuracao/token. Nao cria sessao e nao controla a unidade de trabalho.

## 11. Configuracao obrigatoria

Configuracoes futuras, todas explicitas e validadas no startup:

| Configuracao | Recomendado | Limite | Regra |
| --- | ---: | ---: | --- |
| lease inicial | 60 segundos | 15 a 120 segundos | tempo de preparacao, nunca dispatch |
| ownership total | 300 segundos | fixo inicial | contado desde `locked_at` |
| batch maximo | 25 jobs | 1 a 100 | caller informa `limit <= maximo` |
| lock timeout PostgreSQL | 2 segundos | 1 a 5 segundos | falha retryable, nunca `not_claimable` |

Nao existe fallback para `production`. Ausencia, valor invalido ou environment nao autorizado impede inicializacao do worker.

Override de duracao e permitido somente para chamador interno, dentro dos limites. O service nao possui valor infinito nem constante permissiva escondida.

## 12. Owner

`locked_by` e um identificador tecnico de instancia de worker:

- obrigatorio, trimado, nao vazio e com no maximo 255 caracteres;
- estavel durante a lease;
- nao e PII nem credencial;
- util para diagnostico, mas insuficiente para autorizar mutacao.

Exemplo conceitual: ID aleatorio da instancia do worker. Nome de pessoa, telefone, email, nome de clinica, token de autenticacao ou segredo sao proibidos.

## 13. Ownership token e fencing

`lock_token` e um **ownership token da lease**.

Formato aprovado: UUID v4 textual, gerado por fonte criptograficamente segura e injetavel para testes. O token muda em toda aquisicao/reclaim, e comparado exatamente e e retornado somente ao chamador interno.

```text
UUID aleatorio != fencing token monotonico
```

O UUID protege mutacoes persistentes porque todo `UPDATE` autoritativo inclui `workspace_id + job_id + lock_token + lease ativa`. Ele nao ordena efeitos externos e nao bloqueia uma chamada irreversivel ja iniciada.

Fencing monotonico nao e necessario nesta fase porque o worker de preparacao nao pode chamar provider. Caso o dominio passe a executar efeitos externos sob a lease, sera obrigatoria nova decisao de fencing/idempotencia no sistema externo.

## 14. APIs aprovadas

```text
claim_job(workspace_id, job_id, environment, owner, lease_duration) -> ClaimResult
claim_due_jobs(workspace_id, environment, owner, lease_duration, limit) -> ClaimBatchResult
renew_claim(workspace_id, job_id, environment, owner, lock_token, lease_duration) -> LeaseMutationResult
release_claim(workspace_id, job_id, environment, owner, lock_token) -> LeaseMutationResult
validate_claim(workspace_id, job_id, environment, owner, lock_token) -> ClaimValidationResult
```

Nao existe `abandon_claim` na primeira versao. Retry, backoff, failure reason e transicao de workflow pertencem ao futuro orquestrador. `release_claim` e neutro.

Nao existe API publica separada de reclaim; `claim_job` e `claim_due_jobs` podem substituir atomicamente lease expirada.

## 15. Resultados estruturados

Familias aprovadas:

```text
Claimed
NotClaimable
Indeterminate
```

`Claimed` retorna somente IDs tecnicos, environment, owner, token, `locked_at`, `lock_expires_at` e novo `attempt_count`.

Reasons internas:

```text
claimed
not_found_or_not_visible
not_due
active_lease
contention_lost
attempts_exhausted
terminal_status
already_prepared
invalid_environment
invalid_attempt_state
invalid_legacy_state
partial_lease_state
invalid_schedule_state
ownership_lost
renewal_limit_reached
```

Job inexistente e job de outro workspace produzem externamente o mesmo `not_found_or_not_visible`. Diagnostico posterior a zero rows e somente observacional; a garantia permanece no statement condicional.

Falha de banco, timeout, deadlock ou erro inesperado nunca vira `NotClaimable`.

## 16. Matriz real de status claimable

| Status real | Claimable? | Condicao | Comportamento |
| --- | ---: | --- | --- |
| `pending` | Sim | due, lease totalmente vazia, attempts validos, sem outbox | claim inicial; muda para `locked` |
| `locked` | Sim, somente reclaim | lease completa expirada e demais predicates validos | novo owner/token/tempo; permanece `locked` |
| `ready` | Nao | resultado anterior pode estar stale | exige fluxo futuro explicito |
| `sent_to_outbox` | Nao | preparacao ja persistida | dispatcher/outbox assume |
| `sent` | Nao | terminal | nenhuma acao do ClaimService |
| `skipped` | Nao | terminal de negocio | nenhuma acao |
| `cancelled` | Nao | terminal | nenhuma acao |
| `failed` | Nao | semantica atual e ambigua | retry policy futura deve transicionar explicitamente para `pending` |
| `expired` | Nao | terminal temporal | nenhuma acao |

Nao existe status `due`, `exhausted` ou `dead_letter` no model atual. O ClaimService nao os inventa nem transforma `failed` em retry automatico.

## 17. Due e ordenacao

Um job esta due somente quando:

```text
scheduled_for <= database_now
AND (next_attempt_at IS NULL OR next_attempt_at <= database_now)
```

Ordem deterministica do batch:

```text
effective_due_at = COALESCE(next_attempt_at, scheduled_for)
effective_due_at ASC
scheduled_for ASC
created_at ASC
id ASC
```

Nao existe prioridade no model; nenhuma prioridade e inventada.

## 18. Predicates atomicos obrigatorios

Todo claim exige no mesmo statement/transacao:

- `workspace_id = :workspace_id`;
- `id = :job_id` ou ID selecionado pelo batch tenant-scoped;
- `environment = :environment` e environment permitido;
- `scheduled_for <= database_now`;
- `next_attempt_at IS NULL OR next_attempt_at <= database_now`;
- `attempt_count IS NOT NULL`;
- `max_attempts IS NOT NULL` e positivo;
- `attempt_count >= 0 AND attempt_count < max_attempts`;
- estado claimable exato: `pending` com lease vazia ou `locked` com lease completa expirada;
- `outbound_message_id IS NULL`;
- `NOT EXISTS` outbox canonica por `reminder_job_id`;
- `idempotency_key` presente e nao vazio;
- IDs estruturais obrigatorios presentes;
- nenhum estado parcial/legado ambiguo.

Ausencia de qualquer condicao resulta em zero rows e nunca em claim permissivo.

## 19. Claim individual

Contrato:

```text
claim_job(
    workspace_id,
    job_id,
    environment,
    owner,
    lease_duration,
)
```

Efeitos atomicos quando adquirido:

- status passa de `pending` para `locked`, ou permanece `locked` em reclaim;
- `locked_at = database_now`;
- `locked_by = owner`;
- `lock_token = novo UUID v4`;
- `lock_expires_at = database_now + lease_duration`;
- `attempt_count = attempt_count + 1`;
- `last_attempt_at = database_now`;
- `next_attempt_at = NULL`;
- linha atualizada e retornada.

Zero rows significa resultado esperado de nao aquisicao ou estado indeterminado apos diagnostico tenant-scoped. Tentativa perdedora nao incrementa attempts.

## 20. Estrategia PostgreSQL individual

Estrategia autoritativa: um unico `UPDATE ... WHERE ... RETURNING`, sem `SELECT` previo como garantia.

Claim individual nao usa `SKIP LOCKED`. O update de uma linha pode aguardar lock concorrente por tempo curto; `lock_timeout` controlado transforma espera excessiva em erro retryable propagado ao orquestrador.

O statement usa clock do banco tanto no predicate quanto nos timestamps. Commit confirma claim e incremento; rollback desfaz ambos.

## 21. Claim em lote

Contrato:

```text
claim_due_jobs(
    workspace_id,
    environment,
    owner,
    lease_duration,
    limit,
)
```

O batch e sempre por workspace. Nao existe batch global publico na primeira versao. Um orquestrador futuro pode alternar workspaces e chamar a API tenant-scoped; isso evita vazamento e permite fairness externa.

`limit` e obrigatorio, positivo e limitado pela configuracao. Cada job recebe token proprio.

## 22. PostgreSQL batch e SKIP LOCKED

Claim em lote usa:

```text
SELECT ... FOR UPDATE SKIP LOCKED
```

na mesma transacao curta que atualiza as leases.

Fluxo:

1. selecionar candidatos com todos os predicates;
2. ordenar deterministicamente;
3. aplicar `FOR UPDATE SKIP LOCKED` e `LIMIT`;
4. gerar token distinto para cada ID selecionado;
5. atualizar cada linha ainda sob row lock;
6. incrementar attempts e retornar claims;
7. caller faz commit imediato.

O row lock termina no commit; a lease persistida continua. `SKIP LOCKED` evita espera por candidatos disputados, mas nao substitui token/expiracao e pode causar starvation. Batch pequeno, ordenacao estavel, metricas de idade e alternancia de workspace mitigam o risco.

## 23. Fairness

Nao ha fairness global garantida na primeira versao porque a API e tenant-scoped. O orquestrador futuro deve usar round-robin ou fila de workspaces, limite de 25 e metrica de idade do job mais antigo.

Um workspace volumoso nao deve ser processado por chamada global sem limite. Starvation prolongada e sinal operacional, nao motivo para ignorar predicates.

## 24. Relogio autoritativo

PostgreSQL usa relogio do banco como autoridade para aquisicao, due, expiracao, renewal e reclaim. O instante e obtido dentro do statement/transacao (`transaction_timestamp()` ou expressao SQLAlchemy equivalente) e retornado ao chamador.

O clock da aplicacao nao decide ownership em PostgreSQL. Isso evita clock skew entre workers.

SQLite usa um instante UTC aware injetado pela camada de compatibilidade e reutilizado em todos os predicates/updates da operacao. Isso melhora determinismo local, mas nao promete coordenacao multi-worker equivalente.

## 25. Comportamento SQLite

SQLite fornece compatibilidade funcional, nao referencia concorrente produtiva:

- conditional update para claim individual;
- transacao curta;
- sem `SKIP LOCKED`;
- batch restrito a `limit=1`;
- um worker recomendado;
- mesmos tipos de resultado;
- nenhum claim multi-instancia de producao.

```text
SQLite: compatibilidade funcional
PostgreSQL: referencia concorrente
```

## 26. Attempts e max_attempts

`ReminderJob.attempt_count` conta tentativas de preparacao. `OutboundMessage.attempt_count` conta dispatch; nunca sao sincronizados.

Regras:

- somente claim/reclaim adquirido incrementa;
- renewal, validate e release nao incrementam;
- incremento ocorre no mesmo update do claim;
- `NULL`, negativo, `max_attempts NULL`, zero ou negativo falham de forma fechada;
- `attempt_count < max_attempts` permite claim;
- o claim pode elevar o contador exatamente a `max_attempts`;
- `attempt_count >= max_attempts` impede novo claim;
- tentativa perdedora e rollback nao contam.

O service apenas recusa attempts exhausted; nao marca `failed`, `expired` ou estado inexistente `exhausted`. Essa transicao pertence ao workflow futuro.

Se a ultima tentativa confirmada expirar, o job fica `locked` expirado e nao reclaimable por limite. Recovery operacional futuro deve classificar e finalizar esse estado sem resetar contador.

## 27. Renewal

Contrato:

```text
renew_claim(workspace_id, job_id, environment, owner, lock_token, lease_duration)
```

Predicate autoritativo:

- workspace/job/environment correspondem;
- status `locked`;
- owner e token correspondem;
- lease completa e ainda ativa;
- nao existe outbox canonica ou link legado;
- nova expiracao e maior que a atual;
- nova expiracao nao ultrapassa `locked_at + 300 segundos`.

Nova expiracao proposta: `database_now + lease_duration`. Se ela reduzir ou mantiver a expiracao, zero rows. Renewal nao altera `locked_at`, token, owner, attempts, status ou retry metadata.

Lease expirada nunca e renovada. Falha de banco e propagada; zero rows significa ownership perdido, estado alterado ou limite de renovacao.

## 28. Heartbeat

Nao existe heartbeat oculto no service. Para operacoes que possam exceder a lease, o orquestrador chama `renew_claim` explicitamente.

Recomendacao para lease de 60 segundos:

- verificar/renovar a cada 20 segundos;
- nunca iniciar persistencia critica com menos de 20 segundos restantes;
- parar cooperativamente se renewal falhar ou exceder timeout;
- respeitar ownership total maximo de 300 segundos.

Worker que nao consegue renovar deve parar antes de persistir resultado.

## 29. Release

Contrato:

```text
release_claim(workspace_id, job_id, environment, owner, lock_token)
```

Release exige lease completa e ativa, status `locked`, owner/token/environment correspondentes e ausencia de outbox. Em um update atomico:

- limpa os quatro campos da lease;
- muda status de `locked` para `pending`;
- nao altera attempts, `last_attempt_at`, `next_attempt_at`, outbox ou reasons.

Lease expirada, token antigo, owner divergente, outbox existente ou job finalizado nao sao liberados. Worker antigo nunca limpa lease nova.

Antes de release por bloqueio/falha, o futuro orquestrador deve aplicar sua decisao de status/retry em mutacao protegida. Release isolado pode tornar o job imediatamente due e nao substitui backoff.

## 30. Abandono

Nao existe `abandon_claim` na primeira versao.

Motivo, retry, backoff, `failure_reason`, dead-letter e auditoria pertencem ao futuro workflow de preparacao. O ClaimService oferece release neutro; crash simplesmente deixa a lease expirar.

Nenhum novo campo e necessario para abandono nesta fase.

## 31. Expiracao e reclaim

Lease completa expirada e diretamente reclaimable pelas APIs de claim, sem limpeza previa:

- status deve ser `locked`;
- `lock_expires_at <= database_now`;
- novo owner/token/timestamps substituem a lease anterior;
- attempts incrementam;
- `last_attempt_at` atualiza;
- `next_attempt_at` limpa;
- stale worker perde ownership.

Race entre renewal e reclaim e resolvida pelos predicates atomicos: apenas um statement pode observar e modificar a combinacao valida.

## 32. Sweeper

Sweeper nao e requisito de corretude. Reclaim atomico garante recuperacao.

Um sweeper futuro pode somente observar leases expiradas, attempts exhausted e idade, emitindo metricas/alertas ou encaminhando workflow explicito. Ele nao limpa lease ativa, reseta attempts, cria outbox, cruza workspace/environment, marca sucesso ou chama provider.

## 33. Validate claim

`validate_claim` e read-only e serve para diagnostico ou cancelamento cooperativo. Ele verifica tenant, environment, owner, token, status e lease ativa.

```text
validate_claim read-only: pre-checagem
conditional mutation: garantia autoritativa
```

Nunca usar `validate_claim` seguido de update sem token. Toda mutacao revalida ownership no proprio statement/transacao.

## 34. Stale worker protection

Cenario:

```text
Worker A recebe token A
lease A expira
Worker B faz reclaim e recebe token B
Worker A termina atrasado
```

Qualquer mutacao de A inclui token A e lease ativa; afeta zero rows. A nao cria outbox, nao muda status, nao limpa lease B, nao renova, nao altera attempts e nao marca sucesso.

Efeitos externos continuam fora desse mecanismo. Como token aleatorio nao e fencing monotonico, provider nunca pode ser chamado pelo worker de preparacao.

## 35. Fronteiras transacionais

### Transacao A - claim

```text
atomic claim ou batch
increment attempt
persist lease
flush
caller commit imediato
```

Rollback desfaz lease e incremento. O service nao faz commit.

### Fora da transacao

```text
carregar contexto minimizado
executar DeliveryEligibilityService read-only
executar DeliveryGuard read-only
montar preparacao em memoria
heartbeat explicito se necessario
```

Nao manter transacao/row lock durante rede, IA, provider, parsing pesado ou espera longa.

### Transacao B futura - preparacao autoritativa

```text
recarregar workspace/job/token
validar lease ativa
revalidar condicoes criticas
reevaluar eligibility e guard conforme contrato futuro
validar snapshot
criar/reutilizar outbox sob unique
atualizar status para sent_to_outbox
limpar lease
caller commit
```

Essa transacao pertence a sprint futura e nao ao ClaimService.

## 36. Eligibility e DeliveryGuard

Prefiltros estruturais baratos pertencem ao claim. Avaliacao autoritativa ocorre depois do claim:

```text
claim
-> DeliveryEligibilityService
-> DeliveryGuard
-> preparacao transacional futura
```

O ClaimService nao interpreta `eligible`, `not_eligible`, `passed`, `blocked` ou `indeterminate`.

Quando eligibility/guard bloqueia ou fica indeterminate, o orquestrador futuro persiste decisao/retry em mutacao protegida e finaliza a lease. Erro inesperado e propagado; crash deixa lease expirar. Ownership perdido interrompe processamento.

```text
claim != eligibility
claim != DeliveryGuard
claim != outbox
claim != envio
```

## 37. Outbox, idempotencia e dual-FK

Um job com outbox canonica (`OutboundMessage.reminder_job_id`) nao e claimable para nova preparacao. `NOT EXISTS` faz parte do predicate, e a unique continua protegendo a futura Transacao B.

`ReminderJob.outbound_message_id` e legado view-only. Regras:

- valor legado nao nulo bloqueia claim normal;
- link canonico existente bloqueia claim;
- divergencia entre links e `Indeterminate`/manutencao;
- o ClaimService nao faz dual-write, reparo, exclusao ou escolha entre outboxes;
- dispatch retry pertence a outbox/dispatcher.

Claim nao substitui unique; unique nao substitui claim. `IntegrityError` futuro deve causar rollback e recarga tenant-scoped, nunca provider duplicado.

## 38. Tenant scope e environment

Todas as APIs exigem `workspace_id`. Nenhuma mutacao usa `job_id` isoladamente.

Environment tambem e obrigatorio e limitado a:

```text
development
staging
production
```

`NULL`, vazio, desconhecido, case divergente ou mismatch resultam em nao claim/entrada invalida. Worker de staging nunca reivindica production. Nao existe fallback para production.

Batch global nao pertence a API v1. Logs de `not_found_or_not_visible` nao revelam se o ID existe em outro tenant.

## 39. Matriz de operacoes

| Operacao | Requer token | Requer lease ativa | Incrementa attempt | Altera status | Cria outbox |
| --- | ---: | ---: | ---: | ---: | ---: |
| claim inicial | Nao | Nao; exige lease vazia | Sim | `pending -> locked` | Nao |
| reclaim expirado | Novo token | Lease anterior expirada | Sim | permanece `locked` | Nao |
| batch claim | Nao | Vazia ou expirada por job | Sim por job | para `locked` | Nao |
| renew | Sim | Sim | Nao | Nao | Nao |
| validate | Sim | Sim para positivo | Nao | Nao | Nao |
| release | Sim | Sim | Nao | `locked -> pending` | Nao |
| preparacao futura | Sim | Sim | Nao | pode ir a `sent_to_outbox` | Sim, fora deste service |

## 40. Maquinas de estado

Lease normal:

```text
unlocked/pending
-> claimed/locked
-> renewed/locked
-> released/pending
```

Recovery:

```text
claimed/locked
-> expired/locked
-> reclaimed/locked por outro worker
```

Worker obsoleto:

```text
token A
-> lease A expira
-> token B emitido
-> qualquer mutacao com token A afeta zero rows
```

Preparacao futura:

```text
claim
-> eligibility
-> DeliveryGuard
-> preparacao transacional
-> outbox
-> status sent_to_outbox e lease limpa
```

Attempts exhausted:

```text
claim final confirmado
-> lease expira
-> attempt_count == max_attempts
-> reclaim recusado
-> workflow futuro finaliza/alerta
```

## 41. Pseudocodigo - claim individual

```text
new_token = uuid4()
database_now = database clock

UPDATE reminder_jobs
SET status = 'locked',
    locked_at = database_now,
    locked_by = owner,
    lock_token = new_token,
    lock_expires_at = database_now + lease_duration,
    attempt_count = attempt_count + 1,
    last_attempt_at = database_now,
    next_attempt_at = NULL
WHERE workspace_id = :workspace_id
  AND id = :job_id
  AND environment = :environment
  AND due predicates
  AND valid attempts predicates
  AND (
        status = 'pending' AND lease fields all NULL
        OR status = 'locked' AND complete lease expired
      )
  AND outbound_message_id IS NULL
  AND NOT EXISTS canonical outbox
RETURNING minimized claim fields
```

Zero rows nao e erro sistemico; classificar tenant-scoped sem transformar falha de banco em dominio.

## 42. Pseudocodigo - batch PostgreSQL

```text
BEGIN
database_now = database clock

candidates = SELECT id
FROM reminder_jobs
WHERE workspace/environment/due/status/attempts/lease/outbox predicates
ORDER BY effective_due_at, scheduled_for, created_at, id
FOR UPDATE SKIP LOCKED
LIMIT limit

FOR each candidate:
    token = uuid4() unique for candidate
    UPDATE candidate under row lock
    SET lease, status, attempt_count + 1,
        last_attempt_at = database_now,
        next_attempt_at = NULL
    RETURN claim

flush and return claims
caller COMMIT
```

## 43. Pseudocodigo - renewal, release e reclaim

Renewal:

```text
UPDATE by workspace/job/environment/owner/token
WHERE status = locked
  AND lease active at database_now
  AND proposed expiry > current expiry
  AND proposed expiry <= locked_at + 300 seconds
SET lock_expires_at = proposed expiry
RETURNING lease fields
```

Release:

```text
UPDATE by workspace/job/environment/owner/token
WHERE status = locked
  AND lease active
  AND no canonical or legacy outbox
SET status = pending,
    locked_at = NULL,
    locked_by = NULL,
    lock_token = NULL,
    lock_expires_at = NULL
```

Reclaim:

```text
same atomic claim
WHERE status = locked
  AND complete lease expired
SET new owner, new token, new timestamps,
    attempt_count = attempt_count + 1
```

## 44. Pseudocodigo - futura mutacao protegida

```text
UPDATE/INSERT preparation result
ONLY IF workspace_id + job_id + lock_token match
AND status = locked
AND lease active at database_now
AND environment matches
AND critical conditions were revalidated
```

Zero rows significa ownership perdido. O caller faz rollback e nao chama provider.

## 45. Falhas de banco

| Falha | Tratamento |
| --- | --- |
| zero rows | resultado de dominio/contencao; diagnostico opcional |
| deadlock | propagar como retryable ao orquestrador |
| serialization failure | rollback da UoW e retry limitado externo |
| lock timeout | propagar; nao converter em `not_claimable` |
| statement timeout | propagar e emitir metrica |
| connection loss | resultado desconhecido ate rollback/reconexao; nao assumir claim |
| unique conflict futuro | rollback e recarga tenant-scoped |
| FK/integrity conflict | erro estrutural/indeterminate; nao corrigir silenciosamente |
| erro inesperado | propagar; sem `except Exception` permissivo |

O ClaimService nao implementa retry infinito.

## 46. Observabilidade

Metricas futuras:

```text
claim_attempt_total
claim_success_total
claim_contention_total
claim_expired_recovery_total
claim_renewal_total
claim_renewal_failure_total
claim_release_total
claim_duration_seconds
active_leases
expired_leases
attempts_exhausted_total
claim_oldest_due_seconds
```

Logs minimizados podem conter workspace/job IDs, environment, owner sanitizado, resultado, reason, attempt count e duracao.

Nao registrar destination, telefone, conteudo, dados clinicos, token completo, credencial, provider secret ou payload. Token pode ser omitido ou representado por hash operacional nao reversivel/truncado.

## 47. Seguranca

- tenant e environment entram em todo predicate;
- token nunca e exposto em endpoint publico;
- owner nao e PII;
- lease tem limite inicial e total;
- stale worker perde capacidade de persistir;
- production exige configuracao explicita e continua desautorizada;
- ClaimService nao acessa provider nem dados clinicos;
- nenhuma chamada externa ocorre sob a lease de preparacao;
- resultados cross-workspace sao indistinguiveis externamente.

## 48. Fail-closed

Nunca produzem claim:

- attempts ou max attempts nulos/invalidos;
- status desconhecido ou nao claimable;
- environment nulo/desconhecido/divergente;
- lease parcial ou par legado sem token/expiracao;
- token sem owner ou expiracao sem inicio;
- outbox canonica, link legado ou dual-FK divergente;
- workspace inconsistente;
- schedule invalido ou nao due;
- idempotency key vazia;
- dados estruturais minimos ausentes.

O service nao normaliza esses dados.

## 49. Evidencias PostgreSQL disponiveis

A fundacao de schema e o caminho basico do ClaimService foram validados:

- PostgreSQL 16.14 em Docker 29.1.5;
- `base -> head`;
- `0014 -> 0015 -> 0014 -> 0015`;
- FK composta e cross-workspace;
- unique concorrente com duas sessoes;
- multiplos `NULL`;
- uma unica outbox final;
- claim individual com `UPDATE ... RETURNING` e clock do banco;
- batch simples com `FOR UPDATE SKIP LOCKED`, ordem e tokens individuais;
- renewal, release, reclaim expirado e outbox existente;
- duas execucoes consecutivas do arquivo PostgreSQL do ClaimService, `5 passed` e zero skips em cada.

Concorrencia pesada, batches disjuntos entre sessoes, starvation, renewal versus reclaim e stale worker concorrente continuam reservados a Domain 13F.

## 50. Matriz de testes

| Grupo | Casos obrigatorios |
| --- | --- |
| claim basico | valido, inexistente, outro workspace, environment divergente/nulo, nao due |
| status | todos os nove status reais, pending unlocked, locked ativo/expirado/legado |
| attempts | nulos, invalidos, abaixo do limite, claim final, limite atingido/excedido |
| lease | vazia, ativa, expirada, parcial, token/owner incorretos |
| concorrencia | basico PostgreSQL entregue; duas sessoes, um vencedor, batch disjunto e starvation ficam na 13F |
| renewal | sucesso, cedo demais, apos expiracao, token antigo, limite total |
| release | sucesso, token antigo, lease expirada, outro worker, outbox existente |
| reclaim | novo token, incremento, stale worker bloqueado, race com renewal |
| outbox | canonica existente, link legado, dual-FK divergente, unique final |
| transacao | flush sem commit, rollback, deadlock, timeout, connection loss |
| dialeto | PostgreSQL real e SQLite single-worker |
| seguranca | tenant/environment, logs sem PII/token, nenhum provider |
| fronteira | nenhuma outbox criada, nenhum commit interno, nenhum guard executado |

## 51. Plano de implementacao futura

### Domain 13E - Claim and lease service foundation

Status: concluida.

Arquivos implementados:

```text
app/services/reminder_job_claim_service.py
app/tests/test_reminder_job_claim_service.py
app/tests/test_reminder_job_claim_service_postgresql.py
```

Foram entregues tipos de resultado, validacao de input, claim individual atomico, batch tenant-scoped, compatibilidade SQLite, caminho PostgreSQL, renewal, release, validate e contrato sem commit.

### Domain 13F - Claim and lease PostgreSQL concurrency tests

Arquivo provavel:

```text
app/tests/test_reminder_job_claim_postgresql.py
```

Validar `UPDATE RETURNING`, `SKIP LOCKED`, batches disjuntos, lock timeout, renewal/reclaim race e stale worker.

### Domain 13G - Delivery preparation transaction design

Fechar a Transacao B, reavaliacao autoritativa, criacao/reuso de outbox, status e finalizacao da lease. Nao conectar provider.

## 52. Riscos restantes

- concorrencia basica PostgreSQL foi validada, mas a matriz multi-worker pesada ainda nao;
- UUID nao protege efeito externo ja iniciado;
- heartbeat e cancelamento cooperativo dependem do orquestrador;
- attempts exhausted apos crash exige workflow de finalizacao;
- fairness entre workspaces ainda e externa;
- SQLite nao representa concorrencia produtiva;
- dual-FK permanece ate migration futura;
- Transacao B e `DeliveryGuard` ainda nao existem;
- producao continua nao autorizada.

## 53. Criterios de aceite do design

- service, APIs, inputs e resultados definidos;
- status claimable mapeados com valores reais;
- predicates atomicos fechados;
- clock PostgreSQL e compatibilidade SQLite decididos;
- claim individual sem select permissivo;
- batch com `FOR UPDATE SKIP LOCKED` decidido;
- owner, token e limite de lease fechados;
- attempts e `max_attempts` fechados;
- renewal, heartbeat, release, reclaim e sweeper fechados;
- stale worker protegido em toda mutacao persistente;
- tenant, environment, outbox e dual-FK tratados fail-closed;
- eligibility e guard mantidos fora do ClaimService;
- transacoes curtas e sem commit interno;
- erros, observabilidade, seguranca e testes futuros definidos;
- nenhuma integracao operacional, scheduler, outbox ou provider criada;
- producao nao autorizada.

## 54. Registro de implementacao Domain 13E

Service real:

```text
app/services/reminder_job_claim_service.py
```

APIs reais:

```text
claim_job(...)
claim_due_jobs(...)
renew_claim(...)
release_claim(...)
validate_claim(...)
```

Contratos estruturados:

```text
ClaimDisposition
ClaimFailureReason
ClaimedJob
ClaimResult
ClaimBatchResult
LeaseMutationResult
ClaimValidationResult
```

Implementacao:

- claim individual usa um unico `UPDATE` condicional com `RETURNING`;
- zero rows gera diagnostico posterior tenant-scoped, sem conceder ownership;
- PostgreSQL usa `transaction_timestamp()` e `set_config(..., is_local=true)` para lock timeout;
- batch PostgreSQL seleciona candidatos ordenados com `FOR UPDATE SKIP LOCKED` e atualiza cada linha ainda sob row lock;
- SQLite usa clock UTC aware injetavel, conditional updates e batch limitado a `limit=1`;
- cada claim/reclaim gera UUID v4 novo; cada item do batch PostgreSQL recebe token distinto;
- somente claim adquirido incrementa `attempt_count`, atualiza `last_attempt_at` e limpa `next_attempt_at`;
- renewal preserva token, owner, status e attempts e respeita ownership total de 300 segundos;
- release ativo limpa a lease e retorna `locked -> pending`, preservando attempts;
- validate e read-only e nao substitui mutacao condicional;
- outbox canonica, link legado e divergencia dual-FK falham de forma fechada;
- service executa statements e `flush`, mas nunca `commit` ou `rollback`;
- nenhum guard, eligibility, scheduler, worker, outbox ou provider e chamado.

Testes:

- `app/tests/test_reminder_job_claim_service.py`: `65 passed` em SQLite;
- `app/tests/test_reminder_job_claim_service_postgresql.py`: `5 passed` em duas execucoes consecutivas, zero skips;
- regressao PostgreSQL da 13C.1: `5 passed`;
- suite normal: `1408 passed, 10 skipped`;
- suite com PostgreSQL descartavel: `1418 passed`, zero skips.

Alembic permaneceu em `0015_delivery_preparation_schema_foundation (head)` e nenhuma migration ou model foi alterado.

Limitacoes:

- SQLite permanece single-worker e nao simula `SKIP LOCKED`;
- UUID v4 e ownership token, nao fencing monotonico;
- heartbeat automatico, recovery, fairness e concorrencia pesada nao pertencem ao service;
- Transacao B, DeliveryGuard, scheduler de jobs, dispatcher, provider e producao continuam desautorizados.

Proxima sprint:

```text
Domain 13F - Claim and lease PostgreSQL concurrency safety
```

## 55. Registro de validacao Domain 13F

A concorrencia do `ReminderJobClaimService` foi validada em PostgreSQL 16 real por
`app/tests/test_reminder_job_claim_concurrency_postgresql.py`.

Garantias comprovadas:

- dois workers disputando o mesmo job produzem exatamente um vencedor e um incremento de attempt;
- dez workers no ultimo attempt permitido terminam em `attempt_count == max_attempts`, sem ultrapassar o limite;
- batches simultaneos sao disjuntos tanto com dez jobs quanto com demanda maior que a oferta;
- row lock mantido por outra transacao e ignorado por `FOR UPDATE SKIP LOCKED`, sem aguardar o lock e preservando a ordem do conjunto visivel;
- workspace e environment continuam isolados durante batches simultaneos;
- reclaim simultaneo de lease expirada possui um vencedor, substitui owner/token e incrementa attempt uma vez;
- token antigo nao valida, nao renova e nao libera a lease nova;
- renewal antes da expiracao impede reclaim; lease expirada permite reclaim e impede renewal;
- release concorrente termina em lease integralmente liberada, nunca parcial;
- rollback externo desfaz lease e attempt; um novo worker pode adquirir depois;
- lock timeout PostgreSQL e propagado como excecao transacional e nao convertido em resultado de dominio;
- outbox canonica, dual-FK divergente e lease legado permanecem fail-closed sob contencao;
- o service continua sem commit interno, outbox, eligibility, guard, scheduler, dispatcher ou provider.

O arquivo concorrente passou cinco vezes consecutivas com `13 passed`, zero skips
e tempos entre `43.56s` e `48.14s`. A regressao dirigida com PostgreSQL terminou
em `122 passed`; a suite normal terminou em `1408 passed, 23 skipped`; e a suite
obrigatoria com PostgreSQL terminou em `1431 passed`, zero skips.

Nenhum defeito de producao foi reproduzido. Portanto,
`app/services/reminder_job_claim_service.py`, models e migrations permaneceram
inalterados.

Limitacoes preservadas:

- UUID v4 continua sendo ownership token, nao fencing monotonico;
- a validacao cobre execucoes finitas e nao prova ausencia de starvation de longa duracao;
- heartbeat automatico, preparation transaction, DeliveryGuard, scheduler,
  dispatcher e autorizacao de producao continuam inexistentes.

Proxima sprint:

```text
Domain 13G - Delivery preparation transaction design
```

## 60. Atualizacao Domain 13G - Consumo do claim pela preparacao

A futura `DeliveryPreparationService` consumira um claim ja adquirido e
confirmado pela Transacao A. Ela nao chamara `claim_job`, nao renovara a lease
automaticamente e nao altera o contrato do `ReminderJobClaimService`.

Na Transacao B, o job sera recarregado por workspace, id, environment, owner e
token, com row lock. A lease devera estar ativa no inicio e sera verificada
novamente no update final com um instante atual do banco. O token continua
autoritativo; owner e uma verificacao adicional de consistencia e diagnostico.

Somente uma finalizacao condicional bem-sucedida pode limpar integralmente
`locked_by`, `lock_token`, `locked_at` e `lock_expires_at`. Se o token divergir,
a lease expirar ou zero rows forem afetadas, toda a escrita de preparacao deve
ser revertida e o resultado sera `OwnershipLost`. Isso impede um stale worker de
persistir outbox ou status depois de reclaim.

O ClaimService permanece sem eligibility, DeliveryGuard, outbox, commit,
scheduler, dispatcher ou provider. Heartbeat automatico e fencing monotonico
continuam fora do escopo.

## 61. Atualizacao Domain 13H - Fronteira com DeliveryGuard executavel

`DeliveryGuard` agora existe, mas nao altera o ClaimService.

O guard observa que o job esta `locked` e que os quatro campos da lease estao
completos, coerentes e ativos no `evaluated_at`. Ele nao recebe owner/token como
autorizacao, nao renova, nao libera e nao executa update condicional.

Portanto:

```text
DeliveryGuard passed
!= ownership autoritativo
```

A futura Transacao B continua obrigada a recarregar o job com row lock e
revalidar owner, token e lease no update final. ClaimService e DeliveryGuard
permanecem componentes independentes e sem commit interno.

## 62. Atualizacao Domain 13I - Lease observada sem ownership

Safety confirmou que o `DeliveryGuard` aceita somente a estrutura completa e
ativa da lease no instante fixo. Lease vazia, parcial, expirada, com owner/token
vazio ou expiracao incoerente permanece indeterminada. O guard nao renova,
libera, limpa ou repara lease e nao altera attempts.

PostgreSQL comprovou que as leituras do guard nao adquirem row lock e nao
bloqueiam update concorrente. Isso nao substitui ownership: a futura Transacao
B continua obrigada a usar row lock e revalidar workspace, environment, owner,
token e lease no update final.

## 63. Atualizacao Domain 13J - Consumo do claim

`DeliveryPreparationService` consome um claim previamente comprometido e nao
chama nem altera `ReminderJobClaimService`. A Transacao B valida inicialmente
workspace, job, environment, status `locked`, owner, token UUID v4, estrutura
completa e validade da lease. Antes de finalizar, repete owner/token/status e
compara a expiracao com um novo `clock_timestamp()` no update condicionado.

Zero rows produz `ownership_lost` e reverte o savepoint, impedindo outbox de
stale worker. Sucesso e blocked limpam os quatro campos da lease; indeterminate
exige rollback e preserva o claim da Transacao A. Attempts permanecem iguais.

## 64. Atualizacao Domain 13K - Claim e preparation concorrentes

O row lock da preparation impede que reclaim atravesse a decisao autoritativa.
Com commit de `Prepared`, o ClaimService nao adquire nova lease nem incrementa
attempts. Quando a lease expira durante a preparation e o chamador faz
rollback, o reclaim posterior pode adquirir owner/token novos e incrementa
attempts exatamente uma vez.

Token antigo, inclusive depois de aguardar o row lock, falha antes de
eligibility, guard ou snapshot e nunca limpa a lease nova. A preparation nao
incrementa attempts em `Prepared`, `AlreadyPrepared`, `Blocked`,
`OwnershipLost`, conflito unique ou rollback. Nenhuma alteracao foi feita em
`ReminderJobClaimService`.

## 65. Atualizacao Domain 13L - Resolucao sob lease

Context resolution ocorre somente depois de a Transacao B row-lockar e validar
o job claimed. O resolver recebe a mesma instancia ORM locked, nao busca o job
de novo e carrega relacionamentos read-only sob `Session.no_autoflush`. O
trabalho deve ser curto, sem locks adicionais, rede, provider ou parsing pesado.

Essa composicao nao altera o `ReminderJobClaimService`: claim continua na
Transacao A e resolver/builder nao adquirem, renovam, liberam ou reparam lease.
Heartbeat e fencing monotonico permanecem riscos futuros.

## 66. Atualizacao Domain 13M - Claim preservado

Os novos bindings nao participam do claim, nao sao preenchidos pelo
`ReminderJobClaimService`, nao alteram status claimable, attempts ou lease. O
service permaneceu intacto. Jobs legados continuam claimable pelos contratos
atuais, mas o futuro ContextResolver devera falhar fechado quando purpose,
template ou route estiverem ausentes durante preparation concreta.

## 67. Atualizacao Domain 13N - Resolver sob Transaction B

O resolver recebe o objeto job ja carregado/locked pela Transaction B, rejeita
instancia detached, dirty ou com atributos obrigatorios unloaded e nao faz
segundo SELECT do job. Ele nao adquire, renova ou libera claim; nao altera
attempts, owner, token ou lease. As cinco consultas relacionadas nao usam
`FOR UPDATE` ou `FOR SHARE`.

## 68. Atualizacao Domain 13O - Builder fora do ownership

O SnapshotBuilder nao recebe job ORM, Session, owner, lock token, lease ou
attempt state do claim. Ele nao adquire, renova, libera ou valida ownership e
nao altera attempts. O maximo de attempts de dispatch e politica pura e
explicita do construtor, separada de `ReminderJob.attempt_count`.

## 69. Atualizacao Domain 13P - Ownership preservado na composicao

A composicao concreta atua exclusivamente na Transacao B e recebe o job
claimed. O service mantem row lock, valida owner/token/lease antes das
dependencias e repete a validacao no final update condicional. Resolver e
guards nao renovam nem liberam lease; builder nao recebe ownership.

Prepared e Blocked limpam lease somente no write final controlado; rollback do
chamador restaura a claim. OwnershipLost reverte a outbox no savepoint.
`ReminderJob.attempt_count` e preservado e continua separado dos attempts de
dispatch da outbox. A composicao real preservou a serializacao concorrente no
PostgreSQL.

## 70. Atualizacao Domain 13Q - Rendering sob a mesma claim

O futuro VariableResolver executara na mesma Transacao B e sob a mesma claim,
sem renovar lease, incrementar attempts ou abrir Session. Renderer e component
builder serao puros. A ordem futura preserva ownership antes das leituras e
repete o final update condicional depois do insert da outbox.

Falha de schema, variable, rendering ou fingerprint exige rollback integral;
nenhum componente de rendering assume ownership ou faz commit.

## 71. Semantica temporal da expiracao na preparation

`lease_expired` e `ownership_lost` descrevem pontos diferentes da mesma defesa
fail-closed:

- `lease_expired`: a lease ja esta expirada na validacao inicial, antes do
  trabalho de preparation;
- `ownership_lost`: a lease era valida na validacao inicial, mas o update final
  condicionado afetou zero rows, inclusive quando expirou durante o trabalho.

Testes da segunda janela devem controlar os horarios inicial e final. Sleeps
reais perto da expiracao deixam a classificacao dependente da carga da suite e
podem antecipar legitimamente o resultado para `lease_expired`.
