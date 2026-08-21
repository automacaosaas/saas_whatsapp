# Domain 14D — Send-time dispatch claim and decision schema foundation

## Objetivo

Criar somente a fundação persistente necessária para um dispatch futuro adquirir
ownership próprio, executar revalidation fenced e representar com segurança uma
tentativa cujo resultado externo seja conhecido, perdido ou ambíguo.

Base obrigatória:

```text
commit: a88ff1e63726114e405462d4ab79dc800aa2b9f6
Alembic: 0017_template_rendering_provider_component_schema_foundation (head)
normal: 2394 passed, 104 skipped
PostgreSQL: 2498 passed, 0 skipped
produção: não autorizada
```

## Princípios obrigatórios

```text
claim de preparação != claim de dispatch
HTTP timeout ou conexão perdida != mensagem certamente não enviada
outbox preparada != autorização atual para enviar
```

A fundação deve ser tenant-scoped, fail-closed e compatível com SQLite e
PostgreSQL. Nenhum valor legado pode receber backfill semântico inferido.

## Estrutura esperada

Preferir uma entidade histórica `OutboundDispatchAttempt` ligada à outbox por
workspace e id. Não reduzir a attempt a um conjunto de campos sobrescrevíveis na
outbox, pois retries, callbacks tardios e outcomes ambíguos precisam preservar a
identidade original.

Cada attempt deve suportar estruturalmente:

- `attempt_id` interno opaco e imutável;
- `provider_request_id` estável e único para a futura invocação;
- owner, token, locked_at e lock_expires_at próprios de dispatch;
- claim ativa, liberada ou perdida;
- decisão `passed | blocked | indeterminate` com reasons e timestamps;
- outcome `not_started | in_flight | accepted | rejected | unknown`;
- timestamps de invocação e registro do outcome;
- `provider_message_id` ligado à attempt quando conhecido;
- uma única attempt não resolvida por outbox;
- índices tenant-scoped para lease/recovery;
- relacionamentos ORM sem lookup cross-workspace.

Uma attempt `in_flight` ou `unknown` não pode ser tratada como falha segura para
retry. O schema deve impedir que ela seja simplesmente liberada e substituída
por novo claim sem reconciliação explícita.

## Compatibilidade

- adicionar migration `0018_send_time_dispatch_claim_decision_schema_foundation`;
- rows legadas da outbox permanecem intactas;
- qualquer vínculo novo em row legada permanece nulo;
- ausência de attempt não autoriza o futuro dispatcher;
- não reinterpretar `outbound_messages.attempt_count` por backfill;
- documentar que o contador legado continua legado e que invocação real futura
  é determinada pelo estado/timestamp da attempt;
- downgrade deve remover somente a fundação 0018 e preservar dados 0017.

## Segurança e integridade

Definir constraints nomeadas para:

- owner/token/request id não vazios;
- lease válida;
- bundle de encerramento do claim;
- bundle completo da decisão e freshness;
- provider invocation somente após decisão `passed` fresca;
- bundles válidos por outcome;
- claim perdida apenas para outcome não resolvido;
- claim liberada nunca com `in_flight` ou `unknown`;
- provider message id apenas em outcome aceito;
- unicidade da identidade da attempt, token e request identity;
- no máximo uma attempt `active` ou `lost` por outbox.

Não persistir destination, body, components, credential, header, URL autenticada
ou payload bruto na nova entidade. Reasons devem ser códigos sanitizados.

## Fora de escopo

Não implementar:

- repository ou service de claim;
- send-time evidence loader;
- `SendTimeRevalidationService`;
- dispatcher, scheduler ou worker novo;
- provider client ou adapter;
- Meta API, HTTP, DNS ou rede;
- callback integration;
- retry automático;
- envio real ou produção.

Não alterar parser, webhook, scheduler, outbox service ou fluxo de produto.

## Testes

Adicionar cobertura direcionada para:

- metadata ORM e schema;
- legacy rows sem backfill;
- tenant binding;
- lease e claim bundles;
- decisão e freshness;
- outcome conhecido, in-flight e unknown;
- bloqueio de segunda attempt não resolvida concorrente;
- liberação segura seguida de nova attempt;
- PII/credentials ausentes do schema;
- upgrade/downgrade/re-upgrade SQLite;
- constraints e índice parcial em PostgreSQL real;
- ausência de drift Alembic.

## Critérios de aceite

- somente arquivos da allowlist;
- uma migration nova, `0018`;
- model foundation sem service funcional;
- nenhum provider, HTTP, dispatcher, worker ou produção;
- nenhuma inferência/backfill semântico;
- testes direcionados e suítes completas aprovados;
- Alembic em `0018_send_time_dispatch_claim_decision_schema_foundation (head)`;
- produção continua não autorizada.

Mensagem de commit recomendada:

```text
Add send-time dispatch schema foundation
```
