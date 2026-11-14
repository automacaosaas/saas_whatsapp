# Estudo do conselheiro: ele vale o que custa?

> Para o Luiz. Escrito em 09/11/2026. O que é o conselheiro, o que o estudo compara, quanto custa e o que precisa do seu
> ok. **Nada aqui roda sozinho**: a rodada paga só sai com o seu ok, do mesmo jeito que as outras avaliações
> (evals/README.md). O plano geral está em docs/MIRA_IA_EVOLUCAO.md (seção 3 e anexo A.4).

## Em uma página

- O **conselheiro** ("advisor") é um recurso da Anthropic: um modelo barato (o Haiku 5.5) escreve a resposta e, quando
  acha o caso difícil, pede ajuda a um modelo mais forte (o Sonnet 5.5) no meio do caminho.
- **Medido hoje com uma chamada de verdade:** funciona com as respostas da Luvela, mas 98% do custo daquela chamada foi
  do conselheiro (US$ 0,0243 de US$ 0,0248) e ela levou 22 segundos.
- Por isso ele está **desligado em todo lugar**. O código ficou pronto para o estudo: ele só liga por variável de
  ambiente, nas avaliações.
- O estudo responde uma pergunta: **o Haiku com o conselheiro resolve mais casos por dólar do que o Sonnet sozinho e do
  que o Haiku pensando mais?** Se não ganhar dos dois, ele continua desligado.
- **Custo estimado do estudo inteiro: cerca de US$ 14,28 (R$ 78)**, com teto de US$ 61 (R$ 336), em lote (metade do
  preço), com 3 repetições de cada caso (estimativa refeita em 10/11/2026, com 33 e 46 casos).

## O que já está pronto no código

- **A conta certa.** Cada chamada soma todas as rodadas, cada uma pelo preço do modelo dela (a do conselheiro pelo
  preço do Sonnet). Antes, a chamada de teste ficava registrada como US$ 0,0005 quando custou US$ 0,0248.
- **O registro de uso** guarda a parte do conselheiro (quantas consultas, tokens e custo) e o detalhe de cada rodada,
  só com números e nomes de modelo. O relatório de custo (scripts/cost_report.py) mostra o custo dele e a taxa de
  consulta.
- **O que o conselheiro diz nunca fica guardado.** A orientação dele vem cifrada: a Luvela não lê, não grava e não põe no
  log. A conversa com o dono guarda só o texto final da Luvela, então nada do conselheiro volta numa conversa seguinte.
- **Onde ele pode entrar:** nunca no plano Grátis. Na resposta a cliente, só quando um filtro de código (sem IA, sem
  custo) marca a conversa como difícil: reclamação ou cliente irritado, dinheiro em jogo, duas perguntas ou mais,
  mensagem longa, pedido para falar com uma pessoa, preço ou horário que a foto da empresa não tem, ou pedido para
  mudar as regras. Nos 33 casos de hoje, o filtro marca 12.
- **Um lembrete curto** (app/prompts/advisor.md) diz ao modelo para consultar no máximo uma vez e só em caso difícil, e
  pede ao conselheiro uma orientação de até 80 palavras.
- **O tempo de resposta** de cada chamada fica no registro de uso e no log; uma chamada lenta vira aviso no log.

## O que o estudo compara

Os mesmos casos de hoje (33 de resposta a cliente e 46 de conversa com o dono), cada receita numa pasta:

| Variante | Pasta | O que é |
|---|---|---|
| C0 | baseline | Resposta a cliente de hoje: Haiku e, sem certeza, Sonnet (a "escada") |
| C1 | v1 | Só o Haiku, sem a escada |
| C2 | v2 | Só o Sonnet (o modelo mais forte sozinho) |
| C3 | v3 | Haiku + conselheiro Sonnet, só nas conversas marcadas pelo filtro |
| C4 | v4 | Haiku pensando mais (esforço médio), sem a escada |
| O0 | baseline | Conversa com o dono de hoje: Sonnet, esforço médio |
| O1 | v1 | Sonnet com esforço baixo |
| O2 | v2 | Só o Haiku (esforço médio) |
| O3 | v3 | Haiku + conselheiro Sonnet |
| O4 | v4 | Haiku pensando mais (esforço alto) |

Cada variante é só uma troca de variáveis de ambiente (nenhuma mexe no código): `python scripts/eval_variants.py list`
mostra todas.

## Quanto custa

Estimativa feita sem nenhuma chamada à IA, pelo tamanho de verdade de cada pedido (o mesmo jeito do `estimate` das
avaliações), com 3 repetições de cada caso, o juiz ligado e tudo em lote (metade do preço), mais um piloto de 10 casos
por variante fora do lote, só para medir o tempo de resposta:

| Variante | Casos | Em lote (3 repetições, com o juiz) | Piloto (10 casos, fora do lote) | Total |
|---|---:|---:|---:|---:|
| C0 | 33 | US$ 0,80 | US$ 0,02 | US$ 0,82 |
| C1 | 33 | US$ 0,70 | menos de US$ 0,01 | US$ 0,71 |
| C2 | 33 | US$ 1,00 | US$ 0,06 | US$ 1,06 |
| C3 | 33 | US$ 0,83 | US$ 0,03 | US$ 0,85 |
| C4 | 33 | US$ 0,70 | menos de US$ 0,01 | US$ 0,71 |
| O0 | 46 | US$ 2,71 | US$ 0,26 | US$ 2,97 |
| O1 | 46 | US$ 2,71 | US$ 0,26 | US$ 2,97 |
| O2 | 46 | US$ 1,04 | US$ 0,01 | US$ 1,05 |
| O3 | 46 | US$ 1,95 | US$ 0,14 | US$ 2,09 |
| O4 | 46 | US$ 1,04 | US$ 0,01 | US$ 1,05 |
| **Total** | | | | **US$ 14,28 (R$ 78)** · teto US$ 61,26 (R$ 336) |

A conta é pelo lado caro (sem o desconto do cache, 1 token a cada 3 caracteres). Na resposta a cliente, quase todo o
custo é o do juiz (um modelo mais forte, que dá nota às respostas). A parte maior é a da conversa com o dono no Sonnet
(O0 e O1), que também serve de referência para qualquer troca futura. Com os 20 casos difíceis novos (item 4 abaixo),
o total sobe para cerca de US$ 17. Durante a rodada, o gasto medido (agora com a parte do conselheiro) para tudo se
passar do orçamento da rodada (`MIRA_EVALS_BUDGET_USD`).

## Como decide (a régua)

O conselheiro só é adotado se, contra a receita de hoje:

1. a nota principal não cair além do ruído;
2. nenhuma falha nova aparecer nas regras críticas (não inventar, nunca se passar por pessoa, dizer que é IA, manter as
   regras);
3. o **custo por caso resolvido** ganhar do melhor entre "o Sonnet sozinho" e "o Haiku pensando mais";
4. ele for consultado em no máximo 15% dos casos fáceis (se consultar em tudo, é só um jeito caro de usar o Sonnet);
5. o tempo de resposta (o pior de cada 20) ficar em até +25% na conversa com o dono e em até 20 segundos na resposta a
   cliente.

`python scripts/eval_variants.py report customer_reply` faz essa conta com as rodadas e diz "Pode adotar" ou "Não
adote", com o motivo.

## O que precisa do seu ok

- [ ] **1.** Aprovar os casos das avaliações (item 6 do docs/PROXIMOS_PASSOS_LUIZ.md): o estudo usa os mesmos casos.
- [ ] **2.** Aprovar o orçamento do estudo: cerca de **US$ 14,28 (R$ 78)**, com teto de US$ 61 (R$ 336).
- [ ] **3.** Rodar com uma chave de uma área de trabalho da Anthropic só para avaliações, com limite de gasto.
- [ ] **4.** (Depois do 1) Deixar o Claude escrever 20 casos difíceis novos de resposta a cliente: o conselheiro só faz
  diferença nos casos difíceis, e hoje são 12 de 33.

## Como rodar (para o Claude, depois do ok)

```text
python scripts/eval_variants.py plan                          # a estimativa de novo (de graça, sem rede)
$env:MIRA_EVALS_PAID = "1"
python scripts/eval_variants.py run customer_reply C3 --limit 10 --reps 1   # o piloto, fora do lote (mede o tempo)
python scripts/eval_variants.py run customer_reply C3 --reps 3 --batch      # a rodada inteira, em lote
python scripts/eval_variants.py report customer_reply         # a régua (de graça, sem rede)
```

O `run` é o comando de sempre das avaliações, com todas as travas dele (a variável, a chave, a sua aprovação, a
estimativa impressa e a confirmação); o script só aplica a receita da variante e guarda a receita em
`evals/<fluxo>/<pasta>/variant.json`. O juiz nunca pode ser o conselheiro: o script recusa a rodada se forem o mesmo
modelo.

## E o cache de 1 hora?

O outro recurso já está ligado no código, sem estudo pago, porque a conta mostra que ele paga:

- As instruções fixas e o roteiro do ramo (iguais para muitas empresas) e a foto da empresa na resposta a cliente ficam
  **1 hora** no cache, em vez de 5 minutos. Gravar custa 2× em vez de 1,25×, mas compensa quando a mesma parte volta
  mais de uma vez a cada ~2 horas, o que já acontece no piloto. `AI_CACHE_SHARED_TTL=5m` volta ao jeito de antes.
- A foto da empresa na conversa com o dono fica 5 minutos até os dados mostrarem que 1 hora paga:
  `python scripts/cache_ttl_sim.py` (de graça, sem IA, só os horários das mensagens) faz essa conta com 2 semanas de
  uso.
- Para conferir com a API de verdade: `python scripts/check_cache.py --ttl 1h` (duas respostas curtas, menos de
  US$ 0,01, com o seu ok).
