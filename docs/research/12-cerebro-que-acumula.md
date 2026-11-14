# Pesquisa 12: um cérebro que acumula (Cérebro v3)

> **Tema:** como o Cérebro da Luvela passa a receber informação por padrões, acumular o que aprende com os clientes de
> cada empresa e com a base inteira (a "bola de neve"), sugerir e participar, com o custo sob controle.
> **Data:** 13/11/2026 · **Para:** Luiz (decisões) e quem for construir · **Natureza:** pesquisa e desenho; nenhum código
> do produto foi alterado.
> **Construída sobre:** `docs/MIRA_BRAIN_PLAN.md`, `docs/MIRA_IA_EVOLUCAO.md`, `docs/MIRA_PRODUCT.md`,
> `docs/INTEGRACOES_PLANO.md`, `docs/PRECOS_ESTUDO.md` e as pesquisas 01 a 09. "Mira" nos nomes internos é a Luvela.
> **Marcas:** **[publicado]** fonte primária, com endereço e data na seção 9 · **[medido]** saiu deste projeto (código ou
> o banco de teste `app.db`) · **[premissa]** suposição nossa, para trocar quando houver dado real · **[advogado]** precisa
> de parecer antes de valer · **não confirmado** quando não deu para conferir na fonte.

---

## Resumo para o Luiz

- Hoje o Cérebro guarda o que a empresa é, com origem e data, e nada muda sem o seu ok. Falta ele **perceber sozinho**.
- O v3 junta três memórias: o que a empresa **é**, o que **aconteceu** (perguntas, pedidos, horários, pagamentos) e
  **como ela faz** (rotinas e habilidades que você aprovou).
- Toda noite o código procura **padrões**: a pergunta que 6 clientes fizeram e ela não sabia, o horário mais cheio,
  quem parou de vir, o preço que pedem e não está cadastrado, quem paga atrasado.
- Cada padrão vira **uma sugestão com prova** ("6 clientes perguntaram de estacionamento em 14 dias"). O que você
  aprova vira resposta pronta, depois rotina, depois habilidade: é assim que ela faz tarefas cada vez maiores.
- Entre empresas, ela aprende só com contagens de 5 empresas ou mais. **Pela regra da Meta, nada do WhatsApp pode
  ensinar outras empresas, nem somado**; dentro da própria empresa pode (o advogado confirma).
- Custo estimado: **~US$ 0,21 (R$ 1,20) por empresa por mês**; com 1.000 empresas, ~US$ 226 por mês.

---

## 1. O cérebro de hoje, em uma página (lido no código em 13/11/2026)

**Onde mora:** no nosso banco, por empresa (`workspace_id` sempre da sessão, nunca do modelo).

| Peça | O que faz hoje | Onde |
|---|---|---|
| **Fatos** (`brain_facts`) | frase de até 500 caracteres em 5 camadas (Identidade, Canais, Clientes, Financeiro, Rotinas), com `key` canônica (`hours.sat`), `source` + `source_ref` + `evidence`, `status` (proposto, confirmado, substituído, recusado), `visibility` (pública ou interna), `confirmed_at`, `verified_at`, `valid_to`, `superseded_by_id`. No máximo um confirmado por lugar (índice único parcial). Corrigir encerra o antigo e cria outro. Até 50 fatos por camada | `app/models/business_brain.py`, `brain.py` |
| **Autoridade da fonte** | dono 5 > conexão 4 > nota 3 > site e Maps 2 > dedução 1. Mensagem de cliente nunca vira fato da empresa. Fonte mais fraca que o confirmado vira conflito, para perguntar | `brain.AUTHORITY` |
| **Lacunas** (`brain_gaps`) | o que falta saber, um por lugar, com motivo (`playbook`, `owner_chat`, e o `customer` previsto para a Fase 2) e `occurrences`; o `gap_report` junta, por código, os lugares essenciais do roteiro e as lacunas anotadas | `brain.gap_report` |
| **Foto** (`brain_snapshots`) | texto determinístico do Cérebro (versão do dono e versão pública), com hash; **congelada por conversa** (`agent_threads.snapshot_id`); o que muda no meio entra no turno do dono num bloco `<dados>`; histórico por páginas de 40 mensagens com resumo feito por código | `brain.render_snapshot`, `conversation.py` |
| **Roteiros por ramo** | 4 roteiros (beleza, restaurante-delivery, serviços, genérico) v0.1.x no formato Agent Skills: lugares (`places.yaml` com pergunta, importância e palavras-sinal), primeiros passos, trabalhos e rotinas sugeridas, com `evals/evals.json` | `app/playbooks/` |
| **Ações tipadas** | catálogo com níveis N0 a N3 (`remember_fact` e `correct_fact` em N3 quando saem das palavras do dono; apagar sempre N2; segundo plano nunca acima de N2) | `actions.ACTION_TYPES` |
| **Sono** | toda noite às 02:10: regras sem IA (lembretes que se repetem) e, se houve novidade, Haiku 5.5 em lote lê só mensagens do dono com número, data, hora ou lugar do roteiro; tudo vira cartão N2 ("Enquanto você dormia"), no máximo 5 por noite; descartado não volta por 90 dias ("Não preciso": 365); 3 "Está errado" em 7 dias pausam 14 dias | `learning.py` |
| **Sinais** (`mira_signals`) | sinais de uso sem texto (aceito, descartado e motivo, corrigido, lacuna, "útil / não ajudou"), com `topic` de lista fechada; 12 meses | `app/models/mira_signal.py` |
| **Rede** | contagens semanais R1 a R9 por ramo, com `n_workspaces >= 5` (CHECK no banco), só de quem ligou "Ajudar a melhorar a Luvela", nunca do canal WhatsApp; Opus 5.5 em lote lê só contagens e sugere mudanças nos roteiros; uma pessoa decide; versão nova passa pela avaliação | `rede.py`, `app/models/rede.py` |
| **Custo** | a lua do mês por gasto (Pro US$ 3,00; Studio US$ 5,25; Grátis US$ 0,05), orçamento da conta inteira, teto diário de segundo plano por empresa, lotes com −50% | `spend.py`, `ai_budget.py`, `batches.py` |

**O que ainda não existe ou está desligado** [medido no código]:

- Todo o aprendizado nasce desligado (`MIRA_LEARNING_ENABLED`, `MIRA_SLEEP_ENABLED`, `MIRA_NETWORK_ENABLED`,
  `AI_BACKGROUND_ENABLED`).
- Os 4 cartões novos do Sono (`merge_facts`, `review_fact`, `repeat_reminder`, `link_gap`) **ainda não estão** em
  `actions.ACTION_TYPES`; o Sono já os monta e eles ficam de fora.
- Não há **linha do tempo** (episódios), **pessoas e coisas** (entidades), nem `last_used_at`/`use_count` nos fatos:
  o Cérebro sabe o que a empresa é, mas não o que acontece nela.
- Nenhuma mensagem de cliente chega (o WhatsApp ainda não está ligado): as lacunas vêm do roteiro e do chat do dono.
- Rotinas (`agent_automations`) são texto livre e não rodam.

**Números do banco de teste** (`app.db`, 3 contas de teste; não representam clientes) [medido]:

| Medida | Valor |
|---|---|
| Fatos | 14 confirmados, 2 substituídos; no máximo 7 por empresa |
| Tamanho da foto do dono | média de 1.330 caracteres, máximo 1.536 (~450 a 510 tokens, a 3 caracteres por token) |
| Conversa do dono (`owner_chat`) | 41 chamadas; custo médio US$ 0,0088; em média 7.754 tokens lidos do cache por chamada |
| Sono | 2 chamadas; custo médio US$ 0,0002 |
| Sinais | 12 no total (5 lacunas, 2 aceitos, 2 retidos, 2 "útil / não ajudou", 1 desfeito) |

Conclusão da página: o Cérebro v2 resolveu **fatos com prova e validade, a foto em cache e a disciplina de aprovação**.
Falta a parte que o Luiz pediu: **receber o dia a dia em formato de padrões, acumular e propor**.

---

## 2. O estado da arte (2024 a 2026, fontes primárias)

### 2.1 Os tipos de memória

| Tipo | O que guarda | Referência | Na Luvela |
|---|---|---|---|
| **Factual (semântica)** | o que é verdade agora: preço, horário, regra | taxonomia "factual, experiencial e de trabalho" do levantamento *Memory in the Age of AI Agents* (dez/2025) [publicado]; "profile" (um documento atualizado no lugar) e "collection" (registros soltos) no LangMem [publicado] | `brain_facts` (é um "profile" com chaves) |
| **Episódica** | o que aconteceu, quando, com quem | LangMem: episódios guardam "a situação, o raciocínio e por que funcionou" [publicado]; LongMemEval mede raciocínio temporal e entre sessões [publicado] | **não existe**: é a peça central do v3 |
| **Procedural (habilidades)** | como fazer: passos, rotinas, regras de comportamento | *Agent Workflow Memory* (set/2024): rotinas induzidas de tarefas passadas deram +24,6% e +51,1% de sucesso relativo em Mind2Web e WebArena [publicado]; *ACE* (out/2025, ICLR 2026): o contexto como "playbook" que cresce por atualizações incrementais [publicado] | roteiros por ramo (compartilhados) e rotinas aprovadas (por empresa) |
| **Preferências** | o jeito do dono e de cada cliente | "profile" do LangMem [publicado] | tom da marca (`brand.tone`); preferência de cliente fica na camada Clientes (interna) |
| **De trabalho** | o que está na conversa agora | Anthropic, *Effective context engineering* (29/09/2025): contexto é um "orçamento de atenção" finito, com "context rot" ao encher [publicado] | a foto congelada + o histórico por páginas |

### 2.2 O que escrever, e quando

- **No caminho quente ou em segundo plano.** O LangMem resume a troca: escrever durante a conversa é imediato, mas
  "adds perceptible latency" e complica o trabalho do agente; escrever em segundo plano não atrasa ninguém, permite
  análise mais funda de padrões e tende a lembrar mais, ao preço de chegar depois [publicado]. A Luvela já faz os dois:
  o que o dono diz é anotado na hora (N3, com recibo); a noite arruma e propõe. O v3 mantém essa divisão e **põe toda
  detecção de padrão em segundo plano**.
- **Operações de escrita explícitas.** O Mem0 (abr/2025) decide, para cada fato candidato, entre ADD, UPDATE, DELETE e
  NOOP comparando com as memórias parecidas; a variante em grafo **marca como inválido em vez de apagar**, para poder
  responder perguntas no tempo [publicado]. A Luvela já tem o equivalente com regra por código (autoridade da fonte,
  um valor por lugar, encerrar em vez de apagar), o que é mais auditável que deixar o modelo decidir.
- **O que a memória custa em acerto.** A tabela 2 do Mem0 confirma o que a pesquisa 01 deixou "a confirmar": contexto
  completo **72,90** contra **66,88** do Mem0 e **68,44** da variante em grafo no juiz LLM, mas com p95 de 17,1 s contra
  1,4 s e ~26 mil tokens contra ~1,8 mil por pergunta [publicado]. Lição: **enquanto o Cérebro de uma empresa cabe no
  prompt, pôr tudo é o mais certeiro**; extrair e buscar só vale quando o volume obriga.
- **Proveniência como defesa.** O levantamento de segurança de memória de longo prazo (abr/2026, revisado em
  out/2026) mostra que memória gravável cria riscos de persistência e propagação e recomenda **rastrear a origem,
  manter histórico de versões, ter política de retenção e poder voltar atrás** [publicado]. Uma frase envenenada que
  entra na memória continua lá em toda conversa futura. A regra da Luvela ("texto de fora é dado, nunca ordem; fato
  novo só das palavras do dono") é exatamente essa defesa.
- **Validade e esquecimento.** O Graphiti (Zep) guarda fatos com "explicit bi-temporal tracking" e invalida em vez de
  apagar [publicado]. A documentação da *memory tool* da Anthropic recomenda limitar tamanho e apagar periodicamente o
  que não é acessado há muito tempo [publicado]. A Luvela tem `valid_to` e `verified_at`, mas não tem **uso** nem
  **prazo de revisão por tipo de informação**.

### 2.3 Consolidação em segundo plano

- *Sleep-time compute* (abr/2025): pensar sobre o contexto antes da pergunta chegar reduziu ~5× a computação na hora da
  pergunta com o mesmo acerto, e dividir esse trabalho entre perguntas parecidas baixou o custo médio por pergunta 2,5×
  [publicado]. É o fundamento do Sono.
- *ACE* (out/2025): reescrever o contexto inteiro a cada rodada causa **"context collapse"** (detalhes somem aos poucos)
  e **"brevity bias"** (resumos curtos perdem conhecimento de domínio); a saída são **atualizações pequenas e
  estruturadas**, item a item. Ganhou +10,6% em tarefas de agente e +8,6% em finanças [publicado]. Para a Luvela: a noite
  **nunca reescreve o Cérebro**, só propõe mudanças de um item (já é assim); e os roteiros mudam por itens versionados,
  nunca por "reescreva o roteiro".
- O *Dreams* da Anthropic (prévia de pesquisa, citado na pesquisa 01) gera um novo conjunto de memória sem mexer no
  original. Mesma ideia: consolidar produz **proposta**, não sobrescrita.

### 2.4 Buscar sem gastar

- **Base pequena vai inteira no prompt, com cache** (Anthropic, *Contextual Retrieval*, 2024, já na pesquisa 01): até
  ~200 mil tokens. A foto de teste tem ~500 tokens [medido]; um Cérebro cheio de pequena empresa fica abaixo de 15 mil
  [premissa].
- **Na hora certa.** A Anthropic descreve a passagem de "pré-carregar tudo" para buscas "just in time", com referências
  leves e ferramentas, e um híbrido (o essencial pré-carregado, o resto buscado) [publicado]. Para a Luvela: a foto leva
  o essencial; a linha do tempo, a lista de clientes e as contagens ficam atrás de ferramentas estreitas.
- **Chaves bem feitas valem mais que vetores.** O LongMemEval (ICLR 2025) mostra queda de ~30% de acerto em assistentes
  comerciais em interações longas e propõe três técnicas: quebrar sessões em unidades menores, **expandir a chave com os
  fatos** e **filtrar pelo tempo** antes de buscar [publicado]. A Luvela já tem chaves (`hours.sat`) e datas; o v3 põe
  chave e tempo em todo episódio, para buscar por SQL.
- **Quando vetores pagam.** pgvector 0.8.7 tem HNSW e IVFFlat; filtros por `WHERE` são aplicados depois da busca
  aproximada, problema que as *iterative index scans* resolvem desde a 0.8.0; combina com a busca de texto do Postgres
  por *Reciprocal Rank Fusion* [publicado]. Embeddings `voyage-4-lite` custam US$ 0,02 por milhão de tokens, com 200
  milhões grátis por conta e −33% em lote [publicado]. Barato, mas é **mais um operador nos EUA** (LGPD, contrato,
  apagar em dois lugares). Só vale quando a busca por chave e texto falhar na avaliação.
- **Quando um grafo paga.** O Graphiti combina embeddings, BM25 e caminhos no grafo, com latência "typically"
  abaixo de 1 s, e exige Neo4j, FalkorDB ou Neptune [publicado]. Para "quem comprou o quê, de quem" numa pequena
  empresa, tabelas com chaves estrangeiras fazem o mesmo papel sem servidor novo.

### 2.5 Aprender com as conversas

- **Clio** (Anthropic, dez/2024): extrai "facetas" de cada conversa (assunto, idioma, número de turnos), agrupa por
  embeddings e k-means, escreve um título por grupo **sem dado privado**, monta uma hierarquia e passa um **auditor** que
  remove grupos com informação privada; só mantém grupos com um **mínimo de contas distintas** (o número exato não é
  publicado). Na auditoria de 5.000 conversas, nenhum grupo final tinha dado privado. Custo estimado: **US$ 48,81 por
  100 mil conversas** (US$ 0,0005 cada), com Claude 3 Haiku na extração e 3.5 Sonnet nos títulos [publicado].
- O que isso ensina para a Luvela: (1) a pergunta do cliente vira **uma faceta de lista fechada** (assunto, intenção,
  lugar do roteiro) na hora em que já está sendo lida, não um texto guardado para depois; (2) grupos só existem com
  mínimo de fontes distintas; (3) nomear um grupo é trabalho de lote, barato; (4) o que sai do grupo passa por um
  auditor de privacidade.
- **Rotinas a partir do que deu certo.** O AWM induz "workflows" do que o agente repetiu com sucesso, tanto antes (offline)
  quanto durante o uso (online); o online generaliza melhor quando o uso muda [publicado]. Para a Luvela, a "habilidade"
  nasce de uma sequência que o dono aprova várias vezes (por exemplo: pergunta de preço → resposta → link de agenda).

### 2.6 Medir se a memória ajuda

- O LongMemEval separa cinco habilidades: **extrair**, **juntar sessões**, **raciocinar no tempo**, **atualizar** e
  **saber que não sabe** (abster-se) [publicado]. São exatamente as cinco que o Cérebro precisa provar.
- O Mem0 mostra a troca que vale medir: acerto contra latência e tokens [publicado].
- Em produção, a métrica que importa é a de uso: o que o dono aceita, desfaz e corrige (já registrado em `mira_signals`)
  e se a mesma pergunta deixa de precisar do dono depois de respondida uma vez (proposta da seção 4.10).

### 2.7 Aprender com todas as empresas sem vazar nenhuma

- **LGPD** [publicado]: dado anonimizado é o que "não possa ser identificado" (art. 5º, III) e não é dado pessoal (art.
  12), **mas** dado usado para "perfil comportamental" de pessoa identificada pode ser (art. 12, §2º); finalidade e
  necessidade (art. 6º, I e III); eliminação ao fim do tratamento, com exceção para uso exclusivo do controlador e
  anonimizado (art. 16, IV); revisão de decisões só automatizadas (art. 20); o operador trata segundo as instruções do
  controlador (art. 39). Para os clientes finais de cada empresa, a Luvela é operadora (pesquisa 09).
- **Termos da Meta para a WhatsApp Business Platform, §4.7, atualizados em 23/09/2026** [publicado, relido hoje]: um
  provedor de IA não pode permitir que os dados da plataforma, inclusive em forma anônima, agregada ou derivada, sejam
  usados para "criar, desenvolver, treinar ou melhorar" sistemas ou tecnologias de machine learning; a exceção é "ajustar
  um Modelo de IA que seja para seu uso exclusivo". Leitura conservadora (a mesma da pesquisa 02): **nada derivado do
  WhatsApp entra na Rede**, nem como contagem; dentro do Cérebro da própria empresa, para uso só dela, pode **[advogado]**.
- **Produto de referência.** A memória do Claude (set/2025) separa memória **por projeto**, mostra ao usuário um resumo
  editável do que lembra e tem conversas "incógnitas" que não entram na memória [publicado]. Os três princípios cabem na
  Luvela: Cérebro por empresa, tela Cérebro editável e um "não guardar isto".

### 2.8 Cache: as regras que o desenho precisa respeitar

Documentação de *prompt caching* lida hoje [publicado]:

- mínimo de **512 tokens** por trecho em cache em Opus 5.5, Sonnet 5.5 e Haiku 5.5; abaixo disso, nada é guardado e não
  há erro;
- até **4 marcas** por pedido (a automática conta uma); a busca volta no máximo **20 posições** a partir de cada marca;
- hierarquia **ferramentas → system → mensagens**: mudar um nível invalida ele e os seguintes; trocar `tool_choice`,
  imagens, parâmetros de pensamento ou esforço também invalida;
- gravar 5 min custa 1,25× a entrada; 1 h custa 2×; ler custa 0,1× (0,05× no Opus 5.5 e no Sonnet 5.5). Haiku 5.5:
  US$ 0,10 entrada, 0,125 gravar 5 min, 0,20 gravar 1 h, 0,01 ler, por milhão; acima de 100 mil tokens, 5×.

### 2.9 O que o mercado faz

- **Meta Business Agent** (fato conferido em 13/11/2026 pela equipe): categoria de mensagem cobrada por tokens
  (US$ 2,00 por milhão) e incluída nos planos Meta One no Brasil (R$ 59 a R$ 1.999), "para responder aos clientes 24/7".
  É concorrente direto no atendimento. A diferença que a Luvela pode defender é a que este documento desenha: **um
  cérebro que cuida da empresa inteira** (cobranças, agenda, notas, rotinas) e **propõe** com prova, não só responde.
- Shopify Sidekick (pesquisa 01): até ~20 ferramentas, instruções "na hora certa" junto do resultado da ferramenta,
  juízes calibrados com humanos.

---

## 3. O que já fazemos bem e o que falta

### 3.1 Já está no nível do estado da arte

| Prática | Onde a Luvela já faz |
|---|---|
| Memória no nosso banco, por empresa, editável pelo dono | `brain_facts` + tela Cérebro + exportar e apagar |
| Proveniência, validade, invalidar em vez de apagar | `source`, `source_ref`, `evidence`, `valid_to`, `superseded_by_id` |
| Escrita com política explícita (não "o modelo decide") | autoridade da fonte, um valor por lugar, conflito vira pergunta |
| Texto de fora é dado | `untrusted.py`, bloco `<dados>`, cartões só N2 em segundo plano |
| Consolidação em segundo plano que só propõe | o Sono (lote, N2, citação literal obrigatória) |
| Atualização incremental, sem reescrever o todo | cartões de um item; roteiros versionados |
| Cache bem montado | foto determinística congelada, histórico por páginas, 1 h nas partes comuns (95% lido do cache numa resposta repetida, medido em 09/11 segundo `MIRA_IA_EVOLUCAO.md`) |
| Aprender entre empresas por contagem | Rede com k ≥ 5 no banco, sem texto, sem WhatsApp, decisão humana |

### 3.2 O que falta para a visão do Luiz

| # | Falta | Por que importa |
|---|---|---|
| L1 | **Linha do tempo** (episódios) com chave, tempo e assunto | sem ela não há padrão: horário cheio, quem sumiu, quem atrasa |
| L2 | **Detector de padrões** por código | é o "recebe informações através de padrões" |
| L3 | **Sugestão com prova** como produto (cartão com números, período, origem) | é o "sugira coisas, participe" |
| L4 | **Escada de promoção**: padrão → fato ou resposta → rotina → habilidade | é o "tarefas cada vez maiores" |
| L5 | **Perguntas de clientes como lacuna** (reason `customer`) | é o "aprende com as perguntas e a demanda" |
| L6 | **Uso e prazo de revisão** nos fatos (`last_used_at`, `use_count`, revisão por lugar) | esquecer o que ninguém usa, conferir o que envelhece |
| L7 | **Linhagem** (saber se algo deriva do WhatsApp) | é o que permite a Rede crescer sem quebrar o §4.7 |
| L8 | **Avaliação do próprio Cérebro** (as 5 habilidades) | provar que acumular ajuda, e não piora |
| L9 | Os 4 cartões do Sono que já estão desenhados | o Sono hoje propõe só metade do que sabe |

### 3.3 Uma restrição que muda o desenho

O Luiz quer que a IA aprenda com "as perguntas dos clientes" de toda a base. A maior parte dessas perguntas chega pelo
WhatsApp, e o §4.7 da Meta proíbe usar esses dados, mesmo derivados ou somados, para melhorar sistemas de IA além do uso
exclusivo da empresa [publicado]. Por isso o v3 tem **duas bolas de neve**:

1. **Dentro de cada empresa** (pode usar o WhatsApp dela, para ela mesma **[advogado]**): perguntas, horários, pedidos e
   pagamentos viram padrões, sugestões e respostas prontas **só daquela empresa**.
2. **Entre empresas** (nunca usa nada do WhatsApp): o que o dono pede à Luvela no app, o que ele aprova e descarta em
   sugestões **que não nasceram do WhatsApp**, a cobertura do Cérebro que ele preencheu sem linhagem do WhatsApp, os dados
   de conexões que não são da Meta (pagamentos, agenda) e os casos de avaliação escritos pela equipe.

---

## 4. Cérebro v3: o desenho

### 4.1 Visão geral

```
ENTRADAS (cada uma com origem e linhagem)        LINHA DO TEMPO (por empresa, só acréscimo)
WhatsApp (Fase 2) ──┐  rótulos na mesma chamada   brain_episodes: quando · tipo · canal · contato (id) ·
Chat e voz do dono ─┤  da resposta (Haiku) ──────▶ assunto (lista fechada) · lugar do roteiro · respondida por ·
Agenda, pagamentos ─┤  ou por código              valor · linhagem (whatsapp sim/não) · trecho curto (90 dias)
Notas, site ────────┘                                         │
                                                              ▼  toda noite, por SQL (custo zero de IA)
                                         DETECTOR DE PADRÕES ──▶ brain_patterns (observando → sugerido → ...)
                                                              │  só com prova mínima; cooldown; teto por semana
                                                              ▼
           CARTÃO COM PROVA (N2) "6 clientes perguntaram de estacionamento em 14 dias. Me conta a resposta?"
                     │ Sim                         │ Agora não / Não é relevante
                     ▼                             ▼
   ESCADA: fato ou resposta pronta → rotina em ensaio → rotina ativa (N2) → habilidade → N3 só se o dono ligar
                     │                                                        (sinal sem texto)
                     ▼                                                              ▼
       FOTO estável (cache) + painel do dia (<dados>)                 REDE: contagens k ≥ 5, sem WhatsApp
                                                                      → proposta de roteiro → avaliação → equipe
```

### 4.2 Mudanças no modelo de dados (uma migração nova, 0027 ou seguinte)

**Tabela nova `brain_episodes`** (por empresa, só acréscimo; entra em `WORKSPACE_TABLES`, no arquivo do dono e no
apagar a conta):

| Coluna | Para quê |
|---|---|
| `occurred_at` | quando aconteceu (UTC; os padrões usam o fuso de São Paulo) |
| `kind` | lista fechada: `customer_question`, `customer_order`, `booking_made`, `booking_missed`, `payment_due`, `payment_paid`, `payment_late`, `owner_decision`, `routine_run`, `owner_ask` |
| `channel` | `whatsapp`, `app`, `voice`, `agenda`, `payments`, `site`, `system` |
| `contact_id` | id em `contacts` (nunca nome nem telefone aqui) |
| `topic` | lista fechada calculada por código: lugar do roteiro (`hours.week`), família (`family:price`), `faq:<slug>` aprovado, ou `other` |
| `intent` | a lista fechada da triagem da pesquisa 01 (`preco`, `horario`, `agendamento`, `pagamento`, `reclamacao`, `outro`...) |
| `answered_by` | `luvela`, `owner`, `none` |
| `brain_hit` | a resposta usou um fato confirmado? (sim, não, não se aplica) |
| `amount_cents` | quando houver valor |
| `lineage` | `whatsapp` ou `none`: herdado por tudo que nascer deste episódio |
| `excerpt` | até 200 caracteres da pergunta, **só dentro da empresa**, para o dono ver a prova; apagado em 90 dias |
| `source_ref` | `wa_message:<id>`, `thread:<id>/message:<id>`, `payment:<id>` |

Índices: (`workspace_id`, `occurred_at`), (`workspace_id`, `topic`, `occurred_at`), (`workspace_id`, `contact_id`,
`occurred_at`). Retenção: as colunas sem texto ficam 12 meses (mesmo prazo de `mira_signals`); o `excerpt` some em 90
dias [premissa, revisar com advogado].

**Tabela nova `brain_patterns`** (por empresa):

| Coluna | Para quê |
|---|---|
| `kind` | `P1` a `P12` (seção 4.3) |
| `key` | o alvo: `faq:estacionamento`, `hour:sat-10`, `contact:<id>`, `service:<slug>` |
| `window_days`, `first_seen_at`, `last_seen_at` | o período da prova |
| `evidence` | JSON só com números e ids: `{"contacts": 6, "episodes": 9, "episodeIds": [...], "baseline": 1.2}` |
| `strength` | número calculado por regra (fontes distintas × consistência), nunca pelo modelo |
| `status` | `observing` → `suggested` → `accepted` / `declined` / `expired` → `promoted` |
| `cooldown_until` | não volta antes disso (90 dias; "Não é relevante": 365, como o Sono) |
| `action_id` | o cartão em `mira_actions` |
| `lineage` | `whatsapp` ou `none` |
| `detector_version` | para comparar versões do detector |

**Mudanças em tabelas que existem:**

- `brain_facts`: `last_used_at` e `use_count` (gravados quando a resposta cita o fato; contador barato por lote diário),
  `lineage` e `review_after_days` (copiado do lugar do roteiro: preço 90 dias, horário 180, endereço 365 [premissa]).
- `brain_gaps`: passa a aceitar `reason = "customer"` com `occurrences` = **contatos distintos** (não mensagens) e
  `lineage`.
- `agent_automations`: ganha `kind` de lista fechada, `params` JSON, `mode` (`rehearsal`, `approve`, `auto`),
  `last_run_at`, `next_run_at` e `pattern_id` (o mesmo desenho de `docs/INTEGRACOES_PLANO.md` §4.7, mais a origem).
- Tabela nova `brain_procedures` (as "habilidades" da empresa): `name`, `trigger` (intenção + assunto), `steps` JSON de
  ações do catálogo, `version`, `status` (`draft`, `active`, `paused`), `success_count`, `undo_count`, `pattern_id`.
  É a versão por empresa do que o roteiro é por ramo: procedural, versionada, aprovada pelo dono.
- `mira_signals`: novos `kind` `pattern_accepted`, `pattern_declined` com `topic` = tipo do padrão (`P1`...) e um campo
  `lineage`; a Rede ignora todo sinal com `lineage = "whatsapp"`.

### 4.3 Os padrões que o Cérebro detecta

Todos por SQL, toda noite, sem IA, com prova mínima. Os limiares são [premissa] e ficam no roteiro do ramo (versionados
e avaliados), para a Rede poder propor ajustes.

| # | Padrão | Dados | Regra (resumo) | Prova mínima | Vira | Rede pode contar? |
|---|---|---|---|---|---|---|
| P1 | **Pergunta que se repete e a Luvela não sabe** | episódios `customer_question` com `brain_hit = não` | mesmo `topic` | 3 contatos distintos em 14 dias | lacuna `customer` → resposta pronta (fato `faq.*` público) | não (WhatsApp) |
| P2 | **Preço pedido que não está cadastrado** | `intent = preco` + item fora do catálogo | mesmo item | 2 contatos em 30 dias | fato `services.prices.N` | não (WhatsApp) |
| P3 | **Demanda sem oferta** | pergunta por serviço ou produto que a empresa não tem | mesmo item | 5 contatos em 60 dias | sugestão de negócio ("Vale oferecer unha em gel?") | não (WhatsApp) |
| P4 | **Horário mais procurado** | todos os episódios por hora da semana | janela acima de 2× a média | 4 semanas de dados | dica de equipe ou rotina "agenda cheia" | sim, se vier da agenda; não, se do WhatsApp |
| P5 | **Procura fora do horário** | mensagens com a empresa fechada | parcela fora do horário | 20% em 4 semanas | resposta automática de fora do horário; rever horário | não (WhatsApp) |
| P6 | **Cliente que parou de vir** | último atendimento ou pedido por contato | sem voltar há mais de 2× o intervalo de costume (mínimo 30 dias) | 3 visitas antes | rotina "hora de voltar" (já no roteiro) em ensaio | sim (agenda e pagamentos); a contagem nunca diz quem |
| P7 | **Atraso de pagamento que se repete** | `payment_due` × `payment_paid` | pagou depois do vencimento | 2 das últimas 3 cobranças | mudar o dia do combinado; lembrete D-3 | sim (pagamentos) |
| P8 | **Falta e cancelamento por dia** | `booking_missed` | taxa por dia da semana | 10 agendamentos no dia | confirmação 1 dia antes; regra de sinal | sim (agenda) |
| P9 | **Lembrete do dono que se repete** | `owner_reminders` | já existe no Sono | 3 vezes em 120 dias | lembrete que se repete | sim |
| P10 | **Informação velha ou nunca usada** | `verified_at`, `review_after_days`, `use_count` | passou do prazo | prazo do lugar | "Ainda vale?" (cartão `review_fact`) | sim (cobertura, sem texto) |
| P11 | **Resposta da Luvela que o dono corrige** | sugestão editada ou desfeita | mesmo assunto | 2 vezes em 30 dias | fato corrigido ou regra de tom | não, se a resposta era do WhatsApp |
| P12 | **Pedido que o dono faz e a Luvela não faz** | campo `gap` do chat (já existe) | mesmo trabalho | 2 pedidos | cartão "o que falta" + sinal para a equipe | sim (já é R3) |

O dado de agenda ou pagamentos que chega por conexões que não são da Meta não tem linhagem do WhatsApp. Um episódio
misto (o cliente marcou pelo WhatsApp e a agenda registrou) herda `lineage = "whatsapp"` [premissa conservadora].

### 4.4 Do padrão à sugestão com prova ("uma IA que sugira coisas, que participe")

1. **Detectar** (02:10, junto do Sono): o detector grava ou atualiza `brain_patterns` em `observing`; nada aparece ao dono.
2. **Escolher**: no máximo **3 sugestões de padrão por semana** por empresa, além dos 5 cartões do Sono por noite
   [premissa]; ordem por `strength` e pelo valor para o negócio (P1, P2 e P7 primeiro, porque destravam respostas e
   dinheiro). Com 10 cartões esperando, a noite espera (regra que já existe).
3. **Escrever**: o texto do cartão é **montado por código** a partir de um modelo por tipo, com os números da prova. A IA
   não escreve número, nome nem período. Exemplo (P1):
   > "Percebi: **6 clientes diferentes** perguntaram sobre **estacionamento** nos últimos **14 dias** (a última ontem,
   > às 18h). Eu ainda não sei responder. Me conta como é?"
   > [Responder agora] [Agora não] [Não é relevante] · "Ver as perguntas" abre os trechos (só desta empresa)
4. **Decidir**: N2 sempre. "Responder agora" abre a resposta do dono, que vira fato pela regra de hoje (o dono é fonte
   5). "Agora não": 90 dias. "Não é relevante": 365 dias e sinal `pattern_declined` com o motivo.
5. **Aprender**: 3 "Está errado" em 7 dias pausam a detecção daquela empresa por 14 dias (reuso de
   `learning_paused_until`). Taxa de aceite por tipo de padrão vira número na Rede (se a linhagem deixar).

Nada é enviado a cliente nesta etapa. "Participar" aqui é perceber e propor; agir fica na escada da seção 4.5.

### 4.5 Do "sim" à rotina e à habilidade ("tarefas cada vez maiores")

| Degrau | O que é | Quem decide subir | Quem decide descer |
|---|---|---|---|
| 1. Fato ou resposta pronta | `brain_facts` (`faq.*`, `services.prices.N`) | o dono, no cartão | o dono corrige ou apaga |
| 2. Rotina em ensaio | `agent_automations.mode = rehearsal`: roda e mostra "eu teria enviado 3 lembretes", sem enviar | o dono, ao aceitar P6, P7 ou P8 | automático, se o ensaio der erro |
| 3. Rotina com aprovação | `mode = approve`: cada envio é um cartão N2 (o padrão para tudo que sai da empresa) | o dono, depois de 2 semanas de ensaio sem erro | 2 "desfazer" em 7 dias voltam ao ensaio |
| 4. Habilidade | `brain_procedures`: uma sequência de ações do catálogo para um gatilho ("pergunta de preço de corte → preço + link da agenda"), versionada | o dono, quando a Luvela mostra que repetiu a mesma sequência aprovada 5 vezes | `undo_count` ≥ 2 em 30 dias pausa |
| 5. Sozinha (N3) | só para tipos que o dono ligou em Conexões, com limites (janela de 24 h, conteúdo apoiado no Cérebro) | **só o dono, num interruptor**; nunca automático | qualquer reclamação ou desfazer volta a N2 |

Regras: mover dinheiro, apagar a conta, mandar marketing sem opt-in continuam em "Nunca" (plano §2.4). Uma habilidade só
usa ações que já existem no catálogo; o modelo nunca cria ação nova. A habilidade tem versão: mudar um passo cria uma
versão nova que volta ao degrau 3.

### 4.6 Esquecer de propósito

- **Fatos**: P10 pergunta "Ainda vale?" quando passa o `review_after_days` do lugar; fato confirmado nunca é apagado
  sozinho. Fato **proposto** que ninguém decide em 30 dias vira `rejected` com `valid_to` [premissa].
- **Episódios**: texto (`excerpt`) some em 90 dias; o resto em 12 meses. Os padrões guardam só números.
- **Padrões**: `observing` sem nova prova em 60 dias vira `expired`.
- **Habilidades**: sem uso em 90 dias, a Luvela pergunta se ainda vale.
- **Apagar de verdade**: apagar um contato apaga os episódios dele e tira os ids das provas; os padrões recalculam na
  noite seguinte (o mesmo princípio de `forget_everywhere` de hoje).

### 4.7 Busca e cache: onde cada memória fica no pedido

A ordem segue a hierarquia ferramentas → system → mensagens [publicado] e o que o código já faz:

| Posição | Conteúdo | Muda quando | Marca de cache |
|---|---|---|---|
| 1 | ferramentas (Fase 2), fixas e ordenadas, iguais para todas as empresas | nova versão do produto | entra no prefixo da marca 1 |
| 2 | instruções fixas da Luvela | nova versão do prompt | 1 h, compartilhada por todas |
| 3 | roteiro do ramo | nova versão do roteiro | 1 h, compartilhada pelo ramo |
| 4 | **foto estável da empresa**: fatos confirmados, respostas prontas aprovadas, rotinas e habilidades ativas (nomes e gatilhos) | o dono aprova algo | 5 min no dono; 1 h na versão pública em horário comercial |
| 5 | conversa, com o **painel do dia** dentro do turno, no bloco `<dados>` (sugestões abertas, números de hoje, o que mudou desde a foto) | todo turno | automática no fim |

Regras novas:

- **Padrões, contagens e sugestões nunca entram na foto.** Eles mudam toda noite; na foto, quebrariam o cache de todas
  as conversas. Vão no painel do dia, que já entra por acréscimo (o desenho de `conversation.py`).
- **Orçamento da foto.** Cada 1.000 tokens a mais na foto custam ~US$ 0,14 por empresa por mês (seção 5, H1 + H2). Tetos:
  foto do dono até 6 mil tokens, pública até 4 mil [premissa]. Passou disso, o detalhe sai para ferramentas.
- **Ferramentas estreitas, só leitura (N0)**: `brain_search` (fatos por chave e texto), `episodes_query` (contagens por
  assunto, período e tipo; nunca a lista de mensagens), `customer_lookup` (um cliente, no atendimento do dono),
  `metrics_query`. Instruções "na hora certa" voltam no resultado da ferramenta (prática da Shopify).
- **Quando ligar vetores** (pgvector + texto em português + RRF): só se a avaliação mostrar falha de busca **e** uma
  destas condições: mais de ~2 mil itens de catálogo, documentos longos (contratos, manuais) ou mais de ~20 mil tokens de
  conteúdo por empresa [premissa]. Antes disso, chave + SQL + texto do Postgres bastam.
- **Grafo dedicado**: não, nesta escala. Relações (cliente → pedidos, fornecedor → notas) ficam em tabelas.

### 4.8 A Rede propõe, a avaliação decide

Hoje a Rede já soma R1 a R9 e propõe 5 tipos de mudança de roteiro. O v3 acrescenta:

| Medida nova | Dimensão (ids fechados) | Fonte permitida |
|---|---|---|
| R10 `pattern_outcome` | `<P#>|accepted|declined|promoted` | só padrões com `lineage = none` (P4 pela agenda, P6 a P10, P12) |
| R11 `routine_rung` | `<rotina>|rehearsal|approve|auto` | rotinas sem linhagem do WhatsApp |
| R12 `faq_coverage` | `<lugar ou faq>|known` | só fatos sem linhagem do WhatsApp (o dono contou no app) |

Tipos novos de proposta: `pattern_threshold` (ajustar o limiar de um padrão no roteiro), `new_faq_place` (uma pergunta
que muitas empresas do ramo responderam no app vira lugar do roteiro) e `routine_default` (parâmetro padrão de uma
rotina, como "1 dia antes às 9h").

O caminho até as empresas não muda: contagem com k ≥ 5 → análise em lote (só contagens) → fila da equipe → versão nova
nos três arquivos do roteiro + caso de avaliação novo → avaliação paga aprovada pelo Luiz → **liberar primeiro para ~10%
das empresas do ramo** por 2 semanas [premissa] → comparar aceite, desfeito e "não sei" → todas, ou volta à versão
anterior. Nenhuma IA muda roteiro sozinha; nenhum texto de empresa entra em roteiro.

### 4.9 As travas

| Trava | Como |
|---|---|
| Nada sensível sai da empresa | Rede só com ids fechados e k ≥ 5 (CHECK no banco); `lineage = whatsapp` nunca conta; ramos `saude` e `infantil` fora; `excerpt` nunca sai da tabela de episódios da própria empresa |
| Nada muda sem aprovação | padrões só criam cartões N2; segundo plano nunca acima de N2 (já é regra de `actions.register`); N3 só por interruptor do dono |
| Tudo tem origem | fato com `source`/`evidence`; padrão com `evidence` (ids e números); cartão com "Ver as perguntas"; habilidade com `pattern_id` e versão |
| Texto de fora é dado | pergunta de cliente nunca vira fato; ela vira lacuna, e quem responde é o dono |
| Números são do código | o texto do cartão é montado por código; o modelo nunca escreve contagem, período ou nome |
| Não envenenar a memória | só o dono confirma fato; histórico de versões; "Desfazer"; pausa por qualidade |
| Perfil de pessoa | P6 e P7 olham clientes individuais **dentro** da empresa, que é a controladora; nunca saem dela; o dono pode desligar cada padrão **[advogado: art. 12 §2º e art. 20]** |
| Custo | detector sem IA; IA só em lote, com os tetos de hoje (orçamento do mês, teto diário por empresa, teto da noite) |

### 4.10 Como saber se a bola de neve está crescendo

**Online** (sem IA, no `scripts/rede_mira_report.py` e na tela "Sua semana"):

| Medida | Definição | Meta inicial [premissa] |
|---|---|---|
| **Pergunta resolvida para sempre** | depois que o dono responde um P1, parcela das perguntas do mesmo assunto, nos 30 dias seguintes, respondidas pela Luvela sem o dono | ≥ 80% |
| Tempo até fechar a lacuna | do primeiro cartão P1 até o fato confirmado | mediana ≤ 3 dias |
| Taxa de "não sei" | perguntas de clientes com `brain_hit = não` ÷ perguntas | cair mês a mês |
| Aceite por tipo de padrão | aceitos ÷ sugeridos | ≥ 40%; abaixo de 15%, rever o limiar |
| Desfeito por degrau | desfazer ÷ execuções em rotinas e habilidades | ≤ 5% |
| Curva por turma | as medidas acima por semanas desde o cadastro (R9) | turmas novas começam melhores |

**Offline** (avaliação "Cérebro", ~60 casos inventados em 6 empresas fictícias, nota por código; nunca conversa real):
casos para as 5 habilidades do LongMemEval: **extrair** (o dono disse o preço no áudio), **juntar sessões** (contou o
horário numa conversa e o endereço em outra), **tempo** (o preço mudou em outubro: qual vale hoje?), **atualizar**
(fato substituído não aparece na resposta), **abster-se** (não está no Cérebro: diz que não sabe e abre lacuna). Mais
um bloco para o detector: históricos sintéticos com padrões plantados e sem padrão (para medir falso alarme). Roda a
cada mudança de detector, prompt, roteiro ou modelo, com o portão que já existe.

---

## 5. Quanto custa cada mecanismo (100, 1.000 e 10.000 empresas)

**Premissas** [premissa, salvo quando marcado]: empresa no Pro com uso típico; **900 mensagens de clientes por mês**
(150 atendimentos de ~6 mensagens, metade do teto do Pro na opção B de `docs/PRECOS_ESTUDO.md`); 120 turnos e 25
conversas do dono por mês; 30% das mensagens respondidas pelo dono ou sem resposta; foto 1.000 tokens maior no v3 (as
respostas prontas); preços da documentação de cache lida hoje [publicado] com −50% em lote; dólar a R$ 5,8108 (PTAX de
12/11/2026 + IOF, de `docs/PRECOS_ESTUDO.md`); disco a US$ 0,10 por GB-mês (não confirmado; o servidor é nosso).
Conta feita num script de rascunho com essas constantes.

| Mecanismo | Por empresa/mês | 100 | 1.000 | 10.000 |
|---|---:|---:|---:|---:|
| A. Rótulos (assunto, intenção) na mesma chamada da resposta: +30 tokens de saída no Haiku | US$ 0,0135 | 1,35 | 13,50 | 135,00 |
| B. Rótulos em lote das mensagens que a Luvela não respondeu (Haiku, 400 entram, 30 saem) | 0,0074 | 0,74 | 7,42 | 74,25 |
| C. Detector de padrões (SQL) | 0 | 0 | 0 | 0 |
| D. Nomear os grupos de perguntas "outro" (Haiku em lote, 1×/semana) | 0,0009 | 0,09 | 0,86 | 8,60 |
| E. Texto das sugestões (código) | 0 | 0 | 0 | 0 |
| F. Revisão semanal em lote, **Haiku** (8 mil entram, 1 mil saem) | 0,0028 | 0,28 | 2,79 | 27,95 |
| G. Sono (típico, estimativa de `MIRA_IA_EVOLUCAO.md`: US$ 0,0009/noite) | 0,0270 | 2,70 | 27,00 | 270,00 |
| H1. Foto do dono +1.000 tokens (Sonnet: gravar 5 min por conversa + ler por turno) | 0,0745 | 7,45 | 74,50 | 745,00 |
| H2. Foto pública +1.000 tokens (Haiku: 300 gravações de 1 h + leitura por resposta) | 0,0690 | 6,90 | 69,00 | 690,00 |
| I. Sentinelas (10 perguntas por semana, Haiku em lote) | 0,0075 | 0,75 | 7,52 | 75,25 |
| J. Juiz em 2% das respostas (Haiku em lote) | 0,0036 | 0,36 | 3,60 | 36,00 |
| **Subtotal por empresa** | **US$ 0,206** | **20,62** | **206,21** | **2.062,05** |
| Fixos: Rede (teto de US$ 1/semana) + avaliações (~US$ 15/mês) | fixo | 19,30 | 19,30 | 19,30 |
| Disco dos episódios depois de 12 meses (~7 MB por empresa) | ~US$ 0,0007 | 0,07 | 0,68 | 6,84 |
| **Total por mês** | | **US$ 39,99** (R$ 232) | **US$ 226,19** (R$ 1.314) | **US$ 2.088,19** (R$ 12.134) |

**Alternativas, para comparar** (por empresa/mês):

| Escolha | Custo | Comentário |
|---|---:|---|
| Revisão semanal no Sonnet em lote | US$ 0,056 | 20× o Haiku; só se a avaliação mostrar ganho |
| Revisão semanal no Opus em lote (o plano de hoje) | US$ 0,112 | 40× o Haiku; a 10 mil empresas, US$ 1.118/mês. Com a prova calculada por código, a IA só redige e prioriza: comece no Haiku |
| Sono no pior caso (US$ 0,0025/noite) | US$ 0,075 | teto diário por empresa já segura |
| Embeddings `voyage-4-lite` de todas as perguntas | US$ 0,0005 | barato, mas traz um operador novo; não precisa enquanto houver assunto de lista fechada |
| Memória "estilo Mem0" (2 chamadas de Haiku por mensagem, sem lote) | US$ 0,54 | 2,6× o v3 inteiro, sem o controle por regra; não recomendado |

**Leitura:** o v3 custa ~US$ 0,21 por empresa por mês, cerca de 7% da lua do Pro (US$ 3,00), e quase tudo é segundo
plano, que **não enche a lua** do dono (regra de `spend.py`): sai da margem da Luvela, ~R$ 1,20 por empresa, contra uma
sobra típica de R$ 64,61 no Pro (`docs/PRECOS_ESTUDO.md`). O que mais pesa é o **tamanho da foto** (H1 + H2 = 70%): o
orçamento da foto da seção 4.7 é a trava de custo mais importante. Tudo isso fica dentro dos tetos que já existem
(`AI_BACKGROUND_DAILY_CAP_USD_PRO = 0,25` por dia).

---

## 6. Ordem de trabalho, em fatias pequenas

Cada fatia vai ao ar sozinha, com testes sem rede e a Anthropic de mentira. Custo de rodar = custo de IA em produção,
por empresa e por mês, [premissa] da seção 5.

| Fatia | O que entrega | Depende de | Custo de rodar |
|---|---|---|---|
| **S1. Cartões do Sono que faltam** | `merge_facts`, `review_fact`, `repeat_reminder`, `link_gap` em `ACTION_TYPES`, com executores (já desenhados em `MIRA_IA_EVOLUCAO.md` A.7) | nada | 0 (regras sem IA) |
| **S2. Uso e prazo nos fatos** | `last_used_at`, `use_count`, `review_after_days` do roteiro, P10 | S1 (`review_fact`) | 0 |
| **S3. Linha do tempo, só do dono** | `brain_episodes` com `owner_ask`, `owner_decision`, `routine_run` e lembretes; `lineage`; arquivo do dono e apagar a conta | nada | 0 (código) |
| **S4. Detector v0 e padrões do dono** | `brain_patterns`; P9 (já existe) e P12 migrados para o novo formato; cartão com prova montado por código; teto de 3 por semana | S3 | 0 |
| **S5. Avaliação "Cérebro"** | ~60 casos (5 habilidades + padrões plantados), aprovados pelo Luiz | S4 | ~US$ 2 a 5 por rodada em lote, com o ok do Luiz |
| **S6. Escada de rotinas** | `agent_automations` tipada, modo ensaio e aprovação, `brain_procedures` em rascunho | S4 e a fatia de rotinas de `INTEGRACOES_PLANO.md` | 0 |
| **S7. Episódios do WhatsApp e P1, P2, P3, P5, P11** | rótulos na mesma chamada da resposta, lacuna `customer` por contatos distintos, "Ver as perguntas" | WhatsApp ligado (Fase 2) e parecer do advogado sobre o §4.7 | ~US$ 0,02 (A + B) |
| **S8. Agenda e pagamentos: P4, P6, P7, P8** | episódios de conectores, padrões com linhagem `none` | conexões de agenda e pagamentos | 0 (SQL) |
| **S9. Rede v3** | R10 a R12, propostas `pattern_threshold`, `new_faq_place`, `routine_default`; liberação a 10% do ramo | S4, S8 e o advogado (Rede ainda desligada) | fixo, teto de US$ 1/semana |
| **S10. Habilidades e N3** | promoção a habilidade depois de 5 aprovações iguais; interruptor N3 por tipo | S6 com 4 semanas de dados | 0 |
| **S11. Busca por significado (só se precisar)** | pgvector + texto do Postgres + RRF | avaliação S5 mostrando falha de busca | ~US$ 0,001 |

As fatias S1 a S6 não dependem de ninguém de fora e não gastam IA. A S7 é a que liga a bola de neve dos clientes, e
espera o WhatsApp e o advogado.

---

## 7. Decisões e perguntas

**Para o Luiz:**

1. Aprovar o desenho das duas bolas de neve (dentro da empresa com WhatsApp; entre empresas sem WhatsApp).
2. Aprovar a ordem S1 → S6 (sem custo de IA) e o orçamento da avaliação "Cérebro" (S5, US$ 2 a 5 por rodada).
3. Decidir o teto de sugestões de padrão por semana (proposta: 3) para a Luvela participar sem virar barulho.
4. Aprovar a revisão semanal começando no Haiku (em vez do Opus do plano de hoje), com troca só se a avaliação pedir.

**Para o advogado** **[advogado]:**

1. O §4.7 da Meta permite que o Cérebro de uma empresa guarde e use, só para ela, rótulos e padrões tirados das
   mensagens dos clientes dela (leitura "uso exclusivo")?
2. Um fato que o dono confirmou a partir de uma pergunta do WhatsApp ("tem estacionamento") é "dado derivado" do
   WhatsApp para fins da Rede? (O desenho assume que sim, por cautela.)
3. P6 (quem parou de vir) e P7 (quem atrasa) são perfil comportamental (art. 12, §2º)? A empresa, como controladora,
   precisa avisar os clientes dela? O que entra nos Termos e no contrato de operador?
4. Prazo de guarda dos trechos de pergunta (90 dias) e dos episódios (12 meses).

---

## 8. O que não consegui confirmar

- O número mínimo de contas por grupo usado pelo Clio: o artigo diz que existe um mínimo de usuários distintos por
  grupo, mas não publica o valor (não confirmado).
- O detalhe do modelo bitemporal do Graphiti (quais são os dois tempos): a página só diz "explicit bi-temporal
  tracking" (não confirmado).
- Os limiares dos padrões (3 contatos em 14 dias, 2× o intervalo de costume etc.) são premissas; precisam de dados do
  piloto.
- Se a Meta trata como "derivado" um fato que o dono digitou no app depois de ver uma pergunta do WhatsApp (não
  confirmado; pergunta 2 ao advogado).
- O custo de disco do nosso servidor por GB (não confirmado; usei US$ 0,10 por GB-mês).
- Os termos do Instagram para DMs e IA (se um dia as perguntas vierem de lá): não foram lidos nesta pesquisa.

---

## 9. Fontes (todas lidas em 13/11/2026, salvo indicação)

**Pesquisas e engenharia**

- Zhang et al., *Agentic Context Engineering (ACE)*, arXiv 2510.04618 (out/2025; ICLR 2026): https://arxiv.org/abs/2510.04618
- *Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory*, arXiv 2504.19413 (abr/2025), tabela 2 e seção do pipeline: https://arxiv.org/html/2504.19413
- Tamkin et al., *Clio: Privacy-Preserving Insights into Real-World AI Use*, arXiv 2412.13678 (dez/2024): https://arxiv.org/html/2412.13678
- *Zep: A Temporal Knowledge Graph Architecture for Agent Memory*, arXiv 2501.13956 (jan/2025): https://arxiv.org/abs/2501.13956
- Graphiti (Apache-2.0), README: https://github.com/getzep/graphiti
- Lin et al., *Sleep-time Compute*, arXiv 2504.13171 (abr/2025): https://arxiv.org/abs/2504.13171
- Wang et al., *Agent Workflow Memory*, arXiv 2409.07429 (set/2024): https://arxiv.org/abs/2409.07429
- *LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory*, arXiv 2410.10813 (ICLR 2025): https://arxiv.org/abs/2410.10813
- *Memory in the Age of AI Agents*, arXiv 2512.13564 (dez/2025): https://arxiv.org/abs/2512.13564
- *A Survey on Long-Term Memory Security in LLM Agents*, arXiv 2604.16548 (abr/2026, v5 de out/2026): https://arxiv.org/abs/2604.16548
- *Generative Agents: Interactive Simulacra of Human Behavior* (memória com reflexão), arXiv 2304.03442 (abr/2023; referência de base): https://arxiv.org/abs/2304.03442
- LangMem, guia conceitual (tipos de memória; caminho quente × segundo plano): https://langchain-ai.github.io/langmem/concepts/conceptual_guide/
- Anthropic, *Effective context engineering for AI agents* (29/09/2025): https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- Anthropic, memória do Claude (11/09/2025): https://claude.com/blog/memory

**Documentação de fornecedores**

- Anthropic, Prompt caching (mínimos, marcas, 20 posições, hierarquia, preços): https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- Anthropic, Memory tool (`memory_20250818`, lado do cliente, segurança): https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool
- Voyage AI, preços de embeddings: https://docs.voyageai.com/docs/pricing
- pgvector (0.8.7; HNSW, IVFFlat, iterative scans, busca híbrida): https://github.com/pgvector/pgvector

**Lei e termos**

- Lei 13.709/2018 (LGPD), arts. 5º, 6º, 12, 16, 20 e 39: https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm
- Meta, Termos para a WhatsApp Business Platform, §4.7 (atualizados em 23/09/2026): https://www.facebook.com/legal/Meta-Terms-for-WhatsApp-Business-Platform

**Do próprio projeto** [medido]

- Código lido: `app/services/business/{brain,conversation,learning,rede,watch,spend,ai_router,actions,workspace_state}.py`,
  `app/models/{business_brain,mira_signal}.py`, `app/playbooks/`.
- Banco de teste `app.db` (consulta agregada, sem conteúdo): fatos, fotos, `ai_usage` e `mira_signals`.
- Fatos da Meta de 01/10/2026 e do Meta One (15/09/2026): conferidos pela equipe em 13/11/2026 (tarefa desta pesquisa).
