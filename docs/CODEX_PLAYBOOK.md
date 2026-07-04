# CODEX_PLAYBOOK

## Diagnostico inicial obrigatorio

Toda sessao Codex deve comecar com:

```powershell
git status
git log --oneline -3
git branch -vv
git remote -v
```

Se o working tree estiver sujo, registrar isso antes de alterar qualquer arquivo.

## Antes de alterar

- identificar o escopo exato da sprint;
- listar mentalmente quais arquivos devem ser alterados;
- confirmar se havera migration;
- preservar compatibilidade com o fluxo pessoal;
- ler os docs de dominio quando a tarefa tocar produto ou arquitetura.

## Durante a implementacao

- trabalhar em sprints pequenas;
- nao misturar dominio, infra, WhatsApp e IA na mesma sprint;
- nao criar feature fora do escopo;
- nao apagar fluxo antigo;
- criar testes para qualquer alteracao funcional;
- evitar refatoracao ampla sem necessidade;
- manter modo mock seguro por padrao.

## Depois de alterar

Rodar, conforme escopo:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic current
git status
```

Antes de commit:

- confirmar que nao ha `.env`;
- confirmar que nao ha banco local;
- confirmar que nao ha `.venv`;
- confirmar que nao ha logs/caches;
- buscar possiveis tokens/secrets reais se a sprint tocar configuracao.

Depois:

- criar commit claro;
- fazer push;
- retornar relatorio objetivo com arquivos, validacoes, commit e riscos.

## Regras de seguranca

- nunca versionar `.env`;
- nunca versionar banco local;
- nunca colocar token em docs;
- nunca ativar `WHATSAPP_REAL_SEND_ENABLED=true` sem sprint especifica;
- nunca enviar mensagem real em sprint de documentacao;
- nunca transformar o repositorio em publico;
- nunca colocar token na URL do remote;
- nunca salvar credencial no projeto.

## Regra de arquitetura

O projeto nao deve ser refeito do zero.

O fluxo pessoal atual deve continuar funcionando enquanto o dominio evolui para `Workspace`, `Contact`, `Event`, `NotificationRecipient`, `ReminderRule` e `ReminderJob`.
