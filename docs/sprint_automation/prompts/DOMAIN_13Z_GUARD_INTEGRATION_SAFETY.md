# Domain 13Z — Guard integration safety

## Objetivo

Integrar o pipeline de preparation na ordem:

```text
DeliveryEligibilityService
-> DeliveryGuard
-> DestinationGuard preparation-time
-> ProviderCapabilityGuard preparation-time
-> rendering pipeline
-> snapshot
-> outbox
```

Preservar a transação caller-owned, o mesmo `evaluated_at` UTC obtido do banco,
tenant scope, fail-closed, ausência de provider/HTTP e nenhuma autorização de
send-time ou produção.

Base:

```text
commit: 5d95cd4349a070009fbdc54f79719bb1ce5f0b06
Alembic: 0017_template_rendering_provider_component_schema_foundation (head)
normal: 2328 passed, 100 skipped
PostgreSQL: 2428 passed, 0 skipped
```

## Boundary de evidências

Criar no domínio de preparation um contrato frozen equivalente a:

```text
DeliveryPreparationGuardEvidence
  evaluated_at: UTC datetime
  destination_policy_evidence: object
  provider_capability_evidence: object

DeliveryPreparationGuardEvidenceResolver.resolve(
  context,
  evaluated_at,
) -> DeliveryPreparationGuardEvidence | None
```

O resolver é injetado. Esta sprint não implementa loader, cache, query adicional
de policy, provider client ou acesso externo. O bundle deve estar vinculado ao
mesmo `evaluated_at` do banco; bundle ausente, shape inválido ou timestamp
divergente é `indeterminate` e exige rollback integral.

## Contexto autoritativo

Estender `DeliveryPreparationContext` somente com dados já existentes em
`NotificationRecipient` necessários ao DestinationGuard:

- status/active;
- `updated_at` UTC.

O resolver atual deve selecionar esses campos tenant-scoped na mesma query, sem
query extra, lock extra, commit ou autoflush. Não criar coluna ou migration.

Component types do ProviderCapabilityGuard devem ser derivados somente das
definições estruturais já resolvidas, sem resolver valores, renderizar template
ou carregar PII. Definition inválida falha fechado antes do rendering.

## Integração dos guards

`DeliveryPreparationService` deve receber explicitamente:

- `DestinationGuard`;
- `ProviderCapabilityGuard`;
- `DeliveryPreparationGuardEvidenceResolver`.

O composition root instancia os dois guards puros, mas exige o resolver de
evidence do chamador. Não criar fallback permissivo nem evidence sintética em
produção.

Mapear o contexto para os DTOs preparation-time sem snapshot/outbox. Passar o
mesmo `evaluated_at` a resolver e aos dois guards. Validar integralmente os
resultados antes de decidir.

Decisões:

- destination `blocked`: finaliza o job pelo caminho bloqueado existente, sem
  rendering/snapshot/outbox;
- destination `indeterminate`: rollback obrigatório, retryable, sem mutation
  persistível;
- provider capability `blocked`: mesmo bloqueio antes do rendering;
- provider capability `indeterminate`: rollback obrigatório e retryable;
- result type, phase, scope, IDs, provider, channel, environment ou timestamp
  divergente: dependency result inválido e rollback;
- apenas os dois `passed` permitem chegar ao rendering.

Adicionar reason codes de preparation específicos e sanitizados. Não incluir
destination, account, route, template identity, evidence ou component values no
resultado ou exception.

## PII e efeitos

Blocked/indeterminate não podem chamar:

- template variable resolver;
- renderer;
- provider component builder;
- snapshot builder;
- insert/reconcile de outbox;
- provider, HTTP, scheduler ou dispatcher.

Os guards podem receber as referências estritamente necessárias em memória,
mas nenhuma referência sensível pode aparecer em `repr`, errors, reports ou
logs. Não adicionar logging.

## Preparation-time versus send-time

Fechar e documentar:

- resultados/evidências de preparation não são persistidos como autorização de
  envio;
- `eligibility_evaluated_at` continua sendo timestamp de preparation, não prova
  de readiness atual;
- futura send-time orchestration deve reler contexto e obter evidence nova;
- deve executar compliance revalidation, DestinationGuard send-time e
  ProviderCapabilityGuard send-time antes do adapter;
- esta sprint não cria esse fluxo, dispatcher, provider adapter ou HTTP.

## Testes obrigatórios

Cobrir pelo menos:

- ordem exata dos cinco boundaries antes de snapshot/outbox;
- um único `evaluated_at` em eligibility, DeliveryGuard, evidence resolver,
  DestinationGuard, ProviderCapabilityGuard, rendering e snapshot;
- destination/provider blocked e indeterminate sem rendering ou PII expansion;
- evidence bundle missing/invalid/timestamp mismatch;
- results malformed, wrong phase, tenant, IDs, provider, channel, environment e
  timestamp;
- recipient inactive/changed e component definition inválida;
- exceptions/result/repr sem PII e referências opacas;
- rollback, no internal commit e no partial outbox;
- already-prepared continua read-only e não reexecuta guards/evidence/rendering;
- SQLite e PostgreSQL existentes continuam verdes;
- composition não cria loader/provider/HTTP oculto.

## Não escopo

Não criar loader real, cache, repository, model, migration, coluna, audit log,
send-time revalidation, compliance orchestration, dispatcher, scheduler,
provider adapter, Meta client, HTTP, retry, endpoint, config, dependency ou
produção. Não alterar regras internas dos três guards.

## Entrega

Alembic permanece em `0017`, uma única head e sem drift novo. Executar testes
direcionados, regressão adjacente, suíte normal e PostgreSQL. Auditar diff,
allowlist e secrets. Usar commits separados para automação e domínio, fazer
push somente com gates verdes e terminar com `main == origin/main`, working
tree limpa e produção desabilitada.

Próximo handoff deve recomendar desenho/implementação dos loaders de evidência
e da futura orquestração send-time, sem iniciar automaticamente nenhuma delas.
