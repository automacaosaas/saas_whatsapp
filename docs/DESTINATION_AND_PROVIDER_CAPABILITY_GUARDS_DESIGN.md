# Destination and Provider Capability Guards design

## Domain 14C — consumo obrigatório em send-time

`DestinationGuard` e `ProviderCapabilityGuard` devem ser repetidos com
`phase=SEND` depois de compliance atual e antes do provider adapter. O contrato
completo está em `docs/SEND_TIME_REVALIDATION_DESIGN.md`.

Evidence de preparation, `AlreadyPrepared` ou outbox congelada não substituem
essa avaliação. Destination, policy, kill switch, feature flag, account, route,
template, capability e rate/readiness precisam estar atuais e dentro da
freshness agregada da tentativa.

## Domain 14A — fontes autoritativas de evidência

O contrato canônico dos loaders está em
`docs/GUARD_EVIDENCE_LOADERS_DESIGN.md`. Ele define fontes tenant-scoped,
cache/TTL/freshness, invalidação, indisponibilidade e a separação entre dados
estáveis da preparação e estado operacional relido no envio.

Preparation não chama provider nem HTTP e não transforma o evidence resolver
em provider client dentro da Transaction B. Schema gap bloqueador foi
classificado como não; a próxima implementação é a Domain 14B, restrita aos
loaders read-only de preparation.

## Domain 13Z — integração segura no preparation

O pipeline concreto agora executa `DeliveryEligibilityService -> DeliveryGuard
-> DestinationGuard -> ProviderCapabilityGuard -> rendering -> snapshot ->
outbox`. Os dois novos guards recebem o mesmo `evaluated_at` UTC do banco e um
bundle transitório de evidências resolvido por dependência explícita.

Somente `passed` nos dois guards permite rendering. `blocked` usa a finalização
bloqueada existente; `indeterminate`, evidência ausente/divergente e resultado
fora de escopo exigem rollback integral e não criam snapshot ou outbox. O
resolver concreto de evidências continua fora desta sprint.

Essa avaliação é somente preparation-time. Ela não é persistida como
autorização de envio: a futura orquestração send-time deve reler contexto,
obter evidência fresca e repetir compliance, destination e provider capability
antes do adapter.

## Domain 13Y — ProviderCapabilityGuard foundation implementada

`app/services/provider_capability_guard.py` implementa o contrato puro
`ProviderCapabilityGuard.evaluate(context, evaluated_at)`. O guard não recebe
`Session`, não consulta banco, cache, relógio ou rede e não altera estado.

Contratos executáveis:

- phases `preparation` e `send` com resultado fail-closed;
- catálogo v1 restrito a Meta, WhatsApp, template, `pt_BR` e
  `restricted-components-v1`;
- identidade exata de account, route, provider template, language, rendering e
  components, com referências sensíveis fora de `repr` e resultados;
- capability/readiness evidence frozen e tenant/environment-scoped;
- freshness independente para capability, kill switch/feature flag e rate;
- account, route, template, capability, switch, feature e rate tri-state;
- send exige snapshot/outbox completos e coincidentes;
- rate limited é bloqueio retryable; o guard não agenda retry;
- `blocked > indeterminate > passed`, reason codes ordenados e deduplicados.

A foundation permanece desacoplada de DeliveryGuard, DestinationGuard,
preparation, rendering, snapshot, outbox, dispatcher e provider. Não existe
migration, model ou teste PostgreSQL específico porque o componente é puro; a
suíte PostgreSQL completa continua sendo gate obrigatório.

Validação da Domain 13Y: `127 passed` nos testes novos, `556 passed` na
regressão adjacente, suíte normal `2328 passed, 100 skipped` e suíte PostgreSQL
completa `2428 passed, 0 skipped`. Alembic permanece em `0017`.

## Domain 13X — DestinationGuard foundation implementada

`app/services/destination_guard.py` implementa o contrato puro
`DestinationGuard.evaluate(context, evaluated_at)`. O componente não recebe
`Session`, não consulta banco ou relógio, não usa rede e não altera estado.

Contratos executáveis:

- phases `preparation` e `send`;
- decisions `passed`, `blocked` e `indeterminate` com precedência fail-closed;
- `whatsapp` + `whatsapp-e164-v1` e regex E.164 exata;
- policy evidence frozen, tenant/environment/channel/destination-scoped;
- freshness de 5 minutos em preparation e 30 segundos em send;
- send exige recipient, snapshot e outbox completos e coincidentes;
- production bloqueada; environment, region e test/real number são tri-state;
- destination fica fora de `repr`, result, exception, reason e logs;
- reason codes seguem o catálogo v1 documentado.

A foundation permanece isolada: não foi ligada a eligibility, DeliveryGuard,
rendering, snapshot, outbox, dispatcher ou provider. Não existe migration nem
teste PostgreSQL específico porque o componente é deliberadamente puro. A
suíte PostgreSQL completa continua sendo gate obrigatório.

Validação da Domain 13X: `91 passed` nos testes novos, `358 passed` na
regressão adjacente, suíte normal `2201 passed, 100 skipped` e suíte PostgreSQL
completa `2301 passed, 0 skipped`. Alembic permanece em `0017`.

## 1. Status e decisão

Este documento fecha o design da Domain 13W. Ele não implementa guards, não
altera services, models ou migrations e não autoriza provider, HTTP, dispatcher
ou produção.

Decisão de schema:

```text
schema gap bloqueador: não
```

O schema `0017_template_rendering_provider_component_schema_foundation` já
preserva os bindings imutáveis mínimos para iniciar os dois guards. Estado
operacional atual, como readiness, kill switch, rate state e disponibilidade do
provider, deve chegar como evidência versionada e temporal ao guard e ser
revalidado no envio. Persisti-lo na outbox como autorização duradoura seria
incorreto.

Próxima sequência:

1. Domain 13X — DestinationGuard foundation;
2. Domain 13Y — ProviderCapabilityGuard foundation;
3. Domain 13Z — Guard integration safety.

## 2. Princípio central

```text
mensagem preparada corretamente != mensagem ainda autorizada a ser enviada agora
```

Preparation-time prova que a intenção de entrega está estruturalmente coerente
e pode gerar snapshot/outbox. Send-time prova novamente que a entrega continua
permitida e operacional imediatamente antes do adapter e do HTTP. Um `passed`
na preparação nunca pode ser reutilizado como autorização de envio.

## 3. Posição futura no pipeline

Preparation:

```text
Eligibility
-> DeliveryGuard
-> DestinationGuard preparation-time
-> ProviderCapabilityGuard preparation-time
-> rendering pipeline
-> snapshot
-> outbox
```

Envio:

```text
Dispatcher
-> send-time compliance revalidation
-> DestinationGuard send-time
-> ProviderCapabilityGuard send-time
-> provider adapter
-> HTTP
```

`send-time compliance revalidation` reavalia opt-out, consentimento, channel
policy e demais autorizações de produto. Os dois guards deste documento não
substituem essa camada.

## 4. Resultado comum

Os dois componentes usam o mesmo vocabulário:

```text
passed
blocked
indeterminate
```

Precedência ao combinar checks:

```text
blocked > indeterminate > passed
```

- `passed`: todas as condições obrigatórias foram provadas com evidência válida
  para a fase atual;
- `blocked`: existe uma negação explícita, incompatibilidade conhecida ou
  violação de policy;
- `indeterminate`: não foi possível provar autorização por ausência, expiração,
  inconsistência ou indisponibilidade de evidência.

`blocked` e `indeterminate` são fail-closed. Nenhum dos dois permite renderizar
na preparação nem chamar provider no envio. Checks conhecidos podem ser
avaliados até o fim para produzir reason codes sanitizados, mas a implementação
não deve fazer I/O externo durante `evaluate`.

Erros de shape/tipo na construção do DTO são erros de programação sanitizados.
Falhas inesperadas de infraestrutura não são convertidas em `passed`; propagam
para a orquestração, que aborta a operação.

## 5. DTO comum de resultado

Contrato conceitual imutável:

```text
GuardEvaluationResult
  decision: passed | blocked | indeterminate
  phase: preparation | send
  reason_codes: tuple[str, ...]
  evaluated_at: UTC datetime
  evidence_versions: mapping[str, str]
  evidence_evaluated_at: mapping[str, UTC datetime]
  evidence_valid_until: mapping[str, UTC datetime]
  retryable: bool
```

Regras:

- `reason_codes` é ordenado, deduplicado e usa catálogo fechado;
- `retryable` nunca transforma decisão em autorização;
- resultados não contêm destination, telefone, template content, component
  values, account reference, route key, provider template identity, tokens,
  credentials ou payload;
- `evaluated_at` é fornecido pelo chamador, aware e UTC;
- o guard não consulta relógio local e não inventa versões ou timestamps;
- não existe resultado parcial com `decision=passed`.

## 6. Política comum de freshness

Nenhuma evidência operacional é válida indefinidamente. Freshness é avaliada
por `evaluated_at - evidence.evaluated_at`, nunca pelo horário local do guard.
Timestamp futuro além da tolerância de clock, timestamp sem timezone, versão
ausente, idade negativa inválida ou cache expirado resulta em `indeterminate`.

Política v1:

| Evidência | Preparation-time | Send-time | Expirada/ausente |
| --- | ---: | ---: | --- |
| catálogo estrutural versionado | validar em toda chamada | validar em toda chamada | `indeterminate` |
| destination/environment/test-number policy | até 5 minutos | até 30 segundos | `indeterminate` |
| provider capability/account/route/template readiness | até 5 minutos | até 30 segundos | `indeterminate` |
| kill switch e feature flags operacionais | pode bloquear se conhecida; até 30 segundos | até 5 segundos | `indeterminate` |
| rate/readiness state | informativo/bloqueador se conhecido; até 30 segundos | até 10 segundos | `indeterminate` |

Os limites são constantes de policy versionadas, não defaults silenciosos. Uma
implementação pode usar limites mais curtos. Ampliá-los exige nova versão de
policy e revisão de risco. Cache é permitido somente se carregar `version`,
`evaluated_at`, `valid_until` e fonte; cache stale não recebe grace period.

## 7. DestinationGuard — responsabilidade

O `DestinationGuard` prova que o destino exato, para o channel, workspace e
environment informados, possui formato/versionamento suportado e continua
permitido na fase avaliada. Ele não escolhe recipient, não normaliza dados, não
faz fallback para Contact, não corrige destination e não redireciona uma outbox.

API conceitual:

```text
DestinationGuard.evaluate(context, evaluated_at) -> GuardEvaluationResult
```

## 8. DestinationGuardContext

DTO conceitual frozen:

```text
DestinationGuardContext
  phase: preparation | send
  workspace_id: int
  job_id: int
  notification_recipient_id: int
  outbound_message_id: int | None
  channel: str
  environment: development | staging | production
  recipient_destination: SensitiveString
  recipient_normalization_version: str
  snapshot_destination: SensitiveString | None
  snapshot_normalization_version: str | None
  outbox_destination: SensitiveString | None
  outbox_normalization_version: str | None
  recipient_updated_at: UTC datetime
  policy_evidence: DestinationPolicyEvidence
```

`SensitiveString` significa exclusão de `repr`, errors, logs, metrics,
completion reports e checkpoints. O DTO pode transportar a destination em
memória porque ela é necessária para comparação e envio futuro, mas não pode
serializá-la por conveniência.

`DestinationPolicyEvidence` contém somente dados necessários para decisão:
workspace, environment, channel, policy version, normalization versions
suportadas, region/country restrictions, classificação de test number,
decision state, `evaluated_at` e `valid_until`. Não contém lista de números em
logs ou resultado.

## 9. Fonte autoritativa da destination

Preparation-time:

- `NotificationRecipient.destination` é a fonte autoritativa do destino;
- `NotificationRecipient.destination_normalization_version` identifica a
  normalização aplicada;
- Contact é apenas cross-check quando houver atributo comparável, nunca
  fallback;
- job/context/snapshot devem referir o mesmo workspace, event e recipient.

Send-time:

- `OutboundMessage.destination` é a intenção imutável preparada;
- o recipient atual é relido tenant-scoped para provar que o destino ainda é o
  mesmo e continua permitido;
- outbox, snapshot e recipient atual devem coincidir byte a byte após a
  normalização já declarada, sem renormalização silenciosa;
- se o recipient mudou, a outbox antiga é bloqueada. Um novo destino exige nova
  intenção/job/outbox, nunca patch ou redirecionamento automático.

Não há fallback entre as fontes. Ausência ou mismatch falha fechado.

## 10. Regras por channel e normalização

Catálogo v1:

| Channel | Versão aceita | Regra estrutural |
| --- | --- | --- |
| `whatsapp` | `whatsapp-e164-v1` | `+`, primeiro dígito 1-9 e total de 8 a 15 dígitos |

Para WhatsApp, a forma canônica corresponde a `^\+[1-9][0-9]{7,14}$`.
Espaços, pontuação, prefixo `00`, letras, extensão e código de país inferido são
inválidos. O guard valida; não transforma.

SMS, e-mail, voice e in-app permanecem `unsupported` nesta versão do guard até
terem contrato e normalization version próprios. Adicionar channel ou mudar
regra exige nova versão explícita; nunca reinterpretar registros antigos.

## 11. Environment e test numbers

- policy e destination devem pertencer ao mesmo workspace/environment;
- não existe fallback entre development, staging e production;
- development e staging usam allowlist versionada de test numbers por padrão;
- destino real nesses ambientes exige policy explícita e produção continua não
  autorizada por esta sprint;
- production rejeita números classificados apenas como teste e exige policy
  própria, além dos demais gates operacionais;
- flag genérica ou string de environment nunca substitui policy tenant-scoped;
- ausência, stale ou indisponibilidade da classificação é `indeterminate`.

## 12. Preparation-time do DestinationGuard

Validações obrigatórias:

1. IDs positivos e mesmo workspace;
2. channel/environment pertencem ao catálogo fechado;
3. destination presente, não vazia e já canônica;
4. normalization version presente e suportada para o channel;
5. formato do channel, incluindo E.164 v1;
6. recipient, context e snapshot, quando presente, coincidem;
7. policy de environment/region/test number está fresca e permite o destino;
8. nenhuma entidade ou evidência cruza workspace.

`passed` autoriza apenas continuar até rendering/snapshot/outbox.

## 13. Send-time do DestinationGuard

Revalida imediatamente antes do ProviderCapabilityGuard:

1. todos os bindings imutáveis da preparação;
2. outbox, snapshot e recipient atual coincidem;
3. recipient continua ativo e pertence ao mesmo workspace;
4. destination e normalization version continuam suportadas;
5. policy atual de environment, region e test number continua permitindo;
6. evidências operacionais estão dentro da freshness de send-time.

Ele não reavalia consentimento ou opt-out; isso ocorre na etapa anterior de
compliance. Entretanto, ausência de confirmação de que essa etapa ocorreu deve
impedir a orquestração de chegar ao guard.

## 14. DestinationGuard reason codes

Catálogo v1:

| Decision | Reason code |
| --- | --- |
| passed | `destination_allowed` |
| blocked | `destination_missing` |
| blocked | `destination_channel_unsupported` |
| blocked | `destination_format_invalid` |
| blocked | `destination_normalization_version_unsupported` |
| blocked | `destination_environment_not_allowed` |
| blocked | `destination_region_not_allowed` |
| blocked | `destination_test_number_required` |
| blocked | `destination_test_number_not_allowed` |
| blocked | `destination_cross_workspace` |
| blocked | `destination_recipient_snapshot_mismatch` |
| blocked | `destination_snapshot_outbox_mismatch` |
| blocked | `destination_changed_since_preparation` |
| blocked | `destination_recipient_inactive` |
| blocked | `destination_policy_blocked` |
| indeterminate | `destination_context_incomplete` |
| indeterminate | `destination_policy_evidence_missing` |
| indeterminate | `destination_policy_evidence_stale` |
| indeterminate | `destination_policy_evidence_invalid` |
| indeterminate | `destination_policy_unavailable` |

Reason code nunca incorpora destination, país deduzido, últimos dígitos ou
qualquer fragmento de PII.

## 15. PII, masking e observabilidade da destination

- destination completa é proibida em repr, logs, exceptions, metrics, traces,
  reason codes, report e checkpoint;
- masking não é autorização para registrar PII: a telemetria padrão usa apenas
  workspace/job/recipient/outbox IDs, channel, environment, decision, reason,
  policy version, evidence age e duração;
- nem últimos quatro dígitos são emitidos pela camada de guard;
- acesso operacional excepcional à destination ocorre somente no componente de
  envio, com controle e retenção próprios;
- hashes não salteados de telefone são PII correlacionável e são proibidos em
  telemetria;
- erros sanitizados não diferenciam “existe em outro workspace” de “não pode ser
  provado no workspace atual”.

## 16. ProviderCapabilityGuard — responsabilidade

O `ProviderCapabilityGuard` prova que o binding exato de provider, account,
route, template e components é estruturalmente compatível na preparação e que
o mesmo binding continua operacional no envio. Ele não seleciona rota, troca
account/template, re-renderiza, resolve credentials ou chama rede.

API conceitual:

```text
ProviderCapabilityGuard.evaluate(context, evaluated_at) -> GuardEvaluationResult
```

## 17. ProviderCapabilityGuardContext

DTO conceitual frozen:

```text
ProviderCapabilityGuardContext
  phase: preparation | send
  workspace_id: int
  job_id: int
  outbound_message_id: int | None
  environment: development | staging | production
  channel: str
  message_type: str
  provider: str
  provider_account_reference: SensitiveReference
  provider_route_key: SensitiveReference
  provider_template_id: SensitiveReference | None
  provider_template_name: SensitiveReference | None
  template_language: str
  rendering_version: str
  component_types: tuple[str, ...]
  snapshot_identity: ProviderSnapshotIdentity | None
  outbox_identity: ProviderSnapshotIdentity | None
  capability_evidence: ProviderCapabilityEvidence
```

`ProviderCapabilityEvidence` é tenant/environment-scoped e contém:

- `capability_version`;
- provider/account/route/template identity references para comparação em
  memória;
- account state;
- route state;
- template state;
- component types e message types suportados;
- language/rendering versions suportadas;
- kill-switch state e version;
- feature-flag state e version;
- rate/readiness state;
- `evaluated_at`, `valid_until` e source version de cada evidência.

Credentials, tokens, endpoints autenticados, headers e payloads não pertencem
ao contexto.

## 18. Identidade e readiness do provider

Identidade completa para template message:

```text
workspace
+ environment
+ channel
+ provider
+ provider_account_reference
+ provider_route_key
+ provider_template_id
+ provider_template_name
+ language
+ rendering_version
+ component_types ordenados
```

Para qualquer provider que não exija simultaneamente ID e name, a capability
version deve declarar explicitamente qual campo é obrigatório. No contrato
WhatsApp/Meta v1, ambos são tratados como obrigatórios e não vazios.

Readiness é um conjunto, não um booleano global:

- account readiness;
- route readiness;
- template readiness;
- capability compatibility;
- kill switch;
- feature flags;
- rate/readiness state.

`passed` exige todas as evidências obrigatórias frescas e compatíveis. Estado
`unknown`, fonte indisponível ou evidência stale é `indeterminate`.

## 19. Kill switch e feature flags

- kill switch ativo é `blocked` mesmo que todos os outros checks passem;
- kill switch desconhecido, stale ou ilegível é `indeterminate`;
- estado deve ser tenant/environment/provider/account/route-scoped quando a
  policy assim definir;
- kill switch global prevalece sobre switches mais específicos;
- feature flag desabilitada explicitamente é `blocked`;
- ausência de flag obrigatória é `indeterminate`;
- production requer todos os níveis aplicáveis conhecidos e habilitados, mas
  esta sprint não autoriza production;
- nenhum snapshot de preparação desativa reavaliação do switch no envio.

## 20. Preparation-time do ProviderCapabilityGuard

Validações obrigatórias:

1. provider, account e route presentes e exatamente vinculados;
2. channel/environment/template pertencem ao mesmo workspace e binding;
3. provider template ID/name completos conforme capability version;
4. language e rendering version suportadas;
5. component types permitidos estruturalmente e em ordem válida;
6. message type compatível com route/template;
7. environment permitido e route estruturalmente válida;
8. capability evidence fresca para preparation-time;
9. estado conhecido como bloqueado, incluindo kill switch, não é ignorado.

Não faz health check de rede. `passed` significa apenas que o binding é
preparável naquele instante.

## 21. Send-time do ProviderCapabilityGuard

Valida novamente:

1. identidade imutável de snapshot/outbox sem substituição;
2. kill switch e feature flags atuais;
3. provider account ativo;
4. route atualmente disponível;
5. provider capability atual;
6. template ainda disponível/aprovada para account/language;
7. rendering version e component types ainda suportados;
8. environment continua permitido;
9. rate/readiness permite tentativa agora;
10. todas as evidências atendem freshness de send-time.

Rate limit explícito é `blocked` para a tentativa atual com `retryable=true` e
agendamento posterior fora do guard. Estado de rate desconhecido é
`indeterminate`. O guard não incrementa attempts e não escolhe delay.

## 22. ProviderCapabilityGuard reason codes

Catálogo v1:

| Decision | Reason code |
| --- | --- |
| passed | `provider_capability_allowed` |
| blocked | `provider_unsupported` |
| blocked | `provider_account_reference_missing` |
| blocked | `provider_route_missing` |
| blocked | `provider_template_identity_incomplete` |
| blocked | `provider_language_unsupported` |
| blocked | `provider_rendering_version_unsupported` |
| blocked | `provider_component_type_unsupported` |
| blocked | `provider_message_type_unsupported` |
| blocked | `provider_environment_not_allowed` |
| blocked | `provider_cross_workspace` |
| blocked | `provider_snapshot_outbox_mismatch` |
| blocked | `provider_kill_switch_active` |
| blocked | `provider_feature_disabled` |
| blocked | `provider_account_inactive` |
| blocked | `provider_route_unavailable` |
| blocked | `provider_template_unavailable` |
| blocked | `provider_capability_not_supported` |
| blocked | `provider_rate_limited` |
| indeterminate | `provider_context_incomplete` |
| indeterminate | `provider_capability_evidence_missing` |
| indeterminate | `provider_capability_evidence_stale` |
| indeterminate | `provider_capability_evidence_invalid` |
| indeterminate | `provider_account_state_unknown` |
| indeterminate | `provider_route_state_unknown` |
| indeterminate | `provider_template_state_unknown` |
| indeterminate | `provider_kill_switch_state_unknown` |
| indeterminate | `provider_feature_state_unknown` |
| indeterminate | `provider_rate_state_unknown` |
| indeterminate | `provider_readiness_unavailable` |

## 23. Segurança da identidade do provider

Provider pode aparecer em telemetria como valor de catálogo. Account reference,
route key, provider template ID/name e fingerprints ficam fora de repr, logs,
exceptions, metrics, reason codes, report e checkpoint. Telemetria usa IDs
internos, provider, channel, environment, decision, reason, capability version,
evidence age e duração.

O guard nunca recebe secret store key com material secreto, token, URL
autenticada ou credential. A referência opaca usada posteriormente pelo adapter
não pode ser convertida em credential dentro do guard.

## 24. Mismatch, cross-workspace e imutabilidade

- qualquer entidade/evidência de outro workspace é bloqueada sem revelar sua
  existência;
- destination, normalization version, provider/account/route, template
  identity, language, rendering version e components da outbox são imutáveis;
- mismatch entre recipient, snapshot e outbox não é reparado;
- mismatch entre template/capability e outbox não troca template, route ou
  account;
- um novo binding exige nova intenção/job/outbox com idempotência própria;
- `AlreadyPrepared` não substitui nenhum send-time check.

## 25. Aggregation e fail-closed

Algoritmo conceitual comum:

```text
validate context shape and evaluated_at
collect deterministic structural checks
collect phase-required evidence checks
sort and deduplicate reason codes
if any blocked reason: blocked
else if any indeterminate reason: indeterminate
else: passed
```

O conjunto de checks é fechado por versão. Check desconhecido, policy version
desconhecida ou capability version desconhecida produz `indeterminate`; nunca é
ignorado para preservar compatibilidade.

## 26. Schema gap assessment

| Item avaliado | Estado em 0017 | Bloqueador? | Decisão |
| --- | --- | ---: | --- |
| capability snapshot/version | não há coluna dedicada | não | versão acompanha evidence/result; snapshot operacional não autoriza envio eterno |
| readiness `evaluated_at` | não há coluna dedicada | não | timestamp pertence à evidência transitória e deve ser novo no send-time |
| route capability reference | `provider`, `provider_account_reference` e `provider_route_key` existem em job/outbox | não | chave opaca é suficiente para resolver evidence tenant-scoped; sem fallback |
| kill-switch state | não persistido na outbox | não | correto: estado operacional deve ser lido/revalidado, não congelado |
| provider account state | não persistido na outbox | não | correto: readiness atual vem de evidence versionada |
| destination validation version | `destination_normalization_version` existe em recipient/outbox | não | versão de policy acompanha evidence/result; formato registrado já é versionado |
| audit histórico de decisões dos guards | não existe | não para foundation | futuro decision/attempt log pode registrar IDs, codes, versions e timestamps sanitizados |

Conclusão: não há schema gap bloqueador para implementar foundations puras,
read-only e sem integração. A futura integração deve resolver evidências
tenant-scoped e frescas. Antes de produção, pode ser necessário persistir um log
sanitizado de decisões/tentativas para auditoria, mas isso não deve virar fonte
de autorização no send-time.

## 27. Limites das próximas sprints

### Domain 13X — DestinationGuard foundation

Componente puro/read-only, DTOs frozen, catálogo v1, formato E.164,
environment/test-number policy injetada, freshness, PII e testes. Sem integração,
provider, HTTP ou migration.

### Domain 13Y — ProviderCapabilityGuard foundation

Componente puro/read-only, DTOs frozen, capability/readiness evidence injetada,
kill switch, feature flags, freshness, catálogo v1 e testes. Sem integração,
provider, HTTP ou migration.

### Domain 13Z — Guard integration safety

Integra os guards em preparation depois de DeliveryGuard e antes do rendering,
com rollback e `evaluated_at` único. Send-time continua sem implementação até
existirem dispatcher e contrato próprio de compliance/revalidation.

## 28. Produção

Produção permanece não autorizada. Este design não cria tráfego, adapter,
dispatcher, worker, rede, credential lookup ou chamada HTTP.
