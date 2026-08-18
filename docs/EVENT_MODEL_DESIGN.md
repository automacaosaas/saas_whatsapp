# EVENT_MODEL_DESIGN

## 1. Objetivo do Event

`Event` sera a entidade central futura para compromissos, lembretes, consultas, tarefas e obrigacoes.

A frase central do dominio permanece:

> "Alguem cria um evento para alguem ser avisado."

O objetivo do `Event` e separar o compromisso em si das mensagens, regras de aviso, destinatarios e execucoes de envio. Hoje parte dessas responsabilidades esta concentrada em `Reminder`; no modelo futuro, `Event` deve representar o fato de negocio e outras entidades devem cuidar de quem recebe, quando recebe e como a entrega acontece.

## 2. Por que Event ainda nao deve substituir Reminder imediatamente

`Reminder` continua sendo o fluxo legado funcional e validado do MVP.

Ele ja esta integrado com:

- webhook;
- parser;
- `PendingReminder` e confirmacao;
- scheduler;
- outbox;
- retry/backoff;
- status callbacks;
- testes automatizados.

Substituir `Reminder` cedo demais aumentaria risco de quebrar o fluxo que ja funciona. A abordagem segura e criar `Event` em paralelo, validar o novo dominio e so depois decidir como aproximar ou migrar o fluxo legado.

A camada `ReminderEventCompatibilityService` ja permite enxergar um `Reminder` como uma visao event-like por meio de `LegacyEventView`, sem alterar banco, scheduler ou comportamento do usuario.

## 3. Tipos futuros de Event

Tipos minimos sugeridos:

- `personal_reminder`: lembrete pessoal do proprio usuario;
- `appointment`: consulta ou atendimento agendado;
- `follow_up`: retorno ou acompanhamento apos um evento anterior;
- `task`: tarefa operacional;
- `payment_due`: vencimento de pagamento, boleto ou cobranca;
- `medication`: medicamento, cuidado recorrente ou rotina de saude;
- `custom`: tipo generico configuravel.

Prioridade inicial recomendada:

1. `personal_reminder`;
2. `appointment`.

`personal_reminder` preserva compatibilidade com o MVP atual. `appointment` deve ser o primeiro tipo orientado ao nicho de clinicas, consultorios e negocios de atendimento agendado. Os demais tipos devem entrar apenas depois que `Event`, destinatarios e regras de aviso estiverem estaveis.

## 4. Status futuros de Event

Status minimos sugeridos:

- `draft`: evento ainda em preparacao ou aguardando dados obrigatorios;
- `scheduled`: evento validado e agendado;
- `awaiting_confirmation`: evento aguardando confirmacao de alguem;
- `confirmed`: evento confirmado pelo contato ou responsavel;
- `reschedule_requested`: contato pediu remarcacao;
- `cancelled`: evento cancelado;
- `completed`: evento concluido;
- `missed`: evento perdido, ignorado ou nao atendido;
- `failed`: falha operacional relevante.

Os status devem comecar simples. A primeira versao de `Event` nao deve tentar modelar todos os detalhes de entrega, resposta e escalonamento. Esses detalhes pertencem futuramente a `NotificationRecipient`, `ReminderRule`, `ReminderJob`, `OutboundMessage`, callbacks e logs.

## 5. Campos minimos futuros de Event

Proposta para a futura tabela `events`:

| Campo | Obrigatoriedade inicial | Observacao |
| --- | --- | --- |
| `id` | obrigatorio | chave primaria |
| `workspace_id` | obrigatorio | contexto operacional do evento |
| `created_by_user_id` | obrigatorio | usuario que criou ou iniciou o evento |
| `primary_contact_id` | opcional inicialmente | pessoa principal relacionada ao evento |
| `type` | obrigatorio | tipo do evento |
| `status` | obrigatorio | estado simples do evento |
| `title` | opcional | resumo curto exibivel |
| `description` | obrigatorio | descricao humana do evento |
| `starts_at` | obrigatorio para eventos agendados | inicio/data principal |
| `ends_at` | opcional | fim estimado quando aplicavel |
| `timezone` | obrigatorio | timezone usado na interpretacao local |
| `source_type` | opcional | origem externa ou legado, como `reminder` |
| `source_id` | opcional | id do registro de origem quando existir |
| `created_at` | obrigatorio | auditoria tecnica |
| `updated_at` | obrigatorio | auditoria tecnica |

Obrigatorios recomendados na primeira migration: `workspace_id`, `created_by_user_id`, `type`, `status`, `description`, `starts_at`, `timezone`, `created_at` e `updated_at`.

`primary_contact_id`, `title`, `ends_at`, `source_type` e `source_id` podem ser opcionais no inicio para permitir criacao paralela sem migrar todo o legado de uma vez.

## 6. Relacao com Workspace

`workspace_id` deve ser obrigatorio em `Event`, porque todo evento pertence a um contexto operacional.

Contextos esperados:

- pessoal;
- clinica;
- negocio;
- cuidador/familia.

Essa decisao evita eventos soltos e prepara isolamento multi-tenant. Para uso pessoal, o evento deve pertencer ao workspace pessoal do usuario. Para clinica, deve pertencer ao workspace da clinica.

## 7. Relacao com Contact

`primary_contact_id` representa a pessoa principal relacionada ao evento.

Exemplos:

- o proprio usuario em `personal_reminder`;
- paciente em `appointment`;
- cliente em `payment_due`;
- pessoa assistida em `medication`.

No inicio, `primary_contact_id` pode ser opcional para reduzir risco de acoplamento prematuro. Quando o fluxo de `Contact self` e contatos de clinica estiver consolidado, ele pode se tornar obrigatorio nos fluxos que exigem destinatario claro.

Multiplos destinatarios nao devem ficar diretamente em `Event`. Eles devem ser modelados futuramente por `NotificationRecipient`.

## 8. Relacao com Reminder legado

`Reminder` nao deve ser apagado agora.

O fluxo legado continua sendo a fonte real para lembretes pessoais atuais. Um `Reminder` pode ser representado como `LegacyEventView` pela camada `ReminderEventCompatibilityService`.

Opcoes futuras:

### Opcao A - Event paralelo

`Reminder` continua existindo e `Event` e usado apenas para novos fluxos.

Vantagem: menor risco operacional.

Desvantagem: convivencia mais longa entre dois modelos.

### Opcao B - Event como camada principal

Novos lembretes passam a criar `Event`, enquanto lembretes antigos continuam sendo lidos via compatibility layer.

Vantagem: aproxima o produto do modelo alvo.

Desvantagem: exige cuidado para nao quebrar webhook, parser, scheduler e outbox.

### Opcao C - Migracao gradual

Migrar `Reminder` para `Event` com backfill, testes fortes e estrategia de rollback.

Vantagem: reduz duplicidade estrutural no longo prazo.

Desvantagem: maior risco e maior custo de validacao.

Recomendacao atual: seguir com a Opcao A na primeira implementacao de `Event`. Criar `Event` em paralelo, sem conectar ao fluxo legado. Avaliar Opcao B somente depois de testes e documentacao de convivencia. Opcao C deve ficar para uma fase posterior.

## 9. Relacao com NotificationRecipient

`NotificationRecipient` definira quem deve ser avisado sobre um evento e em qual papel.

Exemplos de destinatarios:

- paciente;
- recepcao;
- cuidador;
- familiar;
- responsavel;
- o proprio usuario.

Essa entidade deve permitir multiplos destinatarios por evento sem inflar a tabela `events`. Ela tambem deve carregar papel, canal preferido, prioridade e regras de escalonamento quando o dominio amadurecer.

## 10. Relacao com ReminderRule

`ReminderRule` definira quando avisar.

Exemplos:

- 24 horas antes;
- 2 horas antes;
- no horario;
- apos nao resposta.

A regra deve ser separada do `Event` porque um mesmo evento pode ter varios avisos. A primeira versao pode suportar regra unica simples, mas o design deve permitir multiplas regras no futuro.

## 11. Relacao com ReminderJob e Outbox

`ReminderJob` sera a camada futura de agendamento executavel de avisos.

Responsabilidades esperadas:

- transformar uma `ReminderRule` em uma execucao concreta;
- controlar proxima tentativa;
- registrar estado operacional de envio;
- conectar com a outbox sem duplicar envio.

`OutboundMessage` e a outbox atual nao devem ser quebrados. A evolucao deve preservar:

- idempotencia por chave estavel;
- retry/backoff;
- recovery de `sending` preso;
- status callbacks;
- correlacao por `provider_message_id`.

Na primeira migration de `Event`, scheduler e outbox nao devem ser alterados.

## 12. Relacao com IA e CRM futuro

`Event` sera base para:

- automacoes em linguagem natural;
- regras criadas por IA;
- follow-ups;
- CRM operacional;
- historico de contato;
- escalonamentos.

A IA deve interpretar e planejar, mas nao enviar mensagens diretamente pela Meta. O envio real deve continuar passando pelo motor de automacao, outbox, provider e logs.

Nada de IA, CRM, campanhas ou painel deve ser implementado junto com a primeira fundacao de `Event`.

## 13. Riscos

Riscos principais:

- migrar `Reminder` cedo demais e quebrar o MVP atual;
- acoplar `Event` diretamente ao WhatsApp;
- criar tabela `events` grande demais na primeira migration;
- criar status complexos demais antes dos fluxos reais;
- quebrar scheduler, outbox, retry ou callbacks;
- implementar multi-tenant com isolamento fraco;
- tratar dados sensiveis de pacientes sem LGPD, consentimento e retencao definidos;
- permitir que IA crie automacoes erradas ou ambiguas sem revisao humana;
- misturar clinica, CRM e campanhas na mesma sprint da fundacao.

## 14. Decisoes recomendadas

Decisoes recomendadas para as proximas sprints:

- `Event` deve ser criado em paralelo;
- `workspace_id` deve ser obrigatorio em `Event`;
- `primary_contact_id` pode ser opcional no inicio ou obrigatorio por fluxo especifico;
- `Reminder` nao deve ser removido;
- `ReminderEventCompatibilityService` deve permanecer como ponte;
- scheduler e outbox nao devem ser alterados na primeira migration de `Event`;
- clinica completa nao deve ser implementada junto com `Event`;
- `Event` nao deve chamar WhatsApp diretamente;
- primeira migration deve ser pequena e reversivel;
- testes devem provar que o fluxo legado continua intacto.

## 15. Proxima sprint recomendada

Proxima sprint recomendada:

## Domain 2C - Event model foundation

Objetivo futuro:

- criar model SQLAlchemy `Event`;
- criar migration `events`;
- criar testes basicos;
- nao conectar ainda ao fluxo legado;
- nao migrar dados;
- nao alterar webhook, parser, scheduler ou outbox.

Domain 2C foi implementada em sprint posterior como foundation minima, sem conectar `Event` ao fluxo legado.

## 16. Atualizacao Domain 2C - Foundation implementada

Domain 2C criou a fundacao minima de `Event`:

- model SQLAlchemy `app/models/event.py`;
- migration `alembic/versions/0007_event_model_foundation.py`;
- testes em `app/tests/test_event_model_foundation.py`.

Decisoes efetivamente aplicadas:

- `workspace_id` e obrigatorio;
- `primary_contact_id` e opcional;
- `created_by_user_id` e opcional nesta primeira fundacao;
- `type`, `status`, `title`, `starts_at`, `created_at` e `updated_at` sao obrigatorios;
- `description`, `ends_at`, `timezone`, `source_type` e `source_id` permanecem opcionais;
- `type` e `status` usam strings com check constraints simples;
- `source_type/source_id` existem apenas para rastreabilidade futura e nao conectam automaticamente com `Reminder`.

Esta implementacao nao conectou `Event` ao webhook, parser, scheduler, outbox ou WhatsApp real. Tambem nao houve migracao de dados de `Reminder`.

Proxima sprint recomendada: `Domain 2D - EventService foundation`.

## 17. Atualizacao Domain 2D - EventService implementado

Domain 2D criou `app/services/event_service.py` como camada interna minima para operar `Event`.

Metodos entregues:

- `create_event()`;
- `get_event_by_id()`;
- `get_event_for_workspace()`;
- `list_events_for_workspace()`;
- `list_upcoming_events_for_workspace()`;
- `update_event_status()`.

O service valida `type`, `status`, workspace existente e contato principal dentro do mesmo workspace. `source_type/source_id` continuam apenas como rastreabilidade opcional e nao conectam automaticamente com `Reminder`.

Nao houve migration nova e o service nao foi conectado ao webhook, parser, scheduler, outbox ou WhatsApp real.

Proxima sprint recomendada: `Domain 2E - Event compatibility and safety tests`.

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
## Relacao com Domain 3D - NotificationRecipient safety

Os testes de Domain 3D reforcam que `Event` e `NotificationRecipient` permanecem entidades de dominio paralelas ao fluxo legado.

Garantias relevantes para `Event`:

- atualizar status de `Event` nao muta recipients automaticamente;
- evento vencido com recipient ativo nao e processado pelo scheduler atual;
- `Event` ainda nao cria `Reminder`, `OutboundMessage` ou envio real;
- a evolucao para notificacao baseada em evento deve passar por `ReminderRule` e `ReminderJob`.

Decisao mantida: `Event` nao deve virar gatilho operacional direto sem desenho explicito de regra, job, idempotencia e consentimento.
## Relacao com Domain 4A - ReminderRule design

`ReminderRule` foi desenhado como camada futura acima de `Event`.

Decisoes relevantes para `Event`:

- `Event.starts_at` sera a referencia temporal principal para offsets de rule;
- um `Event` podera ter multiplas rules futuras;
- `Event` nao deve acionar envio diretamente;
- `Event` nao deve criar `ReminderRule` automaticamente nesta fase;
- a execucao futura deve ocorrer via `ReminderJob`, nao pelo `Event` nem pela rule diretamente.

O model atual de `Event` permanece inalterado.
## Relacao com Domain 4B - ReminderRule foundation

`Event` agora possui relacionamento ORM simples com `ReminderRule`.

Decisoes relevantes:

- um `Event` pode ter multiplas rules;
- `Event` continua sem disparar envio diretamente;
- criar ou atualizar `Event` nao cria `ReminderRule` automaticamente;
- rules ainda nao sao processadas por scheduler;
- futura execucao deve depender de service e `ReminderJob`, nao do model `Event`.

O fluxo legado de `Reminder` permanece inalterado.
## Relacao com Domain 4C - ReminderRuleService foundation

`ReminderRuleService` valida que o `Event` pertence ao workspace informado antes de criar ou listar rules.

Decisoes relevantes:

- `EventService` nao cria rules automaticamente;
- `ReminderRuleService` usa `event_id` como referencia, mas nao altera `Event`;
- `Event` continua sem disparar envio diretamente;
- rules ainda nao sao processadas por scheduler;
- futura execucao deve depender de `ReminderJob` e safety tests adicionais.
## Relacao com Domain 4D - ReminderRule safety tests

Os testes de safety reforcam que `Event` continua sem ser gatilho operacional direto.

Garantias relevantes:

- evento com rule vencida nao e processado pelo scheduler atual;
- atualizar `Event` nao cria nem executa `ReminderRule`;
- execucao futura deve passar por `ReminderJob`, com idempotencia e consentimento definidos antes de qualquer scheduler novo.
## Relacao com Domain 5A - ReminderJob design

`ReminderJob` foi desenhado como a execucao concreta futura ligada a um `Event`.

Decisoes relevantes para `Event`:

- todo job futuro deve referenciar `event_id` e `workspace_id`;
- `Event.starts_at` e a referencia temporal principal para calcular `scheduled_for`;
- `Event` nao deve criar job automaticamente nesta fase;
- evento cancelado, expirado ou inconsistente deve impedir ou cancelar jobs futuros;
- execucao futura deve passar por job idempotente, nao pelo model `Event` diretamente.

O model atual de `Event` permanece inalterado.
## Relacao com Domain 5B - ReminderJob foundation

`Event` agora possui relacionamento ORM simples com `ReminderJob`.

Decisoes relevantes:

- um `Event` pode ter multiplos jobs futuros;
- `Event` continua sem criar jobs automaticamente;
- `EventService` nao cria `ReminderJob` nesta fase;
- jobs ainda nao sao processados por scheduler;
- futura criacao de jobs deve validar workspace e idempotencia em service proprio.

O fluxo legado de `Reminder` permanece inalterado.
## Relacao com Domain 5C - ReminderJobService foundation

`ReminderJobService` valida que o `Event` pertence ao workspace informado antes de criar ou listar jobs.

Decisoes relevantes:

- `EventService` nao cria jobs automaticamente;
- `ReminderJobService` usa `event_id` como referencia, mas nao altera `Event`;
- `Event` continua sem disparar envio diretamente;
- due jobs sao apenas listados, nao processados;
- futura execucao deve depender de safety tests e orquestracao propria.
## Atualizacao Domain 5D

Safety tests reforcaram que criar ou manter `Event` nao cria `ReminderJob`, outbox ou envio automaticamente.

`Event` continua respondendo "qual e o compromisso/evento"; execucoes concretas futuras ficam em `ReminderJob`, e envio real futuro continua condicionado a consentimento, opt-out e template aprovado.

Proxima etapa recomendada: `Domain 6A - Delivery Guardrails design document`.

## Atualizacao Domain 6A - Delivery Guardrails

`Event` continua definindo o compromisso/evento, mas nao dispara entrega por si so.

A futura camada `DeliveryGuardrails` deve validar status do event, workspace, recipient, rule, minimizacao de dados e elegibilidade antes de qualquer outbox.

Sem codigo funcional e sem migration nesta sprint.

Proxima etapa recomendada: `Domain 6B - ConsentLog model foundation`.

## Atualizacao Domain 6B - ConsentLog

`Event` continua independente de consentimento.

Consentimento auditavel foi criado em `ConsentLog` por workspace/contact/channel/destination. Guardrails futuros deverao combinar event, recipient, rule, job e consentimento antes de qualquer outbox.

Proxima etapa recomendada: `Domain 6C - ConsentLogService foundation`.

## Atualizacao Domain 13Q - Fontes temporais permitidas

Para rendering v1, Event fornece somente `starts_at` e `timezone`, convertidos
em `event_date` e `event_time`. Timezone IANA ausente/invalida ou datetime naive
falha fechado. Title, description, type, source e IDs nao sao variables
permitidas porque incluem texto livre, dado interno ou potencial informacao
sensivel.

`docs/EVENT_DESIGN.md` nao existe; este documento existente e o contrato de
Event atualizado conforme a regra de nao criar outro documento alem do design
canonico da Domain 13Q.

## Atualizacao Domain 13S - Resolucao temporal concreta

`event_date` e `event_time` agora podem ser resolvidos a partir de
`Event.starts_at` e `Event.timezone`, sempre com filtro de workspace. O
resolver exige datetime aware e timezone IANA valida, aplica a conversao de
fuso inclusive em DST e devolve `date` e `time` tipados. Nao ha timezone do
processo, fallback de configuracao ou uso do relogio atual.

## Domain 13V — rendering integrado

`event_date` e `event_time` agora percorrem o pipeline completo até components
provider-agnostic. A conversão usa o timezone IANA do evento e o mesmo
`evaluated_at` da preparação. Não há fallback de timezone, clock oculto ou
persistência separada dos valores resolvidos.
