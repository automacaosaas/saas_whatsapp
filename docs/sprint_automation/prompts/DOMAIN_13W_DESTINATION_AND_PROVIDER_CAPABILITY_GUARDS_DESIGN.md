# Domain 13W — Destination and provider capability guards design

## Checkpoint

- Branch `main`, base `{{BASE_COMMIT}}`.
- Alembic inicial/final: `{{STARTING_ALEMBIC_HEAD}}`.
- Baseline normal: `{{NORMAL_BASELINE}}`.
- Baseline PostgreSQL: `{{POSTGRESQL_BASELINE}}`.
- Produção não autorizada.

## Automação

Executar `inspect`, `prepare`, `validate`, `report`, `checkpoint` e
`next-prompt-context` conforme `docs/SPRINT_CYCLE_AUTOMATION.md`. Commit e push
são explícitos e somente após gates verdes. Não executar Domain 13X.

## Natureza e escopo

Esta sprint é exclusivamente documental. Criar o documento canônico
`docs/DESTINATION_AND_PROVIDER_CAPABILITY_GUARDS_DESIGN.md` e alinhar somente os
documentos Markdown da allowlist. Não criar ou alterar código funcional, service,
model, migration, teste, provider, endpoint, HTTP, dispatcher, scheduler, worker,
adapter ou configuração de produção.

O design deve preservar a distinção central:

```text
mensagem preparada corretamente != mensagem ainda autorizada a ser enviada agora
```

## DestinationGuard

Definir, sem implementação:

- fonte autoritativa da destination;
- `destination_normalization_version`;
- regras por channel, incluindo E.164 e futuras versões;
- restrições por environment e test numbers;
- destination inválida ou não suportada;
- isolamento de workspace e cross-workspace;
- mismatches entre recipient, snapshot e outbox;
- PII, masking e telemetria segura;
- freshness das evidências;
- validação em preparation-time e revalidação em send-time;
- fail-closed e catálogo estável de reason codes.

## ProviderCapabilityGuard

Definir, sem implementação:

- provider, provider account reference e route;
- provider template ID, provider template name e language;
- rendering version e component types;
- account, route e template readiness;
- environment, capability version, kill switch e feature flags;
- rate/readiness state;
- validação em preparation-time e send-time;
- cache, freshness, fail-closed e reason codes.

## Contratos e precedência

Fechar contratos conceituais equivalentes a:

```text
DestinationGuard.evaluate(context, evaluated_at)
ProviderCapabilityGuard.evaluate(context, evaluated_at)
```

Definir DTOs de contexto e resultado. Quando aplicável, os resultados comuns são
`passed`, `blocked` e `indeterminate`, com precedência:

```text
blocked > indeterminate > passed
```

Nenhuma evidência operacional pode ser considerada válida indefinidamente. Definir
política explícita de freshness, timestamps, expiração, cache e comportamento diante
de evidência ausente, inválida ou obsoleta.

## Preparation-time e send-time

Preparation-time valida estrutura relativamente estável: destination presente,
normalization version suportada, channel compatível, provider binding completo,
identidade completa da provider template, component types estruturalmente suportados,
environment permitido e route estruturalmente válida.

Send-time valida novamente o estado operacional atual: opt-out, consent, kill switch,
provider account ativo, route disponível, capability atual, template disponível,
destination permitida, environment permitido, rate/readiness e freshness das
evidências.

## Schema gaps

Avaliar capability snapshot/version, `readiness_evaluated_at`, route capability
reference, kill-switch state, provider account state e destination validation version.
Não criar migration. Fechar exatamente uma decisão:

- `schema gap bloqueador: sim`, com próxima sprint de schema foundation; ou
- `schema gap bloqueador: não`, com próxima sprint Domain 13X.

Registrar gaps não bloqueadores e justificar por que estado operacional dinâmico não
deve ser tratado como verdade persistida indefinidamente.

## Ordem futura do pipeline

Preparation:

```text
Eligibility
-> DeliveryGuard
-> DestinationGuard
-> ProviderCapabilityGuard
-> rendering pipeline
-> snapshot
-> outbox
```

Envio:

```text
Dispatcher
-> send-time compliance revalidation
-> DestinationGuard send-time
-> ProviderCapabilityGuard send-time
-> provider adapter
-> HTTP
```

## Critérios de aceite

- somente Markdown na entrega de domínio;
- nenhum service, model, migration ou teste alterado;
- nenhum provider, HTTP, dispatcher ou produção;
- APIs, DTOs, reason codes, freshness, PII/masking, readiness e kill switch definidos;
- preparation-time versus send-time fechado;
- schema gaps classificados e sequência de sprints definida;
- suíte normal e PostgreSQL preservadas;
- Alembic permanece 0017, uma única head, sem drift novo.

## Auditoria e encerramento

Auditar status, diff check/stat/name/full, secrets e ausência de código, migrations,
`.env`, DB, cache, logs e `.sprint-cycle` staged. Fazer staging individual. Commit
recomendado: `Document destination and provider capability guards`. Push somente com
gates verdes, completion report válido e checkpoint gerado.

Se não houver schema gap bloqueador, recomendar, sem executar nem gerar prompt:

```text
Domain 13X — DestinationGuard foundation
Domain 13Y — ProviderCapabilityGuard foundation
Domain 13Z — Guard integration safety
```
