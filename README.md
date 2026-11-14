# saas_whatsapp

MVP de um assistente de lembretes pelo WhatsApp. O foco atual é o fluxo de texto: receber uma mensagem, interpretar compromisso simples, salvar o lembrete e enviar confirmação e lembrete em modo mock ou via WhatsApp Cloud API.

## O que o projeto faz hoje

- expõe `GET /health`;
- expõe `GET /webhook` para verificação da Meta;
- expõe `POST /webhook` para receber mensagens de texto;
- faz parsing inicial em português brasileiro;
- salva usuários, lembretes e logs de mensagens;
- envia confirmação por texto;
- roda um scheduler com APScheduler para lembretes vencidos;
- permite modo mock para desenvolvimento local sem token real.

## Luvela (painel)

O painel da Luvela fica em `web/` (React + Vite) e conversa com esta API em `/api`, com a sessão num cookie httpOnly.
A especificação do produto está em `docs/MIRA_PRODUCT.md`. Sem `ANTHROPIC_API_KEY`, a Luvela roda em modo demonstração.
O produto se chamava Mira: o nome antigo ficou só nos nomes internos (tabelas `mira_*`, cookie `mira_session`,
variáveis `MIRA_*`, volume `mira-data`, arquivos `docs/MIRA_*.md`).

O site de apresentação (a página em `/` para quem ainda não entrou) também mora em `web/`: a especificação está em
`docs/MIRA_SITE.md`. Ele sai ainda como uma pasta estática, a **vitrine**, para `https://luvela.com.br`
(`npm --prefix web run build:vitrine`); como conferir a pasta está em `web/README.md` e como publicar, em
`docs/PUBLICAR_VITRINE.md`.

Localmente, em dois terminais:

```powershell
# API em http://127.0.0.1:8000
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload

# Painel em http://localhost:5173 (o Vite repassa /api para a porta 8000)
npm --prefix web install
npm --prefix web run dev
```

Para ver como fica publicado, rode `npm --prefix web run build` e abra `http://127.0.0.1:8000`: a própria API serve
o `web/dist` (variável `WEB_DIST_DIR`), com volta para o `index.html` nas rotas do app.

Com Docker, uma única imagem: o Node constrói o painel e o Python serve API e painel em `http://localhost:8000`.

```powershell
docker compose up --build
```

O contêiner roda `alembic upgrade head` ao subir e guarda o SQLite no volume `mira-data` (`/data/app.db`); para
PostgreSQL, defina `DATABASE_URL`. A porta vem de `PORT` (padrão 8000). O limite de tentativas de login usa o IP do
cliente; o `X-Forwarded-For` só vale quando a conexão vem de um IP listado em `FORWARDED_ALLOW_IPS` (padrão
`127.0.0.1`). Atrás de um proxy, defina essa variável com o IP do proxy (vários, separados por vírgula; a versão do
uvicorn usada aqui não aceita faixas CIDR). Nunca use `*`: qualquer cliente poderia inventar o próprio IP.

Em produção (`APP_ENV=production`), toda resposta leva `Strict-Transport-Security`: publique só atrás de HTTPS.

Testes: `.\.venv\Scripts\python.exe -m pytest -q` (API) e `npm --prefix web test` (painel). De ponta a ponta, com
acessibilidade e Lighthouse: `npm --prefix web run e2e` e `npm --prefix web run lighthouse` (veja `web/README.md`).
Avaliações de graça, sem rede: `.\.venv\Scripts\python.exe scripts/run_evals.py selftest all` e `demo all`
(veja `evals/README.md`).

## Documentação da auditoria

- `docs/PROJECT_MAP.md`
- `docs/PRODUCT_SPEC.md`
- `docs/TECHNICAL_BACKLOG.md`
- `docs/RISKS_AND_DECISIONS.md`
- `docs/LOCAL_DATABASE.md`
- `docs/TROUBLESHOOTING.md`
- `docs/STAGING_SETUP.md`
- `docs/STAGING_DEPLOYMENT.md`
- `docs/RENDER_STAGING.md`
- `docs/GIT_AND_SECRETS.md`
- `docs/DOMAIN_CURRENT_STATE.md`
- `docs/DOMAIN_EVOLUTION_PLAN.md`
- `docs/LEGACY_COMPATIBILITY_MAP.md`
- `docs/NICHE_AND_POSITIONING.md`
- `docs/AI_HANDOFF.md`
- `docs/CODEX_PLAYBOOK.md`
- `docs/SPRINT_LOG.md`

## AI / Codex Handoff

Antes de continuar o projeto em outra conta, sessao ou instancia Codex, leia:

- `docs/AI_HANDOFF.md`
- `docs/CODEX_PLAYBOOK.md`
- `docs/SPRINT_LOG.md`

## Stack atual

- Python 3.12 no alvo do projeto;
- FastAPI;
- Uvicorn;
- SQLAlchemy;
- Alembic;
- APScheduler;
- SQLite local;
- PostgreSQL preparado para produção;
- Pytest;
- Docker / Docker Compose.

## Pré-requisitos

- Python 3.10+ para desenvolvimento local;
- `pip`;
- Docker Desktop se quiser subir via container.

## Configuração do `.env`

Copie o arquivo de exemplo:

```powershell
Copy-Item .env.example .env
```

Variáveis principais:

- `APP_TIMEZONE`: timezone padrão de negócio;
- `DATABASE_URL`: banco local ou PostgreSQL;
- `DB_AUTO_CREATE_TABLES`: cria tabelas automaticamente só por conveniência local;
- `WHATSAPP_VERIFY_TOKEN`: token da verificação do webhook;
- `WHATSAPP_ACCESS_TOKEN`: token da Cloud API;
- `WHATSAPP_PHONE_NUMBER_ID`: phone number id da Meta;
- `WHATSAPP_API_VERSION`: versão da Graph API;
- `WHATSAPP_MOCK_MODE`: `true` para desenvolvimento local;
- `WHATSAPP_REAL_SEND_ENABLED`: trava explícita para envio real;
- `WHATSAPP_TEMPLATE_REMINDER_NAME`: template aprovado para lembretes fora da janela;
- `WHATSAPP_TEMPLATE_LANGUAGE`: idioma do template aprovado;
- `WHATSAPP_CUSTOMER_SERVICE_WINDOW_HOURS`: janela de atendimento para texto livre;
- `WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW`: escape controlado para texto fora da janela;
- `OUTBOX_SENDING_STALE_AFTER_MINUTES`: tempo para considerar uma outbox `sending` como presa;
- `SCHEDULER_ENABLED`: liga/desliga o scheduler no processo da API.

Exemplo local:

```env
APP_TIMEZONE=America/Sao_Paulo
DATABASE_URL=sqlite:///./app.db
DB_AUTO_CREATE_TABLES=true
WHATSAPP_VERIFY_TOKEN=change-me
WHATSAPP_MOCK_MODE=true
WHATSAPP_REAL_SEND_ENABLED=false
WHATSAPP_TEMPLATE_REMINDER_NAME=
WHATSAPP_TEMPLATE_LANGUAGE=pt_BR
WHATSAPP_CUSTOMER_SERVICE_WINDOW_HOURS=24
WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW=false
OUTBOX_SENDING_STALE_AFTER_MINUTES=15
SCHEDULER_ENABLED=true
```

Exemplo recomendado para produção:

```env
DB_AUTO_CREATE_TABLES=false
```

## Estratégia de banco

- Alembic é a fonte oficial do schema.
- `create_all()` não roda automaticamente por padrão.
- `create_all()` só roda quando `DB_AUTO_CREATE_TABLES=true`.
- Para produção e ambientes compartilhados, o fluxo recomendado é aplicar migrações com Alembic antes de subir a API.

## Como criar um banco novo do zero

### Fluxo recomendado

1. Copiar e configurar `.env`
2. Aplicar as migrações
3. Subir a API

```powershell
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Se o seu `app.db` local já foi criado anteriormente por `create_all()` sem controle do Alembic, a primeira execução de `alembic upgrade head` pode falhar por conflito de tabelas já existentes. Nesse caso, para ambiente local de desenvolvimento, recrie o banco local ou faça o alinhamento antes de seguir.

## Banco local legado

Se o seu banco local antigo falhar com erro como `table users already exists`, consulte:

- `docs/LOCAL_DATABASE.md`

Resumo dos caminhos:

- se o banco for descartável, o reset local do `app.db` é aceitável em desenvolvimento;
- se o banco tiver dados importantes, use `alembic stamp head` **somente** se o schema atual já for compatível com a migração vigente;
- produção não deve usar reset manual desse tipo.

### Caminho A — reset local descartável

Use quando o `app.db` não tem dados importantes:

```powershell
if (Test-Path .\app.db) { Remove-Item .\app.db }
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

### Caminho B — preservar banco local existente

Use quando quiser manter os dados locais e já souber que o schema está compatível:

```powershell
.\.venv\Scripts\python.exe -m alembic stamp head
.\.venv\Scripts\python.exe -m alembic current
```

### Conveniência local

Se quiser conveniência em desenvolvimento com SQLite local, você pode manter:

```env
DB_AUTO_CREATE_TABLES=true
```

Isso existe para desenvolvimento local e testes manuais simples, não como estratégia de produção.

## Como rodar localmente

### 1. Criar e ativar o ambiente virtual

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Se o `python` do sistema não estiver disponível, use o executável completo da sua instalação.

### 2. Instalar dependências

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Subir a API

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

A API sobe por padrão em `http://127.0.0.1:8000`.

## Como rodar com Docker

```powershell
docker compose up --build
```

Observações:

- o `docker-compose.yml` sobe um contêiner com a API e o painel da Luvela já construído;
- por padrão o container usa SQLite no volume `mira-data`;
- para PostgreSQL, ajuste `DATABASE_URL` e a infraestrutura correspondente.
- o contêiner já roda `alembic upgrade head` ao subir; para ambiente mais próximo de produção, use `DB_AUTO_CREATE_TABLES=false`.
- o compose constrói o estágio `app` do `Dockerfile`; para rodar os testes no Python da imagem, use o estágio `test`:
  `docker build --target test -t mira-test .` e `docker run --rm mira-test` (o que vem depois do nome da imagem vai
  para o pytest, por exemplo `docker run --rm mira-test -q app/tests/test_storage.py`).

## Como testar `GET /health`

### PowerShell

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"
```

Resposta esperada:

```json
{
  "status": "ok"
}
```

## Como testar `GET /webhook`

### PowerShell

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:8000/webhook?hub.mode=subscribe&hub.verify_token=change-me&hub.challenge=123456"
```

Resposta esperada: corpo de texto `123456`.

## Como simular uma mensagem recebida no `POST /webhook`

### PowerShell

```powershell
$body = @{
  object = "whatsapp_business_account"
  entry = @(
    @{
      changes = @(
        @{
          value = @{
            contacts = @(
              @{
                wa_id = "5511999999999"
                profile = @{ name = "Maria" }
              }
            )
            messages = @(
              @{
                id = "wamid-123"
                from = "5511999999999"
                type = "text"
                text = @{ body = "Me lembre amanhã às 9h de tomar o remédio" }
              }
            )
          }
        }
      )
    }
  )
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/webhook" -ContentType "application/json" -Body $body
```

Resposta esperada:

```json
{
  "status": "processed",
  "handled": 1,
  "duplicates": 0,
  "ignored": 0,
  "errors": 0
}
```

Com `WHATSAPP_MOCK_MODE=true`, a confirmação é mockada e registrada em log/outbound no banco.

O `POST /webhook` aplica deduplicação em duas camadas por `whatsapp_message_id` inbound: checagem prévia em aplicação e índice único no banco em `message_logs(direction, whatsapp_message_id)`. Se o mesmo evento chegar novamente, a API responde `200`, incrementa `duplicates` e não cria novo lembrete nem nova confirmação.

## Janela de atendimento e template

- respostas do webhook continuam em texto livre porque nascem de um inbound recém-recebido;
- o scheduler agora decide entre texto livre e template com base no último inbound do usuário;
- fora da janela, o sistema usa `WHATSAPP_TEMPLATE_REMINDER_NAME` quando configurado;
- sem template e com `WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW=false`, o envio falha de forma controlada;
- em modo mock, o retorno indica se o envio teria sido `text` ou `template`.

Consulte `docs/WHATSAPP_REAL_SETUP.md` e `docs/TROUBLESHOOTING.md` para a configuração detalhada.

O webhook também ignora com segurança payloads ainda não suportados ou incompletos, incrementando `ignored` em casos como:

- eventos de status;
- payload sem mensagens processáveis;
- mensagens sem `id`;
- mensagens sem `from`;
- mensagens não-texto;
- texto vazio.

Para investigar falhas outbound e diferenciar webhook vs scheduler, consulte `docs/TROUBLESHOOTING.md`.

## Como testar o webhook local com ngrok

```powershell
ngrok http 8000
```

Depois aponte a URL pública do `ngrok` para `/webhook` no painel da Meta.

## Como rodar os testes

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Como aplicar migrações manualmente

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

## Funcionalidades já prontas

- endpoint de saúde;
- verificação de webhook;
- recebimento de mensagem de texto;
- parser inicial para frases simples;
- criação de usuário;
- criação de lembrete;
- logs inbound/outbound;
- confirmação por mensagem de texto;
- scheduler em processo;
- smoke tests automatizados com modo mock.

## Funcionalidades futuras

- confirmação antes de salvar em casos ambíguos;
- fluxo de múltiplos turnos;
- listar lembretes;
- cancelar lembretes;
- áudio com transcrição;
- imagem com OCR;
- integração real endurecida para produção;
- validação de assinatura do webhook;
- estratégia mais robusta de scheduler e retries.

## Limitações atuais

- o parser ainda é baseado em regras simples;
- o produto ainda não mantém contexto entre mensagens;
- o scheduler roda junto com a API;
- a base não está pronta para produção real sem endurecimento adicional;
- os testes atuais validam principalmente o fluxo mock.

## Privacidade e LGPD

O projeto armazena dados pessoais como telefone, nome e conteúdo de mensagens. Antes de produção, é necessário definir:

- consentimento do usuário;
- retenção de dados;
- fluxo de exclusão/anonymização;
- redução de dados salvos em `raw_payload`.


## Checkpoint atual do MVP

Estado local consolidado do MVP conversacional:

- `GET /health` responde `200` com `{"status": "ok"}`;
- `GET /webhook` valida o token da Meta;
- `POST /webhook` processa texto em modo mock com deduplicacao por `whatsapp_message_id`;
- lembretes claros viram `PendingReminder` antes de criar `Reminder`;
- lembretes incompletos podem ser completados em multiplos turnos;
- `awaiting_confirmation` aceita respostas positivas e negativas curtas e trata ambiguidade sem salvar nem cancelar;
- payload invalido continua retornando `200` com incremento de `ignored`;
- Alembic permanece como fonte oficial do schema local.

## Roadmap futuro de ligacoes

O MVP atual continua focado em WhatsApp por mensagem. O roadmap de ligacoes fica documentado em `docs/VOICE_CALLS_ROADMAP.md`.

## Preparacao para WhatsApp real

Antes de qualquer validacao controlada com Cloud API, consulte `docs/WHATSAPP_REAL_SETUP.md`.

Para preparar um futuro ambiente de staging sem deploy nesta fase, consulte `docs/STAGING_SETUP.md`.

Para o pacote de deploy de staging, requisitos comuns de ambiente, checklist de variaveis, sequencia segura e rollback, consulte `docs/STAGING_DEPLOYMENT.md`.

Esse guia cobre:

- diferenca entre modo mock e modo real;
- variaveis necessarias;
- checklist da Meta;
- checklist de webhook publico;
- teste local com ngrok;
- como voltar para modo mock com seguranca.

## Deploy de staging

Antes de qualquer deploy real, use `docs/STAGING_DEPLOYMENT.md` como referencia principal para:

- requisitos minimos de staging;
- plataformas possiveis sem prender o projeto a um provider agora;
- ordem correta de migrations + startup;
- checklist de variaveis;
- health check;
- rollback para modo seguro.

Antes do primeiro push para GitHub ou do primeiro deploy em provider, revise tambem `docs/GIT_AND_SECRETS.md`.

Para o primeiro staging no Render, use `docs/RENDER_STAGING.md`. O guia define runtime Python nativo, build/start command, variaveis obrigatorias e rollback sem ativar envio real.

## Validacao de assinatura do webhook

O projeto agora suporta validacao opcional do header `X-Hub-Signature-256` no `POST /webhook`.

- em desenvolvimento local, mantenha `WHATSAPP_REQUIRE_SIGNATURE=false`;
- em staging ou ambiente real, ative `WHATSAPP_REQUIRE_SIGNATURE=true` e configure `WHATSAPP_APP_SECRET`;
- o corpo bruto da requisicao deve chegar intacto ao app para a assinatura bater.

Consulte `docs/WHATSAPP_REAL_SETUP.md` para o checklist completo.

## Envio real controlado

O projeto agora possui uma trava explicita de envio real:

- `WHATSAPP_MOCK_MODE=true` continua sendo o padrao seguro;
- `WHATSAPP_REAL_SEND_ENABLED=false` impede disparo real acidental mesmo quando existem credenciais;
- so ative envio real em ambiente controlado com numero de teste da Meta.

Consulte `docs/WHATSAPP_REAL_SETUP.md`.

## Checkpoint antes de trafego real

- o projeto esta pronto para preparacao de teste real controlado, mas ainda nao deve operar em producao;
- o checkpoint consolidado desta fase esta em docs/REAL_TRAFFIC_CHECKPOINT.md;
- a preparacao de staging sem deploy esta documentada em `docs/STAGING_SETUP.md`;
- mantenha WHATSAPP_MOCK_MODE=true como padrao ate concluir ambiente controlado, callbacks e checklist de seguranca.
- a outbox do scheduler agora tem retry/backoff controlado no processo atual.
- outbox `sending` antiga agora entra em recuperacao conservadora antes do retry normal.
- status callbacks agora correlacionam `provider_message_id` com a outbox local.
- ainda nao existe worker dedicado, lock distribuido ou reconciliacao completa entre callback e outbox.

