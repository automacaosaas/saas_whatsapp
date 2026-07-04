# DOMAIN_CURRENT_STATE

## Objetivo

Este documento registra o estado atual do dominio antes de evoluir o produto para a visao: "alguem cria um evento para alguem ser avisado".

Nenhuma entidade nova foi implementada nesta fase.

## Tabelas e models atuais

### `users`

Model: `User`

Papel atual:

- identifica a pessoa pelo `whatsapp_id`;
- guarda telefone, nome e timezone;
- e o dono dos lembretes, pendencias, logs e mensagens outbound.

Limite para a nova visao:

- hoje mistura identidade do usuario com destinatario do lembrete;
- nao diferencia criador, responsavel, paciente, contato ou membro de workspace.

### `reminders`

Model: `Reminder`

Papel atual:

- representa um lembrete definitivo;
- pertence a um `User`;
- possui `description`, `remind_at`, `status`, origem e mensagem original;
- e processado pelo scheduler quando `status="scheduled"` e `remind_at` vence.

Limite para a nova visao:

- modela apenas lembrete pessoal;
- nao separa evento, regra de notificacao, destinatarios e status de resposta;
- nao tem contexto de workspace, clinica, paciente ou cuidador.

### `pending_reminders`

Model: `PendingReminder`

Papel atual:

- guarda rascunho conversacional antes de criar `Reminder`;
- suporta estados como `awaiting_datetime`, `awaiting_date`, `awaiting_time` e `awaiting_confirmation`;
- expira em 30 minutos;
- permite completar informacoes em multiplos turnos.

Limite para a nova visao:

- representa apenas um rascunho de lembrete pessoal;
- nao diferencia draft de evento, convite, confirmacao de paciente ou remarcacao.

### `message_logs`

Model: `MessageLog`

Papel atual:

- registra inbound, outbound e status callbacks;
- guarda `whatsapp_message_id`, direction, tipo, conteudo e `raw_payload`;
- tem indice unico em `direction + whatsapp_message_id` para idempotencia.

Limite para a nova visao:

- ainda nao possui `workspace_id`, `event_id`, `contact_id` ou papel do participante;
- `raw_payload` concentra contexto operacional que futuramente deve ser modelado.

### `outbound_messages`

Model: `OutboundMessage`

Papel atual:

- outbox persistente para mensagens outbound do scheduler;
- controla `idempotency_key`, status, tentativa, backoff, provider id e payload;
- correlaciona status callbacks por `provider_message_id`.

Limite para a nova visao:

- esta ligada principalmente a `Reminder`;
- futuramente deve se alinhar a `ReminderJob` ou uma outbox generica por evento/destinatario.

## Services atuais

- `ParserService`: interpreta texto em portugues, intencoes de criar/listar/cancelar e partes de data/hora.
- `ReminderService`: concentra criacao de pendentes, confirmacao, criacao de lembretes, listagem, cancelamento, mensagens e decisao de entrega.
- `SchedulerService`: busca lembretes vencidos, cria/reutiliza outbox, envia e processa retry/stale recovery.
- `OutboundMessageService`: controla outbox, idempotencia, retry/backoff, status callbacks e correlacao com provider.
- `WhatsAppService`: envia texto/template em modo mock ou real controlado.
- `MediaService`: placeholder para audio e imagem.

## Repositories atuais

- `UserRepository`: busca/cria/atualiza usuario por WhatsApp.
- `ReminderRepository`: cria lembretes, lista proximos, busca vencidos e busca candidatos para cancelamento.
- `PendingReminderRepository`: cria e busca pendentes ativos do usuario.
- `MessageLogRepository`: cria logs, detecta duplicidade inbound/status e busca logs recentes.
- `OutboundMessageRepository`: cria outbox, busca por idempotencia, provider id, status, retry e `sending` preso.

## Fluxo atual de criacao de lembrete

1. `POST /webhook` recebe mensagem de texto.
2. O webhook valida assinatura se configurada.
3. O webhook ignora payloads incompletos ou nao-texto.
4. O webhook checa duplicidade por `whatsapp_message_id`.
5. O usuario e criado ou atualizado.
6. O inbound e registrado em `MessageLog`.
7. `ReminderService.process_pending_reply()` tenta resolver pendente ativo.
8. Se nao houver pendente aplicavel, `ParserService.parse()` interpreta a mensagem.
9. Se a mensagem for lembrete, cria `PendingReminder`.
10. O bot pergunta confirmacao ou complemento.
11. O `Reminder` definitivo so nasce apos confirmacao positiva.

## Fluxo atual de confirmacao

1. `PendingReminder` fica associado ao `User`.
2. Respostas positivas curtas confirmam quando o estado e `awaiting_confirmation`.
3. Respostas negativas cancelam o pendente.
4. Respostas ambiguas mantem o pendente e pedem `sim` ou `nao`.
5. Pendentes incompletos aceitam complemento de data/hora antes da confirmacao.
6. Pendentes expirados mudam para `expired` e pedem novo envio.

## Fluxo atual de listagem e cancelamento

Listagem:

- `ParserService` detecta intencao de listar;
- `ReminderService.list_upcoming_reminders()` retorna `Reminder` futuros com `status="scheduled"`;
- a resposta e numerada e guarda uma sessao recente em `MessageLog.raw_payload`.

Cancelamento:

- por numero usa a ultima listagem recente;
- por texto natural busca lembretes futuros com correspondencia unica;
- quando ha ambiguidade, o bot mostra candidatos numerados;
- cancelar altera `Reminder.status` para `cancelled`, sem apagar fisicamente.

## Fluxo atual de scheduler e outbox

1. `SchedulerService` roda no processo da API.
2. Busca `Reminder` vencidos com `status="scheduled"`.
3. Monta mensagem de lembrete.
4. Decide texto livre ou template conforme janela de atendimento.
5. Cria ou reutiliza `OutboundMessage` por `idempotency_key`.
6. Envia via `WhatsAppService`.
7. Marca outbox como `sent` ou `failed`.
8. Marca reminder como `sent` ou `failed`.
9. Recupera outbox `sending` antiga.
10. Processa retries elegiveis com backoff.

## Fluxo atual WhatsApp mock/real

- modo seguro local: `WHATSAPP_MOCK_MODE=true`;
- envio real exige `WHATSAPP_MOCK_MODE=false` e `WHATSAPP_REAL_SEND_ENABLED=true`;
- assinatura do webhook e opcional localmente e recomendada/obrigatoria em staging;
- status callbacks sao registrados e correlacionados com outbox quando existe `provider_message_id`.

## O que ja ajuda a nova arquitetura

- idempotencia inbound por `whatsapp_message_id`;
- outbox persistente com retry/backoff;
- status callbacks correlacionados;
- separacao service/repository/model;
- `PendingReminder` como rascunho conversacional;
- `MessageLog.raw_payload` ja guarda contexto operacional util;
- suporte a mock e envio real controlado;
- fluxo de confirmacao antes de salvar.

## Acoplamentos ao modelo antigo

- `Reminder` combina evento, regra de notificacao e destinatario;
- `User` e ao mesmo tempo criador, dono e destinatario;
- `ReminderService` concentra conversa, evento, cancelamento, entrega e log;
- `SchedulerService` conhece `Reminder` diretamente;
- `OutboundMessage` se ancora em `reminder_id`;
- logs nao possuem workspace/event/contact;
- parser retorna intents ainda centradas em lembrete pessoal.
