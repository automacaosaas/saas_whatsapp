# Delivery Eligibility purpose mapping decision

## 1. Objetivo

Formalizar a decisao de produto e arquitetura que deriva `purpose` em `consent_type` e `opt_out_scope` para a futura Domain 12B. Esta e a fonte canonica da matriz aprovada.

## 2. Contexto

A Domain 12A definiu a futura composicao read-only de `OptOutGuard`, `ConsentGuard`, `ChannelPolicyGuard` e `TemplateGuard`, mas manteve a matriz de purpose como provisoria. Esta decisao fecha somente essa matriz; ela nao implementa Delivery Eligibility nem autoriza entrega real.

## 3. Problema resolvido

Sem uma fonte unica, a futura composicao poderia usar consentimento ou opt-out inadequados para uma finalidade. A matriz aprovada evita inferencias permissivas, especialmente entre comunicacoes operacionais e marketing.

## 4. Escopo

Esta decisao define os pares aprovados de `purpose`, `consent_type` e `opt_out_scope`, suas restricoes semanticas e o comportamento fail-closed para entradas sem mapeamento aprovado.

## 5. Nao objetivos

Nao cria model, tabela, migration, service, guard, endpoint, job, outbox, provider, template, novo purpose, novo consent type ou novo opt-out scope. Tambem nao define uma regra de compatibilidade entre categoria de template e purpose.

## 6. Valores reais dos dominios atuais

Purposes concretos: `appointment_reminder`, `appointment_confirmation`, `reschedule`, `follow_up`, `marketing_campaign` e `authentication`. O valor `all` existe somente como wildcard em Channel Policy e nao e purpose concreto de uma avaliacao.

Consent types existentes: `transactional`, `marketing`, `reminder`, `confirmation`, `caregiver` e `support`. Nao existe consent type `authentication`.

Opt-out scopes existentes: `all`, `transactional`, `reminder` e `marketing`. Nao existem scopes `confirmation`, `support` ou `authentication`. O scope `all` e bloqueio global adicional, nao um scope normal solicitado pela matriz.

## 7. Matriz aprovada

| Purpose | Consent type | Opt-out scope | Status |
| --- | --- | --- | --- |
| `appointment_reminder` | `reminder` | `reminder` | aprovado |
| `appointment_confirmation` | `confirmation` | `transactional` | aprovado |
| `reschedule` | `transactional` | `transactional` | aprovado |
| `follow_up` | `support` | `transactional` | aprovado com restricao semantica |
| `marketing_campaign` | `marketing` | `marketing` | aprovado |
| `authentication` | nenhum | nenhum | bloqueado; nao aprovado nesta fase |

## 8. Semantica de cada purpose

- `appointment_reminder` e somente aviso ligado a evento ou compromisso. Consentimento `transactional` nao substitui `reminder`; opt-out `reminder` ou `all` impede resultado positivo do OptOutGuard.
- `appointment_confirmation` cobre solicitar, registrar ou acompanhar confirmacao de compromisso existente. Usa consentimento `confirmation` e scope `transactional`, pois nao existe scope `confirmation`.
- `reschedule` cobre solicitacao, proposta, confirmacao ou aviso operacional de remarcacao. Usa `transactional/transactional` e nao deve ser classificado automaticamente como reminder ou marketing.
- `follow_up` cobre somente acompanhamento operacional ou assistencial associado a evento, atendimento, solicitacao ou continuidade ja iniciada.
- `marketing_campaign` cobre finalidade comercial, promocional, publicitaria, prospeccao, reativacao comercial, oferta ou campanha.

## 9. Regras especificas de `follow_up`

O mapeamento `follow_up -> support/transactional` e permitido somente quando a natureza operacional ou assistencial estiver clara. Exemplos permitidos: orientacao pos-atendimento, continuidade de atendimento, retorno solicitado, acompanhamento ligado a evento e aviso operacional de proxima etapa.

Nao pode ser usado para campanha promocional, oferta comercial, prospeccao, reativacao comercial, recuperacao de cliente inativo, venda de novo servico ou marketing disfarçado. Esses casos devem ser `marketing_campaign -> marketing/marketing`.

`follow_up` ambiguo e erro de validacao: nao recebe fallback `transactional`, nao usa `support` como autorizacao generica e nao vira resultado elegivel. Possiveis subtipos ou novos purposes ficam adiados e nao bloqueiam a Domain 12B.

## 10. Regra temporaria para `authentication`

`authentication` e conhecido pelos catalogos atuais, mas nao possui mapeamento de elegibilidade aprovado. A futura Domain 12B deve rejeita-lo como erro de validacao e falhar de forma fechada.

Nao existe fallback, default ou comportamento temporario `authentication -> transactional/transactional`. Tambem nao ha excecao nesta fase para OTP, recuperacao de conta, seguranca, mensagens essenciais, opt-out `transactional` ou opt-out `all`.

## 11. Purpose desconhecido ou nao aprovado

Purpose desconhecido, purpose conhecido sem mapeamento aprovado, purpose ambiguo ou mapeamento incompleto sao erros de validacao. Eles nunca produzem `eligible` e nao devem ser silenciosamente convertidos em `indeterminate`; `indeterminate` continua reservado a um retorno normal e incerto de guard.

## 12. Relacao com os quatro guards

A matriz apenas deriva os subcontextos de `ConsentGuard` e `OptOutGuard`. Ela nao substitui nem ignora `ChannelPolicyGuard` ou `TemplateGuard`.

Uma futura decisao positiva exige, simultaneamente: `OptOutGuard = not_blocked`, `ConsentGuard = satisfied`, `ChannelPolicyGuard = allowed` e `TemplateGuard = eligible`. Mapeamento aprovado nao autoriza entrega.

## 13. Comportamento fail-closed

Nao ha fallback entre purposes, consent types ou opt-out scopes; nao ha inferencia silenciosa, wildcard como contexto concreto ou ausencia de regra interpretada como permissao. `all` continua bloqueio global adicional. Consentimento positivo isolado nao autoriza envio.

## 14. Multi-tenancy

Esta decisao nao altera isolamento. Cada guard aplicavel continuara exigindo `workspace_id`, `contact_id`, `channel` e `destination`. Nao existe fallback entre workspaces, consentimento ou opt-out compartilhado entre tenants, template compartilhado implicitamente ou politica herdada de outro workspace.

## 15. Seguranca e LGPD

A matriz reduz o risco de usar consentimento operacional para marketing e impede que `follow_up` seja usado como marketing disfarçado. Ausencia de opt-out nao e consentimento; consentimento valido nao e autorizacao completa; e `all` continua bloqueio global. Esta sprint nao autoriza mensagens reais ou producao.

## 16. Limites juridicos da decisao

Esta e uma decisao de produto e arquitetura, nao parecer juridico. Marketing, autenticacao e dados clinicos podem exigir revisao juridica e de privacidade antes de qualquer producao real.

## 17. Impacto esperado na Domain 12B

A Domain 12B devera implementar a derivacao de modo deterministico e fail-closed, preservando a distincao entre erro de validacao e `indeterminate` de guard. `authentication` deve continuar conhecido pelo catalogo, mas rejeitado por nao ter mapeamento aprovado. A sprint nao deve integrar scheduler, webhook, outbox ou provider.

## 18. Criterios de aceite

- a matriz e a unica fonte canonica para a Domain 12B;
- os cinco mapeamentos aprovados sao reproduzidos sem fallback;
- `follow_up` operacional tem restricao explicita e caso comercial usa `marketing_campaign`;
- `authentication` permanece bloqueado;
- entradas desconhecidas, ambiguas, nao aprovadas ou incompletas falham na validacao;
- nenhum mapeamento isolado autoriza entrega.

## 19. Decisoes futuras

Uma sprint propria devera decidir a politica de `authentication` antes de qualquer uso operacional. A classificacao de `follow_up` podera evoluir para subtipos ou novos purposes quando houver necessidade real. Revisao juridica e de LGPD permanece pendente antes de producao.

## 20. Consumo pela Domain 12B

`app/services/delivery_eligibility_service.py` consome esta matriz por uma estrutura interna imutavel e fechada. O chamador fornece somente `purpose`; consent type e opt-out scope sao derivados pelo service sem override ou fallback. `authentication` e qualquer chave ausente continuam erro de validacao antes dos guards. Esta implementacao nao altera a matriz nem autoriza entrega.

## 21. Consumo futuro pelo ContextResolver

O resolver nao altera nem reimplementa esta matriz. Ele apenas resolve o
purpose canonico, que passara a ser binding imutavel de `ReminderJob`, e o
entrega sem override a `DeliveryEligibilityService`. O template vinculado deve
ter purpose identico. Nao se infere purpose por `Event.type`,
`ReminderRule.type`, template mais recente ou fallback. Os mappings aprovados
permanecem exatamente os mesmos; `authentication` continua bloqueado.

## 22. Persistencia Domain 13M

`ReminderJob.purpose` agora persiste o purpose de delivery usado por esta
matriz, sem default e sem inferencia. Os valores preparaveis sao os cinco
mapeados; `authentication`, desconhecidos e vazios sao rejeitados. A migration
nao converte `Event.type`, `ReminderRule.type` ou `template_key` em purpose e
nao altera nenhum mapping aprovado.

## 23. Consumo Domain 13N

`DeliveryPreparationContextResolver` valida o valor exato de
`ReminderJob.purpose` contra os cinco mappings aprovados e exige igualdade com
`MessageTemplate.purpose/category`. Event, Rule e template nunca originam ou
substituem o purpose. Nenhum mapping de eligibility foi alterado.
