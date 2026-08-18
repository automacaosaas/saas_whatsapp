# REMINDER_JOB_DESIGN

## 1. Objetivo de ReminderJob

`ReminderJob` representa uma execucao concreta e agendada de aviso derivada de uma `ReminderRule`.

Exemplos futuros:

- enviar lembrete para paciente 24h antes;
- enviar lembrete para paciente 2h antes;
- enviar aviso para recepcao se paciente nao confirmar;
- enviar lembrete para cuidador se a pessoa principal nao responder;
- enviar lembrete pessoal no horario do evento.

Separacao de responsabilidades:

- `Event` define qual e o compromisso/evento;
- `NotificationRecipient` define quem deve ser avisado;
- `ReminderRule` define quando, como e sob quais condicoes avisar;
- `ReminderJob` define a execucao concreta agendada;
- `OutboundMessage` representa a mensagem persistida para envio;
- provider WhatsApp/Meta e apenas a camada externa final.

Nesta sprint, `ReminderJob` e apenas design. Nao existe model, tabela, migration, service, scheduler, outbox ou envio real ligado a ele.

## 2. O que ReminderJob nao e

`ReminderJob` nao e:

- provider WhatsApp;
- chamada direta para Meta;
- consentimento;
- opt-in;
- permissao para ignorar opt-out;
- template aprovado;
- campanha;
- CRM;
- IA;
- substituto do `Reminder` legado;
- autorizacao de envio real.

`ReminderJob` nao deve:

- conter dados sensiveis desnecessarios;
- nascer sem idempotencia;
- gerar multiplas mensagens duplicadas;
- chamar provider diretamente;
- alterar flags de producao;
- atravessar limites de workspace.

## 3. Relacao com Event

Todo job futuro deve pertencer a um `Event`.

Regras de design:

- `event_id` deve ser obrigatorio;
- `workspace_id` do job deve ser igual ao `workspace_id` do evento;
- `Event.starts_at` e a referencia temporal principal para calcular `scheduled_for`;
- timezone deve ser resolvido antes de persistir o horario concreto do job;
- job nao deve alterar o evento diretamente;
- evento cancelado, concluido, expirado ou inconsistente deve impedir novos jobs ou cancelar/skipping jobs pendentes.

`Event` continua sem ser gatilho operacional direto. A execucao deve passar por `ReminderRule` e `ReminderJob`.

## 4. Relacao com NotificationRecipient

Todo job futuro deve ter um recipient resolvido.

Regras de design:

- `notification_recipient_id` deve ser obrigatorio;
- recipient define quem receberia o aviso;
- recipient deve pertencer ao mesmo workspace do job;
- recipient deve estar relacionado ao mesmo evento do job;
- recipient com `status` pausado/cancelado/completed/failed nao deve gerar envio;
- `destination` e dado operacional, nao consentimento;
- `channel` do recipient nao autoriza envio sozinho.

Antes de qualquer envio real, o job deve validar consentimento, opt-out, preferencia de canal e regras do workspace.

## 5. Relacao com ReminderRule

Todo job futuro nasce de uma `ReminderRule`.

Regras de design:

- `reminder_rule_id` deve ser obrigatorio;
- rule define offset, condicao, canal, template e tentativas maximas;
- job representa uma ocorrencia concreta para um recipient e um horario;
- rule ativa pode gerar jobs futuros;
- rule pausada, cancelada, completed ou failed nao deve gerar novos jobs;
- alterar uma rule exige cuidado para nao duplicar jobs ja criados;
- mudancas em rule nao devem reprocessar jobs enviados sem fluxo explicito.

Scheduler futuro deve processar jobs, nao rules diretamente.

## 6. Relacao com OutboundMessage

`ReminderJob` nao deve enviar mensagem diretamente.

Fluxo futuro recomendado:

1. job fica elegivel para processamento;
2. guardrails sao verificados;
3. se aprovado, job cria ou reutiliza `OutboundMessage` de forma idempotente;
4. outbox controla envio, tentativa, status e callbacks;
5. provider WhatsApp/Meta permanece isolado.

Regras:

- `outbound_message_id` deve ser opcional inicialmente;
- um job nao deve gerar multiplas mensagens independentes;
- criacao de outbox deve ser idempotente por job;
- retry/backoff/status callbacks atuais nao devem ser quebrados;
- outbox atual deve ser preservado e evoluido sem duplicar responsabilidades.

## 7. Relacao com scheduler

O scheduler legado continua processando `Reminder`.

Design futuro:

- scheduler futuro podera buscar `ReminderJob` elegiveis;
- scheduler nao deve processar `ReminderRule` diretamente;
- scheduler nao deve criar mensagem sem guardrails;
- scheduler multi-instancia exige lock e idempotencia;
- scheduler nao deve depender apenas de memoria local;
- jobs travados precisam expirar e ser retomados com seguranca.

Nesta fase, nada deve ser conectado ao scheduler.

## 8. Campos minimos futuros

Campos propostos para futura tabela `reminder_jobs`, sem implementar agora:

- `id`;
- `workspace_id`;
- `event_id`;
- `notification_recipient_id`;
- `reminder_rule_id`;
- `status`;
- `channel`;
- `scheduled_for`;
- `locked_at`;
- `locked_by`;
- `attempt_count`;
- `max_attempts`;
- `last_attempt_at`;
- `next_attempt_at`;
- `outbound_message_id`;
- `idempotency_key`;
- `template_key`;
- `requires_consent`;
- `requires_opt_out_check`;
- `requires_template_approval`;
- `cancelled_reason`;
- `failure_reason`;
- `created_at`;
- `updated_at`.

Obrigatorios inicialmente:

- `workspace_id`;
- `event_id`;
- `notification_recipient_id`;
- `reminder_rule_id`;
- `status`;
- `channel`;
- `scheduled_for`;
- `idempotency_key`;
- `created_at`.

Opcionais inicialmente:

- `locked_at`;
- `locked_by`;
- `attempt_count`;
- `max_attempts`;
- `last_attempt_at`;
- `next_attempt_at`;
- `outbound_message_id`;
- `template_key`;
- `requires_consent`;
- `requires_opt_out_check`;
- `requires_template_approval`;
- `cancelled_reason`;
- `failure_reason`;
- `updated_at`.

## 9. Status futuros de job

Status sugeridos:

- `pending`: criado e aguardando horario ou validacao;
- `locked`: reservado por worker/scheduler;
- `ready`: elegivel apos guardrails;
- `sent_to_outbox`: outbox criada ou reutilizada;
- `sent`: mensagem final enviada ou confirmada como enviada;
- `skipped`: nao deve enviar por condicao de negocio;
- `cancelled`: cancelado por evento, recipient, rule ou usuario;
- `failed`: falhou de forma recuperavel ou final conforme tentativas;
- `expired`: perdeu a janela util de envio.

O status nao deve virar maquina complexa no inicio. A prioridade e evitar duplicidade e envio indevido.

## 10. Idempotencia

Idempotencia e obrigatoria.

Regras:

- `idempotency_key` deve impedir jobs duplicados;
- a chave deve considerar workspace, event, rule, recipient e `scheduled_for`;
- uma mesma rule nao deve gerar dois jobs iguais para o mesmo recipient/horario;
- criacao de outbox deve ser idempotente por job;
- retries nao devem criar multiplas mensagens independentes;
- concorrencia deve ser protegida por constraint unica futura.

Exemplo de chave:

```text
workspace:{workspace_id}:event:{event_id}:rule:{rule_id}:recipient:{recipient_id}:scheduled:{scheduled_for}
```

Recomendacao futura: criar unique constraint em `idempotency_key` e testes de concorrencia antes de conectar scheduler.

## 11. Lock e concorrencia

Scheduler futuro pode rodar em mais de uma instancia.

Campos e regras necessarios:

- `locked_at` para registrar quando o job foi reservado;
- `locked_by` para identificar worker/instancia;
- expiracao de lock para retomar jobs travados;
- transacao atomica para selecionar e bloquear job;
- update condicional por status/lock;
- retry seguro se worker morrer;
- nenhuma dependencia exclusiva de memoria local.

Fluxo recomendado:

1. buscar jobs elegiveis;
2. tentar lock atomico;
3. processar somente se lock foi obtido;
4. criar/reutilizar outbox idempotente;
5. liberar ou finalizar status.

## 12. Retry/backoff

Jobs podem falhar.

Campos futuros:

- `attempt_count`;
- `max_attempts`;
- `last_attempt_at`;
- `next_attempt_at`;
- `failure_reason`.

Regras:

- retry nao cria novo job duplicado;
- retry nao cria nova outbox independente se uma outbox ja existir;
- backoff deve atualizar `next_attempt_at`;
- falha permanente deve marcar `failed` ou `skipped` conforme causa;
- callbacks do provider devem continuar na camada de outbox/status callbacks;
- erro de provider nao deve apagar job nem perder auditoria.

## 13. Cancelamento e expiracao

Cenarios que devem impedir ou encerrar job:

- evento cancelado;
- evento ja passou alem da janela util;
- recipient cancelado/pausado;
- rule pausada/cancelada;
- opt-out recebido;
- template reprovado;
- contato sem consentimento;
- canal bloqueado;
- workspace sem permissao ou plano futuro inativo.

Status resultantes possiveis:

- `cancelled`;
- `skipped`;
- `expired`;
- `failed`.

`cancelled_reason` e `failure_reason` devem preservar auditoria sem armazenar dados sensiveis desnecessarios.

## 14. Consentimento e opt-out

Antes de qualquer execucao real futura, o job deve verificar:

- consentimento/opt-in;
- opt-out;
- base legal;
- preferencia de canal;
- bloqueios do contato;
- regras do workspace;
- LGPD;
- minimizacao de dados;
- auditoria.

Regra central:

> ReminderJob nao autoriza envio por si so.

`destination`, `channel`, `template_key` e `requires_response` nao sao consentimento.

## 15. Templates e Meta/WhatsApp

Guardrails para WhatsApp/Meta:

- fora da janela de 24h, WhatsApp exige template aprovado;
- `template_key` deve apontar para template seguro e aprovado;
- template aprovado nao substitui consentimento;
- job nao deve aceitar texto livre para envio real sem validacao;
- mensagens de clinica devem minimizar dados sensiveis;
- job nao deve chamar Meta diretamente;
- provider fica em camada isolada;
- qualidade da conta Meta pode limitar envios e deve ser monitorada futuramente.

## 16. Relacao com flags de producao

Flags de producao continuam soberanas.

Regras:

- `WHATSAPP_REAL_SEND_ENABLED=false` deve continuar default seguro;
- job nao pode alterar flags;
- job nao pode enviar se ambiente estiver em mock;
- qualquer envio real exige sprint controlada;
- staging deve validar saude, migrations e flags antes;
- docs e testes devem continuar impedindo trafego real acidental.

## 17. Relacao com Reminder legado

`Reminder` legado nao deve exigir `ReminderJob`.

Decisoes:

- scheduler legado continua como esta;
- webhook/parser continuam criando `PendingReminder` e `Reminder` pelo fluxo atual;
- `ReminderJob` futuro nao deve migrar dados automaticamente;
- lembretes novos podem futuramente seguir `Event + NotificationRecipient + ReminderRule + ReminderJob + OutboundMessage`;
- essa migracao deve ser gradual, testada e reversivel.

## 18. Relacao com IA operacional

IA pode propor automacoes futuras que gerem rules e jobs.

Guardrails:

- IA nao chama Meta;
- IA nao cria envio sem confirmacao humana quando houver risco;
- IA nao aprova template;
- IA nao ignora consentimento;
- IA nao dispara campanha sozinha;
- IA nao deve inserir dados sensiveis desnecessarios em mensagem;
- motor deterministico executa com guardrails e auditoria.

IA pode ajudar a sugerir:

- regra de aviso 24h antes;
- escalonamento se nao houver resposta;
- resumo operacional para humano aprovar.

## 19. Casos de uso

### Uso pessoal

Job para lembrete no horario do evento ou alguns minutos antes.

### Clinica

Job para avisar paciente 24h antes.

Job para avisar paciente 2h antes.

Job futuro para avisar recepcao se nao houver confirmacao.

### Pequeno negocio

Job para lembrar cliente de reuniao, entrega, visita tecnica ou pagamento.

### Cuidador/familia

Job para avisar pessoa principal e, futuramente, escalar para familiar/cuidador.

## 20. Riscos

Riscos principais:

- envio duplicado;
- envio sem consentimento;
- opt-out ignorado;
- template nao aprovado;
- scheduler multi-instancia processar duas vezes;
- lock preso;
- retry duplicar mensagem;
- job criar outbox sem validacao;
- dados sensiveis em mensagens;
- envio para contato errado;
- mistura entre workspaces;
- timezone incorreto;
- evento cancelado ainda gerar envio;
- rule pausada ainda gerar job;
- IA gerar regra perigosa;
- Meta limitar numero por baixa qualidade.

## 21. Decisoes recomendadas

Decisoes para a proxima fundacao:

- `ReminderJob` deve nascer em paralelo;
- deve ter `workspace_id`;
- deve referenciar `event_id`;
- deve referenciar `notification_recipient_id`;
- deve referenciar `reminder_rule_id`;
- deve ter `idempotency_key`;
- deve ter status explicito;
- nao deve chamar provider;
- nao deve criar outbox sem guardrails;
- nao deve ser processado por scheduler antes de safety tests;
- scheduler futuro deve processar jobs, nao rules;
- criacao de outbox deve ser idempotente;
- consentimento/opt-out/template devem ser verificados antes de envio real;
- WhatsApp real continua desligado ate sprint controlada.

## 22. Proxima sprint recomendada

Proxima sprint recomendada:

## Domain 5B - ReminderJob model foundation

Objetivo futuro:

- criar model SQLAlchemy `ReminderJob`;
- criar migration da tabela;
- criar testes basicos de model/migration;
- validar FKs;
- validar `idempotency_key`;
- validar status;
- nao conectar ao scheduler/outbox;
- nao criar envio real;
- nao alterar `Reminder`;
- nao alterar webhook/parser;
- nao tocar WhatsApp real.

Domain 5B nao deve implementar scheduler, outbox, provider, endpoints, campanhas, CRM, IA, opt-out guard, consent log ou template guard.

## Atualizacao Domain 5B - Model foundation

`ReminderJob` agora existe como fundacao tecnica minima.

Entregue:

- model SQLAlchemy `ReminderJob`;
- tabela `reminder_jobs` via migration `0010_reminder_job_foundation`;
- FKs para `Workspace`, `Event`, `NotificationRecipient`, `ReminderRule` e `OutboundMessage` opcional;
- `idempotency_key` obrigatoria e unica;
- checks para `status` e `channel`;
- campos de lock, tentativa, retry/backoff, template, consentimento, opt-out, aprovacao de template, cancelamento e falha;
- testes de compatibilidade garantindo que job nao executa envio.

Decisao mantida: `ReminderJob` continua sendo execucao concreta futura, mas nesta fase nao cria outbox, nao chama provider, nao altera scheduler, nao valida consentimento/template/opt-out e nao substitui o `Reminder` legado.

Proxima etapa recomendada: `Domain 5C - ReminderJobService foundation`.
## Atualizacao Domain 5C - ReminderJobService foundation

`ReminderJobService` agora existe como camada interna minima para operar jobs.

Entregue:

- criacao de jobs com validacao de workspace, event, recipient e rule;
- geracao deterministica de `idempotency_key`;
- busca segura por workspace;
- listagens por workspace, event, pending e due;
- atualizacao simples de status;
- atualizacao de `locked_at`/`locked_by` apenas como metadata;
- atualizacao de retry metadata apenas como metadata;
- testes garantindo que o service nao cria outbox, nao chama provider, nao processa job e nao altera webhook/parser.

Decisao mantida: `ReminderJobService` opera definicoes de execucao futura. Ele nao executa envio, nao cria `OutboundMessage`, nao agenda scheduler, nao valida template real, nao substitui consentimento/opt-out e nao autoriza WhatsApp real.

Proxima etapa recomendada: `Domain 5D - ReminderJob compatibility and safety tests`.
## Atualizacao Domain 5D - Safety tests

`ReminderJob` teve protecoes adicionais de compatibilidade por testes, sem alterar o design funcional.

Protecoes reforcadas:

- criar job diretamente ou via `ReminderJobService` nao cria outbox;
- due job vencido nao e processado pelo scheduler legado;
- listagens de due/pending sao leitura e nao executam envio;
- `channel="whatsapp"` nao chama Meta/WhatsApp;
- `template_key` e metadado, nao template aprovado;
- flags de consentimento/template/opt-out sao metadados, nao autorizacao operacional;
- lock metadata nao e lock concorrente real;
- retry/backoff metadata nao executa retry;
- duplicidade por `idempotency_key` nao cria outbox;
- webhook/parser/PendingReminder/Reminder continuam independentes.

Sem migration nova. Sem integracao com outbox, scheduler ou provider real.

Proxima etapa recomendada: `Domain 6A - Delivery Guardrails design document`.

## Atualizacao Domain 6A - Delivery Guardrails

`ReminderJob` agora referencia formalmente o design futuro de `Delivery Guardrails` em `docs/DELIVERY_GUARDRAILS_DESIGN.md`.

Decisao mantida:

- job nao autoriza envio;
- job nao cria outbox diretamente;
- job nao chama provider;
- job deve preservar `idempotency_key`;
- job so podera virar outbox apos `DeliveryEligibility` positiva;
- job deve respeitar consentimento, opt-out, template aprovado, canal permitido, ambiente, minimizacao e workspace.

Sem codigo funcional e sem migration nesta sprint.

Proxima etapa recomendada: `Domain 6B - ConsentLog model foundation`.

## Atualizacao Domain 6B - ConsentLog

`ConsentLog` agora existe como fundacao auditavel, mas `ReminderJob` ainda nao consulta consentimento.

Relacao futura:

- job continua sem autorizacao de envio;
- `DeliveryGuard` futuro devera consultar `ConsentLog` antes de outbox;
- consentimento `granted` nao substitui opt-out nem template aprovado;
- `ReminderJob` nao cria nem altera `ConsentLog`.

Sem integracao com scheduler/outbox nesta sprint.

Proxima etapa recomendada: `Domain 6C - ConsentLogService foundation`.

## Atualizacao Domain 13A.1 - Delivery preparation schema and binding decision

As decisoes futuras de `ReminderJob` foram fechadas em `docs/DELIVERY_PREPARATION_SCHEMA_BINDING_DECISION.md`:

- `ReminderJob.outbound_message_id` deixa de ser fonte canonica e sera deprecado em fases;
- reverse link na outbox e `UNIQUE(reminder_job_id)` garantem no maximo uma outbox por job;
- `environment` pertence ao job e devera ser explicito em novos registros;
- lease completa complementa `locked_at`/`locked_by` com `lock_expires_at` e `lock_token`;
- `attempt_count` representa tentativas de preparacao e sera incrementado ao adquirir novo claim;
- `max_attempts` e `attempt_count` nao aceitam semantica permissiva quando nulos;
- status `sent_to_outbox` representa outbox persistida, nao mensagem enviada;
- claim, revalidacao e outbox pertencem a futura preparacao transacional, nunca ao job ou guard isoladamente.

Nenhuma alteracao de model ou migration ocorreu nesta sprint. Proxima etapa: `Domain 13B - Delivery preparation schema foundation`.

## Atualizacao Domain 13B - Delivery preparation schema foundation

`ReminderJob` agora possui `environment`, `lock_expires_at` e `lock_token`. `attempt_count` e `max_attempts` continuam nullable para legado, mas possuem checks de validade quando preenchidos. A unique `(workspace_id, id)` permite o binding composto da outbox.

A lease estrutural aceita ausencia completa, o par legado `locked_at`/`locked_by` ou estado completo com token e expiracao posterior. O par legado nao representa claim. Nenhum token e gerado e nenhuma tentativa e incrementada pelo model.

O link antigo `outbound_message_id` foi preservado como compatibilidade view-only no relacionamento ORM. O link canonico e `OutboundMessage.reminder_job_id`; nao existe dual-write. Proxima etapa: `Domain 13C - Delivery preparation schema compatibility and safety tests`.

## Atualizacao Domain 13C - Compatibility and safety

Os safety tests comprovaram que lease ausente, par legado e lease completa permanecem estados distintos. Lease completa pode ser limpa de forma atomica; token isolado, owner vazio e expiracao menor ou igual a aquisicao sao rejeitados. Nenhuma aquisicao, renovacao ou liberacao foi implementada.

`attempt_count` e `max_attempts` continuam estruturais: nulos legados, zero tentativas e contador igual ou maior que o limite sao representaveis, enquanto negativos e limite nao positivo falham. Nenhum teste ou service atribuiu semantica de retry operacional. Environment divergente entre job e outbox ainda e permitido pelo banco e devera ser bloqueado pelo futuro service.

A validacao PostgreSQL continua pendente; claim nao deve ser iniciado antes dela.

## Atualizacao Domain 13C.1 - PostgreSQL e concorrencia

A fundacao de `ReminderJob` foi validada em PostgreSQL 16 descartavel. Duas sessoes concorrentes tentaram criar outbox para o mesmo job: uma venceu, a outra recebeu `IntegrityError` controlado e apenas uma outbox permaneceu. O ciclo de migration `0014 -> 0015 -> 0014 -> 0015` tambem passou.

O teste foi repetido com cleanup e novo schema, totalizando `5 passed` duas vezes e zero skips. Nenhum claim, renovacao, recovery, incremento operacional de tentativa ou dispatch foi implementado. A proxima etapa permanece documental: `Domain 13D - Claim and lease service design`.

## Atualizacao Domain 13D - Contrato de claim e lease

O futuro `ReminderJobClaimService` usa somente status reais. `pending` due com lease vazia permite claim inicial; `locked` com lease completa expirada permite reclaim. Os demais status nao sao claimable. Claim define status `locked`; release ativo e neutro volta a `pending`; a futura preparacao podera finalizar em `sent_to_outbox`.

Lease operacional exige `locked_at`, `locked_by`, `lock_token` e `lock_expires_at`. Owner e identificador tecnico nao sensivel; token e UUID v4 de ownership, novo por claim e nao monotonic fencing. Renewal, release e futura persistencia exigem workspace, environment, owner, token e lease ativa.

Somente claim/reclaim adquirido incrementa `attempt_count` e atualiza `last_attempt_at`; renewal/release nao incrementam. `NULL`, limite invalido ou `attempt_count >= max_attempts` bloqueiam. Recovery ocorre por reclaim atomico da lease expirada, sem limpeza previa. Nenhum service ou runtime foi implementado nesta sprint.

## Atualizacao Domain 13E - ReminderJobClaimService foundation

`app/services/reminder_job_claim_service.py` implementa ownership temporario sobre os campos reais de `ReminderJob`.

- `pending` due e sem lease passa para `locked`;
- `locked` com lease completa expirada recebe reclaim e permanece `locked`;
- claim/reclaim define owner, UUID v4, timestamps e incrementa attempt;
- renewal preserva status, owner, token e attempt;
- release ativo limpa os quatro campos e retorna a `pending`;
- validate e read-only;
- attempts, environment, idempotency, lease e outbox sao avaliados fail-closed;
- nenhuma outbox, eligibility, guard, scheduler ou chamada externa ocorre.

PostgreSQL usa clock do banco e batch `FOR UPDATE SKIP LOCKED`; SQLite e funcional single-worker e limita batch a um. Nenhum model ou migration foi alterado. Proxima etapa: `Domain 13F - Claim and lease PostgreSQL concurrency safety`.

## Atualizacao Domain 13F - Seguranca concorrente do ReminderJob

O estado real de `ReminderJob` permaneceu consistente sob sessoes PostgreSQL
independentes:

- claim e reclaim possuem um vencedor por job;
- attempt incrementa uma vez por aquisicao comprometida;
- rollback reverte attempt e os quatro campos da lease;
- batch nao duplica jobs e respeita workspace/environment;
- renew e release preservam attempts;
- stale owner/token nao alteram a lease atual;
- estados com outbox, dual-FK divergente ou lease legado nao sao normalizados;
- nenhum estado parcial de lease foi produzido.

SQLite continua apenas como compatibilidade funcional single-worker. Nenhum
campo, constraint, model ou migration foi alterado. Proxima etapa:
`Domain 13G - Delivery preparation transaction design`.

## Atualizacao Domain 13G - Matriz de preparacao

O contrato futuro usa os status reais sem criar estado novo:

| Status atual | Preparacao |
| --- | --- |
| `pending` | `NotPreparable`; exige claim anterior |
| `locked` | unico estado preparavel quando lease, owner e token estao validos |
| `ready` | estado legado/nao suportado; `InvalidState` |
| `sent_to_outbox` | `AlreadyPrepared` somente com outbox canonica consistente e lease ausente |
| `sent` | terminal, nao preparavel |
| `skipped` | terminal para bloqueio explicito |
| `cancelled` | terminal, nao preparavel |
| `failed` | nao preparavel; recovery futuro |
| `expired` | terminal, nao preparavel |

No sucesso, `locked -> sent_to_outbox`, a outbox e inserida na mesma Transacao B
e os quatro campos de lease sao limpos. Em bloqueio explicito,
`locked -> skipped`, sem outbox, com reason code estavel e minimizado. Attempts
nao sao incrementadas pela preparacao; somente claim/reclaim fazem isso.

`indeterminate`, ownership perdido e excecao inesperada nao produzem status
terminal parcial. Permanecem gaps: nao ha status dedicado para indeterminate,
nao ha `prepared_at`, `failure_reason` e texto livre e recovery de `failed`
ainda nao possui workflow canonico.

## Atualizacao Domain 13H - Leitura do job pelo DeliveryGuard

Na foundation executavel, o estado positivo e `locked` com:

- lease completa;
- `lock_expires_at > locked_at`;
- `lock_expires_at > evaluated_at`;
- horario due;
- attempts inteiras e abaixo do limite;
- retry due;
- environment e channel coerentes;
- nenhuma outbox canonica ou legada.

`pending` e blocked porque o guard e executado depois do claim. `ready` e
`failed` permanecem indeterminate. Status terminais e `cancelled` bloqueiam.
Campos incoerentes de attempts, lease, relacionamento ou binding retornam
indeterminate.

Essa leitura nao altera status, attempts, lease ou outbox e nao substitui a
validacao atomica de ownership da futura preparation.

## Atualizacao Domain 13I - Matriz adversarial do job

A safety ampliada cobriu todos os status reais, valores ausentes/desconhecidos,
due no passado/limite/futuro, attempts nulas ou incoerentes, limite atingido,
retry futuro, lease parcial, outbox canonica, link legado e divergencia dual-FK.

Somente `locked` com relacionamentos tenant-scoped, horario due, attempts
validas abaixo do limite, retry due, lease completa ativa e nenhuma outbox pode
contribuir para `passed`. Nenhuma linha, status, attempt, lease ou timestamp foi
alterado. PostgreSQL confirmou visibilidade `READ COMMITTED` entre avaliacoes e
ausencia de row locks pelo guard.

## Atualizacao Domain 13J - Transicoes da preparation

| Estado inicial | Resultado | Estado persistido | Lease | Attempts |
| --- | --- | --- | --- | --- |
| `locked` | `prepared` | `sent_to_outbox` | limpa | preservadas |
| `locked` | `blocked` | `skipped` | limpa | preservadas |
| `locked` | `indeterminate` | rollback | preservada | preservadas |
| `locked` | `ownership_lost` | rollback | ownership atual | preservadas |
| `sent_to_outbox` | `already_prepared` consistente | sem mudanca | vazia | preservadas |

`pending` exige claim; `ready` falha fechado; `failed` aguarda recovery
explicito; estados terminais nao sao alterados. A finalizacao usa predicate por
workspace, job, environment, status, owner, token e lease ativa. O link legado
nao e escrito.

## Atualizacao Domain 13K - Transicoes concorrentes

Dois e dez workers convergiram para um unico estado terminal valido. Commit de
`Prepared` torna `sent_to_outbox` e limpa a lease; rollback restaura `locked`,
owner, token e expiracao originais. Commit de `Blocked` torna `skipped` sem
outbox; rollback restaura o claim. O update final com zero rows exige rollback
e remove a outbox inserida no savepoint.

Reclaim somente incrementou `attempt_count` quando um claim novo foi realmente
comprometido. Preparation, idempotencia, blocked, stale worker e rollback nao
alteraram attempts. Workspace e environment permaneceram nos predicates e
production concorrente permaneceu bloqueada.

## Atualizacao Domain 13L - Fontes do contexto e gaps do job

O job row-locked continua fonte de workspace, identidade, event, recipient,
rule, environment, channel, schedule, attempts, lease e idempotency seed.
`scheduled_for` define readiness temporal; nao define purpose nem conteudo.

O schema real nao possui `purpose`, `message_template_id` ou
`provider_route_id` no job. Esses tres bindings sao bloqueadores: purpose nao
pode ser inferido por event/rule/template, template key nao identifica
language/version/provider account, e route nao possui fonte tenant-scoped. A
outbox futura deve preservar template ID/version/fingerprint, role e versao de
normalizacao. Proxima etapa: foundation de schema Domain 13M.

## Atualizacao Domain 13M - Bindings persistentes do job

Campos novos, todos nullable e sem default:

| Campo | Tipo | Semantica |
| --- | --- | --- |
| `purpose` | `String(100)` | intent operacional imutavel da delivery |
| `message_template_id` | `Integer` | template exata do mesmo workspace |
| `provider` | `String(50)` | provider canonico, sem credencial |
| `provider_account_reference` | `String(255)` | referencia opaca da conta |
| `provider_route_key` | `String(255)` | route explicita e opaca |

Purpose aceita cinco valores e exclui `authentication`. A FK
`fk_reminder_jobs_workspace_message_template` usa `(workspace_id,
message_template_id)`. O route bundle permite todos nulos ou exige
provider/account/route preenchidos e environment nao nulo. O relacionamento
`message_template` e view-only, sem cascade ou dual-write. Jobs historicos
permanecem nulos; a migration nao escolhe nem altera bindings. Imutabilidade
apos claim/preparation continua contrato do futuro service de criacao.

## Atualizacao Domain 13N - Job como fonte autoritativa

O ContextResolver usa diretamente `workspace_id`, IDs relacionados, channel,
environment, purpose, template binding e route bundle do job recebido. Nao
recarrega a linha e nao usa metadata livre. Purpose/template/route ausentes ou
invalidos falham fechado. Template key legada e somente cross-check quando
presente, nunca mecanismo de selecao.

## Atualizacao Domain 13O - Bindings do job no snapshot

O contexto passa workspace/job, purpose, template binding, provider route e a
semente de idempotencia do job para a transformacao pura. O builder persiste
somente a chave SHA-256 namespaced, nunca a seed original. Ele nao recebe o ORM,
nao altera job, claim, lease ou attempts e nao cria o link de outbox.

## Atualizacao Domain 13P - Preparation concreta

O ReminderJob claimed e a raiz tenant-scoped da preparacao. Purpose, template
ID, provider/account/route, channel, environment e seed de idempotencia sao
resolvidos exatamente do job e comparados com as entidades relacionadas.
Bindings nullable legados continuam persistiveis, mas falham fechado antes de
eligibility e da outbox.

Sucesso muda o status para `sent_to_outbox`, limpa a lease e preserva attempts.
Blocked muda para `skipped` sob commit externo. Indeterminate, OwnershipLost e
falhas de infraestrutura exigem rollback sem sucesso parcial.

## Atualizacao Domain 13Q - Bindings para rendering

ReminderJob continua raiz da preparation e nao armazena texto renderizado.
Template ID, purpose e route permanecem seus bindings. Recipient role e
destination normalization version serao resolvidos do recipient e congelados
na outbox; rendering version vem da template. Job legado nao recebe inferencia
ou backfill silencioso.

Mudanca de fonte apos a outbox nao atualiza o job nem re-renderiza; conteudo
novo exige futuro novo job/outbox e nova idempotency.

## Domain 13V — preparação idempotente

O job mantém row lock, ownership, environment, template e idempotency seed durante
todo o pipeline. Após persistência, `AlreadyPrepared` reutiliza a outbox sem
re-rendering quando todos os bindings coincidem. Divergência retorna conflito e não
finaliza falsamente o job. Commit e rollback continuam responsabilidade do chamador.
