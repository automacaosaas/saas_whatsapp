# Domain 14C — Send-time revalidation design

## Natureza

Sprint exclusivamente documental. Não alterar código Python, testes, models,
migrations, schema, configuração ou comportamento funcional.

## Objetivo

Fechar o contrato de revalidação imediatamente anterior ao futuro dispatch. A
outbox congelada prova o que foi preparado, mas nunca equivale a autorização
atual para enviar.

Base obrigatória:

```text
commit: d4e5d7df7f9359b7964e20bd7415cdfe436b54d6
Alembic: 0017_template_rendering_provider_component_schema_foundation (head)
normal: 2394 passed, 104 skipped
PostgreSQL: 2498 passed, 0 skipped
produção: não autorizada
```

## Documento principal

Criar `docs/SEND_TIME_REVALIDATION_DESIGN.md` como contrato canônico. Atualizar
somente documentos Markdown relacionados da allowlist.

## Pipeline futuro

Fechar, sem implementar:

```text
outbox congelada
-> dispatch claim/lease
-> send-time revalidation
-> provider adapter
-> HTTP
```

A revalidação deve executar, em ordem explícita:

```text
compliance atual
-> DestinationGuard SEND
-> ProviderCapabilityGuard SEND
-> decisão agregada
```

Nenhum resultado de preparation pode substituir essa sequência.

## Contratos obrigatórios

Definir conceitualmente:

```text
SendTimeRevalidationService.evaluate(context, evaluated_at)
SendTimeRevalidationContext
SendTimeEvidenceBundle
SendTimeRevalidationResult
```

Fechar campos, invariantes, DTOs frozen, sources of truth, tenant/environment
isolation, binding com outbox/snapshot/recipient/provider, PII masking, errors
sanitizados e reason codes estáveis.

## Evidências atuais

Definir como a orquestração consumirá, sem implementá-los:

```text
SendTimeComplianceEvidenceLoader
DestinationPolicyEvidenceLoader em modo SEND
ProviderCapabilityEvidenceLoader em modo SEND
```

Compliance deve reler opt-out, consent e channel policy. Destination deve reler
recipient/destination/policy/version. Provider deve reler kill switch, feature
flag, account, route, template, capability e rate/readiness. Credentials,
headers, tokens e URLs autenticadas nunca entram nos DTOs.

## Freshness

Definir TTL por grupo, `evaluated_at`, `valid_until`, fonte de relógio,
invalidação, cache permitido/proibido e comportamento stale/missing/unavailable.
Nenhuma evidência operacional vale indefinidamente. A decisão deve expirar
antes do adapter; se o orçamento de freshness acabar, revalidar novamente.

## Resultado e precedência

Fechar decisões:

```text
passed
blocked
indeterminate
```

Precedência obrigatória:

```text
blocked > indeterminate > passed
```

Definir `retryable`, reason codes ordenados/deduplicados e distinção entre
bloqueio de negócio/compliance, indisponibilidade operacional e estado inválido.

## Atomicidade e TOCTOU

Decidir:

- quando o dispatch claim/lease é adquirido e revalidado;
- quais leituras ocorrem dentro ou fora da transação;
- como impedir stale worker de avançar;
- qual fence final existe antes do provider adapter;
- como tratar expiração de lease ou evidence durante a avaliação;
- como minimizar, sem fingir eliminar, o TOCTOU entre decisão e HTTP;
- por que nenhuma transação de banco pode permanecer aberta durante provider
  network;
- como preservar idempotência da outbox e impedir envio concorrente duplicado.

Não implementar claim, dispatcher, adapter, HTTP ou provider.

## Retry

Definir comportamento conceitual:

- `blocked` definitivo não agenda retry automático, salvo política explícita;
- `blocked` operacional retryable pode voltar à fila respeitando policy;
- `indeterminate` nunca autoriza envio e pode ser retryable;
- retry não reutiliza decisão/evidence expirada;
- attempts, backoff, dead-letter e recovery pertencem ao futuro dispatcher;
- nenhum retry pode trocar destination, template, route, account ou payload da
  outbox congelada.

## Schema gap

Avaliar o schema 0017 sem criar migration. Examinar especialmente dispatch
claim/lease/token, timestamps de revalidação, decisão/reason codes, evidence
version/fingerprint, retry scheduling, provider receipt e auditoria sanitizada.

Decidir uma destas opções:

```text
schema gap bloqueador: sim
-> próxima sprint: send-time schema foundation

schema gap bloqueador: não
-> escolher entre Domain 14D send-time evidence loaders foundation
   ou send-time revalidation foundation
```

## Não escopo

Não criar service, loader, protocol Python, DTO Python, repository, query,
cache, provider client, endpoint, config, migration, model, dispatcher,
scheduler, retry worker, adapter, HTTP, tráfego real ou autorização de produção.
Não alterar testes.

## Critérios de aceite

- somente Markdown da allowlist;
- documento canônico fecha APIs, DTOs, reason codes e precedence;
- outbox preparada não autoriza envio;
- compliance, destination e provider são relidos no send-time;
- freshness, cache, invalidation e retry estão fechados;
- atomicidade, claim/lease e TOCTOU estão explícitos;
- nenhuma transação de banco atravessa provider network;
- tenant/environment isolation e PII masking estão fechados;
- schema gaps classificados e próxima sprint decidida;
- suíte existente continua verde;
- Alembic permanece em 0017;
- nenhum secret, provider, HTTP, envio ou produção.

Mensagem de commit recomendada:

```text
Document send-time revalidation design
```
