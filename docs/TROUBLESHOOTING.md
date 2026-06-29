 # TROUBLESHOOTING

## Objetivo

Este guia ajuda a investigar falhas operacionais do fluxo outbound do MVP `saas_whatsapp`.

## Como identificar erro de envio WhatsApp

Os erros de envio ficam visÃ­veis em dois lugares:

- logs da aplicaÃ§Ã£o;
- tabela `message_logs` com `direction="outbound"`.

Os registros outbound agora carregam contexto mÃ­nimo em `raw_payload`, com chaves como:

- `event`: `outbound_sent` ou `outbound_failed`;
- `source`: `webhook` ou `scheduler`;
- `kind`: `confirmation`, `fallback` ou `reminder`;
- `to`: telefone de destino quando disponÃ­vel;
- `reminder_id`: id do lembrete quando existir;
- `whatsapp_message_id`: id da mensagem inbound quando o envio nasceu do webhook;
- `error`: texto da exceÃ§Ã£o em caso de falha;
- `provider_response`: resposta do modo mock ou da Cloud API quando houve envio.

## Como diferenciar erro do webhook e erro do scheduler

### Webhook

Procure logs com:

- `source=webhook`
- `kind=confirmation` para confirmaÃ§Ã£o de lembrete salvo;
- `kind=fallback` para respostas genÃ©ricas ou de esclarecimento;
- `whatsapp_message_id=...` para relacionar o erro ao evento inbound original.

Mensagens tÃ­picas:

- `Received inbound message`
- `Committed inbound processing`
- `Outbound send failed after commit`

### Scheduler

Procure logs com:

- `source=scheduler`
- `kind=reminder`
- `reminder_id=...`

Mensagens tÃ­picas:

- `Sending due reminder`
- `Due reminder sent`
- `Failed to send due reminder`

## Como verificar logs

### Via terminal local

Suba a API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Depois observe as linhas com:

- `source=webhook`
- `source=scheduler`
- `Outbound send failed after commit`
- `Failed to send due reminder`

### Via banco local

Se estiver usando SQLite local:

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; conn=sqlite3.connect('app.db'); rows=conn.execute(\"select id, direction, content, raw_payload from message_logs order by id desc limit 10\").fetchall(); print(rows); conn.close()"
```

## Como rodar os testes

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## O que significa modo mock

Quando `WHATSAPP_MOCK_MODE=true` ou nÃ£o existe `WHATSAPP_ACCESS_TOKEN`, o envio real nÃ£o vai para a Meta.

Nesse caso:

- o transporte registra log com `mode=mock`;
- o retorno do envio fica em `provider_response`;
- o fluxo funcional continua Ãºtil para testes locais.

## LimitaÃ§Ãµes atuais

- a outbox ja existe para lembretes do scheduler;
- o retry/backoff agora e controlado, mas continua no processo da API;
- ainda nao existe worker dedicado ou fila separada;
- o scheduler continua rodando no processo da API;
- ainda nao existe lock distribuido para multiplas instancias;
- a reconciliaÃ§Ã£o de status detalhado da Meta continua pendente.

## O que ainda Ã© futuro

As prÃ³ximas melhorias de robustez ainda pendentes sÃ£o:

- worker dedicado;
- politica de retry mais avancada;
- reconciliaÃ§Ã£o de status de entrega;
- observabilidade mais forte com mÃ©tricas e alertas.

## Preparacao para Cloud API real

Quando `WHATSAPP_MOCK_MODE=false`, confirme antes de testar:

- `WHATSAPP_ACCESS_TOKEN` preenchido;
- `WHATSAPP_PHONE_NUMBER_ID` preenchido;
- `WHATSAPP_VERIFY_TOKEN` alinhado com a Meta;
- URL publica HTTPS valida apontando para `/webhook`.

Se faltar credencial, o `WhatsAppService` agora falha com erro claro em vez de cair silenciosamente para mock.

Consulte tambem `docs/WHATSAPP_REAL_SETUP.md`.
Para staging sem deploy, consulte `docs/STAGING_SETUP.md`.
Para pacote de deploy e rollback de staging, consulte `docs/STAGING_DEPLOYMENT.md`.
Para staging no Render, consulte `docs/RENDER_STAGING.md`.

## Erros de assinatura do webhook

Se `WHATSAPP_REQUIRE_SIGNATURE=true`:

- falta de `X-Hub-Signature-256` retorna erro seguro e nao processa payload;
- assinatura invalida retorna erro seguro e nao cria usuario, reminder, pending nem `message_log`;
- a assinatura e calculada sobre o corpo bruto da requisicao.

Se a assinatura falhar em ambiente real:

- confirme `WHATSAPP_APP_SECRET`;
- confirme que o corpo nao esta sendo alterado por proxy, gateway ou ferramenta intermediaria;
- confirme que a validacao usa exatamente o payload recebido.

## Falhas no envio real controlado

Se `WHATSAPP_MOCK_MODE=false`:

- sem credenciais, o service falha com erro claro de configuracao;
- com `WHATSAPP_REAL_SEND_ENABLED=false`, o envio real fica bloqueado de forma explicita;
- erros HTTP da Meta retornam falha controlada com status code;
- timeout retorna falha controlada de transporte;
- erro de rede retorna falha controlada de transporte.

Para depurar:

- confirmar `WHATSAPP_REAL_SEND_ENABLED=true` somente em ambiente controlado;
- confirmar `WHATSAPP_API_VERSION` atual na documentacao oficial da Meta;
- confirmar `WHATSAPP_PHONE_NUMBER_ID` e token do numero de teste.

## Falhas por janela de atendimento

Se o envio falhar com erro de janela fechada:

- verificar o ultimo inbound do usuario em `message_logs`;
- conferir `WHATSAPP_CUSTOMER_SERVICE_WINDOW_HOURS`;
- conferir se `WHATSAPP_TEMPLATE_REMINDER_NAME` esta configurado;
- usar `WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW=true` apenas em validacao controlada.

### Como interpretar o outbound log

Os outbound logs agora podem registrar:

- `delivery_mode=text` quando o envio saiu como texto livre;
- `delivery_mode=template` quando o envio caiu para template;
- `template_name=...` quando um template foi escolhido;
- `window_open=true|false` para mostrar a decisao da janela.

### Falha fora da janela sem template

Se `window_open=false` e nao houver template configurado:

- o envio nao deve cair silenciosamente para texto livre;
- o scheduler marca o lembrete como `failed`;
- o erro fica em `message_logs.raw_payload.error`.

## Status callbacks da Meta

### Callback nao chega

- confirmar que o app da Meta esta assinando eventos de status;
- confirmar que a URL publica termina em `/webhook`;
- confirmar que o endpoint publico esta acessivel por HTTPS;
- confirmar que `WHATSAPP_REQUIRE_SIGNATURE` esta coerente com o ambiente.

### Status `failed`

- verificar `message_logs` com `message_type="status"`;
- inspecionar `raw_payload.errors`;
- validar se o numero de teste esta habilitado e se o template existe quando necessario.

### Erro de assinatura em callback de status

- confirmar `WHATSAPP_APP_SECRET`;
- confirmar que o corpo bruto nao foi alterado;
- confirmar que o callback chega com `X-Hub-Signature-256`.

### Payload sem campos esperados

- callbacks sem `id` ou sem `status` nao devem quebrar o webhook;
- o sistema registra o que for possivel e segue respondendo `200` quando a assinatura for valida.

### Status desconhecido

- status fora de `sent`, `delivered`, `read` e `failed` continuam sendo registrados;
- isso ajuda a observar variacoes da Meta antes de modelar estado completo de entrega.

## Outbox e retry controlado

### Como investigar `failed`

- consultar `outbound_messages` por `status="failed"`;
- revisar `last_error`, `attempt_count` e `next_attempt_at`;
- comparar com `message_logs` outbound do mesmo `reminder_id`.

### Como interpretar `attempt_count`, `max_attempts` e `next_attempt_at`

- `attempt_count` mostra quantas tentativas de envio ja foram executadas;
- `max_attempts` define o teto local de retries para a linha;
- `next_attempt_at` indica quando a outbox volta a ficar elegivel;
- se `attempt_count >= max_attempts`, nao ha novo retry mesmo que `next_attempt_at` tenha valor passado.

### Como identificar `sending` presa

- filtrar `outbound_messages` com `status=\"sending\"`;
- comparar `updated_at` com `OUTBOX_SENDING_STALE_AFTER_MINUTES`;
- se `updated_at` estiver muito antigo, a rotina de recuperacao deve reclassificar a linha para `failed`.

### Como verificar `idempotency_key`

- para lembretes do scheduler, o formato atual esperado e `reminder:{reminder_id}:due`;
- o valor deve existir apenas uma vez em `outbound_messages`.

### Como verificar se um callback encontrou a outbox

- consultar `message_logs` com `message_type="status"`;
- verificar `raw_payload.outbox_correlation`;
- `matched` indica que a outbox foi encontrada;
- `not_found` indica callback orfao;
- `outbox_id` aparece no log interno quando a correlacao foi bem-sucedida.

### Como interpretar `delivery_status`

- `delivery_status` fica em `outbound_messages.raw_payload`;
- a progressao esperada e `sent` -> `delivered` -> `read`;
- `failed` pode ser registrado sem apagar um `read` anterior;
- `last_delivery_status_callback` mostra o ultimo status recebido, mesmo fora de ordem.

### Como investigar callback orfao

- confirmar se o `provider_message_id` do callback existe em `outbound_messages.provider_message_id`;
- confirmar se a outbox local ja salvou `provider_message_id` no momento do envio;
- confirmar se o callback chegou depois de limpeza, reset local ou mudanca de banco;
- callback orfao deve continuar retornando `200`, sem criar outbox nova.

### Como lidar com callback fora de ordem

- nao trate `sent` posterior como regressao de `read`;
- revise `status_history` para entender a ordem real de recebimento;
- use `delivery_status` como estado principal consolidado;
- trate `last_delivery_status_callback` apenas como ultimo evento observado.

### Como lidar com callback `failed`

- verificar `outbound_messages.last_error`;
- revisar `raw_payload.delivery_failure_status` e `status_history`;
- se a outbox ja estava `sent`, o sistema nao reabre retry automaticamente nesta fase;
- se a outbox ainda nao estava `sent`, o estado local pode ir para `failed` com backoff normal.

### Como identificar tentativa duplicada

- se o lembrete ja tiver outbox `sent`, o scheduler nao deve reenviar;
- se houver duas linhas com o mesmo `idempotency_key`, a constraint unica falhou e precisa ser investigada.

### Como pausar retries manualmente

- alterar `status` da outbox para `cancelled`;
- manter o `reminder` coerente com a decisao operacional;
- depois disso, a linha deixa de ser elegivel para retry.

### Como interpretar `last_error` de stale recovery

- o valor esperado e `Recovered stale sending outbox. Previous send may be unknown.`;
- isso indica recuperacao conservadora, nao uma confirmacao de falha do provider;
- o retry posterior continua dependendo de `next_attempt_at`, `attempt_count` e `max_attempts`.

### Como voltar para modo mock seguro

- manter `WHATSAPP_MOCK_MODE=true`;
- manter `WHATSAPP_REAL_SEND_ENABLED=false`;
- usar a outbox apenas para validar persistencia e fluxo local.

### Como validar rollback de staging

- reiniciar a aplicacao apos trocar as flags;
- validar `GET /health`;
- reenviar um payload mockado local;
- confirmar ausencia de token ou secret em log;
- confirmar que nao houve tentativa de envio real.

## Problemas comuns de staging e deploy

### Migration falhou em staging

- confirmar `DATABASE_URL` do staging antes de rodar Alembic;
- confirmar que o banco e separado do local e da producao;
- rodar `.\.venv\Scripts\python.exe -m alembic current` depois do `upgrade head`;
- nao usar `DB_AUTO_CREATE_TABLES=true` em staging.

### `DATABASE_URL` incorreta

- validar driver, host, porta, database e credenciais;
- confirmar se o provider exige SSL no PostgreSQL;
- confirmar que a app e o comando de migration usam a mesma variavel.

### Webhook publico com erro

- confirmar URL HTTPS publica terminando em `/webhook`;
- confirmar que `APP_BASE_URL` e a URL publicada esperada;
- validar `GET /webhook` antes de testar `POST /webhook`.

### Erro de assinatura em staging

- manter `WHATSAPP_REQUIRE_SIGNATURE=true` em URL publica;
- confirmar `WHATSAPP_APP_SECRET` no secret manager;
- confirmar que nenhum proxy altera o corpo bruto da requisicao.

### App sobe sem responder health check

- confirmar que a app iniciou apos `alembic upgrade head`;
- revisar logs de boot;
- confirmar porta publica e comando de start.

### Variaveis ausentes

- revisar checklist de `docs/STAGING_DEPLOYMENT.md`;
- confirmar `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_ACCESS_TOKEN` e `WHATSAPP_PHONE_NUMBER_ID`;
- confirmar `WHATSAPP_REAL_SEND_ENABLED=false` antes de qualquer validacao publica.

### Rollback para modo mock

- voltar `WHATSAPP_MOCK_MODE=true`;
- manter `WHATSAPP_REAL_SEND_ENABLED=false`;
- reiniciar a app;
- validar `GET /health`;
- reenviar payload mockado local para confirmar retorno ao modo seguro.

## Problemas comuns no Render

### Erro de build

- confirmar que o Build Command e `pip install -r requirements.txt`;
- confirmar que o repositorio esta na branch `main`;
- revisar logs do Render sem expor segredos.

### Erro de start command

- confirmar que o Start Command e `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`;
- confirmar que o modulo FastAPI e `app.main:app`;
- confirmar que `alembic.ini` esta no diretorio raiz.

### Erro de `$PORT`

- no Render, usar `$PORT` no Start Command;
- nao fixar `8000` em staging Render;
- validar que o Health Check Path esta em `/health`.

### Erro de `DATABASE_URL`

- confirmar se a URL do Render Postgres foi copiada para `DATABASE_URL`;
- preferir a Internal Database URL quando o banco e o Web Service estiverem no Render;
- manter `DB_AUTO_CREATE_TABLES=false`.

### Erro de migration

- revisar logs de `alembic upgrade head`;
- confirmar que o banco e o staging correto;
- confirmar que o schema esperado permanece em `0005_outbound_messages (head)`.

### Erro de health check

- validar `/health` diretamente no navegador;
- conferir se a aplicacao subiu depois das migrations;
- revisar se o Start Command usa `$PORT`.

### Env var ausente

- revisar a lista em `docs/RENDER_STAGING.md`;
- confirmar `WHATSAPP_REQUIRE_SIGNATURE=true`;
- confirmar `WHATSAPP_REAL_SEND_ENABLED=false`.

### Erro de assinatura webhook

- confirmar `WHATSAPP_APP_SECRET` no dashboard do Render;
- confirmar que o corpo bruto da requisicao nao foi alterado por intermediarios;
- confirmar que o header `X-Hub-Signature-256` chega ao app.

### Estado esperado apos retry/backoff controlado

- Alembic local deve estar em `0005_outbound_messages (head)`;
- uma tentativa bem-sucedida do scheduler deve deixar a outbox em `sent`;
- uma falha deve deixar a outbox em `failed` com `attempt_count` incrementado;
- a proxima tentativa deve respeitar o backoff de 1, 5 ou 15 minutos;
- quando `attempt_count >= max_attempts`, a outbox continua `failed`, mas deixa de ser elegivel;
- reminders `cancelled` ou `sent` devem encerrar a outbox em `cancelled`.
- `sending` stale deve virar `failed` sem chamar envio imediatamente.
