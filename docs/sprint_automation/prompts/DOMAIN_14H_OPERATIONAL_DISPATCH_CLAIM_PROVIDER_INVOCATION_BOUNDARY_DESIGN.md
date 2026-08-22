# Domain 14H — Operational dispatch claim and provider invocation boundary design

## Natureza

Sprint exclusivamente documental. Não alterar Python, testes, models,
migrations, schema, configuração ou comportamento funcional.

## Objetivo

Fechar a fronteira operacional entre uma decisão send-time `passed` e a futura
invocação externa, sem implementar dispatcher, provider adapter, HTTP ou envio.

Base obrigatória:

```text
commit: 95f39ab5583378c1aa6b84e6ae2967b58016643a
Alembic: 0018_send_time_dispatch_claim_decision_schema_foundation (head)
normal: 2485 passed, 122 skipped
PostgreSQL: 2607 passed, 0 skipped
produção: não autorizada
```

## Documento principal

Criar `docs/OPERATIONAL_DISPATCH_AND_PROVIDER_INVOCATION_BOUNDARY_DESIGN.md` e
atualizar somente Markdown relacionado da allowlist.

## Pipeline a fechar

```text
revalidation passed + fenced
-> operational dispatch claim
-> transição fenced para in_flight
-> commit antes da rede
-> provider invocation boundary
-> accepted | rejected | unknown
-> persistência pós-invocação
```

Explicar por que `in_flight` significa que a invocação pode ter começado e por
que crash após seu commit nunca autoriza voltar para `not_started`.

## Responsabilidades

Definir separadamente:

- future dispatcher/orchestrator;
- `OperationalDispatchClaimService` database-only;
- serviço de transição fenced `not_started -> in_flight`;
- provider adapter sem acesso ao banco;
- recorder pós-invocação;
- callback/reconciliation futuros.

Fechar quem controla commit/rollback e proibir transação de banco aberta durante
provider network.

## Claim e lease

Definir aquisição, renovação, release, perda e recovery do claim de dispatch:

- criação tenant-scoped da `OutboundDispatchAttempt`;
- owner/token/lease e database time;
- índice parcial de attempt não resolvida;
- renovação permitida somente antes da invocação;
- comportamento quando lease expira antes ou durante a chamada;
- stale worker e múltiplos workers;
- diferença permanente entre claim de preparation e claim de dispatch.

## Último fence e commit pré-HTTP

Definir um compare-and-set conceitual que só marca `in_flight` quando:

- workspace/outbox/attempt/owner/token coincidem;
- claim está active e lease está válida com margem;
- decisão é `passed` e ainda fresca;
- provider outcome é `not_started`;
- outbox não é terminal e binding permanece exato.

O update deve persistir `provider_outcome=in_flight` e
`provider_invoked_at=database time`, retornar um permit frozen/sanitizado e ser
commitado antes de qualquer DNS/socket/HTTP. Zero rows é falha fechada.

## Invocação e outcome

Definir comando e resultado normalizado do adapter, idempotency/request identity,
timeouts e classificação:

- `accepted`: provider confirmou e retornou message identity;
- `rejected`: resposta definitiva de não aceitação;
- `unknown`: timeout, conexão perdida ou qualquer situação em que aceitação não
  pode ser descartada;
- crash com estado `in_flight`: unresolved, nunca retry cego.

O adapter não decide retry, não consulta banco, não troca destination/template,
não re-renderiza e não persiste outcome.

## Persistência pós-invocação

Fechar CAS por attempt/token/request identity para:

- `in_flight -> accepted`;
- `in_flight -> rejected`;
- `in_flight -> unknown`;
- finalização do claim como `released` quando conhecido;
- claim `lost` para `in_flight/unknown` não resolvido;
- terminalidade e transições proibidas.

Uma resposta real da attempt exata pode ser persistida mesmo se a lease expirar
durante HTTP, mas nunca em outra attempt ou após outcome conflitante.

## Crash matrix

Documentar comportamento antes do claim, após claim, antes/depois da decisão,
após commit `in_flight`, durante HTTP, após resposta e antes/depois da
persistência. Em toda ambiguidade, priorizar não duplicar envio.

## Callback e reconciliação

Definir apenas contratos futuros:

- callbacks tardios nunca reabrem retry;
- correlação exige workspace/provider account/message identity;
- callback conflitante falha fechado;
- unknown sem provider message identity pode exigir reconciliação manual/provider;
- nenhum callback ou reconciliation é implementado nesta sprint.

## Schema gap

Avaliar o schema 0018 sem criar migration. Classificar como bloqueadores ou não:

- owner/token/lease/attempt identity;
- provider request identity;
- `not_started/in_flight/accepted/rejected/unknown`;
- decisão/freshness;
- claim finalization;
- callback correlation;
- reconciliation audit;
- counters/retry schedule;
- impossibilidade de transições históricas por constraint versus CAS de service.

Escolher exatamente:

```text
schema gap bloqueador: sim
-> próxima sprint: schema foundation

schema gap bloqueador: não
-> próxima sprint: operational dispatch claim service foundation
```

## Segurança

- nenhum secret, credential, header, URL autenticada ou raw provider response;
- destination/components fora de `repr`, logs e reason codes;
- tenant/environment/account isolation;
- sem provider client, Meta API, HTTP, DNS ou produção;
- `docs/PROJECT_MAP.md` possui encoding legado inválido e deve permanecer
  intocado nesta sprint não relacionada.

## Critérios de aceite

- somente Markdown da allowlist durante a sprint funcional;
- nenhuma migration, model, service, test ou config;
- APIs/DTOs conceituais e state machine fechados;
- commit pré-HTTP e persistência pós-HTTP separados;
- crash/timeout/unknown e retry cego fechados;
- concorrência, lease e stale worker fechados;
- callbacks/reconciliation apenas desenhados;
- schema gaps classificados e próxima sprint definida;
- suítes existentes continuam verdes;
- Alembic permanece em 0018;
- produção continua não autorizada.

Mensagem de commit recomendada:

```text
Document operational dispatch boundary
```
