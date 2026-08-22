# Guard evidence loaders design

## Domain 14G — integração e TOCTOU

`SendTimeGuardEvidenceLoader` agora é composto explicitamente por
`SendTimeRevalidationIntegrationService`. A integração não duplica regras dos
loaders ou guards: ela carrega o bundle no instante único de avaliação e o
entrega ao recorder fenced da attempt exata.

O bundle nunca é reutilizado como autorização durável. Mesmo após uma decisão
`passed`, o gate final relê ownership, token, lease, provider outcome, estado da
outbox e freshness da decisão. Fonte indisponível, evidência stale, fence
perdido ou mudança após a carga permanece `blocked`/`indeterminate` ou recusa
de continuação; nunca há provider fallback.

Os loaders continuam sem provider, HTTP, credential lookup, mutation ou cache
global. A validação completa fechou em `2485 passed, 122 skipped` localmente e
`2607 passed, 0 skipped` no PostgreSQL.

## Domain 14F — consumo fenced das evidências

O bundle produzido pelos loaders agora é consumido por
`SendTimeRevalidationService`. Os loaders continuam read-only e não adquirem
claim; a nova camada pura executa compliance e os guards `SEND`, enquanto o
recorder transacional vincula o resultado à `OutboundDispatchAttempt` exata.

Freshness do bundle não é ampliada: a decisão usa o menor `valid_until` entre
bundle, orçamento de decisão e lease. Evidence ausente, stale ou conflitante
nunca produz `passed`. Provider network, credential lookup e HTTP continuam
fora dos loaders e da revalidation.

## Domain 14E — send-time loaders implementados

`app/services/send_time_guard_evidence_loader.py` materializa os contratos
read-only necessários imediatamente antes da futura revalidação:

- `SendTimeComplianceEvidenceLoader` para opt-out, consent, channel policy e
  atividade atual de contact/recipient;
- `SendTimeDestinationPolicyEvidenceLoader` para recipient, destination,
  normalization version e policy atual;
- `SendTimeProviderCapabilityEvidenceLoader` para binding, capability,
  account/route/template readiness, kill switch, feature flag e rate state;
- `SendTimeGuardEvidenceLoader` para compor um bundle frozen com precedência
  `blocked > indeterminate > passed` e menor `valid_until`.

As fontes permanecem ports explícitas e injetadas. Todas recebem `Session`,
scope tenant/environment/attempt e `evaluated_at`, são chamadas uma vez sob
`Session.no_autoflush` e não podem mutar a unit of work. Não existe source
operacional padrão, fallback permissivo, cache global, credential lookup,
provider client, HTTP ou rede.

O contexto vincula workspace, outbox e `OutboundDispatchAttempt`, mas os
loaders não adquirem, renovam, liberam ou persistem claim. O bundle também não
executa os guards nem grava decisão. Essas responsabilidades pertencem à
Domain 14F — `SendTimeRevalidationService foundation`.

Freshness máxima v1 implementada:

| Evidência | Limite send-time |
| --- | ---: |
| compliance | 5 s |
| destination policy | 30 s |
| provider capability | 30 s |
| kill switch / feature flag | 5 s |
| rate/readiness | 10 s |

Missing, unavailable, stale, versão desconhecida, scope mismatch, binding
conflict ou source mutante nunca produz `passed`. Destination, dispatch token e
provider references ficam fora de `repr`, reasons e resultados públicos.

Validação da foundation: `31 passed` nos testes locais novos, `5 passed` nos
testes PostgreSQL novos, suíte normal `2455 passed, 114 skipped` e suíte
PostgreSQL `2569 passed, 0 skipped`. Alembic permanece em `0018`.

## Domain 14C — fronteira send-time fechada

O contrato canônico de orquestração está em
`docs/SEND_TIME_REVALIDATION_DESIGN.md`. Preparation evidence continua sem
autorizar envio. No send-time, compliance, destination policy e provider
capability precisam ser carregados novamente e agregados com precedência
`blocked > indeterminate > passed`.

A análise do schema 0017 encontrou gap bloqueador de dispatch ownership:
`OutboundMessage` não possui owner/token/lease/attempt fence nem estado seguro
para provider outcome unknown. Por isso, a próxima sprint é Domain 14D —
Send-time dispatch claim and decision schema foundation. Os loaders send-time
passam para Domain 14E.

## Domain 14B — preparation loaders implementados

`app/services/preparation_guard_evidence_loader.py` materializa o contrato de
preparation sem alterar o pipeline existente. A foundation contém:

- `DestinationPolicyEvidenceLoader`;
- `ProviderCapabilityEvidenceLoader`;
- `DeliveryPreparationGuardEvidenceLoader`, compatível com o resolver protocol
  já exigido por `DeliveryPreparationService`;
- contexts, source records e resultados frozen, com campos sensíveis fora de
  `repr`;
- source ports explícitas que recebem `Session`, scope e `evaluated_at`;
- execução das fontes sob `Session.no_autoflush`, sem add/flush/commit/rollback;
- validação de tenant/environment, binding, versão, availability e freshness;
- `blocked > indeterminate > passed`, preservando evidence completa para a
  decisão canônica dos guards quando seguro;
- detecção fail-closed de mutação da unit of work pela source.

Não existe source operacional padrão, fallback de produção, cache global,
provider client, HTTP ou credential. As fontes autoritativas continuam
injetadas; ausência ou falha retorna evidence indisponível e impede
preparation. Nenhuma migration ou model foi criado.

A próxima etapa é exclusivamente o design da revalidação send-time na Domain
14C. Os loaders desta sprint não autorizam envio e não devem ser reutilizados
como evidência atual no dispatch.

## 1. Status e decisão

Este documento fecha o design da Domain 14A. Ele não implementa loaders,
queries, cache, provider client, dispatcher, HTTP, models ou migrations e não
autoriza produção.

Decisão de schema:

```text
schema gap bloqueador: não
```

Os contratos atuais já recebem evidências transitórias e o schema
`0017_template_rendering_provider_component_schema_foundation` preserva os
bindings necessários para iniciar loaders de preparation. Estado operacional
volátil não deve ser adicionado ao snapshot/outbox como autorização duradoura.
Persistência operacional ou auditoria futura pode exigir schema aditivo, mas
não bloqueia a foundation read-only da Domain 14B.

Próxima sequência:

1. Domain 14B — Preparation evidence loaders foundation;
2. Domain 14C — Send-time revalidation design;
3. Domain 14D — Send-time evidence loaders foundation;
4. somente depois, design de dispatcher.

## 2. Princípio central

```text
dados relativamente estáveis
-> podem ser carregados no preparation-time

estado operacional volátil
-> precisa ser revalidado no send-time
```

Um loader fornece evidência; não inventa policy, readiness ou autorização. Um
`passed` na preparação prova somente que a mensagem pode ser preparada naquele
instante. Ele nunca substitui nova evidência imediatamente antes do envio.

É proibido transformar um loader de preparation em provider client disfarçado
dentro da Transaction B. Preparation não chama Meta, provider, DNS ou HTTP. Se
uma fonte externa for necessária no futuro, um coletor explícito deve obter e
materializar a evidência fora da transação antes da avaliação.

## 3. Posição no fluxo

Preparation:

```text
context resolver
-> DestinationPolicyEvidenceLoader
-> ProviderCapabilityEvidenceLoader
-> Transaction B
   -> Eligibility
   -> DeliveryGuard
   -> DestinationGuard
   -> ProviderCapabilityGuard
   -> rendering
   -> snapshot
   -> outbox
```

Envio futuro:

```text
dispatcher
-> SendTimeComplianceEvidenceLoader
-> DestinationPolicyEvidenceLoader (phase=send)
-> ProviderCapabilityEvidenceLoader (phase=send)
-> compliance revalidation
-> DestinationGuard
-> ProviderCapabilityGuard
-> provider adapter
-> HTTP
```

Os loaders concluem antes do primeiro uso da evidência. O carregamento de
provider evidence com rede, se futuramente aprovado, ocorre fora da transação
de preparation e fora de qualquer transação que mantenha locks de negócio.

## 4. Resultado comum de carregamento

API conceitual comum:

```text
Loader.load(context, evaluated_at) -> EvidenceLoadResult[T]
```

`context` e resultado são frozen. `evaluated_at` é fornecido pelo chamador,
aware e UTC; nenhum loader consulta relógio silenciosamente.

```text
EvidenceLoadResult[T]
  decision: passed | blocked | indeterminate
  evidence: T | None
  reason_codes: tuple[str, ...]
  evaluated_at: UTC datetime
  source_versions: mapping[str, str]
  source_evaluated_at: mapping[str, UTC datetime]
  source_valid_until: mapping[str, UTC datetime]
  retryable: bool
```

Precedência ao combinar fontes:

```text
blocked > indeterminate > passed
```

- `passed`: fontes obrigatórias localizadas, no mesmo tenant/environment e
  frescas; `evidence` está completa;
- `blocked`: fonte autoritativa, disponível e fresca contém negação explícita
  ou incompatibilidade conhecida;
- `indeterminate`: autorização não pôde ser provada por ausência,
  indisponibilidade, expiração, conflito, versão desconhecida ou erro de fonte.

`blocked` e `indeterminate` são fail-closed. Nenhum permite rendering, expansão
de PII, snapshot, outbox, adapter ou HTTP. `retryable` nunca é autorização.
Erros de shape/tipo são erros de programação sanitizados; falhas esperadas de
infraestrutura viram `indeterminate`; exceções inesperadas abortam a operação.

## 5. Isolamento, privacidade e credenciais

Toda consulta usa `workspace_id` e `environment` na chave. Não há fallback
global, cross-workspace ou entre environments.

- busca tenant-scoped sem registro não tenta descobrir outro workspace;
- mismatch conhecido entre objetos já carregados é `blocked`; existência em
  outro tenant permanece indistinguível de ausência e é `indeterminate`;
- destination, account reference, route key e provider template references
  ficam fora de `repr`, errors, logs, metrics, reports e checkpoints;
- nenhum DTO contém token, password, API key, authorization header, cookie,
  client secret, private key ou URL autenticada;
- cache não usa destination completa como chave observável; pode usar ID
  tenant-scoped ou HMAC rotacionável fora do DTO e da telemetria;
- logs usam IDs internos, versões, idade, decisão e reason codes sanitizados.

## 6. Política comum de cache e freshness

Nenhuma evidência é válida indefinidamente. Cada grupo inclui `source_version`,
`evaluated_at` e `valid_until`. Freshness exige:

```text
source.evaluated_at <= evaluated_at <= source.valid_until
```

Timestamp naive, futuro além da tolerância, validade invertida, versão vazia ou
idade acima da policy resulta em `indeterminate`. Não há stale-while-revalidate
nem grace period.

| Grupo | Preparation | Send-time | Cache |
| --- | ---: | ---: | --- |
| destination policy/version | 5 min | 30 s | tenant/environment/channel/version |
| capability catalog/binding | 5 min | 30 s | tenant/environment/provider/binding/version |
| account/route/template readiness | até 30 s | 30 s | somente materialização versionada |
| kill switch | 30 s | 5 s | curto, invalidação imediata |
| feature flags | 30 s | 5 s | curto, invalidação imediata |
| rate/readiness | 30 s | 10 s | curto, sem grace period |
| opt-out e consent | não autorizam envio | 5 s | sem cache compartilhado |
| channel policy de envio | não autoriza envio | 5 s | request/transaction local |

Os limites são máximos v1. TTL menor é permitido; aumento exige nova versão de
policy. Revogação, switch, route/account disable ou policy replacement invalida
cache antes do TTL.

## 7. DestinationPolicyEvidenceLoader

API conceitual:

```text
DestinationPolicyEvidenceLoader.load(context, evaluated_at)
  -> EvidenceLoadResult[DestinationPolicyEvidence]
```

Input mínimo:

```text
DestinationPolicyLoadContext
  phase: preparation | send
  workspace_id: int
  notification_recipient_id: int
  outbound_message_id: int | None
  environment: str
  channel: str
  destination: SensitiveString
  destination_normalization_version: str
```

O output bem-sucedido é o `DestinationPolicyEvidence` já consumido pelo
`DestinationGuard`: scope, destination protegida, normalization/policy version,
availability, environment/region/test/real states e timestamps.

### 7.1 Fontes autoritativas

| Evidência | Fonte v1 | Tipo |
| --- | --- | --- |
| destination e normalization version | `NotificationRecipient`; outbox no send-time para cross-check | banco |
| channel/environment binding | context/snapshot/outbox imutáveis | banco |
| normalization versions suportadas | registry versionado | configuração |
| region/country policy | policy tenant/environment versionada | banco ou configuração materializada |
| test number classification/allowlist | policy tenant/environment versionada | banco ou configuração materializada |
| real destination allowance | policy tenant/environment versionada | banco ou configuração materializada |

O loader não normaliza, corrige ou substitui destination. Versão explicitamente
não suportada é `blocked`; registry/policy ausente ou indisponível é
`indeterminate`.

### 7.2 Acesso e cache

- preparation: banco tenant-scoped, configuração versionada e cache controlado;
  nenhuma rede de provider;
- send-time: relê recipient, snapshot/outbox e policy atual, TTL máximo 30 s;
- chave inclui workspace, environment, channel, policy version e identidade
  interna do recipient, nunca telefone em claro na telemetria;
- alteração de recipient, policy, environment ou allowlist invalida a entrada;
- source unavailable, stale ou conflitante é `indeterminate` retryable;
- negação explícita fresca de environment/region/test/real é `blocked`.

Reason codes de loader v1:

```text
destination_evidence_loaded
destination_policy_blocked
destination_policy_missing
destination_policy_unavailable
destination_policy_stale
destination_policy_version_unknown
destination_policy_scope_mismatch
destination_policy_source_conflict
```

## 8. ProviderCapabilityEvidenceLoader

API conceitual:

```text
ProviderCapabilityEvidenceLoader.load(context, evaluated_at)
  -> EvidenceLoadResult[ProviderCapabilityEvidence]
```

Input mínimo:

```text
ProviderCapabilityLoadContext
  phase: preparation | send
  workspace_id: int
  job_id: int
  outbound_message_id: int | None
  environment: str
  channel: str
  message_type: str
  provider: str
  provider_account_reference: SensitiveReference
  provider_route_key: SensitiveReference
  provider_template_id: SensitiveReference
  provider_template_name: SensitiveReference
  template_language: str
  rendering_version: str
  component_types: tuple[str, ...]
```

O output bem-sucedido é o `ProviderCapabilityEvidence` já consumido pelo
`ProviderCapabilityGuard`, com versões e timestamps independentes por grupo.

### 8.1 Fontes autoritativas

| Grupo | Representação | Fonte v1 |
| --- | --- | --- |
| provider binding | referências opacas tenant/environment-scoped | context/snapshot/outbox no banco |
| capability catalog | versões, tipos, language, rendering e components | registry/configuração materializada |
| account readiness | `ready | blocked | unknown`, versão e validade | estado operacional materializado |
| route readiness | `ready | blocked | unknown`, versão e validade | estado operacional materializado |
| template readiness | `ready | blocked | unknown`, versão e validade | catálogo/materialização confiável |
| kill switch | `inactive | active | unknown`, versão e validade | controle administrativo autoritativo |
| feature flag | `enabled | disabled | unknown`, versão e validade | feature registry autoritativo |
| rate/readiness | `ready | limited | unknown`, versão e validade | estado operacional materializado |

Account/route references identificam binding; não são credentials. O loader
não recebe access token e não resolve segredo. Readiness é estado explícito e
temporal, nunca inferência pela presença do binding.

### 8.2 Preparation-time

Preparation pode usar bindings persistidos, capability catalog versionado,
controles locais e último estado operacional materializado ainda fresco.

Preparation não pode:

- chamar provider, Meta ou HTTP;
- renovar token ou consultar credential store;
- inferir `ready` pela presença de account/route/template;
- estender TTL quando a fonte está indisponível;
- executar rede dentro ou ao redor de locks da Transaction B.

Sem materialização fresca, o resultado é `indeterminate`. Kill switch ativo,
feature desabilitada, account/route/template bloqueado ou rate limited fresco é
`blocked` conforme a semântica do guard.

### 8.3 Send-time e eventual provider access

No send-time, capability/readiness usam TTLs curtos. Somente essa fase pode
futuramente depender de informação recém-coletada do provider. O acesso deve
pertencer a componente explícito, como `ProviderOperationalEvidenceCollector`,
com timeout, circuit breaker e credentials fora dos DTOs.

O loader pode consumir materialização desse coletor ou delegar a ele fora de
transações. Ele não vira adapter, não monta payload e não envia. Timeout ou
fonte indisponível é `indeterminate`, nunca `passed` por valor stale.

Reason codes de loader v1:

```text
provider_evidence_loaded
provider_capability_blocked
provider_capability_missing
provider_capability_unavailable
provider_capability_stale
provider_capability_version_unknown
provider_capability_scope_mismatch
provider_capability_source_conflict
provider_kill_switch_active
provider_feature_disabled
provider_rate_limited
```

## 9. SendTimeComplianceEvidenceLoader

API conceitual:

```text
SendTimeComplianceEvidenceLoader.load(context, evaluated_at)
  -> EvidenceLoadResult[SendTimeComplianceEvidence]
```

Input mínimo:

```text
SendTimeComplianceLoadContext
  workspace_id: int
  job_id: int
  outbound_message_id: int
  notification_recipient_id: int
  contact_id: int
  environment: str
  channel: str
  purpose: str
  recipient_role: str
  destination: SensitiveString
```

Output conceitual:

```text
SendTimeComplianceEvidence
  workspace_id: int
  environment: str
  channel: str
  purpose: str
  recipient_role: str
  opt_out_state: allowed | blocked | unknown
  opt_out_version: str
  consent_state: allowed | blocked | unknown
  consent_version: str
  channel_policy_state: allowed | blocked | unknown
  channel_policy_version: str
  evaluated_at: UTC datetime
  valid_until: UTC datetime
```

### 9.1 Fontes autoritativas

- opt-out: estado efetivo derivado de `OptOutLog` pelo service/guard canônico,
  tenant-scoped e vinculado a destination/channel/purpose;
- consent: estado efetivo derivado de `ConsentLog`, com purpose, recipient role
  e channel compatíveis;
- channel policy: `ChannelPolicyRule` aplicável ao scope e guard canônico;
- snapshot/outbox: identidade imutável para comparação, nunca autorização atual.

O loader não replica regras de compliance. Revogação ou opt-out ativo fresco é
`blocked`. Ausência exigida, conflito, indisponibilidade ou stale é
`indeterminate`.

### 9.2 Acesso e freshness

- pode acessar banco no send-time com queries tenant-scoped;
- pode ler configuração versionada de channel policy;
- não acessa provider e não precisa de credential;
- não usa cache compartilhado para opt-out/consent, apenas reuse request-local;
- validade máxima v1 é 5 s e termina antes de qualquer espera longa;
- após fila, sleep, backoff ou espera, compliance é carregada novamente;
- opt-out, revogação ou policy alterada invalida resultado em memória.

Reason codes de loader v1:

```text
send_time_compliance_evidence_loaded
send_time_opt_out_blocked
send_time_consent_blocked
send_time_channel_policy_blocked
send_time_compliance_missing
send_time_compliance_unavailable
send_time_compliance_stale
send_time_compliance_scope_mismatch
send_time_compliance_source_conflict
```

## 10. Matriz de acesso

| Loader/fase | Banco | Configuração | Cache | Provider network |
| --- | --- | --- | --- | --- |
| DestinationPolicy / preparation | sim | sim | versionado | não |
| DestinationPolicy / send | sim | sim | TTL curto | não |
| ProviderCapability / preparation | sim | sim | materialização fresca | proibido |
| ProviderCapability / send | sim | sim | TTL curto | futuramente via coletor explícito fora de transação |
| SendTimeCompliance | sim | sim | request-local | não |

Nenhum loader acessa provider durante preparation. Nenhum loader envia
mensagem, monta payload ou autoriza produção.

## 11. Invalidação e conflitos

Eventos mínimos de invalidação:

- recipient/destination/normalization version alterados;
- destination policy, região ou test numbers substituídos;
- account, route ou template desabilitado;
- capability catalog ou provider binding alterados;
- kill switch, feature flag ou rate/readiness atualizados;
- opt-out registrado/revertido ou consent concedido/expirado/revogado;
- channel policy substituída.

Conflito entre fontes de mesma autoridade é `indeterminate`. Negação explícita
fresca prevalece como `blocked` quando scope/versão são comprovados. Fonte menos
autoritativa nunca sobrescreve fonte autoritativa.

## 12. Schema gaps avaliados

| Gap potencial | Classificação | Decisão |
| --- | --- | --- |
| destination policy persistida por tenant | não bloqueador | 14B pode usar registry/config injetada |
| capability catalog/version | não bloqueador | cabe em evidence transitória e registry versionado |
| account/route/template readiness materializada | não bloqueador para 14B | ausência falha indeterminate; send-time será fechado em 14C |
| kill-switch/feature/rate store | não bloqueador para 14B | source ports podem ser injetadas |
| auditoria de evidence lineage | não bloqueador | necessária antes de produção, não para loader read-only |
| send-time compliance snapshot | não desejado como autorização | compliance deve ser relida |

Conclusão:

```text
schema gap bloqueador: não
próxima sprint: Domain 14B — Preparation evidence loaders foundation
```

## 13. Critérios para implementação futura

Domain 14B deve:

- implementar somente loaders de preparation read-only;
- usar ports explícitas para fontes tenant-scoped;
- produzir os DTOs esperados pelos guards atuais;
- não fazer rede, HTTP, provider, dispatcher ou send-time;
- não sintetizar `ready` quando fonte falta;
- manter Transaction B livre de I/O externo;
- preservar PII/credentials fora de repr, errors e logs;
- criar migration somente se gap bloqueador novo for demonstrado e aprovado.

Domain 14C fechará orquestração send-time, ownership, timeouts, ordem e
fronteiras transacionais. Domain 14D implementará loaders send-time somente
depois desse design. Dispatcher real permanece posterior.
