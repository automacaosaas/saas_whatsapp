"""Avaliações da Luvela (F1.9): o portão da seção 2.6 do docs/MIRA_BRAIN_PLAN.md.

Três fluxos, cada um numa pasta no formato da skill oficial de avaliações (`results.jsonl`, `errors.jsonl` à parte,
`traces/` fora do git, pastas `baseline/` e `v1/`, `v2/`...):

- `customer_reply/`: a sugestão de resposta a clientes (33 casos sintéticos, 3 ramos piloto);
- `owner_chat/`: a conversa do dono com a Luvela (46 casos);
- `doc_extract/`: a leitura de notas fiscais em PDF (15 notas sintéticas).

O código comum (rodar, gravar, repetir gravações, dar nota, comparar) fica em `evals/harness/`. Como usar: veja o
`evals/README.md` e `python scripts/run_evals.py --help`.
"""
