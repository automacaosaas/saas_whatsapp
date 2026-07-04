# LEGACY_COMPATIBILITY_MAP

## Objetivo

Mapear o dominio atual para a arquitetura futura sem quebrar o fluxo pessoal.

Este documento nao propoe apagar tabelas, renomear models ou migrar dados agora.

## Mapeamento principal

### `User` atual

Futuro:

- `User`;
- `Workspace personal`;
- `WorkspaceMember owner`;
- `Contact self`.

Compatibilidade:

- `users.whatsapp_id` continua sendo a chave operacional do webhook;
- um adaptador futuro pode resolver `User -> personal workspace -> self contact`;
- o fluxo atual segue usando `user_id` ate a nova camada estar pronta.

### `Reminder` atual

Futuro:

- `Event` com tipo `personal_reminder`;
- `ReminderRule` unica;
- `NotificationRecipient` apontando para `Contact self`.

Compatibilidade:

- nao renomear `reminders` agora;
- criar `Event` em paralelo quando chegar a sprint propria;
- manter leitura/escrita em `Reminder` para o fluxo pessoal enquanto o novo modelo amadurece.

### `PendingReminder` atual

Futuro:

- `Event` em estado `draft`;
- estado `awaiting_confirmation`;
- camada de conversa pendente.

Compatibilidade:

- manter `pending_reminders` como rascunho do fluxo pessoal;
- futuramente criar adaptador para transformar pendente confirmado em `Event`;
- nao misturar clinica/cuidador dentro de `PendingReminder` antes de existir workspace/contact.

### `OutboundMessage` atual

Futuro:

- `ReminderJob`;
- outbox de entrega por evento/destinatario/canal.

Compatibilidade:

- manter `outbound_messages` como outbox operacional;
- adicionar referencias futuras com cuidado, sem remover `reminder_id` inicialmente;
- preservar `idempotency_key`, retry/backoff e `provider_message_id`.

### `MessageLog` atual

Futuro:

- `MessageLog` com `workspace_id`, `event_id`, `contact_id` e papel do participante;
- possivel separacao entre `InboundMessage` e log operacional.

Compatibilidade:

- manter logs atuais;
- usar `raw_payload` apenas como ponte temporaria;
- adicionar colunas estruturadas em migrations futuras, quando o modelo estiver definido.

### Webhook atual

Futuro:

- `InboundMessageService`;
- `ResponseIntentService`;
- roteamento por workspace/contact/event.

Compatibilidade:

- manter endpoint `/webhook`;
- extrair servicos internos em sprints pequenas;
- nao mudar contrato HTTP com a Meta durante a transicao.

### Parser atual

Futuro:

- `IntentParserService`;
- intents por contexto: pessoal, clinica, cuidador;
- respostas de paciente: confirmar, cancelar, remarcar.

Compatibilidade:

- preservar `ParserService` para lembrete pessoal;
- adicionar intents novas sem mudar significado das existentes;
- manter testes de regressao do catalogo atual.

## Regras de preservacao

- fluxo pessoal atual deve continuar verde antes e depois de cada sprint;
- novas tabelas devem nascer paralelas;
- migracoes de dados devem ser adiadas ate haver modelo validado;
- `Reminder` continua sendo fonte operacional do scheduler ate o `ReminderJob` estar pronto;
- outbox atual nao deve ser substituida sem plano de idempotencia equivalente.

## Sequencia segura de compatibilidade

1. Resolver workspace/contact para usuario atual sem mudar `Reminder`.
2. Criar `Event` em paralelo e escrever espelho opcional em modo controlado.
3. Criar leitura comparativa em testes.
4. Migrar scheduler para `ReminderJob` apenas depois da equivalencia.
5. Manter fallback para `Reminder` ate o fluxo novo estar validado.
