# Automação segura do ciclo de sprints Codex

## Objetivo

`scripts/sprint_cycle.py` coleta fatos, aplica gates fail-closed e produz artefatos locais auditáveis para o ciclo:

```text
prompt versionado
→ execução interativa da sprint
→ relatório estruturado
→ validação de Git, testes, Alembic e safety
→ checkpoint local
→ contexto para o próximo prompt
```

O script não aprova arquitetura. O script não executa automaticamente a próxima sprint.

O script não monitora o Codex indefinidamente. Ele processa o estado quando chamado.

## Limites

A automação:

- não altera código de domínio;
- não cria migrations;
- não executa commit, push, fetch ou comandos destrutivos;
- não chama provider, HTTP, Meta ou produção;
- não habilita envio real;
- não aceita comandos arbitrários vindos do checkpoint;
- não substitui revisão humana ou por IA.

As únicas famílias de subprocessos aceitas pelo spec são `git`, `python -m pytest` e os comandos Alembic explicitamente previstos. Todos usam lista de argumentos, `shell=False`, exit code verificável e timeout configurado.

## Arquivos versionados

- `scripts/sprint_cycle.py`;
- `app/tests/test_sprint_cycle_automation.py`;
- `.vscode/tasks.json`;
- specs em `docs/sprint_automation/sprints/`;
- prompts em `docs/sprint_automation/prompts/`;
- `docs/sprint_automation/completion-report.schema.json`;
- `docs/sprint_automation/checkpoint.schema.json`;
- esta documentação.

## Artefatos locais

Todo runtime fica em `.sprint-cycle/`, ignorado pelo Git:

```text
.sprint-cycle/<sprint-id>/prompt.md
.sprint-cycle/<sprint-id>/preflight.json
.sprint-cycle/<sprint-id>/completion-report.json
.sprint-cycle/<sprint-id>/completion-report.final.json
.sprint-cycle/<sprint-id>/completion-report.md
.sprint-cycle/<sprint-id>/checkpoint.json
.sprint-cycle/<sprint-id>/next-prompt-context.json
.sprint-cycle/<sprint-id>/evidence/*.txt
.sprint-cycle/<sprint-id>/*-checkpoint.zip
```

Templates e schemas são versionados. Relatórios, logs, locks, JSON temporário e pacotes gerados permanecem locais. Nenhum arquivo `latest` mutável é versionado.

## Operações

### `inspect`

Coleta branch, `HEAD`, upstream, tracking ref local, working tree, arquivos alterados e Alembic `current/heads`.

```powershell
.\.venv\Scripts\python.exe scripts\sprint_cycle.py inspect `
  --spec docs\sprint_automation\sprints\domain-13r.json
```

Não altera o repositório e não consulta o remoto em tempo real.

### `validate`

Executa Git diff checks, paths proibidos, secret scan, testes configurados e Alembic em SQLite temporário. Não faz commit nem push.

Working tree limpa:

```powershell
.\.venv\Scripts\python.exe scripts\sprint_cycle.py validate `
  --spec docs\sprint_automation\sprints\domain-13r.json
```

Durante uma sprint, arquivos sujos só podem ser aceitos pela allowlist explícita:

```powershell
.\.venv\Scripts\python.exe scripts\sprint_cycle.py validate `
  --spec docs\sprint_automation\sprints\domain-13r.json `
  --sprint-working-tree
```

O bootstrap do próprio tooling usa `--bootstrap-working-tree`. Os dois modos são mutuamente exclusivos. Arquivo desconhecido, staged inesperado, `.env`, database, log, secret, branch incorreta, upstream divergente, timeout ou comando falho bloqueiam.

`--skip-postgresql` existe somente para validação local explícita de tooling. `checkpoint` e `finalize` nunca pulam PostgreSQL quando o spec o exige.

### `prepare`

Exige base limpa e sincronizada com o tracking ref local, valida o checkpoint ancestral e cria prompt, preflight e template do completion report em `.sprint-cycle/`.

```powershell
.\.venv\Scripts\python.exe scripts\sprint_cycle.py prepare `
  --spec docs\sprint_automation\sprints\domain-13r.json
```

`--force` somente substitui artefatos locais já revisados; nunca limpa Git.

### `report`

Valida um completion report já preenchido contra sprint, `HEAD` e diff Git reais. Não inventa resultados.

```powershell
.\.venv\Scripts\python.exe scripts\sprint_cycle.py report `
  --spec docs\sprint_automation\sprints\domain-13r.json `
  --report .sprint-cycle\domain-13r\completion-report.json
```

### `checkpoint`

Gate final: exige working tree limpa, commit final diferente da base, tracking ref local igual ao `HEAD`, relatório válido, suites exigidas, Alembic válido e secret scan aprovado.

```powershell
.\.venv\Scripts\python.exe scripts\sprint_cycle.py checkpoint `
  --spec docs\sprint_automation\sprints\domain-13r.json `
  --report .sprint-cycle\domain-13r\completion-report.json
```

`finalize` é apenas alias compatível de `checkpoint`. Nenhum deles cria commit ou push.

### `next-prompt-context`

Reúne fatos aprovados da sprint concluída, próximo identificador, gaps, Git, Alembic e hashes dos documentos canônicos.

```powershell
.\.venv\Scripts\python.exe scripts\sprint_cycle.py next-prompt-context `
  --spec docs\sprint_automation\sprints\domain-13r.json `
  --report .sprint-cycle\domain-13r\completion-report.json `
  --output .sprint-cycle\domain-13r\next-prompt-context.json
```

O contexto não cria prompt arquitetural sozinho e não executa código.

## VS Code

As tasks compartilhadas são:

- `Sprint: Inspect Domain 13R`;
- `Sprint: Validate Domain 13R`;
- `Sprint: Prepare Domain 13R`;
- `Sprint: Create Checkpoint Domain 13R`;
- `Sprint: Prepare Next Prompt Context`.

Todas chamam o Python da `.venv`, usam o workspace como `cwd`, exibem erros e não contêm credentials, commit, push ou comando destrutivo.

## Formatos estruturados

### Completion report

O schema versionado está em `docs/sprint_automation/completion-report.schema.json`. O report declara sprint, base/final, resumo, arquivos criados/modificados/removidos, decisões, gaps, safety e próxima sprint.

### Checkpoint

O schema versionado está em `docs/sprint_automation/checkpoint.schema.json`, versão `1`. O checkpoint inclui:

- projeto, sprint e status `completed|blocked|failed`;
- commit inicial e final;
- branch e working tree;
- Alembic e testes;
- arquivos, decisões e gaps;
- próxima sprint;
- safety sempre com produção, envio real, provider externo e secrets em `false`.

JSON é escrito em UTF-8, newline `LF`, chaves ordenadas e substituição atômica. A serialização é determinística para o mesmo objeto. Timestamps continuam fatos explícitos da execução.

## Working tree

- **Limpa:** fluxo normal permitido.
- **Suja por bootstrap:** aceita somente com `--bootstrap-working-tree` e paths de `allowed_bootstrap_paths`.
- **Suja pela sprint:** aceita somente na validação pré-commit com `--sprint-working-tree` e paths de `allowed_sprint_paths`.
- **Suja por arquivo desconhecido:** bloqueada com lista objetiva dos paths.
- **Staged inesperado ou sensível:** bloqueado; o script não faz reset, restore ou stash.

O script nunca falsifica uma working tree limpa.

## Segurança e evidências

- subprocessos têm timeouts separados para Git, Alembic, suite normal e PostgreSQL;
- timeout, exit code não zero ou resumo inválido nunca viram sucesso;
- stdout/stderr persistidos são sanitizados para assignments sensíveis, URLs autenticadas e private keys;
- `.env`, `.venv`, bancos, logs e caches são proibidos pelo spec;
- o ZIP contém apenas a allowlist explícita de relatório, prompt e evidências;
- patch, source completo, database e credential não entram no pacote;
- `WHATSAPP_REAL_SEND_ENABLED` deve permanecer ausente ou desligada.

O script não executa `git fetch`. Igualdade entre `HEAD` e `origin/main` significa apenas igualdade com o tracking ref local.

## Fluxo recomendado

```text
1. confirmar working tree limpa
2. salvar e revisar spec/prompt da sprint
3. executar prepare
4. Codex executar a sprint interativamente
5. preencher o completion report local
6. executar validate com escopo sujo explícito
7. revisar diff e resultados
8. criar commit e push por comando humano/IA explícito
9. atualizar final_commit e listas do report
10. executar report e checkpoint sobre base limpa
11. revisar o pacote
12. executar next-prompt-context
13. iniciar nova sprint somente sobre base limpa
```

Tooling e domínio devem permanecer em commits separados.

## O que continua humano/IA

- aprovar arquitetura e decisões de produto;
- decidir migrations e serviços;
- revisar diff e resultados;
- autorizar commit e push;
- criar o spec/prompt seguinte;
- autorizar staging ou produção.

## Troubleshooting

- `inspect` mostra dirty paths: classifique-os; não use reset automático.
- `validate` rejeita arquivo fora do escopo: preserve-o e separe a tarefa.
- timeout: aumente apenas o timeout versionado após revisão; nunca marque completed.
- PostgreSQL ausente: providencie target descartável seguro ou não execute o gate final.
- report diverge do Git: corrija as listas e o hash com fatos reais.
- Alembic diverge: interrompa; o tooling não corrige migration.
- pacote parcial: a escrita atômica evita publicar o ZIP incompleto.
- execução antiga em `.sprint-cycle/`: revise antes de usar `prepare --force`.

Nunca use reset destrutivo, force push, descarte automático, credencial no projeto ou produção como mecanismo de recuperação.
