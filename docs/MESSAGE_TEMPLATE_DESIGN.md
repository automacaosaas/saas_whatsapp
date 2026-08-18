# MessageTemplate design

## Estado atual

`MessageTemplate` representa uma versao interna tenant-scoped de template e
nao autoriza delivery isoladamente. Sua identidade logica continua composta
por workspace, channel, provider, template key, language, version,
environment e provider account reference.

## Atualizacao Domain 13M - Referencias de preparation

A migration `0016_delivery_preparation_snapshot_schema_foundation` adicionou
`UNIQUE(workspace_id, id)` para suportar FKs compostas tenant-scoped de
`ReminderJob` e `OutboundMessage`. A primary key global nao foi removida e a
unique logica existente permanece intacta.

O job referencia uma template exata por `(workspace_id,
message_template_id)`. A outbox preserva a mesma identidade e copia version e
content fingerprint em campos proprios de snapshot. O relacionamento ORM dos
consumidores e view-only: a template nao altera snapshots e nao existe
dual-write.

As FKs nao usam cascade delete. Templates referenciadas devem ser pausadas,
desabilitadas ou arquivadas, nao removidas fisicamente. Se uma exclusao for
tentada, o banco a restringe. Selecao por `template_key` isolada continua
proibida por ser ambigua entre language, version, environment, provider e
account.

Nao houve selecao automatica, backfill, fingerprint gerado ou alteracao do
`MessageTemplateService`. Proxima etapa: o ContextResolver 13N carregara a
template exata usando o novo binding, ainda sem autorizar envio.

## Atualizacao Domain 13N - Resolution por identidade exata

O resolver consulta somente `(workspace_id, message_template_id)` e valida
channel, purpose/category, environment, provider, account, language, version,
fingerprint, status e janela de validade. Nao pesquisa alternativas por key,
language, versao ou ordem. O contexto preserva ID/version/fingerprint e
identidades opcionais do provider sem expor conteudo ou credenciais.

## Atualizacao Domain 13O - Identidade imutavel no snapshot

O builder exige e copia message template ID, version, content fingerprint,
provider template name e language. O fingerprint vem pronto da template e nao
e recalculado ou normalizado. Provider template ID permanece fora da outbox.
Como o resolver atual produz variables vazias, components e uma tupla vazia;
variables nao vazias falham fechado ate existir rendering canonico, sem payload
livre ou metadata de contorno.

## Atualizacao Domain 13P - Template exata de ponta a ponta

Resolver, TemplateGuard, SnapshotBuilder e outbox usam a mesma template
selecionada por `message_template_id`. Nao existe busca por key, mais recente
ou fallback global. ID, version, fingerprint, provider template name e
language sao preservados e verificados por `AlreadyPrepared`.

Fingerprint e copiado, nunca recalculado. Template variable schema que exige
valor ausente bloqueia na eligibility; variables nao vazias continuam
rejeitadas pelo builder ate existir rendering canonico. Provider template ID,
normalization version e rendering permanecem gaps sem schema novo.

## Atualizacao Domain 13Q - Contrato de rendering

`variable_schema` e `components` existentes serao validados por shape estrito.
O renderer sera proprio e limitado a placeholders `{{variable_name}}`, sem
expressions, loops, conditions, filters, attributes ou engine externa.
Language vem exclusivamente da template; `pt_BR` e o primeiro profile, sem
fallback.

`content_fingerprint` passara a representar SHA-256 da definicao canonica,
incluindo rendering version, schema e components, mas sem variables runtime.
Provider template ID ja existe na template e sera copiado para a outbox.
`rendering_version` e o unico gap nesta tabela e exige a schema foundation
13R. Details completos estao no documento canonico da Domain 13Q.

## Atualizacao Domain 13S - Consumo estrito de variable_schema

O resolver v1 aceita `{}` como schema vazio ou o shape exato com `header`,
`body` e `buttons`. Declaracoes exigem `name`, `type`, `required=true` e
`position` contigua por componente. Nomes duplicados, desconhecidos,
proibidos ou com tipo divergente falham fechado.

Nenhum conteudo de template e renderizado nesta etapa. `components`,
`rendering_version` e provider bindings permanecem fora do resolver.

## Atualizacao Domain 13T - Definition tipada e rendering restrito

O renderer recebe uma `DeliveryTemplateDefinition` fechada, com language,
rendering version, content fingerprint e components/parameters imutaveis. Ele
nao recebe nem acessa `MessageTemplate` ORM e nao aceita dict livre.

Language suportada: `pt_BR`, sem fallback ou normalizacao silenciosa.
Rendering version suportada: `restricted-components-v1`. O content fingerprint
e apenas validado estruturalmente como SHA-256 lowercase de 64 caracteres; nao
e recalculado durante preparation.

## Atualizacao Domain 13U - ProviderTemplateIdentity

`ProviderTemplateIdentity` e frozen e contem somente ID interno da template,
provider, nome/ID provider-facing, language, template version, content fingerprint
e rendering version. Account, route, credentials, destination, payload HTTP e
retry nao pertencem ao contrato.

O builder exige language funcional exatamente `pt_BR`, version
`restricted-components-v1`, version positiva e fingerprint SHA-256 lowercase.
Ele nao busca `MessageTemplate`, nao escolhe latest e nao recalcula o content
fingerprint; apenas exige igualdade com o `RenderedTemplate`.

## Domain 13V — uso na preparação

A preparação lê variable schema, component definitions, provider template identity,
language, version e fingerprints da `MessageTemplate` tenant-scoped. Não escolhe
latest nem infere binding ausente. O rendering usa exatamente `pt_BR` e
`restricted-components-v1`; alterações posteriores da template não reparam uma
outbox já preparada.
