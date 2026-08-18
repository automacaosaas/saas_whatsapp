# Delivery preparation schema and binding decision

## 1. Objetivo

Fechar as decisoes de arquitetura e schema necessarias para uma futura preparacao transacional de entrega, antes de qualquer model change, migration, claim, guard operacional ou integracao com outbox.

Este documento e a fonte canonica para:

- vinculo entre `ReminderJob` e `OutboundMessage`;
- cardinalidade e idempotencia atomica;
- tenant scope da outbox;
- claim, lock e lease;
- tentativas de preparacao;
- environment e provider route;
- binding e freshness da eligibility;
- compatibilidade e backfill do legado;
- sequencia futura de migrations e services.

## 2. Contexto

A Domain 13A definiu `DeliveryGuard` como componente read-only entre eligibility e preparacao transacional. A auditoria mostrou que o schema atual nao permite provar, de forma segura, ausencia de outbox, lease valida, tentativas coerentes ou binding operacional completo.

O scheduler atual processa somente `Reminder` legado. `ReminderJob`, `DeliveryEligibilityService` e os guards permanecem desconectados do runtime de envio.

## 3. Problema resolvido

Sem uma decisao unica, uma migration futura poderia:

- manter duas fontes canonicas para o mesmo vinculo;
- permitir duas outboxes para um job;
- tratar metadata de lock como exclusividade;
- misturar tentativa de preparacao com tentativa de provider;
- usar environment ou route mutaveis no momento do dispatch;
- reutilizar eligibility para outro candidato;
- quebrar o fluxo legado que exige `user_id` e `phone_number`.

Este documento elimina essas ambiguidades.

## 4. Estado atual do schema

### ReminderJob

| Aspecto | Estado real |
| --- | --- |
| Tenant scope | `workspace_id` obrigatorio |
| Relacionamentos | event, recipient e rule obrigatorios |
| Status | catalogo fechado com `pending`, `locked`, `ready`, `sent_to_outbox`, `sent`, `skipped`, `cancelled`, `failed`, `expired` |
| Horario | `scheduled_for` obrigatorio |
| Lock | `locked_at` e `locked_by` opcionais |
| Lease | inexistente |
| Tentativas | `attempt_count`, `max_attempts`, `last_attempt_at`, `next_attempt_at` opcionais |
| Outbox | `outbound_message_id` opcional no job |
| Idempotencia | `idempotency_key` obrigatoria e unica |
| Environment | inexistente |
| Provider route | inexistente |

### OutboundMessage

| Aspecto | Estado real |
| --- | --- |
| Tenant scope | nao possui `workspace_id` |
| Origem legada | `user_id` obrigatorio e `reminder_id` opcional |
| Job | nao possui `reminder_job_id` |
| Destination | `phone_number` obrigatorio e especifico de canais telefonicos |
| Channel | obrigatorio |
| Environment | inexistente |
| Provider route | inexistente |
| Tentativas | `attempt_count=0`, `max_attempts=3`, `next_attempt_at` obrigatorios |
| Idempotencia | `idempotency_key` obrigatoria e unica |
| Status | usado pelo service, sem check constraint de dominio |

### Fluxo atual

- `ReminderJob.outbound_message_id` e o unico vinculo existente.
- O scheduler legado cria outbox por `Reminder`, nao por `ReminderJob`.
- A chave legado da outbox e `reminder:{reminder_id}:due`.
- Retry reutiliza a mesma outbox e incrementa tentativas de dispatch.
- `WhatsAppService` usa settings globais e kill switch; nao existe route tenant-scoped.
- `user_id` nao identifica necessariamente o workspace, pois um usuario pode participar de mais de um workspace.

## 5. Escopo

Esta decisao cobre schema futuro, invariantes, migration, backfill, compatibilidade e boundaries. Ela nao implementa nenhuma alteracao.

## 6. Nao objetivos

Nao implementar:

- model ou migration;
- claim ou lease;
- `DeliveryGuard`;
- orquestrador;
- criacao de outbox;
- dispatcher ou provider;
- scheduler de jobs;
- endpoint;
- trafego real;
- auditoria persistente de eligibility.

## 7. Terminologia

- **Job key**: identidade logica da ocorrencia agendada.
- **Outbox key**: identidade da intencao persistida de entrega.
- **Canonical link**: unica fonte editavel da relacao job/outbox.
- **Claim**: aquisicao atomica do direito temporario de preparar um job.
- **Lock**: exclusao operacional representada no job.
- **Lease**: lock completo com owner, token e expiracao.
- **Preparation attempt**: tentativa iniciada de transformar job elegivel em outbox.
- **Dispatch attempt**: tentativa de uma outbox chamar provider.
- **Operational snapshot**: campos imutaveis usados pelo dispatcher sem reler configuracao mutavel.

## 8. Alternativas avaliadas

### Alternativa A - ReminderJob.outbound_message_id canonico

Vantagem: consulta direta a partir do job e compatibilidade com o campo atual.

Problemas:

- duas transacoes podem inserir outboxes antes de qualquer uma atualizar o job;
- a outbox nao sabe qual job a originou;
- nao ha tenant scope na outbox;
- constraint unica no campo do job nao impede duas outboxes orfas ou concorrentes;
- dispatcher e auditoria precisam de lookup reverso fragil.

Decisao: rejeitada como fonte canonica futura.

### Alternativa B - OutboundMessage.reminder_job_id canonico

Vantagens:

- o insert da outbox carrega o proprio vinculo;
- `UNIQUE(reminder_job_id)` fecha a corrida no banco;
- consulta reversa e auditoria sao diretas;
- tenant scope pode ser validado por FK composta;
- retries permanecem na mesma linha de outbox.

Decisao: adotada.

### Alternativa C - tabela associativa

Vantagem: suportaria cardinalidade muitos-para-muitos ou varias outboxes por job.

Problemas: nao existe necessidade atual, aumenta joins e permite multiplicidade que o dominio quer impedir.

Decisao: rejeitada como abstracao prematura.

## 9. Vinculo canonico ReminderJob e OutboundMessage

Fonte canonica futura:

```text
OutboundMessage.reminder_job_id
```

O campo sera nullable para preservar outboxes legadas e tera FK tenant-scoped para `ReminderJob` quando preenchido.

`ReminderJob.outbound_message_id` sera deprecado em fases:

1. usado somente como fonte de backfill;
2. mantido temporariamente como compatibilidade read-only;
3. nunca escrito por novos services;
4. removido apos verificacao de consistencia e janela de rollback.

Dual-write permanente e proibido.

## 10. Cardinalidade

Decisao:

```text
um ReminderJob -> zero ou uma OutboundMessage
```

Retries de provider reutilizam a mesma outbox. Reprocessamento que represente nova intencao, destination, template, route ou finalidade deve cancelar/encerrar o job anterior e criar nova ocorrencia explicitamente modelada, nunca uma segunda outbox silenciosa.

Impactos:

- falha terminal nao cria outra linha;
- envio manual nao reutiliza o job sem operacao explicita;
- mudanca apos snapshot exige novo job;
- auditoria preserva uma intencao por ocorrencia.

## 11. Multi-tenancy

`OutboundMessage` recebera `workspace_id` nullable durante a transicao e obrigatorio quando `reminder_job_id` estiver preenchido.

Target de integridade:

1. `ReminderJob` recebe unique composta `(workspace_id, id)` para alvo de FK;
2. outbox usa FK composta `(workspace_id, reminder_job_id) -> reminder_jobs(workspace_id, id)`;
3. `UNIQUE(reminder_job_id)` garante cardinalidade global 0..1;
4. queries do novo dominio sempre filtram workspace e job;
5. nenhum fallback entre workspaces e permitido.

A duplicacao de `workspace_id` na outbox e deliberada: oferece tenant scope direto ao dispatcher e permite integridade composta no banco.

## 12. Estrategia de compatibilidade com o legado

Uma outbox e do novo dominio quando:

```text
reminder_job_id IS NOT NULL
```

Nao sera criado `source_type` nesta fase.

Regras de compatibilidade:

- outbox legado pode manter `reminder_job_id` e `workspace_id` nulos;
- `user_id`, `reminder_id` e `phone_number` continuam atendendo o fluxo legado;
- novos registros de job usam `destination` canonica e podem nao ter `user_id`;
- `user_id` e `phone_number` precisarao se tornar nullable antes de suportar recipients e canais genericos;
- o scheduler legado continuara usando os campos atuais sem alteracao ate sprint explicita;
- nenhum registro legado recebe workspace inferido apenas por `user_id`.

## 13. Idempotencia logica

Semanticas distintas:

```text
ReminderJob.idempotency_key
-> identidade logica da ocorrencia agendada
```

```text
OutboundMessage.idempotency_key
-> identidade da intencao persistida de entrega
```

```text
UNIQUE(reminder_job_id)
-> garantia atomica de uma outbox por job
```

A chave da outbox para jobs sera deterministica e versionada:

```text
reminder-job:{sha256(job.idempotency_key em UTF-8)}:delivery:v1
```

O hash evita exceder o limite atual de 255 caracteres. Ele nao substitui `UNIQUE(reminder_job_id)` e nao e segredo ou mecanismo de autorizacao.

## 14. Idempotencia atomica no banco

Garantia primaria:

```text
UNIQUE(outbound_messages.reminder_job_id)
```

Como valores nulos nao colidem em SQLite nem PostgreSQL, outboxes legadas permanecem possiveis. Para jobs, somente um insert pode vencer.

Cenario concorrente:

1. workers A e B observam ausencia de outbox;
2. ambos possuem ou disputam claim;
3. ambos tentam inserir;
4. unique permite um vencedor;
5. o perdedor trata `IntegrityError`, recarrega tenant-scoped e nao chama provider.

A chave textual continua unique para proteger retries e reexecucoes, mas a cardinalidade e garantida pelo FK unico.

## 15. Claim, lock e lease

Os campos atuais serao preservados e complementados. Nomes canonicos:

```text
locked_at
locked_by
lock_expires_at
lock_token
```

- `locked_at`: inicio da aquisicao;
- `locked_by`: identificador interno do worker;
- `lock_expires_at`: fim exclusivo da lease;
- `lock_token`: identificador opaco da aquisicao especifica.

Os quatro campos formam uma unica lease. Metadata parcial nunca equivale a lock ausente.

## 16. Token de claim

`lock_token` sera obrigatorio para toda lease completa.

Propriedades:

- aleatorio e imprevisivel o suficiente para evitar colisao acidental;
- imutavel durante a mesma lease;
- novo a cada reacquisicao;
- comparado em renewal, release, completion e updates protegidos;
- nao e credencial de usuario;
- nao aparece em logs publicos, metricas ou resultados de guard.

Um owner antigo sem o token atual nao pode alterar a lease.

## 17. Expiracao e renovacao

Semantica:

```text
lease ativa: lock_expires_at > evaluated_at
lease expirada: lock_expires_at <= evaluated_at
```

Estado ausente valido: os quatro campos nulos.

Estado completo valido:

- quatro campos nao nulos;
- owner e token nao vazios;
- timestamps timezone-aware;
- `lock_expires_at > locked_at`.

Qualquer combinacao parcial ou incoerente e `indeterminate` e bloqueia o novo fluxo.

Renovacao e liberacao exigem workspace, job, owner e token atuais. Token antigo, owner divergente, job terminal ou lease substituida nao altera linha. Heartbeat continuo nao e obrigatorio na primeira versao; TTL e eventual renovacao serao configuracoes explicitas.

## 18. Semantica de tentativas

Decisao:

```text
ReminderJob.attempt_count
-> tentativas de processamento/preparacao do job
```

```text
OutboundMessage.attempt_count
-> tentativas de dispatch ao provider
```

Esses contadores nao sao sincronizados e nao possuem o mesmo backoff.

Para novos jobs:

- `attempt_count` e `max_attempts` sao obrigatorios;
- `attempt_count >= 0`;
- `max_attempts > 0`;
- `attempt_count >= max_attempts` impede novo claim;
- `next_attempt_at` pode ser nulo quando nao existe retry de preparacao agendado.

## 19. Tentativas de preparacao versus tentativas de dispatch

A tentativa de preparacao sera incrementada atomicamente ao adquirir um novo claim na transacao curta de claim. Renovar a mesma lease nao incrementa.

Consequencias:

- crash apos claim confirmado conta como tentativa e deixa a lease expirar para recuperacao;
- falha conhecida durante preparacao registra resultado, limpa lease e preserva contador;
- rollback integral por falha de banco pode desfazer claim e incremento, pois a tentativa nunca foi confirmada;
- retry do provider ocorre somente na outbox e nao altera contador do job.

Nao existe default silencioso para tentativa de preparacao. `NULL` nunca significa zero ou ilimitado.

## 20. Environment

`ReminderJob` recebera `environment` como snapshot da intencao operacional no momento de criacao do job.

Valores iniciais permanecem os dominios existentes:

```text
development
staging
production
```

Regras:

- novos jobs exigem valor explicito;
- runtime nao sobrescreve environment persistido;
- mismatch bloqueia preparacao;
- outbox copia o environment do job;
- registros antigos sem environment permanecem bloqueados ate backfill explicito;
- `production` nao habilita provider e nao substitui kill switch.

## 21. Provider route

Provider route e resolvida depois da eligibility e antes do insert da outbox, com revalidacao dentro da transacao autoritativa.

O job permanece provider-neutral. A route e persistida somente como snapshot da outbox:

```text
provider
provider_account_reference
provider_route_key
```

- `provider`: dominio fechado compativel com os providers conhecidos;
- `provider_account_reference`: referencia logica nao secreta;
- `provider_route_key`: identidade tenant-scoped da rota selecionada;
- credenciais permanecem no secret store/runtime;
- mudanca posterior da route nao altera outbox existente.

## 22. Snapshot da outbox

Para registros originados de job, a outbox sera o snapshot imutavel da entrega preparada.

Campos canonicos ou existentes:

- workspace e job;
- environment;
- channel;
- destination generica;
- purpose;
- provider, account reference e route key;
- message type;
- body ou template renderizado/configurado;
- template name, language e components existentes;
- `eligibility_evaluated_at`;
- idempotency key;
- status e tentativas de dispatch.

`destination` sera o campo canonico do novo dominio. `phone_number` permanece legado e devera tornar-se nullable. Dados secretos, eligibility completa, consent history e dados clinicos nao entram no snapshot.

## 23. Binding de eligibility

A eligibility nao sera persistida como booleano solto nem aceita de API publica.

O futuro orquestrador construira uma unica estrutura imutavel `DeliveryPreparationContext` e, a partir dela:

1. criara `DeliveryEligibilityContext`;
2. recebera `DeliveryEligibilityResult` tipado;
3. criara evidence interna contendo o resultado e as dimensoes canonicas exatas;
4. criara `DeliveryGuardContext` com a mesma fonte;
5. comparara workspace, job, contact/recipient, channel, destination, purpose, recipient role, environment, template identity, route e instante.

A evidence permanece somente em memoria e na mesma operacao. Destination nao aparece no resultado publico ou em logs.

## 24. Freshness

Contrato fechado:

- configuracao obrigatoria `DELIVERY_ELIGIBILITY_MAX_AGE_SECONDS`;
- valor inteiro positivo, sem default permissivo;
- ausencia ou valor invalido resulta em `indeterminate`;
- idade calculada com o `evaluated_at` unico da preparacao;
- resultado futuro, naive ou impossivel de comparar e invalido;
- `0 <= age <= max_age` e fresco;
- `age > max_age` e `indeterminate/eligibility_stale`;
- evidence nao pode ser reutilizada em outra operacao.

O valor de producao deve ser aprovado na configuracao de ambiente; testes usam valor injetado. A transacao autoritativa deve reevaluar eligibility depois do claim e antes do insert da outbox, reduzindo a janela de stale data.

## 25. Contexto canonico da preparacao

`DeliveryPreparationContext` futuro sera imutavel.

### Antes do claim

- workspace e job;
- `evaluated_at` UTC;
- environment;
- channel;
- purpose;
- recipient/contact e role;
- destination normalizada;
- template identity;
- route pretendida;
- eligibility evidence fresca.

### Gerado no claim

- owner;
- lock token;
- locked_at;
- lock_expires_at;
- novo attempt count.

### Persistido na outbox

- somente o snapshot minimizado da secao 22.

Objetos ORM completos, sessao, credentials e provider client nao pertencem ao contexto publico.

## 26. Transacao futura

Operacao conceitual: `DeliveryPreparationService.prepare_delivery(...)`.

O fluxo usa duas transacoes curtas e explicitas. Uma lease precisa ser confirmada para ficar visivel aos outros workers e permitir recuperacao apos crash.

### Transacao 1 - claim

1. executar update condicional por workspace/job/status/lease;
2. definir owner, token, aquisicao e expiracao;
3. incrementar tentativa de preparacao;
4. confirmar somente se uma linha foi adquirida.

### Transacao 2 - preparacao autoritativa

1. recarregar job por workspace, ID, owner e token;
2. confirmar lease ativa e estado processavel;
3. reevaluar eligibility e Delivery Guard;
4. validar destination, route e snapshots;
5. verificar outbox por workspace/job;
6. inserir outbox com FK e unique;
7. tratar conflito por recarga segura;
8. marcar job `sent_to_outbox`;
9. limpar lease;
10. commit ou rollback.

Falha conhecida apos claim deve finalizar ou reagendar o job e limpar a lease em transacao controlada. Crash deixa a lease expirar. Essa separacao evita manter transacao e row lock abertos durante todas as leituras de politica.

O provider nunca e chamado nessa transacao. `sent_to_outbox` significa apenas outbox persistida; `sent` permanece posterior ao dispatch/callback.

## 27. Concorrencia e TOCTOU

O guard preflight pode ficar desatualizado. A transacao resolve por:

- claim condicional;
- token de lease;
- reavaliacao autoritativa;
- FK tenant-scoped;
- unique por job;
- tratamento explicito de conflito.

Mesmo assim, provider capability e politicas externas podem mudar depois do commit. O dispatcher deve validar kill switch e invariantes externas imediatamente antes da chamada, sem alterar o snapshot silenciosamente.

## 28. Estados invalidos

Falham de forma fechada:

- job de outro workspace;
- duas outboxes para o mesmo job;
- job apontando para outbox diferente do reverse link;
- workspace da outbox diferente do job;
- lease parcial;
- expiracao anterior ou igual a aquisicao;
- token/owner vazio;
- attempt count negativo;
- max attempts nulo, zero ou negativo para novo job;
- environment ausente ou divergente;
- destination canonica ausente em outbox de job;
- route incompleta;
- eligibility stale ou com binding divergente;
- idempotency keys conflitantes.

Nenhum desses estados e corrigido por fallback automatico.

## 29. Constraints e indices futuros

| Tabela | Campo/constraint proposto | Objetivo | Obrigatorio no novo dominio? | Compatibilidade legado | Sprint |
| --- | --- | --- | ---: | --- | --- |
| `reminder_jobs` | `environment` | snapshot do ambiente | Sim | nullable na transicao | 13B |
| `reminder_jobs` | `lock_expires_at` | expiracao da lease | Quando locked | nullable | 13B |
| `reminder_jobs` | `lock_token` | ownership da aquisicao | Quando locked | nullable | 13B |
| `reminder_jobs` | check all-or-none da lease | impedir estado parcial | Sim | exige auditoria | 13B/13C |
| `reminder_jobs` | checks de tentativas | impedir negativos/limite invalido | Sim | null transitorio | 13B/13C |
| `reminder_jobs` | unique `(workspace_id,id)` | alvo de FK composta | Sim | aditiva | 13B |
| `outbound_messages` | `workspace_id` | tenant scope direto | Se job | nullable no legado | 13B |
| `outbound_messages` | `reminder_job_id` | vinculo canonico | Se job | nullable no legado | 13B |
| `outbound_messages` | `UNIQUE(reminder_job_id)` | uma outbox por job | Sim | nulls legados permitidos | 13B |
| `outbound_messages` | FK `(workspace_id,reminder_job_id)` | consistencia tenant/job | Se job | condicional | 13B |
| `outbound_messages` | `destination` | destino generico canonico | Se job | backfill de phone | 13B |
| `outbound_messages` | `environment` | snapshot | Se job | nullable no legado | 13B |
| `outbound_messages` | `purpose` | finalidade preparada | Se job | nullable no legado | 13B |
| `outbound_messages` | provider/account/route | snapshot de rota | Se job | nullable no legado | 13B |
| `outbound_messages` | `eligibility_evaluated_at` | freshness auditavel minima | Se job | nullable no legado | 13B |
| `outbound_messages` | `user_id` nullable | recipient nao precisa ser User | Sim | legado continua preenchendo | 13B |
| `outbound_messages` | `phone_number` nullable | canais genericos | Sim | legado continua preenchendo | 13B |
| `outbound_messages` | check de binding completo | impedir job snapshot parcial | Sim | condicionado a job | 13B/13C |

Indices recomendados, evitando redundancia:

- manter `uq_reminder_jobs_idempotency_key`;
- adicionar `(workspace_id, status, scheduled_for, next_attempt_at)` para jobs processaveis;
- adicionar `(workspace_id, status, lock_expires_at)` para lease expirada;
- adicionar `uq_outbound_messages_reminder_job_id`;
- adicionar `ix_outbound_messages_workspace_id`;
- adicionar `(workspace_id, status, next_attempt_at)` para dispatcher tenant-scoped;
- manter `uq_outbound_messages_idempotency_key`.

## 30. Plano de migration

### Fase 1 - additive schema

- adicionar colunas nullable;
- tornar `user_id` e `phone_number` nullable sem alterar uso legado;
- adicionar unique composta do job;
- adicionar indices nao destrutivos;
- nao ativar runtime novo.

### Fase 2 - auditoria e backfill

- copiar `phone_number` para `destination` quando presente;
- localizar jobs com `outbound_message_id`;
- preencher reverse link e workspace somente quando univocos;
- derivar attempts apenas sob regras da secao 31;
- listar environment, leases e limites nao inferiveis;
- abortar em conflito estrutural.

### Fase 3 - integridade

- criar unique de outbox por job;
- criar FK composta;
- criar checks condicionais de snapshot e lease;
- manter null somente para legado explicitamente permitido.

### Fase 4 - services

- escrever somente `OutboundMessage.reminder_job_id`;
- proibir write no campo antigo;
- adicionar claim service e guard em sprints separadas;
- manter scheduler legado isolado.

### Fase 5 - remocao do link antigo

- confirmar zero divergencias;
- remover leituras de compatibilidade;
- remover `ReminderJob.outbound_message_id` em migration propria;
- nao executar remocao na primeira foundation.

## 31. Backfill

Regras deterministicas:

- um job com outbox existente e unica: preencher `reminder_job_id` e `workspace_id` a partir do job;
- mais de um job apontando para a mesma outbox: reportar e abortar;
- job apontando para outbox inexistente: reportar e abortar;
- outbox sem workspace e sem job: manter legado, sem inferencia por user;
- destination: copiar de `phone_number` quando nao vazia;
- `attempt_count=NULL`: usar 0 somente se nao houver lock, timestamps de tentativa, failure reason ou outbox; caso contrario reportar;
- `max_attempts=NULL`: usar `ReminderRule.max_attempts` somente se positivo; caso contrario nao adivinhar;
- environment ausente: exigir atribuicao explicita, nunca copiar runtime atual;
- lock parcial: reportar e bloquear; nao inventar token ou expiracao;
- idempotency key conflitante: abortar.

Dados nao inferiveis permanecem fora do novo runtime ate correcao controlada.

## 32. Compatibilidade SQLite e PostgreSQL

Comportamentos comuns esperados:

- unique permite multiplos `NULL`;
- FK composta exige chave candidata unique no alvo;
- check constraints validam somente a propria linha;
- datetimes precisam de normalizacao UTC pela aplicacao.

SQLite exige:

- foreign keys habilitadas;
- batch operations para alteracoes de nullability/checks quando necessario;
- testes de upgrade/downgrade em banco limpo e banco com fixtures legadas.

PostgreSQL exige validacao especifica para:

- dois claims concorrentes;
- update condicional e row count;
- insert concorrente de outbox;
- conflito unique e recuperacao da transacao;
- lease expirada e reacquisicao;
- nivel de isolamento e locks de linha;
- retries multi-instancia.

SQLite nao comprova concorrencia de producao.

## 33. Rollback

A primeira migration deve ser predominantemente aditiva e possuir downgrade testado antes de qualquer runtime novo.

Depois que existirem outboxes de job, remover `reminder_job_id`, workspace, route ou destination pode perder informacao. Downgrade atraves dessa fronteira exige:

- nenhum registro job-originated, ou export/backup verificado;
- reconciliacao do link antigo quando ainda disponivel;
- relatorio de linhas afetadas;
- parada do worker e dispatcher;
- restauracao validada.

Nenhuma remocao destrutiva sera silenciosa.

## 34. Seguranca e LGPD

- workspace e FK composta impedem binding cross-tenant;
- destination e dado pessoal e nao entra em logs;
- lock token nao e publicado;
- provider account reference nao contem secret;
- credenciais permanecem fora do banco e do snapshot;
- eligibility completa e historicos de consentimento/opt-out nao sao copiados para outbox;
- purpose e timestamps devem seguir politica de retencao futura;
- producao continua nao autorizada;
- dados clinicos e marketing exigem revisao juridica/LGPD.

## 35. Observabilidade

Eventos futuros minimizados:

- claim acquired/rejected/expired;
- preparation started/passed/blocked/indeterminate;
- outbox created/reused/conflict;
- binding inconsistency;
- backfill conflict;
- attempt exhausted.

Campos permitidos: workspace/job/outbox IDs, environment, channel, provider route key, decision/reason e duracao. Destination, token, conteudo, credentials e dados clinicos sao proibidos.

## 36. Riscos

- migration e backfill ainda nao implementados;
- registros atuais podem conter links ou locks inconsistentes;
- alterar nullability de campos legados exige testes amplos;
- FK circular temporaria aumenta complexidade ate remover o link antigo;
- unique e claim precisam de testes PostgreSQL reais;
- TTL, retries e isolamento ainda exigem configuracao e implementacao;
- provider capability e destination validation continuam ausentes;
- dispatcher legado ainda usa `phone_number` e settings globais;
- route snapshot nao valida disponibilidade futura do provider;
- TOCTOU continua ate orquestracao transacional existir.

## 37. Plano de implementacao

1. Domain 13A - Delivery Guard design, concluida.
2. Domain 13A.1 - esta decisao, concluida.
3. Domain 13B - Delivery preparation schema foundation, concluida.
4. Domain 13C e 13C.1 - safety SQLite/PostgreSQL, concluidas.
5. Domain 13D - claim and lease service design, concluida.
6. Domain 13E - ClaimService foundation, concluida.
7. Domain 13F - claim/lease concurrency and safety PostgreSQL, proxima.
8. Domain 13G - delivery preparation transaction design.
9. DeliveryGuard core e safety tests, depois da Transacao B estar fechada.
10. Destination/provider capability, delivery windows e orchestration.

## 38. Criterios de aceite

Antes de integrar runtime:

- reverse link e unica fonte canonica;
- cardinalidade 0..1 protegida no banco;
- workspace/job validados por FK composta;
- link antigo somente read-only e com remocao planejada;
- lease completa e all-or-none;
- claim usa token e update condicional;
- tentativas de job e outbox permanecem separadas;
- null de attempts nunca e positivo;
- environment do job e snapshot da outbox sao consistentes;
- route e destination sao snapshots imutaveis;
- eligibility e fresca e ligada ao mesmo contexto;
- legado continua funcional;
- upgrade/downgrade e backfill sao testados;
- concorrencia PostgreSQL e validada antes de producao;
- nenhum provider e chamado na transacao de preparacao.

## 39. Proximas sprints

Proxima sprint:

```text
Domain 13B - Delivery preparation schema foundation
Modelo: GPT-5.6 Sol
Reasoning: Extra High
```

Escopo permitido: model changes, migration aditiva, constraints, indices, compatibilidade legado e testes de schema/upgrade/downgrade. Sem claim service, DeliveryGuard, scheduler, criacao operacional de outbox ou provider.

Extra High e justificado por FK composta, unique nullable, backfill, nullability legado, downgrade e diferencas entre SQLite e PostgreSQL.

## 40. Implementacao Domain 13B

Status: concluida como foundation persistente, sem ativacao operacional.

Migration criada: `0015_delivery_preparation_schema_foundation`, baseada em `0014_channel_policy_rule_foundation`.

Schema efetivo de `ReminderJob`:

- `environment`, `lock_expires_at` e `lock_token` adicionados como nullable na transicao;
- environments limitados a `development`, `staging` e `production`, sem default;
- checks impedem attempt negativo e max attempts nao positivo quando preenchidos;
- unique `(workspace_id, id)` suporta a FK composta da outbox;
- indices tenant-scoped suportam jobs processaveis e leases expiradas;
- lease aceita estado ausente, o par legado `locked_at`/`locked_by` ou os quatro campos completos; estado parcial, owner/token vazio e expiracao nao posterior sao rejeitados.

Schema efetivo de `OutboundMessage`:

- `workspace_id`, `reminder_job_id`, `destination`, `environment`, `purpose`, `provider`, `provider_account_reference`, `provider_route_key` e `eligibility_evaluated_at` adicionados;
- `user_id` e `phone_number` tornaram-se nullable para o novo dominio, sem alterar o fluxo legado;
- `UNIQUE(reminder_job_id)` garante no maximo uma outbox por job e permite multiplos nulos legados;
- FK composta `(workspace_id, reminder_job_id)` referencia `(ReminderJob.workspace_id, ReminderJob.id)`;
- FK direta de workspace, checks de dominios e checks de valores nao vazios foram adicionados;
- relacionamento canonico usa a FK da outbox; o relacionamento legado no job permanece view-only e sem dual-write.

Backfill deterministico:

- copia `phone_number` nao vazio para `destination`;
- preenche reverse link e workspace somente para o vinculo legado univoco;
- preenche `attempt_count=0` apenas sem qualquer evidencia de processamento;
- copia `ReminderRule.max_attempts` somente quando positivo;
- aborta antes de DDL em outbox ausente, link duplicado, lock parcial, attempt negativo ou tentativa nula ambigua;
- nunca infere environment, provider route ou workspace por usuario.

Limites transitivos:

- snapshot operacional completo ainda nao e exigido por um unico check porque registros vinculados pelo backfill nao possuem environment/route inferiveis;
- lease legado continua estruturalmente representavel, mas nao equivale a claim;
- nenhuma criacao operacional de outbox, claim, guard, scheduler ou provider foi conectada;
- concorrencia PostgreSQL ainda nao foi validada.

Validacoes: `37 passed` nos novos testes, `220 passed` na regressao direcionada e `1306 passed in 241.85s` na suite completa. Alembic current/heads em `0015_delivery_preparation_schema_foundation (head)` e check limitado aos quatro indices historicos.

Proxima sprint: `Domain 13C - Delivery preparation schema compatibility and safety tests`, com foco em PostgreSQL, constraints transitivas e cenarios adicionais de migration, sem claim operacional.

## 38. Atualizacao Domain 13C - Compatibility and safety

A fundacao 13B recebeu uma camada adicional de safety tests sem alteracao de model, migration ou runtime. Em SQLite foram comprovados:

- unique por `reminder_job_id`, rollback utilizavel e preservacao da primeira outbox;
- multiplos `NULL` legados e jobs distintos;
- FK composta, rejeicao cross-workspace, update invalido e delete restrito;
- relacionamentos ORM explicitos, fonte canonica e fonte legada view-only;
- ausencia de dual-write e representacao controlada de estados consistentes, legados e divergentes;
- lease estrutural, attempts, environment e snapshots imutaveis;
- backfill deterministico, conflitos fail-closed, downgrade bloqueado, downgrade valido e re-upgrade;
- correspondencia entre models e schema migrado;
- compatibilidade do fluxo legado e ausencia de efeitos operacionais.

O banco impede uma segunda outbox para o mesmo job e binding cross-workspace, mas nao impede toda divergencia entre as duas FKs transitivas. O service futuro devera rejeitar environment divergente, links legado/canonico incompativeis e snapshots incompletos. Remover o relacionamento canonico pelo ORM limpa o par composto `workspace_id`/`reminder_job_id`, sem alterar `ReminderJob.outbound_message_id`.

Foram implementados cinco testes PostgreSQL opt-in em `app/tests/test_delivery_preparation_postgresql.py`, com guardrail que exige URL explicita e nome de banco contendo `test`, alem de schema descartavel por execucao. Neste ambiente, `DELIVERY_PREPARATION_POSTGRESQL_URL` nao estava configurada e o Docker local estava indisponivel. Portanto, concorrencia real, migration PostgreSQL e isolamento entre sessoes continuam nao comprovados.

Execucao obrigatoria antes de claim:

```powershell
$env:DELIVERY_PREPARATION_POSTGRESQL_URL = "postgresql+psycopg://usuario:senha@localhost:5432/saas_whatsapp_test"
$env:REQUIRE_DELIVERY_PREPARATION_POSTGRESQL = "1"
.\.venv\Scripts\python.exe -m pytest -q app/tests/test_delivery_preparation_postgresql.py
```

Resultado local: `34 passed` na nova safety suite portatil; `5 skipped` PostgreSQL; suite completa `1340 passed, 5 skipped in 137.99s`. Nenhum defeito objetivo exigiu alteracao da 13B. Claim continua bloqueado ate a aprovacao PostgreSQL.

## 39. Atualizacao Domain 13C.1 - PostgreSQL aprovado

A URL SQLAlchemy com percent-encoding falhava antes da conexao porque `ConfigParser` interpretava `%` durante `set_main_option`. `alembic/env.py` agora duplica `%` somente no valor entregue ao Alembic; ao recuperar `sqlalchemy.url`, a URL logica continua inalterada, inclusive para `%3D`, `%20`, `%2F` e `%25`.

A execucao real em PostgreSQL 16 revelou e corrigiu dois defeitos independentes anteriores a `0015`: a coluna tecnica `alembic_version.version_num` era curta para revision IDs existentes e a migration `0004` usava `strftime`, exclusivo de SQLite. A tabela tecnica passa a aceitar revision IDs atuais no PostgreSQL, e o backfill de `0004` usa expressoes equivalentes por dialeto. A migration `0015` e os models nao foram alterados.

Os cinco testes PostgreSQL passaram duas vezes (`5 passed`, zero skips em cada execucao). Foram validados banco limpo, constraints, multiplos `NULL`, FK composta cross-workspace, duas sessoes concorrentes com uma unica outbox, ciclo `0014 -> 0015 -> 0014 -> 0015` e ausencia de drift novo de delivery. Suite relacionada: `81 passed`; suite completa com PostgreSQL: `1348 passed`, zero skips.

O gate PostgreSQL da 13C esta aprovado. Isso autoriza somente a proxima etapa de design; claim, lease operacional, preparacao transacional, scheduler e provider continuam inexistentes e producao nao esta autorizada.

## 40. Atualizacao Domain 13D - Claim and lease service design

O contrato canonico esta em `docs/CLAIM_AND_LEASE_SERVICE_DESIGN.md`. O futuro componente se chama `ReminderJobClaimService` e nao faz commit interno, eligibility, guard, outbox, scheduler ou provider.

Decisoes fechadas:

- `pending` due com lease vazia recebe claim inicial; `locked` com lease completa expirada permite reclaim;
- claim muda para `locked`, gera UUID v4 por job, incrementa `attempt_count`, atualiza `last_attempt_at` e limpa `next_attempt_at`;
- PostgreSQL usa clock do banco, `UPDATE ... RETURNING` individual e `FOR UPDATE SKIP LOCKED` no batch tenant-scoped;
- SQLite e apenas compatibilidade single-worker, com batch limitado a um;
- lease recomendada de 60 segundos, faixa 15-120 e ownership total maximo de 300 segundos;
- renewal/release exigem workspace, environment, owner e token; token antigo afeta zero rows;
- `lock_token` e ownership token aleatorio, nao fencing monotonico;
- outbox canonica ou link legado bloqueia claim; divergencia dual-FK falha de forma fechada;
- attempts nulos/invalidos e `attempt_count >= max_attempts` impedem claim sem transicao automatica de workflow.

Nenhum campo, constraint, model ou migration foi alterado. Proxima etapa: `Domain 13E - Claim and lease service foundation`.

## 41. Atualizacao Domain 13E - ReminderJobClaimService foundation

`ReminderJobClaimService` foi implementado sobre o schema `0015`, sem alterar model ou migration.

Garantias materializadas:

- claim individual usa update condicional tenant/environment-scoped e `RETURNING`;
- batch PostgreSQL usa `FOR UPDATE SKIP LOCKED`, ordem total e token individual;
- SQLite permanece single-worker, com batch limitado a um;
- somente `pending` desbloqueado e `locked` com lease completa expirada sao adquiridos;
- claim/reclaim incrementa attempt no mesmo statement; renewal/release/validate nao;
- outbox canonica ou link legado bloqueia claim, e divergencia dual-FK retorna estado indeterminado;
- o service faz `flush`, nunca `commit`, e nao cria ou altera outbox.

Validacoes finais: `65 passed` SQLite, ClaimService PostgreSQL `5 passed` duas vezes, regressao PostgreSQL `5 passed`, suite normal `1408 passed, 10 skipped` e suite com PostgreSQL `1418 passed`. Alembic continua em `0015_delivery_preparation_schema_foundation (head)`.

Proxima etapa: `Domain 13F - Claim and lease PostgreSQL concurrency safety`.

## 42. Atualizacao Domain 13F - Concorrencia PostgreSQL validada

O binding do schema `0015` suportou contencao real sem alteracao de model ou
migration.

- update condicional individual produziu um unico vencedor por job;
- attempts foram incrementadas somente pelo claim/reclaim comprometido;
- batch com `FOR UPDATE SKIP LOCKED` distribuiu jobs sem duplicidade;
- row locks foram pulados sem espera indevida;
- rollback removeu lease, token e incremento nao comprometidos;
- workspace, environment, outbox canonica, dual-FK e lease legado permaneceram
  nos predicates fail-closed;
- renewal, release e reclaim terminaram somente em estados completos.

Validacao: arquivo concorrente `13 passed` em cinco execucoes, regressao dirigida
PostgreSQL `122 passed`, suite normal `1408 passed, 23 skipped` e suite completa
PostgreSQL `1431 passed`, zero skips.

Alembic continua em `0015_delivery_preparation_schema_foundation (head)`, sem
drift novo e sem migration nova. Proxima etapa:
`Domain 13G - Delivery preparation transaction design`.

## 43. Atualizacao Domain 13G - Uso transacional planejado

O binding canonico sera materializado pela futura
`DeliveryPreparationService` dentro da Transacao B:

- o job sera bloqueado com row lock e validado tenant/environment-scoped;
- `OutboundMessage.reminder_job_id` sera o unico vinculo novo escrito;
- a cardinalidade continuara zero ou uma outbox por job;
- a chave canonica sera
  `reminder-job:{sha256(job.idempotency_key UTF-8)}:delivery:v1`;
- o insert e o update final do job ficarao em savepoint local;
- conflito unique reconhecido exigira recarga tenant-scoped e comparacao exata
  do snapshot antes de retornar `AlreadyPrepared`;
- conflito inconsistente, environment divergente ou dual-FK divergente falhara
  fechado, sem reparo automatico;
- o link legado `ReminderJob.outbound_message_id` nunca sera dual-written.

O schema atual suporta o caminho minimo `locked -> sent_to_outbox`, limpeza da
lease, idempotencia e snapshot operacional. Permanecem gaps documentados:
ausencia de status especifico para indeterminate, ausencia de `prepared_at`,
`failure_reason` livre, ausencia de purpose canonico no job e ausencia de
template version/content fingerprint explicitos na outbox. Nenhum gap sera
contornado por metadata livre.

## 44. Atualizacao Domain 13H - Binding observado pelo guard

O `DeliveryGuard` implementado consulta:

- `ReminderJob` por `workspace_id + id`;
- recipient, rule e event pelo mesmo workspace;
- outbox canonica por `workspace_id + reminder_job_id`;
- link legado somente para detectar binding existente ou divergente.

Ausencia de outbox canonica e comprovavel pelo schema `0015`. Outbox canonica e
legada divergentes produzem `outbox_conflict`; qualquer binding existente
produz `outbox_already_linked`. O guard nao cria, corrige ou vincula linhas.

Environment e channel sao comparados exatamente. Destination permanece
estrutural: recipient/contact ausente e indeterminate, divergencia explicita e
blocked. Provider route e um candidato interno obrigatorio no contexto, mas
capability tenant-scoped continua sem implementacao.

## Atualizacao Domain 13I - Binding observado sob safety

Safety SQLite e PostgreSQL confirmou que o guard consulta job, recipient,
rule, event e outbox canonica pelo workspace do job. Relacionamentos de outro
tenant, link legado invisivel ao workspace e dual-FK divergente nunca passam e
nao sao reparados.

A unique/FK composta do schema continua impedindo estados concorrentes
invalidos no PostgreSQL. O guard nao criou outbox, nao escreveu o link legado e
nao alterou models ou migration. Alembic permaneceu em
`0015_delivery_preparation_schema_foundation (head)`.

## Atualizacao Domain 13J - Binding usado pela transacao

O service usa exclusivamente `OutboundMessage.reminder_job_id` como binding
canonico e preserva a cardinalidade zero-ou-um pela unique existente. O insert
persiste workspace, job, environment, destination, purpose, provider,
account/route, snapshot, freshness e idempotency key derivada por SHA-256.
`ReminderJob.outbound_message_id` nunca recebe dual-write; divergencia entre
links falha fechado e nao e reparada.

Nenhum model ou migration foi alterado. O schema atual suporta a foundation.
Continuam gaps de auditoria: ausencia de `prepared_at`, template ID/version e
`content_fingerprint` na outbox e status dedicado para indeterminate. O campo
de purpose snapshot ja existe; sua resolucao canonica permanece responsabilidade
do resolver injetado, sem fallback.

## Atualizacao Domain 13K - Cardinalidade sob concorrencia

PostgreSQL confirmou exatamente uma `OutboundMessage` por `ReminderJob` com
dois e dez workers. Todos os resultados convergiram para o mesmo ID de outbox;
attempts permaneceram iguais e o link legado nao recebeu dual-write.

O conflito unique consistente foi validado com transacao concorrente fazendo
commit e rollback: commit preserva a linha existente e produz
`AlreadyPrepared`; rollback permite o insert autoritativo e produz `Prepared`.
Conflito com snapshot divergente nao e reconciliado. Estado dual-FK divergente
permanece fail-closed, sem reparo automatico. Nenhum model, constraint ou
migration foi alterado.

## Atualizacao Domain 13L - Snapshot binding e gaps bloqueantes

O mapa completo da outbox confirmou que `purpose`, route/account e language ja
possuem colunas de snapshot, mas suas fontes autoritativas ainda nao estao
vinculadas ao job. `ReminderJob` nao possui purpose, template ID ou provider
route ID. `OutboundMessage` nao preserva template ID, version, fingerprint,
recipient role nem versao de normalizacao da destination.

`AlreadyPrepared` deve comparar workspace/job, environment/channel,
idempotency, destination/normalization, purpose/role, template
ID/version/fingerprint/name/language/components, provider/account/route,
freshness, message type/body e max attempts. Campos operacionais posteriores
nao pertencem ao snapshot imutavel.

Decisao: **schema gap bloqueador (Opcao B)**. A proxima sprint exige migration
aditiva e tenant-scoped: `Domain 13M - Delivery preparation snapshot schema
foundation`. Nenhuma migration foi criada na 13L.

## Atualizacao Domain 13M - Binding persistente implementado

- Job: `purpose`, `message_template_id`, `provider`,
  `provider_account_reference`, `provider_route_key`;
- template identity: `UNIQUE(message_templates.workspace_id,
  message_templates.id)` e FK composta no job;
- route: provider/account/route completos juntos e `environment` obrigatorio
  quando o bundle existe;
- outbox: `message_template_id`, `template_version` e
  `template_content_fingerprint` completos juntos;
- outbox/template: FK composta por workspace e template ID;
- indices: `(workspace_id, message_template_id)` nos dois consumidores;
- delete policy: FK rigida, sem cascade; templates referenciadas nao devem ser
  removidas fisicamente;
- downgrade: remove indices, FKs, checks, colunas e unique auxiliar em ordem
  inversa.

Legacy null bundle permanece valido. Nao houve backfill ou dual-write. O
`AlreadyPrepared` ainda usa o contrato antigo ate builder/integracao futuros.

## Atualizacao Domain 13N - Consumo read-only dos bindings

O resolver exige purpose, template ID e route provider/account/key completos
no job. Bundle legado nulo falha fechado; nada e inferido de Event, Rule,
template key ou configuracao global. Template e carregada por
`workspace_id + message_template_id`; route e lida do job e comparada com
provider/account/environment da template. Nenhuma coluna, constraint ou
migration foi alterada.

## Atualizacao Domain 13O - Mapeamento puro do snapshot

O builder mapeia workspace/job, destination/channel/environment/purpose,
provider/account/route, eligibility time, template ID/version/fingerprint,
message type/template name/language/components, max attempts e idempotency key.
O helper existente continua preenchendo status `pending`, attempt zero,
`next_attempt_at = evaluated_at`, erros/provider message ID nulos e timestamps
pelo model/banco. `user_id`, `reminder_id`, `phone_number` e `raw_payload`
permanecem nulos; nao existe dual-write. Nenhuma coluna, constraint, index,
model ou migration foi alterado.

## Atualizacao Domain 13P - AlreadyPrepared completo

A reutilizacao compara workspace, job, environment, channel, destination,
purpose, provider, account, route, template ID, version, fingerprint, provider
template name, language, message type, components, max attempts e chave de
idempotencia. Tambem exige freshness estruturada e campos legados/raw payload
nulos. Campos mutaveis de dispatch, como status e attempt count atual, nao sao
tratados como identidade imutavel.

Qualquer divergencia falha fechado como conflito; nao cria segunda outbox e nao
repara dados silenciosamente. Jobs legados nullable continuam validos no banco,
mas purpose, template ou route incompletos nao sao preparaveis. Nenhum model,
coluna, constraint ou migration foi criado; Alembic permanece em 0016.

## Atualizacao Domain 13Q - Schema gap bloqueador

Os JSONs atuais de variable schema, template definition e outbox components
sao suficientes como storage, mas faltam bindings imutaveis. A decisao e criar
uma schema foundation antes do renderer:

- `message_templates.rendering_version`;
- `notification_recipients.destination_normalization_version`;
- outbox `recipient_role`, `destination_normalization_version`,
  `provider_template_id`, `rendering_version` e
  `rendered_components_fingerprint`.

As colunas futuras permanecerao nullable para legado, sem backfill inferido;
o fluxo novo falhara fechado. Components resolvidos ficam em
`template_components`; nao sera criada coluna de variables, rendered body ou
provider payload. Todos os novos bindings entram em `AlreadyPrepared`.

## Atualizacao Domain 13U - Uso logico dos bindings 0017

O builder puro passa a produzir os dados compativeis com os bindings criados em
0017: provider template ID, rendering version, template content fingerprint,
components tipados e rendered components fingerprint. Nenhuma coluna, constraint,
model ou migration foi alterado nesta sprint.

O internal message template ID acompanha o DTO para futura ligacao do snapshot,
mas fica deliberadamente fora do JSON canonico do rendered fingerprint. A
persistencia em `template_components` e a comparacao em `AlreadyPrepared`
permanecem pendentes para Domain 13V.

## Domain 13V — bindings operacionais

A outbox passa a persistir role, destination normalization version, provider
template ID, rendering version, components JSON-compatible ordenados e rendered
fingerprint. O snapshot não recalcula o hash. `AlreadyPrepared` compara bindings,
components e fingerprint de forma fail-closed, sem criar segunda outbox.

Nenhum model ou migration foi criado; Alembic permanece em
`0017_template_rendering_provider_component_schema_foundation`.
