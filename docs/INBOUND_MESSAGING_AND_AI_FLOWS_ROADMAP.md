# Inbound Messaging and AI Flows Roadmap

## Checkpoint Inbound A4

- fundação persistente de ownership/fencing concluída em `InboundEvent`;
- migration `0020_inbound_processing_claim_schema_foundation` reversível, sem
  defaults ou backfill semântico;
- compatibilidade all-null preservada e bundles inicializados parciais rejeitados;
- índices de seleção e lease são tenant/environment-scoped;
- suíte normal `2599 passed, 153 skipped`; PostgreSQL `2752 passed, 0 skipped`;
- próxima sprint inbound: **Inbound A5 — InboundProcessingClaimService foundation**;
- depois: A6 PostgreSQL concurrency/safety;
- Domain 14L permanece independente e não iniciada;
- produção não autorizada.

## Checkpoint Inbound A3

- claim canônico definido sobre `InboundEvent`, nunca sobre `MessageLog`;
- identity completa combina workspace, environment, event, owner, token e fence;
- lease usa database time e reclaim sempre gera token/fence novos;
- claim não promete exactly-once; efeitos futuros são idempotentes e
  reconciliáveis;
- falhas transitórias usam backoff; poison events terminam em revisão ou
  dead-letter;
- schema gap bloqueador: sim, porque `0019` não possui ownership/fencing;
- próxima sprint inbound: **Inbound A4 — processing claim schema foundation**;
- depois: A5 service foundation e A6 PostgreSQL concurrency/safety;
- Domain 14L permanece independente e não iniciada;
- produção não autorizada.

## Checkpoint Inbound A2

- Fase A2 concluída com services database-only para evento e mensagem;
- persistência é tenant/environment-scoped, idempotente e fail-closed;
- o mesmo ID externo com dados equivalentes reutiliza o registro canônico;
- divergência de payload ou associação falha com reason code sanitizado;
- caller permanece responsável por commit/rollback e rollback não deixa linha
  parcial;
- concorrência PostgreSQL prova um único registro por identidade;
- nenhuma migration, API, Inbox, notificação, IA, provider ou envio;
- próxima sprint inbound: **Inbound A3 — Inbound processing claim design**;
- Domain 14L continua independente e não foi iniciada;
- validação: `2575 passed, 144 skipped`; PostgreSQL `2719 passed, 0 skipped`;
- Alembic `0019`; produção não autorizada.

## Checkpoint Inbound A1

- Fase A1 concluída com `InboundEvent` e `InboundMessage` tenant-scoped;
- migration `0019_inbound_event_message_schema_foundation` aplicada;
- identidade externa e deduplicação são reforçadas por constraints do banco;
- mensagem recebida continua diferente de mensagem lida ou atendida;
- `Conversation`, Inbox, notification/SLA, IA e endpoint inbound permanecem
  pendentes;
- próxima sprint inbound: **Inbound A2 — Inbound persistence services
  foundation**;
- Domain 14L continua independente e não foi iniciada;
- validação: `2559 passed, 139 skipped`; PostgreSQL `2698 passed, 0 skipped`;
- produção não autorizada.

## Objetivo

Organizar a expansão em fases pequenas, testáveis e independentes, sem misturar
a nova plataforma de atendimento com a trilha de segurança do dispatcher.

## Trilhas paralelas

```text
Trilha outbound existente
14L concurrency/safety da provider invocation boundary
-> outcome recorder
-> integration safety
-> somente depois provider adapter design

Trilha inbound nova
A inbound foundation
-> B conversations/inbox
-> C notifications/SLA
-> D departments/router
-> E configurable AI policies
-> F human handoff
-> G AI orchestrator
-> H workflow engine
-> I financial/fiscal contracts
```

As trilhas compartilham `Workspace`, `Contact` e o pipeline outbound, mas não
devem compartilhar claims, leases ou estados operacionais por conveniência.

## Recomendação de sequência

1. **Inbound A4 — Inbound processing claim schema foundation** — concluída.
2. Executar **Inbound A5 — InboundProcessingClaimService foundation**.
3. Implementar depois A6 concurrency/safety.
4. Manter **Domain 14L** preservada como trilha outbound independente.
5. Não iniciar endpoint, IA, Inbox, financeiro ou fiscal antes dos respectivos
   contratos e gates.

## Fase A — Inbound foundation

Objetivo: persistir eventos e mensagens de forma tenant-scoped e idempotente.

Sprints sugeridas:

- A1: schema de `InboundEvent` e `InboundMessage`;
- A2: repositories/services database-only;
- A3: processing claim design;
- A4: processing claim schema foundation;
- A5: processing claim service foundation;
- A6: processing claim PostgreSQL concurrency/safety;
- A7: endpoint authenticity/account-resolution design;
- A8: endpoint mock/local integration safety, ainda sem tráfego real.

Critérios: persistência antes do processamento, unique key confiável, retry
at-least-once, crash recovery, nenhuma dependência de IA.

## Fase B — Conversations e Inbox

Objetivo: agregar mensagens e expor projeções rastreáveis.

Sprints sugeridas:

- B1: Conversation/Participant design e schema;
- B2: materialização idempotente e ordering;
- B3: read cursor e Inbox query foundation;
- B4: assignment/history e concorrência PostgreSQL;
- B5: API/UI contracts, sem acoplar provider.

Dependência: Fase A estável.

## Fase C — Notifications e SLA

Objetivo: tornar pendências observáveis sem depender de abrir a Inbox.

Sprints sugeridas:

- C1: notification intent/target/delivery design;
- C2: schema e idempotency foundation;
- C3: in-app delivery/read/ack;
- C4: SLA policy/calendar/deadline design e schema;
- C5: scheduler/escalation safety e reconciliação.

Dependência: Conversation e assignment mínimos. Pode avançar em paralelo ao
enriquecimento da Inbox depois de B2.

## Fase D — Departments e Flow Router

Objetivo: rotear deterministicamente por organização e serviço.

Sprints sugeridas:

- D1: Department, membership, queue e BusinessService design;
- D2: schema/RBAC foundation;
- D3: deterministic FlowRouter foundation;
- D4: transfer/accept/reject concurrency safety;
- D5: business hours/fallback integration.

Dependências: B4 e contrato inicial de SLA.

## Fase E — Configurable AI Policies

Objetivo: versionar autonomia por serviço com default humano.

Sprints sugeridas:

- E1: FlowDefinition/FlowPolicy/FlowVersion design;
- E2: schema e publicação imutável;
- E3: permission/capability evaluator;
- E4: policy freshness, revoke e kill-switch safety.

Dependências: D2 e RBAC por capability.

## Fase F — Human Handoff

Objetivo: impedir respostas simultâneas e ações automáticas stale.

Sprints sugeridas:

- F1: ConversationControl/ownership design;
- F2: generation fence e schema;
- F3: acquire/handoff/release service;
- F4: PostgreSQL concurrency and stale-action safety;
- F5: suppression de ações pendentes.

Dependências: B4 e E2.

## Fase G — AI Orchestrator

Objetivo: interpretar e propor sem executar efeitos livremente.

Sprints sugeridas:

- G1: structured proposal/evidence contracts;
- G2: provider-neutral orchestration boundary;
- G3: failure/fallback/human-review integration;
- G4: evaluation, audit e PII safety.

Dependências: E3 e F4. Nenhuma tool externa antes dos gates do Workflow Engine.

## Fase H — Workflow Engine

Objetivo: autorizar e executar comandos determinísticos e idempotentes.

Sprints sugeridas:

- H1: command/approval/execution design;
- H2: schema e audit foundation;
- H3: permission/freshness/idempotency guard;
- H4: worker claim e concurrency safety;
- H5: adapter boundary e unknown outcome reconciliation.

Dependências: E4, F4 e G1.

## Fase I — Financial/Fiscal Integration Contracts

Objetivo: preparar contratos sem integração real prematura.

Sprints sugeridas:

- I1: financial authoritative evidence and reconciliation design;
- I2: fiscal operation taxonomy and approval design;
- I3: segregation-of-duties and sensitive-data safety;
- I4: sandbox adapter contract, após revisão jurídica/operacional;
- I5: integração controlada somente com autorização específica.

Dependências: Workflow Engine completo, RBAC forte, audit e reconciliation.

## Dependências críticas

| Capacidade | Depende de | Não deve esperar por |
|---|---|---|
| 14L outbound | checkpoint 14K | schema inbound |
| Inbound A1 | design 14K.1 | provider adapter outbound |
| Inbox | eventos/mensagens duráveis | IA |
| Notification/SLA | conversation mínima | financeiro/fiscal |
| Router | departments/services | modelo de IA real |
| AI policy | RBAC/versioning | provider externo |
| Handoff | ownership/generation | Workflow Engine completo |
| AI Orchestrator | policies + handoff | integrações financeiras |
| Workflow Engine | permissions + audit | UI completa |
| Financeiro/fiscal | workflow + approval + reconciliation | nenhum atalho |

## Gates permanentes

- nenhuma entidade sem `workspace_id` e queries tenant-scoped;
- nenhum efeito sem idempotency key e audit trail;
- nenhuma IA autorizando a si própria;
- nenhuma mensagem outbound fora do pipeline oficial;
- nenhuma transação de banco aberta durante rede externa;
- nenhum retry cego após outcome desconhecido;
- nenhum secret, PII ou payload bruto em logs;
- produção e tráfego real sempre exigem autorização separada.

## Estado após Domain 14K.1

- design: concluído;
- implementação inbound: não iniciada;
- Domain 14L: em espera até esta revisão, recomendada para retomada;
- primeira implementação inbound: `Inbound A1`;
- migrations novas: nenhuma;
- validação: `2534 passed, 133 skipped`; PostgreSQL `2667 passed, 0 skipped`;
- Alembic: `0018_send_time_dispatch_claim_decision_schema_foundation (head)`;
- produção: não autorizada.
