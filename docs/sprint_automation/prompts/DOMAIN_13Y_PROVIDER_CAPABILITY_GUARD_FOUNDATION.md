# Domain 13Y — ProviderCapabilityGuard foundation

## Objetivo

Implementar um `ProviderCapabilityGuard` puro, read-only, determinístico,
tenant-scoped e fail-closed para avaliar capability e readiness estrutural em
`preparation` e operacional em `send`, sem provider client, banco, clock
interno, HTTP, dispatcher, envio ou produção.

Base obrigatória:

```text
commit: e1c12cc1453783d0edefe8f67d3d773aed71a85f
Alembic: 0017_template_rendering_provider_component_schema_foundation (head)
normal: 2201 passed, 100 skipped
PostgreSQL: 2301 passed, 0 skipped
```

## Escopo executável

Criar:

```text
app/services/provider_capability_guard.py
app/tests/test_provider_capability_guard.py
app/tests/test_provider_capability_guard_safety.py
```

Atualizar somente os documentos permitidos pelo spec quando necessário para
registrar API real, decisões, testes e handoff. Não alterar models, migrations,
repositories, settings, delivery preparation, rendering, outbox, dispatcher,
scheduler, webhook ou WhatsAppService.

## API e DTOs

Fechar uma API equivalente a:

```text
ProviderCapabilityGuard.evaluate(context, evaluated_at)
```

Usar DTOs frozen e tipos fechados para:

- phases `preparation` e `send`;
- decisions `passed`, `blocked`, `indeterminate`;
- identidade de snapshot/outbox;
- capability/readiness evidence;
- checks, reasons e result sanitizados.

O contexto deve transportar IDs internos, workspace, environment, channel,
message type, provider, account reference, route key, provider template ID e
name, language, rendering version, component types e bindings opcionais de
snapshot/outbox. Account, route e template references devem usar `repr=False`.

O resultado não pode conter account reference, route key, provider template
ID/name, credentials, URLs, headers, payloads ou component values. Pode conter
provider de catálogo, IDs internos, decisão, reason codes, versions e
timestamps de evidence sanitizados.

## Catálogo v1

Suportar somente o binding estrutural:

```text
channel: whatsapp
provider: meta
message_type: template
capability_version: meta-whatsapp-template-v1
language: pt_BR
rendering_version: restricted-components-v1
component types, em ordem e sem repetição: header opcional, body obrigatório
environments: development e staging
production: bloqueada
```

Provider, channel, message type, capability version, language, rendering
version ou component type desconhecido deve falhar fechado com reason canônico.
O guard não seleciona provider, account, route ou template alternativo.

## Evidence e freshness

Receber evidence pronta e tenant/environment/provider/account/route/template-
scoped. Não carregar evidence, não consultar cache e não inventar estado.

A evidence deve declarar:

- capability/source versions e disponibilidade;
- bindings exatos;
- message types, languages, rendering versions e component types suportados;
- environment, capability, account, route e template states;
- kill switch e feature flag states/versions;
- rate/readiness state/version;
- `evaluated_at` e `valid_until` por grupo operacional.

Freshness v1, sem grace period:

| Grupo | preparation | send |
| --- | ---: | ---: |
| capability/account/route/template | 5 minutos | 30 segundos |
| kill switch/feature flag | 30 segundos | 5 segundos |
| rate/readiness | 30 segundos | 10 segundos |

Timestamp naive, futuro, stale, expirado, janela inválida, versão ausente,
evidence unavailable ou state unknown resulta em `indeterminate`. Negação
explícita resulta em `blocked`. Kill switch ativo prevalece. Rate limited é
`blocked` com `retryable=true`; o guard não agenda retry nem altera attempts.

## Preparation-time e send-time

Preparation valida binding estrutural, catálogo, environment, capability,
account/route/template readiness, kill switch/feature e rate quando conhecidos.
Um `passed` autoriza somente continuar a preparação.

Send exige snapshot e outbox identities completas, iguais ao contexto e entre
si, e revalida todos os estados com freshness de send-time. Um resultado de
preparation nunca é reutilizado como autorização de envio.

Cross-workspace é `blocked` sem enumerar existência. Mismatch entre contexto,
snapshot, outbox e evidence falha fechado e nunca repara, troca ou redireciona
binding.

## Reason codes

Implementar o catálogo v1 documentado em
`docs/DESTINATION_AND_PROVIDER_CAPABILITY_GUARDS_DESIGN.md`, incluindo:

- `provider_capability_allowed`;
- provider/account/route/template/language/rendering/component/message/
  environment unsupported ou incomplete;
- `provider_cross_workspace` e `provider_snapshot_outbox_mismatch`;
- kill switch, feature, account, route, template, capability e rate blocks;
- context/evidence missing, stale, invalid, unavailable e states unknown.

Precedência:

```text
blocked > indeterminate > passed
```

Reasons devem ser ordenados, deduplicados e sanitizados.

## Pureza e efeitos proibidos

Não importar SQLAlchemy, requests/httpx, settings, WhatsAppService, provider
adapter, dispatcher, scheduler, worker, filesystem, random ou UUID. Não usar
`datetime.now`, `utcnow`, relógio do processo, logs ou globals mutáveis. Não
receber `Session`. Não fazer query, lock, add, flush, commit, rollback, cache,
HTTP, retry ou chamada externa.

## Testes

Cobrir:

- API pública, DTOs frozen e determinismo;
- happy paths de preparation/send;
- catálogo e component order/duplicates;
- IDs/bindings incompletos e mismatch snapshot/outbox;
- tenant/environment scope;
- account, route, template, capability, kill switch, feature e rate states;
- missing/unavailable/malformed/stale/future/expired evidence;
- limites exatos de freshness para cada grupo e fase;
- precedência, ordem e deduplicação de reasons;
- `retryable` somente para rate limited e indeterminate;
- ausência de PII/references em repr, result e errors;
- ausência de banco, rede, clock, settings, provider e efeitos externos.

Não criar teste PostgreSQL específico para componente puro. A suíte PostgreSQL
completa permanece gate obrigatório, sem skips.

## Não escopo absoluto

Não integrar com DestinationGuard, DeliveryGuard, eligibility, preparation,
rendering, snapshot, outbox, compliance, dispatcher, provider adapter, Meta,
HTTP ou envio. Não criar migration, model, repository, endpoint, config,
dependency ou produção.

## Validação e entrega

Alembic deve permanecer em `0017`, uma única head, sem drift novo. Executar
testes direcionados, regressão adjacente, suíte normal e PostgreSQL. Auditar
paths, secrets e diff. Usar commits separados para automação e domínio, fazer
push somente com gates verdes e terminar com `main == origin/main`, working
tree limpa e produção desabilitada.

Próximo handoff, sem executar:

```text
Domain 13Z — Guard integration safety
Modelo: GPT-5.6 Sol
Reasoning: High
```
