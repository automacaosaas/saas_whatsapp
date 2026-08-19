# Delivery template rendering and provider components design

## Domain 13Z — rendering protegido pelos guards

O rendering e a expansão de variáveis/PII somente começam depois de
`DeliveryGuard`, `DestinationGuard` e `ProviderCapabilityGuard` retornarem
`passed`. Os component types enviados ao guard de provider são derivados das
definições estruturais, sem resolver valores. Definição ausente, malformada ou
não suportada falha fechado antes do renderer e do component builder.

## Domain 13W — guards fechados antes da implementação

O pipeline futuro passa a ter a ordem explícita `Eligibility -> DeliveryGuard
-> DestinationGuard -> ProviderCapabilityGuard -> rendering -> snapshot ->
outbox`. Um resultado diferente de `passed` encerra a preparação antes de
resolver variáveis e materializar PII.

No dispatch, os guards são executados novamente após compliance revalidation e
antes do adapter. Readiness atual, kill switch, feature flags, template,
destination e rate state usam freshness de send-time; o dispatcher nunca
reutiliza o `passed` da preparação.

## 1. Status

Design canonico aprovado na Domain 13Q. Nenhum componente descrito aqui esta
implementado. O fluxo executavel continua terminando na criacao da outbox, com
variables nao vazias rejeitadas pelo `DeliveryPreparationSnapshotBuilder`.

Producao, provider, dispatcher e envio real continuam nao autorizados.

## 2. Objetivo

Definir contratos implementaveis e fail-closed para resolver variables,
renderizar templates e produzir components provider-agnostic antes de qualquer
codigo funcional. Este documento deve ser lido junto aos contratos de
preparation, eligibility, guard, snapshot e claim.

## 3. Escopo

Este design fecha:

- fontes canonicas e allowlist de variables;
- tipos, canonicalizacao, valores ausentes e PII;
- sintaxe e engine de rendering;
- timezone, locale e language;
- recipient role e destination normalization version;
- identidade interna e provider-facing da template;
- components ordenados e provider-agnostic;
- fingerprints da definicao e do resultado;
- fronteiras entre preparation, snapshot, guards, dispatcher e provider;
- gaps de schema e sequencia futura.

## 4. Nao escopo

Nao fazem parte desta sprint:

- implementacao de resolver, renderer ou component builder;
- parser, Jinja, Mustache ou outra dependencia;
- payload Meta, HTTP, credentials ou provider SDK;
- DestinationGuard ou ProviderCapabilityGuard;
- dispatcher, worker, scheduler, heartbeat ou retry novo;
- model, migration, endpoint ou teste novo;
- alteracao do fluxo legado de lembretes;
- autorizacao de production.

## 5. Fatos do schema atual

O schema atual ja possui:

- `MessageTemplate.provider_template_id` e `provider_template_name`;
- `MessageTemplate.language`, `version`, `content_fingerprint`;
- JSON `MessageTemplate.variable_schema` e `components`;
- `NotificationRecipient.role` e `destination`;
- contexto de preparation com role, provider template ID/name e fingerprint;
- `OutboundMessage.template_name`, `template_language` e
  `template_components`;
- snapshot de internal template ID, version e content fingerprint.

O schema atual nao possui:

- rendering version na template e na outbox;
- destination normalization version no recipient e na outbox;
- recipient role na outbox;
- provider template ID na outbox;
- fingerprint dos components resolvidos na outbox.

## 6. Terminologia

- **template definition**: `MessageTemplate.components` mais
  `variable_schema` e identidades aprovadas.
- **resolved variables**: valores tipados, minimizados e imutaveis obtidos de
  fontes canonicas.
- **rendered template**: resultado logico do renderer antes de qualquer
  adapter de provider.
- **provider components**: estrutura ordenada, provider-agnostic e pronta para
  snapshot.
- **provider payload**: estrutura HTTP especifica; pertence ao dispatcher.
- **content fingerprint**: hash da definicao, sem valores de runtime.
- **rendered components fingerprint**: hash do snapshot resolvido, podendo
  correlacionar PII e por isso nunca logado.

## 7. Componentes futuros canonicos

### `DeliveryTemplateVariableResolver`

Resolve somente variables permitidas. Recebe a mesma `Session` do preparation,
faz leituras tenant-scoped, nao bloqueia linhas e nao renderiza.

### `DeliveryTemplateRenderer`

Componente puro que valida a definicao, aplica placeholders restritos,
formata tipos e devolve resultado imutavel.

### `ProviderTemplateComponentBuilder`

Componente puro que converte o rendering aprovado em components ordenados e
provider-agnostic. Nao monta payload HTTP.

## 8. Pipeline futuro

```text
DeliveryPreparationContextResolver
-> DeliveryTemplateVariableResolver
-> DeliveryEligibilityService
-> DeliveryGuard
-> DeliveryTemplateRenderer
-> ProviderTemplateComponentBuilder
-> DeliveryPreparationSnapshotBuilder
-> OutboundMessage
```

Eligibility e guard continuam antes de materializar PII na outbox. O builder
continua sendo a unica fronteira que produz `PreparedOutboundSnapshot`.

## 9. Separacao do ContextResolver

O ContextResolver permanece responsavel por identidades operacionais:
workspace, job, recipient, destination, role, template, route e clock.

O VariableResolver e separado porque o contexto atual nao carrega nome do
recipient, nome do workspace nem data local do evento. Misturar essas leituras
ampliaria o contexto operacional e sua superficie de PII sem necessidade.

## 10. API conceitual do VariableResolver

```text
resolve(
    context,
    variable_schema,
    evaluated_at,
) -> ResolvedTemplateVariables
```

Contrato:

- `Session` injetada no construtor e igual a do preparation;
- somente projections dos campos exigidos pelo schema;
- queries por `workspace_id` e IDs ja validados no contexto;
- `Session.no_autoflush`, sem lock, add, delete, flush ou commit;
- nenhum clock interno; `evaluated_at` deve ser exatamente o do contexto;
- nenhum provider, rede, filesystem ou environment global;
- retorno imutavel e com valores fora de `repr`;
- infraestrutura e bugs propagam; falhas de dominio usam reason code tipado.

## 11. Fontes canonicas do VariableResolver

As fontes permitidas sao projections explicitas de:

- `Contact.name`, somente para `recipient_name`;
- `Event.starts_at` e `Event.timezone`, somente para data/hora;
- `Workspace.name`, somente para `workspace_name`;
- IDs do contexto apenas para validar tenant e relacionamentos, nunca para
  rendering.

`ReminderRule`, `ReminderJob`, `NotificationRecipient` e `evaluated_at` podem
participar da validacao, mas nao fornecem texto renderizavel na versao 1.
Metadata, description, title e campos livres nao sao fontes autorizadas.

## 12. Shape canonico de `variable_schema`

O JSON existente sera validado de forma mais estrita, sem nova coluna:

```json
{
  "header": [
    {"name": "workspace_name", "type": "string", "required": true, "position": 1}
  ],
  "body": [
    {"name": "recipient_name", "type": "string", "required": true, "position": 1},
    {"name": "event_date", "type": "date", "required": true, "position": 2},
    {"name": "event_time", "type": "time", "required": true, "position": 3}
  ],
  "buttons": []
}
```

Regras da versao 1:

- somente chaves `header`, `body` e `buttons`;
- cada valor e lista; nenhuma chave livre;
- items possuem apenas `name`, `type`, `required` e `position`;
- nomes seguem `^[a-z][a-z0-9_]{0,63}$`;
- positions sao inteiros positivos, unicos e contiguos por component;
- nomes sao unicos no schema inteiro;
- variables referenciadas no rendering devem estar declaradas;
- todos os placeholders v1 sao required; optional rendering fica futuro;
- schema nulo, shape legado ambiguo ou chave extra falha fechado.

O `TemplateGuard` atual valida apenas nomes/required. A validacao tipada e de
position pertence ao futuro VariableResolver/Renderer, sem alterar o guard
nesta sprint.

## 13. Variable registry v1

| Variable | Tipo | Fonte canonica | Obrigatoria | Sensibilidade | Persistencia |
| --- | --- | --- | --- | --- | --- |
| `recipient_name` | string | `Contact.name` do contact vinculado | se declarada | PII pessoal | somente component resolvido |
| `event_date` | date | `Event.starts_at` em `Event.timezone` | se declarada | dado contextual | somente component resolvido |
| `event_time` | time | `Event.starts_at` em `Event.timezone` | se declarada | dado contextual | somente component resolvido |
| `workspace_name` | string | `Workspace.name` tenant-scoped | se declarada | organizacional | somente component resolvido |

O registry e uma allowlist de codigo versionada. Nenhum `getattr` por nome,
path livre, introspeccao de model ou metadata e permitido.

## 14. Classificacao de variables

### Permitidas

- `event_date`;
- `event_time`;
- `workspace_name`.

### Permitida com minimizacao

- `recipient_name`: trim externo, NFC, limite de tamanho e sem outros dados do
  Contact.

### Proibidas na v1

- event title, description e type;
- recipient role como texto exibido;
- destination, telefone e email;
- IDs internos, workspace ID, job ID e idempotency seed;
- owner, lock token, lease e attempt metadata;
- provider account, route e credentials;
- source IDs, conditions, failure reasons e cancelled reasons;
- qualquer metadata JSON ou nota livre.

### Futuras

- referencia publica de agendamento, pois nao existe campo canonico atual;
- instrucoes operacionais curtas, apos model tipado;
- endereco resumido, apos contrato de necessidade e minimizacao;
- event title saneado, apos campo dedicado nao livre.

## 15. Dados explicitamente proibidos

Nunca podem entrar no registry v1:

- diagnostico, condicao clinica, medicacao, prontuario ou observacao clinica;
- documento pessoal, endereco completo ou data de nascimento;
- `Event.description`, texto livre e metadata;
- notes internas, reason livre e payload de webhook;
- access token, secret, password, bearer, private key ou credential;
- owner, lease token, route secreta ou provider account;
- objeto arbitrario convertido com `str(value)`.

## 16. Tipos suportados

O motor reconhecera somente:

- `string`: `str`, NFC, trim externo, tamanho e controles validados;
- `date`: data civil produzida a partir de fonte tipada;
- `time`: hora civil produzida em timezone explicita;
- `datetime`: timezone-aware, permitido pelo motor mas sem variable v1;
- `integer`: inteiro real, excluindo boolean, ASCII sem separador;
- `boolean`: somente com mapping explicito por language;
- `enum`: valor e labels definidos em allowlist versionada.

`decimal` fica futuro porque nenhuma variable aprovada precisa dele. Float,
bytes, dict, list, model ORM e objetos desconhecidos falham fechado.

## 17. Valores ausentes, nulos e vazios

Politica unica da versao 1: todo placeholder usado e obrigatorio.

| Variable | Ausente | Nula | String vazia | Resultado |
| --- | --- | --- | --- | --- |
| qualquer placeholder declarado | rejeitar | rejeitar | rejeitar | `variable_missing` ou `variable_value_invalid` |
| variable extra | rejeitar | rejeitar | rejeitar | `variable_not_allowed` |

Nao existe substituicao por string vazia, `None`, `null`, `N/A`, default ou
remocao silenciosa. Optional components exigirao design futuro versionado.

## 18. Sintaxe de placeholders

Sintaxe canonica:

```text
{{recipient_name}}
{{event_date}}
{{event_time}}
{{workspace_name}}
```

Regras:

- token exato `{{` + key allowlisted + `}}`;
- espacos dentro do token sao proibidos;
- atributos, indices, pipes, filtros e calls sao proibidos;
- placeholder desconhecido, duplicado em position conflitante ou malformado
  falha fechado;
- braces soltos ou escape de braces nao existem na v1;
- valor inserido nao e reparsed, portanto `{{` dentro do valor e texto;
- ordem e a ordem de components e positions, nunca a ordem de dict.

## 19. Engine de rendering

Decisao: renderer proprio restrito, sem dependencia externa.

Razoes:

- grammar pequena e auditavel;
- nenhuma expressao, loop, condition, import, filtro ou acesso a atributos;
- determinismo sem configuracao global;
- evita habilitar capacidades desnecessarias de engines completas.

Jinja, Mustache, `str.format`, `format_map`, `eval` e substituicao regex livre
nao fazem parte do contrato.

## 20. Escaping e Unicode

- input string e normalizado para Unicode NFC;
- caracteres de controle sao rejeitados, exceto LF em texto aprovado;
- CR, NUL e controles bidi invisiveis sao rejeitados;
- aspas e Unicode comum sao preservados;
- markdown nao e interpretado nem escapado na v1;
- values nao sao escapados como JSON ou HTTP pelo renderer;
- serializacao JSON e responsabilidade do adapter provider-specific;
- values inseridos nao voltam ao parser de placeholders.

## 21. Limites v1

Limites provider-agnostic iniciais:

- key: ate 64 caracteres ASCII conforme regex;
- string resolvida: ate 256 code points;
- parameter text renderizado: ate 1024 code points;
- maximo de 32 variables;
- maximo de 16 components;
- maximo de 32 parameters por snapshot;
- soma de texto resolvido: ate 4096 code points;
- no maximo 20 linhas em um parameter de texto.

ProviderCapabilityGuard podera impor limites menores. Nenhum truncamento
silencioso e permitido.

## 22. Datas, horario e timezone

- `Event.starts_at` e a origem temporal;
- `Event.timezone` IANA e obrigatoria para variables de data/hora;
- datetime naive ou timezone ausente/invalida falha fechado;
- conversao usa a timezone do evento, nunca a do processo;
- horario de verao segue a base IANA instalada e o instante aware;
- `evaluated_at` valida consistencia, mas nao e variable renderizavel;
- eventos passados nao sao corrigidos pelo renderer; eligibility/guard decide;
- nenhuma chamada a `now()` ocorre no resolver ou renderer.

## 23. Language e locale

Fonte autoritativa: `MessageTemplate.language` da template exata.

Contrato inicial:

- `pt_BR` e o primeiro profile explicitamente suportado;
- profile de locale correspondente: `pt-BR`;
- date: `dd/MM/yyyy`;
- time: `HH:mm`;
- datetime: `dd/MM/yyyy HH:mm`;
- provider language preserva exatamente `pt_BR`;
- language ausente, desconhecida ou divergente falha fechado;
- nao existe fallback para workspace, recipient, processo ou `en_US`.

Novas languages exigem profile versionado e testes antes de uso.

## 24. Recipient role

Fonte: `NotificationRecipient.role`, ja existente e validada pelo
ContextResolver. Valores atuais permitidos:

```text
primary, self, patient, client, reception, caregiver, family,
responsible, staff, admin, observer
```

Decisoes:

- `all` continua proibido em contexto concreto;
- role nunca e inferida por nome, telefone ou relacionamento aparente;
- role nao e variable de texto v1;
- role participa da policy e da allowlist aplicavel;
- role deve ser copiada para a outbox e comparada em `AlreadyPrepared`;
- o gap e bloqueador para integration safety do rendering, nao para o renderer
  puro.

## 25. Destination normalization version

Formato canonico proposto:

```text
whatsapp-e164-v1
```

Decisoes:

- source of truth no `NotificationRecipient` junto da destination;
- copiada para `DeliveryPreparationContext`, snapshot e outbox;
- nao pertence ao Contact nem e inferida no dispatcher;
- destination e version devem ser tratadas como bundle imutavel na outbox;
- registros legados nulos continuam validos no banco, mas falham fechado
  quando o novo fluxo for ativado;
- bloqueia snapshot integrado, dispatcher e producao;
- exige migration para recipient e outbox;
- nenhuma normalizacao sera implementada na migration de schema.

## 26. Provider template identity

| Campo | Origem | Snapshot | Obrigatoriedade |
| --- | --- | --- | --- |
| internal template ID | `MessageTemplate.id` | outbox atual | sempre |
| provider | job/template | outbox atual | sempre |
| provider account | job/template | outbox atual | sempre, secreto operacional |
| route | job | outbox atual | sempre, sensivel |
| provider template name | template | `template_name` atual | obrigatorio para Meta v1 |
| provider template ID | template | coluna ausente | copiar quando presente; capability decide se required |
| language | template | outbox atual | sempre |
| internal version | template | outbox atual | sempre |

Template key interna nunca substitui name/ID do provider. Provider template ID
deve ganhar coluna propria na outbox e entrar em `AlreadyPrepared`.

## 27. Definicao provider-agnostic de components

Definition em `MessageTemplate.components`:

```json
[
  {
    "type": "body",
    "parameters": [
      {"position": 1, "value_template": "{{recipient_name}}"},
      {"position": 2, "value_template": "{{event_date}}"}
    ]
  }
]
```

Resultado resolvido:

```json
[
  {
    "type": "body",
    "parameters": [
      {"position": 1, "value_type": "text", "value": "..."},
      {"position": 2, "value_type": "text", "value": "..."}
    ]
  }
]
```

Somente campos definidos pelo contrato sao permitidos. Credentials, URL de
API, headers HTTP, bearer, provider account e retry metadata sao proibidos.

## 28. Ordem e imutabilidade dos components

Ordem canonica:

1. `header`;
2. `body`;
3. `button`, ordenado por index;
4. parameters por `position` crescente.

Dict order e sets nunca definem semantica. Duplicata, lacuna de position ou
component repetido fora do schema falha fechado. DTOs usam tuples/mappings
congelados; persistencia usa JSON canonico equivalente.

## 29. Buttons e URLs

Buttons nao sao suportados na primeira implementacao. O schema pode reservar
lista vazia, mas qualquer button nao vazio falha fechado ate contrato proprio.

Futuro contrato devera permitir somente `https`, hosts allowlisted, tamanho e
parameters tipados. URL de metadata, input livre, redirect nao validado,
`javascript`, `data` e credentials em query sao proibidos.

## 30. Template content fingerprint

Responsavel futuro: servico de catalogo no momento de criar/versionar uma
template antes de ativa-la.

Algoritmo: SHA-256 de UTF-8 sobre JSON canonico, armazenado como 64 hex
lowercase. Canonicalizacao:

- Unicode NFC;
- object keys em ordem lexicografica;
- arrays na ordem semantica canonica;
- sem whitespace irrelevante;
- numeros em representacao JSON canonica;
- nenhuma metadata livre.

Inclui:

- rendering version;
- channel, provider e language;
- provider template ID/name quando presentes;
- category e purpose;
- `variable_schema` estrito;
- definition components, positions e literal text;
- regras de escaping e limits identificadas pela rendering version.

Exclui:

- workspace ID, DB ID e timestamps;
- status, freshness e account/route;
- variables resolvidas, destination e PII;
- credentials e payload HTTP.

O fingerprint nao e recalculado durante preparation. Divergencia falha
fechado e exige nova template version, nunca update silencioso da outbox.

## 31. Rendered components fingerprint

Um segundo fingerprint deve ser calculado pelo futuro component builder:

- SHA-256 do JSON canonico dos provider components resolvidos;
- inclui ordem, positions, value types e valores resolvidos;
- inclui rendering version e template content fingerprint no envelope do hash;
- nao substitui os components persistidos;
- deve ser copiado para a outbox e comparado em `AlreadyPrepared`;
- e sensivel a correlacao, fica fora de `repr`, errors e logs.

## 32. Rendering version

Valor inicial proposto:

```text
restricted-components-v1
```

A version identifica grammar, registry, canonicalizacao, escaping, profiles de
language e limites. Deve existir em `MessageTemplate` e ser copiada para a
outbox. Alterar qualquer regra exige nova rendering version e nova template
version/fingerprint.

## 33. Decisao de snapshot

Escolha: **identity + components resolvidos**, sem duplicar texto final ou mapa
de variables.

A outbox persiste:

- identidades interna e provider-facing;
- language, template version e rendering version;
- content fingerprint e rendered components fingerprint;
- recipient role e normalization version;
- provider components ordenados com valores ja resolvidos;
- destination e route atuais.

`body` permanece nulo para template provider. `raw_payload` permanece nulo.
Variables resolvidas nao sao persistidas separadamente, evitando duplicacao de
PII. Components sao o snapshot operacional necessario para retry.

## 34. Timing do rendering

Rendering ocorre durante preparation, depois de eligibility e guard positivos
e antes do SnapshotBuilder/outbox.

O dispatcher somente adapta components congelados ao payload provider. Ele nao
busca variables, nao escolhe template, nao re-renderiza e nao corrige snapshot.

## 35. Mutabilidade das fontes

Depois do commit da outbox:

- mudancas em Contact, Event, Rule, Recipient, Workspace ou Template nao
  alteram o snapshot;
- retry reutiliza exatamente os mesmos components;
- re-render automatico e proibido;
- mudanca que exija novo conteudo cancela/finaliza a outbox conforme fluxo
  futuro e cria novo job/outbox com nova idempotency;
- send-time revalidation pode bloquear envio, mas nunca mutar components.

## 36. Matriz de PII e minimizacao

| Dado | Resolution | Snapshot | Components | Logs |
| --- | --- | --- | --- | --- |
| recipient name | transitivo e minimizado | nao separado | sim, se declarado | nunca |
| destination | contexto | campo operacional | nao | mascarada |
| event date/time | tipado | nao separado | sim, se declarado | nunca valor |
| workspace name | tipado | nao separado | sim, se declarado | nunca valor |
| provider account/route | contexto | campo operacional | nao | nunca valor |
| template content | definition | fingerprint/identity | somente parametros | nunca |
| variables map | transitivo | nao | valores necessarios | nunca |
| clinical/free text | proibido | nao | nao | nao |
| IDs internos | validacao | bindings necessarios | nao | apenas IDs seguros quando previsto |
| credentials | nunca | nunca | nunca | nunca |

Retention de components com PII permanece gap de producao e deve ser definida
antes do dispatcher. DTOs sensiveis usam `repr=False`; reason codes nunca
incluem valores.

## 37. Errors e reason codes

Reason codes futuros:

```text
variable_not_allowed
variable_missing
variable_type_invalid
variable_value_invalid
placeholder_unknown
placeholder_malformed
template_definition_invalid
rendering_failed
rendered_content_empty
rendered_content_too_long
language_mismatch
provider_template_identity_missing
provider_component_invalid
normalization_version_missing
recipient_role_missing
fingerprint_mismatch
rendering_version_missing
rendered_components_fingerprint_mismatch
```

Erros de dominio sao tipados e sem valores. SQLAlchemyError, bugs e falhas de
infraestrutura propagam e causam rollback; nao sao convertidos em reason code
enganoso.

## 38. Determinismo

Garantias obrigatorias:

- mesmos inputs imutaveis produzem mesmos resolved values, rendering,
  components e fingerprints;
- nenhuma ordem de dict, locale global ou timezone global;
- nenhum clock, UUID, random, environment, filesystem, provider ou rede;
- canonical JSON unico;
- valores desconhecidos ou ambiguidade falham fechado;
- duas execucoes em SQLite/PostgreSQL produzem DTOs equivalentes.

## 39. Fronteira com SnapshotBuilder

Inputs futuros adicionais:

```text
resolved provider components
rendering version
rendered components fingerprint
provider template ID
recipient role
destination normalization version
```

O SnapshotBuilder continua puro, sem Session, clock, provider ou HTTP. Ele
valida igualdade com contexto/eligibility/guard e apenas congela o resultado.

## 40. Fronteira com dispatcher

O dispatcher futuro pode:

- carregar credentials fora do snapshot;
- executar send-time revalidation;
- escolher adapter pelo provider ja congelado;
- mapear components para payload HTTP;
- chamar provider e registrar resposta.

Nao pode escolher template, resolver variables, inferir language, alterar
destination, re-renderizar ou atualizar components. Excecao de re-rendering
nao existe na v1.

## 41. DestinationGuard e ProviderCapabilityGuard

### DestinationGuard

Executa em preparation e novamente em send-time. Valida channel, destination,
normalization version, country/region, environment/test numbers e masking.

### ProviderCapabilityGuard

Executa em ambos os momentos. Em preparation valida estrutura, identity,
language e component types. Em send-time valida readiness atual, kill switch,
account/route e capabilities sem alterar snapshot.

Nenhum deles renderiza ou chama provider durante preparation.

## 42. Send-time revalidation

Antes do envio devem ser revalidados:

- opt-out e consentimento atuais;
- environment e kill switch;
- destination + normalization version;
- provider/account/route readiness;
- provider template identity, language e capability;
- content e rendered components fingerprints;
- rate limit e status da outbox.

O snapshot de rendering nao e autorizacao eterna. Resultado negativo bloqueia
envio sem mutar ou reconstruir o snapshot.

## 43. Matriz de schema gaps

| Gap | Existe hoje? | Bloqueia renderer puro? | Bloqueia snapshot integrado? | Bloqueia dispatcher? | Bloqueia producao? | Acao |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| recipient role | recipient/context sim; outbox nao | nao | sim | sim para audit/revalidation | sim | adicionar outbox `recipient_role` |
| normalization version | nao | nao | sim | sim | sim | adicionar recipient e outbox |
| provider template ID | template/context sim; outbox nao | nao | sim para identity completa | conforme capability | sim para providers que exigem | adicionar outbox |
| rendering version | nao | sim | sim | sim | sim | adicionar template e outbox |
| components snapshot | sim, JSON | nao | nao | nao | nao | fechar contrato, sem nova coluna |
| rendered components fingerprint | nao | nao | sim | sim | sim | adicionar outbox |
| variable schema | sim, JSON | nao | nao | nao | sim se shape invalido | validar shape; sem coluna nova |
| template content fingerprint | sim, nullable | nao | sim se ausente | sim | sim | fail-closed; sem backfill inventado |
| event timezone | sim, nullable | sim para date/time | sim quando usada | nao | sim para templates temporais | fail-closed; corrigir dados |

## 44. Decisao de migration

**Opcao A: schema gap bloqueador.**

A proxima sprint deve ser:

```text
Domain 13R - Template rendering and provider component schema foundation
```

Escopo esperado da migration futura:

- `message_templates.rendering_version`;
- `notification_recipients.destination_normalization_version`;
- `outbound_messages.recipient_role`;
- `outbound_messages.destination_normalization_version`;
- `outbound_messages.provider_template_id`;
- `outbound_messages.rendering_version`;
- `outbound_messages.rendered_components_fingerprint`;
- constraints de bundle/not-blank/valores permitidos e DTO/model alignment;
- nullable para compatibilidade legada, sem backfill inferido;
- fluxo novo fail-closed ate bindings completos.

Nao ha necessidade de coluna separada para resolved variables, rendered body
ou provider payload.

## 45. Pseudocodigo

### VariableResolver

```text
resolve(context, variable_schema, evaluated_at):
    validate exact evaluated_at and tenant-scoped context
    validate strict schema and registry allowlist
    select only required canonical fields under no_autoflush
    for each variable ordered by component/position:
        locate explicit canonical source
        validate tenant, type, nullability and sensitivity
        canonicalize using the declared type and language profile
    reject missing, extra, forbidden or ambiguous values
    return immutable ResolvedTemplateVariables with values hidden from repr
```

### TemplateRenderer

```text
render(template_definition, resolved_variables, language):
    validate rendering version, language and content fingerprint
    parse only restricted placeholders
    reject unknown, malformed, optional or extra variables
    canonicalize and escape values deterministically
    render ordered logical parameters
    validate controls, sizes and non-empty output
    return immutable RenderedTemplate
```

### ProviderComponentBuilder

```text
build(rendered_template, provider_identity, language):
    validate provider-facing identity and exact language
    map header, body and future buttons in canonical order
    exclude credentials, HTTP, retry and route data
    validate types, positions, cardinality and sizes
    calculate rendered components fingerprint
    return immutable ProviderTemplateComponents
```

## 46. Testes futuros

### VariableResolver

- allowlist e forbidden fields;
- tenant/environment isolation;
- missing/null/empty/extra variables;
- types, NFC, date/timezone e language;
- PII/repr/errors;
- read-only, no-autoflush e zero provider.

### TemplateRenderer

- placeholders validos, desconhecidos e malformados;
- braces, Unicode, controls, escaping e limits;
- type mismatch e no implicit `str`;
- fingerprint mismatch;
- determinismo e zero code execution/filesystem/network.

### ProviderComponentBuilder

- header/body ordering e positions;
- buttons fail-closed na v1;
- provider identity e language;
- canonical JSON e rendered fingerprint;
- PII hidden, no credentials e no HTTP.

### Integracao

- pipeline completo ate Prepared;
- blocked/indeterminate/rollback/AlreadyPrepared;
- divergencia em cada novo binding;
- SQLite e PostgreSQL;
- no provider, no commit interno e no external effects.

## 47. Sequencia obrigatoria das proximas sprints

```text
Domain 13R - Template rendering and provider component schema foundation
Domain 13S - DeliveryTemplateVariableResolver foundation
Domain 13T - DeliveryTemplateRenderer foundation
Domain 13U - ProviderTemplateComponentBuilder foundation
Domain 13V - Rendering integration safety
```

DestinationGuard e ProviderCapabilityGuard devem vir antes do dispatcher.
Dispatcher e producao nao podem ser antecipados.

## 48. Criterios de aceite da futura integracao

- schema bindings completos e legacy fail-closed;
- registry explicito sem metadata/reflection;
- resolver tenant-scoped e read-only;
- renderer puro, restrito e deterministico;
- components ordenados, imutaveis e provider-agnostic;
- dois fingerprints validados;
- role, normalization version e provider identity no snapshot;
- PII minima e fora de repr/errors/logs;
- outbox sem raw payload e sem variables duplicadas;
- dispatcher sem rendering;
- send-time revalidation sem mutacao;
- testes SQLite/PostgreSQL e no external effects;
- producao ainda bloqueada ate guards e dispatcher aprovados.

## 49. Checkpoint implementado na Domain 13R

A fundacao persistente foi concluida pela migration
`0017_template_rendering_provider_component_schema_foundation`, sem backfill,
default Python ou `server_default`:

- `message_templates.rendering_version` reconhece somente
  `restricted-components-v1` quando preenchido;
- `notification_recipients.destination_normalization_version` reconhece
  somente `whatsapp-e164-v1` para WhatsApp e exige destination quando presente;
- `outbound_messages` recebeu recipient role concreto, normalization version,
  provider template ID, rendering version e rendered components fingerprint;
- recipient role rejeita `all` e aceita somente os papeis concretos definidos;
- rendering version e fingerprint formam bundle atomico all-null ou all-present;
- fingerprint tem tamanho estrutural de 64 caracteres; verificacao semantica
  SHA-256 exata permanece responsabilidade futura do renderer/builder;
- linhas legadas com todos os bindings novos nulos continuam validas.

Nenhum resolver, renderer, component builder, guard, dispatcher, provider ou
envio real foi integrado. A proxima etapa permanece Domain 13S.

## 50. Checkpoint implementado na Domain 13S

`DeliveryTemplateVariableResolver` agora existe como foundation stateful e
read-only, ainda sem integracao com preparation, snapshot, outbox ou envio.
O registry v1 e explicito e limitado a `workspace_name`, `recipient_name`,
`event_date` e `event_time`; nenhum lookup dinamico ou fallback e permitido.

O resolver valida schema estrito, tenant, `evaluated_at`, timezone IANA e
tipos antes de devolver valores imutaveis. Datas e horarios permanecem tipados
para o futuro renderer. Schema vazio resolve sem query. PII fica fora de
`repr`, erros e logs. A proxima etapa e Domain 13T.

## 51. Checkpoint implementado na Domain 13T

`DeliveryTemplateRenderer` agora existe como componente puro, deterministico e
provider-agnostic, ainda sem integracao automatica. Sua API recebe
`DeliveryTemplateDefinition`, `ResolvedTemplateVariables`, language e rendering
version explicitas e devolve `RenderedTemplate` imutavel.

O parser proprio aceita somente `{{variable_name}}`, em passagem unica, sem
engine generica, expressions, loops, conditionals, attributes, filters ou
expansao recursiva. O profile v1 e exatamente `pt_BR`, com date `dd/MM/yyyy`,
time `HH:mm` e version `restricted-components-v1`.

Os DTOs preservam components e parameters logicos em ordem canonica. Conteudo
fica fora de `repr`, errors e logs. O renderer valida somente o formato do
template content fingerprint; o rendered components fingerprint continua
responsabilidade exclusiva do futuro ProviderTemplateComponentBuilder.

## 52. Checkpoint implementado na Domain 13U

`ProviderTemplateComponentBuilder` agora transforma `RenderedTemplate` e
`ProviderTemplateIdentity` em `ProviderTemplateComponents` frozen, sem provider,
HTTP, banco ou efeitos externos. A identity exige provider estrutural conhecido,
nome e ID provider-facing, `pt_BR`, template version positiva, content fingerprint
SHA-256 lowercase e `restricted-components-v1`.

A v1 aceita header textual opcional e body obrigatorio; buttons e parameter types
diferentes de `text` falham fechado. Ordem e positions devem chegar canonicas e o
texto NFC ja renderizado e preservado sem segunda passagem. O
`rendered_components_fingerprint` usa SHA-256 UTF-8 sobre JSON canonico compacto,
incluindo identity provider-facing, versoes, content fingerprint e components,
mas excluindo IDs internos, destination, account, route, credentials e retry.

O builder permanece desacoplado de SnapshotBuilder, preparation, outbox,
AlreadyPrepared, dispatcher e envio. Essa composicao pertence a Domain 13V.

## Domain 13V — integração concluída

`DeliveryTemplateRenderingPipeline` agora compõe explicitamente o resolver de
variáveis, o renderer e o component builder depois de eligibility/guard positivos.
O resolver compartilha a `Session` da preparação; renderer, builder e snapshot
builder continuam puros. O resultado provider-agnostic é copiado sem recálculo
para `template_components` e `rendered_components_fingerprint` da outbox.

Não há adapter de provider, HTTP, dispatcher ou envio. Produção permanece não
autorizada.
