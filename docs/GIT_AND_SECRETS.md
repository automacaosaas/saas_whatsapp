# GIT_AND_SECRETS

## Objetivo

Este guia prepara o projeto `saas_whatsapp` para Git e GitHub antes do staging.

Metas desta etapa:

- evitar vazamento de segredos;
- manter `.env.example` seguro;
- garantir que o primeiro versionamento parta de um workspace limpo.

## O que pode ser versionado

- codigo da aplicacao;
- migrations Alembic;
- documentacao;
- testes;
- `.env.example`;
- `Dockerfile`;
- `docker-compose.yml`, desde que sem segredos.

## O que nao deve ser versionado

- `.env`;
- tokens reais;
- secrets reais;
- `app.db`;
- backups de banco local;
- `.venv`;
- `.pytest_cache`;
- logs;
- arquivos temporarios locais.

## Checklist antes do primeiro commit

- revisar o arquivo `.env` local;
- revisar `.env.example`;
- procurar termos sensiveis como `TOKEN`, `SECRET`, `ACCESS_TOKEN`, `APP_SECRET` e `DATABASE_URL`;
- confirmar `.gitignore`;
- rodar `.\.venv\Scripts\python.exe -m pytest -q`;
- rodar `.\.venv\Scripts\python.exe -m alembic current`;
- confirmar que nao ha banco local, backup ou log indevido entrando no commit.

## Comandos sugeridos

Se o workspace ainda nao for um repositorio Git funcional, use os comandos abaixo manualmente:

```powershell
git init
git status
git add .
git commit -m "Initial MVP and WhatsApp staging preparation"
```

Depois:

1. criar um repositorio privado no GitHub;
2. adicionar o remote;
3. fazer o primeiro push.

Exemplo:

```powershell
git remote add origin <repo-privado>
git branch -M main
git push -u origin main
```

## Recomendacoes

- usar repositorio privado;
- nao subir credenciais;
- configurar secrets apenas no provider de staging;
- ativar protecao de branch depois do push inicial;
- revisar o diff antes de cada commit.

## Estado observado neste workspace

- `.git` existe no diretorio;
- `git status` ainda falha com `not a git repository`;
- isso indica que o diretório atual ainda nao esta utilizavel como repositorio Git funcional;
- essa situacao nao bloqueia a documentacao, mas precisa ser corrigida antes do fluxo real com GitHub e staging.
