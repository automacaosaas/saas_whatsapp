# TECHNICAL_BACKLOG

## Inbound A3 — Inbound processing claim design

Concluído no design:

1. `InboundEvent` como unidade canônica de claim;
2. identity scoped com owner, token, lease e fence monotônico;
3. database time e `FOR UPDATE SKIP LOCKED` como contratos PostgreSQL;
4. acquire, batch, renew, validate, release e finalizações fenced;
5. retries versionados, max attempts, backoff, poison event e dead-letter;
6. crash recovery, reclaim, stale worker e ordering fora de ordem;
7. idempotency keys persistentes para efeitos futuros;
8. caller como único responsável por commit/rollback;
9. observabilidade sem payload, sender, telefone, token ou PII;
10. schema gap bloqueador classificado explicitamente.

Decisão: `0019` não possui owner/token/locked-at/expires-at/fence e não suporta
um service seguro. Nenhuma migration foi criada nesta sprint.

Próximos passos inbound:

1. Inbound A4 — processing claim schema foundation;
2. Inbound A5 — InboundProcessingClaimService foundation;
3. Inbound A6 — PostgreSQL concurrency and safety;
4. Inbound A7 — endpoint authenticity/account-resolution design.

Domain 14L permanece uma sprint outbound independente e não iniciada.

## Inbound A2 — Inbound persistence services foundation

Concluído:

1. `InboundEventPersistenceService` tenant/environment-scoped;
2. `InboundMessagePersistenceService` com associação composta ao evento;
3. requests/results imutáveis e sanitizados;
4. resultado determinístico `created` ou `existing`;
5. conflitos de identidade e visibilidade com reason codes estáveis;
6. deduplicação apoiada por unique constraints e reconciliação canônica;
7. `no_autoflush`, savepoint local e zero commit/rollback pelo service;
8. rollback integral de evento e mensagem;
9. concorrência real PostgreSQL para evento, mensagem e payload divergente;
10. zero migration, webhook, Inbox, notificação, IA, provider ou envio.

Validação: testes direcionados `16 passed` SQLite e `5 passed` PostgreSQL;
suíte normal `2575 passed, 144 skipped`; PostgreSQL `2719 passed, 0 skipped`;
Alembic `0019`.

Próximos passos inbound:

1. Inbound A3 — processing claim design;
2. Inbound A4 — processing claim schema foundation;
3. Inbound A5 — processing claim service foundation;
4. Inbound A6 — PostgreSQL concurrency/safety;
5. endpoint somente após persistência e processing lifecycle.

Domain 14L permanece uma sprint outbound independente e não iniciada.

## Inbound A1 — Inbound event and message schema foundation

Concluído:

1. model e tabela `InboundEvent`;
2. model e tabela `InboundMessage`;
3. migration reversível `0019_inbound_event_message_schema_foundation`;
4. deduplicação por identidade externa confiável;
5. FK composta tenant/environment/provider-account scoped;
6. processing states e bundles fail-closed;
7. ausência explícita de read/attended state;
8. compatibilidade legada sem backfill;
9. testes SQLite e PostgreSQL, inclusive concorrência de deduplicação;
10. zero webhook, service, Inbox, IA, provider ou tráfego real.

Validação: `2559 passed, 139 skipped`; PostgreSQL
`2698 passed, 0 skipped`; Alembic `0019`.

Próximos passos inbound:

1. Inbound A2 — persistence services database-only;
2. Inbound A3 — processing claim design;
3. Inbound A4 — processing claim schema foundation;
4. Inbound A5/A6 — service e PostgreSQL concurrency/safety;
5. Inbound A7 — endpoint authenticity/account-resolution design.

Domain 14L permanece uma sprint outbound independente e não iniciada.

## Domain 14K.1 — Inbound Messaging, Notifications & Configurable AI Flows Design

Concluído no design:

1. durable inbound event/message e deduplicação tenant-scoped;
2. Conversation, participants, read cursor, assignments e history;
3. Inbox com leitura, resposta, resolução e encerramento separados;
4. notification intent/delivery/ack/escalation e SLA versionado;
5. Department, BusinessService e FlowRouter determinístico;
6. modos 0–3 com default humano e capabilities allowlisted;
7. ownership/generation fencing no handoff humano/IA;
8. AI Orchestrator separado do Workflow Engine;
9. contratos financeiros/fiscais baseados em fontes autoritativas;
10. integração obrigatória com o pipeline outbound oficial;
11. schema gaps classificados e roadmap A–I criado;
12. zero migration, model, service, test, provider ou tráfego real.

Validação: suíte normal `2534 passed, 133 skipped`; PostgreSQL
`2667 passed, 0 skipped`; Alembic `0018`.

Próximas trilhas independentes:

1. Domain 14L — provider invocation boundary PostgreSQL concurrency and safety;
2. Inbound A1 — inbound event and message schema foundation;
3. Inbound A2/A3 — services database-only e concurrency safety;
4. Conversations/Inbox somente após foundation inbound;
5. IA e integrações sensíveis somente após policies, handoff e Workflow Engine.

Domain 14L permanece em espera apenas durante o planejamento 14K.1; não foi
cancelada nem bloqueada pelos gaps inbound.

## Domain 14K — Provider invocation boundary foundation

Concluído:

1. mesma claim/attempt no fence final;
2. validação owner/token/lease/environment;
3. decisão obrigatoriamente `passed` e fresca;
4. CAS estrito `not_started -> in_flight`;
5. `provider_invoked_at` como reserva local pré-rede;
6. rollback controlado pelo caller;
7. blocked/indeterminate/stale/expired fail-closed;
8. chamada repetida e outcomes incompatíveis bloqueados;
9. vencedor único PostgreSQL direcionado;
10. zero migration, adapter, HTTP, provider ou envio.

Validação: `25 passed` no contrato unitário; `3 passed` no PostgreSQL
direcionado; suíte normal `2534 passed, 133 skipped`; PostgreSQL completo
`2667 passed, 0 skipped`; Alembic `0018`.

Próxima sequência:

1. Domain 14L — provider invocation boundary PostgreSQL concurrency and safety;
2. ProviderOutcomeRecorder foundation;
3. operational dispatch integration safety;
4. somente depois, provider adapter design.

## Domain 14J — OperationalDispatchClaimService PostgreSQL concurrency and safety

Concluído:

1. disputa concorrente com um único owner;
2. `FOR UPDATE SKIP LOCKED` real;
3. batches concorrentes sem interseção;
4. reclaim somente de `active/not_started` com lease expirada;
5. stale token após reclaim;
6. renew/release concorrentes por fence exato;
7. rollback de acquire e reclaim;
8. isolamento workspace/environment e database time;
9. estados incompatíveis fail-closed;
10. zero `in_flight`, migration, provider, HTTP ou envio.

Validação: `24 passed` direcionados locais; `8 passed` direcionados PostgreSQL;
suíte normal `2509 passed, 130 skipped`; PostgreSQL `2639 passed, 0 skipped`;
Alembic `0018`.

Próxima sequência:

1. Domain 14K — provider invocation boundary foundation;
2. ProviderOutcomeRecorder foundation;
3. operational dispatch integration safety;
4. somente depois, provider adapter design.

## Domain 14I — OperationalDispatchClaimService foundation

Concluído:

1. acquire tenant/environment-scoped;
2. validate read-only e fail-closed;
3. renew e release por CAS fenced;
4. owner/token/lease e IDs operacionais explícitos;
5. `FOR UPDATE SKIP LOCKED` em PostgreSQL;
6. active com lease futura, lost, in-flight e unknown sem reclaim;
7. caller-controlled commit/rollback;
8. DTOs frozen e PII-safe;
9. zero migration, provider, HTTP, dispatcher ou envio.

Validação: `23 passed` direcionados; suíte normal `2508 passed, 125 skipped`;
PostgreSQL `2633 passed, 0 skipped`; Alembic `0018`.

Próxima sequência:

1. Domain 14J — OperationalDispatchClaimService PostgreSQL concurrency and safety;
2. ProviderInvocationBoundaryService foundation;
3. ProviderOutcomeRecorder foundation;
4. operational dispatch integration safety;
5. somente depois, provider adapter design.

## Domain 14H — Operational dispatch claim and provider invocation boundary design

Concluído:

1. lifecycle do operational dispatch claim;
2. aquisição antes da revalidation e reuse da mesma attempt;
3. último CAS `not_started -> in_flight` com commit pré-HTTP;
4. provider adapter isolado do banco e sem política de retry;
5. recorder pós-invocação para accepted/rejected/unknown;
6. crash matrix e lease expirada durante provider call;
7. múltiplos workers, callbacks tardios e reconciliation futura;
8. state machine, transições proibidas, reason codes e PII safety;
9. schema gap bloqueador classificado como não;
10. zero migration, código, teste, provider, HTTP ou produção.

Baseline: `2485 passed, 122 skipped`; PostgreSQL `2607 passed, 0 skipped`;
Alembic `0018_send_time_dispatch_claim_decision_schema_foundation (head)`.

Próxima sequência:

1. Domain 14I — `OperationalDispatchClaimService foundation`;
2. Domain 14J — `ProviderInvocationBoundaryService foundation`;
3. Domain 14K — `ProviderOutcomeRecorder foundation`;
4. Domain 14L — operational dispatch integration safety;
5. somente depois, provider adapter design.

## Domain 14G — Send-time revalidation integration safety

Concluído:

1. composição explícita dos loaders reais com o recorder fenced;
2. contexto/tempo/attempt únicos em todo o pipeline;
3. decisão persistida somente sob ownership/token/lease válidos;
4. gate final read-only com row lock PostgreSQL;
5. recusa de stale token, lease expirada e decisão vencida;
6. recusa de outbox terminal e outcomes `in_flight/unknown`;
7. rollback integral, concorrência e TOCTOU testados;
8. PII e provider bindings fora dos DTOs públicos;
9. zero migration, provider, HTTP, dispatcher ou produção.

Validação: `2485 passed, 122 skipped`; PostgreSQL `2607 passed, 0 skipped`;
Alembic `0018_send_time_dispatch_claim_decision_schema_foundation (head)`.

Próxima sequência recomendada:

1. Domain 14H — operational dispatch claim and provider invocation boundary design;
2. foundation do claim/transição operacional fenced;
3. somente depois, provider adapter e HTTP sob autorização separada.

## Domain 14F — SendTimeRevalidationService foundation

Concluído:

1. avaliação pura de compliance, DestinationGuard SEND e ProviderCapabilityGuard SEND;
2. precedência `blocked > indeterminate > passed` e reason ordering estável;
3. resultado frozen com freshness mínima e auditoria sanitizada;
4. row lock da attempt em PostgreSQL;
5. validação tenant-scoped de owner, token, attempt identity, lease e outbox;
6. update final compare-and-set com todos os predicados de fence;
7. proteção contra overwrite, stale worker e provider já iniciado;
8. commit/rollback controlados pelo caller;
9. zero migration, provider, HTTP, dispatcher ou produção.

Validação: `2474 passed, 118 skipped`; PostgreSQL `2592 passed, 0 skipped`;
Alembic `0018_send_time_dispatch_claim_decision_schema_foundation (head)`.

Próxima sequência:

1. Domain 14G — Send-time revalidation integration safety;
2. design dos loaders/orquestração operacional de dispatch claim;
3. somente depois, provider adapter e HTTP sob autorização separada.

## Domain 14E — Send-time evidence loaders foundation

Concluído:

1. loader de compliance atual;
2. loader de destination policy atual;
3. loader de provider capability/readiness atual;
4. bundle composto frozen com precedência e menor `valid_until`;
5. source ports injetadas e chamadas sob `Session.no_autoflush`;
6. isolamento por workspace/environment/outbox/dispatch attempt;
7. TTLs distintos para compliance, destination, capability, switches e rate;
8. PII/provider references fora de `repr`, errors e reasons;
9. nenhuma mutation, migration, provider, HTTP ou produção.

Validação: `2455 passed, 114 skipped`; PostgreSQL `2569 passed, 0 skipped`;
Alembic `0018_send_time_dispatch_claim_decision_schema_foundation (head)`.

Próxima sequência:

1. Domain 14F — `SendTimeRevalidationService foundation`;
2. Domain 14G — Send-time revalidation integration safety;
3. somente depois, design de dispatcher e provider adapter.

## Domain 14D — Send-time dispatch claim and decision schema foundation

Concluído:

1. model histórico `OutboundDispatchAttempt`;
2. migration 0018 reversível e sem backfill semântico;
3. ownership/token/lease próprios de dispatch;
4. attempt e provider request identities únicas;
5. decisão send-time sanitizada com freshness;
6. provider outcomes conhecidos, em voo e ambíguos;
7. exclusão de segundo claim quando existe attempt `active` ou `lost`;
8. tenant FK composta, constraints e índices SQLite/PostgreSQL;
9. compatibilidade legada nullable/fail-closed;
10. zero service, dispatcher, provider, HTTP ou produção.

Próxima sequência:

1. Domain 14E — Send-time evidence loaders foundation;
2. Domain 14F — SendTimeRevalidationService foundation;
3. Domain 14G — Send-time revalidation integration safety;
4. somente depois, design de dispatcher e provider adapter.

## Domain 14C — Send-time revalidation design

Concluído no design:

1. API e DTOs frozen da revalidação;
2. ordem compliance -> destination -> provider;
3. reason codes e `blocked > indeterminate > passed`;
4. freshness, cache, invalidation e decision expiry;
5. claim/lease, fences, transações e TOCTOU residual;
6. retry, backoff e provider outcome unknown;
7. PII/masking e observabilidade sanitizada;
8. schema gap bloqueador classificado.

Próxima sequência:

1. Domain 14D — Send-time dispatch claim and decision schema foundation;
2. Domain 14E — Send-time evidence loaders foundation;
3. Domain 14F — SendTimeRevalidationService foundation;
4. Domain 14G — Send-time revalidation integration safety;
5. somente depois, dispatcher e provider adapter.

## Domain 14B — Preparation evidence loaders foundation

Concluído:

1. source ports explícitas e DTOs frozen para os dois domínios de evidence;
2. loaders read-only, tenant/environment-scoped e fail-closed;
3. `no_autoflush` e detecção de mudança da unit of work;
4. binding, version, availability e freshness validados sem defaults;
5. resolver composto compatível com o preparation pipeline existente;
6. PII/references fora de repr e errors;
7. cobertura SQLite e PostgreSQL real;
8. zero migration, provider, HTTP, dispatcher ou produção.

Próxima sequência:

1. Domain 14C — Send-time revalidation design;
2. Domain 14D — Send-time evidence loaders foundation;
3. somente depois, design e foundation de dispatcher.

## Domain 14A — Guard evidence loaders design

Concluído no design:

1. contratos de destination policy, provider capability e send-time compliance;
2. sources of truth separadas em banco, configuração e estado operacional;
3. tenant/environment isolation e DTOs sem credentials;
4. cache, TTL, freshness, invalidação e indisponibilidade fail-closed;
5. preparation sem provider network ou HTTP;
6. estado volátil obrigatoriamente revalidado no send-time;
7. `blocked > indeterminate > passed` e reason codes sanitizados;
8. schema gap bloqueador classificado como não.

Próxima sequência:

1. Domain 14B — Preparation evidence loaders foundation;
2. Domain 14C — Send-time revalidation design;
3. Domain 14D — Send-time evidence loaders foundation;
4. design de dispatcher somente após esses gates.

## Domain 13Z — Guard integration safety

Concluído:

1. integração ordenada dos guards no preparation;
2. bundle de evidências frozen e resolver obrigatório;
3. bloqueio antes de rendering/PII/snapshot/outbox;
4. validação de scope, phase, IDs e relógio único;
5. rollback integral para indeterminate e dependência inválida;
6. separação explícita entre preparation e futura autorização send-time.

Próxima sequência recomendada:

1. Domain 14A — Guard evidence loaders design;
2. foundation dos loaders tenant-scoped com cache/freshness explícitos;
3. design e safety da orquestração send-time;
4. dispatcher/provider somente após gates próprios.

## Domain 13Y — ProviderCapabilityGuard foundation

Concluído:

1. service puro com API `evaluate(context, evaluated_at)`;
2. DTOs/resultados frozen, determinísticos e sanitizados;
3. catálogo Meta/WhatsApp/template/language/rendering/components v1;
4. capability/readiness evidence tenant-scoped e versionada;
5. freshness própria para capability, switches/features e rate;
6. bindings context/snapshot/outbox imutáveis e sem fallback;
7. testes de contrato e safety, sem integração ou migration.

Pendente:

1. Domain 13Z: integração de DestinationGuard e ProviderCapabilityGuard em preparation;
2. loaders/resolvers tenant-scoped das evidências;
3. contrato posterior de send-time compliance/dispatch;
4. provider adapter, HTTP e produção somente após gates próprios.

## Domain 13X — DestinationGuard foundation

Concluído:

1. service puro com API `evaluate(context, evaluated_at)`;
2. DTOs e resultados frozen, determinísticos e sanitizados;
3. E.164/normalization version/channel/environment fail-closed;
4. policy evidence tenant-scoped com region e test/real numbers;
5. freshness distinta para preparation e send;
6. mismatch recipient/snapshot/outbox sem reparo;
7. testes de contrato e safety, sem integração ou migration.

Pendente:

1. Domain 13Y: ProviderCapabilityGuard foundation;
2. Domain 13Z: integração dos guards em preparation;
3. contrato/implementação posterior de send-time compliance e dispatcher;
4. provider adapter, HTTP e produção somente após gates específicos.

## Domain 13W — Destination and provider capability guards design

Concluído no design:

1. contratos conceituais `evaluate(context, evaluated_at)`;
2. decisões `passed`, `blocked` e `indeterminate` com precedência fail-closed;
3. source of truth, normalização E.164 v1, environment e test numbers;
4. provider/account/route/template/components e readiness;
5. freshness distinta entre preparation-time e send-time;
6. PII/masking e reason codes sanitizados;
7. schema gap bloqueador classificado como não.

Próxima sequência:

1. Domain 13X: DestinationGuard foundation;
2. Domain 13Y: ProviderCapabilityGuard foundation;
3. Domain 13Z: Guard integration safety;
4. contrato próprio de send-time compliance/dispatch;
5. dispatcher, adapter/HTTP e produção somente após gates posteriores.

## Sprint 1 â€” Estabilizar fluxo de texto

**Objetivo:**  
Reduzir riscos operacionais do fluxo atual sem mudar a arquitetura principal.

**Arquivos envolvidos:**  
`app/main.py`, `app/core/database.py`, `alembic/env.py`, `alembic/versions/0001_initial.py`, `docker-compose.yml`, `README.md`, futuro `.gitignore`

**Tarefas:**  
- garantir que o workspace esteja sob versionamento Git funcional;  
- definir estratÃ©gia Ãºnica de schema local: `create_all` temporÃ¡rio ou Alembic como fonte principal;  
- remover dependÃªncia de artefatos locais do workspace (`app.db`, `.venv`, `.pytest_cache`);  
- padronizar bootstrap local e bootstrap com Docker;  
- documentar smoke test oficial para health e webhook;  
- revisar logs mÃ­nimos do fluxo inbound/outbound.

**CritÃ©rios de aceite:**  
- projeto sobe em mÃ¡quina limpa seguindo o README;  
- fluxo de texto continua funcionando em modo mock;  
- banco local Ã© criado de forma previsÃ­vel;  
- nÃ£o depende de arquivos locais jÃ¡ existentes no diretÃ³rio.

**Testes necessÃ¡rios:**  
- `pytest -q`;  
- subir a API localmente;  
- `GET /health`;  
- `GET /webhook` com token vÃ¡lido;  
- `POST /webhook` com mensagem de texto simulada.

## Sprint 2 â€” Melhorar parser de compromissos

**Objetivo:**  
Ampliar a cobertura do parser mantendo a implementaÃ§Ã£o baseada em regras.

**Arquivos envolvidos:**  
`app/services/parser_service.py`, `app/utils/datetime_utils.py`, `app/tests/test_parser_service.py`, possivelmente `app/tests/test_api_integration.py`

**Tarefas:**  
- suportar mais variaÃ§Ãµes comuns de portuguÃªs;  
- separar melhor casos de â€œfalta dataâ€ vs â€œfalta horaâ€;  
- melhorar extraÃ§Ã£o da descriÃ§Ã£o em frases maiores;  
- reduzir falso positivo em datas relativas e horÃ¡rios;  
- expandir a suÃ­te de testes do parser.

**CritÃ©rios de aceite:**  
- parser entende mais exemplos reais sem quebrar os jÃ¡ existentes;  
- mensagens incompletas geram pergunta coerente;  
- confianÃ§a e intenÃ§Ã£o permanecem consistentes.

**Testes necessÃ¡rios:**  
- testes unitÃ¡rios do parser para frases curtas e longas;  
- smoke test do webhook com mensagens variadas;  
- regressÃ£o dos cenÃ¡rios jÃ¡ cobertos.

## Sprint 3 â€” ConfirmaÃ§Ã£o antes de salvar

**Objetivo:**  
Adicionar confirmaÃ§Ã£o explÃ­cita antes de persistir lembretes ambÃ­guos ou de baixa confianÃ§a.

**Arquivos envolvidos:**  
`app/api/webhook.py`, `app/services/parser_service.py`, `app/services/reminder_service.py`, `app/models/message_log.py`, possivelmente novo mecanismo leve de estado conversacional

**Tarefas:**  
- definir o que Ã© â€œambÃ­guoâ€ no MVP;  
- criar estratÃ©gia mÃ­nima para guardar contexto pendente;  
- enviar pergunta de confirmaÃ§Ã£o antes de salvar;  
- tratar resposta do usuÃ¡rio como continuaÃ§Ã£o do fluxo;  
- documentar casos suportados e nÃ£o suportados.

**CritÃ©rios de aceite:**  
- mensagens ambÃ­guas nÃ£o sÃ£o salvas imediatamente;  
- o usuÃ¡rio consegue confirmar ou complementar o lembrete;  
- mensagens claras continuam sendo salvas sem regressÃ£o.

**Testes necessÃ¡rios:**  
- teste de integraÃ§Ã£o com dois turnos;  
- teste de nÃ£o criaÃ§Ã£o quando a confirmaÃ§Ã£o nÃ£o chega;  
- regressÃ£o do fluxo atual de texto.

## Sprint 4 â€” Listar e cancelar lembretes

**Objetivo:**  
Cobrir intents jÃ¡ previstas no parser para consulta e cancelamento.

**Arquivos envolvidos:**  
`app/api/webhook.py`, `app/services/parser_service.py`, `app/services/reminder_service.py`, `app/repositories/reminder_repository.py`, `app/tests/test_api_integration.py`

**Tarefas:**  
- implementar listagem dos lembretes ativos do usuÃ¡rio;  
- implementar cancelamento simples por id, Ã­ndice ou texto guiado;  
- ajustar respostas do bot para esses fluxos;  
- registrar logs outbound desses comandos;  
- definir como identificar o lembrete alvo.

**CritÃ©rios de aceite:**  
- `listar lembretes` retorna itens Ãºteis ao usuÃ¡rio;  
- `cancelar` nÃ£o cria novos lembretes por engano;  
- lembrete cancelado nÃ£o Ã© mais enviado pelo scheduler.

**Testes necessÃ¡rios:**  
- teste de listagem com 0, 1 e vÃ¡rios lembretes;  
- teste de cancelamento;  
- teste do scheduler ignorando lembrete cancelado.

## Sprint 5 â€” Suporte a Ã¡udio

**Objetivo:**  
Trocar o placeholder de Ã¡udio por um fluxo mÃ­nimo funcional.

**Arquivos envolvidos:**  
`app/services/media_service.py`, `app/api/webhook.py`, `app/services/whatsapp_service.py`, novos testes de mÃ­dia

**Tarefas:**  
- receber mensagens `audio` no webhook;  
- baixar ou resolver a mÃ­dia recebida;  
- transcrever Ã¡udio com serviÃ§o definido;  
- reaproveitar o parser de texto sobre a transcriÃ§Ã£o;  
- registrar limites, falhas e mensagens de fallback.

**CritÃ©rios de aceite:**  
- Ã¡udio simples vira texto e entra no fluxo atual;  
- falhas de transcriÃ§Ã£o retornam resposta compreensÃ­vel;  
- o fluxo de texto existente continua intacto.

**Testes necessÃ¡rios:**  
- testes unitÃ¡rios do `MediaService`;  
- teste de integraÃ§Ã£o com payload simulado de Ã¡udio;  
- teste de fallback quando a transcriÃ§Ã£o falhar.

## Sprint 6 â€” Suporte a imagem/OCR

**Objetivo:**  
Adicionar leitura de texto em imagens como entrada alternativa do lembrete.

**Arquivos envolvidos:**  
`app/services/media_service.py`, `app/api/webhook.py`, `app/services/parser_service.py`, novos testes de OCR

**Tarefas:**  
- receber mensagens `image` no webhook;  
- baixar ou resolver a imagem;  
- extrair texto com OCR;  
- enviar o texto extraÃ­do para o parser;  
- tratar imagens sem texto Ãºtil.

**CritÃ©rios de aceite:**  
- imagem com texto simples entra no fluxo de lembrete;  
- imagem sem texto nÃ£o quebra o webhook;  
- o bot responde de forma clara quando nÃ£o conseguir interpretar.

**Testes necessÃ¡rios:**  
- testes unitÃ¡rios do OCR mock/adapter;  
- teste de integraÃ§Ã£o com payload simulado de imagem;  
- regressÃ£o do fluxo de texto e Ã¡udio.

## Sprint 7 â€” ProduÃ§Ã£o e WhatsApp real

**Objetivo:**  
Preparar o MVP para uso controlado com Cloud API real e ambiente de produÃ§Ã£o.

**Arquivos envolvidos:**  
`app/services/whatsapp_service.py`, `app/api/webhook.py`, `app/core/config.py`, `docker-compose.yml`, `Dockerfile`, `README.md`, infraestrutura de deploy

**Tarefas:**  
- validar assinatura do webhook da Meta;  
- revisar variÃ¡veis de ambiente e segredos;  
- preparar banco PostgreSQL de produÃ§Ã£o;  
- decidir estratÃ©gia do scheduler em ambiente com mÃºltiplas instÃ¢ncias;  
- validar envio real com nÃºmero de teste da Meta;  
- definir logging, monitoramento e polÃ­tica de retries.

**CritÃ©rios de aceite:**  
- webhook real validado na Meta;  
- envio real de mensagem funcionando em sandbox/produÃ§Ã£o controlada;  
- banco e deploy documentados;  
- riscos principais de operaÃ§Ã£o mapeados.

**Testes necessÃ¡rios:**  
- smoke test com Cloud API real;  
- teste de deploy em ambiente controlado;  
- regressÃ£o automatizada do fluxo mock;  
- checklist manual de observabilidade e LGPD.

## Sprint 2.1 — Melhorar parser para linguagem natural brasileira

**Objetivo:**  
Expandir o parser com base no catálogo real de frases para suportar expressões comuns do português brasileiro.

**Arquivos envolvidos:**  
`app/services/parser_service.py`, `app/tests/fixtures/reminder_phrases.json`, `app/tests/test_parser_phrase_catalog.py`, `docs/USER_PHRASES_CATALOG.md`

**Tarefas:**  
- suportar expressões como `amanhã cedo`, `hoje à noite`, `mais tarde` e `depois do almoço`;  
- tratar melhor descrições iniciadas por `me lembra`, `preciso`, `tenho` e frases sem verbo padrão;  
- revisar falso positivo em frases que parecem lembrete mas ainda dependem de contexto;  
- promover casos `supported_now: false` para `supported_now: true` conforme forem cobertos.

**Critérios de aceite:**  
- parser entende mais frases do catálogo sem regressão dos casos já estáveis;  
- os testes da fixture aumentam a cobertura dos casos `supported_now: true`;  
- não surgem falsos positivos graves em cancelamento, listagem ou recorrência.

**Testes necessários:**  
- `test_parser_phrase_catalog.py`;  
- regressão de `test_parser_service.py`;  
- smoke test do webhook com frases variadas.

## Sprint 2.2 — Confirmação antes de salvar

**Objetivo:**  
Pedir confirmação quando o parser identificar um possível lembrete com dados incompletos ou ambíguos.

**Arquivos envolvidos:**  
`app/api/webhook.py`, `app/services/parser_service.py`, `app/services/reminder_service.py`, possível mecanismo leve de contexto conversacional, `docs/USER_PHRASES_CATALOG.md`

**Tarefas:**  
- definir limiar mínimo para salvar automaticamente vs pedir confirmação;  
- separar casos `falta horário`, `falta data` e `descrição ambígua`;  
- evitar salvar frases como `me lembra disso amanhã` sem confirmação extra;  
- documentar mensagens esperadas do bot.

**Critérios de aceite:**  
- casos ambíguos não viram lembrete imediatamente;  
- casos claros continuam passando direto;  
- a experiência do usuário fica previsível e auditável.

**Testes necessários:**  
- testes de integração com resposta de confirmação;  
- regressão dos cenários já cobertos;  
- validação de não criação indevida.

## Sprint 2.3 — Fluxo de múltiplos turnos

**Objetivo:**  
Permitir que o usuário complete o lembrete em mais de uma mensagem.

**Arquivos envolvidos:**  
`app/api/webhook.py`, `app/models/message_log.py`, possível estado conversacional, `app/services/parser_service.py`, `app/tests/test_api_integration.py`

**Tarefas:**  
- guardar contexto pendente por usuário;  
- permitir respostas como `às 9h` ou `amanhã` após uma pergunta do bot;  
- definir validade e limpeza do contexto;  
- registrar o fluxo para observabilidade.

**Critérios de aceite:**  
- o usuário consegue completar um lembrete em 2 ou mais turnos;  
- o sistema não mistura contexto entre mensagens diferentes;  
- o webhook continua idempotente e consistente.

**Testes necessários:**  
- testes de integração com dois turnos e três turnos;  
- regressão do fluxo atual de uma mensagem;  
- cobertura de timeout/expiração de contexto, se implementado.


## Sprint 2.3.1 - Robustecer complemento multi-turno

**Objetivo:**  
Aprimorar o fluxo novo de complemento sem ampliar escopo funcional.

**Arquivos envolvidos:**  
`app/services/parser_service.py`, `app/services/reminder_service.py`, `app/api/webhook.py`, `app/tests/test_api_integration.py`

**Tarefas:**  
- reduzir ambiguidades entre complemento e novo lembrete;  
- revisar expiracao e mensagens de ajuda;  
- ampliar cobertura de respostas curtas fora do catalogo principal.

**Criterios de aceite:**  
- complemento continua estavel em dois e tres turnos;  
- duplicatas continuam ignoradas;  
- respostas fora do fluxo nao criam lembretes indevidos com frequencia alta.

**Testes necessarios:**  
- `pytest -q`;  
- regressao dos cenarios multi-turno;  
- casos de expiracao e duplicidade.


## Sprint 2.5 - Cancelar lembretes

**Objetivo:**  
Permitir que o usuario cancele lembretes definitivos ja salvos pelo WhatsApp.

**Arquivos envolvidos:**  
`app/services/parser_service.py`, `app/services/reminder_service.py`, `app/repositories/reminder_repository.py`, `app/api/webhook.py`, `app/tests/test_api_integration.py`

**Tarefas:**  
- detectar intencao de cancelamento;  
- decidir como identificar o lembrete alvo sem expor IDs tecnicos;  
- cancelar apenas lembretes `scheduled`;  
- manter logs outbound e idempotencia do webhook.

**Criterios de aceite:**  
- usuario consegue cancelar um lembrete futuro salvo;  
- lembrete cancelado nao aparece mais na listagem nem no scheduler;  
- fluxos de criacao e confirmacao nao quebram.

**Testes necessarios:**  
- cancelamento com 1 lembrete;  
- cancelamento com varios lembretes;  
- regressao de criacao, confirmacao e listagem.


## Sprint 2.6 - Cancelamento por linguagem natural

**Objetivo:**  
Permitir cancelar lembretes sem depender apenas do numero da ultima listagem.

**Arquivos envolvidos:**  
`app/services/parser_service.py`, `app/services/reminder_service.py`, `app/repositories/reminder_repository.py`, `app/api/webhook.py`, `app/tests/test_api_integration.py`

**Tarefas:**  
- reconhecer descricoes como `cancela o remedio`;  
- definir estrategia para desambiguar varios lembretes parecidos;  
- manter seguranca por usuario e por status.

**Criterios de aceite:**  
- usuario consegue cancelar por texto quando houver alvo unico;  
- casos ambiguos pedem esclarecimento;  
- listagem e cancelamento numerado continuam funcionando.

**Testes necessarios:**  
- cancelamento por descricao unica;  
- cancelamento ambiguo;  
- regressao de criacao, listagem e cancelamento por numero.

## Roadmap Voice / Lembretes por ligacao

## Voice 0 - Roadmap e validacao conceitual

**Objetivo:** documentar canais, riscos e decisoes.  
**Status:** esta sprint.

## Voice 1 - Modelagem de canal de entrega

**Objetivo:** adicionar futuramente um campo como `delivery_channel`, sem integrar provedor real.

**Possiveis valores:**

- `whatsapp_message`
- `phone_call`
- `whatsapp_call`
- `message_and_call`

## Voice 2 - Mock de ligacao

**Objetivo:** simular chamada no scheduler sem provedor real.

## Voice 3 - Escolha de canal pelo usuario

**Objetivo:** parser entender frases como `me lembre por ligacao`, `me liga amanha as 8h` e `me avisa por mensagem e ligacao`.

## Voice 4 - Avaliacao de provedores

**Objetivo:** comparar WhatsApp Business Calling API, Twilio Voice e provedores brasileiros.

**Criterios:**

- custo;
- disponibilidade no Brasil;
- chamadas outbound;
- status callbacks;
- gravacao ou nao;
- privacidade;
- complexidade;
- compatibilidade com WhatsApp.

## Voice 5 - Integracao real com provedor escolhido

**Objetivo:** criar um `CallService` real depois de validar custos, permissoes e regras.

## Voice 6 - Fallback e retry de chamadas

**Objetivo:** se a chamada falhar, enviar mensagem WhatsApp como backup.

## Voice 7 - Preferencias do usuario

**Objetivo:** permitir canal padrao por usuario:

- so mensagem;
- so ligacao;
- mensagem e ligacao.

## Sprint 2.7 - Desambiguacao de cancelamento natural

**Objetivo:** melhorar a experiencia quando o usuario pede cancelamento por texto e existem varios lembretes parecidos.

**Arquivos envolvidos:**  
`app/services/parser_service.py`, `app/services/reminder_service.py`, `app/api/webhook.py`, `app/tests/test_api_integration.py`

**Tarefas:**  
- pedir esclarecimento guiado quando houver mais de 1 match natural;  
- avaliar heuristicas simples por data e horario;  
- manter cancelamento por numero como fallback seguro.

**Criterios de aceite:**  
- casos ambiguos continuam sem cancelamento indevido;  
- o usuario recebe orientacao mais objetiva para concluir o cancelamento.

**Testes necessarios:**  
- ambiguo com dois lembretes parecidos;  
- esclarecimento seguido de cancelamento correto;  
- regressao do cancelamento por numero.

## Sprint 2.8 - Cancelamento natural por data e horario

**Objetivo:** melhorar a desambiguacao de cancelamento natural usando pistas simples como data e horario, sem fuzzy matching avancado.

**Arquivos envolvidos:**  
`app/services/parser_service.py`, `app/services/reminder_service.py`, `app/api/webhook.py`, `app/tests/test_api_integration.py`

**Tarefas:**  
- reconhecer frases como `cancela o remedio de amanha`;  
- usar filtros simples por dia e horario antes de pedir escolha numerada;  
- manter fallback seguro para listagem numerada.

**Criterios de aceite:**  
- casos com pista temporal unica cancelam direto;  
- casos ainda ambiguos continuam pedindo selecao por numero.

**Testes necessarios:**  
- cancelamento por termo + dia;  
- cancelamento por termo + horario;  
- regressao de listagem, cancelamento numerado e desambiguacao.

## WhatsApp Real

## WhatsApp Real 0 - Preparacao para Cloud API

**Objetivo:** documentar setup seguro, variaveis, checklist Meta e teste controlado sem credenciais versionadas.

## WhatsApp Real 1 - Validacao de webhook real

**Objetivo:** validar `GET /webhook` e recebimento real com URL publica controlada.

## WhatsApp Real 2 - Envio real de mensagem

**Objetivo:** validar envio real para numero de teste com credenciais controladas.

## WhatsApp Real 3 - Templates e janela de atendimento

**Objetivo:** mapear restricoes da Meta para mensagens fora da janela.

## WhatsApp Real 4 - Validacao de assinatura do webhook

**Objetivo:** adicionar validacao criptografica do webhook da Meta.

## WhatsApp Real 5 - Observabilidade e status callbacks

**Objetivo:** tratar status detalhados de entrega, erro e retry.

## WhatsApp Real 6 - Deploy staging

**Objetivo:** subir ambiente publico controlado para validacao pre-producao.

## WhatsApp Real 1 - Validacao de webhook real e assinatura

**Objetivo:** validar `GET /webhook`, preparar assinatura opcional no `POST /webhook` e manter o modo mock intacto.

## WhatsApp Real 2 - Envio real de mensagem controlado

**Objetivo:** validar envio real para numero de teste em ambiente controlado.

## WhatsApp Real 3 - Templates e janela de atendimento

**Objetivo:** tratar regras da Meta fora da janela de atendimento.

## WhatsApp Real 4 - Status callbacks

**Objetivo:** tratar callbacks de entrega, erro e reconciliacao basica.

## WhatsApp Real 5 - Deploy staging

**Objetivo:** publicar ambiente HTTPS controlado com seguranca minima.

## WhatsApp Real 2 - Envio real de mensagem controlado

**Objetivo:** validar montagem da requisicao da Cloud API, trava de envio real e tratamento claro de sucesso e erro sem chamar a API nos testes automatizados.

## WhatsApp Real 3 - Templates e janela de atendimento

**Objetivo:** mapear restricoes da Meta fora da janela de atendimento.

## WhatsApp Real 4 - Status callbacks

**Objetivo:** tratar callbacks de entrega, erro e conciliacao basica.

## WhatsApp Real 5 - Deploy staging

**Objetivo:** publicar ambiente HTTPS controlado para validacao pre-producao.

## WhatsApp Real 6 - Observabilidade e retry real

**Objetivo:** endurecer logs, alertas e estrategia de retry/backoff para trafego real.


## Sprint 7.3 - Templates e janela de atendimento

**Objetivo:**  
Endurecer o envio real para respeitar a janela de atendimento do WhatsApp e preparar fallback por template aprovado.

**Arquivos envolvidos:**  
`app/services/whatsapp_service.py`, `app/services/reminder_service.py`, `app/services/scheduler_service.py`, `app/repositories/message_log_repository.py`, `docs/WHATSAPP_REAL_SETUP.md`, `docs/TROUBLESHOOTING.md`

**Tarefas:**  
- decidir texto livre vs template com base no ultimo inbound do usuario;  
- usar template aprovado quando a janela estiver fechada;  
- falhar de forma controlada quando a janela estiver fechada e nao houver template;  
- preservar modo mock sem trafego externo;  
- registrar contexto minimo de entrega no outbound log.

**Critérios de aceite:**  
- webhook continua respondendo em texto livre dentro da janela;  
- scheduler consegue usar template fora da janela quando configurado;  
- sem template, a falha fica explicita em log e teste;  
- nenhum teste depende de envio real.

**Testes necessários:**  
- unitarios do `WhatsAppService` para `send_template_message()`;  
- unitarios do `ReminderService` para a decisao de janela;  
- regressao do scheduler e do webhook em modo mock.


## Checkpoint de encerramento da fase atual

**Objetivo:**  
Consolidar o MVP local e bloquear inicio de trafego real antes de checklist, ambiente controlado e callbacks.

**Saida esperada:**  
- docs/REAL_TRAFFIC_CHECKPOINT.md;  
- README apontando o checkpoint;  
- riscos e proximas frentes separados por tema.

## Proximas sprints WhatsApp Real

- WhatsApp Real 4 - Status callbacks da Meta;
- WhatsApp Real 5 - Outbox e retry;
- WhatsApp Real 6 - Deploy staging;
- WhatsApp Real 7 - Primeiro teste real controlado.

## Proximas sprints Voice

- Voice 1 - Modelagem de canal de entrega.

## Proximas sprints IA

- IA 0 - Planejamento de parser com IA.

## Proximas sprints LGPD e Produto

- LGPD 0 - Consentimento e politica de dados;
- Produto 1 - Revisao de consentimento, onboarding e limites operacionais antes de producao.


## WhatsApp Real 4 - Status callbacks da Meta

**Objetivo:** observar e registrar `sent`, `delivered`, `read`, `failed` e status desconhecidos sem retry automatico.

**Proximos passos apos esta sprint:**
- WhatsApp Real 5 - Outbox e retry;
- WhatsApp Real 6 - Deploy staging;
- WhatsApp Real 7 - Primeiro teste real controlado.

## WhatsApp Real 5A - Outbox/retry foundation

**Objetivo:** criar a base persistente de outbox para lembretes disparados pelo scheduler, sem worker automatico nesta etapa.

**Escopo desta fase:**
- criar tabela de outbox com `idempotency_key` unico;
- registrar mensagens de lembrete do scheduler antes do envio;
- marcar `pending`, `sending`, `sent`, `failed` e `cancelled`;
- evitar duplicidade de row e de envio para o mesmo lembrete.

**Status:** concluido como fundacao da fase atual.

## WhatsApp Real 5B - Retry worker e backoff

**Objetivo:** processar outbox `pending` e `failed` com retry/backoff controlado, sem fila externa nesta etapa.

**Escopo implementado nesta fase:**
- processar retries elegiveis via service chamavel e testavel;
- integrar retries ao scheduler atual sem criar worker externo;
- aplicar backoff deterministico de 1, 5 e 15 minutos;
- respeitar `max_attempts` por registro;
- bloquear reenvio de outbox `sent`, `sending` e `cancelled`;
- encerrar outbox quando o reminder associado ja estiver `cancelled` ou `sent`.

**Status:** concluido como retry controlado no processo atual; worker dedicado continua pendente por decisao de escopo.

## WhatsApp Real 5B.1 - Recuperacao de outbox presa em `sending`

**Objetivo:** recuperar `sending` stale de forma conservadora, sem reenvio imediato.

**Escopo implementado nesta fase:**
- detectar `sending` antiga por `updated_at`;
- marcar stale como `failed` com erro explicito;
- reutilizar o backoff existente sem criar novo envio na recuperacao;
- integrar a recuperacao antes do retry normal do scheduler.

**Status:** concluido.

## WhatsApp Real 5C - Correlacionar status callbacks com outbox

**Objetivo:** ligar callbacks `sent`, `delivered`, `read` e `failed` ao estado persistido da outbox.

**Escopo implementado nesta fase:**
- localizar outbox por `provider_message_id`;
- registrar `outbox_correlation` em `MessageLog.raw_payload`;
- atualizar `raw_payload.delivery_status` e `status_history` da outbox;
- impedir regressao de `delivery_status` em callbacks fora de ordem;
- preservar `cancelled` e evitar retry agressivo por callback `failed`.

**Status:** concluido como correlacao conservadora de callbacks com outbox.

## WhatsApp Real 6A - Preparacao de staging sem deploy

**Objetivo:** preparar variaveis, checklist e rollback para um futuro staging sem fazer deploy nesta fase.

**Escopo implementado nesta fase:**
- documentar staging em guia proprio;
- listar variaveis obrigatorias;
- definir checklist de seguranca;
- definir checklist de validacao;
- definir rollback para modo mock;
- manter `.env.example` seguro e conservador.

**Status:** concluido.

**Proximos passos apos 6A:**
- WhatsApp Real 6B - Pacote de deploy staging;
- WhatsApp Real 6C - Deploy staging na plataforma escolhida;
- WhatsApp Real 7 - Primeiro teste real controlado.
- WhatsApp Real 8 - Observabilidade operacional.

## WhatsApp Real 6B - Pacote de deploy staging

**Objetivo:** consolidar o pacote de deploy staging sem executar deploy real e sem escolher plataforma automaticamente.

**Escopo implementado nesta fase:**
- documentar requisitos comuns de staging;
- documentar checklist de variaveis e de seguranca;
- documentar ordem correta de migrations e startup;
- documentar health check, rollback e anti-acidente;
- revisar Docker e Compose apenas como base local, sem acoplar o projeto a um provider.

**Status:** concluido.

**Proximos passos apos 6B:**
- WhatsApp Real 6C - Deploy staging na plataforma escolhida;
- WhatsApp Real 7 - Primeiro teste real controlado;
- WhatsApp Real 8 - Observabilidade operacional.

## WhatsApp Real 6C - Deploy staging no Render

**Objetivo:** preparar o primeiro staging no Render com banco separado, segredos externos e webhook publico assinado.

**Escopo desta fase:**
- documentar Render Web Service com runtime Python nativo;
- documentar Render Postgres para staging;
- definir build command e start command;
- manter `WHATSAPP_REAL_SEND_ENABLED=false`;
- documentar validacao sem trafego real.

**Status:** concluido como preparacao documental e checklist de deploy, sem executar deploy real.

**Proximos passos apos 6C:**
- WhatsApp Real 7 - Primeiro teste real controlado;
- WhatsApp Real 8 - Observabilidade operacional;
- Voice 1 - Modelagem de canal de entrega.

## Domain Evolution - Event Engine

Objetivo geral: evoluir o produto de lembrete pessoal para "alguem cria um evento para alguem ser avisado", preservando compatibilidade com o MVP atual.

## Domain 0 - Diagnostico e plano de evolucao

**Objetivo:** documentar estado atual, modelo futuro, compatibilidade, nicho inicial e riscos.

**Arquivos envolvidos:**  
`docs/DOMAIN_CURRENT_STATE.md`, `docs/DOMAIN_EVOLUTION_PLAN.md`, `docs/LEGACY_COMPATIBILITY_MAP.md`, `docs/NICHE_AND_POSITIONING.md`, `docs/PRODUCT_SPEC.md`, `docs/RISKS_AND_DECISIONS.md`

**Status:** concluido nesta sprint documental.

## Domain 1 - Workspace e Contact foundation

**Objetivo:** criar base de workspace e contato sem alterar o fluxo pessoal.

**Criterios de aceite:** fluxo atual continua passando; usuario atual pode ser associado a workspace pessoal e contact self.

## Domain 2 - Compatibility layer para lembrete pessoal

**Objetivo:** criar adaptadores para mapear `User`/`Reminder` atuais para workspace/contact/event sem migrar dados ainda.

**Criterios de aceite:** camada nova consegue representar lembrete pessoal atual sem mudar scheduler.

## Domain 3 - Event model em paralelo ao Reminder

**Objetivo:** introduzir `Event` como modelo paralelo, sem substituir `Reminder`.

**Criterios de aceite:** eventos pessoais podem ser criados em modo controlado e comparados com reminders.

## Domain 4 - NotificationRecipient e ReminderRule foundation

**Objetivo:** separar destinatarios e regras de notificacao do evento.

**Criterios de aceite:** um evento pode ter destinatario e regra sem disparo real novo.

## Domain 5 - ReminderJob alinhado com OutboundMessage

**Objetivo:** alinhar execucao de notificacao com outbox existente.

**Criterios de aceite:** `OutboundMessage` continua idempotente e pode ser relacionado ao job futuro.

## Domain 6 - Fluxo clinica minimo em modo interno/mock

**Objetivo:** validar criacao interna de consulta para paciente sem trafego real.

**Criterios de aceite:** fluxo mock cobre criador, paciente, evento e status inicial.

## Domain 7 - Respostas do paciente: confirmar/cancelar/remarcar

**Objetivo:** interpretar resposta do paciente dentro do contexto de evento.

**Criterios de aceite:** respostas nao quebram fluxo pessoal e geram status de evento.

## Domain 8 - EscalationRule para recepcao/cuidador

**Objetivo:** avisar responsavel quando paciente/destinatario nao responde ou falha.

**Criterios de aceite:** escalacao roda em mock e respeita regras configuradas.

## Domain 9 - ConsentLog e LGPD foundation

**Objetivo:** registrar consentimento e base legal para contatos e mensagens.

**Criterios de aceite:** nenhum contato operacional fica sem estado minimo de consentimento.

## Domain 10 - Painel/admin futuro

**Objetivo:** planejar interface administrativa para clinicas e cuidadores.

**Criterios de aceite:** escopo de painel fica separado do motor de eventos.

## Handoff 0 - Documentacao mestre para continuidade entre contas Codex

**Objetivo:** criar documentacao mestre para qualquer nova sessao Codex entender estado, decisoes, riscos e proximos passos.

**Arquivos envolvidos:**  
`docs/AI_HANDOFF.md`, `docs/CODEX_PLAYBOOK.md`, `docs/SPRINT_LOG.md`, `README.md`, `docs/TECHNICAL_BACKLOG.md`, `docs/RISKS_AND_DECISIONS.md`

**Status:** concluido como documentacao operacional.

**Proximos passos recomendados:**
- Domain 1A - Workspace e Contact foundation;
- Render 7A - Criar staging real no Render sem trafego real.

## AI Automation / CRM Differentiator

Objetivo geral: evoluir o produto para automacoes guiadas por linguagem natural, com IA como camada de interpretacao e planejamento acima do motor de eventos.

## AI Strategy 0 - Documentacao estrategica

**Objetivo:** documentar o diferencial de automacao guiada por IA e arquitetura conceitual.

**Status:** concluido como documentacao nesta sprint.

## AI Automation 1 - Especificacao declarativa de automacao

**Objetivo:** definir formato interno para representar automacoes em modo declarativo e auditavel.

**Criterios de aceite:** nenhuma automacao executa sem validacao; formato representa eventos, regras, destinatarios, templates e escalonamentos.

## AI Automation 2 - Parser de comandos administrativos

**Objetivo:** interpretar comandos de configuracao feitos por recepcao, dono ou operador.

**Criterios de aceite:** parser gera plano estruturado, nao executa envio real e identifica ambiguidades.

## AI Automation 3 - Criacao de automacoes em modo draft

**Objetivo:** persistir ou simular automacoes como rascunho antes de ativar.

**Criterios de aceite:** usuario consegue revisar efeitos esperados antes de ativar.

## AI Automation 4 - Confirmacao humana antes de ativar

**Objetivo:** exigir confirmacao humana para acoes criticas ou com risco de envio indevido.

**Criterios de aceite:** campanhas, escalonamentos e regras recorrentes nao entram em producao sem aceite explicito.

## AI CRM 1 - Contact Memory foundation

**Objetivo:** criar base incremental de memoria do contato sem invadir o fluxo pessoal atual.

**Criterios de aceite:** status, ultima interacao, preferencias e consentimento ficam separados por contato/workspace.

## AI CRM 2 - Classificacao simples de status

**Objetivo:** classificar contatos em estados operacionais simples.

**Criterios de aceite:** estados como `aguardando_confirmacao`, `confirmado`, `nao_respondeu` e `remarcacao` sao rastreaveis.

## AI CRM 3 - Resumo diario

**Objetivo:** gerar resumo operacional para recepcao ou dono do negocio.

**Criterios de aceite:** resumo nao envia mensagem externa e usa apenas dados permitidos.

## AI CRM 4 - Campanhas inteligentes

**Objetivo:** planejar campanhas com filtros e consentimento.

**Criterios de aceite:** nenhuma campanha dispara sem consentimento e confirmacao humana.

## AI CRM 5 - Dashboard com metricas geradas por IA

**Objetivo:** apresentar metricas e insights para acompanhamento operacional.

**Criterios de aceite:** metricas sao explicaveis, auditaveis e nao expoem dados sensiveis sem necessidade.

## Domain 1A - Workspace e Contact foundation

**Objetivo:** criar a fundacao minima de dominio para suportar uso pessoal, clinica, consultorio, pequeno negocio e cuidador/familia.

**Arquivos envolvidos:**  
`app/models/workspace.py`, `app/models/workspace_member.py`, `app/models/contact.py`, `alembic/versions/0006_workspace_contact_foundation.py`, `app/tests/test_domain_foundation.py`

**Status:** concluido como fundacao estrutural.

**Entregue:**
- modelo `Workspace`;
- modelo `WorkspaceMember`;
- modelo `Contact`;
- migration `0006_workspace_contact_foundation`;
- testes basicos de criacao, constraints e compatibilidade de tabelas existentes.

**Fora de escopo nesta etapa:**
- migrar `Reminder` para `Event`;
- criar `Event`;
- conectar `Contact` ao fluxo atual;
- implementar clinica, CRM, IA ou automacoes reais.

## Domain 1B - Backfill de workspace personal e contact self

**Objetivo:** criar workspace pessoal e contact self para usuarios existentes de forma idempotente, preservando dados antigos.

**Tarefas futuras:**
- criar backfill seguro para usuarios atuais;
- garantir idempotencia;
- nao alterar o fluxo de `Reminder` ainda;
- adicionar testes de reexecucao do backfill.

## Domain 1B - Backfill de workspace personal e contact self

**Objetivo:** garantir base pessoal para usuarios existentes usando as tabelas criadas em `0006_workspace_contact_foundation`.

**Arquivos envolvidos:**  
`app/services/domain_backfill_service.py`, `app/tests/test_domain_backfill_service.py`, docs de dominio e riscos.

**Status:** concluido.

**Entregue:**
- backfill idempotente para `Workspace` pessoal;
- criacao de `WorkspaceMember` com role `owner` quando faltar;
- criacao de `Contact` com `kind="self"` quando faltar;
- testes de usuario sem workspace, idempotencia, estrutura parcial e compatibilidade com `Reminder`.

**Migration:** nenhuma migration nova foi criada; o backfill usa `0006_workspace_contact_foundation`.

**Fora de escopo nesta etapa:**
- migrar `Reminder` para `Event`;
- conectar webhook/parser/scheduler ao workspace;
- implementar CRM, IA, campanhas, painel ou clinica completa.

## Domain 1C - Services de Workspace e Contact

**Objetivo:** criar `WorkspaceService` e `ContactService` para padronizar funcoes auxiliares de dominio.

**Tarefas futuras:**
- encapsular criacao/busca de workspace pessoal;
- encapsular criacao/busca de contact self;
- preparar uso por futuros fluxos de `Event`;
- manter `Reminder` independente ate a compatibilidade estar validada.


## Domain 1C - Services de Workspace e Contact

**Objetivo:** centralizar operacoes basicas de `Workspace`, `WorkspaceMember` e `Contact` sem mudar comportamento do produto.

**Arquivos envolvidos:**  
`app/services/workspace_service.py`, `app/services/contact_service.py`, `app/services/domain_backfill_service.py`, `app/tests/test_workspace_contact_services.py`, `app/tests/test_domain_backfill_service.py`

**Status:** concluido.

**Entregue:**
- `WorkspaceService` com criacao/busca/garantia de workspace pessoal, membership e listagem por usuario;
- `ContactService` com criacao, busca por telefone isolada por workspace, garantia de contact self e listagem por workspace;
- `DomainBackfillService` reaproveitando os novos services;
- testes focados de idempotencia, isolamento por workspace e compatibilidade do backfill.

**Migration:** nenhuma migration nova foi criada; a sprint usa as tabelas de `0006_workspace_contact_foundation`.

**Fora de escopo nesta etapa:**
- migrar `Reminder` para `Event`;
- conectar fluxo principal ao workspace;
- implementar clinica, CRM, IA, campanhas, painel ou RBAC completo.

## Domain 1D - Testes de compatibilidade e protecao do fluxo legado

**Objetivo:** reforcar testes garantindo que o fluxo pessoal antigo continua funcionando enquanto o novo dominio evolui.

**Tarefas futuras:**
- proteger webhook, parser, scheduler e outbox;
- validar que workspace/contact nao interferem em lembretes pessoais;
- preparar terreno para futura camada `Event`, ainda sem implementa-la.

## Domain 1D - Testes de compatibilidade e protecao do fluxo legado

**Objetivo:** reforcar a seguranca do fluxo pessoal antigo antes de avancar para a camada de compatibilidade com `Event`.

**Arquivos envolvidos:**  
`app/tests/test_legacy_domain_compatibility.py`, docs de dominio e handoff.

**Status:** concluido.

**Entregue:**
- teste garantindo que `Reminder` nao possui `workspace_id`, `contact_id` ou `event_id`;
- teste garantindo que confirmacao de `PendingReminder` nao exige workspace/contact;
- teste garantindo que webhook legado nao cria nem exige workspace/contact;
- teste garantindo que scheduler processa lembrete legado mesmo com workspace/contact existentes.

**Migration:** nenhuma migration nova foi criada.

**Fora de escopo nesta etapa:**
- criar `Event`;
- migrar `Reminder`;
- alterar webhook, parser, scheduler, outbox ou envio real.

## Domain 2A - Compatibility Layer entre Reminder e futuro Event

**Objetivo:** criar uma camada conceitual/servico para interpretar `Reminder` como evento legado, sem criar a tabela `Event` nem migrar dados ainda.

**Status:** concluido.

**Arquivos envolvidos:**  
`app/services/reminder_event_compatibility_service.py`, `app/tests/test_reminder_event_compatibility_service.py`, docs de dominio e handoff.

**Entregue:**
- `LegacyEventView` para representar uma visao event-like de `Reminder`;
- `LegacyEventType.PERSONAL_REMINDER` com valor `legacy_personal_reminder`;
- `ReminderEventCompatibilityService.from_reminder()`;
- `ReminderEventCompatibilityService.is_legacy_personal_reminder()`;
- `ReminderEventCompatibilityService.get_source_identity()`;
- testes de conversao, identidade de origem, nao-mutacao e compatibilidade com criacao legada.

**Migration:** nenhuma migration nova foi criada.

**Fora de escopo nesta etapa:**
- criar tabela ou model `Event`;
- migrar dados;
- alterar `Reminder`, webhook, parser, scheduler, outbox ou WhatsApp real.

## Domain 2B - Event model design document

**Objetivo:** definir o desenho minimo futuro de `Event` antes de qualquer migration.

**Status:** concluido.

**Arquivos envolvidos:**  
`docs/EVENT_MODEL_DESIGN.md`, docs de dominio, backlog, handoff, sprint log e riscos.

**Entregue:**
- objetivo do `Event` como entidade central futura;
- tipos futuros: `personal_reminder`, `appointment`, `follow_up`, `task`, `payment_due`, `medication` e `custom`;
- status futuros simples;
- campos minimos sugeridos para `events`;
- relacao futura com `Workspace`, `Contact`, `Reminder`, `NotificationRecipient`, `ReminderRule`, `ReminderJob`, `OutboundMessage`, IA e CRM;
- riscos e decisoes recomendadas para implementacao futura.

**Migration:** nenhuma migration nova foi criada.

**Fora de escopo nesta etapa:**
- criar model SQLAlchemy `Event`;
- criar tabela `events`;
- alterar `Reminder`, webhook, parser, scheduler, outbox ou WhatsApp real.

## Domain 2C - Event model foundation

**Objetivo:** criar a fundacao tecnica minima de `Event`, ainda sem conectar ao fluxo legado.

**Status:** concluido.

**Arquivos envolvidos:**  
`app/models/event.py`, `alembic/versions/0007_event_model_foundation.py`, `app/tests/test_event_model_foundation.py`, docs de dominio e handoff.

**Entregue:**
- model SQLAlchemy `Event`;
- migration `0007_event_model_foundation`;
- tabela `events` com FKs para `workspaces`, `users` e `contacts`;
- checks simples para `type` e `status`;
- indices para `workspace_id`, `starts_at`, `status` e `source_type/source_id`;
- testes de criacao, workspace obrigatorio, contact opcional/associado, tipos/status, source fields e independencia de `Reminder`.

**Migration:** `0007_event_model_foundation`.

**Fora de escopo nesta etapa:**
- migrar `Reminder`;
- conectar webhook, parser, scheduler ou outbox ao `Event`;
- implementar `EventService`, clinica, CRM, IA, campanhas, `NotificationRecipient`, `ReminderRule` ou `ReminderJob`.

## Domain 2D - EventService foundation

**Objetivo:** criar um service minimo para operar `Event` sem conectar ao fluxo legado.

**Status:** concluido.

**Arquivos envolvidos:**  
`app/services/event_service.py`, `app/tests/test_event_service.py`, docs de dominio e handoff.

**Entregue:**
- `EventService.create_event()`;
- `EventService.get_event_by_id()`;
- `EventService.get_event_for_workspace()`;
- `EventService.list_events_for_workspace()`;
- `EventService.list_upcoming_events_for_workspace()`;
- `EventService.update_event_status()`;
- validacao simples de `type`, `status`, workspace existente e contact dentro do mesmo workspace;
- testes de criacao, contato, isolamento por workspace, listagem, upcoming, status, source fields e compatibilidade legada.

**Migration:** nenhuma migration nova foi criada; a sprint usa `events` de `0007_event_model_foundation`.

**Fora de escopo nesta etapa:**
- conectar `Event` ao webhook, parser, scheduler ou outbox;
- migrar `Reminder`;
- criar endpoints/API para `Event`;
- implementar clinica, CRM, IA, campanhas, `NotificationRecipient`, `ReminderRule` ou `ReminderJob`.

## Domain 2E - Event compatibility and safety tests

**Objetivo:** reforcar testes garantindo que `Event` e `EventService` permanecem paralelos ao fluxo legado.

**Tarefas futuras:**
- proteger que `Reminder` nao cria `Event` automaticamente;
- proteger que `EventService` nao altera scheduler/outbox;
- ampliar testes de isolamento por workspace;
- preparar terreno para `NotificationRecipient` ou `ReminderRule` em sprint futura.

## Domain 2E - Event compatibility and safety tests

Objetivo:
Reforcar testes de seguranca para garantir que `Event` e `EventService` nao alteram o fluxo legado de `Reminder`.

Arquivos envolvidos:
`app/tests/test_event_legacy_safety.py`, `docs/AI_HANDOFF.md`, `docs/DOMAIN_EVOLUTION_PLAN.md`, `docs/TECHNICAL_BACKLOG.md`, `docs/SPRINT_LOG.md`, `docs/PROJECT_MAP.md`, `docs/RISKS_AND_DECISIONS.md`, `docs/EVENT_MODEL_DESIGN.md`

Status:
Concluido.

Tarefas:
- testar confirmacao de pending sem criacao de `Event`;
- testar webhook legado sem criacao de `Event`;
- testar scheduler ignorando `Event` e processando apenas `Reminder`;
- testar que source fields de `Event` nao disparam outbox;
- testar compatibilidade read-only sem linha em `events`;
- reforcar isolamento por workspace no `EventService`.

Criterios de aceite:
- nenhuma migration nova;
- nenhum codigo funcional alterado;
- webhook, parser, scheduler, outbox e WhatsApp real preservados;
- testes passam.

Testes necessarios:
- `app/tests/test_event_legacy_safety.py`;
- suite completa com `pytest -q`.

## Domain 3A - NotificationRecipient design document

Objetivo:
Desenhar, antes de implementar, como destinatarios de notificacao serao relacionados a `Event`.

Arquivos envolvidos:
`docs/NOTIFICATION_RECIPIENT_DESIGN.md`, `docs/DOMAIN_EVOLUTION_PLAN.md`, `docs/TECHNICAL_BACKLOG.md`, `docs/RISKS_AND_DECISIONS.md`, `docs/AI_HANDOFF.md`

Tarefas:
- definir papel de `NotificationRecipient`;
- documentar relacao futura com `Event`, `Contact`, canais e outbox;
- separar destinatario de regra de horario;
- listar riscos de LGPD, consentimento e multiplos destinatarios;
- manter implementacao fora de escopo.

Criterios de aceite:
- documento de design criado;
- nenhuma migration;
- nenhuma feature nova;
- fluxo legado preservado.

Testes necessarios:
- `pytest -q` apenas para garantir regressao zero.

## Domain 3A - NotificationRecipient design document

Objetivo:
Desenhar, antes de implementar, como destinatarios de notificacao serao relacionados a `Event`.

Arquivos envolvidos:
`docs/NOTIFICATION_RECIPIENT_DESIGN.md`, `docs/AI_HANDOFF.md`, `docs/DOMAIN_EVOLUTION_PLAN.md`, `docs/TECHNICAL_BACKLOG.md`, `docs/SPRINT_LOG.md`, `docs/PROJECT_MAP.md`, `docs/RISKS_AND_DECISIONS.md`, `docs/EVENT_MODEL_DESIGN.md`

Status:
Concluido.

Tarefas:
- definir papel de `NotificationRecipient`;
- documentar relacao futura com `Event`, `Contact`, `Workspace`, canais e outbox;
- separar destinatario de regra de horario e job executavel;
- listar riscos de LGPD, consentimento, workspace e multiplos destinatarios;
- manter implementacao fora de escopo.

Criterios de aceite:
- documento de design criado;
- nenhuma migration;
- nenhuma feature nova;
- nenhum codigo funcional alterado;
- fluxo legado preservado.

Testes necessarios:
- `pytest -q` para garantir regressao zero.

## Domain 3B - NotificationRecipient model foundation

Objetivo:
Criar a fundacao tecnica minima de `NotificationRecipient`, ainda sem conectar ao scheduler, outbox, webhook ou fluxo legado.

Arquivos envolvidos:
`app/models/notification_recipient.py`, migration Alembic futura, testes de model/migration e docs de dominio.

Tarefas futuras:
- criar model SQLAlchemy `NotificationRecipient`;
- criar migration da tabela;
- definir checks simples para `role`, `channel`, `status` e `response_status`;
- validar FKs para `Workspace`, `Event` e possivelmente `Contact`;
- testar isolamento por workspace;
- testar que `Reminder`, scheduler e outbox continuam intactos.

Criterios de aceite:
- migration pequena e reversivel;
- nenhuma conexao com envio real;
- nenhuma alteracao em `Reminder`;
- testes de regressao passando.

Testes necessarios:
- testes de model/migration;
- testes de compatibilidade legado;
- `pytest -q` completo.

## Domain 3B - NotificationRecipient model foundation

Objetivo:
Criar a fundacao tecnica minima de `NotificationRecipient`, ainda sem conectar ao scheduler, outbox, webhook ou fluxo legado.

Arquivos envolvidos:
`app/models/notification_recipient.py`, `alembic/versions/0008_notification_recipient_foundation.py`, `app/tests/test_notification_recipient_model_foundation.py`, docs de dominio e handoff.

Status:
Concluido.

Tarefas:
- criar model SQLAlchemy `NotificationRecipient`;
- criar migration da tabela `notification_recipients`;
- definir checks simples para `role`, `channel`, `status` e `response_status`;
- adicionar FKs para `Workspace`, `Event` e `Contact` opcional;
- testar isolamento por workspace;
- testar que `Reminder`, scheduler e outbox continuam intactos.

Criterios de aceite:
- migration pequena e reversivel;
- nenhuma conexao com envio real;
- nenhuma alteracao em `Reminder`;
- testes de regressao passando.

Testes necessarios:
- `app/tests/test_notification_recipient_model_foundation.py`;
- `pytest -q` completo.

## Domain 3C - NotificationRecipientService foundation

Objetivo:
Criar service minimo para criar/listar recipients com validacoes de workspace, ainda sem scheduler/outbox.

Arquivos envolvidos:
`app/services/notification_recipient_service.py`, testes de service e docs de dominio.

Tarefas futuras:
- criar `NotificationRecipientService`;
- validar que `Event` pertence ao workspace informado;
- validar que `Contact`, quando informado, pertence ao mesmo workspace;
- listar recipients por workspace e evento;
- manter recipients fora do scheduler/outbox;
- nao criar `ReminderRule` ou `ReminderJob`.

Criterios de aceite:
- service testavel e pequeno;
- nenhuma migration nova se nao for necessaria;
- webhook/parser/scheduler/outbox preservados;
- fluxo legado preservado.

Testes necessarios:
- testes unitarios do service;
- testes de compatibilidade legado;
- `pytest -q` completo.
## Domain 3C - NotificationRecipientService foundation

Objetivo:
Criar service minimo para criar/listar recipients com validacoes de workspace, ainda sem scheduler/outbox.

Arquivos envolvidos:
`app/services/notification_recipient_service.py`, `app/tests/test_notification_recipient_service.py`, docs de dominio e handoff.

Status:
Concluido.

Tarefas:
- criar `NotificationRecipientService`;
- validar que `Event` pertence ao workspace informado;
- validar que `Contact`, quando informado, pertence ao mesmo workspace;
- listar recipients por workspace e evento;
- listar recipients ativos por evento;
- atualizar `status` e `response_status` sem workflow complexo;
- manter recipients fora do scheduler/outbox;
- nao criar `ReminderRule` ou `ReminderJob`.

Criterios de aceite:
- service testavel e pequeno;
- nenhuma migration nova;
- webhook/parser/scheduler/outbox preservados;
- fluxo legado preservado.

Testes necessarios:
- `app/tests/test_notification_recipient_service.py`;
- `pytest -q` completo.

## Domain 3D - NotificationRecipient compatibility and safety tests

Objetivo:
Reforcar testes garantindo que `NotificationRecipient` e `NotificationRecipientService` continuam paralelos ao fluxo legado.

Arquivos envolvidos:
testes de compatibilidade/safety e docs de dominio.

Tarefas futuras:
- proteger que recipients nao criam outbox;
- proteger que recipients nao sao processados pelo scheduler;
- proteger que webhook/parser nao dependem de recipients;
- proteger isolamento por workspace em cenarios cruzados;
- preparar terreno para `ReminderRule` em sprint futura.

Criterios de aceite:
- nenhuma migration se nao for necessaria;
- nenhuma integracao com envio real;
- fluxo legado preservado;
- testes completos passando.

Testes necessarios:
- testes de safety dedicados;
- `pytest -q` completo.
## Domain 3D - NotificationRecipient compatibility and safety tests

Status:
Concluido.

Objetivo:
Reforcar testes garantindo que `NotificationRecipient` e `NotificationRecipientService` continuam paralelos ao fluxo legado.

Arquivos envolvidos:
`app/tests/test_notification_recipient_safety.py`, docs de dominio e handoff.

Entregue:
- protecao contra criacao indevida de outbox/reminder por recipient;
- protecao contra processamento de recipients pelo scheduler;
- protecao do fluxo webhook/parser legado;
- protecao de updates de `Event` sem mutacao automatica de recipients;
- protecao de isolamento cross-workspace.

Criterios de aceite:
- nenhuma migration criada;
- nenhuma integracao com envio real;
- fluxo legado preservado;
- testes completos passando.

Testes necessarios:
- `app/tests/test_notification_recipient_safety.py`;
- `pytest -q` completo.

## Domain 4A - ReminderRule design document

Objetivo:
Desenhar `ReminderRule` como regra futura de notificacao ligada a `Event` e `NotificationRecipient`, sem implementar codigo funcional.

Arquivos envolvidos:
docs de dominio, backlog, riscos e handoff.

Tarefas futuras:
- definir papel de `ReminderRule`;
- separar regra de destinatario e job de execucao;
- definir relacao futura com `Event`, `NotificationRecipient`, `ReminderJob` e outbox;
- documentar riscos de duplicidade, consentimento e idempotencia;
- manter fluxo legado de `Reminder` intacto.

Criterios de aceite:
- documentacao clara;
- nenhuma migration;
- nenhum endpoint;
- nenhuma integracao com scheduler/outbox;
- testes existentes passando.

Testes necessarios:
- `pytest -q` completo.
## Domain 4A - ReminderRule design document

Status:
Concluido.

Objetivo:
Desenhar `ReminderRule` como regra futura de notificacao ligada a `Event` e `NotificationRecipient`, sem implementar codigo funcional.

Arquivos envolvidos:
`docs/REMINDER_RULE_DESIGN.md`, docs de dominio, backlog, riscos e handoff.

Entregue:
- papel futuro de `ReminderRule`;
- tipos de regra, status, canais, offsets e condicoes;
- relacao futura com `Event`, `NotificationRecipient`, `ReminderJob`, `OutboundMessage` e scheduler;
- guardrails de Meta/WhatsApp/LGPD;
- decisao de preservar `Reminder` legado.

Criterios de aceite:
- documentacao clara;
- nenhuma migration;
- nenhum endpoint;
- nenhuma integracao com scheduler/outbox;
- testes existentes passando.

Testes necessarios:
- `pytest -q` completo.

## Domain 4B - ReminderRule model foundation

Objetivo:
Criar a fundacao tecnica minima de `ReminderRule`, ainda sem conectar ao scheduler, outbox, webhook, parser ou WhatsApp real.

Arquivos envolvidos:
`app/models/reminder_rule.py`, migration futura, testes de model/migration e docs de dominio.

Tarefas futuras:
- criar model SQLAlchemy `ReminderRule`;
- criar migration da tabela `reminder_rules`;
- validar `workspace_id`, `event_id` e, se usado, `notification_recipient_id`;
- definir checks simples para `type`, `status` e `channel`;
- testar isolamento por workspace;
- provar que `ReminderRule` nao cria outbox, job ou reminder.

Criterios de aceite:
- migration pequena e reversivel;
- nenhuma conexao com envio real;
- nenhuma alteracao em `Reminder` legado;
- scheduler/outbox/webhook/parser preservados;
- testes de regressao passando.

Testes necessarios:
- testes de model/migration;
- testes de compatibilidade legado;
- `pytest -q` completo.
## Domain 4B - ReminderRule model foundation

Status:
Concluido.

Objetivo:
Criar a fundacao tecnica minima de `ReminderRule`, ainda sem conectar ao scheduler, outbox, webhook, parser ou WhatsApp real.

Arquivos envolvidos:
`app/models/reminder_rule.py`, `alembic/versions/0009_reminder_rule_foundation.py`, `app/tests/test_reminder_rule_model_foundation.py`, docs de dominio e handoff.

Entregue:
- model SQLAlchemy `ReminderRule`;
- migration da tabela `reminder_rules`;
- checks simples para `type`, `status` e `channel`;
- FKs para `workspace_id`, `event_id` e `notification_recipient_id` opcional;
- testes de model/migration e compatibilidade legado;
- protecao de que rule nao cria outbox, job, reminder ou envio.

Criterios de aceite:
- migration pequena e reversivel;
- nenhuma conexao com envio real;
- nenhuma alteracao em `Reminder` legado;
- scheduler/outbox/webhook/parser preservados;
- testes de regressao passando.

Testes necessarios:
- `app/tests/test_reminder_rule_model_foundation.py`;
- `pytest -q` completo.

## Domain 4C - ReminderRuleService foundation

Objetivo:
Criar service minimo para criar/listar rules com validacoes de workspace, ainda sem scheduler/outbox.

Arquivos envolvidos:
`app/services/reminder_rule_service.py`, testes de service e docs de dominio.

Tarefas futuras:
- criar `ReminderRuleService`;
- validar que `Event` pertence ao workspace informado;
- validar que `NotificationRecipient`, quando informado, pertence ao mesmo workspace e event quando aplicavel;
- listar rules por workspace, evento e recipient;
- manter rules fora do scheduler/outbox;
- nao criar `ReminderJob`.

Criterios de aceite:
- service testavel e pequeno;
- nenhuma migration nova se nao for necessaria;
- webhook/parser/scheduler/outbox preservados;
- fluxo legado preservado.

Testes necessarios:
- testes unitarios do service;
- testes de compatibilidade legado;
- `pytest -q` completo.
## Domain 4C - ReminderRuleService foundation

Status:
Concluido.

Objetivo:
Criar service minimo para criar/listar rules com validacoes de workspace, ainda sem scheduler/outbox.

Arquivos envolvidos:
`app/services/reminder_rule_service.py`, `app/tests/test_reminder_rule_service.py`, docs de dominio e handoff.

Entregue:
- `ReminderRuleService`;
- validacao de que `Event` pertence ao workspace informado;
- validacao de que `NotificationRecipient`, quando informado, pertence ao mesmo workspace e event;
- busca segura por workspace;
- listagem de rules por workspace e evento;
- listagem de rules ativas por evento;
- atualizacao simples de status e campos seguros;
- protecao de que `channel="whatsapp"`, `template_key` e `requires_response` nao disparam envio ou fluxo conversacional.

Criterios de aceite:
- service testavel e pequeno;
- nenhuma migration nova;
- webhook/parser/scheduler/outbox preservados;
- fluxo legado preservado.

Testes necessarios:
- `app/tests/test_reminder_rule_service.py`;
- `pytest -q` completo.

## Domain 4D - ReminderRule compatibility and safety tests

Objetivo:
Reforcar testes garantindo que `ReminderRule` e `ReminderRuleService` continuam paralelos ao fluxo legado antes de qualquer desenho de `ReminderJob`.

Arquivos envolvidos:
testes de compatibilidade/safety e docs de dominio.

Tarefas futuras:
- proteger que rules nao criam outbox;
- proteger que rules nao sao processadas pelo scheduler;
- proteger que `channel="whatsapp"` nao chama Meta;
- proteger que `template_key` nao e aprovacao de template;
- proteger que rules nao criam `ReminderJob`;
- proteger que webhook/parser nao dependem de rules;
- preparar terreno para futuro `ReminderJob` design.

Criterios de aceite:
- nenhuma migration se nao for necessaria;
- nenhuma integracao com envio real;
- fluxo legado preservado;
- testes completos passando.

Testes necessarios:
- testes de safety dedicados;
- `pytest -q` completo.
## Domain 4D - ReminderRule compatibility and safety tests

Status:
Concluido.

Objetivo:
Reforcar testes garantindo que `ReminderRule` e `ReminderRuleService` continuam seguros e paralelos ao fluxo legado.

Arquivos envolvidos:
`app/tests/test_reminder_rule_safety.py`, docs de dominio e handoff.

Entregue:
- safety tests dedicados para rule/service;
- protecao contra criacao acidental de `Reminder`, `PendingReminder`, `OutboundMessage` ou `ReminderJob`;
- protecao de scheduler ignorando rules;
- protecao de webhook/parser independentes de rules;
- protecao de isolamento por workspace;
- protecao de flags de execucao como metadados apenas.

Criterios de aceite:
- nenhuma migration nova;
- nenhum codigo funcional novo;
- scheduler/outbox/webhook/parser preservados;
- fluxo legado preservado;
- testes completos passando.

Testes necessarios:
- `app/tests/test_reminder_rule_safety.py`;
- `pytest -q` completo.

## Domain 5A - ReminderJob design document

Status:
Proxima sprint recomendada.

Objetivo:
Desenhar a futura entidade `ReminderJob` como execucao concreta de `ReminderRule`, ainda sem criar model, migration, scheduler, outbox ou envio real.

Arquivos envolvidos:
documento de design futuro, docs de dominio e handoff.

Tarefas futuras:
- definir responsabilidade de `ReminderJob`;
- definir relacao com `ReminderRule`, `Event`, `NotificationRecipient` e `OutboundMessage`;
- definir idempotencia, estados, tentativas e concorrencia;
- definir limites de integracao futura com scheduler/outbox;
- documentar riscos de duplicidade, timezone, consentimento e workspace.

Criterios de aceite:
- apenas documentacao/design;
- nenhuma migration;
- nenhum envio real;
- nenhum acoplamento com scheduler/outbox;
- fluxo legado preservado.

Testes necessarios:
- validacoes existentes;
- `pytest -q` completo.
## Domain 5A - ReminderJob design document

Status:
Concluido.

Objetivo:
Desenhar a futura entidade `ReminderJob` como execucao concreta de `ReminderRule`, ainda sem criar model, migration, scheduler, outbox ou envio real.

Arquivos envolvidos:
`docs/REMINDER_JOB_DESIGN.md`, docs de dominio, backlog, riscos e handoff.

Entregue:
- papel futuro de `ReminderJob`;
- separacao entre rule, job, outbox e provider;
- campos minimos futuros e obrigatoriedade inicial;
- status futuros de job;
- desenho de idempotencia por `workspace_id`, `event_id`, `reminder_rule_id`, `notification_recipient_id` e `scheduled_for`;
- desenho de lock/concorrencia;
- desenho de retry/backoff;
- guardrails de consentimento, opt-out, templates, Meta/WhatsApp e flags de producao;
- preservacao do `Reminder` legado.

Criterios de aceite:
- apenas documentacao/design;
- nenhuma migration;
- nenhum codigo funcional novo;
- nenhum envio real;
- nenhum acoplamento com scheduler/outbox;
- fluxo legado preservado;
- testes completos passando.

Testes necessarios:
- `pytest -q` completo.

## Domain 5B - ReminderJob model foundation

Status:
Proxima sprint recomendada.

Objetivo:
Criar a fundacao tecnica minima de `ReminderJob`, ainda sem conectar ao scheduler, outbox, webhook, parser ou WhatsApp real.

Arquivos envolvidos:
model futuro, migration futura, testes de model/migration e docs de dominio.

Tarefas futuras:
- criar model SQLAlchemy `ReminderJob`;
- criar migration da tabela `reminder_jobs`;
- validar FKs para workspace, event, recipient e rule;
- validar status;
- validar `idempotency_key` unico;
- testar que job nao cria outbox, nao chama provider e nao altera scheduler;
- manter `Reminder` legado intacto.

Criterios de aceite:
- migration pequena e reversivel;
- nenhuma conexao com envio real;
- nenhuma alteracao em `Reminder` legado;
- scheduler/outbox/webhook/parser preservados;
- testes de regressao passando.

Testes necessarios:
- testes de model/migration;
- testes de compatibilidade legado;
- `pytest -q` completo.
## Domain 5B - ReminderJob model foundation

Status:
Concluido.

Objetivo:
Criar a fundacao tecnica minima de `ReminderJob`, ainda sem conectar ao scheduler, outbox, webhook, parser ou WhatsApp real.

Arquivos envolvidos:
`app/models/reminder_job.py`, `alembic/versions/0010_reminder_job_foundation.py`, `app/tests/test_reminder_job_model_foundation.py`, docs de dominio e handoff.

Entregue:
- model SQLAlchemy `ReminderJob`;
- migration da tabela `reminder_jobs`;
- FKs para workspace, event, notification recipient, reminder rule e outbound opcional;
- `idempotency_key` obrigatorio e unico;
- checks simples para status e channel;
- campos de lock, retry/backoff, template, consentimento, opt-out e auditoria futura;
- testes de model/migration e compatibilidade legado;
- protecao de que job nao cria outbox, nao chama provider, nao altera scheduler e nao cria `Reminder`.

Criterios de aceite:
- migration pequena e reversivel;
- nenhuma conexao com envio real;
- nenhuma alteracao em `Reminder` legado;
- scheduler/outbox/webhook/parser preservados;
- testes de regressao passando.

Testes necessarios:
- `app/tests/test_reminder_job_model_foundation.py`;
- `pytest -q` completo.

## Domain 5C - ReminderJobService foundation

Status:
Proxima sprint recomendada.

Objetivo:
Criar service minimo para criar/listar jobs com validacoes de workspace, ainda sem scheduler/outbox.

Arquivos envolvidos:
service futuro, testes de service e docs de dominio.

Tarefas futuras:
- criar `ReminderJobService`;
- validar que `Event`, `NotificationRecipient` e `ReminderRule` pertencem ao mesmo workspace;
- gerar ou validar `idempotency_key`;
- buscar/listar jobs por workspace, event, rule, recipient e status;
- manter jobs fora do scheduler/outbox;
- nao criar `OutboundMessage`.

Criterios de aceite:
- service testavel e pequeno;
- nenhuma migration nova se nao for necessaria;
- webhook/parser/scheduler/outbox preservados;
- fluxo legado preservado.

Testes necessarios:
- testes unitarios do service;
- testes de compatibilidade legado;
- `pytest -q` completo.
## Domain 5C - ReminderJobService foundation

Status:
Concluido.

Objetivo:
Criar service minimo para criar/listar jobs com validacoes de workspace, ainda sem scheduler/outbox.

Arquivos envolvidos:
`app/services/reminder_job_service.py`, `app/tests/test_reminder_job_service.py`, docs de dominio e handoff.

Entregue:
- `ReminderJobService`;
- geracao deterministica de `idempotency_key`;
- criacao de jobs com validacao cross-table;
- busca segura por workspace;
- listagem por workspace, event, pending e due;
- atualizacao simples de status;
- atualizacao de lock metadata;
- atualizacao de retry metadata;
- protecao de que service nao cria outbox, nao chama provider, nao processa job e nao altera scheduler.

Criterios de aceite:
- service testavel e pequeno;
- nenhuma migration nova;
- webhook/parser/scheduler/outbox preservados;
- fluxo legado preservado;
- testes completos passando.

Testes necessarios:
- `app/tests/test_reminder_job_service.py`;
- `pytest -q` completo.

## Domain 5D - ReminderJob compatibility and safety tests

Status:
Proxima sprint recomendada.

Objetivo:
Reforcar testes garantindo que `ReminderJob` e `ReminderJobService` continuam paralelos ao fluxo legado antes de qualquer orquestracao de scheduler/job.

Arquivos envolvidos:
testes de compatibilidade/safety e docs de dominio.

Tarefas futuras:
- proteger que jobs nao criam outbox;
- proteger que jobs nao sao processados pelo scheduler;
- proteger que `channel="whatsapp"` nao chama Meta;
- proteger que `template_key` nao e template aprovado;
- proteger que flags de consentimento nao autorizam envio;
- proteger que lock/retry metadata nao executam processamento real;
- preparar terreno para futuro design de scheduler/job orchestration.

Criterios de aceite:
- nenhuma migration se nao for necessaria;
- nenhuma integracao com envio real;
- fluxo legado preservado;
- testes completos passando.

Testes necessarios:
- testes de safety dedicados;
- `pytest -q` completo.
## Atualizacao Domain 5D - ReminderJob compatibility and safety tests

Status:
Concluido.

Objetivo:
Reforcar testes garantindo que `ReminderJob` e `ReminderJobService` continuam paralelos ao fluxo legado antes de qualquer orquestracao de scheduler/job.

Arquivos envolvidos:
`app/tests/test_reminder_job_safety.py`, docs de dominio e handoff.

Entregue:
- jobs nao criam outbox;
- jobs nao sao processados pelo scheduler legado;
- `channel="whatsapp"` nao chama Meta/WhatsApp;
- `template_key` nao e template aprovado;
- flags de consentimento/template/opt-out nao autorizam envio;
- lock metadata nao e lock concorrente real;
- retry/backoff metadata nao executa retry;
- duplicidade por `idempotency_key` nao cria outbox;
- isolamento por workspace reforcado;
- fluxo legado de `Reminder`, `PendingReminder`, webhook e parser preservado.

Criterios de aceite:
- nenhuma migration nova;
- nenhuma integracao com envio real;
- fluxo legado preservado;
- testes completos passando.

Testes necessarios:
- `app/tests/test_reminder_job_safety.py`;
- `pytest -q` completo.

## Domain 6A - Delivery Guardrails design document

Status:
Proxima sprint recomendada.

Objetivo:
Documentar a camada de seguranca obrigatoria antes de qualquer job virar outbox ou envio real.

Arquivos envolvidos:
Docs de dominio, riscos e backlog. Nenhum model, migration, scheduler, outbox ou WhatsApp real nesta etapa.

Tarefas futuras:
- desenhar `ConsentLog`;
- desenhar `OptOutGuard`;
- desenhar `TemplateGuard`;
- definir regras de canal por workspace/contact;
- definir politica LGPD para clinicas;
- definir como `ReminderJob` so pode gerar outbox apos checks explicitos;
- manter `WHATSAPP_REAL_SEND_ENABLED` desligado.

Criterios de aceite:
- documento de design claro;
- nenhuma migration;
- nenhuma feature funcional;
- nenhum envio real;
- fluxo legado preservado.

Testes necessarios:
- validacoes existentes, salvo se documentacao apontar lacuna de safety test.

## Atualizacao Domain 6A - Delivery Guardrails design document

Status:
Concluido.

Objetivo:
Criar design tecnico da camada que valida se `ReminderJob` pode virar outbox/envio.

Arquivos envolvidos:
`docs/DELIVERY_GUARDRAILS_DESIGN.md` e docs de dominio.

Entregue:
- conceito de `DeliveryGuard`;
- conceito de `ConsentLog`;
- conceito de `OptOutGuard`;
- conceito de `TemplateGuard`;
- conceito de `ChannelPolicy`;
- conceito de `DeliveryEligibility`;
- fluxo seguro `ReminderJob -> DeliveryGuardrails -> OutboundMessage -> Provider`;
- reason codes de elegibilidade;
- regras de LGPD/minimizacao;
- auditoria futura;
- guardrails contra envio real acidental.

Criterios de aceite:
- nenhum codigo funcional;
- nenhuma migration;
- scheduler/outbox/webhook/parser preservados;
- WhatsApp real preservado/desligado;
- proxima sprint definida.

Testes necessarios:
- `alembic current`;
- `pytest -q` completo.

## Domain 6B - ConsentLog model foundation

Status:
Proxima sprint recomendada.

Objetivo:
Criar a fundacao inicial de consentimento auditavel, em paralelo, sem envio real.

Arquivos provaveis:
`app/models/consent_log.py`, migration futura, testes de model e docs.

Escopo futuro esperado:
- model/tabela `consent_logs`;
- escopo por workspace/contact/channel/destination;
- status `granted`, `revoked`, `expired`, `unknown`;
- fontes `manual`, `web_form`, `whatsapp_reply`, `import`, `api`, `system`;
- sem scheduler;
- sem outbox;
- sem provider;
- sem WhatsApp real.

Criterios de aceite futuros:
- consentimento auditavel;
- isolamento por workspace;
- nenhuma autorizacao automatica de envio;
- testes de safety.

## Atualizacao Domain 6B - ConsentLog model foundation

Status:
Concluido.

Objetivo:
Criar fundacao de dados para consentimento auditavel.

Arquivos envolvidos:
`app/models/consent_log.py`, `alembic/versions/0011_consent_log_foundation.py`, `app/tests/test_consent_log_model_foundation.py`.

Entregue:
- tabela `consent_logs`;
- FKs para `workspaces` e `contacts`;
- checks para `channel`, `consent_type`, `status` e `source`;
- indices para consultas por workspace/contact/channel/destination/status;
- testes de campos obrigatorios, valores validos/invalidos, revogacao, expiracao, historico, isolamento e ausencia de side effects.

Criterios de aceite:
- migration criada;
- model registrado em `app.models`;
- nenhum service ainda;
- nenhuma integracao com scheduler/outbox;
- nenhum envio real;
- fluxo legado preservado.

Testes necessarios:
- `app/tests/test_consent_log_model_foundation.py`;
- `pytest -q` completo.

## Domain 6C - ConsentLogService foundation

Status:
Proxima sprint recomendada.

Objetivo:
Criar service minimo para registrar e consultar consentimentos, ainda sem decidir envio real.

Arquivos provaveis:
`app/services/consent_log_service.py`, testes de service e docs.

Escopo futuro esperado:
- criar consentimento por workspace/contact/channel/destination;
- consultar historico;
- consultar consentimento mais recente;
- respeitar isolamento por workspace;
- nao conectar com scheduler/outbox;
- nao chamar Meta/WhatsApp;
- nao alterar webhook/parser ou `Reminder`.

## Atualizacao Domain 6C - ConsentLogService foundation

Status:
Concluido.

Objetivo:
Criar service minimo para registrar e consultar consentimentos, ainda sem decidir envio real.

Arquivos envolvidos:
`app/services/consent_log_service.py`, `app/tests/test_consent_log_service.py` e docs.

Entregue:
- criar consentimento por workspace/contact/channel/destination;
- registrar revogacao append-only;
- consultar historico;
- consultar consentimento mais recente;
- resolver estado `granted`, `revoked`, `expired` ou `unknown`;
- respeitar isolamento por workspace;
- nao conectar com scheduler/outbox;
- nao chamar Meta/WhatsApp;
- nao alterar webhook/parser ou `Reminder`.

Criterios de aceite:
- nenhum envio real;
- nenhuma migration nova;
- historico preservado;
- testes direcionados de service;
- fluxo legado preservado.

## Domain 6D - ConsentLog compatibility and safety tests

Status:
Concluido.

Objetivo:
Reforcar protecoes de compatibilidade antes de qualquer `DeliveryGuard`.

Arquivos envolvidos:
`app/tests/test_consent_log_safety.py` e docs de dominio.

Entregue:
- garantir que `ConsentLogService` nao cria outbox, jobs ou lembretes;
- garantir que scheduler legado ignora consent logs;
- garantir que webhook/parser nao dependem de consent logs;
- garantir que `granted` nao significa autorizacao de entrega;
- garantir que `unknown` e `expired` nao sejam interpretados como liberacao futura;
- garantir isolamento por workspace em cenarios cross-table.

Resultado:

- 15 cenarios coletados validam ausencia de side effects e independencia do fluxo legado;
- nao houve migration, model, outbox, job, provider ou integracao de entrega;
- `granted` continua sem valor de autorizacao operacional.

Proxima sprint recomendada: `Domain 7A - Opt-out domain and guard design`.

## Domain 7A - Opt-out domain and guard design

Status:
Concluido.

Arquivos envolvidos:
`docs/OPT_OUT_GUARD_DESIGN.md` e docs de dominio.

Entregue:

- design de `OptOutLog`, `OptOutService` e `OptOutGuard`;
- regras de precedencia, escopo, isolamento e idempotencia futura;
- matriz conceitual com `ConsentLog` e plano 7B a 7E;
- requisitos de seguranca, LGPD e producao ainda pendentes.

Nao houve codigo, migration, model, teste ou integracao. Proxima sprint recomendada: `Domain 7B - OptOutLog model foundation`.

## Domain 7B - OptOutLog model foundation

Status:
Concluido.

Entregue:

- model e tabela `opt_out_logs`;
- migration `0012_opt_out_log_foundation`;
- constraints de channel, scope, action, source e destination;
- indices simples e compostos para consultas futuras;
- relacionamentos com workspace/contact;
- testes de persistencia, append-only, multi-tenancy e ausencia de side effects.

Pendente: `OptOutService`, validacao contact/workspace, resolucao temporal e guard. Proxima sprint recomendada: `Domain 7C - OptOutService foundation`.

## Domain 7C - OptOutService foundation

Status:
Concluido.

Entregue:

- service append-only para opt-out e reentrada;
- enum historico `OptOutState`;
- consultas seguras e isoladas por workspace;
- historico, latest, `as_of` e resolucao deterministica;
- validacoes de tenant, contact, scope, channel, destination, source, reason, metadata e timestamp.

## Domain 7D - Opt-out compatibility and safety tests

Status:
Concluido.

Entregue:

- safety tests para a camada historica de opt-out;
- compatibilidade com fluxos legados sem guard;
- verificacao de isolamento contra consentimento, jobs, outbox e provider;
- cobertura de append-only, multi-tenancy, `as_of`, escopo exato e empate temporal.

Ainda pendente: `OptOutGuard`, regra de bloqueio para `all`, Delivery Eligibility, webhook de opt-out, idempotencia especifica, reavaliacao de jobs/outbox e RBAC. Proxima sprint recomendada: `Domain 8A - Template approval and Template Guard design`.

## Domain 8A - Template approval and Template Guard design

Status:
Concluido.

Entregue:

- design do catalogo `MessageTemplate` em `docs/TEMPLATE_GUARD_DESIGN.md`;
- campos, statuses, categorias, finalidades, versionamento, locale, variaveis e reason codes conceituais;
- fronteiras entre catalogo, guard, renderer, sincronizacao e Delivery Eligibility;
- politicas futuras de workspace, conta externa, ambiente, freshness, auditoria, LGPD e concorrencia.

Pendente: model, migration, constraints, indices e testes de fundacao. Proxima sprint recomendada: `Domain 8B - MessageTemplate model foundation`.

## Domain 8B - MessageTemplate model foundation

Status:
Concluido.

Entregue:

- model/tabela `MessageTemplate` / `message_templates`;
- migration `0013_message_template_foundation`;
- relacionamento bidirecional e nao destrutivo com `Workspace`;
- campos de catalogo, identidade externa opcional, JSON, lifecycle e auditoria;
- constraints, indices e unicidade logica versionada;
- 79 testes de estrutura, dominio, isolamento, versionamento e ausencia de efeitos.

Pendente: service de catalogo, validacoes transacionais e consultas seguras por workspace. Proxima sprint recomendada: `Domain 8C - MessageTemplateService foundation`.

## Domain 8C - MessageTemplateService foundation

Status: concluido.

Entregue:

- service de catalogo interno com isolamento por workspace e identidade logica exata;
- criacao sem upsert, validacao de dominio/JSON/datas e `flush` sem `commit`;
- consultas por ID, workspace, identidade, filtros, versoes e status interno ativo;
- atualizacao controlada de status interno e registro de status externo ja observado;
- nova versao explicita sem sobrescrever, arquivar ou ativar a versao anterior;
- 68 testes de service para isolamento, estados, versoes e ausencia de efeitos de entrega.

Pendente: `TemplateGuard`, renderer, sincronizacao real, snapshot de versao nos jobs, Channel Policy e Delivery Eligibility. A criacao concorrente da mesma versao depende da constraint do banco; lock/estrategia multi-instancia continuam pendentes. O `alembic check` ainda aponta somente o drift historico dos indices de `users`, `reminders`, `pending_reminders` e `message_logs`, fora deste dominio e sem mudanca nesta sprint. Proxima sprint recomendada: `Domain 8D - Template compatibility and safety tests`.

## Domain 8D - Template compatibility and safety tests

Status: concluido.

Entregue:

- 37 safety tests dedicados ao catalogo de templates;
- compatibilidade com Reminder/PendingReminder, rules, jobs, outbox, consentimento e opt-out;
- cobertura de identidade exata, multi-tenancy, versoes, status interno/externo, JSON e ausencia de renderer;
- confirmacao de que status, metadados, ambiente e chaves de template nao autorizam nem produzem entrega.

Pendente: `TemplateGuard` read-only, renderer, sincronizacao, snapshot de versao em jobs, Channel Policy e Delivery Eligibility. O `alembic check` permanece somente com os quatro indices legados conhecidos de `users`, `reminders`, `pending_reminders` e `message_logs`; nao ha drift novo de `message_templates`. Proxima sprint recomendada: `Domain 8E - TemplateGuard foundation`.

## Domain 8E - TemplateGuard foundation

Status: concluido.

Entregue:

- guard read-only com `evaluate()` e resultado estruturado de compatibilidade template-level;
- enums estaveis de decisao e reason code, contexto de identidade exata e versao obrigatoria;
- freshness obrigatoria e configurada no construtor, sem chamada de provider;
- precedencia: identidade, status interno, status externo, freshness, validade, categoria, finalidade e variaveis;
- schema minimo de nomes/requisitos de variaveis, sem renderizacao ou interpretacao completa de tipos;
- 53 testes de contexto, isolamento, status, freshness, validade, variaveis, read-only e provider inexistente.

Pendente: testes de compatibilidade ampliados, integracao futura com jobs, snapshot de versao, renderer, sincronizacao, Consent/OptOut Guard, Channel Policy e Delivery Eligibility. O drift historico do `alembic check` continua limitado aos quatro indices legados, sem diferenca nova de templates. Proxima sprint recomendada: `Domain 8F - TemplateGuard compatibility and safety tests`.

## Domain 8F - TemplateGuard compatibility and safety tests

Status: concluido.

Entregue:

- 30 testes de seguranca para `TemplateGuard` em `app/tests/test_template_guard_safety.py`;
- read-only no catalogo, rules, jobs, outbox, ConsentLog e OptOutLog;
- determinismo, identidade exata sem fallback e precedencia documentada;
- freshness, validade, category, purpose e schema de variaveis sem renderer;
- ausencia de provider, Meta/WhatsApp, outbox e autorizacao de entrega.

Pendente: `OptOutGuard`, ConsentGuard, renderer, sincronizacao de provider, snapshot seguro nos jobs, Channel Policy, Delivery Eligibility, Delivery Guard, RBAC e configuracao de freshness por ambiente. O `alembic check` ainda aponta somente os quatro indices legados conhecidos, sem drift novo de templates. Proxima sprint recomendada: `Domain 9A - OptOutGuard foundation`.

## Domain 9A - OptOutGuard foundation

Status: concluido.

Entregue:

- `OptOutGuard`, contexto e resultado imutaveis com decisoes e reason codes estaveis;
- consulta read-only ao estado do escopo exato e do escopo `all` com um unico `evaluated_at`;
- precedencia conservadora: qualquer `opted_out` aplicavel vence reentrada no outro escopo;
- 34 testes de validacao, tempo, empate, isolamento, read-only e ausencia de integracao externa.

Pendente: safety tests ampliados do guard, ConsentGuard, Channel Policy, renderer, sincronizacao de provider, Delivery Eligibility, Delivery Guard, integracao segura com jobs/outbox, RBAC e regras juridicas. O `alembic check` continua somente com os quatro indices legados conhecidos, sem drift de opt-out. Proxima sprint recomendada: `Domain 9B - OptOutGuard compatibility and safety tests`.

## Domain 9B - OptOutGuard compatibility and safety tests

Status: concluido.

Entregue:

- 23 testes de seguranca em `app/tests/test_opt_out_guard_safety.py`;
- isolamento do fluxo legado, rules, jobs, outbox, consentimento, templates e provider;
- verificacao de scopes exato/all, precedencia conservadora, tempo, empates e multi-tenancy;
- confirmacao de resultado minimizado, read-only e sem autorizacao de entrega.

Pendente: ConsentGuard, Channel Policy, renderer, sincronizacao de provider, Delivery Eligibility, Delivery Guard, integracao segura com jobs/outbox, comandos de opt-out no webhook, RBAC e regras juridicas. O `alembic check` continua somente com os quatro indices legados conhecidos, sem drift de guards. Proxima sprint recomendada: `Domain 10A - ConsentGuard foundation`.

## Domain 10A - ConsentGuard foundation

Status: concluido.

Entregue:

- `ConsentGuard` read-only com contexto e resultado imutaveis;
- consulta exclusiva a `ConsentLogService.resolve_consent_state()` para identidade e tipo exatos;
- reason codes estaveis para `granted`, `revoked`, `expired`, `unknown` e estado inesperado;
- 25 testes de contexto, tempo, empate, isolamento, minimizacao e ausencia de escrita.

Pendente: testes de compatibilidade ampliados do guard, captura operacional de consentimento, composicao com OptOutGuard e TemplateGuard, Channel Policy, Delivery Eligibility, Delivery Guard, integracao segura com jobs/outbox, RBAC e regras juridicas. `satisfied` nao autoriza entrega. O `alembic check` continua limitado aos quatro indices legados conhecidos. Proxima sprint recomendada: `Domain 10B - ConsentGuard compatibility and safety tests`.

## Domain 10B - ConsentGuard compatibility and safety tests

Status: concluido.

Entregue:

- 24 testes de safety em `app/tests/test_consent_guard_safety.py`;
- compatibilidade com legado, rules, jobs, outbox, OptOutGuard e TemplateGuard por separacao explicita;
- verificacao de identidade exata, tipo sem fallback, tempo, expiracao, empate, multi-tenancy e resultado minimizado;
- confirmacao read-only para logs e artefatos operacionais, sem autorizacao completa de entrega.

Pendente: Channel Policy, composicao de guardrails por Delivery Eligibility, Delivery Guard, captura operacional de consentimento, integracao segura com jobs/outbox, renderer, sincronizacao de provider, RBAC e regras juridicas. O `alembic check` continua limitado aos quatro indices legados conhecidos. Proxima sprint recomendada: `Domain 11A - Channel Policy design`.

## Domain 11A - Channel Policy design

Status: concluido.

Entregue:

- `docs/CHANNEL_POLICY_DESIGN.md` com a proposta de `ChannelPolicyRule` e tabela futura `channel_policy_rules`;
- campos, constraints, identidade, historico, indices e isolamento multi-tenant documentados;
- matching fail-closed com channel/environment exatos, purpose/role explicitos ou `all`, vigencia inclusiva e `deny` vencedor em empate;
- fronteiras claras entre politica interna, provider, template, consentimento, opt-out e entrega.

Pendente: model, service, safety tests e guard de Channel Policy; Delivery Eligibility, Delivery Guard, integracao com jobs/outbox, provider capability, quiet hours, frequencia, RBAC, cache e regras juridicas. O `alembic check` continua limitado aos quatro indices legados conhecidos. Proxima sprint recomendada: `Domain 11B - ChannelPolicyRule model foundation`.

## Domain 11B - ChannelPolicyRule model foundation

Status: concluido.

Entregue:

- model e tabela `channel_policy_rules` isolados por workspace;
- migration `0014_channel_policy_rule_foundation` com upgrade e downgrade reversiveis;
- constraints para dominios, campos nao vazios, motivo limitado e periodo de vigencia coerente;
- indices tenant-scoped para workspace, channel/environment, status e matching;
- relacionamento `Workspace.channel_policy_rules` sem cascade destrutivo;
- testes de estrutura, valores validos/invalidos, isolamento, efeitos colaterais e metadata da migration.

Pendente: `ChannelPolicyService`, prevencao transacional de duplicata exata, safety tests ampliados, `ChannelPolicyGuard`, Delivery Eligibility e Delivery Guard. Nao ha unique constraint na fundacao, seed, regra default, RBAC, cache, provider capability ou integracao com jobs/outbox. O drift historico do Alembic permanece limitado aos quatro indices conhecidos. Proxima sprint recomendada: `Domain 11C - ChannelPolicyService foundation`.

## Domain 11C - ChannelPolicyService foundation

Status: concluido.

Entregue:

- `ChannelPolicyService` para criacao, consultas por ID/workspace, listagens administrativas e candidatas;
- validacao de workspace, dominios fechados, trim, timestamps UTC, periodo, source, reason e metadata JSON;
- prevencao de duplicata exata por pre-filtro tenant-scoped e comparacao estrutural de metadata em Python;
- listagem de candidatas ativas, vigentes e compativeis por igualdade ou wildcard explicito;
- atualizacao de status e de vigencia somente em `draft`, sempre com `flush()` e sem update generico;
- 41 testes de service e compatibilidade com os dominios relacionados.

Pendente: testes de seguranca ampliados, `ChannelPolicyGuard`, Delivery Eligibility, Delivery Guard, integracao com jobs/outbox, RBAC, cache/invalidation, provider capability, quiet hours e frequencia. O service nao resolve conflito, nao aplica default deny e nao cria regra default. Alembic segue em `0014`; o `alembic check` continua limitado aos quatro indices legados conhecidos. Proxima sprint recomendada: `Domain 11D - ChannelPolicyService compatibility and safety tests`.

## Domain 11D - ChannelPolicyService compatibility and safety tests

Status: concluido.

Entregue:

- 17 safety tests em `app/tests/test_channel_policy_service_safety.py`;
- verificacao de compatibilidade com legado, reminders, rules, jobs, outbox, templates, guards e provider;
- verificacao de duplicata exata, metadata estrutural, conflitos, isolamento multi-tenant e risco de concorrencia sem unique constraint;
- verificacao de vigencia inclusiva, UTC para datetimes ingenuos, determinismo e consultas read-only;
- verificacao de updates restritos, rollback do chamador, ausencia de update generico e API sem metodos perigosos.

Pendente: `ChannelPolicyGuard`, seus safety tests, Delivery Eligibility, Delivery Guard, integracao com jobs/outbox, RBAC, cache/invalidation, provider capability, quiet hours e frequencia. Default deny ainda nao opera e conflitos ainda nao sao resolvidos. Alembic segue em `0014`; o drift historico permanece limitado aos quatro indices legados. Proxima sprint recomendada: `Domain 11E - ChannelPolicyGuard foundation`.

## Domain 11E - ChannelPolicyGuard foundation

Status: concluido.

Entregue:

- `ChannelPolicyGuard` read-only com contexto e resultado imutaveis;
- default deny de Channel Policy sem persistencia ou efeito operacional;
- resolucao deterministica de especificidade e empate por deny;
- result codes `channel_policy_allowed`, `channel_policy_denied`, `no_matching_policy` e `state_indeterminate`;
- tratamento fail-closed de candidatos estruturalmente inesperados;
- testes de matching, conflitos, duplicatas, ordem, isolamento tenant-scoped e ausencia de mutacao.

Pendente: safety tests ampliados do guard, Delivery Eligibility, Delivery Guard, integracao com jobs/outbox, composicao com template/consent/opt-out, RBAC, cache/invalidation, provider capability, quiet hours e frequencia. `allowed` nao autoriza entrega e `deny` nao executa bloqueio operacional. Alembic segue em `0014`; o drift historico continua limitado aos quatro indices legados. Proxima sprint recomendada: `Domain 11F - ChannelPolicyGuard compatibility and safety tests`.

## Domain 11F - ChannelPolicyGuard compatibility and safety tests

Status: concluido.

Entregue:

- 33 testes safety em `app/tests/test_channel_policy_guard_safety.py`;
- isolamento do legado e ausencia de mutacao em reminders, rules, jobs, outbox, consentimento, opt-out e templates;
- default deny sem persistencia, allow sem autorizacao operacional, deny sem bloqueio operacional e indeterminate fail-closed;
- prioridade `exact/exact > exact/all > all/exact > all/all`, conflitos por deny e menor ID deterministico;
- verificacao de consulta unica, contexto concreto, UTC, isolamento tenant-scoped e resultado minimizado.

Pendente: `Domain 12A - Delivery Eligibility design`, inicialmente documental; depois Delivery Guard, integracao com jobs/outbox, composicao de template/consent/opt-out, RBAC, cache/invalidation, provider capability, quiet hours e frequencia. Alembic segue em `0014`; o drift historico permanece limitado aos quatro indices legados.

## Domain 12A - Delivery Eligibility design

Status: concluido.

Entregue:

- design do futuro `DeliveryEligibilityService`;
- contexto canonico e subcontextos derivados para quatro guards obrigatorios;
- instante unico de avaliacao e recomendacao de sessao/transacao read-only compartilhada;
- matriz de decisao `eligible`, `not_eligible` e `indeterminate`;
- precedencia de bloqueios explicitos, reasons multiplas e ordem canonica;
- resultado agregado minimizado e separacao estrita de Delivery Guard e execucao;
- matriz de purpose para consent type e opt-out scope, aprovada na Domain 12A.1 e centralizada em `docs/DELIVERY_ELIGIBILITY_PURPOSE_MAPPING_DECISION.md`.

## Domain 12B - DeliveryEligibility foundation

Status: concluido.

Entregue:

- service read-only com quatro guards obrigatorios e API publica limitada a `evaluate`;
- contexto canonico, instante unico UTC e construcao interna dos quatro subcontextos;
- mapeamento imutavel dos cinco purposes aprovados, sem `authentication` ou fallback;
- matriz agregada `eligible`, `not_eligible` e `indeterminate`, sem short-circuit normal;
- reasons canonicas, primary reason deterministica e summaries minimizados;
- validacao fail-closed de contratos retornados e propagacao de excecoes inesperadas;
- testes centrais de mapeamento, multi-tenancy, tempo, agregacao, imutabilidade, minimizacao e contratos invalidos.

Domain 12C concluida: safety tests ampliados comprovam isolamento do legado, ausencia de writes em tabelas reais, integracao dos quatro guards reais, regressao protegida de scheduler e ausencia de ativacao operacional.

Permanecem pendentes: politica propria para `authentication`, possivel subdivisao de `follow_up`, validacao PostgreSQL, snapshot transacional, Delivery Guard, idempotencia, locks, outbox, provider capability, destination validation e integracao operacional. Alembic segue em `0014`; o drift historico continua limitado aos quatro indices legados.

## Domain 13A - Delivery Guard design

Status: concluido.

Entregue:

- design de `DeliveryGuard.evaluate(context)` estritamente read-only;
- decisions `passed`, `blocked` e `indeterminate` com precedencia fail-closed;
- contexto canonico, eligibility evidence da mesma operacao, freshness e binding;
- matriz real de status do job, tentativas, lock/lease, idempotencia e outbox;
- fronteira explicita entre guard, claim, preparacao transacional, dispatcher e provider;
- inventario de lacunas do schema e plano de evolucao;
- separacao de destination, provider capability, delivery window, frequency e rate limit em foundations proprias.

Pendente antes do core:

- definir contrato canonico job/outbox e chave idempotente de preparacao;
- definir lease/expiracao/owner e claim atomico;
- tornar tentativas nao ambiguas;
- definir snapshot tenant-scoped de environment, destination e provider route;
- definir binding completo da eligibility e politica de freshness;
- validar estrategia em PostgreSQL.

Proxima sprint: `Domain 13A.1 - Delivery preparation schema and binding decision`, documental.

## Domain 13A.1 - Delivery preparation schema and binding decision

Status: planejado.

Objetivo: fechar, sem implementar, o contrato persistente e transacional necessario para que o futuro Delivery Guard possa produzir `passed` util e para que a preparacao resolva concorrencia com seguranca.

Escopo:

- binding `ReminderJob` <-> `OutboundMessage` tenant-scoped;
- idempotency key canonica da preparacao;
- lease, owner, expiracao, token/version e claim condicional;
- invariantes de `attempt_count`, `max_attempts` e `next_attempt_at`;
- snapshot/referencia de environment, destination e provider route;
- binding e freshness de eligibility;
- compatibilidade com legado e plano PostgreSQL.

Nao implementar migration, service, worker, scheduler ou provider nesta decisao.

## Domain 13B - DeliveryGuard core foundation

Status: bloqueado ate 13A.1 e eventual foundation de schema.

Escopo futuro: implementar somente a avaliacao read-only e tenant-scoped definida em `docs/DELIVERY_GUARD_DESIGN.md`, sem claim, outbox, dispatcher ou provider.

## Domain 13C - DeliveryGuard compatibility and safety tests

Status: futuro.

Escopo futuro: provar fail-closed, read-only, multi-tenancy, freshness, estados de job, tentativas, lock/outbox observaveis, minimizacao e ausencia de integracao externa.

## Domain 14 - Claim, lease e idempotencia transacional

Status: futuro.

Itens: claim atomico, lease, lock owner, expiracao, revalidacao, unique constraint, criacao/reuso de outbox e testes reais de concorrencia PostgreSQL.

## Domain 15 - Destination e provider capability

Status: futuro.

Itens: destination validation, allowlist, provider route, capability, environment, numeros controlados e kill switch tenant-scoped.

## Domain 16 - Delivery windows, frequency e rate limits

Status: futuro.

Itens: quiet hours, janela util, frequencia por contato/workspace/route, quotas e rate limits concorrentes.

## Domain 17 - Delivery orchestration

Status: futuro.

Itens: composicao de eligibility e guard, transacao, claim, revalidacao, outbox, auditoria e handoff para dispatcher, sem acoplar provider ao dominio.

## Atualizacao Domain 13A.1 - Delivery preparation schema and binding decision

Status: concluido.

Decisoes fechadas:

- reverse link `OutboundMessage.reminder_job_id` canonico;
- cardinalidade 0..1 e unique atomica por job;
- workspace/FK composta na outbox;
- link antigo deprecado e sem dual-write permanente;
- lease com `locked_at`, `locked_by`, `lock_expires_at` e `lock_token`;
- tentativa do job para preparacao e tentativa da outbox para dispatch;
- environment persistido no job e copiado para outbox;
- destination generica, purpose e route snapshot na outbox;
- eligibility evidence in-memory, binding completo e freshness configuravel;
- migration faseada, backfill fail-closed e validacao PostgreSQL obrigatoria.

## Domain 13B - Delivery preparation schema foundation

Status: concluido.

Objetivo:

- alterar models sem ativar runtime;
- criar migration aditiva;
- adicionar colunas nullable de transicao;
- criar unique/FK/checks e indices aprovados quando seguros;
- preservar o scheduler/outbox legado;
- testar upgrade/downgrade e banco limpo;
- nao implementar claim, DeliveryGuard, orquestracao ou provider.

Modelo recomendado: GPT-5.6 Sol. Reasoning: Extra High.

Entregue:

- migration `0015_delivery_preparation_schema_foundation`;
- reverse link canonico e unique de uma outbox por job;
- workspace direto e FK composta tenant-scoped;
- environment no job e snapshot na outbox;
- destination, purpose, provider/account/route e freshness timestamp na outbox;
- lease fields e checks transitivos;
- checks de attempts sem misturar dispatch;
- backfill e downgrade fail-closed;
- testes de schema real e migration SQLite.

Nao entregue nesta sprint: claim, lease operacional, preparacao, DeliveryGuard, scheduler, dispatcher ou provider.

## Domain 13C - Delivery preparation schema safety tests

Status: concluida, incluindo gate PostgreSQL 13C.1.

Entregue: fixtures e conflitos, PostgreSQL real, constraint transitiva de snapshot/lease, concorrencia de unique e prova de ausencia de ativacao operacional.

## Domain 13D - Claim and lease service design

Status: concluido, somente documental.

Entregue: contrato completo de `ReminderJobClaimService`, APIs, status claimable, clock, `SKIP LOCKED`, SQLite, attempts, owner/token, renewal, heartbeat, release, reclaim, stale worker, transacoes, resultados, erros e testes futuros.

## Domain 13E - Claim and lease service foundation

Status: concluida.

Entregue: tipos de resultado, input validation, update condicional tenant-scoped, owner/token/expiry, attempts, claim individual, batch, compatibilidade SQLite, PostgreSQL basico, renewal/release/validate e ausencia de commit/provider/outbox.

## Domain 13F - Claim and lease PostgreSQL concurrency tests

Status: proxima sprint.

Itens: `UPDATE RETURNING`, `FOR UPDATE SKIP LOCKED`, batches disjuntos, reacquisicao, token antigo, renewal/reclaim race, crashes, timeouts, stale worker e isolamento.

## Domain 13G - Delivery preparation transaction design

Status: futuro, depois da foundation e dos testes PostgreSQL de claim.

Itens: Transacao B, reavaliacao autoritativa, snapshot, unique/reuse de outbox, status, finalizacao da lease e fronteira com DeliveryGuard, sem provider.

## Atualizacao Domain 13C - Delivery preparation schema safety

Status: safety SQLite concluida; PostgreSQL pendente.

Concluido:

- unique em sessao unica, rollback e multiplos nulos SQLite;
- FK composta e cross-workspace SQLite;
- dual-FK, ORM e ausencia de dual-write;
- backfill, downgrade, re-upgrade e banco limpo SQLite;
- lease estrutural, attempts, environment e snapshots;
- compatibilidade legado e ausencia de runtime operacional;
- testes PostgreSQL opt-in implementados.

Pendente e bloqueante:

- executar `base -> head` em PostgreSQL;
- executar `0014 -> 0015 -> 0014 -> 0015` em PostgreSQL;
- aprovar unique concorrente com duas sessoes;
- aprovar FK composta cross-workspace em PostgreSQL;
- aprovar semantica de multiplos `NULL` e `alembic check` PostgreSQL;
- somente depois iniciar claim design/service, lease recovery e preparation transaction.

Continuam futuros: `DeliveryGuard`, `DestinationGuard`, `ProviderCapabilityGuard`, orchestration e producao.

## Atualizacao Domain 13C.1 - PostgreSQL aprovado

Status: concluida.

Concluido:

- escaping seguro de URLs percent-encoded no `ConfigParser` do Alembic;
- preservacao do valor logico da URL;
- capacidade da tabela tecnica de versao para revision IDs atuais;
- backfill `0004` compativel com SQLite e PostgreSQL;
- `base -> head` PostgreSQL;
- ciclo `0014 -> 0015 -> 0014 -> 0015` PostgreSQL;
- FK composta, multiplos `NULL` e unique concorrente com duas sessoes;
- cinco testes PostgreSQL duas vezes, zero skips;
- suite completa `1348 passed` e nenhum drift novo.

Proxima sprint: `Domain 13D - Claim and lease service design`. Continuam fora de escopo claim implementado, recovery, preparacao transacional, DeliveryGuard, scheduler, provider e producao.

## Atualizacao Domain 13D - Claim and lease service design

Status: concluida.

Concluido:

- documento canonico autossuficiente;
- service e cinco APIs fechadas;
- claim individual e batch tenant-scoped;
- clock PostgreSQL e `SKIP LOCKED` decididos;
- SQLite single-worker documentado;
- status, due, attempts e `max_attempts` fechados;
- lease, owner, token, renewal, heartbeat, release e reclaim fechados;
- stale worker, dual-FK, outbox, eligibility e guard tratados fail-closed;
- resultados, falhas, logs, metricas e matriz de testes definidos.

Pendente: implementacao 13E, concorrencia PostgreSQL 13F, preparation transaction 13G, DeliveryGuard, scheduler/orchestration, dispatcher e producao.

## Atualizacao Domain 13E - ReminderJobClaimService foundation

Status: concluida.

Concluido:

- contratos estruturados e validacao de inputs;
- claim individual atomico tenant/environment-scoped;
- batch foundation PostgreSQL com `FOR UPDATE SKIP LOCKED`;
- batch funcional SQLite limitado a um;
- UUID v4 individual por claim/job;
- attempts atomicas e rollback externo;
- renewal foundation;
- release foundation;
- validate foundation read-only;
- reclaim funcional de lease expirada;
- fail-closed para attempts, lease legado/parcial, outbox e dual-FK;
- cobertura SQLite com `65 passed`;
- cobertura PostgreSQL basica com `5 passed` duas vezes;
- regressao PostgreSQL existente com `5 passed`;
- suite normal `1408 passed, 10 skipped`;
- suite PostgreSQL `1418 passed`;
- nenhuma migration, model ou integracao operacional.

Pendente:

- concorrencia pesada com duas ou mais sessoes;
- batches disjuntos e fairness/starvation;
- race renewal versus reclaim;
- release/renew concorrente com token antigo;
- stale worker concorrente;
- lock timeout/deadlock/rollback sob disputa;
- heartbeat e recovery;
- fencing monotonico;
- preparation transaction;
- DeliveryGuard;
- scheduler/orchestration, dispatcher e producao.

Proxima sprint: `Domain 13F - Claim and lease PostgreSQL concurrency safety`.

## Atualizacao Domain 13F - Concorrencia PostgreSQL concluida

Concluido:

- claim concorrente com um vencedor;
- attempts incrementadas somente pelo vencedor;
- limite de attempts preservado sob dez workers;
- batches simultaneos disjuntos;
- demanda superior a oferta sem duplicidade;
- `FOR UPDATE SKIP LOCKED` comprovado com row lock real;
- ordering do conjunto visivel;
- isolamento de workspace e environment;
- reclaim concorrente com um vencedor;
- renew versus reclaim em timelines ativa e expirada;
- stale token bloqueado em validate, renew e release;
- renew versus release sem lease parcial;
- rollback de claim, batch, renew e release;
- lock timeout propagado e rollback pelo chamador;
- outbox canonica, dual-FK divergente e lease legado fail-closed;
- cinco execucoes consecutivas sem flakiness;
- suite PostgreSQL completa com `1431 passed`, zero skips.

Pendente:

- starvation de longa duracao;
- heartbeat automatico;
- fencing monotonico, caso efeitos externos passem a ocorrer sob lease;
- preparation transaction;
- DeliveryGuard implementation;
- scheduler/orchestration;
- dispatcher e provider;
- autorizacao de producao.

Proxima sprint: `Domain 13G - Delivery preparation transaction design`.

## Atualizacao Domain 13G - Transaction design concluido

Concluido:

- contrato canonico do `DeliveryPreparationService`;
- API, inputs, resultados e fronteira transacional;
- separacao entre Transacao A de claim e Transacao B de preparation;
- row lock, owner/token, lease inicial e validacao final;
- clock do banco e `evaluated_at` compartilhado;
- ordem eligibility -> DeliveryGuard -> snapshot -> outbox -> job;
- idempotency key, unique conflict e `AlreadyPrepared`;
- matriz real de status do `ReminderJob`;
- rollback, savepoint, erros de banco e ownership lost;
- TOCTOU residual e obrigacao de revalidacao no dispatch;
- gaps de schema e dependencias futuras.

Pendente:

- Domain 13H: DeliveryGuard implementation;
- Domain 13I: DeliveryGuard safety e PostgreSQL integration;
- Domain 13J: preparation transaction implementation;
- Domain 13K: preparation concurrency safety;
- eventual schema aditivo para gaps comprovadamente bloqueantes;
- preparation orchestrator, heartbeat e recovery;
- dispatcher e send-time revalidation;
- DestinationGuard;
- ProviderCapabilityGuard e provider route resolver;
- rate limits, kill switch e observabilidade operacional;
- staging operacional e autorizacao de producao.

Proxima sprint: `Domain 13H - DeliveryGuard foundation`.

## Atualizacao Domain 13H - DeliveryGuard foundation concluida

Concluido:

- `DeliveryGuard` read-only;
- DTOs de contexto, evidence, checks e resultado;
- decisions `passed`, `blocked`, `indeterminate`;
- reason codes estaveis e precedencia canonica;
- consumo tipado de `DeliveryEligibilityResult`;
- freshness explicita e mesmo `evaluated_at`;
- queries tenant-scoped de job e bindings;
- environment handling;
- production bloqueada;
- base result aggregation;
- cobertura foundation de read-only, determinismo e imutabilidade.

Pendente:

- Domain 13I: matrizes adversariais e PostgreSQL safety do guard;
- capability e destination policies dedicadas;
- preparation transaction e concorrencia;
- send-time revalidation;
- heartbeat e fencing monotonico;
- dispatcher, rate limits e provider;
- autorizacao de producao.

Proxima sprint: `Domain 13I - DeliveryGuard safety`.

## Atualizacao Domain 13I - DeliveryGuard safety concluida

Concluido:

- matrizes adversariais do DeliveryGuard;
- precedencia e ordenacao deterministica de reasons;
- safety de freshness e `evaluated_at`;
- tenant isolation de job, relacionamentos e outbox;
- production blocking;
- deteccao de mutacao, chamadas de Session e autoflush;
- PII sanitization e imutabilidade;
- PostgreSQL tenant/timezone/visibility/row-lock/read-only safety;
- tres execucoes SQLite e duas PostgreSQL sem flakiness;
- suite normal `1579 passed, 28 skipped`;
- suite PostgreSQL obrigatoria `1607 passed`, zero skips.

Pendente:

- `DeliveryPreparationService`;
- concorrencia da preparation;
- DestinationGuard dedicado;
- ProviderCapabilityGuard e resolver autoritativo de route;
- send-time revalidation;
- heartbeat e fencing monotonico;
- dispatcher e provider;
- autorizacao de producao.

Proxima sprint: `Domain 13J - Delivery preparation transaction foundation`.

## Checkpoint Domain 13J

Concluido:

- preparation service foundation;
- ownership inicial e final;
- eligibility e DeliveryGuard na Transacao B;
- outbox insert PostgreSQL/SQLite;
- conflito idempotente e `AlreadyPrepared`;
- update final condicionado e limpeza de lease;
- rollback integral pelo chamador;
- cobertura SQLite e PostgreSQL fundamental.

Pendente:

- concorrencia pesada da preparation e unique race real;
- reclaim/stale worker concorrente;
- heartbeat e fencing monotonico;
- resolver operacional canonico de purpose/route e snapshot builder concreto;
- DestinationGuard e ProviderCapabilityGuard;
- dispatcher, send-time revalidation e producao.

Proxima sprint: `Domain 13K - Delivery preparation PostgreSQL concurrency safety`.

## Domain 13K - Delivery preparation PostgreSQL concurrency safety

Concluido:

- simultaneous preparation com dois e dez workers;
- row-lock safety real em PostgreSQL;
- exactly-one outbox e ID unico compartilhado;
- reclaim versus preparation com commit e rollback;
- stale worker e troca de token durante espera;
- lease expirada durante preparation;
- unique race defensiva com commit e rollback;
- conflito inconsistente fail-closed e savepoint seguro;
- rollback integral de Prepared e Blocked;
- passed versus blocked/indeterminate sem estado misto;
- attempts preservadas pela preparation;
- tenant/environment isolation e production bloqueada;
- cinco repeticoes sem skip, deadlock ou flakiness.

Pendente:

- resolver operacional canonico;
- snapshot builder concreto;
- `prepared_at` e status dedicado de indeterminate;
- template ID/version/fingerprint;
- DestinationGuard e ProviderCapabilityGuard;
- send-time revalidation;
- heartbeat e fencing monotonico;
- dispatcher e producao.

Proxima sprint: `Domain 13L - Delivery preparation context and snapshot design`.

## Domain 13L - Delivery preparation context and snapshot design concluida

Concluido:

- sources of truth e precedencia tenant-scoped;
- API futura do `DeliveryPreparationContextResolver`;
- API futura do `DeliveryPreparationSnapshotBuilder`;
- matrizes completas de contexto, outbox e `AlreadyPrepared`;
- destination, purpose, template, provider route, PII e minimizacao;
- query plan, read-only/no autoflush e testes futuros;
- schema decision Opcao B.

Pendencias em ordem:

1. Domain 13M: schema gaps de purpose/template/route e snapshot auditavel;
2. compatibility/safety SQLite e PostgreSQL da migration;
3. ContextResolver foundation;
4. SnapshotBuilder foundation;
5. integration safety;
6. DestinationGuard;
7. ProviderCapabilityGuard;
8. send-time revalidation;
9. heartbeat/fencing, dispatcher e somente depois producao.

Nenhum resolver, builder, guard, worker, provider ou migration foi criado na
13L. Proxima sprint: `Domain 13M - Delivery preparation snapshot schema
foundation`.

## Domain 13M - Delivery preparation snapshot schema foundation concluida

Concluido:

- preparation purpose schema no job;
- job template binding tenant-scoped;
- job provider/account/route binding environment-aware;
- outbox template identity/version/fingerprint snapshot;
- composite FKs e unique auxiliar de template;
- route e snapshot bundle constraints;
- legacy nullable, zero backfill e downgrade;
- safety SQLite e PostgreSQL real.

Pendente:

1. Domain 13N: ContextResolver;
2. SnapshotBuilder;
3. integracao resolver/builder/preparation;
4. recipient role, normalization version e provider template ID;
5. DestinationGuard e ProviderCapabilityGuard;
6. send-time revalidation;
7. heartbeat, fencing monotonico, dispatcher e producao.

## Domain 13N - DeliveryPreparationContextResolver foundation concluida

Concluido:

- concrete context resolver;
- tenant-scoped Event/Rule/Recipient/Contact/Template resolution;
- canonical destination source e Contact cross-check sem fallback;
- purpose mapping consumption sem inferencia;
- exact template binding e provider route binding resolution;
- no-autoflush, zero second job SELECT e zero additional row locks;
- errors sanitizados e PII-safe DTO repr;
- PostgreSQL resolver/visibility/read-only coverage.

Pendente:

1. Domain 13O: SnapshotBuilder puro e deterministico;
2. integracao concreta resolver/builder/preparation;
3. normalization version e provider template ID no snapshot;
4. DestinationGuard e ProviderCapabilityGuard;
5. send-time revalidation;
6. heartbeat, fencing monotonico, dispatcher e producao.

## Domain 13O - DeliveryPreparationSnapshotBuilder foundation concluida

Concluido:

1. SnapshotBuilder concreto, puro e deterministico;
2. DTO imutavel com template ID/version/fingerprint e idempotency key;
3. SHA-256 namespaced compartilhado sem seed exposta;
4. destination, purpose e provider route copiados sem fallback;
5. campos legados nulos e raw payload proibido;
6. minimizacao de PII no repr e errors/reasons sanitizados;
7. testes de precondicao, pureza, determinismo, nao mutacao e persistencia.

Pendente:

1. Domain 13P: integracao concreta resolver/builder/preparation e safety;
2. registry/rendering canonico para template variables;
3. recipient role, normalization version e provider template ID no snapshot;
4. DestinationGuard e ProviderCapabilityGuard;
5. send-time revalidation;
6. heartbeat, fencing monotonico, dispatcher e producao.

## Domain 13P - Context resolver and snapshot builder integration safety concluida

Concluido:

1. composition point concreto e explicito, sem defaults escondidos;
2. resolver integrado com mesma Session e contexto tenant-scoped;
3. eligibility real consumindo o contexto canonico;
4. DeliveryGuard real consumindo a mesma evidencia e `evaluated_at`;
5. SnapshotBuilder concreto integrado depois do guard;
6. outbox completa e `AlreadyPrepared` com consistencia integral;
7. rollback, ownership, tenant/environment, visibility e row lock validados;
8. no-autoflush de estado externo e zero commit interno;
9. suites SQLite e PostgreSQL completas aprovadas.

Pendente:

1. Domain 13Q: design de template rendering e provider components;
2. template variable rendering canonico;
3. recipient role, normalization version e provider template ID;
4. DestinationGuard e ProviderCapabilityGuard;
5. send-time revalidation;
6. heartbeat e fencing monotonico;
7. dispatcher e producao.

## Domain 13V — concluída

- pipeline explícito após eligibility/guard;
- snapshot/outbox com components, identity e rendered fingerprint;
- `AlreadyPrepared` sem re-rendering e com conflito fail-closed;
- rollback, tenant isolation, ownership e concorrência validados local/PostgreSQL;
- Alembic mantido em 0017; produção não autorizada.

## Próxima sprint — Domain 13W

Design exclusivamente documental de DestinationGuard e ProviderCapabilityGuard.
Não implementar guard, provider, dispatcher, HTTP ou envio nesta etapa.

## Checkpoint Domain 13U - ProviderTemplateComponentBuilder

Concluido:

1. DTOs frozen para provider identity, components, parameters e resultado;
2. header/body e positions canonicos com body obrigatorio;
3. rejeicao de buttons, tipos nao textuais, controls, non-NFC e excesso de tamanho;
4. rendered components fingerprint SHA-256 sobre JSON canonico;
5. exclusao de IDs internos e metadados operacionais do material do hash;
6. testes de determinismo, pureza, PII e compatibilidade conceitual.

Pendente, em ordem:

1. Domain 13V: rendering and provider component integration safety;
2. comparar/copy snapshot e `AlreadyPrepared` sem re-render;
3. DestinationGuard e ProviderCapabilityGuard;
4. send-time revalidation, heartbeat e fencing;
5. dispatcher e producao.

## Domain 13S - DeliveryTemplateVariableResolver foundation concluida

Entregue:

1. registry explicito de variaveis v1;
2. validacao estrita e fail-closed de `variable_schema`;
3. resolucao tenant-scoped de Workspace, Contact e Event;
4. timezone IANA e valores `date`/`time` tipados;
5. execucao read-only, sem autoflush, locks ou efeitos externos;
6. protecao de PII em representacoes, erros e logs;
7. testes SQLite e PostgreSQL, incluindo isolamento e concorrencia basica;
8. zero migration e zero integracao ao pipeline.

Pendente, em ordem:

1. Domain 13T: DeliveryTemplateRenderer foundation;
2. Domain 13U: ProviderTemplateComponentBuilder foundation;
3. Domain 13V: rendering integration safety;
4. DestinationGuard e ProviderCapabilityGuard;
5. send-time revalidation, heartbeat e fencing;
6. dispatcher e producao.

## Domain 13T - DeliveryTemplateRenderer foundation concluida

Entregue:

1. API tipada e DTOs frozen provider-agnostic;
2. parser proprio para placeholders simples em single pass;
3. validacao de variables resolvidas, ordem, positions e tipos v1;
4. formatting explicito `pt_BR` para string, date e time;
5. rendering version exata e content fingerprint estrutural;
6. Unicode NFC, controles, linhas e limites provider-agnostic;
7. PII protegida de `repr`, errors e logs;
8. pureza sem Session, banco, clock, filesystem, rede ou provider;
9. zero migration e zero integracao ao pipeline.

Pendente, em ordem:

1. Domain 13U: ProviderTemplateComponentBuilder foundation;
2. Domain 13V: rendering integration safety;
3. validacao semantica final de fingerprints no composition point;
4. controls de PII persistida;
5. DestinationGuard e ProviderCapabilityGuard;
6. send-time revalidation, heartbeat e fencing;
7. dispatcher e producao.

## Inbound A4 - Inbound processing claim schema foundation concluída

Concluído:

1. `InboundEvent` definido no banco como unidade canônica de claim;
2. owner/token/lease/fence e metadados de tentativa adicionados sem defaults;
3. constraints nomeadas para bundle all-null legado ou bundle inicializado válido;
4. índices de seleção e lease iniciados por workspace/environment;
5. migration `0020` reversível em SQLite e PostgreSQL;
6. upgrade `0019 -> 0020` sem inferência ou backfill;
7. testes de model, migration, compatibilidade, rollback e PostgreSQL aprovados;
8. zero service, worker, endpoint, provider, HTTP ou efeito externo.

Pendente, em ordem:

1. Inbound A5: `InboundProcessingClaimService foundation`;
2. Inbound A6: concorrência PostgreSQL e stale-worker safety;
3. Inbound A7: design de authenticity/account resolution do endpoint;
4. Conversation, Inbox, notification/SLA, read/attended state e IA;
5. Domain 14L permanece preservada e não iniciada;
6. produção não autorizada.

## Domain 13Q - Template rendering and provider components design concluida

Concluido:

1. componentes futuros e APIs conceituais;
2. variable registry e fontes canonicas;
3. tipos, missing policy, placeholders, engine restrita e escaping;
4. timezone, locale e language sem fallback;
5. provider identity, components ordenados e dois fingerprints;
6. recipient role, normalization version e PII;
7. snapshot/timing/boundaries e send-time revalidation;
8. classificacao de schema gaps e sequencia futura.

Pendente, em ordem:

1. Domain 13R: schema foundation para rendering/provider components;
2. Domain 13S: DeliveryTemplateVariableResolver;
3. Domain 13T: DeliveryTemplateRenderer;
4. Domain 13U: ProviderTemplateComponentBuilder;
5. Domain 13V: rendering integration safety;
6. DestinationGuard e ProviderCapabilityGuard;
7. send-time revalidation, heartbeat e fencing;
8. dispatcher e producao.

## Domain 13R - Template rendering and provider component schema foundation concluida

Concluido:

1. migration 0017 reversivel, sem defaults ou backfill;
2. rendering version em MessageTemplate;
3. normalization version em NotificationRecipient;
4. role, normalization version, provider template ID, rendering version e
   rendered fingerprint em OutboundMessage;
5. constraints nomeadas, portaveis e fail-closed para estados novos;
6. compatibilidade all-null para registros e fluxos legados;
7. testes de model, migration, safety, SQLite e PostgreSQL real;
8. zero integracao funcional ou efeito externo.

Pendente, em ordem:

1. Domain 13S: DeliveryTemplateVariableResolver foundation;
2. Domain 13T: DeliveryTemplateRenderer foundation;
3. Domain 13U: ProviderTemplateComponentBuilder foundation;
4. Domain 13V: rendering integration safety;
5. DestinationGuard e ProviderCapabilityGuard;
6. send-time revalidation, heartbeat e fencing;
7. dispatcher e producao.
