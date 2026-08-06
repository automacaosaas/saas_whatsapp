# {{SPRINT_TITLE}}

## Execucao

- Sprint: `{{SPRINT_ID}}`
- Modelo: `{{MODEL}}`
- Reasoning: `{{REASONING}}`
- Base efetiva preparada: `{{BASE_COMMIT}}`
- Alembic inicial/final esperado: `{{STARTING_ALEMBIC_HEAD}}`
- Baseline normal: `{{NORMAL_BASELINE}}`
- Baseline PostgreSQL: `{{POSTGRESQL_BASELINE}}`
- Producao e envio real: nao autorizados.

Use exclusivamente a automacao versionada e respeite a allowlist do spec.
Nao execute a sprint seguinte automaticamente.

## Objetivo unico

Implementar `DeliveryTemplateVariableResolver`, com `Session` injetada,
tenant-scoped, read-only, `Session.no_autoflush`, DTO imutavel e valores
tipados para o registry fechado:

- `recipient_name`: `str`, fonte `Contact.name`, PII;
- `event_date`: `date`, fonte `Event.starts_at` em `Event.timezone`;
- `event_time`: `time`, mesma fonte e timezone;
- `workspace_name`: `str`, fonte `Workspace.name`.

O pipeline futuro e:

```text
DeliveryPreparationContext
-> DeliveryTemplateVariableResolver
-> DeliveryTemplateRenderer
-> ProviderTemplateComponentBuilder
-> DeliveryPreparationSnapshotBuilder
```

Esta sprint implementa somente o primeiro componente.

## Fontes obrigatorias

Leia integralmente todos os documentos listados em `canonical_documents` no
spec, os quatro componentes atuais de delivery preparation, os models de
Workspace, Contact, Event, NotificationRecipient, MessageTemplate,
ReminderJob e OutboundMessage, a migration 0017 e os testes das Domains
13N-13R. Nao suponha campos ou formatos.

## API e contratos

Crie `app/services/delivery_template_variable_resolver.py` com:

- `DeliveryTemplateVariableResolver(db: Session)`;
- `resolve(context, variable_schema, evaluated_at) -> ResolvedTemplateVariables`;
- DTO frozen, sem ORM/Session/dict mutavel, com ordem deterministica e PII fora
  de `repr`;
- enum de reason codes e exception de dominio sanitizada;
- falhas esperadas separadas de erros de infraestrutura, que devem propagar.

Use as assinaturas reais mais coerentes com os contratos existentes.

## Variable schema

Confirme o shape canonico documentado e valide estritamente:

- estrutura e versao;
- keys, ordem, duplicidade, tipos e required;
- campos desconhecidos, extras e limites;
- schema vazio retorna colecao imutavel vazia e executa zero queries;
- unknown, forbidden, duplicate, malformed e type mismatch falham fechado;
- nao corrija, deduplique ou remova dados silenciosamente.

Nao use `getattr` dinamico, reflection, `__dict__`, metadata livre, paths
arbitrarios ou `str(value)` generico.

## Fontes canonicas e tenant isolation

- valide `context.workspace_id` antes de consultar;
- toda query deve conter workspace;
- Contact, Event e Workspace devem ser do mesmo tenant do contexto;
- nao consulte por ID global isolado;
- inexistente e cross-workspace usam reason sanitizado sem enumeracao;
- nao consulte ReminderJob ou OutboundMessage novamente.

`recipient_name` vem somente de `Contact.name`, presente, string nao vazia e
dentro do limite canonico. Nao use destination, telefone, email ou IDs como
fallback.

`workspace_name` vem somente de `Workspace.name`, presente e nao vazio.

`event_date` e `event_time` derivam de `Event.starts_at` convertido por IANA
`Event.timezone`, sem timezone do processo, workspace ou fallback UTC. Retorne
`date` e `time`, nunca texto final. Timezone ausente/invalida e datetime naive
falham fechado. Cubra DST.

## Query plan

- schema vazio: zero queries;
- somente workspace: uma query;
- somente recipient: uma query;
- event date + time: uma unica query;
- fontes diferentes: uma query por entidade necessaria, em ordem deterministica;
- zero ReminderJob/OutboundMessage;
- zero `FOR UPDATE`, `FOR SHARE`, savepoint ou locks.

## evaluated_at

Exija datetime presente, timezone-aware e equivalente a UTC, igual ao
`context.evaluated_at`. Preserve o instante. Nao gere ou normalize clock e nao
use `datetime.now`, `utcnow`, `clock_timestamp`, UUID ou random.

## PII e dados proibidos

`recipient_name` pode existir somente dentro do DTO e nao aparece em repr,
exception, reason ou logs. O resolver nao produz logs.

Nao acesse ou retorne diagnostico, condicao clinica, prontuario, observacoes,
Event.description, metadata, destination, telefone, email, documento,
provider account, route, credentials, lease, owner, payload, idempotency seed,
conteudo completo de template ou IDs desnecessarios. Crie testes-canario.

## Read-only

Use `with db.no_autoflush:`. Nao chame `add`, `delete`, `flush`, `commit`,
`rollback`, `close` ou savepoint. Mudanca pendente nao relacionada deve
permanecer nao persistida, nao descartada e sob controle do chamador.

## Reasons minimos

Use nomes consistentes equivalentes a:

```text
context_invalid
variable_schema_invalid
variable_unknown
variable_forbidden
variable_duplicate
variable_type_mismatch
variable_value_missing
variable_value_invalid
workspace_not_visible
contact_not_visible
event_not_visible
event_timezone_missing
event_timezone_invalid
event_starts_at_invalid
evaluated_at_invalid
evaluated_at_mismatch
```

Reasons e mensagens nunca incluem valores. SQLAlchemy/connection/timeout/bugs
propagam sem conversao indiscriminada.

## Nao escopo absoluto

Nao implemente ou altere renderer, placeholder/interpolacao, escaping final,
component builder, provider payload, Meta components, dispatcher, provider,
HTTP, DestinationGuard, ProviderCapabilityGuard, send-time revalidation,
scheduler, worker, heartbeat, outbox, AlreadyPrepared, models, migration ou
fluxo do DeliveryPreparationService/composition/snapshot/eligibility/guard.
Nao instale dependencia e nao habilite producao.

## Arquivos funcionais esperados

```text
app/services/delivery_template_variable_resolver.py
app/tests/test_delivery_template_variable_resolver.py
app/tests/test_delivery_template_variable_resolver_postgresql.py
```

Atualize `app/services/__init__.py` somente se exports explicitos forem padrao.
Atualize apenas os documentos e arquivos de automacao permitidos no spec.

## Testes locais

Cubra schema vazio, cada variavel, conjunto completo, tipos, ordem, DTO frozen,
evaluated_at, schemas invalidos, recipient/workspace ausentes ou blank,
cross-workspace, PII, timezone ausente/invalida, naive, DST, read-only,
no-autoflush, contagem minima de queries, zero job query e zero locks.

## PostgreSQL obrigatorio

Cubra tenant isolation, READ COMMITTED, invisibilidade pre-commit, visibilidade
pos-commit, no-autoflush, zero row locks, timezone-aware, mesma Session,
read-only e cross-workspace. Execute o arquivo novo duas vezes em
`postgres:16-alpine` descartavel, sem volume, com URL sanitizada e cleanup.

## Regressao e suites

Execute novo componente e regressao de ContextResolver, SnapshotBuilder,
preparation integrada, MessageTemplate, NotificationRecipient, Event,
Workspace, Contact e schema 0017, incluindo PostgreSQL relacionado.

Depois execute suite normal e PostgreSQL obrigatoria completas. Os totais devem
ser no minimo os baselines e aumentar com os testes novos. Timeout ou falha nao
podem virar sucesso.

## Alembic

Alembic deve permanecer em
`0017_template_rendering_provider_component_schema_foundation`, uma unica head,
sem migration/model e sem drift alem dos quatro indices historicos permitidos.

## Documentacao

Registre API real, DTO, registry, query plan, tenant isolation, timezone, PII,
no-autoflush, testes, ausencia de integracao e renderer pendente nos documentos
permitidos. O AI handoff deve recomendar:

```text
Domain 13T — DeliveryTemplateRenderer foundation
Modelo: GPT-5.6 Sol
Reasoning: High
```

## Auditoria, completion e Git

Revise status, diff check, stat, names, diff integral, paths sensiveis e secret
scan. Use staging individual. Nao use reset/clean/restore destrutivo, stash,
force push ou `git add .` sem revisao.

Preencha completion report conforme o schema, execute `report`, `validate` e
`checkpoint/finalize`. Gere `next-prompt-context`, mas nao gere nem execute o
prompt da Domain 13T. Commit recomendado:

```text
Add delivery template variable resolver
```

Push somente com gates verdes. Finalize com `main == origin/main`, working tree
limpa, producao desabilitada e nenhum secret/artifact versionado.
