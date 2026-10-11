# Inbound A2 — Inbound persistence services foundation

## Objetivo

Implementar a camada transacional responsável por persistir dados inbound já
validados nos models `InboundEvent` e `InboundMessage` criados pela Inbound A1.
Os services devem ser tenant-scoped, idempotentes, fail-closed e seguros sob
concorrência, sem assumir a responsabilidade de `commit` ou `rollback` do caller.

Base obrigatória:

```text
commit: aa4133c3558ef65a054ddc82034519b1afb4b7e6
Alembic: 0019_inbound_event_message_schema_foundation (head)
normal: 2559 passed, 139 skipped
PostgreSQL: 2698 passed, 0 skipped
produção: não autorizada
```

## Fluxo

```text
evento de entrada validado
→ InboundEventPersistenceService
→ identidade, tenant, deduplicação e registro durável
→ InboundMessagePersistenceService
→ associação, integridade e idempotência da mensagem
→ flush sob transação do caller
→ commit ou rollback exclusivamente pelo caller
```

Nenhuma confirmação externa pode ocorrer antes do commit durável.

## Contratos obrigatórios

Criar dois services independentes:

- `InboundEventPersistenceService`;
- `InboundMessagePersistenceService`.

Cada service deve receber DTO imutável e retornar resultado imutável contendo
somente identificadores locais e estado seguro (`created` ou `existing`). Campos
externos, sender, referências de conteúdo, fingerprints e outros dados sensíveis
não podem aparecer em `repr`, logs ou mensagens de exceção.

Os services devem:

- usar `Session.no_autoflush` durante leituras de identidade e escopo;
- usar `flush` apenas para materializar a escrita necessária;
- nunca chamar `commit` ou `rollback` da transação do caller;
- reconciliar corrida de unique constraint por savepoint local;
- preservar a primeira observação durável em reentregas idempotentes;
- rejeitar, com reason code estável e sanitizado, identidade externa reutilizada
  com payload ou metadados imutáveis incompatíveis;
- rejeitar referência de mensagem a evento inexistente ou fora do mesmo
  workspace/environment/provider/provider account sem revelar a existência de
  dados de outro tenant;
- iniciar registros somente no estado `pending`, sem inferir leitura ou
  atendimento;
- manter o caller apto a continuar ou reverter a transação após conflitos
  reconhecidos.

## Identidade e deduplicação

Evento:

```text
(workspace_id, environment, provider, provider_account_reference,
 provider_event_id)
```

Mensagem:

```text
(workspace_id, environment, provider, provider_account_reference,
 provider_message_id)
```

Uma reentrega idêntica deve retornar o mesmo registro canônico. Reutilizar a
mesma identidade com dados imutáveis conflitantes deve falhar fechado. O
`received_at` local preservado no primeiro registro não deve transformar uma
reentrega posterior, por si só, em conflito.

## Integridade e transação

- uma mensagem deve apontar para o evento exato do mesmo escopo composto;
- evento e mensagem podem ser persistidos na mesma transação do caller;
- conflito ao persistir a mensagem seguido de rollback não pode deixar evento
  parcial;
- rollback do caller após sucesso dos services deve remover todas as escritas;
- concorrência PostgreSQL deve provar um único registro canônico por identidade;
- nenhuma tentativa de recuperação pode executar rollback global da sessão;
- falha desconhecida de banco deve continuar visível ao caller, sem ser
  convertida indevidamente em idempotência.

## Testes obrigatórios

Cobrir em SQLite:

- criação de evento e mensagem com `flush`, sem commit automático;
- rollback integral do caller;
- reentrega idempotente retornando registro existente;
- conflito de identidade com payload/metadados divergentes;
- preservação do primeiro `received_at`;
- isolamento por workspace e environment;
- evento não visível para o escopo da mensagem;
- DTOs, resultados e exceções sem PII ou secrets;
- sessão ainda utilizável após conflito reconhecido;
- nenhum estado de leitura/atendimento criado.

Cobrir em PostgreSQL real:

- duas sessões persistindo simultaneamente o mesmo evento;
- duas sessões persistindo simultaneamente a mesma mensagem;
- um único registro canônico e resultado previsível;
- identidades iguais permitidas em tenants/environments diferentes;
- conflito de payload concorrente falhando fechado;
- rollback do caller sem resíduos;
- integridade composta evento/mensagem;
- nenhuma transação parcial após conflito.

## Documentação

Atualizar apenas o necessário nos documentos permitidos para registrar:

- os dois services e seus contratos transacionais;
- os reason codes e a política de idempotência;
- que recebida não significa lida ou atendida;
- que webhook, processamento, Inbox, notificações e IA continuam futuros;
- que Domain 14L permanece preservada e não iniciada.

Não reescrever `docs/PROJECT_MAP.md` nesta sprint.

## Fora de escopo

Não implementar:

- migration, novo model ou alteração de schema;
- webhook ou endpoint HTTP;
- verificação de assinatura/autenticidade;
- claim worker, retry ou processamento assíncrono inbound;
- `Conversation`, Inbox, read cursor, assignment, SLA ou notifications;
- parser, IA, classificação de intenção ou resposta automática;
- provider client, Meta API, HTTP ou tráfego real;
- dispatcher outbound ou Domain 14L.

## Critérios de aceite

- somente arquivos da allowlist;
- nenhum model ou migration alterado;
- services read/write restritos às tabelas inbound autorizadas;
- caller é o único responsável por commit/rollback;
- idempotência e conflitos têm resultados determinísticos e sanitizados;
- testes direcionados e suítes completas aprovados;
- PostgreSQL obrigatório aprovado;
- Alembic permanece em `0019_inbound_event_message_schema_foundation (head)`;
- nenhuma chamada externa, envio ou produção.

Mensagem de commit recomendada:

```text
Add inbound persistence services foundation
```

Próxima sprint recomendada:

```text
Inbound A3 — Inbound processing claim design
```

Domain 14L permanece independente e não deve ser iniciada nesta execução.
