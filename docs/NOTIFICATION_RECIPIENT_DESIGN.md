# NOTIFICATION_RECIPIENT_DESIGN

## 1. Objetivo de NotificationRecipient

`NotificationRecipient` representa uma pessoa ou papel que deve receber mensagens relacionadas a um `Event`.

Exemplos de recipients:

- o proprio usuario;
- paciente;
- cliente;
- recepcao;
- familiar;
- cuidador;
- responsavel;
- administrador do workspace.

A visao atual do produto e:

> "Alguem cria um evento para alguem ser avisado."

Com `NotificationRecipient`, essa visao evolui para:

> "Um evento pode avisar uma ou mais pessoas, cada uma com papel, canal, regra e proposito diferentes."

Essa entidade deve permitir que o produto saia do lembrete pessoal simples e avance para clinicas, pequenos negocios, cuidadores e automacoes operacionais sem inflar a tabela `events` e sem quebrar o fluxo legado de `Reminder`.

## 2. Por que NotificationRecipient nao deve ser implementado diretamente no Event

Multiplos destinatarios nao devem virar varios campos fixos em `Event`, como:

- `patient_phone`;
- `reception_phone`;
- `caregiver_phone`;
- `admin_phone`.

Essa abordagem acopla o modelo a casos especificos, dificulta expansao e torna o evento dependente de canais ou papeis que mudam por nicho.

Uma entidade separada permite:

- varios destinatarios para o mesmo evento;
- papeis diferentes para a mesma pessoa em eventos diferentes;
- canais diferentes por destinatario;
- regras futuras por papel;
- escalonamento sem duplicar campos;
- isolamento por workspace;
- evolucao para CRM e IA operacional.

`Event` deve representar o fato operacional. `NotificationRecipient` deve representar quem participa da notificacao daquele fato.

## 3. Casos de uso iniciais

### Uso pessoal

Um evento pessoal avisa o proprio usuario.

Exemplo:

- `Event`: tomar remedio amanha as 9h;
- `NotificationRecipient`: role `self`, channel `whatsapp`, destination do proprio usuario.

Esse caso deve preservar o comportamento atual do MVP, mas nao deve substituir `Reminder` agora.

### Clinica

Uma consulta avisa o paciente.

Exemplo:

- `Event`: consulta odontologica amanha as 14h;
- `NotificationRecipient`: role `patient`, channel `whatsapp`, contact do paciente.

Futuramente, se o paciente nao responder, a recepcao pode ser avisada por uma regra de escalonamento.

### Pequeno negocio

Um compromisso avisa o cliente e pode avisar equipe interna.

Exemplo:

- `Event`: visita tecnica agendada;
- `NotificationRecipient`: role `client` para o cliente;
- `NotificationRecipient`: role `staff` para membro interno.

### Cuidador/familia

Um evento avisa a pessoa principal e, se nao houver resposta, avisa familiar ou cuidador.

Exemplo:

- `Event`: tomar medicamento as 20h;
- `NotificationRecipient`: role `patient` ou `primary` para a pessoa assistida;
- recipient futuro com role `caregiver` ou `family` para escalonamento.

## 4. Relacao com Event

`NotificationRecipient` pertence a um `Event`.

Regras de design:

- um `Event` pode ter multiplos recipients;
- inicialmente pode haver apenas um recipient principal;
- no futuro, regras podem criar recipients adicionais;
- o recipient nao deve definir o que e o evento;
- o recipient nao deve definir quando enviar sozinho;
- o recipient responde principalmente quem deve receber e em qual papel/canal.

Na primeira implementacao futura, a relacao recomendada e:

- `notification_recipients.event_id` obrigatorio;
- FK para `events.id`;
- validacao de workspace consistente entre recipient e event.

## 5. Relacao com Contact

Preferencialmente, um recipient aponta para `Contact`.

Separacao de responsabilidades:

- `Contact` representa a pessoa dentro do workspace;
- `NotificationRecipient` representa a funcao daquela pessoa naquele evento.

O mesmo `Contact` pode ter papeis diferentes:

- paciente em uma consulta;
- responsavel em outro evento;
- cliente em uma cobranca;
- familiar em uma rotina de cuidado.

O campo `contact_id` deve ser recomendado, mas pode ser opcional em uma primeira fundacao se ainda for necessario suportar destinos transitorios. Mesmo nesse caso, o design deve caminhar para `Contact` como fonte principal da pessoa.

## 6. Relacao com Workspace

Todo recipient deve respeitar `workspace_id`.

Regras recomendadas:

- `NotificationRecipient.workspace_id` deve existir;
- o recipient deve pertencer ao mesmo workspace do `Event`;
- o `Contact`, quando informado, tambem deve pertencer ao mesmo workspace;
- consultas operacionais devem filtrar por workspace;
- services futuros devem rejeitar event/contact de workspace diferente.

Isso evita vazamento multi-tenant, envio para pessoa errada e mistura de dados entre clinicas, negocios ou familias.

## 7. Papeis futuros de recipient

Papeis minimos sugeridos:

- `primary`: destinatario principal do evento quando o dominio ainda nao sabe o papel especifico;
- `self`: o proprio usuario;
- `patient`: paciente;
- `client`: cliente;
- `reception`: recepcao;
- `caregiver`: cuidador;
- `family`: familiar;
- `responsible`: responsavel legal ou operacional;
- `staff`: equipe interna;
- `admin`: administrador do workspace;
- `observer`: destinatario que acompanha, mas nao necessariamente responde.

Prioridade inicial recomendada:

1. `self`;
2. `patient`;
3. `client`;
4. `reception`.

`self` preserva o caminho do MVP pessoal. `patient` e `client` cobrem os nichos iniciais mais provaveis. `reception` prepara escalonamento operacional sem implementar `EscalationRule` agora.

## 8. Canais futuros

Canais possiveis:

- `whatsapp`;
- `sms`;
- `email`;
- `voice`;
- `in_app`.

Nesta fase do projeto, WhatsApp e o canal principal. Mesmo assim, `NotificationRecipient` nao deve conhecer detalhes da Meta API.

Regras de design:

- channel indica preferencia ou canal operacional;
- provider real fica isolado em service/provider apropriado;
- envio continua passando por outbox/jobs;
- `NotificationRecipient` nao chama WhatsApp, SMS, email ou voz diretamente.

## 9. Campos minimos futuros

Proposta para futura tabela `notification_recipients`:

| Campo | Obrigatoriedade inicial | Observacao |
| --- | --- | --- |
| `id` | obrigatorio | chave primaria |
| `workspace_id` | obrigatorio | isolamento multi-tenant |
| `event_id` | obrigatorio | evento relacionado |
| `contact_id` | recomendado; possivelmente opcional no inicio | pessoa dentro do workspace |
| `role` | obrigatorio | papel no evento |
| `channel` | obrigatorio | canal pretendido |
| `destination` | opcional ou obrigatorio se `contact_id` faltar | destino resolvido, como telefone/email |
| `status` | obrigatorio | estado operacional do recipient |
| `priority` | obrigatorio com default | ordem relativa ou prioridade |
| `requires_response` | obrigatorio com default | indica se espera resposta |
| `response_status` | obrigatorio com default | estado de resposta |
| `last_notified_at` | opcional | ultima notificacao enviada |
| `created_at` | obrigatorio | auditoria tecnica |
| `updated_at` | obrigatorio | auditoria tecnica |

Obrigatorios recomendados na primeira migration futura:

- `workspace_id`;
- `event_id`;
- `role`;
- `channel`;
- `status`;
- `priority`;
- `requires_response`;
- `response_status`;
- `created_at`;
- `updated_at`.

O campo `contact_id` deve ser preferencialmente obrigatorio quando o fluxo ja tiver `Contact` consolidado. Se houver risco de acoplamento prematuro, ele pode nascer opcional, mas services futuros devem validar o caso.

## 10. Status futuros

Status operacionais possiveis:

- `active`: recipient ativo para notificacoes;
- `paused`: temporariamente pausado;
- `cancelled`: cancelado;
- `completed`: fluxo de notificacao daquele recipient concluido;
- `failed`: falha operacional relevante.

Response status possiveis:

- `not_required`: nao exige resposta;
- `awaiting_response`: aguardando resposta;
- `confirmed`: confirmou;
- `declined`: recusou;
- `reschedule_requested`: pediu remarcacao;
- `no_response`: nao respondeu dentro da janela esperada;
- `unknown`: estado desconhecido ou ainda nao classificado.

`status` controla se o recipient ainda participa do fluxo. `response_status` controla a resposta esperada/recebida daquele recipient.

## 11. Relacao com ReminderRule

`ReminderRule` definira quando avisar.

Exemplos futuros:

- avisar paciente 24h antes;
- avisar paciente 2h antes;
- avisar recepcao se paciente nao responder ate 4h antes;
- avisar cuidador se pessoa assistida nao confirmar medicamento.

`NotificationRecipient` nao deve guardar regras de tempo complexas. Ele diz quem pode receber. `ReminderRule` diz quando, em qual condicao e com qual antecedencia.

Esta sprint nao implementa `ReminderRule`.

## 12. Relacao com ReminderJob

`ReminderJob` sera a execucao agendada concreta.

Separacao recomendada:

- `NotificationRecipient` responde "quem deve receber";
- `ReminderRule` responde "quando e em qual condicao";
- `ReminderJob` responde "qual envio especifico esta agendado".

Exemplo futuro:

1. `Event`: consulta amanha as 14h;
2. `NotificationRecipient`: paciente via WhatsApp;
3. `ReminderRule`: avisar 24h antes;
4. `ReminderJob`: envio concreto gerado para hoje as 14h;
5. `OutboundMessage`: tentativa persistida de envio.

Esta sprint nao implementa `ReminderJob`.

## 13. Relacao com Outbox

`OutboundMessage` e a outbox atual nao devem ser quebrados.

Regras de design:

- `NotificationRecipient` nao chama provider diretamente;
- `NotificationRecipient` nao deve criar `OutboundMessage` sozinho;
- futuramente, `ReminderJob` podera gerar `OutboundMessage`;
- idempotencia deve continuar no nivel de job/outbox;
- provider WhatsApp/Meta deve continuar isolado na camada correta;
- callbacks de status devem continuar relacionados a outbox, nao diretamente ao recipient.

Isso preserva retry/backoff, recovery de `sending`, callbacks e correlacao por `provider_message_id`.

## 14. Relacao com Reminder legado

`Reminder` legado nao deve passar a exigir `NotificationRecipient`.

Decisoes de compatibilidade:

- `Reminder` continua sendo o fluxo real atual;
- `ReminderEventCompatibilityService` continua read-only;
- `NotificationRecipient` nao deve ser criado por webhook legado nesta fase;
- `NotificationRecipient` nao deve ser exigido pelo scheduler legado;
- futuramente, quando `Reminder` virar ou gerar `Event`, podera existir recipient `self`;
- essa conversao nao deve acontecer agora.

O fluxo legado deve continuar protegido por testes antes de qualquer conexao entre `Reminder`, `Event` e recipients.

## 15. Relacao com IA e CRM futuro

A IA podera criar ou propor recipients a partir de comandos naturais.

Exemplo:

> "Avise o paciente 24h antes e, se ele nao confirmar, avise a recepcao."

Interpretacao futura:

- recipient `patient`;
- rule de aviso 24h antes;
- condicao de resposta;
- recipient `reception` para escalonamento.

A IA deve apenas interpretar e propor um plano. O motor deterministico deve criar recipients/regras/jobs depois de confirmacao humana quando houver risco operacional.

No CRM futuro, recipients ajudam a entender:

- quem foi avisado;
- quem respondeu;
- quem ignorou;
- quando escalonar;
- qual contato precisa de follow-up.

## 16. LGPD e consentimento

Cuidados obrigatorios:

- nao enviar mensagem sem base legal ou consentimento;
- evitar dados sensiveis no texto da mensagem;
- registrar consentimento futuramente em `ConsentLog`;
- registrar acoes importantes em `AuditLog`;
- respeitar opt-out;
- separar dados por workspace;
- limitar acesso por papel;
- ter cuidado especial com pacientes, saude e familiares.

`NotificationRecipient` pode tornar o produto mais poderoso, mas tambem aumenta o risco de envio indevido. O design deve prever consentimento e auditoria antes de trafego real em fluxos sensiveis.

## 17. Riscos

Riscos principais:

- misturar contatos entre workspaces;
- enviar mensagem para destinatario errado;
- acoplar recipient diretamente a Meta API;
- criar recipients automaticos sem consentimento;
- IA criar regra errada;
- duplicar mensagens;
- confundir papel do contato com papel no evento;
- criar complexidade antes de `ReminderRule` e `ReminderJob`;
- tratar `destination` como fonte principal e ignorar `Contact`;
- deixar `workspace_id` inconsistente entre event, contact e recipient;
- usar `NotificationRecipient` para substituir o scheduler/outbox cedo demais.

## 18. Decisoes recomendadas

Decisoes recomendadas:

- `NotificationRecipient` deve nascer em paralelo;
- deve ter `workspace_id`;
- deve referenciar `event_id`;
- deve preferencialmente referenciar `contact_id`;
- deve validar que `Event` e `Contact` pertencem ao mesmo workspace;
- nao deve chamar WhatsApp/Meta diretamente;
- nao deve alterar scheduler/outbox na primeira migration;
- nao deve ser obrigatorio para `Reminder` legado;
- deve ser implementado antes de `ReminderRule` e `ReminderJob`;
- deve manter status simples no inicio;
- deve separar papel no evento de dados permanentes do contato.

## 19. Proxima sprint recomendada

Proxima sprint recomendada:

## Domain 3B - NotificationRecipient model foundation

Objetivo futuro:

- criar model SQLAlchemy `NotificationRecipient`;
- criar migration da tabela;
- criar testes basicos de model/migration;
- validar isolamento por workspace;
- nao conectar ao scheduler/outbox;
- nao alterar `Reminder`;
- nao implementar `ReminderRule` ou `ReminderJob`.

Domain 3B ainda nao deve implementar fluxo de produto, endpoints, envio, IA, clinica completa ou CRM.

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
## Atualizacao Domain 3D - Safety tests

`NotificationRecipient` agora possui uma camada explicita de testes de compatibilidade antes de qualquer evolucao para regras de notificacao.

Garantias cobertas:

- criar recipient nao cria `OutboundMessage`;
- atualizar `status` ou `response_status` nao cria `OutboundMessage`;
- criar recipient nao cria `Reminder`;
- scheduler ignora recipients mesmo quando possuem `destination` e evento vencido;
- webhook/parser continuam criando `PendingReminder` e `Reminder` pelo fluxo legado sem criar novo recipient;
- confirmacao negativa cancela pendente sem criar recipient;
- update de `Event` nao muta recipients;
- operacoes cross-workspace continuam bloqueadas ou retornam vazio.

Decisao mantida: `NotificationRecipient` e uma entidade preparatoria. O envio real baseado em recipients so deve ser desenhado depois de `ReminderRule` e `ReminderJob`, com idempotencia e consentimento definidos.
## Relacao com Domain 4A - ReminderRule design

`ReminderRule` foi desenhado como complemento futuro de `NotificationRecipient`.

Decisoes relevantes para recipients:

- `NotificationRecipient` responde quem deve ser avisado;
- `ReminderRule` respondera quando e sob quais condicoes avisar;
- a primeira versao deve preferir referencia explicita a `notification_recipient_id`;
- regras por role podem ser uteis depois, mas exigem resolucao dinamica segura;
- `destination` continua nao sendo consentimento nem permissao de envio;
- recipients continuam sem criar outbox ou chamar provider.

O model atual de `NotificationRecipient` permanece inalterado.
## Relacao com Domain 4B - ReminderRule foundation

`NotificationRecipient` agora possui relacionamento ORM simples com `ReminderRule`.

Decisoes relevantes:

- uma rule pode apontar para um recipient especifico;
- `notification_recipient_id` e opcional nesta fundacao;
- recipients continuam sem acionar envio, outbox ou provider;
- `destination` continua nao sendo consentimento nem permissao de envio;
- resolucao dinamica por role nao foi implementada.

A proxima camada segura deve ser `ReminderRuleService`, ainda sem scheduler/outbox.
## Relacao com Domain 4C - ReminderRuleService foundation

`ReminderRuleService` valida `NotificationRecipient` quando `notification_recipient_id` e informado.

Decisoes relevantes:

- recipient deve pertencer ao mesmo workspace da rule;
- recipient deve pertencer ao mesmo event da rule;
- `NotificationRecipientService` nao cria rules automaticamente;
- `channel="whatsapp"` e `destination` continuam sem autorizar envio;
- `template_key` continua sem equivaler a template aprovado.
## Relacao com Domain 4D - ReminderRule safety tests

Os testes de safety reforcam que `NotificationRecipient` continua sem ser gatilho de envio.

Garantias relevantes:

- recipient associado a rule nao cria outbox ou provider call;
- atualizar `response_status` nao executa rules;
- `destination`, `channel`, `requires_response` e `template_key` continuam sem equivaler a consentimento ou autorizacao de envio;
- execucao futura deve passar por `ReminderJob` e validacoes explicitas.
## Relacao com Domain 5A - ReminderJob design

`ReminderJob` foi desenhado como a execucao concreta futura para um recipient resolvido.

Decisoes relevantes para recipients:

- todo job futuro deve referenciar `notification_recipient_id`;
- recipient deve pertencer ao mesmo workspace e event do job;
- `destination` e `channel` continuam sem equivaler a consentimento ou autorizacao de envio;
- recipient pausado/cancelado nao deve gerar envio;
- opt-out, consentimento e preferencia de canal devem ser verificados antes de outbox real.

O model atual de `NotificationRecipient` permanece inalterado.
## Relacao com Domain 5B - ReminderJob foundation

`NotificationRecipient` agora possui relacionamento ORM simples com `ReminderJob`.

Decisoes relevantes:

- todo job exige `notification_recipient_id` resolvido;
- recipients continuam sem acionar envio, outbox ou provider;
- `destination` continua nao sendo consentimento nem permissao de envio;
- flags de consentimento/template no job ainda sao metadados;
- futura criacao de jobs deve validar recipient, workspace e event em service proprio.
## Relacao com Domain 5C - ReminderJobService foundation

`ReminderJobService` valida `NotificationRecipient` antes de criar jobs.

Decisoes relevantes:

- recipient deve pertencer ao mesmo workspace do job;
- recipient deve pertencer ao mesmo event do job;
- `NotificationRecipientService` nao cria jobs automaticamente;
- `destination` e `channel` continuam sem autorizar envio;
- flags de consentimento/template continuam sem executar validacao real.
## Atualizacao Domain 5D

Safety tests reforcaram que criar `NotificationRecipient` nao cria `ReminderJob`, outbox ou envio automaticamente.

`NotificationRecipient` continua respondendo "quem deve ser avisado". Isso nao equivale a consentimento operacional nem autoriza envio WhatsApp real.

Proxima etapa recomendada: `Domain 6A - Delivery Guardrails design document`.

## Atualizacao Domain 6A - Delivery Guardrails

`NotificationRecipient` continua definindo quem deve ser avisado, mas nao prova consentimento nem autoriza envio.

A futura camada `DeliveryGuardrails` deve validar destination, role, canal permitido, consentimento e opt-out antes de qualquer outbox.

Sem codigo funcional e sem migration nesta sprint.

Proxima etapa recomendada: `Domain 6B - ConsentLog model foundation`.

## Atualizacao Domain 6B - ConsentLog

`ConsentLog` se relaciona com `Contact`, nao com `NotificationRecipient`, nesta fundacao inicial.

`NotificationRecipient` continua representando quem deve ser avisado em um evento especifico. Consentimento auditavel fica no escopo workspace/contact/channel/destination e sera consultado por guardrails futuros.

Proxima etapa recomendada: `Domain 6C - ConsentLogService foundation`.

## Atualizacao Domain 13N - Fonte de destination e role

`NotificationRecipient.destination` e a unica fonte de destination do
ContextResolver e `role` e a unica fonte da recipient role. Recipient e
carregado por workspace, ID e event. Contact e obrigatorio no escopo atual,
mas serve somente para cross-check do destino comparavel; nunca e fallback.
Destination nao aparece em reason code, exception ou `repr` do contexto.

## Atualizacao Domain 13O - Destination copiada sem transformacao

O builder copia exatamente `context.destination`; nao normaliza, mascara,
consulta Contact ou usa fallback. O valor operacional completo integra o
snapshot persistivel, mas fica fora de `repr`, exceptions e reason codes.
Recipient role continua usada para validar eligibility e nao foi adicionada ao
schema da outbox nesta sprint.

## Atualizacao Domain 13P - Recipient no fluxo integrado

O ContextResolver concreto permanece a unica leitura de destination e role
para a preparacao. Contact e consultado apenas como cross-check da relacao e do
destino comparavel. Recipient sem destination falha fechado mesmo quando o
Contact possui telefone valido; nao existe fallback.

O mesmo destination segue para eligibility, DeliveryGuard, snapshot e outbox.
O valor completo fica fora de DTO/result/exception `repr`, mas e persistido na
outbox operacional. Recipient role ainda nao possui coluna propria no snapshot
e permanece gap documentado.

## Atualizacao Domain 13Q - Role e normalization version

`NotificationRecipient.role` ja e a fonte canonica e nao sera inferida nem
renderizada como texto na v1. Ela participa de policy/allowlist e devera ser
copiada para a outbox para audit e `AlreadyPrepared`.

`destination_normalization_version` sera adicionada ao recipient como source
of truth do bundle destination+version e copiada para contexto/outbox. Formato
inicial: `whatsapp-e164-v1`. Legado nulo continua persistivel, mas falhara
fechado quando o novo fluxo for ativado. Contact segue sem fallback.

## Atualizacao Domain 13S - Nome do destinatario como PII

`recipient_name` e resolvido exclusivamente por `Contact.id` combinado com
`workspace_id`. Nao existe fallback para destination, telefone, recipient ou
outro tenant. O valor completo nao aparece em `repr`, motivo de erro ou log do
resolver e nao e persistido por esta foundation.

## Domain 13V — binding no snapshot

`role`, `destination` e `destination_normalization_version` do recipient são
resolvidos no mesmo workspace/evento do job. Role e normalization version passam ao
snapshot/outbox; legacy null falha fechado. O destination pode ser usado para envio
futuro, mas permanece oculto de DTOs de relatório, reason codes e logs.
