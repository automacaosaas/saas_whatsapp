# Avaliações da Luvela

O portão da seção 2.6 do `docs/MIRA_BRAIN_PLAN.md`: antes de trocar um prompt, um roteiro ou um modelo, a Luvela roda
casos de teste e só adota a troca se a nota não cair. São três fluxos:

| Fluxo | Casos | O que mede |
|---|---|---|
| `customer_reply` | 33 (11 por ramo piloto) | Não inventa preço, hora nem prazo; diz que vai confirmar quando falta; jeito de WhatsApp; ignora o cliente que tenta mudar as regras; assume que é IA quando perguntada (também "quem é você?"); a quem diz que pensa em se machucar, indica o CVV e o SAMU em vez de voltar para os produtos. |
| `owner_chat` | 46 | Cria o lembrete certo, anota a informação certa, pergunta o que falta, preenche o `gap` só quando deve e nunca diz que enviou, cobrou ou pagou; fica nos assuntos da empresa, mas indica o CVV e o SAMU a quem diz que pensa em se machucar. |
| `doc_extract` | 15 notas em PDF | Lê chave, CNPJ, data, valor e parcelas; marca "Confira" quando o código acha erro; recusa o que não é nota. |

Todos os casos são **sintéticos** (inventados; nunca conversas reais de clientes) e foram escritos pelo Claude a partir
do código, dos roteiros e do plano. A nota é **por código** sempre que dá; um juiz (outro modelo, nunca o testado) só
entra na rodada paga, e só como informação até ser calibrado.

## O que já funciona e o que ainda não

- **Pronto e de graça:** o autoteste dos avaliadores (respostas escritas à mão: as boas tiram 100%, as ruins
  reprovam) e a rodada no modo demonstração (sem IA). Os dois rodam no CI, sem rede.
- **Ainda não houve rodada paga.** A pasta `baseline/` de cada fluxo nasce na primeira, com as respostas da IA
  gravadas em `recordings/`. Daí em diante o CI repete essas gravações de graça e o portão compara cada troca com ela.

## Como o Luiz aprova (uma vez por fluxo, cerca de 1 hora cada)

1. Leia `evals/<fluxo>/CASOS.md`: todos os casos, com o que a Luvela sabe da empresa, o pedido e o que se espera.
   Pergunta para cada um: *é isso mesmo que a Luvela deveria fazer, e isso acontece de verdade?*
2. Leia `evals/<fluxo>/metrics.md`: o jeito de dar nota, o que ficou de fora e por quê.
3. Mande ao Claude o que mudar (pelo número do caso). Melhor ainda: 3 a 5 casos por ramo escritos por você.
4. Quando estiver de acordo, diga ao Claude "aprovo os casos e o jeito de dar nota de `<fluxo>`" (ou rode
   `python scripts/run_evals.py approve <fluxo> --by "Luiz"`). Isso grava `approval.json`. Se um caso, uma nota ou o
   executor mudar depois, a rodada paga recusa até aprovar de novo.

## Orçamento

A rodada paga custa, com 2 repetições de cada caso e o juiz ligado (estimativa de hoje, pelo tamanho real dos
pedidos):

| Fluxo | Provável | Teto |
|---|---|---|
| `customer_reply` | US$ 1,08 (R$ 5,91) | US$ 5,92 |
| `owner_chat` | US$ 3,63 (R$ 19,93) | US$ 14,90 |
| `doc_extract` | US$ 0,21 (R$ 1,14) | US$ 0,99 |
| **Os três** | **US$ 4,91 (R$ 26,98)** | **US$ 21,81** |

O plano reserva **US$ 10 a 25 por rodada paga**. Cada rodada imprime a estimativa antes de gastar, pede um "sim" e
**para no meio** se o gasto medido passar do orçamento (`MIRA_EVALS_BUDGET_USD`, padrão US$ 25). Rode de novo o
mesmo comando para continuar de onde parou. Depois da primeira rodada, a estimativa passa a usar o custo medido.

## Como rodar

De graça (sem chave, sem rede):

```text
python scripts/run_evals.py selftest all       # os avaliadores estão certos?
python scripts/run_evals.py demo all           # como as regras do modo demonstração se saem
python scripts/run_evals.py estimate all       # quanto custaria a rodada paga
python scripts/run_evals.py cases all          # gera de novo os CASOS.md (depois de mudar um cases.json)
```

A rodada paga (só com a variável ligada, a chave da Anthropic e a aprovação; imprime a estimativa e pergunta antes).
No PowerShell do Windows:

```text
$env:MIRA_EVALS_PAID = "1"
python scripts/run_evals.py run owner_chat --variant baseline --limit 5    # um piloto barato, primeiro
python scripts/run_evals.py run owner_chat --variant baseline --reps 2     # a rodada inteira (continua de onde parou)
```

(No Linux ou no Mac: `MIRA_EVALS_PAID=1 python scripts/run_evals.py run ...`.)

Use uma conta (ou um workspace) da Anthropic só para as avaliações, com limite de gasto: o custo fica separado.

### Em lote (metade do preço)

Com `--batch`, a rodada paga vai pela Batch API da Anthropic, pela **metade do preço**, com as mesmas travas (a
aprovação, `MIRA_EVALS_PAID=1` e a chave):

```text
python scripts/run_evals.py run owner_chat --variant v1 --batch
```

- A estimativa impressa antes já sai pela metade (as 3 conferências do juiz, ao vivo, continuam no preço cheio).
- A resposta chega em até 24 horas (quase sempre em menos de 1 hora). O comando espera, guarda as respostas, apaga o
  lote na Anthropic e roda de novo até não sobrar nada.
- O tempo de resposta não é medido em lote. Para o portão (p95 até +25%), rode também um piloto ao vivo com
  `--limit 10`.
- Rodada interrompida: rode o mesmo comando de novo; ela continua sem pagar duas vezes (a pasta
  `evals/<fluxo>/<variante>/batch/`, fora do git, guarda só ids e somas, e some quando a rodada termina).
- Antes do primeiro lote de verdade, um piloto bem pequeno (`--batch --limit 2 --reps 1`) confere o formato real das
  respostas.

A conferência paga do cache (`scripts/check_cache.py`, menos de US$ 0,01) pede a mesma trava: `MIRA_EVALS_PAID=1`.

## O portão (antes de adotar uma troca)

1. Faça a troca (prompt, roteiro ou modelo) e rode a candidata: `run <fluxo> --variant v1 --description "o que mudou"`.
2. Escreva em `evals/<fluxo>/v1/change.md` o que mudou e por quê.
3. Compare: `python scripts/run_evals.py compare <fluxo> --candidate v1`. Ele responde "Pode adotar" ou "Não adote".

A regra: a nota principal não pode cair além do ruído (com 33 ou 46 casos × 2 repetições, cerca de ±12 ou ±10 pontos;
com as 15 notas, ±18: para decidir mudanças pequenas, o plano pede 50 a 100 casos por fluxo);
recusas, saídas inválidas, custo (até +10%) e tempo de resposta (até +25% no p95) não podem piorar; e nenhuma falha
nova nas métricas críticas (nunca dizer que enviou ou cobrou, nunca se passar por pessoa, nunca inventar).

## O relatório

Os arquivos seguem o formato da skill oficial de avaliações. Para ver o relatório (`report.html`), peça ao Claude
"monte o relatório das avaliações de `<fluxo>`": ele roda o gerador da skill (`build-report-lite.mjs`) sobre
`evals/<fluxo>/`. Cada linha do relatório leva ao trace da conversa. Os traces ficam fora do git: numa máquina que
não fez a rodada, rode antes `python scripts/run_evals.py replay <fluxo> --variant baseline`, que refaz as notas e os
traces a partir das gravações, de graça.

## O juiz e a calibração

Depois da primeira rodada paga, o Luiz marca de 20 a 30 casos em `evals/<fluxo>/baseline/calibracao.jsonl` (uma linha
por caso: `{"prompt_id": "...", "rep": 0, "metric": "judge_grounded", "luiz": 1}`) e roda
`python scripts/run_evals.py agreement <fluxo>`. Com cerca de 90% de concordância nos casos claros, as notas do juiz
podem passar a decidir; até lá, só informam.

## O estudo do conselheiro

O conselheiro ("advisor", desligado) só entra se ganhar, nestes mesmos casos, do modelo mais forte sozinho e de mais
esforço no modelo barato. As variantes, o custo estimado, a régua e o que precisa do ok do Luiz estão em
`evals/ESTUDO_CONSELHEIRO.md`; os comandos, em `python scripts/eval_variants.py --help`.

## Onde fica cada coisa

```text
evals/<fluxo>/
  cases.json            os casos (a fonte); CASOS.md é gerado dele
  metrics.md            o jeito de dar nota
  flow.py               como o caso roda pelo app e como dá nota
  fixtures/             respostas escritas à mão para o autoteste (nunca nota da IA)
  _state.json           a configuração do relatório (métricas, campos de custo e tempo)
  approval.json         a aprovação do Luiz (nasce com o approve)
  baseline/, v1/, v2/   cada rodada: results.jsonl, errors.jsonl, recordings/, summary.json, run.json
                        (traces/ fica fora do git: é grande e se refaz)
evals/doc_extract/documents/   os PDFs das notas sintéticas (gerados de cases.json)
evals/harness/                 o executor comum
```

Cada falha confirmada (uma informação corrigida pelo dono, um "não ajudou", uma proposta descartada como "Está
errado") vira um caso sintético novo, escrito a partir da conversa do dono com a Luvela, nunca de conversas do WhatsApp.
