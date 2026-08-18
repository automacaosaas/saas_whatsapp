# Delivery Eligibility design

## 1. Objetivo

Definir a arquitetura de `DeliveryEligibilityService`, componente read-only que combina `OptOutGuard`, `ConsentGuard`, `ChannelPolicyGuard` e `TemplateGuard` para responder se todos os guardrails obrigatorios foram satisfeitos para um contexto concreto.

`eligible` significara somente elegibilidade de politica e conformidade. Nao significara outbox criada, job reservado, destination tecnicamente valida, provider disponivel ou mensagem enviada.

## 2. Problema

Os quatro guards existem e sao seguros isoladamente, mas ainda nao ha uma camada que garanta:

- o mesmo workspace, channel, purpose, environment e instante;
- a mesma destination para consentimento e opt-out;
- mapeamento explicito de purpose para consent type e opt-out scope;
- composicao fail-closed;
- diagnostico deterministico com multiplas razoes;
- ausencia de bypass por contexto divergente ou guard ausente.

## 3. Escopo

A primeira versao futura devera construir internamente os quatro subcontextos, avaliar os quatro guards read-only, validar os resultados e produzir uma decisao agregada imutavel e minimizada.

## 4. Nao objetivos

Delivery Eligibility nao criara ou alterara model, job, rule, outbox, consentimento, opt-out, template ou politica. Nao validara locks, retry, idempotencia, rate limit, quiet hours, frequencia, destination tecnica, credenciais ou capacidade do provider. Nao chamara provider.

O fluxo legado de webhook, parser, `PendingReminder`, `Reminder` e scheduler permanece independente ate sprint explicita de integracao.

## 5. Componentes existentes

| Guard | Estado positivo | Estado negativo | Estado incerto | Campos do resultado atual |
| --- | --- | --- | --- | --- |
| `TemplateGuard` | `eligible` | `ineligible` | `indeterminate` | decision, reason, evaluated_at, template_id, template_version, details |
| `ConsentGuard` | `satisfied` | `not_satisfied` | `indeterminate` | decision, reason, evaluated_at, consent_type, state |
| `OptOutGuard` | `not_blocked` | `blocked` | `indeterminate` | decision, reason, evaluated_at, exact_scope e states |
| `ChannelPolicyGuard` | `allowed` | `not_allowed` | `indeterminate` | decision, reason, evaluated_at, dimensoes e matched_rule_id |

Reason codes nativos permanecem nos resumos de cada guard. A camada agregada usara reason codes proprios e estaveis.

Dominios reais auditados:

- channels: `whatsapp`, `sms`, `email`, `voice`, `in_app`;
- purposes: `appointment_reminder`, `appointment_confirmation`, `reschedule`, `follow_up`, `marketing_campaign`, `authentication`;
- consent types: `transactional`, `marketing`, `reminder`, `confirmation`, `caregiver`, `support`;
- opt-out scopes: `transactional`, `reminder`, `marketing`; `all` e bloqueio global adicional;
- recipient roles: `primary`, `self`, `patient`, `client`, `reception`, `caregiver`, `family`, `responsible`, `staff`, `admin`, `observer`;
- environments: `development`, `staging`, `production`.

## 6. Fronteira com Delivery Guard

`DeliveryEligibilityService` combinara politica e conformidade. O futuro `DeliveryGuard` decidira se uma operacao concreta pode avancar, considerando job, lock, tentativas, idempotencia, outbox existente, destination, provider capability, credenciais, ambiente, delivery window, frequencia e rate limit.

```text
ReminderJob
-> DeliveryEligibilityService
-> DeliveryGuard
-> Outbox creation service
-> Provider dispatcher
```

Mesmo `eligible` nao produz efeito operacional.

## 7. Contexto canonico

Nome conceitual: `DeliveryEligibilityContext`, dataclass imutavel.

Campos fornecidos pelo chamador:

```text
workspace_id
contact_id
channel
destination
purpose
recipient_role
environment
evaluated_at opcional
template_provider
template_key
template_language
template_version
template_category
provider_account_reference
template_variables
```

Campos derivados internamente da matriz aprovada:

```text
consent_type
opt_out_scope
```

O chamador nao podera sobrescrever os campos derivados. A destination sera obrigatoria no contexto interno, normalizada uma vez e usada igualmente por Consent e Opt-out. Ela nao aparecera no resultado publico.

## 8. Construcao dos subcontextos

O service construira:

- `OptOutGuardContext` com workspace, contact, channel, destination, scope e evaluated_at;
- `ConsentGuardContext` com workspace, contact, channel, destination, consent_type e evaluated_at;
- `ChannelPolicyContext` com workspace, channel, purpose, recipient role, environment e evaluated_at;
- `TemplateGuardContext` com identidade completa, purpose, environment, variables e evaluated_at.

Nao sera aceita API publica com quatro contextos independentes.

## 9. Decisions

```text
eligible
not_eligible
indeterminate
```

- `eligible`: todos os quatro guards retornaram exatamente seus estados positivos.
- `not_eligible`: pelo menos um guard retornou bloqueio negativo explicito.
- `indeterminate`: nao ha bloqueio explicito, mas existe estado incerto, resultado invalido ou divergencia.

Ausencia de guard, resultado desconhecido ou excecao nunca produz `eligible`.

## 10. Reason codes

Reason codes previstos para a foundation:

```text
all_required_guardrails_satisfied
opt_out_blocked
consent_not_satisfied
channel_policy_not_allowed
template_ineligible
opt_out_indeterminate
consent_indeterminate
channel_policy_indeterminate
template_indeterminate
context_mismatch
guard_result_invalid
```

`guard_evaluation_failed` fica reservado para depois de existir taxonomia tipada de falhas conhecidas.

Ordem canonica:

1. `opt_out_blocked`
2. `consent_not_satisfied`
3. `channel_policy_not_allowed`
4. `template_ineligible`
5. `opt_out_indeterminate`
6. `consent_indeterminate`
7. `channel_policy_indeterminate`
8. `template_indeterminate`
9. `context_mismatch`
10. `guard_result_invalid`

`primary_reason` sera o primeiro item e `reason_codes` sera uma tupla imutavel, ordenada e sem duplicatas. Se todos forem positivos, ambos usarao somente `all_required_guardrails_satisfied`.

## 11. Matriz de composicao

| Template | Consent | Opt-out | Channel Policy | Resultado |
| --- | --- | --- | --- | --- |
| eligible | satisfied | not_blocked | allowed | eligible |
| ineligible | qualquer | qualquer | qualquer | not_eligible |
| qualquer | not_satisfied | qualquer | qualquer | not_eligible |
| qualquer | qualquer | blocked | qualquer | not_eligible |
| qualquer | qualquer | qualquer | not_allowed | not_eligible |
| indeterminate | positivo | positivo | positivo | indeterminate |
| positivo | indeterminate | positivo | positivo | indeterminate |
| positivo | positivo | indeterminate | positivo | indeterminate |
| positivo | positivo | positivo | indeterminate | indeterminate |

Um bloqueio explicito prevalece sobre indeterminate na decisao, mas todos os motivos conhecidos permanecem em `reason_codes`.

## 12. Bloqueios e indeterminate

```text
bloqueio negativo explicito
> indeterminate
> todos positivos
```

`ineligible + indeterminate` retorna `not_eligible` com ambos os motivos. Um conjunto apenas positivo mais indeterminate retorna `indeterminate`. Nenhum estado incerto sera convertido em positivo.

## 13. Ordem de avaliacao

1. `OptOutGuard`
2. `ConsentGuard`
3. `ChannelPolicyGuard`
4. `TemplateGuard`

Nao havera short-circuit quando os guards retornarem normalmente. Os quatro serao avaliados para diagnostico completo. A ordem nao altera a decisao nem representa hierarquia juridica.

## 14. Consistencia temporal

Se `evaluated_at` for omitido, o service resolvera UTC atual uma unica vez. Se informado, devera ser timezone-aware; datetime ingenuo sera rejeitado pelo contexto canonico, pois tres guards atuais exigem timezone e apenas Channel Policy normaliza ingenuos.

O mesmo instante normalizado sera enviado aos quatro guards e devolvido no resultado. A implementacao nao chamara o relogio por guard.

O instante comum nao garante snapshot transacional. A 12B devera usar a mesma sessao e transacao read-only para os quatro services, sem commit ou flush. O isolamento real em PostgreSQL devera ser validado antes da producao.

## 15. Consistencia multi-tenant

Workspace e contact serao positivos e explicitos. Todos os subcontextos usarao o mesmo workspace. Contact, template, provider account e Channel Policy nao poderao vir de outro tenant.

Divergencia detectada antes das chamadas gera erro de validacao. Divergencia em resultado retornado gera `indeterminate/context_mismatch`. Nunca havera fallback para outro workspace.

## 16. Consistencia de dimensoes

- o mesmo channel alimenta os quatro guards;
- o mesmo purpose alimenta Template, Channel Policy e os dois mapeamentos;
- Template e Channel Policy usam o mesmo environment;
- Consent e Opt-out usam a mesma destination normalizada;
- recipient role alimenta Channel Policy e permanece no resultado agregado.

Wildcards `all` nao sao permitidos no contexto concreto. Os resultados atuais nao repetem todas as dimensoes; a consistencia sera garantida pela construcao interna e validada nos campos realmente expostos.

## 17. Mapeamentos de purpose

A matriz foi aprovada na Domain 12A.1. A fonte canonica e `docs/DELIVERY_ELIGIBILITY_PURPOSE_MAPPING_DECISION.md`.

| Purpose | Consent type | Opt-out scope | Estado |
| --- | --- | --- | --- |
| appointment_reminder | reminder | reminder | aprovado; somente eventos ou compromissos |
| appointment_confirmation | confirmation | transactional | aprovado; somente confirmacao de compromisso existente |
| reschedule | transactional | transactional | aprovado; somente remarcacao operacional |
| follow_up | support | transactional | aprovado com restricao operacional ou assistencial |
| marketing_campaign | marketing | marketing | aprovado; finalidade comercial ou promocional |
| authentication | nenhum | nenhum | bloqueado; sem mapeamento aprovado nesta fase |

`all` nunca sera scope solicitado normal; `OptOutGuard` continuara consultando-o como bloqueio global adicional.

`follow_up` exige relacao clara com evento, atendimento, solicitacao ou continuidade existente. Caso comercial, promocional, de prospeccao ou reativacao deve usar `marketing_campaign`. Caso ambiguo e erro de validacao fail-closed, sem fallback para `transactional` ou autorizacao generica de `support`.

`authentication` e purpose conhecido, mas sem mapeamento aprovado: gera erro de validacao fail-closed. Nao existe fallback `authentication -> transactional/transactional`. Purpose desconhecido, nao aprovado, ambiguo ou com mapeamento incompleto tambem gera erro de validacao; isso nao e convertido silenciosamente em `indeterminate`.

## 18. Resultado minimizado

```text
DeliveryEligibilityResult
- decision
- primary_reason
- reason_codes
- evaluated_at
- workspace_id
- channel
- purpose
- recipient_role
- environment
- template_summary
- consent_summary
- opt_out_summary
- channel_policy_summary

GuardDecisionSummary
- decision
- reason
- reference_id opcional
- reference_version opcional
```

Referencias permitidas: template ID/versao e matched ChannelPolicyRule ID. Consent e Opt-out nao expoem IDs de historico.

Nao incluir destination, telefone, e-mail, variables, metadata, source, reason administrativo, conteudo, payload, credenciais, historico completo ou dados clinicos.

## 19. Read-only

Delivery Eligibility nao executara `add`, `delete`, `flush` ou `commit`. Nao criara audit log, regra default, job, outbox ou mensagem. Nao alterara status, lock, tentativa, vigencia, metadata ou timestamps.

Reason codes sao diagnosticos, nao comandos. `not_eligible` nao cancela job e `eligible` nao cria outbox.

## 20. Erros e resultados invalidos

Entrada invalida sera rejeitada antes de qualquer guard e nao produzira resultado agregado.

Resultados `indeterminate` retornados normalmente serao agregados. Decision desconhecida, reason incompativel, evaluated_at divergente, campo obrigatorio ausente ou dimensao incompativel gerara `indeterminate` com `context_mismatch` ou `guard_result_invalid`.

Os guards atuais nao compartilham excecao tipada de avaliacao. A foundation nao usara `except Exception` nem convertera falhas inesperadas silenciosamente. Falhas inesperadas serao propagadas e o caller tratara ausencia de resultado como nao autorizada. A garantia de avaliar os quatro guards aplica-se aos retornos normais. Uma taxonomia tipada e pre-requisito para `guard_evaluation_failed`.

## 21. Cenarios

1. Todos positivos: `eligible/all_required_guardrails_satisfied`.
2. Opt-out bloqueado: `not_eligible/opt_out_blocked`.
3. Consentimento ausente: `not_eligible/consent_not_satisfied`.
4. Template ineligible: `not_eligible/template_ineligible`.
5. Channel Policy negada: `not_eligible/channel_policy_not_allowed`.
6. Um indeterminate sem bloqueio: `indeterminate`.
7. Bloqueio mais indeterminate: `not_eligible`, preservando ambos os reasons.
8. Quatro bloqueios: `not_eligible` com quatro reasons na ordem canonica.
9. Contexto divergente: erro antes das chamadas ou `indeterminate/context_mismatch` no resultado.
10. Eligibility positiva e provider indisponivel: nenhuma entrega; o futuro Delivery Guard bloqueia.

## 22. Riscos

- matriz purpose/consent/scope aprovada, ainda sujeita a revisao juridica antes de producao, especialmente para marketing, autenticacao e dados clinicos;
- guards nao possuem excecao tipada comum;
- um unico evaluated_at nao garante snapshot consistente entre queries;
- reavaliacao sera necessaria perto da criacao da outbox;
- novos guardrails nao podem ser omitidos silenciosamente;
- IDs tecnicos e retencao de auditoria exigem revisao LGPD;
- jobs e outbox ainda nao usam elegibilidade.

## 23. Seguranca e LGPD

Todos os quatro guards sao obrigatorios. Ausencia de guard, contexto divergente, resultado invalido ou incerteza nunca e positiva. A destination permanece somente no contexto interno. Resultado, logs e metricas futuras nao devem conter destination, telefone, e-mail, conteudo, variables, metadata sensivel, credenciais ou dados clinicos.

## 24. Observabilidade futura

Eventos conceituais: `delivery_eligibility_evaluated`, `delivery_eligibility_eligible`, `delivery_eligibility_not_eligible`, `delivery_eligibility_indeterminate` e `delivery_eligibility_guard_failure`.

Metricas poderao contar decisoes, reason codes, guard indeterminate, falhas e duracao. Auditoria persistente sera sprint separada, com revisao de minimizacao, retencao, exclusao e LGPD.

## 25. Extensao futura

A primeira versao usara lista fechada e injecao explicita dos quatro guards. Nao havera registry dinamico, reflection, plugins ou guard opcional. Destination, provider capability, recipient state, delivery window, frequency, rate limit e data minimization entrarao somente por sprints documentadas.

## 26. Plano de implementacao

1. Domain 12A - Delivery Eligibility design, concluida.
2. Domain 12A.1 - purpose mapping decision, concluida.
3. Domain 12B - `DeliveryEligibilityService` foundation, concluida.
4. Domain 12C - compatibility and safety tests, proxima.
5. Domain 13A - Delivery Guard design, futura.

## 27. Criterios de aceite futuros

- quatro guards obrigatorios e derivados de uma unica fonte;
- evaluated_at resolvido uma vez e compartilhado;
- somente quatro estados positivos produzem eligible;
- bloqueio explicito vence indeterminate na decisao;
- retornos normais avaliados sem short-circuit;
- reasons completas, ordenadas e imutaveis;
- contexto ou resultado divergente nunca produz eligible;
- nenhuma persistencia, job, outbox ou provider;
- resultado minimizado e sem dados pessoais;
- testes cobrindo matriz, falhas, multi-tenancy, determinismo e read-only.

## 28. Implementacao Domain 12B

A foundation foi implementada em `app/services/delivery_eligibility_service.py`, com API publica `DeliveryEligibilityService.evaluate(context)`. O modulo define `DeliveryEligibilityContext`, `DeliveryEligibilityDecision`, `DeliveryEligibilityReason`, `GuardDecisionSummary` e `DeliveryEligibilityResult` como tipos fechados ou dataclasses imutaveis.

O contexto canonico real contem workspace, contact, channel, destination, purpose, recipient role, environment, identidade completa do template, variables e `evaluated_at` opcional. O service valida os campos antes dos guards, rejeita wildcards, datetime naive, purpose sem mapeamento e `authentication`, normaliza somente destination e instante UTC e deriva internamente consent type e opt-out scope.

A ordem real e fixa: OptOut, Consent, Channel Policy e Template. Os quatro sao chamados uma vez nos retornos normais, sem short-circuit. Somente `not_blocked + satisfied + allowed + eligible` produz `eligible`; qualquer negativo explicito produz `not_eligible`, inclusive junto de `indeterminate`; sem negativo, qualquer incerteza ou contrato invalido produz `indeterminate`.

Reason codes e ordem canonica seguem a secao 10. Os summaries guardam somente decision, reason e referencias tecnicas opcionais; destination, variables, detalhes completos dos guards e dados pessoais nao aparecem no resultado. Resultados com tipo, enum, reason, estado, referencia, instante ou dimensao incompatíveis nunca produzem elegibilidade.

Excecoes inesperadas dos guards sao propagadas sem `except Exception`. O chamador deve construir os quatro guards sobre a mesma sessao e transacao read-only; o service nao cria sessao e nao executa add, flush, commit ou rollback. O instante unico fornece consistencia logica, nao snapshot transacional forte. Nao existe integracao com ReminderJob, scheduler, outbox, provider ou WhatsApp real.

Os testes centrais estao em `app/tests/test_delivery_eligibility_service.py` e os safety tests integrados estao em `app/tests/test_delivery_eligibility_safety.py`. A proxima etapa e `Domain 13A - Delivery Guard design`.

## 29. Compatibility and safety tests Domain 12C

A Domain 12C exercita os quatro guards reais sobre a mesma sessao SQLite, com dados tenant-scoped reais de consentimento, opt-out, Channel Policy e templates. Ela prova o caminho completo elegivel, bloqueios por opt-out especifico e `all`, consentimento ausente/revogado/expirado, default deny e deny explicito de policy, e template ausente ou desabilitado.

Os testes tambem verificam o mapeamento aprovado de purpose, isolamento por workspace e destination, `authentication` bloqueado antes de qualquer guard, precedencia de bloqueio sobre `indeterminate`, ausencia de short-circuit normal, resultado imutavel e minimizado, e propagacao de falhas inesperadas.

Durante `evaluate()`, snapshots de tabelas e eventos da sessao confirmam ausencia de inserts, updates, deletes, flush, commit e rollback. ReminderJob, OutboundMessage, scheduler, webhook, rotas FastAPI, WhatsAppService e qualquer envio externo permanecem desconectados. O mesmo `evaluated_at` e compartilhado pelos quatro guards, mas continua sem garantir snapshot transacional forte; PostgreSQL ainda exige validacao antes de producao.

## 30. Atualizacao Domain 13G - Reavaliacao na preparacao

A futura Transacao B executara `DeliveryEligibilityService.evaluate()` sob o
mesmo contexto tenant/environment-scoped usado para preparar a outbox. Um unico
`evaluated_at` obtido do banco sera propagado aos quatro guards, ao
`DeliveryGuard` e ao snapshot operacional.

Resultado `eligible` apenas permite continuar para o `DeliveryGuard`; nao
autoriza envio. Resultado `not_eligible` impede outbox e pode finalizar o job
como `skipped` sob ownership valido. Resultado `indeterminate` impede outbox,
nao sera convertido em bloqueio permanente e exige rollback da Transacao B.
Excecoes inesperadas continuam sendo falhas transacionais, nao decisoes de
compliance.

`eligibility_evaluated_at` registra freshness para auditoria da preparacao, mas
nao elimina TOCTOU. O dispatcher futuro devera revalidar condicoes dinamicas
antes do provider.

## 31. Atualizacao Domain 13H - Consumo pelo DeliveryGuard

`DeliveryGuard` agora consome `DeliveryEligibilityResult` dentro de
`DeliveryEligibilityEvidence`, sem chamar novamente os quatro guards.

Bindings validados:

- tipo e coerencia de decision/reasons;
- workspace;
- channel;
- purpose;
- environment;
- destination da evidence;
- `produced_at`;
- mesmo `evaluated_at`;
- freshness maxima positiva injetada.

`eligible` permite continuar nos checks operacionais. `not_eligible` produz
`blocked/eligibility_not_eligible`. `indeterminate`, resultado malformed,
binding divergente, instante divergente ou stale permanecem indeterminate.

O guard e a eligibility usam a mesma `Session` fornecida pelo chamador, sem
commit ou flush. A foundation nao altera `DeliveryEligibilityService` nem
duplica queries de OptOut, Consent, Channel Policy ou Template.

## 45. Atualizacao Domain 13I - Evidence sob safety adversarial

O consumidor `DeliveryGuard` foi validado contra eligibility positiva,
negativa, indeterminada, malformed, stale e divergente. O envelope exige
resultado tipado, reasons coerentes, binding exato de workspace, channel,
purpose, role, environment e destination, alem do mesmo `evaluated_at` da
operacao.

Freshness e o binding temporal permanecem requisitos separados: idade acima
do limite produz `eligibility_stale`; qualquer instante ainda dentro do limite,
mas diferente do instante canonico, produz `evaluated_at_mismatch`. Timestamp
futuro, naive ou evidence com `produced_at` nao UTC nunca passa. Eligibility
negativa bloqueia; indeterminada ou invalida permanece indeterminada, salvo
bloqueio operacional explicito de maior precedencia.

## Atualizacao Domain 13J - Eligibility na Transacao B

`DeliveryPreparationService` constroi `DeliveryEligibilityContext` a partir do
contexto canonico injetado e executa `DeliveryEligibilityService.evaluate()`
dentro da Transacao B. O resultado deve ser tipado, coerente e ligado ao mesmo
`evaluated_at` UTC obtido do banco. Resultado positivo segue ao
`DeliveryGuard`; negativo produz `skipped` sem outbox; indeterminate exige
rollback por excecao de dominio. Excecoes de infraestrutura propagam sem serem
convertidas em blocked. A autorizacao deve ser reavaliada no envio futuro.

## Atualizacao Domain 13K - Eligibility sob concorrencia

Eligibility continua read-only e e executada sob o row lock da Transacao B.
Resultado negativo finaliza atomicamente `skipped`; resultado indeterminate
requer rollback; excecao inesperada propaga e nao e convertida em decisao de
dominio. Depois do rollback, outro worker consegue prosseguir. Nenhum resultado
antigo e reutilizado e a revalidacao no momento do envio continua pendente.

## Atualizacao Domain 13L - Sources of truth da eligibility

Eligibility devera consumir diretamente o DTO do resolver: destination do
`NotificationRecipient`, purpose futuro do `ReminderJob`, role do recipient,
template exata vinculada, route/account tenant-scoped e o `evaluated_at` unico
do clock do banco. Event, rule, template ou configuracao global nao podem
inferir silenciosamente purpose/destination.

O mesmo contexto alimenta o `DeliveryGuard`; nao ha segunda resolucao. Purpose
desconhecido ou `authentication` sem mapping aprovado falha antes dos guards.
Template ID/version/fingerprint e provider route exigem foundation de schema
antes do resolver concreto.

## Atualizacao Domain 13M - Eligibility preservada

A foundation 0016 tornou persistiveis os inputs futuros, mas
`DeliveryEligibilityService` e seus mappings permaneceram inalterados. O
purpose no job usa exatamente `appointment_reminder`,
`appointment_confirmation`, `reschedule`, `follow_up` ou
`marketing_campaign`; `authentication` e rejeitado pelo check do job. A
Domain 13N devera apenas resolver os bindings e construir o mesmo contexto,
sem executar policy paralela.

## Atualizacao Domain 13N - Inputs canonicos resolvidos

O resolver consome o purpose persistido no job, a role do recipient, a
template exata e a route persistida. Os cinco purposes aprovados permanecem
inalterados; `authentication`, ausente e desconhecido falham antes de policy.
O resolver nao chama `DeliveryEligibilityService`; a futura integracao devera
converter o mesmo DTO e preservar exatamente o `evaluated_at` recebido.

## Atualizacao Domain 13O - Eligibility como precondicao positiva

O builder aceita somente `DeliveryEligibilityResult` com decision `eligible`,
reason positiva canonica e bindings exatos de workspace, channel, purpose,
recipient role, environment e `evaluated_at`. `not_eligible`, `indeterminate`,
bool, mapping ou objeto malformed falham fechado. Nenhuma policy e executada
novamente e nenhuma evidence detalhada e persistida.

## Atualizacao Domain 13P - Consumo real no preparation

O composition point instancia OptOutGuard, ConsentGuard, ChannelPolicyGuard e
TemplateGuard sobre services que compartilham a Session do preparation. O
ContextResolver e convertido uma unica vez para `DeliveryEligibilityContext`;
nenhuma fonte e reconstruida por configuracao global.

Testes integrados exercitam eligible, opt-out, consentimento revogado, policy
deny, template com variavel obrigatoria ausente e evidence stale. Resultado
negativo finaliza blocked sem outbox; indeterminate exige rollback. Os cinco
purposes canonicos foram validados de ponta a ponta.

## Atualizacao Domain 13Q - Eligibility antes do rendering

Eligibility continua anterior a qualquer materializacao de PII em components.
VariableResolver pode ler apenas fontes declaradas, mas TemplateRenderer e
ComponentBuilder so executam depois de todos os guards atuais retornarem
positivo. Variable schema invalido ou required variable ausente permanece
fail-closed.

Send-time revalidation futura repetira opt-out e consentimento atuais sem
re-renderizar ou mutar a outbox.

## Domain 13V — fronteira com rendering

Eligibility continua anterior ao acesso aos valores pessoais usados no rendering.
Somente decisão positiva permite executar o pipeline. O contrato de nomes
declarados é apresentado ao TemplateGuard sem persistir valores resolvidos;
blocked/indeterminate não produz components nem outbox.
