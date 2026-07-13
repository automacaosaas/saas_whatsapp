# Template approval and Template Guard design

## Objetivo

Este documento e a fonte de verdade para o futuro catalogo interno de templates e para o `TemplateGuard` do `saas_whatsapp`.

Um `template_key` em `ReminderRule`, `ReminderJob` ou outra entidade e somente uma referencia logica. Ele nao prova existencia, aprovacao, atividade, idioma, versao, workspace, ambiente, conta externa ou permissao de envio. Um template so sera potencialmente utilizavel quando existir um registro interno explicito e auditavel e todos os criterios do guard forem satisfeitos.

O catalogo interno reduz acoplamento, latencia e rate limits de consultar o provider em toda tentativa. Ele preserva o ultimo estado conhecido para auditoria. O `TemplateGuard` deve existir antes de ligar o dominio novo de jobs a outbox.

## Nao objetivos

Esta sprint nao cria model, tabela, migration, service, guard, renderer, endpoint, cache, sincronizacao, template real ou chamada para Meta. Tambem nao altera `ReminderRule`, `ReminderJob`, `OutboundMessage`, scheduler, webhook, parser, provider, `.env`, outbox ou Delivery Eligibility.

Nenhum template foi cadastrado, consultado ou aprovado. WhatsApp real continua desligado.

## Terminologia

| Termo | Definicao |
| --- | --- |
| Template | Estrutura de mensagem registrada para canal e provider. |
| `template_key` | Identificador logico interno; nunca autorizacao de envio. |
| Provider template name / ID | Identidades externas, separadas da chave interna. |
| Versao | Revisao auditavel de conteudo, variaveis, idioma ou identidade externa. |
| Categoria | Classificacao do provider, como `utility`, `marketing` ou `authentication`. |
| Finalidade (`purpose`) | Uso interno, como `appointment_reminder` ou `reschedule`. |
| Status interno | Ativacao controlada pelo SaaS. |
| Status do provider | Ultimo estado externo conhecido para uma conta e ambiente. |
| Catalogo | Registros internos auditaveis de templates conhecidos. |
| Guard | Componente read-only que devolve decisao estruturada. |
| Renderer | Componente futuro que aplica variaveis, sem decidir entrega. |

O termo "template aprovado" exige provider, conta, ambiente, idioma e versao especificos.

## Fronteiras do dominio

### `MessageTemplate`

Entidade futura escolhida para o catalogo, com tabela sugerida `message_templates`. O nome e neutro para WhatsApp, SMS, e-mail, voz e in-app; provider e atributo, nao identidade do dominio.

### `MessageTemplateService`

Futuro service para criar e consultar registros internos, atualizar status conhecidos, registrar sincronizacoes e preservar auditoria. Nao envia, nao cria outbox e nao chama provider em operacoes normais.

### `TemplateGuard`

Futuro componente read-only que avalia se uma versao pode participar de uma tentativa de entrega. Nao renderiza, nao envia, nao cria outbox, nao sincroniza provider e nao decide consentimento, opt-out ou politica de canal.

### `TemplateRenderer`

Futuro componente que valida schema e aplica variaveis. Nao decide elegibilidade e nao chama provider.

### `DeliveryEligibility`

Futura composicao de consentimento, opt-out, template, canal, recipient, ambiente e demais politicas. Uma decisao favoravel de template nao e uma autorizacao de entrega.

## Proposta de `MessageTemplate`

Campos conceituais completos:

```text
id
workspace_id
channel
provider
template_key
provider_template_id
provider_template_name
language
category
purpose
version
internal_status
provider_status
content_fingerprint
variable_schema
components
environment
provider_account_reference
approved_at
rejected_at
paused_at
disabled_at
last_synced_at
valid_from
valid_until
metadata
created_at
updated_at
```

Para a fundacao 8B, o minimo recomendado e `workspace_id`, `channel`, `provider`, `template_key`, `language`, `purpose`, `version`, `internal_status`, `provider_status`, `environment`, `provider_account_reference`, `last_synced_at`, `valid_from`, `valid_until`, `metadata`, `created_at` e `updated_at`.

`provider_template_id`, `provider_template_name`, `category`, `content_fingerprint`, `variable_schema`, `components` e timestamps externos entram apenas se a semantica e as validacoes forem claras. O objetivo e um MVP seguro, nao um model excessivo.

## Workspace, canal e provider

A recomendacao inicial e `workspace_id` obrigatorio. Isolamento explicito simplifica auditoria e reduz risco de vazamento entre clientes. Templates globais ficam adiados; se forem introduzidos, exigirao precedencia, override auditavel, RBAC, impacto sobre jobs existentes e politica de isolamento.

`channel` e `provider` sao independentes. Exemplo: `channel="whatsapp"` e `provider="meta"`. Canais futuros podem ser `whatsapp`, `sms`, `email`, `voice` e `in_app`; providers podem ser `meta`, `twilio`, `sendgrid`, `internal` e outros. Nenhum enum deve ser ampliado sem necessidade de model.

A unicidade futura deve ser equivalente a:

```text
workspace_id + channel + provider + template_key + language + version
```

`provider_template_id` e `provider_template_name` sao diferentes: o provider pode oferecer um, ambos ou mudar a identidade por conta/ambiente. Nenhum sera chave primaria interna.

## Idioma, categoria, finalidade e versao

Idioma e obrigatorio. O catalogo deve normalizar internamente e mapear os codigos de cada provider. Nao havera fallback silencioso para mensagens sensiveis: sem uma versao explicitamente valida para o idioma requerido, o guard falha de forma segura.

`category` e `purpose` sao campos distintos:

```text
category: utility | marketing | authentication
purpose: appointment_reminder | appointment_confirmation | reschedule | follow_up | marketing_campaign | authentication
```

Categoria reflete classificacao externa; finalidade descreve o uso interno e o futuro alinhamento com consentimento e opt-out. Valores ausentes, desconhecidos ou incompativeis nao devem ser autorizados silenciosamente.

Mudancas de conteudo, variaveis, categoria, idioma ou identidade externa devem criar nova versao auditavel ou snapshot imutavel. `content_fingerprint`, `valid_from` e `valid_until` apoiam auditoria e evitam substituicao silenciosa. Jobs e retries antigos nao devem trocar versao automaticamente.

## Status, validade e freshness

Estados internos recomendados:

```text
draft | active | paused | disabled | archived
```

Estados externos, mantidos como conceitos adaptaveis:

```text
unknown | pending | approved | rejected | paused | disabled | deleted
```

`internal_status=active` e `provider_status=approved` sao necessarios, mas nao suficientes. O guard tambem valida contexto, idioma, finalidade, versao, conta, ambiente, validade e variaveis.

Estado ausente, desconhecido, pendente, rejeitado, pausado, desativado, removido ou stale nunca vira aprovacao por inferencia. A politica de freshness sera definida depois; esta sprint nao fixa um prazo arbitrario. Aprovacao em staging nao prova aprovacao em producao.

## Variaveis, componentes e conteudo

`variable_schema` devera declarar nomes ou posicoes, obrigatoriedade, tipo, tamanho, origem permitida e restricoes de dados sensiveis. Exemplo conceitual:

```json
{
  "body": [
    {"name": "recipient_name", "type": "string", "required": true},
    {"name": "event_time", "type": "date", "required": true}
  ]
}
```

Variavel ausente bloqueia a renderizacao futura. Variavel extra ou schema incompativel nao deve ser ignorado. Metadata arbitraria nao pode ser injetada. Dados clinicos e pessoais devem ser minimizados.

Componentes possiveis incluem `header`, `body`, `footer`, `buttons` e `media`; sua disponibilidade e seguranca dependem do provider. URLs, botoes e media exigirao politicas adicionais. `content_fingerprint` detecta mudancas, nao armazena segredo e nao prova aprovacao.

## Casos de uso que o guard deve tratar

O futuro catalogo/guard deve distinguir pelo menos:

1. lembrete com template ativo e aprovado no contexto correto;
2. template pendente, rejeitado, pausado, desativado ou removido;
3. `template_key` inexistente ou pertencente a outro workspace;
4. template global futuro e template especifico de clinica, segundo precedencia futura;
5. idioma, versao, finalidade ou categoria incompativeis;
6. status local stale, provider indisponivel ou template alterado externamente;
7. variavel obrigatoria ausente, extra ou incompativel;
8. mesmo `template_key` em provider, conta ou ambiente diferentes;
9. template aprovado em staging e ausente em producao;
10. revogacao depois da criacao do job, antes da outbox ou durante retry;
11. consentimento ausente ou opt-out vigente, por guards separados;
12. uso de marketing em contexto transacional, ou inverso.

## Interface conceitual do service

Operacoes futuras, sem implementacao agora:

```text
create_template()
get_template_by_id()
get_template_for_workspace()
get_template_by_key()
list_templates_for_workspace()
list_active_templates()
update_internal_status()
record_provider_sync()
record_provider_status()
create_new_version()
archive_template()
```

O service devera validar workspace, canal, provider, key, idioma, ambiente e auditoria. Atualizacao generica irrestrita deve ser evitada. Status desconhecido nunca se torna `approved` e historico de versoes nao deve ser apagado.

## Interface conceitual do `TemplateGuard`

Entrada:

```text
workspace_id
channel
provider
template_key
language
purpose
environment
provider_account_reference
variables
evaluated_at
```

Saida:

```text
decision: eligible | ineligible | indeterminate
reason_code
template_id
template_version
provider_status
internal_status
evaluated_at
details
```

`eligible` significa apenas que o template parece utilizavel nesse contexto. Nao significa consentimento, ausencia de opt-out, recipient valido, outbox criada, envio ou entrega.

Reason codes iniciais:

```text
template_not_found
template_wrong_workspace
template_wrong_channel
template_wrong_provider
template_wrong_environment
template_wrong_account
template_inactive
provider_status_unknown
provider_status_pending
provider_status_rejected
provider_status_paused
provider_status_disabled
provider_template_missing
language_not_supported
purpose_mismatch
category_mismatch
version_invalid
template_expired
template_not_yet_valid
variable_missing
variable_unexpected
variable_schema_mismatch
stale_provider_status
```

## Relacao com o dominio existente

### `ReminderRule`

`ReminderRule.template_key` permanece referencia logica. Rules nao consultam catalogo ou Meta, nem provam aprovacao, idioma, finalidade, conta ou permissao. Uma validacao preliminar futura nao substituira avaliacao perto da entrega.

### `ReminderJob`

`ReminderJob.template_key` e `requires_template_approval` continuam metadados. Job nao consulta Meta, nao renderiza e nao cria outbox. Antes da outbox, a versao deve ser reavaliada pelos guardrails. A necessidade de `template_id`, `template_version` ou snapshot no job fica em aberto.

### `OutboundMessage`

No futuro, outbox so sera criada depois de Template Guard e demais guardrails favoraveis. Deve registrar a versao usada de forma minimizada/auditavel. Retry nao troca template silenciosamente; uma outbox pendente pode precisar ser invalidada se a aprovacao mudar.

### Consentimento, opt-out e canal

Template aprovado nao substitui `ConsentLog`, nao ignora `OptOutLog` e reentrada nao aprova template. `TemplateGuard` nao interpreta consentimento ou opt-out; `OptOutGuard` nao interpreta aprovacao. `ChannelPolicy` validara horario, janela, finalidade, frequencia, ambiente, provider e sender identity.

Composicao futura:

```text
Consent decision
+ Opt-out decision
+ Template decision
+ Channel decision
+ Recipient validation
+ Environment validation
= Delivery Eligibility
```

## Sincronizacao futura com provider

`TemplateProviderSyncService` consultara provider, mapeara status, registrara sincronizacao, detectara ausencias/mudancas, lidara com paginacao, rate limit e retries, e preservara auditoria. Ele nao enviara mensagens.

Tokens permanecem somente em configuracao segura, nunca em banco, logs ou documentos. Mock e producao continuam separados. Sincronizacao deve ser idempotente, validar conta e sender identity e nunca converter erro em aprovacao.

O provider e fonte de verdade do status externo; o banco interno e fonte do ultimo estado conhecido; o status interno controla ativacao no SaaS. Nenhuma fonte isolada autoriza entrega.

## Auditoria, LGPD e concorrencia

O dominio futuro deve registrar criacao, ativacao/desativacao, sincronizacao, mudanca de status, versao, origem, conta externa, motivo de rejeicao minimizado e futuro correlation ID. Nao deve reter payload completo do provider sem necessidade.

Templates e variaveis devem evitar dados clinicos e pessoais desnecessarios. Logs nao devem expor telefone ou conteudo completo. Aprovacao de template nao equivale a conformidade juridica; retencao, revisao juridica e politica interna ficam pendentes.

Sincronizacoes duplicadas, callbacks duplicados, atualizacoes concorrentes, versoes ativas simultaneamente, mudanca durante retry e cache stale exigirao idempotencia e controle de concorrencia futuros. Nenhum mecanismo e criado nesta sprint.

## Plano incremental

| Sprint | Entrega | Limite |
| --- | --- | --- |
| Domain 8A | Este design | Apenas documentacao. |
| Domain 8B | `MessageTemplate` model foundation | Model, migration, constraints, indices e testes de model; sem provider/guard. |
| Domain 8C | `MessageTemplateService` foundation | Catalogo e status conhecidos; sem Meta e sem entrega. |
| Domain 8D | Template compatibility and safety tests | Isolamento do legado, jobs, outbox e provider. |
| Domain 8E | `TemplateGuard` foundation | Decisao read-only, sem outbox e sem integracao completa. |

Ficam adiados: taxonomia completa, components definitivos, formato final de variaveis, fallback de idioma, templates globais, cache, painel, webhooks de status, snapshots de jobs, freshness exata, retencao e politica de outbox quando a aprovacao muda.

## Estado desta sprint

Nao existem `MessageTemplate`, `MessageTemplateService`, `TemplateGuard`, `TemplateRenderer`, Channel Policy, Delivery Eligibility ou integracao segura entre jobs e outbox. Este documento nao declara templates cadastrados, aprovados, sincronizados ou prontos para producao.

## Atualizacao Domain 8B - MessageTemplate model foundation

`MessageTemplate` foi criado na tabela `message_templates` pela migration `0013_message_template_foundation`. A fundacao implementa campos de workspace, canal, provider, key, identidade externa opcional, idioma, categoria, finalidade, versao, estados, ambiente, referencia de conta, fingerprint, JSON, lifecycle, validade, metadata e timestamps tecnicos.

A identidade logica e unica por `workspace_id + channel + provider + template_key + language + version + environment + provider_account_reference`. A referencia de conta e obrigatoria e nao secreta para manter unicidade consistente em SQLite/PostgreSQL. O model aceita estados incompletos para auditoria e nao possui metodos de entrega, renderizacao ou sincronizacao.

Ainda nao existem `MessageTemplateService`, `TemplateGuard`, `TemplateRenderer` ou `TemplateProviderSyncService`. Proxima etapa recomendada: `Domain 8C - MessageTemplateService foundation`.

## Atualizacao Domain 8C - MessageTemplateService foundation

`MessageTemplateService` implementa o catalogo interno de `MessageTemplate`: criacao, busca por ID e workspace, identidade exata, filtros, versoes, status interno, estado externo conhecido e nova versao explicita. A camada valida a identidade tenant-scoped, datas e JSON e deixa o `commit` para o chamador.

`list_active_templates()` significa somente `internal_status="active"`; nao exige provider aprovado e nao indica que a entrega e permitida. `record_provider_status()` registra uma observacao ja obtida, atualiza `last_synced_at` e timestamps aplicaveis, mas nao consulta provider nem altera o status interno. Nao existe `TemplateGuard`, renderer, sincronizacao, selecao para entrega ou criacao de outbox. Proxima etapa recomendada: `Domain 8D - Template compatibility and safety tests`.

## Atualizacao Domain 8D - Template compatibility and safety tests

Os safety tests comprovam a fronteira prevista: `MessageTemplate` e `MessageTemplateService` nao ligam `template_key` a rules/jobs, nao alteram outbox e nao decidem consentimento ou opt-out. O catalogo tambem nao renderiza componentes, acessa URLs ou consulta provider, mesmo para `active + approved` em producao.

Assim, os dados necessarios para um futuro guard estao catalogados, mas nenhuma decisao de template ou entrega foi criada. Proxima etapa recomendada: `Domain 8E - TemplateGuard foundation`.

## Atualizacao Domain 8E - TemplateGuard foundation

`TemplateGuard` foi criado como avaliador read-only do catalogo. Ele recebe `TemplateGuardContext`, exige a identidade completa e versao explicita e devolve `TemplateGuardResult` com decisao `eligible`, `ineligible` ou `indeterminate`, reason code estavel, ID/versao e detalhes minimizados.

A precedencia e fixa: identidade, status interno, status externo, freshness de `last_synced_at`, validade, categoria, finalidade e variaveis. O schema suporta somente nomes e `required`; nao renderiza, nao interpreta tipos completos nem expõe valores. Mesmo `template_eligible` nao consulta provider, nao cria outbox e nao substitui Consent/OptOut Guard, Channel Policy ou Delivery Eligibility. Proxima etapa recomendada: `Domain 8F - TemplateGuard compatibility and safety tests`.

## Atualizacao Domain 8F - TemplateGuard compatibility and safety tests

Os 30 testes de `app/tests/test_template_guard_safety.py` consolidam este contrato: resultados repetiveis para entrada e relogio fixos, identidade completa sem fallback, reason code de maior precedencia, freshness/validade inclusivos e validacao somente estrutural das variaveis.

O guard nao possui efeitos operacionais: nao muda template, rule, job, outbox, consentimento ou opt-out; nao renderiza conteudo, nao acessa URLs, nao chama provider e nao concede Delivery Eligibility. `details` permanece tecnico e minimizado, sem valores de variaveis, conteudo, metadata, credenciais ou dados de contato. Proxima etapa recomendada: `Domain 9A - OptOutGuard foundation`.
