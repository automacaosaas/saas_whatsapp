# RENDER_STAGING

## Objetivo

Este guia prepara um staging controlado do `saas_whatsapp` no Render.

Este ambiente:

- nao e producao;
- nao deve iniciar trafego real automaticamente;
- deve manter `WHATSAPP_REAL_SEND_ENABLED=false` por padrao;
- deve manter segredos apenas no dashboard/env vars do Render.

## Decisao de runtime

A decisao desta fase e usar Render Web Service com runtime Python nativo.

Motivo:

- o projeto ja expõe a app FastAPI em `app.main:app`;
- o comando de start fica direto;
- migrations podem rodar antes do Uvicorn;
- evita acoplar o primeiro staging ao `Dockerfile`.

O `Dockerfile` continua valido para uso local ou futuro deploy Docker, mas nao e a opcao recomendada para o primeiro staging no Render.

## Pre-requisitos

- repositorio GitHub privado `automacaosaas/saas_whatsapp`;
- branch `main`;
- conta Render com acesso ao repositorio;
- Render Postgres criado para staging;
- variaveis de ambiente configuradas no dashboard do Render;
- webhook ainda nao apontado para usuarios reais.

## Banco Postgres no Render

1. Criar um Render Postgres separado para staging.
2. Copiar a Internal Database URL se o Web Service estiver no mesmo ambiente Render.
3. Configurar essa URL em `DATABASE_URL`.
4. Manter `DB_AUTO_CREATE_TABLES=false`.
5. Rodar migrations antes do app iniciar com `alembic upgrade head`.

O banco de staging nao deve ser o banco local e nao deve compartilhar dados com producao.

## Web Service no Render

Configuracao recomendada:

- Repository: `automacaosaas/saas_whatsapp`;
- Branch: `main`;
- Runtime: Python;
- Build Command: `pip install -r requirements.txt`;
- Start Command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`;
- Health Check Path: `/health`;
- Auto Deploy: opcional; se ativado, revisar variaveis antes do primeiro deploy.

## Environment variables obrigatorias

- `DATABASE_URL`
- `DB_AUTO_CREATE_TABLES=false`
- `APP_BASE_URL`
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

Segredos como `WHATSAPP_APP_SECRET`, `WHATSAPP_ACCESS_TOKEN` e `DATABASE_URL` real devem existir apenas no dashboard do Render.

## Seguranca

- nunca colocar token, app secret ou database URL real no GitHub;
- manter `WHATSAPP_REAL_SEND_ENABLED=false`;
- exigir `WHATSAPP_REQUIRE_SIGNATURE=true` em URL publica;
- usar apenas numero de teste quando chegar a fase de teste real;
- revisar logs para garantir que segredos nao aparecem;
- nao apontar webhook para trafego real antes da validacao controlada.

## Validacao sem trafego real

1. Abrir `https://<render-app>/health`.
2. Verificar logs de startup.
3. Confirmar que `alembic upgrade head` rodou sem erro.
4. Validar `GET /webhook` com challenge.
5. Validar `POST /webhook` com payload assinado manualmente.
6. Validar callback de status mockado.
7. Confirmar que nenhuma mensagem real foi enviada.

## Rollback

1. Manter ou voltar `WHATSAPP_REAL_SEND_ENABLED=false`.
2. Voltar `WHATSAPP_MOCK_MODE=true` se for necessario congelar o ambiente.
3. Reiniciar o Web Service.
4. Revisar logs.
5. Rotacionar segredos se houver suspeita de exposicao.

## render.yaml

Nenhum `render.yaml` foi criado nesta fase.

Motivo:

- o primeiro staging depende de confirmar plano, servico Postgres e permissoes no dashboard;
- criar blueprint agora poderia induzir configuracao operacional antes da revisao manual;
- a configuracao pelo dashboard reduz o risco de segredos ou referencias incorretas no repositorio.

## Proximo passo

Depois que o staging responder `/health`, seguir para `WhatsApp Real 7 - Primeiro teste real controlado`.
