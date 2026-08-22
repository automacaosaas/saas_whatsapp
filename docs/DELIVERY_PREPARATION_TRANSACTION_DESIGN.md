# Delivery Preparation Transaction Design

## Implementação Domain 14K — commit obrigatório antes da rede

A unidade transacional C desenhada na 14H agora possui foundation executável:

```text
lock attempt + outbox
-> validar claim e decisão passed/fresh
-> CAS not_started -> in_flight
-> flush
-> commit do caller
-> somente depois futura chamada externa
```

O service não chama commit/rollback. Rollback desfaz `in_flight` e limpa
`provider_invoked_at`. Nenhuma transação deve permanecer aberta durante uma
futura chamada ao provider.

## Implementação Domain 14J — atomicidade do reclaim

O reclaim operacional é uma única unidade transacional controlada pelo caller:

```text
lock tenant-scoped da outbox
-> CAS active/not_started expirado para released
-> insert da nova active/not_started attempt
-> commit ou rollback do caller
```

Rollback não publica encerramento nem ownership novo. O service não usa commit
ou rollback raiz e o reclaim não incrementa estado de provider nem atravessa
`not_started -> in_flight`. PostgreSQL database time decide a expiração.

## Implementação Domain 14I — transação do claim operacional

Acquire, renew e release fazem flush/CAS, mas nunca commit ou rollback. Assim:

- rollback remove uma aquisição ainda não commitada;
- rollback desfaz renewal e release;
- somente o caller publica a mudança de ownership;
- nenhuma operação mantém transação durante rede;
- nenhum savepoint SQLite converte aquisição em persistência acidental.

A transição `not_started -> in_flight` permanece fora desta sprint e continuará
exigindo commit separado antes da futura rede.

## Atualização Domain 14H — transações antes e depois do provider

A fronteira futura usa quatro unidades curtas e explícitas:

```text
A: acquire dispatch claim -> commit
B: send-time revalidation -> commit
C: CAS not_started -> in_flight -> commit
sem transação: provider adapter / HTTP
D: CAS in_flight -> accepted|rejected|unknown -> commit
```

Um permit não commitado nunca entra no adapter. Uma resposta externa não é
descartada apenas porque a lease expirou durante HTTP; ela pertence à attempt e
request identity exatas. Se a persistência falhar, o estado permanece
`in_flight` e exige reconciliation, não resend.

O caller/dispatcher controla commits e rollbacks. Services database-only não
fazem commit e o adapter nunca recebe `Session`.

## Atualização Domain 14G — boundary integrado sem provider

A integração executável agora termina no gate final de continuação:

```text
outbox congelada
-> attempt de dispatch já claimed
-> evidências send-time atuais
-> decisão fenced
-> revalidação final de ownership/lease/freshness
-> fim da Domain 14G
```

Rollback do caller remove integralmente uma decisão ainda não commitada. O gate
final não faz commit, rollback, provider invocation ou HTTP. A próxima fronteira
deve desenhar/adquirir o claim operacional e tornar atômica a transição entre
`continuation_eligible` e o futuro estado `in_flight`, sem manter transação de
banco aberta durante rede.

## Atualização Domain 14F — autorização permanece fora da preparation

A preparation continua terminando em snapshot/outbox congelada. A autorização
curta para um futuro envio agora é calculada separadamente por
`SendTimeRevalidationService` e persistida apenas sob fence válido da
`OutboundDispatchAttempt`.

Nenhuma decisão da preparation é reutilizada como decisão send-time. Compliance,
destination policy e provider capability atuais são reavaliados antes de um
futuro adapter. A Domain 14F não conecta esse resultado a provider, HTTP ou
produção.

## Domain 14C — outbox não é autorização

A Transaction B termina ao congelar a outbox; ela não concede autorização de
dispatch. O futuro fluxo precisa adquirir claim próprio da outbox, reler
compliance e executar DestinationGuard/ProviderCapabilityGuard em `SEND`.

Nenhuma transação de preparation ou dispatch pode permanecer aberta durante
HTTP. O fence final de send-time será separado e exigirá owner/token/lease da
outbox, ausentes no schema 0017. O contrato está em
`docs/SEND_TIME_REVALIDATION_DESIGN.md`.

## Domain 13Z — semântica transacional dos guards

Depois de eligibility e DeliveryGuard, o service resolve um bundle de
evidências e executa DestinationGuard e ProviderCapabilityGuard antes de
rendering. `blocked` finaliza pelo caminho `skipped` existente sob controle da
transação do caller. `indeterminate`, evidência inválida/ausente, exception
sanitizada ou resultado divergente exige rollback integral, retryable quando a
causa é operacional, sem commit interno nem outbox parcial.

## 1. Status

Documento canonico da Domain 13G.

Estado:

```text
design concluido
nenhuma preparacao executavel
nenhum DeliveryGuard implementado
producao nao autorizada
```

## 2. Sumario

1. Status
2. Sumario
3. Objetivo
4. Definicao canonica
5. Escopo
6. Nao escopo
7. Terminologia
8. Invariantes
9. Componente futuro
10. Responsabilidades
11. Dependencias
12. API principal
13. Inputs
14. Resultados
15. Excecoes
16. Transacao A
17. Entre transacoes
18. Transacao B
19. Isolamento
20. Row lock
21. Relogios autoritativos
22. Ownership inicial
23. Ownership final
24. Lease e margem
25. Contexto canonico
26. Origem das dimensoes
27. Eligibility
28. Evidence e freshness
29. DeliveryGuard
30. Destination
31. Provider route
32. Template snapshot
33. Conteudo
34. Outbox
35. Idempotencia
36. Unique conflict
37. AlreadyPrepared
38. Dual-FK
39. ReminderJob
40. Blocked
41. Indeterminate
42. Invalid state
43. Write savepoint
44. Rollback
45. Falhas de banco
46. Unidade de trabalho
47. Orquestrador
48. Heartbeat
49. TOCTOU residual
50. Observabilidade
51. Seguranca
52. Matriz de resultados
53. Maquinas de estado
54. Pseudocodigo
55. Testes futuros
56. Gaps
57. Plano de implementacao
58. Ordem das sprints
59. Criterios de aceite futuros
60. Decisoes finais

## 3. Objetivo

Definir como um `ReminderJob` previamente adquirido pelo
`ReminderJobClaimService` sera transformado em exatamente uma
`OutboundMessage`, de forma:

- tenant-scoped;
- environment-scoped;
- protegida por owner e `lock_token`;
- fail-closed;
- idempotente;
- transacional;
- sem chamada externa.

O documento deve permitir implementacao futura sem inventar regras durante a
codificacao.

## 4. Definicao canonica

Preparacao de entrega e:

> Operacao transacional que, sob ownership valido de um `ReminderJob`, reavalia
> as condicoes autoritativas de entrega, produz o snapshot operacional
> necessario e persiste exatamente uma `OutboundMessage`, sem executar chamada
> externa.

```text
outbox preparada
!= mensagem enviada
!= provider chamado
!= entrega realizada
```

## 5. Escopo

A futura operacao cobre:

- revalidacao do claim;
- leitura tenant-scoped do grafo do job;
- eligibility autoritativa;
- `DeliveryGuard`;
- snapshot operacional;
- insert idempotente da outbox;
- finalizacao do job;
- limpeza da lease;
- resultados estruturados;
- rollback integral.

## 6. Nao escopo

O componente nao:

- adquire claim;
- seleciona jobs;
- inicia worker;
- renova lease escondido;
- mantem heartbeat;
- chama provider;
- executa HTTP;
- envia WhatsApp;
- despacha outbox;
- executa retry de provider;
- faz commit ou rollback da unidade de trabalho externa;
- habilita producao.

## 7. Terminologia

- **Transacao A**: claim e commit.
- **Transacao B**: preparacao autoritativa e commit.
- **Ownership token**: UUID v4 da lease; nao e fencing monotonico.
- **Evaluated at**: instante unico usado por eligibility, guard e snapshot.
- **Final lease time**: instante novo do banco usado no update final.
- **Canonical outbox**: `OutboundMessage.reminder_job_id`.
- **Legacy link**: `ReminderJob.outbound_message_id`.
- **Preparation attempt**: aquisicao do job, contabilizada no claim.
- **Dispatch attempt**: tentativa do provider, contabilizada na outbox.

## 8. Invariantes

1. Um job possui zero ou uma outbox canonica.
2. O service recebe claim ja comprometido.
3. Owner e token atuais sao obrigatorios.
4. A lease deve estar ativa no inicio e no update final.
5. Eligibility e guard usam o mesmo `evaluated_at`.
6. A outbox e o snapshot de dispatch, nao uma autorizacao eterna.
7. `ReminderJob.attempt_count` nao muda na Transacao B.
8. `OutboundMessage.attempt_count` inicia em zero.
9. Nenhum provider e chamado.
10. Nenhum estado parcial pode sobreviver a rollback.
11. Novo fluxo nunca escreve o link legado.
12. Estado ambiguo nunca e reparado por fallback.

## 9. Componente futuro

Nome canonico:

```text
DeliveryPreparationService
```

O nome expressa preparacao da intencao persistida. Ele nao usa `Send`,
`Dispatcher`, `WhatsApp` ou `DeliveryService`, pois nao envia.

## 10. Responsabilidades

O `DeliveryPreparationService` devera:

- validar inputs;
- carregar o job com row lock;
- verificar workspace, environment, owner, token e lease;
- carregar o grafo canonico;
- obter um instante autoritativo;
- executar `DeliveryEligibilityService`;
- executar `DeliveryGuard`;
- construir o snapshot;
- inserir ou reconhecer a outbox;
- finalizar o job condicionalmente;
- limpar a lease;
- executar `flush`;
- retornar DTO tipado.

## 11. Dependencias

Dependencias injetadas, todas usando a mesma `Session`:

- `DeliveryEligibilityService`;
- futura implementacao de `DeliveryGuard`;
- `DeliveryPreparationContextResolver`;
- `DeliverySnapshotBuilder`;
- configuracao de freshness;
- configuracao de margem minima de lease;
- politica explicita de tentativas de dispatch.

`DeliveryPreparationContextResolver` e `DeliverySnapshotBuilder` sao contratos
internos futuros, nao componentes implementados nesta sprint.

Nenhuma dependencia recebe client HTTP, credencial ou provider client.

## 12. API principal

```text
prepare_claimed_job(
    *,
    workspace_id: int,
    job_id: int,
    environment: str,
    owner: str,
    lock_token: str,
) -> DeliveryPreparationResult
```

Construtor conceitual:

```text
DeliveryPreparationService(
    db,
    eligibility_service,
    delivery_guard,
    context_resolver,
    snapshot_builder,
    eligibility_max_age,
    minimum_remaining_lease,
    dispatch_max_attempts,
)
```

O service usa a `Session` fornecida e nao inicia nem confirma a transacao
externa.

## 13. Inputs

Inputs publicos obrigatorios:

| Campo | Regra |
| --- | --- |
| `workspace_id` | inteiro positivo |
| `job_id` | inteiro positivo |
| `environment` | `development`, `staging` ou `production`, exato |
| `owner` | identificador tecnico nao vazio |
| `lock_token` | UUID v4 canonico |

`owner` e obrigatorio. Token e a identidade autoritativa da aquisicao; owner
adiciona consistencia e diagnostico, mas nunca substitui o token.

Nao sao aceitos:

- objeto ORM desconectado;
- booleano `eligible`;
- destination arbitraria;
- route arbitraria;
- template arbitrario;
- `evaluated_at` escolhido pelo chamador;
- provider client;
- credenciais.

## 14. Resultados

Enum conceitual:

```text
prepared
already_prepared
blocked
indeterminate
ownership_lost
not_preparable
invalid_state
```

DTO:

```text
DeliveryPreparationResult
- disposition
- primary_reason
- reason_codes
- workspace_id
- job_id
- outbound_message_id opcional
- evaluated_at opcional
- retryable
- reconciled_existing_outbox
```

O resultado nao inclui destination, telefone, conteudo, variaveis, token,
credenciais ou payload completo.

## 15. Excecoes

Erros de entrada usam `ValueError` ou excecao tipada equivalente antes de
writes.

Falhas inesperadas propagam:

- conexao;
- deadlock;
- statement timeout;
- serialization failure;
- FK inesperada;
- bug de contrato;
- resultado de dependency com tipo invalido.

Falha de infraestrutura nunca vira `blocked` ou `not_eligible`.

## 16. Transacao A

```text
claim_job ou claim_due_jobs
-> flush
-> commit pelo chamador
```

Efeitos:

- status `locked`;
- owner e token;
- timestamps da lease;
- incremento de preparation attempt.

A Transacao A termina antes da preparation.

## 17. Entre transacoes

O intervalo entre A e B deve ser curto.

Permitido:

- montar referencias tecnicas nao autoritativas;
- iniciar tracing;
- decidir se e necessario renew explicito.

Proibido:

- executar provider;
- confiar em eligibility calculada antes do claim;
- construir snapshot final fora da Transacao B;
- tratar objeto ORM antigo como autorizacao.

## 18. Transacao B

Ordem autoritativa:

1. validar inputs;
2. obter row lock tenant/environment-scoped;
3. detectar `AlreadyPrepared` consistente;
4. validar status, owner, token e lease;
5. validar attempts e estrutura;
6. validar ausencia de outbox e dual-FK;
7. obter `evaluated_at` do banco;
8. construir contexto canonico;
9. executar eligibility;
10. validar evidence/freshness;
11. executar `DeliveryGuard`;
12. decidir blocked/indeterminate/passed;
13. construir snapshot;
14. abrir savepoint de writes;
15. inserir outbox;
16. tratar unique conflict;
17. obter novo instante final do banco;
18. atualizar job com predicate final;
19. limpar lease;
20. flush;
21. liberar savepoint;
22. retornar;
23. commit pelo chamador.

## 19. Isolamento

PostgreSQL:

```text
READ COMMITTED
+ SELECT FOR UPDATE do ReminderJob
+ final conditional update
+ UNIQUE(reminder_job_id)
+ unique da idempotency key
```

Nao ha beneficio suficiente para tornar `SERIALIZABLE` obrigatorio na primeira
versao. Erros de deadlock/lock continuam retryable pelo orquestrador.

SQLite oferece compatibilidade funcional single-worker, sem equivalencia de
concorrencia.

## 20. Row lock

PostgreSQL deve usar:

```text
SELECT ReminderJob
WHERE workspace_id + id + environment
FOR UPDATE
```

O lock:

- serializa mutacoes do mesmo job;
- impede reclaim concorrente enquanto a transacao estiver aberta;
- termina no commit/rollback;
- nao substitui token;
- nao substitui unique da outbox.

## 21. Relogios autoritativos

Dois usos distintos:

### `evaluated_at`

Obtido uma vez do banco no inicio da avaliacao e propagado por identidade para:

- eligibility;
- quatro guards internos;
- `DeliveryGuard`;
- freshness;
- `OutboundMessage.eligibility_evaluated_at`.

### `final_database_now`

Obtido novamente imediatamente antes do update final.

No PostgreSQL, o final nao deve depender apenas de
`transaction_timestamp()`, pois esse valor permanece fixo durante a transacao.
O update final deve comparar a lease com relogio atual do banco, como
`clock_timestamp()` ou equivalente aprovado.

No SQLite, ambos usam clock UTC aware injetavel.

## 22. Ownership inicial

Depois do row lock, exigir:

- `status == locked`;
- workspace exato;
- environment exato;
- owner exato;
- token exato;
- quatro campos de lease completos;
- `lock_expires_at > evaluated_at`;
- `lock_expires_at > locked_at`.

`validate_claim()` pode ser usado para diagnostico, mas nao substitui essas
verificacoes na Transacao B.

## 23. Ownership final

Toda finalizacao mutavel usa:

```text
UPDATE reminder_jobs
WHERE workspace_id = ...
  AND id = ...
  AND environment = ...
  AND status = 'locked'
  AND locked_by = ...
  AND lock_token = ...
  AND lock_expires_at > final_database_now
SET status = ...
    locked_at = NULL
    locked_by = NULL
    lock_token = NULL
    lock_expires_at = NULL
    ...
```

Zero rows significa `ownership_lost`. O savepoint de writes e revertido e a
outbox da chamada nao persiste.

## 24. Lease e margem

A lease precisa estar ativa no inicio e no final.

O service nao renova automaticamente.

`minimum_remaining_lease` sera configuracao positiva obrigatoria, injetada e
sem default permissivo de producao. Seu valor deve ser aprovado por benchmark
antes da implementation production-ready.

Se a margem nao for atendida:

```text
indeterminate / insufficient_remaining_lease
```

O orquestrador pode renovar explicitamente antes de iniciar a Transacao B.

## 25. Contexto canonico

Estrutura interna imutavel:

```text
DeliveryPreparationContext
- workspace_id
- job_id
- event_id
- notification_recipient_id
- reminder_rule_id
- contact_id
- channel
- destination
- purpose
- recipient_role
- environment
- template_provider
- template_key
- template_language
- template_version
- template_category
- provider_account_reference
- provider_route_key
- template_variables
- evaluated_at
```

Objetos ORM podem ser usados internamente pela implementacao, mas nao compoem o
contrato publico nem sao aceitos como autorizacao.

## 26. Origem das dimensoes

| Dimensao | Fonte canonica |
| --- | --- |
| workspace/job/event/rule/recipient | relacionamentos tenant-scoped do job |
| contact | `NotificationRecipient.contact_id`, sem fallback ambiguo |
| channel | igualdade job, recipient e rule |
| destination | recipient correto, normalizada uma vez |
| recipient role | recipient |
| environment | job e input exatos |
| purpose | resolver interno tipado e aprovado |
| template identity | resolver interno + catalogo `MessageTemplate` |
| provider route | resolver tenant/environment-scoped |
| variables/content | builder interno ligado ao job/template |

Ausencia, divergencia ou fallback entre tenants nunca produz positivo.

## 27. Eligibility

`DeliveryEligibilityService.evaluate()` roda dentro da Transacao B e recebe
`DeliveryEligibilityContext` construido do contexto canonico.

Decisoes:

- `eligible`: pode seguir ao `DeliveryGuard`;
- `not_eligible`: finaliza como blocked;
- `indeterminate`: nao escreve outbox nem estado terminal.

Todos os quatro guards continuam sendo avaliados na ordem canonica.

## 28. Evidence e freshness

Evidence interna:

```text
DeliveryEligibilityEvidence
- result tipado
- dimensoes canonicas usadas
- evaluated_at
```

Ela:

- existe apenas em memoria;
- nao e aceita por API publica;
- nao pode ser reutilizada em outra operacao;
- precisa corresponder a workspace, channel, purpose, role, environment,
  destination, template e route do mesmo contexto.

Freshness usa `DELIVERY_ELIGIBILITY_MAX_AGE_SECONDS`, positivo e sem default
permissivo. Como eligibility e reevaluada na mesma operacao, a idade esperada e
proxima de zero. Divergencia, futuro, naive ou stale gera indeterminate.

## 29. DeliveryGuard

Posicao:

```text
eligibility autoritativa
-> DeliveryGuard read-only
-> write phase
```

Contrato:

```text
DeliveryGuard.evaluate(context) -> DeliveryGuardResult
```

- `passed`: permite tentar writes;
- `blocked`: finaliza job sem outbox;
- `indeterminate`: nao escreve;
- excecao: propaga.

O guard nao cria outbox, nao limpa lease, nao faz commit e nao chama provider.

Implementacao atual: inexistente. E dependencia bloqueante para a preparation
foundation.

## 30. Destination

Destination:

- vem do recipient do mesmo workspace/event;
- e normalizada uma vez;
- deve corresponder ao contact usado por consent/opt-out;
- deve ser compativel com channel;
- nao aparece em logs ou resultados;
- e copiada para o snapshot da outbox.

`contact_id` ou destination ausente nao recebe fallback silencioso para outro
contact, user ou workspace.

Validacao tecnica completa permanece gap de `DestinationGuard`.

## 31. Provider route

O job permanece provider-neutral.

Antes do insert, resolver:

- provider;
- `provider_account_reference`;
- `provider_route_key`.

A resolucao:

- e tenant-scoped;
- e environment-scoped;
- nao contem credencial;
- ocorre na Transacao B;
- deve ser revalidada pelo `DeliveryGuard`.

Provider capability completa permanece gap. Route desconhecida e
indeterminate; route explicitamente indisponivel e blocked.

## 32. Template snapshot

O template selecionado precisa corresponder exatamente a:

- workspace;
- channel;
- provider;
- template key;
- language;
- version;
- category;
- purpose;
- environment;
- provider account.

Snapshot persistido usa os campos reais:

- `template_name`;
- `template_language`;
- `template_components`;
- `message_type`.

O catalogo possui version e `content_fingerprint`, mas a outbox atual nao os
persiste explicitamente. Esse e gap de auditoria, descrito na secao 56.

## 33. Conteudo

O `DeliverySnapshotBuilder` produz uma das formas:

### Texto

- `message_type = text`;
- body obrigatorio;
- campos de template nulos.

### Template

- `message_type = template`;
- template name/language/components completos;
- body opcional apenas se o contrato legado exigir, sem ser fonte autoritativa.

Nao persistir historico de consentimento, dados clinicos extras, secrets ou
objetos ORM em `raw_payload`.

## 34. Outbox

Insert canonico:

- `workspace_id`;
- `reminder_job_id`;
- `destination`;
- `channel`;
- `environment`;
- `purpose`;
- provider/account/route;
- message snapshot;
- `eligibility_evaluated_at`;
- status `pending`;
- `attempt_count = 0`;
- politica explicita de `max_attempts`;
- `next_attempt_at = evaluated_at`;
- idempotency key deterministica.

`user_id`, `reminder_id` e `phone_number` permanecem nulos para o novo dominio,
salvo compatibilidade explicitamente aprovada.

## 35. Idempotencia

Chave:

```text
reminder-job:{sha256(job.idempotency_key UTF-8)}:delivery:v1
```

Garantias independentes:

- `UNIQUE(reminder_job_id)` protege cardinalidade;
- unique textual protege reexecucao logica;
- token protege ownership;
- row lock serializa o job.

## 36. Unique conflict

O insert ocorre em savepoint local.

Em `IntegrityError` de unique:

1. rollback somente do savepoint;
2. recarregar outbox por workspace/job;
3. comparar identidade e snapshot;
4. se consistente, resolver `AlreadyPrepared`;
5. se inconsistente, retornar/lançar `invalid_state/outbox_conflict`;
6. nunca criar segunda linha;
7. nunca chamar provider.

FK conflict, check conflict ou unique nao reconhecida propagam.

## 37. AlreadyPrepared

Dois casos validos:

### Reexecucao apos commit

Job:

- `sent_to_outbox`;
- lease ausente;
- outbox canonica consistente.

Resultado read-only `already_prepared`.

### Unique conflict consistente durante claim ativo

Se uma outbox externa consistente apareceu durante a operacao:

- nenhuma nova outbox e criada;
- o job pode ser finalizado condicionalmente para `sent_to_outbox`;
- lease e limpa somente com token ainda ativo;
- resultado `already_prepared` com `reconciled_existing_outbox = true`.

Outbox existente com job `locked` antes do write phase, snapshot divergente ou
link legado conflitante e `invalid_state`, nao reparo automatico.

## 38. Dual-FK

Fonte canonica:

```text
OutboundMessage.reminder_job_id
```

Novo service:

- nunca escreve `ReminderJob.outbound_message_id`;
- aceita link legado somente como evidencia de compatibilidade;
- exige que legacy e canonical apontem para a mesma linha quando ambos existem;
- falha fechado em divergencia;
- nao apaga nem corrige automaticamente.

## 39. ReminderJob

Matriz:

| Status | Preparation |
| --- | --- |
| `pending` | `not_preparable`; claim obrigatorio |
| `locked` | preparavel somente com lease ativa, owner e token exatos |
| `ready` | `invalid_state`; estado intermediario nao usado na transacao atomica |
| `sent_to_outbox` | `already_prepared` somente com outbox consistente e lease ausente |
| `sent` | terminal, `not_preparable` |
| `skipped` | terminal, `not_preparable` |
| `cancelled` | terminal, `not_preparable` |
| `failed` | nao preparavel ate politica explicita de recovery |
| `expired` | terminal, `not_preparable` |

Sucesso:

```text
locked -> sent_to_outbox
```

Blocked explicito:

```text
locked -> skipped
```

Attempts nao mudam na Transacao B.

## 40. Blocked

Origem:

- eligibility `not_eligible`;
- `DeliveryGuard.blocked`.

Efeitos:

- nenhuma outbox;
- status `skipped`;
- `failure_reason` com reason code estavel e minimizado;
- lease limpa pelo update final condicionado;
- commit esperado pelo chamador;
- attempts preservadas.

`failure_reason` nao inclui destination, token, conteudo ou dados pessoais.

## 41. Indeterminate

Origem:

- eligibility indeterminate;
- guard indeterminate;
- freshness invalida;
- route/capability/contexto nao comprovavel;
- margem de lease insuficiente.

Efeitos:

- nenhuma outbox;
- nenhum status terminal;
- nenhuma limpeza escondida da lease;
- retorno `indeterminate`;
- chamador faz rollback da Transacao B;
- orquestrador decide release explicito em nova operacao ou deixa lease expirar.

Isso evita inventar retry/backoff dentro do preparation service.

## 42. Invalid state

Exemplos:

- lease parcial;
- attempts nulos/invalidos;
- environment ausente;
- context binding divergente;
- dual-FK divergente;
- outbox inconsistente;
- template identity incoerente;
- status `ready` sem origem comprovada.

Efeitos:

- fail-closed;
- sem outbox;
- sem reparo;
- rollback;
- intervencao ou workflow futuro.

## 43. Write savepoint

Writes de preparation usam savepoint interno:

```text
SAVEPOINT preparation_write
-> insert outbox
-> final conditional update
-> release savepoint
```

Se o update final afetar zero rows:

- rollback do savepoint;
- nenhum insert permanece;
- retorno `ownership_lost`;
- chamador deve rollback da Transacao B.

O savepoint nao faz commit externo.

## 44. Rollback

Rollback integral deve desfazer:

- outbox inserida;
- status do job;
- limpeza da lease;
- failure reason de blocked;
- reconciliacao de `AlreadyPrepared`.

O claim comprometido na Transacao A permanece ate release posterior ou
expiracao, pois pertence a outra transacao.

## 45. Falhas de banco

| Falha | Comportamento |
| --- | --- |
| lock timeout | propaga; rollback pelo chamador |
| deadlock | propaga; retry do orquestrador |
| connection loss | propaga; estado depende do commit confirmado pelo banco |
| statement timeout | propaga |
| unique conhecida | savepoint + verificacao de outbox |
| unique/FK desconhecida | propaga |
| zero rows final | ownership lost + rollback do savepoint |
| serialization failure futura | propaga e retry externo |

## 46. Unidade de trabalho

Responsavel:

```text
application/orchestrator
```

O orquestrador controla:

- begin;
- commit;
- rollback;
- retry de falha transacional;
- release posterior;
- tracing.

O service controla somente savepoints locais necessarios para manter o contrato
de retorno seguro.

## 47. Orquestrador

Futuro `DeliveryPreparationOrchestrator`:

1. claim;
2. commit A;
3. avaliar margem de lease;
4. renew explicito se necessario;
5. abrir B;
6. chamar preparation;
7. commit ou rollback;
8. classificar retry/release;
9. emitir observabilidade.

Ele nao implementa SQL de claim, guards, snapshot ou insert diretamente.

## 48. Heartbeat

`DeliveryPreparationService` nao inicia heartbeat.

Preparation precisa ser curta e sem rede. Se o orquestrador nao puder garantir
a margem configurada, deve renovar antes da Transacao B ou adiar a operacao.

## 49. TOCTOU residual

```text
preparation-time validation
!= send-time authorization
```

Consentimento, opt-out, provider capability, kill switch e politicas podem
mudar depois do commit.

O dispatcher futuro deve revalidar condicoes dinamicas imediatamente antes do
provider. Ele nao deve alterar silenciosamente destination, template ou route
do snapshot.

## 50. Observabilidade

Eventos conceituais:

- preparation_started;
- preparation_prepared;
- preparation_already_prepared;
- preparation_blocked;
- preparation_indeterminate;
- preparation_ownership_lost;
- preparation_invalid_state;
- preparation_failed.

Dimensoes permitidas:

- workspace ID;
- job ID;
- environment;
- disposition;
- reason codes;
- outbox ID;
- duracao;
- tentativa do job.

Proibido:

- destination;
- token;
- conteudo;
- template variables;
- credenciais;
- dados clinicos.

## 51. Seguranca

- todas as queries sao tenant-scoped;
- environment e exato;
- token nunca e logado;
- route usa referencias nao secretas;
- destination e minimizada;
- eligibility completa nao e persistida;
- outbox nao contem secrets;
- nenhum provider client entra no service;
- `production` nao habilita envio;
- kill switch continua responsabilidade do dispatcher.

## 52. Matriz de resultados

| Resultado | Outbox nova | Job | Lease | Commit esperado | Retry |
| --- | ---: | --- | --- | ---: | --- |
| `prepared` | sim | `sent_to_outbox` | limpa | sim | nao |
| `already_prepared` read-only | nao | ja finalizado | ausente | neutro | nao |
| `already_prepared` reconciliado | nao | `sent_to_outbox` | limpa | sim | nao |
| `blocked` | nao | `skipped` | limpa | sim | conforme nova ocorrencia |
| `indeterminate` | nao | sem mudanca | claim A permanece | rollback | sim, politica externa |
| `ownership_lost` | nao | sem mudanca da chamada | ownership atual preservado | rollback | novo claim |
| `not_preparable` | nao | sem mudanca | sem limpeza automatica | rollback/neutro | conforme estado |
| `invalid_state` | nao | sem reparo | sem limpeza automatica | rollback | intervencao |
| exception | nao | rollback | claim A permanece | nao | orquestrador |

## 53. Maquinas de estado

### Sucesso

```text
locked
-> ownership valid
-> eligible
-> guard passed
-> outbox inserted
-> final token check
-> sent_to_outbox
-> lease cleared
```

### Blocked

```text
locked
-> eligibility negative ou guard blocked
-> final token check
-> skipped
-> lease cleared
-> no outbox
```

### Ownership lost

```text
token A validado
-> lease expira
-> final update com A afeta zero
-> savepoint rollback
-> no outbox
```

### Unique conflict

```text
insert conflict
-> rollback savepoint
-> load existing outbox
-> consistent: AlreadyPrepared
-> inconsistent: InvalidState
```

## 54. Pseudocodigo

```text
prepare_claimed_job(workspace_id, job_id, environment, owner, lock_token):

    validate inputs

    job = SELECT tenant-scoped FOR UPDATE

    if absent:
        return NotPreparable(not_visible)

    existing = load canonical and legacy outbox links

    if job already finalized and existing is consistent:
        return AlreadyPrepared

    validate:
        status locked
        owner/token
        complete active lease
        attempts
        environment
        due state
        dual-FK
        no existing outbox

    evaluated_at = database clock once

    if remaining lease < configured margin:
        return Indeterminate(insufficient_remaining_lease)

    context = resolve canonical graph and operational dimensions

    eligibility = DeliveryEligibilityService.evaluate(
        context derived with evaluated_at
    )

    validate evidence and freshness

    if eligibility is not_eligible:
        conditionally finalize skipped and clear lease
        flush
        return Blocked

    if eligibility is indeterminate:
        return Indeterminate

    guard = DeliveryGuard.evaluate(
        same context,
        same evidence,
        same evaluated_at
    )

    if guard is blocked:
        conditionally finalize skipped and clear lease
        flush
        return Blocked

    if guard is indeterminate:
        return Indeterminate

    snapshot = build immutable outbound snapshot
    idempotency_key = deterministic key from job key

    begin preparation write savepoint

    try:
        insert OutboundMessage
        flush
    except recognized unique conflict:
        rollback savepoint
        existing = reload tenant-scoped
        if not exactly consistent:
            return InvalidState
        conditionally finalize job with active token
        if zero rows:
            rollback write savepoint
            return OwnershipLost
        return AlreadyPrepared(reconciled=true)

    final_database_now = current database clock

    final_update = UPDATE ReminderJob
        WHERE workspace/job/environment
          AND status locked
          AND owner/token
          AND lock_expires_at > final_database_now
        SET status sent_to_outbox
            lease fields null

    if final_update affected zero:
        rollback preparation write savepoint
        return OwnershipLost

    release savepoint
    flush
    return Prepared
```

## 55. Testes futuros

### Ownership

- token correto, errado e antigo;
- owner correto e divergente;
- lease ativa, expirada e parcial;
- environment incorreto;
- outro workspace;
- expiracao entre validacao e update final.

### Eligibility

- eligible;
- not eligible;
- indeterminate;
- excecao;
- contexto invalido;
- `evaluated_at` compartilhado por identidade;
- freshness stale/futura/invalida.

### DeliveryGuard

- passed;
- blocked;
- indeterminate;
- excecao;
- evidence divergente;
- dependency ausente.

### Snapshot

- destination;
- environment;
- purpose;
- route;
- texto;
- template;
- components imutaveis;
- ausencia de secrets.

### Outbox

- insert novo;
- unique por job;
- unique textual;
- conflito consistente;
- conflito inconsistente;
- tenant mismatch;
- environment mismatch;
- dual-FK;
- deterministic key.

### Job

- `locked -> sent_to_outbox`;
- `locked -> skipped`;
- attempts preservadas;
- lease limpa;
- status terminal;
- `ready` fail-closed.

### Transacao

- commit;
- rollback;
- savepoint;
- zero rows final;
- rollback da outbox;
- rollback do job;
- no internal commit.

### PostgreSQL

- row lock;
- reclaim esperando Transacao B;
- lease expira durante B;
- unique concorrente externo;
- deadlock/timeout;
- rollback.

### SQLite

- fluxo funcional single-worker;
- idempotencia;
- savepoint;
- sem promessa concorrente.

### Ausencia de efeitos

- zero HTTP;
- zero provider;
- zero scheduler;
- zero dispatcher;
- zero Meta.

## 56. Gaps

### Bloqueantes antes da implementation

1. `DeliveryGuard` ainda nao existe.
2. Nao existe resolver canonico de purpose a partir do job/rule/event.
3. Nao existe resolver tenant-scoped de provider route.
4. Nao existe builder canonico do snapshot/conteudo.
5. Nao existe politica aprovada de `minimum_remaining_lease`.
6. Nao existe politica explicita de attempts de dispatch para o novo dominio.

### Gaps de seguranca posteriores

- `DestinationGuard` ainda nao existe;
- `ProviderCapabilityGuard` ainda nao existe;
- send-time revalidation ainda nao existe;
- heartbeat ainda nao existe.

### Gaps de schema/auditoria

- outbox nao persiste template ID/version/content fingerprint explicitamente;
- job nao possui `prepared_at`;
- `failure_reason` nao possui constraint de reason code;
- nao existe status dedicado para indeterminate/retryable preparation;
- environment divergence entre job/outbox e permitida pelo schema e deve ser
  validada pelo service.

O schema atual suporta o caminho minimo `locked -> sent_to_outbox` e snapshot de
dispatch. Os gaps de auditoria nao devem ser escondidos em `raw_payload`.

Antes da implementation, a sprint de foundation deve decidir se template
identity e `prepared_at` exigem migration aditiva.

## 57. Plano de implementacao

1. Implementar `DeliveryGuard`.
2. Validar DeliveryGuard em SQLite e PostgreSQL.
3. Fechar/resolver gaps de context, route e snapshot.
4. Decidir migration aditiva de auditoria, se necessaria.
5. Implementar DTOs e `DeliveryPreparationService`.
6. Implementar savepoint e unique handling.
7. Validar PostgreSQL concorrente.
8. Somente depois projetar orquestrador.

## 58. Ordem das sprints

```text
Domain 13H - DeliveryGuard foundation
Domain 13I - DeliveryGuard safety and PostgreSQL integration tests
Domain 13J - Delivery preparation transaction foundation
Domain 13K - Delivery preparation PostgreSQL concurrency safety
```

Se 13H/13I confirmarem que os gaps de template identity, route ou auditabilidade
exigem schema, inserir uma sprint aditiva de schema antes da 13J. Nao contornar
gap com metadata livre.

## 59. Criterios de aceite futuros

- claim previamente comprometido;
- row lock real;
- token e lease ativos no inicio e no final;
- um `evaluated_at`;
- eligibility autoritativa;
- DeliveryGuard executavel;
- snapshot completo;
- exatamente uma outbox;
- unique conflict seguro;
- job finalizado;
- lease limpa;
- attempts preservadas;
- rollback integral;
- nenhum provider;
- PostgreSQL concorrente validado;
- producao ainda depende de dispatch e revalidacao.

## 60. Decisoes finais

- componente: `DeliveryPreparationService`;
- API: `prepare_claimed_job`;
- owner e token obrigatorios;
- duas transacoes, A e B;
- B usa `READ COMMITTED` e row lock;
- eligibility e guard usam um instante do banco;
- lease e validada novamente com relogio atual no update final;
- writes usam savepoint;
- sucesso usa `sent_to_outbox`;
- blocked explicito usa `skipped`;
- indeterminate nao cria estado terminal nem libera lease escondido;
- unique consistente vira `AlreadyPrepared`;
- dual-FK divergente falha fechado;
- service nao faz commit;
- dispatcher deve revalidar condicoes dinamicas;
- proxima sprint: `Domain 13H - DeliveryGuard foundation`;
- producao permanece nao autorizada.

## 61. Atualizacao Domain 13H - DeliveryGuard disponivel

A dependencia read-only da futura Transacao B agora existe em:

```text
app/services/delivery_guard.py
```

Assinatura real:

```python
DeliveryGuard(
    db,
    eligibility_max_age=timedelta(...),
).evaluate(
    context: DeliveryGuardContext,
) -> DeliveryGuardResult
```

O contexto recebe `DeliveryEligibilityEvidence`, o mesmo `evaluated_at` UTC,
workspace, job, environment, channel, destination, purpose, recipient role e
provider route.
O resultado fechado usa `passed`, `blocked` ou `indeterminate`, reasons
deterministicas e summaries sanitizados.

O guard consulta o job e os bindings relacionados tenant-scoped, mas continua
sem row lock, owner/token autoritativos, flush, commit, outbox ou provider. A
preparation futura ainda deve executar row lock e update final condicionado por
owner, token e lease.

Domain 13J permanece bloqueada ate a Domain 13I validar safety adversarial,
PostgreSQL, mutation detection ampliada e integracao segura. Nenhuma
preparacao executavel foi criada na Domain 13H.

## 62. Gate Domain 13I concluido

O `DeliveryGuard` executavel foi adversarialmente validado em SQLite e
PostgreSQL real, preservando a assinatura
`DeliveryGuard(db, eligibility_max_age=...).evaluate(context)`, as decisions
`passed`, `blocked` e `indeterminate`, reasons canonicos e um unico
`evaluated_at` UTC.

Safety comprovou precedencia fail-closed, freshness, tenant isolation,
production bloqueada, ausencia de PII, read-only, ausencia de autoflush e de
row locks. Nenhuma correcao no service, model ou migration foi necessaria.

A Domain 13J fica liberada apenas para implementar a foundation da Transacao B
ja desenhada. O `DeliveryPreparationService` continua inexistente nesta etapa;
ownership atomico, snapshot, outbox, finalizacao e rollback ainda nao sao
executaveis.

## Atualizacao Domain 13J - Foundation transacional executavel

`app/services/delivery_preparation_service.py` implementa
`DeliveryPreparationService.prepare_claimed_job(...)` com DTOs e enums
imutaveis, `Session` injetada e contratos internos injetados para resolver o
contexto e construir o snapshot. O service nao cria sessao, nao faz commit ou
rollback global e nao chama provider.

A Transacao B usa row lock no PostgreSQL, `clock_timestamp()` para
`evaluated_at` e para a revalidacao final, ownership por owner/token, lease
ativa, eligibility seguida de `DeliveryGuard`, savepoint de writes, insert
`ON CONFLICT (reminder_job_id) DO NOTHING RETURNING`, idempotency SHA-256,
update final condicionado e limpeza atomica da lease. SQLite materializa o
`BEGIN` externo antes do savepoint para preservar rollback pelo chamador.

Resultados implementados: `prepared`, `already_prepared`, `blocked`,
`indeterminate`, `ownership_lost`, `not_preparable` e `invalid_state`.
Estados que exigem rollback usam `DeliveryPreparationRollbackRequired` com
resultado sanitizado. `blocked` finaliza `locked -> skipped`; sucesso finaliza
`locked -> sent_to_outbox`; attempts nao sao alteradas. O binding canonico e
`OutboundMessage.reminder_job_id`; nao existe dual-write legado.

O resolver canonico e o snapshot builder concreto continuam fora da integracao
operacional e devem ser fornecidos explicitamente. `prepared_at`, fingerprint
de template, DestinationGuard, ProviderCapabilityGuard, heartbeat, dispatcher
e revalidacao no envio continuam pendentes. Proxima etapa: `Domain 13K -
Delivery preparation PostgreSQL concurrency safety`.

## Atualizacao Domain 13K - Concorrencia PostgreSQL validada

A safety suite usa sessoes e transacoes independentes sob `READ COMMITTED`,
`SELECT ... FOR UPDATE`, `lock_timeout` e `statement_timeout` finitos. Duas e
dez preparacoes simultaneas produziram uma unica outbox, um unico estado
`sent_to_outbox`, lease vazia e attempts inalteradas. O segundo worker somente
prossegue depois do commit ou rollback externo do primeiro.

Foram comprovados rollback de `Prepared` e `Blocked`, visibilidade
transacional, passed versus blocked/indeterminate, reclaim, stale token, troca
de token durante espera, expiracao da lease no update final, falhas de
dependencias e zero rows na finalizacao. Toda incerteza que exige rollback
remove a outbox do savepoint e preserva o ownership comprometido.

O row lock do job antecede o insert da outbox. Por isso, workers conformes da
API publica sao serializados antes da unique; a defesa interna de
`ON CONFLICT DO NOTHING` foi exercitada isoladamente com duas transacoes para
commit e rollback concorrentes. Conflito consistente retorna
`AlreadyPrepared`; conflito inconsistente falha fechado. Nenhum defeito de
producao foi encontrado e o service permaneceu inalterado.

O novo arquivo passou cinco vezes consecutivas com `24 passed`, zero skips e
zero deadlocks. Resolver operacional, snapshot concreto, heartbeat, fencing,
dispatcher e revalidacao no envio continuam pendentes.

## Atualizacao Domain 13L - ContextResolver e SnapshotBuilder

O contrato futuro foi fechado em
`docs/DELIVERY_PREPARATION_CONTEXT_AND_SNAPSHOT_DESIGN.md`. A Transacao B
continua row-lockando o `ReminderJob`; o futuro
`DeliveryPreparationContextResolver` recebe essa mesma instancia, uma `Session`
injetada, workspace, environment e o `evaluated_at` do banco. Ele nao consulta
o job novamente, opera sob `no_autoflush`, carrega somente relacionamentos
tenant-scoped e permanece read-only.

O futuro `DeliveryPreparationSnapshotBuilder` nao recebe `Session`: ele recebe
o contexto, eligibility, guard e o mesmo `evaluated_at`, produzindo snapshot
deterministico. O schema atual bloqueia a implementacao operacional porque nao
ha purpose/template/route bindings completos nem template ID/version/fingerprint
na outbox. Proxima etapa: `Domain 13M - Delivery preparation snapshot schema
foundation`.

## Atualizacao Domain 13M - Fundacao persistente disponivel

A migration 0016 adicionou ao job purpose, template FK tenant-scoped e route
bundle explicito; a outbox ganhou template ID/version/fingerprint. Todos os
campos sao nullable e sem backfill para preservar legado. A
`DeliveryPreparationService` permaneceu inalterada e continua dependendo de
resolver e builder injetados; ela ainda nao le ou persiste os novos bindings.

Claim, row lock, savepoint, ownership, idempotencia e transicoes permanecem
iguais. A proxima implementacao e somente o resolver read-only da Domain 13N;
builder e integracao continuam posteriores.

## Atualizacao Domain 13N - Resolver concreto disponivel

O resolver concreto e tenant-scoped, read-only, usa o job ja row-locked e nao
adquire locks adicionais. Ele preserva o `evaluated_at` recebido e nao altera
claim, attempts, lease ou transicoes. O `DeliveryPreparationService` continua
recebendo resolver por injecao; nenhum default ou acoplamento automatico foi
adicionado. SnapshotBuilder permanece abstrato e a preparation operacional
continua incompleta.

## Atualizacao Domain 13O - Builder concreto ainda injetado

Resolver e SnapshotBuilder concretos estao disponiveis, mas nenhum default foi
registrado e a chamada transacional atual nao foi integrada ao novo contrato de
quatro inputs. O builder somente transforma contexto e resultados ja
calculados; nao executa eligibility/guard, nao acessa claim/lease e nao cria
outbox. A proxima sprint deve alinhar explicitamente a injecao e validar
rollback, AlreadyPrepared e concorrencia sem ativar provider ou dispatcher.

## Atualizacao Domain 13P - Fluxo executavel ate a outbox

O fluxo concreto e: row lock do ReminderJob, ownership/lease, clock do banco,
ContextResolver, DeliveryEligibilityService, DeliveryGuard, SnapshotBuilder,
insert idempotente da OutboundMessage e finalizacao condicional do job. O
chamador continua dono do commit ou rollback.

Os savepoints de escrita usam a conexao da Session ja pertencente a Transacao
B. Isso evita o flush incondicional de objetos externos que ocorreria com
`Session.begin_nested()`. Nao existe flush global ao final: os writes SQL
intencionais ja foram executados. Rollback externo remove outbox e restaura
job/lease; blocked pode ser commitado como `skipped` ou integralmente revertido.

```text
outbox criada != mensagem enviada
```

Nao existe provider, rede, dispatcher ou autorizacao de producao neste fluxo.

## Atualizacao Domain 13Q - Posicao transacional do rendering

O design futuro resolve variables e renderiza components dentro da Transacao
B, depois de eligibility e DeliveryGuard positivos e antes do SnapshotBuilder.
VariableResolver compartilhara a Session sob `no_autoflush`; renderer e
component builder serao puros. Falha de resolution/rendering exige rollback e
nao produz outbox parcial.

O dispatcher consumira somente components ja congelados apos commit. Ele nao
podera re-renderizar, escolher template ou alterar destination. Portanto:

```text
outbox com components resolvidos != payload enviado
```

## Distincao deterministica entre lease expirada e ownership perdido

A classificacao temporal e fechada em dois fences:

1. Se `lock_expires_at <= evaluated_at` na validacao inicial, o resultado e
   `ownership_lost / lease_expired`; nenhum trabalho de preparation deve seguir.
2. Se a lease estava ativa inicialmente, mas o update final condicionado afeta
   zero rows, o resultado e `ownership_lost / ownership_lost`; o savepoint e
   revertido e nenhuma outbox da chamada permanece.

Uma expiracao durante a preparation pertence ao segundo caso. Testes desse
contrato devem injetar horarios deterministas antes e depois de
`lock_expires_at`, sem sleeps de parede. Isso preserva fail-closed e evita que a
carga da suite mova acidentalmente a observacao para o primeiro fence.

## Atualizacao Domain 13S - Sem mudanca transacional

O `DeliveryTemplateVariableResolver` foi implementado como dependencia
read-only, mas nao foi conectado a Transacao B. Ele nao inicia nem encerra
transacoes, nao persiste estado e nao cria outbox. Erros de schema, tenant,
timezone ou valor sao fail-closed e sanitizados para futura composicao.

## Atualizacao Domain 13T - Rendering sem efeito transacional

`DeliveryTemplateRenderer` nao possui Session, query, clock, filesystem, rede
ou lifecycle transacional. Nenhuma chamada foi adicionada a Transacao B e
nenhum rollback/commit/outbox pode ser produzido pelo renderer isolado.

Na futura integracao, uma falha tipada de rendering devera ocorrer antes do
SnapshotBuilder e impedir qualquer persistencia parcial.

## Atualizacao Domain 13U - Component builder sem efeito transacional

`ProviderTemplateComponentBuilder` e puro: nao abre Session, nao consulta dados,
nao executa flush/commit/rollback e nao cria outbox. Falhas esperadas geram apenas
reason codes sanitizados; bugs inesperados continuam propagando.

Na futura Domain 13V, resolution, rendering e component build deverao terminar
antes da persistencia do snapshot. Esta sprint nao alterou a Transacao B nem a
semantica de rollback.

## Domain 13V — ordem transacional efetiva

A preparação executa resolver de variáveis, renderer e component builder somente
após eligibility e delivery guard positivos, antes do snapshot e do insert da
outbox. Todas as leituras stateful usam a `Session` do chamador. Nenhum componente
faz commit/rollback; falha tardia, insert, update ou flush continuam sujeitos ao
rollback integral externo, inclusive removendo components ainda não commitados.
