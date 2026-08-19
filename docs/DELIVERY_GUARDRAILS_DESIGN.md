# DELIVERY_GUARDRAILS_DESIGN

## Domain 13Z — guardrails de integração

- nenhum `blocked` ou `indeterminate` alcança resolução de variável, rendering,
  snapshot ou outbox;
- evidence resolver, DestinationGuard e ProviderCapabilityGuard são
  dependências explícitas, sem fallback permissivo;
- scope, IDs, phase, channel, environment, provider e timestamp do resultado
  são validados antes da decisão;
- destination, account, route, template identity e evidence permanecem fora de
  `repr`, resultados e exceptions;
- send-time revalidation, provider, HTTP, dispatcher e produção seguem ausentes.

## Domain 13Y — ProviderCapabilityGuard executável, ainda desacoplado

A foundation do `ProviderCapabilityGuard` implementa catálogo Meta/WhatsApp
template v1, bindings imutáveis, readiness tri-state, kill switch, feature
flags, rate state e freshness por phase. A evidence chega pronta e
tenant-scoped; o guard não consulta provider, cache, banco ou relógio.

DestinationGuard e ProviderCapabilityGuard agora existem isoladamente. Loaders
de evidência, integração ao preparation, send-time compliance, dispatcher,
adapter/HTTP e produção continuam pendentes.

## Domain 13X — DestinationGuard executável, ainda desacoplado

A primeira foundation do `DestinationGuard` implementa E.164 v1, policy
tenant-scoped injetada, environment/region/test-number tri-state, freshness,
mismatches e PII redigida. Não consulta policy por conta própria e não altera
recipient, snapshot ou outbox.

ProviderCapabilityGuard, loaders de evidência, integração ao preparation,
send-time compliance, dispatcher, adapter/HTTP e produção continuam pendentes.

## Domain 13W — fronteiras de destination e capability

`DestinationGuard` e `ProviderCapabilityGuard` foram definidos como novas
fronteiras fail-closed, sem implementação. A preparação valida bindings e
estrutura antes do rendering; o envio revalida compliance, destination,
readiness, kill switch, feature flags e rate state com evidência fresca.

O resultado positivo da preparação não autoriza dispatch. PII e referências
de account/route/template ficam fora de `repr`, errors, logs, reason codes,
reports e checkpoints. Produção continua não autorizada.

## 1. Objetivo da camada Delivery Guardrails

`Delivery Guardrails` sera a camada futura que decide se um `ReminderJob` pode ou nao virar uma tentativa de entrega via outbox.

Ela deve existir antes de qualquer integracao real entre:

- `ReminderJob`;
- scheduler futuro de jobs;
- `OutboundMessage`/outbox;
- provider WhatsApp/Meta.

Principios centrais:

- `ReminderJob` nao autoriza envio por si so;
- `channel="whatsapp"` nao autoriza envio;
- `template_key` nao autoriza envio;
- flags como `requires_consent`, `requires_opt_out_check` e `requires_template_approval` nao sao prova de consentimento, opt-out verificado ou template aprovado;
- `destination` preenchido nao autoriza envio;
- nenhum job pode virar outbox sem uma decisao explicita de elegibilidade.

## 2. O que Delivery Guardrails nao e

Essa camada nao deve ser confundida com componentes de execucao ou produto.

`Delivery Guardrails` nao e:

- provider WhatsApp;
- chamada direta para Meta;
- substituto da outbox;
- scheduler;
- parser;
- CRM;
- IA;
- aprovador automatico de template;
- criador de consentimento falso;
- excecao para ignorar opt-out;
- autorizacao para enviar dados sensiveis desnecessarios.

O papel dela e bloquear ou permitir a criacao/reutilizacao de outbox com base em regras deterministicas, auditaveis e isoladas por workspace.

## 3. Fluxo futuro seguro

Fluxo recomendado:

1. `ReminderJob` fica elegivel por horario/status.
2. Scheduler futuro lista jobs elegiveis.
3. Worker tenta adquirir lock real do job.
4. Worker chama `DeliveryGuard`.
5. `DeliveryGuard` valida:
   - workspace;
   - event;
   - recipient;
   - destination;
   - channel policy;
   - consentimento;
   - opt-out;
   - template aprovado;
   - ambiente e flags de producao;
   - minimizacao de dados;
   - idempotencia.
6. Apenas se tudo passar, o sistema cria ou reutiliza `OutboundMessage`.
7. Provider isolado envia via mock ou real conforme ambiente.
8. Status e auditoria sao registrados.

Regras:

- scheduler futuro deve processar `ReminderJob`, nao `ReminderRule`;
- provider Meta/WhatsApp so pode ser chamado depois da outbox e dos guardrails;
- scheduler nao decide consentimento, opt-out ou template;
- job nao chama provider diretamente.

## 4. ConsentLog

`ConsentLog` sera o conceito futuro para registrar consentimento de forma auditavel.

Campos futuros sugeridos:

- `id`;
- `workspace_id`;
- `contact_id`;
- `channel`;
- `destination`;
- `consent_type`;
- `status`;
- `source`;
- `source_reference`;
- `captured_at`;
- `revoked_at`;
- `expires_at`;
- `metadata`;
- `created_at`.

Status sugeridos:

- `granted`;
- `revoked`;
- `expired`;
- `unknown`.

Fontes sugeridas:

- `manual`;
- `web_form`;
- `whatsapp_reply`;
- `import`;
- `api`;
- `system`.

Decisoes:

- consentimento deve ter escopo por workspace/contact/channel/destination;
- consentimento nao deve ser global sem escopo;
- consentimento pode expirar;
- revogacao deve prevalecer;
- ausencia de consentimento deve bloquear envio real quando exigido;
- logs precisam ser auditaveis;
- nao armazenar mais dados pessoais do que o necessario.

## 5. OptOutGuard

`OptOutGuard` sera o conceito futuro para impedir envio para contato ou destination que pediu saida, bloqueio ou descadastro.

Campos futuros sugeridos para entidade de opt-out/bloqueio:

- `id`;
- `workspace_id`;
- `contact_id`;
- `channel`;
- `destination`;
- `status`;
- `reason`;
- `source`;
- `captured_at`;
- `created_at`.

Status sugeridos:

- `active`;
- `revoked`;
- `expired`.

Regras:

- opt-out ativo bloqueia envio;
- opt-out deve ser respeitado mesmo que exista consentimento antigo;
- opt-out deve ser checado antes de criar outbox;
- opt-out nao deve depender de IA;
- respostas negativas futuras no WhatsApp podem alimentar essa camada, mas nao nesta sprint.

## 6. TemplateGuard

`TemplateGuard` sera o conceito futuro para validar templates aprovados pelo provider e permitidos pelo workspace.

`template_key` nao significa template aprovado. Ele e apenas uma referencia interna/futura.

Campos futuros sugeridos para catalogo de template:

- `id`;
- `workspace_id`;
- `provider`;
- `template_key`;
- `provider_template_name`;
- `language`;
- `category`;
- `status`;
- `approved_at`;
- `rejected_at`;
- `last_synced_at`;
- `allowed_use_case`;
- `contains_sensitive_data`;
- `created_at`;
- `updated_at`.

Status sugeridos:

- `draft`;
- `submitted`;
- `approved`;
- `rejected`;
- `disabled`;
- `unknown`.

Regras:

- fora de janelas permitidas, envio deve exigir template aprovado;
- template aprovado nao substitui consentimento;
- template deve ser compativel com o caso de uso;
- template clinico deve evitar dados sensiveis;
- texto livre nao deve ser enviado sem validacao;
- `template_key` em `ReminderJob` e apenas referencia futura.

## 7. ChannelPolicy

`ChannelPolicy` definira quais canais podem ser usados por workspace/contact/destination e sob quais condicoes.

Exemplos:

- clinica permite WhatsApp para lembrete simples;
- clinica bloqueia detalhes sensiveis no corpo da mensagem;
- pequeno negocio permite WhatsApp para confirmacao;
- uso pessoal permite lembrete direto;
- cuidador/familia pode exigir regra de papel.

Campos/conceitos futuros:

- `workspace_id`;
- `contact_id`;
- `channel`;
- `destination`;
- `allowed`;
- `requires_consent`;
- `requires_template`;
- `allowed_roles`;
- `quiet_hours`;
- `max_attempts_per_day`;
- `data_minimization_level`.

Regras:

- canal permitido nao substitui consentimento;
- canal permitido nao ignora opt-out;
- role do recipient importa;
- workspace nunca pode acessar policy de outro workspace.

## 8. DeliveryEligibility

Antes de criar outbox, o sistema deve produzir uma decisao explicita de elegibilidade.

Objeto/conceito sugerido:

- `eligible: bool`;
- `reason_code`;
- `reason_message`;
- `checks`;
- `workspace_id`;
- `job_id`;
- `channel`;
- `destination`;
- `template_key`.

Reason codes sugeridos:

- `eligible`;
- `missing_consent`;
- `opted_out`;
- `template_not_approved`;
- `channel_not_allowed`;
- `destination_missing`;
- `workspace_mismatch`;
- `recipient_mismatch`;
- `event_cancelled`;
- `rule_paused`;
- `job_cancelled`;
- `job_expired`;
- `real_send_disabled`;
- `provider_not_configured`;
- `sensitive_data_blocked`;
- `duplicate_outbox_detected`.

Essa decisao deve ser auditavel e nao deve chamar provider.

## 9. Relacao com ReminderJob

`ReminderJob` representa uma execucao concreta futura, mas nao uma autorizacao de envio.

Regras:

- job elegivel nao significa envio imediato;
- job deve passar pelos guardrails;
- job deve preservar `idempotency_key`;
- job pode virar `skipped`, `cancelled`, `failed` ou continuar `pending`;
- job nao deve chamar provider;
- job nao deve criar outbox diretamente sem guardrails;
- job precisa respeitar workspace;
- `outbound_message_id` so deve ser preenchido apos outbox aprovada/criada/reutilizada.

## 10. Relacao com OutboundMessage

`OutboundMessage` continua sendo a camada controlada entre dominio e provider.

Regras:

- outbox deve ser criada/reutilizada de forma idempotente;
- uma outbox deve estar ligada a um job quando aplicavel;
- duplicidade precisa ser evitada;
- criacao de outbox so pode ocorrer depois de `DeliveryGuard` aprovado;
- outbox nao substitui consentimento, opt-out ou template guard;
- provider continua isolado.

## 11. Relacao com scheduler

Scheduler futuro deve listar jobs elegiveis por status/tempo, mas nao deve decidir politica de entrega.

Regras:

- scheduler futuro lista jobs elegiveis;
- scheduler nao decide consentimento;
- scheduler nao decide opt-out;
- scheduler nao decide template;
- scheduler nao chama Meta;
- scheduler nao deve processar rule diretamente;
- scheduler precisa de lock/idempotencia;
- guardrails devem ser chamados antes de outbox.

## 12. Relacao com webhook/parser

Webhook e parser legado continuam independentes.

Regras futuras:

- respostas futuras de opt-out podem alimentar `OptOutGuard` em sprint propria;
- confirmacao de presenca pode alimentar recipient/job futuramente;
- parser nao deve criar envio real sem confirmacao;
- webhook nao deve ignorar opt-out;
- webhook nao deve chamar provider por causa de `ReminderJob`;
- parser nao deve decidir elegibilidade de delivery.

## 13. Relacao com IA operacional

IA pode propor automacoes, rules e campanhas no futuro.

Mas:

- IA nao chama Meta;
- IA nao aprova template;
- IA nao cria consentimento;
- IA nao ignora opt-out;
- IA nao decide sozinha envio real;
- acoes sensiveis exigem confirmacao humana;
- motor deterministico executa com guardrails.

## 14. LGPD e minimizacao de dados

Principios praticos:

- nao colocar dados sensiveis desnecessarios no corpo da mensagem;
- evitar nome de procedimento, diagnostico ou dado medico em mensagem;
- usar linguagem neutra para clinicas;
- registrar apenas o necessario;
- permitir futura exclusao/anonymizacao;
- manter auditoria de consentimento/opt-out;
- isolar tudo por workspace.

Exemplo seguro para clinica:

> Ola, voce tem um atendimento agendado amanha as 14h. Responda 1 para confirmar.

Exemplo a evitar:

> Voce tem consulta de [procedimento sensivel] com [detalhes medicos].

## 15. Ambiente e flags de producao

Regras:

- WhatsApp real continua desligado por padrao;
- ambiente mock nao envia real;
- job/guardrail nao altera flag;
- envio real exige sprint controlada;
- provider precisa validar segredos e configuracao;
- staging deve bloquear envio se flags estiverem inconsistentes;
- logs nao devem expor tokens.

`WHATSAPP_REAL_SEND_ENABLED=true` so deve existir em ambiente controlado, com secrets configurados fora do repositorio e com guardrails ativos.

## 16. Auditoria

Futuras decisoes de delivery devem ser auditaveis.

Registrar:

- job avaliado;
- checks executados;
- decisao final;
- motivo de bloqueio;
- usuario/sistema que disparou;
- timestamp;
- workspace;
- canal;
- template;
- outbox criada ou nao.

Auditoria nao deve armazenar dados sensiveis desnecessarios.

## 17. Casos de uso

### Clinica

- lembrete 24h antes;
- lembrete 2h antes;
- confirmacao simples;
- bloqueio se opt-out;
- template seguro;
- mensagem sem dado sensivel.

### Pequeno negocio

- lembrete de reuniao;
- confirmacao de horario;
- aviso de entrega;
- opt-out respeitado.

### Uso pessoal

- lembrete proprio;
- envio em mock/local;
- sem campanha.

### Cuidador/familia

- escalonamento futuro;
- roles importam;
- consentimento e limites importam.

## 18. Riscos

Riscos principais:

- envio sem consentimento;
- opt-out ignorado;
- template nao aprovado;
- envio duplicado;
- envio para contato errado;
- dados sensiveis em mensagem;
- workspace leakage;
- IA criando regra perigosa;
- scheduler chamando provider direto;
- job criando outbox sem guardrails;
- flags de producao mal configuradas;
- logs com dados sensiveis;
- Meta/WhatsApp bloquear numero por baixa qualidade;
- clinica usar mensagens inadequadas;
- retry gerar multiplos envios.

## 19. Decisoes recomendadas

Decisoes recomendadas:

- `Delivery Guardrails` deve nascer antes de conectar jobs ao outbox;
- scheduler futuro processa jobs, nao rules;
- job so vira outbox apos guardrails;
- provider nunca e chamado pelo job diretamente;
- consentimento deve ter escopo por workspace/contact/channel/destination;
- opt-out ativo prevalece sobre consentimento;
- template aprovado nao substitui consentimento;
- `template_key` e so referencia;
- `channel="whatsapp"` e so configuracao;
- flags de consentimento sao so exigencias, nao provas;
- WhatsApp real continua desligado ate sprint controlada;
- clinicas devem usar mensagens minimizadas;
- auditoria deve ser obrigatoria;
- tudo deve respeitar isolamento por workspace.

## 20. Proxima sprint recomendada

Proxima sprint recomendada:

`Domain 6B - ConsentLog model foundation`

Motivo: o design de 6A ja define escopo, campos, status, fontes e regras suficientes para criar uma fundacao inicial de `ConsentLog` em paralelo, sem envio real, sem scheduler/outbox e com WhatsApp real desligado.

Se surgirem incertezas legais ou de produto antes da implementacao, a alternativa segura e `Domain 6B - ConsentLog design refinement`.

## Atualizacao Domain 6B - ConsentLog foundation

`ConsentLog` foi criado como fundacao concreta para o conceito definido neste design.

Estado atual:

- model SQLAlchemy `ConsentLog` criado;
- tabela `consent_logs` criada por migration `0011_consent_log_foundation`;
- consentimento fica escopado por workspace/contact/channel/destination;
- historico multiplo e permitido;
- revogacao e expiracao sao armazenadas, mas ainda nao interpretadas por `DeliveryGuard`;
- `metadata` existe como coluna JSON e deve evitar dados sensiveis desnecessarios.

Ainda nao existe:

- `ConsentLogService`;
- `OptOutGuard`;
- `TemplateGuard`;
- `DeliveryGuard`;
- integracao com scheduler/outbox;
- autorizacao de envio real.

Proxima etapa recomendada: `Domain 6C - ConsentLogService foundation`.

## Atualizacao Domain 6C - ConsentLogService foundation

`ConsentLogService` foi criado como camada interna para registrar e consultar fatos de consentimento.

Estado atual:

- registra concessoes e revogacoes de forma append-only;
- consulta historico e ultimo registro por workspace/contact/channel/destination/consent_type;
- resolve estado como `granted`, `revoked`, `expired` ou `unknown`;
- valida workspace e contact antes de registrar ou consultar;
- nao cria outbox;
- nao chama provider;
- nao altera scheduler, webhook, parser, `ReminderJob` ou `Reminder` legado.

Importante: o estado `granted` ainda nao e uma decisao completa de elegibilidade de entrega. Entrega futura continua exigindo `OptOutGuard`, `TemplateGuard`, `ChannelPolicy` e `DeliveryGuard`.

Proxima etapa recomendada: `Domain 6D - ConsentLog compatibility and safety tests`.

## Atualizacao Domain 6D - ConsentLog compatibility and safety tests

Os safety tests confirmam que `ConsentLogService` ainda so registra e consulta fatos historicos. Mesmo um estado `granted` em `channel="whatsapp"` e com destination preenchida nao cria ou reutiliza outbox, nao altera `ReminderJob` e nao chama Meta/WhatsApp.

Revogacao, expiracao e ausencia de historico tambem nao executam acao automatica. A decisao futura de entrega continua dependente de `OptOutGuard`, `TemplateGuard`, `ChannelPolicy`, `DeliveryEligibility` e `DeliveryGuard`, todos ainda nao implementados.

Proxima etapa recomendada: `Domain 7A - Opt-out domain and guard design`.

## Atualizacao Domain 7A - Opt-out domain and guard design

`docs/OPT_OUT_GUARD_DESIGN.md` define opt-out como guardrail separado de consentimento. Um opt-out vigente deve bloquear entrega no mesmo contexto, inclusive quando existir consentimento `granted`; reentrada nao recria consentimento.

O futuro `OptOutGuard` retornara apenas decisao estruturada. Ele nao criara outbox, nao alterara job e nao chamara provider. `DeliveryEligibility` continuara responsavel por combinar opt-out, consentimento, template, canal, ambiente e recipient antes de qualquer entrega.

Proxima etapa recomendada: `Domain 7B - OptOutLog model foundation`.

## Atualizacao Domain 7B - OptOutLog model foundation

`OptOutLog` agora existe como fundacao append-only, com migration `0012_opt_out_log_foundation`. A tabela registra fatos, escopo, origem e timestamps, mas nao executa a precedencia documentada nem produz decisao de delivery.

Ainda nao existem `OptOutService` ou `OptOutGuard`. Scheduler, jobs, outbox, webhook e provider permanecem independentes; nenhum bloqueio automatico foi ativado.

Proxima etapa recomendada: `Domain 7C - OptOutService foundation`.

## Atualizacao Domain 7C - OptOutService foundation

`OptOutService` agora registra e consulta fatos historicos de opt-out e reentrada, com isolamento por workspace e escopo exato. Ele nao interpreta `all` como bloqueio de outro scope e nao produz resultado de elegibilidade.

## Atualizacao Domain 7D - Opt-out compatibility and safety tests

Os safety tests de opt-out confirmam que os fatos historicos nao alteram `ReminderJob`, outbox, scheduler, webhook ou provider. A reentrada nao concede consentimento e `scope="all"` ainda nao cria bloqueio operacional fora do seu proprio escopo.

## Atualizacao Domain 8A - Template approval and Template Guard design

`docs/TEMPLATE_GUARD_DESIGN.md` separa catalogo e decisao de template da entrega. O futuro `TemplateGuard` somente avaliara um registro interno por workspace, canal, provider, idioma, versao, finalidade, ambiente, conta e variaveis; ele nao cria outbox nem chama provider.

Mesmo `internal_status=active` e `provider_status=approved` nao bastarao para entrega. Consentimento, opt-out, Channel Policy, recipient e ambiente ainda serao compostos por `DeliveryEligibility`. Proxima etapa recomendada: `Domain 8B - MessageTemplate model foundation`.

## Atualizacao Domain 8B - MessageTemplate model foundation

`MessageTemplate` agora persiste versoes e o ultimo estado externo conhecido por workspace, canal, provider, idioma, ambiente e conta. O relacionamento e somente com `Workspace`; rules, jobs e outbox continuam sem FK ou integracao com o catalogo.

Persistir `active + approved` nao cria decisao de entrega nem chama provider. Service, `TemplateGuard`, renderer, Channel Policy e Delivery Eligibility continuam pendentes. Proxima etapa recomendada: `Domain 8C - MessageTemplateService foundation`.

## Atualizacao Domain 8C - MessageTemplateService foundation

O catalogo agora possui `MessageTemplateService`, limitado a criar, consultar, versionar e registrar estados conhecidos. A leitura de templates ativos representa somente o status interno; o registro de `approved` pelo provider e auditavel, mas nao consulta provider, nao cria outbox e nao concede permissao de entrega.

`TemplateGuard`, renderer, Channel Policy e Delivery Eligibility continuam sendo as camadas futuras que comporao catalogo, consentimento, opt-out, recipient, ambiente e demais politicas. Nenhuma regra, job, scheduler, webhook ou provider foi integrado nesta sprint. Proxima etapa recomendada: `Domain 8D - Template compatibility and safety tests`.

## Atualizacao Domain 8D - Template compatibility and safety tests

`app/tests/test_message_template_safety.py` confirma que templates, status e versoes sao apenas catalogo. Nenhum deles cria/edita rules, jobs, outbox, consentimento ou opt-out; nenhuma leitura produz side effect; e nenhum valor de catalogo autoriza entrega.

A composicao de guardrails continua pendente: `TemplateGuard` sera a proxima fundacao read-only, seguida futuramente por renderer, Channel Policy e Delivery Eligibility. Proxima etapa recomendada: `Domain 8E - TemplateGuard foundation`.

## Atualizacao Domain 8E - TemplateGuard foundation

`TemplateGuard` agora avalia somente a compatibilidade de um template para contexto explicito. Sua decisao usa identidade, status interno/externo conhecido, freshness, validade, categoria, finalidade e nomes de variaveis; nenhuma avaliacao chama provider ou grava dados.

`eligible` continua insuficiente para entrega: consentimento, opt-out, recipient, Channel Policy e demais controles precisam ser compostos posteriormente por Delivery Eligibility. Nenhum job, rule, outbox, scheduler, webhook ou parser foi integrado. Proxima etapa recomendada: `Domain 8F - TemplateGuard compatibility and safety tests`.

## Atualizacao Domain 8F - TemplateGuard compatibility and safety tests

Os testes de seguranca confirmam que o `TemplateGuard` e somente uma camada de compatibilidade do catalogo. Mesmo `eligible` nao cria outbox, nao altera job/rule, nao chama provider e nao representa autorizacao de entrega; `ineligible` nao cancela artefatos, e `indeterminate` nao vira aprovacao.

Consentimento, opt-out, politica de canal, recipient e demais criterios ainda precisam de guardrails proprios antes da futura Delivery Eligibility. Nao houve integracao operacional nesta etapa. Proxima etapa recomendada: `Domain 9A - OptOutGuard foundation`.

## Atualizacao Domain 9A - OptOutGuard foundation

`OptOutGuard` agora fornece somente a interpretacao read-only de opt-out nos scopes exato e `all`. `blocked` nao cancela jobs nem altera outbox; `not_blocked` nao concede autorizacao de entrega; `indeterminate` nao gera fallback permissivo.

Consentimento, template, recipient, politica de canal e ambiente continuam sendo guardrails independentes para a futura Delivery Eligibility. Nao houve integracao com scheduler, webhook, jobs, outbox ou provider. Proxima etapa recomendada: `Domain 9B - OptOutGuard compatibility and safety tests`.

## Atualizacao Domain 9B - OptOutGuard compatibility and safety tests

Os safety tests confirmam que OptOutGuard apenas informa opt-out vigente em escopos aplicaveis. `blocked` nao cancela job, pausa rule ou altera outbox; `not_blocked` nao permite envio; `indeterminate` nao vira permissao.

Consentimento, template, recipient, channel e ambiente continuam pendentes para a futura Delivery Eligibility. Nenhuma integracao operacional foi criada. Proxima etapa recomendada: `Domain 10A - ConsentGuard foundation`.

## Atualizacao Domain 10A - ConsentGuard foundation

`ConsentGuard` agora interpreta, de forma isolada, o estado de consentimento de uma identidade exata: workspace, contact, channel, destination, consent type e instante. Ele consulta somente `ConsentLogService` e devolve `satisfied`, `not_satisfied` ou `indeterminate` com reason code estavel e resultado minimizado.

Somente `granted` e `satisfied`; revogacao, expiracao e ausencia de historico nao satisfazem. A resolucao de `as_of`, expiracao e empate por revogacao permanece no service. O guard nao combina opt-out, templates, recipient, channel ou ambiente e nao altera jobs/outbox. Uma futura Delivery Eligibility devera compor esses sinais; `satisfied` isoladamente nao permite entrega. Proxima etapa recomendada: `Domain 10B - ConsentGuard compatibility and safety tests`.

## Atualizacao Domain 10B - ConsentGuard compatibility and safety tests

Os safety tests confirmam que ConsentGuard nao transforma uma decisao de consentimento em efeito operacional. Nenhuma decisao cria ou altera logs, rules, jobs ou outbox; o resultado continua minimizado e nao contem destination, historico ou dados sensiveis.

O guard continua independente de OptOutGuard, TemplateGuard, provider e fluxo legado. A futura Delivery Eligibility devera combinar os guardrails de forma explicita; a conclusao desta suite nao autoriza entrega nem producao. Proxima etapa recomendada: `Domain 11A - Channel Policy design`.

## Atualizacao Domain 11A - Channel Policy design

`docs/CHANNEL_POLICY_DESIGN.md` define a futura politica interna de canal como guardrail independente: um workspace podera permitir ou negar um channel para purpose, recipient role e environment explicitos. A ausencia de regra e fail-closed, e a maior especificidade vence antes de `deny` resolver empates.

Uma decisao futura `allowed` sera somente channel-policy-level. Ela nao consulta nem substitui template, consentimento, opt-out, provider, destination ou execucao; Delivery Eligibility permanecera responsavel pela composicao read-only desses sinais. Proxima etapa recomendada: `Domain 11B - ChannelPolicyRule model foundation`.

## Atualizacao Domain 11B - ChannelPolicyRule model foundation

`ChannelPolicyRule` agora existe apenas como fundacao persistente tenant-scoped. Constraints e indices preservam o contexto definido no design, mas nenhuma leitura de politica, precedencia, default deny ou autorizacao foi implementada.

Um registro `allow` continua sendo apenas dado armazenado; nao habilita job, outbox, provider ou envio. Regras repetidas e conflitantes podem coexistir para preservar historico, e o futuro service devera evitar somente duplicatas exatas. ConsentGuard, OptOutGuard e TemplateGuard permanecem separados; a composicao continua reservada para Delivery Eligibility. Proxima etapa recomendada: `Domain 11C - ChannelPolicyService foundation`.

## Atualizacao Domain 11C - ChannelPolicyService foundation

`ChannelPolicyService` agora administra somente dados persistidos. Ele retorna regras candidatas ativas e vigentes, mas conserva todas as combinacoes aplicaveis; a ordem neutra nao e precedencia e nao representa decisao. Uma lista vazia permanece apenas uma lista vazia, sem default deny operacional.

Mesmo uma regra `allow`, `active` e `production` nao habilita entrega; uma regra `deny` nao cancela ou pausa artefatos. O service nao compoe TemplateGuard, ConsentGuard ou OptOutGuard, nao cria outbox e nao chama provider. Delivery Eligibility continua sendo a futura camada de composicao. Proxima etapa recomendada: `Domain 11D - ChannelPolicyService compatibility and safety tests`.

## Atualizacao Domain 11D - ChannelPolicyService compatibility and safety tests

Os safety tests confirmam que a camada de catalogo nao se transforma em guardrail operacional. Allow nao cria permissao de entrega, deny nao executa bloqueio, lista vazia nao grava deny e conflitos continuam retornados sem regra vencedora.

As consultas e updates permanecem isolados de reminders, rules, jobs, outbox, templates, guards e provider. A composicao de sinais e a aplicacao fail-closed permanecem exclusivamente futuras, em Delivery Eligibility e no `ChannelPolicyGuard`. Proxima etapa recomendada: `Domain 11E - ChannelPolicyGuard foundation`.

## Atualizacao Domain 11E - ChannelPolicyGuard foundation

`ChannelPolicyGuard` passou a interpretar, de forma read-only, somente a politica interna de canal. Ele consulta candidatas ativas e vigentes uma unica vez pelo service, aplica default deny sem gravar dados e resolve `exact/exact > exact/all > all/exact > all/all`; deny vence somente em empate do maior nivel.

O resultado minimizado informa `allowed`, `not_allowed` ou `indeterminate` com reason code estavel e ID representativo deterministico. Candidatos inconsistentes nunca viram allow. O guard nao chama TemplateGuard, ConsentGuard ou OptOutGuard, nao altera jobs/outbox e nao chama provider. Mesmo `allowed` nao representa autorizacao de entrega; a composicao continua reservada a Delivery Eligibility. Proxima etapa recomendada: `Domain 11F - ChannelPolicyGuard compatibility and safety tests`.

## Atualizacao Domain 11F - ChannelPolicyGuard safety

Os testes de seguranca confirmam que Channel Policy nao e Delivery Eligibility. As decisoes do guard nao criam reminders, rules, jobs ou outbox, nao alteram consentimento, opt-out ou template, e nao acionam outro guard ou provider. O default deny nao persiste regra, deny nao bloqueia artefatos e allow nao autoriza entrega.

A resolucao permanece deterministica: maior especificidade primeiro, deny somente no empate, menor ID elegivel e estado inconsistente tratado como `indeterminate`. A futura composicao continua responsabilidade exclusiva de Delivery Eligibility. Proxima etapa recomendada: `Domain 12A - Delivery Eligibility design`.

## Atualizacao Domain 12A - Delivery Eligibility design

`docs/DELIVERY_ELIGIBILITY_DESIGN.md` define a composicao futura dos quatro guardrails sem transforma-los em execucao. OptOut, Consent, Channel Policy e Template continuam independentes, read-only e obrigatorios; o componente agregado recebera um contexto canonico e reutilizara o mesmo `evaluated_at` em todos.

Somente a combinacao `not_blocked + satisfied + allowed + eligible` produzira elegibilidade. Bloqueios explicitos prevalecem sobre estados indeterminados na decisao agregada, mas todos os retornos normais serao coletados sem short-circuit para manter diagnostico completo. O resultado sera minimizado e nao criara job, outbox, lock ou chamada de provider. A aplicacao operacional permanece reservada ao futuro Delivery Guard.

A matriz de purpose para consent type e opt-out scope foi formalmente aprovada na Domain 12A.1 e esta registrada em `docs/DELIVERY_ELIGIBILITY_PURPOSE_MAPPING_DECISION.md`. Os pares aprovados sao `appointment_reminder -> reminder/reminder`, `appointment_confirmation -> confirmation/transactional`, `reschedule -> transactional/transactional`, `follow_up` operacional -> `support/transactional` e `marketing_campaign -> marketing/marketing`. `authentication` permanece bloqueado, sem mapeamento aprovado.

A matriz somente deriva subcontextos de consentimento e opt-out; ela nao autoriza entrega nem substitui Channel Policy ou Template Guard. A proxima etapa recomendada e `Domain 12B - DeliveryEligibility foundation`, com GPT-5.6 Sol e Reasoning Extra High.

## Atualizacao Domain 13A - Delivery Guard design

`docs/DELIVERY_GUARD_DESIGN.md` formaliza a fronteira operacional posterior a Delivery Eligibility. O componente oficial sera `DeliveryGuard`, estritamente read-only, com decisions `passed`, `blocked` e `indeterminate`. Ele observa eligibility fresca, job tenant-scoped, status, horario, tentativas, lock/lease, outbox e dimensoes operacionais, mas nao adquire claim, nao cria outbox e nao chama provider.

O mapa futuro fica:

```text
DeliveryEligibilityService
-> DeliveryGuard
-> DeliveryPreparationService transacional
-> OutboundMessage
-> Dispatcher
-> Provider
```

`passed` permite somente tentar a preparacao transacional. A ausencia observada de lock ou outbox nao oferece exclusividade nem idempotencia. O schema atual ainda possui bloqueadores: tentativas opcionais, lock sem expiracao, vinculo job/outbox insuficiente e ausencia de snapshot de environment/destination/route.

Proxima etapa recomendada: `Domain 13A.1 - Delivery preparation schema and binding decision`, documental, antes do core do guard.

## Atualizacao Domain 13A.1 - Delivery preparation schema and binding decision

O novo documento canonico `docs/DELIVERY_PREPARATION_SCHEMA_BINDING_DECISION.md` define a ponte persistente sem atribuir mutacao aos guardrails.

`OutboundMessage.reminder_job_id` sera o vinculo canonico, com no maximo uma outbox por job, workspace tenant-scoped e snapshot de environment, destination, purpose e provider route. O link antigo no job sera apenas compatibilidade read-only durante a transicao.

Claim e lease pertencem a futura preparacao transacional e usam owner, token e expiracao. Delivery Eligibility e Delivery Guard permanecem read-only; o provider continua fora da transacao. Proxima etapa: `Domain 13B - Delivery preparation schema foundation`.

## Atualizacao Domain 13B - Delivery preparation schema foundation

O schema da migration `0015` agora possui o binding tenant-scoped e os campos necessarios para uma futura preparacao. Guardrails continuam read-only: nenhum componente deste dominio adquire lease, incrementa tentativa, grava outbox ou chama provider.

O estado legado de lock permanece representavel apenas para compatibilidade e deve ser tratado como indeterminado. A proxima sprint e `Domain 13C - Delivery preparation schema compatibility and safety tests`.

## Atualizacao Domain 13C - Delivery preparation schema safety

Safety tests confirmaram, em SQLite, cardinalidade 0..1, FK composta tenant-scoped, ausencia de dual-write, relacionamentos ORM explicitos e ciclos fail-closed de migration. Os guardrails permanecem somente leitura e nenhum componente adquiriu lease, incrementou tentativa, criou outbox ou chamou provider.

PostgreSQL continua como gate: os testes opt-in foram implementados, mas nao executados por ausencia de infraestrutura local segura. Resultados SQLite nao autorizam claim multi-worker nem substituem isolamento PostgreSQL.

## Atualizacao Domain 13C.1 - Validacao PostgreSQL

O gate PostgreSQL foi executado em banco descartavel apos corrigir o escaping de percentuais na configuracao programatica do Alembic. Cinco testes passaram duas vezes, sem skips, cobrindo constraints, concorrencia, migration e drift.

Os guardrails continuam read-only. A aprovacao comprova a fundacao persistente, mas nao autoriza mutacao, claim, lease, outbox, scheduler, provider ou producao. A proxima etapa e somente `Domain 13D - Claim and lease service design`.

## Atualizacao Domain 13D - Claim and lease service design

A fronteira futura fica:

```text
prefiltros estruturais
-> claim tenant/environment-scoped
-> eligibility read-only
-> DeliveryGuard read-only
-> preparacao transacional com token ativo
-> outbox unica
-> dispatcher
-> provider
```

`ReminderJobClaimService` somente administra ownership temporario. Ele nao executa guardrail, nao interpreta decisoes, nao cria outbox e nao chama provider. Guardrails bloqueados/indeterminate exigem decisao futura do orquestrador sob token ativo. Producao continua nao autorizada.

## Atualizacao Domain 13E - Fronteira preservada

O ClaimService foi implementado sem importar ou executar OptOut, Consent, Channel Policy, Template, Delivery Eligibility ou DeliveryGuard.

Claim adquirido continua significando apenas ownership temporario. Nenhum resultado de claim autoriza mensagem, cria outbox ou altera os guardrails. Renewal, release e validate operam somente sobre lease tenant/environment-scoped. A composicao de compliance e a futura persistencia protegida por token permanecem fora desta sprint.

Validacao: `65 passed` SQLite, `5 passed` PostgreSQL duas vezes e suite completa PostgreSQL em `1418 passed`. Producao continua nao autorizada.

## Atualizacao Domain 13F - Concorrencia sem bypass de guardrails

Os testes multi-sessao validaram somente ownership. Mesmo sob disputa, reclaim,
renew, release, rollback e batch:

- nenhum OptOut, Consent, Channel Policy, Template ou DeliveryGuard foi chamado;
- nenhum resultado de claim foi interpretado como autorizacao de entrega;
- nenhuma outbox foi criada;
- nenhuma chamada externa ocorreu.

O ownership concorrente esta validado, mas compliance e guardrails permanecem
fora do ClaimService. A composicao sera definida documentalmente na Domain 13G.
Producao continua nao autorizada.

## Atualizacao Domain 13G - Fluxo autoritativo de preparacao

O fluxo futuro consolidado e:

```text
claim e commit
-> row lock e revalidacao de ownership
-> contexto autoritativo
-> DeliveryEligibilityService
-> DeliveryGuard
-> snapshot operacional
-> outbox unica
-> job sent_to_outbox e lease limpa
-> commit
-> dispatch futuro
-> provider
```

Eligibility negativa explicita ou guard bloqueado produz `skipped`, sem outbox,
somente se o token e a lease continuarem validos no update final.
`indeterminate` permanece fail-closed e sem persistencia terminal escondida.

A validacao durante preparation nao e autorizacao eterna de envio. Opt-out,
consentimento, capacidade do provider e kill switch deverao ser revalidados
imediatamente antes da futura chamada externa. Nenhuma chamada externa faz
parte da Transacao B.

## Atualizacao Domain 13H - DeliveryGuard executavel

O fluxo disponivel passa a ser:

```text
DeliveryEligibilityService
-> DeliveryGuard read-only executavel
-> preparation transacional futura
```

O guard consome o resultado estruturado da eligibility, preserva o mesmo
`evaluated_at`, observa job/outbox/lease tenant-scoped e bloqueia production.
Ele nao reexecuta OptOut, Consent, Channel Policy ou Template.

`passed` significa somente que os checks suportados nao encontraram bloqueio ou
incerteza. Nao cria outbox, nao valida ownership atomico e nao autoriza provider.
DestinationGuard, ProviderCapabilityGuard e send-time revalidation continuam
futuros e separados.

## Atualizacao Domain 13I - DeliveryGuard safety validada

O fluxo comprovado agora e:

```text
eligibility validada
-> DeliveryGuard adversarialmente validado
-> preparation transacional futura
```

As matrizes confirmaram que bloqueio explicito vence incerteza e que nenhuma
evidence malformed, stale ou divergente pode virar `passed`. PostgreSQL real
confirmou isolamento tenant, read-only, `READ COMMITTED`, UTC e ausencia de row
locks. Os quatro guards de compliance continuam independentes e nao foram
reexecutados internamente pelo `DeliveryGuard`.

## Atualizacao Domain 13J - Cadeia executavel

```text
claim comprometido
-> eligibility autoritativa
-> DeliveryGuard read-only
-> DeliveryPreparationService
-> outbox persistida
-> dispatcher futuro
```

A cadeia para na outbox. Nao existe provider, HTTP ou envio. Eligibility
negativa e guard blocked finalizam `skipped`; incerteza nunca vira sucesso e
obriga rollback da Transacao B. Revalidacao dinamica no dispatch continua
obrigatoria por causa do TOCTOU residual.

## Atualizacao Domain 13K - Cadeia concorrente validada

```text
claim validado
-> eligibility validada
-> DeliveryGuard validado
-> preparation concorrente validada
-> exatamente uma outbox
-> dispatcher futuro
```

PostgreSQL comprovou row lock, ownership final, rollback integral e
idempotencia sob disputa. A cadeia continua encerrando na outbox; nenhuma
autorizacao de envio ou producao foi adicionada.

## Atualizacao Domain 13L - Cadeia com contexto e snapshot

```text
claim
-> context resolution tenant-scoped
-> eligibility com contexto canonico
-> DeliveryGuard com a mesma evidence
-> snapshot puro e deterministico
-> preparation transacional
-> outbox imutavel
-> send-time revalidation
-> dispatcher futuro
```

O snapshot nao e autorizacao eterna. Opt-out, consent, policy, template/provider
state, destination, capability, kill switch, environment e rate limits devem
ser revalidados antes do envio. Schema gaps bloqueantes devem ser fechados na
Domain 13M antes de qualquer resolver operacional.

## Atualizacao Domain 13M - Schema sem efeito operacional

O schema agora suporta purpose/template/route no job e template snapshot na
outbox. Nenhum binding e preenchido automaticamente, nenhum guard foi alterado
e a cadeia continua parando antes de qualquer provider. Registros sem bundle
completo permanecem fail-closed para a futura resolution. Proxima etapa:
ContextResolver tenant-scoped/read-only; builder, send-time revalidation e
dispatcher continuam posteriores.

## Atualizacao Domain 13N - Resolution sem autorizacao

O ContextResolver concreto apenas materializa contexto autoritativo. Nao
executa eligibility, guards, provider capability, HTTP ou envio. Destination
vem do recipient e Contact e somente cross-check. SnapshotBuilder,
send-time revalidation, DestinationGuard e ProviderCapabilityGuard continuam
obrigatorios antes de dispatcher ou producao.

## Atualizacao Domain 13O - Evidencias consumidas sem reavaliacao

Eligibility e DeliveryGuard sao apenas precondicoes estruturadas do builder.
Reasons completas e summaries nao sao copiadas para a outbox. Resultado
negativo, indeterminado, divergente ou temporalmente incoerente impede o
snapshot. DestinationGuard, ProviderCapabilityGuard e revalidacao no envio
continuam pendentes e nenhuma autorizacao de producao foi criada.

## Atualizacao Domain 13P - Guardrails compostos sem bypass

A factory concreta elimina fallback silencioso para resolver ou builder fake,
mas preserva o construtor injetavel para testes unitarios. A ordem obrigatoria
e resolver, eligibility, DeliveryGuard, builder, outbox e final update.
Short-circuit impede builder/outbox em blocked ou indeterminate.

Mesma Session e mesmo `evaluated_at` foram provados em SQLite e PostgreSQL.
Destination sem recipient nao usa Contact como fallback; template e sempre a
vinculada pelo ID do job; route e sempre o bundle persistido no job. Nao ha
efeito externo, credential, provider client ou producao.

## Atualizacao Domain 13Q - Guardrails de rendering

Rendering usara grammar propria restrita, registry allowlisted e nenhum
acesso por reflection, metadata, expression, loop ou filtro. Required variable
ausente, tipo desconhecido, language divergente, normalization version ausente
ou fingerprint divergente falha fechado sem valores em reason codes.

Provider components serao provider-agnostic; credentials, payload HTTP e
retries permanecem fora. DestinationGuard e ProviderCapabilityGuard sao
fronteiras futuras obrigatorias antes de dispatcher/producao.

## Domain 13V — guardrails validados

O pipeline é determinístico, single-pass e provider-agnostic. Components preservam
ordem e fingerprint; variáveis, canonical JSON, destination, account, route,
credentials e tokens não são persistidos separadamente nem expostos por `repr` ou
erros esperados. Testes locais e PostgreSQL cobrem rollback, concorrência,
tenant/ownership e ausência de efeitos externos.
