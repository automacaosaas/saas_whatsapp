# Domain 13U — ProviderTemplateComponentBuilder foundation

## Checkpoint

- Modelo: `GPT-5.6 Sol`.
- Reasoning: `High`.
- Branch: `main`.
- Commit inicial: `4e589bdc14674e5715913a8793456615df9759c1`.
- Upstream: `origin/main`.
- Working tree inicial: limpa.
- Alembic inicial/final: `0017_template_rendering_provider_component_schema_foundation`.
- Baseline normal: `2013 passed, 96 skipped`.
- Baseline PostgreSQL: `2109 passed, 0 skipped`.
- Produção não autorizada.

Preservar a cadeia Domain 13T: prompt base `693d588`, bootstrap `45eb316` e
final `4e589bd`. O identificador funcional de language é exatamente `pt_BR`;
`pt-BR` pode aparecer somente como descrição de locale, nunca como input.

## Automação obrigatória

Usar os contratos versionados e executar `inspect`, `prepare`, `validate`,
`report`, `checkpoint` ou `finalize` e `next-prompt-context`. Nenhuma operação
faz commit/push oculto. Não executar automaticamente a sprint seguinte.

## Escopo exclusivo

Implementar somente `ProviderTemplateComponentBuilder`, responsável por:

```text
RenderedTemplate + ProviderTemplateIdentity + language + rendering version
-> ProviderTemplateComponents
```

O builder deve ser puro, determinístico, provider-agnostic, imutável, ordenar
semanticamente e calcular `rendered_components_fingerprint`. Não integrar ao
preparation, snapshot, outbox, AlreadyPrepared, scheduler, worker, provider,
HTTP, dispatcher, guards ou envio real.

Criar:

- `app/services/provider_template_component_builder.py`;
- `app/tests/test_provider_template_component_builder.py`;
- teste de contrato separado somente se objetivamente necessário.

Não criar model, migration, endpoint, adapter, payload Meta ou dependência.

## Fontes autoritativas

Ler integralmente os documentos canônicos do spec, os services de resolver,
renderer, snapshot, contexto, preparation/composition, models de template,
outbox, recipient/job, migration 0017 e testes das Domains 13R/13S/13T.
Confirmar DTOs, identity, fields, limites, positions, buttons, fingerprints,
enums, reasons e exceptions no código real. Não supor formatos.

## API e DTOs

API conceitual:

```text
build(rendered_template, provider_template_identity, language, rendering_version)
  -> ProviderTemplateComponents
```

Usar assinatura coerente com DTOs atuais. Preferir nenhum construtor.

Criar `ProviderTemplateIdentity` frozen somente com campos necessários:
internal message template ID, provider, provider template name/ID, `pt_BR`,
template version, template content fingerprint e rendering version. Excluir
account, route, credential, token, URL, destination e payload.

Criar output frozen e provider-agnostic contendo a identidade lógica necessária,
components ordenados e rendered fingerprint. Components e parameters devem ser
DTOs tipados, tuples e valores com `repr=False`; nenhum dict livre ou payload.

## Components v1

Suportar somente header textual opcional e body obrigatório, derivados do
`RenderedTemplate`. Buttons, media, document, image, quick reply, phone number,
URL e payload de button falham fechado. Não inferir header/body nem adicionar
texto default.

Preservar o texto já renderizado: não reexecutar placeholders, formatar datas,
reconverter timezone, normalizar strings, consultar variables ou fazer segunda
passagem. Aceitar somente parameter type `text`.

Ordem canônica: header, body; parameters por position crescente e contígua.
Rejeitar component/position duplicado, lacuna, ordem divergente, field/shape
inválido, valor ausente/vazio e buttons. Não depender de dict/set/value.

## Identity e versões

Validar provider contra o contrato estrutural existente, template name/ID,
template version positiva, language exatamente `pt_BR`, rendering version
exatamente `restricted-components-v1` e fingerprint SHA-256 lowercase de 64
caracteres. Identity, arguments e `RenderedTemplate` devem coincidir. Não há
fallback, default, latest, lookup externo ou capability dinâmica.

O builder não recalcula o template content fingerprint; apenas valida e exige
igualdade com o valor carregado pelo `RenderedTemplate`.

## Rendered components fingerprint

Calcular SHA-256 de UTF-8 sobre JSON canônico com Unicode NFC, compact
separators, `ensure_ascii=False`, object keys determinísticas e arrays em ordem
semântica. Não usar repr, Python hash, pickle, YAML, timestamp, UUID ou random.

Incluir:

- components contract/rendering version;
- provider;
- provider template name e ID;
- language `pt_BR`;
- template version;
- template content fingerprint;
- rendering version;
- components, component type, positions, parameter type e values.

Excluir internal/workspace/job IDs do material canônico, destination, provider
account, route, credentials, retry metadata, owner, lease, seed, logs e HTTP.
Não retornar nem logar o JSON pré-hash. O hash pode refletir PII apenas de forma
criptográfica e deve ser lowercase hexadecimal de 64 caracteres.

## Limites e segurança

Reusar limites fechados do design/renderer: máximo 16 components, 32 parameters,
1024 code points por value, 4096 totais e 20 linhas por parameter. Não inventar
limites específicos de provider. Validar NFC e controles sem transformar o
texto novamente.

PII, rendered text, canonical JSON, fingerprint, template IDs e component values
ficam fora de repr, exceptions, reason codes, logs, report e checkpoint. Não
incluir destination, metadata, clinical data, account, route ou credentials.

## Pureza

O módulo não importa/usa Session, SQLAlchemy, ORM, DB/query, clock, UUID,
random, filesystem, environment, network, provider SDK/client ou payload HTTP.
São permitidos DTOs puros, enum, dataclass, hashlib, json e Unicode. Criar
canários de teste para provar pureza e ausência de efeitos externos.

## Reasons e exceptions

Criar reasons tipados e exception sanitizada para rendered template/identity
inválidos; provider/template name/ID; language/version; template version e
fingerprint; component type/order/position/duplicate/value; body missing;
buttons; tamanho total e fingerprint generation. Bugs inesperados propagam.

## Testes

Cobrir body, header+body, identity, DTO frozen e ordem; identity ausente,
provider desconhecido, name/ID, language, version e fingerprint; body/header,
missing/empty, positions, duplicates, type, malformed e buttons; SHA-256,
lowercase, 64 chars, estabilidade e mudanças em provider/name/ID/language/
version/rendering/components; Unicode/NFC/emoji; PII/repr/errors/logs; pureza;
determinismo; compatibilidade conceitual até `PreparedOutboundSnapshot`, sem
persistir ou construir OutboundMessage.

Regressões direcionadas:

- builder novo;
- renderer;
- variable resolver;
- snapshot builder;
- preparation integration;
- schema foundation/safety 0017;
- regressões de MessageTemplate e OutboundMessage.

Não criar teste PostgreSQL específico. Executar suite normal completa e suite
PostgreSQL obrigatória; totais não podem diminuir.

## Alembic e documentação

Alembic deve permanecer 0017, uma head, sem migration/model/drift novo; somente
os quatro índices históricos podem aparecer no check.

Atualizar apenas os onze documentos autorizados para API, DTOs, identity,
header/body, buttons proibidos, ordem, canonicalização, fingerprint, PII,
pureza, testes, ausência de integração/payload e Domain 13V pendente. Garantir
`pt_BR` como identificador funcional e distinguir claramente `pt-BR` apenas
como descrição humana de locale quando necessário.

## Auditoria e encerramento

Revisar status, diff check/stat/name/full, paths sensíveis, secrets e ausência
de models/migrations/provider/dispatcher/.sprint-cycle. Staging individual.
Commit recomendado: `Add provider template component builder`. Push somente
com todos os gates verdes.

Produzir completion report, report, checkpoint e next-prompt-context. Encerrar
com `main` igual a `origin/main`, working tree limpa e produção não autorizada.

Próxima sprint, sem executar ou gerar prompt:

```text
Domain 13V — Rendering and provider component integration safety
Modelo: GPT-5.6 Sol
Reasoning: Extra High
```
