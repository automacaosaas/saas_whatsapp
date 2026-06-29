# STAGING_SETUP

## Objetivo do staging

O staging existe para validar o comportamento real do projeto em ambiente controlado antes de qualquer tentativa de producao.

Para o pacote de deploy, requisitos comuns de infraestrutura e rollback operacional, consulte tambem `docs/STAGING_DEPLOYMENT.md`.
Para o primeiro staging no Render, consulte `docs/RENDER_STAGING.md`.

Regras desta fase:

- staging nao e producao;
- staging deve usar numero de teste da Meta;
- staging deve usar credenciais fora do Git;
- staging deve manter rollback rapido para modo mock;
- staging nao deve iniciar trafego real continuo.

## Requisitos

- Python compativel com o projeto;
- banco PostgreSQL recomendado;
- URL publica HTTPS para `/webhook`;
- variaveis de ambiente configuradas fora do Git;
- logs acessiveis para debug operacional;
- migrations aplicadas via Alembic;
- `GET /health` funcional;
- secret manager ou mecanismo seguro equivalente para segredos.

## Variaveis obrigatorias para staging

- `DATABASE_URL`
- `DB_AUTO_CREATE_TABLES=false`
- `WHATSAPP_MOCK_MODE=false`
- `WHATSAPP_REAL_SEND_ENABLED=false`
- `WHATSAPP_VERIFY_TOKEN`
- `WHATSAPP_REQUIRE_SIGNATURE=true`
- `WHATSAPP_APP_SECRET`
- `WHATSAPP_ACCESS_TOKEN`
- `WHATSAPP_PHONE_NUMBER_ID`
- `WHATSAPP_API_VERSION`
- `WHATSAPP_TEMPLATE_REMINDER_NAME`
- `WHATSAPP_TEMPLATE_LANGUAGE`
- `WHATSAPP_CUSTOMER_SERVICE_WINDOW_HOURS`
- `OUTBOX_SENDING_STALE_AFTER_MINUTES`
- `APP_BASE_URL`

## Checklist antes de subir staging

- rodar `.\.venv\Scripts\python.exe -m alembic upgrade head`;
- confirmar `.\.venv\Scripts\python.exe -m alembic current`;
- rodar `.\.venv\Scripts\python.exe -m pytest -q`;
- confirmar `.env` ou variaveis equivalentes fora do Git;
- confirmar `WHATSAPP_MOCK_MODE=false` e `WHATSAPP_REAL_SEND_ENABLED=false`;
- confirmar `WHATSAPP_VERIFY_TOKEN`;
- confirmar `WHATSAPP_REQUIRE_SIGNATURE=true`;
- confirmar `WHATSAPP_APP_SECRET` vindo de fonte segura;
- confirmar template aprovado se houver teste fora da janela;
- confirmar logs sem segredos;
- confirmar plano de rollback para modo mock.

## Checklist de seguranca

- nunca versionar token, secret ou URL sensivel;
- nunca logar token, secret ou assinatura completa;
- usar assinatura obrigatoria em qualquer URL publica;
- usar apenas numero de teste da Meta;
- manter `WHATSAPP_REAL_SEND_ENABLED=false` ate a janela manual especifica;
- ativar `WHATSAPP_REAL_SEND_ENABLED=true` apenas durante o teste controlado;
- desativar `WHATSAPP_REAL_SEND_ENABLED` imediatamente depois;
- revisar `raw_payload` e logs para garantir ausencia de segredo;
- confirmar que o banco de staging nao reaproveita segredos de producao.

## Checklist de validacao

- validar `GET /health`;
- validar `GET /webhook` com challenge;
- validar `POST /webhook` com assinatura valida;
- validar payload inbound mockado;
- validar payload status callback mockado;
- validar outbox, retry e stale recovery localmente em staging;
- confirmar que nenhum segredo aparece nos logs;
- confirmar que `provider_message_id` e callbacks sao correlacionados sem erro.

## Plano de rollback

- voltar `WHATSAPP_MOCK_MODE=true`;
- voltar `WHATSAPP_REAL_SEND_ENABLED=false`;
- remover token do ambiente local/staging se necessario;
- reiniciar a aplicacao;
- validar `GET /health`;
- validar `.\.venv\Scripts\python.exe -m pytest -q` localmente;
- repetir um payload mockado de webhook para garantir que o ambiente voltou ao modo seguro.

## Comandos base recomendados

### Aplicar migrations

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### Conferir revision atual

```powershell
.\.venv\Scripts\python.exe -m alembic current
```

### Rodar testes

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

### Subir a aplicacao

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Observacoes operacionais

- `DB_AUTO_CREATE_TABLES` deve ficar `false` em staging;
- PostgreSQL e a opcao recomendada para staging;
- `GET /health` continua sendo o check basico atual; `ready` separado permanece backlog;
- rollback rapido para modo mock e obrigatorio antes de qualquer exposicao publica prolongada.
- este guia cobre preparo funcional; o guia `docs/STAGING_DEPLOYMENT.md` cobre empacotamento de deploy e operacao de staging.
