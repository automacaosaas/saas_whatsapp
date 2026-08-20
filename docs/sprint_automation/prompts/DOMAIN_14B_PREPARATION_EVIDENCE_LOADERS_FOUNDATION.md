# Domain 14B — Preparation evidence loaders foundation

## Objetivo

Implementar somente os loaders read-only usados durante preparation para
fornecer `DestinationPolicyEvidence` e `ProviderCapabilityEvidence` aos guards
já integrados. A implementação deve materializar o contrato da Domain 14A sem
provider, HTTP, credentials, dispatcher, send-time ou produção.

Base obrigatória:

```text
commit: 7064d441ea69d117b608911a4374865a52624acc
Alembic: 0017_template_rendering_provider_component_schema_foundation (head)
normal: 2359 passed, 100 skipped
PostgreSQL: 2459 passed, 0 skipped
produção: não autorizada
```

## Fontes autoritativas

Usar ports explícitas e injetadas. O loader não inventa policy, readiness,
capability, kill switch, feature ou rate state. As fontes devem receber o
`Session`, scope tenant/environment e `evaluated_at`, operar read-only e ser
invocadas sob `Session.no_autoflush`.

Não criar fonte com defaults de produção. Ausência, indisponibilidade, conflito,
scope mismatch, versão inválida ou stale falha fechado.

## Componentes esperados

Implementar em módulo focado:

```text
DestinationPolicyEvidenceLoader
ProviderCapabilityEvidenceLoader
DeliveryPreparationGuardEvidenceLoader
```

O terceiro compõe os dois resultados no `DeliveryPreparationGuardEvidence`
esperado pelo `DeliveryPreparationService`, sem alterar o pipeline existente.

Definir DTOs frozen e PII-safe para:

- context de destination policy;
- context de provider capability;
- snapshots/records retornados pelas source ports;
- resultado de load com `passed | blocked | indeterminate`, reason codes,
  timestamps e `retryable`;
- source protocols read-only.

## Comportamento

- tenant e environment fazem parte de toda chave;
- `evaluated_at` é fornecido, UTC e aware;
- nenhum relógio interno;
- freshness e `valid_until` seguem o design 14A e os limites dos guards;
- negação explícita fresca é `blocked`;
- missing/unavailable/stale/conflict/unknown é `indeterminate`;
- `blocked > indeterminate > passed`;
- evidência completa pode ser repassada ao guard mesmo quando contém estado
  blocked/unknown, para o guard produzir sua decisão canônica;
- resolver composto retorna `None` somente quando não existe DTO de evidência
  seguro e completo para pelo menos uma dependência;
- nenhuma mutação, flush, commit, rollback ou criação de entidade;
- exceptions e repr não expõem destination ou provider references.

## Segurança

Proibido:

- Meta, provider, HTTP, DNS ou rede;
- token, credential, header ou URL autenticada;
- provider client ou adapter disfarçado;
- environment fallback ou cross-workspace lookup;
- cache global implícito;
- alterar models, migrations, schema, webhook, scheduler ou outbox;
- implementar send-time, dispatcher ou produção.

## Testes

Adicionar cobertura direcionada para:

- happy path dos dois loaders e resolver composto;
- frozen DTOs e PII-safe repr/errors;
- tenant/environment mismatch;
- blocked, unknown, stale, missing e source exception;
- timestamps/versions inválidos;
- `no_autoflush` e ausência de writes;
- source chamada uma vez e sem fallback;
- PostgreSQL real para read-only/no-autoflush/tenant isolation;
- compatibilidade com os DTOs dos guards e o resolver protocol existente.

## Critérios de aceite

- somente arquivos da allowlist;
- nenhum model ou migration;
- nenhum provider, HTTP, dispatcher ou send-time;
- loaders read-only, tenant-scoped, deterministic e fail-closed;
- DTOs frozen e dados sensíveis fora de `repr` e errors;
- testes direcionados e suítes completas aprovados;
- Alembic permanece em 0017;
- produção continua não autorizada.

Mensagem de commit recomendada:

```text
Add preparation guard evidence loaders
```
