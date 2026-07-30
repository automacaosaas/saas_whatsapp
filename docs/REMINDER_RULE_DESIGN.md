# REMINDER_RULE_DESIGN

## 1. Objetivo de ReminderRule

`ReminderRule` sera a entidade futura responsavel por definir quando, como e sob quais condicoes um `NotificationRecipient` deve ser avisado sobre um `Event`.

A visao atual do produto e:

> Alguem cria um evento para alguem ser avisado.

Com `ReminderRule`, essa visao evolui para:

> Um evento possui recipients, e regras determinam quando cada recipient deve ser avisado.

Exemplos de regras futuras:

- avisar o proprio usuario no horario do evento;
- avisar paciente 24h antes de uma consulta;
- avisar paciente 2h antes;
- avisar recepcao se paciente nao confirmar;
- avisar cuidador ou familiar se a pessoa principal nao responder.

Esta sprint e apenas de design. `ReminderRule` ainda nao existe como model, tabela, migration ou fluxo funcional.

## 2. O que ReminderRule nao e

`ReminderRule` nao deve ser confundida com execucao, envio ou autorizacao.

Ela nao:

- envia mensagem diretamente;
- chama WhatsApp, Meta ou qualquer provider;
- cria `OutboundMessage` sozinha nesta fase;
- substitui consentimento;
- ignora opt-out;
- interpreta resposta do usuario diretamente;
- e campanha;
- e CRM;
- e IA;
- autoriza envio real;
- altera o scheduler legado;
- substitui `Reminder` legado.

`ReminderRule` e apenas uma definicao de quando um recipient deve ser avisado.

## 3. Relacao com Event

Uma regra deve pertencer a um `Event`.

Decisoes de design:

- uma regra referencia `event_id`;
- uma regra tambem deve carregar `workspace_id` para isolamento operacional;
- um `Event` pode ter multiplas regras;
- o evento e a origem temporal principal, especialmente `Event.starts_at`;
- regras devem validar que o `Event` pertence ao mesmo workspace.

Exemplo:

- evento: consulta medica em 2026-08-10 09:00;
- regra A: avisar paciente 24h antes;
- regra B: avisar paciente 2h antes;
- regra C: avisar recepcao se paciente nao responder.

## 4. Relacao com NotificationRecipient

`NotificationRecipient` responde quem deve ser avisado. `ReminderRule` responde quando e sob quais condicoes esse recipient deve ser avisado.

Uma regra pode mirar:

- um recipient especifico;
- recipients por papel, como `patient`, `self`, `reception`, `caregiver` ou `family`.

### Opcao A - Regra aponta para recipient especifico

Campos provaveis:

- `notification_recipient_id`;
- `workspace_id`;
- `event_id`.

Vantagens:

- mais simples;
- mais explicita;
- mais segura para evitar envio ao destinatario errado;
- facilita idempotencia futura de `ReminderJob`;
- reduz resolucao dinamica em runtime.

Desvantagens:

- menos flexivel se recipients mudarem depois;
- pode exigir recriacao de regras ao trocar recipients.

### Opcao B - Regra aponta para role

Campos provaveis:

- `target_role`;
- `workspace_id`;
- `event_id`.

Vantagens:

- mais flexivel;
- permite regras como "avisar todos os pacientes" ou "avisar recepcao".

Desvantagens:

- exige resolver recipients dinamicamente;
- aumenta risco de envio duplicado;
- exige decisao clara sobre multiplos recipients com mesmo role;
- aumenta risco multi-workspace se a consulta for mal filtrada.

### Recomendacao

Comecar com referencia explicita a `notification_recipient_id` como caminho principal.

`notification_recipient_id` pode ser obrigatorio ou opcional no model futuro, mas a primeira versao deve evitar resolucao dinamica complexa por role. Regras por role podem entrar depois, com testes especificos de idempotencia e workspace.

## 5. Relacao com ReminderJob

`ReminderRule` e a definicao. `ReminderJob` sera a execucao concreta agendada.

Responsabilidades futuras:

- `ReminderRule`: define tipo, canal, offset, condicao e recipient alvo;
- `ReminderJob`: representa uma tentativa concreta de aviso em horario calculado;
- `OutboundMessage`: representa a mensagem preparada/enviada pelo canal.

Uma regra pode gerar um ou mais jobs.

Jobs devem:

- ser idempotentes;
- evitar envio duplicado;
- carregar chave unica de execucao;
- preservar estado de tentativa;
- futuramente criar outbox apenas por um orquestrador controlado.

`ReminderJob` nao deve ser implementado nesta sprint.

## 6. Relacao com Outbox

`ReminderRule` nao deve criar `OutboundMessage` diretamente.

Design recomendado:

1. `ReminderRule` define a regra.
2. Um planejador futuro calcula `ReminderJob`.
3. Um worker/orquestrador futuro processa `ReminderJob`.
4. Esse worker pode criar `OutboundMessage` com idempotencia.

Guardrails:

- preservar a outbox atual;
- nao quebrar retry/backoff/status callbacks;
- nao duplicar `idempotency_key`;
- nao bypassar `OutboundMessageService`;
- nao chamar provider a partir da rule.

## 7. Relacao com scheduler

O scheduler legado continua processando `Reminder`.

Design futuro:

- scheduler atual nao deve processar `ReminderRule`;
- scheduler futuro podera processar `ReminderJob`;
- `ReminderRule` nao e fila de execucao;
- primeira implementacao do model nao deve alterar scheduler;
- qualquer integracao futura deve vir depois de safety tests dedicados.

## 8. Tipos de regra futuros

Tipos sugeridos:

- `before_event`;
- `at_event_time`;
- `after_event`;
- `if_no_response`;
- `if_confirmed`;
- `if_cancelled`;
- `if_reschedule_requested`;
- `custom`.

Prioridade inicial:

1. `before_event`;
2. `at_event_time`;
3. `if_no_response`.

`custom` deve ser evitado na primeira implementacao funcional para nao criar DSL complexa cedo demais.

## 9. Campos minimos futuros

Campos propostos para uma futura tabela `reminder_rules`:

- `id`;
- `workspace_id`;
- `event_id`;
- `notification_recipient_id`;
- `type`;
- `status`;
- `channel`;
- `offset_minutes`;
- `condition`;
- `requires_response`;
- `template_key`;
- `max_attempts`;
- `priority`;
- `created_at`;
- `updated_at`.

Campos inicialmente obrigatorios:

- `workspace_id`;
- `event_id`;
- `type`;
- `status`;
- `channel`;
- `created_at`.

Campos inicialmente opcionais:

- `notification_recipient_id`;
- `offset_minutes`;
- `condition`;
- `requires_response`;
- `template_key`;
- `max_attempts`;
- `priority`;
- `updated_at`.

Observacao: mesmo se `notification_recipient_id` ficar opcional no schema inicial, a primeira implementacao operacional deve preferir regra vinculada a recipient especifico.

## 10. Status futuros de rule

Status sugeridos:

- `active`;
- `paused`;
- `cancelled`;
- `completed`;
- `failed`.

O status da rule nao deve virar maquina complexa no inicio.

Recomendacao:

- `active`: regra elegivel para gerar job futuro;
- `paused`: regra temporariamente suspensa;
- `cancelled`: regra encerrada antes da execucao;
- `completed`: regra encerrada por termino do evento/fluxo;
- `failed`: regra marcada como falha por erro de planejamento.

## 11. Canais futuros

Canais sugeridos:

- `whatsapp`;
- `sms`;
- `email`;
- `voice`;
- `in_app`.

WhatsApp e o canal principal do MVP, mas `ReminderRule` nao deve acoplar com Meta API. A regra define canal desejado; validacoes de provider, janela, template e permissao devem ocorrer em camadas futuras.

## 12. Offset e calculo de horario

`offset_minutes` define deslocamento em relacao a `Event.starts_at`.

Convencao:

- valores negativos indicam antes do evento;
- zero indica no horario;
- valores positivos indicam depois do evento.

Exemplos:

- `-1440` = 24h antes;
- `-120` = 2h antes;
- `0` = no horario;
- `30` = 30min depois.

Cuidados:

- `Event.starts_at` deve estar normalizado em UTC;
- timezone exibido ao usuario deve respeitar contexto do workspace/evento;
- mudanca de horario de verao ou timezone deve ser tratada em utilitario central;
- jobs futuros devem armazenar horario calculado para evitar recalculo divergente.

## 13. Condicoes futuras

Condicoes devem ser simples inicialmente.

Condicoes sugeridas:

- sem condicao;
- se nao respondeu;
- se confirmou;
- se cancelou;
- se pediu remarcacao.

Evitar no inicio:

- DSL customizada;
- expressoes arbitrarias;
- condicoes baseadas em IA sem validacao humana;
- condicoes que dependam de dados sensiveis desnecessarios.

## 14. Templates e Meta

Guardrails para WhatsApp/Meta:

- fora da janela de atendimento de 24h, WhatsApp deve usar template aprovado;
- `template_key` deve apontar para template conhecido e seguro;
- regra nao deve aceitar texto livre para envio real sem validacao;
- mensagens de clinica devem evitar dados sensiveis;
- templates devem ser objetivos e compativeis com politicas da Meta;
- template aprovado nao substitui consentimento;
- `ReminderRule` nao deve ativar `WHATSAPP_REAL_SEND_ENABLED`.

## 15. Consentimento, opt-out e LGPD

Toda execucao real futura deve verificar:

- consentimento/opt-in;
- opt-out;
- base legal;
- minimizacao de dados;
- ausencia de dados sensiveis desnecessarios;
- logs/auditoria;
- preferencia de canal;
- bloqueios do contato;
- politica do workspace.

Regra central:

> ReminderRule nao autoriza envio por si so.

`destination`, `channel` e `template_key` nao sao consentimento.

## 16. Relacao com Reminder legado

`Reminder` legado continua sendo o fluxo real atual.

Decisoes:

- `Reminder` nao deve exigir `ReminderRule`;
- scheduler legado continua como esta;
- webhook/parser continuam criando `PendingReminder` e `Reminder` pelo fluxo atual;
- nao deve haver migracao automatica de dados;
- lembretes pessoais futuros podem virar `Event + NotificationRecipient + ReminderRule + ReminderJob`, mas isso nao deve ocorrer agora.

## 17. Relacao com IA operacional

IA podera propor regras a partir de linguagem natural.

Exemplo:

> Avise o paciente 24h antes e, se ele nao confirmar ate 4h antes, avise a recepcao.

Comportamento recomendado:

- IA gera plano/draft;
- humano confirma regras criticas;
- sistema valida workspace, recipient, consentimento e templates;
- IA nao chama Meta, WhatsApp ou provider;
- IA nao ativa envio real diretamente;
- IA nao deve gerar textos com dados sensiveis desnecessarios.

## 18. Casos de uso

### Uso pessoal

Avisar o proprio usuario no horario do compromisso ou alguns minutos antes.

### Clinica

Avisar paciente 24h antes da consulta. Se nao houver resposta ate um limite definido, avisar recepcao.

### Pequeno negocio

Avisar cliente antes de entrega, reuniao, pagamento ou visita tecnica.

### Cuidador/familia

Avisar pessoa principal e escalar para familiar/cuidador se nao houver resposta.

## 19. Riscos

Riscos principais:

- regra criar envio sem consentimento;
- regra gerar mensagem duplicada;
- regra chamar outbox diretamente;
- scheduler processar rule errada;
- IA criar regra perigosa;
- template inadequado;
- envio para contato errado;
- mistura entre workspaces;
- timezone incorreto;
- condicao complexa demais;
- LGPD/dados sensiveis;
- acoplamento precoce com WhatsApp real;
- regra por role resolver recipients incorretamente;
- falta de idempotencia em jobs futuros.

## 20. Decisoes recomendadas

Decisoes para a proxima fundacao:

- `ReminderRule` deve nascer em paralelo;
- deve ter `workspace_id`;
- deve referenciar `event_id`;
- deve preferencialmente referenciar `notification_recipient_id`;
- nao deve chamar provider;
- nao deve criar outbox diretamente;
- nao deve ser processada pelo scheduler legado;
- deve ser implementada antes de `ReminderJob`;
- consentimento/opt-out deve ser verificado antes de qualquer execucao real;
- WhatsApp real continua desligado ate sprint controlada;
- IA so propoe regras, nao executa envio direto.

## 21. Proxima sprint recomendada

Proxima sprint recomendada:

## Domain 4B - ReminderRule model foundation

Objetivo futuro:

- criar model SQLAlchemy `ReminderRule`;
- criar migration da tabela;
- criar testes basicos de model/migration;
- validar isolamento por workspace;
- nao conectar ao scheduler/outbox;
- nao criar `ReminderJob`;
- nao alterar `Reminder`;
- nao alterar webhook/parser;
- nao tocar WhatsApp real.

Domain 4B nao deve implementar execucao, envio, scheduler, outbox, Meta, WhatsApp real, IA, CRM, campanhas ou painel.

## Atualizacao Domain 4B - Model foundation

`ReminderRule` agora existe como fundacao tecnica minima.

Entregue:

- model SQLAlchemy `ReminderRule`;
- tabela `reminder_rules` via migration `0009_reminder_rule_foundation`;
- FKs para `Workspace`, `Event` e `NotificationRecipient` opcional;
- checks para `type`, `status` e `channel`;
- campos de offset, condition, requires_response, template_key, max_attempts e priority;
- testes de compatibilidade garantindo que rule nao executa envio.

Decisao mantida: `ReminderRule` continua sendo definicao de regra. Ela nao cria `ReminderJob`, nao cria outbox, nao chama provider, nao altera scheduler e nao substitui consentimento/opt-out/template aprovado.

Proxima etapa recomendada: `Domain 4C - ReminderRuleService foundation`.
## Atualizacao Domain 4C - ReminderRuleService foundation

`ReminderRuleService` agora existe como camada interna minima para operar rules.

Entregue:

- criacao de rules com validacao de workspace, event e recipient opcional;
- busca segura por workspace;
- listagem por workspace, evento e rules ativas;
- atualizacao simples de status e campos seguros;
- testes garantindo que o service nao cria outbox, nao chama provider, nao cria `ReminderJob` e nao altera webhook/parser.

Decisao mantida: `ReminderRuleService` opera definicoes de regra. Ele nao executa envio, nao agenda jobs, nao valida template real, nao substitui consentimento/opt-out e nao autoriza WhatsApp real.

Proxima etapa recomendada: `Domain 4D - ReminderRule compatibility and safety tests`.
## Atualizacao Domain 4D - Safety tests

A fundacao de `ReminderRule` agora possui safety tests dedicados antes de qualquer desenho de `ReminderJob`.

Garantias reforcadas:

- criar ou atualizar rule nao cria `Reminder`, `PendingReminder`, `OutboundMessage` ou `ReminderJob`;
- scheduler atual ignora rules e continua processando somente `Reminder` legado;
- webhook/parser continuam independentes de rules em confirmacao positiva e negativa;
- `EventService` e `NotificationRecipientService` nao executam nem criam rules automaticamente;
- isolamento por workspace continua obrigatorio nas operacoes do service;
- `channel`, `template_key`, `requires_response` e `max_attempts` permanecem metadados de design.

Decisao mantida: `ReminderRule` nao e job, nao e envio, nao e outbox e nao e autorizacao de trafego real. A execucao futura deve ser desenhada em `ReminderJob`.

Proxima etapa recomendada: `Domain 5A - ReminderJob design document`.
## Relacao com Domain 5A - ReminderJob design

`ReminderJob` foi desenhado como a execucao concreta futura derivada de `ReminderRule`.

Decisoes relevantes para rules:

- scheduler futuro deve processar jobs, nao rules diretamente;
- rule ativa pode gerar jobs, mas rule pausada/cancelada nao deve gerar novos jobs;
- alteracao de rule exige idempotencia para nao duplicar jobs;
- `template_key`, `channel`, `requires_response` e `max_attempts` seguem como metadados ate virarem job validado;
- job futuro deve carregar `idempotency_key`, status, horario concreto e guardrails antes de outbox.

`ReminderRule` continua sem executar envio e sem criar outbox nesta fase.
## Relacao com Domain 5B - ReminderJob foundation

`ReminderRule` agora possui relacionamento ORM simples com `ReminderJob`.

Decisoes relevantes:

- todo job exige `reminder_rule_id`;
- rule continua sem criar jobs automaticamente;
- `ReminderRuleService` nao cria `ReminderJob` nesta fase;
- scheduler continua ignorando rules e jobs;
- futura geracao de jobs deve ser idempotente e validada por service proprio.
## Relacao com Domain 5C - ReminderJobService foundation

`ReminderJobService` valida `ReminderRule` antes de criar jobs.

Decisoes relevantes:

- rule deve pertencer ao mesmo workspace do job;
- rule deve pertencer ao mesmo event do job;
- rule vinculada a recipient especifico deve bater com o recipient do job;
- `ReminderRuleService` nao cria jobs automaticamente;
- `template_key`, `channel`, `requires_response` e `max_attempts` continuam sem autorizar envio.
## Atualizacao Domain 5D

Safety tests reforcaram que criar `ReminderRule` nao cria `ReminderJob`, outbox ou envio automaticamente.

`ReminderRule` continua respondendo "quando, como e sob quais condicoes avisar". `template_key`, `channel="whatsapp"` e flags relacionadas nao substituem template aprovado, consentimento, opt-out ou guards futuros.

Proxima etapa recomendada: `Domain 6A - Delivery Guardrails design document`.

## Atualizacao Domain 6A - Delivery Guardrails

`ReminderRule` continua definindo quando, como e sob quais condicoes avisar, mas nao autoriza entrega.

A futura camada `DeliveryGuardrails` deve validar consentimento, opt-out, template aprovado e politica de canal antes que qualquer rule/job gere outbox.

Sem codigo funcional e sem migration nesta sprint.

Proxima etapa recomendada: `Domain 6B - ConsentLog model foundation`.

## Atualizacao Domain 6B - ConsentLog

`ConsentLog` registra consentimento auditavel por workspace/contact/channel/destination.

`ReminderRule` continua sendo apenas regra de quando/como avisar. Ela nao cria consentimento, nao interpreta consentimento e nao autoriza envio real.

Proxima etapa recomendada: `Domain 6C - ConsentLogService foundation`.

## Atualizacao Domain 13N - Cross-check na resolution

O resolver carrega ReminderRule por workspace, ID, event e recipient. Channel
deve coincidir com job e recipient. `template_key`, quando presente, apenas
confere a template vinculada por ID; nao seleciona template, purpose ou route.
Status e policy continuam responsabilidades dos componentes existentes.

## Atualizacao Domain 13Q - Rule fora do conteudo

ReminderRule nao e fonte de texto renderizavel na v1. Offset, condition,
template key, attempts e priority continuam configuracao operacional e nao
podem ser expostos como variables. O VariableResolver pode carregar a rule
somente para validar vinculos tenant-scoped; nenhum campo livre e interpolado.
