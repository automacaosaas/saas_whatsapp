# STAGING_DEPLOYMENT

## Objetivo

Este guia prepara o pacote de deploy para staging do projeto `saas_whatsapp`.

Limites desta fase:

- staging nao e producao;
- nenhum deploy real e executado por este guia;
- nenhum segredo deve ir para o Git;
- `WHATSAPP_REAL_SEND_ENABLED` deve permanecer `false` por padrao;
- trafego real nao deve comecar automaticamente.
- o deploy em Render, Railway ou equivalente deve partir de repositorio limpo e sem segredos.

## Plataformas possiveis

O projeto pode ser publicado futuramente em plataformas como:

- Render;
- Railway;
- Fly.io;
- AWS / GCP / Azure;
- VPS simples.

O primeiro staging escolhido para esta fase e Render. O guia especifico fica em `docs/RENDER_STAGING.md`.

## Requisitos minimos do ambiente

- Python 3.12;
- banco PostgreSQL para staging;
- URL publica HTTPS para `/webhook`;
- variaveis de ambiente seguras fora do Git;
- migrations via Alembic antes de iniciar a app;
- health check funcional;
- logs acessiveis;
- capacidade de restart controlado;
- dominio ou URL publica estavel para a callback da Meta.

## Build e start sugeridos

Fluxo generico de staging:

1. instalar dependencias;
2. rodar `alembic upgrade head`;
3. iniciar `uvicorn app.main:app`.

Exemplo de comandos:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Se o staging usar container, o principio continua o mesmo: migrations primeiro, app depois.

## Checklist de variaveis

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

## Exemplo seguro de ambiente staging

```env
APP_ENV=staging
APP_DEBUG=false
APP_BASE_URL=https://staging.example.com
DATABASE_URL=postgresql+psycopg://user:password@host:5432/saas_whatsapp_staging
DB_AUTO_CREATE_TABLES=false
WHATSAPP_MOCK_MODE=false
WHATSAPP_REAL_SEND_ENABLED=false
WHATSAPP_VERIFY_TOKEN=change-in-secret-manager
WHATSAPP_REQUIRE_SIGNATURE=true
WHATSAPP_APP_SECRET=
WHATSAPP_ACCESS_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_API_VERSION=v26.0
WHATSAPP_TEMPLATE_REMINDER_NAME=
WHATSAPP_TEMPLATE_LANGUAGE=pt_BR
WHATSAPP_CUSTOMER_SERVICE_WINDOW_HOURS=24
OUTBOX_SENDING_STALE_AFTER_MINUTES=15
SCHEDULER_ENABLED=true
```

Observacao:

- o exemplo acima mostra formato e nao valores reais;
- segredos devem vir de secret manager ou variaveis do provedor, nunca do Git.
- o repositorio usado pelo provider deve conter apenas arquivos seguros para versionamento.
- proxy HTTPS na frente da app: defina `FORWARDED_ALLOW_IPS` com o IP (ou os IPs) do proxy, nunca `*`. O padrao
  (`127.0.0.1`) so serve quando o proxy roda na mesma maquina; com o proxy em outro conteiner ou servico, sem esse
  ajuste todo mundo aparece com o IP do proxy e divide os mesmos limites de login (um ataque trava todos). Com `*`,
  qualquer cliente inventa o proprio IP no `X-Forwarded-For` e escapa dos limites. Depois de publicar, confira nos
  registros de acesso (`access_logs`) que o IP gravado e o do cliente, nao o do proxy.

## Sequencia segura de staging

1. criar banco PostgreSQL separado para staging;
2. configurar variaveis do ambiente fora do Git;
3. manter `WHATSAPP_REAL_SEND_ENABLED=false`;
4. rodar `alembic upgrade head`;
5. iniciar a app;
6. validar `GET /health`;
7. validar `GET /webhook` com challenge;
8. validar `POST /webhook` com payload mockado e assinatura;
9. validar callback de status mockado;
10. revisar logs e banco;
11. so depois considerar um teste real controlado.

## Checklist anti-acidente

- `WHATSAPP_REAL_SEND_ENABLED=false` por padrao;
- assinatura obrigatoria em URL publica;
- token e secret nunca no Git;
- nao usar numero real de usuario antes do teste controlado;
- nao usar template nao aprovado;
- revisar logs para garantir ausencia de segredos;
- confirmar banco de staging separado do local e da producao.

## Health check e validacoes minimas

### Health

```powershell
Invoke-RestMethod -Uri "https://<staging-host>/health"
```

### Webhook challenge

```powershell
Invoke-WebRequest -Uri "https://<staging-host>/webhook?hub.mode=subscribe&hub.verify_token=<verify-token>&hub.challenge=123456"
```

### Observacoes

- o `POST /webhook` publico deve exigir assinatura quando `WHATSAPP_REQUIRE_SIGNATURE=true`;
- callbacks e payloads invalidos devem continuar respondendo de forma segura.

## Plano de rollback

1. desligar envio real mantendo `WHATSAPP_REAL_SEND_ENABLED=false`;
2. voltar `WHATSAPP_MOCK_MODE=true` se for necessario congelar o ambiente;
3. rotacionar token se houver suspeita de exposicao;
4. reiniciar a app;
5. validar `GET /health`;
6. revisar logs;
7. pausar scheduler se houver risco operacional.

## O que ainda falta antes do primeiro teste real

- escolher a plataforma de staging;
- provisionar banco real de staging;
- configurar secret manager;
- confirmar URL HTTPS publica;
- configurar webhook na Meta;
- validar assinatura em ambiente publico;
- aprovar template;
- definir numero de teste;
- executar teste manual controlado.

## Revisao de Docker e Compose

Estado atual dos arquivos do projeto:

- `Dockerfile` continua suficiente para build simples da app;
- `docker-compose.yml` continua orientado a ambiente local e nao substitui uma decisao real de plataforma;
- staging deve preferir PostgreSQL, migrations explicitas e segredos externos.

Consulte tambem:

- `docs/GIT_AND_SECRETS.md`
- `docs/RENDER_STAGING.md`
- `docs/STAGING_SETUP.md`
- `docs/WHATSAPP_REAL_SETUP.md`
- `docs/REAL_TRAFFIC_CHECKPOINT.md`
