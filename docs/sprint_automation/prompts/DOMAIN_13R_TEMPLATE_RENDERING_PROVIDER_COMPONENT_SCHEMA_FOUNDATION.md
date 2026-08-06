# {{SPRINT_ID}} — {{SPRINT_TITLE}}

Estou continuando o projeto privado `automacaosaas/saas_whatsapp`.

Execute esta sprint no workspace atual, preserve a arquitetura existente e encerre com o relatório estruturado exigido pelo ciclo local.

## Configuração obrigatória

```text
Modelo: {{MODEL}}
Reasoning: {{REASONING}}
```

Não reduza o Reasoning.

## 1. Natureza e objetivo

Esta sprint implementa exclusivamente a fundação aditiva de schema decidida na Domain 13Q para que sprints posteriores possam resolver variables, renderizar templates e congelar provider components com bindings auditáveis.

O resultado esperado é:

```text
schema/model foundation
+ compatibility e safety
+ migration SQLite/PostgreSQL
≠ resolver
≠ renderer
≠ component builder
≠ integração operacional
≠ dispatcher
≠ envio
```

Implemente apenas os bindings persistentes necessários para:

- rendering version na template e na outbox;
- destination normalization version no recipient e na outbox;
- recipient role no snapshot da outbox;
- provider template ID no snapshot da outbox;
- rendered components fingerprint na outbox;
- constraints e testes de compatibilidade correspondentes.

## 2. Não escopo absoluto

Não implementar nem ativar:

- `DeliveryTemplateVariableResolver`;
- `DeliveryTemplateRenderer`;
- `ProviderTemplateComponentBuilder`;
- parser, interpolação, placeholders ou template engine;
- cálculo de fingerprint em runtime;
- normalização de destination;
- backfill inferido;
- alteração de dados legados;
- integração desses campos no preparation pipeline;
- `DestinationGuard`;
- `ProviderCapabilityGuard`;
- send-time revalidation;
- scheduler, worker, heartbeat ou sweeper;
- dispatcher, adapter ou provider;
- HTTP, Meta Cloud API ou webhook;
- envio real ou configuração de produção;
- endpoint ou payload externo;
- refatoração ampla de services.

`WHATSAPP_REAL_SEND_ENABLED` deve permanecer ausente ou `false`. Produção continua não autorizada.

## 3. Checkpoint inicial obrigatório

Antes de alterar qualquer arquivo, confirme:

```text
Branch: main
HEAD: {{BASE_COMMIT}}
Upstream: origin/main
Working tree: clean
Alembic: {{STARTING_ALEMBIC_HEAD}} (head)
Suite normal: {{NORMAL_BASELINE}}
Suite PostgreSQL: {{POSTGRESQL_BASELINE}}
```

Execute as verificações do `docs/CODEX_PLAYBOOK.md`, incluindo status, branch, log, upstream, Alembic current e heads.

Se o repositório tiver avançado legitimamente:

1. não reverta nada;
2. confirme que o estado atual descende de `{{BASE_COMMIT}}`;
3. preserve as alterações posteriores;
4. use o código atual e os documentos canônicos como fonte de verdade;
5. registre a divergência no relatório.

Se a working tree estiver suja, não use reset, restore ou checkout para apagar trabalho. Pare antes de modificar e apresente o diagnóstico.

## 4. Fontes canônicas obrigatórias

Leia integralmente antes de implementar:

```text
docs/DELIVERY_TEMPLATE_RENDERING_AND_PROVIDER_COMPONENTS_DESIGN.md
docs/DELIVERY_PREPARATION_CONTEXT_AND_SNAPSHOT_DESIGN.md
docs/DELIVERY_PREPARATION_TRANSACTION_DESIGN.md
docs/DELIVERY_PREPARATION_SCHEMA_BINDING_DECISION.md
docs/MESSAGE_TEMPLATE_DESIGN.md
docs/NOTIFICATION_RECIPIENT_DESIGN.md
docs/AI_HANDOFF.md
docs/CODEX_PLAYBOOK.md
docs/SPRINT_LOG.md
docs/PROJECT_MAP.md
docs/DOMAIN_EVOLUTION_PLAN.md
docs/TECHNICAL_BACKLOG.md
docs/RISKS_AND_DECISIONS.md
```

Leia integralmente os artefatos executáveis relacionados:

```text
app/models/message_template.py
app/models/notification_recipient.py
app/models/outbound_message.py
app/models/reminder_job.py
app/services/delivery_preparation_service.py
app/services/delivery_preparation_context_resolver.py
app/services/delivery_preparation_snapshot_builder.py
alembic/versions/0015_delivery_preparation_schema_foundation.py
alembic/versions/0016_delivery_preparation_snapshot_schema_foundation.py
```

Leia integralmente os testes de foundation, migration, safety e PostgreSQL das migrations 0015/0016 e localize todos os testes que fixam a head atual.

Em caso de divergência, prevalece o documento `DELIVERY_TEMPLATE_RENDERING_AND_PROVIDER_COMPONENTS_DESIGN.md`, desde que a decisão seja compatível com o schema real; registre qualquer ajuste necessário.

## 5. Estado atual que deve ser preservado

Confirme no código, sem supor nomes:

- `MessageTemplate` já possui provider template ID/name, language, version, content fingerprint, variable schema e definition components;
- `NotificationRecipient` já possui role e destination, mas não possui normalization version;
- `OutboundMessage` já possui destination, route, template identity parcial e `template_components`, mas não possui os novos bindings da 13Q;
- o snapshot integrado atual termina na outbox e não envia;
- `body` permanece nulo para provider templates;
- `raw_payload` não é o lugar para novos bindings;
- `OutboundMessage.reminder_job_id` permanece o vínculo canônico;
- campos legados nullable e o fluxo pessoal existente continuam representáveis;
- Alembic possui exatamente uma head em 0016.

Não mova dados para metadata, `raw_payload`, `body`, fields legados ou strings mágicas.

## 6. Migration esperada

Crie uma única migration aditiva e reversível:

```text
revision: 0017_template_rendering_provider_component_schema_foundation
down_revision: 0016_delivery_preparation_snapshot_schema_foundation
```

Adicione somente:

```text
message_templates.rendering_version
notification_recipients.destination_normalization_version
outbound_messages.recipient_role
outbound_messages.destination_normalization_version
outbound_messages.provider_template_id
outbound_messages.rendering_version
outbound_messages.rendered_components_fingerprint
```

Todos os campos novos devem ser:

- nullable para compatibilidade legada;
- sem Python default;
- sem server default;
- sem backfill;
- com tipo e tamanho explícitos consistentes com os models atuais;
- removidos no downgrade em ordem segura.

Não crie coluna para resolved variables, rendered body, provider payload, credentials, HTTP headers, retry metadata ou conteúdo duplicado.

## 7. Constraints obrigatórias

Feche no banco, usando nomes explícitos e portáveis entre SQLite e PostgreSQL:

- `rendering_version` não pode ser blank quando presente;
- o valor inicial reconhecido é `restricted-components-v1`;
- `destination_normalization_version` não pode ser blank quando presente;
- o valor inicial reconhecido para WhatsApp é `whatsapp-e164-v1`;
- `recipient_role` da outbox, quando presente, aceita apenas os valores reais de `NotificationRecipient.role` e nunca `all`;
- `provider_template_id` da outbox não pode ser blank quando presente;
- `rendered_components_fingerprint` não pode ser blank quando presente;
- rendering version e rendered components fingerprint devem formar o bundle mínimo definido pelo design;
- destination e normalization version devem preservar o legado nullable sem permitir que o novo fluxo trate ausência como válida;
- provider template ID continua nullable porque a obrigatoriedade final depende de capability; ausência não pode ganhar fallback;
- os novos bindings não devem alterar attempts, lease, idempotency, status, dual-FK ou relacionamentos existentes.

Não imponha uma constraint não portável apenas para validar hex. Se a validação exata de SHA-256 não puder ser expressa com segurança nos dois bancos seguindo o padrão atual, mantenha no schema o limite estrutural aprovado, cubra a decisão em testes/documentação e deixe a validação semântica para a sprint responsável pelo builder. Não afrouxe o contrato silenciosamente.

## 8. Models e alinhamento de contratos

Alinhe os três models SQLAlchemy com a migration:

```text
MessageTemplate
NotificationRecipient
OutboundMessage
```

Preserve:

- nomes de tabela e relacionamentos;
- tenant isolation existente;
- tipos UTC e JSON existentes;
- ausência de secrets;
- `template_components` como snapshot JSON já existente;
- nullable sem defaults para todo campo novo.

Não integre os campos nos services nesta sprint. Não faça o ContextResolver buscar novos bindings, não altere o SnapshotBuilder, não mude `AlreadyPrepared` e não altere a composição concreta. Esses passos pertencem às Domains 13S–13V.

Se um DTO puramente estrutural precisar ser alinhado para o código importar ou para refletir o model sem executar fluxo, faça a menor mudança possível e prove que nenhum caminho operacional foi ativado. Caso contrário, preserve todos os services inalterados.

## 9. Compatibilidade legada

Prove que linhas existentes com todos os novos campos nulos continuam válidas após upgrade.

Não:

- inferir role na outbox;
- copiar destination existente e presumir E.164;
- presumir `whatsapp-e164-v1` para recipient legado;
- presumir `restricted-components-v1` para template legado;
- copiar provider template ID por SQL;
- calcular fingerprints na migration;
- preencher components;
- corrigir ou reclassificar dados antigos.

O banco permite legado nulo; o fluxo novo futuro falhará fechado até os bindings completos. Essa distinção deve estar testada e documentada.

## 10. Testes obrigatórios

Crie cobertura separada e legível para:

### Model/schema foundation

- presença, tipo, nulabilidade e ausência de defaults;
- nomes das constraints;
- valores permitidos e blank rejection;
- bundles parciais rejeitados conforme o contrato;
- linha totalmente vinculada aceita;
- legado all-null aceito;
- `all` rejeitado como recipient role concreto;
- provider template ID nullable, mas nunca blank;
- rendering/fingerprint sem defaults implícitos;
- nenhuma coluna de secret/payload/variables duplicadas.

### Migration SQLite

- upgrade 0016 → 0017;
- downgrade 0017 → 0016;
- re-upgrade 0016 → 0017;
- dados legados preservados byte/semanticamente onde aplicável;
- constraints presentes depois do upgrade e ausentes depois do downgrade;
- uma única head;
- nenhuma operação de backfill na migration.

### Safety/compatibility

- services de preparation não ganham integração ou side effects;
- scheduler, dispatcher, provider e HTTP permanecem ausentes;
- nenhuma flag de produção é habilitada;
- attempts, lease, status, idempotency e dual-FK não mudam;
- `body` e `raw_payload` não são usados como workaround;
- erros de constraint não expõem PII ou secrets adicionados pela sprint.

### PostgreSQL real

- clean upgrade até 0017;
- introspecção das novas colunas e constraints;
- legacy null compatibility;
- rejection dos estados inválidos cobertos no SQLite;
- downgrade/re-upgrade;
- `alembic check` limitado ao drift histórico já documentado;
- execução obrigatória com zero skips.

Use os helpers descartáveis existentes. Não persista URL, senha ou nome de database. Não reutilize database não comprovadamente descartável.

## 11. Arquivos esperados

Espera-se criar ou alterar somente o necessário em:

```text
app/models/message_template.py
app/models/notification_recipient.py
app/models/outbound_message.py
alembic/versions/0017_template_rendering_provider_component_schema_foundation.py
app/tests/test_template_rendering_provider_component_schema_foundation.py
app/tests/test_template_rendering_provider_component_schema_migration.py
app/tests/test_template_rendering_provider_component_schema_safety.py
app/tests/test_template_rendering_provider_component_schema_postgresql.py
```

Atualize testes existentes que fixem a head 0016 e os documentos canônicos de coordenação. Não renomeie arquivos estáveis nem reorganize o domínio.

## 12. Validação obrigatória

Execute, no mínimo:

```text
testes novos dirigidos
regressão relacionada
suite normal completa
suite PostgreSQL completa com REQUIRE_DELIVERY_PREPARATION_POSTGRESQL=1
alembic upgrade head em banco isolado
alembic current
alembic heads
alembic check
git diff --check
git status
```

Critérios:

- nenhum teste quebrado;
- PostgreSQL com zero skips;
- exatamente uma Alembic head em 0017;
- drift somente dos quatro índices históricos conhecidos;
- working tree limpa após commit;
- `HEAD` igual ao tracking ref local de `origin/main` após push;
- nenhum `.env`, database, log, cache, credential ou token versionado.

Não declare push remoto em tempo real apenas porque o tracking ref local coincide; registre se `fetch` não foi executado.

## 13. Documentação e handoff

Atualize apenas os documentos canônicos afetados, registrando:

- migration 0017 e campos adicionados;
- constraints e bundles fechados;
- compatibilidade legada e ausência de backfill;
- resultados SQLite/PostgreSQL;
- ausência de implementação de resolver/renderer/component builder;
- produção e envio ainda proibidos;
- gaps restantes;
- próxima sprint exata: `Domain 13S — DeliveryTemplateVariableResolver foundation`.

Não reescreva decisões históricas. Acrescente um checkpoint coerente ao handoff, sprint log, project map, evolution plan, backlog e risks/decisions somente onde o padrão atual exigir.

## 14. Relatório padronizado e checkpoint

Ao concluir a implementação:

1. faça um commit claro e push para `origin/main` somente após todas as validações;
2. preencha `.sprint-cycle/domain-13r/completion-report.json` sem inserir PII, destination, credentials ou URLs;
3. use o `HEAD` final de 40 caracteres em `final_commit`;
4. liste exatamente todos os arquivos criados, alterados e removidos em relação a `{{BASE_COMMIT}}`;
5. registre decisões, gaps e riscos objetivos;
6. mantenha todas as flags de safety como `false`;
7. indique a próxima sprint, modelo e Reasoning recomendados;
8. execute a tarefa VS Code `Sprint: finalizar e empacotar checkpoint` ou o comando documentado equivalente.

O gate final deve falhar se Git, relatório, secret scan, suite normal, suite PostgreSQL ou Alembic divergirem. Não edite manualmente o `checkpoint.json`, o relatório Markdown gerado, logs ou ZIP.

## 15. Critérios finais de aceite

A sprint só está concluída quando:

- a migration 0017 é aditiva, reversível e sem backfill;
- os sete campos canônicos existem nos models e no banco;
- legacy all-null permanece compatível;
- estados novos inválidos falham fechado dentro do limite portável do schema;
- nenhum service operacional foi antecipado;
- SQLite e PostgreSQL foram aprovados;
- Alembic tem uma única head;
- o relatório estruturado corresponde exatamente ao diff Git;
- o pacote de checkpoint foi produzido pelo gate;
- nenhum envio, provider, HTTP ou produção foi habilitado.

Se qualquer ponto falhar, não marque a sprint como concluída e não gere o próximo prompt como aprovado.
