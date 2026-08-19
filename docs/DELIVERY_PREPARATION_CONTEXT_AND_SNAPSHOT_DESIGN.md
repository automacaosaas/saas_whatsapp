# Delivery preparation context and snapshot design

## Domain 13Z — contexto e evidência transitória

`DeliveryPreparationContext` passa a carregar `recipient_active` e
`recipient_updated_at`, lidos da mesma query tenant-scoped de
`NotificationRecipient`. Não há query, lock, coluna ou migration adicional.

`DeliveryPreparationGuardEvidence` agrega as evidências de destination e
provider capability com o mesmo `evaluated_at` do banco. O bundle e os
resultados dos guards não entram no snapshot como autorização durável; o
snapshot continua registrando apenas a preparação e deverá ser revalidado no
send-time.

## Domain 13W — guards antes e depois do snapshot

Na ordem futura de preparation, `DestinationGuard` e
`ProviderCapabilityGuard` executam depois de `DeliveryGuard` e antes do
rendering. Eles recebem o mesmo `evaluated_at`; nenhum resultado operacional é
válido indefinidamente.

O snapshot/outbox preserva a intenção preparada, mas não é autorização de
envio. No send-time, destination e provider bindings são comparados com o
estado tenant-scoped atual; mismatch bloqueia sem redirecionar, reparar,
re-renderizar ou trocar route/template/account.

## 1. Sumario

Esta decisao fecha o contrato futuro de resolucao de contexto e construcao do
snapshot persistivel usado pela `DeliveryPreparationService`. A sprint e
exclusivamente documental: os componentes descritos aqui ainda nao existem em
codigo e producao continua nao autorizada.

Decisao principal: existe schema gap bloqueador. O schema atual nao vincula o
`ReminderJob` a um purpose, a uma versao exata de `MessageTemplate` nem a uma
rota tenant-scoped. A outbox tambem nao preserva template ID, version e content
fingerprint. Portanto, a proxima sprint deve ser `Domain 13M - Delivery
preparation snapshot schema foundation`, antes do resolver operacional.

## 2. Status

- Domain 13K concluida e validada em PostgreSQL.
- Alembic atual: `0015_delivery_preparation_schema_foundation (head)`.
- Validacao normal da sprint: `1629 passed, 61 skipped`.
- Baseline PostgreSQL anterior: `1690 passed`, zero skips.
- Alembic current/heads: `0015_delivery_preparation_schema_foundation (head)`.
- `alembic check`: permanece limitado ao drift historico dos quatro indices de
  primary key (`users`, `reminders`, `pending_reminders`, `message_logs`);
  nenhuma operacao nova foi introduzida pela Domain 13L.
- `DeliveryPreparationService`, eligibility e `DeliveryGuard` existem.
- Resolver concreto e builder concreto ainda nao existem.
- Nenhuma autorizacao de envio ou producao decorre deste documento.

## 3. Escopo

- definir fontes autoritativas e precedencia;
- definir APIs conceituais, DTOs e fronteiras;
- definir query plan tenant-scoped e read-only;
- definir o snapshot imutavel da outbox;
- classificar gaps de schema;
- decidir a necessidade de migration futura;
- definir testes futuros e sequencia de implementacao.

## 4. Nao escopo

Nao sao implementados resolver, builder, model, migration, guard adicional,
scheduler, worker, heartbeat, dispatcher, provider, HTTP, Meta ou envio real.
Tambem nao se altera parser, webhook, produto ou mapping aprovado de purpose.

## 5. Terminologia

- **Transacao B**: transacao caller-owned que row-locka um job ja claimed,
  revalida ownership, executa guards e persiste a outbox.
- **Contexto**: DTO imutavel com valores canonicos obtidos de fontes
  tenant-scoped.
- **Snapshot**: representacao imutavel e minimizada do envio aprovado naquele
  instante, pronta para persistencia na outbox.
- **Binding**: vinculo explicito entre job, template, route e outbox.
- **Fail-closed**: ausencia, ambiguidade ou divergencia nunca vira permissao.

## 6. Componentes canonicos futuros

### `DeliveryPreparationContextResolver`

Objeto com `Session` injetada que carrega e valida fontes autoritativas. Ele e
read-only, nao executa policy, nao cria outbox e nao seleciona jobs.

### `DeliveryPreparationSnapshotBuilder`

Objeto puro, sem `Session`, que recebe contexto e evidencias ja avaliadas e
produz `PreparedOutboundSnapshot` deterministico e persistivel.

Os nomes acima sao canonicos. O protocolo atual `DeliverySnapshotBuilder`
devera ser alinhado numa sprint operacional posterior; este documento nao
altera o codigo existente.

## 7. Fronteira do ContextResolver

Responsabilidades:

- receber `Session` por construtor;
- receber o `ReminderJob` ja carregado e row-locked;
- receber `workspace_id`, `environment` e `evaluated_at` explicitos;
- carregar relacionamentos adicionais com predicates tenant-scoped;
- aplicar precedencia e checagens de consistencia;
- produzir `DeliveryPreparationContext` imutavel;
- falhar fechado com erro tipado e sanitizado.

Proibicoes:

- nao buscar novamente o job;
- nao executar eligibility ou `DeliveryGuard`;
- nao fazer `add`, `delete`, `flush`, `commit` ou rollback;
- nao adquirir, renovar ou liberar lease;
- nao criar ou consultar provider;
- nao fazer HTTP, parsing pesado ou qualquer efeito externo.

## 8. Fronteira do SnapshotBuilder

Responsabilidades:

- receber contexto resolvido, eligibility, guard e `evaluated_at` compartilhado;
- exigir eligibility positiva e guard `passed` coerentes com o contexto;
- materializar o conteudo de texto ou template;
- derivar a idempotency key pelo contrato versionado existente;
- excluir segredos e PII nao necessaria;
- produzir DTO imutavel e deterministico.

Proibicoes:

- nao receber dicionario livre como contexto;
- nao ter `Session`;
- nao consultar banco;
- nao mutar ORM;
- nao criar a linha de outbox;
- nao acessar clock interno, rede, provider, UUID ou configuracao global oculta.

## 9. API conceitual do ContextResolver

```text
DeliveryPreparationContextResolver(session)

resolve(
    *,
    job: ReminderJob,              # ja row-locked pela Transacao B
    workspace_id: int,
    environment: str,
    evaluated_at: datetime,
) -> DeliveryPreparationContext
```

`workspace_id`, `environment` e `evaluated_at` sao argumentos redundantes de
proposito: devem coincidir exatamente com o job e com a operacao. O resolver
nao recebe `job_id` separado porque o objeto locked e a identidade canonica.
Nao existe segundo SELECT de `ReminderJob`.

Falhas esperadas geram futura `DeliveryPreparationContextResolutionError` com
reason code fechado, sem destination, nome, telefone ou conteudo. Reason codes
minimos: `workspace_mismatch`, `environment_mismatch`, `relationship_missing`,
`relationship_mismatch`, `destination_unavailable`, `destination_mismatch`,
`purpose_unavailable`, `purpose_unsupported`, `template_binding_unavailable`,
`template_mismatch`, `route_unavailable`, `route_mismatch` e
`context_ambiguous`. Erros de infraestrutura propagam.

## 10. API conceitual do SnapshotBuilder

```text
build(
    *,
    context: DeliveryPreparationContext,
    eligibility_result: DeliveryEligibilityResult,
    guard_result: DeliveryGuardResult,
    evaluated_at: datetime,
) -> PreparedOutboundSnapshot
```

O contrato-alvo amplia o protocolo atual, que recebe apenas `context`. A
mudanca devera ser coordenada com a `DeliveryPreparationService` apenas depois
da foundation de schema. O builder rejeita evidence malformed, negativa,
indeterminada, divergente ou temporalmente diferente. Erros de dados esperados
sao tipados; bugs e erros de infraestrutura nao sao convertidos em resultado
de negocio.

## 11. DTO canonico do contexto

O DTO atual e boa base, mas o contrato operacional precisa acrescentar
identidade imutavel do template e rota. Campos propostos:

| Campo do contexto | Tipo | Fonte canonica | Tenant-scoped? | Obrigatorio? | Validacao | Ausencia |
| --- | --- | --- | ---: | ---: | --- | --- |
| `workspace_id` | int | input + `ReminderJob.workspace_id` | sim | sim | positivo e igualdade exata | fail-closed |
| `job_id` | int | job locked `id` | sim | sim | positivo | impossivel/bug |
| `event_id` | int | `ReminderJob.event_id` + `Event.id` | sim | sim | workspace e ID exatos | fail-closed |
| `notification_recipient_id` | int | job + recipient | sim | sim | workspace/event exatos | fail-closed |
| `reminder_rule_id` | int | job + rule | sim | sim | workspace/event/recipient exatos | fail-closed |
| `contact_id` | int | `NotificationRecipient.contact_id` + contact | sim | sim no escopo atual | workspace exato | fail-closed |
| `environment` | str | input + job | sim | sim | valor fechado e igualdade | fail-closed |
| `channel` | str | `ReminderJob.channel` | sim | sim | igual a rule, recipient, template e route | fail-closed |
| `destination` | str | `NotificationRecipient.destination` | sim | sim | trim, nao vazia e consistente com contact | fail-closed |
| `destination_normalization_version` | str | futuro binding do job/snapshot | sim | sim futuro | versao conhecida | schema gap |
| `purpose` | str | futuro `ReminderJob.purpose` | sim | sim | mapping aprovado e igual a template/route | schema gap |
| `recipient_role` | str | `NotificationRecipient.role` | sim | sim | role concreta, nunca `all` | fail-closed |
| `template_id` | int | futuro binding no job | sim | sim para template | workspace exato | schema gap |
| `template_provider` | str | `MessageTemplate.provider` | sim | sim | igual a route | fail-closed |
| `template_key` | str | template + job/rule | sim | sim | igualdade exata | fail-closed |
| `template_language` | str | template vinculado | sim | sim | nao vazia | fail-closed |
| `template_version` | int | template vinculado | sim | sim | positivo | fail-closed |
| `template_category` | str | template vinculado | sim | sim | valor permitido | fail-closed |
| `template_content_fingerprint` | str | template vinculado | sim | sim | nao vazio e estavel | schema gap quando ausente |
| `provider_template_id` | str? | template vinculado | sim | condicional | requerido pelo provider quando aplicavel | fail-closed |
| `provider_template_name` | str? | template vinculado | sim | condicional | requerido por message type | fail-closed |
| `provider_account_reference` | str | route + template | sim | sim | igualdade exata | fail-closed |
| `provider_route_id` | int | futuro binding tenant-scoped | sim | sim | workspace/environment/channel exatos | schema gap |
| `provider_route_key` | str | route vinculada | sim | sim | nao vazia | schema gap |
| `template_variables` | mapping imutavel | registry fechado sobre event/contact | sim | sim | schema do template, JSON-safe | fail-closed |
| `evaluated_at` | UTC datetime | clock DB da Transacao B | nao | sim | aware, UTC e igualdade exata | impossivel/bug |

## 12. Precedencia de fontes

| Dado | Primaria | Cross-check | Fallback |
| --- | --- | --- | --- |
| workspace | input + job locked | todas as entidades | nenhum |
| job | objeto locked | IDs recebidos pela service | nenhuma nova query |
| event | `job.event_id` | workspace | nenhum |
| rule | `job.reminder_rule_id` | workspace, event, recipient | nenhum |
| recipient | `job.notification_recipient_id` | workspace, event | nenhum |
| contact | `recipient.contact_id` | workspace | nenhum |
| environment | input + job | template e route | nenhum |
| channel | job | rule, recipient, template e route | nenhum |
| destination | recipient | contact por canal | nunca usar contact como fallback |
| purpose | futuro job snapshot | template e route/policy | nao inferir por event/rule/template |
| role | recipient | job-recipient binding | nenhum |
| template | futuro `job.message_template_id` | key, purpose, channel, environment | nao escolher "mais recente" |
| language | template vinculado | outbox | nenhum |
| provider | template + route | igualdade | nenhum |
| route | futuro `job.provider_route_id` | workspace/environment/channel/provider | nenhum |
| evaluated_at | clock DB da service | eligibility, guard e snapshot | nenhum clock local |
| idempotency | `job.idempotency_key` + versao | outbox unique | nenhum UUID |

## 13. Workspace e tenant scope

Toda query inclui `workspace_id`. IDs globais isolados nunca bastam. Event,
rule, recipient, contact, template e route devem pertencer ao mesmo workspace.
Relacionamento encontrado por ID mas fora do tenant equivale a invisivel e
falha fechado; nunca se revela sua existencia no reason/result/log.

## 14. Environment

O input da operacao deve coincidir com `ReminderJob.environment`. Template e
route devem ter o mesmo environment. Nao existe fallback de production para
staging/development nem vice-versa. `production` continua bloqueado pelo
`DeliveryGuard` e por configuracao operacional, independentemente do snapshot.

## 15. Channel

`ReminderJob.channel` e a fonte primaria porque define o trabalho claimed.
`ReminderRule.channel`, `NotificationRecipient.channel`, template e route sao
cross-checks obrigatorios. Qualquer divergencia e indeterminada/fail-closed.

## 16. Destination

Fonte canonica: `NotificationRecipient.destination`. Ela representa o destino
especifico daquele recipient/event/channel. `Contact.phone` para WhatsApp/SMS
e `Contact.email` para e-mail sao somente cross-check; nunca fallback. Para
canais sem atributo correspondente no contact, a validacao aprofundada fica
para `DestinationGuard`.

Recipient sem destination, contact ausente no escopo atual, destination vazia
ou divergencia com o atributo comparavel do contact falham fechado. Alteracao
do contact depois da geracao do job deve ser tratada como contexto divergente,
nao como autorizacao para redirecionar silenciosamente.

## 17. Normalizacao da destination

Hoje os services apenas aplicam `strip`; nao existe contrato E.164/versionado.
O resolver futuro pode remover espacos externos para comparacao, mas nao deve
inventar codigo de pais, remover caracteres ou converter formato. A foundation
de schema deve preservar a versao da normalizacao associada ao job/outbox.
Validacao especifica de canal e obrigatoria em preparation e novamente em
dispatch. Destination e PII: pode existir no DTO/outbox por necessidade de
entrega, mas nao em exceptions, reason codes ou logs comuns.

## 18. Purpose

O schema atual nao possui purpose em `ReminderJob` ou `ReminderRule`. Deriva-lo
do template, event type ou rule type criaria autorizacao circular ou mapping
implicito. A fonte futura deve ser `ReminderJob.purpose`, definida no momento
da materializacao do job e imutavel durante preparation. O template deve ter o
mesmo purpose; a outbox copia o valor.

O mapping aprovado de eligibility permanece inalterado:

| Purpose | Consent | Opt-out |
| --- | --- | --- |
| `appointment_reminder` | `reminder` | `reminder` |
| `appointment_confirmation` | `confirmation` | `transactional` |
| `reschedule` | `transactional` | `transactional` |
| `follow_up` | `support` | `transactional` |
| `marketing_campaign` | `marketing` | `marketing` |
| `authentication` | sem mapping aprovado | bloqueado |

`authentication`, desconhecido, ausente ou ambiguo falha antes dos guards.

## 19. Recipient role

Fonte unica: `NotificationRecipient.role`. O valor deve pertencer ao catalogo
permitido e ser concreto; `all` e somente wildcard de policy e nao pode compor
contexto. O role alimenta channel policy e DeliveryGuard. Como o dispatcher
precisara revalidar policy, o snapshot deve preserva-lo antes dessa etapa.

## 20. Event e ReminderRule

O Event fornece somente dados de conteudo e agenda explicitamente permitidos,
como title e starts_at. Ele nao define purpose, route ou destination. A
ReminderRule fornece template key declarada, max attempts e cross-check de
channel; nao define implicitamente purpose. Rule/event/recipient devem formar
o mesmo grafo tenant-scoped referido pelo job.

## 21. Template identity

Selecao por `template_key` nao e suficiente: a tabela admite varias languages,
versions, environments, providers e provider accounts. A fonte futura deve ser
um `message_template_id` imutavel no job. O resolver carrega exatamente essa
linha com workspace predicate e valida key, purpose, channel, environment,
provider account, statuses e janela temporal via eligibility/TemplateGuard.

Jobs legados sem binding exato falham fechado; nao existe escolha do primeiro,
mais novo ou aparentemente aprovado.

## 22. Template version e fingerprint

`MessageTemplate` ja possui `id`, `version` e `content_fingerprint`, mas o job
nao referencia a linha e `OutboundMessage` nao persiste nenhum desses campos.
Logo, o versionamento da origem existe, mas o binding e o snapshot auditavel
sao insuficientes. A proxima migration e obrigatoria para:

- vincular o job ao template exato;
- tornar fingerprint obrigatorio para templates preparaveis;
- copiar ID, version e fingerprint para a outbox;
- permitir consistency de `AlreadyPrepared` sem consultar estado mutavel.

## 23. Language

Fonte: `MessageTemplate.language` da versao vinculada. Nao usar locale global,
primeiro template disponivel ou fallback de idioma. O valor e copiado para
`OutboundMessage.template_language`; text messages mantem esse campo nulo.

## 24. Provider e provider route

O provider vem da template vinculada e deve coincidir com uma rota explicita.
Hoje nao existe tabela/modelo de route tenant-scoped nem `provider_route_key`
em fonte autoritativa; o campo existe apenas na outbox/DTO e nos stubs de teste.
Isso bloqueia o resolver.

A foundation deve introduzir binding tenant-scoped de route, com pelo menos
workspace, environment, channel, provider, account reference, route key,
status e vigencia, e ligar o job a essa rota ou definir outra referencia
imutavel equivalente. Credenciais, tokens e secrets nunca pertencem ao job,
contexto ou outbox; o dispatcher futuro resolve credencial em secret store por
referencia opaca.

## 25. ProviderCapabilityGuard

Fronteira futura:

- resolver: resolve route e account sem rede;
- guard: valida capability/readiness declarativa e fail-closed;
- dispatcher: revalida readiness e usa credenciais para chamar provider.

O guard deve ocorrer na preparation e no send-time. Health check de rede, se
existir futuramente, nunca deve alongar a Transacao B. Dados necessarios:
workspace, environment, channel, provider, route, account, message type e
capabilities. Nao implementar agora.

## 26. Contexto da eligibility

Eligibility recebe diretamente do contexto canonico workspace, contact,
channel, destination, purpose, recipient role, environment, template provider,
key, language, version, category, provider account, variables e o mesmo
`evaluated_at`. Nao existe DTO paralelo, fallback ou nova leitura.

## 27. Contexto do DeliveryGuard

DeliveryGuard recebe o mesmo workspace, job, environment, channel,
destination, purpose, recipient role, route e `evaluated_at`, mais evidence da
eligibility produzida naquele instante. Divergencia entre contextos e
indeterminate; `passed` autoriza apenas persistir outbox, nunca enviar.

## 28. `evaluated_at`

Fonte unica: clock do banco obtido uma vez pela `DeliveryPreparationService`
depois do row lock. Resolver e builder apenas recebem esse valor aware/UTC.
Eligibility, evidence, guard, snapshot, `eligibility_evaluated_at` e
`next_attempt_at` inicial devem usar exatamente o mesmo instante.

## 29. Query plan

| Etapa | Entidade | Lock | Predicate tenant | Obrigatoria |
| --- | --- | --- | --- | ---: |
| service | `ReminderJob` | `FOR UPDATE` PostgreSQL | workspace + id + environment | sim |
| service | outbox canonica/legada | nenhum adicional | workspace + job/id | sim |
| resolver | `Event` | nenhum | workspace + `job.event_id` | sim |
| resolver | `ReminderRule` | nenhum | workspace + id + event | sim |
| resolver | `NotificationRecipient` | nenhum | workspace + id + event | sim |
| resolver | `Contact` | nenhum | workspace + recipient contact | sim |
| resolver | `MessageTemplate` | nenhum | workspace + futuro template id | sim |
| resolver | provider route futura | nenhum | workspace + futuro route id + environment | sim |

Budget: no maximo seis queries adicionais simples no primeiro contrato, ou
quatro com joins/eager loading cuidadosamente explicitados. Nao usar lazy load,
N+1, ordem sem `ORDER BY` ou query de compliance no resolver; eligibility faz
suas leituras read-only. Nao bloquear tabelas adicionais. PostgreSQL preserva
o row lock apenas no job; SQLite continua funcional single-worker sem prometer
semantica concorrente equivalente.

## 30. Autoflush

Toda resolucao executa dentro de `session.no_autoflush`. O resolver nao chama
flush e nao depende de estado pending da Session. Testes futuros devem instalar
hooks para provar zero flush/commit/add/delete. Mudancas pendentes do chamador
nao podem vazar para as queries.

## 31. Resultado do ContextResolver

Sucesso retorna DTO frozen, completo, JSON-safe e sem ORM anexado. Falha de
dominio produz exception tipada sanitizada, que a preparation converte em
`indeterminate` com rollback. Erro inesperado propaga. Nao retornar contexto
parcial, `None` ambiguo ou booleano sem reason code no contrato final.

## 32. Snapshot canonico

O snapshot representa fatos aprovados no instante de preparation, nao uma
autorizacao eterna. Ele inclui bindings suficientes para auditoria,
idempotencia e revalidacao no envio, mas exclui dados que o dispatcher pode
resolver com referencias opacas.

## 33. Snapshot minimo e mapa completo da outbox

| Campo real da outbox | Fonte | Imutavel? | Sensivel? | Obrigatorio na preparation? | Gap? |
| --- | --- | ---: | ---: | ---: | --- |
| `id` | banco | sim | nao | gerado | nao |
| `user_id` | legado | sim | nao | nulo | nao |
| `reminder_id` | legado | sim | nao | nulo | nao |
| `workspace_id` | contexto | sim | nao | sim | nao |
| `reminder_job_id` | contexto | sim | nao | sim | nao |
| `phone_number` | legado | sim | sim | nulo | nao |
| `destination` | contexto | sim | sim | sim | metadata de normalizacao falta |
| `channel` | contexto | sim | nao | sim | nao |
| `environment` | contexto | sim | nao | sim | nao |
| `purpose` | contexto | sim | nao | sim | fonte no job falta |
| `provider` | template/route | sim | nao | sim | route source falta |
| `provider_account_reference` | route | sim | referencia opaca | sim | route source falta |
| `provider_route_key` | route | sim | referencia opaca | sim | route source falta |
| `eligibility_evaluated_at` | evaluated_at | sim | nao | sim | nao |
| `message_type` | builder/template | sim | nao | sim | nao |
| `body` | builder | sim | pode conter PII | condicional | nao |
| `template_name` | template vinculada | sim | nao | condicional | template binding falta |
| `template_language` | template vinculada | sim | nao | condicional | nao na outbox; origem vinculada falta |
| `template_components` | builder | sim | pode conter PII | condicional | nao |
| `status` | constante `pending` | nao operacional | nao | sim | nao |
| `attempt_count` | constante `0` | nao operacional | nao | sim | nao |
| `max_attempts` | rule/job policy validada | sim para dispatch | nao | sim | nao |
| `next_attempt_at` | evaluated_at | nao operacional | nao | sim | nao |
| `last_error` | nulo na preparation | nao | deve ser sanitizado | sim | nao |
| `provider_message_id` | nulo na preparation | nao | identificador externo | sim | nao |
| `idempotency_key` | job key + versao | sim | nao | sim | nao |
| `raw_payload` | proibido na preparation | nao | alto risco | nulo | nao |
| `created_at` | banco | sim | nao | gerado | substitui prepared_at por ora |
| `updated_at` | banco | nao | nao | gerado | nao |
| `message_template_id` | template vinculada | sim | nao | sim futuro | coluna ausente |
| `template_version` | template vinculada | sim | nao | sim futuro | coluna ausente |
| `template_content_fingerprint` | template vinculada | sim | nao | sim futuro | coluna ausente |
| `recipient_role` | contexto | sim | nao | sim antes do dispatcher | coluna ausente |
| `destination_normalization_version` | contexto | sim | nao | sim antes do dispatcher | coluna ausente |

## 34. Imutabilidade do snapshot

Bindings, conteudo, destination, purpose, template e route nao sao atualizados
depois do insert. Retry altera somente campos operacionais permitidos: status,
attempt count, next attempt, last error, provider message ID e updated_at. Se o
conteudo autorizado mudar, deve existir novo job/idempotency domain, nao patch
silencioso da outbox existente.

## 35. Minimizacao de dados

Persistir somente IDs de binding, destination necessaria, referencias opacas,
conteudo final e evidence temporal minima. Nomes, e-mail, telefone alternativo,
descricao completa do event, metadata livre, schemas, consent logs e policy
rows ficam transitorios. `raw_payload` permanece nulo na preparation.

## 36. PII

Destination, body e variables/components podem conter PII. Devem ter acesso
restrito, retencao definida e redacao em logs. Results, exceptions e metrics
usam IDs e reason codes, nunca destination ou conteudo. Credenciais, token,
secret, authorization header e provider payload bruto sao proibidos no DTO e
na outbox preparada.

## 37. Idempotency key

Permanece o contrato versionado existente:
`reminder-job:{sha256(job.idempotency_key)}:delivery:v1`. O builder pode
derivar ou transportar a semente validada, mas a persistencia continua
responsavel por aplicar a mesma funcao canonica ate uma mudanca coordenada.
Mesmo input gera mesma key; jobs diferentes geram keys diferentes; nao usar
UUID ou conteudo sensivel em claro.

## 38. Freshness snapshot

`eligibility_evaluated_at` e a evidence temporal da preparation. Ela coincide
exatamente com `evaluated_at`; nao e arredondada nem recalculada. O dispatcher
nao deve interpretar esse timestamp como autorizacao permanente e reexecuta
checks dinamicos.

## 39. `prepared_at`

Nao e bloqueador imediato: `created_at` registra o insert da outbox e
`eligibility_evaluated_at` registra a avaliacao. Um campo explicito
`prepared_at` e desejavel antes de producao se auditoria exigir semantica
independente do insert. A 13M deve decidir se o adiciona junto aos gaps
obrigatorios para evitar outra migration, sem alterar o significado atual.

## 40. Status indeterminate

Nao deve existir outbox indeterminate. Incerteza levanta rollback e conserva o
claim committed da Transacao A. Portanto, status dedicado na outbox ou job nao
e necessario para o resolver/snapshot. Observabilidade usa result/reason code
sanitizado fora da persistencia parcial.

## 41. Template fingerprint

O fingerprint deve identificar o conteudo da versao aprovada, ser calculado
fora da preparation e imutavel na linha de template. Template preparavel sem
fingerprint falha fechado. O valor deve ser copiado para a outbox; isso exige
migration futura e permite detectar alteracao do source apos preparation.

## 42. Consistencia de `AlreadyPrepared`

Uma outbox existente so e consistente se coincidir em:

| Campo | Deve coincidir? | Divergencia |
| --- | ---: | --- |
| workspace/job | sim | fail-closed |
| environment/channel | sim | fail-closed |
| idempotency key | sim | fail-closed |
| destination + normalization version | sim | fail-closed |
| purpose + recipient role | sim | fail-closed |
| template ID/version/fingerprint/name/language/components | sim | fail-closed |
| provider/account/route | sim | fail-closed |
| eligibility evaluated at | sim para conflito do mesmo attempt | fail-closed |
| message type/body | sim | fail-closed |
| max attempts | sim | fail-closed |

Status operacional posterior, attempt count, next attempt, last error,
provider message ID e updated_at nao sao comparados como snapshot imutavel.
Nao basta comparar `reminder_job_id`.

## 43. Gaps de schema

| Gap | Existe hoje? | Bloqueia resolver? | Bloqueia snapshot? | Bloqueia dispatcher? | Bloqueia producao? | Classificacao/acao |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| purpose no job | nao | sim | sim | sim | sim | bloqueador imediato; adicionar binding imutavel |
| template ID no job | nao | sim | sim | sim | sim | bloqueador imediato; FK tenant-scoped |
| provider route source/binding | nao | sim | sim | sim | sim | bloqueador imediato; modelo/binding explicito |
| template ID na outbox | nao | nao apos resolver | sim | sim | sim | bloqueador imediato do snapshot |
| template version na outbox | nao | nao | sim | sim | sim | bloqueador imediato do snapshot |
| template fingerprint na outbox | nao | nao | sim | sim | sim | bloqueador imediato do snapshot |
| fingerprint obrigatorio na origem | nullable | sim para template | sim | sim | sim | bloqueador imediato para templates preparaveis |
| purpose snapshot | sim | fonte falta | nao | nao | nao | campo existe; preencher do job futuro |
| provider/account/route snapshot | sim | fonte falta | nao | nao | sim | campos existem; route autoritativa falta |
| language snapshot | sim | binding falta | nao | nao | nao | campo existe; usar template vinculado |
| recipient role snapshot | nao | nao | nao agora | sim | sim | necessario antes do dispatcher; incluir em 13M |
| destination normalization metadata | nao | nao com fail-closed basico | nao agora | sim | sim | necessario antes do dispatcher; incluir em 13M |
| `prepared_at` explicito | nao | nao | nao | nao | talvez | desejavel futuro; `created_at` basta por ora |
| status indeterminate | nao | nao | nao | nao | nao | nao necessario; rollback e canonico |
| provider template ID snapshot | nao | nao | condicional | sim | sim | necessario antes do dispatcher por provider |
| secrets/credentials | nao | nao | nao | resolvidos externamente | nao devem existir | proibido no schema de snapshot |

## 44. Decisao sobre migration

**Opcao B — schema gap bloqueador.** Os campos reais provam que nao existe
fonte autoritativa para purpose e route, nem binding exato de template no job;
a outbox nao preserva ID/version/fingerprint. Implementar resolver agora
exigiria fallback, consulta ambigua ou dados inventados.

Proxima sprint obrigatoria: `Domain 13M - Delivery preparation snapshot schema
foundation`. Ela deve ser aditiva, tenant-scoped, compatibilidade-first e
fail-closed para jobs legados. O resolver fica para uma sprint posterior.

## 45. DestinationGuard futuro

O resolver escolhe uma destination canonica e faz consistencia estrutural. O
`DeliveryGuard` atual valida binding minimo. `DestinationGuard` deve validar
formato/canal, normalizacao versionada, bloqueios e capacidade de entrega sem
rede. Ele e obrigatorio na preparation e novamente no dispatch; send-time pode
considerar mudancas posteriores e regras do provider. Nao implementar agora.

## 46. ProviderCapabilityGuard futuro

Deve validar route habilitada, message type, template versus text, environment,
account, capability e kill switch. Preparation usa estado persistido/cacheado,
sem rede; dispatch revalida imediatamente antes do provider. Falha ou estado
desconhecido e fail-closed. Credenciais nao entram no resultado.

## 47. Send-time revalidation

O dispatcher futuro usa workspace/job, destination, channel, environment,
purpose, role, template identity/fingerprint, provider route e evidence time.
Antes de enviar, revalida opt-out, consent, channel policy, template/provider
state quando aplicavel, DestinationGuard, ProviderCapabilityGuard, kill switch,
environment e rate limits. O snapshot evita recomposicao do conteudo, mas nao
substitui autorizacao dinamica.

## 48. Query e performance

A Transacao B deve ser curta. O resolver usa queries indexadas por IDs e
workspace; futuras FKs compostas/indices devem suportar esses predicates.
Nenhuma rede, IA, rendering pesado ou provider ocorre sob row lock. Se o
rendering de components for custoso, deve permanecer deterministico e limitado
por tamanho antes do insert. Nao carregar collections; N+1 e proibido.

## 49. Determinismo

Mesmo estado committed, job, configuration versionada e `evaluated_at`
produzem contexto e snapshot iguais. Toda selecao e por binding exato; nao ha
`first()` ambiguo, clock interno, UUID, fallback ou ordem incidental. Testes
repetem chamadas, alteram ordem de insercao e comparam DTOs byte-a-byte apos
serializacao canonica.

## 50. Erros esperados e inesperados

Falhas esperadas — relacionamento ausente/cross-tenant, destination, purpose,
template, route ou legado ambiguo — geram erro de resolucao tipado, sanitizado
e retryability explicita; preparation retorna indeterminate e exige rollback.
Erros inesperados — conexao, SQL, corrupcao ou violacao impossivel — propagam.
Nao transformar infraestrutura em `blocked`/`not preparable` silencioso.

## 51. Pseudocodigo

```text
resolve(job, workspace_id, environment, evaluated_at):
    assert job ja row-locked pela preparation transaction
    assert job.workspace_id == workspace_id
    assert job.environment == environment

    with session.no_autoflush:
        load event by workspace + job.event_id
        load rule by workspace + job.rule_id + event_id
        load recipient by workspace + job.recipient_id + event_id
        load contact by workspace + recipient.contact_id
        load template by workspace + job.message_template_id
        load route by workspace + job.provider_route_id + environment

        resolve and cross-check channel, destination, purpose and role
        validate exact template and route bindings
        build bounded template variables from explicit registry

    if any source is absent, ambiguous or divergent:
        raise typed fail-closed resolution error

    return immutable DeliveryPreparationContext
```

```text
build(context, eligibility, guard, evaluated_at):
    validate evaluated_at shared exactly
    validate eligibility == eligible and bound to context
    validate guard == passed and bound to same evidence/context
    validate immutable template identity and fingerprint
    derive versioned idempotency key
    render bounded text/template snapshot deterministically
    exclude secrets, raw provider payload and forbidden PII
    map all required outbox fields and operational defaults
    return immutable PreparedOutboundSnapshot
```

## 52. Matriz consolidada de contexto

| Campo | Source of truth | Eligibility | Guard | Outbox | Sensibilidade |
| --- | --- | ---: | ---: | ---: | --- |
| workspace/job/event/rule/recipient IDs | job + entidades scoped | workspace/contact | workspace/job | workspace/job | baixa |
| contact ID | recipient/contact | sim | indireto | nao | identificador pessoal |
| environment | job/input | sim | sim | sim | baixa |
| channel | job | sim | sim | sim | baixa |
| destination | recipient | sim | sim | sim | alta/PII |
| normalization version | job futuro | nao | futuro | futuro | baixa |
| purpose | job futuro | sim | sim | sim | media |
| recipient role | recipient | sim | sim | futuro | media |
| template ID/key/version/category | template vinculada | sim | evidence | futuro/parcial | baixa |
| template language | template vinculada | sim | evidence | sim | baixa |
| template fingerprint | template vinculada | futuro | future consistency | futuro | baixa |
| provider template ID/name | template vinculada | template guard | route check | futuro/parcial | baixa |
| provider/account/route | route + template | provider/account | route | sim | referencia opaca |
| template variables | registry event/contact | template guard | evidence | components/body | alta potencial |
| evaluated_at | clock DB service | sim | sim | sim | baixa |
| idempotency seed | job | nao | outbox check | hash versionado | baixa |

## 53. Matriz consolidada de snapshot

| Campo da outbox | Origem | Transformacao | Obrigatorio | Consistency check |
| --- | --- | --- | ---: | --- |
| workspace/job | contexto | nenhuma | sim | exata |
| destination/channel/environment/purpose | contexto | canonicalizacao fechada | sim | exata |
| provider/account/route | contexto | nenhuma | sim | exata |
| eligibility time | evaluated_at | UTC | sim | exata |
| message type | template/builder | catalogo fechado | sim | exata |
| body | variables/template | render deterministico | texto | exata |
| template name/language/components | template/contexto | render JSON canonico | template | exata |
| status/attempts/max/next | constantes + rule | defaults operacionais | sim | snapshot inicial |
| errors/provider ID/raw payload | nulo | nenhum | sim | nulo inicial |
| idempotency | job seed | SHA-256 + versao | sim | exata |
| template ID/version/fingerprint | template | nenhuma | futuro sim | exata |
| role/normalization version | contexto | nenhuma | antes dispatcher | exata |
| timestamps | banco | defaults UTC | sim | sem comparar updated_at |

## 54. Testes futuros do ContextResolver

- happy path completo com todos os bindings e evaluated_at;
- cada relacionamento ausente e cross-tenant;
- divergencias de event/rule/recipient/contact;
- destination ausente, legada, alterada, divergente e formato invalido;
- todos os purposes aprovados, authentication e desconhecido;
- template ausente/inativo, channel/purpose/language/version/fingerprint errados;
- route ausente, disabled, outro workspace/environment/channel/provider;
- zero add/delete/flush/commit/autoflush e nenhum segundo SELECT do job;
- repeticao deterministica e ordem de insercao irrelevante;
- exceptions/results sem PII.

## 55. Testes futuros do SnapshotBuilder

- mapa completo de campos e defaults;
- mesma entrada/mesma saida e job diferente/key diferente;
- mismatch de evaluated_at, eligibility e guard;
- campos ausentes, DTO imutavel e JSON canonico;
- text versus template e fingerprint consistente;
- destination, purpose, language, role e route;
- proibicao de credentials, raw payload e PII excedente;
- ausencia de Session, provider, clock, rede e efeitos externos.

## 56. Testes futuros de integracao

Integrar service + resolver + builder + eligibility + DeliveryGuard em SQLite
e PostgreSQL para Prepared, Blocked, Indeterminate, AlreadyPrepared,
OwnershipLost, tenant/environment, rollback e zero efeitos externos. Repetir
concorrencia e assegurar que consistency inclui novos bindings. PostgreSQL e a
evidencia concorrente autoritativa; SQLite e compatibilidade funcional.

## 57. Sequencia das proximas sprints

1. `Domain 13M - Delivery preparation snapshot schema foundation`.
2. Compatibility/safety da migration em SQLite e PostgreSQL.
3. `DeliveryPreparationContextResolver` foundation.
4. `DeliveryPreparationSnapshotBuilder` foundation e alinhamento do protocol.
5. Integration safety com service/eligibility/guard reais.
6. DestinationGuard e ProviderCapabilityGuard.
7. Send-time revalidation e somente depois dispatcher.

## 58. Riscos

- schema aditivo mal desenhado pode permitir binding cross-tenant;
- jobs legados ficarao nao preparaveis ate backfill/migracao explicita;
- route config sem governance pode apontar para conta/environment errado;
- fingerprint nullable permite drift de conteudo;
- destination pode mudar entre job e preparation;
- snapshot contem PII necessaria e exige retencao/acesso controlados;
- TOCTOU permanece entre preparation e dispatch;
- heartbeat e fencing monotonico ainda nao existem;
- production continua bloqueada.

## 59. Criterios de aceite do design

- fontes, precedencia e tenant predicates estao explicitos;
- resolver recebe job locked e nao o consulta novamente;
- builder e puro e recebe evidence compartilhada;
- destination, purpose, template e route falham fechado;
- todos os campos reais da outbox estao mapeados;
- gaps foram classificados com base no schema real;
- Opção B e a decisao documentada;
- proxima sprint e unicamente a foundation de schema;
- nenhuma implementacao, migration ou autorizacao de producao foi criada.

## 60. Atualizacao Domain 13M - Snapshot schema foundation implementada

A migration `0016_delivery_preparation_snapshot_schema_foundation` fechou os
gaps persistentes bloqueadores sem integrar fluxo operacional.

`ReminderJob` agora possui campos nullable e sem default: `purpose`,
`message_template_id`, `provider`, `provider_account_reference` e
`provider_route_key`. Purpose aceita os cinco purposes preparaveis e rejeita
`authentication`. O route binding e um bundle explicito no proprio job,
tenant-scoped por `workspace_id`, environment-aware pelo `environment` ja
existente e sem credenciais. A escolha denormalizada e a referencia imutavel
equivalente permitida pela decisao 13L; nenhuma tabela global de route foi
criada.

`MessageTemplate` recebeu `UNIQUE(workspace_id, id)`. Job e outbox usam FKs
compostas para essa identidade. `OutboundMessage` recebeu
`message_template_id`, `template_version` e
`template_content_fingerprint`, todos nullable para legado e obrigatoriamente
preenchidos juntos para snapshots novos. As relacoes ORM sao view-only, sem
cascade ou dual-write.

Nao houve backfill de purpose, template, route ou fingerprint. Jobs/outboxes
legados permanecem validos e continuam fail-closed para o futuro resolver.
Ainda faltam recipient role, normalization version e provider template ID no
snapshot. Proxima etapa: `Domain 13N - DeliveryPreparationContextResolver
foundation`.

## 61. Atualizacao Domain 13N - ContextResolver implementado

`app/services/delivery_preparation_context_resolver.py` implementa
`DeliveryPreparationContextResolver(Session)`. A API concreta recebe o
`ReminderJob` ja carregado, `workspace_id`, `environment` e o mesmo
`evaluated_at` UTC da transacao. O resolver nao consulta `reminder_jobs`.

O plano executa cinco `SELECT` simples, sem locks: Event, ReminderRule,
NotificationRecipient, Contact e MessageTemplate. Todas as consultas incluem
`workspace_id` e rodam em `Session.no_autoflush`. A route vem exclusivamente
do bundle persistido no job, sem query, fallback ou credencial.

O DTO canonico existente foi preservado e estendido de forma compativel com
template ID, fingerprint e identidades opcionais do provider. Destination,
account reference, fingerprint, IDs externos e variables nao aparecem no
`repr`. Falhas esperadas usam enum e exception sanitizados; infraestrutura
propaga.

Resultados: `41 passed` locais, regressao `627 passed`, suite normal `1715
passed, 73 skipped`; PostgreSQL novo `5 passed` duas vezes, regressao `73
passed` e suite obrigatoria `1788 passed`, zero skips. Alembic permanece em
0016. SnapshotBuilder e integracao automatica continuam pendentes para 13O.

## Atualizacao Domain 13O - SnapshotBuilder concreto

`app/services/delivery_preparation_snapshot_builder.py` implementa
`DeliveryPreparationSnapshotBuilder.build(context, eligibility_result,
guard_result, evaluated_at)`. O componente e puro, frozen e sem Session,
queries, clock, UUID, environment global, filesystem, rede ou provider.

O builder exige contexto completo, eligibility `eligible`, guard `passed` e o
mesmo instante aware em todos os contratos. Destination, channel, environment,
purpose, template ID/version/fingerprint e provider/account/route sao copiados
sem fallback. O fingerprint e validado e copiado, nunca recalculado. A chave
usa `reminder-job:{sha256(seed UTF-8)}:delivery:v1` pelo helper puro
compartilhado; o seed nao entra no snapshot ou em representacoes.

O snapshot canonico agora inclui template ID/version/fingerprint e idempotency
key, com destination, account, route, body, components, fingerprint e key fora
do `repr`. O message type atual e `template`; provider template name e
obrigatorio e components vazios representam o contexto concreto atual sem
variables. Variables nao vazias falham fechado ate existir registry/rendering
canonico. Provider template ID, recipient role e normalization version nao
foram adicionados ao snapshot.

O helper de persistencia existente reconhece os tres campos de template, mas o
builder concreto ainda nao e integrado automaticamente ao
`DeliveryPreparationService`. Validacao: builder `81 passed`, dirigida `491
passed`, regressao de job/outbox/template `539 passed`, suite normal `1796
passed, 73 skipped` e suite PostgreSQL `1869 passed`, zero skips. Alembic
permanece em 0016, sem migration ou model alterado.

## Atualizacao Domain 13P - Integracao concreta

`create_delivery_preparation_service()` em
`app/services/delivery_preparation_composition.py` e o composition point
explicito. A factory recebe a Session do chamador e todas as politicas, cria
resolver, quatro guards de eligibility e DeliveryGuard sobre a mesma Session,
e cria o SnapshotBuilder sem Session. Nao abre transacao, nao faz commit e nao
le configuracao global.

O service agora chama as APIs concretas completas. Um unico `evaluated_at` do
banco atravessa resolver, eligibility, guard e builder. O snapshot final usa
as mesmas fontes tenant-scoped de destination, purpose, template e route.
`AlreadyPrepared` resolve novamente apenas o contexto canonico e compara todos
os bindings imutaveis antes de reutilizar a outbox; eligibility, guard e
builder nao sao reexecutados nesse caminho. Variables continuam fail-closed e
renderer, provider e envio permanecem ausentes.

## Atualizacao Domain 13Q - Rendering e components futuros

O contrato canonico esta em
`DELIVERY_TEMPLATE_RENDERING_AND_PROVIDER_COMPONENTS_DESIGN.md`. O pipeline
futuro separa VariableResolver stateful, TemplateRenderer puro e
ProviderTemplateComponentBuilder puro antes do SnapshotBuilder. Rendering
ocorrera somente depois de eligibility/guard positivos e antes da outbox.

O snapshot futuro preservara components resolvidos, rendering version,
provider template ID, recipient role, destination normalization version e
rendered components fingerprint. Variables nao serao persistidas em mapa
separado e `body`/`raw_payload` permanecerao nulos para provider template.
Esses bindings exigem schema foundation antes da integracao executavel.

## Atualizacao Domain 13S - VariableResolver concreto e isolado

O resolver concreto consome `DeliveryPreparationContext` sem altera-lo e usa
somente IDs ja resolvidos para consultar Workspace, Contact e Event no tenant.
Ele nao consulta ReminderJob ou OutboundMessage, nao faz lock, flush, commit ou
rollback e executa sob `Session.no_autoflush`.

O resultado ainda nao entra no SnapshotBuilder. Essa integracao permanece
reservada para Domain 13V, depois do renderer e component builder.

## Atualizacao Domain 13T - Renderer puro ainda desacoplado

O renderer consome apenas DTOs imutaveis e valores ja resolvidos. Ele nao
consulta contexto, models ou banco e nao altera o `DeliveryPreparationContext`.
O `DeliveryPreparationSnapshotBuilder` permanece funcionalmente inalterado e
nao recebe `RenderedTemplate` nesta sprint.

A composicao rendering/components/snapshot continua reservada para Domain 13V,
depois da foundation do component builder em Domain 13U.

## Atualizacao Domain 13U - Components provider-agnostic ainda desacoplados

O novo builder recebe somente o resultado frozen do renderer e uma identity
provider-facing tipada. Ele nao acessa `DeliveryPreparationContext`,
`PreparedOutboundSnapshot`, models ou Session e nao conhece destination,
provider account ou route.

O resultado contem components ordenados, bindings de template e rendered
fingerprint, mas ainda nao e copiado para snapshot/outbox. A validacao cruzada e
a compatibilidade `AlreadyPrepared` continuam reservadas para Domain 13V.

## Domain 13V — contexto e snapshot integrados

O contexto transporta sem inferência `recipient_role`, normalization version,
provider template ID, rendering version, variable schema e component definitions.
Legacy null nesses bindings falha fechado. O snapshot copia os components
ordenados e o rendered fingerprint produzidos pelo builder, preservando
`body`/`raw_payload` nulos e sem persistir o mapa resolvido de variáveis.

`AlreadyPrepared` exige coincidência dos bindings e valida o fingerprint contra
os components persistidos; divergência gera conflito sem reparo ou re-rendering.
