# SPRINT_LOG

## 2026-10-12 — Inbound A3 — inbound processing claim design

- definido `InboundEvent` como unidade canônica do claim;
- separado claim inbound dos claims outbound de preparation e dispatch;
- fechados owner, token, lease, database time e fence monotônico;
- APIs conceituais cobrem acquire, batch, renew, validate, release e finalização;
- definidos retries, max attempts, backoff, crash recovery e dead-letter;
- eventos duplicados/fora de ordem não criam promessa de exactly-once;
- efeitos futuros exigem chave idempotente persistente e reconciliação;
- PostgreSQL é autoridade concorrente; SQLite permanece single-worker;
- schema gap bloqueador: sim, por ausência de ownership/fencing em `0019`;
- próxima sprint: `Inbound A4 — inbound processing claim schema foundation`;
- nenhum código, migration, teste, endpoint, provider, HTTP ou produção;
- Domain 14L permanece independente e não iniciada.

## 2026-10-11 — Inbound A2 — inbound persistence services foundation

- criados services separados para persistência de `InboundEvent` e
  `InboundMessage`;
- DTOs imutáveis escondem IDs externos, sender, referências e fingerprints;
- idempotência retorna o registro canônico sem alterar a primeira recepção;
- conflitos de identidade e escopo usam reason codes sanitizados e fail-closed;
- unique constraints e `ON CONFLICT DO NOTHING` fecham corridas PostgreSQL;
- savepoint local preserva a transação e caller controla commit/rollback;
- rollback integral e ausência de registros parciais foram comprovados;
- testes direcionados: `16 passed` SQLite e `5 passed` PostgreSQL;
- suíte normal: `2575 passed, 144 skipped`;
- suíte PostgreSQL: `2719 passed, 0 skipped`;
- nenhuma migration, endpoint, provider, HTTP, Inbox, notificação, IA ou envio;
- Alembic permanece em `0019`;
- próxima inbound: `Inbound A3 — Inbound processing claim design`;
- Domain 14L permanece como trilha outbound independente.

## 2026-10-11 — Inbound A1 — inbound event and message schema foundation

- criados os models `InboundEvent` e `InboundMessage`;
- criada migration reversível `0019_inbound_event_message_schema_foundation`;
- deduplicação usa identidade externa confiável por workspace/environment;
- FK composta protege workspace, provider account e evento de origem;
- estados de processamento são explícitos e fail-closed;
- recebimento não implica leitura nem atendimento;
- legado preservado sem backfill e `MessageLog` permanece independente;
- testes direcionados: `25 passed` SQLite e `6 passed` PostgreSQL;
- suíte normal: `2559 passed, 139 skipped`;
- suíte PostgreSQL: `2698 passed, 0 skipped`;
- nenhum endpoint, service, Conversation, Inbox, IA, provider ou produção;
- próxima inbound: `Inbound A2 — Inbound persistence services foundation`;
- Domain 14L permanece como trilha outbound independente.

## 2026-10-11 — Domain 14K.1 — inbound messaging and configurable AI flows design

- documentada a expansão para messaging inbound, Inbox, notifications e SLA;
- definidos estados ortogonais de conversation, assignment, processing e SLA;
- definidos departamentos, serviços e quatro modos de autonomia da IA;
- policy ausente/inválida/expirada permanece humana e fail-closed;
- AI Orchestrator foi separado do Workflow Engine determinístico;
- roteamento incerto vai para triagem humana e handoff usa generation fence;
- financeiro/fiscal permanecem contratos futuros baseados em fonte autoritativa,
  approval, idempotência e reconciliation;
- respostas futuras continuam no pipeline outbound seguro;
- criado roadmap A–I e mantida trilha outbound independente;
- Domain 14L segue em espera, não cancelada; retomada recomendada separadamente;
- primeira implementação inbound recomendada: Inbound A1;
- nenhuma migration, model, service, test, API, provider, HTTP ou produção;
- suíte normal: `2534 passed, 133 skipped`; PostgreSQL:
  `2667 passed, 0 skipped`;
- Alembic permanece em `0018`.

## 2026-08-22 — Domain 14K — provider invocation boundary foundation

- implementada reserva fenced `not_started -> in_flight`;
- mesma attempt, provider request, owner, token e lease exigidos no CAS;
- decisão send-time deve permanecer `passed`, completa e fresca;
- caller controla commit/rollback e rollback desfaz a reserva;
- `provider_invoked_at` documentado como timestamp local pré-rede;
- concorrência PostgreSQL direcionada possui um vencedor;
- nenhuma migration, model, provider adapter, HTTP, envio ou produção;
- testes direcionados: `25 passed` no contrato unitário e `3 passed` no
  PostgreSQL;
- suíte normal: `2534 passed, 133 skipped`; PostgreSQL:
  `2667 passed, 0 skipped`;
- Alembic permanece em `0018`.

Próxima etapa: Domain 14L — provider invocation boundary PostgreSQL concurrency
and safety.

## 2026-08-22 — Domain 14J — dispatch claim PostgreSQL concurrency and safety

- implementado reclaim transacional de claim `active/not_started` expirada;
- reason persistida: `lease_expired_reclaimed`;
- database time e CAS determinam expiração e troca de ownership;
- múltiplos workers mantêm owner único e batches sem interseção;
- stale token, renew/release concorrentes, rollback e `SKIP LOCKED` comprovados;
- states `lost/in_flight/unknown` continuam fail-closed;
- nenhuma transição para `in_flight`, migration, provider, HTTP ou envio;
- testes direcionados: `24 passed` localmente e `8 passed` no PostgreSQL;
- suíte normal: `2509 passed, 130 skipped`; PostgreSQL:
  `2639 passed, 0 skipped`;
- Alembic permanece em `0018`.

Próxima etapa: Domain 14K — provider invocation boundary foundation.

## 2026-08-22 — Domain 14I — OperationalDispatchClaimService foundation

- implementado lifecycle fenced acquire/validate/renew/release;
- aquisição tenant/environment-scoped com PostgreSQL `SKIP LOCKED`;
- IDs operacionais UUID v4 e token fora de `repr`;
- renew/release condicionais por attempt, owner, token, lease e outcome;
- rollback do caller comprovado para aquisição, renewal e release;
- active/lost/in-flight/unknown bloqueiam nova attempt;
- `not_started -> in_flight` não foi implementado;
- nenhuma migration, model, provider, HTTP, dispatcher ou produção;
- testes direcionados locais: `23 passed`;
- suíte normal: `2508 passed, 125 skipped`;
- PostgreSQL: `2633 passed, 0 skipped`;
- Alembic permanece em `0018`.

Próxima etapa: Domain 14J — concorrência PostgreSQL e safety do claim service.

## 2026-08-22 — Domain 14H — Operational dispatch boundary design

- documentado lifecycle completo do claim operacional;
- fechado CAS `not_started -> in_flight` e commit obrigatório antes da rede;
- separados dispatcher, claim service, invocation boundary, adapter e outcome
  recorder;
- definidos accepted, rejected, unknown e crash `in_flight`;
- timeout/conexão interrompida nunca vira rejeição segura para retry;
- crash matrix, múltiplos workers, lease expirada, callback tardio e
  reconciliation futura foram fechados;
- schema 0018 não possui gap bloqueador para os services da próxima sequência;
- nenhuma migration, código, teste, provider, HTTP ou produção;
- baseline: `2485 passed, 122 skipped`; PostgreSQL `2607 passed, 0 skipped`;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- `docs/PROJECT_MAP.md` preservado sem reescrita de encoding fora do escopo.

Próxima etapa: Domain 14I — `OperationalDispatchClaimService foundation`.

## 2026-08-22 — Domain 14G — Send-time revalidation integration safety

- integrado o loader composto aos componentes reais de revalidation fenced;
- adicionado gate final read-only da mesma attempt antes da futura continuação;
- ownership, token, lease, decisão, outbox e provider outcome são relidos;
- `blocked > indeterminate > passed` permanece canônico;
- stale token, expiração e estados `in_flight/unknown` falham fechado;
- rollback integral, TOCTOU e row locking PostgreSQL foram provados;
- testes novos: `11 passed` localmente e `4 passed` no PostgreSQL;
- suíte normal: `2485 passed, 122 skipped`; PostgreSQL:
  `2607 passed, 0 skipped`;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`;
- nenhuma migration, provider, HTTP, dispatcher, callback ou produção.

Próxima etapa recomendada: Domain 14H — operational dispatch claim and provider
invocation boundary design.

## 2026-08-21 — Domain 14F — SendTimeRevalidationService foundation

- implementado avaliador puro para compliance, destination e provider capability;
- implementado recorder transacional ligado à `OutboundDispatchAttempt` exata;
- precedência, reason ordering e menor `valid_until` fechados;
- row lock PostgreSQL e compare-and-set final protegem contra stale worker;
- ownership, token, attempt, lease, outbox, decisão anterior e provider outcome
  falham fechado;
- caller controla commit/rollback e provider outcome não é alterado;
- DTOs e auditoria não expõem PII, token ou provider references;
- testes locais novos: `19 passed`; PostgreSQL novo: `4 passed`;
- suíte normal: `2474 passed, 118 skipped`; PostgreSQL:
  `2592 passed, 0 skipped`;
- nenhuma migration, model, provider, HTTP, dispatcher, callback ou produção;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`.

Próxima etapa: Domain 14G — Send-time revalidation integration safety.

## 2026-08-21 — Domain 14E — Send-time evidence loaders foundation

- implementados loaders read-only para compliance, destination e provider
  capability atuais;
- source ports injetadas recebem scope tenant/environment/attempt e
  `evaluated_at` explícito;
- `Session.no_autoflush` e comparação da unit of work impedem side effects;
- DTOs/resultados são frozen e ocultam PII, dispatch token e provider bindings;
- freshness curta e independente é validada por domínio;
- bundle composto aplica `blocked > indeterminate > passed` e usa o menor
  `valid_until`;
- nenhum claim foi alterado e nenhuma decisão foi persistida na attempt;
- nenhuma migration, model, revalidation service, dispatcher, provider, HTTP,
  callback, envio ou produção;
- testes locais novos: `31 passed`; PostgreSQL novo: `5 passed`;
- suíte normal: `2455 passed, 114 skipped`; PostgreSQL:
  `2569 passed, 0 skipped`;
- Alembic permanece em `0018_send_time_dispatch_claim_decision_schema_foundation`.

Próxima etapa: Domain 14F — `SendTimeRevalidationService foundation`.

## 2026-08-20 — Domain 14C — Send-time revalidation design

- criado o contrato canônico de revalidação imediatamente anterior ao envio;
- definido que outbox congelada não autoriza dispatch;
- fechadas API, DTOs, evidence bundle, reason codes e precedence;
- compliance, destination e provider capability são relidos no send-time;
- freshness, cache, invalidation, retry e TOCTOU documentados;
- nenhuma transação de banco atravessa provider HTTP;
- gap bloqueador identificado em dispatch claim/lease/attempt e unknown outcome;
- nenhuma migration, código, teste, provider, HTTP ou produção.

Próxima etapa: Domain 14D — Send-time dispatch claim and decision schema
foundation.

## 2026-08-19 — Domain 14B — Preparation evidence loaders foundation

- implementados os dois loaders de evidence usados na preparação;
- adicionado resolver composto para o bundle já consumido pelo pipeline;
- sources autoritativas permanecem ports injetadas e read-only;
- `no_autoflush`, unit-of-work safety, tenant/environment e freshness cobertos;
- evidence bloqueada/unknown é preservada para os guards quando completa;
- ausência, conflito, source inválida ou exception não produz autorização;
- testes direcionados: `35 passed` local e `4 passed` PostgreSQL;
- nenhum provider, HTTP, credential, dispatcher, model ou migration;
- produção não autorizada.

Próxima etapa: Domain 14C — Send-time revalidation design.

## 2026-08-19 — Domain 14A — Guard evidence loaders design

- criado `docs/GUARD_EVIDENCE_LOADERS_DESIGN.md`;
- definidos `DestinationPolicyEvidenceLoader`,
  `ProviderCapabilityEvidenceLoader` e `SendTimeComplianceEvidenceLoader`;
- fontes classificadas entre banco, configuração e estado operacional;
- cache, TTL, freshness, invalidação e indisponibilidade fechados;
- preparation-time ficou sem rede e sem provider client disfarçado;
- estado volátil exige nova evidência no send-time;
- tenant/environment, PII, masking e ausência de credentials fechados;
- schema gap bloqueador: não;
- nenhuma implementação, migration, model, teste, provider, HTTP ou produção.

Próxima etapa: Domain 14B — Preparation evidence loaders foundation.

## 2026-08-19 — Domain 13Z — Guard integration safety

- integrada a ordem Eligibility -> DeliveryGuard -> DestinationGuard ->
  ProviderCapabilityGuard -> rendering -> snapshot -> outbox;
- criado contrato frozen de evidence bundle e resolver injetado;
- resultados blocked/indeterminate impedem rendering e PII expansion;
- scope e timestamp dos dois guards são validados fail-closed;
- recipient state/freshness entra no contexto sem schema change;
- nenhuma migration, provider, HTTP, dispatcher ou autorização de produção;
- testes: `2359 passed, 100 skipped`; PostgreSQL: `2459 passed, 0 skipped`;
- próxima etapa: Domain 14A — Guard evidence loaders design.

## 2026-08-19 — Domain 13Y — ProviderCapabilityGuard foundation

- implementado guard puro, read-only, determinístico e tenant-scoped por evidence;
- adicionados DTOs frozen, catálogo Meta/WhatsApp template v1 e reason codes;
- capability/account/route/template, kill switch, feature e rate são tri-state;
- freshness é distinta por grupo operacional e por phase;
- send exige bindings completos e coincidentes, sem fallback ou reparo;
- referências opacas foram excluídas de `repr`, result e errors;
- testes novos: `127 passed`; regressão adjacente: `556 passed`;
- suíte normal: `2328 passed, 100 skipped`;
- suíte PostgreSQL completa: `2428 passed, 0 skipped`;
- nenhuma Session, query, clock, provider, HTTP, integração, model ou migration;
- produção não autorizada.

Próxima etapa: Domain 13Z — Guard integration safety.

## 2026-08-19 — Domain 13X — DestinationGuard foundation

- implementado guard puro, read-only, determinístico e tenant-scoped por evidência;
- adicionados DTOs frozen, decisions, checks, policy states e reason codes;
- implementados E.164 v1, environment/region/test-number policy e freshness por phase;
- send-time exige recipient/snapshot/outbox completos e coincidentes;
- PII protegida de `repr`, results, exceptions e reason codes;
- testes novos: `91 passed`; regressão adjacente: `358 passed`;
- suíte normal: `2201 passed, 100 skipped`;
- suíte PostgreSQL completa: `2301 passed, 0 skipped`;
- nenhuma Session, query, clock, provider, HTTP, integração, model ou migration;
- produção não autorizada.

Próxima etapa: Domain 13Y — ProviderCapabilityGuard foundation.

## 2026-08-18 — Domain 13W — Destination and provider capability guards design

- criado documento canônico dos dois guards;
- fechadas fontes de destination, normalização E.164 v1, environment e test numbers;
- fechados provider/account/route/template/components, readiness e kill switch;
- definidos DTOs, APIs, reason codes, precedência e freshness por fase;
- preparation-time não autoriza send-time;
- schema gap bloqueador: não;
- nenhum código, model, migration, teste, provider, HTTP ou dispatcher criado;
- produção não autorizada.

Próxima sequência: Domain 13X, Domain 13Y e Domain 13Z.

## Base MVP

- API FastAPI criada com `GET /health`, `GET /webhook` e `POST /webhook`.
- Modelos iniciais de usuario, lembrete e logs foram criados.
- WhatsApp funciona em modo mock para desenvolvimento local.

## Idempotencia e banco

- Webhook inbound passou a ignorar duplicatas por `whatsapp_message_id`.
- Alembic virou fonte oficial do schema.
- Banco local legado foi documentado e alinhado.
- `.gitignore` passou a proteger `.env`, `.venv`, bancos, caches e logs.

## Parser e conversa

- Parser PT-BR foi ampliado para frases comuns.
- `PendingReminder` passou a existir para confirmacao antes de salvar.
- Fluxo multi-turno permite completar data/hora.
- Respostas ambiguas em confirmacao nao salvam nem cancelam.

## Listagem e cancelamento

- Usuario pode listar lembretes futuros.
- Cancelamento por numero da ultima lista foi adicionado.
- Cancelamento natural conservador foi adicionado.
- Desambiguacao de cancelamento mostra candidatos numerados.

## Voice roadmap

- Ligacoes foram documentadas como diferencial futuro.
- Nenhuma voz real foi implementada.

## WhatsApp Real 0 a 6C

- Setup seguro para Cloud API foi documentado.
- Validacao de assinatura do webhook foi preparada.
- Envio real passou a exigir trava explicita.
- Janela de atendimento e templates foram documentados/tratados.
- Status callbacks foram registrados.
- Outbox persistente foi criada.
- Retry/backoff foi implementado.
- Recovery de `sending` preso foi adicionado.
- Callback/status foi correlacionado com outbox.
- Render staging foi documentado com runtime Python nativo.

## Git/GitHub

- Repositorio Git local foi corrigido.
- Commit inicial seguro foi criado.
- Repositorio privado GitHub foi conectado.
- Branch `main` rastreia `origin/main`.

## Domain 0

- Nova visao definida: "alguem cria um evento para alguem ser avisado".
- Nicho inicial definido: clinicas, consultorios e pequenos negocios de atendimento agendado.
- Diagnostico atual documentado.
- Plano de evolucao para Event Engine documentado.
- Mapa de compatibilidade legado documentado.

## Handoff 0

- Documentacao mestre para continuidade entre contas Codex foi criada.
- Playbook operacional Codex foi criado.
- Log de sprints foi criado.

## Proximo bloco recomendado

- `Domain 1A - Workspace e Contact foundation`;
- `Domain 1B - Backfill de workspace personal e contact self`;
- `Domain 1C - WorkspaceService e ContactService`;
- `Domain 1D - Testes de compatibilidade do fluxo pessoal`;
- depois, `Render 7A - Criar staging real no Render sem trafego real`.

## Strategy 1 - AI Automation Differentiator

- Diferencial de automacao guiada por IA foi documentado.
- Arquitetura conceitual de AI Automation Layer acima do Event Engine foi documentada.
- Regra definida: IA interpreta e planeja; motor de automacao executa e registra.
- Riscos de IA, CRM, consentimento, dados sensiveis e escopo amplo foram registrados.

## Domain 1A - Workspace e Contact foundation

- Modelos `Workspace`, `WorkspaceMember` e `Contact` foram criados.
- Migration `0006_workspace_contact_foundation` adicionou as tabelas base.
- O fluxo atual de lembretes pessoais nao foi migrado nem alterado.
- Proxima etapa recomendada: `Domain 1B - Backfill`.

## Domain 1B - Backfill pessoal

- Backfill idempotente para usuarios existentes foi criado.
- Cada usuario passa a ter caminho para `Workspace` pessoal, `WorkspaceMember owner` e `Contact self`.
- Nenhuma migration nova foi criada; foram usadas as tabelas de `0006_workspace_contact_foundation`.
- `Reminder`, webhook, parser, scheduler e outbox continuam preservados.
- Proxima etapa recomendada: `Domain 1C - Services de Workspace e Contact`.

## Domain 1C - Services de Workspace e Contact

- `WorkspaceService` e `ContactService` foram criados.
- Operacoes de workspace pessoal, membership e contact self foram centralizadas.
- `DomainBackfillService` passou a reutilizar os novos services sem mudar comportamento.
- Nenhuma migration nova foi criada.
- Proxima etapa recomendada: `Domain 1D - Testes de compatibilidade e protecao do fluxo legado`.

## Domain 1D - Protecao do fluxo legado

- Testes de compatibilidade do fluxo legado foram adicionados.
- `Reminder` segue independente de `Workspace`, `Contact` e futuro `Event`.
- Webhook, confirmacao de pending e scheduler foram protegidos contra acoplamento indevido ao novo dominio.
- Nenhuma migration nova foi criada.
- Proxima etapa recomendada: `Domain 2A - Compatibility Layer entre Reminder e futuro Event`.

## Domain 2A - Compatibility Layer entre Reminder e futuro Event

- Camada read-only de compatibilidade entre `Reminder` legado e futuro conceito de `Event` foi criada.
- `LegacyEventView`, `LegacyEventType` e `ReminderEventCompatibilityService` representam o lembrete como `legacy_personal_reminder`.
- A identidade original fica preservada por `source_type="reminder"` e `source_id`.
- Conversao nao cria `Workspace`, `Contact`, outbox, mensagem WhatsApp nem qualquer registro novo.
- Nenhuma migration nova foi criada.
- Proxima etapa recomendada: `Domain 2B - Event model design document ou Event foundation planning`.

## Domain 2B - Event model design document

- Documento `docs/EVENT_MODEL_DESIGN.md` foi criado.
- O futuro `Event` foi desenhado como entidade central para compromissos, lembretes, consultas, tarefas e obrigacoes.
- Foram definidos tipos, status, campos minimos, relacoes futuras, riscos e decisoes recomendadas.
- `Reminder` continua sendo o fluxo real atual e `ReminderEventCompatibilityService` permanece como ponte.
- Nenhum codigo funcional ou migration foi criado.
- Proxima etapa recomendada: `Domain 2C - Event model foundation`.

## Domain 2C - Event model foundation

- Model SQLAlchemy `Event` foi criado.
- Migration `0007_event_model_foundation` criou a tabela `events`.
- `Event` nasce em paralelo ao fluxo legado, com `workspace_id` obrigatorio e `primary_contact_id` opcional.
- Testes cobrem criacao, workspace obrigatorio, contact opcional/associado, tipos/status, source fields e independencia de `Reminder`.
- Nao houve migracao de dados nem alteracao em webhook, parser, scheduler, outbox ou WhatsApp real.
- Proxima etapa recomendada: `Domain 2D - EventService foundation`.

## Domain 2D - EventService foundation

- `EventService` foi criado como camada interna minima para operar `Event`.
- O service cria, busca, lista por workspace, lista eventos futuros e atualiza status.
- Busca operacional por workspace foi protegida por `get_event_for_workspace()`.
- `primary_contact_id` informado precisa pertencer ao mesmo workspace.
- Nenhuma migration nova foi criada.
- `Reminder`, webhook, parser, scheduler, outbox e WhatsApp real continuam preservados.
- Proxima etapa recomendada: `Domain 2E - Event compatibility and safety tests`.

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

Objetivo: reforcar a seguranca da fundacao de `NotificationRecipient` antes de qualquer desenho de `ReminderRule`.

Entregue:

- `app/tests/test_notification_recipient_safety.py`;
- cobertura de ausencia de outbox/reminder em criacao e atualizacao de recipients;
- cobertura de scheduler ignorando recipients ativos com destino;
- cobertura de webhook/parser preservando o fluxo legado de `PendingReminder` e `Reminder`;
- cobertura de confirmacao negativa sem criacao de recipient;
- cobertura de update de `Event` sem mutar recipient;
- cobertura de isolamento cross-workspace para leitura e update.

Nao houve migration nova. Nao houve alteracao funcional em webhook, parser, scheduler, outbox, WhatsApp real ou fluxo de produto.

Estado esperado apos a sprint:

- Alembic: `0008_notification_recipient_foundation (head)`;
- pytest: `278 passed`.

Proxima etapa recomendada: `Domain 4A - ReminderRule design document`.
## Domain 4A - ReminderRule design document

Status: concluido.

Objetivo: desenhar a futura entidade `ReminderRule` sem implementar comportamento funcional.

Entregue:

- `docs/REMINDER_RULE_DESIGN.md`;
- definicao de que rule nao envia, nao cria outbox e nao chama Meta/WhatsApp;
- definicao de relacao futura com `Event`, `NotificationRecipient`, `ReminderJob` e outbox;
- campos minimos futuros, tipos, canais, status, offsets e condicoes;
- riscos de consentimento, opt-out, LGPD, timezone, duplicidade e workspace;
- proxima sprint segura: `Domain 4B - ReminderRule model foundation`.

Nao houve migration nova. Nao houve alteracao funcional em webhook, parser, scheduler, outbox, WhatsApp real ou fluxo de produto.

Estado esperado apos a sprint:

- Alembic: `0008_notification_recipient_foundation (head)`;
- pytest: `278 passed`.

Proxima etapa recomendada: `Domain 4B - ReminderRule model foundation`.
## Domain 4B - ReminderRule model foundation

Status: concluido.

Objetivo: criar model/tabela minimos de `ReminderRule` sem conectar a execucao, scheduler, outbox ou WhatsApp real.

Entregue:

- `app/models/reminder_rule.py`;
- `alembic/versions/0009_reminder_rule_foundation.py`;
- `app/tests/test_reminder_rule_model_foundation.py`;
- FKs para `Workspace`, `Event` e `NotificationRecipient` opcional;
- checks para `type`, `status` e `channel`;
- testes garantindo que rule nao cria `Reminder`, `PendingReminder`, `OutboundMessage` ou envio;
- testes garantindo que scheduler e webhook/parser continuam ignorando `ReminderRule`.

Nao houve alteracao funcional em webhook, parser, scheduler, outbox, WhatsApp real ou fluxo de produto. Nao houve criacao de `ReminderJob`.

Estado esperado apos a sprint:

- Alembic: `0009_reminder_rule_foundation (head)`;
- pytest: `321 passed`.

Proxima etapa recomendada: `Domain 4C - ReminderRuleService foundation`.
## Domain 4C - ReminderRuleService foundation

Status: concluido.

Objetivo: criar service minimo para criar, buscar, listar e atualizar `ReminderRule` com isolamento por workspace.

Entregue:

- `app/services/reminder_rule_service.py`;
- `app/tests/test_reminder_rule_service.py`;
- validacao de event dentro do workspace;
- validacao de recipient dentro do mesmo workspace e event quando informado;
- listagens por workspace, evento e rules ativas;
- updates simples de status e campos seguros;
- testes de independencia do fluxo legado, scheduler, outbox, webhook/parser e WhatsApp real.

Nao houve migration nova. Nao houve alteracao funcional em webhook, parser, scheduler, outbox, WhatsApp real ou fluxo de produto. Nao houve criacao de `ReminderJob`.

Estado esperado apos a sprint:

- Alembic: `0009_reminder_rule_foundation (head)`;
- pytest: `346 passed`.

Proxima etapa recomendada: `Domain 4D - ReminderRule compatibility and safety tests`.
## Domain 4D - ReminderRule compatibility and safety tests

Status: concluido.

Objetivo: adicionar safety tests dedicados para garantir que `ReminderRule` continua sem execucao operacional.

Entregue:

- `app/tests/test_reminder_rule_safety.py`;
- cobertura de create/update de rules sem criar artifacts de runtime;
- cobertura de scheduler processando apenas `Reminder` legado e ignorando rules;
- cobertura de webhook positivo e negativo sem criar/mutar rules indevidamente;
- cobertura de isolamento por workspace;
- cobertura de services de `Event` e `NotificationRecipient` sem executar rules;
- cobertura de campos futuros como `channel`, `template_key`, `requires_response` e `max_attempts` como metadados.

Nao houve migration nova. Nao houve alteracao funcional em webhook, parser, scheduler, outbox, WhatsApp real ou fluxo de produto. Nao houve criacao de `ReminderJob`.

Estado esperado apos a sprint:

- Alembic: `0009_reminder_rule_foundation (head)`;
- pytest: `353 passed`.

Proxima etapa recomendada: `Domain 5A - ReminderJob design document`.
## Domain 5A - ReminderJob design document

Status: concluido.

Objetivo: criar o design tecnico do futuro `ReminderJob`, sem implementacao funcional.

Entregue:

- `docs/REMINDER_JOB_DESIGN.md`;
- definicao de job como execucao concreta de `ReminderRule`;
- relacao futura com `Event`, `NotificationRecipient`, `ReminderRule`, `OutboundMessage`, scheduler e provider;
- proposta de campos, status, idempotencia, lock, concorrencia, retry/backoff, cancelamento e expiracao;
- guardrails de consentimento, opt-out, templates aprovados, Meta/WhatsApp, LGPD e flags de producao;
- decisao de manter `Reminder` legado e WhatsApp real preservados.

Nao houve migration nova. Nao houve alteracao funcional em webhook, parser, scheduler, outbox, WhatsApp real ou fluxo de produto. Nao houve criacao de `ReminderJob`.

Estado esperado apos a sprint:

- Alembic: `0009_reminder_rule_foundation (head)`;
- pytest: `353 passed`.

Proxima etapa recomendada: `Domain 5B - ReminderJob model foundation`.
## Domain 5B - ReminderJob model foundation

Status: concluido.

Objetivo: criar model/tabela minimos de `ReminderJob` sem conectar execucao, scheduler, outbox ou WhatsApp real.

Entregue:

- `app/models/reminder_job.py`;
- `alembic/versions/0010_reminder_job_foundation.py`;
- `app/tests/test_reminder_job_model_foundation.py`;
- FKs para `Workspace`, `Event`, `NotificationRecipient`, `ReminderRule` e `OutboundMessage` opcional;
- `idempotency_key` unica;
- checks para status e channel;
- campos de lock e retry/backoff apenas como foundation;
- testes garantindo que job nao cria `Reminder`, `PendingReminder`, `OutboundMessage`, envio real ou dependencia de webhook/parser.

Nao houve alteracao funcional em webhook, parser, scheduler, outbox, WhatsApp real ou fluxo de produto. Nao houve migracao de dados de `Reminder` legado.

Estado esperado apos a sprint:

- Alembic: `0010_reminder_job_foundation (head)`;
- pytest: `390 passed`.

Proxima etapa recomendada: `Domain 5C - ReminderJobService foundation`.
## Domain 5C - ReminderJobService foundation

Status: concluido.

Objetivo: criar service minimo para criar, buscar, listar e atualizar `ReminderJob` com isolamento por workspace.

Entregue:

- `app/services/reminder_job_service.py`;
- `app/tests/test_reminder_job_service.py`;
- validacao de event dentro do workspace;
- validacao de recipient dentro do mesmo workspace e event;
- validacao de rule dentro do mesmo workspace e event;
- validacao de rule vinculada a recipient especifico;
- geracao deterministica de `idempotency_key`;
- listagens por workspace, event, pending e due;
- updates simples de status, lock metadata e retry metadata;
- testes de independencia do fluxo legado, scheduler, outbox, webhook/parser e WhatsApp real.

Nao houve migration nova. Nao houve alteracao funcional em webhook, parser, scheduler, outbox, WhatsApp real ou fluxo de produto. Nao houve criacao de `OutboundMessage`.

Estado esperado apos a sprint:

- Alembic: `0010_reminder_job_foundation (head)`;
- pytest: `416 passed`.

Proxima etapa recomendada: `Domain 5D - ReminderJob compatibility and safety tests`.
## Domain 5D - ReminderJob compatibility and safety tests

Status: concluido.

Objetivo: reforcar protecoes de compatibilidade para `ReminderJob` antes de qualquer scheduler/job orchestration.

Arquivos envolvidos:

- `app/tests/test_reminder_job_safety.py`;
- docs de handoff, mapa, backlog, riscos e designs de dominio.

Entregue:

- safety tests para jobs nao criarem outbox;
- safety tests para scheduler legado ignorar due jobs;
- safety tests para `channel="whatsapp"` nao chamar Meta/WhatsApp;
- safety tests para `template_key` e flags de consentimento/template serem apenas metadados;
- safety tests para lock metadata nao ser lock concorrente real;
- safety tests para retry/backoff metadata nao executar retry;
- safety tests para isolamento por workspace;
- safety tests para `Event`, `NotificationRecipient`, `ReminderRule`, `PendingReminder`, webhook e `Reminder` legado continuarem independentes.

Nao houve migration nova. Nao houve integracao com Meta/WhatsApp, scheduler, outbox, webhook ou parser.

Proxima etapa recomendada: `Domain 6A - Delivery Guardrails design document`.

## Domain 6A - Delivery Guardrails design document

Status: concluido.

Objetivo: documentar a camada de seguranca obrigatoria antes de qualquer job virar outbox ou envio real.

Arquivos envolvidos:

- `docs/DELIVERY_GUARDRAILS_DESIGN.md`;
- docs de dominio, riscos, backlog, mapa e handoff.

Entregue:

- papel futuro de `DeliveryGuard`;
- conceito futuro de `ConsentLog`;
- conceito futuro de `OptOutGuard`;
- conceito futuro de `TemplateGuard`;
- conceito futuro de `ChannelPolicy`;
- conceito futuro de `DeliveryEligibility`;
- relacao segura com `ReminderJob`, outbox, scheduler, webhook/parser e IA operacional;
- guardrails de LGPD, minimizacao de dados, auditoria, ambiente e Meta/WhatsApp.

Nao houve codigo funcional nem migration. Scheduler/outbox/webhook/parser/WhatsApp real continuam inalterados.

Proxima etapa recomendada: `Domain 6B - ConsentLog model foundation`.

## Domain 6B - ConsentLog model foundation

Status: concluido.

Objetivo: criar model/tabela para consentimento auditavel, ainda sem service ou decisao de envio.

Arquivos envolvidos:

- `app/models/consent_log.py`;
- `alembic/versions/0011_consent_log_foundation.py`;
- `app/tests/test_consent_log_model_foundation.py`;
- docs de dominio, riscos, backlog, mapa e handoff.

Entregue:

- `ConsentLog` com escopo `workspace_id`, `contact_id`, `channel`, `destination`;
- campos `consent_type`, `status`, `source`, `source_reference`, `captured_at`, `revoked_at`, `expires_at`, `metadata`, `created_at`, `updated_at`;
- checks de dominio para status/canal/tipo/fonte;
- historico multiplo permitido para o mesmo escopo;
- testes garantindo ausencia de outbox, provider, scheduler, `ReminderJob`, webhook/parser e mudanca no fluxo legado.

Nao houve integracao com scheduler/outbox, criacao de `OutboundMessage`, chamada Meta/WhatsApp ou alteracao funcional do fluxo legado.

Proxima etapa recomendada: `Domain 6C - ConsentLogService foundation`.

## Domain 6C - ConsentLogService foundation

Status: concluido.

Objetivo: criar service minimo para registrar e consultar consentimento auditavel, ainda sem decisao de entrega.

Arquivos envolvidos:

- `app/services/consent_log_service.py`;
- `app/tests/test_consent_log_service.py`;
- docs de dominio, riscos, backlog, mapa e handoff.

Entregue:

- `register_consent()` para criar registros `granted`;
- `register_revocation()` para criar registros `revoked`;
- `get_consent_log_by_id()` e `get_consent_log_for_workspace()`;
- `list_consent_history()` por escopo;
- `get_latest_consent_log()` com suporte a `as_of`;
- `resolve_consent_state()` retornando `granted`, `revoked`, `expired` ou `unknown`;
- validacoes de workspace/contact/channel/destination/consent_type/source;
- testes de append-only, isolamento multi-tenant, expiracao, revogacao e ausencia de side effects.

Nao houve migration nova. Nao houve integracao com scheduler/outbox, criacao de `OutboundMessage`, chamada Meta/WhatsApp, alteracao de webhook/parser, alteracao de `ReminderJob`, `Reminder` ou `PendingReminder`.

Proxima etapa recomendada: `Domain 6D - ConsentLog compatibility and safety tests`.

## Domain 6D - ConsentLog compatibility and safety tests

Status: concluido.

Arquivos envolvidos:

- `app/tests/test_consent_log_safety.py`;
- docs de dominio, riscos, backlog, mapa e handoff.

Entregue:

- 15 cenarios coletados de safety e compatibility tests;
- provas de que grant, revoke, expired e unknown nao criam outbox, jobs, lembretes ou chamadas ao provider;
- verificacao de que webhook, parser e scheduler legados permanecem independentes de `ConsentLog`;
- verificacao de historico append-only, expiracao somente derivada e revogacao prevalecendo em empate temporal;
- verificacao de isolamento por workspace, contact, channel, destination e consent_type.

Nao houve migration, alteracao de model ou integracao funcional. Proxima etapa recomendada: `Domain 7A - Opt-out domain and guard design`.

## Domain 7A - Opt-out domain and guard design

Status: concluido.

Entregue:

- `docs/OPT_OUT_GUARD_DESIGN.md`;
- nome futuro `OptOutLog`, com semantica append-only;
- separacao entre consentimento, opt-out, reentrada, service e guard;
- escopo por workspace/contact/channel/destination/scope;
- precedencia conservadora de opt-out em empate temporal;
- plano incremental de 7B a 7E e requisitos LGPD/seguranca.

Nao houve implementacao nem integracao de envio. Proxima etapa recomendada: `Domain 7B - OptOutLog model foundation`.

## Domain 7B - OptOutLog model foundation

Status: concluido.

Entregue:

- `app/models/opt_out_log.py`;
- `alembic/versions/0012_opt_out_log_foundation.py`;
- `app/tests/test_opt_out_log_model_foundation.py`;
- relacionamentos com `Workspace` e `Contact`;
- checks e indices para historico por workspace e escopo;
- 38 testes direcionados de schema, valores, append-only, multi-tenancy e independencia de entrega.

Nao houve service, guard, webhook, job, outbox ou provider. Proxima etapa recomendada: `Domain 7C - OptOutService foundation`.

## Domain 7C - OptOutService foundation

Status: concluido.

Entregue:

- `app/services/opt_out_service.py`;
- `app/tests/test_opt_out_service.py` com 24 testes coletados;
- registro append-only de opt-out e reentrada;
- consultas por ID/workspace, historico, latest e estado historico;
- validacao de workspace/contact e isolamento multi-tenant;
- timestamps UTC, `as_of`, ordenacao deterministica e empate conservador para `opted_out`.

## Domain 7D - Opt-out compatibility and safety tests

Status: concluido.

Entregue:

- `app/tests/test_opt_out_safety.py` com 14 cenarios coletados;
- compatibilidade do webhook, parser e scheduler legados sem consulta obrigatoria a opt-out;
- isolamento de consentimento, `ReminderJob`, outbox e provider;
- verificacoes append-only, multi-tenant, `as_of`, escopo exato e empate conservador;
- confirmacao de que reentrada nao recria consentimento nem autoriza entrega.

## Domain 8A - Template approval and Template Guard design

Status: concluido.

Entregue:

- `docs/TEMPLATE_GUARD_DESIGN.md`;
- decisao por `MessageTemplate` e `message_templates` para o catalogo futuro;
- fronteiras de `MessageTemplateService`, `TemplateGuard`, `TemplateRenderer` e `TemplateProviderSyncService`;
- regras conceituais de status, idioma, versao, finalidade, variaveis, ambiente e isolamento por workspace;
- composicao futura com consentimento, opt-out, Channel Policy e Delivery Eligibility.

Nao houve codigo, migration, provider, template real, outbox ou envio. Proxima etapa recomendada: `Domain 8B - MessageTemplate model foundation`.

## Domain 8B - MessageTemplate model foundation

Status: concluido.

Entregue:

- `app/models/message_template.py` e relacionamento com `Workspace`;
- migration `0013_message_template_foundation`;
- constraints de dominio, campos nao vazios, versao positiva e janela temporal;
- unicidade versionada por tenant, canal, provider, idioma, ambiente e conta;
- indices para catalogo por workspace, status, canal/provider, key/idioma e ambiente;
- `app/tests/test_message_template_model_foundation.py` com 79 cenarios coletados.

Nao houve service, guard, renderer, provider, outbox ou envio. Proxima etapa recomendada: `Domain 8C - MessageTemplateService foundation`.

## Domain 8C - MessageTemplateService foundation

Status: concluido.

Entregue:

- `app/services/message_template_service.py`;
- `app/tests/test_message_template_service.py` com 68 cenarios;
- criacao, consulta segura, filtros deterministas e versoes explicitas do catalogo;
- registro interno de status e do ultimo status externo conhecido, sem consulta de provider;
- validacao de identidade, workspace, dominio, JSON, datas e duplicidade antes do `flush`.

O service nao faz `commit`, nao atualiza uma versao existente de forma generica e nao produz efeitos de entrega. Nao houve migration, guard, renderer, sincronizacao, outbox ou chamada externa. Proxima etapa recomendada: `Domain 8D - Template compatibility and safety tests`.

## Domain 8D - Template compatibility and safety tests

Status: concluido.

Entregue:

- `app/tests/test_message_template_safety.py` com 37 cenarios;
- isolamento entre templates, lembretes legados, rules, jobs, outbox, consentimento e opt-out;
- verificacao de que provider status e campos de catalogo nao chamam provider nem criam efeitos;
- preservacao de versoes e de identidade exata por workspace, idioma, ambiente, provider e conta;
- auditoria de ausencia de APIs de entrega, renderer e sincronizacao.

Nao houve migration, alteracao estrutural, provider, guard ou integracao funcional. Proxima etapa recomendada: `Domain 8E - TemplateGuard foundation`.

## Domain 8E - TemplateGuard foundation

Status: concluido.

Entregue:

- `TemplateGuard`, contexto/resultados imutaveis e enums de decisao/reason code;
- 53 testes em `app/tests/test_template_guard.py`;
- identidade exata, versao obrigatoria, freshness configurada pelo chamador e precedencia deterministica;
- verificacao de status, validade, categoria, finalidade e nomes de variaveis sem renderer;
- leitura sem escrita em templates, rules, jobs, outbox, consentimento ou opt-out.

Nao houve migration, provider, sincronizacao, renderer, outbox ou integracao de entrega. `eligible` continua sendo somente template-level. Proxima etapa recomendada: `Domain 8F - TemplateGuard compatibility and safety tests`.

## Domain 8F - TemplateGuard compatibility and safety tests

Status: concluido.

- Criado `app/tests/test_template_guard_safety.py` com 30 testes dedicados a compatibilidade e seguranca.
- Confirmados determinismo, reason codes, precedencia, identidade exata, freshness, validade, variaveis, imutabilidade e detalhes minimizados.
- Confirmado isolamento de reminders legados, rules, jobs, outbox, ConsentLog e OptOutLog, sem renderer, provider ou autorizacao de entrega.

Nao houve alteracao funcional, migration, model, scheduler, webhook, parser, outbox ou provider. O drift historico do Alembic permanece conhecido e fora de escopo. Proxima etapa recomendada: `Domain 9A - OptOutGuard foundation`.

## Domain 9A - OptOutGuard foundation

Status: concluido.

- Criados `app/services/opt_out_guard.py` e `app/tests/test_opt_out_guard.py` com 34 testes.
- O guard avalia os escopos exato e `all` usando o mesmo `evaluated_at`, com precedencia conservadora para `opted_out`.
- O resultado e imutavel, minimizado e limitado a `blocked`, `not_blocked` ou `indeterminate` com reason code estavel.

Nao houve migration, alteracao de model, webhook, scheduler, parser, jobs, outbox, consentimento ou provider. `not_blocked` nao autoriza entrega e `blocked` nao executa bloqueio operacional. O drift historico do Alembic permanece fora deste dominio. Proxima etapa recomendada: `Domain 9B - OptOutGuard compatibility and safety tests`.

## Domain 9B - OptOutGuard compatibility and safety tests

Status: concluido.

- Criado `app/tests/test_opt_out_guard_safety.py` com 23 testes de seguranca e compatibilidade.
- Confirmados isolamento do legado, rules, jobs, outbox, consentimento, provider e multi-tenancy.
- Confirmados precedencia exata/all, tempo deterministico, reentrada scoped e ausencia de dados sensiveis no resultado.

Nao houve alteracao funcional, migration, model, scheduler, webhook, parser, provider ou integracao de entrega. `blocked` nao produz bloqueio operacional e `not_blocked` nao autoriza envio. O drift historico do Alembic continua fora deste dominio. Proxima etapa recomendada: `Domain 10A - ConsentGuard foundation`.

## Domain 10A - ConsentGuard foundation

Status: concluido.

- Criados `app/services/consent_guard.py` e `app/tests/test_consent_guard.py` com 25 testes direcionados.
- `ConsentGuard` interpreta apenas o estado resolvido pelo `ConsentLogService` para identidade e consent type exatos.
- `granted` mapeia para `satisfied`; `revoked`, `expired` e `unknown` para `not_satisfied`; estado inesperado para `indeterminate`.
- Contexto e resultado sao imutaveis, deterministas e minimizados; o guard nao grava logs nem altera rules, jobs ou outbox.

Nao houve migration, model, scheduler, webhook, parser, integracao com outros guards ou integracao de entrega. `satisfied` nao e permissao completa de entrega. O drift historico do Alembic permanece fora deste dominio. Proxima etapa recomendada: `Domain 10B - ConsentGuard compatibility and safety tests`.

## Domain 10B - ConsentGuard compatibility and safety tests

Status: concluido.

- Criado `app/tests/test_consent_guard_safety.py` com 24 testes dedicados.
- Confirmados legado independente, rules/jobs/outbox read-only, isolamento multi-tenant e ausencia de composicao com outros guards.
- Confirmados consent type exato, tempo deterministico, `as_of`, expiracao na fronteira e revogacao vencedora em empate.
- Confirmados resultado minimizado, API sem metodos operacionais e ausencia de chamadas externas.

Nao houve migration, model, scheduler, webhook, parser, provider ou integracao de entrega. `satisfied` nao autoriza entrega completa. O drift historico do Alembic continua fora de escopo. Proxima etapa recomendada: `Domain 11A - Channel Policy design`.

## Domain 11A - Channel Policy design

Status: concluido.

- Criado `docs/CHANNEL_POLICY_DESIGN.md` com a especificacao futura de `ChannelPolicyRule`.
- Definidos matching deterministico, default deny, vigencia inclusiva, isolamento por workspace e conflito com precedencia para `deny` em empate.
- Definidos channel/environment exatos e wildcards somente explicitos para purpose e recipient role.

Nenhum codigo, migration, model, service, guard, scheduler, webhook, parser, job ou outbox foi alterado. A politica futura continua separada de consentimento, opt-out, template, provider e envio. Proxima etapa recomendada: `Domain 11B - ChannelPolicyRule model foundation`.

## Domain 11B - ChannelPolicyRule model foundation

Status: concluido.

- Criados model `ChannelPolicyRule`, migration `0014_channel_policy_rule_foundation` e testes dedicados de fundacao.
- Adicionados relacionamento com `Workspace`, constraints de dominio e vigencia e indices para consultas tenant-scoped e matching.
- Preservados os valores explicitos de channel, purpose, recipient role, environment, effect e status definidos no design 11A.
- Confirmada a ausencia de seed, regra default, escrita em jobs/outbox, provider, service ou guard.

A tabela e somente fundacao persistente. Nao existe unique constraint nesta etapa: historico e conflitos permanecem auditaveis, e a futura prevencao de duplicata exata sera responsabilidade transacional do service. O drift historico de quatro indices permanece fora de escopo. Proxima etapa recomendada: `Domain 11C - ChannelPolicyService foundation`.

## Domain 11C - ChannelPolicyService foundation

Status: concluido.

- Criados `ChannelPolicyService` e 41 testes dedicados em `app/tests/test_channel_policy_service.py`.
- Criacao valida workspace, dominios, trim, vigencia, source, reason e metadata JSON; faz `flush()` sem commit.
- Consultas isoladas listam workspace, dimensoes exatas e candidatas ativas/vigentes com wildcards explicitos em purpose e recipient role.
- Atualizacao controlada altera apenas status ou, quando `draft`, o periodo de vigencia; nao ha update generico.
- Duplicata exata e bloqueada sem impedir conflitos intencionais, periodos distintos ou registros em outro workspace.

O service nao escolhe regra, nao resolve allow/deny, nao transforma lista vazia em default deny e nao cria efeito operacional. Alembic continua em `0014`; o drift historico de quatro indices permanece fora de escopo. Proxima etapa recomendada: `Domain 11D - ChannelPolicyService compatibility and safety tests`.

## Domain 11D - ChannelPolicyService compatibility and safety tests

Status: concluido.

- Criado `app/tests/test_channel_policy_service_safety.py` com 17 testes de compatibilidade e seguranca.
- Confirmados isolamento do webhook/parser/scheduler legados, multi-tenancy e ausencia de mutacao em reminders, rules, jobs, outbox, templates e logs.
- Confirmados duplicata exata com metadata estrutural, conflitos preservados, vigencia inclusiva, datetime ingenuo em UTC e rollback controlado pelo chamador.
- Confirmadas lista vazia sem default deny operacional, ordem deterministica sem precedencia e API sem metodos perigosos.

Nao houve alteracao funcional, migration, schema, model, guard, provider ou integracao operacional. O drift historico do Alembic continua limitado aos quatro indices conhecidos. Proxima etapa recomendada: `Domain 11E - ChannelPolicyGuard foundation`.

## Domain 11E - ChannelPolicyGuard foundation

Status: concluido.

- Criados `app/services/channel_policy_guard.py` e `app/tests/test_channel_policy_guard.py`.
- O guard recebe contexto concreto e imutavel e devolve resultado minimizado com `allowed`, `not_allowed` ou `indeterminate` e reason code estavel.
- A avaliacao consulta candidatas uma vez, aplica default deny sem persistir regra e usa `exact/exact > exact/all > all/exact > all/all`.
- No maior nivel, `deny` vence empate; IDs representativos usam o menor ID elegivel para independencia da ordem retornada.
- Candidatos estruturalmente inesperados retornam `indeterminate`; nao existe fallback permissivo.

Nao houve migration, model, schema, endpoint, job, outbox, provider ou composicao com TemplateGuard, ConsentGuard e OptOutGuard. `allowed` e apenas decisao de Channel Policy e nao autoriza entrega. Alembic segue em `0014`; o drift historico permanece limitado aos quatro indices legados. Proxima etapa recomendada: `Domain 11F - ChannelPolicyGuard compatibility and safety tests`.

## Domain 11F - ChannelPolicyGuard compatibility and safety tests

Status: concluido.

- Criado `app/tests/test_channel_policy_guard_safety.py` com 33 testes de compatibilidade e seguranca.
- Confirmados isolamento de webhook/parser/scheduler legados e ausencia de chamadas a outros guards ou provider.
- Confirmado que default deny, allow, deny e indeterminate nao criam ou alteram reminders, rules, jobs, outbox, consentimento, opt-out ou templates.
- Confirmados ranking completo, deny somente no maior nivel, descarte de regras inferiores, ordem deterministica e menor ID elegivel.
- Confirmados contexto concreto, UTC para datetime ingenuo, isolamento por workspace e resultado minimizado.

Nao houve alteracao funcional, migration, model, schema, endpoint ou integracao operacional. `allowed` nao autoriza entrega, `not_allowed` nao executa bloqueio e `indeterminate` nunca e permissivo. Alembic segue em `0014`; o drift historico continua limitado aos quatro indices conhecidos. Proxima etapa recomendada: `Domain 12A - Delivery Eligibility design`.

## Domain 12A - Delivery Eligibility design

Status: concluido.

- criado `docs/DELIVERY_ELIGIBILITY_DESIGN.md`;
- auditados os contratos reais de TemplateGuard, ConsentGuard, OptOutGuard e ChannelPolicyGuard;
- definida composicao fail-closed com contexto canonico, instante unico e quatro guards obrigatorios;
- definida precedencia entre bloqueios explicitos, estados indeterminados e resultado elegivel;
- definidos reason codes agregados, ordem deterministica e resultado minimizado;
- proposta matriz conservadora de purpose, consent type e opt-out scope, ainda sujeita a aprovacao;
- preservada a separacao entre elegibilidade, Delivery Guard e execucao;
- nenhuma implementacao, teste, model, migration ou integracao operacional criada.

Proxima etapa recomendada: `Domain 12B - DeliveryEligibility foundation`, com GPT-5.6 Sol e Reasoning Extra High.

## Domain 12A.1 - Purpose, Consent and Opt-Out Mapping Decision

Status: concluido.

- objetivo: formalizar a matriz de purpose, consent type e opt-out scope como pre-requisito documental para a Domain 12B;
- decisao: criado `docs/DELIVERY_ELIGIBILITY_PURPOSE_MAPPING_DECISION.md` como fonte canonica;
- aprovados: `appointment_reminder -> reminder/reminder`, `appointment_confirmation -> confirmation/transactional`, `reschedule -> transactional/transactional`, `follow_up` operacional -> `support/transactional` e `marketing_campaign -> marketing/marketing`;
- seguranca: `follow_up` comercial deve usar `marketing_campaign`; caso ambiguo, desconhecido, nao aprovado ou incompleto falha na validacao;
- seguranca: `authentication` segue bloqueado e sem fallback `transactional/transactional`;
- arquivos alterados: documentacao de elegibilidade, guardrails, handoff, mapa, plano, backlog e riscos;
- validacoes: `1161 passed`; `alembic current` e `alembic heads` em `0014_channel_policy_rule_foundation (head)`; `alembic check` permaneceu somente com os quatro indices historicos conhecidos;
- commit: registrado no historico Git da sprint; nenhum codigo, migration ou integracao operacional foi criado.

Proxima etapa recomendada: `Domain 12B - DeliveryEligibility foundation`, com GPT-5.6 Sol e Reasoning Extra High.

## Domain 12B - DeliveryEligibility foundation

Status: concluido.

- objetivo: implementar a composicao read-only dos quatro guards obrigatorios;
- criados `DeliveryEligibilityContext`, `DeliveryEligibilityDecision`, `DeliveryEligibilityReason`, `GuardDecisionSummary`, `DeliveryEligibilityResult` e `DeliveryEligibilityService`;
- implementado mapeamento imutavel dos cinco purposes aprovados, com `authentication` rejeitado e sem fallback;
- implementados contexto canonico, instante unico, subcontextos internos, ordem fixa e ausencia de short-circuit para retornos normais;
- implementada agregacao fail-closed com bloqueio explicito acima de indeterminate, reasons canonicas e summaries minimizados;
- implementada validacao de tipo, enum, reason, estado, referencia, instante e dimensoes dos resultados dos guards;
- excecoes inesperadas sao propagadas e nenhum efeito operacional, persistencia, job, outbox ou provider foi adicionado;
- criado `app/tests/test_delivery_eligibility_service.py` com testes de mapeamento, contexto, tempo, agregacao, determinismo, imutabilidade, minimizacao e contratos invalidos;
- arquivos de continuidade atualizados; nenhuma migration, model, schema ou guard existente foi alterado;
- validacao final: `1243 passed`; `alembic current` e `alembic heads` em `0014_channel_policy_rule_foundation (head)`;
- `alembic check` permaneceu limitado aos quatro indices historicos conhecidos em `users`, `reminders`, `pending_reminders` e `message_logs`.

Commit e push estao registrados no historico Git desta sprint. Proxima etapa recomendada: `Domain 12C - DeliveryEligibility compatibility and safety tests`, com GPT-5.6 Terra e Reasoning High.

## Domain 12C - DeliveryEligibility compatibility and safety tests

Status: concluido.

- criado `app/tests/test_delivery_eligibility_safety.py` com guards e services reais em sessao SQLite;
- comprovados cenario elegivel, opt-out especifico/global, consentimento ausente/revogado/expirado, default deny, deny explicito e template ineligivel;
- comprovados isolamento por workspace e destination, matriz de purpose, `authentication` bloqueado e `follow_up` sem inferencia de conteudo;
- comprovados bloqueio acima de `indeterminate`, quatro avaliacoes em ordem fixa e propagacao de excecao inesperada;
- comprovada ausencia de writes, flush, commit, rollback, ReminderJob, outbox, provider, scheduler, webhook ou endpoint novo;
- nenhum codigo de producao, model, schema ou migration foi alterado.

Validacoes: `26 passed` na nova safety suite, `108 passed` junto da foundation, `354 passed` nos guards e fluxos legados relevantes, e `1269 passed` em `204.90s` na suite completa. Alembic current e heads permaneceram em `0014_channel_policy_rule_foundation (head)`; `alembic check` continuou limitado aos quatro indices historicos conhecidos.

O commit e o push estao registrados no historico Git desta sprint. Proxima etapa recomendada: `Domain 13A - Delivery Guard design`, somente documental, com GPT-5.6 Sol e Reasoning High.

## Domain 13A - Delivery Guard design

Status: concluido.

- criado `docs/DELIVERY_GUARD_DESIGN.md`;
- auditados schema, migrations, services e safety tests reais de `ReminderJob` e `OutboundMessage`;
- confirmado que o scheduler processa somente `Reminder` legado e ignora `ReminderJob`;
- definido `DeliveryGuard` read-only com API `evaluate(context)` e decisions `passed`, `blocked` e `indeterminate`;
- definidos contexto canonico, evidence de eligibility, freshness, reason codes, ordem e resultado minimizado;
- documentadas fronteiras com claim, lease, outbox, dispatcher, provider e futura transacao;
- identificados bloqueadores de tentativas opcionais, lease ausente, environment/route ausentes e binding job/outbox insuficiente;
- preservadas producao desabilitada, Domain 12 inalterada e ausencia de integracao operacional;
- nenhum codigo, teste, model, schema ou migration foi criado.

Validacao final: `1269 passed in 244.97s`; Alembic current/heads em `0014_channel_policy_rule_foundation (head)` e `alembic check` somente com os quatro indices historicos. Commit da sprint: `Document delivery guard design`.

Proxima etapa recomendada: `Domain 13A.1 - Delivery preparation schema and binding decision`, exclusivamente documental.

## Domain 13A.1 - Delivery preparation schema and binding decision

Status: concluido.

- criado `docs/DELIVERY_PREPARATION_SCHEMA_BINDING_DECISION.md`;
- revalidados models, migrations, services, scheduler, retry e idempotencia atuais;
- analisados link no job, reverse link na outbox e tabela associativa;
- escolhido `OutboundMessage.reminder_job_id` como unica fonte canonica futura;
- definida cardinalidade 0..1 e `UNIQUE(reminder_job_id)` como garantia atomica;
- definido workspace direto e FK composta para impedir binding cross-tenant;
- proibido dual-write permanente e planejada remocao faseada do link antigo;
- definidos lease all-or-none, token obrigatorio, tentativa de preparacao, environment, route e eligibility freshness;
- documentados snapshot, migration, backfill, downgrade e validacao PostgreSQL;
- identificada necessidade de destination generica e compatibilidade de `user_id`/`phone_number`;
- nenhum codigo, teste, model, schema ou migration foi alterado.

Validacao final: `1269 passed in 189.43s`; Alembic current/heads em `0014_channel_policy_rule_foundation (head)`; `alembic check` limitado aos quatro indices historicos. Commit da sprint: `Decide delivery preparation schema bindings`.

Proxima etapa: `Domain 13B - Delivery preparation schema foundation`, com GPT-5.6 Sol e Reasoning Extra High.

## Domain 13B - Delivery preparation schema foundation

Status: concluido.

- alterados somente os models `ReminderJob` e `OutboundMessage`;
- criada migration aditiva `0015_delivery_preparation_schema_foundation`;
- criado reverse link canonico com unique e FK composta tenant-scoped;
- preservado link legado como relacionamento view-only, sem dual-write;
- adicionados environment, destination, route snapshots e campos de lease;
- preservados nulls legados e separados attempts de preparacao e dispatch;
- implementado backfill deterministico com diagnostico fail-closed;
- validados banco limpo, upgrade, downgrade, re-upgrade e conflitos legados;
- criados 30 testes de model/schema e 7 de migration;
- nenhum claim, guard, service operacional, scheduler, dispatcher ou provider foi alterado.

Validacoes: `37 passed` nos novos testes, `220 passed` na regressao direcionada e `1306 passed in 241.85s` na suite completa. Alembic current/heads em `0015_delivery_preparation_schema_foundation (head)`; check limitado aos quatro indices historicos. Commit: `Add delivery preparation schema foundation`.

Proxima etapa: `Domain 13C - Delivery preparation schema compatibility and safety tests`, priorizando PostgreSQL e constraints transitivas antes de claim.

## Domain 13C - Delivery preparation schema compatibility and safety tests

Status: concluida no escopo portatil; validacao PostgreSQL bloqueada.

- criados 34 safety tests portateis para constraints, ORM, dual-FK, migration, lease, attempts, snapshots e legado;
- criados 5 testes PostgreSQL opt-in com banco nomeado como teste e schema descartavel;
- comprovados rollback utilizavel, preservacao da primeira outbox e rejeicao cross-workspace em SQLite;
- comprovados backfill deterministico, downgrade fail-closed, downgrade valido e re-upgrade;
- documentado que o banco ainda permite environment divergente e determinados estados dual-FK;
- confirmada ausencia de claim, lease operacional, outbox service, scheduler de jobs, dispatcher e provider;
- nenhum model, service, migration ou codigo de producao foi alterado.

PostgreSQL: nao executado porque a URL explicita de teste estava ausente e o Docker local indisponivel. Os testes foram implementados, mas os resultados de concorrencia e migration PostgreSQL permanecem bloqueadores.

Validacoes: `71 passed, 5 skipped` no conjunto 13B/13C; `291 passed` na regressao operacional; `1340 passed, 5 skipped in 137.99s` na suite completa. Alembic current/heads em `0015_delivery_preparation_schema_foundation (head)`; check limitado aos quatro indices historicos. Commit: `Add delivery preparation schema safety tests`.

Proxima etapa: `Domain 13C.1 - PostgreSQL delivery preparation safety validation`; nao avancar para claim antes da aprovacao.

## Domain 13C.1 - Fix Alembic PostgreSQL URL interpolation

Status: concluida.

- corrigido o escaping de `%` no valor entregue ao `ConfigParser`, preservando a URL SQLAlchemy logica;
- adicionado teste unitario para `%3D`, `%20`, `%2F` e `%25`;
- ampliada a coluna tecnica `alembic_version.version_num` no PostgreSQL para comportar revision IDs existentes;
- corrigido o backfill de `0004` com SQL especifico para PostgreSQL e SQLite;
- protegida a representacao da URL temporaria nos testes;
- ajustado o teste de drift para ignorar logs informativos de sequences e inspecionar somente operacoes detectadas;
- preservados models e migration `0015`;
- mantida a ausencia de claim, lease operacional, guard, scheduler e provider.

Validacoes: PostgreSQL `5 passed` na primeira e segunda execucoes, zero skips; relacionadas `81 passed`; suite completa `1348 passed in 135.95s`; Alembic current/heads em `0015_delivery_preparation_schema_foundation (head)` e check somente com os quatro indices historicos.

Proxima etapa: `Domain 13D - Claim and lease service design`.

## Domain 13D - Claim and lease service design

Status: concluida, somente documentacao.

- criado `docs/CLAIM_AND_LEASE_SERVICE_DESIGN.md` com contrato autossuficiente;
- nomeado `ReminderJobClaimService`, sem commit interno e sem efeitos externos;
- fechadas APIs individual, batch, renewal, release e validate;
- decidido PostgreSQL com clock do banco, update condicional e batch `SKIP LOCKED`;
- decidido SQLite single-worker, sem promessa concorrente;
- mapeados os nove status reais e definidos `pending`/`locked expirado` como unicos claimable;
- attempts incrementam somente em claim/reclaim confirmado;
- lease recomendada 60s, faixa 15-120s e ownership total maximo 300s;
- owner tecnico, UUID v4 como ownership token e ausencia de fencing monotonico esclarecidos;
- heartbeat explicito via renewal pelo orquestrador; sem heartbeat oculto;
- release neutro, sem `abandon_claim`; reclaim direto sem sweeper obrigatorio;
- stale worker bloqueado por workspace/job/token/lease ativa;
- eligibility, guard, outbox, dispatcher e provider mantidos fora do service;
- nenhum codigo, model, migration, service, teste ou configuracao alterado.

Validacoes: suite completa com PostgreSQL descartavel em `1348 passed in 405.01s`, zero skips; PostgreSQL opt-in previamente `5 passed` duas vezes; Alembic current/heads em `0015_delivery_preparation_schema_foundation (head)`; check somente com os quatro indices historicos. Commit: `Document claim and lease service design`.

Proxima etapa: `Domain 13E - Claim and lease service foundation`, seguida por 13F PostgreSQL concurrency e 13G preparation transaction design.

## Domain 13E - ReminderJobClaimService foundation

Status: concluida.

- investigados models, migration `0015`, services, clocks, DTOs, fixtures e testes PostgreSQL existentes;
- criado `ReminderJobClaimService` com sessao injetada e sem commit interno;
- criados `ClaimDisposition`, `ClaimFailureReason`, `ClaimedJob`, `ClaimResult`, `ClaimBatchResult`, `LeaseMutationResult` e `ClaimValidationResult`;
- implementado claim individual com predicate autoritativo tenant/environment-scoped e `RETURNING`;
- implementado batch PostgreSQL com clock do banco, ordem deterministica e `FOR UPDATE SKIP LOCKED`;
- implementado caminho SQLite single-worker com clock UTC injetavel e batch limitado a um;
- implementados UUID v4 por claim, owner validado, lease 15-120s, ownership total 300s e lock timeout PostgreSQL 1-5s;
- implementados renewal, release, validate e reclaim expirado;
- attempts incrementam somente em claim/reclaim; rollback externo desfaz lease e incremento;
- outbox canonica/link legado bloqueiam; divergencia dual-FK, attempts invalidos e lease ambigua falham fechado;
- nenhum scheduler, worker, heartbeat, guard, eligibility, outbox, dispatcher, provider ou envio foi conectado;
- nenhum model ou migration foi alterado.

Testes criados: `65` cenarios SQLite e `5` cenarios PostgreSQL basicos.

Validacoes:

- ClaimService SQLite: `65 passed`;
- ClaimService PostgreSQL: `5 passed` duas vezes, zero skips;
- regressao PostgreSQL 13C.1: `5 passed`;
- regressao direcionada: `136 passed` e migration safety `7 passed`;
- suite normal: `1408 passed, 10 skipped`;
- suite completa PostgreSQL: `1418 passed`;
- Alembic permaneceu em `0015_delivery_preparation_schema_foundation (head)`.

Container e variaveis temporarias foram removidos. Producao continua nao autorizada.

Commit planejado: `Add ReminderJob claim service foundation`.

Proxima etapa: `Domain 13F - Claim and lease PostgreSQL concurrency safety`.

## Domain 13F - Claim and lease PostgreSQL concurrency safety

Estrategia:

- PostgreSQL 16 Alpine descartavel, banco explicitamente de teste e porta local;
- senha aleatoria somente em memoria e schemas isolados por fixture;
- sessoes e transacoes independentes;
- `Barrier`, `Event`, `ThreadPoolExecutor` e timeouts finitos;
- nenhum sleep usado como garantia de ordenacao;
- nenhum mock de Session ou SQL concorrente.

Cenarios:

- claim individual com dois e dez workers;
- attempts finais e limite de max attempts;
- batches concorrentes com dez e tres jobs;
- row lock real e `SKIP LOCKED`;
- ordering, tenant e environment;
- reclaim simultaneo;
- renew/reclaim, renew/release e stale token;
- rollback do vencedor, lock timeout e retry;
- rollback externo de batch, renew e release;
- outbox canonica, dual-FK divergente e lease legado fail-closed;
- ausencia de commit interno e efeitos externos.

Resultados:

- arquivo concorrente: `13 passed` em cinco execucoes, zero skips;
- tempos: `48.14s`, `44.96s`, `44.36s`, `44.06s`, `43.56s`;
- SQLite ClaimService: `65 passed`;
- regressao dirigida PostgreSQL: `122 passed`;
- suite normal: `1408 passed, 23 skipped`;
- suite PostgreSQL obrigatoria: `1431 passed`, zero skips;
- Alembic: `0015_delivery_preparation_schema_foundation (head)`, sem drift novo.

Nenhum defeito de producao foi reproduzido e nenhum service, model ou migration
foi alterado. Container e variaveis temporarias foram removidos. Producao
continua nao autorizada.

Commit planejado: `Add ClaimService PostgreSQL concurrency safety`.

Proxima etapa: `Domain 13G - Delivery preparation transaction design`.

## Domain 13G - Delivery preparation transaction design

Natureza: documental. Nenhum codigo funcional, teste, model, migration ou
configuracao foi alterado.

Investigacao:

- contratos reais do ClaimService, EligibilityService e quatro guards;
- status reais de `ReminderJob`;
- binding canonico e snapshots reais de `OutboundMessage`;
- migrations `0010` e `0015`;
- testes de schema, eligibility, claim e concorrencia PostgreSQL.

Decisoes:

- nome canonico `DeliveryPreparationService`;
- API `prepare_claimed_job` com workspace, job, environment, owner e token;
- claim e preparation em transacoes separadas;
- Transacao B curta, `READ COMMITTED`, job com `FOR UPDATE`;
- ownership revalidado no inicio e no update final com clock atual do banco;
- eligibility e DeliveryGuard usam o mesmo instante;
- writes em savepoint, commit/rollback pelo orquestrador;
- outbox canonica unica e idempotency key derivada do job;
- `sent_to_outbox` no sucesso e `skipped` no bloqueio explicito;
- indeterminate sem outbox e sem finalizacao terminal;
- conflito unique consistente reconciliavel como `AlreadyPrepared`;
- divergencias estruturais falham fechado;
- dispatch futuro revalida condicoes dinamicas.

Gaps registrados: DeliveryGuard ainda inexistente, status/freshness de
finalizacao incompletos, purpose e provider route sem fonte canonica e snapshot
de template sem version/fingerprint explicitos. Producao nao autorizada.

Commit planejado: `Document delivery preparation transaction design`.

Proxima etapa: `Domain 13H - DeliveryGuard foundation`.

## Domain 13H - DeliveryGuard foundation

Implementacao:

- `app/services/delivery_guard.py`;
- API unica `evaluate(context)`;
- `Session` e freshness maxima injetadas;
- DTOs e enums imutaveis;
- evidence tipada da eligibility;
- reason codes e precedencia explicitas;
- consultas tenant-scoped e `no_autoflush`;
- production bloqueada sem credencial ou provider.

Verificacoes reais:

1. eligibility e freshness;
2. visibilidade do job;
3. estado/relacionamentos;
4. schedule;
5. attempts/retry;
6. outbox canonica/legada;
7. lease;
8. environment;
9. channel;
10. destination;
11. provider route estrutural;
12. production gate.

Testes:

- `app/tests/test_delivery_guard.py`: `61 passed`;
- regressao eligibility e guards: `435 passed`;
- suite normal: `1469 passed, 23 skipped`;
- regressao PostgreSQL dirigida: `23 passed`;
- suite PostgreSQL obrigatoria: `1492 passed`, zero skips.

Nenhum model, migration, preparation service, scheduler, worker, dispatcher,
provider ou envio foi criado. Commit planejado:
`Add DeliveryGuard foundation`.

Container PostgreSQL, senha e variaveis temporarias foram removidos.

Proxima etapa: `Domain 13I - DeliveryGuard safety`.

## Domain 13I - DeliveryGuard safety

Estrategia:

- matrizes parametrizadas de `passed`, `blocked` e `indeterminate`;
- instantes fixos para freshness, due, retry e lease;
- evidence positiva, negativa, indeterminada, malformed, stale e divergente;
- isolamento de job, relacionamentos e outbox por workspace;
- snapshots e instrumentacao de `add`, `delete`, `flush`, `commit`, `rollback`
  e autoflush;
- PostgreSQL 16 descartavel para `READ COMMITTED`, timezone, row locks,
  read-only e tenant isolation.

Resultados:

- safety: `110 passed` por tres execucoes (`25.03s`, `24.35s`, `25.02s`);
- regressao eligibility e guards: `548 passed`;
- suite normal: `1579 passed, 28 skipped` em `492.01s`;
- PostgreSQL especifico: `5 passed` duas vezes (`31.59s`, `30.79s`);
- regressao PostgreSQL: `28 passed` em `160.45s`;
- suite PostgreSQL completa: `1607 passed` em `514.00s`, zero skips;
- Alembic: `0015_delivery_preparation_schema_foundation (head)`.

Nenhum falso `passed` ou defeito de producao foi encontrado. Service, models e
migrations permaneceram inalterados. Nenhum provider, rede, scheduler,
dispatcher, claim ou preparation foi executado. Producao continua bloqueada.
Commit planejado: `Add DeliveryGuard safety coverage`.

Proxima etapa: `Domain 13J - Delivery preparation transaction foundation`.

## Domain 13J - Delivery preparation transaction foundation

- investigados contratos de claim, eligibility, DeliveryGuard, job, outbox e
  schema `0015`;
- criado `DeliveryPreparationService` com DTOs imutaveis e API
  `prepare_claimed_job(...)`;
- implementados row lock PostgreSQL, clocks do banco, ownership inicial/final,
  margem de lease, savepoint e rollback controlado pelo chamador;
- integrados eligibility e DeliveryGuard no mesmo instante UTC;
- implementados snapshot injetado, idempotency SHA-256, insert PostgreSQL com
  `ON CONFLICT`, `AlreadyPrepared` e conflito fail-closed;
- implementadas transicoes `locked -> sent_to_outbox` e `locked -> skipped`,
  com lease limpa e attempts preservadas;
- corrigida a materializacao do `BEGIN` SQLite antes do savepoint para que o
  rollback externo seja integral;
- testes: SQLite `50 passed`; PostgreSQL novo `9 passed` duas vezes; regressao
  relacionada `37 passed`; normal `1629 passed, 37 skipped`; PostgreSQL
  obrigatorio `1666 passed`, zero skips;
- Alembic permaneceu em `0015_delivery_preparation_schema_foundation (head)`;
- nenhum model, migration, scheduler, worker, dispatcher, provider ou HTTP.

Commit planejado: `Add delivery preparation transaction foundation`.
Proxima etapa: `Domain 13K - Delivery preparation PostgreSQL concurrency safety`.

## 2026-07-19 - Domain 13K - Delivery preparation PostgreSQL concurrency safety

- criado teste dedicado com 24 cenarios PostgreSQL, sessoes e transacoes
  independentes, barriers/events e timeouts finitos;
- comprovados dois e dez workers no mesmo job, row lock com commit/rollback,
  visibilidade `READ COMMITTED`, blocked/indeterminate e falhas de dependencia;
- comprovados reclaim com commit/rollback, stale token, troca de ownership
  durante espera e expiracao da lease no update final;
- comprovados unique conflict com commit/rollback, conflito inconsistente,
  savepoint utilizavel, erro de integrity inesperado e zero rows final;
- comprovados attempts, dual-FK fail-closed, isolamento por workspace e
  environment e production bloqueada;
- arquivo concorrente: cinco execucoes de `24 passed`, zero skips, falhas,
  deadlocks ou flakiness;
- regressao local relacionada: `394 passed`;
- regressao PostgreSQL relacionada: `61 passed`;
- suite normal: `1629 passed, 61 skipped`;
- suite PostgreSQL obrigatoria: `1690 passed`, zero skips;
- nenhum defeito de producao, model ou migration; service e ClaimService
  permaneceram inalterados;
- Alembic permaneceu em `0015_delivery_preparation_schema_foundation (head)`.

Commit planejado: `Add delivery preparation PostgreSQL concurrency safety`.
Proxima etapa: `Domain 13L - Delivery preparation context and snapshot design`.

## 2026-07-19 - Domain 13L - Delivery preparation context and snapshot design

- sprint exclusivamente documental;
- investigados modelos, migration 0015, eligibility, guard, preparation e
  contratos de template/purpose;
- criado o documento canonico com resolver Session-injected/read-only e builder
  puro/deterministico;
- fechadas sources of truth, precedencia, tenant isolation, destination,
  purpose, template, route, privacy, query plan e `AlreadyPrepared`;
- mapeados todos os campos reais da outbox e seus defaults;
- confirmado schema gap bloqueador: purpose/template/route no job e template
  ID/version/fingerprint na outbox;
- escolhida Opcao B; a proxima sprint exige foundation de schema;
- nenhuma implementacao, model, migration, guard, worker, dispatcher ou HTTP;
- suite normal: `1629 passed, 61 skipped`;
- baseline PostgreSQL preservado: `1690 passed`, zero skips;
- Alembic current/heads em `0015_delivery_preparation_schema_foundation
  (head)`; check mostrou somente o drift historico dos quatro indices de
  primary key, sem operacao nova da sprint;
- producao continua nao autorizada.

Commit planejado: `Document delivery preparation context and snapshot`.
Proxima etapa: `Domain 13M - Delivery preparation snapshot schema foundation`.

## 2026-07-19 - Domain 13M - Delivery preparation snapshot schema foundation

- criada migration 0016, reversivel e sem backfill;
- job recebeu purpose, template FK composta e provider route bundle explicito;
- outbox recebeu template ID/version/fingerprint com bundle all-null/all-set;
- MessageTemplate recebeu unique auxiliar `(workspace_id, id)`;
- todos os campos novos sao nullable, sem default e preservam legado;
- services de dominio permaneceram inalterados;
- dois testes antigos de head/schema foram alinhados para 0016;
- novos locais: `45 passed`; regressao dirigida: `472 passed`;
- PostgreSQL novo: `7 passed` duas vezes; regressao: `68 passed`;
- suite normal: `1674 passed, 68 skipped` em 131.23s;
- suite PostgreSQL: `1742 passed`, zero skips em 297.76s;
- Alembic current/heads em 0016; somente quatro drifts historicos;
- container PostgreSQL descartavel, sem volume, senha/URL somente em memoria e
  cleanup concluido;
- nenhum resolver, builder, provider, HTTP ou envio; producao nao autorizada.

Commit planejado: `Add delivery preparation snapshot schema`.
Proxima etapa: `Domain 13N - DeliveryPreparationContextResolver foundation`.

## 2026-07-22 - Domain 13N - DeliveryPreparationContextResolver foundation

- criado resolver Session-injected, tenant-scoped e read-only;
- cinco queries adicionais: Event, Rule, Recipient, Contact e Template;
- zero segundo SELECT do job e zero row lock adicional;
- destination exclusiva do recipient; Contact somente cross-check;
- purpose, template e route consumidos sem fallback ou heuristica;
- DTO existente estendido compativelmente e PII removida do repr;
- reason codes/exception tipados e sanitizados;
- local `41 passed`; regressao dirigida `627 passed`;
- suite normal `1715 passed, 73 skipped` em 232.03s;
- PostgreSQL novo `5 passed` duas vezes; regressao `73 passed`;
- suite PostgreSQL `1788 passed`, zero skips em 435.95s;
- Alembic 0016, nenhuma migration/model e somente quatro drifts historicos;
- container PostgreSQL descartavel sem volume e cleanup concluido;
- nenhum builder, outbox, provider, HTTP ou envio; producao nao autorizada.

Commit planejado: `Add delivery preparation context resolver`.
Proxima etapa: `Domain 13O - DeliveryPreparationSnapshotBuilder foundation`.

## 2026-07-22 - Domain 13O - DeliveryPreparationSnapshotBuilder foundation

- criado builder puro, frozen e fail-closed com API de quatro inputs;
- snapshot inclui bindings de template e chave SHA-256 namespaced;
- destination/account/route/body/components/fingerprint/key protegidos no repr;
- fingerprint copiado sem recalculo e variables nao vazias rejeitadas;
- service nao ganhou integracao default; helper de persistencia apenas reconhece
  os campos aditivos da 0016;
- builder `81 passed`; dirigida `491 passed`; regressao `539 passed`;
- suite normal `1796 passed, 73 skipped in 316.32s`;
- PostgreSQL 16: regressao `73 passed in 222.44s`, suite `1869 passed in
  539.18s`, zero skips e cleanup completo;
- Alembic 0016, nenhuma migration/model e somente quatro drifts historicos;
- nenhum provider, HTTP, envio ou autorizacao de producao.

Commit planejado: `Add delivery preparation snapshot builder`.
Proxima etapa: `Domain 13P - Context resolver and snapshot builder integration safety`.

## 2026-07-22 - Domain 13P - Context resolver and snapshot builder integration safety

- criada factory explicita com Session e politicas fornecidas pelo chamador;
- alinhadas as APIs reais do resolver e builder no PreparationService;
- eligibility e DeliveryGuard reais integrados ao contexto canonico;
- `AlreadyPrepared` passou a comparar snapshot/bindings completos;
- savepoints migrados para a conexao da Session, sem flush global incidental;
- criados testes end-to-end locais e PostgreSQL, incluindo row lock, rollback,
  visibility, blocked, indeterminate, ownership e tenant/environment;
- integracao local `29 passed`; PostgreSQL `7 passed` em duas execucoes;
- dirigida local `480 passed`;
- suite normal `1825 passed, 80 skipped in 222.33s`;
- suite PostgreSQL obrigatoria `1905 passed in 444.60s`, zero skips;
- Alembic 0016, nenhuma migration/model;
- nenhum provider, rede, dispatcher, envio ou autorizacao de producao.

Commit planejado: `Integrate delivery preparation components`.
Proxima etapa: `Domain 13Q - Template rendering and provider components design`, exclusivamente documental.

## 2026-07-29 - Domain 13Q - Template rendering and provider components design

- sprint exclusivamente documental;
- criado design canonico de VariableResolver, renderer e component builder;
- definida allowlist minima, types, placeholders, escaping, language/timezone,
  PII e determinismo;
- escolhido renderer proprio restrito e rendering durante preparation;
- escolhido snapshot de identity + components resolvidos, sem mapa duplicado
  de variables ou provider payload;
- detectados gaps bloqueadores de rendering version, normalization version,
  recipient role/provider template ID na outbox e rendered fingerprint;
- decidida schema foundation 13R, sem migration nesta sprint;
- nenhum service, model, teste, provider ou fluxo funcional alterado.

Validacao final: `1825 passed, 80 skipped in 338.66s`; Alembic permanece em
`0016_delivery_preparation_snapshot_schema_foundation (head)` e o check aponta
somente os quatro indices historicos conhecidos.
Commit planejado: `Document template rendering and provider components`.

## 2026-08-06 - Domain 13R - Template rendering and provider component schema foundation

- criada migration reversivel `0017_template_rendering_provider_component_schema_foundation`;
- adicionados sete bindings nullable, sem defaults e sem backfill;
- modelos MessageTemplate, NotificationRecipient e OutboundMessage alinhados;
- constraints rejeitam blank, versoes desconhecidas, role `all`, bundles
  parciais e fingerprint com comprimento diferente de 64;
- registros legados all-null continuam validos;
- corrigido defeito PostgreSQL de nomes de constraints acima de 63 caracteres;
- allowlist alinhada ao teste legado de schema de MessageTemplate necessario;
- testes SQLite/schema dirigidos: `91 passed`;
- PostgreSQL dirigido: `22 passed`;
- suite normal: `1895 passed, 90 skipped`;
- suite PostgreSQL obrigatoria: `1985 passed`, zero skips;
- nenhum service, provider, HTTP, dispatcher ou envio real foi implementado;
- producao permanece nao autorizada.

Commit planejado: `Add template rendering provider schema foundation`.
Proxima etapa: `Domain 13S - DeliveryTemplateVariableResolver foundation`.

## 2026-08-06 - Domain 13S - DeliveryTemplateVariableResolver foundation

- criado `DeliveryTemplateVariableResolver` sem integracao ao fluxo;
- registry v1 limitado a quatro variaveis explicitamente autorizadas;
- schema, tenant, tempo, timezone, tipos e strings validados fail-closed;
- queries read-only sob `no_autoflush`, sem locks ou lifecycle transacional;
- resultados imutaveis e PII protegida de `repr`, erros e logs;
- testes locais novos: `57 passed`;
- regressao local direcionada: `229 passed`;
- testes PostgreSQL novos executados duas vezes: `6 passed` por rodada;
- regressao PostgreSQL direcionada: `21 passed`;
- suite normal completa: `1952 passed, 96 skipped`;
- suite PostgreSQL completa: `2048 passed`, zero skips;
- nenhuma migration, model, renderer, builder, provider ou envio real;
- producao permanece nao autorizada.

Proxima etapa: `Domain 13T - DeliveryTemplateRenderer foundation`.

## 2026-08-06 - Domain 13T - DeliveryTemplateRenderer foundation

- criado `DeliveryTemplateRenderer` puro e provider-agnostic;
- criados DTOs frozen para definition, components, parameters e resultado;
- parser manual aceita somente `{{variable_name}}` em passagem unica;
- expressions, loops, conditionals, attributes, filters e engines genericas sao proibidos;
- string/date/time recebem formatters explicitos para `pt_BR`;
- language e `restricted-components-v1` sao exatas, sem fallback;
- Unicode NFC, controles, 20 linhas, 1024 caracteres por parameter e 4096 totais sao validados;
- template content fingerprint e apenas validado; rendered fingerprint segue pendente para Domain 13U;
- conteudo sensivel fica fora de `repr`, exceptions e logs;
- testes novos: `61 passed`; regressao direcionada: `339 passed`;
- suite normal completa: `2013 passed, 96 skipped`;
- suite PostgreSQL completa: `2109 passed`, zero skips;
- nenhuma migration, model, component builder ou integracao ao pipeline;
- producao permanece nao autorizada.

Proxima etapa: `Domain 13U - ProviderTemplateComponentBuilder foundation`.

## 2026-08-06 - Domain 13U - ProviderTemplateComponentBuilder foundation

- criado builder puro para converter `RenderedTemplate` em components provider-agnostic;
- criada identity frozen com apenas bindings internos/provider-facing necessarios;
- v1 aceita header textual opcional e body obrigatorio; buttons sao proibidos;
- ordem, positions, type `text`, NFC, controles, linhas e limites sao fail-closed;
- calculado rendered fingerprint SHA-256 sobre JSON canonico compacto UTF-8;
- material canonico exclui IDs internos, destination, account, route, credentials e retry;
- PII, component values, template IDs e fingerprints nao aparecem em repr/errors/logs;
- nenhum model, migration, provider payload, outbox ou integracao funcional;
- Alembic permanece em `0017_template_rendering_provider_component_schema_foundation`;
- testes novos: `78 passed`; regressao direcionada: `533 passed`;
- suite normal completa: `2091 passed, 96 skipped`;
- suite PostgreSQL completa: `2187 passed`, zero skips;
- producao permanece nao autorizada.

Proxima etapa: `Domain 13V - Rendering and provider component integration safety`.

## Domain 13V — Rendering and provider component integration safety

- criado `DeliveryTemplateRenderingPipeline` com composição explícita e sem efeitos externos;
- context, snapshot e outbox recebem os bindings de rendering já existentes no schema 0017;
- `AlreadyPrepared` compara components/fingerprint e não re-renderiza;
- rollback externo remove integralmente outbox/components não commitados;
- nenhum model ou migration criado; Alembic permanece `0017`;
- testes locais direcionados: `220 passed`; compatibilidade: `55 passed`;
- suíte normal: `2110 passed, 100 skipped`;
- PostgreSQL novo: `4 passed` duas vezes; PostgreSQL específico: `100 passed`;
- suíte PostgreSQL completa: `2210 passed`, zero skips;
- produção não autorizada.

Próxima etapa recomendada: `Domain 13W — Destination and provider capability guards design`,
exclusivamente documental e não iniciada.

## 2026-08-20 — Domain 14D — Send-time dispatch claim and decision schema foundation

- criada migration reversível `0018_send_time_dispatch_claim_decision_schema_foundation`;
- criado `OutboundDispatchAttempt` como histórico tenant-scoped por outbox;
- claim de dispatch recebeu owner/token/lease próprios, sem reutilizar preparation;
- attempt e provider request identity são únicas e estáveis;
- decisão send-time guarda somente reason codes e timestamps sanitizados;
- provider outcome diferencia `not_started`, `in_flight`, `accepted`, `rejected`
  e `unknown`;
- índice parcial bloqueia segundo claim enquanto houver attempt `active` ou `lost`;
- `unknown`/`in_flight` não pode ser liberado para resend cego;
- legado permanece sem attempts e sem backfill semântico;
- testes locais direcionados: `30 passed`; PostgreSQL direcionado: `22 passed`;
- suíte normal: `2424 passed, 109 skipped`;
- suíte PostgreSQL: `2533 passed`, zero skips;
- Alembic: `0018_send_time_dispatch_claim_decision_schema_foundation (head)`;
- nenhum service, dispatcher, provider, HTTP, callback ou produção foi criado;
- próxima etapa: `Domain 14E — Send-time evidence loaders foundation`.

## 2026-10-12 - Inbound A4 - Inbound processing claim schema foundation

- criada migration reversível `0020_inbound_processing_claim_schema_foundation`;
- adicionados a `InboundEvent` owner, token, lease, fence, last attempt, max
  attempts e processing version;
- todos os campos são nullable, sem defaults e sem backfill semântico;
- all-null `0019` permanece válido; bundles inicializados parciais falham fechado;
- índices de seleção e lease são workspace/environment-scoped;
- referências legadas de testes ao antigo `head` foram alinhadas a `0020`;
- testes focados SQLite/model/migration: `65 passed`;
- testes focados PostgreSQL inbound: `20 passed`;
- suíte normal: `2599 passed, 153 skipped`;
- suíte PostgreSQL: `2752 passed`, zero skips;
- nenhum service, worker, endpoint, provider, HTTP, IA ou produção.

Commit planejado: `Add inbound processing claim schema foundation`.
Próxima etapa: `Inbound A5 - InboundProcessingClaimService foundation`.
Domain 14L permanece preservada e não iniciada.
