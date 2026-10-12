# Inbound Processing Claim Design

## Status e checkpoint

Documento canônico da **Inbound A3 — Inbound Processing Claim Design**.

O contrato foi definido documentalmente na A3 e recebeu sua fundação de schema
na **Inbound A4 — Inbound processing claim schema foundation**. A A4 não cria
repository, service, worker, endpoint ou integração externa.

Base validada:

```text
commit funcional anterior: 963deea2ac0d0987993828d7cc6c2a4657a8e9c8
Alembic: 0019_inbound_event_message_schema_foundation (head)
suíte normal: 2575 passed, 144 skipped
PostgreSQL: 2719 passed, 0 skipped
produção: não autorizada
```

### Checkpoint Inbound A4

- `InboundEvent` continua sendo a unidade canônica de claim;
- a migration `0020_inbound_processing_claim_schema_foundation` adiciona owner,
  token, timestamps de lease, fence, histórico da tentativa, limite de tentativas
  e versão de processamento;
- todos os campos são nullable, sem default e sem backfill semântico;
- o bundle all-null de linhas `0019` permanece compatível, inclusive para linhas
  legadas em `processing`;
- qualquer bundle novo parcialmente inicializado falha fechado por constraints
  nomeadas;
- os índices de seleção e lease começam por workspace e environment;
- `InboundMessage` não recebe ownership, token, lease ou fence;
- ainda não existem acquire, renew, release, reclaim, service ou worker;
- suíte normal: `2599 passed, 153 skipped`;
- suíte PostgreSQL: `2752 passed, 0 skipped`;
- Alembic: `0020_inbound_processing_claim_schema_foundation (head)`;
- próxima sprint: **Inbound A5 — InboundProcessingClaimService foundation**;
- Domain 14L permanece preservada e não iniciada; produção não autorizada.

## Princípios obrigatórios

```text
persistência bem-sucedida != processamento concluído
claim exclusivo != efeito exatamente uma vez
mensagem recebida != mensagem lida != mensagem atendida
```

O processamento futuro será **at-least-once**. Segurança depende da combinação
de claim temporário, fencing, efeitos persistentes idempotentes e reconciliação.
O domínio não promete exactly-once para efeitos externos.

## Escopo do claim

### Unidade canônica

`InboundEvent` é a unidade canônica de claim.

Razões:

- é o envelope durável recebido e deduplicado antes de qualquer processamento;
- um evento pode originar zero, uma ou várias `InboundMessage`;
- reprocessar o envelope deve reconciliar todas as mensagens derivadas como uma
  unidade idempotente;
- o evento já possui lifecycle de processamento, attempts e agendamento;
- reclamar mensagens individualmente antes de interpretar completamente o
  envelope permitiria processamento parcial e ordering divergente.

`InboundMessage.processing_state` continua representando o processamento de
domínio da mensagem materializada. Ele não é fonte de ownership do claim
inicial do evento e não deve receber owner/token por conveniência.

### Claims independentes

Não existe reutilização de ownership entre pipelines:

| Claim | Unidade | Responsabilidade |
|---|---|---|
| inbound processing claim | `InboundEvent` | materializar/reconciliar efeitos inbound |
| delivery preparation claim | job/outbox de preparação | preparar entrega outbound |
| operational dispatch claim | `OutboundDispatchAttempt` | cercar a boundary pré-provider |

Owner, token, lease, generation e lifecycle de uma linha nunca autorizam
mutação em outro pipeline.

## Fluxo futuro

```text
evento persistido e commitado
        |
        v
acquire tenant/environment-scoped
        |
        v
claim identity completa + lease ativa
        |
        v
processamento database-only e efeitos idempotentes
        |
        +--> sucesso -> processed
        |
        +--> falha transitória -> retryable_failed + next_attempt_at
        |
        +--> falha permanente -> manual_review ou dead_letter
```

Nenhuma chamada HTTP, provider ou efeito externo irreversível acontece dentro
da transação do claim. Uma resposta futura deve produzir um comando/intenção
durável e entrar no pipeline outbound oficial.

## Identidade e DTOs conceituais

Todos os DTOs futuros devem ser imutáveis e omitir de `repr` owner, token,
payload, sender, telefone, conteúdo e referências sensíveis.

### `InboundProcessingScope`

```text
workspace_id
environment
inbound_event_id
```

### `InboundProcessingClaimIdentity`

```text
workspace_id
environment
inbound_event_id
owner_id
claim_token
fence
locked_at
expires_at
processing_version
attempt_number
```

Owner isolado nunca é uma credencial suficiente. Toda mutação protegida exige,
no mínimo, scope completo, owner, token, fence e lease ainda válida segundo o
tempo do banco.

### Requests conceituais

- `AcquireInboundEventRequest`: scope, owner, lease duration e versão de
  processamento suportada;
- `AcquireInboundEventBatchRequest`: workspace, environment, owner, limite,
  lease duration e versão suportada;
- `InboundClaimMutationRequest`: claim identity completa;
- `InboundRetryDisposition`: reason code, `next_attempt_at` e policy version;
- `InboundTerminalDisposition`: reason code e destino `manual_review` ou
  `dead_letter`.

### Resultados conceituais

Resultados possíveis são explícitos e não carregam dados do evento:

- `claimed`;
- `renewed`;
- `released_for_retry`;
- `processed`;
- `manual_review`;
- `dead_letter`;
- `not_due`;
- `already_owned`;
- `not_found_or_not_visible`;
- `incompatible_state`;
- `stale_claim`;
- `lease_expired`;
- `attempt_limit_reached`;
- `invalid_legacy_claim_bundle`.

Infraestrutura indisponível e erro de banco propagam como falha técnica; não são
convertidos silenciosamente em resultado de domínio.

## APIs conceituais

```text
InboundProcessingClaimService.acquire(request, evaluated_at=None)
InboundProcessingClaimService.acquire_due_batch(request, evaluated_at=None)
InboundProcessingClaimService.renew(request, lease_duration, evaluated_at=None)
InboundProcessingClaimService.validate(request, evaluated_at=None)
InboundProcessingClaimService.release_for_retry(request, disposition, evaluated_at=None)
InboundProcessingClaimService.mark_processed(request, evaluated_at=None)
InboundProcessingClaimService.mark_retryable_failed(request, disposition, evaluated_at=None)
InboundProcessingClaimService.mark_manual_review(request, disposition, evaluated_at=None)
InboundProcessingClaimService.mark_dead_letter(request, disposition, evaluated_at=None)
```

`evaluated_at` é útil para testes e composição interna, mas o valor autoritativo
em PostgreSQL deve vir do database time na mesma instrução/transação que decide
o claim. Clock da aplicação não autoriza acquire, renew, reclaim ou finalize.

Nenhuma API executa `commit` ou `rollback`. O caller controla a transação. O
service pode usar `flush`, savepoint local quando necessário e
`Session.no_autoflush` para não publicar estado pendente não relacionado.

## Estados e transições

| Estado | Classe | Claim permitido | Saída automática |
|---|---|---:|---|
| `pending` | claimable | sim | `processing` |
| `retryable_failed` | claimable quando due | sim | `processing` |
| `processing` com lease ativa | ativo | não | renew/finalização pelo mesmo claim |
| `processing` com lease expirada | reclaimable | sim, atomicamente | novo `processing` fenced |
| `processed` | terminal | não | nenhuma |
| `manual_review` | terminal para automação | não | ação humana futura explícita |
| `dead_letter` | terminal | não | reconciliação futura explícita |

Transições permitidas:

```text
pending -> processing
retryable_failed due -> processing
processing expired -> processing com nova identity
processing -> processed
processing -> retryable_failed
processing -> manual_review
processing -> dead_letter
```

Transições não listadas falham fechado. `processed`, `manual_review` e
`dead_letter` nunca retornam a `pending` por retry automático.

## Bundle de claim e invariantes

Um claim ativo é uma unidade indivisível:

```text
processing_state = processing
processing_locked_by != null
processing_lock_token != null
processing_locked_at != null
processing_lock_expires_at != null
processing_fence > 0
last_attempt_at != null
attempt_count > 0
processing_version != null
processing_locked_at < processing_lock_expires_at
attempt_count <= max_attempts
```

Fora de `processing`, owner/token/locked-at/expires-at devem estar nulos. O
fence e o histórico de attempts permanecem para auditoria e para impedir ABA.

Qualquer bundle parcial, inclusive registro legado com `processing` sem identity
completa, é incompatível e falha fechado. Não se infere owner, token, lease,
version ou fence a partir de timestamps existentes.

## Acquire, batch e reclaim

### Acquire individual

O predicado mínimo inclui:

```text
workspace_id = :workspace_id
environment = :environment
id = :inbound_event_id
processing_state em conjunto claimable
retry due quando aplicável
attempt_count < max_attempts
processing_version suportada
```

Acquire bem-sucedido, na mesma operação atômica:

1. muda o estado para `processing`;
2. gera token imprevisível novo;
3. incrementa `processing_fence` monotonicamente;
4. grava owner, locked-at e expires-at;
5. incrementa `attempt_count` exatamente uma vez;
6. grava `last_attempt_at` usando database time;
7. limpa `next_attempt_at` e failure code incompatíveis;
8. retorna a identity completa.

### Batch PostgreSQL

O batch futuro usa `SELECT ... FOR UPDATE SKIP LOCKED`, ordenado por:

1. `next_attempt_at`/disponibilidade;
2. `received_at`;
3. `id` como desempate determinístico.

O batch é limitado e scoped por workspace e environment. Workers diferentes
podem obter lotes disjuntos; nenhuma query cross-tenant é permitida.

### Reclaim

Um evento em `processing` só é reclaimable quando database time confirma lease
expirada. Reclaim gera token e fence novos, incrementa attempt e invalida o
worker anterior. O owner antigo, mesmo com o mesmo nome, não recupera autoridade
sem a identity nova.

Lease expirada não equivale a efeito inexistente. Antes de repetir qualquer
efeito persistente, o worker novo consulta a chave idempotente correspondente.

## Renew, validate, release e finalização

### Renew

Renova somente quando scope, owner, token e fence coincidem, estado é
`processing` e lease ainda está ativa. Lease já expirada não é ressuscitada.

### Validate

É read-only e retorna válido apenas se todo o bundle coincide e database time é
anterior a `expires_at`. Deve ser repetida imediatamente antes de qualquer
mutação de efeito protegida.

### Release

`release_for_retry` não volta silenciosamente a `pending`. Ele exige reason code
sanitizado e próximo instante de tentativa, muda para `retryable_failed` e limpa
o bundle ativo. Isso evita hot loop e perda de observabilidade.

### Finalização

Sucesso e falha usam compare-and-set com scope + owner + token + fence + estado
`processing` + lease válida. Zero linhas alteradas significa falha fenced, nunca
sucesso idempotente presumido.

`mark_processed` grava `processed_at` e limpa o bundle. Falhas retryable gravam
`next_attempt_at`; falhas permanentes gravam reason code e terminam em
`manual_review` ou `dead_letter`.

## Retries e classificação de falhas

### Transitórias

Exemplos:

- dependência persistente ainda indisponível;
- lock/serialization conflict esgotado no ciclo atual;
- dependência causal esperada ainda não chegou;
- recurso interno temporariamente indisponível.

Geram `retryable_failed` com backoff versionado, jitter limitado e
`next_attempt_at` persistido.

### Permanentes

Exemplos:

- schema/version não suportada;
- envelope semanticamente inválido após autenticidade/persistência;
- associação impossível de reconciliar;
- poison event repetido;
- limite de attempts atingido.

Vão para `manual_review` quando ação humana pode recuperar o caso; caso contrário
vão para `dead_letter`. A decisão deve usar policy version explícita.

### Attempts e starvation

- attempt incrementa somente em acquire/reclaim bem-sucedido;
- falha no commit do acquire não consome attempt;
- `max_attempts` é snapshot persistente da policy aplicável ao evento;
- atingir o limite impede novo claim e exige transição terminal fenced;
- ordering do batch e limites por execução evitam starvation;
- poison event não bloqueia eventos posteriores.

## Reason codes sanitizados

Conjunto inicial conceitual:

```text
inbound_claim_not_found_or_not_visible
inbound_claim_not_due
inbound_claim_already_owned
inbound_claim_incompatible_state
inbound_claim_invalid_bundle
inbound_claim_stale_token
inbound_claim_stale_fence
inbound_claim_lease_expired
inbound_claim_attempt_limit_reached
inbound_processing_version_unsupported
inbound_dependency_temporarily_unavailable
inbound_causal_dependency_missing
inbound_event_permanently_invalid
inbound_poison_event
inbound_processing_effect_conflict
```

Reason code não contém payload, sender, provider ID, telefone, token, conteúdo,
SQL, exception text ou credential.

## Crash recovery

| Ponto do crash | Estado observável | Recuperação |
|---|---|---|
| antes do commit do acquire | claim não existe | outro worker pode adquirir |
| após commit do acquire, antes de efeito | lease ativa/expirada | renew ou reclaim após expiry |
| após efeito DB idempotente, antes da finalização | efeito existe, evento ainda processing | replay encontra a mesma chave e finaliza |
| durante mutação antes do commit | nenhuma publicação parcial | rollback do caller |
| após lease expirar durante trabalho | worker antigo stale | mutação/finalização rejeitada pelo fence |
| após efeito externo com outcome desconhecido | estado não reconciliado | nunca retry cego; reconciliação explícita futura |

O claim não torna segura uma chamada externa iniciada por worker stale. Por isso
o processamento inbound desta fase produz apenas efeitos locais idempotentes.

## Idempotência dos efeitos

Cada efeito futuro precisa de identidade persistente independente do claim:

```text
(workspace_id, inbound_event_id, processing_version, effect_kind, target_identity)
```

Exemplos:

- materialização/reconciliação de `InboundMessage`;
- vínculo futuro a `Conversation`;
- criação de notification intent;
- criação de workflow command;
- criação de response intent para o pipeline outbound.

O fence protege quem pode mutar o evento; a idempotency key protege a unicidade
do efeito. Ambos são necessários.

## Duplicidade, múltiplas mensagens e ordering

- redelivery do mesmo provider event reutiliza o `InboundEvent` canônico da
  A1/A2 e não cria novo work item;
- múltiplas mensagens do mesmo evento são reconciliadas pelo mesmo claim;
- a identidade externa de cada mensagem continua sendo a autoridade de
  deduplicação;
- provider events fora de ordem são persistidos, não descartados;
- ordenação de claim por `received_at` é operacional, não prova ordem causal;
- `ordering_key` e `provider_sequence` podem alimentar projeção futura, mas não
  são inventados quando ausentes;
- dependência causal ausente gera retry controlado ou revisão manual;
- conversa futura aplica CAS/version e idempotency key, não confiança no tempo
  de chegada.

## Segurança e observabilidade

Logs e métricas podem registrar apenas:

- IDs internos de workspace/evento;
- environment;
- attempt e fence;
- duração e idade da lease;
- processing version;
- reason code sanitizado;
- contagens de pending, due, retry, manual review, dead letter e oldest age.

São proibidos payload, conteúdo, sender external ID, telefone, provider event ou
message ID completo, token de claim, owner sensível, referências de storage,
credential e exception SQL bruta.

Tokens devem ser comparados no banco e nunca usados como correlation ID.

## PostgreSQL e SQLite

PostgreSQL é a plataforma autoritativa de concorrência:

- database time;
- row locks;
- `FOR UPDATE SKIP LOCKED`;
- CAS fenced;
- índices parciais quando necessários;
- testes com sessões/workers realmente concorrentes.

SQLite serve apenas para testes determinísticos e desenvolvimento single-worker.
Ele não comprova `SKIP LOCKED`, fairness, reclaim concorrente ou exclusividade em
produção. O serviço futuro deve falhar fechado se um modo concorrente obrigatório
for solicitado em backend sem suporte.

## Análise do schema `0019` (decisão da A3)

| Contrato | Schema atual | Gap |
|---|---|---|
| `processing_state` | presente | constraint precisa incluir bundle futuro |
| `attempt_count` | presente | sem limite persistente/policy snapshot |
| `next_attempt_at` | presente | índice atual ajuda due selection |
| `processed_at` | presente | suficiente para sucesso |
| `last_failure_code` | presente | suficiente se sanitizado |
| owner/locked-by | ausente | bloqueador |
| claim token | ausente | bloqueador |
| locked-at | ausente | bloqueador |
| expires-at | ausente | bloqueador |
| fence/generation monotônico | ausente | bloqueador |
| last attempt at | ausente | bloqueador operacional/auditoria |
| max attempts | ausente | bloqueador para policy estável |
| event processing version | ausente | bloqueador; existe apenas na mensagem |
| constraint de bundle completo | ausente | bloqueador fail-closed |
| índices de active/reclaim/due | parcial | precisa revisão PostgreSQL |

### Decisão

```text
schema gap bloqueador: sim
-> próxima sprint = Inbound A4 — Inbound processing claim schema foundation
```

O schema `0019` representa lifecycle básico, mas não consegue provar ownership,
lease ou fencing. Implementar service antes do schema permitiria ABA, stale
worker e finalização por identidade incompleta.

## Resolução do gap na A4

O gap bloqueador identificado pela A3 foi resolvido pela migration `0020`. O
schema agora consegue representar uma identidade de claim composta por escopo,
owner, token, fence e lease. A compatibilidade all-null é deliberada e não deve
ser interpretada pelo futuro service como claim válido: a A5 deverá inicializar
ou adquirir o bundle atomicamente e rejeitar estado parcial.

A migration não promete exatamente uma vez e não implementa efeitos. O contrato
continua sendo processamento at-least-once com efeitos futuros idempotentes e
reconciliação explícita.

## Fundação de schema recomendada para A4

Adicionar futuramente a `InboundEvent`, com nomes finais decididos na A4:

- `processing_locked_by`;
- `processing_lock_token`;
- `processing_locked_at`;
- `processing_lock_expires_at`;
- `processing_fence` monotônico;
- `last_attempt_at`;
- `max_attempts`;
- `processing_version`.

A A4 deve criar constraints nomeadas para bundles completos, temporalidade,
attempt limits e compatibilidade de estados, além de índices PostgreSQL para due
selection, active lease e reclaim.

Compatibilidade legada:

- campos novos podem nascer nullable para linhas antigas;
- não haverá backfill semântico de owner/token/lease/fence/version;
- registros legados incompletos falham fechado para claim;
- normalização, se necessária, será operação explícita e auditável;
- downgrade não pode transformar claim ativo em autorização implícita.

## Testes futuros obrigatórios

A implementação posterior deve provar:

- acquire individual e batch scoped;
- dois workers disputando o mesmo evento;
- lotes disjuntos com `SKIP LOCKED`;
- renew/release/finalização com stale token e stale fence;
- database time e expiry determinísticos;
- reclaim somente após expiry;
- rollback após acquire e após efeito;
- attempt/max attempts/backoff;
- legacy bundle parcial fail-closed;
- workspace/environment isolation;
- redelivery e efeito idempotente;
- crash após efeito e antes da finalização;
- nenhum payload, PII ou token em `repr`, logs ou erros.

## Sequência recomendada

1. **Inbound A4 — Inbound processing claim schema foundation** — concluída;
2. **Inbound A5 — InboundProcessingClaimService foundation** — próxima;
3. **Inbound A6 — Inbound processing PostgreSQL concurrency and safety**;
4. **Inbound A7 — Inbound endpoint authenticity/account-resolution design**.

Domain 14L permanece preservada e não iniciada. Nenhuma etapa seguinte é
iniciada automaticamente.

## Fora de escopo

- model, migration, repository, service, teste ou worker;
- endpoint/webhook, HTTP, provider ou acknowledgment real;
- Conversation, Inbox, notification, SLA ou read/attended state;
- IA, classificação, workflow ou resposta automática;
- integração com claim outbound ou Domain 14L;
- tráfego real e produção.

Produção permanece não autorizada.
