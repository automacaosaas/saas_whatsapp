# Domain 14A — Guard evidence loaders design

## Natureza

Sprint exclusivamente documental. Não alterar código Python, testes, models,
migrations, schema, configuração ou comportamento funcional.

## Objetivo

Definir como DestinationGuard, ProviderCapabilityGuard e a futura revalidação
de compliance receberão evidências autoritativas, atuais, tenant-scoped e
fail-closed, sem permitir que services inventem readiness, capability, policy,
kill switch ou route state.

Base:

```text
commit: 0382fe3aabe0f6a065b224844b3f9f44a4b864ea
Alembic: 0017_template_rendering_provider_component_schema_foundation (head)
normal: 2359 passed, 100 skipped
PostgreSQL: 2459 passed, 0 skipped
produção: não autorizada
```

## Documento principal

Criar `docs/GUARD_EVIDENCE_LOADERS_DESIGN.md` como contrato canônico. Atualizar
somente os documentos relacionados da allowlist quando necessário.

## Contratos obrigatórios

Definir conceitualmente, sem implementação:

```text
DestinationPolicyEvidenceLoader
ProviderCapabilityEvidenceLoader
SendTimeComplianceEvidenceLoader
```

Para cada loader, fechar:

- API, input context, output DTO e erros sanitizados;
- fonte autoritativa de cada campo;
- separação entre banco, configuração versionada e estado operacional;
- tenant e environment isolation;
- cache permitido ou proibido, chave, TTL e invalidação;
- freshness/evaluated_at/valid_until e proibição de validade indefinida;
- indisponibilidade, dado ausente, conflito e precedence entre blocked,
  indeterminate e passed;
- acesso permitido a banco, configuração, cache e provider;
- proibição de credentials, tokens, headers, URLs autenticadas ou PII nos DTOs,
  repr, errors, logs e reports;
- comportamento preparation-time e send-time.

## DestinationPolicyEvidenceLoader

Definir origem e versionamento de destination policy, normalization version,
channel/environment allowlist, regiões, test numbers e real destinations.
Fechar quais dados são relativamente estáveis, quais podem ser cached e como
cross-workspace, policy ausente, versão desconhecida e stale evidence falham
fechado.

## ProviderCapabilityEvidenceLoader

Definir representação autoritativa de:

- provider e provider account reference opaca;
- account readiness;
- route readiness;
- template readiness/identity;
- capability version e source version;
- supported message/language/rendering/component types;
- kill switch e sua versão;
- feature flag e sua versão;
- rate/readiness e sua versão;
- evaluated_at e valid_until independentes por grupo operacional.

Separar catálogo/configuração relativamente estável de readiness operacional
volátil. Preparation não pode fazer HTTP ou transformar o loader em provider
client disfarçado dentro da transação. Consultas futuras a provider, se
existirem, devem ocorrer fora da Transaction B e materializar evidence antes da
avaliação.

## SendTimeComplianceEvidenceLoader

Definir evidence fresca para opt-out, consent e channel policy no instante de
envio. Fechar source of truth, tenant scope, destination/purpose/recipient-role
binding, freshness curta, conflitos e indisponibilidade. Não implementar
dispatcher, revalidation, adapter ou HTTP.

## Preparation-time versus send-time

Fechar explicitamente:

```text
dados relativamente estáveis
-> podem ser carregados no preparation-time

estado operacional volátil
-> precisa ser revalidado no send-time
```

Preparation pode carregar estrutura estável por banco/config/cache local
controlado, mas não faz provider network. Send-time deve obter evidence atual
para compliance, destination, kill switch, account, route, template,
capability, feature e rate/readiness antes do adapter.

## Schema gap

Avaliar necessidade de schema adicional sem criar migration. Classificar cada
gap como bloqueador ou não bloqueador para a foundation dos loaders. A decisão
final deve ser uma destas:

```text
schema gap bloqueador: sim
-> próxima sprint: schema foundation

schema gap bloqueador: não
-> próxima sprint: Domain 14B — Preparation evidence loaders foundation
```

## Não escopo

Não criar service, loader, protocol Python, DTO Python, repository, query,
cache, provider client, endpoint, config, migration, model, dispatcher,
scheduler, retry, adapter, HTTP, tráfego real ou autorização de produção. Não
alterar testes.

## Critérios de aceite

- somente Markdown da allowlist;
- documento define os três contratos e sources of truth;
- cache/TTL/freshness e invalidation fechados;
- blocked versus indeterminate fechado;
- tenant/environment e masking fechados;
- preparation sem rede e sem provider client disfarçado;
- send-time revalidation separada e obrigatória;
- schema gaps classificados;
- sequência 14B/14C/14D confirmada ou ajustada pela decisão de schema;
- suíte existente continua verde;
- Alembic permanece em 0017;
- nenhum secret, credential ou produção.

Mensagem de commit recomendada:

```text
Document guard evidence loaders design
```
