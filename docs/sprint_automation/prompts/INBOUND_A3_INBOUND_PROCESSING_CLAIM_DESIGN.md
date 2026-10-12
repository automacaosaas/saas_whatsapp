# Inbound A3 — Inbound processing claim design

## Natureza

Sprint exclusivamente documental. Nenhum código funcional, model, migration,
teste, endpoint, worker, provider ou tráfego real pode ser criado.

Base obrigatória:

```text
commit: 963deea2ac0d0987993828d7cc6c2a4657a8e9c8
Alembic: 0019_inbound_event_message_schema_foundation (head)
normal: 2575 passed, 144 skipped
PostgreSQL: 2719 passed, 0 skipped
produção: não autorizada
```

## Objetivo

Definir o contrato canônico para múltiplos workers processarem eventos inbound
duráveis com ownership temporário, lease, fencing, retries e recuperação após
crash, sem confundir persistência com processamento concluído.

Princípios:

```text
persistência bem-sucedida != processamento concluído
claim exclusivo != efeito exatamente uma vez
```

Exactly-once não deve ser prometido. A garantia futura combina processamento
at-least-once, fencing de mutações, efeitos idempotentes e reconciliação.

## Documento principal

Criar:

```text
docs/INBOUND_PROCESSING_CLAIM_DESIGN.md
```

## Decisões obrigatórias

O documento deve fechar:

1. unidade canônica de claim (`InboundEvent`, `InboundMessage` ou outra);
2. separação entre claim inbound, claim de preparation e claim de dispatch;
3. owner, token, lease, fencing e database time;
4. estados claimable, ativos, terminais e incompatíveis;
5. APIs conceituais de acquire, batch acquire, renew, validate, release,
   success, retryable failure, manual review e dead-letter;
6. predicates tenant/environment-scoped de toda mutação;
7. `FOR UPDATE SKIP LOCKED` no PostgreSQL e limite explícito do SQLite;
8. incremento de attempts e eventual limite máximo;
9. backoff, freshness, reclaim de lease expirada e stale worker;
10. crash antes/depois de efeitos persistentes;
11. erro transitório versus permanente, com códigos sanitizados;
12. eventos duplicados e fora de ordem;
13. idempotência dos efeitos futuros de conversa, notification e workflow;
14. commit/rollback pelo caller;
15. observabilidade sem payload, sender, telefone, token ou PII;
16. necessidade ou não de schema adicional antes da implementação.

## Schema gap

Comparar explicitamente o schema `0019` com o contrato proposto, incluindo:

- `processing_state`;
- `attempt_count`;
- `next_attempt_at`;
- `processed_at`;
- `last_failure_code`;
- owner/locked-by;
- claim token;
- locked-at e expires-at;
- fence/generation monotônico;
- last attempt;
- max attempts;
- processing version;
- constraints de bundle e índices de seleção.

Escolher exatamente uma conclusão:

```text
schema gap bloqueador: sim
→ próxima sprint = Inbound processing claim schema foundation
```

ou:

```text
schema gap bloqueador: não
→ próxima sprint = Inbound processing claim service foundation
```

Não criar migration nesta sprint.

## Concorrência e efeitos

Definir que:

- somente uma identity de claim ativa pode autorizar mutações do evento;
- owner sem token/fence nunca é suficiente;
- token stale nunca finaliza, renova ou libera claim novo;
- lease expirada bloqueia o worker antigo;
- reclaim gera token/fence novos;
- claim não protege efeito externo irreversível iniciado por worker stale;
- efeitos de domínio precisam de chave idempotente persistente;
- processamento inbound não chama provider ou HTTP dentro da transação;
- respostas futuras criam comandos/intents duráveis e entram no pipeline
  outbound oficial;
- outcome desconhecido de efeito externo nunca autoriza retry cego.

## Recuperação e ordering

Fechar comportamento para:

- crash antes de claim commitado;
- crash após claim e antes de efeito;
- crash após efeito idempotente e antes da finalização;
- lease expirada durante processamento;
- redelivery do mesmo evento;
- múltiplas mensagens no mesmo evento;
- eventos fora de ordem;
- dependência causal ainda ausente;
- starvation e poison event;
- transição a `manual_review` ou `dead_letter`.

## Compatibilidade

- A1/A2 continuam válidas;
- `MessageLog` permanece legado;
- recebida/persistida não significa lida ou atendida;
- registros legados não recebem ownership inferido;
- schema futuro nullable deve falhar fechado até normalização explícita;
- Domain 14L permanece preservada e não iniciada;
- `docs/PROJECT_MAP.md` permanece intocado.

## Fora de escopo

Não implementar:

- model, migration, repository, service ou teste;
- claim operacional ou worker;
- webhook, HTTP ou provider;
- Conversation, Inbox, notification ou SLA funcional;
- IA, classificação, workflow ou resposta automática;
- integração outbound ou Domain 14L;
- produção.

## Critérios de aceite

- apenas Markdown e spec versionado da própria sprint;
- documento principal define APIs, DTOs, reason codes e invariantes;
- concorrência, retry, crash recovery, ordering e idempotência fechados;
- schema gap classificado de forma explícita;
- próxima sequência de sprints definida;
- nenhuma migration, model, service ou teste novo;
- suítes existentes continuam passando;
- Alembic permanece em `0019_inbound_event_message_schema_foundation (head)`;
- zero provider, HTTP, envio real ou produção.

Mensagem de commit recomendada:

```text
Document inbound processing claim design
```

Não iniciar automaticamente a sprint seguinte.
