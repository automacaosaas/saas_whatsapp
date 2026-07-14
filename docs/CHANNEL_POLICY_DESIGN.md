# Channel Policy design

## Objetivo e fronteira

`ChannelPolicyRule` será a futura entidade que decide apenas se a política interna de um workspace permite um canal em um contexto explícito. A resposta não é autorização de entrega, seleção de provider ou execução de mensagem.

Ela não consulta consentimento, opt-out, template, destino, provider, quiet hours, frequência, retry, locks, idempotência ou conteúdo. A futura `DeliveryEligibility` comporá os resultados de `TemplateGuard`, `ConsentGuard`, `OptOutGuard`, `ChannelPolicyGuard` e demais requisitos.

```text
Política permite o canal
!= provider disponível
!= template compatível
!= consentimento satisfeito
!= ausência de opt-out
!= entrega executada
```

## Valores auditados no domínio atual

- Canais: `whatsapp`, `sms`, `email`, `voice`, `in_app`.
- Finalidades de template: `appointment_reminder`, `appointment_confirmation`, `reschedule`, `follow_up`, `marketing_campaign`, `authentication`.
- Roles de recipient: `primary`, `self`, `patient`, `client`, `reception`, `caregiver`, `family`, `responsible`, `staff`, `admin`, `observer`.
- Ambientes: `development`, `staging`, `production`.
- `ReminderRule` e `ReminderJob` já carregam `channel`; ambos continuam independentes desta futura política. `template_key` continua apenas referência lógica do catálogo.

## Entidade futura

Nome escolhido: `ChannelPolicyRule`.

Tabela sugerida: `channel_policy_rules`.

O nome descreve uma regra individual de uma política potencialmente composta. Cada regra pertence a um único workspace e terá relacionamento futuro somente com `Workspace` (`ChannelPolicyRule.workspace` e `Workspace.channel_policy_rules`). Não haverá relações diretas com reminders, jobs, recipients, templates, logs ou outbox.

Regras arquivadas permanecem consultáveis. Alterações semânticas devem criar nova regra, preservando o histórico; somente status e vigência podem receber atualização controlada pelo futuro service. Exclusão destrutiva não será o comportamento padrão.

## Campos propostos

| Campo | Regra |
| --- | --- |
| `id` | chave técnica |
| `workspace_id` | obrigatório, FK do workspace e escopo obrigatório de toda consulta |
| `channel` | obrigatório, um canal exato existente; sem wildcard |
| `purpose` | obrigatório, finalidade existente ou wildcard explícito `all` |
| `recipient_role` | obrigatório, role existente ou wildcard explícito `all` |
| `environment` | obrigatório e exato: `development`, `staging` ou `production` |
| `effect` | obrigatório: `allow` ou `deny` |
| `status` | obrigatório: `draft`, `active`, `disabled` ou `archived` |
| `effective_from` | opcional, início inclusivo da vigência |
| `effective_until` | opcional, fim inclusivo da vigência |
| `source` | opcional, origem administrativa auditável |
| `reason` | opcional, justificativa curta administrativa |
| `metadata` | opcional, dados estruturados mínimos e não usados no matching |
| `created_at`, `updated_at` | timestamps UTC |

`NULL` e string vazia não serão wildcards. Os únicos wildcards são os valores explícitos `purpose=all` e `recipient_role=all`.

Constraints futuras: valores de domínio válidos, strings obrigatórias sem espaços vazios, `effective_until >= effective_from` quando ambos existirem, workspace obrigatório e ausência de regras cross-workspace. A primeira versão não terá provider, provider account, contact, destination, credenciais ou dados pessoais.

## Identidade, versões e índices

A identidade de contexto será `workspace_id + channel + purpose + recipient_role + environment`. Para evitar duplicidade exata, o futuro modelo deve impedir duas regras ativas com a mesma identidade, efeito e início de vigência. Regras `allow` e `deny` idênticas podem coexistir apenas se houver uma razão administrativa válida; o guard resolverá o empate por `deny`, mas o service deve sinalizar a duplicidade para auditoria.

Versões temporais sucessivas podem coexistir. Sobreposições não são uma permissão implícita: são avaliadas pelo algoritmo determinístico e devem ser detectáveis pela administração.

Índices mínimos propostos:

- `workspace_id`, para isolamento e administração;
- `workspace_id + channel`, para consultas por canal;
- `workspace_id + channel + environment`, para matching obrigatório;
- `workspace_id + status`, para gestão de regras;
- `workspace_id + channel + purpose + recipient_role + environment`, para seleção de candidatas.

## Matching e vigência

Uma regra candidata futura deve coincidir exatamente em `workspace_id`, `channel` e `environment`. `purpose` e `recipient_role` correspondem por igualdade ou pelo wildcard explícito `all`.

Somente regras `active` e temporalmente vigentes participam. Os limites são inclusivos:

```text
evaluated_at < effective_from  -> não aplicável
evaluated_at == effective_from -> aplicável
evaluated_at == effective_until -> aplicável
evaluated_at > effective_until -> não aplicável
```

Timestamps serão timezone-aware e armazenados em UTC. Não existe fallback para outro workspace, canal, ambiente, purpose semanticamente parecido ou role parecido.

Ordem de especificidade, da maior para a menor:

1. `purpose` exato + `recipient_role` exato
2. `purpose` exato + `recipient_role=all`
3. `purpose=all` + `recipient_role` exato
4. `purpose=all` + `recipient_role=all`

Depois de selecionar a maior especificidade, regras menos específicas são ignoradas. Entre regras da mesma especificidade, `deny` vence `allow`. Uma ambiguidade estrutural que não possa ser resolvida com essa regra deve resultar em `indeterminate`, nunca em allow. A ordem de inserção, ID e retorno do ORM não participam da decisão.

## Decisões futuras do guard

`ChannelPolicyGuard` será read-only e receberá, conceitualmente, `workspace_id`, `channel`, `purpose`, `recipient_role`, `environment` e `evaluated_at`. Não receberá `contact_id`, destination, conteúdo, template, variáveis, provider ou credenciais. Preferências individuais de contato pertencem a um componente distinto.

Resultado minimizado sugerido: `decision`, `reason`, `evaluated_at`, `channel`, `purpose`, `recipient_role` e `matched_rule_id` opcional. Não expõe metadata, motivo livre, destino, histórico completo ou dados de contato.

| Decisão | Significado |
| --- | --- |
| `allowed` | uma regra `allow` aplicável venceu o matching; somente política de canal |
| `not_allowed` | regra `deny` venceu ou não há regra aplicável |
| `indeterminate` | estado impossível ou inconsistência não resolvível; nunca é convertido em allow |

Reason codes iniciais: `channel_policy_allowed`, `channel_policy_denied`, `no_matching_policy` e `state_indeterminate`. Regras fora de vigência são ignoradas; se nenhuma candidata restar, o resultado é `not_allowed/no_matching_policy`.

O comportamento padrão é fail-closed: ausência de regra nunca permite canal. O guard não será integrado ao legado nesta fase, portanto essa decisão não altera o fluxo existente até uma integração futura e controlada.

## Exemplos

| Contexto | Regras relevantes | Resultado de política |
| --- | --- | --- |
| WhatsApp, `appointment_reminder`, `primary`, staging | allow exato | `allowed` |
| WhatsApp, `marketing_campaign`, `client`, staging | deny exato | `not_allowed` |
| regra geral deny e allow exato para reminder/primary | allow mais específico | `allowed` |
| allow e deny na mesma especificidade | empate | `not_allowed` por deny |
| regra apenas de outro workspace | nenhuma candidata local | `not_allowed/no_matching_policy` |
| regra de production consultada em staging | ambiente não coincide | `not_allowed/no_matching_policy` |
| regra com início futuro | fora da vigência | `not_allowed/no_matching_policy` |
| regra expirada | fora da vigência | `not_allowed/no_matching_policy` |
| nenhuma regra | ausência de configuração | `not_allowed/no_matching_policy` |
| política allowed e consentimento ausente | sinal isolado | `allowed`, mas entrega não autorizada |
| política allowed e opt-out ativo | sinal isolado | `allowed`, mas entrega não autorizada |
| política allowed e template ineligible | sinal isolado | `allowed`, mas entrega não autorizada |

## Serviço futuro e plano de sprints

`ChannelPolicyService` deverá criar, buscar por ID/workspace, listar regras por workspace e contexto aplicável, atualizar status e atualizar vigência de forma controlada. Mudanças em channel, purpose, role, environment ou effect deverão criar nova regra ou versão em vez de reescrever o significado histórico.

Plano:

1. Domain 11B — `ChannelPolicyRule` model foundation.
2. Domain 11C — `ChannelPolicyService` foundation.
3. Domain 11D — safety tests de modelo e service.
4. Domain 11E — `ChannelPolicyGuard` read-only.
5. Domain 11F — safety tests do guard.

Nenhuma dessas etapas cria `DeliveryEligibility`, `DeliveryGuard` ou integração com jobs/outbox. A composição futura será fail-closed: qualquer bloqueio obrigatório ou estado indeterminado impede a autorização automática.

## Riscos e limites

- Default deny bloqueará tudo se o guard for integrado sem políticas explícitas.
- Wildcards ou environment incorretos podem ampliar permissões.
- Conflitos precisam permanecer determinísticos e auditáveis.
- Política de canal não substitui consentimento, opt-out ou capacidade técnica do provider.
- RBAC, cache e invalidação segura, consistência entre instâncias, quiet hours e frequência permanecem pendentes.
- Dados de produção e envio real não são autorizados por este design.

## Atualização Domain 11B — fundação persistente

A fundação definida neste documento foi materializada no model `ChannelPolicyRule` e na migration `0014_channel_policy_rule_foundation`. A tabela `channel_policy_rules` contém workspace, channel, purpose, recipient role, environment, effect, status, vigência opcional, source, reason, metadata e timestamps UTC.

Constraints fecham os domínios documentados, impedem strings obrigatórias vazias, limitam reason e exigem que `effective_until` não anteceda `effective_from`. Os índices cobrem workspace, channel/environment, status e a identidade usada pelo futuro matching. O relacionamento com `Workspace` é somente bidirecional, sem remoção em cascade.

Não foi criada unicidade no banco. Períodos opcionais com `NULL` possuem comportamento de unique diferente ou insuficiente entre bancos, e regras repetidas ou conflitantes podem ser fatos históricos válidos. A futura camada de service deverá prevenir duplicatas exatas de forma transacional sem impedir histórico ou efeitos opostos. Ainda não existem service, guard, regra default, seed, Delivery Eligibility ou integração com jobs/outbox. Próxima etapa recomendada: `Domain 11C — ChannelPolicyService foundation`.

## Atualização Domain 11C — service de catálogo

`ChannelPolicyService` materializa a administração do catálogo sem executar a política. Seus métodos públicos criam regras, consultam por ID/workspace, listam registros administrativos, listam candidatas para um contexto, atualizam status e alteram somente a vigência de regras `draft`. Todos os métodos de escrita fazem `flush()` e não executam commit.

Uma duplicata exata tem todos os campos de negócio iguais após trim e normalização temporal: workspace, dimensões, effect, status, período, source, reason e metadata. O pre-filtro ocorre no banco somente para campos escalares e metadata é comparada estruturalmente em Python; por isso a ordem de chaves não altera a comparação, mas listas continuam ordenadas. Regras com efeito, status, período, source, reason ou metadata diferentes continuam coexistindo.

As candidatas exigem workspace/channel/environment exatos, status `active`, período inclusivo e purpose/recipient role exatos ou `all`. A lista inclui conflitos e usa ordem neutra; ela não calcula especificidade, vencedor, `allowed`, `not_allowed` ou default deny. Não existem guard, Delivery Eligibility, jobs, outbox, provider ou endpoint nesta etapa. Próxima etapa recomendada: `Domain 11D — ChannelPolicyService compatibility and safety tests`.

## Atualização Domain 11D — segurança e compatibilidade

`app/tests/test_channel_policy_service_safety.py` consolida o limite da camada de catálogo com 17 testes. A suíte confirma que allow/deny não mutam reminders, rules, jobs, outbox, templates ou logs, e que webhook, parser e scheduler legados não importam o service.

Duplicata exata continua tenant-scoped e estrutural para metadata; conflitos e períodos continuam coexistindo. Candidatas são determinísticas, inclusivas nas fronteiras temporais e read-only, sem precedência ou default deny operacional. Criação e updates usam `flush()` e podem ser revertidos pelo rollback do chamador; somente `draft` altera vigência. Não há guard, decisão, provider, Delivery Eligibility ou integração operacional. Próxima etapa recomendada: `Domain 11E — ChannelPolicyGuard foundation`.

## Atualizacao Domain 11E - guard read-only

`ChannelPolicyGuard` agora consome uma vez a lista de candidatas de `ChannelPolicyService` e produz apenas uma decisao interna de canal. O contexto e concreto e imutavel: workspace, channel, purpose, recipient role, environment e instante. `all` e reservado as regras persistidas; strings recebem trim e datetimes ingenuos sao normalizados para UTC.

A decisao usa `exact/exact > exact/all > all/exact > all/all`. Sem candidata, retorna `not_allowed/no_matching_policy`; no maior nivel, qualquer deny retorna `not_allowed/channel_policy_denied`; somente allows retornam `allowed/channel_policy_allowed`. Candidato estruturalmente incompativel retorna `indeterminate/state_indeterminate`. O ID representativo e o menor ID elegivel no nivel vencedor, mantendo o resultado independente da ordem retornada.

O resultado e minimizado e nao contem workspace, source, reason administrativo, metadata, destino, provider ou candidatos. O guard nao persiste defaults, nao altera regras e nao integra jobs, outbox, provider ou outros guards. `allowed` continua somente channel-policy-level; Delivery Eligibility permanece futura. Proxima etapa recomendada: `Domain 11F - ChannelPolicyGuard compatibility and safety tests`.

## Atualizacao Domain 11F - safety e compatibilidade

`app/tests/test_channel_policy_guard_safety.py` confirma que a interpretacao da politica nao atravessa a fronteira para o dominio operacional. Sem candidata, o default deny nao grava regra; allow nao cria permissao de entrega; deny nao cancela artefatos; e indeterminate nao cria fallback permissivo.

Os testes repetem a matriz `exact/exact > exact/all > all/exact > all/all`, garantindo que regras inferiores sao descartadas e que deny vence apenas o empate do maior nivel. Duplicatas usam o menor ID elegivel em ordens direta, inversa e aleatoria. O guard continua read-only, tenant-scoped, minimizado e separado de legado, outros guards, jobs, outbox e provider. Proxima etapa recomendada: `Domain 12A - Delivery Eligibility design`.
