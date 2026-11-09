"""O executor das avaliações: o mesmo para os três fluxos.

- `paths`: onde fica cada coisa (fluxo, variante, ids seguros para nome de arquivo).
- `text`: as conferências de texto em pt-BR que as notas usam (números, emojis, markdown, "vou confirmar"...).
- `store`: grava `results.jsonl`, `errors.jsonl`, `traces/` e `recordings/`, e retoma de onde parou.
- `clients`: o cliente da IA durante a avaliação (chama de verdade, repete gravações ou responde com textos escritos à
  mão), sempre pelo `ai_router.make_client` do app.
- `world`: uma empresa de mentira por caso, num banco SQLite temporário, com o relógio parado.
- `runner`: roda os casos (com repetições, tempo máximo, novas tentativas e teto de gasto).
- `cost`: a estimativa de custo impressa antes da rodada paga.
- `judge`: o juiz (um modelo diferente do testado), só na rodada paga.
- `stats` e `gate`: as médias, o ruído e o portão de adoção (versão atual contra candidata).
- `approval`: a aprovação do Luiz (casos, jeito de dar nota e o executor), conferida antes de gastar.
- `casesdoc`: o `CASOS.md` que o Luiz lê para aprovar.
- `selftest` e `schema_check`: o autoteste dos avaliadores, com respostas escritas à mão (no formato exato da API).
- `flowbase`: o que cada fluxo diz ao executor (casos, como roda, como dá nota, o trace).
- `cli`: os comandos (`python scripts/run_evals.py --help`).
"""
