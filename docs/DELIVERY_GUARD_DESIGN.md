# Delivery Guard design

## Domain 13Z — cadeia integrada no preparation

`DeliveryGuard`, `DestinationGuard` e `ProviderCapabilityGuard` agora formam
uma cadeia fail-closed antes do rendering. O primeiro mantém suas verificações
operacionais persistidas; os dois seguintes consomem evidências injetadas e
frescas vinculadas ao mesmo `evaluated_at`. Nenhum deles autoriza send-time.

## Domain 13Y — ProviderCapabilityGuard foundation isolada

`ProviderCapabilityGuard` agora existe como componente puro, sem `Session`,
queries, cache, clock, rede ou efeitos externos. Ele avalia binding estrutural,
capability/readiness, kill switch, feature flags, rate state e freshness por
fase com evidência tenant-scoped injetada.

Ainda não há integração: `DeliveryGuard` e `DestinationGuard` permanecem
inalterados. A futura ordem de preparation continua `DeliveryGuard ->
DestinationGuard -> ProviderCapabilityGuard -> rendering`. Um `passed` em
preparation não autoriza send-time.

## Domain 13X — DestinationGuard foundation isolada

`DestinationGuard` agora existe como componente puro, sem `Session`, queries,
clock, rede ou efeitos externos. Ele usa contexto/evidência frozen e decisões
fail-closed para destination, versão de normalização, channel, environment,
tenant scope, freshness e bindings recipient/snapshot/outbox.

Ainda não há integração: o `DeliveryGuard` atual permanece inalterado. A ordem
futura continua `DeliveryGuard -> DestinationGuard -> ProviderCapabilityGuard
-> rendering`. Um `passed` em preparation não autoriza send-time.

## Domain 13W — DestinationGuard e ProviderCapabilityGuard

O contrato canônico está em
`docs/DESTINATION_AND_PROVIDER_CAPABILITY_GUARDS_DESIGN.md`. Preparation-time
valida estrutura relativamente estável antes do rendering; send-time revalida
estado operacional atual imediatamente antes do provider. Ambos usam
`passed`, `blocked` e `indeterminate`, com precedência
`blocked > indeterminate > passed` e freshness explícita.

O schema `0017` já contém bindings suficientes para foundations puras dos dois
guards. Readiness, kill switch, rate state e capability version permanecem
evidências temporais injetadas, nunca autorização eterna da outbox. Schema gap
bloqueador: não.

## 1. Objetivo

Definir formalmente o futuro `DeliveryGuard`, componente estritamente read-only que avalia se um candidato ja considerado elegivel pode tentar avancar para uma etapa transacional de preparacao de entrega.

Fluxo conceitual futuro:

```text
ReminderJob pronto
-> DeliveryEligibilityService
-> DeliveryGuard
-> orquestracao transacional
-> claim ou lock atomico
-> criacao idempotente de OutboundMessage
-> dispatcher
-> provider
```

`passed` significara apenas que as condicoes operacionais observaveis nao apresentaram bloqueio no instante avaliado. Nao significara reserva do job, autorizacao de envio, outbox criada, provider chamado ou mensagem entregue.

## 2. Problema que o componente resolve

`DeliveryEligibilityService` resolve politica e conformidade por meio de opt-out, consentimento, Channel Policy e template. Ainda falta uma fronteira separada para observar seguranca operacional:

- job correto e tenant-scoped;
- status processavel;
- horario atingido;
- tentativas disponiveis;
- elegibilidade positiva e recente;
- ausencia observavel de lock conflitante;
- ausencia observavel de outbox conflitante;
- consistencia de ambiente, canal, destination e rota;
- disponibilidade das politicas operacionais obrigatorias.

Sem essa fronteira, uma eligibility positiva poderia ser confundida com permissao para criar outbox ou chamar provider.

## 3. Contexto atual

O repositorio possui `ReminderJob`, `ReminderJobService`, `OutboundMessage`, retry legado da outbox, guards de dominio e `DeliveryEligibilityService`. Esses elementos ainda nao formam um pipeline operacional unico.

Fatos confirmados no codigo:

- o scheduler atual processa somente `Reminder` legado;
- `ReminderJob` vencido permanece ignorado pelo scheduler;
- `ReminderJobService` grava e consulta metadata, mas nao executa job;
- `mark_job_locked()` nao e claim atomico;
- `OutboundMessage` pertence ao fluxo legado por `user_id` e `reminder_id`;
- `ReminderJob.outbound_message_id` existe, mas `OutboundMessage` nao possui `workspace_id` nem `reminder_job_id`;
- jobs e outbox possuem chaves idempotentes unicas independentes, sem contrato canonico entre elas;
- producao e envio real continuam desabilitados por padrao.

## 4. Escopo

Este design define:

- nome, API conceitual, contexto e resultado;
- evidencias necessarias;
- decisions e reason codes;
- verificacoes do nucleo e verificacoes futuras;
- estado atual do schema e lacunas;
- comportamento fail-closed;
- fronteiras com eligibility, jobs, outbox, locks e provider;
- riscos de concorrencia e a futura transacao;
- sequencia segura de implementacao.

## 5. Nao objetivos

Esta sprint nao implementa guard, model, migration, endpoint, scheduler, dispatcher, provider, claim, lock, lease, retry, outbox ou envio. Tambem nao altera `DeliveryEligibilityService`, o fluxo legado ou flags de producao.

O futuro `DeliveryGuard` nao sera responsavel por:

- adquirir ou renovar lock;
- criar lease;
- reservar job;
- alterar status;
- incrementar tentativa;
- criar ou alterar outbox;
- executar retry;
- chamar provider;
- enviar mensagem;
- executar `flush`, `commit` ou `rollback`.

## 6. Terminologia

- **Eligibility**: decisao de politica e conformidade produzida pela Domain 12.
- **Delivery Guard**: avaliacao operacional read-only imediatamente anterior a uma tentativa transacional.
- **Claim**: reserva atomica de um job por uma operacao concorrente.
- **Lock**: estado de exclusao mutavel; metadata isolada nao prova exclusividade.
- **Lease**: lock com owner, validade e expiracao verificaveis.
- **Outbox**: intencao persistida e idempotente de entrega.
- **Dispatcher**: consumidor de outbox que tenta chamar um provider.
- **TOCTOU**: mudanca de estado entre a leitura do guard e o uso transacional.
- **Destination**: endereco normalizado do canal; e dado pessoal e nao aparece no resultado.

## 7. Responsabilidades

O `DeliveryGuard` devera:

1. validar um contexto interno imutavel;
2. carregar o job somente por `workspace_id + reminder_job_id`;
3. observar o estado operacional disponivel;
4. validar a evidencia de eligibility da mesma operacao;
5. avaliar todos os checks seguros sem short-circuit normal;
6. compor uma decisao fechada e deterministica;
7. retornar somente diagnostico minimizado.

Ele nao executara a decisao. `passed` apenas permite ao chamador tentar a futura etapa transacional.

## 8. Fronteiras arquiteturais

```text
DeliveryEligibilityService
-> avalia consentimento, opt-out, canal e template
```

```text
DeliveryGuard
-> avalia seguranca operacional observavel
```

```text
futuro DeliveryPreparationService
-> inicia transacao
-> adquire claim ou lease
-> revalida condicoes criticas
-> cria ou reutiliza outbox idempotentemente
-> atualiza o job
```

```text
OutboundMessage
-> registra intencao persistida de envio
```

```text
Dispatcher
-> consome outbox e chama provider
```

O nome recomendado para a futura operacao mutavel e `DeliveryPreparationService`, porque descreve a preparacao transacional sem confundir com envio ou com um manager generico. Essa classe ainda nao deve ser criada.

## 9. Estado atual do schema

### 9.1 ReminderJob

| Grupo | Estado real |
| --- | --- |
| Identidade | `id`, `workspace_id`, `event_id`, `notification_recipient_id`, `reminder_rule_id` |
| Execucao | `status`, `channel`, `scheduled_for` |
| Lock | `locked_at`, `locked_by`, ambos opcionais |
| Tentativas | `attempt_count`, `max_attempts`, `last_attempt_at`, `next_attempt_at`, todos opcionais |
| Outbox | `outbound_message_id` opcional com FK para `outbound_messages.id` |
| Idempotencia | `idempotency_key` obrigatoria com indice unico global |
| Politica | `template_key` e flags opcionais de requisitos |
| Encerramento | `cancelled_reason`, `failure_reason` |
| Tempo | `created_at`, `updated_at` |

Estados aceitos: `pending`, `locked`, `ready`, `sent_to_outbox`, `sent`, `skipped`, `cancelled`, `failed` e `expired`.

Canais aceitos: `whatsapp`, `sms`, `email`, `voice` e `in_app`.

Ha indices por workspace, relacionamentos, status, horario, proxima tentativa e uma composicao `workspace_id + status + scheduled_for`. Nao ha `lock_expires_at`, lease token, versionamento otimista, environment, destination, provider ou route.

### 9.2 OutboundMessage

| Grupo | Estado real |
| --- | --- |
| Identidade | `id`, `user_id`, `reminder_id` opcional |
| Destino | `phone_number`, `channel` |
| Conteudo | `message_type`, body e campos de template |
| Estado | `status` sem check constraint de dominio |
| Tentativas | `attempt_count` obrigatorio default 0, `max_attempts` obrigatorio default 3, `next_attempt_at` obrigatorio |
| Falha/provider | `last_error`, `provider_message_id`, `raw_payload` |
| Idempotencia | `idempotency_key` obrigatoria com indice unico global |
| Tempo | `created_at`, `updated_at` |

O service usa `pending`, `sending`, `sent`, `failed` e `cancelled`. A tabela nao possui `workspace_id`, `reminder_job_id`, environment, provider, provider account ou route. O vinculo disponivel e somente `ReminderJob.outbound_message_id -> OutboundMessage.id`.

### 9.3 Scheduler e fluxo legado

- `SchedulerService.process_due_reminders()` lista `Reminder` legado vencido.
- Ele cria ou reutiliza outbox com chave `reminder:{reminder_id}:due`.
- Ele marca `sending`, chama `WhatsAppService`, marca `sent` ou `failed` e atualiza o `Reminder` legado.
- Retry usa outbox `pending` ou `failed`, `attempt_count < max_attempts` e `next_attempt_at <= now`.
- Registros `sending` antigos sao recuperados conservadoramente como `failed`.
- O scheduler em processo nao implementa claim distribuido para multiplas instancias.
- Nenhum caminho do scheduler processa `ReminderJob`.

### 9.4 Lacunas operacionais

| Necessidade operacional | Existe hoje? | Fonte atual | Confiavel para producao? | Requer mudanca futura? |
| --- | ---: | --- | ---: | ---: |
| estado executavel do job | Parcial | `ReminderJob.status` | Nao; transicoes nao estao formalizadas | Sim |
| job vencido ou ainda nao devido | Sim | `scheduled_for` | Parcial; sem claim/snapshot | Sim |
| job terminal | Parcial | catalogo de status | Nao para `failed`/`ready` | Sim |
| tentativas | Parcial | campos opcionais do job | Nao | Sim |
| limite de tentativas | Parcial | `max_attempts` opcional | Nao | Sim |
| lock | Metadata | `locked_at`, `locked_by` | Nao | Sim |
| lease | Nao | ausente | Nao | Sim |
| owner do lock | Parcial | `locked_by` | Nao; sem claim atomico | Sim |
| expiracao do lock | Nao | ausente | Nao | Sim |
| idempotency key | Sim | unique em jobs e outbox | Parcial; namespaces desconectados | Sim |
| vinculo job -> outbox | Parcial | FK no job | Nao; outbox nao referencia job/workspace | Sim |
| outbox existente | Parcial | FK opcional e busca por chave legado | Nao para job sem link | Sim |
| outbox terminal | Parcial | status do service | Nao; sem constraint e tenant scope | Sim |
| provider configurado | Parcial | settings globais do WhatsApp | Nao para rota tenant-scoped | Sim |
| destination validada | Parcial | recipient/outbox armazenam string | Nao | Sim |
| environment | Parcial | eligibility/template/policy | Nao no job/outbox | Sim |
| numero autorizado | Nao | ausente | Nao | Sim |
| janela de entrega | Parcial legado | plano do `ReminderService` | Nao no fluxo de jobs | Sim |
| frequencia | Nao | ausente | Nao | Sim |
| rate limit | Nao | ausente | Nao | Sim |

## 10. Modelo conceitual

Nome oficial: `DeliveryGuard`.

Justificativa: os guards reais do repositorio usam nomes como `ConsentGuard`, `OptOutGuard`, `TemplateGuard` e `ChannelPolicyGuard`. Adicionar `Service` quebraria essa convencao e confundiria o componente com uma camada mutavel.

API conceitual unica:

```python
DeliveryGuard.evaluate(
    context: DeliveryGuardContext,
) -> DeliveryGuardResult
```

Nao havera metodo `send`, `prepare`, `claim`, `lock`, `create_outbox` ou equivalente.

## 11. Contexto canonico

`DeliveryGuardContext` devera ser dataclass imutavel e exclusivamente interna.

| Campo | Obrigatorio | Origem | Regra |
| --- | ---: | --- | --- |
| `workspace_id` | Sim | candidato canonico do orquestrador | inteiro positivo |
| `reminder_job_id` | Sim | candidato canonico | inteiro positivo |
| `evaluated_at` | Sim | resolvido uma vez pelo orquestrador | UTC, timezone-aware |
| `environment` | Sim | configuracao operacional aprovada | valor fechado e exato |
| `channel` | Sim | job/candidato canonico | valor concreto, sem wildcard |
| `destination` | Sim | recipient resolvido | normalizada uma vez; nao sai no resultado |
| `purpose` | Sim | classificacao aprovada da eligibility | valor concreto aprovado |
| `provider_route` | Sim | resolucao operacional futura | identificador interno, nao credencial |
| `eligibility_evidence` | Sim | mesma operacao | resultado tipado e binding interno |

`event_id`, `notification_recipient_id`, `reminder_rule_id` e identidade do template devem ser carregados do job e dos relacionamentos tenant-scoped. Se forem duplicados no contexto para evitar queries, a implementacao devera comparar igualdade exata; divergencia nunca pode ser positiva.

O contexto nao aceita objetos ORM completos, sessao, provider client, credenciais, payload, conteudo ou booleano `eligible` solto.

## 12. Evidencia de elegibilidade

A abordagem inicial escolhida e um envelope imutavel em memoria, produzido na mesma operacao por um futuro orquestrador:

```text
DeliveryEligibilityEvidence
- result: DeliveryEligibilityResult
- canonical dimensions usadas na avaliacao
- produced_at/evaluated_at
```

O envelope nao sera persistido nesta fase e nao sera aceito de API publica. O orquestrador construira `DeliveryEligibilityContext` e `DeliveryGuardContext` a partir de uma unica origem canonica.

O guard validara pelo menos:

- tipo exato de `DeliveryEligibilityResult`;
- `decision` e reason codes coerentes;
- mesmo workspace, channel, purpose, environment e instante;
- destination normalizada ligada ao mesmo candidato dentro do envelope;
- identidade de template/rota quando essa informacao estiver disponivel no contrato futuro;
- freshness aprovada.

O resultado atual da Domain 12 nao carrega destination, template key, provider ou provider account completos. Portanto, um binding forte para essas dimensoes ainda nao existe. A Domain 12 nao sera alterada nesta sprint; a lacuna deve ser fechada no contrato do futuro orquestrador antes do core do guard.

## 13. Decisoes

Conjunto fechado:

```text
passed
blocked
indeterminate
```

- `passed`: todos os checks obrigatorios suportados retornaram positivo. Permite apenas tentar a transacao futura.
- `blocked`: existe bloqueio operacional explicito e confiavel.
- `indeterminate`: nao existe bloqueio explicito, mas faltam dados ou confiabilidade para concluir.

`passed` nunca significa `authorized`, `sent`, `delivered`, `locked` ou `outbox_created`.

## 14. Reason codes

Catalogo inicial proposto:

### Positivo

```text
all_operational_checks_passed
```

### Bloqueios explicitos

```text
eligibility_not_eligible
job_not_due
job_status_not_processable
job_terminal
job_cancelled
attempt_limit_reached
retry_not_due
job_locked
outbox_already_linked
outbox_conflict
environment_mismatch
channel_mismatch
destination_mismatch
provider_route_unavailable
destination_not_allowed
delivery_window_closed
frequency_limit_reached
rate_limit_reached
```

### Indeterminacoes

```text
eligibility_indeterminate
eligibility_stale
eligibility_context_mismatch
job_not_found_or_out_of_scope
job_state_indeterminate
attempt_state_indeterminate
lock_state_indeterminate
outbox_state_indeterminate
environment_indeterminate
destination_validation_unavailable
provider_capability_unknown
delivery_window_unknown
frequency_policy_unknown
rate_limit_unknown
dependency_unavailable
```

O resultado deve preservar todos os reasons conhecidos, sem detalhes sensiveis. `primary_reason` segue uma ordem canonica documentada na secao 29.

## 15. Verificacoes obrigatorias

| Verificacao | Primeira versao? | Fonte | Positivo | Bloqueio | Indeterminacao | Novo schema? |
| --- | ---: | --- | --- | --- | --- | ---: |
| eligibility positiva | Sim | evidence/result | `eligible` valido | `not_eligible` | resultado invalido/incerto | Nao |
| eligibility fresca | Sim | timestamps + politica | idade aprovada | - | stale/futuro/politica ausente | Contrato/config |
| job no workspace | Sim | query tenant-scoped | encontrado | - | ausente ou fora do escopo | Nao |
| estado processavel | Sim | job status | `pending` | terminal/cancelado/nao processavel | status incoerente | Contrato |
| horario atingido | Sim | `scheduled_for` | `<= evaluated_at` | futuro | timestamp invalido | Nao |
| tentativas | Sim | campos do job | abaixo do limite | limite atingido | campos nulos/incoerentes | Sim |
| outbox conflitante | Sim | binding job/outbox | ausencia comprovada | existente | ausencia nao comprovavel | Sim |
| lock ativo | Sim | lease futuro | ausente/expirado | ativo | metadata sem expiracao | Sim |
| environment consistente | Sim | snapshot operacional | igual | divergente | ausente | Sim |
| channel consistente | Sim | job/recipient/evidence | igual | divergente | dado invalido | Nao |
| destination consistente | Sim | recipient/evidence | igual e validada | divergente | validacao ausente | Contrato/service |
| provider route conhecida | Sim | route futura | conhecida | indisponivel | nao resolvida | Sim |
| provider disponivel | Futuro dedicado | capability source | disponivel | indisponivel | desconhecido | Sim |
| numero permitido | Futuro dedicado | allowlist/policy | permitido | negado | policy ausente | Sim |
| delivery window | Futuro dedicado | policy temporal | aberta | fechada | policy ausente | Sim |
| frequency policy | Futuro dedicado | agregados/policy | dentro | excedida | indisponivel | Sim |
| rate limit | Futuro dedicado | contador/provider | dentro | excedido | indisponivel | Sim |

Dependencia obrigatoria ausente nunca produz positivo.

## 16. Estado do ReminderJob

| Estado atual | Delivery Guard | Motivo |
| --- | --- | --- |
| `pending` | Pode prosseguir nos demais checks | unico estado consultado hoje como due pelo service |
| `locked` | `blocked` ou `indeterminate` | bloqueado se lock ativo confiavel; hoje falta expiracao |
| `ready` | `indeterminate` na primeira foundation | sem contrato que prove freshness ou origem do ready |
| `sent_to_outbox` | `blocked` | preparacao ja ocorreu ou esta inconsistente |
| `sent` | `blocked` terminal | entrega encerrada |
| `skipped` | `blocked` terminal | execucao encerrada sem envio |
| `cancelled` | `blocked` terminal | cancelamento explicito |
| `failed` | `blocked` se limite atingido; senao `indeterminate` | recuperabilidade nao e formalizada no job |
| `expired` | `blocked` terminal | janela util encerrada |

Job inexistente e job de outro workspace usam o mesmo reason minimizado `job_not_found_or_out_of_scope`, evitando vazamento de existencia entre tenants.

## 17. Elegibilidade e freshness

Somente `DeliveryEligibilityDecision.ELIGIBLE` com contrato valido pode contribuir positivamente. `NOT_ELIGIBLE` bloqueia. `INDETERMINATE`, tipo invalido ou contexto divergente nao passam.

Freshness usa o mesmo `evaluated_at` do fluxo. A idade maxima devera ser configuracao aprovada e explicita; nenhum valor arbitrario de producao sera embutido no design. Enquanto a politica nao existir, o check e `indeterminate`.

Regras:

- timestamp naive: erro de validacao;
- resultado no futuro: erro de validacao ou indeterminate fail-closed conforme taxonomia final;
- idade acima do limite: `indeterminate/eligibility_stale`;
- idade impossivel de calcular: `indeterminate`;
- eligibility antiga nunca produz `passed`.

## 18. Idempotencia

Existem duas chaves unicas hoje:

- job: baseada em workspace, event, rule, recipient e horario;
- outbox legado: `reminder:{reminder_id}:due`.

Nao existe contrato de chave da outbox para `ReminderJob`. O guard pode observar chaves, mas nao cria chave persistida e nao garante idempotencia.

A futura transacao deve definir uma chave canonica de preparacao derivada do job, aplicar unique constraint adequada, tratar conflito como reutilizacao segura ou bloqueio e vincular a outbox ao workspace/job. A checagem read-only anterior nao substitui essa constraint.

## 19. Outbox existente

Se `ReminderJob.outbound_message_id` aponta para uma outbox valida, a preparacao de nova outbox deve ser `blocked/outbox_already_linked`. O dispatcher ou fluxo de retry trata essa outbox; o guard nao a envia nem altera.

Se a FK esta nula, o guard atual nao consegue provar ausencia de outra outbox do mesmo job, porque `OutboundMessage` nao possui `reminder_job_id` nem `workspace_id`, e nao existe chave canonica job->outbox. Logo, a primeira implementacao segura retornaria `indeterminate/outbox_state_indeterminate`.

Essa lacuna impede um `passed` operacional util e precisa de foundation anterior ao core.

## 20. Locks e leases

`locked_at` e `locked_by` sao apenas metadata opcional. Nao ha expiracao, token, version, update condicional ou prova de ownership.

Regras atuais possiveis:

- status `locked`: nao passa;
- metadata parcial ou contraditoria: `indeterminate`;
- metadata ausente: somente "nenhum lock observado", nunca exclusividade;
- lock expirado: nao pode ser determinado pelo schema atual.

Regra arquitetural obrigatoria:

> Verificar que um lock esta ausente nao equivale a adquirir o lock.

Uma lease futura precisa de owner, instante de aquisicao, expiracao verificavel e claim atomico. Mesmo lease observada como expirada apenas permite tentar o claim transacional.

## 21. Tentativas e retries

No job, `attempt_count` e `max_attempts` sao opcionais. Isso nao permite assumir zero e um default silencioso.

Semantica futura:

- valores inteiros nao negativos e limite positivo;
- `attempt_count < max_attempts`: positivo;
- `attempt_count >= max_attempts`: bloqueado;
- `next_attempt_at > evaluated_at`: bloqueado por retry ainda nao devido;
- campos ausentes, negativos ou contraditorios: indeterminate;
- incrementar tentativa pertence a transacao/dispatcher, nunca ao guard.

O retry atual da outbox legado permanece independente.

## 22. Environment

Eligibility, templates e Channel Policy usam `development`, `staging` ou `production`, mas `ReminderJob` e `OutboundMessage` nao persistem environment.

O guard nao pode confiar apenas em settings globais quando a rota e tenant-scoped. A futura preparacao precisa de snapshot ou referencia operacional imutavel que permita comparar job/candidato, eligibility, template, route e ambiente de execucao.

Divergencia explicita bloqueia. Ausencia de fonte confiavel e indeterminate. `production` nao habilita envio por si so e o kill switch continua soberano.

## 23. Destination

`NotificationRecipient.destination` e opcional; `OutboundMessage.phone_number` e obrigatorio no legado. Nao ha validacao tecnica tenant-scoped compartilhada.

O guard futuro deve receber destination normalizada a partir do recipient correto, comparar com a evidencia de eligibility e consultar uma validacao dedicada. Ele nao deve:

- inferir destination por outro workspace;
- usar fallback global;
- registrar destination em result, log ou metrica;
- considerar string preenchida como destination autorizada.

Destination validation exige foundation propria.

## 24. Provider capability

`WhatsAppService` valida configuracao global e kill switch no momento da chamada, mas isso nao representa capability tenant-scoped nem rota preparada para todos os canais.

Provider capability deve ser componente futuro dedicado, capaz de informar provider/route, conta, canal, ambiente e disponibilidade sem expor segredo. Ausencia dessa fonte e `indeterminate`; provider explicitamente indisponivel e `blocked`.

## 25. Numeros e rotas permitidas

Allowlist de numeros, sandbox/staging numbers e rotas aprovadas nao existem como dominio persistido. Esse controle nao deve ser embutido no `DeliveryGuard` como string hardcoded.

Uma futura `AllowedDestinationPolicy` ou `ProviderRoutePolicy` deve ser tenant-scoped, environment-scoped e fail-closed. Credenciais e numeros completos nao aparecem no resultado.

## 26. Delivery windows

O fluxo legado calcula janela do WhatsApp no planejamento do `Reminder`, mas nao existe politica generica de delivery window para `ReminderJob`.

Quiet hours, janela util do evento, janela de template e janela do provider exigem design proprio. Sem politica obrigatoria disponivel, a verificacao e `indeterminate`; janela explicitamente fechada bloqueia.

## 27. Frequencia e rate limits

Nao ha `FrequencyGuard`, contador tenant-scoped, limite por contato, limite por rota ou quota de provider no dominio novo.

Esses controles devem permanecer componentes dedicados porque precisam de agregacao temporal, concorrencia e retencao. O `DeliveryGuard` apenas compora seus resultados futuramente. Ausencia nunca e positiva.

## 28. Algoritmo

Algoritmo conceitual, sem mutacao:

1. validar tipo e campos do contexto;
2. normalizar uma unica vez o instante UTC e destination;
3. validar evidence de eligibility e seu binding;
4. buscar job por `workspace_id + reminder_job_id`;
5. validar identidade, relacionamentos e channel;
6. avaliar status e horario;
7. avaliar tentativas e proxima tentativa;
8. observar lock/lease;
9. observar vinculo e conflito de outbox;
10. validar environment e route;
11. consultar checks operacionais dedicados obrigatorios;
12. coletar todos os retornos normais;
13. ordenar reasons;
14. compor `blocked`, `indeterminate` ou `passed`;
15. retornar resultado minimizado.

Nao havera short-circuit normal. Excecao inesperada interrompe e propaga.

## 29. Precedencia de decisoes

```text
qualquer bloqueio explicito -> blocked
nenhum bloqueio + qualquer indeterminate -> indeterminate
todos positivos -> passed
```

Bloqueio explicito prevalece sobre incerteza, mas ambos permanecem nos reason codes.

Ordem primaria recomendada:

1. eligibility negativa;
2. job terminal, cancelado ou nao processavel;
3. job futuro/retry futuro;
4. limite de tentativas;
5. outbox existente ou conflitante;
6. lock ativo;
7. divergencias de environment/channel/destination/route;
8. bloqueios de destination, janela, frequencia e rate limit;
9. eligibility indeterminate/stale/mismatch;
10. job, attempt, lock, outbox ou dependencia indeterminada.

Nao existe votacao, compensacao ou check positivo que apague bloqueio.

## 30. Regras temporais

Um unico `evaluated_at` UTC e timezone-aware deve alimentar:

- freshness da eligibility;
- horario do job;
- proxima tentativa;
- expiracao de lease futura;
- delivery window;
- frequencia e rate limits.

O futuro orquestrador resolve esse instante antes de eligibility e guard. O guard nao chama `now()` por check. Igualdade em limites e inclusiva quando o dominio nao determinar o contrario: `scheduled_for <= evaluated_at` e due; `next_attempt_at <= evaluated_at` e retry due; `lease_expires_at <= evaluated_at` e observacionalmente expirada.

## 31. Multi-tenancy

Toda leitura deve partir de `workspace_id` e permanecer tenant-scoped.

- Job: filtro por workspace e ID.
- Recipient, event e rule: validar o mesmo workspace do job.
- Outbox: o schema futuro deve carregar workspace/job; o atual nao e suficiente.
- Lease: deve pertencer ao mesmo workspace/job.
- Route e politicas: workspace + environment + channel.

Consulta somente por ID nao e autorizacao. Nao ha fallback, heranca global permissiva ou dado de outro tenant usado para bloquear ou liberar.

## 32. Read-only e efeitos proibidos

O guard podera consultar e decidir. Ele nao podera:

- `add`, `delete`, `flush`, `commit` ou `rollback`;
- adquirir, renovar ou liberar lock;
- criar lease ou idempotency key;
- alterar job, rule, recipient, event ou outbox;
- incrementar tentativa;
- cancelar ou expirar job;
- chamar dispatcher, provider ou WhatsApp;
- criar log persistido ou auditoria nesta foundation.

Reason codes sao diagnosticos, nao comandos.

## 33. Concorrencia e TOCTOU

Dois workers podem avaliar simultaneamente:

```text
sem lock observado
sem outbox observada
-> ambos recebem passed
```

Antes do uso, outro worker pode adquirir claim ou criar outbox. Logo:

> Verificar que nenhuma outbox existe nao impede que outra transacao crie uma outbox imediatamente depois.

O guard sozinho nao resolve concorrencia. SQLite e testes unitarios nao provam comportamento de locking em PostgreSQL.

## 34. Transacao futura

`DeliveryPreparationService.prepare_delivery(...)` devera, conceitualmente:

1. iniciar uma transacao controlada;
2. adquirir claim/lease atomico;
3. recarregar o job tenant-scoped;
4. revalidar eligibility e checks criticos;
5. construir chave idempotente canonica;
6. criar ou reutilizar outbox sob constraint unica;
7. vincular job e outbox;
8. atualizar status e metadata necessaria;
9. commit ou rollback;
10. tratar conflito como resultado seguro e auditavel.

Essa operacao nao pertence ao `DeliveryGuard` e exige validacao real em PostgreSQL.

## 35. Erros e excecoes

### Entrada invalida

ID ausente, datetime naive, environment invalido, destination vazia, evidence de tipo incorreto ou contexto incompleto geram excecao de validacao antes das queries mutaveis.

### Bloqueio conhecido

Job cancelado/terminal, futuro, limite atingido, outbox existente, lock ativo ou politica explicitamente negativa retornam `blocked`.

### Indeterminacao conhecida

Estado persistido incoerente, dependency ausente, eligibility stale, lock sem expiracao ou outbox nao comprovavel retornam `indeterminate`.

### Bug ou falha inesperada

Propaga. Nao usar `except Exception` para converter qualquer falha em resultado normal.

## 36. Resultado minimizado

Estrutura conceitual:

```text
DeliveryGuardResult
- decision
- primary_reason
- reason_codes
- evaluated_at
- workspace_id
- reminder_job_id
- channel
- environment
```

Nao incluir destination, telefone, e-mail, conteudo, template body, variables, payload, metadata, credenciais, tokens, dados clinicos, objetos ORM, sessao, historico completo ou owner externo do lock.

## 37. Seguranca e LGPD

- isolamento por workspace e obrigatorio;
- destination permanece apenas no contexto interno;
- resultado e observabilidade sao minimizados;
- nenhum provider e chamado;
- nenhuma credencial e carregada no resultado;
- nenhuma decisao e persistida nesta fase;
- numeros reais devem permanecer controlados;
- kill switch continua obrigatorio;
- auditoria futura exige politica de retencao e exclusao;
- dados clinicos e marketing exigem revisao juridica/LGPD;
- webhook seguro e idempotente continua pre-requisito;
- producao continua nao autorizada.

Este design nao constitui parecer juridico.

## 38. Observabilidade futura

Logs, metricas e tracing poderao registrar:

- decision e reason codes;
- workspace/job IDs tecnicos;
- channel e environment;
- duracao;
- taxa de bloqueio e indeterminacao;
- conflitos de outbox;
- locks observados;
- tentativas excedidas.

Nao registrar destination, conteudo, template variables, credenciais ou dados clinicos. Auditoria persistente e sprint separada.

## 39. Cenarios praticos

1. **Candidato seguro**: eligibility fresca, job pending e due, tentativas validas, sem outbox comprovada, sem lease ativa e dimensoes coerentes -> `passed`; nada e mutado.
2. **Eligibility negativa** -> `blocked/eligibility_not_eligible`.
3. **Eligibility indeterminate** -> `indeterminate`, salvo outro bloqueio explicito.
4. **Job futuro** -> `blocked/job_not_due`.
5. **Job terminal** -> `blocked/job_terminal`.
6. **Outbox vinculada** -> `blocked/outbox_already_linked`.
7. **Lease ativa** -> `blocked/job_locked`.
8. **Lease expirada** -> check pode ser positivo no schema futuro, mas ainda exige claim atomico; o schema atual nao consegue provar expiracao.
9. **Tentativa excedida** -> `blocked/attempt_limit_reached`.
10. **Estado incoerente** -> `indeterminate`.
11. **Outro workspace** -> `indeterminate/job_not_found_or_out_of_scope`, sem vazamento.
12. **Dois workers** -> ambos podem observar `passed`; a transacao futura resolve por claim e unique constraint.

No schema atual, um candidato completo ainda tende a `indeterminate` por tentativa opcional, lock sem lease, binding job/outbox insuficiente e ausencia de snapshot operacional. Isso e intencionalmente fail-closed.

## 40. Riscos

- TOCTOU entre guard e transacao;
- mesmo instante sem snapshot forte;
- comportamento PostgreSQL nao validado;
- lock metadata confundida com exclusividade;
- ausencia de expiracao/lease;
- tentativas nulas ou contraditorias;
- outbox sem workspace/job reverso;
- chaves idempotentes sem contrato compartilhado;
- status do job sem maquina de transicao formal;
- environment, destination e route sem snapshot no job;
- provider capability, windows, frequencia e rate limit ausentes;
- resultado de eligibility atual nao carrega todas as dimensoes de binding;
- integracao acidental com scheduler legado;
- producao indevidamente habilitada.

## 41. Plano de implementacao

Sequencia recomendada:

1. Domain 13A - Delivery Guard design, esta sprint.
2. Domain 13A.1 - Delivery preparation schema and binding decision.
3. Domain 13A.2 - Schema foundation para job/outbox binding, lease e attempt invariants, somente apos decisao aprovada.
4. Domain 13B - DeliveryGuard core foundation read-only.
5. Domain 13C - DeliveryGuard compatibility and safety tests.
6. Domain 14A - Delivery claim and idempotency transaction design.
7. Domain 14B - Claim/idempotency service foundation e testes PostgreSQL.
8. Domain 15A - Destination and provider capability design/foundations.
9. Domain 16A - Delivery window, frequency e rate-limit designs.
10. Domain 17A - Delivery orchestration design.

## 42. Criterios de aceite futuros

Antes de implementar `DeliveryGuard`:

- binding eligibility/context deve estar fechado;
- freshness deve ter configuracao aprovada;
- estados processaveis e terminais devem estar fechados;
- tentativas devem ter invariantes nao nulas ou semantica explicita;
- lock/lease deve ter fonte observavel confiavel;
- ausencia de outbox deve ser comprovavel tenant-scoped;
- environment/destination/route devem ter origem canonica;
- toda dependencia obrigatoria deve falhar de forma fechada;
- resultado deve ser imutavel e minimizado;
- service deve permanecer read-only e sem integracao externa;
- safety tests devem provar ausencia de writes, provider e bypass multi-tenant.

## 43. Proximas sprints

Proxima sprint exata:

```text
Domain 13A.1 - Delivery preparation schema and binding decision
Modelo: GPT-5.6 Sol
Reasoning: High
```

Justificativa: o core do guard nao consegue produzir um `passed` seguro e util enquanto nao houver contrato para binding de eligibility, invariantes de tentativa, lease/expiracao e prova tenant-scoped de ausencia de outbox. A 13A.1 deve ser documental e fechar essas decisoes antes de qualquer migration.

Somente depois da decisao e da eventual foundation de schema a `Domain 13B - DeliveryGuard core foundation` deve ser iniciada.

## 44. Atualizacao Domain 13A.1 - Schema and binding decision

`docs/DELIVERY_PREPARATION_SCHEMA_BINDING_DECISION.md` fecha os bloqueadores identificados neste design.

Decisoes canonicas:

- `OutboundMessage.reminder_job_id` sera o vinculo editavel canonico;
- cardinalidade sera job 0..1 outbox, protegida por `UNIQUE(reminder_job_id)`;
- `ReminderJob.outbound_message_id` sera deprecado em fases e nunca recebera dual-write permanente;
- outbox de job tera workspace e FK composta tenant-scoped;
- lease usara `locked_at`, `locked_by`, `lock_expires_at` e `lock_token` all-or-none;
- tentativa do job representa preparacao e incrementa no novo claim; tentativa da outbox representa dispatch;
- environment pertence ao job e e copiado para o snapshot da outbox;
- provider route pertence ao snapshot da outbox;
- eligibility sera evidence imutavel da mesma operacao, com freshness configuravel e reevaluacao autoritativa;
- destination generica sera canonica no novo dominio; `phone_number` permanece legado.

O roadmap anterior e substituido pela sequencia fechada na decisao: `Domain 13B - Delivery preparation schema foundation`, depois safety tests, claim/lease services e somente entao `DeliveryGuard` core. Nenhuma migration ou integracao foi criada na 13A.1.

## 45. Atualizacao Domain 13B - Schema foundation

A migration `0015_delivery_preparation_schema_foundation` materializa o reverse link unico, tenant scope composto, environment, destination, route snapshot e campos de lease.

Isso remove bloqueadores estruturais, mas nao torna `passed` operacional: claim nao existe, a lease nao e adquirida, eligibility nao e reevaluada em transacao e nenhuma outbox e criada por job. O check de snapshot completo permanece transitivo para aceitar backfill sem environment/route inferiveis. TOCTOU continua aberto ate a futura camada transacional.

Proxima etapa: `Domain 13C - Delivery preparation schema compatibility and safety tests`, antes de claim ou do core do guard.

## 46. Atualizacao Domain 13C - Schema safety

A fundacao persistente foi validada por safety tests portateis para unique, FK composta, tenant scope, dual-FK, ORM, migration, lease, attempts, environment, snapshots e legado. Nenhum `DeliveryGuard`, claim, lease operacional, criacao de outbox ou provider foi implementado.

Cinco testes PostgreSQL foram preparados para migration, constraints e insert concorrente, mas nao foram executados porque nao havia banco PostgreSQL de teste configurado e o Docker local estava indisponivel. Assim, o schema esta protegido no escopo SQLite, mas ainda nao esta autorizado para iniciar claim. A proxima etapa deve ser a validacao PostgreSQL bloqueante da Domain 13C, nao a implementacao do claim.

## 47. Atualizacao Domain 13C.1 - Gate PostgreSQL concluido

O escaping da URL do Alembic foi corrigido sem alterar sua representacao logica. Em PostgreSQL 16 descartavel, os cinco testes passaram duas vezes e validaram migration, FK composta, semantica de nulos, concorrencia com uma unica outbox e `alembic check` sem drift novo de delivery.

Defeitos independentes de portabilidade na tabela tecnica de versao do Alembic e no backfill da migration `0004` foram corrigidos; `0015` e models permaneceram inalterados. O resultado elimina o bloqueio de infraestrutura para iniciar o design de claim/lease, mas nao cria claim, lease operacional, guard, outbox service ou envio. Producao continua nao autorizada.

## 48. Atualizacao Domain 13D - Fronteira com claim

`docs/CLAIM_AND_LEASE_SERVICE_DESIGN.md` fecha a sequencia futura:

```text
claim
-> DeliveryEligibilityService autoritativo
-> DeliveryGuard read-only
-> preparacao transacional futura protegida por token
```

Claim obtido nao significa eligibility positiva, guard `passed`, outbox criada ou envio autorizado. O guard continua sem mutacao, claim, lease, commit, outbox ou provider.

A futura preparacao devera recarregar `workspace_id + job_id + lock_token`, exigir lease ativa e revalidar condicoes criticas no momento da persistencia. Eligibility/guard bloqueado ou indeterminate sera tratado pelo orquestrador, nunca pelo ClaimService. Nenhuma implementacao foi criada na 13D.

## 49. Atualizacao Domain 13E - ClaimService implementado

`ReminderJobClaimService` agora existe, mas a fronteira do guard permanece inalterada:

```text
claim confirmado
-> eligibility read-only
-> DeliveryGuard read-only
-> futura preparacao transacional protegida por token
```

O service somente administra ownership. Ele nao importa nem chama `DeliveryEligibilityService`, `DeliveryGuard` ou qualquer guard individual; nao cria outbox e nao chama provider. `validate_claim` e diagnostico read-only e nao substitui predicates atomicos na futura Transacao B.

PostgreSQL basico validou update condicional, clock do banco, `SKIP LOCKED`, renewal, release e reclaim. Concorrencia pesada e stale worker entre sessoes ficam na Domain 13F. DeliveryGuard e preparacao transacional continuam nao implementados e producao nao autorizada.

## 50. Atualizacao Domain 13F - Ownership concorrente validado

PostgreSQL real comprovou claim unico, batches disjuntos, `SKIP LOCKED`, reclaim
unico, stale token bloqueado e rollback externo. Essa validacao nao altera a
fronteira do guard:

```text
claim ativo
-> eligibility read-only
-> DeliveryGuard read-only
-> futura preparacao transacional com revalidacao atomica do token
```

Nenhum teste executou eligibility, DeliveryGuard ou guard individual. Nenhuma
outbox foi criada pelo ClaimService e nenhum provider foi chamado. A futura
transacao ainda devera revalidar workspace, environment, owner, token e lease
ativa no mesmo statement que persistir a decisao. Producao continua nao
autorizada.

## 51. Atualizacao Domain 13G - Posicao na Transacao B

O `DeliveryGuard` permanecera read-only e sera executado depois da avaliacao
autoritativa do `DeliveryEligibilityService` e antes de qualquer insert de
outbox:

```text
job lockado e ownership valido
-> contexto canonico
-> eligibility
-> DeliveryGuard
-> snapshot
-> outbox
-> finalizacao condicional do job
```

Eligibility, guard e snapshot receberao o mesmo `evaluated_at` obtido do banco.
O guard nao carregara claim, nao resolvera lease, nao criara outbox, nao
selecionara provider, nao fara flush/commit e nao chamara rede.

Resultados `blocked` nao criam outbox e finalizam o job como `skipped` somente
sob ownership ainda valido. Resultado `indeterminate` nao cria outbox nem
estado terminal oculto; a Transacao B deve ser revertida e a politica de
release/retry pertence ao orquestrador.

O design da transacao esta fechado, mas o guard continua inexistente. Proxima
etapa: `Domain 13H - DeliveryGuard foundation`.

## 52. Implementacao Domain 13H - Foundation executavel

O componente foi implementado em:

```text
app/services/delivery_guard.py
```

API real:

```python
DeliveryGuard(
    db,
    eligibility_max_age=timedelta(...),
).evaluate(
    context: DeliveryGuardContext,
) -> DeliveryGuardResult
```

Tipos publicos imutaveis:

- `DeliveryEligibilityEvidence`;
- `DeliveryGuardContext`;
- `DeliveryGuardDecision`;
- `DeliveryGuardReason`;
- `DeliveryGuardCheck`;
- `DeliveryGuardCheckDecision`;
- `DeliveryGuardCheckSummary`;
- `DeliveryGuardResult`.

O contexto real carrega workspace, job, instante UTC, environment, channel,
destination, purpose, recipient role, provider route e evidence tipada da eligibility. A
evidence liga o `DeliveryEligibilityResult` a destination e `produced_at` da
mesma operacao.

Checks executados, em ordem:

1. eligibility, contrato, binding e freshness;
2. visibilidade tenant-scoped do job;
3. status e relacionamentos estruturais;
4. horario due;
5. attempts e retry;
6. binding canonico/legado da outbox;
7. lease estrutural ativa;
8. environment;
9. channel;
10. destination estrutural;
11. provider route presente no contexto canonico;
12. gate absoluto de production.

Precedencia:

```text
qualquer blocked -> blocked
nenhum blocked + qualquer indeterminate -> indeterminate
todos positivos -> passed
```

Reason codes novos que fecham ambiguidades da foundation:

- `production_not_authorized`;
- `eligibility_result_invalid`;
- `evaluated_at_mismatch`.

`locked` com lease completa e ativa e o estado esperado porque o guard agora
esta posicionado depois do claim, conforme Domain 13G. O guard observa a lease,
mas nao valida ownership autoritativamente e nao recebe owner/token; essa
responsabilidade continua na futura Transacao B.

Destination e provider route recebem apenas binding estrutural. Nao existe
allowlist, consulta externa, `DestinationGuard` ou
`ProviderCapabilityGuard`. Production e sempre bloqueada nesta fase.

Cobertura inicial: `61 passed` em `app/tests/test_delivery_guard.py`; regressao
com eligibility e guards reais: `435 passed`. Safety adversarial e PostgreSQL
especifico pertencem a Domain 13I.

Validacao final da foundation:

- suite normal: `1469 passed, 23 skipped`;
- regressao PostgreSQL dirigida: `23 passed`, zero skips;
- suite PostgreSQL obrigatoria: `1492 passed`, zero skips;
- Alembic: `0015_delivery_preparation_schema_foundation (head)`.

## 53. Validacao Domain 13I - Safety adversarial

A safety do `DeliveryGuard` foi concluida sem alteracao no service. O novo
arquivo `app/tests/test_delivery_guard_safety.py` adiciona 110 casos sobre
matrizes de decisao, precedencia, reasons canonicos, evidence malformed,
freshness, isolamento tenant, estados parciais, imutabilidade, determinismo,
PII, falhas de banco, read-only e `no_autoflush`.

Garantias comprovadas:

- `blocked` vence `indeterminate`, que vence `passed`;
- somente eligibility positiva, integra e vinculada ao mesmo contexto pode
  participar do caminho positivo;
- reason codes sao deduplicados e ordenados pela ordem canonica;
- `evaluated_at` e fixo, UTC e compartilhado;
- idade zero pode passar; abaixo ou exatamente no limite, mas com instante
  divergente, retorna `evaluated_at_mismatch`; acima do limite retorna
  `eligibility_stale`;
- job e relacionamentos sao consultados por workspace;
- production permanece `blocked/production_not_authorized`;
- destination, route, owner, token e conteudo nao aparecem no resultado;
- nenhuma chamada de `add`, `delete`, `flush`, `commit` ou `rollback` ocorre;
- mudancas pendentes do chamador nao sofrem autoflush.

`app/tests/test_delivery_guard_postgresql.py` adiciona cinco cenarios reais de
PostgreSQL 16: isolamento tenant, UTC/offset equivalente, `READ COMMITTED`,
read-only/autoflush e ausencia de `FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR
SHARE` ou `FOR KEY SHARE`. O arquivo passou duas vezes com `5 passed`; a
regressao PostgreSQL dirigida terminou em `28 passed` e a suite obrigatoria em
`1607 passed`, zero skips.

Nenhum falso `passed` ou defeito de producao foi encontrado. Destination e
provider route continuam apenas bindings estruturais; politica dedicada,
capability e autorizacao de producao permanecem futuras. O guard esta validado
para ser consumido pela foundation transacional da Domain 13J, sem autorizar
envio.

## Atualizacao Domain 13J - Consumo transacional

O guard agora e consumido por `DeliveryPreparationService` depois de uma nova
avaliacao autoritativa de eligibility na mesma Transacao B. Ambos recebem o
mesmo `evaluated_at`, workspace, job, environment, channel, destination,
purpose, recipient role e route. `passed` permite apenas tentar persistir a
outbox; nao autoriza envio. `blocked` finaliza o job como `skipped` sem outbox;
`indeterminate` exige rollback. O guard permaneceu read-only e inalterado.

## Atualizacao Domain 13K - Guard sob row lock

O `DeliveryGuard` foi consumido dentro da Transacao B enquanto o job estava
protegido por row lock. Disputas passed versus blocked nunca produziram
`skipped` com outbox nem `sent_to_outbox` sem outbox. Se blocked vence, o job
termina `skipped`; se passed vence, termina `sent_to_outbox`. Indeterminate faz
rollback e nao deixa estado parcial.

Excecao inesperada do guard foi propagada, liberou o lock somente pelo rollback
do chamador e permitiu ao worker seguinte preparar. O guard permaneceu
read-only, sem provider, HTTP ou mutacao propria.

## Atualizacao Domain 13L - Contexto canonico do guard

O futuro resolver fornecera a eligibility e ao `DeliveryGuard` os mesmos
valores canonicos de workspace, job, environment, channel, destination,
purpose, recipient role, provider route e `evaluated_at`. Nao existira contexto
paralelo nem fallback. Destination vem do `NotificationRecipient`; purpose vira
binding imutavel do job; template e route serao bindings tenant-scoped.

O guard atual continua estrutural e read-only. `DestinationGuard` futuro fara
validacao aprofundada por canal em preparation e dispatch;
`ProviderCapabilityGuard` futuro validara route/capability sem rede na
preparation e novamente no send-time. Nenhum dos dois foi implementado.

## Atualizacao Domain 13M - Bindings disponiveis, guard inalterado

Purpose, template identity e route bundle agora podem ser persistidos no job,
mas o `DeliveryGuard` nao foi alterado e ainda nao os resolve. Decisions,
reason codes, production gate, freshness e comportamento read-only permanecem
iguais. O futuro resolver 13N fornecera os novos valores pelo mesmo contexto;
DestinationGuard e ProviderCapabilityGuard continuam pendentes.

## Atualizacao Domain 13N - Mesma fonte canonica

O resolver agora produz channel, destination, purpose, recipient role,
environment e provider route a partir das fontes persistidas e com o mesmo
`evaluated_at`. Ele nao executa `DeliveryGuard`. A integracao permanece
injetada e futura; production gate, reason precedence e checks do guard nao
foram alterados.

## Atualizacao Domain 13O - Guard como precondicao

O SnapshotBuilder recebe `DeliveryGuardResult` pronto e aceita somente
`passed`, com workspace, job, channel, environment e `evaluated_at` coerentes.
`blocked`, `indeterminate` e resultado malformed falham fechado sem snapshot.
O builder nao instancia nem executa DeliveryGuard e nao cria bypass de
production; production continua bloqueada pela autoridade operacional atual.

## Atualizacao Domain 13P - Guard real no fluxo

DeliveryGuard recebe a mesma Session, destination, purpose, role, route,
environment e `evaluated_at` derivados do contexto canonico. Ele roda somente
depois de eligibility positiva e antes do builder. Passed permite construir o
snapshot; blocked finaliza `skipped`; indeterminate exige rollback.

O teste integrado confirma o production gate real, ownership/lease, status,
schedule, attempts, outbox, destination e route. Production permanece
bloqueada e nenhum resultado do guard autoriza envio externo.

## Atualizacao Domain 13Q - Guard antes do snapshot renderizado

DeliveryGuard permanece antes de renderer e components, evitando persistir PII
quando o job nao e operacionalmente elegivel. O design adiciona futuramente
DestinationGuard e ProviderCapabilityGuard em preparation e send-time, sempre
separados do renderer e sem provider HTTP durante a transacao.

Guard positivo permite construir snapshot; nao autoriza envio e nao substitui
revalidation imediatamente antes do dispatch.

## Domain 13V — guard antes do pipeline

O `DeliveryGuard` permanece imediatamente antes do pipeline de rendering. Decisão
blocked/indeterminate encerra o fluxo antes da resolução de PII. Guard positivo
autoriza apenas construir snapshot/outbox dentro da transação; não autoriza provider,
HTTP, dispatcher ou produção.
