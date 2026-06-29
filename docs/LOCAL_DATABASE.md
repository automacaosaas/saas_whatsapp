# LOCAL_DATABASE

## Objetivo

Este documento explica como alinhar um banco SQLite local antigo (`app.db`) com a estratégia atual do projeto, em que o Alembic é a fonte oficial do schema.

## Cenário

Hoje existem dois tipos de banco local possíveis no projeto:

### Banco limpo

É um banco novo, sem tabelas pré-criadas fora do Alembic.

Nesse caso, o fluxo recomendado funciona direto:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### Banco legado

É um banco local criado anteriormente com `create_all()`, antes de o Alembic virar a fonte oficial do schema.

Nesse caso, o banco pode já ter tabelas como:

- `users`
- `reminders`
- `message_logs`

mas ainda não estar versionado no histórico do Alembic.

## Por que acontece o erro `table users already exists`

Quando você roda:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

o Alembic tenta aplicar a migração inicial e criar as tabelas esperadas.

Se o `app.db` já tem essas tabelas, o SQLite retorna erro como:

```text
table users already exists
```

Isso não significa necessariamente que o banco está quebrado. Significa que ele já possui estrutura criada fora do controle do Alembic.

## Caminho A — Reset local descartável

Use este caminho quando:

- o banco local não tem dados importantes;
- você está em ambiente de desenvolvimento;
- é aceitável recriar o banco do zero.

### Vantagens

- fluxo simples;
- elimina divergências antigas;
- deixa o banco alinhado com o Alembic desde o início.

### Riscos

- todos os dados locais do `app.db` serão perdidos.

### Comandos PowerShell

```powershell
if (Test-Path .\app.db) { Remove-Item .\app.db }
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## Caminho B — Preservar banco local existente

Use este caminho quando:

- o banco local já tem dados que você quer manter;
- você sabe que o schema atual do banco é compatível com a migração vigente;
- você não quer recriar o `app.db`.

### O que o `stamp head` faz

`alembic stamp head` **não executa** a migração para criar tabelas.

Ele apenas marca no histórico do Alembic que o banco deve ser considerado como já estando na revisão atual.

### Atenção importante

Só use `stamp head` se o schema existente for compatível com a migração atual.

Se o banco local tiver estrutura divergente, o comando vai registrar o estado como “alinhado” sem realmente corrigir o schema.

### Vantagens

- preserva os dados locais;
- evita reset desnecessário.

### Riscos

- pode mascarar divergências de schema se o banco antigo não corresponder de fato à revisão atual;
- exige mais cuidado e conferência.

### Comandos PowerShell

```powershell
.\.venv\Scripts\python.exe -m alembic stamp head
.\.venv\Scripts\python.exe -m alembic current
```

## Quando usar cada opção

### Use reset local quando

- você está começando do zero;
- o banco é só de desenvolvimento;
- os dados não importam;
- quer o caminho mais seguro para ficar igual ao schema oficial.

### Use `stamp head` quando

- você precisa manter os dados locais;
- você entende o risco;
- você confirmou que a estrutura do banco é compatível com a migração atual.

## O que não fazer

- não usar reset manual em produção;
- não usar `stamp head` às cegas em banco que você não inspecionou;
- não assumir que `stamp head` corrige schema;
- não misturar novamente `create_all()` implícito com Alembic como estratégia principal.

## Recomendação prática

Para desenvolvimento inicial, se o banco local não tiver dados relevantes, prefira o **Caminho A — reset local descartável**.

Para ambientes com dados locais que precisam ser mantidos, use o **Caminho B — preservar banco existente** com cuidado.
