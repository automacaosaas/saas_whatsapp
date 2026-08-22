# Domain 14F — SendTimeRevalidationService foundation

## Objetivo

Implementar somente a orquestração send-time que transforma evidências atuais
em uma decisão única, fenced e auditável ligada à `OutboundDispatchAttempt` que
a originou.

Base obrigatória:

```text
commit: f8ac14bcb076e5e40359c8be182ffc9410226723
Alembic: 0018_send_time_dispatch_claim_decision_schema_foundation (head)
normal: 2455 passed, 114 skipped
PostgreSQL: 2569 passed, 0 skipped
produção: não autorizada
```

## Pipeline obrigatório

```text
SendTimeEvidenceBundleResult
-> compliance atual
-> DestinationGuard phase=SEND
-> ProviderCapabilityGuard phase=SEND
-> blocked > indeterminate > passed
-> decisão com menor valid_until
-> persistência fenced na OutboundDispatchAttempt
```

Nenhuma decisão persistida pode existir desacoplada de `workspace_id`,
`outbound_message_id`, attempt row id, `attempt_id`, owner e `dispatch_token`.

## Separação de responsabilidades

Implementar no mesmo módulo focado:

1. avaliação pura/determinística, sem banco ou I/O, que consome contexto e
   evidence bundle, executa compliance e os dois guards na ordem canônica;
2. recorder/orchestrator transacional que verifica e bloqueia a attempt,
   executa a avaliação e persiste a decisão somente sob fence ainda válido.

O recorder não adquire claim. Ele aceita apenas claim `active` existente e
falha fechado se owner, token, attempt identity, workspace, outbox, lease ou
provider outcome não coincidirem.

## Resultado

DTOs frozen e sanitizados devem representar:

- decisão `passed | blocked | indeterminate`;
- primary reason e reason codes ordenados/deduplicados;
- checks minimizados por domínio;
- `evaluated_at`, `valid_until` e `retryable`;
- disposition de persistência fenced;
- IDs internos mínimos, sem destination, conteúdo ou provider references.

Precedência:

```text
blocked > indeterminate > passed
```

`passed` exige:

- evidence result e bundle coerentes no mesmo `evaluated_at`;
- compliance atual positiva;
- `DestinationGuard` em `SEND` passed;
- `ProviderCapabilityGuard` em `SEND` passed;
- menor `valid_until` ainda futuro;
- claim `active`, owner/token/attempt exatos, lease ativa;
- provider outcome `not_started`;
- outbox não terminal;
- decisão ainda ausente na attempt.

## Fencing e transação

- carregar attempt tenant-scoped com row lock quando suportado;
- usar database time para lease/freshness de persistência;
- executar update final com todos os predicados de ownership/fencing;
- zero rows é ownership/state lost e nunca é tratado como sucesso;
- não sobrescrever decisão já persistida;
- não chamar commit ou rollback; o caller controla a transação;
- nenhuma transação contém provider, HTTP ou rede;
- decisão `passed` é limitada pelo menor prazo entre bundle, decision budget e
  lease da attempt;
- decisão expirada nunca autoriza provider e exige nova tentativa segura;
- outcome `in_flight` ou `unknown` nunca é alterado ou reinterpretado.

## Compliance

O service não consulta histórico nem replica os loaders. Ele interpreta somente
`SendTimeComplianceEvidence` atual:

- opt-out bloqueado -> `blocked`;
- consent bloqueado/revogado -> `blocked`;
- channel policy bloqueada -> `blocked`;
- unknown -> `indeterminate`;
- recipient inativo -> `blocked`;
- ausência, conflito ou freshness inválida -> `indeterminate`.

## Segurança

- contexts/results são frozen;
- destination, dispatch token, provider account/route/template references,
  conteúdo e raw evidence ficam fora de `repr`, errors, reasons e persistência;
- persistir somente decision, reason codes sanitizados, timestamps e retryable;
- nenhuma credential, header, URL autenticada ou provider response;
- sem fallback cross-workspace/environment;
- sem provider client, DNS, HTTP ou filesystem.

## Testes

Adicionar cobertura direcionada para:

- happy path `passed` e compatibilidade com guards `SEND`;
- opt-out, consent, channel policy e recipient blocked;
- destination/provider blocked e indeterminate;
- precedence e reason ordering;
- bundle/context/evaluated_at/freshness mismatch;
- owner/token/attempt/workspace/outbox mismatch;
- lease expirada, claim inativa e provider outcome diferente de `not_started`;
- decisão anterior não sobrescrita;
- stale worker concorrente afetando zero rows;
- menor `valid_until` entre evidence, budget e lease;
- caller-controlled commit/rollback;
- frozen/PII-safe DTOs e persistência sanitizada;
- PostgreSQL real com row locking, conditional update e concorrência.

## Fora de escopo

Não implementar:

- aquisição, renovação ou release de dispatch claim;
- dispatcher, scheduler ou worker operacional;
- provider adapter/client, Meta API, HTTP, DNS ou rede;
- callback ou reconciliação de outcome unknown;
- provider invocation ou atualização de provider outcome;
- retry automático;
- model, migration ou schema;
- envio real ou produção.

Não alterar parser, webhook, scheduler, outbox legado ou fluxo de produto.

## Critérios de aceite

- somente arquivos da allowlist;
- nenhuma migration ou model;
- avaliação canônica e decisão fenced ligadas à mesma attempt;
- decisão única, sanitizada e não sobrescrita;
- owner/token/attempt/lease revalidados no write final;
- `passed` com freshness coerente e ainda válida;
- nenhuma rede, provider, callback, dispatcher ou produção;
- testes direcionados e suítes completas aprovados;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- produção continua não autorizada.

Mensagem de commit recomendada:

```text
Add fenced send-time revalidation service
```
