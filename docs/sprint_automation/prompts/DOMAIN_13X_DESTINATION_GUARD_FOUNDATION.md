# {{SPRINT_TITLE}}

## Execução

- Sprint: `{{SPRINT_ID}}`
- Modelo: `{{MODEL}}`
- Reasoning: `{{REASONING}}`
- Base efetiva preparada: `{{BASE_COMMIT}}`
- Alembic inicial/final esperado: `{{STARTING_ALEMBIC_HEAD}}`
- Baseline normal: `{{NORMAL_BASELINE}}`
- Baseline PostgreSQL: `{{POSTGRESQL_BASELINE}}`
- Produção e envio real: não autorizados.

Use exclusivamente a automação versionada e respeite a allowlist do spec. Não
execute a sprint seguinte automaticamente.

Preserve no handoff a cadeia Domain 13W: início `a673916abafdf5ed6770f40eb1c48fcce2adac32`,
bootstrap `8fc37f13be4f6ca82e6c808cda735dccbe9b0987` e final
`aeccddcb1d928f4ebe36fc31c8562d3975b22e9f`.

## Objetivo único

Implementar `DestinationGuard` como componente puro, read-only,
tenant-scoped, determinístico e fail-closed. Ele valida destination,
`destination_normalization_version`, channel, environment, bindings
recipient/snapshot/outbox e evidência de policy injetada. Não consulta banco,
relógio, rede, Meta ou provider e não integra ao pipeline nesta sprint.

## API e DTOs

Criar `app/services/destination_guard.py` com contrato equivalente a:

```text
DestinationGuard.evaluate(context, evaluated_at) -> DestinationGuardResult
```

Definir enums fechados para phase, decision, checks, policy states e reason
codes; DTOs frozen para contexto, evidência, checks e resultado; exception de
input sanitizada apenas para shape/programming errors. Destination e qualquer
binding sensível ficam fora de `repr`, exceptions, results e logs.

Decisões:

```text
passed
blocked
indeterminate
```

Precedência:

```text
blocked > indeterminate > passed
```

Reason codes devem seguir o catálogo canônico da Domain 13W, ordem estável,
deduplicação e zero valor sensível. `passed` de preparation nunca representa
autorização de envio.

## Catálogo v1

- channel funcional: somente `whatsapp`;
- normalization version: somente `whatsapp-e164-v1`;
- formato: `^\+[1-9][0-9]{7,14}$`;
- environments conhecidos: `development`, `staging`, `production`;
- sem trim, correção, inferência de país, remoção de pontuação ou fallback;
- outros channels/versions/formats são bloqueados.

## Fonte e tenant scope

- preparation: destination/version do recipient são autoritativos;
- send: outbox preserva a intenção imutável e deve continuar igual ao recipient
  atual e ao snapshot;
- workspace de contexto e policy evidence deve coincidir exatamente;
- mismatch cross-workspace bloqueia sem enumerar existência;
- mismatch nunca repara, redireciona, renormaliza ou troca destino;
- policy evidence deve estar vinculada à mesma destination, channel,
  environment e normalization version em memória, com campos sensíveis fora de
  `repr`.

## Preparation-time e send-time

Preparation valida estrutura, formato, versão, bindings opcionais presentes e
policy fresca. Send exige outbox/snapshot completos, recipient ainda ativo,
igualdade de destination/version e policy fresca de send-time.

Freshness v1:

- preparation: no máximo 5 minutos;
- send: no máximo 30 segundos;
- `evaluated_at` vem do chamador, aware/UTC;
- evidence exige `evaluated_at`, `valid_until` e policy version exata;
- future, naive, expired, stale, malformed, missing ou unavailable é
  `indeterminate`;
- limite exato é aceito; não existe grace period nem clock interno.

## Environment, region e test numbers

Policy evidence injetada declara, de forma explícita e tri-state, se
environment, region, test number e real destination são permitidos. Unknown ou
evidence incompleta é indeterminate. Negação explícita é blocked. Em
development/staging, real destination sem permissão explícita usa
`destination_test_number_required`; test number não permitido usa
`destination_test_number_not_allowed`. Production não é habilitada por este
guard nem por esta sprint.

## Pureza e efeitos proibidos

Não importar SQLAlchemy, requests/httpx, settings, WhatsAppService, provider,
dispatcher, scheduler, worker, filesystem, random ou UUID. Não usar
`datetime.now`, `utcnow`, clock do processo, logs ou globals mutáveis. Não
receber `Session`. Não fazer query, lock, add, flush, commit, rollback ou HTTP.

## Testes

Criar:

```text
app/tests/test_destination_guard.py
app/tests/test_destination_guard_safety.py
```

Cobrir API pública, DTOs frozen, happy path de preparation/send, E.164 e
limites, channel/version/environment, missing/blank, policy scope, cross-tenant,
recipient/snapshot/outbox mismatch, recipient inativo, test/real numbers,
region, unavailable/malformed/stale/future/expired evidence, limites exatos de
freshness, precedência, ordem/deduplicação, determinismo, PII/repr/errors,
absence de clock/I/O/SQLAlchemy/network e zero efeito externo.

Não criar teste PostgreSQL específico para um componente deliberadamente puro.
A suíte PostgreSQL completa continua obrigatória e deve manter zero skips.

## Não escopo absoluto

Não integrar DestinationGuard em DeliveryPreparationService/composition,
DeliveryGuard, eligibility, rendering, snapshot ou outbox. Não implementar
ProviderCapabilityGuard, compliance revalidation, dispatcher, provider adapter,
HTTP, Meta, envio, scheduler, worker, model, migration, endpoint, config ou
produção. Não instalar dependência.

## Alembic e documentação

Alembic permanece `0017_template_rendering_provider_component_schema_foundation`,
uma única head, sem migration/model e sem drift além dos quatro índices
históricos permitidos. Documentar API real, DTOs, freshness, reason codes,
tenant scope, PII, pureza, testes e ausência de integração.

O próximo handoff deve recomendar, sem executar:

```text
Domain 13Y — ProviderCapabilityGuard foundation
Modelo: GPT-5.6 Sol
Reasoning: High
```

## Auditoria, completion e Git

Revise status, diff check/stat/name/full, paths sensíveis e secret scan. Use
staging individual. Não use reset/clean/restore destrutivo, stash, force push
ou `git add .` sem revisão.

Preencha completion report, execute `report`, `validate`, `checkpoint/finalize`
e gere `next-prompt-context`; não gere nem execute o prompt da 13Y. Commit
recomendado:

```text
Add destination guard foundation
```

Push somente com gates verdes. Finalize com `main == origin/main`, working tree
limpa, produção desabilitada e nenhum secret/artifact versionado.
