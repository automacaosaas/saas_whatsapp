# OPT_OUT_GUARD_DESIGN

## 1. Objetivo

Este documento define o desenho futuro do dominio de opt-out e do `OptOutGuard`. Opt-out registra uma manifestacao explicita de nao receber comunicacoes em determinado escopo. Ele deve existir antes de conectar `ReminderJob` ao outbox para que uma entrega futura possa ser bloqueada com decisao deterministica, auditavel e isolada por workspace.

Opt-out nao pode ser apenas `contact.opted_out = true`: um booleano perde a origem, o horario, o escopo, reentradas posteriores e a trilha de auditoria. O historico precisa ser append-only. Um consentimento `granted` tambem nunca pode ignorar um opt-out vigente.

Regra central: **opt-out vigente prevalece sobre consentimento concedido**.

## 2. Nao objetivos

Esta sprint nao implementa model, tabela, migration, service, guard, webhook, parser, comando `STOP`/`SAIR`, normalizacao de mensagens, resposta automatica, template, outbox, cancelamento de job, integracao Meta/WhatsApp, Delivery Eligibility ou producao.

## 3. Terminologia

- **opt-out**: pedido explicito para nao receber comunicacao em um canal, destination e escopo.
- **reentrada / resubscribe**: fato explicito que encerra o bloqueio apenas no mesmo escopo; nao recria consentimento.
- **consentimento**: fato auditavel de permissao ou revogacao tratado por `ConsentLog`.
- **revogacao de consentimento**: encerramento de uma permissao anterior; nao e sinonimo absoluto de opt-out.
- **channel**: canal da comunicacao, como `whatsapp` ou `email`.
- **destination**: destino concreto do canal, como telefone ou email.
- **scope**: categoria da comunicacao que o pedido cobre.
- **bloqueio**: decisao futura de nao permitir uma entrega naquele contexto.
- **decisao do guard**: conclusao estruturada e sem side effect sobre bloqueio.
- **append-only**: mudancas criam novos fatos; nao sobrescrevem fatos anteriores.
- **Delivery Eligibility**: futura composicao de todos os guardrails necessarios antes de criar ou reutilizar outbox.

## 4. Casos de uso previstos

1. Um paciente pede para nao receber mais mensagens.
2. Um contato bloqueia somente marketing e continua aceitando lembretes transacionais.
3. Um contato pede saida de todo o canal WhatsApp.
4. Um contato solicita reentrada posteriormente.
5. Uma clinica registra opt-out manualmente.
6. Um opt-out chega futuramente pelo webhook, com referencia de mensagem inbound.
7. A mesma destination existe em workspaces diferentes.
8. Um contact muda de destination sem transferir o bloqueio automaticamente.
9. Existe consentimento `granted`, mas opt-out posterior.
10. Existe opt-out antigo e novo consentimento posterior.
11. Ha opt-out sem consentimento anterior.
12. Ha multiplos opt-outs ou multiplas reentradas.
13. Ha reentrada sem opt-out anterior, preservada como fato auditavel.
14. Um webhook ou importacao e reenviado de forma duplicada.

## 5. Fronteiras do dominio

`ConsentLog` registra fatos de consentimento. O futuro `OptOutLog` registrara fatos de bloqueio e reentrada. O futuro `OptOutService` operara esse historico; o futuro `OptOutGuard` interpretara se um contexto esta bloqueado.

O scheduler nao decide opt-out. O outbox nao decide opt-out. O provider nao decide opt-out. `ReminderJob` nao consulta opt-out diretamente. No fluxo futuro, `DeliveryEligibility` combinara o resultado do guard com os demais checks antes de permitir a criacao ou reutilizacao de `OutboundMessage`.

Nenhum componente deste dominio deve apagar `ConsentLog`, alterar `ReminderJob`, criar outbox, chamar provider ou enviar confirmacao por conta propria.

## 6. Entidade futura: `OptOutLog`

O nome escolhido e `OptOutLog`. Ele segue o padrao de historico auditavel de `ConsentLog`, evita um booleano destrutivo e permite registrar opt-out, reentrada, origem e evidencia minimizada ao longo do tempo.

Campos conceituais propostos:

| Campo | Proposta e responsabilidade |
| --- | --- |
| `id` | Identificador tecnico. |
| `workspace_id` | Obrigatorio; faz parte de toda consulta e impede vazamento multi-tenant. |
| `contact_id` | Obrigatorio; deve pertencer ao mesmo workspace e nao substitui destination. |
| `channel` | Obrigatorio; usa inicialmente o conjunto ja adotado pelo projeto: `whatsapp`, `sms`, `email`, `voice`, `in_app`. |
| `destination` | Obrigatorio; destino concreto, parte do escopo e nunca prova de autorizacao. |
| `scope` | Obrigatorio; categoria de comunicacao afetada. |
| `action` | Obrigatorio: `opted_out` ou `resubscribed`. |
| `source` | Obrigatorio: `manual`, `webhook`, `user_message`, `import`, `api` ou `system`. |
| `source_reference` | Opcional; referencia minimizada de mensagem, importacao ou operacao administrativa. |
| `reason` | Opcional e minimizado; nao armazena informacao clinica. |
| `captured_at` | Obrigatorio; quando a manifestacao foi recebida. |
| `effective_at` | Obrigatorio; quando o fato passou a produzir efeito; service futuro deve usar `captured_at` como default explicito. |
| `metadata` | Opcional; somente dados necessarios para auditoria, sem payload bruto ou PII adicional. |
| `created_at` / `updated_at` | Timestamps tecnicos; `updated_at` nao torna o fato historico mutavel. |

Os timestamps devem ser UTC timezone-aware. O model futuro deve validar workspace, contato, channel, scope, action e source, mas esse documento nao cria enum, constraint ou coluna.

## 7. Escopo e multi-tenancy

Escopos iniciais propostos:

```text
all
transactional
reminder
marketing
```

`all` bloqueia todos os escopos no mesmo `workspace_id`/`contact_id`/`channel`/`destination`. Um opt-out de `marketing` nao bloqueia automaticamente `reminder`; um opt-out de `reminder` nao bloqueia automaticamente `transactional`.

Quando o escopo da entrega nao puder ser determinado com seguranca, um opt-out `all` sempre bloqueia. Um opt-out especifico nao deve ser ampliado silenciosamente para outra categoria. A politica final para escopo desconhecido ficara em `DeliveryEligibility`; a postura segura e tratar resultado sem contexto suficiente como `indeterminate`, nunca como autorizacao.

A mesma destination pode existir em workspaces diferentes. Opt-out no workspace A nao bloqueia automaticamente o workspace B. Bloqueio global entre empresas exigiria base legal, produto e arquitetura separados; nao faz parte deste dominio.

## 8. Semantica append-only

- `opted_out` cria um novo `OptOutLog`.
- `resubscribed` cria outro `OptOutLog` e nunca apaga o opt-out anterior.
- Novo pedido de saida cria outro registro.
- Consultas e resolucao de estado nao escrevem no banco.
- Correcoes administrativas futuras devem gerar trilha auditavel, nao update generico destrutivo.
- Duplicatas de webhook precisam ser idempotentes sem impedir manifestacoes legitimas distintas.

Reentrada encerra somente bloqueio no mesmo escopo. Uma reentrada em `marketing` nao reabre `reminder`; uma reentrada especifica nao remove, por inferencia, um opt-out `all` ainda vigente. Um novo `resubscribed` tambem nao equivale a novo consentimento `granted`.

## 9. Estados e precedencia temporal

Estado historico futuro:

```text
opted_out
resubscribed
unknown
```

Decisao futura do `OptOutGuard`:

```text
blocked
not_blocked
indeterminate
```

Regras de resolucao:

1. Considerar somente registros com `effective_at <= as_of`.
2. `as_of` deve permitir teste deterministico; nenhum relogio real deve ser necessario quando informado.
3. Ordenar de modo deterministico por `effective_at`, `captured_at`, `created_at` e `id`.
4. Opt-out posterior prevalece sobre reentrada anterior no mesmo escopo.
5. Reentrada posterior pode encerrar bloqueio somente no mesmo escopo.
6. Em empate temporal, `opted_out` prevalece de modo conservador.
7. Registros futuros sao ignorados.
8. Resolver estado jamais altera persistencia.

Para uma entrega de escopo especifico, o guard deve verificar primeiro um bloqueio `all` vigente e depois o historico do escopo exato. Um `resubscribed` em `all` nao desfaz um bloqueio especifico ainda vigente; um `resubscribed` especifico nao desfaz um bloqueio `all` ainda vigente.

`unknown` e `indeterminate` nao podem ser convertidos automaticamente em permissao de envio. A decisao final continua pertencendo a `DeliveryEligibility`.

## 10. Relacao com ConsentLog

Consentimento e opt-out sao fatos relacionados, mas diferentes. Consentimento descreve permissao ou revogacao de permissao; opt-out descreve bloqueio explicito de comunicacao. Nenhum deles altera ou apaga o historico do outro.

| Consentimento | Opt-out | Interpretacao futura |
| --- | --- | --- |
| `granted` | `unknown` | ainda depende dos demais guardrails; nao ha autorizacao automatica. |
| `granted` | `opted_out` | bloqueado. |
| `revoked` | `unknown` | nao elegivel quando consentimento for exigido. |
| `expired` | `unknown` | nao elegivel quando consentimento for exigido. |
| `unknown` | `unknown` | indeterminado, nao autorizado por inferencia. |
| `granted` | `resubscribed` | exige consentimento vigente e demais checks. |
| `revoked` | `resubscribed` | reentrada nao recria consentimento. |

## 11. Relacao com ReminderJob, outbox e provider

`ReminderJob` continuara representando execucao futura, nao permissao de entrega. Ele nao deve conter logica de opt-out, consultar banco para bloqueio nem mudar de status nesta sprint. Futuramente `DeliveryEligibility` podera registrar reason codes como `blocked_by_opt_out` ou `ineligible` sem apagar o job.

Outbox so deve nascer ou ser reutilizada depois de avaliacao explicita. Retries nao podem ignorar opt-out recente; uma outbox pendente podera exigir reavaliacao antes de envio real. Provider nunca deve receber mensagem bloqueada e nao deve interpretar opt-out por conta propria.

## 12. Webhook futuro e idempotencia

Uma sprint futura podera reconhecer mensagens como `STOP`, `SAIR`, `PARAR`, `CANCELAR`, `NAO QUERO MAIS`, `START` e `VOLTAR`, incluindo caixa, pontuacao, idioma, frases ambiguas e comandos em texto maior. Essa interpretacao nao existe agora: parser e webhook legados permanecem inalterados.

O registro futuro vindo de webhook deve usar idempotencia por contexto, por exemplo `workspace_id`, provider, `provider_message_id` e `action`. A estrategia precisa distinguir retry duplicado de uma nova manifestacao legitima. Importacoes repetidas, concorrencia e `source_reference` duplicada tambem exigem desenho proprio antes de constraints ou migrations.

Assinatura de webhook, auditoria, minimizacao do payload e resposta de confirmacao sao requisitos futuros; a resposta nao deve ser enviada antes de a seguranca e a politica de produto estarem definidas.

## 13. Interfaces conceituais futuras

`OptOutService` devera separar operacao de historico da decisao de bloqueio. Operacoes previstas:

```text
register_opt_out()
register_resubscription()
get_opt_out_log_by_id()
get_opt_out_log_for_workspace()
list_opt_out_history()
get_latest_opt_out_log()
resolve_opt_out_state()
```

Cada operacao deve validar workspace e contact, respeitar channel/destination/scope, preservar historico e aceitar `as_of` quando aplicavel. Nenhuma deve criar outbox, alterar job ou chamar provider.

`OptOutGuard` recebera contexto explicito de entrega e retornara decisao estruturada sem side effect:

```text
decision
reason_code
workspace_id
contact_id
channel
destination
scope
evaluated_at
matched_opt_out_log_id
```

Reason codes previstos:

```text
active_opt_out
global_opt_out
scope_opt_out
no_matching_opt_out
resubscribed
unknown_state
invalid_scope
cross_workspace_mismatch
```

O guard nao substitui `ConsentGuard`, `TemplateGuard`, `ChannelPolicy` ou `DeliveryEligibility`.

## 14. Delivery Eligibility futura

`DeliveryEligibility` devera combinar resultados de `ConsentGuard`, `OptOutGuard`, `TemplateGuard`, `ChannelPolicy`, `EnvironmentPolicy` e `RecipientPolicy`. Somente todos os checks obrigatorios aprovados poderao permitir uma entrega candidata a outbox.

Mesmo uma decisao elegivel nao chama provider, nao confirma entrega, nao substitui outbox, idempotencia, lock ou retry seguro.

## 15. LGPD, seguranca e producao

O dominio deve minimizar dados, registrar finalidade, proteger destination, controlar retencao e permitir futura exclusao ou anonimização quando aplicavel. Nao deve armazenar payload completo, conteudo clinico em metadata, telefone completo em logs tecnicos, credenciais ou dados reais em testes.

A existencia de `OptOutLog` nao declara conformidade juridica. Revisao juridica, politica interna, RBAC por workspace, estrategia de retencao e controles operacionais continuam necessarios.

Checklist futuro antes de trafego real:

- assinatura Meta e idempotencia de webhook;
- opt-out imediato e auditavel;
- isolamento por workspace e RBAC;
- protecao de PII, retencao e minimizacao;
- normalizacao segura e testes de concorrencia/carga;
- staging, numeros controlados, metricas, alertas e fallback;
- templates aprovados e confirmacoes de opt-out definidas;
- garantia de nao enviar apos bloqueio.

Nenhum item desta lista esta concluido por esta sprint.

## 16. Plano incremental

### Domain 7A - Opt-out domain and guard design

Somente documentacao e decisoes arquiteturais.

### Domain 7B - OptOutLog model foundation

Model, migration, constraints, indices, relacionamentos e testes de model; sem integracao.

### Domain 7C - OptOutService foundation

Registro de opt-out/reentrada, consultas, historico e resolucao; sem integracao de envio.

### Domain 7D - Opt-out compatibility and safety tests

Protecao do legado, jobs, outbox, provider, isolamento e append-only.

### Domain 7E - OptOutGuard foundation

Somente apos model, service e safety tests. Service e guard permanecem separados: o service opera fatos historicos; o guard produz decisao de bloqueio.

## 17. Decisoes adiadas

Permanecem pendentes: lista completa de palavras e idiomas, taxonomia definitiva de scopes, regras juridicas por pais, confirmacao automatica, comandos de reentrada, mudanca automatica de jobs, reavaliacao de outbox existente, Meta, templates, bloqueio global entre workspaces, painel administrativo, retencao definitiva, campanhas e normalizacao completa de telefones.

## 18. Limites desta sprint

Nao ha implementacao de `OptOutLog`, `OptOutService` ou `OptOutGuard`. Nao ha novo teste, migration, model, service, endpoint, configuracao, outbox ou chamada Meta/WhatsApp. WhatsApp real continua desligado, e o sistema nao esta pronto para producao ou conformidade LGPD por causa deste documento.

## 19. Atualizacao Domain 7B - OptOutLog model foundation

`OptOutLog` foi implementado como fundacao de persistencia append-only na tabela `opt_out_logs`, criada pela migration `0012_opt_out_log_foundation`.

O model possui workspace, contact, channel, destination, scope, action, source, referencias auditaveis, timestamps e metadata opcional. Checks limitam canais, scopes, actions, sources e destination vazia. Nao existe unique constraint que bloqueie fatos repetidos legitimos.

Relacionamentos bidirecionais foram adicionados a `Workspace` e `Contact`, sem cascade destrutivo. O banco garante as FKs individualmente; a validacao de que contact pertence ao workspace ficara no futuro `OptOutService`.

A fundacao nao resolve estado atual, nao aplica bloqueio, nao altera job, nao cria outbox e nao chama provider. `OptOutService` e `OptOutGuard` ainda nao existem.

Proxima etapa recomendada: `Domain 7C - OptOutService foundation`.

## 20. Atualizacao Domain 7C - OptOutService foundation

`OptOutService` foi implementado para operar somente fatos historicos de `OptOutLog`. A API inclui `register_opt_out()`, `register_resubscription()`, consultas por ID e workspace, listagem do historico, consulta do ultimo fato e `resolve_opt_out_state()`.

O service valida workspace, contact e pertencimento ao workspace, channel, destination, scope, source, limites de referencia/reason e metadata. Registros sao append-only; destination recebe apenas trim externo; timestamps usam UTC, e `effective_at` recebe o valor de `captured_at` quando omitido.

A resolucao e por escopo exato, respeita `as_of`, ignora fatos futuros e favorece `opted_out` em empate de `effective_at`. `scope="all"` continua sendo um escopo proprio nesta camada e ainda nao produz decisao de bloqueio para outros scopes.

## 21. Atualizacao Domain 7D - Opt-out compatibility and safety tests

`app/tests/test_opt_out_safety.py` confirma que `OptOutService` permanece uma camada de fatos e consultas. Os 14 cenarios verificam compatibilidade com webhook, parser e scheduler existentes, independencia de `ConsentLog`, `ReminderJob`, outbox e provider, e ausencia de metodos de decisao ou envio.

Os testes tambem preservam append-only, isolamento por workspace, `as_of`, escopo exato e desempate conservador. `all` nao bloqueia outros scopes nesta etapa, e reentrada nao recria consentimento. O proximo passo de bloqueio continua sendo um `OptOutGuard` explicito, mas a proxima sprint de dominio recomendada e `Domain 8A - Template approval and Template Guard design`.

## 22. Atualizacao Domain 8A - Template approval and Template Guard design

`docs/TEMPLATE_GUARD_DESIGN.md` define que aprovacao de template e uma decisao independente de opt-out. Um template potencialmente elegivel nao ignora `OptOutLog`, e reentrada nao aprova template. Os guardrails serao compostos somente mais tarde por `DeliveryEligibility`.

Nao houve integracao com webhook, jobs, outbox ou provider. Proxima etapa recomendada: `Domain 8B - MessageTemplate model foundation`.

## 23. Atualizacao Domain 9A - OptOutGuard foundation

`OptOutGuard` foi criado como camada read-only sobre `OptOutService`. O contexto imutavel exige workspace, contact, channel, destination, scope e `evaluated_at` timezone-aware. O resultado imutavel expõe somente decisao, reason code, instante e estados enumerados dos escopos, sem destination, referencias, reason livre ou historico.

Para um scope especifico, o guard consulta o mesmo instante nos scopes exato e `all`. Qualquer `opted_out` aplicavel retorna `blocked`; depois, uma reentrada do escopo exato ou global retorna `not_blocked`; ausencia normal de historico retorna `no_active_opt_out`. O scope `all` nao e consultado duas vezes quando ele ja e o scope solicitado.

O guard nao registra fatos, nao reordena historico, nao consulta consentimento, nao interpreta comandos de usuario, nao altera jobs/outbox e nao chama provider. `not_blocked` nao e Delivery Eligibility. Proxima etapa recomendada: `Domain 9B - OptOutGuard compatibility and safety tests`.

## 24. Atualizacao Domain 9B - OptOutGuard compatibility and safety tests

`app/tests/test_opt_out_guard_safety.py` comprova a fronteira operacional do guard. A suite testa scopes especificos e `all`, qualquer `opted_out` prevalecendo sobre reentrada em outro scope, o mesmo instante temporal nas leituras e empate conservador preservado pelo service.

O resultado continua minimizado e imutavel. Nenhuma avaliacao cria ou altera OptOutLog, ConsentLog, rule, job, outbox ou reminder; tambem nao consulta consentimento, template ou provider. `blocked` e somente informativo e `not_blocked` nao e autorizacao de entrega. Proxima etapa recomendada: `Domain 10A - ConsentGuard foundation`.
