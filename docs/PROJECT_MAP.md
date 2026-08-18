# PROJECT_MAP

## Visão geral

O projeto `saas_whatsapp` é um MVP de lembretes por WhatsApp com foco no fluxo de texto. Hoje a base já consegue:

- subir uma API FastAPI;
- verificar o webhook da Meta;
- receber mensagens de texto simuladas do WhatsApp;
- interpretar alguns formatos simples de compromisso;
- salvar usuário, lembrete e logs no banco;
- gerar mensagem de confirmação;
- executar um scheduler em processo para enviar lembretes vencidos.

O fluxo real de envio para a Meta existe, mas o uso padrão no desenvolvimento é o modo mock.

## Estrutura de pastas atual

```text
saas_whatsapp/
├── app/
│   ├── api/
│   ├── core/
│   ├── models/
│   ├── repositories/
│   ├── schemas/
│   ├── services/
│   ├── tests/
│   ├── utils/
│   └── main.py
├── alembic/
│   └── versions/
├── docs/
├── .env.example
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── pytest.ini
├── README.md
└── requirements.txt
```

## Função de cada pasta

### `app/`

Contém a aplicação principal.

### `app/api/`

Define os endpoints HTTP expostos pelo FastAPI.

- `health.py`: endpoint simples de verificação da API.
- `webhook.py`: endpoints de verificação e recebimento do webhook do WhatsApp.

### `app/core/`

Infraestrutura básica da aplicação.

- `config.py`: leitura de variáveis de ambiente com `pydantic-settings`.
- `database.py`: engine, sessão e bootstrap controlado do banco.
- `logging.py`: configuração básica de logs.
- `types.py`: tipo customizado para normalizar `datetime` em UTC.

### `app/models/`

Modelos ORM do SQLAlchemy.

- `user.py`: usuário identificado pelo `whatsapp_id`.
- `reminder.py`: lembretes agendados.
- `message_log.py`: histórico de mensagens inbound/outbound.

### `app/repositories/`

Camada simples de acesso a dados.

- `user_repository.py`: busca e upsert de usuários.
- `reminder_repository.py`: criação de lembretes e busca de pendências.

### `app/schemas/`

Schemas Pydantic usados na aplicação.

- `reminder.py`: `ParsedReminder` e `ReminderCreate`.
- `whatsapp.py`: payload mínimo do webhook.

### `app/services/`

Regras de negócio e integrações.

- `parser_service.py`: parser inicial baseado em regras.
- `reminder_service.py`: criação, marcação e composição de mensagens.
- `scheduler_service.py`: scheduler em processo via APScheduler.
- `whatsapp_service.py`: envio de mensagem via Cloud API ou mock.
- `media_service.py`: placeholder para áudio e OCR.

### `app/utils/`

Funções utilitárias.

- `datetime_utils.py`: timezone, UTC e formatação de data.
- `text_utils.py`: normalização de texto.

### `app/tests/`

Testes automatizados do MVP.

- `test_parser_service.py`: parser de texto.
- `test_reminder_service.py`: criação de lembrete e scheduler.
- `test_api_integration.py`: smoke flow da API com `TestClient`.

### `alembic/`

Migrações de banco.

- `env.py`: configuração do Alembic.
- `versions/0001_initial.py`: migração inicial das tabelas.
- `versions/0002_message_logs_unique_direction_whatsapp_message_id.py`: índice único para reforçar idempotência inbound no banco.

### `docs/`

Documentação de produto, arquitetura e backlog técnico.

## Principais arquivos da raiz

- `app/main.py`: cria a aplicação FastAPI e inicia o scheduler no `lifespan`.
- `.env.example`: exemplo de configuração local.
- `requirements.txt`: dependências Python.
- `Dockerfile`: imagem da aplicação.
- `docker-compose.yml`: execução local com Docker.
- `README.md`: onboarding de desenvolvimento.
- `pytest.ini`: configuração do Pytest.
- `alembic.ini`: configuração do Alembic.

## Artefatos locais observados na base

Esses itens existem hoje no diretório e não fazem parte do código-fonte principal:

- `.venv/`: ambiente virtual local;
- `.pytest_cache/`: cache do Pytest;
- `app.db`: banco SQLite local.

Eles são úteis no desenvolvimento, mas devem ser tratados como artefatos de ambiente.

## Estratégia atual de bootstrap do banco

- Alembic é a fonte oficial das migrações.
- `app/core/database.py` mantém `init_db()` apenas como conveniência controlada.
- `init_db()` só chama `create_all()` quando `DB_AUTO_CREATE_TABLES=true`.
- Em produção, o comportamento esperado é:
  1. configurar `.env`;
  2. rodar `alembic upgrade head`;
  3. subir a API.

## Fluxo atual do webhook

### `GET /webhook`

1. Recebe `hub.mode`, `hub.verify_token` e `hub.challenge`.
2. Compara `hub.verify_token` com `WHATSAPP_VERIFY_TOKEN`.
3. Se o token bater, devolve `hub.challenge` como texto puro.
4. Se não bater, responde `403`.

### `POST /webhook`

1. Recebe o payload do webhook.
2. Itera por `entry -> changes -> value -> messages`.
3. Ignora eventos que não sejam `type == "text"`.
4. Usa o número remetente como `whatsapp_id` e `phone_number`.
5. Cria ou atualiza o usuário.
6. Salva um `MessageLog` inbound.
7. Envia o texto para o `ParserService`.
8. Se a intenção não for `create_reminder`, responde com mensagem genérica.
9. Se o evento for de status, mensagem não-texto, mensagem sem `id`, mensagem sem `from`, texto vazio ou estrutura não processável, o webhook ignora com segurança e contabiliza `ignored`.
10. Se o `whatsapp_message_id` inbound já existir em `message_logs` com `direction="inbound"`, ignora a duplicata e responde `200`.
11. A idempotência usa duas camadas:
    - checagem prévia em aplicação com `exists_inbound_message()`;
    - índice único no banco em `message_logs(direction, whatsapp_message_id)` para fechar janela de corrida.
12. Dentro de uma unidade transacional do banco:
    - cria ou atualiza usuário;
    - salva inbound log;
    - parseia a mensagem;
    - salva o lembrete quando aplicável;
    - monta a resposta a ser enviada depois.
13. Faz commit da transação do inbound.
14. Se houver `IntegrityError` de duplicidade no `flush` ou no commit, a mensagem é tratada como duplicata e não como erro funcional.
15. Só depois do commit tenta enviar a confirmação via `WhatsAppService`.
16. Salva o log outbound após a tentativa de envio.
17. Se o envio outbound falhar, o inbound e o lembrete permanecem salvos e o erro é contabilizado.

## Fluxo atual de criação de lembrete

1. O webhook recebe uma mensagem de texto.
2. `ParserService.parse()` tenta identificar:
   - intenção;
   - descrição;
   - data/hora;
   - necessidade de esclarecimento.
3. Se o parser retornar `needs_clarification=True`, o lembrete ainda não é salvo.
4. Se o parser retornar dados completos:
   - o endpoint monta `ReminderCreate`;
   - `ReminderService.create_reminder()` converte a data para UTC;
   - `ReminderRepository.create()` persiste o lembrete;
   - o status inicial fica como `scheduled`.
5. `ReminderService.build_confirmation_message()` monta a resposta amigável.

## Fluxo atual do scheduler

1. `app/main.py` inicia o scheduler no `lifespan` quando `SCHEDULER_ENABLED=true`.
2. `SchedulerService.start()` agenda `process_due_reminders()` a cada 60 segundos.
3. A rotina busca lembretes com:
   - `status == "scheduled"`
   - `remind_at <= agora em UTC`
4. Para cada lembrete vencido:
   - monta a mensagem final;
   - tenta enviar com `WhatsAppService`;
   - salva log outbound;
   - marca como `sent` em caso de sucesso;
   - marca como `failed` em caso de exceção.

## Serviços existentes

### Implementados

- `ParserService`: parser inicial de português baseado em regras.
- `ReminderService`: criação, atualização de status e mensagens.
- `SchedulerService`: busca e envio de lembretes vencidos.
- `WhatsAppService`: envio real ou mock.

### Mock ou placeholder

- `WhatsAppService`: funciona em modo mock quando `WHATSAPP_MOCK_MODE=true` ou quando não há token.
- `MediaService`: placeholder; hoje lança `NotImplementedError` para áudio e imagem.

## Estado funcional atual

### Já existe no MVP

- health check;
- verificação do webhook;
- recebimento de texto;
- parser simples para alguns padrões;
- persistência em SQLite/PostgreSQL via SQLAlchemy;
- confirmação de criação do lembrete;
- scheduler em processo;
- testes automatizados do fluxo principal em modo mock.

### Ainda não existe

- confirmação explícita antes de salvar em mensagens ambíguas porém completas;
- fluxo de múltiplos turnos para completar contexto;
- listar lembretes;
- cancelar lembretes;
- tratamento de áudio;
- OCR de imagem;
- validação de assinatura do webhook da Meta;
- estratégia robusta para produção com múltiplas instâncias.

## Atualiza��o Sprint 2.2 � Confirma��o antes de salvar

### Novo modelo persistido

- `pending_reminder.py`: guarda lembretes aguardando confirma��o do usu�rio.

### Novo fluxo de confirma��o

1. mensagem clara cria `PendingReminder`, n�o `Reminder`;
2. o bot responde com pergunta de confirma��o;
3. resposta positiva cria o `Reminder` definitivo e marca o pendente como `confirmed`;
4. resposta negativa marca o pendente como `cancelled`;
5. pendente expirado responde sem confirmar e passa para `expired`;
6. neste MVP, cada usu�rio mant�m apenas um pendente ativo por vez; um novo pedido substitui o anterior.


## Atualizacao Sprint 2.3 - Multiplos turnos simples

### Campos e estados de `pending_reminders`

- `state`: controla `awaiting_datetime`, `awaiting_time`, `awaiting_date` e `awaiting_confirmation`.
- `pending_date`: guarda a data parcial quando ela ja foi inferida.
- `pending_time`: guarda o horario parcial quando ele ja foi inferido.

### Fluxo atualizado do webhook para mensagens incompletas

1. se a mensagem tem descricao, mas falta data e horario, cria `PendingReminder` incompleto e pergunta dia + horario;
2. se falta so horario, preserva `pending_date` e pergunta o horario;
3. se falta so data, preserva `pending_time` e pergunta o dia;
4. quando a resposta completa o pendente, o estado muda para `awaiting_confirmation`;
5. so depois de `sim` o `Reminder` definitivo e criado;
6. `sim` em pendente incompleto responde que ainda falta informacao;
7. `nao` cancela tanto pendente incompleto quanto pendente aguardando confirmacao.

## Atualizacao Domain 1A - Workspace e Contact foundation

Novos modelos de dominio foram adicionados em `app/models/`:

- `workspace.py`: contexto operacional futuro, como pessoal, clinica, negocio ou cuidador;
- `workspace_member.py`: relacao entre `User` e `Workspace` com papel simples;
- `contact.py`: pessoa que podera receber avisos e mensagens futuras dentro de um workspace.

Nova migration:

- `alembic/versions/0006_workspace_contact_foundation.py`: cria `workspaces`, `workspace_members` e `contacts`.

Essas tabelas ainda nao alteram o webhook, parser, scheduler, outbox ou fluxo atual de `Reminder`.

## Atualizacao Domain 1B - Backfill pessoal

Novo service de dominio:

- `app/services/domain_backfill_service.py`: garante, de forma idempotente, workspace pessoal, membership owner e contact self para usuarios existentes.

Novos testes:

- `app/tests/test_domain_backfill_service.py`: cobre criacao inicial, idempotencia, estrutura parcial e compatibilidade do `Reminder` antigo.

Nao houve migration nova nesta sprint. O backfill usa as tabelas `workspaces`, `workspace_members` e `contacts` criadas em `0006_workspace_contact_foundation`.

## Atualizacao Domain 1C - Services de Workspace e Contact

Novos services de dominio:

- `app/services/workspace_service.py`: cria, busca e garante workspace pessoal, membership e listagem de workspaces por usuario;
- `app/services/contact_service.py`: cria contato, busca por telefone dentro de workspace, garante contact self e lista contatos por workspace.

`app/services/domain_backfill_service.py` agora reaproveita esses services para manter o backfill idempotente.

Novos testes:

- `app/tests/test_workspace_contact_services.py`: cobre idempotencia, isolamento por workspace e operacoes basicas dos services.

Nao houve migration nova nesta sprint. Webhook, parser, scheduler, outbox, `Reminder` e WhatsApp real continuam preservados.

## Atualizacao Domain 1D - Protecao do fluxo legado

Novo teste de compatibilidade:

- `app/tests/test_legacy_domain_compatibility.py`: protege independencia de `Reminder`, confirmacao de pending sem contact/workspace, webhook legado sem criacao automatica de dominio e scheduler com dados de dominio presentes.

Nao houve migration nova. O fluxo de webhook, parser, scheduler, outbox e WhatsApp real continua preservado.

## Atualizacao Domain 2A - Compatibility Layer entre Reminder e futuro Event

Novo service:

- `app/services/reminder_event_compatibility_service.py`: define `LegacyEventView`, `LegacyEventType` e `ReminderEventCompatibilityService`.

Novo teste:

- `app/tests/test_reminder_event_compatibility_service.py`: cobre conversao, identidade de origem, nao-mutacao e compatibilidade com criacao legada.

A camada e somente leitura: um `Reminder` pode ser interpretado como `legacy_personal_reminder`, mas continua sendo salvo e processado como `Reminder`.

Nao houve migration, tabela `Event`, migracao de dados ou alteracao funcional no webhook, parser, scheduler, outbox ou WhatsApp real.
## Atualizacao Domain 2B - Event model design document

Novo documento:

- `docs/EVENT_MODEL_DESIGN.md`: define o design tecnico do futuro `Event`, incluindo objetivo, tipos, status, campos minimos, relacoes futuras, riscos e decisoes recomendadas.

Esta sprint foi apenas documental. Nao houve model SQLAlchemy `Event`, tabela `events`, migration, alteracao em `Reminder`, webhook, parser, scheduler, outbox ou WhatsApp real.

A proxima etapa recomendada e `Domain 2C - Event model foundation`.
## Atualizacao Domain 2C - Event model foundation

Novos arquivos:

- `app/models/event.py`: model SQLAlchemy `Event` com workspace obrigatorio, contact opcional, user opcional, tipo/status, janela temporal, origem e timestamps.
- `alembic/versions/0007_event_model_foundation.py`: cria a tabela `events`, FKs, check constraints e indices minimos.
- `app/tests/test_event_model_foundation.py`: cobre criacao, constraints, relacionamentos e independencia do `Reminder`.

`Event` foi criado como fundacao paralela. Ele ainda nao e usado pelo webhook, parser, scheduler, outbox ou fluxo de lembretes. Nao houve migracao de dados de `Reminder`.

A proxima etapa recomendada e `Domain 2D - EventService foundation`.
## Atualizacao Domain 2D - EventService foundation

Novos arquivos:

- `app/services/event_service.py`: service interno minimo para criar, buscar, listar e atualizar status de `Event`.
- `app/tests/test_event_service.py`: cobre criacao, contato, isolamento por workspace, listagem, upcoming, status, source fields e compatibilidade com `Reminder` legado.

Nao houve migration nova. O service usa a tabela `events` criada em `0007_event_model_foundation`.

`EventService` ainda nao e usado pelo webhook, parser, scheduler, outbox ou fluxo real de lembretes. `Reminder` continua sendo o fluxo real atual.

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
## Atualizacao Domain 3D - NotificationRecipient safety

Estado atual da fundacao de `NotificationRecipient`:

- model e migration existem em `0008_notification_recipient_foundation`;
- `NotificationRecipientService` existe para operacoes internas basicas;
- `app/tests/test_notification_recipient_safety.py` reforca que recipients continuam paralelos ao fluxo legado;
- recipients nao criam `Reminder`;
- recipients nao criam `OutboundMessage`;
- scheduler nao processa recipients;
- webhook/parser nao dependem de recipients;
- updates de `Event` nao mutam recipients automaticamente.

O fluxo real de lembretes continua sendo `Reminder` legado. A proxima etapa deve ser apenas design de `ReminderRule`, sem conectar recipients ao envio.
## Atualizacao Domain 4A - ReminderRule design

Foi criado `docs/REMINDER_RULE_DESIGN.md` para registrar o desenho tecnico da futura entidade `ReminderRule`.

Estado atual:

- `ReminderRule` ainda nao existe como model, tabela ou migration;
- nao ha integracao com scheduler, outbox, webhook, parser ou WhatsApp real;
- o fluxo real continua sendo `Reminder` legado;
- `ReminderRule` foi definido apenas como regra futura para determinar quando um `NotificationRecipient` deve ser avisado sobre um `Event`;
- a futura execucao deve passar por `ReminderJob` e por orquestracao idempotente.

Proxima etapa recomendada: `Domain 4B - ReminderRule model foundation`.
## Atualizacao Domain 4B - ReminderRule foundation

Estado atual de `ReminderRule`:

- model criado em `app/models/reminder_rule.py`;
- migration criada em `alembic/versions/0009_reminder_rule_foundation.py`;
- tabela `reminder_rules` criada como fundacao paralela;
- FKs para `workspaces`, `events` e `notification_recipients` opcional;
- checks para `type`, `status` e `channel`;
- testes em `app/tests/test_reminder_rule_model_foundation.py`.

`ReminderRule` ainda nao e processada por scheduler, nao cria outbox, nao cria `ReminderJob`, nao chama WhatsApp/Meta e nao altera webhook/parser. O fluxo real continua sendo `Reminder` legado.

Proxima etapa recomendada: `Domain 4C - ReminderRuleService foundation`.
## Atualizacao Domain 4C - ReminderRuleService foundation

Estado atual de `ReminderRuleService`:

- service criado em `app/services/reminder_rule_service.py`;
- testes criados em `app/tests/test_reminder_rule_service.py`;
- valida `Event` dentro do workspace;
- valida `NotificationRecipient` dentro do mesmo workspace e event quando informado;
- lista rules por workspace, evento e status ativo;
- atualiza status e campos seguros sem workflow complexo.

Nao houve migration nova. O service nao cria outbox, nao cria `ReminderJob`, nao chama WhatsApp/Meta, nao altera webhook/parser e nao muda o fluxo legado de `Reminder`.

Proxima etapa recomendada: `Domain 4D - ReminderRule compatibility and safety tests`.
## Atualizacao Domain 4D - ReminderRule safety tests

Estado atual de compatibilidade de `ReminderRule`:

- testes dedicados criados em `app/tests/test_reminder_rule_safety.py`;
- `ReminderRule` e `ReminderRuleService` continuam paralelos ao fluxo legado;
- create/update de rule nao cria `Reminder`, `PendingReminder`, `OutboundMessage` ou `ReminderJob`;
- scheduler atual continua processando apenas `Reminder` legado;
- webhook/parser continuam independentes de rules;
- flags como `channel`, `template_key`, `requires_response` e `max_attempts` sao metadados de design, nao autorizacao de envio.

Nao houve migration nova nem alteracao funcional. A proxima etapa recomendada e apenas design de `ReminderJob`.
## Atualizacao Domain 5A - ReminderJob design

Foi criado `docs/REMINDER_JOB_DESIGN.md` para registrar o desenho tecnico da futura entidade `ReminderJob`.

Estado atual:

- `ReminderJob` ainda nao existe como model, tabela, migration ou service;
- nao ha integracao com scheduler, outbox, webhook, parser ou WhatsApp real;
- o fluxo real continua sendo `Reminder` legado;
- `ReminderJob` foi definido apenas como execucao concreta futura derivada de `ReminderRule`;
- a futura criacao de outbox deve ser idempotente por job;
- consentimento, opt-out, template aprovado, lock e concorrencia sao pre-condicoes antes de qualquer envio real.

Proxima etapa recomendada: `Domain 5B - ReminderJob model foundation`.
## Atualizacao Domain 5B - ReminderJob foundation

Estado atual de `ReminderJob`:

- model criado em `app/models/reminder_job.py`;
- migration criada em `alembic/versions/0010_reminder_job_foundation.py`;
- tabela `reminder_jobs` criada como fundacao paralela;
- FKs para `workspaces`, `events`, `notification_recipients`, `reminder_rules` e `outbound_messages` opcional;
- `idempotency_key` obrigatoria e unica;
- checks para `status` e `channel`;
- testes em `app/tests/test_reminder_job_model_foundation.py`.

`ReminderJob` ainda nao e processado por scheduler, nao cria outbox, nao chama WhatsApp/Meta, nao altera webhook/parser e nao altera `Reminder` legado. Campos de lock, retry/backoff, template e consentimento sao apenas foundation.

Proxima etapa recomendada: `Domain 5C - ReminderJobService foundation`.
## Atualizacao Domain 5C - ReminderJobService foundation

Estado atual de `ReminderJobService`:

- service criado em `app/services/reminder_job_service.py`;
- testes criados em `app/tests/test_reminder_job_service.py`;
- gera `idempotency_key` deterministica;
- valida `Event`, `NotificationRecipient` e `ReminderRule` dentro do mesmo workspace e event;
- valida rule vinculada a recipient especifico quando aplicavel;
- lista jobs por workspace, event, pending e due;
- atualiza status, lock metadata e retry metadata sem workflow complexo.

Nao houve migration nova. O service nao cria outbox, nao cria `OutboundMessage`, nao chama WhatsApp/Meta, nao processa job, nao altera scheduler, nao altera webhook/parser e nao muda o fluxo legado de `Reminder`.

Proxima etapa recomendada: `Domain 5D - ReminderJob compatibility and safety tests`.
## Atualizacao Domain 5D - ReminderJob compatibility and safety tests

Estado atual de seguranca de `ReminderJob`:

- testes adicionais em `app/tests/test_reminder_job_safety.py`;
- `ReminderJob` continua paralelo ao fluxo real de `Reminder`;
- `ReminderJobService` continua service interno, sem endpoints;
- jobs nao criam outbox nem `OutboundMessage`;
- jobs vencidos nao sao processados pelo scheduler legado;
- `channel="whatsapp"` nao chama Meta/WhatsApp;
- `template_key` nao representa template aprovado;
- flags `requires_consent`, `requires_opt_out_check` e `requires_template_approval` nao autorizam envio;
- lock metadata nao e lock concorrente real;
- retry/backoff metadata nao executa retry;
- webhook, parser, scheduler e outbox continuam preservados.

Nao houve migration nova. A base permanece em `0010_reminder_job_foundation (head)`.

Proxima etapa recomendada: `Domain 6A - Delivery Guardrails design document`.

## Atualizacao Domain 6A - Delivery Guardrails design document

Foi criado `docs/DELIVERY_GUARDRAILS_DESIGN.md` para definir a camada futura entre `ReminderJob` e qualquer criacao de outbox/envio.

Estado documentado:

- `ReminderJob` continua sem autorizacao de envio;
- `ReminderJobService` continua interno;
- scheduler futuro deve processar jobs, mas chamar guardrails antes de outbox;
- outbox so deve ser criada/reutilizada apos decisao positiva de `DeliveryEligibility`;
- provider WhatsApp/Meta permanece isolado;
- `ConsentLog`, `OptOutGuard`, `TemplateGuard`, `ChannelPolicy` e `DeliveryGuard` ainda nao foram implementados;
- WhatsApp real continua desligado por padrao;
- LGPD e minimizacao de dados passam a ser requisito explicito antes de clinicas/trafego real.

Nao houve migration nova nem codigo funcional.

Proxima etapa recomendada: `Domain 6B - ConsentLog model foundation`.

## Atualizacao Domain 6B - ConsentLog model foundation

Estado atual de `ConsentLog`:

- model criado em `app/models/consent_log.py`;
- migration criada em `alembic/versions/0011_consent_log_foundation.py`;
- tabela `consent_logs` criada como fundacao paralela de auditoria;
- consentimento tem escopo por `workspace_id`, `contact_id`, `channel` e `destination`;
- `status` suporta `granted`, `revoked`, `expired` e `unknown`;
- `source` registra origem auditavel, como `manual`, `web_form`, `whatsapp_reply`, `import`, `api` e `system`;
- revogacao e expiracao sao armazenadas, mas ainda nao interpretadas por guardrails;
- multiplos registros historicos sao permitidos para o mesmo escopo.

`ConsentLog` nao autoriza envio real, nao cria outbox, nao chama Meta/WhatsApp, nao altera scheduler, nao altera webhook/parser, nao altera `ReminderJob` e nao altera `Reminder` legado.

Proxima etapa recomendada: `Domain 6C - ConsentLogService foundation`.

## Atualizacao Domain 6C - ConsentLogService foundation

Estado atual de `ConsentLogService`:

- service criado em `app/services/consent_log_service.py`;
- testes criados em `app/tests/test_consent_log_service.py`;
- registra concessoes (`granted`) e revogacoes (`revoked`) de forma append-only;
- consulta log por id e por workspace;
- lista historico por `workspace_id`, `contact_id`, `channel`, `destination` e `consent_type` opcional;
- busca o registro mais recente por escopo e por `as_of`;
- resolve estado como `granted`, `revoked`, `expired` ou `unknown`;
- valida workspace existente, contact dentro do workspace, channel, destination, consent_type e source;
- preserva isolamento multi-tenant por workspace.

`ConsentLogService` nao autoriza entrega, nao cria outbox, nao chama Meta/WhatsApp, nao altera scheduler, nao altera webhook/parser, nao cria `ReminderJob`, nao altera `Reminder` legado e nao altera `PendingReminder`.

Nao houve migration nova. A base permanece em `0011_consent_log_foundation (head)`.

Proxima etapa recomendada: `Domain 6D - ConsentLog compatibility and safety tests`.

## Atualizacao Domain 6D - ConsentLog compatibility and safety tests

`app/tests/test_consent_log_safety.py` protege a fronteira entre auditoria de consentimento e entrega. A suite verifica que `ConsentLogService` nao chama provider, Meta/WhatsApp, scheduler ou outbox; nao cria nem altera `ReminderJob`; e nao altera os fluxos legados de `Reminder`, `PendingReminder`, webhook ou parser.

Os testes tambem cobrem o escopo `workspace/contact/channel/destination/consent_type`, historico append-only, revogacao prioritaria e expiracao derivada sem escrita. A tabela e o model permanecem os da migration `0011_consent_log_foundation`; nao houve alteracao estrutural.

Proxima etapa recomendada: `Domain 7A - Opt-out domain and guard design`.
## Atualizacao Domain 7A - Opt-out domain and guard design

`docs/OPT_OUT_GUARD_DESIGN.md` documenta o futuro dominio `OptOutLog` como historico append-only de opt-out e reentrada. O desenho separa `OptOutService`, que operara fatos, de `OptOutGuard`, que decidira bloqueio sem criar outbox, alterar `ReminderJob` ou chamar provider.

Opt-out vigente devera prevalecer sobre consentimento concedido no mesmo workspace/contact/channel/destination/scope. Reentrada nao recria consentimento, e `all` bloqueia todos os escopos somente no mesmo contexto multi-tenant. Nao houve model, migration, service, webhook ou integracao funcional nesta sprint.

Proxima etapa recomendada: `Domain 7B - OptOutLog model foundation`.
## Atualizacao Domain 7B - OptOutLog model foundation

A fundacao de opt-out agora inclui `app/models/opt_out_log.py`, migration `0012_opt_out_log_foundation.py` e testes em `app/tests/test_opt_out_log_model_foundation.py`.

A tabela `opt_out_logs` registra workspace, contact, channel, destination, scope, action, source, referencia, reason, timestamps e metadata. Relacionamentos bidirecionais existem com `Workspace` e `Contact`, sem cascade destrutivo. O historico aceita multiplos fatos no mesmo escopo.

O model nao resolve estado, nao bloqueia entrega, nao cria outbox e nao chama provider. A validacao de contact dentro do workspace e a resolucao temporal ficam para `OptOutService`.

Proxima etapa recomendada: `Domain 7C - OptOutService foundation`.
## Atualizacao Domain 7C - OptOutService foundation

`app/services/opt_out_service.py` registra e consulta fatos append-only de `OptOutLog`. A API inclui registro de opt-out/reentrada, busca por ID e workspace, historico, latest e resolucao de `opted_out`, `resubscribed` ou `unknown`.

O service valida workspace, contact e pertencimento, channel, destination, scope, source e limites de auditoria. A resolucao usa `effective_at`, `as_of`, escopo exato e desempate conservador para `opted_out`. `all` ainda nao e aplicado como bloqueio de outros scopes.

Nao existe guard, entrega, webhook, job, outbox ou provider nesta camada. Proxima etapa recomendada: `Domain 7D - Opt-out compatibility and safety tests`.
## Atualizacao Domain 7D - Opt-out compatibility and safety tests

`app/tests/test_opt_out_safety.py` adiciona 14 cenarios que preservam a fronteira entre o historico de opt-out e os fluxos operacionais. A suite confirma que webhook, parser e scheduler legados nao dependem de `OptOutService`, e que fatos de opt-out nao alteram consentimento, jobs, outbox ou provider.

Os testes cobrem append-only, isolamento por workspace, escopo exato, `as_of`, reentrada sem consentimento e empate temporal favoravel a `opted_out`. Nao existe `OptOutGuard` nem bloqueio operacional: `all` permanece historico e exato. Proxima etapa recomendada: `Domain 8A - Template approval and Template Guard design`.
## Atualizacao Domain 8A - Template approval and Template Guard design

`docs/TEMPLATE_GUARD_DESIGN.md` passa a ser a fonte de verdade do futuro catalogo `MessageTemplate`. `template_key` em `ReminderRule` e `ReminderJob` continua sendo apenas referencia logica: nao comprova existencia, aprovacao, idioma, versao, finalidade, ambiente, conta externa ou permissao de envio.

O futuro `TemplateGuard` avaliara catalogo interno, status interno e externo, workspace, canal, provider, idioma, versao, finalidade, ambiente, conta e variaveis. Ele nao cria outbox, nao chama provider e nao substitui consentimento, opt-out, Channel Policy ou Delivery Eligibility. Nao houve model, migration ou alteracao funcional. Proxima etapa recomendada: `Domain 8B - MessageTemplate model foundation`.
## Atualizacao Domain 8B - MessageTemplate model foundation

A fundacao do catalogo inclui `app/models/message_template.py`, migration `0013_message_template_foundation.py` e testes em `app/tests/test_message_template_model_foundation.py`. `Workspace` possui relacionamento bidirecional nao destrutivo com `MessageTemplate`.

A tabela `message_templates` registra identidade tenant-scoped, canal, provider, key, idioma, categoria, finalidade, versao, estados, ambiente, referencia de conta, identidade externa opcional, JSON, lifecycle, validade e auditoria. A unicidade inclui workspace, canal, provider, key, idioma, versao, ambiente e referencia de conta.

O model nao se relaciona com `ReminderRule`, `ReminderJob` ou `OutboundMessage` e nao envia, renderiza, sincroniza ou autoriza entrega. Proxima etapa recomendada: `Domain 8C - MessageTemplateService foundation`.
## Atualizacao Domain 8C - MessageTemplateService foundation

`app/services/message_template_service.py` opera somente o catalogo interno de `MessageTemplate`.

- cria registros com identidade logica versionada e validada por workspace;
- consulta por ID, workspace e identidade exata;
- lista templates por filtros, versoes e status interno `active`;
- atualiza somente o status interno de forma controlada;
- registra status externo ja observado e `last_synced_at`, sem consultar provider;
- cria uma nova versao explicita sem sobrescrever ou arquivar a anterior;
- usa `flush` e deixa o commit para o chamador.

O service nao e guard, nao renderiza, nao chama Meta/WhatsApp, nao sincroniza provider, nao cria outbox e nao autoriza entrega. `active` e `approved` continuam sendo fatos de catalogo, nao permissao operacional. Os testes do service ficam em `app/tests/test_message_template_service.py`.

Nao houve migration, alteracao de scheduler, webhook, parser, `ReminderRule`, `ReminderJob` ou `OutboundMessage`. Proxima etapa recomendada: `Domain 8D - Template compatibility and safety tests`.
## Atualizacao Domain 8D - Template compatibility and safety tests

`app/tests/test_message_template_safety.py` valida que o catalogo de templates e seus status permanecem isolados do runtime.

- nao altera Reminder, PendingReminder, ReminderRule, ReminderJob ou OutboundMessage;
- nao cria nem modifica ConsentLog ou OptOutLog;
- nao chama provider, Meta/WhatsApp, renderer, scheduler ou outbox;
- preserva isolamento por workspace e identidade por idioma, ambiente, provider, canal, conta e versao;
- preserva versoes anteriores e nao substitui `template_key` de rules ou jobs;
- confirma que `template_key`, `active`, `approved` e `active + approved` nao autorizam entrega.

Nao houve migration, model novo, guard ou integracao funcional. Proxima etapa recomendada: `Domain 8E - TemplateGuard foundation`.
## Atualizacao Domain 8E - TemplateGuard foundation

`app/services/template_guard.py` avalia compatibilidade do catalogo de templates de forma somente leitura.

- recebe identidade completa, versao obrigatoria, categoria, finalidade, variaveis e instante de avaliacao;
- retorna decisao `eligible`, `ineligible` ou `indeterminate` com reason code estavel;
- exige freshness explicita de `last_synced_at` configurada pelo chamador;
- avalia em ordem: identidade, status interno, status externo, freshness, validade, categoria, finalidade e variaveis;
- valida somente nomes e obrigatoriedade de variaveis, sem renderizar ou interpretar tipos completos;
- nao altera templates, rules, jobs, outbox, consentimento ou opt-out.

`eligible` representa apenas compatibilidade template-level e nao autoriza entrega completa. Nao houve migration, provider, renderer, sync ou integracao operacional. Os testes ficam em `app/tests/test_template_guard.py`. Proxima etapa recomendada: `Domain 8F - TemplateGuard compatibility and safety tests`.

## Atualizacao Domain 8F - TemplateGuard compatibility and safety tests

`app/tests/test_template_guard_safety.py` adiciona 30 testes para consolidar a fronteira do `TemplateGuard`.

- confirma determinismo, identidade exata sem fallback e precedencia de reason codes;
- cobre freshness, validade, category, purpose e schema estrutural de variaveis;
- confirma imutabilidade, detalhes minimizados e ausencia de valores sensiveis;
- confirma que a avaliacao nao altera template, rules, jobs, outbox, ConsentLog ou OptOutLog;
- confirma ausencia de renderer, provider, Meta/WhatsApp e autorizacao completa de entrega.

O guard continua somente template-level: `eligible` nao autoriza entrega, `ineligible` nao cancela artefatos e `indeterminate` nao se converte em aprovacao. Nao houve migration, model ou integracao funcional. O drift historico do Alembic permanece fora deste dominio. Proxima etapa recomendada: `Domain 9A - OptOutGuard foundation`.

## Atualizacao Domain 9A - OptOutGuard foundation

`app/services/opt_out_guard.py` interpreta o historico de opt-out de forma somente leitura.

- recebe workspace, contact, channel, destination, scope e instante de avaliacao;
- consulta o estado do scope exato e do scope `all` no mesmo instante;
- retorna `blocked`, `not_blocked` ou `indeterminate` com reason code estavel;
- prioriza qualquer `opted_out` aplicavel sobre reentrada de outro scope;
- nao expoe destination, historico, metadata ou reason livre no resultado;
- nao altera OptOutLog, consentimento, rules, jobs ou outbox e nao chama provider.

`not_blocked` significa somente ausencia de bloqueio por opt-out; nao autoriza entrega. Nao houve migration, model ou integracao operacional. O drift historico do Alembic permanece fora deste dominio. Os testes ficam em `app/tests/test_opt_out_guard.py`. Proxima etapa recomendada: `Domain 9B - OptOutGuard compatibility and safety tests`.

## Atualizacao Domain 9B - OptOutGuard compatibility and safety tests

`app/tests/test_opt_out_guard_safety.py` adiciona testes dedicados de seguranca e compatibilidade do guard.

- confirma isolamento do legado, rules, jobs, outbox, consentimento, templates e provider;
- confirma precedencia entre scope exato e `all`, inclusive reentrada e empates temporais;
- confirma isolamento por workspace, contact, channel e destination;
- confirma que o resultado e minimizado, deterministico e sem dados pessoais;
- confirma que `blocked`, `not_blocked` e `indeterminate` nao executam efeitos operacionais.

Nao houve migration, model ou integracao funcional. `blocked` nao cancela jobs e `not_blocked` nao autoriza entrega. O drift historico do Alembic permanece fora deste dominio. Proxima etapa recomendada: `Domain 10A - ConsentGuard foundation`.

## Atualizacao Domain 10A - ConsentGuard foundation

Foi adicionado `app/services/consent_guard.py` com `ConsentGuard`, uma camada read-only para interpretar consentimento no contexto exato de workspace, contact, channel, destination, consent type e instante avaliado. O guard consulta somente `ConsentLogService.resolve_consent_state()`; o service continua responsavel por isolamento, `as_of`, expiracao e empate que favorece revogacao.

O resultado e imutavel e minimizado para decisao, reason code, instante, consent type e estado. `granted` retorna `satisfied`; `revoked`, `expired` e `unknown` retornam `not_satisfied`; estado inesperado retorna `indeterminate`. Nao ha fallback entre tipos, escrita de logs, integracao com outros guards, jobs, outbox, scheduler, webhook ou parser. `satisfied` nao autoriza entrega. Proxima etapa recomendada: `Domain 10B - ConsentGuard compatibility and safety tests`.

## Atualizacao Domain 10B - ConsentGuard compatibility and safety tests

Foi criado `app/tests/test_consent_guard_safety.py` para consolidar a seguranca de `ConsentGuard`. A suite confirma que a avaliacao usa apenas a identidade e o consent type exatos, preserva o comportamento temporal do service, favorece revogacao em empate e nao usa fallback entre workspace, contact, channel, destination ou tipo.

Os testes tambem comprovam que qualquer decisao permanece read-only para ConsentLog, OptOutLog, reminders, rules, jobs e outbox. Nao existe composicao com OptOutGuard ou TemplateGuard, chamada externa ou autorizacao completa de entrega. `satisfied` continua sendo apenas consent-level. Proxima etapa recomendada: `Domain 11A - Channel Policy design`.

## Atualizacao Domain 11A - Channel Policy design

Foi criado `docs/CHANNEL_POLICY_DESIGN.md`, documento exclusivamente arquitetural para a futura `ChannelPolicyRule`. Ele define politica por workspace, channel e environment exatos, wildcards explicitos para purpose e recipient role, vigencia inclusiva, default deny e resolucao deterministica por especificidade com `deny` vencedor em empate.

Nao ha model, migration, service, guard ou integracao operacional. A futura Channel Policy nao avaliara consentimento, opt-out, template, provider, destination ou envio; uma decisao `allowed` sera apenas channel-policy-level e dependera de composicao futura por Delivery Eligibility. Proxima etapa recomendada: `Domain 11B - ChannelPolicyRule model foundation`.

## Atualizacao Domain 11B - ChannelPolicyRule model foundation

Foi adicionado `app/models/channel_policy_rule.py` com a entidade persistente `ChannelPolicyRule`, ligada a `Workspace` por relacionamento bidirecional sem cascade destrutivo. A tabela `channel_policy_rules` armazena channel, purpose, recipient role, environment, effect, status, vigencia opcional, source, reason, metadata e timestamps UTC.

A migration `0014_channel_policy_rule_foundation` cria somente essa tabela, constraints de dominio e periodo e indices tenant-scoped para workspace, channel/environment, status e matching. Nao ha seed, regra default ou backfill. O model nao resolve precedencia e nao autoriza entrega.

Nao foi criada unique constraint: regras repetidas ou conflitantes permanecem representaveis para historico, e periodos opcionais com `NULL` nao oferecem uma semantica de unicidade portavel suficiente entre SQLite e PostgreSQL. A futura prevencao de duplicata exata ficara no `ChannelPolicyService`. Nao existem service, guard, Delivery Eligibility nem integracao com jobs/outbox nesta etapa. Proxima etapa recomendada: `Domain 11C - ChannelPolicyService foundation`.

## Atualizacao Domain 11C - ChannelPolicyService foundation

Foi adicionado `app/services/channel_policy_service.py`, responsavel somente pelo catalogo persistente de Channel Policy. A API publica cria regras, consulta por ID e workspace, lista regras administrativas ou por dimensoes exatas, lista candidatas e permite atualizar status ou a vigencia de uma regra `draft`.

A criacao valida workspace, dominios, trim, timestamps, periodo, source, reason e metadata JSON; usa `flush()` sem commit. Duplicata exata usa pre-filtro por campos escalares dentro do workspace e compara source, reason e metadata estruturalmente em Python. Conflitos, efeitos opostos e periodos distintos continuam coexistindo.

A listagem de candidatas exige workspace, channel e environment exatos, status `active`, vigencia inclusiva e equality ou wildcard explicito para purpose e recipient role. Ela retorna todas as regras aplicaveis em ordem neutra, sem resolver especificidade, allow/deny ou default deny. Nao ha guard, Delivery Eligibility, integracao com jobs/outbox, provider, webhook ou scheduler. Proxima etapa recomendada: `Domain 11D - ChannelPolicyService compatibility and safety tests`.

## Atualizacao Domain 11D - ChannelPolicyService compatibility and safety tests

Foi criado `app/tests/test_channel_policy_service_safety.py` com testes dedicados de compatibilidade e seguranca. A suite confirma que os modulos legados de webhook, parser e scheduler nao importam `ChannelPolicyService` e que criar ou consultar regras nao altera reminders, pending reminders, rules, jobs, outbox, templates ou logs.

Os testes confirmam isolamento por workspace, duplicata exata com metadata estrutural, conflitos allow/deny preservados, colecao vazia sem default deny, vigencia inclusiva, normalizacao UTC de datetime ingenuo, ordem deterministica e consultas read-only. Criacao e updates usam `flush()` sem commit e o rollback do chamador desfaz as mudancas; somente `draft` altera vigencia.

A API permanece limitada a administracao persistente, sem update generico, guard, decisao, provider, Delivery Eligibility, webhook, scheduler ou outbox. O risco de concorrencia sem unique constraint permanece documentado. Proxima etapa recomendada: `Domain 11E - ChannelPolicyGuard foundation`.

## Domain 11E - ChannelPolicyGuard foundation

`app/services/channel_policy_guard.py` adiciona a interpretacao read-only da politica interna de canal. `ChannelPolicyGuard.evaluate()` recebe um `ChannelPolicyContext` imutavel com workspace, channel, purpose, recipient role, environment e instante; chama `ChannelPolicyService.list_candidate_rules()` uma vez e devolve `ChannelPolicyResult` minimizado.

A decisao usa `exact/exact > exact/all > all/exact > all/all`. Sem candidata, retorna `not_allowed/no_matching_policy`; no maior nivel, deny vence allow. Candidatos estruturalmente inesperados retornam `indeterminate/state_indeterminate`. O menor ID elegivel representa o resultado de forma deterministica. O guard nao grava dados, nao chama outros guards, jobs, outbox ou provider, e `allowed` nao autoriza entrega completa.

`app/tests/test_channel_policy_guard.py` cobre validacao de contexto, matching, especificidade, conflitos, duplicatas, determinismo, isolamento por workspace, normalizacao UTC, resultado minimizado e ausencia de mutacao. Alembic permanece em `0014_channel_policy_rule_foundation`; o drift de quatro indices historicos continua fora de escopo. Proxima etapa recomendada: `Domain 11F - ChannelPolicyGuard compatibility and safety tests`.

## Domain 11F - ChannelPolicyGuard compatibility and safety tests

`app/tests/test_channel_policy_guard_safety.py` adiciona 33 testes de seguranca e compatibilidade para a camada Channel Policy. A suite confirma que webhook, parser e scheduler legados nao importam o guard e que avaliar `allowed`, `not_allowed`, `indeterminate` ou default deny nao altera reminders, pending reminders, rules, jobs, outbox, consentimento, opt-out ou templates.

Os testes verificam consulta unica ao service, contexto concreto com UTC, ranking `exact/exact > exact/all > all/exact > all/all`, descarte de niveis inferiores, deny em empate, duplicatas, menor ID deterministico e isolamento por workspace. Candidatos inconsistentes retornam `indeterminate` sem fallback permissivo e o resultado nao expoe dados administrativos. Nenhuma regra e persistida automaticamente, nenhum provider e chamado e `allowed` nao autoriza entrega completa.

Alembic permanece em `0014_channel_policy_rule_foundation`; o drift de quatro indices historicos continua fora de escopo. Proxima etapa recomendada: `Domain 12A - Delivery Eligibility design`.

## Domain 12A - Delivery Eligibility design

- `docs/DELIVERY_ELIGIBILITY_DESIGN.md`: especificacao da composicao read-only entre `OptOutGuard`, `ConsentGuard`, `ChannelPolicyGuard` e `TemplateGuard`.
- Estado atual: design concluido e consumido pela foundation da Domain 12B.
- Decisao central: apenas os quatro estados positivos produzem `eligible`; bloqueios explicitos vencem estados indeterminados e qualquer incerteza permanece fail-closed.
- Fronteira: Delivery Eligibility nao cria job, outbox, lock, tentativa nem envio e nao chama provider.
- Banco: nenhuma alteracao; Alembic permanece em `0014_channel_policy_rule_foundation`.
- Proxima etapa: `Domain 12C - DeliveryEligibility compatibility and safety tests`.

## Domain 12A.1 - Purpose, Consent and Opt-Out Mapping Decision

`docs/DELIVERY_ELIGIBILITY_PURPOSE_MAPPING_DECISION.md` is the canonical source for the approved purpose, consent type, and opt-out scope mappings. Approved pairs are `appointment_reminder -> reminder/reminder`, `appointment_confirmation -> confirmation/transactional`, `reschedule -> transactional/transactional`, operational `follow_up -> support/transactional`, and `marketing_campaign -> marketing/marketing`.

`authentication` remains blocked without an approved eligibility mapping. Unknown, ambiguous, unapproved, or incomplete mappings must fail validation without fallback. The approved mapping is consumed by the completed Domain 12B foundation and protected by Domain 12C safety tests.

## Domain 12B - DeliveryEligibility foundation

- `app/services/delivery_eligibility_service.py`: composicao read-only dos quatro guards obrigatorios, com contexto canonico, instante unico e mapeamento fechado de purpose.
- `app/tests/test_delivery_eligibility_service.py`: testes de contexto, mapeamento, agregacao, determinismo, imutabilidade, minimizacao e contratos invalidos.
- Somente quatro resultados positivos produzem `eligible`; negativo explicito prevalece sobre indeterminate e qualquer incerteza permanece fail-closed.
- Os guards sao avaliados uma vez, na ordem OptOut, Consent, Channel Policy e Template, sem short-circuit nos retornos normais.
- O resultado agregado e minimizado e nao expoe destination, variables, metadata ou resultados completos dos guards.
- Nao ha sessao, escrita, migration, job, outbox, scheduler, webhook, provider ou envio no componente.
- Alembic permanece em `0014_channel_policy_rule_foundation`; a proxima etapa e `Domain 13A - Delivery Guard design`.

## Domain 12C - DeliveryEligibility compatibility and safety tests

- `app/tests/test_delivery_eligibility_safety.py`: testes integrados com os quatro guards e services reais, sessao SQLite e dados tenant-scoped.
- Estado atual: design concluido, mapeamento aprovado, foundation concluida e safety tests concluidos, sem integracao operacional.
- Cobre elegibilidade completa, bloqueios, isolamento por workspace/destination, purpose aprovado, `authentication`, short-circuit, imutabilidade e minimizacao.
- Confirma que `evaluate` nao grava dados, nao cria jobs/outbox, nao altera scheduler, webhook ou endpoints, e nao chama provider ou WhatsApp real.
- Proxima etapa: `Domain 13A - Delivery Guard design`, exclusivamente documental.

## Domain 13A - Delivery Guard design

- `docs/DELIVERY_GUARD_DESIGN.md`: especificacao read-only da seguranca operacional entre eligibility e preparacao transacional.
- Nome e API: `DeliveryGuard.evaluate(context)`, com `passed`, `blocked` e `indeterminate`.
- Fluxo futuro: `DeliveryEligibilityService -> DeliveryGuard -> DeliveryPreparationService transacional -> OutboundMessage -> Dispatcher -> Provider`.
- O guard observa job, freshness, tentativas, lock/lease, outbox e dimensoes operacionais, mas nao adquire lock, nao cria outbox e nao chama provider.
- Lacunas atuais: tentativa opcional, lock sem expiracao, vinculo job/outbox insuficiente e ausencia de snapshot de environment/destination/route.
- Nenhum codigo, teste, model, schema ou migration foi alterado.
- Proxima etapa: `Domain 13A.1 - Delivery preparation schema and binding decision`, documental.
## Domain 13A.1 - Delivery preparation schema and binding decision

- `docs/DELIVERY_PREPARATION_SCHEMA_BINDING_DECISION.md`: fonte canonica para schema, binding, lease, attempts, environment, route, migration e backfill.
- Fluxo futuro: `ReminderJob -> DeliveryEligibilityService -> DeliveryGuard -> DeliveryPreparationService -> OutboundMessage tenant-scoped -> Dispatcher -> Provider`.
- Vinculo canonico: `OutboundMessage.reminder_job_id`; o link antigo no job sera deprecado.
- Cardinalidade: zero ou uma outbox por job, protegida por unique no banco.
- Lease futura: `locked_at`, `locked_by`, `lock_expires_at` e `lock_token`.
- Outbox de job tera workspace, destination generica, environment, purpose e provider route como snapshot.
- Nenhuma migration ou integracao operacional foi criada.
- Proxima etapa: `Domain 13B - Delivery preparation schema foundation`.

## Domain 13B - Delivery preparation schema foundation

- `app/models/reminder_job.py`: adiciona environment, lease e constraints de attempts, sem executar claim.
- `app/models/outbound_message.py`: adiciona workspace, reverse link canonico, destination e snapshots operacionais.
- `alembic/versions/0015_delivery_preparation_schema_foundation.py`: migration aditiva, backfill fail-closed e downgrade controlado.
- `app/tests/test_delivery_preparation_schema_foundation.py`: schema real, ORM, unique, tenant scope, lease, attempts e legado.
- `app/tests/test_delivery_preparation_schema_migration.py`: banco limpo, upgrade, downgrade, re-upgrade e conflitos.
- Vinculo canonico: `OutboundMessage.reminder_job_id`; no maximo uma outbox por job.
- O link `ReminderJob.outbound_message_id` continua apenas como compatibilidade view-only.
- Schema disponivel nao significa fluxo operacional: nenhum claim, guard, scheduler, dispatcher ou provider foi conectado.
- Alembic atual: `0015_delivery_preparation_schema_foundation (head)`.
- Proxima etapa: `Domain 13C - Delivery preparation schema compatibility and safety tests`.

## Domain 13C - Delivery preparation schema compatibility and safety tests

- `app/tests/test_delivery_preparation_schema_safety.py`: 34 testes SQLite para unique, FK composta, dual-FK, ORM, lease, attempts, environment, snapshots e ciclos de migration.
- `app/tests/test_delivery_preparation_postgresql.py`: 5 testes opt-in para constraints reais, concorrencia, migration e `alembic check` em schema PostgreSQL descartavel.
- Safety portatil aprovada; model e migration permanecem inalterados.
- PostgreSQL nao executado por ausencia de URL explicita de teste e Docker local indisponivel.
- Estado: schema foundation -> compatibility and safety portatil validada -> PostgreSQL ainda bloqueante -> claim ainda nao implementado.
- Alembic atual: `0015_delivery_preparation_schema_foundation (head)`.
- Proxima etapa: `Domain 13C.1 - PostgreSQL delivery preparation safety validation`.

## Domain 13C.1 - Alembic e PostgreSQL

- `alembic/env.py`: escapa percentuais para o `ConfigParser` sem modificar a URL logica e garante capacidade da tabela tecnica de versao no PostgreSQL.
- `alembic/versions/0004_pending_reminders_multiturn.py`: usa expressoes de backfill compativeis com SQLite e PostgreSQL.
- `app/tests/test_database_bootstrap.py`: cobre percent-encoding, revision IDs longos e SQL por dialeto.
- `app/tests/test_delivery_preparation_postgresql.py`: executa cinco cenarios reais com URL protegida e drift filtrado para operacoes efetivas.
- PostgreSQL 16 descartavel: `5 passed` duas vezes, zero skips.
- Suite completa com PostgreSQL: `1348 passed`.
- Alembic atual: `0015_delivery_preparation_schema_foundation (head)`; nenhum drift novo.
- Nenhum model, migration `0015` ou fluxo operacional foi alterado.
- Proxima etapa: `Domain 13D - Claim and lease service design`.

## Domain 13D - Claim and lease service design

- `docs/CLAIM_AND_LEASE_SERVICE_DESIGN.md`: contrato canonico e autossuficiente do futuro claim/lease.
- `ReminderJobClaimService`: ownership temporario tenant/environment-scoped; ainda nao implementado.
- APIs futuras: `claim_job`, `claim_due_jobs`, `renew_claim`, `release_claim` e `validate_claim`.
- Claim individual: update condicional; batch PostgreSQL: `FOR UPDATE SKIP LOCKED`; SQLite: single-worker.
- Claim administra lease e attempts de preparacao, nao eligibility, guard, outbox, scheduler, dispatcher ou provider.
- Fluxo futuro: claim -> eligibility -> DeliveryGuard -> preparation transaction -> outbox -> dispatcher.
- Nenhum codigo, model, migration, teste ou configuracao foi alterado na Domain 13D.
- Proxima etapa: `Domain 13E - Claim and lease service foundation`.

## Domain 13E - ReminderJobClaimService foundation

- `app/services/reminder_job_claim_service.py`: ownership temporario tenant/environment-scoped, sem commit interno.
- `app/tests/test_reminder_job_claim_service.py`: `65` testes funcionais SQLite.
- `app/tests/test_reminder_job_claim_service_postgresql.py`: `5` testes PostgreSQL basicos e opt-in.
- APIs: `claim_job`, `claim_due_jobs`, `renew_claim`, `release_claim` e `validate_claim`.
- PostgreSQL: clock do banco, update condicional individual e batch `FOR UPDATE SKIP LOCKED`.
- SQLite: clock UTC injetavel, single-worker e batch limitado a um.
- Fronteira: nao cria outbox, nao executa eligibility/guard, nao chama scheduler, worker, dispatcher ou provider.
- Alembic: `0015_delivery_preparation_schema_foundation (head)`; nenhuma migration nova.
- Proxima etapa: `Domain 13F - Claim and lease PostgreSQL concurrency safety`.
## Domain 13F - Claim and lease PostgreSQL concurrency safety

- `app/tests/test_reminder_job_claim_concurrency_postgresql.py`: 13 cenarios concorrentes PostgreSQL com sessoes e transacoes independentes.
- Claim individual: um vencedor sob dois ou dez workers; attempts atomicas.
- Batch: conjuntos disjuntos, limites preservados e `FOR UPDATE SKIP LOCKED` comprovado com row lock real.
- Recovery: reclaim unico, stale token bloqueado, renew/reclaim e release seguros.
- Transacoes: rollback externo desfaz lease e attempts; lock timeout e propagado.
- Escopo: workspace e environment preservados; outbox e estados ambiguos permanecem fail-closed.
- Estado: ClaimService foundation -> PostgreSQL concurrency validated -> ainda nao integrado ao fluxo operacional.
- Validacao: cinco execucoes com `13 passed`; suite PostgreSQL `1431 passed`.
- Alembic: `0015_delivery_preparation_schema_foundation (head)`; nenhuma migration.
- Proxima etapa: `Domain 13G - Delivery preparation transaction design`.

## Domain 13G - Delivery preparation transaction design

- `docs/DELIVERY_PREPARATION_TRANSACTION_DESIGN.md`: contrato canonico da futura Transacao B.
- `DeliveryPreparationService`: componente futuro; exige claim adquirido e nao faz dispatch.
- Fluxo: claim -> ownership -> eligibility -> DeliveryGuard -> snapshot -> outbox -> job finalizado.
- Transacao B: `READ COMMITTED`, row lock, owner/token, lease ativa e update final condicional.
- Um `evaluated_at` do banco e compartilhado por eligibility, guard e snapshot.
- Sucesso: `locked -> sent_to_outbox`, outbox canonica unica e lease limpa.
- Bloqueio explicito: `locked -> skipped`, sem outbox; indeterminate faz rollback.
- Idempotencia: chave derivada do job, unique no binding e `AlreadyPrepared` somente com snapshot consistente.
- Fronteira: nenhuma chamada externa, scheduler, dispatcher, provider ou commit interno.
- Estado: somente design; `DeliveryGuard` e preparation executavel ainda nao existem.
- Alembic: `0015_delivery_preparation_schema_foundation (head)`; nenhuma migration nova.
- Proxima etapa: `Domain 13H - DeliveryGuard foundation`.

## Domain 13H - DeliveryGuard foundation

- `app/services/delivery_guard.py`: seguranca operacional read-only antes da futura preparation.
- API: `DeliveryGuard(db, eligibility_max_age=...).evaluate(context)`.
- DTOs: context, eligibility evidence, check summaries e result imutaveis.
- Decisions: `passed`, `blocked`, `indeterminate`; blocked vence indeterminate.
- Checks: eligibility/freshness, job, estado, schedule, attempts, outbox, lease, environment, channel, destination, route estrutural e production gate.
- Tenant scope: job, recipient, rule, event e outbox consultados por workspace.
- Fronteira: nao adquire claim, nao valida token autoritativamente, nao cria outbox e nao chama provider.
- Production: bloqueada por `production_not_authorized`.
- Testes foundation: `app/tests/test_delivery_guard.py`, 61 cenarios.
- Suite normal: `1469 passed, 23 skipped`; PostgreSQL obrigatorio: `1492 passed`.
- Nenhum model ou migration alterado; Alembic permanece em `0015_delivery_preparation_schema_foundation (head)`.
- Proxima etapa: `Domain 13I - DeliveryGuard safety`.

## Atualizacao Domain 13I - DeliveryGuard safety

- `app/tests/test_delivery_guard_safety.py`: 110 casos adversariais SQLite para precedencia, freshness, tenant isolation, estados parciais, determinismo, PII, read-only e autoflush.
- `app/tests/test_delivery_guard_postgresql.py`: cinco casos PostgreSQL reais para tenant, timezone, `READ COMMITTED`, row locks e read-only.
- Estado: DeliveryGuard foundation implementada, safety validada e pronta para ser consumida pela futura preparation foundation.
- `app/services/delivery_guard.py` permaneceu inalterado; nenhum falso `passed` foi encontrado.
- Suite normal: `1579 passed, 28 skipped`; PostgreSQL obrigatorio: `1607 passed`, zero skips.
- Alembic permanece em `0015_delivery_preparation_schema_foundation (head)`; nenhuma migration ou model foi alterado.
- Proxima etapa: `Domain 13J - Delivery preparation transaction foundation`.

## Atualizacao Domain 13J - Delivery preparation transaction foundation

- `app/services/delivery_preparation_service.py`: prepara um job previamente claimed, cria ou reconcilia a intencao persistente na outbox e finaliza job e lease sem commit interno; nao envia mensagens.
- `app/tests/test_delivery_preparation_service.py`: 50 casos SQLite para contratos, ownership, eligibility, guard, snapshot, idempotencia, savepoint e rollback externo.
- `app/tests/test_delivery_preparation_service_postgresql.py`: nove casos PostgreSQL para row lock, clocks do banco, `ON CONFLICT`, ownership final, `AlreadyPrepared`, rollback e isolamento.
- Binding canonico: `OutboundMessage.reminder_job_id`; o link legado nao recebe dual-write.
- Estado: suite normal `1629 passed, 37 skipped`; PostgreSQL obrigatorio `1666 passed`, zero skips; Alembic em `0015_delivery_preparation_schema_foundation (head)`.
- Fronteira: cria intencao persistente, nao chama provider e nao envia.
- Proxima etapa: `Domain 13K - Delivery preparation PostgreSQL concurrency safety`.

## Atualizacao Domain 13K - Delivery preparation PostgreSQL concurrency safety

- `app/tests/test_delivery_preparation_service_concurrency_postgresql.py`: 24 cenarios com sessoes independentes, row lock real, commit/rollback, dez workers, reclaim, stale token, lease expirada, unique races, savepoint e isolamento.
- `DeliveryPreparationService`: foundation implementada e concorrencia PostgreSQL validada; nenhum defeito de producao foi encontrado e o arquivo permaneceu inalterado.
- Garantia: exatamente uma outbox por job, lease final coerente e attempts alteradas somente por claim novo.
- Cinco execucoes consecutivas: `24 passed`, zero skips, falhas, deadlocks ou flakiness.
- Regressao local relacionada: `394 passed`; regressao PostgreSQL relacionada: `61 passed`.
- Alembic permanece em `0015_delivery_preparation_schema_foundation (head)`; nenhum model ou migration foi alterado.
- Fronteira: ainda sem resolver operacional concreto, snapshot builder concreto, dispatcher, provider ou envio.
- Proxima etapa: `Domain 13L - Delivery preparation context and snapshot design`.
- Suite final: `1629 passed, 61 skipped`; PostgreSQL obrigatorio: `1690 passed`, zero skips.

## Atualizacao Domain 13L - Contexto e snapshot futuros

```text
DeliveryPreparationContextResolver
-> recebe Session e ReminderJob ja row-locked
-> faz leitura tenant-scoped, read-only e sem segundo SELECT do job

DeliveryPreparationSnapshotBuilder
-> recebe contexto + eligibility + guard + evaluated_at
-> faz transformacao pura, imutavel e deterministica
```

Ambos continuam futuros. O documento canonico e
`docs/DELIVERY_PREPARATION_CONTEXT_AND_SNAPSHOT_DESIGN.md`. O schema atual nao
oferece bindings suficientes de purpose, template e provider route nem snapshot
de template ID/version/fingerprint. Nenhum codigo ou migration foi criado.
Proxima etapa: `Domain 13M - Delivery preparation snapshot schema foundation`.

## Atualizacao Domain 13M - Delivery preparation snapshot schema foundation

- `alembic/versions/0016_delivery_preparation_snapshot_schema_foundation.py` adiciona os bindings persistentes sem backfill e preserva registros legados com campos nulos.
- `ReminderJob` passa a oferecer binding imutavel de `purpose`, template tenant-scoped e rota explicita por `provider`, `provider_account_reference` e `provider_route_key`, vinculada ao `environment` do job.
- `OutboundMessage` passa a oferecer snapshot auditavel de template por identidade, versao e fingerprint, com bundle all-null/all-set.
- `MessageTemplate` possui identidade auxiliar unica por `(workspace_id, id)` para suportar as FKs compostas tenant-scoped do job e da outbox.
- Resolver, builder e fluxos operacionais permanecem inalterados; nenhum binding e preenchido automaticamente.
- Alembic esta em `0016_delivery_preparation_snapshot_schema_foundation (head)`; suite normal `1674 passed, 68 skipped` e PostgreSQL obrigatorio `1742 passed`, zero skips.
- Proxima etapa: `Domain 13N - DeliveryPreparationContextResolver foundation`.

## Atualizacao Domain 13N - DeliveryPreparationContextResolver foundation

- `app/services/delivery_preparation_context_resolver.py`: carrega contexto autoritativo tenant-scoped a partir do job ja carregado.
- API: `resolve(job, workspace_id, environment, evaluated_at)`.
- Query plan: Event, ReminderRule, NotificationRecipient, Contact e MessageTemplate; cinco SELECTs, todos por workspace e sem locks.
- Fronteira: nao consulta novamente ReminderJob, nao executa eligibility ou DeliveryGuard, nao cria snapshot/outbox e nao chama provider.
- Destination vem exclusivamente do recipient; Contact e somente cross-check; purpose/template/route usam bindings persistidos.
- Testes: local `41 passed`, regressao `627 passed`, normal `1715 passed, 73 skipped`; PostgreSQL `5 passed` duas vezes, regressao `73 passed`, completa `1788 passed` sem skips.
- Alembic permanece em `0016_delivery_preparation_snapshot_schema_foundation (head)`; nenhuma migration ou model alterado.
- Proxima etapa: `Domain 13O - DeliveryPreparationSnapshotBuilder foundation`.

## Atualizacao Domain 13O - DeliveryPreparationSnapshotBuilder foundation

- `app/services/delivery_preparation_snapshot_builder.py`: transforma contexto e evidencias aprovadas em snapshot imutavel.
- API: `build(context, eligibility_result, guard_result, evaluated_at)`.
- Fronteira: nenhuma Session, query, clock, UUID, environment global, rede, provider ou criacao de outbox.
- Snapshot: workspace/job, destination/channel/environment/purpose, provider/account/route, template ID/version/fingerprint, freshness, message snapshot, max attempts e idempotency key.
- Idempotency: `reminder-job:{sha256(seed UTF-8)}:delivery:v1`; seed nao e persistida nem exposta.
- Template: fingerprint copiado; provider template name/language preservados; variables nao vazias falham fechado sem registry canonico.
- Compatibilidade: helper de persistencia reconhece template snapshot, mas nenhuma integracao default foi adicionada ao DeliveryPreparationService.
- Testes: builder `81 passed`, dirigida `491 passed`, regressao `539 passed`, normal `1796 passed, 73 skipped`; PostgreSQL `1869 passed`, zero skips.
- Alembic permanece em `0016_delivery_preparation_snapshot_schema_foundation (head)`; nenhuma migration ou model alterado.
- Proxima etapa: `Domain 13P - Context resolver and snapshot builder integration safety`.
## Atualizacao Domain 13P - Composition point de preparation

- `app/services/delivery_preparation_composition.py`: factory explicita dos componentes concretos.
- `app/services/delivery_preparation_service.py`: orquestra o contrato completo e persiste somente OutboundMessage/ReminderJob.
- `app/tests/test_delivery_preparation_integration.py`: integracao SQLite real e safety transacional.
- `app/tests/test_delivery_preparation_integration_postgresql.py`: clock, row lock, visibility e rollback reais.

Fluxo atual:

```text
ClaimService
-> DeliveryPreparationService
-> DeliveryPreparationContextResolver
-> DeliveryEligibilityService
-> DeliveryGuard
-> DeliveryPreparationSnapshotBuilder
-> OutboundMessage
```

Os quatro componentes stateful compartilham a Session do chamador; o builder e
puro. O fluxo termina na outbox e nao chama scheduler, dispatcher, provider,
HTTP ou Meta. Alembic permanece em 0016 e producao nao esta autorizada.

## Atualizacao Domain 13Q - Rendering futuro

Componentes planejados, ainda inexistentes:

```text
DeliveryPreparationContextResolver
-> DeliveryTemplateVariableResolver
-> DeliveryEligibilityService
-> DeliveryGuard
-> DeliveryTemplateRenderer
-> ProviderTemplateComponentBuilder
-> DeliveryPreparationSnapshotBuilder
-> OutboundMessage
```

VariableResolver usara a Session do preparation e somente fontes allowlisted.
Renderer e component builder serao puros. O dispatcher futuro recebera
components ja resolvidos e nao podera escolher template ou re-renderizar.

Antes da implementacao, Domain 13R devera criar bindings de rendering version,
destination normalization version, recipient role/provider template ID na
outbox e rendered components fingerprint. Nenhum componente funcional foi
adicionado na Domain 13Q.

## Atualizacao Domain 13R - Schema de rendering e provider components

- `alembic/versions/0017_template_rendering_provider_component_schema_foundation.py` adiciona sete colunas nullable, sem defaults e sem backfill;
- `MessageTemplate` passa a expor `rendering_version`;
- `NotificationRecipient` passa a expor `destination_normalization_version`;
- `OutboundMessage` passa a expor `recipient_role`, normalization version, provider template ID, rendering version e rendered components fingerprint;
- constraints nomeadas preservam legado all-null e rejeitam estados parciais ou versoes/roles fora do contrato;
- nenhum service usa os novos campos por default; preparation, scheduler, webhook, outbox operacional e envio permanecem funcionalmente inalterados;
- Alembic atual: `0017_template_rendering_provider_component_schema_foundation (head)`;
- validacao: `1895 passed, 90 skipped` no perfil normal e `1985 passed`, zero skips, com PostgreSQL real descartavel;
- proxima etapa: `Domain 13S - DeliveryTemplateVariableResolver foundation`.

## Atualizacao Domain 13S - DeliveryTemplateVariableResolver foundation

- `app/services/delivery_template_variable_resolver.py` adiciona resolver read-only e fail-closed;
- registry v1 permite somente `workspace_name`, `recipient_name`, `event_date` e `event_time`;
- Workspace, Contact e Event sao consultados por IDs do contexto e filtros de tenant;
- schema vazio executa zero queries; schema nao vazio exige shape, tipos e posicoes estritos;
- datas e horarios sao devolvidos tipados apos conversao por timezone IANA do Event;
- resultados sao imutaveis e valores pessoais ficam fora de `repr`, erros e logs;
- nao houve model, migration, alteracao de Alembic ou integracao com preparation/outbox;
- Alembic permanece em `0017_template_rendering_provider_component_schema_foundation (head)`;
- proxima etapa: `Domain 13T - DeliveryTemplateRenderer foundation`.
## Atualizacao Domain 13T - DeliveryTemplateRenderer foundation

- `app/services/delivery_template_renderer.py` adiciona renderer puro e deterministico;
- DTOs frozen representam definition, components, parameters e resultado provider-agnostic;
- parser proprio aceita somente `{{variable_name}}` e executa uma unica passagem;
- language suportada e exatamente `pt_BR`; rendering version e `restricted-components-v1`;
- string, date e time usam formatters explicitos, sem timezone ou locale global;
- Unicode NFC, controles, linhas e limites provider-agnostic sao validados;
- template content fingerprint e validado estruturalmente; rendered fingerprint permanece no futuro builder;
- nenhum model, migration, Session, banco, outbox, provider ou integracao foi adicionado;
- Alembic permanece em `0017_template_rendering_provider_component_schema_foundation (head)`;
- proxima etapa: `Domain 13U - ProviderTemplateComponentBuilder foundation`.
## Atualizacao Domain 13U - ProviderTemplateComponentBuilder foundation

- `app/services/provider_template_component_builder.py` adiciona builder puro e deterministico;
- DTOs frozen representam provider identity, components, parameters e resultado;
- identity contem somente bindings necessarios, sem destination, account, route ou credentials;
- v1 aceita header textual opcional e body obrigatorio; buttons falham fechado;
- ordem header/body e positions contiguas devem chegar canonicas;
- o builder preserva texto NFC renderizado sem placeholders ou segunda formatacao;
- rendered fingerprint usa SHA-256 UTF-8 sobre JSON canonico provider-agnostic;
- IDs internos e metadados operacionais ficam fora do material do fingerprint;
- nenhum model, migration, Session, outbox, provider, HTTP ou integracao foi adicionado;
- Alembic permanece em `0017_template_rendering_provider_component_schema_foundation (head)`;
- proxima etapa: `Domain 13V - Rendering and provider component integration safety`.
## Domain 13V - rendering integration safety

- `DeliveryTemplateRenderingPipeline` compoe explicitamente variable resolver, renderer e provider component builder.
- A ordem e eligibility, delivery guard, rendering, snapshot, insert da outbox e update condicional do job.
- O resolver usa a Session da preparacao; renderer, component builder e snapshot builder continuam puros.
- Context/snapshot/outbox carregam role, normalization version, provider template ID, rendering version, components e rendered fingerprint.
- `AlreadyPrepared` valida bindings, components e fingerprint sem re-rendering ou reparo.
- Rollback externo remove outbox/components nao commitados; testes PostgreSQL cobrem visibilidade, ownership e concorrencia.
- Nenhum model, migration, provider, HTTP, dispatcher ou envio foi criado.
- Alembic permanece `0017_template_rendering_provider_component_schema_foundation (head)`.
- Producao nao autorizada; proxima sprint recomendada: Domain 13W, exclusivamente documental.