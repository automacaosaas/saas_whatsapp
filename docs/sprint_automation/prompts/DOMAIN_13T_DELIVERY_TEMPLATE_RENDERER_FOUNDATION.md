# Domain 13T — DeliveryTemplateRenderer foundation

## Checkpoint e configuração

- Modelo: `GPT-5.6 Sol`.
- Reasoning: `High`.
- Branch: `main`.
- Commit inicial: `693d588d3ba582d00ce1b481c23af86d61392e5c`.
- Upstream: `origin/main`.
- Working tree inicial: limpa.
- Alembic inicial/final: `0017_template_rendering_provider_component_schema_foundation`.
- Baseline normal: `1952 passed, 96 skipped`.
- Baseline PostgreSQL: `2048 passed, 0 skipped`.
- Produção não autorizada.

Preservar a cadeia auditável Domain 13S: prompt base `ba54aee`, bootstrap
`a180576` e final `693d588`. Não reescrever histórico.

## Automação obrigatória

Usar `docs/SPRINT_CYCLE_AUTOMATION.md` e os schemas versionados. Executar
`inspect`, `prepare`, `validate`, `report`, `checkpoint` ou `finalize` e
`next-prompt-context`. Nenhuma operação pode ocultar commit ou push.

## Escopo exclusivo

Implementar apenas `DeliveryTemplateRenderer`, puro e determinístico, no fluxo
futuro entre `DeliveryTemplateVariableResolver` e
`ProviderTemplateComponentBuilder`. Não integrar ao preparation, snapshot,
outbox, scheduler, worker, dispatcher, provider, HTTP ou envio real.

Criar:

- `app/services/delivery_template_renderer.py`;
- `app/tests/test_delivery_template_renderer.py`;
- teste de contrato separado somente se claramente útil.

Não criar model, migration, endpoint, guard, component builder ou adapter.
Não alterar funcionalmente services existentes. Não instalar dependência.

## Fontes autoritativas

Ler integralmente os documentos canônicos listados no spec, além de:

- `app/services/delivery_template_variable_resolver.py`;
- `app/services/delivery_preparation_snapshot_builder.py`;
- `app/services/delivery_preparation_context_resolver.py`;
- `app/services/delivery_preparation_service.py`;
- `app/models/message_template.py`;
- `app/models/outbound_message.py`;
- `alembic/versions/0017_template_rendering_provider_component_schema_foundation.py`;
- testes das Domains 13Q, 13R e 13S.

Confirmar no código real DTOs, schema, fields, language, rendering version,
fingerprints, limites, header/body, enums, reasons e exceptions. Não supor.

## Contrato do renderer

API conceitual:

```text
render(template_definition, resolved_variables, language, rendering_version)
  -> RenderedTemplate
```

Usar a API real mais coerente. O renderer deve ser puro: sem construtor quando
possível, Session, SQLAlchemy, ORM, banco, clock, UUID, random, filesystem,
environment, locale global, timezone global, rede, provider ou efeito externo.

`RenderedTemplate` deve ser frozen, tipado, imutável, provider-agnostic e sem
ORM, Session, credentials, route, destination, lease ou payload HTTP. Conteúdo
sensível deve ficar fora de `repr`.

## Parser restrito

Aceitar somente placeholders simples `{{variable_name}}`. Implementar parser
próprio de passagem única. Proibir expressions, operações, filtros, pipes,
loops, conditions, imports, functions, attributes, indices, paths, nesting e
código. Não usar engine genérica, `str.format`, `format_map`, substitution,
`eval`, `exec`, `getattr` ou reflection.

Detectar abertura/fechamento, placeholder vazio, malformado, braces não
balanceadas, nesting e key desconhecida. Valores contendo braces são texto
literal após substituição e nunca passam por segunda expansão.

## Variables e tipos

Receber `ResolvedTemplateVariables` real. Validar ordem determinística, nomes
declarados, ausência de extra/missing/duplicada, tipos, language e rendering
version. Não consultar fontes novamente.

Registry v1 fechado:

- `recipient_name`: string;
- `workspace_name`: string;
- `event_date`: date;
- `event_time`: time.

Formatar explicitamente; não aplicar `str(value)` genérico. Em `pt-BR`, date é
`dd/MM/yyyy` e time é `HH:mm`. Não reconverter timezone nem usar locale do SO.
Suportar somente language canônica confirmada no design, sem fallback ou
normalização silenciosa. Rendering version inicial:
`restricted-components-v1`, obrigatória e sem fallback/latest.

## Template definition, Unicode e limites

Validar definição por DTO/protocolo fechado, nunca dict livre. Rejeitar tipo,
shape, field extra, header/body inválido, placeholder inválido/desconhecido e
inconsistência com as variáveis resolvidas.

Aplicar NFC determinístico. Preservar acentos e emojis. Rejeitar controles,
null byte, surrogates inválidos e demais caracteres proibidos conforme design;
newline somente na política aprovada. Não aplicar escaping JSON, HTTP, HTML,
URL, shell, SQL ou provider-specific.

Usar somente limites fechados no design/model para definição, placeholders,
valores, header, body, total e linhas. Se um limite obrigatório estiver aberto,
documentar e não concluir inseguramente.

## Fingerprints e PII

Distinguir template content fingerprint de rendered components fingerprint.
Implementar somente a responsabilidade canônica do renderer. Se o fingerprint
renderizado pertencer ao futuro builder, não calculá-lo aqui e retornar apenas
dados necessários. Nunca usar `repr`, hash Python, pickle ou ordem acidental.

Tratar conteúdo renderizado como PII potencial. Não expor conteúdo, variables,
template body ou canários em repr, exceptions, reason codes, logs, completion
report ou assertions de erro. Não produzir logs. Não incluir destination,
telefone, email, metadata, provider account, route, credentials ou seed.

## Reasons e falhas

Usar reasons tipados e sanitizados consistentes, cobrindo ao menos:

- `template_definition_invalid`;
- `placeholder_malformed`;
- `placeholder_empty`;
- `placeholder_unknown`;
- `variable_missing`;
- `variable_extra`;
- `variable_type_invalid`;
- `variable_value_invalid`;
- `language_missing`;
- `language_unsupported`;
- `rendering_version_missing`;
- `rendering_version_unsupported`;
- `rendered_content_empty`;
- `rendered_content_too_long`;
- `unicode_invalid`;
- `control_character_forbidden`;
- `fingerprint_contract_invalid` quando aplicável.

Erros de domínio não revelam PII ou body. Bugs inesperados propagam.

## Testes obrigatórios

Cobrir happy path sem variables, cada variable, todas, header/body, DTO frozen,
PII fora de repr; parser válido, repetido, vazio, braces incompletas, nesting,
expressions, attributes, filters, calls e sintaxe desconhecida; missing, extra,
unknown, duplicate, type mismatch, valor inválido, braces em valor e single
pass; string/date/time, Unicode/NFC/emoji/newline/controles; language/version
válida, ausente, vazia, desconhecida e sem fallback; limites exatos/acima,
output vazio/excessivo; pureza, segurança e determinismo.

Regressões direcionadas:

- `app/tests/test_delivery_template_renderer.py`;
- `app/tests/test_delivery_template_variable_resolver.py`;
- `app/tests/test_delivery_preparation_snapshot_builder.py`;
- `app/tests/test_delivery_preparation_integration.py`;
- `app/tests/test_message_template_model_foundation.py`;
- `app/tests/test_template_rendering_provider_component_schema_foundation.py`;
- `app/tests/test_template_rendering_provider_component_schema_safety.py`.

Não criar teste PostgreSQL específico do renderer. Executar suite completa
normal e PostgreSQL obrigatório; totais não podem diminuir.

## Alembic e documentação

Alembic final deve permanecer `0017`, uma head, sem migration/model/drift novo.
`alembic check` pode apontar somente os quatro índices históricos permitidos.

Atualizar apenas os dez documentos da allowlist para registrar API, DTO,
parser, tipos, formatting, language/version, Unicode, limites, PII,
fingerprint, pureza, testes, ausência de integração e builder pendente. O
AI_HANDOFF deve recomendar Domain 13U.

## Auditoria, commit e encerramento

Antes do staging, revisar status, diff check/stat/name/full, paths sensíveis,
secrets e ausência de models/migrations/provider/dispatcher/.sprint-cycle.
Fazer staging individual. Commit recomendado:
`Add delivery template renderer`. Push somente com gates verdes.

Produzir completion report, report, checkpoint e next-prompt-context. Encerrar
com `main` igual a `origin/main`, working tree limpa e produção não autorizada.

Próxima sprint recomendada, sem executar ou gerar prompt:

```text
Domain 13U — ProviderTemplateComponentBuilder foundation
Modelo: GPT-5.6 Sol
Reasoning: High
```
