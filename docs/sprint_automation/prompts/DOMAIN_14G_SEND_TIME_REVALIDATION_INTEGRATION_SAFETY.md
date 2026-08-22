# Domain 14G — Send-time revalidation integration safety

## Objetivo

Integrar os loaders send-time reais ao `SendTimeRevalidationService` e provar
que uma decisão fenced continua utilizável somente enquanto a mesma
`OutboundDispatchAttempt` mantém ownership, token, lease, estado e freshness
compatíveis.

Base obrigatória:

```text
commit: 73819fbc20709424836d4477467b34dfeeb11eca
Alembic: 0018_send_time_dispatch_claim_decision_schema_foundation (head)
normal: 2474 passed, 118 skipped
PostgreSQL: 2592 passed, 0 skipped
produção: não autorizada
```

## Pipeline obrigatório

```text
OutboundDispatchAttempt claimed
-> SendTimeGuardEvidenceLoader real
-> SendTimeRevalidationService
-> compliance
-> DestinationGuard phase=SEND
-> ProviderCapabilityGuard phase=SEND
-> decisão fenced persistida
-> validação final de owner/token/attempt/lease/decision freshness
```

O integration service não adquire claim, não chama provider e não autoriza
envio. Ele somente compõe componentes existentes e produz um resultado
sanitizado para a futura fronteira de dispatch.

## Contratos obrigatórios

1. A carga de evidências e a decisão usam o mesmo `evaluated_at`, workspace,
   outbox, attempt row, `attempt_id`, owner e `dispatch_token`.
2. A decisão persistida pertence exclusivamente à attempt fenced que originou
   a avaliação.
3. A precedência permanece `blocked > indeterminate > passed`.
4. `passed` exige evidências atuais, lease ativa, provider outcome
   `not_started`, outbox não terminal e decisão ainda ausente.
5. A validação final é uma operação separada e read-only que revalida o fence
   imediatamente antes de uma futura provider invocation.
6. Uma decisão `passed` expirada, uma lease expirada, stale owner/token,
   identidade divergente ou estado incompatível falham fechado.
7. Attempts com provider outcome `in_flight` ou `unknown` nunca recebem nem
   reutilizam autorização de continuação.
8. A integração não chama `commit()` nem `rollback()`; o caller controla a
   unidade transacional e rollback remove integralmente a decisão.

## TOCTOU

Testar explicitamente a janela entre decisão persistida e validação final:

- troca de owner ou token;
- expiração/revogação da lease;
- decisão vencida;
- mudança para provider outcome incompatível;
- outbox terminal;
- concorrência PostgreSQL entre worker vigente e stale worker.

Nenhum resultado anterior pode ser tratado como autorização quando o estado
fenced atual divergir.

## Resultado

DTOs frozen e sem PII devem distinguir:

- decisão gravada ou recusada;
- continuação elegível ou bloqueada;
- reason codes sanitizados;
- IDs internos mínimos;
- `evaluated_at` e `valid_until` quando aplicáveis.

Destination, conteúdo, provider references, token e evidência bruta não podem
aparecer em `repr`, logs, errors ou resultados.

## Testes

Adicionar cobertura direcionada para:

- happy path com loaders concretos, guards reais e decisão fenced;
- compliance, destination e provider blocked/indeterminate;
- identidade divergente entre context, bundle, attempt e outbox;
- stale token incapaz de persistir ou validar decisão;
- lease expirada antes da avaliação e entre avaliação/validação final;
- decisão `passed` expirada;
- attempts `in_flight` e `unknown` incompatíveis;
- rollback integral e caller-controlled transaction;
- TOCTOU antes da continuação;
- concorrência PostgreSQL e row locking;
- DTOs frozen, sanitizados e sem PII;
- ausência de provider client, HTTP, DNS ou qualquer side effect externo.

## Fora de escopo

Não implementar:

- aquisição, renovação ou release de dispatch claim;
- dispatcher, scheduler ou worker operacional;
- provider adapter/client, Meta API, HTTP, DNS ou rede;
- callback ou reconciliação de outcome unknown;
- provider invocation ou atualização real de provider outcome;
- retry automático;
- model, migration ou schema;
- envio real ou produção.

Não alterar parser, webhook, scheduler, outbox legado ou fluxo de produto.

## Critérios de aceite

- somente arquivos da allowlist;
- nenhuma migration ou model;
- loaders concretos, evaluator e recorder integrados sem duplicar regras;
- decisão e validação final ligadas à mesma attempt fenced;
- stale token, lease expirada, decisão vencida e states incompatíveis bloqueiam;
- rollback integral e concorrência PostgreSQL cobertos;
- zero provider, HTTP, dispatch real ou produção;
- testes direcionados e suítes completas aprovados;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- produção continua não autorizada.

Mensagem de commit recomendada:

```text
Integrate fenced send-time revalidation safety
```
