# DOMAIN_EVOLUTION_PLAN

## Checkpoint Inbound A3

- processing claim futuro pertence ao `InboundEvent` persistido;
- ownership exige owner, token, fence, lease e escopo tenant/environment;
- database time governa acquire, renew, expiry, reclaim e finalize;
- stale workers não podem renovar, liberar ou finalizar claims novos;
- processing at-least-once combina fencing com efeitos idempotentes;
- eventos fora de ordem permanecem duráveis e exigem projeções versionadas;
- `0019` possui lifecycle básico, mas não ownership/fencing;
- **schema gap bloqueador: sim**;
- próxima inbound: A4 schema foundation, A5 service e A6 PostgreSQL safety;
- Domain 14L continua independente e não foi iniciada;
- produção não autorizada.

## Checkpoint Inbound A2

- Fase A2 concluiu a persistência database-only de eventos e mensagens;
- services validam identidade, workspace, environment e associação composta;
- reentrega equivalente é idempotente e divergência imutável falha fechado;
- concorrência depende da constraint autoritativa, não apenas de pré-consulta;
- savepoints locais não assumem commit/rollback do caller;
- mensagens persistidas continuam sem semântica de leitura ou atendimento;
- A3 deve desenhar claim/lease/retry do processamento inbound sem reutilizar o
  claim outbound;
- Domain 14L continua independente e não foi iniciada;
- validação: `2575 passed, 144 skipped`; PostgreSQL `2719 passed, 0 skipped`;
- Alembic `0019`; produção não autorizada.

## Checkpoint Inbound A1

- Fase A1 concluída com persistência estrutural de eventos e mensagens;
- `0019` fecha identidade externa, deduplicação e isolamento de escopo no banco;
- `Conversation` foi deliberadamente adiada para a Fase B;
- leitura e atendimento continuam fatos futuros separados do recebimento;
- A2 deve criar persistence services database-only e tenant-scoped;
- A3 permanece responsável por claim, retry e concorrência de processamento;
- Domain 14L continua independente e não foi iniciada;
- validação: `2559 passed, 139 skipped`; PostgreSQL `2698 passed, 0 skipped`;
- Alembic `0019`; produção não autorizada.

## Checkpoint Domain 14K.1

- novo domínio inbound foi desenhado sem alterar a arquitetura funcional atual;
- persistência durável precede IA, roteamento, notificação e SLA;
- Conversation usa lifecycle, attention, control, assignment e SLA separados;
- notification intent interna não reutiliza `NotificationRecipient` de eventos;
- autonomia 0–3 é versionada por serviço e defaulta para humano;
- handoff usa ownership/generation fence contra resposta automática atrasada;
- AI Orchestrator não autoriza efeito; Workflow Engine aplica policy e
  idempotência;
- futuras replies reutilizam eligibility, guards, preparation, outbox e
  send-time revalidation existentes;
- roadmap inbound A–I pode evoluir paralelamente à trilha outbound, em sprints
  isoladas;
- schema gap bloqueador: sim para Inbound A1; não para retomada da Domain 14L;
- próxima outbound recomendada: Domain 14L;
- primeira implementação inbound recomendada: Inbound A1;
- validação: `2534 passed, 133 skipped`; PostgreSQL `2667 passed, 0 skipped`;
- Alembic `0018`; produção não autorizada.

## Checkpoint Domain 14K

- boundary local pré-rede implementada com a mesma dispatch attempt;
- fence final valida ownership, lease, outcome e decisão send-time fresca;
- CAS publica somente `in_flight` e timestamp local de reserva;
- caller deve commitar antes de qualquer futura rede;
- rollback preserva `not_started`;
- provider adapter, HTTP, outcome recorder e produção continuam ausentes;
- validação: `2534 passed, 133 skipped`; PostgreSQL `2667 passed, 0 skipped`;
- próxima sprint: Domain 14L — concurrency/safety da boundary;
- Alembic `0018`; produção não autorizada.

## Checkpoint Domain 14J

- concorrência real PostgreSQL do claim operacional comprovada;
- acquire e reclaim serializados por outbox com `SKIP LOCKED`;
- somente lease `active/not_started` expirada é substituível;
- reclaim troca owner/token/attempt por CAS e respeita rollback do caller;
- renew/release concorrentes e stale fences falham fechado;
- estados unresolved nunca são convertidos em nova tentativa;
- validação: `2509 passed, 130 skipped`; PostgreSQL `2639 passed, 0 skipped`;
- próxima sprint: Domain 14K — provider invocation boundary foundation;
- Alembic `0018`; produção não autorizada.

## Checkpoint Domain 14I

- operational dispatch claim service implementado sem provider ou rede;
- mesma attempt atravessa a futura revalidation;
- ownership usa owner/token/lease e CAS fenced;
- rollback permanece controlado pelo caller;
- PostgreSQL foundation cobre `SKIP LOCKED`, persistência e stale token;
- transição `in_flight` segue fora de escopo;
- próxima sprint: Domain 14J — PostgreSQL concurrency and safety;
- depois: ProviderInvocationBoundaryService foundation;
- Alembic `0018`; produção não autorizada.

## Checkpoint Domain 14H

- fronteira claim/revalidation/invocation/outcome está documentada;
- a mesma `OutboundDispatchAttempt` atravessa revalidation e reserva de provider;
- CAS `not_started -> in_flight` é o último fence e deve ser commitado antes de
  qualquer rede;
- provider response usa nova transação e CAS por attempt/token/request identity;
- `unknown` e `lost/in_flight` bloqueiam retry automático;
- schema gap bloqueador: não;
- sequência: 14I claim service, 14J invocation boundary, 14K outcome recorder,
  14L integration safety e só depois provider adapter design;
- baseline preservado: `2485 passed, 122 skipped`; PostgreSQL `2607 passed`;
- Alembic permanece em `0018` e produção não autorizada.

## Checkpoint Domain 14G

- pipeline integrado: attempt claimed → loaders reais → compliance → guards
  `SEND` → decisão fenced;
- gate final separado relê ownership, token, lease, outbox, provider outcome e
  decisão/freshness antes de qualquer continuação futura;
- concorrência e TOCTOU foram validados em PostgreSQL com row locks reais;
- `passed` expirado ou desacoplado do fence nunca autoriza continuação;
- validação: `2485 passed, 122 skipped`; PostgreSQL `2607 passed, 0 skipped`;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- próximo passo recomendado: Domain 14H, design do claim operacional e da
  transição fenced entre revalidation e provider invocation;
- provider adapter, HTTP, envio e produção continuam ausentes e não autorizados.

## Checkpoint Domain 14F

- o bundle send-time agora vira decisão única por avaliação pura e determinística;
- compliance, DestinationGuard SEND e ProviderCapabilityGuard SEND usam o mesmo
  `evaluated_at` e precedência `blocked > indeterminate > passed`;
- persistência exige row lock e fence condicional da mesma
  `OutboundDispatchAttempt`;
- outbox terminal, binding divergente, lease expirada, ownership perdido,
  provider iniciado ou decisão anterior falham fechado;
- `passed` expira no menor prazo entre bundle, budget e lease;
- validação: `2474 passed, 118 skipped`; PostgreSQL `2592 passed, 0 skipped`;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- Domain 14G fará integration safety entre loaders e revalidation;
- claim acquisition, dispatcher, provider adapter, HTTP e produção permanecem
  posteriores e não autorizados.

## Checkpoint Domain 14E

- três loaders send-time produzem evidências atuais para compliance,
  DestinationGuard SEND e ProviderCapabilityGuard SEND;
- um compositor entrega bundle frozen, reason ordering estável, precedência e
  menor freshness;
- sources são ports injetadas, tenant/environment/attempt-scoped e read-only;
- nenhum loader inventa readiness, policy, consent, opt-out ou autorização;
- claim e decision da `OutboundDispatchAttempt` permanecem intocados;
- validação: `2455 passed, 114 skipped`; PostgreSQL `2569 passed, 0 skipped`;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- Domain 14F implementará somente a revalidation agregada e seu fence;
- Domain 14G fará integration safety antes de qualquer dispatcher;
- provider adapter, HTTP, envio e produção permanecem proibidos.

## Checkpoint Domain 14D

- Alembic avança para
  `0018_send_time_dispatch_claim_decision_schema_foundation`;
- dispatch usa entidade histórica separada da outbox e do claim de preparation;
- uma attempt preserva identity, request identity, ownership, lease, decisão e
  provider outcome;
- `active` e `lost` são estados não resolvidos mutuamente exclusivos por outbox;
- conexão perdida/timeout pode produzir `unknown`, que exige reconciliação e
  bloqueia novo claim;
- legado permanece intacto e nullable, sem inferência de attempts passadas;
- validação: `2424 passed, 109 skipped`; PostgreSQL `2533 passed, 0 skipped`;
- Alembic: `0018_send_time_dispatch_claim_decision_schema_foundation (head)`;
- Domain 14E implementará somente loaders de evidência send-time;
- Domain 14F implementará a revalidation service;
- dispatcher, provider adapter, HTTP e produção permanecem posteriores.

## Checkpoint Domain 14C

- o boundary send-time passa a exigir claim próprio da outbox;
- após claim, evidências atuais alimentam compliance, DestinationGuard SEND e
  ProviderCapabilityGuard SEND;
- decisão `passed` expira no menor `valid_until` e precisa de fence final;
- adapter/HTTP ocorre somente depois do commit e nunca dentro da transação;
- outcome externo ambíguo exige reconciliação, não resend cego;
- schema 0017 não suporta ownership/fencing de dispatch com segurança;
- sequência: 14D schema, 14E loaders, 14F service, 14G integração.

## Checkpoint Domain 14B

- loaders concretos de preparation implementados por ports injetadas;
- source records são convertidos nos DTOs exatos de DestinationGuard e
  ProviderCapabilityGuard;
- resolver composto encaixa no integration boundary criado na Domain 13Z;
- banco é acessível somente via source read-only sob `no_autoflush`;
- não há provider network, credential, fallback operacional ou estado global;
- nenhuma autorização de preparation vale para o envio;
- próximo marco: Domain 14C fecha compliance/destination/provider revalidation
  imediatamente antes do adapter.

## Checkpoint Domain 14A

- design dos três evidence loaders fechado em
  `GUARD_EVIDENCE_LOADERS_DESIGN.md`;
- dados estáveis podem ser carregados na preparação por banco/config/cache
  versionado; estado volátil deve ser revalidado no envio;
- preparation não chama provider nem executa HTTP dentro da Transaction B;
- loaders são tenant/environment-scoped, fail-closed e não levam secrets;
- cache exige versão, `evaluated_at`, `valid_until` e invalidação explícita;
- schema gap bloqueador: não;
- sequência: 14B preparation loaders, 14C send-time design, 14D send-time
  loaders; dispatcher somente depois.

## Checkpoint Domain 13Z

- preparation executa DestinationGuard e ProviderCapabilityGuard antes do rendering;
- evidence loader permanece uma porta injetada, sem implementação oculta;
- a fronteira PII/snapshot/outbox está protegida por decisões fail-closed;
- preparação bem-sucedida não substitui revalidação send-time;
- próximo marco: desenhar loaders tenant-scoped/freshness e depois a
  orquestração send-time, mantendo provider/HTTP fora até revisão específica.

## Checkpoint Domain 13Y

- ProviderCapabilityGuard foundation concluída como componente puro e desacoplado;
- provider/account/route/template/components e evidence/freshness são executáveis;
- kill switch, feature flag e rate readiness falham fechado;
- preparation e send continuam avaliações independentes;
- não existe integração com DeliveryGuard, DestinationGuard, rendering ou outbox;
- Domain 13Z permanece a integração segura dos dois guards em preparation;
- send-time orchestration, dispatcher, provider HTTP e produção continuam posteriores.

## Checkpoint Domain 13X

- DestinationGuard foundation concluída como componente puro e desacoplado;
- preparation/send, tenant scope, E.164 v1, policy e freshness são executáveis;
- não existe integração com DeliveryGuard, rendering, snapshot ou outbox;
- Domain 13Y: `ProviderCapabilityGuard foundation`;
- Domain 13Z permanece a integração segura dos dois guards;
- dispatcher, provider HTTP e produção continuam posteriores e não autorizados.

## Checkpoint Domain 13W

- design canônico criado em `DESTINATION_AND_PROVIDER_CAPABILITY_GUARDS_DESIGN.md`;
- preparation-time e send-time são julgamentos separados e obrigatórios;
- APIs, DTOs, reason codes, freshness, PII, readiness e kill switch foram fechados;
- schema gap bloqueador: não;
- Domain 13X: `DestinationGuard foundation`;
- Domain 13Y: `ProviderCapabilityGuard foundation`;
- Domain 13Z: `Guard integration safety`;
- dispatcher, provider HTTP e produção permanecem posteriores e não autorizados.

## Visao central

A evolucao de dominio deve seguir a frase:

"Alguem cria um evento para alguem ser avisado."

Essa visao separa quatro responsabilidades que hoje estao compactadas em `Reminder`:

- quem cria;
- qual evento existe;
- quem deve ser avisado;
- como, quando e para quem escalar.

## Entidades futuras

### `Workspace`

Agrupa contexto operacional.

Exemplos:

- workspace pessoal;
- clinica;
- consultorio;
- pequeno negocio;
- familia/cuidador.

### `WorkspaceMember`

Liga usuarios internos ao workspace.

Exemplos:

- dono;
- recepcao;
- profissional;
- cuidador;
- admin.

### `Contact`

Representa a pessoa que pode receber aviso.

Exemplos:

- o proprio usuario;
- paciente;
- cliente;
- familiar;
- cuidador.

### `Event`

Representa o compromisso/tarefa em si.

Exemplos:

- lembrete pessoal;
- consulta;
- retorno;
- procedimento;
- medicamento;
- tarefa de cuidado.

### `NotificationRecipient`

Define quem sera avisado sobre um evento e em qual papel.

Exemplos:

- paciente como destinatario principal;
- recepcao como responsavel por escalonamento;
- cuidador como responsavel secundario.

### `ReminderRule`

Define quando avisar.

Exemplos:

- 24 horas antes;
- 2 horas antes;
- no horario do evento;
- recorrencia futura.

### `ReminderJob`

Instancia executavel de uma regra.

Exemplos:

- enviar WhatsApp ao paciente hoje as 8h;
- reenviar se falhou;
- registrar status de entrega.

### `MessageTemplate`

Define texto aprovado por canal e caso de uso.

Exemplos:

- lembrete de consulta;
- confirmacao;
- remarcacao;
- aviso ao cuidador.

### `MessageLog` evoluido

Mantem historico de mensagens com referencias estruturadas.

Campos futuros provaveis:

- `workspace_id`;
- `event_id`;
- `contact_id`;
- `recipient_id`;
- `inbound_message_id`;
- `delivery_job_id`.

### `InboundMessage`

Representa mensagem recebida antes de virar intent ou acao.

Ajuda a separar entrada bruta, idempotencia e interpretacao.

### `ResponseIntent`

Representa intencao extraida de uma resposta.

Exemplos:

- confirmar;
- cancelar;
- pedir remarcacao;
- tirar duvida;
- mensagem fora de contexto.

### `EscalationRule`

Define o que fazer quando o destinatario nao responde ou falha.

Exemplos:

- avisar recepcao apos 2 horas sem resposta;
- avisar cuidador se medicamento nao foi confirmado;
- criar tarefa interna.

### `Escalation`

Registro concreto de uma escalacao executada ou pendente.

### `AuditLog`

Registro de acao administrativa.

Exemplos:

- recepcao criou evento;
- usuario cancelou consulta;
- cuidador alterou regra.

### `ConsentLog`

Registro de consentimento e base legal.

Essencial para pacientes, familiares e comunicacoes por WhatsApp.

## Como o fluxo pessoal atual se encaixa

O fluxo atual deve continuar funcionando como caso especial:

- `User` atual vira usuario autenticado/identificado;
- `Workspace personal` e criado para o usuario;
- `Contact self` representa a propria pessoa;
- `Event personal_reminder` representa o lembrete;
- `NotificationRecipient target` aponta para `Contact self`;
- `ReminderRule` representa o horario unico;
- `ReminderJob` representa a entrega concreta;
- `OutboundMessage` continua como outbox enquanto a camada nova amadurece.

## Como clinica se encaixa

Modelo alvo:

- `Workspace clinic`;
- `WorkspaceMember` para recepcao, profissional e admin;
- `Contact patient`;
- `Event appointment`;
- `NotificationRecipient` para paciente;
- `ReminderRule` para avisos antes da consulta;
- `ResponseIntent` para confirmar, cancelar ou pedir remarcacao;
- `EscalationRule` para avisar recepcao se paciente nao responder.

Fluxo esperado:

1. recepcao cria consulta;
2. paciente recebe aviso;
3. paciente responde confirmando, cancelando ou pedindo remarcacao;
4. clinica acompanha status;
5. se nao houver resposta, recepcao recebe escalacao.

## Como cuidador/familia se encaixa

Modelo alvo:

- `Workspace caregiver`;
- `WorkspaceMember` para cuidador/responsavel;
- `Contact family_member` para pessoa assistida;
- `Event medication` ou `Event task`;
- `NotificationRecipient` para pessoa assistida;
- `EscalationRule` para cuidador/familiar.

Fluxo esperado:

1. responsavel cria evento;
2. pessoa assistida recebe lembrete;
3. pessoa confirma ou ignora;
4. cuidador e avisado em caso de falha ou ausencia de resposta.

## Ordem incremental de implementacao

1. Documentar dominio e compatibilidade.
2. Criar `Workspace` e `Contact` sem mudar fluxo atual.
3. Criar camada de compatibilidade para mapear lembrete pessoal.
4. Criar `Event` em paralelo ao `Reminder`.
5. Criar `NotificationRecipient` e `ReminderRule`.
6. Alinhar `ReminderJob` com `OutboundMessage`.
7. Criar fluxo minimo de clinica em modo interno/mock.
8. Suportar respostas de paciente.
9. Criar escalacao para recepcao/cuidador.
10. Adicionar consentimento e auditoria.
11. Evoluir painel/admin.

## Principio de migracao

Nao apagar `Reminder` agora.

A evolucao deve ser paralela, com camada de compatibilidade, ate o fluxo novo provar estabilidade em testes e uso controlado.

## AI Automation Layer acima do Event Engine

A camada futura de IA deve ficar acima do `Event Engine`.

Ela nao substitui `Workspace`, `Contact`, `Event`, `NotificationRecipient`, `ReminderRule` ou `ReminderJob`. A funcao dela e interpretar comandos naturais e transformar intencao em plano estruturado.

Fluxo conceitual:

1. usuario descreve uma regra em linguagem natural;
2. AI Automation Layer interpreta a intencao;
3. Automation Planning Layer gera um plano em modo draft;
4. humano confirma quando houver risco operacional;
5. Event Engine cria eventos, destinatarios e regras;
6. Execution Engine agenda e executa;
7. Provider Layer envia pelo canal correto;
8. Audit/Consent Layer registra decisao, consentimento e resultado.

Regra arquitetural: a IA nao deve conversar diretamente com a API da Meta. Envio real sempre passa pelo motor de automacao e pelo provider configurado.

## Atualizacao Domain 1A - Workspace e Contact foundation

A fundacao inicial de dominio foi criada com tres entidades paralelas ao fluxo atual:

- `Workspace`: representa o contexto operacional, como uso pessoal, clinica, negocio ou cuidador;
- `WorkspaceMember`: relaciona usuarios existentes a workspaces com papel simples;
- `Contact`: representa pessoas que poderao receber avisos, confirmacoes ou mensagens futuras.

Nesta etapa, essas entidades ainda nao substituem `Reminder`, `PendingReminder`, scheduler, webhook ou outbox.

A proxima etapa recomendada e `Domain 1B - Backfill`, criando workspace pessoal e contact self para usuarios existentes de forma idempotente.

## Atualizacao Domain 1B - Backfill pessoal

Foi criado um backfill idempotente para alinhar usuarios existentes com a fundacao `Workspace` e `Contact`.

Para cada usuario existente, o processo garante:

- `Workspace` pessoal do tipo `personal`;
- `WorkspaceMember` com role `owner`;
- `Contact` com `kind="self"` usando o telefone do usuario.

O backfill nao migra `Reminder` para `Event`, nao altera `PendingReminder`, nao conecta o fluxo atual ao workspace e nao dispara mensagens.

A proxima etapa recomendada e `Domain 1C - Services de Workspace e Contact`, para padronizar operacoes auxiliares antes de criar `Event`.


## Atualizacao Domain 1C - Services de Workspace e Contact

Foram criados services minimos para padronizar operacoes da fundacao de dominio:

- `WorkspaceService`: cria, busca e garante workspace pessoal, membership e listagem de workspaces por usuario;
- `ContactService`: cria, busca e garante contato dentro de workspace, incluindo `Contact self`.

O backfill pessoal passou a reaproveitar esses services, mantendo idempotencia e comportamento anterior.

Esta sprint nao conecta `Reminder` ao workspace, nao cria `Event`, nao altera webhook/parser/scheduler/outbox e nao ativa envio real.

A proxima etapa recomendada e `Domain 1D - Testes de compatibilidade e protecao do fluxo legado`.

## Atualizacao Domain 1D - Protecao do fluxo legado

Foram adicionados testes de compatibilidade para garantir que a nova fundacao de dominio nao acopla nem quebra o fluxo pessoal antigo.

Os testes protegem:

- independencia estrutural de `Reminder` em relacao a `Workspace`, `Contact` e futuro `Event`;
- confirmacao de `PendingReminder` sem depender de `Contact`;
- webhook legado sem exigencia ou criacao automatica de workspace/contact;
- scheduler processando lembretes legados mesmo quando dados de dominio existem.

Nao foi criada migration. `Event`, CRM, IA, campanhas e fluxo de clinica continuam para sprints futuras.

A proxima etapa recomendada e `Domain 2A - Compatibility Layer entre Reminder e futuro Event`.

## Atualizacao Domain 2A - Compatibility Layer entre Reminder e futuro Event

Foi adicionada uma camada de compatibilidade para ler um `Reminder` legado como um evento pessoal legado, sem criar a entidade persistida `Event`.

A representacao `LegacyEventView` preserva a identidade de origem (`source_type="reminder"` e `source_id`), tipo conceitual (`legacy_personal_reminder`), texto, data agendada, status, timestamps e metadados de origem.

Essa camada nao exige `Workspace` nem `Contact`; nesta etapa `workspace_id` e `contact_id` permanecem `None` para lembretes legados.

Nao houve migration, migracao de dados, alteracao em `Reminder`, webhook, parser, scheduler, outbox ou WhatsApp real.

A proxima etapa recomendada e `Domain 2B - Event model design document ou Event foundation planning`.

## Atualizacao Domain 2B - Event model design document

Foi criado `docs/EVENT_MODEL_DESIGN.md` para formalizar o desenho futuro de `Event` antes de qualquer migration.

O design recomenda que `Event` nasca em paralelo ao fluxo legado, com `workspace_id` obrigatorio, `created_by_user_id`, tipo, status, descricao, data principal e timezone como base minima.

`Reminder` continua sendo o fluxo real atual e permanece protegido pela camada `ReminderEventCompatibilityService`. A primeira implementacao de `Event` nao deve alterar webhook, parser, scheduler, outbox ou WhatsApp real.

O design tambem documenta a futura relacao com `Contact`, `NotificationRecipient`, `ReminderRule`, `ReminderJob`, outbox, IA e CRM.

A proxima etapa recomendada e `Domain 2C - Event model foundation`.

## Atualizacao Domain 2C - Event model foundation

Foi criada a fundacao minima de `Event` em paralelo ao `Reminder`.

O model/tabela `events` foi criado com `workspace_id` obrigatorio, `primary_contact_id` opcional, `created_by_user_id` opcional, campos de tipo/status, janela temporal, rastreabilidade de origem e timestamps.

`Event` ainda nao participa do fluxo de webhook, parser, confirmacao, scheduler, outbox ou envio real. Nao houve migracao de dados de `Reminder` nem alteracao na tabela `Reminder`.

A proxima etapa recomendada e `Domain 2D - EventService foundation`.

## Atualizacao Domain 2D - EventService foundation

Foi criado `EventService` como camada interna minima para operar `Event` sem conectar ao fluxo legado.

O service centraliza criacao, busca por id, busca segura por workspace, listagem por workspace, listagem de eventos futuros e atualizacao simples de status.

Tambem valida tipos/status permitidos e garante que `primary_contact_id`, quando informado, pertence ao mesmo workspace do evento.

Nao houve migration nova. `Reminder`, webhook, parser, scheduler, outbox e WhatsApp real continuam preservados.

A proxima etapa recomendada e `Domain 2E - Event compatibility and safety tests`.

## Domain 2E - Event compatibility and safety tests

Status: concluido.

Objetivo: reforcar, por testes, que `Event` e `EventService` continuam paralelos ao fluxo legado de `Reminder`.

Entregue:

- `app/tests/test_event_legacy_safety.py` com testes focados em compatibilidade e ausencia de efeitos colaterais;
- protecao de que confirmacao de `PendingReminder` nao cria `Event`;
- protecao de que o webhook legado com confirmacao nao cria `Event`;
- protecao de que o scheduler processa `Reminder` vencido e ignora `Event` vencido;
- protecao de que `source_type="reminder"` e `source_id` em `Event` nao disparam outbox nem alteram `Reminder`;
- protecao de que `ReminderEventCompatibilityService` nao cria linha em `events`;
- reforco de isolamento por workspace em listagem futura e update de status.

Nao houve migration nova. Nao houve alteracao em webhook, parser, scheduler, outbox, modelo `Reminder`, modelo `Event` ou fluxo de produto.

Estado esperado apos a sprint:

- Alembic: `0007_event_model_foundation (head)`;
- pytest: `217 passed`.

Proxima etapa recomendada: `Domain 3A - NotificationRecipient design document`.
## Domain 3A - NotificationRecipient design document

Status: concluido.

Objetivo: documentar o desenho tecnico da futura entidade `NotificationRecipient`, responsavel por representar quem deve receber notificacoes relacionadas a um `Event`.

Entregue:

- `docs/NOTIFICATION_RECIPIENT_DESIGN.md`;
- definicao de objetivo, casos de uso, papeis, canais, campos minimos, status e response status;
- relacao futura com `Event`, `Contact`, `Workspace`, `ReminderRule`, `ReminderJob`, `OutboundMessage`, escalonamento, CRM e IA operacional;
- riscos de workspace, consentimento, LGPD, duplicidade e acoplamento indevido com provider;
- decisao de manter `NotificationRecipient` fora do fluxo legado por enquanto.

Nao houve codigo funcional, model SQLAlchemy, tabela, migration, endpoint, alteracao em `Reminder`, webhook, parser, scheduler, outbox ou WhatsApp real.

Estado esperado apos a sprint:

- Alembic: `0007_event_model_foundation (head)`;
- pytest: `217 passed`.

Proxima etapa recomendada: `Domain 3B - NotificationRecipient model foundation`.
## Domain 3B - NotificationRecipient model foundation

Status: concluido.

Objetivo: criar a fundacao minima de `NotificationRecipient` como entidade paralela para representar quem deve receber notificacoes relacionadas a um `Event`.

Entregue:

- `app/models/notification_recipient.py`;
- `alembic/versions/0008_notification_recipient_foundation.py`;
- `app/tests/test_notification_recipient_model_foundation.py`;
- tabela `notification_recipients` com FKs para `workspaces`, `events` e `contacts`;
- checks simples para `role`, `channel`, `status` e `response_status`;
- indices por `workspace_id`, `event_id`, `contact_id`, `status` e `(workspace_id, event_id)`;
- relacionamentos ORM simples com `Workspace`, `Event` e `Contact`;
- testes de criacao, campos obrigatorios, contact opcional/associado, multiplos recipients, valores validos/invalidos, destination opcional e compatibilidade com `Reminder` legado.

Nao houve integracao com scheduler, outbox, webhook, parser, WhatsApp real, `ReminderRule`, `ReminderJob`, clinica, CRM, IA, campanhas ou painel.

`Reminder` continua sendo o fluxo real atual. Nao houve migracao de dados.

Estado esperado apos a sprint:

- Alembic: `0008_notification_recipient_foundation (head)`;
- pytest: `250 passed`.

Proxima etapa recomendada: `Domain 3C - NotificationRecipientService foundation`.
## Domain 3C - NotificationRecipientService foundation

Status: concluido.

Objetivo: criar `NotificationRecipientService` como camada interna minima para operar recipients sem conectar envio, scheduler, outbox, webhook ou parser.

Entregue:

- `app/services/notification_recipient_service.py`;
- `app/tests/test_notification_recipient_service.py`;
- criacao de recipients com validacao de `workspace_id`, `event_id` e `contact_id` opcional;
- validacao de que o `Event` pertence ao workspace informado;
- validacao de que o `Contact`, quando informado, pertence ao mesmo workspace;
- busca segura por workspace;
- listagem por evento e por workspace;
- listagem de recipients ativos por evento;
- atualizacao simples de `status` e `response_status` dentro do workspace;
- testes garantindo que destination nao cria outbox e que o scheduler ignora recipients.

Nao houve migration nova. A sprint usa a tabela `notification_recipients` criada em `0008_notification_recipient_foundation`.

Nao houve chamada ao WhatsApp/Meta, integracao com scheduler/outbox, alteracao de webhook/parser, alteracao em `Reminder`, nem implementacao de `ReminderRule`, `ReminderJob`, clinica, CRM, IA ou campanhas.

Estado esperado apos a sprint:

- Alembic: `0008_notification_recipient_foundation (head)`;
- pytest: `272 passed`.

Proxima etapa recomendada: `Domain 3D - NotificationRecipient compatibility and safety tests`.
## Domain 3D - NotificationRecipient compatibility and safety tests

Status: concluido.

Esta sprint consolidou `NotificationRecipient` como entidade paralela e segura. O objetivo foi provar que recipients podem existir e ser operados internamente sem acionar envio, outbox, scheduler, webhook, parser ou WhatsApp real.

Decisoes consolidadas:

- `NotificationRecipient` nao representa autorizacao para envio;
- `destination` e apenas dado operacional futuro, nao gatilho de mensagem;
- scheduler atual continua processando somente `Reminder` legado;
- webhook e parser continuam independentes de recipients;
- updates de `Event` nao mutam recipients automaticamente;
- isolamento por `workspace_id` continua obrigatorio em operacoes de service.

Proxima etapa recomendada: `Domain 4A - ReminderRule design document`.
## Domain 4A - ReminderRule design document

Status: concluido.

Esta sprint definiu `ReminderRule` como a entidade futura que responde quando, como e sob quais condicoes um `NotificationRecipient` deve ser avisado sobre um `Event`.

Decisoes consolidadas:

- `Event` continua respondendo qual e o compromisso/evento;
- `NotificationRecipient` continua respondendo quem deve ser avisado;
- `ReminderRule` respondera quando e sob quais condicoes avisar;
- `ReminderJob` sera a execucao concreta futura;
- rule nao envia, nao cria outbox e nao chama provider;
- rule nao substitui consentimento, opt-out ou template aprovado;
- `Reminder` legado continua sendo o fluxo real atual.

Proxima etapa recomendada: `Domain 4B - ReminderRule model foundation`.
## Domain 4B - ReminderRule model foundation

Status: concluido.

Esta sprint criou `ReminderRule` como fundacao paralela. A entidade responde quando, como e sob quais condicoes um recipient devera ser avisado no futuro, mas ainda nao executa nada.

Decisoes consolidadas:

- `ReminderRule` referencia `workspace_id` e `event_id`;
- `notification_recipient_id` e opcional nesta fundacao;
- `type`, `status` e `channel` usam checks simples;
- rule nao cria `ReminderJob`, `OutboundMessage` ou `Reminder`;
- scheduler, webhook, parser e WhatsApp real continuam preservados;
- consentimento, opt-out e templates seguem como pre-condicoes futuras para execucao real.

Proxima etapa recomendada: `Domain 4C - ReminderRuleService foundation`.
## Domain 4C - ReminderRuleService foundation

Status: concluido.

Esta sprint criou `ReminderRuleService` como camada interna minima para operar rules. O service valida workspace, event e recipient antes de criar/listar/atualizar regras.

Decisoes consolidadas:

- operacoes operacionais de rule devem receber `workspace_id`;
- criar rule valida que o `Event` pertence ao workspace informado;
- recipient opcional deve pertencer ao mesmo workspace e event;
- `channel="whatsapp"` continua sendo apenas dado de regra, nao envio;
- `template_key` continua sendo apenas chave futura, nao template aprovado;
- service nao cria `ReminderJob`, outbox, reminder ou envio.

Proxima etapa recomendada: `Domain 4D - ReminderRule compatibility and safety tests`.
## Domain 4D - ReminderRule compatibility and safety tests

Status: concluido.

Esta sprint consolidou a seguranca de `ReminderRule` antes de qualquer desenho de execucao.

Decisoes consolidadas:

- `ReminderRule` e `ReminderRuleService` continuam entidades paralelas ao fluxo legado;
- criar ou atualizar rule nao cria reminder, pending, outbox ou job;
- scheduler atual continua restrito a `Reminder` legado;
- webhook/parser continuam independentes de rules;
- `channel="whatsapp"`, `template_key`, `requires_response` e `max_attempts` nao autorizam envio;
- `ReminderJob` ainda nao existe e deve ser desenhado antes de qualquer execucao;
- integracoes futuras devem preservar workspace, consentimento, opt-out, templates e idempotencia.

Proxima etapa recomendada: `Domain 5A - ReminderJob design document`.
## Domain 5A - ReminderJob design document

Status: concluido.

Esta sprint definiu `ReminderJob` como a entidade futura que representa uma execucao concreta de aviso derivada de `ReminderRule`.

Decisoes consolidadas:

- `ReminderJob` respondera qual aviso concreto foi agendado;
- `ReminderJob` nao chama provider e nao envia diretamente;
- scheduler futuro deve processar jobs, nao rules;
- outbox futura deve ser criada ou reutilizada de forma idempotente por job;
- `idempotency_key` deve considerar workspace, event, rule, recipient e horario;
- lock e concorrencia sao obrigatorios antes de multi-instancia;
- consentimento, opt-out e template aprovado sao pre-condicoes de envio real;
- `Reminder` legado continua sendo o fluxo real atual.

Proxima etapa recomendada: `Domain 5B - ReminderJob model foundation`.
## Domain 5B - ReminderJob model foundation

Status: concluido.

Esta sprint criou `ReminderJob` como fundacao paralela. A entidade representa execucoes concretas futuras, mas ainda nao executa nada.

Decisoes consolidadas:

- `ReminderJob` referencia `workspace_id`, `event_id`, `notification_recipient_id` e `reminder_rule_id`;
- `outbound_message_id` e opcional e nao cria outbox automaticamente;
- `idempotency_key` e obrigatoria e unica;
- `status` e `channel` usam checks simples;
- campos de lock e retry/backoff existem apenas como metadados de foundation;
- flags de consentimento, opt-out e template aprovado nao executam validacao real ainda;
- scheduler, outbox, webhook, parser, WhatsApp real e `Reminder` legado continuam preservados.

Proxima etapa recomendada: `Domain 5C - ReminderJobService foundation`.
## Domain 5C - ReminderJobService foundation

Status: concluido.

Esta sprint criou `ReminderJobService` como camada interna minima para operar jobs com isolamento por workspace e idempotencia.

Decisoes consolidadas:

- operacoes operacionais de job devem receber `workspace_id`;
- criar job valida que `Event`, `NotificationRecipient` e `ReminderRule` pertencem ao mesmo workspace;
- recipient deve pertencer ao mesmo event do job;
- rule deve pertencer ao mesmo event do job;
- rule com `notification_recipient_id` preenchido deve bater com o recipient do job;
- `idempotency_key` passa a ter geracao centralizada no service;
- listagens de pending/due apenas listam dados, sem processamento;
- lock/retry metadata nao executam lock real, retry real, outbox ou envio.

Proxima etapa recomendada: `Domain 5D - ReminderJob compatibility and safety tests`.
## Domain 5D - ReminderJob compatibility and safety tests

Esta etapa reforcou a regra de evolucao paralela: `ReminderJob` existe como execucao concreta futura, mas nao participa do fluxo real atual.

Decisoes consolidadas:

- scheduler legado continua processando apenas `Reminder`;
- `ReminderJob` nao cria outbox nem dispara provider;
- `ReminderJobService` apenas cria, lista e atualiza metadados/status;
- due jobs podem ser listados, mas nao processados;
- idempotencia protege duplicidade por `idempotency_key`;
- isolamento por workspace deve permanecer obrigatorio;
- consentimento, opt-out e template aprovado seguem como guardrails futuros antes de qualquer envio real.

Proxima etapa recomendada: `Domain 6A - Delivery Guardrails design document`.

## Domain 6A - Delivery Guardrails design document

Esta etapa adicionou o design da camada que respondera se uma execucao concreta (`ReminderJob`) pode virar tentativa de entrega.

Decisoes consolidadas:

- `DeliveryGuardrails` deve existir antes de conectar jobs ao outbox;
- scheduler futuro processa jobs, nao rules, mas nao decide consentimento/template/opt-out;
- outbox so nasce apos guardrails aprovarem;
- provider nunca e chamado diretamente por job, scheduler, parser ou IA;
- consentimento deve ter escopo por workspace/contact/channel/destination;
- opt-out ativo prevalece sobre consentimento;
- template aprovado nao substitui consentimento;
- canal permitido nao ignora opt-out;
- auditoria e minimizacao de dados sao requisitos de primeira classe.

Proxima etapa recomendada: `Domain 6B - ConsentLog model foundation`.

## Domain 6B - ConsentLog model foundation

Esta etapa adicionou a fundacao de consentimento auditavel ao dominio futuro de delivery.

Decisoes consolidadas:

- consentimento deve ser registrado por workspace/contact/channel/destination;
- ausencia, revogacao ou expiracao ainda nao sao interpretadas nesta sprint;
- historico multiplo e permitido para preservar auditoria;
- `ConsentLog` nao substitui `OptOutGuard` nem `TemplateGuard`;
- `ConsentLog` nao autoriza envio real sozinho;
- `ConsentLog` nao se conecta a scheduler, outbox, webhook, parser ou provider;
- `Reminder` legado continua sendo o fluxo real atual.

Proxima etapa recomendada: `Domain 6C - ConsentLogService foundation`.

## Domain 6C - ConsentLogService foundation

Esta etapa adicionou a camada interna minima para operar o historico de consentimento.

Decisoes consolidadas:

- `ConsentLogService` cria novos registros, mas nao altera registros historicos existentes;
- concessao e revogacao sao fatos auditaveis independentes;
- revogacao pode existir mesmo sem concessao anterior;
- o estado resolvido pode ser `granted`, `revoked`, `expired` ou `unknown`;
- revogacao prevalece quando ha empate de horario efetivo;
- consultas sempre devem respeitar workspace/contact/channel/destination;
- o service nao decide se uma mensagem pode ser entregue;
- `OptOutGuard`, `TemplateGuard`, `ChannelPolicy` e `DeliveryGuard` continuam pendentes;
- `Reminder` legado continua sendo o fluxo real atual.

Proxima etapa recomendada: `Domain 6D - ConsentLog compatibility and safety tests`.

## Domain 6D - ConsentLog compatibility and safety tests

Esta etapa adicionou testes dedicados para consolidar `ConsentLogService` como historico auditavel, nao como motor de entrega.

Decisoes consolidadas:

- `granted`, `revoked`, `expired` e `unknown` nao criam `OutboundMessage`, nao alteram `ReminderJob` e nao chamam provider;
- scheduler, webhook, parser, `Reminder`, `PendingReminder` e o dominio de jobs continuam independentes de `ConsentLog`;
- historico permanece append-only, e a expiracao e apenas resolvida em leitura;
- revogacao posterior, inclusive em empate temporal, prevalece dentro do mesmo escopo;
- workspace, contact, channel, destination e consent_type nao podem vazar estado entre escopos.

Nao houve migration, model, endpoint ou integracao de entrega. Proxima etapa recomendada: `Domain 7A - Opt-out domain and guard design`.

## Domain 7A - Opt-out domain and guard design

Esta etapa documentou o proximo guardrail de entrega sem criar dominio executavel. `OptOutLog` sera historico append-only de `opted_out` e `resubscribed`; `OptOutService` operara fatos, e `OptOutGuard` decidira bloqueio sem criar outbox ou chamar provider.

Decisoes consolidadas:

- opt-out vigente prevalece sobre consentimento concedido;
- reentrada nao recria consentimento e so pode encerrar bloqueio no mesmo escopo;
- `all` bloqueia escopos no mesmo contexto; escopos especificos nao sao ampliados silenciosamente;
- empate temporal favorece `opted_out`;
- historico e consultas devem respeitar workspace/contact/channel/destination/scope.

Nao houve codigo, migration ou integracao. Proxima etapa recomendada: `Domain 7B - OptOutLog model foundation`.

## Domain 7B - OptOutLog model foundation

Esta etapa criou a fundacao persistente de opt-out em paralelo ao fluxo legado.

Decisoes consolidadas:

- `OptOutLog` registra fatos append-only e nao calcula estado atual;
- actions aceitas: `opted_out` e `resubscribed`;
- scopes aceitos: `all`, `transactional`, `reminder` e `marketing`;
- channels seguem o conjunto atual do dominio, incluindo `in_app`;
- FKs garantem workspace/contact existentes, mas o futuro service validara que ambos pertencem ao mesmo tenant;
- nao ha unique constraint historica, cascade destrutivo ou integracao de entrega.

Alembic avanca para `0012_opt_out_log_foundation`. Proxima etapa recomendada: `Domain 7C - OptOutService foundation`.

## Domain 7C - OptOutService foundation

Esta etapa criou a camada interna de historico de opt-out, ainda separada de decisao de entrega.

Decisoes consolidadas:

- `OptOutService` registra novos fatos, sem update, delete ou upsert;
- `OptOutState` expõe somente `opted_out`, `resubscribed` e `unknown`;
- leitura e resolucao validam workspace/contact/channel/destination/scope e nao misturam tenants;
- `effective_at` define aplicabilidade por `as_of`; fatos futuros sao ignorados;
- empate no mesmo instante efetivo favorece `opted_out`;
- `all` permanece escopo exato e ainda nao bloqueia entrega automaticamente.

## Domain 7D - Opt-out compatibility and safety tests

Esta etapa validou a fronteira de seguranca da service sem ampliar o dominio operacional.

- o historico de opt-out nao altera webhook, parser, scheduler, jobs, outbox ou provider;
- consentimento e opt-out seguem trilhas de auditoria independentes;
- `as_of`, tenant, destination e scope exato permanecem deterministas;
- `scope="all"` nao foi promovido a regra de bloqueio nesta camada;
- reentrada encerra apenas o estado historico correspondente e nao concede consentimento.

## Domain 8A - Template approval and Template Guard design

O catalogo futuro foi separado da decisao de entrega.

- `MessageTemplate` representara o ultimo estado interno conhecido, isolado por workspace, canal, provider, idioma e versao;
- `template_key` em rules/jobs nao comprova template aprovado ou permitido;
- status interno ativo e status externo aprovado serao necessarios, nunca suficientes;
- idioma, finalidade, categoria, ambiente, conta e variaveis serao avaliados de forma conservadora;
- `TemplateGuard` sera read-only e nao substituira consentimento, opt-out, Channel Policy ou Delivery Eligibility.

Nao houve implementacao. Proxima etapa recomendada: `Domain 8B - MessageTemplate model foundation`.

## Domain 8B - MessageTemplate model foundation

A fundacao persistente do catalogo agora existe em paralelo ao fluxo legado.

- `MessageTemplate` pertence obrigatoriamente a um workspace;
- `provider_account_reference` e obrigatoria, limitada e nao secreta para evitar ambiguidade de `NULL` na unicidade entre SQLite e PostgreSQL;
- provider ID/name, fingerprint, schemas, components e timestamps de lifecycle sao opcionais;
- estados `draft`, `pending`, `rejected`, `disabled`, `active` e `approved` podem ser auditados sem executar acao;
- nao existem relacionamentos com rules, jobs, outbox, consentimento ou opt-out.

Alembic avanca para `0013_message_template_foundation`. Proxima etapa recomendada: `Domain 8C - MessageTemplateService foundation`.

## Domain 8C - MessageTemplateService foundation

O catalogo persistente ganhou uma camada transacional sem efeitos de entrega. `MessageTemplateService` cria e consulta templates exclusivamente no workspace, usa a identidade logica exata e preserva todas as versoes anteriores ao criar uma nova versao explicita.

- status interno e status externo conhecido permanecem separados;
- observacoes externas atualizam apenas os fatos de provider e `last_synced_at`;
- `active` ou `approved` nao selecionam, renderizam nem autorizam entrega;
- rules, jobs e outbox continuam usando apenas `template_key`, sem snapshot ou relacao com o catalogo.

Nao houve migration nem integracao com provider. Proxima etapa recomendada: `Domain 8D - Template compatibility and safety tests`.

## Domain 8D - Template compatibility and safety tests

A camada de catalogo foi validada contra os dominios existentes sem conectar fluxos. Os safety tests confirmam que templates e seus status nao alteram Reminder, ReminderRule, ReminderJob, OutboundMessage, ConsentLog ou OptOutLog.

Nenhum campo de catalogo, inclusive `template_key`, `active + approved`, ambiente, conta ou identidade externa, seleciona ou autoriza entrega. A proxima camada continuara sendo decisao read-only, nao integracao operacional: `Domain 8E - TemplateGuard foundation`.

## Domain 8E - TemplateGuard foundation

`TemplateGuard` agora produz uma decisao read-only de compatibilidade do catalogo para uma identidade e contexto explicitos. Ele nao escolhe versao, idioma, provider, ambiente, conta ou workspace por fallback e nao consulta provider para renovar estado.

Uma decisao favoravel depende de template ativo, provider aprovado e fresco, periodo valido, categoria/finalidade exatas e nomes de variaveis compativeis. Ela ainda nao e Delivery Eligibility e nao compoe consentimento, opt-out, recipient, politica de canal ou outbox. Proxima etapa recomendada: `Domain 8F - TemplateGuard compatibility and safety tests`.

## Domain 8F - TemplateGuard compatibility and safety tests

`TemplateGuard` agora possui uma suite dedicada de 30 testes de seguranca e compatibilidade. A avaliacao continua deterministica e read-only, sem fallback de identidade, sem mutacao de catalogo ou artefatos operacionais e sem consulta a provider, consentimento ou opt-out.

`eligible` permanece uma resposta limitada ao template. Renderer, sincronizacao Meta, OptOutGuard, ConsentGuard, Channel Policy, Delivery Eligibility e Delivery Guard continuam pendentes. O drift historico de indices do Alembic nao foi alterado. Proxima etapa recomendada: `Domain 9A - OptOutGuard foundation`.

## Domain 9A - OptOutGuard foundation

`OptOutGuard` agora interpreta historico append-only por workspace, contact, channel, destination, escopo exato e `all`. A decisao e read-only, usa um unico instante para ambas as consultas e preserva a resolucao temporal e o desempate conservador do `OptOutService`.

`blocked` significa somente opt-out vigente; `not_blocked` significa somente ausencia de bloqueio por opt-out; nenhum deles autoriza entrega ou muda artefatos operacionais. ConsentGuard, Channel Policy, Delivery Eligibility, Delivery Guard e integracao com jobs/outbox continuam pendentes. Proxima etapa recomendada: `Domain 9B - OptOutGuard compatibility and safety tests`.

## Domain 9B - OptOutGuard compatibility and safety tests

Os 23 safety tests do guard confirmam que a interpretacao de opt-out permanece isolada do legado, rules, jobs, outbox, consentimento, templates e provider. A decisao e deterministica, tenant-scoped, read-only e nao expoe destination ou historico.

Ainda nao ha ConsentGuard, Channel Policy, Delivery Eligibility, Delivery Guard, captura de opt-out pelo webhook ou integracao operacional com jobs/outbox. Proxima etapa recomendada: `Domain 10A - ConsentGuard foundation`.

## Domain 10A - ConsentGuard foundation

`ConsentGuard` adiciona uma interpretacao isolada e read-only do historico de consentimento. A consulta exige workspace, contact, channel, destination e consent type exatos; nao ha heranca nem fallback entre tipos. O `ConsentLogService` continua sendo a fonte unica para isolamento multi-tenant, `as_of`, expiracao e desempate por revogacao.

`satisfied` significa somente que o consentimento solicitado esta `granted`; nao compoe opt-out, template, politica de canal, recipient ou entrega. `not_satisfied` cobre `revoked`, `expired` e `unknown`, de forma conservadora. A composicao continua pendente para Delivery Eligibility. Proxima etapa recomendada: `Domain 10B - ConsentGuard compatibility and safety tests`.

## Domain 10B - ConsentGuard compatibility and safety tests

Os safety tests consolidam `ConsentGuard` como uma leitura isolada e deterministica de consentimento. Eles verificam que fatos de consentimento nao atravessam workspace, contact, channel, destination ou tipo, e que o resultado nao cria efeitos no dominio legado ou nos artefatos novos.

O guard continua sem composicao com opt-out ou templates. Channel Policy, Delivery Eligibility e Delivery Guard permanecem as proximas camadas antes de qualquer integracao operacional. Proxima etapa recomendada: `Domain 11A - Channel Policy design`.

## Domain 11A - Channel Policy design

O design de Channel Policy define uma camada futura, independente e por workspace, para decidir somente se um canal e permitido pela politica interna em um contexto de channel, purpose, recipient role e environment. A ausencia de regra e `not_allowed`; a decisao nao e capacidade tecnica nem autorizacao de entrega.

O futuro guard avaliara regras ativas e vigentes por especificidade deterministica, com `deny` vencedor em empate. Consentimento, opt-out, template, provider e execucao permanecem fora da camada e serao compostos futuramente por Delivery Eligibility. Proxima etapa recomendada: `Domain 11B - ChannelPolicyRule model foundation`.

## Domain 11B - ChannelPolicyRule model foundation

`ChannelPolicyRule` agora possui fundacao persistente isolada por workspace. O model representa contexto, efeito, status, origem, motivo, metadata e vigencia opcional, com constraints e indices alinhados ao design 11A e migration `0014_channel_policy_rule_foundation`.

Esta etapa nao resolve regras, nao escolhe precedencia e nao autoriza entrega. Combinacoes iguais nao recebem unicidade no banco porque periodos opcionais com `NULL` nao oferecem semantica portavel suficiente entre SQLite e PostgreSQL e porque regras historicas ou conflitantes precisam permanecer representaveis. Service, guard, composicao e integracao operacional continuam pendentes. Proxima etapa recomendada: `Domain 11C - ChannelPolicyService foundation`.

## Domain 11C - ChannelPolicyService foundation

`ChannelPolicyService` passa a administrar o catalogo persistente sem interpretar a politica. Ele cria regras com validacao e duplicata exata, consulta por identidade tenant-scoped, lista dimensoes administrativas e retorna candidatas ativas e vigentes para um futuro guard. A listagem de candidatas inclui todas as regras aplicaveis, inclusive allow e deny conflitantes, em ordem neutra e deterministica.

Status pode ser atualizado sem transicao implicita; vigencia pode ser alterada somente em `draft`, preservando registros historicos. Nao ha commit interno, regra default, resolucao de especificidade, decisao, guard, Delivery Eligibility ou integracao operacional. Proxima etapa recomendada: `Domain 11D - ChannelPolicyService compatibility and safety tests`.

## Domain 11D - ChannelPolicyService compatibility and safety tests

Os safety tests consolidam `ChannelPolicyService` como uma camada tenant-scoped, transacionalmente reversivel e somente administrativa. Eles verificam que create/update usam `flush` sem commit, queries nao mutam registros e o rollback do chamador desfaz escrita e updates.

A suite tambem confirma que candidatas preservam conflitos, ordem neutra e vigencia inclusiva, sem escolher efeito ou tornar lista vazia em default deny. O service segue isolado de legado, guards, provider, jobs e outbox. Proxima etapa recomendada: `Domain 11E - ChannelPolicyGuard foundation`.

## Domain 11E - ChannelPolicyGuard foundation

`ChannelPolicyGuard` agora interpreta exclusivamente as candidatas retornadas por `ChannelPolicyService`. O contexto exige workspace, channel, purpose, recipient role, environment e instante concreto; wildcards pertencem somente as regras persistidas. A resposta minimizada contem decisao, reason code, dimensoes avaliadas, instante UTC e um ID representativo, sem source, metadata, destino ou candidatos completos.

Sem candidata, o guard devolve `not_allowed/no_matching_policy`. Regras sao comparadas por `exact/exact > exact/all > all/exact > all/all`; somente o maior nivel e analisado e `deny` vence empate. Inconsistencia estrutural devolve `indeterminate/state_indeterminate`; nunca ha elevacao para allow. O componente e read-only, nao compoe outros guards e nao altera jobs, outbox ou provider. Proxima etapa recomendada: `Domain 11F - ChannelPolicyGuard compatibility and safety tests`.

## Domain 11F - ChannelPolicyGuard compatibility and safety tests

Os safety tests consolidam a fronteira do `ChannelPolicyGuard`: ele nao cria efeito operacional para qualquer decisao e nao participa dos fluxos legados. A suite observa contagens, estados e campos relevantes de reminders, pending reminders, rules, jobs, outbox, consentimento, opt-out e templates antes e depois da avaliacao.

Os cenarios confirmam ranking, conflitos, duplicatas, ordem aleatoria, menor ID vencedor, contexto concreto, UTC e isolamento por workspace. Default deny permanece somente uma decisao em memoria; `allowed` nao e autorizacao completa, `not_allowed` nao bloqueia artefatos e `indeterminate` nao se torna permissivo. Proxima etapa recomendada: `Domain 12A - Delivery Eligibility design`.

## Domain 12A - Delivery Eligibility design

Status: design concluido, sem implementacao.

A evolucao adicionou `DeliveryEligibilityService` como uma camada de composicao read-only. Ela recebe um contexto canonico, deriva subcontextos consistentes e agrega obrigatoriamente OptOut, Consent, Channel Policy e Template no mesmo instante logico.

Domain 12A.1 concluiu e aprovou a matriz `purpose -> consent_type/opt_out_scope`, registrada em `docs/DELIVERY_ELIGIBILITY_PURPOSE_MAPPING_DECISION.md`. `authentication` permanece bloqueado e a evolucao de subtipos de `follow_up` e futura, sem bloquear a foundation.

Domain 12B implementou a foundation read-only com contexto canonico, quatro guards obrigatorios, instante unico, mapeamento fechado, agregacao fail-closed e resultado minimizado. Excecoes inesperadas sao propagadas porque ainda nao existe taxonomia tipada comum.

Pendencias para evolucao segura:

- ampliar compatibility e safety tests na Domain 12C;
- preservar a fronteira com Delivery Guard, jobs, outbox e provider;
- testar a consistencia de snapshot no PostgreSQL antes de uso produtivo.

Proxima etapa recomendada: `Domain 12C - DeliveryEligibility compatibility and safety tests`, com GPT-5.6 Terra e Reasoning High.

## Domain 12A.1 - Purpose, Consent and Opt-Out Mapping Decision

Status: concluida, somente documental. A matriz aprovada fecha os cinco pares permitidos e bloqueia `authentication` sem fallback.

## Domain 12B - DeliveryEligibility foundation

Status: concluida. A foundation compoe os quatro guards de forma read-only, deterministica e sem integracao operacional. A Domain 12C concluiu os testes ampliados de compatibilidade e seguranca.

## Domain 12C - DeliveryEligibility compatibility and safety tests

Status: concluida. Os safety tests usam os quatro guards reais e dados SQLite tenant-scoped para provar composicao fail-closed, ausencia de mutacao, isolamento de workspace/destination e desconexao de legado, jobs, outbox, scheduler, provider e rotas. Nenhuma integracao operacional foi criada.

Proxima etapa: `Domain 13A - Delivery Guard design`, exclusivamente documental. Ela deve separar eligibility de seguranca operacional sem conectar jobs, outbox ou provider nesta fase.

## Domain 13A - Delivery Guard design

Status: concluida, exclusivamente documental.

`docs/DELIVERY_GUARD_DESIGN.md` define o futuro `DeliveryGuard` como observador read-only entre `DeliveryEligibilityService` e a preparacao transacional. O guard usa contexto imutavel, eligibility evidence da mesma operacao, freshness, leitura tenant-scoped do job e composicao fail-closed com `passed`, `blocked` e `indeterminate`.

A evolucao nao pode seguir diretamente para o core: o schema atual nao prova ausencia tenant-scoped de outbox para um job, lock metadata nao possui lease/expiracao, tentativas do job sao opcionais e environment/destination/route nao formam snapshot operacional confiavel.

Proxima etapa: `Domain 13A.1 - Delivery preparation schema and binding decision`, documental. Ela deve fechar binding eligibility/context, job/outbox, lease, invariantes de tentativa e snapshot operacional antes de qualquer migration.

## Domain 13A.1 - Delivery preparation schema and binding decision

Status: concluida, exclusivamente documental.

A decisao canonica escolhe reverse link na outbox, uma outbox por job, tenant scope direto, lease completa com token, attempts de preparacao separados do dispatch e snapshots imutaveis de environment, destination, purpose e provider route.

O link antigo no job sera deprecado sem dual-write permanente. O legado permanece funcional por nullability condicional, e dados nao inferiveis no backfill falham de forma fechada. Nenhuma migration foi criada.

Proxima etapa: `Domain 13B - Delivery preparation schema foundation`, restrita a model/migration/constraints/indices e testes de schema, sem claim, guard, scheduler ou provider.

## Domain 13B - Delivery preparation schema foundation

Status: concluida.

A migration `0015_delivery_preparation_schema_foundation` adiciona reverse link unico, workspace/FK composta, environment, destination, snapshots de route e campos de lease. Backfill e downgrade falham de forma fechada quando dados nao cabem deterministicamente no contrato.

Schema disponivel nao significa runtime habilitado: claim, preparacao, guard, scheduler de jobs e provider continuam ausentes. A sequencia aprovada permanece: `Domain 13A` concluida, `Domain 13A.1` concluida, `Domain 13B` concluida e `Domain 13C` como proxima etapa de compatibilidade/safety, incluindo PostgreSQL.

## Domain 13C - Delivery preparation schema compatibility and safety tests

Status: concluida no escopo portatil; gate PostgreSQL pendente.

SQLite validou schema real, unique, FK composta, tenant scope, dual-FK sem dual-write, ORM, backfill, downgrade, re-upgrade, lease, attempts, environment, snapshots e compatibilidade legado. Cinco testes PostgreSQL opt-in foram implementados, mas nao executados porque nao havia infraestrutura de teste segura disponivel.

Sequencia atual:

- Domain 13A - concluida;
- Domain 13A.1 - concluida;
- Domain 13B - concluida;
- Domain 13C - safety portatil concluida, PostgreSQL bloqueado;
- Domain 13D - nao autorizada.

Proxima etapa obrigatoria: `Domain 13C.1 - PostgreSQL delivery preparation safety validation`. Somente depois de base/head, ciclos 0014/0015, FK composta e unique concorrente aprovados em PostgreSQL, recomendar `Domain 13D - Claim and lease service design`.

## Domain 13C.1 - PostgreSQL delivery preparation safety validation

Status: concluida.

O Alembic passou a aceitar URLs percent-encoded sem alterar seu valor logico. PostgreSQL 16 descartavel validou `base -> head`, o ciclo `0014 -> 0015 -> 0014 -> 0015`, FK composta, multiplos nulos, unique concorrente com duas sessoes e ausencia de drift novo. Os cinco testes passaram duas vezes e a suite completa terminou com `1348 passed`, zero skips.

Defeitos anteriores de capacidade da tabela tecnica de versao e de SQL SQLite-only em `0004` foram corrigidos. A migration `0015` e os models permaneceram inalterados.

Sequencia atual:

- Domain 13A, 13A.1, 13B, 13C e 13C.1 - concluidas;
- Domain 13D - recomendada apenas para design de claim e lease;
- implementacao operacional, scheduler, provider e producao - nao autorizados.

## Domain 13D - Claim and lease service design

Status: concluida, exclusivamente documental.

`docs/CLAIM_AND_LEASE_SERVICE_DESIGN.md` fecha ownership temporario, APIs, predicates, clock, PostgreSQL `SKIP LOCKED`, SQLite single-worker, attempts, renewal, heartbeat, release, reclaim, stale worker, transacoes e fronteiras com eligibility/guard/outbox.

Sequencia atual:

- Domain 13C.1 - concluida;
- Domain 13D - concluida;
- Domain 13E - concluida: Claim and lease service foundation;
- Domain 13F - proxima: PostgreSQL claim concurrency tests;
- Domain 13G - futura: Delivery preparation transaction design.

O service existe, mas nenhum runtime automatico foi habilitado e producao continua nao autorizada.

## Domain 13E - ReminderJobClaimService foundation

Status: concluida.

- Domain 13D - concluida: design canonico;
- Domain 13E - concluida: service, contratos, claim individual, batch, renewal, release, validate e cobertura funcional;
- Domain 13F - proxima: concorrencia PostgreSQL multi-worker e stale-worker safety;
- Domain 13G - futura: design da Transacao B de preparacao.

O service esta disponivel somente como componente chamavel e nao foi conectado a scheduler, worker, guard, outbox ou provider. SQLite continua single-worker. PostgreSQL basico foi validado, mas concorrencia pesada, starvation, heartbeat e recovery continuam pendentes. Producao nao autorizada.

## Domain 13F - Claim and lease PostgreSQL concurrency safety

Status: concluida.

- Domain 13E - concluida: ClaimService foundation;
- Domain 13F - concluida: concorrencia PostgreSQL multi-sessao, batches
  disjuntos, `SKIP LOCKED`, reclaim, stale token, rollback e attempts;
- Domain 13G - proxima: design da transacao autoritativa de preparacao.

A validacao terminou em `13 passed` por cinco execucoes do arquivo concorrente,
`122 passed` na regressao dirigida e `1431 passed` na suite PostgreSQL completa.
O ClaimService continua sem integracao com scheduler, guard, outbox ou provider.
Starvation de longa duracao, heartbeat e fencing monotonico permanecem fora da
garantia atual. Producao nao autorizada.

## Domain 13G - Delivery preparation transaction design

Status: concluida, exclusivamente documental.

- Domain 13F - concluida: seguranca concorrente do ClaimService;
- Domain 13G - concluida: contrato da Transacao B, ownership final,
  eligibility, DeliveryGuard, snapshot, outbox, status e rollback;
- Domain 13H - proxima: `DeliveryGuard foundation`;
- Domain 13I - futura: safety e integracao PostgreSQL do DeliveryGuard;
- Domain 13J - futura: foundation da transacao de preparacao;
- Domain 13K - futura: concorrencia PostgreSQL da preparacao.

O documento canonico e
`docs/DELIVERY_PREPARATION_TRANSACTION_DESIGN.md`. Nenhuma preparacao
executavel existe. Se os gaps de schema identificados forem confirmados como
bloqueantes, uma sprint aditiva de schema deve ser inserida antes da Domain 13J,
sem usar metadata livre como contorno. Producao nao autorizada.

## Domain 13H - DeliveryGuard foundation

Status: concluida apos validacao total.

- Domain 13G - concluida: transaction design;
- Domain 13H - concluida: guard read-only, DTOs, reason codes, eligibility
  evidence, environment e production gate;
- Domain 13I - proxima: safety adversarial e PostgreSQL;
- Domain 13J - futura: preparation transaction foundation;
- Domain 13K - futura: preparation concurrency safety.

O guard e um componente chamavel, sem integracao com scheduler, worker,
preparation ou provider. `passed` nao autoriza envio. Producao nao autorizada.

## Domain 13I - DeliveryGuard safety

Status: concluida apos safety adversarial e PostgreSQL real.

- Domain 13H - concluida: foundation executavel;
- Domain 13I - concluida: precedencia, freshness, tenant isolation,
  production, mutation detection, autoflush e PostgreSQL safety;
- Domain 13J - proxima: foundation da transacao de preparacao;
- Domain 13K - futura: concorrencia PostgreSQL da preparacao.

O guard permaneceu sem alteracao e sem integracao operacional. DestinationGuard,
ProviderCapabilityGuard, send-time revalidation, heartbeat, fencing,
dispatcher e producao continuam pendentes.

## Checkpoint Domain 13J

- Domain 13I - concluida: safety do DeliveryGuard;
- Domain 13J - concluida: foundation transacional da preparation, condicionada
  aos contratos injetados de contexto e snapshot;
- Domain 13K - proxima: concorrencia PostgreSQL da preparation.

O service persiste a intencao na outbox e finaliza o job, mas nao envia.
DestinationGuard, ProviderCapabilityGuard, heartbeat, fencing monotonico,
dispatcher, send-time revalidation e producao continuam pendentes.

## Checkpoint Domain 13K

- Domain 13J - concluida: foundation transacional da preparation;
- Domain 13K - concluida: safety concorrente PostgreSQL da preparation;
- Domain 13L - proxima: design documental do resolver operacional e snapshot
  concreto.

## Checkpoint Domain 13L

- Domain 13K - concluida: safety concorrente PostgreSQL da preparation;
- Domain 13L - concluida: fontes canonicas, resolver, builder, snapshot,
  privacy, query plan e gaps fechados documentalmente;
- decisao: existe schema gap bloqueador para purpose, template binding e
  provider route, alem do snapshot de template ID/version/fingerprint;
- Domain 13M - proxima: `Delivery preparation snapshot schema foundation`;
- resolver e builder operacionais permanecem posteriores a migration e safety.

Row lock, ownership, exactly-one outbox, reclaim, stale worker, unique conflict
e rollback integral estao comprovados. A etapa seguinte deve fechar fontes
tenant-scoped, destination, purpose, recipient role, template identity/version,
provider route e snapshot minimo antes de qualquer componente operacional.

## Checkpoint Domain 13M

- Domain 13L - concluida: design de contexto e snapshot;
- Domain 13M - concluida: schema 0016, bindings tenant-scoped, legacy
  compatibility e PostgreSQL aprovados;
- Domain 13N - proxima: `DeliveryPreparationContextResolver foundation`;
- SnapshotBuilder, integracao, guards adicionais, dispatcher e producao
  permanecem posteriores.

## Checkpoint Domain 13O

- Domain 13N - concluida: ContextResolver concreto e read-only;
- Domain 13O - concluida: SnapshotBuilder puro, deterministico e validado;
- Domain 13P - proxima: integracao explicita resolver/builder/service e safety;
- dispatcher, provider e producao permanecem bloqueados.

## Checkpoint Domain 13N

- Domain 13M - concluida: bindings persistentes e snapshot schema;
- Domain 13N - concluida: ContextResolver concreto, tenant-scoped, read-only e
  validado em SQLite/PostgreSQL;
- Domain 13O - proxima: `DeliveryPreparationSnapshotBuilder foundation`;
- integracao resolver/builder, guards adicionais, dispatcher e producao
  permanecem posteriores.

## Checkpoint Domain 13P

- Domain 13O - concluida: SnapshotBuilder puro e deterministico;
- Domain 13P - concluida: composicao concreta, contexto/eligibility/guard/
  builder integrados, AlreadyPrepared completo e safety SQLite/PostgreSQL;
- Domain 13Q - proxima: design documental de rendering e componentes do
  provider;
- renderer, DestinationGuard, ProviderCapabilityGuard, revalidacao no envio,
  heartbeat, fencing, dispatcher e producao permanecem posteriores.

## Checkpoint Domain 13Q

- Domain 13P - concluida: preparation concreta ate a outbox;
- Domain 13Q - concluida: design de variables, rendering, provider components,
  fingerprints, identity, PII e boundaries;
- schema gap bloqueador confirmado;
- Domain 13R - proxima: template rendering and provider component schema
  foundation;
- Domain 13S - depois: DeliveryTemplateVariableResolver foundation;
- Domain 13T - depois: DeliveryTemplateRenderer foundation;
- Domain 13U - depois: ProviderTemplateComponentBuilder foundation;
- Domain 13V - depois: rendering integration safety;
- dispatcher e producao permanecem proibidos antes dessa sequencia e guards.

## Checkpoint Domain 13R

- Domain 13Q - concluida: design canonico de rendering e provider components;
- Domain 13R - concluida: migration 0017, sete bindings nullable, constraints
  portaveis, compatibilidade legada e validacao SQLite/PostgreSQL;
- Domain 13S - proxima: `DeliveryTemplateVariableResolver foundation`;
- Domain 13T - depois: `DeliveryTemplateRenderer foundation`;
- Domain 13U - depois: `ProviderTemplateComponentBuilder foundation`;
- Domain 13V - depois: rendering integration safety;
- renderer, builder, dispatcher, provider e producao continuam ausentes.

## Checkpoint Domain 13S

- Domain 13S - concluida: resolver de variaveis estrito, tenant-scoped,
  read-only, deterministico e sem integracao funcional;
- registry v1: workspace/recipient name e data/horario do evento;
- Domain 13T - proxima: `DeliveryTemplateRenderer foundation`;
- Domain 13U - depois: `ProviderTemplateComponentBuilder foundation`;
- Domain 13V - depois: rendering integration safety;
- provider, dispatcher e producao continuam proibidos.

## Checkpoint Domain 13T

- Domain 13T - concluida: renderer puro, parser restrito e DTOs imutaveis;
- language `pt_BR`, version `restricted-components-v1` e formatters explicitos;
- nenhum banco, clock, environment, filesystem, rede ou provider;
- Domain 13U - proxima: `ProviderTemplateComponentBuilder foundation`;
- Domain 13V - depois: rendering integration safety;
- DestinationGuard, ProviderCapabilityGuard, dispatcher e producao continuam pendentes.

## Checkpoint Inbound A4

- Inbound A1: schema de eventos e mensagens concluído em `0019`;
- Inbound A2: persistence services database-only concluídos;
- Inbound A3: design de claim e gap de ownership/fencing concluídos;
- Inbound A4: migration `0020`, model, constraints e índices concluídos;
- Inbound A5: próxima, implementação do `InboundProcessingClaimService`;
- Inbound A6: depois, concorrência e safety PostgreSQL;
- endpoint, worker, Inbox, notification, IA, provider e produção permanecem fora;
- Domain 14L continua preservada como trilha outbound independente.

## Checkpoint Domain 13V

Concluída a integração do resolver de variáveis, renderer e component builder no
fluxo transacional de preparation. Snapshot/outbox agora recebem components e
bindings determinísticos; `AlreadyPrepared` é fail-closed e não re-renderiza.

Próxima sprint recomendada: **Domain 13W — Destination and provider capability
guards design**, exclusivamente documental. Dispatcher, provider HTTP e produção
continuam fora de escopo.

## Checkpoint Domain 13U

- Domain 13U - concluida: builder puro, DTOs frozen e fingerprint canonico;
- header textual opcional, body obrigatorio, buttons proibidos na v1;
- identity e components provider-agnostic, sem account/route/credentials/HTTP;
- `pt_BR` e `restricted-components-v1` permanecem contratos exatos;
- Domain 13V - proxima: rendering and provider component integration safety;
- DestinationGuard, ProviderCapabilityGuard, dispatcher e producao continuam pendentes.
