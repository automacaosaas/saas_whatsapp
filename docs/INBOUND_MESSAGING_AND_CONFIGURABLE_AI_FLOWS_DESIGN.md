# Inbound Messaging, Notifications & Configurable AI Flows Design

### Checkpoint Inbound A4

- migration `0020_inbound_processing_claim_schema_foundation` criada;
- `InboundEvent` recebeu campos nullable para owner, token, lease, fence,
  histórico/limite de tentativa e versão;
- linhas `0019` permanecem all-null, sem inferência ou backfill;
- bundles novos parciais falham fechado e índices são workspace/environment-scoped;
- `InboundMessage`, persistence services A2 e distinção recebida/lida/atendida
  permanecem inalterados;
- nenhum claim service, worker, endpoint, provider, HTTP, IA ou notificação foi
  implementado;
- validação: `2599 passed, 153 skipped`; PostgreSQL `2752 passed, 0 skipped`;
- Alembic: `0020_inbound_processing_claim_schema_foundation (head)`;
- próxima sprint: **Inbound A5 — InboundProcessingClaimService foundation**;
- Domain 14L permanece preservada; produção não autorizada.

### Checkpoint Inbound A3

- `InboundEvent` foi definido como unidade canônica do claim de processamento;
- claim inbound permanece separado dos claims de preparation e dispatch;
- contrato exige owner, token, lease, database time e fence monotônico;
- processamento é at-least-once; efeitos futuros exigem idempotency key própria;
- PostgreSQL deverá usar `FOR UPDATE SKIP LOCKED`; SQLite é single-worker;
- crash, reclaim, retries, poison event e ordering foram fechados no design;
- recebida/persistida continua diferente de processada, lida ou atendida;
- o schema `0019` não possui ownership/fencing suficiente;
- **schema gap bloqueador: sim**;
- próxima sprint: **Inbound A4 — inbound processing claim schema foundation**;
- nenhum código, migration, teste, endpoint, provider ou produção nesta sprint;
- documento canônico: `docs/INBOUND_PROCESSING_CLAIM_DESIGN.md`.

## 1. Visão do produto

Este documento define a expansão futura do `saas_whatsapp` de um sistema de
lembretes e entrega segura para uma plataforma empresarial de atendimento
bidirecional. Cada workspace poderá receber mensagens, organizar conversas,
notificar responsáveis, controlar SLA e escolher o grau de automação permitido
por serviço.

O desenho original não implementava essas capacidades. A Inbound A1 passou a
implementar somente a fundação persistente de `InboundEvent` e
`InboundMessage`; conversas, Inbox, notificações, IA e integrações continuam
como contratos futuros.

Princípio central:

```text
mensagem recebida e persistida
!= mensagem processada
!= mensagem lida
!= mensagem atendida
!= conversa resolvida
```

Falha de IA, roteamento ou notificação nunca pode apagar, ocultar ou marcar como
atendida uma mensagem inbound já persistida.

### Checkpoint Inbound A1

- `InboundEvent` persiste o envelope minimizado antes do processamento;
- `InboundMessage` materializa a identidade confiável da mensagem sem criar
  `Conversation` prematura;
- deduplicação usa workspace, environment, provider, account e ID externo;
- FK composta impede associação entre mensagem e evento de escopos distintos;
- `MessageLog` permanece legado e independente;
- não existem campos de leitura ou atendimento nas novas tabelas;
- migration atual: `0019_inbound_event_message_schema_foundation`;
- validação: `2559 passed, 139 skipped`; PostgreSQL `2698 passed, 0 skipped`;
- nenhum webhook, service, provider, HTTP, IA ou produção foi habilitado.

### Checkpoint Inbound A2

- `InboundEventPersistenceService` persiste eventos validados por identidade
  externa confiável e retorna `created` ou `existing`;
- `InboundMessagePersistenceService` exige o evento no mesmo
  workspace/environment/provider/account antes de materializar a mensagem;
- reentrega idêntica preserva o primeiro `received_at`; reutilização da mesma
  identidade com conteúdo imutável divergente falha fechado;
- escritas concorrentes usam unique constraint e `ON CONFLICT DO NOTHING`, com
  reconciliação do registro canônico;
- DTOs e resultados são imutáveis; identificadores externos, sender,
  referências e fingerprints ficam fora de `repr` e erros;
- os services nunca executam `commit` ou `rollback`; savepoints locais isolam
  falhas de persistência e o caller mantém a transação;
- reason codes: `invalid_request`, `workspace_not_found_or_not_visible`,
  `event_not_found_or_not_visible`, `event_identity_conflict`,
  `message_identity_conflict`, `persistence_rejected` e
  `unsupported_database`;
- recebida e persistida continua diferente de lida ou atendida;
- nenhuma migration, webhook, provider, HTTP, Inbox, notificação ou IA entrou;
- validação: `2575 passed, 144 skipped`; PostgreSQL `2719 passed, 0 skipped`;
- Alembic permanece em `0019_inbound_event_message_schema_foundation (head)`.

## 2. Escopo

Incluído no design:

- ingestão inbound confiável e idempotente;
- conversas, participantes, atribuições e Inbox;
- notificações internas e SLA;
- departamentos, serviços e políticas de automação;
- roteamento, ownership e handoff humano/IA;
- separação entre AI Orchestrator e Workflow Engine;
- contratos futuros financeiros e fiscais;
- integração segura com o pipeline outbound existente;
- multi-tenancy, RBAC, LGPD, auditoria e observabilidade;
- schema gaps e roadmap incremental.

Fora do escopo desta sprint:

- models, migrations, services, endpoints ou testes novos;
- webhook real, download de mídia, provider client ou HTTP;
- modelo de IA, prompt operacional ou execução de ferramentas;
- integração bancária, Pix, boleto, nota fiscal ou CRM real;
- dispatcher, provider adapter, envio real ou produção;
- Domain 14L, que permanece em espera e não foi cancelada.

## 3. Requisitos funcionais

1. Registrar eventos inbound autenticados no workspace correto.
2. Deduplicar reentregas sem perder evidência de recebimento.
3. Materializar mensagens e conversas por processamento assíncrono idempotente.
4. Exibir mensagens não lidas, sem responsável, atrasadas ou com falha.
5. Atribuir e transferir conversas com histórico e fencing.
6. Persistir intenções de notificação e acompanhar entrega/leitura.
7. Calcular SLA por política versionada, calendário e timezone.
8. Configurar departamentos, serviços e modo de autonomia da IA.
9. Encaminhar classificação incerta para triagem humana.
10. Separar proposta da IA de autorização e execução determinística.
11. Fazer respostas futuras entrarem no pipeline outbound oficial.
12. Manter trilha de auditoria para decisão, aprovação e efeito externo.

## 4. Requisitos não funcionais

- isolamento obrigatório por `workspace_id` e `environment`;
- entrega de processamento interno at-least-once com efeitos idempotentes;
- deduplicação apoiada por constraints, não apenas por consulta prévia;
- database time para deadlines, leases e transições concorrentes;
- fail-closed para política ausente, inválida, vencida ou inconsistente;
- nenhuma chamada externa dentro de transação de persistência inbound;
- nenhuma dependência síncrona de IA para aceitar mensagem já recebida;
- observabilidade sem payload, destination, credencial ou PII desnecessária;
- recuperação após crash e reconciliação explícita de estados desconhecidos;
- retenção, minimização, acesso e exclusão compatíveis com LGPD;
- evolução por migrations pequenas, reversíveis e com compatibilidade legada.

## 5. Contratos existentes e reconciliação

| Contrato existente | Pode ser reutilizado | Limite para o novo domínio |
|---|---|---|
| `Workspace` | raiz tenant-scoped | não modela departamentos, serviços ou calendário |
| `WorkspaceMember` | identidade e vínculo inicial | roles atuais não cobrem RBAC departamental/financeiro |
| `Contact` | pessoa conhecida dentro do workspace | telefone único não representa toda identidade multicanal |
| `MessageLog` | compatibilidade e diagnóstico legado | não possui workspace, conversation, ordering nem processing lifecycle |
| `Event` | compromisso ou fato agendado | não representa conversa nem mensagem inbound |
| `NotificationRecipient` | destinatário de comunicação de um `Event` | não é notificação interna de Inbox nem preferência de usuário |
| `OutboundMessage` | sink durável do pipeline de saída | não é histórico bidirecional nem autorização de resposta |
| guards e preparation | segurança de toda futura saída | não recebem texto livre diretamente do Orchestrator |
| dispatch attempt/boundary | fencing imediatamente antes da futura rede | não deve ser reutilizado como claim de conversa |

Decisão: `MessageLog` permanece legado. A plataforma inbound requer entidades
próprias, tenant-scoped e normalizadas. Não haverá migração semântica automática
de logs antigos para conversas.

## 6. Arquitetura de componentes

```mermaid
flowchart TD
    P[Provider inbound endpoint] --> A[Authenticity and account resolver]
    A --> E[InboundEvent durable inbox]
    E --> Q[Inbound processing worker]
    Q --> M[InboundMessage]
    Q --> C[Conversation aggregate]
    C --> R[Deterministic Flow Router]
    C --> N[Notification intent and SLA]
    R --> H[Human Inbox]
    R --> O[AI Orchestrator]
    O --> W[Structured proposal]
    W --> X[Workflow Engine]
    H --> Y[Reply command]
    X --> Y
    Y --> G[Existing outbound eligibility and guards]
    G --> B[Preparation, snapshot and outbox]
    B --> S[Send-time revalidation and invocation boundary]
```

O endpoint inbound termina após persistir com segurança o evento aceito conforme
o contrato real do provider. Materialização de mensagem, IA, roteamento,
notificação e SLA ocorrem depois e podem ser repetidos idempotentemente.

## 7. Fluxo inbound

```text
request recebida
-> limite de tamanho e content type
-> autenticidade/assinatura
-> provider account -> workspace/environment
-> normalização mínima do envelope
-> INSERT InboundEvent por chave única
-> confirmação conforme contrato do provider
-> worker reclama evento persistido
-> resolve identidade/conversa
-> INSERT InboundMessage idempotente
-> atualiza projeções da Conversation por versão
-> cria notification/SLA intents
-> roteia para humano ou política autorizada
```

O sistema distingue:

- `external_not_received`: nada confiável chegou ao endpoint; não há garantia de
  entrega possível;
- `received_not_persisted`: request chegou, mas a transação durável falhou; a
  resposta deve permitir reentrega conforme contrato do provider;
- `persisted_not_processed`: evento está seguro e pode ser retomado pelo worker;
- `processed_with_failure`: mensagem/conversa existe, mas alguma etapa posterior
  falhou e exige retry ou intervenção.

## 8. `InboundEvent`

Envelope imutável de recebimento, antes da interpretação de negócio.

Campos conceituais mínimos:

- `id`, `workspace_id`, `environment`;
- `provider`, `provider_account_reference`, `provider_event_id`;
- `event_kind`, `schema_version`, `authenticity_result`;
- `received_at`, `provider_occurred_at` opcional;
- `payload_reference` protegido ou payload minimizado;
- `processing_state`, `attempt_count`, `next_attempt_at`;
- `claimed_by`, `claim_token`, `claim_expires_at` futuros;
- `processed_at`, `last_failure_code`, timestamps.

Chave de deduplicação recomendada:

```text
(workspace_id, environment, provider, provider_account_reference,
 provider_event_id)
```

Ausência de identificador confiável não autoriza deduplicação por hash frágil de
texto. O evento deve ficar `indeterminate/quarantined` ou seguir contrato
específico revisado do provider.

## 9. `InboundMessage`

Mensagem de domínio materializada a partir de um `InboundEvent`.

Campos conceituais:

- `workspace_id`, `conversation_id`, `inbound_event_id`;
- `provider_message_id`, `channel`, `sender_identity_id`;
- `message_type`, `provider_occurred_at`, `received_at`;
- `ordering_key`, `provider_sequence` opcional;
- `content_reference` protegido, `content_fingerprint` e metadata minimizada;
- `processing_state`, `processing_version`, `processed_at`;
- `reply_to_message_id` opcional e timestamps.

Uma mensagem fora de ordem é persistida e associada à conversa. Projeções usam
ordem determinística por sequência confiável quando disponível e, como fallback,
por `(provider_occurred_at, received_at, id)`. O histórico original não é
reescrito para simular ordem perfeita.

## 10. `Conversation`, participantes e identidade

`Conversation` é o agregado de atendimento, não um simples agrupamento de logs.

Campos conceituais:

- `workspace_id`, `environment`, `channel`, `provider_account_reference`;
- `external_thread_key` ou identidade de contato normalizada;
- `contact_id` opcional, `lifecycle_status`, `attention_state`;
- `control_mode`, `control_generation`, `policy_version_id`;
- `current_department_id`, `current_service_id`;
- `last_inbound_at`, `last_valid_response_at`, `resolved_at`, `closed_at`;
- `version`, timestamps.

`ConversationParticipant` representa cliente, contato, membro, bot autorizado ou
integração. Um participante não recebe permissão apenas por existir.

Para canais futuros, poderá ser necessário `ContactChannelIdentity`, separado de
`Contact.phone`, com `(workspace, channel, normalized_identity, version)`.

## 11. Estados da conversa

Evita-se um enum único combinando conceitos ortogonais.

| Dimensão | Estados conceituais |
|---|---|
| lifecycle | `open`, `resolved`, `closed` |
| attention | `new`, `unread`, `awaiting_triage`, `awaiting_response`, `awaiting_external`, `none` |
| control | `unassigned`, `human`, `ai_basic`, `ai_assisted`, `ai_controlled`, `handoff` |
| assignment | `unassigned`, `offered`, `accepted`, `transferring`, `rejected`, `released` |
| SLA | `not_started`, `on_track`, `warning`, `breached`, `paused`, `completed` |
| processing | `pending`, `processing`, `processed`, `retryable_failed`, `manual_review`, `dead_letter` |

Views como “Em atendimento humano”, “Transferida” ou “Atrasada” são projeções
dessas dimensões. Isso impede uma saudação automática de apagar `unread`, cumprir
SLA humano ou resolver a conversa.

Transições de lifecycle exigem compare-and-set por `version`. Reabrir conversa
fechada cria transição auditada; não sobrescreve o histórico.

## 12. Inbox e responsabilidades

A Inbox deve oferecer projeções tenant-scoped para:

- novas e não lidas por membro;
- sem departamento, fila ou responsável;
- aguardando triagem ou resposta humana;
- transferidas ainda não aceitas;
- processamento com falha ou intervenção solicitada pela IA;
- SLA em warning/breached;
- aguardando ação externa;
- resolvidas e encerradas.

Leitura pertence a um cursor por membro (`ConversationReadCursor` conceitual),
não ao status global da mensagem. Atribuição não significa leitura. Leitura não
significa resposta. Resposta automática não significa resposta humana. Resolução
não equivale a encerramento.

Toda mudança relevante gera histórico append-only com ator, causa, versão antes
e depois, timestamp e correlation ID sanitizado.

## 13. Atribuição e transferência

`ConversationAssignment` conceitual registra:

- workspace/conversation;
- queue, department e member opcionais;
- state, assignment version e control generation;
- `offered_at`, `accepted_at`, `released_at`;
- ator, reason code e transferência de origem.

Dois atendentes concorrentes usam CAS/lock para aceitar a mesma oferta; somente
um vence. Transferência é `requested -> offered -> accepted` ou
`requested -> rejected/expired`, mantendo o responsável anterior até a política
definir troca segura. Departamento indisponível cai em fila geral ou triagem,
nunca em rota inventada pela IA.

## 14. Notificações internas

A notificação interna exige domínio separado de `NotificationRecipient`.

Entidades conceituais:

- `NotificationIntent`: fato durável que deve gerar alerta;
- `NotificationTarget`: membro, role, departamento ou supervisor resolvido;
- `NotificationDelivery`: tentativa por canal e seu estado;
- `NotificationPreference`: preferência versionada do usuário;
- `NotificationAcknowledgment`: leitura/ack explícito;
- `NotificationEscalation`: próximo nível e deadline.

Estados de delivery: `pending`, `claimed`, `delivered`, `failed_retryable`,
`failed_terminal`, `suppressed`, `unknown`. Estado `unknown` não equivale a não
entregue e exige reconciliação antes de retry quando houver risco de duplicidade.

Idempotência usa uma chave derivada do workspace, tipo do fato, agregado, versão
e alvo. Preferência pode suprimir canal, mas não apagar a intenção auditável nem
suprimir alertas obrigatórios de segurança sem política autorizada.

## 15. SLA

`SlaPolicyVersion` é tenant-scoped e pode ser atribuída a workspace,
departamento ou serviço, com precedência explícita. Inclui:

- timezone IANA e calendário comercial versionado;
- feriados/exceções configuradas;
- thresholds de warning, breach e escalation;
- eventos que iniciam, pausam, retomam e completam cada relógio;
- política fora do horário comercial;
- versão e vigência.

Relógios separados:

1. primeira resposta humana;
2. primeira resposta válida segundo política;
3. tempo até resolução;
4. tempo sem interação enquanto ação humana é esperada.

`ConversationSlaDeadline` persiste deadline e policy version usados. Recalcular
uma política nova não altera silenciosamente deadline antigo; uma migração de
política precisa ser explícita e auditada.

Saudação ou acknowledgment genérico pode confirmar recebimento, mas não completa
SLA humano nem mascara atraso.

## 16. Departamentos e serviços

`Department` representa estrutura organizacional, fila, horário e supervisão.
`BusinessService` representa a capacidade oferecida: comercial, financeiro,
fiscal, suporte ou serviço customizado.

Ambos são tenant-scoped, versionados e desativáveis. Uma conversa pode estar em
um departamento e classificada para um serviço. O vínculo é explícito e não
inferido apenas por nome.

Gaps futuros incluem membership departamental, fila, calendário e autorização
por serviço. `WorkspaceMember.role` permanece identidade básica e não deve ser
expandido para concentrar todas as permissões.

## 17. Modos de autonomia da IA

| Modo | Capacidades permitidas | Capacidades proibidas por padrão |
|---|---|---|
| 0 — humano | registrar, rotear e notificar | conversar ou executar autonomamente |
| 1 — IA básica | saudar, classificar, FAQ e sugerir rota | mutação sensível, financeiro ou fiscal |
| 2 — IA assistida | coletar, estruturar, consultar e propor | executar sem aprovação/política |
| 3 — IA automática controlada | executar operações allowlisted por workflow determinístico | liberdade irrestrita ou autoelevação |

Política padrão:

```text
serviço não configurado
ou configuração inválida/expirada/inconsistente
-> modo 0 humano
```

`FlowPolicyVersion` registra modo, capabilities, tools allowlisted, aprovações,
limites, vigência e autor. Conversas conservam a versão aplicada; não herdam
permissões novas silenciosamente.

## 18. Flow Router

O `FlowRouter` é determinístico e recebe classificação estruturada, nunca texto
livre como autorização.

Contrato conceitual:

```text
route(
  workspace_id,
  conversation_id,
  classification,
  policy_version,
  evaluated_at
) -> routed | human_triage | blocked | indeterminate
```

Valida serviço ativo, departamento elegível, horário, fila, confidence policy,
capability e control generation. Classificação ambígua, configuração ausente ou
rota inconsistente resulta em `human_triage` ou `indeterminate`, não em ação
sensível.

## 19. Exclusividade e handoff humano

`ConversationControl` conceitual mantém `mode`, owner, generation, lease/version
e policy version. Toda ação automática captura `control_generation`.

```text
IA propõe/agenda ação na geração 7
humano assume e publica geração 8
ação atrasada da geração 7 -> stale -> suprimida
```

Transições permitidas exigem autorização e CAS:

- `unassigned -> human|ai_*`;
- `ai_* -> handoff -> human`;
- `human -> handoff -> ai_*` somente com política válida;
- transferência humana preserva fencing e histórico.

Ao humano assumir, ações automáticas pendentes são canceladas ou suprimidas por
fence. A IA nunca continua operação cancelada e não pode alterar sua própria
policy, ownership ou generation.

## 20. AI Orchestrator

Responsabilidades:

- classificar intenção e extrair dados estruturados;
- formular resposta permitida;
- produzir proposta de rota ou ação;
- solicitar esclarecimento ou aprovação;
- declarar confidence, evidence references e policy version.

Saída conceitual:

```text
AutomationProposal(
  workspace_id,
  conversation_id,
  control_generation,
  flow_policy_version_id,
  action_type,
  normalized_inputs,
  evidence_references,
  confidence,
  proposed_at,
  expires_at
)
```

O Orchestrator não acessa credenciais, não chama integrações livremente, não
concede permissão e não confirma efeito externo. Indisponibilidade da IA mantém
a mensagem persistida e direciona para retry controlado ou humano.

## 21. Workflow Engine

O Workflow Engine recebe proposta, não linguagem natural. Ele:

- carrega policy e permissions autoritativas;
- valida workspace, actor, control generation, versão e freshness;
- exige aprovação quando aplicável;
- cria comando idempotente;
- chama apenas adapters allowlisted;
- persiste known/unknown outcome e auditoria;
- produz resposta outbound somente após resultado confiável.

Contrato conceitual:

```text
validate(proposal, actor, evaluated_at)
-> approved | approval_required | blocked | indeterminate

execute(approved_command, idempotency_key)
-> succeeded | rejected | unknown
```

Nenhum adapter recebe autoridade para mudar policy, destinatário ou conteúdo
fora do comando aprovado.

## 22. Financeiro

Fluxo futuro para pagamento:

```text
mensagem -> intenção/proposta -> identificação de cliente/cobrança
-> consulta a fonte financeira autoritativa
-> conciliação de identidade, valor e liquidação
-> policy/aprovação -> comando idempotente de baixa
-> outcome persistido -> auditoria -> resposta pelo pipeline outbound
```

Comprovante, OCR ou “já paguei” são evidências apresentadas pelo cliente, não
prova de liquidação. Falha de integração resulta em `indeterminate`, nunca em
pagamento confirmado.

Consultas sem efeito e com dados minimizados podem ser automatizadas por policy.
Baixa administrativa, estorno, divergência, mudança de beneficiário ou valor e
operações irreversíveis exigem aprovação mais forte até validação jurídica e de
risco específica.

## 23. Fiscal

Operações distintas exigem capabilities e aprovações próprias:

- consultar documento/status;
- preparar rascunho;
- emitir;
- corrigir;
- cancelar;
- vincular cobrança;
- reconciliar pagamento;
- encaminhar à contabilidade.

“Dar baixa em nota fiscal” não é ação única. O tipo documental, legislação,
workspace, provider fiscal, certificado e policy determinam o fluxo. A IA pode
interpretar e propor; execução permanece determinística, autorizada, idempotente
quando aplicável e auditável.

## 24. Multi-tenancy e permissões

Toda query e constraint futura deve combinar workspace com o agregado. IDs
globais isolados nunca bastam para autorização.

Capacidades RBAC conceituais:

- `inbox.read`, `conversation.reply`, `conversation.assign`;
- `conversation.transfer`, `department.manage`;
- `flow_policy.read`, `flow_policy.change`;
- `automation.approve`, `automation.execute`;
- `finance.read`, `finance.approve`, `finance.execute`;
- `fiscal.read`, `fiscal.approve`, `fiscal.execute`;
- `audit.read` e `sla.manage`.

Roles owner/admin/supervisor/attendant são bundles administráveis; autorização
efetiva é por capability, departamento e serviço. Acesso à Inbox não concede
configuração de IA nem execução financeira.

## 25. Políticas versionadas

Cada mudança registra workspace, scope, actor, versão anterior/nova, razão,
vigência e timestamp. Política publicada é imutável; correções criam versão.

Revogação de consentimento, opt-out, kill switch, handoff humano ou redução de
autonomia invalida ações pendentes no próximo fence aplicável. Execuções já em
outcome desconhecido não são assumidas como canceladas; exigem reconciliação.

## 26. Compatibilidade com o pipeline de saída

Futuras respostas de atendimento geram um `ReplyCommand` sanitizado e entram no
pipeline oficial:

```text
ReplyCommand autorizado
-> purpose/policy mapping
-> DeliveryEligibilityService
-> DeliveryGuard
-> DestinationGuard
-> ProviderCapabilityGuard
-> rendering/snapshot
-> OutboundMessage
-> send-time revalidation
-> ProviderInvocationBoundaryService
```

Tipos como `reminder`, `operational_notification` e `service_reply` exigem
purpose e regras próprias. Janela de atendimento, template, consentimento e
opt-out são avaliados conforme contexto oficial do canal. Flow Router, IA e
Workflow Engine não podem escrever diretamente no provider nem contornar guards.

## 27. Concorrência, idempotência e recuperação

- webhook repetido: unique key do `InboundEvent`, retorno idempotente;
- worker repetido: effects keyed por evento/mensagem/versão;
- atualização de conversa: optimistic version/CAS;
- claim de processamento: lease/token próprios, diferentes do dispatch claim;
- atribuição concorrente: um único accept por assignment version;
- handoff: control generation impede resposta atrasada;
- notification/SLA: dedup key por fato, versão e alvo;
- workflow: idempotency key por comando autorizado;
- outcome externo desconhecido: sem retry cego;
- rollback: caller controla transação; nenhum efeito externo dentro dela.

## 28. Contratos de falha, auditoria e observabilidade

| Falha | Estado persistido | Comportamento |
|---|---|---|
| webhook duplicado | evento já existente | sucesso idempotente, sem novo efeito |
| persistência inbound falha | nenhum ack definitivo interno | permitir reentrega conforme provider |
| evento não processado | `pending/retryable_failed` | retry com backoff e alerta de lag |
| IA indisponível | mensagem preservada | triagem humana ou retry controlado |
| router indisponível/incerto | `awaiting_triage` | fail-closed e notificação |
| conversa sem owner | `unassigned` | fila geral e escalation SLA |
| departamento offline | assignment não aceito | fallback policy ou triagem |
| notificação falha | delivery failed/unknown | retry ou reconciliação por canal |
| SLA vence | deadline `breached` | escalation idempotente |
| policy muda concorrentemente | version mismatch | invalidar proposta stale |
| integração financeira falha | outcome `indeterminate/unknown` | sem baixa e sem retry cego |
| efeito duplicado | mesma idempotency key | retornar resultado anterior |
| resultado externo não persiste | operação unresolved | reconciliar antes de repetir |

Métricas: inbound accepted/deduplicated, persistence failures, processing lag,
dead letters, open/unassigned conversations, oldest waiting age, SLA warning/
breach, notification backlog, AI fallback, handoff conflicts, stale proposals e
workflow unknown outcomes.

Logs usam IDs internos, reason codes e correlation IDs. Não incluem mensagem,
destination completa, nome, documento, dados financeiros/fiscais, token,
credential, raw provider payload ou conteúdo de resposta do modelo.

## 29. Segurança, LGPD e retenção

- minimização e finalidade por campo;
- conteúdo separado de metadata operacional quando viável;
- criptografia em trânsito e proteção adequada em repouso;
- masking em UI/log e autorização por necessidade;
- retention policy por categoria e contrato do workspace;
- legal hold separado de retenção ordinária;
- exportação/correção/exclusão com trilha auditável;
- anexos sujeitos a malware scan futuro, tamanho, MIME e storage isolado;
- nenhuma mídia baixada ou processada nesta sprint;
- secrets somente em secret store do ambiente futuro.

Exclusão de conteúdo não deve corromper auditoria: conservar reason codes,
timestamps e fingerprints não reversíveis apenas quando houver base legal.

## 30. DTOs/modelos futuros, schema gaps e decisões

### Possíveis entidades futuras

| Entidade | Classificação | Prioridade |
|---|---|---|
| `InboundEvent` | novo requisito de persistência | bloqueador da Fase A |
| `InboundMessage` | novo requisito de persistência | bloqueador da Fase A |
| `Conversation` | novo agregado | bloqueador da Fase B |
| `ConversationParticipant` | novo requisito | Fase B |
| `ConversationReadCursor` | novo requisito | Fase B |
| `ConversationAssignment/History` | novo requisito | Fases B/D |
| `Department/DepartmentMember` | novo requisito | Fase D |
| `BusinessService` | novo requisito | Fase D |
| `NotificationIntent/Target/Delivery` | novo requisito | Fase C |
| `SlaPolicyVersion/Deadline` | novo requisito | Fase C |
| `FlowDefinition/PolicyVersion/Assignment` | novo requisito | Fase E |
| `ConversationControl` | lacuna operacional persistente | Fase F |
| `AutomationProposal/Approval/Execution` | novo requisito | Fases G/H |
| `ContactChannelIdentity` | provável evolução de `Contact` | validar na Fase A |

### Classificação dos gaps

- **Bloqueio para implementar inbound:** sim. `MessageLog` não substitui
  `InboundEvent`, `InboundMessage` e suas chaves tenant-scoped.
- **Bloqueio para retomar Domain 14L:** não. O trabalho da boundary outbound é
  independente e deve continuar em sprint separada.
- **Lacuna de contrato:** políticas oficiais do provider inbound, mídia,
  janela/template para service reply e calendários de SLA precisam validação.
- **Lacuna operacional:** workers, filas, storage protegido, malware scan,
  observabilidade e reconciliação ainda não existem.
- **Integração futura:** IA, CRM, financeiro, fiscal e canais externos de
  notificação permanecem apenas contratos.

### Decisões aprovadas nesta sprint

1. Persistir inbound antes de processamento dependente de IA.
2. Separar evento recebido, mensagem, conversa e processamento.
3. Modelar estados ortogonais em vez de um enum de Inbox monolítico.
4. Separar notificação interna de `NotificationRecipient` de eventos.
5. Serviço sem policy válida opera em modo humano.
6. AI Orchestrator propõe; Workflow Engine autoriza e executa.
7. Ownership/generation fence impede IA e humano responderem simultaneamente.
8. Toda resposta futura reutiliza o pipeline outbound seguro.
9. Gaps inbound não bloqueiam a Domain 14L.

### Recomendações propostas

- retomar Domain 14L como próxima sprint da trilha outbound;
- iniciar depois, ou em trilha paralela isolada, **Inbound A1 — Inbound event and
  message schema foundation**;
- validar contrato oficial inbound do provider antes do endpoint real;
- introduzir RBAC por capability antes de modos 2/3;
- manter financeiro/fiscal fora até Workflow Engine e approval audit existirem.

### Hipóteses a validar

- se `Contact.phone` basta para a primeira versão WhatsApp inbound;
- como mapear provider account para workspace/environment;
- semântica oficial de ack/retry e ordering do provider;
- política de retenção por segmento e base legal;
- calendários, feriados e pausas de SLA;
- quais service replies exigem consentimento/template em cada contexto;
- limites legais e operacionais de automação financeira/fiscal.

### Questões e riscos ainda não resolvidos

- particionamento e custo de histórico em grande volume;
- busca full-text sem ampliar exposição de PII;
- multi-device/read cursors e presença de atendentes;
- callback e mídia fora de ordem;
- reconciliação de notification delivery e workflows unknown;
- política de reabertura e merge/split de conversas;
- segregação de funções em aprovações financeiras/fiscais;
- limites de confidence e avaliação contínua do AI Orchestrator.

Produção permanece não autorizada. Este documento não autoriza implementação
automática da próxima sprint.

Validação da sprint documental: suíte normal `2534 passed, 133 skipped`, suíte
PostgreSQL `2667 passed, 0 skipped` e Alembic
`0018_send_time_dispatch_claim_decision_schema_foundation (head)`.
