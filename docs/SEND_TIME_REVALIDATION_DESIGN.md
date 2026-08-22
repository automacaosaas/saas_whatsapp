# Send-Time Revalidation Design

## Domain 14K — decisão passed reservada por CAS

A decisão send-time persistida só permite a reserva quando continua completa,
`passed`, não retryable, dentro de `valid_until` e limitada pela lease. O fence
final repete attempt, provider request, owner, token, timestamps da lease,
outcome e freshness no mesmo CAS.

`blocked`, `indeterminate`, decisão ausente/inválida/expirada, stale identity ou
lease expirada nunca alteram `provider_outcome`. A avaliação não é reutilizada
como autorização eterna e nenhuma rede ocorre na transação.

## Domain 14J — ownership concorrente comprovado

A send-time revalidation continua usando exatamente a attempt e o token que
venceram o claim. Se uma lease `not_started` expira antes da invocação, um novo
worker pode adquiri-la apenas pelo reclaim transacional da 14J; a identidade
anterior fica stale. Attempts `in_flight`, `unknown` ou `lost` não entram nesse
caminho e exigem tratamento futuro próprio.

A matriz PostgreSQL cobre acquire, reclaim, renew e release concorrentes sem
criar provider invocation. A próxima fronteira continua sendo o CAS fenced
`not_started -> in_flight`, ainda não implementado.

## Domain 14I — claim operacional disponível

A send-time revalidation futura já pode receber uma identidade criada por
`OperationalDispatchClaimService` e preservar a mesma attempt. A foundation
valida owner/token/lease e permite renewal somente enquanto
`provider_outcome=not_started`. Decisão persistida não cria segundo claim.

Integração operacional com o boundary `in_flight` continua proibida até a
matriz PostgreSQL de concorrência e safety da Domain 14J.

## Domain 14H — fronteira operacional desenhada

O contrato pós-revalidation está fechado em
`docs/OPERATIONAL_DISPATCH_AND_PROVIDER_INVOCATION_BOUNDARY_DESIGN.md`.

A attempt operacional é adquirida antes da revalidation. Depois de `passed`, o
mesmo owner/token/lease é revalidado e um CAS único reserva a invocação:

```text
active + not_started + passed/fresh
-> in_flight + provider_invoked_at
-> commit
-> provider adapter sem transação de banco
-> accepted | rejected | unknown
```

`in_flight` significa que a chamada pode ter começado. Crash após esse commit,
timeout ou conexão interrompida nunca volta para `not_started` e nunca autoriza
retry cego. O schema 0018 foi classificado sem gap bloqueador para a foundation
dos services; callback/reconciliation detalhados permanecem posteriores.

Próxima sprint recomendada: Domain 14I — `OperationalDispatchClaimService
foundation`. Nenhum provider, HTTP ou produção foi implementado.

## Implementação da Domain 14G

`app/services/send_time_revalidation_integration.py` compõe os loaders reais da
Domain 14E com o evaluator/recorder fenced da Domain 14F. O mesmo contexto,
`evaluated_at`, workspace, outbox, attempt row, `attempt_id`, owner e token
atravessam a carga de evidências e a persistência da decisão, sem fallback ou
reconstrução permissiva.

Depois da decisão existe um gate separado e read-only:

```text
decisão fenced persistida
-> SELECT da mesma attempt com row lock no PostgreSQL
-> owner/token/attempt/lease atuais
-> provider outcome ainda not_started
-> outbox ainda não terminal e binding ainda exato
-> decisão ainda passed e dentro do valid_until
-> continuation_eligible | falha fechada
```

O gate usa database time, não faz autoflush, não altera dados e mantém o lock
sob controle transacional do caller. Troca de token, lease expirada, decisão
vencida, outbox terminal ou outcome `in_flight/unknown` invalida o resultado
anterior. Isso fecha os testes de TOCTOU, mas ainda não implementa a futura
transição atômica para provider invocation.

Validação: `11 passed` nos testes locais novos, `4 passed` nos testes
PostgreSQL novos, suíte normal `2485 passed, 122 skipped`, suíte PostgreSQL
`2607 passed, 0 skipped` e Alembic `0018 (head)`. Nenhuma migration, provider,
HTTP, dispatcher ou produção foi adicionada.

## Implementação da Domain 14F

A foundation de decisão send-time está em
`app/services/send_time_revalidation_service.py` e separa duas responsabilidades:

1. `SendTimeRevalidationService`, puro e determinístico, interpreta o bundle da
   Domain 14E, avalia compliance, executa `DestinationGuard` e
   `ProviderCapabilityGuard` na fase `SEND` e aplica
   `blocked > indeterminate > passed`;
2. `FencedSendTimeRevalidationService`, transacional, bloqueia a
   `OutboundDispatchAttempt`, confirma scope, owner, token, attempt identity,
   lease, outbox e provider outcome e persiste uma única decisão por update
   condicional final.

Uma decisão nunca é criada para outra attempt nem sobrepõe decisão anterior. O
`valid_until` persistido é o menor prazo entre evidências, orçamento de decisão
e lease. Zero rows no update final significa fence perdido, nunca sucesso.

O caller controla commit e rollback. Nenhuma transação contém provider, HTTP,
DNS ou rede. `passed` continua sendo autorização curta para uma futura etapa,
não envio. A Domain 14G deverá validar a integração entre loaders, revalidation
e o futuro boundary de dispatch, ainda sem adapter ou tráfego real.

Gates da Domain 14F: testes direcionados locais `19 passed`, PostgreSQL
direcionado `4 passed`, suíte normal `2474 passed, 118 skipped`, suíte
PostgreSQL `2592 passed, 0 skipped` e Alembic `0018 (head)`.

## Implementação da Domain 14E

A foundation de carregamento send-time está em
`app/services/send_time_guard_evidence_loader.py`. Ela implementa três loaders
read-only e um compositor de bundle, todos tenant/environment/attempt-scoped,
determinísticos, fail-closed e sem side effects.

O fluxo disponível termina deliberadamente aqui:

```text
OutboundDispatchAttempt já existente
-> source ports autoritativas injetadas
-> compliance evidence
-> destination evidence
-> provider capability evidence
-> SendTimeEvidenceBundle
-> passed | blocked | indeterminate de carregamento
```

O bundle ainda não é a decisão final de envio. Ele não executa
`DestinationGuard`, `ProviderCapabilityGuard`, não persiste revalidation na
attempt e não autoriza adapter/HTTP. A Domain 14F deverá consumir essas
evidências, executar a ordem canônica, calcular o menor `valid_until` e gravar
a decisão sanitizada somente após fence válido.

Source ports podem consultar banco/configuração/materialização operacional sob
`Session.no_autoflush`, mas não podem chamar provider ou resolver credentials.
Qualquer indisponibilidade, stale, conflito, versão desconhecida ou mutação da
unit of work é fail-closed. Produção continua não autorizada.

Gates da Domain 14E: suíte normal `2455 passed, 114 skipped`, PostgreSQL
`2569 passed, 0 skipped` e Alembic
`0018_send_time_dispatch_claim_decision_schema_foundation (head)`.

## 1. Status e decisão

Este documento fecha o design da Domain 14C. A sprint é exclusivamente
documental e não implementa service, loader, dispatcher, provider adapter,
HTTP, retry worker, model ou migration.

Decisão de schema:

```text
schema gap bloqueador: sim
```

O schema `0017_template_rendering_provider_component_schema_foundation` congela
corretamente conteúdo e bindings da outbox, mas ainda não possui ownership de
dispatch com owner/token/lease nem fence pós-HTTP. `status="sending"` e
`updated_at` não impedem dois workers, não identificam o dono atual e não
permitem finalizar uma tentativa por compare-and-set seguro.

Próxima sprint:

```text
Domain 14D — Send-time dispatch claim and decision schema foundation
```

Nenhuma migration é criada na Domain 14C.

## 2. Princípio central

```text
outbox preparada != autorização atual para enviar
```

A outbox responde o que foi preparado: destination, template, components,
provider binding e idempotency key. Ela não prova que, agora:

- não existe opt-out novo;
- consentimento continua válido;
- channel policy continua permitindo;
- recipient e destination continuam ativos e coerentes;
- destination policy continua válida;
- kill switch está inativo;
- feature flag está habilitada;
- account, route e template estão disponíveis;
- capability ainda suporta o payload;
- rate/readiness permite tentativa.

Toda tentativa futura precisa obter evidência nova e repetir os guards antes do
provider adapter.

## 3. Escopo

O contrato define:

- contexto e resultado imutáveis;
- ordem de compliance, destination e provider capability;
- sources of truth e evidence bundle;
- freshness, cache e invalidation;
- precedência `blocked > indeterminate > passed`;
- claim/lease, fences e limites transacionais;
- TOCTOU residual;
- retry e recuperação conceituais;
- PII, masking e observabilidade;
- gaps bloqueadores do schema atual;
- sequência das próximas sprints.

## 4. Não escopo

Não são criados ou autorizados:

- código Python ou testes;
- schema, model ou migration;
- dispatch claim executável;
- dispatcher, scheduler ou worker;
- provider client ou adapter;
- lookup de credential;
- request HTTP;
- envio real;
- produção.

## 5. Pipeline futuro

```text
outbox congelada
-> claim atômico de dispatch
-> coleta de evidências atuais
-> SendTimeRevalidationService
   -> compliance atual
   -> DestinationGuard SEND
   -> ProviderCapabilityGuard SEND
   -> agregação
-> fence final de ownership + freshness
-> commit da decisão
-> provider adapter
-> HTTP
-> finalização por owner/token/attempt
```

O adapter não pode re-renderizar, trocar destination, selecionar outro template,
route ou account, nem corrigir uma decisão bloqueada.

## 6. Fronteiras de responsabilidade

### Dispatcher futuro

Responsável por selecionar candidatos, adquirir claim, fornecer contexto,
respeitar decisão, iniciar adapter e finalizar a tentativa.

### Evidence loaders futuros

Responsáveis por materializar evidências autoritativas e atuais. Não agregam a
decisão final e não enviam mensagem.

### SendTimeRevalidationService

Responsável por validar contexto/evidências, executar os três domínios na ordem
canônica e agregar resultado. É read-only, determinístico e fail-closed. Não
adquire claim, não persiste e não chama provider.

### Provider adapter futuro

Responsável somente por traduzir a outbox congelada para o provider e executar
a chamada externa depois de um resultado `passed` ainda válido.

## 7. API conceitual

```text
SendTimeRevalidationService.evaluate(
    context: SendTimeRevalidationContext,
    evidence: SendTimeEvidenceBundle,
    evaluated_at: UTC datetime,
) -> SendTimeRevalidationResult
```

Regras:

- `evaluated_at` é obrigatório, UTC-aware e fornecido pelo orquestrador;
- o service não lê relógio local;
- a chamada não abre transação, não faz I/O e não altera estado;
- input inválido falha fechado;
- exceptions esperadas viram reason codes sanitizados;
- bugs inesperados não são convertidos em `passed`.

## 8. SendTimeRevalidationContext

DTO frozen conceitual:

```text
workspace_id
outbound_message_id
reminder_job_id
notification_recipient_id
contact_id
environment
channel
purpose
recipient_role
destination                    repr=False
destination_normalization_version
message_type
message_template_id
template_version
template_content_fingerprint
provider
provider_account_reference     repr=False
provider_route_key             repr=False
provider_template_id           repr=False
provider_template_name         repr=False
template_language
rendering_version
component_types
rendered_components_fingerprint
outbox_idempotency_fingerprint
```

Owner, lock token, provider credential e URL não pertencem ao contexto do
service. Ownership fica no envelope do dispatcher e é verificada nos fences de
banco. A idempotency key bruta não precisa aparecer em `repr`, logs ou resultado;
um fingerprint sanitizado basta para binding interno.

## 9. Invariantes do contexto

Antes dos guards:

1. todos os IDs são positivos e pertencem ao mesmo workspace;
2. environment e channel são concretos e suportados;
3. outbox está ligada ao `ReminderJob` canônico;
4. recipient e job apontam para o mesmo event/rule;
5. destination e normalization version coincidem entre recipient e outbox;
6. template identity coincide com o snapshot congelado;
7. provider/account/route coincidem entre job, template e outbox;
8. rendering version, component types e fingerprints são íntegros;
9. nenhum fallback escolhe binding alternativo;
10. outbox legada incompleta falha fechado e não entra no novo dispatcher.

Mismatch produz `indeterminate` não retryable para intervenção; nunca troca o
payload congelado.

## 10. SendTimeEvidenceBundle

DTO frozen conceitual:

```text
evaluated_at
compliance_evidence
destination_policy_evidence
provider_capability_evidence
```

Cada evidence contém `workspace_id`, `environment`, bindings necessários,
`source_version`, `evaluated_at` e `valid_until`. O bundle não contém:

- destination em representação textual pública;
- provider credentials;
- tokens ou headers;
- URLs autenticadas;
- raw provider response;
- regras administrativas completas;
- conteúdo renderizado.

## 11. Sources of truth

| Evidência | Fonte autoritativa | Cache send-time | Rede dentro da avaliação |
| --- | --- | --- | --- |
| opt-out | histórico atual tenant-scoped de opt-out | proibido | não |
| consent | consent log atual por purpose/channel/scope | proibido | não |
| channel policy | regras versionadas vigentes no banco | cache curto versionado opcional | não |
| recipient/destination | recipient atual + outbox congelada | proibido | não |
| destination policy | configuração versionada/materializada | cache curto por versão | não |
| kill switch | store operacional autoritativo | cache muito curto | não no service |
| feature flag | configuração/store operacional | cache muito curto | não no service |
| account/route/template readiness | evidence operacional materializada | cache muito curto | não no service |
| capability | catálogo/evidence versionada | cache curto por versão | não no service |
| rate/readiness | store operacional atual | cache muito curto | não no service |

Se uma consulta externa futura for inevitável, um collector explícito a executa
fora de transação de banco, com timeout/circuit breaker, e materializa evidence.
O `SendTimeRevalidationService` nunca vira provider client disfarçado.

## 12. Compliance atual

Contrato conceitual:

```text
SendTimeComplianceEvidenceLoader.load(context, evaluated_at)
    -> SendTimeComplianceEvidence
```

Deve reler no instante da tentativa:

- opt-out exato e scope `all`;
- consentimento aplicável a purpose/channel;
- revogação ou expiração de consentimento;
- channel policy por workspace/environment/role/purpose;
- existência e atividade atual de contact/recipient;
- binding entre destination atual e outbox.

Ausência de opt-out não autoriza isoladamente. Consentimento e channel policy
precisam também estar positivos. Estado conflitante, fonte indisponível ou
binding incompleto é `indeterminate`.

## 13. Destination atual

O `DestinationPolicyEvidenceLoader` em fase `SEND` deve reler:

- recipient atual e ativo;
- destination atual;
- normalization version atual;
- channel compatibility;
- environment policy;
- region/number kind;
- test-number versus real-number policy;
- versão e freshness da policy.

`DestinationGuard` recebe `phase=SEND` e exige coincidência entre recipient,
snapshot/outbox e evidence. Nenhum loader normaliza silenciosamente ou substitui
destination.

## 14. Provider capability atual

O `ProviderCapabilityEvidenceLoader` em fase `SEND` deve reler:

- provider e account reference;
- route e provider template identity;
- language, rendering version e component types;
- capability/source version;
- kill switch;
- feature flag;
- account readiness;
- route readiness;
- template readiness;
- rate/readiness.

`ProviderCapabilityGuard` recebe `phase=SEND`. Credentials são resolvidas apenas
pelo adapter depois de `passed`; readiness evidence nunca transporta secret.

## 15. Ordem e short-circuit

Ordem obrigatória:

```text
1. validar contexto e binding
2. compliance atual
3. DestinationGuard SEND
4. ProviderCapabilityGuard SEND
5. agregar
```

Uma implementação pode evitar trabalho posterior após bloqueio definitivo, mas
o resultado precisa preservar precedência e reason ordering. Nunca executa
rendering nem acessa PII adicional após blocked/indeterminate.

## 16. Resultado comum

```text
SendTimeRevalidationResult
- decision: passed | blocked | indeterminate
- primary_reason
- reason_codes: tuple ordenada e deduplicada
- evaluated_at
- valid_until
- retryable
- checks: tuple minimizada
```

DTO frozen, sem destination, content, credential, route/account reference,
provider response ou detalhes administrativos.

`valid_until` é o menor prazo entre todas as evidências e o orçamento máximo da
decisão. Resultado sem `valid_until` válido nunca é `passed`.

## 17. Precedência

```text
blocked > indeterminate > passed
```

Aplicação:

- qualquer bloqueio conhecido domina qualquer unknown;
- sem bloqueio, qualquer unknown/stale/unavailable produz `indeterminate`;
- `passed` exige todos os checks conhecidos, positivos e frescos;
- reasons são ordenados por domínio: binding, compliance, destination, provider;
- dentro do domínio, segurança explícita precede indisponibilidade.

## 18. Catálogo de reason codes

### Passed

```text
send_time_revalidation_passed
```

### Binding/ownership

```text
send_context_invalid
outbox_not_dispatchable
dispatch_claim_missing
dispatch_ownership_lost
dispatch_lease_expired
workspace_scope_mismatch
environment_mismatch
snapshot_binding_mismatch
recipient_binding_mismatch
provider_binding_mismatch
```

### Compliance

```text
opt_out_active
consent_missing
consent_revoked
consent_expired
channel_policy_denied
recipient_inactive
compliance_evidence_missing
compliance_evidence_stale
compliance_source_unavailable
compliance_state_conflict
```

### Destination

```text
destination_blocked
destination_invalid
destination_unsupported
destination_changed
destination_policy_version_unknown
destination_evidence_missing
destination_evidence_stale
destination_source_unavailable
```

### Provider

```text
provider_kill_switch_active
provider_feature_disabled
provider_account_inactive
provider_route_unavailable
provider_template_unavailable
provider_capability_unsupported
provider_rate_limited
provider_evidence_missing
provider_evidence_stale
provider_source_unavailable
provider_state_conflict
```

Reason codes não incluem destination, IDs externos, error text do provider ou
valor de configuração.

## 19. Retryable

Matriz conceitual:

| Classe | Decision | Retryable | Ação futura |
| --- | --- | ---: | --- |
| opt-out/revogação/policy deny | blocked | não | terminal/cancelled |
| destination permanentemente inválida | blocked | não | terminal/intervenção |
| kill switch/route/rate temporário | blocked | sim | reagendar |
| source indisponível/stale | indeterminate | sim | reagendar sem enviar |
| mismatch/estado impossível | indeterminate | não | quarentena/intervenção |
| passed | passed | não aplicável | iniciar adapter antes de expirar |

Retry nunca reutiliza evidence ou resultado anterior e nunca altera a outbox
congelada.

## 20. Freshness

### Regra comum

```text
evidence.evaluated_at <= evaluated_at <= evidence.valid_until
evaluated_at - evidence.evaluated_at <= max_age_do_grupo
```

`max_age` e orçamento de decisão são configuração versionada e fail-closed, não
defaults permissivos. Valores finais exigem benchmark operacional.

### Classes

| Grupo | Política |
| --- | --- |
| opt-out/consent/recipient | leitura atual sem cache; validade apenas para a tentativa imediata |
| channel policy | cache tenant/environment/version-scoped curto, invalidado por mudança de regra |
| destination policy | cache curto por policy/normalization version |
| capability catalog | cache curto por capability/source version |
| kill switch/feature flag | TTL muito curto e invalidação push quando disponível |
| account/route/template readiness | TTL muito curto |
| rate/readiness | menor TTL operacional; stale nunca passa |

O resultado agregado expira no primeiro prazo. Se o adapter não iniciar antes
de `valid_until`, todo o fluxo é reavaliado.

## 21. Cache e invalidation

Toda cache futura precisa de chave completa:

```text
workspace + environment + channel + provider/account/route/template
+ policy/source/capability version
```

Regras:

- nunca compartilhar entry entre workspaces ou environments;
- nunca guardar credential no entry;
- mudança de opt-out/consent invalida por evento e não espera TTL;
- kill switch invalida imediatamente quando possível;
- cache miss/unavailable não produz `ready` sintético;
- clock regression, entry futura ou `valid_until` inválido é indeterminate;
- stale-while-revalidate é proibido para autorização de envio.

## 22. Dispatch claim e lease

O dispatcher futuro precisa adquirir claim atômico antes de carregar evidence:

```text
pending/failed e retry_due
-> compare-and-set
-> sending
-> dispatch_owner
-> dispatch_token UUID v4
-> dispatch_locked_at database time
-> dispatch_lock_expires_at database time + lease
-> dispatch_attempt_id
```

Owner/token/lease não autorizam envio; apenas estabelecem exclusão e fencing.
Cada write posterior exige workspace, outbox id, status, owner, token, attempt e
lease ativa.

`updated_at` não substitui lease. A recuperação de `sending` por idade sem token
pode permitir stale worker finalizar uma tentativa já retomada.

## 23. Fases transacionais

### Transação A — claim

- selecionar candidato tenant-scoped;
- adquirir owner/token/lease atomicamente;
- registrar attempt identity;
- commit rápido;
- nenhuma rede.

### Fase B — coleta

- obter evidence operacional sob timeouts;
- provider collection, se existir, ocorre sem transação de banco aberta;
- nenhuma chamada ao adapter de envio.

### Transação C — fence e compliance final

- row lock da outbox por workspace/id;
- validar owner/token/attempt/lease;
- reler compliance, recipient e binding atuais;
- validar freshness das evidências operacionais;
- executar/agregar revalidation;
- persistir somente auditoria sanitizada e decisão operacional;
- commit rápido.

### Fase D — adapter/HTTP

- iniciar somente se decisão é `passed` e ainda fresca;
- nenhuma transação de banco permanece aberta;
- usar request identity estável quando o provider suportar idempotência.

### Transação E — finalização

- finalizar por owner/token/attempt;
- registrar provider message id/receipt sanitizado;
- stale worker afeta zero rows;
- erro ambíguo nunca vira envio confirmado.

## 24. Fence imediatamente antes do adapter

O fence final verifica no mesmo instante lógico:

- claim ainda pertence ao worker;
- lease continua ativa com margem mínima;
- outbox continua `sending` e não terminal;
- snapshot e bindings continuam íntegros;
- compliance relida está positiva;
- evidências continuam dentro de freshness;
- resultado agregado continua `passed`.

Depois do commit, o adapter deve começar dentro de um orçamento curto. Se o
orçamento vencer, repetir Transação C; não prolongar artificialmente a validade.

## 25. TOCTOU residual

Não existe atomicidade total entre banco local e HTTP externo sem protocolo
distribuído do provider. A Domain 14C não finge eliminar esse intervalo.

Mitigações obrigatórias:

- janela mínima entre fence e adapter;
- nenhum trabalho pesado após `passed`;
- lease com margem suficiente;
- request identity/idempotency estável;
- finalização fenced;
- timeout curto;
- estado ambíguo tratado como unknown, não como failed seguro para resend;
- reconciliação por callback/provider message id quando disponível;
- nova revalidation em toda nova tentativa.

Um opt-out que chega estritamente depois do commit do fence e antes do HTTP é um
risco residual inevitável; observabilidade e janela curta são obrigatórias.

## 26. Concorrência e duplicidade

Invariantes futuras:

1. somente um claim ativo por outbox;
2. cada claim tem token e attempt identity únicos;
3. stale worker não finaliza claim novo;
4. retry usa a mesma outbox congelada;
5. provider request identity não muda após resposta ambígua;
6. callback é correlacionado à attempt/outbox correta;
7. recovery não reenvia automaticamente quando o resultado externo é unknown;
8. `provider_message_id` único/conflitante falha fechado.

## 27. Attempts e backoff

O contador de envio deve representar invocação real do adapter, não apenas
falha de revalidation. Bloqueio ou indeterminate antes do adapter pode atualizar
agenda/revalidation count, mas não deve fingir uma tentativa HTTP.

O schema atual possui `attempt_count`, `max_attempts` e `next_attempt_at`, porém
não distingue revalidation attempt, dispatch claim e provider send attempt. A
schema foundation deve fechar essa semântica antes do dispatcher.

## 28. PII, masking e logs

Proibido em repr, exceptions, reason codes, métricas, report e checkpoint:

- destination completa;
- body/components;
- provider account/route/template identifiers completos;
- access token, app secret, credential ou header;
- URL autenticada;
- raw provider payload.

Permitido de forma sanitizada:

- IDs internos;
- workspace/environment/channel;
- decision e reason code;
- evidence/source versions;
- timestamps e durations;
- destination/account/route fingerprints irreversíveis e truncados;
- attempt id interno opaco.

## 29. Observabilidade mínima

Eventos futuros:

```text
dispatch_claimed
send_time_revalidation_started
send_time_revalidation_passed
send_time_revalidation_blocked
send_time_revalidation_indeterminate
dispatch_fence_failed
provider_attempt_started
provider_attempt_unknown
provider_attempt_completed
```

Métricas agregadas por decision/reason/environment/provider, sem destination.
Persistir decisão serve a auditoria; nunca permite reutilizar autorização.

## 30. Estado atual do schema 0017

Disponível:

- outbox única por reminder job;
- workspace e reminder job binding;
- destination e normalization version congeladas;
- provider/account/route/template binding;
- template/rendering fingerprints;
- idempotency key;
- status, attempts, next attempt e provider message id;
- eligibility timestamp.

Ausente:

- dispatch owner/token/locked_at/expires_at;
- attempt identity fenced;
- compare-and-set seguro de finalização;
- estado explícito de resposta externa unknown;
- decisão/reason/evaluated_at/valid_until de revalidation;
- versions/fingerprints sanitizados das evidências avaliadas;
- separação entre revalidation attempt e provider attempt;
- correlação forte de callback com attempt;
- política de recovery para ambiguous send.

## 31. Classificação dos gaps

| Gap | Bloqueador? | Motivo |
| --- | ---: | --- |
| dispatch owner/token/lease | sim | sem exclusão e fence após liberar transação |
| attempt identity | sim | stale worker e callback podem atingir tentativa errada |
| estado provider outcome unknown | sim | retry automático pode duplicar envio |
| revalidation decision audit | sim para integração segura | recovery precisa distinguir bloqueio, unknown e HTTP |
| evidence versions/fingerprints | não para avaliação pura | útil para auditoria; nunca autoriza reuso |
| provider receipt/message id | já parcial | existe, mas precisa binding à attempt futura |
| retry schedule | já parcial | existe, mas sem semântica separada de revalidation/send |
| raw evidence persistence | não e indesejado | aumenta PII/secret risk e não substitui freshness |

Conclusão:

```text
schema gap bloqueador: sim
```

## 32. Requisitos da próxima schema foundation

A próxima sprint deve desenhar/implementar somente a fundação persistente
necessária, com migration separada e testes SQLite/PostgreSQL. Deve avaliar:

- owner/token/lease e índices de claim;
- attempt identity e estado unknown;
- decisão/reasons/timestamps sanitizados;
- separação ou definição formal dos counters;
- checks de consistência e upgrade/downgrade seguro;
- zero provider, HTTP ou produção.

## 33. Sequência recomendada

```text
Domain 14D — Send-time dispatch claim and decision schema foundation
Domain 14E — Send-time evidence loaders foundation
Domain 14F — SendTimeRevalidationService foundation
Domain 14G — Send-time revalidation integration safety
Dispatcher design
Dispatcher foundation
Provider adapter design
```

Nenhuma sprint seguinte é iniciada automaticamente.

## 34. Critérios futuros de aceite

- outbox congelada nunca é autorização;
- every dispatch attempt possui ownership fenced;
- compliance é relida imediatamente antes do adapter;
- destination e provider guards usam `phase=SEND`;
- `blocked > indeterminate > passed`;
- stale/missing/unavailable nunca passa;
- decisão expirada é reavaliada;
- nenhuma transação cruza HTTP;
- ambiguous provider outcome não autoriza resend cego;
- PII e credentials ficam fora dos DTOs/resultados;
- produção permanece explicitamente não autorizada.

## 35. Implementação da schema foundation na Domain 14D

A migration `0018_send_time_dispatch_claim_decision_schema_foundation` resolve
o gap bloqueador da seção 31 com uma entidade histórica
`OutboundDispatchAttempt`.

O claim não é armazenado como estado sobrescrevível da outbox. Cada attempt
preserva:

- `attempt_id` e `provider_request_id` únicos;
- owner, token, `dispatch_locked_at` e `dispatch_lock_expires_at`;
- claim `active | released | lost`;
- decisão `passed | blocked | indeterminate`, reasons e freshness;
- outcome `not_started | in_flight | accepted | rejected | unknown`;
- timestamps de invocação/outcome e provider message id quando aceito.

Um índice parcial único permite no máximo uma attempt `active` ou `lost` por
outbox. `lost` e `unknown` são estados não resolvidos: não podem ser convertidos
em release segura para resend sem reconciliação explícita. A FK composta
`workspace_id + outbound_message_id` impede binding cross-tenant.

Rows legadas não recebem attempt ou backfill. O contador
`outbound_messages.attempt_count` continua legado; a futura invocação real será
determinada por `provider_invoked_at` e pelo outcome da attempt.

O schema não implementa claim service, evidence loader, revalidation service,
dispatcher, provider adapter, callback, HTTP ou produção. Próxima etapa:
`Domain 14E — Send-time evidence loaders foundation`.

## 36. Produção

Produção não está autorizada. Este documento não cria tráfego, credential
lookup, provider adapter, dispatcher, HTTP ou envio real.
