# AI_HANDOFF

## Checkpoint Inbound A3

- documento canônico criado: `docs/INBOUND_PROCESSING_CLAIM_DESIGN.md`;
- `InboundEvent` é a unidade canônica de claim; `InboundMessage` não fornece
  ownership ao worker inicial;
- claim inbound é independente de preparation e dispatch;
- owner isolado nunca basta: toda mutação exige token, fence e lease válida;
- PostgreSQL database time é autoritativo e batches futuros usam `SKIP LOCKED`;
- processamento será at-least-once com efeitos persistentes idempotentes;
- crash, reclaim, retry, poison event, eventos fora de ordem e stale worker
  possuem contrato fail-closed;
- caller permanece responsável por commit/rollback; nenhum efeito externo fica
  dentro da transação;
- **schema gap bloqueador: sim**: `0019` não possui owner/token/lease/fence;
- próxima inbound: Inbound A4 — processing claim schema foundation;
- depois: A5 service foundation e A6 PostgreSQL concurrency/safety;
- nenhum model, migration, service, teste, endpoint, provider ou produção;
- Domain 14L permanece preservada e não iniciada;
- `docs/PROJECT_MAP.md` permanece intocado.

## Checkpoint Inbound A2

- criados `InboundEventPersistenceService` e
  `InboundMessagePersistenceService`;
- requests/results são DTOs imutáveis e não expõem PII em `repr`;
- evento deduplica por workspace/environment/provider/account/event ID;
- mensagem deduplica por workspace/environment/provider/account/message ID;
- reentrega idêntica retorna `existing`; identidade divergente falha fechado;
- a associação mensagem/evento é validada pelo escopo composto antes da escrita;
- `ON CONFLICT DO NOTHING` e reconciliação canônica fecham corridas sem rollback
  global;
- caller é o único responsável por commit/rollback;
- testes direcionados: `16 passed` SQLite e `5 passed` PostgreSQL;
- suíte normal: `2575 passed, 144 skipped`;
- PostgreSQL: `2719 passed, 0 skipped`;
- Alembic: `0019_inbound_event_message_schema_foundation (head)`;
- nenhuma migration, webhook, Inbox, IA, provider, HTTP ou envio;
- próxima inbound: Inbound A3 — inbound processing claim design;
- Domain 14L permanece independente; produção não autorizada;
- `docs/PROJECT_MAP.md` permanece intocado.

## Checkpoint Inbound A1

- criados `InboundEvent` e `InboundMessage` como models tenant-scoped;
- criada migration reversível `0019_inbound_event_message_schema_foundation`;
- evento deduplica por `(workspace, environment, provider, account, event_id)`;
- mensagem deduplica por `(workspace, environment, provider, account,
  message_id)`;
- FK composta impede mensagem de apontar para evento de outro escopo;
- payload/conteúdo bruto, secrets, leitura e atendimento não fazem parte do
  schema;
- `MessageLog` permanece legado e sem backfill;
- nenhum service, webhook, Conversation, Inbox, IA, provider, HTTP ou envio;
- suíte normal: `2559 passed, 139 skipped`;
- PostgreSQL: `2698 passed, 0 skipped`;
- Alembic: `0019_inbound_event_message_schema_foundation (head)`;
- próxima inbound: Inbound A2 — persistence services foundation;
- Domain 14L permanece independente; produção não autorizada;
- `docs/PROJECT_MAP.md` permanece intocado.

## Checkpoint Domain 14K.1

- criados `docs/INBOUND_MESSAGING_AND_CONFIGURABLE_AI_FLOWS_DESIGN.md` e
  `docs/INBOUND_MESSAGING_AND_AI_FLOWS_ROADMAP.md`;
- inbound futuro separa `InboundEvent`, `InboundMessage`, `Conversation` e
  processing state;
- `MessageLog` permanece legado e não é source of truth da futura Inbox;
- notification intent interna permanece separada de `NotificationRecipient`;
- serviço sem policy válida usa modo humano;
- AI Orchestrator propõe; Workflow Engine autoriza e executa;
- conversation control generation bloqueia ações automáticas stale após handoff;
- toda resposta futura entra no pipeline outbound oficial;
- schema gap inbound: bloqueador para Inbound A1, mas não para Domain 14L;
- Domain 14L permanece em espera, não cancelada, e deve ser retomada em sprint
  separada;
- primeira sprint da nova trilha: Inbound A1 — inbound event and message schema
  foundation;
- nenhuma migration, model, service, test, API, IA, provider, HTTP ou produção;
- validação: suíte normal `2534 passed, 133 skipped`; PostgreSQL
  `2667 passed, 0 skipped`;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- `docs/PROJECT_MAP.md` permanece intocado.

## Checkpoint Domain 14K

- criado `app/services/provider_invocation_boundary_service.py`;
- a mesma `DispatchClaimIdentity` atravessa o fence final;
- owner/token/lease/environment e decisão `passed`/fresh são relidos;
- CAS local reserva `not_started -> in_flight` sem provider ou rede;
- caller controla commit/rollback e deve commitar antes da futura invocação;
- `provider_invoked_at` significa reserva pré-rede no schema atual;
- blocked/indeterminate/stale/expired/incompatible falham fechado;
- nenhuma migration, model, adapter, HTTP, dispatcher, envio ou produção;
- validação: `25 passed` no contrato unitário, `3 passed` no PostgreSQL
  direcionado, suíte normal `2534 passed, 133 skipped` e PostgreSQL completo
  `2667 passed, 0 skipped`;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- `docs/PROJECT_MAP.md` permanece intocado;
- próxima sprint: Domain 14L — provider invocation boundary PostgreSQL
  concurrency and safety.

## Checkpoint Domain 14J

- reclaim seguro de `active/not_started` somente após lease expirada por
  database time;
- attempt anterior vira `released/lease_expired_reclaimed` e a nova recebe
  owner/token/IDs próprios na mesma transação do caller;
- rollback restaura a attempt anterior e remove a nova;
- PostgreSQL cobre disputa, `SKIP LOCKED`, batches disjuntos, reclaim, stale
  token e renew/release concorrentes;
- `lost/in_flight/unknown` permanecem unresolved e sem retry cego;
- nenhuma migration, model, provider, HTTP, dispatcher, envio ou produção;
- validação: `2509 passed, 130 skipped`; PostgreSQL:
  `2639 passed, 0 skipped`;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- `docs/PROJECT_MAP.md` permanece intocado;
- próxima sprint: Domain 14K — provider invocation boundary foundation.

## Checkpoint Domain 14I

- criado `app/services/operational_dispatch_claim_service.py`;
- APIs: acquire, validate, renew e release-before-invocation;
- claim tenant/environment-scoped com owner/token/lease e IDs UUID v4;
- PostgreSQL usa database time, row lock e `SKIP LOCKED` na aquisição;
- validate é read-only; renew/release usam CAS completo;
- caller controla commit/rollback, inclusive aquisição e release;
- stale token, lease expirada, claim inativa e provider já invocado falham fechado;
- attempts active com lease futura, lost, in-flight e unknown nunca são reclaimed;
- nenhuma migration/model, provider, HTTP, dispatcher, envio ou produção;
- baseline: `2508 passed, 125 skipped`; PostgreSQL:
  `2633 passed, 0 skipped`;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- `docs/PROJECT_MAP.md` permanece intocado;
- próxima sprint: Domain 14J — OperationalDispatchClaimService PostgreSQL
  concurrency and safety.

## Checkpoint Domain 14H

- criado `docs/OPERATIONAL_DISPATCH_AND_PROVIDER_INVOCATION_BOUNDARY_DESIGN.md`;
- claim operacional é adquirido antes da revalidation e reutilizado após
  `passed`; não existe segundo claim;
- último fence é CAS `not_started -> in_flight` com decisão/lease/freshness e
  binding exatos;
- `in_flight` é commitado antes da rede e significa que a invocação pode ter
  começado;
- provider adapter futuro não acessa banco, não decide retry e faz no máximo uma
  chamada por comando;
- accepted/rejected finalizam claim conhecido; unknown ou crash in-flight vira
  unresolved/lost e nunca permite retry cego;
- lease expirada durante HTTP não invalida response da attempt/request exata;
- callbacks e reconciliation ficaram apenas desenhados;
- schema gap bloqueador: não;
- nenhuma migration, model, service, teste, provider, HTTP ou produção;
- baseline preservado: `2485 passed, 122 skipped`; PostgreSQL:
  `2607 passed, 0 skipped`;
- Alembic permanece em
  `0018_send_time_dispatch_claim_decision_schema_foundation (head)`;
- `docs/PROJECT_MAP.md` permanece intocado por encoding legado inválido;
- próxima sprint: Domain 14I — `OperationalDispatchClaimService foundation`.

## Checkpoint Domain 14G

- criado `app/services/send_time_revalidation_integration.py`;
- loaders send-time concretos, compliance e guards `SEND` agora alimentam a
  mesma decisão fenced da `OutboundDispatchAttempt`;
- criado gate final read-only para owner, token, attempt, lease, outbox,
  provider outcome e freshness da decisão;
- stale token não persiste nem valida decisão; lease ou decisão vencida bloqueia;
- outcomes `in_flight`/`unknown` e outbox terminal invalidam continuação;
- row lock PostgreSQL fecha a janela concorrente do gate final sob transação do
  caller;
- rollback remove integralmente decisão não commitada;
- DTOs frozen excluem destination, token e provider references de `repr`;
- nenhuma migration, model, provider, HTTP, callback, dispatcher ou produção;
- validação: `2485 passed, 122 skipped`; PostgreSQL real:
  `2607 passed, 0 skipped`;
- Alembic permanece em
  `0018_send_time_dispatch_claim_decision_schema_foundation (head)`;
- próxima sprint recomendada: Domain 14H — operational dispatch claim and
  provider invocation boundary design.

## Checkpoint Domain 14F

- criado `app/services/send_time_revalidation_service.py`;
- avaliador puro executa compliance, `DestinationGuard SEND` e
  `ProviderCapabilityGuard SEND` com precedência canônica;
- recorder transacional exige a mesma workspace/outbox/attempt, owner, token e
  lease ativa;
- row lock PostgreSQL e update condicional final impedem stale worker de gravar
  decisão em fence perdido;
- decisão anterior nunca é sobrescrita e provider outcome permanece intocado;
- `valid_until` é limitado por evidence, orçamento de 5 s e lease;
- caller controla commit/rollback; não existe commit interno;
- DTOs frozen e auditoria persistida excluem destination, conteúdo, token e
  provider references;
- nenhuma migration, model, claim acquisition, dispatcher, provider, HTTP,
  callback, retry ou produção;
- validação: `2474 passed, 118 skipped`; PostgreSQL real:
  `2592 passed, 0 skipped`;
- Alembic permanece em
  `0018_send_time_dispatch_claim_decision_schema_foundation (head)`;
- próxima sprint: Domain 14G — Send-time revalidation integration safety.

## Checkpoint Domain 14E

- criado `app/services/send_time_guard_evidence_loader.py`;
- implementados loaders read-only de compliance, destination policy e provider
  capability em send-time;
- compositor retorna bundle frozen com `blocked > indeterminate > passed` e o
  menor `valid_until`;
- contextos vinculam workspace, outbox e dispatch attempt sem adquirir ou
  modificar claim;
- source ports são explícitas, chamadas uma vez sob `Session.no_autoflush` e
  não possuem defaults operacionais permissivos;
- freshness: compliance 5 s, destination/capability 30 s, switches/features 5
  s e rate 10 s;
- missing, unavailable, stale, conflict, scope mismatch e source mutante falham
  fechado;
- DTOs são frozen; destination, token e provider references ficam fora de
  `repr` e reasons;
- nenhuma migration, model, revalidation service, dispatcher, provider, HTTP,
  callback ou produção;
- validação: `2455 passed, 114 skipped`; PostgreSQL real:
  `2569 passed, 0 skipped`;
- Alembic permanece em
  `0018_send_time_dispatch_claim_decision_schema_foundation (head)`;
- próxima sprint: Domain 14F — `SendTimeRevalidationService foundation`.

## Checkpoint Domain 14D

- migration `0018_send_time_dispatch_claim_decision_schema_foundation` criada;
- novo model histórico `OutboundDispatchAttempt`, tenant-scoped por FK composta;
- claim de dispatch possui owner, token, lease e attempt identity próprios;
- `provider_request_id` permanece estável por attempt e não contém credential;
- decisão send-time persiste somente codes/timestamps sanitizados;
- outcome diferencia `not_started`, `in_flight`, `accepted`, `rejected` e
  `unknown`;
- attempt `active` ou `lost` bloqueia novo claim da mesma outbox por índice
  parcial único;
- `in_flight`/`unknown` não pode ser liberado como retry seguro;
- outboxes legadas permanecem sem attempts e sem backfill semântico;
- `outbound_messages.attempt_count` continua legado; não representa a futura
  invocação fenced do provider;
- validação final: `2424 passed, 109 skipped`; PostgreSQL real:
  `2533 passed, 0 skipped`;
- Alembic: `0018_send_time_dispatch_claim_decision_schema_foundation (head)`;
- nenhum repository, service, dispatcher, provider, HTTP ou produção;
- próxima sprint: Domain 14E — Send-time evidence loaders foundation.

## Checkpoint Domain 14C

- design canônico criado em `docs/SEND_TIME_REVALIDATION_DESIGN.md`;
- outbox preparada foi reafirmada como snapshot, nunca autorização de envio;
- ordem send-time: compliance -> DestinationGuard SEND ->
  ProviderCapabilityGuard SEND -> decisão agregada;
- resultado frozen com `blocked > indeterminate > passed`, freshness mínima e
  reason codes sanitizados;
- claim, fences, transações, TOCTOU, retry e provider outcome unknown fechados;
- schema gap bloqueador confirmado: outbox não possui owner/token/lease/attempt
  fence nem recovery seguro para resultado externo ambíguo;
- nenhuma migration, model, service, teste, provider, HTTP ou produção;
- próxima sprint: Domain 14D — Send-time dispatch claim and decision schema
  foundation.

## Checkpoint Domain 14B

- criado `app/services/preparation_guard_evidence_loader.py`;
- implementados loaders read-only de destination policy e provider capability;
- implementado resolver composto compatível com `DeliveryPreparationService`;
- source ports são injetadas, tenant/environment-scoped e chamadas uma vez;
- `Session.no_autoflush` preserva unit of work; não há writes internos;
- DTOs frozen protegem destination/account/route/template references de repr;
- missing, stale, unknown, conflito e source failure falham fechado;
- o teste legado de expiracao durante preparation foi estabilizado separadamente
  em `7a078e9`, com dois tempos de banco deterministas e sem mudar producao;
- nenhum provider, HTTP, credential, cache global, model ou migration;
- preparation continua sem autorizar send-time;
- próxima sprint: Domain 14C — Send-time revalidation design.

## Checkpoint Domain 14A

- design canônico: `docs/GUARD_EVIDENCE_LOADERS_DESIGN.md`;
- contratos fechados para destination policy, provider capability e send-time
  compliance evidence loaders;
- sources of truth, tenant/environment isolation, cache, TTL, invalidação e
  freshness definidos;
- preparation usa somente banco/configuração/materialização local fresca e não
  chama provider ou HTTP;
- estado operacional volátil deve ser relido no send-time;
- DTOs não transportam credentials e protegem PII/referências da telemetria;
- `blocked > indeterminate > passed`, sempre fail-closed;
- schema gap bloqueador: não;
- nenhuma implementação, migration, model, teste, provider ou produção;
- próxima sprint: Domain 14B — Preparation evidence loaders foundation.

## Checkpoint Domain 13Z

- pipeline de preparation integrado até outbox com os três guards em ordem;
- bundle frozen `DeliveryPreparationGuardEvidence` e resolver protocol explícito;
- recipient active/updated_at resolvidos sem query adicional;
- blocked encerra antes de PII; indeterminate exige rollback retryable;
- evidência e resultados de preparation não autorizam envio futuro;
- sem loader concreto, send-time orchestration, provider, HTTP ou produção;
- Alembic permanece em `0017_template_rendering_provider_component_schema_foundation`;
- validação final: `2359 passed, 100 skipped` e PostgreSQL `2459 passed, 0 skipped`;
- próxima sprint recomendada: Domain 14A — Guard evidence loaders design.

## Checkpoint Domain 13Y

- criado `app/services/provider_capability_guard.py`, puro e sem integração;
- API: `ProviderCapabilityGuard.evaluate(context, evaluated_at)`;
- DTOs frozen; account, route e template references protegidas de `repr` e result;
- catálogo Meta/WhatsApp template v1, language/rendering/components fechados;
- evidence tenant-scoped com capability, account, route e template readiness;
- kill switch, feature flag e rate state têm versões e freshness próprias;
- send exige snapshot/outbox completos e iguais ao contexto atual;
- `blocked > indeterminate > passed`; preparation não autoriza envio;
- testes novos: `127 passed`; regressão adjacente: `556 passed`;
- suíte normal: `2328 passed, 100 skipped`;
- suíte PostgreSQL completa: `2428 passed, 0 skipped`;
- nenhuma migration, model, provider client, HTTP, dispatcher ou produção;
- próxima sprint: Domain 13Z — Guard integration safety.

## Checkpoint Domain 13X

- criado `app/services/destination_guard.py`, puro e sem integração;
- API: `DestinationGuard.evaluate(context, evaluated_at)`;
- DTOs frozen e destination excluída de `repr`, resultados e erros;
- E.164 `whatsapp-e164-v1`, tenant scope, environment, region e test numbers;
- freshness: 5 minutos em preparation e 30 segundos em send;
- `blocked > indeterminate > passed`; preparation não autoriza envio;
- testes novos: `91 passed`; regressão adjacente: `358 passed`;
- suíte normal: `2201 passed, 100 skipped`;
- suíte PostgreSQL completa: `2301 passed, 0 skipped`;
- nenhuma migration, model, provider, HTTP, dispatcher ou produção;
- próxima sprint: Domain 13Y — ProviderCapabilityGuard foundation.

## Checkpoint Domain 13W

- design canônico: `docs/DESTINATION_AND_PROVIDER_CAPABILITY_GUARDS_DESIGN.md`;
- somente documentação, sem service, model, migration ou teste novo;
- preparation-time e send-time são avaliações independentes;
- APIs, DTOs, reason codes, freshness, PII, readiness e kill switch fechados;
- schema gap bloqueador: não;
- próxima sequência: 13X DestinationGuard, 13Y ProviderCapabilityGuard e 13Z integração;
- Alembic permanece `0017_template_rendering_provider_component_schema_foundation`;
- provider, HTTP, dispatcher e produção continuam não autorizados.

## Resumo executivo

Projeto: `saas_whatsapp`.

Objetivo do SaaS: criar um assistente de confirmacao, lembretes e acompanhamento pelo WhatsApp.

Visao central atual: "alguem cria um evento para alguem ser avisado".

Nicho inicial recomendado: clinicas, consultorios e pequenos negocios de atendimento agendado.

Estado tecnico atual:

- MVP local consolidado;
- GitHub privado conectado;
- Render staging documentado;
- WhatsApp real preparado, mas sem trafego real;
- Alembic em `0007_event_model_foundation (head)`;
- testes esperados: `211 passed`.

O que esta pronto:

- lembrete pessoal por WhatsApp;
- confirmacao antes de salvar;
- multi-turno;
- listagem e cancelamento;
- outbox, retry/backoff e callbacks;
- fundacao paralela de `Event`;
- `EventService` interno minimo;
- preparacao segura para staging Render.

O que ainda nao deve ser feito:

- migrar `Reminder` para `Event`;
- ativar envio real;
- criar painel;
- implementar clinica completa;
- implementar IA ou voz;
- criar muitas tabelas de uma vez.

## Estado atual do Git

- Branch principal: `main`;
- Tracking: `origin/main`;
- Remote: `https://github.com/automacaosaas/saas_whatsapp.git`;
- Ultimo commit conhecido: `5bc757e Add reminder event compatibility layer`;
- Commit importante anterior: `bdae807 Prepare Render staging deployment`;
- Commit inicial: `a177c0d Initial MVP and WhatsApp staging preparation`.

Regras:

- sempre rodar `git status` antes de qualquer alteracao;
- nunca trabalhar com working tree sujo sem registrar isso no relatorio;
- antes de push, confirmar que nao ha `.env`, banco local, caches ou segredos staged.

## Estado atual de testes e banco

Estado esperado:

- `pytest -q`: `211 passed`;
- Alembic: `0007_event_model_foundation (head)`.

Comandos de validacao:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic current
```

## Arquitetura atual

- FastAPI em `app.main:app`;
- SQLAlchemy para ORM;
- Alembic como fonte oficial do schema;
- SQLite local;
- PostgreSQL preparado para staging/producao;
- WhatsApp mock/real preparado;
- APScheduler em processo;
- outbox persistente em `outbound_messages`;
- retry/backoff e recovery de `sending` preso;
- callbacks de status correlacionados por `provider_message_id`.

Docs principais:

- `README.md`;
- `docs/PROJECT_MAP.md`;
- `docs/PRODUCT_SPEC.md`;
- `docs/TECHNICAL_BACKLOG.md`;
- `docs/RISKS_AND_DECISIONS.md`;
- `docs/DOMAIN_CURRENT_STATE.md`;
- `docs/DOMAIN_EVOLUTION_PLAN.md`;
- `docs/LEGACY_COMPATIBILITY_MAP.md`;
- `docs/NICHE_AND_POSITIONING.md`;
- `docs/RENDER_STAGING.md`;
- `docs/REAL_TRAFFIC_CHECKPOINT.md`;
- `docs/TROUBLESHOOTING.md`.
- `docs/EVENT_MODEL_DESIGN.md`.

## Funcionalidades atuais

- criacao de lembrete pessoal;
- `PendingReminder`;
- confirmacao antes de salvar;
- complemento multi-turno;
- listagem de lembretes futuros;
- cancelamento por numero;
- cancelamento por linguagem natural;
- desambiguacao de cancelamento;
- webhook defensivo;
- WhatsApp mock;
- WhatsApp real preparado com trava explicita;
- status callbacks;
- outbox;
- retry/backoff;
- recovery de `sending` preso;
- correlacao callback/outbox.

## Decisoes importantes

- nao refazer o projeto do zero;
- preservar o fluxo pessoal atual;
- evoluir o dominio em paralelo por compatibilidade;
- a nova visao e "alguem cria um evento para alguem ser avisado";
- nicho inicial: clinicas e consultorios;
- uso pessoal continua existindo;
- cuidadores e familia entram como expansao;
- Render foi escolhido para staging;
- Render sera configurado pelo dashboard, sem `render.yaml` nesta fase;
- envio real permanece desligado por padrao.

## Docs obrigatorios antes de mexer

1. `README.md`
2. `docs/PROJECT_MAP.md`
3. `docs/PRODUCT_SPEC.md`
4. `docs/TECHNICAL_BACKLOG.md`
5. `docs/RISKS_AND_DECISIONS.md`
6. `docs/DOMAIN_CURRENT_STATE.md`
7. `docs/DOMAIN_EVOLUTION_PLAN.md`
8. `docs/LEGACY_COMPATIBILITY_MAP.md`
9. `docs/NICHE_AND_POSITIONING.md`
10. `docs/RENDER_STAGING.md`
11. `docs/REAL_TRAFFIC_CHECKPOINT.md`
12. `docs/TROUBLESHOOTING.md`

## Proximas etapas recomendadas

1. `Domain 1A - Workspace e Contact foundation`
2. `Domain 1B - Backfill de workspace personal e contact self`
3. `Domain 1C - WorkspaceService e ContactService`
4. `Domain 1D - Testes de compatibilidade do fluxo pessoal`
5. `Domain 2A - Compatibility Layer entre Reminder e futuro Event`
6. `Domain 2B - Event model design document ou Event foundation planning`
7. `Domain 2C - Event model foundation`
8. `Domain 2D - EventService foundation`

## O que nao fazer agora

- nao migrar `Reminder` para `Event`;
- nao alterar scheduler;
- nao alterar webhook;
- nao ativar envio real;
- nao criar painel;
- nao implementar clinica completa;
- nao implementar IA;
- nao implementar voz;
- nao criar muitas tabelas de uma vez;
- nao apagar modelo antigo.

## Como uma nova conta Codex deve comecar

1. Abrir o projeto.
2. Rodar `git status`.
3. Confirmar `git remote -v`.
4. Ler este arquivo.
5. Ler os docs de dominio.
6. Rodar validacoes locais.
7. Aceitar uma sprint pequena e especifica.
8. Nunca iniciar feature grande sem plano.

## AI automation differentiator

O diferencial estrategico futuro e permitir que usuarios descrevam automacoes em linguagem natural, enquanto a plataforma transforma a intencao em eventos, regras, follow-ups, escalonamentos, templates, status de CRM e logs.

Regra central: a IA nao envia mensagem diretamente pela Meta. A IA interpreta e planeja; o motor de automacao executa, registra e controla.

Documentos relacionados:

- `docs/AI_AUTOMATION_DIFFERENTIATOR.md`;
- `docs/AI_AUTOMATION_ARCHITECTURE.md`.



## Domain 1B - Backfill pessoal

A base de dominio agora possui backfill idempotente para usuarios existentes.

Para cada `User`, o backfill garante:

- um `Workspace` pessoal;
- um `WorkspaceMember` com role `owner`;
- um `Contact` do tipo `self` dentro do workspace pessoal.

O backfill usa as tabelas de `0006_workspace_contact_foundation` e nao criou migration nova.

O fluxo de `Reminder` continua independente de `Workspace` e `Contact`. Webhook, parser, scheduler, outbox e envio real permanecem preservados.

Proxima etapa recomendada: `Domain 1C - Services de Workspace e Contact`.


## Domain 1C - Services de Workspace e Contact

A fundacao de dominio agora possui services minimos para centralizar operacoes de `Workspace`, `WorkspaceMember` e `Contact`.

Services criados:

- `app/services/workspace_service.py`;
- `app/services/contact_service.py`.

O `DomainBackfillService` passou a reaproveitar esses services sem alterar o comportamento esperado do backfill.

Nao houve migration nova. `Reminder`, webhook, parser, scheduler, outbox e WhatsApp real continuam preservados.

Proxima etapa recomendada: `Domain 1D - Testes de compatibilidade e protecao do fluxo legado`.


## Domain 1D - Protecao do fluxo legado

A fundacao `Workspace`/`Contact` agora tem testes explicitos garantindo que o fluxo legado de `Reminder` permanece independente.

Protecoes adicionadas:

- `Reminder` continua sem `workspace_id`, `contact_id` ou `event_id` obrigatorio;
- confirmacao de `PendingReminder` cria `Reminder` sem exigir workspace ou contact;
- webhook legado cria pending/reminder sem criar dados de dominio automaticamente;
- scheduler processa lembrete legado mesmo quando workspace/contact ja existem.

Nao houve migration nova. `Event`, CRM, IA, campanhas e clinica continuam fora de escopo.

Proxima etapa recomendada: `Domain 2A - Compatibility Layer entre Reminder e futuro Event`.

## Domain 2A - Compatibility Layer entre Reminder e futuro Event

Foi criada uma camada interna e somente leitura para expor um `Reminder` legado como uma visao conceitual event-like.

Arquivos criados:

- `app/services/reminder_event_compatibility_service.py`;
- `app/tests/test_reminder_event_compatibility_service.py`.

A camada criou `LegacyEventView`, `LegacyEventType` e `ReminderEventCompatibilityService`.

Metodos principais:

- `from_reminder(reminder)`;
- `is_legacy_personal_reminder(event_view)`;
- `get_source_identity(event_view)`.

Decisao central: `Reminder` continua sendo a tabela e o fluxo real atual. `Event` ainda nao existe. Nao houve migration, migration de dados, alteracao de webhook, parser, scheduler, outbox ou WhatsApp real.

`Workspace` e `Contact` continuam como fundacao paralela. A visao legacy usa `workspace_id=None` e `contact_id=None` nesta sprint.

Proxima etapa recomendada: `Domain 2B - Event model design document ou Event foundation planning`.

## Domain 2B - Event model design document

Foi criado o documento tecnico `docs/EVENT_MODEL_DESIGN.md` para definir o futuro modelo `Event` antes de qualquer implementacao.

O documento registra:

- objetivo do `Event` como entidade central futura;
- motivos para nao substituir `Reminder` imediatamente;
- tipos e status futuros;
- campos minimos sugeridos para a futura tabela `events`;
- relacoes com `Workspace`, `Contact`, `Reminder`, `NotificationRecipient`, `ReminderRule`, `ReminderJob`, `OutboundMessage`, IA e CRM;
- riscos e decisoes recomendadas para a futura implementacao.

Nao houve codigo funcional, model SQLAlchemy, migration, alteracao de `Reminder`, webhook, parser, scheduler, outbox ou WhatsApp real.

Proxima etapa recomendada: `Domain 2C - Event model foundation`.

## Domain 2C - Event model foundation

Foi criada a fundacao minima do futuro `Event` em paralelo ao fluxo legado.

Arquivos principais:

- `app/models/event.py`;
- `alembic/versions/0007_event_model_foundation.py`;
- `app/tests/test_event_model_foundation.py`.

A tabela `events` possui campos para `workspace_id`, `created_by_user_id`, `primary_contact_id`, `type`, `status`, `title`, `description`, `starts_at`, `ends_at`, `timezone`, `source_type`, `source_id`, `created_at` e `updated_at`.

Decisao central: `Event` ainda nao e usado pelo fluxo de lembretes. `Reminder` continua sendo o fluxo real atual. Nao houve migracao de dados, alteracao em `Reminder`, webhook, parser, scheduler, outbox ou WhatsApp real.

Proxima etapa recomendada: `Domain 2D - EventService foundation`.

## Domain 2D - EventService foundation

Foi criado `app/services/event_service.py` com operacoes internas minimas para `Event`.

Metodos principais:

- `create_event()`;
- `get_event_by_id()`;
- `get_event_for_workspace()`;
- `list_events_for_workspace()`;
- `list_upcoming_events_for_workspace()`;
- `update_event_status()`.

O service valida `type`, `status`, existencia de workspace e, quando `primary_contact_id` e informado, valida que o contato pertence ao mesmo workspace.

Nao houve migration nova. `Event` continua fora do fluxo legado; `Reminder` segue sendo o fluxo real atual. Webhook, parser, scheduler, outbox e WhatsApp real nao foram alterados.

Proxima etapa recomendada: `Domain 2E - Event compatibility and safety tests`.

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

Objetivo: reforcar, por testes, que `NotificationRecipient` e `NotificationRecipientService` continuam paralelos ao fluxo legado e nao disparam envio, outbox, scheduler, webhook ou parser.

Entregue:

- `app/tests/test_notification_recipient_safety.py`;
- testes garantindo que criacao e atualizacao de recipients nao criam `OutboundMessage` nem `Reminder`;
- teste garantindo que o scheduler processa `Reminder` vencido, mas ignora `NotificationRecipient` ativo com `destination`;
- teste garantindo que o webhook de confirmacao continua criando `PendingReminder`/`Reminder` sem criar novo recipient;
- teste garantindo que confirmacao negativa cancela o pendente sem criar recipient;
- teste garantindo que updates de `Event` nao mutam recipients nem criam outbox;
- teste reforcando isolamento cross-workspace em leitura e update de recipients.

Nao houve codigo funcional novo, migration, endpoint, integracao com scheduler/outbox/webhook/parser/WhatsApp real, `ReminderRule`, `ReminderJob`, clinica, CRM, IA, campanhas ou painel.

Estado esperado apos a sprint:

- Alembic: `0008_notification_recipient_foundation (head)`;
- pytest: `278 passed`.

Proxima etapa recomendada: `Domain 4A - ReminderRule design document`.
## Domain 4A - ReminderRule design document

Status: concluido.

Objetivo: documentar o desenho tecnico da futura entidade `ReminderRule`, responsavel por definir quando, como e sob quais condicoes um `NotificationRecipient` deve ser avisado sobre um `Event`.

Entregue:

- `docs/REMINDER_RULE_DESIGN.md`;
- definicao do papel de `ReminderRule` como regra, nao envio;
- relacao futura com `Event`, `NotificationRecipient`, `ReminderJob`, `OutboundMessage`, scheduler, templates, consentimento, opt-out, clinica, cuidador/familia e IA operacional;
- proposta de campos futuros, tipos de regra, status, canais, offsets e condicoes;
- guardrails de Meta/WhatsApp/LGPD;
- decisao de preservar `Reminder` legado e manter WhatsApp real desligado.

Nao houve codigo funcional, model SQLAlchemy, tabela, migration, endpoint, alteracao em `Reminder`, webhook, parser, scheduler, outbox, `NotificationRecipient` ou WhatsApp real.

Estado esperado apos a sprint:

- Alembic: `0008_notification_recipient_foundation (head)`;
- pytest: `278 passed`.

Proxima etapa recomendada: `Domain 4B - ReminderRule model foundation`.
## Domain 4B - ReminderRule model foundation

Status: concluido.

Objetivo: criar a fundacao minima de `ReminderRule` como entidade paralela para definir regras futuras de aviso sem executar envio.

Entregue:

- `app/models/reminder_rule.py`;
- `alembic/versions/0009_reminder_rule_foundation.py`;
- `app/tests/test_reminder_rule_model_foundation.py`;
- tabela `reminder_rules` com FKs para `workspaces`, `events` e `notification_recipients` opcional;
- checks simples para `type`, `status` e `channel`;
- indices por `workspace_id`, `event_id`, `notification_recipient_id`, `status` e `(workspace_id, event_id)`;
- relacionamentos ORM simples com `Workspace`, `Event` e `NotificationRecipient`;
- testes de criacao, campos obrigatorios, recipient opcional/associado, multiplas rules, offsets, tipos/status/canais validos e invalidos, template opcional e compatibilidade com fluxo legado.

Nao houve integracao com scheduler, outbox, webhook, parser, WhatsApp real, `ReminderJob`, clinica, CRM, IA, campanhas ou painel.

`Reminder` continua sendo o fluxo real atual. Nao houve migracao de dados.

Estado esperado apos a sprint:

- Alembic: `0009_reminder_rule_foundation (head)`;
- pytest: `321 passed`.

Proxima etapa recomendada: `Domain 4C - ReminderRuleService foundation`.
## Domain 4C - ReminderRuleService foundation

Status: concluido.

Objetivo: criar `ReminderRuleService` como camada interna minima para operar rules sem conectar envio, scheduler, outbox, webhook ou parser.

Entregue:

- `app/services/reminder_rule_service.py`;
- `app/tests/test_reminder_rule_service.py`;
- criacao de rules com validacao de `workspace_id`, `event_id` e `notification_recipient_id` opcional;
- validacao de que o `Event` pertence ao workspace informado;
- validacao de que o `NotificationRecipient`, quando informado, pertence ao mesmo workspace e ao mesmo event;
- busca segura por workspace;
- listagem por evento e por workspace;
- listagem de rules ativas por evento;
- atualizacao simples de `status` e campos seguros da rule;
- testes garantindo que `channel="whatsapp"` e `template_key` nao criam outbox nem autorizam envio.

Nao houve migration nova. A sprint usa a tabela `reminder_rules` criada em `0009_reminder_rule_foundation`.

Nao houve chamada ao WhatsApp/Meta, integracao com scheduler/outbox, alteracao de webhook/parser, alteracao em `Reminder`, nem criacao de `ReminderJob`, clinica, CRM, IA ou campanhas.

Estado esperado apos a sprint:

- Alembic: `0009_reminder_rule_foundation (head)`;
- pytest: `346 passed`.

Proxima etapa recomendada: `Domain 4D - ReminderRule compatibility and safety tests`.
## Domain 4D - ReminderRule compatibility and safety tests

Status: concluido.

Objetivo: reforcar testes de compatibilidade para provar que `ReminderRule` e `ReminderRuleService` continuam paralelos ao fluxo legado antes do desenho de `ReminderJob`.

Entregue:

- `app/tests/test_reminder_rule_safety.py`;
- testes garantindo que create/update de rule nao cria `Reminder`, `PendingReminder`, `OutboundMessage` ou `ReminderJob`;
- teste garantindo que scheduler processa `Reminder` legado vencido, mas ignora `ReminderRule` vencida;
- testes garantindo que webhook positivo/negativo continua independente de rules;
- teste de isolamento cross-workspace em leituras e updates;
- teste garantindo que `EventService` e `NotificationRecipientService` nao criam nem executam rules;
- teste garantindo que `channel`, `template_key`, `requires_response` e `max_attempts` sao metadados de design, nao gatilhos de envio.

Nao houve codigo funcional, migration nova, alteracao de webhook, parser, scheduler, outbox, WhatsApp real, `PendingReminder`, `Reminder` ou criacao de `ReminderJob`.

Estado esperado apos a sprint:

- Alembic: `0009_reminder_rule_foundation (head)`;
- pytest: `353 passed`.

Proxima etapa recomendada: `Domain 5A - ReminderJob design document`.
## Domain 5A - ReminderJob design document

Status: concluido.

Objetivo: documentar o desenho tecnico da futura entidade `ReminderJob`, responsavel por representar uma execucao concreta e agendada derivada de `ReminderRule`.

Entregue:

- `docs/REMINDER_JOB_DESIGN.md`;
- definicao de `ReminderJob` como execucao concreta, nao provider, nao outbox e nao autorizacao de envio;
- relacao futura com `Workspace`, `Event`, `NotificationRecipient`, `ReminderRule`, `OutboundMessage`, scheduler, templates, consentimento, opt-out, auditoria, LGPD e IA operacional;
- proposta de campos futuros, status, idempotency key, lock, concorrencia, retry/backoff, cancelamento e expiracao;
- guardrails de Meta/WhatsApp, flags de producao e preservacao do `Reminder` legado;
- decisao de manter WhatsApp real desligado e nao conectar nada ao scheduler/outbox nesta sprint.

Nao houve codigo funcional, model SQLAlchemy, tabela, migration, endpoint, alteracao em `Reminder`, webhook, parser, scheduler, outbox, `ReminderRule` ou WhatsApp real.

Estado esperado apos a sprint:

- Alembic: `0009_reminder_rule_foundation (head)`;
- pytest: `353 passed`.

Proxima etapa recomendada: `Domain 5B - ReminderJob model foundation`.
## Domain 5B - ReminderJob model foundation

Status: concluido.

Objetivo: criar a fundacao minima de `ReminderJob` como entidade paralela para representar execucoes concretas futuras derivadas de `ReminderRule`.

Entregue:

- `app/models/reminder_job.py`;
- `alembic/versions/0010_reminder_job_foundation.py`;
- `app/tests/test_reminder_job_model_foundation.py`;
- tabela `reminder_jobs` com FKs para `workspaces`, `events`, `notification_recipients`, `reminder_rules` e `outbound_messages` opcional;
- `idempotency_key` obrigatorio com indice unico;
- checks simples para `status` e `channel`;
- campos de lock, tentativa, retry/backoff, template, consentimento, opt-out, aprovacao de template, cancelamento e falha;
- relacionamentos ORM simples com `Workspace`, `Event`, `NotificationRecipient` e `ReminderRule`;
- testes de criacao, obrigatoriedade, idempotencia, status/canais, lock, retry/backoff, flags de template/consentimento e compatibilidade com fluxo legado.

Nao houve integracao com scheduler, outbox, webhook, parser, WhatsApp real, criacao automatica de `OutboundMessage`, alteracao de `Reminder` legado, ConsentLog, OptOutGuard, TemplateGuard, clinica, CRM, IA ou campanhas.

Estado esperado apos a sprint:

- Alembic: `0010_reminder_job_foundation (head)`;
- pytest: `390 passed`.

Proxima etapa recomendada: `Domain 5C - ReminderJobService foundation`.
## Domain 5C - ReminderJobService foundation

Status: concluido.

Objetivo: criar `ReminderJobService` como camada interna minima para operar jobs sem conectar scheduler, outbox, webhook, parser ou WhatsApp real.

Entregue:

- `app/services/reminder_job_service.py`;
- `app/tests/test_reminder_job_service.py`;
- geracao deterministica de `idempotency_key` por workspace, event, rule, recipient e horario;
- criacao de jobs com validacao de workspace, event, recipient e rule;
- validacao de que `Event`, `NotificationRecipient` e `ReminderRule` pertencem ao mesmo workspace e event;
- validacao de compatibilidade quando a rule aponta para um recipient especifico;
- busca segura por workspace;
- listagem por event, workspace, pending e due;
- atualizacao simples de status;
- atualizacao de lock metadata e retry metadata sem execucao real;
- testes garantindo que `channel="whatsapp"`, `template_key` e flags de consentimento/template nao criam outbox nem autorizam envio.

Nao houve migration nova. A sprint usa a tabela `reminder_jobs` criada em `0010_reminder_job_foundation`.

Nao houve chamada ao WhatsApp/Meta, integracao com scheduler/outbox, alteracao de webhook/parser, alteracao em `Reminder`, criacao de `OutboundMessage`, ConsentLog, OptOutGuard, TemplateGuard, clinica, CRM, IA ou campanhas.

Estado esperado apos a sprint:

- Alembic: `0010_reminder_job_foundation (head)`;
- pytest: `416 passed`.

Proxima etapa recomendada: `Domain 5D - ReminderJob compatibility and safety tests`.
## Domain 5D - ReminderJob compatibility and safety tests

Status: concluido.

Objetivo: reforcar testes de compatibilidade e seguranca para garantir que `ReminderJob` e `ReminderJobService` continuam paralelos ao fluxo legado antes de qualquer orquestracao real.

Entregue:

- `app/tests/test_reminder_job_safety.py`;
- testes de criacao direta e via service sem criacao de `OutboundMessage`;
- testes de due jobs vencidos sem processamento pelo scheduler legado;
- testes de listagem due/pending sem side effects e com isolamento por workspace;
- testes de lock metadata e retry metadata sem execucao real;
- testes de idempotencia duplicada sem outbox e sem chamada ao provider;
- testes garantindo que `EventService`, `NotificationRecipientService` e `ReminderRuleService` nao criam jobs automaticamente;
- testes garantindo que confirmacao/cancelamento de `PendingReminder` e webhook legado nao criam `ReminderJob`.

Nao houve migration nova. Nao houve alteracao funcional em scheduler, outbox, webhook, parser, WhatsApp real, `Reminder` legado, `PendingReminder`, callbacks ou provider Meta.

Decisao mantida: `ReminderJob` e `ReminderJobService` continuam fundacao paralela. `channel="whatsapp"` e apenas configuracao futura; `template_key` nao significa template aprovado; flags de consentimento/template/opt-out nao autorizam envio; lock/retry/backoff continuam apenas metadados.

Estado esperado apos a sprint:

- Alembic: `0010_reminder_job_foundation (head)`;
- pytest: suite completa com os testes novos passando.

Proxima etapa recomendada: `Domain 6A - Delivery Guardrails design document`.

## Domain 6A - Delivery Guardrails design document

Status: concluido.

Objetivo: criar o design formal da camada futura que decide se um `ReminderJob` pode virar outbox/tentativa de entrega.

Entregue:

- `docs/DELIVERY_GUARDRAILS_DESIGN.md`;
- definicao futura de `ConsentLog`;
- definicao futura de `OptOutGuard`;
- definicao futura de `TemplateGuard`;
- definicao futura de `ChannelPolicy`;
- definicao futura de `DeliveryEligibility`;
- fluxo seguro `ReminderJob -> DeliveryGuardrails -> OutboundMessage -> Provider`;
- regras de LGPD, minimizacao de dados, auditoria, ambiente e flags.

Nao houve codigo funcional, model SQLAlchemy, migration, endpoint, scheduler, outbox, webhook, parser, alteracao em `Reminder` legado, chamada Meta/WhatsApp ou ativacao de WhatsApp real.

Decisao mantida: nenhum `ReminderJob` pode virar outbox sem guardrails explicitos. `channel="whatsapp"`, `template_key`, `destination` e flags de consentimento/template sao configuracoes/referencias, nao autorizacao de envio.

Proxima etapa recomendada: `Domain 6B - ConsentLog model foundation`.

## Domain 6B - ConsentLog model foundation

Status: concluido.

Objetivo: criar a fundacao minima de auditoria de consentimento com escopo por workspace/contact/channel/destination.

Entregue:

- `app/models/consent_log.py`;
- `alembic/versions/0011_consent_log_foundation.py`;
- `app/tests/test_consent_log_model_foundation.py`;
- tabela `consent_logs`;
- FKs para `workspaces` e `contacts`;
- checks para `channel`, `consent_type`, `status` e `source`;
- indices para consultas futuras por workspace, contact, channel, destination e status;
- relacionamento ORM simples com `Workspace` e `Contact`.

Decisao mantida: `ConsentLog` e apenas fundacao de dados/auditoria. Ele nao autoriza envio real sozinho, nao substitui `OptOutGuard`, nao substitui `TemplateGuard`, nao cria outbox, nao chama Meta/WhatsApp, nao altera `ReminderJob`, nao altera `Reminder` legado e nao altera webhook/parser.

Historico de consentimento: multiplos registros para o mesmo workspace/contact/channel/destination sao permitidos para preservar trilha auditavel, como `granted` antigo e `revoked` posterior.

Estado esperado apos a sprint:

- Alembic: `0011_consent_log_foundation (head)`;
- pytest: suite completa com os testes novos passando.

Proxima etapa recomendada: `Domain 6C - ConsentLogService foundation`.

## Domain 6C - ConsentLogService foundation

Status: concluido.

Objetivo: criar service interno para registrar e consultar fatos de consentimento sem autorizar entrega.

Entregue:

- `app/services/consent_log_service.py`;
- `app/tests/test_consent_log_service.py`;
- `ConsentState` com `granted`, `revoked`, `expired` e `unknown`;
- registro append-only de concessoes e revogacoes;
- consulta por id e por workspace;
- historico por workspace/contact/channel/destination;
- consentimento mais recente por escopo e `as_of`;
- resolucao deterministica de estado com revogacao prevalecendo em empate de horario;
- validacao de workspace, contact, channel, destination, consent_type e source.

Nao houve migration nova. Nao houve integracao com scheduler, outbox, webhook, parser, `ReminderJob`, `Reminder`, `PendingReminder` ou provider externo.

Decisao mantida: `ConsentLogService` interpreta historico para auditoria e estado, mas nao decide elegibilidade de entrega. Ele nao substitui `OptOutGuard`, `TemplateGuard`, `ChannelPolicy` ou `DeliveryGuard`.

Estado esperado apos a sprint:

- Alembic: `0011_consent_log_foundation (head)`;
- pytest: suite completa com os testes novos passando.

Proxima etapa recomendada: `Domain 6D - ConsentLog compatibility and safety tests`.

## Domain 6D - ConsentLog compatibility and safety tests

Status: concluido.

Foi criado `app/tests/test_consent_log_safety.py` com 15 cenarios coletados para confirmar que o historico de consentimento continua isolado do fluxo operacional. Os testes cobrem ausencia de outbox, `ReminderJob`, lembretes e chamadas de provider; compatibilidade do webhook/parser/scheduler legado; isolamento por workspace e escopo; historico append-only; e resolucao deterministica de concessao, revogacao, expiracao e ausencia de historico.

Nao houve migration, alteracao de model nem integracao de entrega. `granted` continua sendo apenas estado auditavel e nao autoriza envio. `OptOutGuard`, `TemplateGuard`, `ChannelPolicy`, `DeliveryEligibility`, `DeliveryGuard` e RBAC por workspace continuam pendentes.

Proxima etapa recomendada: `Domain 7A - Opt-out domain and guard design`.

## Domain 7A - Opt-out domain and guard design

Status: concluido.

Foi criado `docs/OPT_OUT_GUARD_DESIGN.md` como fonte de verdade para o futuro `OptOutLog`, `OptOutService` e `OptOutGuard`. A decisao mantem consentimento e opt-out separados: opt-out vigente prevalece sobre grant, reentrada nao recria consentimento e todo historico sera append-only e isolado por workspace/contact/channel/destination/scope.

Nao houve codigo, migration, model, service, webhook, scheduler, outbox ou provider. Proxima etapa recomendada: `Domain 7B - OptOutLog model foundation`.

## Domain 7B - OptOutLog model foundation

Status: concluido.

Foram criados `OptOutLog`, migration `0012_opt_out_log_foundation` e testes de model. A tabela preserva historico append-only com actions `opted_out`/`resubscribed`, scopes `all`/`transactional`/`reminder`/`marketing`, fontes auditaveis e escopo multi-tenant.

Nao existe `OptOutService`, `OptOutGuard`, bloqueio automatico, webhook de opt-out, integracao com jobs/outbox ou chamada de provider. Proxima etapa recomendada: `Domain 7C - OptOutService foundation`.

## Domain 7C - OptOutService foundation

Status: concluido.

Foram criados `app/services/opt_out_service.py` e `app/tests/test_opt_out_service.py`. `OptOutState` resolve somente `opted_out`, `resubscribed` ou `unknown`; a service valida tenant/contact, preserva historico append-only e usa escopo exato com `as_of` deterministico.

## Domain 7D - Opt-out compatibility and safety tests

Status: concluido.

`app/tests/test_opt_out_safety.py` adiciona 14 cenarios para confirmar que o historico de opt-out permanece isolado de webhook, parser, scheduler, jobs, outbox e provider. A suite cobre append-only, tenant, escopo exato, `as_of`, empate conservador, reentrada sem consentimento e ausencia de efeitos de entrega.

## Domain 8A - Template approval and Template Guard design

Status: concluido.

Foi criado `docs/TEMPLATE_GUARD_DESIGN.md` como fonte de verdade para o futuro catalogo `MessageTemplate`, `MessageTemplateService`, `TemplateGuard`, renderer e sincronizacao. `template_key` continua apenas referencia logica; status interno, status do provider, idioma, versao, finalidade, ambiente, conta e variaveis precisam ser avaliados antes de qualquer futura entrega.

Nao houve model, migration, service, provider, outbox ou chamada Meta. Proxima etapa recomendada: `Domain 8B - MessageTemplate model foundation`.

## Domain 8B - MessageTemplate model foundation

Status: concluido.

Foram criados `MessageTemplate`, tabela `message_templates`, migration `0013_message_template_foundation` e testes de model. A identidade logica combina workspace, canal, provider, key, idioma, versao, ambiente e referencia de conta; identidades externas continuam opcionais para permitir estado `draft`.

O model registra somente estado interno e ultimo estado externo conhecido. Nao existe service, guard, renderer, sincronizacao, outbox ou chamada Meta. Proxima etapa recomendada: `Domain 8C - MessageTemplateService foundation`.

## Domain 8C - MessageTemplateService foundation

Status: concluido.

`app/services/message_template_service.py` agora opera apenas o catalogo interno: cria registros, consulta por ID/workspace/identidade, lista escopos e versoes, lista status interno `active`, atualiza status interno, registra o ultimo status externo observado e cria nova versao explicita. A identidade inclui workspace, canal, provider, key, idioma, versao, ambiente e conta; duplicatas recebem `ValueError` antes do `flush`.

O service valida dominio, JSON, timestamps UTC e isolamento por workspace. Ele usa `flush`, sem `commit`, para manter a transacao no chamador. `active` e `approved` continuam fatos de catalogo, nao autorizacao de entrega. Nao ha guard, renderer, sync Meta, provider client, outbox, alteracao de rules/jobs ou chamada externa. Proxima etapa recomendada: `Domain 8D - Template compatibility and safety tests`.

## Domain 8D - Template compatibility and safety tests

Status: concluido.

`app/tests/test_message_template_safety.py` adiciona 37 cenarios para confirmar que catalogo e entrega permanecem separados. A suite cobre legado, rules, jobs, outbox, consentimento, opt-out, provider, identidade multi-tenant, versoes e JSON sem renderizacao.

`template_key`, `internal_status="active"`, `provider_status="approved"`, a combinacao dos dois, ambiente de producao e identidade externa continuam sem efeito de entrega. Nao ha Template Guard, renderer, sync Meta, provider call, outbox ou autorizacao. Proxima etapa recomendada: `Domain 8E - TemplateGuard foundation`.

## Domain 8E - TemplateGuard foundation

Status: concluido.

Foram criados `app/services/template_guard.py` e `app/tests/test_template_guard.py`. `TemplateGuard.evaluate()` recebe identidade exata, versao obrigatoria, finalidade, categoria, ambiente, conta, nomes de variaveis e `evaluated_at`; retorna decisao `eligible`, `ineligible` ou `indeterminate` com reason code estavel.

O guard e read-only e avalia, nesta ordem: identidade, status interno, status externo conhecido, freshness explicita, validade, categoria, finalidade e schema estrutural de variaveis. `eligible` significa somente compatibilidade do template e nao considera consentimento, opt-out, recipient, Channel Policy, outbox ou envio. Proxima etapa recomendada: `Domain 8F - TemplateGuard compatibility and safety tests`.

## Domain 8F - TemplateGuard compatibility and safety tests

Status: concluido.

`app/tests/test_template_guard_safety.py` adiciona 30 testes de seguranca e compatibilidade. A suite confirma decisoes deterministicas, identidade exata sem fallback, precedencia, freshness, validade, schema estrutural de variaveis, imutabilidade e ausencia de dados sensiveis em `details`.

As avaliacoes permanecem estritamente read-only: nao alteram templates, rules, jobs, outbox, ConsentLog ou OptOutLog; nao renderizam, nao chamam provider e nao integram o fluxo legado. `eligible` continua sendo apenas compatibilidade do template, nunca autorizacao completa de entrega. O drift historico de quatro indices do Alembic continua fora deste dominio. Proxima etapa recomendada: `Domain 9A - OptOutGuard foundation`.

## Domain 9A - OptOutGuard foundation

Status: concluido.

Foram criados `app/services/opt_out_guard.py` e `app/tests/test_opt_out_guard.py`. `OptOutGuard.evaluate()` interpreta somente o estado de opt-out do escopo exato e, quando aplicavel, do escopo `all`, no mesmo `evaluated_at` e com isolamento por workspace, contact, channel e destination.

O guard retorna `blocked`, `not_blocked` ou `indeterminate` com reason code estavel. Qualquer `opted_out` aplicavel vence reentrada no outro escopo; reentrada afeta apenas seu proprio escopo; ausencia de historico retorna `not_blocked`, nunca autorizacao de entrega. A camada e read-only, nao consulta consentimento, nao altera jobs/outbox e nao chama provider. Proxima etapa recomendada: `Domain 9B - OptOutGuard compatibility and safety tests`.

## Domain 9B - OptOutGuard compatibility and safety tests

Status: concluido.

`app/tests/test_opt_out_guard_safety.py` adiciona 23 testes de seguranca e compatibilidade. A suite confirma precedencia entre scope exato e `all`, reentrada limitada ao proprio scope, determinismo temporal, isolamento por workspace/contact/channel/destination, resultado minimizado e ausencia de metodos perigosos.

As decisoes continuam somente informativas: `blocked` nao cancela jobs nem altera outbox; `not_blocked` nao autoriza entrega; `indeterminate` nao adota fallback permissivo. O guard nao consulta consentimento, nao chama provider e nao altera logs. O drift historico dos quatro indices do Alembic continua fora de escopo. Proxima etapa recomendada: `Domain 10A - ConsentGuard foundation`.

## Domain 10A - ConsentGuard foundation

Status: concluido.

Foram criados `app/services/consent_guard.py` e `app/tests/test_consent_guard.py`. `ConsentGuard.evaluate()` usa somente `ConsentLogService.resolve_consent_state()` para uma identidade exata de workspace, contact, channel, destination, consent type e instante avaliado.

Somente `granted` retorna `satisfied`; `revoked`, `expired` e `unknown` retornam `not_satisfied`; estado inesperado retorna `indeterminate`. O resultado imutavel contem apenas decisao, reason code, instante, tipo e estado. O guard delega `as_of`, expiracao e empate que favorece revogacao ao service, nao tem fallback entre tipos e nao altera registros. `satisfied` nao autoriza entrega. Proxima etapa recomendada: `Domain 10B - ConsentGuard compatibility and safety tests`.

## Domain 10B - ConsentGuard compatibility and safety tests

Status: concluido.

Foi criado `app/tests/test_consent_guard_safety.py` com 24 testes de compatibilidade e seguranca. A suite confirma separacao do fluxo legado, rules, jobs e outbox; identidade exata sem fallback; fronteiras de `as_of` e expiracao; empate por revogacao; isolamento de workspace e ausencia de efeitos externos.

`satisfied` continua somente consent-level, `not_satisfied` nao executa bloqueio operacional e `indeterminate` nao recebe fallback permissivo. Nenhum ConsentLog, OptOutLog, rule, job ou outbox e alterado durante a avaliacao. Proxima etapa recomendada: `Domain 11A - Channel Policy design`.

## Domain 11A - Channel Policy design

Status: concluido.

Foi criado `docs/CHANNEL_POLICY_DESIGN.md`, exclusivamente documental. O design adota `ChannelPolicyRule` por workspace, com channel e environment exatos, `purpose` e `recipient_role` com wildcard explicito `all`, efeito `allow` ou `deny`, vigencia inclusiva e ausencia de regra em modo fail-closed.

O futuro guard sera read-only e channel-policy-level: maior especificidade vence, `deny` vence empate e `indeterminate` nunca permite. Nao ha model, migration, service, guard, integracao com jobs/outbox, provider ou Delivery Eligibility. Proxima etapa recomendada: `Domain 11B - ChannelPolicyRule model foundation`.

## Domain 11B - ChannelPolicyRule model foundation

Status: concluido.

Foram criados `app/models/channel_policy_rule.py`, a migration `0014_channel_policy_rule_foundation` e `app/tests/test_channel_policy_rule_model_foundation.py`. A tabela `channel_policy_rules` registra regras internas por workspace para channel, purpose, recipient role, environment, effect, status e periodo opcional de vigencia.

A fundacao inclui constraints de dominio, periodo coerente, indices de matching e relacionamento nao destrutivo com `Workspace`. Nao foi criada constraint unique: combinacoes repetidas ou historicamente conflitantes permanecem representaveis, e a validacao futura de duplicidade exata ficara no service para evitar semantica divergente de `NULL` entre SQLite e PostgreSQL. Nao ha seed, regra default, service, guard, Delivery Eligibility ou integracao operacional. Proxima etapa recomendada: `Domain 11C - ChannelPolicyService foundation`.

## Domain 11C - ChannelPolicyService foundation

Status: concluido.

Foi criado `app/services/channel_policy_service.py` com criacao, consultas tenant-scoped, listagem administrativa, listagem de candidatas, atualizacao de status e alteracao de vigencia somente para regras `draft`. Todos os metodos que escrevem usam `flush()` e deixam o commit sob controle do chamador.

`create_rule()` normaliza strings por trim, valida workspace, dominios, periodo, source, reason e metadata JSON. Duplicata exata compara todos os campos de negocio, inclusive source, reason e metadata; o pre-filtro SQL fica restrito ao workspace e campos escalares, enquanto metadata e comparada estruturalmente em Python. Conflitos, sobreposicoes e efeitos opostos continuam preservados. O service nao resolve politica, nao aplica default deny, nao chama guards ou provider e nao integra jobs/outbox. Proxima etapa recomendada: `Domain 11D - ChannelPolicyService compatibility and safety tests`.

## Domain 11D - ChannelPolicyService compatibility and safety tests

Status: concluido.

Foi criado `app/tests/test_channel_policy_service_safety.py` com 17 testes dedicados. A suite confirma que webhook, parser e scheduler legados nao importam o service, e que regras allow/deny, consultas e updates nao alteram reminders, pending reminders, rules, jobs, outbox, templates ou opt-out.

Os testes cobrem isolamento por workspace, duplicata estrutural de metadata, conflitos intencionais, lista vazia sem default deny, vigencia inclusiva, normalizacao UTC de datetimes ingenuos, rollback do chamador, ordenacao deterministica, consultas read-only e API limitada. Nenhum guard ou provider e chamado; nenhuma decisao de politica e produzida. Proxima etapa recomendada: `Domain 11E - ChannelPolicyGuard foundation`.

## Domain 11E - ChannelPolicyGuard foundation

Status: concluido.

Foi criado `app/services/channel_policy_guard.py` com `ChannelPolicyGuard.evaluate(context)`. O contexto e imutavel, concreto e sem dados pessoais; o resultado imutavel expoe apenas decisao, reason code, instante normalizado, dimensoes avaliadas e um ID representativo. O guard consulta `ChannelPolicyService.list_candidate_rules()` uma vez, aplica default deny quando a lista esta vazia e resolve somente a politica interna do canal.

A precedencia e `exact/exact > exact/all > all/exact > all/all`. Somente o maior nivel participa da decisao; `deny` vence empate nesse nivel e o menor ID elegivel e a regra representativa deterministica. Candidatos estruturalmente invalidos retornam `indeterminate`, nunca `allowed`. O guard nao cria ou altera dados, nao chama outros guards, jobs, outbox ou provider, e `allowed` nao autoriza entrega completa. Alembic permanece em `0014`; o drift historico de quatro indices continua fora de escopo. Proxima etapa recomendada: `Domain 11F - ChannelPolicyGuard compatibility and safety tests`.

## Domain 11F - ChannelPolicyGuard compatibility and safety tests

Status: concluido.

Foi criado `app/tests/test_channel_policy_guard_safety.py` com 33 testes dedicados. A suite confirma que o guard permanece isolado do webhook, parser e scheduler legados e que as decisoes `allowed`, `not_allowed` e `indeterminate` nao alteram reminders, pending reminders, rules, jobs, outbox, consentimento, opt-out ou templates.

Os testes verificam consulta unica ao service, contexto normalizado, default deny sem persistencia, ranking `exact/exact > exact/all > all/exact > all/all`, descarte dos niveis inferiores, deny em empate, duplicatas e menor ID deterministico. Candidatos inconsistentes retornam `indeterminate` sem fallback permissivo; o resultado segue minimizado e tenant-scoped. Nao ha provider, composicao de guards ou autorizacao completa de entrega. Alembic permanece em `0014`; o drift de quatro indices continua conhecido. Proxima etapa recomendada: `Domain 12A - Delivery Eligibility design`.

## Domain 12A - Delivery Eligibility design

Status: concluido como design documental.

`docs/DELIVERY_ELIGIBILITY_DESIGN.md` especifica o futuro `DeliveryEligibilityService` como composicao read-only de `OptOutGuard`, `ConsentGuard`, `ChannelPolicyGuard` e `TemplateGuard`. O componente recebera um unico contexto canonico, resolvera `evaluated_at` uma vez e construira internamente os quatro subcontextos para impedir divergencia de workspace, contato, canal, destination, purpose, ambiente ou instante.

Somente `not_blocked + satisfied + allowed + eligible` produzira `eligible`. Bloqueios explicitos produzirao `not_eligible` e prevalecerao sobre estados indeterminados; sem bloqueio, qualquer `indeterminate` manter-se-a fail-closed. Os quatro guards deverao ser avaliados em ordem fixa nos retornos normais, sem short-circuit, para produzir reasons completas e deterministicas.

O design nao cria model, migration, service, guard, job, outbox ou integracao com provider. A matriz aprovada esta em `docs/DELIVERY_ELIGIBILITY_PURPOSE_MAPPING_DECISION.md`; `authentication` continua bloqueado nesta fase e `follow_up` somente e valido quando operacional ou assistencial ligado a continuidade existente. Proxima etapa recomendada: `Domain 12B - DeliveryEligibility foundation`, com GPT-5.6 Sol e Reasoning Extra High.

## Domain 12A.1 - Purpose, Consent and Opt-Out Mapping Decision

Status: concluido como decisao documental.

Foi criado `docs/DELIVERY_ELIGIBILITY_PURPOSE_MAPPING_DECISION.md` como fonte canonica dos mapeamentos aprovados. A matriz permite `appointment_reminder -> reminder/reminder`, `appointment_confirmation -> confirmation/transactional`, `reschedule -> transactional/transactional`, `follow_up` operacional -> `support/transactional` e `marketing_campaign -> marketing/marketing`.

`authentication` permanece conhecido pelos catalogos, porem bloqueado sem mapeamento de elegibilidade. Purpose desconhecido, ambiguo, nao aprovado ou incompleto deve falhar na validacao, sem fallback ou conversao silenciosa para `indeterminate`. Nenhum codigo, migration, guard ou integracao operacional foi criado. Proxima etapa recomendada: `Domain 12B - DeliveryEligibility foundation`, com GPT-5.6 Sol e Reasoning Extra High.

## Domain 12B - DeliveryEligibility foundation

Status: concluido como foundation read-only.

Foram criados `app/services/delivery_eligibility_service.py` e `app/tests/test_delivery_eligibility_service.py`. `DeliveryEligibilityService.evaluate()` recebe um unico `DeliveryEligibilityContext`, valida a entrada, deriva consent type e opt-out scope da matriz aprovada, resolve um unico instante UTC e constroi internamente os contextos de OptOut, Consent, Channel Policy e Template.

Os quatro guards sao obrigatorios e avaliados uma vez na ordem canonica, sem short-circuit nos retornos normais. Somente quatro positivos produzem `eligible`; qualquer negativo explicito produz `not_eligible` e prevalece sobre `indeterminate`; incerteza sem negativo produz `indeterminate`. Reasons e summaries sao ordenados, imutaveis e minimizados. Contrato de guard invalido nunca vira positivo, enquanto excecao inesperada e propagada.

O componente nao cria sessao, nao persiste, nao cria job ou outbox e nao chama provider. A mesma sessao read-only e contrato do chamador; o instante comum nao garante snapshot forte e PostgreSQL ainda deve ser validado antes de producao. `follow_up` depende da classificacao previa do chamador e `authentication` segue bloqueado.

Validacao final local: `1243 passed`; `alembic current` e `alembic heads` em `0014_channel_policy_rule_foundation (head)`. `alembic check` continua apontando somente os quatro indices historicos conhecidos em `users`, `reminders`, `pending_reminders` e `message_logs`. O working tree deve estar limpo e sincronizado com `origin/main` ao concluir o commit desta sprint. Proxima etapa recomendada: `Domain 12C - DeliveryEligibility compatibility and safety tests`, com GPT-5.6 Terra e Reasoning High.

## Domain 12C - DeliveryEligibility compatibility and safety tests

Status: concluido.

Foi criado `app/tests/test_delivery_eligibility_safety.py`, com cenarios integrados sobre guards e services reais, sessao SQLite e dados tenant-scoped. A suite prova elegibilidade completa, todos os bloqueios principais, isolamento entre workspaces e destination, consumo da matriz aprovada, `authentication` bloqueado, precedence fail-closed e ausencia de short-circuit normal.

A avaliacao foi comprovada read-only: nao cria ou altera consent logs, opt-out logs, templates, policies, events, recipients, rules, jobs, outbox, reminders, pending reminders ou message logs; nao executa flush, commit ou rollback; e nao chama WhatsAppService ou outra integracao externa. O fluxo legado, scheduler e rotas continuam sem referencia ao service. Nenhuma migration ou codigo de producao foi alterado.

Checkpoint final desta sprint: `1269 passed` em `204.90s`; Alembic current e heads em `0014_channel_policy_rule_foundation (head)`; e `alembic check` limitado aos quatro indices historicos conhecidos. O working tree fica limpo apos commit/push. Riscos mantidos: o instante comum nao garante snapshot forte, PostgreSQL nao foi validado, `follow_up` depende do chamador e `authentication` segue bloqueado. Proxima sprint: `Domain 13A - Delivery Guard design`, exclusivamente documental, com GPT-5.6 Sol e Reasoning High.

## Domain 13A - Delivery Guard design

Status: concluido como design exclusivamente read-only, sem integracao operacional.

Documento principal: `docs/DELIVERY_GUARD_DESIGN.md`.

O design confirma `DeliveryGuard.evaluate(context)` como a unica API conceitual e separa eligibility de seguranca operacional e da futura preparacao transacional. As decisions sao `passed`, `blocked` e `indeterminate`; `passed` permite apenas tentar a transacao futura e nunca significa lock adquirido, outbox criada, provider chamado ou mensagem enviada.

A auditoria confirmou bloqueadores anteriores ao core: tentativas opcionais no job, lock sem lease/expiracao, ausencia de environment/route no job e vinculo job/outbox insuficiente para provar tenant-scoped que nenhuma outbox existe. Eligibility devera chegar como evidence imutavel da mesma operacao, com freshness e binding; booleano externo nao sera aceito.

Nenhum codigo, teste, model, migration, schema, lock, outbox ou provider foi alterado. Commit da sprint: `Document delivery guard design`. Validacao final: `1269 passed in 244.97s`; Alembic em `0014_channel_policy_rule_foundation (head)` e drift limitado aos quatro indices historicos. Producao continua nao autorizada.

Proxima sprint recomendada: `Domain 13A.1 - Delivery preparation schema and binding decision`, documental, antes de qualquer migration ou `DeliveryGuard` core.

## Domain 13A.1 - Delivery preparation schema and binding decision

Status: concluido como decisao documental; nenhuma migration ou integracao operacional criada.

Documento principal: `docs/DELIVERY_PREPARATION_SCHEMA_BINDING_DECISION.md`.

Decisoes: reverse link em `OutboundMessage.reminder_job_id`, cardinalidade 0..1 por unique, workspace/FK composta na outbox, deprecacao faseada do link antigo, lease com token/owner/expiracao, tentativas de preparacao separadas do dispatch, environment no job, route no snapshot da outbox e eligibility evidence fresca da mesma operacao.

O legado permanece com `reminder_job_id` nulo e continua usando `user_id`, `reminder_id` e `phone_number`. Novos recipients/canais exigirao destination generica e nullability condicional dos campos legados. Dual-write permanente e proibido.

Nenhum codigo, teste, model, schema, claim, outbox ou provider foi alterado. Commit da sprint: `Decide delivery preparation schema bindings`. Validacao final: `1269 passed in 189.43s`; Alembic permanece em `0014_channel_policy_rule_foundation (head)` e producao continua nao autorizada.

Proxima sprint: `Domain 13B - Delivery preparation schema foundation`, com GPT-5.6 Sol e Reasoning Extra High.

## Domain 13B - Delivery preparation schema foundation

Status: concluido. Migration `0015_delivery_preparation_schema_foundation` criada e aplicada, sem integracao operacional.

Models alterados: `ReminderJob` recebeu environment e campos de lease; `OutboundMessage` recebeu workspace, reverse link canonico, destination e snapshots operacionais. A cardinalidade 0..1 e protegida por unique, e a FK composta impede binding job/outbox entre workspaces. O link antigo foi preservado como compatibilidade view-only e nao existe dual-write.

O backfill e fail-closed e somente deriva reverse link/workspace univocos, destination por telefone e tentativas sob regras deterministicas. Environment e provider route nunca sao inferidos. Snapshot completo e lease estrita permanecem transitivos para dados legados.

Foram criados 30 testes de model/schema e 7 testes de migration. Resultado final: `1306 passed in 241.85s`; Alembic current/heads em `0015_delivery_preparation_schema_foundation (head)`; `alembic check` somente com `ix_users_id`, `ix_reminders_id`, `ix_pending_reminders_id` e `ix_message_logs_id`. Commit da sprint: `Add delivery preparation schema foundation`.

Nenhum claim, lease operacional, DeliveryGuard, scheduler, dispatcher ou provider foi conectado. Producao continua nao autorizada. Proxima sprint: `Domain 13C - Delivery preparation schema compatibility and safety tests`, com validacao PostgreSQL antes de claim.

## Domain 13C - Delivery preparation schema compatibility and safety tests

Status: safety portatil concluida; gate PostgreSQL bloqueado.

Foram criados `app/tests/test_delivery_preparation_schema_safety.py` e `app/tests/test_delivery_preparation_postgresql.py`. A suite portatil cobre unique, FK composta, tenant scope, dual-FK sem dual-write, ORM, lease, attempts, environment, snapshots, backfill, downgrade, re-upgrade, correspondencia model/schema e legado. A suite PostgreSQL opt-in cobre banco limpo, constraints, nulos, FK cross-workspace, insert concorrente, migration e `alembic check`.

PostgreSQL nao foi executado: `DELIVERY_PREPARATION_POSTGRESQL_URL` estava ausente e o Docker local nao estava ativo. Nao alegar concorrencia aprovada. Resultado final local: `1340 passed, 5 skipped in 137.99s`; os cinco skips sao exclusivamente PostgreSQL. Alembic permanece em `0015_delivery_preparation_schema_foundation (head)` e o drift continua limitado aos quatro indices historicos.

Nenhum codigo de producao ou migration foi alterado. Commit planejado: `Add delivery preparation schema safety tests`. Working tree deve terminar limpa apos commit/push. Claim, recovery, preparacao transacional, guard, scheduler de jobs e provider continuam inexistentes; producao nao autorizada.

Proxima etapa: `Domain 13C.1 - PostgreSQL delivery preparation safety validation`. Somente depois da aprovacao PostgreSQL recomendar `Domain 13D - Claim and lease service design`.

## Domain 13C.1 - Fix Alembic PostgreSQL URL interpolation

Status: concluida e aprovada em PostgreSQL real descartavel.

A causa raiz era o `ConfigParser` do Alembic interpretando `%` de URLs percent-encoded antes de qualquer conexao. `alembic/env.py` agora escapa `%` apenas ao gravar `sqlalchemy.url`; a leitura devolve a URL logica original. O teste unitario cobre `%3D`, `%20`, `%2F` e `%25`.

Depois desse desbloqueio surgiram dois defeitos objetivos independentes: revision IDs existentes excedem os 32 caracteres da tabela tecnica padrao no PostgreSQL, e a migration `0004` continha `strftime` exclusivo do SQLite. Ambos foram corrigidos de forma localizada. A migration `0015` e os models nao foram alterados. O teste PostgreSQL tambem passou a ocultar a URL em representacoes de falha e a avaliar somente o relatorio real de drift, sem confundir logs de sequences.

Validacoes: PostgreSQL `5 passed` duas vezes, zero skips; suites relacionadas `81 passed`; suite completa com PostgreSQL `1348 passed`; Alembic current/heads em `0015_delivery_preparation_schema_foundation (head)`; check somente com os quatro indices historicos. Container e variaveis temporarias foram removidos. Producao continua nao autorizada.

Proxima sprint: `Domain 13D - Claim and lease service design`, com GPT-5.6 Sol e Reasoning High.

## Domain 13D - Claim and lease service design

Status: concluida, exclusivamente documental.

Documento canonico: `docs/CLAIM_AND_LEASE_SERVICE_DESIGN.md`. Ele fecha `ReminderJobClaimService`, APIs `claim_job`, `claim_due_jobs`, `renew_claim`, `release_claim` e `validate_claim`, sem `abandon_claim` separado e sem commit interno.

Decisoes centrais: PostgreSQL usa clock do banco, `UPDATE ... RETURNING` individual e `FOR UPDATE SKIP LOCKED` no batch; SQLite e single-worker funcional; somente `pending` desbloqueado e `locked` expirado sao claimable; cada claim recebe UUID v4 proprio; attempts incrementam somente na aquisicao; renewal/release exigem owner+token; reclaim substitui lease expirada; stale worker afeta zero rows; outbox/link legado bloqueiam; guardrails e provider ficam fora.

Validacao documental: suite completa com PostgreSQL descartavel em `1348 passed in 405.01s`, zero skips; os cinco testes PostgreSQL opt-in tambem passaram duas vezes imediatamente antes desta sprint. Alembic current/heads em `0015_delivery_preparation_schema_foundation (head)`; check somente com os quatro indices historicos. Nenhum codigo, model, migration, service, teste ou configuracao foi alterado. Commit: `Document claim and lease service design`. Producao continua nao autorizada.

Proxima sprint: `Domain 13E - Claim and lease service foundation`, com GPT-5.6 Sol e Reasoning Extra High.

## Domain 13E - ReminderJobClaimService foundation

Status: concluida; service implementado sem integracao operacional.

Arquivos principais:

- `app/services/reminder_job_claim_service.py`;
- `app/tests/test_reminder_job_claim_service.py`;
- `app/tests/test_reminder_job_claim_service_postgresql.py`.

APIs: `claim_job`, `claim_due_jobs`, `renew_claim`, `release_claim` e `validate_claim`.

Implementacao:

- resultados imutaveis e reasons estruturadas;
- claim individual atomico com `UPDATE ... WHERE ... RETURNING`;
- PostgreSQL com `transaction_timestamp()`, lock timeout local e batch `FOR UPDATE SKIP LOCKED`;
- SQLite com clock UTC injetavel, single-worker e batch `limit=1`;
- owner tecnico e UUID v4 individual por claim;
- attempts incrementadas somente em claim/reclaim confirmado;
- renewal/release/validate sem incremento;
- stale token afeta zero rows;
- outbox canonica/link legado bloqueiam e dual-FK divergente falha fechado;
- `flush` sem `commit` ou `rollback`;
- zero eligibility, guard, outbox, scheduler, worker, provider ou Meta.

Testes:

- SQLite: `65 passed`;
- PostgreSQL ClaimService: `5 passed` em duas execucoes, zero skips;
- PostgreSQL 13C.1: `5 passed`;
- normal: `1408 passed, 10 skipped`;
- com PostgreSQL: `1418 passed`, zero skips.

Alembic: `0015_delivery_preparation_schema_foundation (head)`, uma head, nenhuma migration nova.

Riscos: concorrencia multi-worker pesada, starvation, renewal/reclaim race, heartbeat, recovery, fencing monotonico, Transacao B, DeliveryGuard e scheduler continuam pendentes. Producao nao autorizada.

Commit planejado: `Add ReminderJob claim service foundation`.

Proxima sprint:

```text
Domain 13F - Claim and lease PostgreSQL concurrency safety
Modelo: GPT-5.6 Sol
Reasoning: Extra High
```

## Handoff Domain 13J - Delivery preparation transaction foundation

Estado: `DeliveryPreparationService` implementado em
`app/services/delivery_preparation_service.py`, sem integracao operacional,
provider ou envio. A API publica e `prepare_claimed_job(...)`; resolver de
contexto e snapshot builder permanecem dependencias injetadas.

Cobertura criada: 50 testes SQLite e 9 testes PostgreSQL. Resultados finais:
`1629 passed, 37 skipped` na suite normal; `1666 passed` e zero skips com
PostgreSQL obrigatorio. O novo arquivo PostgreSQL passou duas vezes com
`9 passed`. Alembic permaneceu em
`0015_delivery_preparation_schema_foundation (head)`; nenhum model ou migration
foi alterado. Commit planejado: `Add delivery preparation transaction
foundation`.

Limitacoes: sem resolver/builder operacional concreto, DestinationGuard,
ProviderCapabilityGuard, heartbeat, dispatcher ou send-time revalidation.
Producao continua nao autorizada.

Proxima sprint: `Domain 13K - Delivery preparation PostgreSQL concurrency
safety`.

## Domain 13F - Claim and lease PostgreSQL concurrency safety

Estado: concorrencia PostgreSQL validada, sem integracao operacional.

Arquivo criado:

- `app/tests/test_reminder_job_claim_concurrency_postgresql.py`

Cenarios validados:

- dois e dez workers disputando o mesmo job;
- limite final de attempts;
- batches disjuntos com oferta suficiente e insuficiente;
- `FOR UPDATE SKIP LOCKED` real com row lock mantido por outra transacao;
- ordering do conjunto visivel;
- workspace e environment simultaneos;
- reclaim concorrente e stale worker;
- renew versus reclaim;
- renew versus release;
- lock timeout, rollback e retry posterior;
- rollback de batch, renew e release;
- outbox canonica, dual-FK divergente e lease legado sob contencao;
- ausencia de commit interno e integracoes operacionais.

Resultados:

- novo arquivo: `13 passed` em cinco execucoes consecutivas, zero skips;
- tempos: `48.14s`, `44.96s`, `44.36s`, `44.06s`, `43.56s`;
- ClaimService SQLite: `65 passed`;
- regressao dirigida PostgreSQL: `122 passed`;
- suite normal: `1408 passed, 23 skipped`;
- suite obrigatoria PostgreSQL: `1431 passed`, zero skips;
- Alembic: `0015_delivery_preparation_schema_foundation (head)`.

Nenhum defeito de producao foi encontrado. Service, models e migrations nao
foram alterados. Container, senha e variaveis temporarias foram removidos.
Producao permanece nao autorizada.

Commit planejado: `Add ClaimService PostgreSQL concurrency safety`.

Proxima sprint:

```text
Domain 13G - Delivery preparation transaction design
Modelo: GPT-5.6 Sol
Reasoning: High
```

## Handoff Domain 13O - DeliveryPreparationSnapshotBuilder foundation

Estado:

- builder concreto em `app/services/delivery_preparation_snapshot_builder.py`;
- API de quatro inputs, pura, deterministica e sem Session;
- DTO canonico estendido de forma compativel com template snapshot e
  idempotency key;
- resolver passa a seed do job somente no contexto e com `repr=False`;
- helper SHA-256 compartilhado preserva o namespace `delivery:v1`;
- helper de persistencia mapeia template ID/version/fingerprint;
- nenhuma integracao default com DeliveryPreparationService;
- nenhuma migration/model; Alembic 0016;
- testes: 81 builder, 491 dirigidos, 539 regressao, normal 1796/73 e
  PostgreSQL 1869/0;
- commit: `Add delivery preparation snapshot builder`;
- producao nao autorizada.

Gaps: integracao concreta e safety, variables/rendering canonico, recipient
role, normalization version, provider template ID, DestinationGuard,
ProviderCapabilityGuard, send-time revalidation, heartbeat, fencing e
dispatcher.

Proxima sprint:

```text
Domain 13P - Context resolver and snapshot builder integration safety
Modelo: GPT-5.6 Sol
Reasoning: Extra High
```

## Domain 13G - Delivery preparation transaction design

Natureza: exclusivamente documental e arquitetural.

Documento canonico:

```text
docs/DELIVERY_PREPARATION_TRANSACTION_DESIGN.md
```

Estado consolidado:

- componente futuro: `DeliveryPreparationService`;
- API: `prepare_claimed_job`;
- claim permanece na Transacao A e preparation na Transacao B;
- Transacao B usa `READ COMMITTED`, row lock, owner/token e lease ativa;
- um `evaluated_at` do banco e compartilhado por eligibility, DeliveryGuard e
  snapshot;
- insert da outbox e finalizacao do job usam savepoint;
- sucesso finaliza `sent_to_outbox`;
- bloqueio explicito finaliza `skipped`;
- indeterminate nao cria outbox nem estado terminal escondido;
- conflito unique consistente pode retornar `AlreadyPrepared`;
- dual-FK divergente e snapshot inconsistente falham fechado;
- dispatcher futuro deve revalidar autorizacoes dinamicas.

Nenhum service, teste, model, migration ou fluxo executavel foi criado.
Alembic permanece em `0015_delivery_preparation_schema_foundation (head)`.
Baseline preservada: suite normal `1408 passed, 23 skipped` e suite PostgreSQL
obrigatoria anterior `1431 passed`.

Gaps principais: `DeliveryGuard` inexistente, status indeterminate ausente,
`prepared_at` ausente, template version/fingerprint nao persistidos
explicitamente na outbox, purpose canonico ausente no job e provider route sem
resolver autoritativo. Producao nao autorizada.

Proxima sprint:

```text
Domain 13H - DeliveryGuard foundation
Modelo: GPT-5.6 Sol
Reasoning: High
```

## Domain 13H - DeliveryGuard foundation

Estado:

```text
DeliveryGuard implementado
read-only
sem integracao operacional
producao bloqueada
```

Arquivos principais:

- `app/services/delivery_guard.py`;
- `app/tests/test_delivery_guard.py`.

API:

```python
DeliveryGuard(db, eligibility_max_age=...).evaluate(context)
```

DTOs imutaveis cobrem contexto, evidence da eligibility, checks e resultado.
Decisions: `passed`, `blocked`, `indeterminate`. Precedencia: blocked vence
indeterminate; indeterminate nunca vira passed.

Checks reais: eligibility/freshness, job tenant-scoped, estado, schedule,
attempts, outbox, lease, environment, channel, destination, route estrutural e
production gate.

Resultados atuais:

- direcionado DeliveryGuard: `61 passed`;
- regressao eligibility + todos os guards: `435 passed`;
- suite normal: `1469 passed, 23 skipped`;
- regressao PostgreSQL dirigida: `23 passed`;
- suite PostgreSQL obrigatoria: `1492 passed`, zero skips;
- Alembic permanece em `0015_delivery_preparation_schema_foundation (head)`;
- nenhuma migration ou model alterado.

O componente nao cria outbox, nao atualiza job, nao adquire claim, nao chama
provider e nao implementa preparation. DestinationGuard, capability,
PostgreSQL safety especifica e combinacoes adversariais ficam na Domain 13I.

O PostgreSQL 16 descartavel, a senha e as variaveis temporarias foram removidos
ao final da validacao.

Commit planejado: `Add DeliveryGuard foundation`.

Proxima sprint:

```text
Domain 13I - DeliveryGuard safety
Modelo: GPT-5.6 Sol
Reasoning: High
```

## Domain 13I - DeliveryGuard safety

Estado:

```text
DeliveryGuard adversarialmente validado
PostgreSQL 16 validado
sem preparation operacional
production bloqueada
```

Arquivos novos:

- `app/tests/test_delivery_guard_safety.py`;
- `app/tests/test_delivery_guard_postgresql.py`.

Resultados:

- safety SQLite: `110 passed` em tres execucoes consecutivas;
- regressao guard + eligibility + compliance guards: `548 passed`;
- suite normal: `1579 passed, 28 skipped`;
- guard PostgreSQL: `5 passed` em duas execucoes;
- regressao PostgreSQL dirigida: `28 passed`;
- suite PostgreSQL obrigatoria: `1607 passed`, zero skips;
- Alembic: `0015_delivery_preparation_schema_foundation (head)`;
- `alembic check`: somente os quatro indices historicos conhecidos.

Nenhum defeito de producao foi encontrado e
`app/services/delivery_guard.py` permaneceu inalterado. Nenhum model ou
migration foi alterado. Container, senha e variaveis temporarias foram
removidos. Commit planejado: `Add DeliveryGuard safety coverage`.

Proxima sprint:

```text
Domain 13J - Delivery preparation transaction foundation
Modelo: GPT-5.6 Sol
Reasoning: Extra High
```

## Handoff Domain 13K - Delivery preparation PostgreSQL concurrency safety

Estado: preparation concorrente validada no PostgreSQL 16, sem integracao
operacional, dispatcher ou envio. Foi criado
`app/tests/test_delivery_preparation_service_concurrency_postgresql.py` com 24
cenarios. O arquivo passou cinco vezes consecutivas; regressao PostgreSQL
relacionada passou com `61 passed`, regressao local com `394 passed`, suite
normal com `1629 passed, 61 skipped` e suite PostgreSQL obrigatoria com
`1690 passed`, zero skips.

Garantias comprovadas: row lock real, exatamente uma outbox, commit/rollback
externo, reclaim, stale token, lease expirada, unique commit/rollback,
savepoint, fail-closed inconsistente, attempts preservadas, tenant/environment
isolation e zero efeitos externos. Nenhum defeito de producao foi encontrado;
nenhum model ou migration mudou. Alembic permaneceu em
`0015_delivery_preparation_schema_foundation (head)`.

Commit planejado: `Add delivery preparation PostgreSQL concurrency safety`.
Producao continua nao autorizada.

Proxima sprint:

```text
Domain 13L - Delivery preparation context and snapshot design
Modelo: GPT-5.6 Sol
Reasoning: High
```

## Handoff Domain 13L - Delivery preparation context and snapshot design

Natureza: documental. Fontes canonicas, precedencia, query plan, minimizacao,
PII, APIs conceituais e snapshot foram fechados em
`docs/DELIVERY_PREPARATION_CONTEXT_AND_SNAPSHOT_DESIGN.md`.

Componentes futuros: `DeliveryPreparationContextResolver`, com Session
injetada, job ja row-locked e leitura tenant-scoped/read-only; e
`DeliveryPreparationSnapshotBuilder`, puro, sem Session, recebendo contexto,
eligibility, guard e o mesmo `evaluated_at`. Nenhum componente foi implementado.

Decisao de schema: bloqueador confirmado. O job nao vincula purpose, template
exata ou route; a outbox nao persiste template ID/version/fingerprint. Proxima
sprint exige migration aditiva:

```text
Domain 13M - Delivery preparation snapshot schema foundation
Modelo: GPT-5.6 Sol
Reasoning: Extra High
```

Alembic current/heads: `0015_delivery_preparation_schema_foundation (head)`.
Validacao normal: `1629 passed, 61 skipped`; baseline PostgreSQL: `1690
passed`, zero skips. `alembic check` reportou apenas o drift historico dos
quatro indices de primary key ja documentados, sem operacao nova desta sprint.
Commit planejado: `Document delivery preparation context and snapshot`.
Producao continua nao autorizada.

## Handoff Domain 13M - Delivery preparation snapshot schema foundation

Estado: schema bloqueador implementado; resolver, builder e integracao
operacional ainda inexistentes. Migration:
`0016_delivery_preparation_snapshot_schema_foundation`, down revision 0015.

Models alterados: `ReminderJob`, `OutboundMessage` e `MessageTemplate`. O job
recebeu purpose/template/route nullable; a outbox recebeu template
ID/version/fingerprint nullable; FKs compostas preservam tenant; route nao
armazena secrets. Nao houve backfill, default permissivo, selecao ou dual-write.

Testes novos: foundation, migration, safety e PostgreSQL. Resultados: novos
locais `45 passed`; regressao dirigida `472 passed`; PostgreSQL novo duas vezes
com `7 passed`; regressao PostgreSQL `68 passed`; suite normal `1674 passed,
68 skipped`; suite PostgreSQL obrigatoria `1742 passed`, zero skips. Alembic
current/heads em `0016_delivery_preparation_snapshot_schema_foundation (head)`;
check somente com os quatro indices historicos.

Commit planejado: `Add delivery preparation snapshot schema`. Producao
continua nao autorizada.

Proxima sprint:

```text
Domain 13N - DeliveryPreparationContextResolver foundation
Modelo: GPT-5.6 Sol
Reasoning: High
```

## Handoff Domain 13N - DeliveryPreparationContextResolver foundation

Estado: resolver concreto implementado em
`app/services/delivery_preparation_context_resolver.py`, tenant-scoped,
read-only, sem segundo SELECT do job, sem row locks adicionais e sem integracao
automatica. `DeliveryPreparationContext` foi estendido de forma compativel e
protege PII no `repr`.

O resolver executa cinco queries sob `no_autoflush`, usa destination do
recipient, Contact apenas como cross-check, purpose/template/route dos bindings
exatos e o mesmo `evaluated_at`. Reason codes sao enums fechados e exceptions
sao sanitizadas. Nenhum model ou migration foi alterado; Alembic continua em
`0016_delivery_preparation_snapshot_schema_foundation (head)`.

Validacao: local `41 passed`; regressao `627 passed`; suite normal `1715
passed, 73 skipped`; PostgreSQL novo `5 passed` duas vezes, regressao `73
passed`; suite PostgreSQL `1788 passed`, zero skips. Container descartavel sem
volume e cleanup concluido. Producao nao autorizada.

Commit desta sprint: `Add delivery preparation context resolver`.

Proxima sprint:

```text
Domain 13O - DeliveryPreparationSnapshotBuilder foundation
Modelo: GPT-5.6 Sol
Reasoning: High
```

## Handoff Domain 13P - Context resolver and snapshot builder integration safety

Estado:

- composition point explicito em `app/services/delivery_preparation_composition.py`;
- ContextResolver concreto, eligibility real, DeliveryGuard real e
  SnapshotBuilder concreto integrados na ordem canonica;
- mesma Session para todos os componentes stateful e builder sem Session;
- mesmo `evaluated_at` do banco em todos os contratos;
- outbox completa, idempotente e vinculada a template/route/destination exatas;
- `AlreadyPrepared` compara todos os bindings imutaveis e executa somente o
  resolver canonico;
- savepoint de conexao evita autoflush de estado externo pendente;
- nenhum model ou migration; Alembic 0016;
- testes locais integrados `29 passed`; PostgreSQL integrado `7 passed` duas
  vezes; suite normal `1825 passed, 80 skipped`; suite PostgreSQL obrigatoria
  `1905 passed`, zero skips;
- commit: `Integrate delivery preparation components`;
- nenhum provider, HTTP, dispatcher ou envio; producao nao autorizada.

Defeitos corrigidos: protocolos antigos nao representavam as APIs concretas e
`AlreadyPrepared` comparava apenas um subconjunto do snapshot. Tambem foi
removido o risco de flush incidental causado por savepoint/flush globais.

Gaps: template rendering, recipient role, normalization version, provider
template ID, DestinationGuard, ProviderCapabilityGuard, send-time
revalidation, heartbeat, fencing monotonico, dispatcher e producao.

Proxima sprint:

```text
Domain 13Q - Template rendering and provider components design
Natureza: exclusivamente documental
```

## Handoff Domain 13Q - Template rendering and provider components design

Natureza: exclusivamente documental.

Estado:

- preparation integrada ate a outbox;
- design canonico em
  `DELIVERY_TEMPLATE_RENDERING_AND_PROVIDER_COMPONENTS_DESIGN.md`;
- allowlist v1: recipient name minimizado, event date/time e workspace name;
- renderer proprio restrito, sem Jinja/Mustache/expressions;
- rendering futuro ocorre em preparation; dispatcher nao re-renderiza;
- snapshot futuro persiste identity + components resolvidos, sem variables
  separadas, rendered body ou raw payload;
- recipient role existe, mas deve ser copiada para a outbox;
- provider template ID existe na template, mas falta na outbox;
- normalization version, rendering version e rendered components fingerprint
  exigem schema;
- nenhum renderer/component builder/guard/provider foi implementado;
- suite normal `1825 passed, 80 skipped`; baseline PostgreSQL preservado em
  `1905 passed`, zero skips, sem rerun obrigatorio nesta sprint documental;
- Alembic permanece 0016 e producao nao autorizada.

Proxima sprint:

```text
Domain 13R - Template rendering and provider component schema foundation
```

## Handoff Domain 13R - Template rendering and provider component schema foundation

Estado concluido:

- Alembic avancou para
  `0017_template_rendering_provider_component_schema_foundation (head)`;
- sete colunas nullable e sem defaults foram adicionadas a MessageTemplate,
  NotificationRecipient e OutboundMessage;
- constraints fecham blank, versoes desconhecidas, role `all`, bundles parciais
  e fingerprint com tamanho diferente de 64;
- legado all-null permanece compativel e nenhum dado foi preenchido por backfill;
- nenhum service ou fluxo de produto passou a gravar os novos campos;
- nenhum provider, HTTP, dispatcher ou envio foi chamado;
- suite normal: `1895 passed, 90 skipped`;
- suite PostgreSQL obrigatoria: `1985 passed`, zero skips.

Defeito corrigido: quatro nomes de constraints excediam o limite portavel de
63 caracteres do PostgreSQL; os identificadores foram encurtados sem alterar
as regras. A allowlist da sprint foi alinhada ao teste legado exato de schema
de MessageTemplate que precisou reconhecer a nova coluna e constraints.

Proxima sprint:

```text
Domain 13S - DeliveryTemplateVariableResolver foundation
```

## Handoff Domain 13S - DeliveryTemplateVariableResolver foundation

- criado resolver read-only, deterministico e fail-closed;
- registry v1: `workspace_name`, `recipient_name`, `event_date`, `event_time`;
- schema estrito, limite de 32 variaveis e posicoes contiguas;
- queries minimas e tenant-scoped para Workspace, Contact e Event;
- schema vazio executa zero queries;
- valores temporais permanecem tipados; PII nao aparece em representacoes;
- nao houve model, migration, renderer, builder ou integracao funcional;
- Alembic esperado permanece em `0017_template_rendering_provider_component_schema_foundation`;
- suite normal: `1952 passed, 96 skipped`;
- suite PostgreSQL obrigatoria: `2048 passed`, zero skips;
- proxima sprint: Domain 13T - DeliveryTemplateRenderer foundation.

## Handoff Domain 13T - DeliveryTemplateRenderer foundation

- cadeia herdada: Domain 13S base `ba54aee`, bootstrap `a180576`, final `693d588`;
- VariableResolver e TemplateRenderer estao implementados, mas desacoplados;
- renderer puro, deterministico, imutavel e sem infraestrutura;
- parser proprio aceita apenas placeholders simples em single pass;
- registry v1 permanece fechado a string/date/time ja resolvidos;
- language exata `pt_BR`; rendering version `restricted-components-v1`;
- Unicode NFC, controles, linhas e limites provider-agnostic validados;
- PII, body e fingerprint ficam fora de `repr`, errors e logs;
- rendered components fingerprint permanece responsabilidade do futuro builder;
- nenhum ProviderTemplateComponentBuilder ou integracao automatica;
- nenhum provider, HTTP, outbox ou envio real;
- Alembic esperado permanece em `0017_template_rendering_provider_component_schema_foundation`;
- testes novos: `61 passed`; regressao direcionada: `339 passed`;
- suite normal completa: `2013 passed, 96 skipped`;
- suite PostgreSQL obrigatoria: `2109 passed`, zero skips;
- proxima sprint: Domain 13U - ProviderTemplateComponentBuilder foundation.

## Handoff Domain 13U - ProviderTemplateComponentBuilder foundation

- `ProviderTemplateComponentBuilder` puro, deterministico e provider-agnostic foi implementado;
- DTOs frozen cobrem identity, components, parameters e resultado;
- header textual e opcional, body e obrigatorio e buttons falham fechado;
- language funcional exata `pt_BR`; rendering version `restricted-components-v1`;
- texto renderizado e preservado, sem placeholders, formatacao ou normalizacao adicional;
- ordem header/body e positions contiguas sao validadas, nunca corrigidas silenciosamente;
- rendered fingerprint e SHA-256 UTF-8 de JSON canonico com identity e components;
- IDs internos, destination, account, route, credentials e retry ficam fora do hash;
- valores, template IDs e fingerprints ficam fora de `repr`, errors e logs;
- nenhuma Session, migration, model, snapshot, outbox, provider, HTTP ou integracao;
- Alembic esperado permanece em `0017_template_rendering_provider_component_schema_foundation`;
- testes novos: `78 passed`; regressao direcionada: `533 passed`;
- suite normal completa: `2091 passed, 96 skipped`;
- suite PostgreSQL obrigatoria: `2187 passed`, zero skips;
- proxima sprint: Domain 13V - Rendering and provider component integration safety.

## Checkpoint Domain 13V

- pipeline explícito: variable resolver → renderer → provider component builder;
- integração após eligibility/guard e antes de snapshot/outbox;
- outbox persiste role, normalization version, provider template ID, rendering
  version, components ordenados e rendered fingerprint;
- `AlreadyPrepared` valida bindings/components/fingerprint sem re-rendering;
- nenhum model/migration/provider/HTTP/dispatcher/envio foi criado;
- Alembic permanece em `0017_template_rendering_provider_component_schema_foundation`;
- suíte normal: `2110 passed, 100 skipped`;
- PostgreSQL direcionado: arquivo novo `4 passed` em duas execuções; conjunto
  PostgreSQL específico: `100 passed`;
- suíte PostgreSQL completa: `2210 passed`, zero skips;
- produção não autorizada;
- próxima sprint recomendada: Domain 13W, exclusivamente documental.

## Handoff Inbound A4 - Inbound processing claim schema foundation

- base aprovada: A3 em `72a21fb32d7c86f0cd0ade8f83fd0a4211658911`;
- automação A4 versionada em commit separado `424a1a6b6b8be9456ea74664aeb80aec29fc837d`;
- migration reversível `0020_inbound_processing_claim_schema_foundation`;
- `InboundEvent` é a única unidade canônica do claim inbound;
- owner, token, lease, fence, last attempt, max attempts e processing version são
  nullable e sem default/backfill;
- linhas `0019` all-null permanecem compatíveis; bundles novos parciais falham
  fechado;
- índices de seleção/reclaim são workspace/environment-scoped;
- `InboundMessage` e os persistence services A2 não ganharam claim;
- nenhum service, worker, endpoint, provider, HTTP, IA ou efeito externo;
- suíte normal `2599 passed, 153 skipped`;
- suíte PostgreSQL `2752 passed`, zero skips;
- Alembic `0020_inbound_processing_claim_schema_foundation (head)`;
- commit funcional planejado: `Add inbound processing claim schema foundation`;
- próxima sprint recomendada: `Inbound A5 - InboundProcessingClaimService foundation`;
- Domain 14L preservada e não iniciada; produção não autorizada.
