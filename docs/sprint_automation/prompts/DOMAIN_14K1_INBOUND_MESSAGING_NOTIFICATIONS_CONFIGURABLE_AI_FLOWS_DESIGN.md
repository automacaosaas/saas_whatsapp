# Domain 14K.1 — Inbound Messaging, Notifications & Configurable AI Flows Design

## Natureza

Sprint exclusivamente documental. Não alterar Python, testes, models,
migrations, schema, configuração ou comportamento funcional. Não iniciar a
Domain 14L.

## Objetivo

Desenhar a expansão do produto para uma plataforma empresarial de mensagens
bidirecionais, Inbox, notificações, SLA, departamentos, serviços e automação
configurável por IA, preservando integralmente o pipeline seguro de saída.

Base obrigatória:

```text
commit: dcd96b4b543539a38cd43b4f707c06f569f07045
Alembic: 0018_send_time_dispatch_claim_decision_schema_foundation (head)
normal: 2534 passed, 133 skipped
PostgreSQL: 2667 passed, 0 skipped
produção: não autorizada
```

## Documentos

Criar:

- `docs/INBOUND_MESSAGING_AND_CONFIGURABLE_AI_FLOWS_DESIGN.md`;
- `docs/INBOUND_MESSAGING_AND_AI_FLOWS_ROADMAP.md`.

Atualizar somente os documentos relacionados da allowlist. Não alterar
`docs/PROJECT_MAP.md`, que possui encoding legado e exige reparo separado.

## Messaging core e Inbox

Definir contratos conceituais tenant-scoped para inbound event/message,
conversation, participants, assignment, status e processing state. Reconciliar
com `MessageLog`, `Workspace`, `WorkspaceMember`, `Contact`, `Event`,
`NotificationRecipient` e `OutboundMessage` existentes sem tratá-los como
equivalentes quando não forem.

Fechar deduplicação, persistência durável, at-least-once, ordenação, mensagens
fora de ordem, crash recovery, anexos futuros, retenção/LGPD e a separação entre
recebimento externo, persistência e processamento posterior. Falha da IA nunca
pode apagar ou ocultar mensagem já persistida.

Definir Inbox, leitura, atribuição, primeira resposta válida, resposta humana,
resolução, encerramento, transferências e auditoria. Uma saudação automática não
cumpre SLA humano nem torna a conversa atendida.

## Notificações e SLA

Definir intenção persistente, destinatários, preferências, canais, prioridade,
delivery state, leitura, acknowledgment, escalation, deduplicação, retry,
auditoria e reconciliação. Diferenciar a entidade futura de notificação interna
do `NotificationRecipient` atual, que representa destinatário de evento.

Definir SLA versionado por workspace/departamento/serviço, calendário, timezone,
feriados e métricas separadas para primeira resposta humana, primeira resposta
válida, resolução e inatividade.

## Configuração de IA e roteamento

Definir Department, BusinessService, FlowDefinition, FlowPolicy, FlowVersion,
FlowAssignment, FlowExecution e AutomationPermission como conceitos futuros.

Fechar os modos:

```text
0 humano
1 IA básica
2 IA assistida
3 IA automática controlada
```

Configuração ausente, inválida, vencida ou inconsistente deve resultar em modo
humano. A IA não concede permissões a si própria. Roteamento, transferência,
ownership, handoff e fencing devem ser determinísticos; classificação incerta
vai para triagem humana.

## AI Orchestrator e Workflow Engine

Separar interpretação/proposta de execução determinística. Saída de modelo não
é autorização. O Workflow Engine valida política, permissão, estado,
idempotência, integração e auditoria. Evitar serviço central monolítico.

## Financeiro e fiscal

Desenhar apenas contratos futuros. Comprovante ou texto do cliente não confirma
liquidação. Fontes financeiras/fiscais autoritativas, aprovação, idempotência,
reconciliação e auditoria devem preceder efeitos. Separar consulta, rascunho,
emissão, correção, cancelamento, conciliação e baixa administrativa.

## Pipeline existente

Toda futura resposta deve ingressar no pipeline oficial e continuar sujeita a
eligibility, guards, preparation, snapshot, outbox, send-time revalidation e
provider invocation boundary. Diferenciar reminder, operational notification e
service reply sem presumir políticas idênticas.

## Gaps e roadmap

Classificar requisito de persistência, possível reutilização, lacuna contratual,
lacuna operacional, bloqueio arquitetural e integração futura. Nenhuma migration
nesta sprint. Gaps inbound não bloqueiam automaticamente a retomada da 14L.

Propor fases independentes A–I para inbound, conversations, notifications/SLA,
departments/router, AI policies, human handoff, AI orchestrator, workflow engine
e contratos financeiros/fiscais. Manter a trilha de dispatch em paralelo e
recomendar quando retomar a 14L.

## Segurança

- isolamento workspace em toda entidade e operação;
- RBAC separado para Inbox, configuração, aprovação e execução;
- políticas versionadas e revogação fail-closed;
- nenhuma PII, dado financeiro/fiscal, credential ou payload bruto em logs;
- nenhuma integração real, provider, HTTP, webhook novo, IA ou produção;
- nenhum secret ou URL autenticada.

## Critérios de aceite

- somente Markdown da allowlist;
- design principal cobre os 30 tópicos requeridos;
- roadmap incremental com dependências e paralelismo;
- estados, DTOs conceituais, falhas, concorrência e schema gaps fechados;
- novos conceitos separados dos contratos já implementados;
- Domain 14L permanece em espera, não cancelada;
- nenhuma migration, model, service, test, API, provider ou envio;
- suítes existentes verdes e Alembic em 0018;
- produção continua não autorizada.

Mensagem de commit documental recomendada:

```text
Document inbound messaging and configurable AI flows
```
