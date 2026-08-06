# Domain 13V — Rendering and provider component integration safety

## Checkpoint

- Branch `main`, base `c9187518c7e1abd01c265b798db8a95d0cc0d483`.
- Alembic inicial/final: `0017_template_rendering_provider_component_schema_foundation`.
- Baseline normal: `2091 passed, 96 skipped`.
- Baseline PostgreSQL: `2187 passed`, zero skips.
- Language funcional exata: `pt_BR`.
- Rendering version exata: `restricted-components-v1`.
- Produção não autorizada.

Preservar no handoff: Domain 13U prompt base `4e589bd`, bootstrap `19060a8`
e final `c918751`.

## Automação

Executar `inspect`, `prepare`, `validate`, `report`, `checkpoint` e
`next-prompt-context` conforme `docs/SPRINT_CYCLE_AUTOMATION.md`. Commit e push
são explícitos e somente após gates verdes. Não executar Domain 13W.

## Escopo

Integrar explicitamente, nesta ordem e na mesma transação do chamador:

```text
row lock/ownership/evaluated_at
-> ContextResolver
-> DeliveryEligibilityService
-> DeliveryGuard
-> DeliveryTemplateVariableResolver
-> DeliveryTemplateRenderer
-> ProviderTemplateComponentBuilder
-> DeliveryPreparationSnapshotBuilder
-> insert idempotente OutboundMessage
-> update condicional ReminderJob
-> limpeza da lease
-> flush
```

Criar testes locais e PostgreSQL de integração. Pode criar um subpipeline
explícito puro/read-only e adaptar minimamente preparation, composition, context
resolver e snapshot builder. Não criar model, migration, provider adapter,
dispatcher, endpoint, scheduler, worker, guard novo, HTTP, payload Meta ou envio.

## Contratos obrigatórios

- VariableResolver concreto usa a mesma Session do preparation service.
- Renderer, component builder e snapshot builder permanecem sem Session/clock/provider.
- Factory explícita, sem service locator, defaults ocultos, transação, commit ou rollback.
- Contexto transporta role e normalization version do recipient, provider template
  ID e rendering version da template, sem inferência ou defaults.
- Legacy null nos novos bindings falha fechado no fluxo integrado.
- Mesmo workspace/job/environment/recipient/destination/template/provider/evaluated_at.
- Rendering ocorre somente após eligibility e guard positivos.
- Snapshot copia, sem recalcular, components e rendered fingerprint do builder.
- Body/raw payload permanecem nulos e variables não são persistidas separadamente.

## Snapshot, serialização e outbox

Persistir role, destination normalization version, provider template ID,
rendering version, components JSON ordenados e rendered components fingerprint,
além dos bindings existentes. A serialização deve ser JSON-compatible,
determinística, preservar ordem e corresponder ao fingerprint. Não persistir DTO,
canonical JSON pré-hash, payload HTTP, credentials, metadata ou mapa de variables.

`AlreadyPrepared` somente é válido quando todos os bindings imutáveis coincidem,
incluindo role, normalization version, provider template ID, rendering version,
components e rendered fingerprint. Divergência falha fechado, não repara, não
cria segunda outbox e não finaliza falsamente o job.

## Segurança e transações

Blocked/indeterminate devem ocorrer antes de resolver PII ou renderizar. Falha em
resolver/renderer/component/snapshot/insert/update/flush produz rollback integral
pelo chamador e nunca sucesso parcial. Nenhum componente executa commit ou rollback
global. Outbox não commitada não é visível em outra Session e desaparece em rollback.
Retry consistente reutiliza a outbox sem re-rendering.

PII pode existir apenas nos components operacionais declarados. Valores, destination,
account, route, seeds, fingerprints, canonical JSON, credentials e token ficam fora
de repr, exceptions, reason codes, logs, completion report e checkpoint.

## Testes

Criar:

- `app/tests/test_delivery_template_rendering_integration.py`;
- `app/tests/test_delivery_template_rendering_integration_postgresql.py`.

Cobrir happy path literal/todas as variables, timezone, single pass, role,
normalization version, provider identity, components, fingerprint, schema vazio,
blocked, indeterminate, falhas reais das três etapas, legacy null, tenant isolation,
rollback, falha tardia, idempotência, `AlreadyPrepared` e mismatches individuais,
PII, autoflush e zero efeito externo. PostgreSQL cobre happy path, visibility,
rollback, row lock, ownership, concorrência e deve executar o arquivo novo duas vezes.

Executar regressões direcionadas, suíte normal completa e suíte PostgreSQL completa
em `postgres:16-alpine` com nome de banco contendo `test`. Totais não podem diminuir.

## Alembic e documentação

Alembic permanece 0017, uma única head, sem migration/model/drift novo; somente os
quatro índices históricos são aceitos. Atualizar somente os documentos da allowlist
com pipeline, ordem, evaluated_at, bindings, persistência, AlreadyPrepared, rollback,
PII, PostgreSQL, zero efeito externo e produção não autorizada.

## Auditoria e encerramento

Auditar status, diff check/stat/name/full, secrets e ausência de models, migrations,
providers, dispatcher, `.env`, DB, cache, logs e `.sprint-cycle` staged. Fazer staging
individual. Commit recomendado: `Integrate delivery template rendering pipeline`.
Push somente com gates verdes, completion report válido e checkpoint gerado.

Próxima sprint recomendada, sem executar nem gerar prompt:

```text
Domain 13W — Destination and provider capability guards design
Modelo: GPT-5.6 Sol
Reasoning: High
Natureza: exclusivamente documental
```
