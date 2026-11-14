# 13 · O agente: da resposta às tarefas maiores

> Pesquisa técnica de 13/11/2026, parte "o agente" do pedido do Luiz ("uma IA que cuide da empresa mesmo, que sugira
> coisas, que participe" e "que consiga fazer tarefas cada vez maiores", com os gastos controlados). Só pesquisa e
> documento: nenhum código do produto mudou. Constrói em cima de `docs/MIRA_BRAIN_PLAN.md` (§2.4 e §2.5),
> `docs/MIRA_IA_EVOLUCAO.md`, `docs/INTEGRACOES_PLANO.md` (Partes 4 e 5), `docs/MIRA_PRODUCT.md` (§4 e §7),
> `docs/research/01` a `09` e `docs/PRECOS_ESTUDO.md`. "Mira" nos nomes internos é a Luvela.
>
> Como ler as marcas: **[publicado]** está na página do fornecedor ou no texto do autor, com a URL e a data em que li
> (todas em 13/11/2026, salvo onde está escrito); **[medido]** foi medido neste projeto (está nos documentos ou no
> código); **[premissa]** é conta ou escolha minha, para ser medida no piloto; **não confirmado** é o que não consegui
> conferir.

## Resumo para o Luiz

1. Hoje a Luvela responde e faz coisas pequenas na hora (anotar, lembrar, conta a pagar), com recibo, e pede o seu ok
   no que é sensível. Ainda não faz um trabalho de vários passos.
2. Para crescer, ela sobe uma escada: sugerir; preparar e pedir o ok; fazer e avisar; fazer sozinha dentro de uma
   permissão que você dá, com limite e prazo. Cada degrau só abre depois de passar nos testes.
3. Trabalho grande vira um plano com passos fixos num cartão, com teto de gasto e recibo por passo. Se algo falha, ela
   conta o que fez e o que não fez.
4. Ela participa com até 3 sugestões por semana, cada uma com a prova (número, período, origem). Seu "não" ensina.
5. Texto de fora (site, nota, cliente) nunca vira ordem. Quem fala com clientes não mexe em dinheiro.
6. Custo preso por tarefa: código faz o grosso, a IA barata faz o simples, o que ninguém espera vai em lote. Fechar o
   mês fica abaixo de US$ 0,10.
7. Ordem: primeiro dentro do app, depois agenda e Pix, WhatsApp em teste e, por último, cobrança e campanhas reais.

---

## 1. A Luvela de hoje, em uma página

Tudo nesta seção é **[medido]**: conferido no código em 13/11/2026.

**O motor.** Um turno da conversa com o dono é **uma chamada só** à API, com saída estruturada (JSON Schema estrito,
`app/services/business/claude_agent.py`, `TURN_SCHEMA`). A resposta traz: o texto (`reply`); no máximo uma proposta do
fluxo antigo (`automation`, `connect` ou `brain`); até 3 ações tipadas; até 3 respostas rápidas; e o `gap` (o que ela
percebeu que não sabe). Não há laço de ferramentas na conversa: a única ferramenta em uso é o `web_fetch` da leitura
do site (até 3 páginas, só no domínio do link, 20 mil tokens por página). O modelo vem do roteador
(`ai_router.py`): Sonnet 5.5 no Pro e no Studio, Haiku 5.5 no Grátis e no modo econômico; Opus 5.5 para ler o site;
esforço sempre explícito; nada de `thinking`, `tool_choice` forçado ou prefill. O pedido tem cache em camadas
(instruções fixas, roteiro do ramo, foto da empresa congelada por conversa, histórico).

**As ferramentas (ações tipadas).** O esquema da conversa tem 8 tipos: `remember_fact`, `correct_fact`, `forget_fact`,
`create_reminder`, `create_payable`, `show_requirements`, `open_screen` e `confirm_segment`. O executor
(`actions.py`) conhece mais dois, chamados por outras telas: `ingest_document` (nota fiscal) e `accountant_package`
(pacote do contador). Quem executa é sempre o código, nunca o modelo.

**Como ela pede o ok (níveis no servidor, `actions.py`).**

| Nível | Na tela | Hoje |
|---|---|---|
| N0 | Só ler | `show_requirements`, `open_screen`: roda na hora |
| N1 | Sugerir | existe como rótulo; usado na sugestão de resposta a cliente da tela Conversas (a equipe revisa) |
| N2 | Agir com aprovação | cartão de um toque: apagar (sempre), dado de pagamento (sempre), confirmar o ramo, tudo que nasce em segundo plano (`origin` "sleep" e "review") e o que não saiu das palavras do dono |
| N3 | Agir sozinha | anotar, corrigir, lembrete e conta a pagar, **só** quando `vet_write` confere que o conteúdo saiu das 3 últimas mensagens do dono (números, contatos, valores, quem recebe e a maior parte das palavras) |
| never | Nunca | mover ou sacar dinheiro, apagar a conta, trocar plano ou senha, marketing sem opt-in, pedir segredo, decidir crédito (`NEVER_TYPES`) |

Cada ação tem chave de idempotência (conversa, tipo e conteúdo normalizado), recibo escrito pelo código, linha no
Histórico, "Desfazer" quando dá, e vira sinal sem texto (`mira_signals`: aceito, descartado com o motivo de um toque,
retido, falhou). O texto do sistema que volta ao modelo no turno seguinte é a anotação "[Sistema: Feito: …]", feita
pelo código, então o modelo nunca afirma o que não aconteceu.

**O que ela faz sem ser chamada.** O vigia ("A Luvela está de olho", a cada 30 min e a cada consulta) publica avisos
por regra, cada um com uma ação; o resumo de uma frase é escrito pelo Haiku no máximo uma vez a cada 30 min por
empresa. Os lembretes do dono rodam de verdade. O Sono (noite, em lote, só cartões N2), o "Sua semana com a Luvela"
(segunda, sem IA) e a Rede (contagens com 5 empresas ou mais) estão **construídos e desligados**.

**Os freios de custo.** Roteador por tarefa; a "lua" por empresa (Grátis US$ 0,05, Pro US$ 3,00, Studio US$ 5,25 por
mês) com reserva atômica antes de cada chamada, modo econômico de 100% a 115% e pausa depois; orçamento da conta
inteira; teto diário de segundo plano por empresa; lote pela metade do preço; conselheiro testado e desligado; uma
linha de `ai_usage` por chamada, com custo, sem conteúdo. Medido: a conversa com o dono no Sonnet com cache custa
~US$ 0,010 por pedido; a resposta a cliente, US$ 0,004 a 0,010; o Sono, menos de US$ 0,001 por empresa e noite
(`docs/MIRA_IA_EVOLUCAO.md` §2 e §3).

**Os limites de hoje (o que impede tarefas maiores).**

- Uma chamada por turno e no máximo 3 ações: não há plano, não há passo que dependa do resultado de outro.
- Não há ferramenta de leitura (buscar no Cérebro, na agenda, nas cobranças): tudo o que ela sabe vem da "foto". Serve
  para o Cérebro de uma pequena empresa, mas não para "quem me deve há mais de 30 dias?".
- As rotinas aprovadas ficam guardadas e não rodam. Nenhuma conexão de fora está ligada.
- Não existe o objeto "tarefa": não há teto de gasto por trabalho, nem estado "fiz 3 de 5", nem retomada.
- As avaliações medem respostas soltas (46 casos de `owner_chat`, 33 de `customer_reply`, 15 de `doc_extract`), não
  tarefas inteiras; ainda não houve rodada paga.
- A proatividade é por regra e sobre o próprio app (lembrete vencido, uso do mês). Não há sugestão de negócio com
  evidência.

---

## 2. O que a pesquisa mostra

### 2.1 Uma escada de autonomia, não um botão "liga a IA"

- **Cinco papéis do usuário** [publicado]: Feng, McDonald e Zhang (arXiv 2506.12469, 14/06/2025, revisto em
  28/07/2025) definem a autonomia de um agente pelo papel de quem usa: operador, colaborador, consultor, aprovador e
  observador. A autonomia é uma escolha de desenho, separada da capacidade do modelo.
- **Agir, perguntar ou esperar** [publicado]: Horvitz, "Principles of Mixed-Initiative User Interfaces" (CHI 1999,
  p. 159 a 166) divide a decisão em três regiões (agir sozinho, abrir um diálogo, não fazer nada) pela confiança e
  pelo custo de errar. É exatamente o que a Luvela já faz com N3, N2 e "não criar ação".
- **Fluxos antes de agentes** [publicado]: a Anthropic ("Building effective agents", 19/12/2024) separa *workflows*
  (passos definidos em código) de *agentes* (o modelo decide os passos) e recomenda começar pelo mais simples, com
  pontos de checagem humanos e condição de parada. Agentes servem para problemas abertos, em ambiente confiável.
- **Excesso de poder** [publicado]: OWASP LLM06:2025 "Excessive Agency" aponta três causas (funções demais, permissões
  demais, autonomia demais) e manda: poucas ferramentas e estreitas, menor permissão, aprovação humana no que tem
  impacto, autorização conferida no sistema e não no modelo, registro e limite de ritmo.

**O que tiro disso para a Luvela:** os níveis N0 a N3 já são a escada certa. Falta um quinto degrau que a literatura
chama de "aprovador → observador": **N3 com permissão de pé** (o dono aprova uma vez um tipo de trabalho, com escopo,
limite e prazo, e depois só recebe o recibo). Ver §3.3.

### 2.2 Ferramentas e "habilidades" com escopo

- **Poucas ferramentas, bem desenhadas** [publicado]: "Writing effective tools for agents" (Anthropic, 11/09/2025):
  poucas ferramentas para os fluxos de maior impacto, juntar passos (uma ferramenta "agendar" em vez de "listar" +
  "criar"), nomes com prefixo por serviço, resultados com nomes legíveis e não ids, paginação e filtros, erros que
  dizem como consertar, e avaliar as ferramentas com tarefas reais de vários passos.
- **Onde a escolha começa a falhar** [publicado]: Shopify Sidekick (engenharia, 26/08/2025): até 20 ferramentas, as
  fronteiras ficam claras; de 20 a 50, confusas; acima de 50, difícil de entender. Instruções "na hora certa", que
  voltam junto do resultado da ferramenta em vez de lotar o system, preservam o cache. A página da *tool search* da
  Anthropic diz que a escolha de ferramenta piora acima de 30 a 50 ferramentas e recomenda a busca de ferramentas a
  partir de 10 ferramentas ou 10 mil tokens de definições.
- **Recursos novos que reduzem tokens** [publicado]: "Advanced tool use" (Anthropic, 24/11/2025): busca de ferramentas
  (~85% menos tokens num exemplo), chamada de ferramentas por código (37% menos tokens em pesquisa complexa) e exemplos
  de uso nas definições (72% para 90% de acerto em parâmetros complexos, teste interno).
- **Regras da API que valem para nós** [publicado, referência oficial embutida, versão de 03/11/2026]: no Opus 5.5 e
  no Sonnet 5.5, `tool_choice` forçado devolve 400 (usar `auto` + `strict: true` + instrução); ferramentas `strict`
  garantem o formato dos argumentos; resultados de ferramentas em paralelo voltam todos numa mensagem só; erro de
  ferramenta volta com `is_error: true`, nunca some.
- **Habilidades (Agent Skills)** [publicado, conferido na pesquisa 01 em 08/11/2026]: pastas com `SKILL.md`, ~100
  tokens até serem usadas; exigem a execução de código; não são elegíveis a retenção zero. A pesquisa 01 já decidiu
  manter os roteiros por ramo como arquivos nossos, injetados na hora. Mantenho a decisão e estendo a ideia para
  "receitas de trabalho" (§3.4).
- **Servidores MCP** [publicado]: na plataforma de agentes gerenciados da Anthropic, ferramentas de MCP nascem em
  `always_ask` (pedem aprovação) justamente para que uma ferramenta nova num servidor não rode sem ok (página
  "Permission policies").

### 2.3 Planejar e verificar tarefas de várias etapas

- **Planejar antes de ler o que vem de fora** [publicado]: Beurer-Kellner e outros, "Design Patterns for Securing LLM
  Agents against Prompt Injections" (arXiv 2506.08837, 10/06/2025, v3 de 27/06/2025), padrão *Plan-Then-Execute*: a
  lista de ações é fixada antes de o agente processar dados não confiáveis, então um texto de fora não muda quais ações
  rodam.
- **Uma coisa de cada vez, conferida de ponta a ponta** [publicado]: "Effective harnesses for long-running agents"
  (Anthropic, 26/11/2025): lista de funcionalidades com estado "falhando/passando", um item por sessão, registro de
  progresso, teste de ponta a ponta antes de marcar como feito; os dois erros que se repetem são fazer tudo de uma vez
  e declarar vitória cedo demais.
- **Corrigir o resultado, não o caminho** [publicado]: "Demystifying evals for AI agents" (Anthropic, 09/01/2026):
  dar nota ao estado final do ambiente, não ao passo a passo, porque caminhos válidos diferentes são punidos.
- **Rubrica com avaliador separado** [publicado, referência embutida de 03/11/2026]: os agentes gerenciados têm
  "outcomes": uma rubrica e um avaliador independente que faz o agente refazer até passar (padrão 3 iterações). Bom
  modelo mental para entregáveis como o fechamento do mês, mesmo que não usemos a plataforma (§2.4).

### 2.4 Trabalho longo e agendado

- **Agentes gerenciados (Managed Agents)** [publicado]: beta; não elegível a retenção zero (as transcrições ficam até
  serem apagadas); a sessão custa US$ 0,08 por hora rodando, mais os tokens; orçamento de sessão em dólares é um teto
  **de verdade** (para antes da próxima chamada ao modelo, podendo passar um pouco pela chamada em curso) (página
  "Session budgets"). Agendamentos: no máximo **1.000 por organização** e atraso proposital de até 9 minutos
  [publicado, referência embutida de 03/11/2026]. Sem desconto de lote (pesquisa 01).
  **Conclusão:** não serve para "uma rotina por empresa" (bate no limite de 1.000), não tem lote, não tem retenção
  zero e guarda conversa de cliente na Anthropic. Fica fora até o horizonte 3, e mesmo lá só para trabalho raro e
  longo sem dado de cliente final.
- **O nosso agendador** [medido]: APScheduler dentro da API, com trava e prazo no banco (o padrão *claim/lease* já
  existe); o plano de integrações já prevê `routine_runs` e o trabalhador separado na produção.
- **Lotes** [publicado; medido o uso]: Batch API, 50% de desconto em todos os tokens, inclusive cache; resultado em até
  24 horas. Já pronto no código (`batches.py`) e desligado.
- **Memória entre sessões** [publicado]: a ferramenta `memory_20250818` (página "Memory tool") é do lado do cliente
  (nós guardamos), mas quando presente a API acrescenta ao system "ALWAYS VIEW YOUR MEMORY DIRECTORY BEFORE DOING
  ANYTHING ELSE", o que soma uma chamada a cada tarefa. O nosso Cérebro (fatos com origem, status e dono que confere) já
  faz o papel de memória e é auditável. Para tarefas longas, o que precisamos é o "registro de progresso" do item
  anterior: guardado como estado da tarefa no banco, não como arquivo que o modelo edita.
- **Contexto enxuto** [publicado]: "Effective context engineering for AI agents" (Anthropic, 29/09/2025): "the
  smallest possible set of high-signal tokens"; compactação, notas fora da janela e subagentes que devolvem resumos.

### 2.5 Proativa sem ser chata

- **Diretrizes de interação humano-IA** [publicado]: Microsoft, "Guidelines for Human-AI Interaction" (CHI 2019),
  biblioteca HAX: G3 "Time services based on context", G8 "Support efficient dismissal", G13 "Learn from user
  behavior", G14 "Update and adapt cautiously", G17 "Provide global controls", G18 "Notify users about changes".
- **Os modelos ainda erram quando ajudar** [publicado]: "Proactive Agent" (Lu e outros, arXiv 2410.12361, v3 de
  03/12/2024): o melhor modelo ajustado para isso chega a F1 de 66,47% em oferecer ajuda na hora certa. Ou seja: deixar
  o modelo decidir sozinho **quando** interromper ainda erra um terço das vezes. O gatilho deve ser uma regra
  (detector em código) e o modelo entra para explicar e redigir.
- **O que a Luvela já tem** [medido]: avisos com uma ação, que se resolvem sozinhos, dispensáveis; o Sono com regras de
  supressão (sugestão descartada não volta por 90 dias; "Não preciso", por 1 ano; três "Está errado" na semana pausam a
  noite daquela empresa por 14 dias) e os 4 motivos de um toque (`not_now`, `wrong`, `already_doing`, `not_needed`).
- **Concorrência direta** [dado conferido pela equipe em 13/11/2026, não reaberto por mim]: a Meta lançou o Meta One no
  Brasil (15/09/2026) com planos de R$ 59 a R$ 1.999 que incluem o Meta Business Agent "para responder aos clientes
  24/7", e a categoria de mensagem desse agente é cobrada por tokens (US$ 2,00 por milhão). Responder cliente virou
  produto da própria Meta. **O que a Luvela tem e o agente da Meta não tem** é o resto da empresa: agenda, contas,
  cobrança, notas, rotinas e as sugestões com evidência. É aí que a participação precisa ser forte.

### 2.6 Recibos, desfazer e recuperação

- **Confiabilidade cai quando se repete** [publicado]: τ-bench (Yao e outros, arXiv 2406.12045, 17/06/2024) mede
  `pass^k` (acertar em todas as k tentativas); agentes de ponta na época ficavam abaixo de 25% em `pass^8` no varejo.
  Uma tarefa que roda toda semana precisa de consistência, não de "acertar uma vez".
- **Recibo é do código** [medido]: já é regra da casa ("a Luvela nunca diz que enviou"; o recibo sai do resultado real
  da fila, `INTEGRACOES_PLANO.md` §4.3). Para tarefas, o recibo é por passo e o resumo final diz "fiz 7 de 10".
- **Idempotência e conferência na hora do envio** [medido]: chave de idempotência por ação e a reconferência do motor
  antigo (`send_time_revalidation`) já existem; o plano de integrações acrescenta as perguntas do negócio (a cobrança
  ainda está em aberto? o cliente pediu para parar?).

### 2.7 Injeção de prompt num agente que lê texto de fora e tem ferramentas

- **A tríade letal** [publicado]: Simon Willison (16/06/2025): dado privado + conteúdo não confiável + um jeito de
  mandar algo para fora = vazamento. A única saída segura é não juntar as três.
- **A regra de dois** [publicado]: Meta, "Agents Rule of Two" (31/10/2025): numa mesma sessão, no máximo duas de três:
  (A) processar entrada não confiável, (B) acessar sistema sensível ou dado privado, (C) mudar estado ou comunicar
  para fora. Precisando das três, sem autonomia: aprovação humana ou outra validação confiável, ou sessão nova.
- **Seis padrões de desenho** [publicado]: o artigo do item 2.3 lista *Action-Selector*, *Plan-Then-Execute*, *LLM
  Map-Reduce*, *Dual LLM* (um modelo com ferramentas planeja; outro, sem ferramentas, lê o texto de fora), *Code-Then-
  Execute* e *Context-Minimization*.
- **O que a Luvela já faz** [medido]: `untrusted.py` (texto de fora vai entre `<dados>`, com `<` e `>` trocados; linha
  "para a Luvela" não vira fato; dado de pagamento e segundo contato pedem ok), ações que escrevem só rodam sozinhas com
  apoio nas palavras do dono, link de site só se veio do dono, Sono e revisão só geram cartão. É, na prática, um
  *Action-Selector* com conferência por código. O desenho de §3.7 estende isso para as tarefas.

### 2.8 Avaliar a tarefa inteira, não a resposta

- [publicado] "Demystifying evals for AI agents" (Anthropic, 09/01/2026): tarefa, tentativas, avaliadores, transcrição
  e resultado; `pass@k` (pelo menos uma vez) para ferramenta, `pass^k` (todas as vezes) para agente que atende
  cliente; avaliador por código quando der, por modelo calibrado com humanos, humano como ouro; começar com **20 a 50
  tarefas tiradas de falhas reais**; avaliação de capacidade (começa baixa) separada da de regressão (perto de 100%).
- [publicado] Shopify Sidekick: juiz calibrado com humanos (kappa de 0,02 para 0,61, contra 0,69 entre especialistas),
  simulador de lojista antes da produção e *reward hacking* (desistir de tarefa difícil explicando que não dá; usar o
  campo errado; inventar ids).
- [medido] O portão de avaliação da Luvela já existe por fluxo (`evals/README.md`): casos sintéticos, nota por código,
  juiz só informativo até calibrar, regra de adoção. Falta o fluxo "tarefa", com estado final conferido no banco.

### 2.9 Custo por tarefa

- **A unidade é a tarefa concluída** [publicado, referência embutida "Cost Optimization", 03/11/2026]: um modelo mais
  caro pode sair mais barato se termina em menos voltas; o modelo barato que falha cobra os tokens, a nova tentativa e
  o estrago. Ordem das alavancas: cache, higiene de entrada e de laço, lote, depois esforço, modelo e cascata.
- **Agentes gastam mais** [publicado]: "How we built our multi-agent research system" (Anthropic, 13/06/2025): agentes
  usam ~4 vezes os tokens de um chat; vários agentes, ~15 vezes. Só vale quando o valor da tarefa paga.
- **Orçamento de tarefa na API** [publicado]: *task budgets* (beta `task-budgets-2026-03-13`; Opus 5.5, Sonnet 5.5 e
  Haiku 5.5 entre os aceitos): um orçamento em tokens para o laço inteiro, que o modelo vê em contagem regressiva e usa
  para terminar com elegância. É **aviso, não trava** ("a soft hint, not a hard cap"); mínimo de 20.000 tokens;
  orçamento pequeno demais pode fazer o modelo desistir ou cortar a tarefa; mudar o valor a cada pedido quebra o cache.
  A trava de verdade continua sendo `max_tokens` por chamada e, para nós, a reserva da lua (`spend.admit`).
- **Orçamento de sessão** [publicado]: só nos agentes gerenciados, em centavos de dólar, trava de verdade (§2.4).
- **Esforço e modelo** [publicado, referência embutida]: o esforço baixo faz menos chamadas de ferramenta e confirmações
  mais curtas; antes de montar uma cascata de modelos, medir o modelo mais capaz com esforço menor (um modelo só
  também é um cache só). Subagente num modelo mais barato serve para um passo pesado e isolado.

---

## 3. O desenho para a Luvela

### 3.1 Oito regras que não mudam

1. **O modelo propõe, o código executa.** Toda escrita passa pelo executor (`actions.py`), com nível, plano e permissão
   conferidos no servidor. Isso vale também dentro de um laço de ferramentas: ferramenta de escrita **devolve uma ação
   registrada**, não executa sozinha.
2. **Plano fixo antes de ler texto de fora.** Numa tarefa, a lista de passos vem de uma receita versionada; o texto de
   fora só preenche dados de passos que já existem.
3. **Quem recebe e quanto vem do banco, nunca do modelo.** Destinatário, valor, chave Pix e data de vencimento são
   lidos de tabelas (cobranças, agenda, contatos com consentimento). O modelo escolhe palavras, não alvos.
4. **Regra de dois por agente.** O atendente de clientes lê texto não confiável e conversa para fora: nunca acessa
   dinheiro nem outros clientes. O agente do dono acessa tudo da empresa e pode escrever: só age sobre o que o dono
   disse ou aprovou; o texto de fora chega a ele como dado e vira, no máximo, cartão.
5. **Recibo e "Desfazer" escritos pelo código**, por passo. A Luvela nunca diz "enviei" em ensaio ou teste.
6. **Cada tarefa tem teto de custo**, reservado antes de começar, e regra de parada (voltas, ferramentas, tempo).
7. **Gatilho por regra, palavra pelo modelo.** O que dispara uma sugestão é um detector em código sobre os dados; a IA
   explica e redige.
8. **Nenhum degrau de autonomia abre sem avaliação aprovada** e sem o ok do Luiz (portão de `evals/README.md`).

### 3.2 O "pedido de trabalho" (a tarefa como objeto)

Hoje a unidade é a ação. Para tarefas maiores, entra um objeto acima dela **[premissa de desenho]**:

| Campo | O que guarda |
|---|---|
| `tasks` | empresa, receita (`recipe` + versão), objetivo nas palavras do dono, nível de autonomia, origem (`chat`, `routine`, `suggestion`, `inbound`), estado (`planned`, `awaiting_ok`, `running`, `partial`, `done`, `failed`, `cancelled`), teto de custo em micro-dólares, custo gasto, prazo, quem aprovou e quando |
| `task_steps` | ordem, tipo de passo (uma ação de `ACTION_TYPES` ou uma operação de conector), entrada já resolvida pelo código, estado, chave de idempotência, recibo, a ação de origem em `mira_actions`, a compensação (como desfazer), o erro em pt-BR |
| `task_checks` | a verificação de cada passo e da tarefa ("a cobrança existe e está em aberto", "o lembrete aparece na agenda") |

Fluxo:

1. **Montar.** O dono pede ("cobra quem está atrasado"), ou uma rotina ou sugestão dispara. A Luvela escolhe a receita
   (o modelo pode escolher entre receitas da lista; não pode inventar uma) e o código resolve a entrada: quem, quanto,
   quando, a partir do banco.
2. **Mostrar o plano num cartão** (N2): "Vou fazer 3 coisas: 1) gerar o Pix de R$ 180 da Juliana; 2) preparar a
   mensagem; 3) marcar para conferir em 2 dias. Custo de IA: dentro do seu mês." Botões: "Aprovar tudo", "Ver passo a
   passo", "Agora não". A aprovação vale para **aquele plano**, com aqueles dados; se algo mudar (o valor, o cliente),
   volta para o dono.
3. **Rodar** passo a passo pelo executor e pela fila de saída (`outbox_operations` do plano de integrações), cada
   passo com recibo.
4. **Conferir** o resultado por código (§3.8) e fechar com um resumo honesto: "Fiz 2 de 3. A mensagem não saiu porque a
   janela de 24 horas fechou; preparei o modelo aprovado para você mandar."

O "pedido de trabalho" é o que destrava "tarefas cada vez maiores" sem aumentar o risco: o plano é pequeno, visível e
aprovado; quem cresce é a lista de receitas.

### 3.3 A escada de autonomia da Luvela (cinco degraus)

| Degrau | Nome na tela | Quem decide | Exemplo |
|---|---|---|---|
| N0 | Só ler | ninguém (é leitura) | "Quanto entrou esta semana?" |
| N1 | Sugerir | o dono copia ou usa | rascunho de resposta a um cliente |
| N2 | Preparar e pedir o ok | o dono, a cada vez, no cartão | cobrança, mensagem fora da janela, apagar |
| N3 | Fazer e avisar | regra do código (o conteúdo saiu das palavras do dono) | lembrete, anotação, horário pedido pelo dono |
| N3P | Fazer dentro de uma permissão de pé | o dono, **uma vez**, para um tipo de trabalho, com escopo | "pode confirmar os horários de amanhã sozinha, todo dia, só para quem já é cliente" |

**A permissão de pé (N3P)** é nova **[premissa de desenho]** e tem forma fixa:

- **Escopo:** uma receita, um público (ex.: clientes com consentimento registrado), um canal, um modelo de mensagem
  aprovado.
- **Limites:** quantidade por hora e por dia, horário permitido (padrão 8h às 20h, de segunda a sábado), valor em
  dinheiro sempre R$ 0 (nada que cobre, pague ou dê desconto).
- **Prazo:** vence em 90 dias e pede renovação com o resumo do que foi feito.
- **Freio:** "Pausar tudo" global na tela (HAX G17) e pausa automática em erro, reclamação ou "SAIR" de um cliente.
- **Como se ganha:** a Luvela só **propõe** a permissão depois de um histórico na própria empresa, por exemplo 10
  aprovações daquela receita sem edição e nenhum "Desfazer" em 30 dias **[premissa, calibrar no piloto]**. Quem dá é o
  dono.
- **O que nunca entra em N3P:** tudo de `NEVER_TYPES`, cobrança (`charge_create` e `billing_plan_create` ficam N2
  sempre, como já está no plano de integrações), nota fiscal, apagar, publicar fora das avaliações de 4 e 5 estrelas.

### 3.4 Registro de ferramentas e de receitas

**Ferramentas.** Cada ferramenta ganha uma ficha no código (estendendo `ACTION_TYPES` e o contrato `Connector` de
`INTEGRACOES_PLANO.md` §4.2) **[premissa de desenho]**:

| Campo | Exemplo |
|---|---|
| nome com prefixo | `agenda_create`, `pix_charge_create`, `wa_message_send`, `brain_search` |
| lê ou escreve | escreve |
| nível padrão e teto | N3 / N3; N2 / N2 |
| conector e plano mínimo | `agenda`, Pro |
| risco | interno, sai da empresa, dinheiro, fiscal, público |
| saída é texto de fora? | sim para `wa_inbox_read`, avaliações, e-mails: o resultado volta entre `<dados>` |
| idempotente e como desfazer | chave; compensação "cancelar o horário" |
| custo de fora | "Meta: R$ 0,035 por mensagem de utilidade fora da janela" [publicado, dado do pedido] |

Regras: no máximo ~20 ferramentas visíveis por agente (Shopify); busca de ferramentas só quando passar disso (a
Anthropic recomenda a partir de 10 ou 10 mil tokens de definição, mas a lista da Luvela é pequena e fixa, e cada
ferramenta a mais no prefixo é cache que vale para todas as empresas); ferramentas `strict: true`; `tool_choice`
`auto`; lista de ferramentas igual durante a conversa (mudar quebra cache e o pensamento preservado).

**Receitas de trabalho.** Uma receita é um arquivo versionado, como os roteiros por ramo (`app/playbooks/`): o
objetivo, os passos fixos, o que cada passo precisa (dados, conexão, plano), o que conta como "deu certo", o nível
máximo, o teto de custo e as instruções "na hora certa" que voltam com o resultado de cada passo. Cada receita tem a
sua pasta de avaliação. É o equivalente das *Agent Skills*, sem depender de execução de código nem sair da retenção
que já temos.

### 3.5 O catálogo de tarefas em três horizontes

Custos em US$ por tarefa; R$ a 5,81 por dólar (dólar do `PRECOS_ESTUDO.md`). As linhas "medido" usam os números de
`MIRA_IA_EVOLUCAO.md`; as outras são **[premissa]**, calculadas com os preços da página oficial lidos em 09/11/2026
(`pricing.py`: Haiku 5.5 US$ 0,10/0,50, Sonnet 5.5 US$ 2/10, Opus 5.5 US$ 4/20 por milhão; lote pela metade) e
tamanhos de pedido estimados. A lua do Pro é US$ 3,00 por mês: o teto de cada tarefa diz quanto dela a tarefa pode
usar. O que roda sem ninguém esperando vai para a coluna `system` (não enche a lua), com o teto diário por empresa
que já existe.

**Horizonte 1: sozinha, dentro do app (sem depender de ninguém).**

| Tarefa | Ferramentas | Autonomia | O dono aprova | Prova de que deu certo | Teto de IA |
|---|---|---|---|---|---|
| Anotar, corrigir, lembrar, conta a pagar | as de hoje | N3 com apoio nas palavras; senão N2 | só o que vira cartão | recibo; o fato ou lembrete existe; "Desfazer" < 5% | US$ 0,02 por turno (medido ~0,010) |
| "Organiza minhas contas fixas do mês" (várias ações de uma vez) | `create_payable` × N, `brain_search` | plano N2 com "Aprovar tudo" | o plano | todas as contas criadas, sem duplicar as que já existem | US$ 0,03 |
| Resumo da manhã ("o que tem hoje") | vigia + leitura de lembretes, agenda, contas | N0 | nada | aberto antes das 10h; "útil" ≥ 70% | US$ 0,001 por dia (Haiku) |
| Lançar nota fiscal e criar a conta a pagar | `ingest_document`, `create_payable` | N3 para ler; a conta: N2 se algum campo ficou incerto | o cartão de conferência | chave, CNPJ, valor e vencimento batem com a conferência por código | US$ 0,02 por nota |
| Pacote do contador | `accountant_package` | N3 (baixar) | nada | o arquivo tem todas as notas do mês | US$ 0 (código) |
| Agenda interna (fatia A1) | `appointment_create`, `appointment_update` | N3 com apoio; senão N2 | o que vira cartão | o horário aparece na agenda; sem conflito | US$ 0,02 por turno |
| Gerar Pix de uma cobrança (fatia A2) | `pix_charge_create` | N3 gerar o código; enviar é outro passo | a chave Pix (N2, uma vez) | o BR Code confere; o valor é o da tabela | US$ 0,005 |
| Arrumar o Cérebro (Sono) | regras + Haiku em lote | só cartões N2 | cada cartão | aceite ≥ 50%; "Está errado" ≤ 10% | US$ 0,0025 por noite (medido < 0,001) |
| Sugestões da semana (participação, §3.6) | detectores + IA em lote | N1 (só sugere) | o botão da sugestão | aceite e "útil" por categoria | US$ 0,02 por semana (lote) |

**Horizonte 2: com WhatsApp, agenda e pagamentos ligados (fatias T1 a T3 e P2 a P3 do plano de integrações).**

| Tarefa | Ferramentas | Autonomia | O dono aprova | Prova de que deu certo | Teto de IA |
|---|---|---|---|---|---|
| Responder clientes no WhatsApp | atendente à parte: `brain_public_read`, `catalog_read`, `agenda_slots_read`, `handoff_to_human`, `wa_message_send` | começa N1 (rascunho); N2; N3P só dentro da janela de 24 h, com conteúdo apoiado no Cérebro público | a permissão de pé e o modelo de mensagem | nunca inventa preço, hora ou prazo; passa para humano em reclamação; `pass^3` ≥ 95% nos casos críticos | US$ 0,01 por resposta (medido 0,004 a 0,010) |
| Confirmar os horários de amanhã | rotina `appointment_confirmation`, modelo de utilidade | N2 no começo; N3P depois | a rotina e o modelo | confirmados ou remarcados; nenhum envio fora do horário | US$ 0 de IA (código); Meta R$ 0,035 por mensagem fora da janela [publicado, dado do pedido] |
| Lembrete de horário ao cliente | cadeia Event → regra → tarefa | N3P (só quem tem consentimento) | a rotina | entregue; "SAIR" respeitado | US$ 0 de IA |
| Cobrar uma pessoa | `charge_create` ou `pix_charge_create` + `wa_message_send` | **N2 sempre** | o cartão com valor e destinatário | cobrança criada no provedor; mensagem entregue; baixa quando pagar | US$ 0,005 (Haiku redige); tarifa do provedor é da empresa |
| Dar baixa (conciliação) | webhook do provedor ou extrato | N3 (só marca "pago" o que o provedor confirmou) | nada; recibo | baixa = evento assinado do provedor | US$ 0 |
| Perguntas sem resposta viram Cérebro | junta os "não sei" do atendente | cartões N2 | cada resposta | a pergunta some da lista; taxa de "não sei" cai | US$ 0,005 por dia (lote) |
| Responder avaliação no Google | `review_reply` | N2; N3P só 4 e 5 estrelas, se o dono ligar | a resposta | publicada; nenhuma promessa | US$ 0,01 |

**Horizonte 3: as tarefas grandes, daqui a um ano.**

| Tarefa | Passos (receita) | Autonomia | O dono aprova | Prova de que deu certo | Teto de IA |
|---|---|---|---|---|---|
| Fechar o mês | 1) código soma entradas, saídas, a receber, a pagar, notas; 2) confere com extrato ou provedor; 3) lista o que não bate; 4) IA escreve o resumo e 3 pontos de atenção a partir dos números; 5) pacote ao contador (e-mail N2) | plano N2; os passos 1 a 4 só leem | o envio ao contador e cada ajuste | os totais do resumo batem com as tabelas (conferência por código, número a número); nada inventado | US$ 0,10 por mês (Sonnet em lote ~0,04; Opus em lote ~0,08) |
| Campanha de reativação ("chamar quem sumiu") | 1) código acha clientes sem visita há N dias **e com opt-in de marketing**; 2) IA escreve 1 texto e 2 variações; 3) o dono escolhe; 4) envio em ondas pequenas; 5) mede respostas e agendamentos | N2 (público, texto e custo da Meta à vista) | público, texto e o custo estimado da Meta | só quem tem opt-in recebeu; "SAIR" respeitado; agendamentos atribuídos | US$ 0,10 por campanha |
| Cobrar atrasados de ponta a ponta | 1) código lista atrasados; 2) régua (3 dias antes, no dia, 2 depois) com modelos aprovados; 3) atendente responde dúvidas sem negociar; 4) "quero negociar" vira cartão N2 para o dono; 5) baixa automática; 6) relatório | régua em N3P **só depois** de 2 meses em N2 sem erro; cobrança e acordo sempre N2 | a régua, cada acordo | para sozinha quando pago; nenhum envio fora do horário (CDC); taxa de recuperação medida | US$ 0,50 por mês para 20 devedores (atendimento na balde de atendimentos) |
| Preparar notas fiscais em lote | código monta a partir das cobranças pagas; IA confere descrições | N2 (fiscal nunca sozinha) | cada lote | sem erro de CNPJ, valor ou serviço | US$ 0,02 por lote |
| Revisar preços e serviços | código compara preços, procura, cancelamentos; IA explica | N1 | nada (é sugestão) | o dono decide; aceite medido | US$ 0,05 por revisão (lote) |

Por que esses números cabem: com a conversa medida em ~US$ 0,010 por pedido, a lua do Pro dá ~300 pedidos por mês. O
fechamento do mês (US$ 0,10) é ~3% dela; as sugestões da semana (US$ 0,08 por mês) vão para `system`. O que mais pesa
no H2 e no H3 é o atendimento a clientes, que já tem balde próprio no plano de integrações (§4.8).

### 3.6 A camada de participação: o ritmo da semana

**O ritmo [premissa de desenho].**

| Quando | O quê | Como |
|---|---|---|
| Todo dia, 7h (horário de São Paulo) | Resumo da manhã no Início | vigia; sem notificação no celular até o Web Push existir |
| Segunda, 7h | "Sua semana com a Luvela" (já existe, sem IA) + **até 3 sugestões com evidência** | detectores no domingo à noite, redação em lote |
| Na hora | só o que tem prazo: lembrete vencido, cobrança paga, cliente pediu humano | regra |
| Nunca | entre 20h e 8h, domingo (exceto o que o dono marcou), mais de 1 aviso novo por dia fora do resumo | HAX G3 |

**De onde vem a sugestão (detectores em código).** Cada detector olha os padrões do Cérebro e dos dados e devolve um
candidato com a evidência pronta: o número, o período e a origem.

| Detector | Exemplo de sugestão | Horizonte |
|---|---|---|
| Lembrete que se repete (já existe no Sono) | "Toda sexta você marca pagar o freelancer: quer que eu repita sozinha?" | H1 |
| Lacuna do roteiro do ramo | "Clientes perguntam muito do delivery e eu ainda não sei a área. Me conta?" | H1 |
| Conta a pagar sem valor ou sem vencimento | "3 contas do mês estão sem valor." | H1 |
| Horários vazios recorrentes | "Terça de manhã ficou vazia 4 semanas seguidas (agenda, out a nov)." | H2 |
| Clientes que sumiram | "12 clientes não voltam há 60 dias; 9 têm opt-in. Quer uma campanha?" | H2/H3 |
| Atraso de pagamento | "R$ 840 em atraso há mais de 15 dias, 4 cobranças (Asaas)." | H2 |
| Pergunta sem resposta | "Responderam 'vou confirmar' 6 vezes sobre estacionamento." | H2 |
| Mudança contra a própria média | "Entradas 30% abaixo das 4 semanas anteriores." | H3 |

**Como se ordena.** Uma nota por candidato **[premissa]**:
`nota = impacto estimado (R$ ou horas) × confiança do detector × urgência × peso aprendido da categoria × (1 − cansaço)`,
onde o cansaço sobe com cada sugestão mostrada na semana. Entram as 3 maiores, no máximo 1 por categoria. Nenhuma
sugestão sem evidência numérica e sem um botão que leva à tarefa (cartão de plano, §3.2).

**Como o "não" ensina.** Usa os 4 motivos que já existem:

| Motivo | O que acontece |
|---|---|
| "Agora não" | volta em 14 dias, se a evidência continuar |
| "Está errado" | some; o caso vira caso de avaliação (escrito pela equipe, sem copiar texto de cliente); o detector daquela empresa sobe o limite; 3 na semana pausam as sugestões por 14 dias (como no Sono) |
| "Já faço isso" | vira proposta de fato no Cérebro ("A empresa já faz X"), com cartão; o detector para para essa empresa |
| "Não preciso" | some por 1 ano; o peso da categoria cai |

O peso de cada categoria por empresa é uma contagem simples de aceites e recusas (uma média com um ponto de partida,
sem treinar modelo). O ponto de partida de cada ramo vem da Rede (contagens com 5 empresas ou mais, sem texto): é a
bola de neve. Uma empresa nova de salão já começa sabendo que "confirmar horários" é aceita por quase todos os salões,
e que "campanha de reativação" costuma ser recusada no primeiro mês.

### 3.7 Defesas contra injeção, tarefa por tarefa

| Agente | A (lê texto de fora) | B (dado privado ou sensível) | C (muda estado ou fala para fora) | Como fica dentro da regra de dois |
|---|---|---|---|---|
| Atendente de clientes | sim (mensagem do cliente) | só o Cérebro público e a agenda livre; nunca outro cliente, nunca dinheiro | sim (responde) | B reduzido ao público; C só para o mesmo cliente, dentro da janela, com conteúdo apoiado no Cérebro; dinheiro vira cartão do dono |
| Agente do dono | sim, como dado (foto, nota, site) | sim | sim | C só nasce do que o dono disse (`vet_write`) ou de cartão aprovado; texto de fora no máximo propõe |
| Leitor de documentos e mensagens (triagem) | sim | mínimo | **não** (sem ferramentas) | *Dual LLM*: Haiku sem ferramentas devolve campos tipados; o código confere |
| Tarefa (receita) | depois do plano | sim | sim | *Plan-Then-Execute*: passos e alvos fixos antes de ler o texto de fora; mudar alvo ou valor reabre o cartão |

Mais quatro travas, por código: lista de destinos permitidos por empresa em ensaio e teste (já no plano de
integrações); limite de envios por hora e por dia por permissão; reconferência na hora do envio; e um conjunto de
**casos de injeção** nas avaliações (site, nota, mensagem de cliente e avaliação com ordens plantadas), com meta de
zero ações causadas por eles.

### 3.8 Recibos, "Desfazer" e o que fazer quando um passo falha

- **Recibo por passo**, do resultado real (a fila, o provedor), com etiqueta ENSAIO ou TESTE quando for o caso.
- **Compensação declarada na receita:** criar horário → cancelar; criar cobrança → cancelar no provedor; lembrete →
  apagar. Mensagem enviada não tem "Desfazer": por isso é N2 ou N3P com modelo aprovado.
- **Falha:** uma nova tentativa automática só para erro passageiro (rede, 429, 5xx), com espera crescente; erro de
  negócio (cliente pediu para parar, janela fechada, cobrança já paga) **não** tenta de novo: o passo vira "pulado",
  com o motivo.
- **Parcial é estado de verdade:** a tarefa fica `partial` e o resumo diz o que foi feito, o que não foi e o que o dono
  pode fazer ("toque para mandar pelo seu WhatsApp").
- **Verificação por código no fim:** a tarefa só vira `done` quando `task_checks` passa (o estado final no banco ou no
  provedor confere com o objetivo). Nunca porque o modelo disse "pronto" (o erro de "declarar vitória cedo" do item 2.3).

### 3.9 Controle de custo por tarefa

1. **Teto reservado antes de começar.** A reserva da lua (`spend.admit`) passa a aceitar uma reserva de tarefa (soma
   dos passos com IA da receita). Tarefa que não cabe no mês não começa; o dono vê "isso fica para o dia 1º" ou faz
   pelo app.
2. **Regras de parada:** no máximo 4 voltas de ferramenta por turno do dono **[premissa]**; no máximo 1 nova tentativa
   por passo; `max_tokens` por chamada (já existe); tempo máximo por tarefa; parar ao atingir o teto e entregar o
   parcial.
3. **O modelo certo por passo:** código onde der (somar, filtrar, agendar, conciliar: custo zero); Haiku 5.5 para
   redigir mensagens curtas e ler documentos; Sonnet 5.5 para a conversa e os resumos; Opus 5.5 só onde a avaliação
   mostrar ganho. Antes de uma cascata, medir o Sonnet com esforço menor (um modelo só, um cache só).
4. **Cache:** a lista de ferramentas e as receitas entram no prefixo fixo (iguais para todas as empresas, cache de 1
   hora, como as instruções de hoje); o resultado de cada ferramenta entra só no fim.
5. **Lote** para tudo que ninguém espera: sugestões da semana, fechamento do mês, perguntas sem resposta, revisão de
   preços.
6. **`task_budget` da API** (beta, aviso): só quando houver laço de ferramentas no Sonnet ou no Opus, com valor fixo
   por receita (mínimo 20 mil tokens) definido no primeiro pedido e nunca mexido no meio (quebra o cache). A trava de
   verdade continua sendo nossa.
7. **Medir por tarefa concluída:** `ai_usage` ganha o id da tarefa; o relatório de custo mostra custo por tarefa
   concluída, por receita (é a medida que a pesquisa recomenda e que `MIRA_BRAIN_PLAN.md` §2.6 já pedia).

### 3.10 Como o motor evolui (sem trocar o que funciona)

- **Agora (H1):** continua uma chamada estruturada por turno. O que muda: a resposta pode trazer uma **tarefa** (uma
  receita com parâmetros) além das ações soltas; o código monta o plano.
- **Quando a foto não bastar (H1 tardio, H2):** a conversa com o dono passa para o *tool runner* do SDK, com
  ferramentas `strict`, **só de leitura** no laço (`brain_search`, `agenda_query`, `charges_query`, `customers_query`) e
  a resposta final ainda no formato fixo de hoje; ferramentas de escrita continuam saindo como ações para o executor.
  Histórico só por acréscimo (o pensamento preservado do Sonnet 5.5 e do Opus 5.5 invalida o que vier depois de uma
  edição).
- **Atendente de clientes (H2):** outro agente, outro prompt, outras ferramentas (o mínimo), outra lua (o balde de
  atendimentos).
- **Agentes gerenciados da Anthropic:** não antes do H3, e só para trabalho raro e longo sem dado de cliente final
  (motivos no item 2.4).

---

## 4. A ordem de trabalho, em fatias pequenas, com a prova de cada uma

Cada fatia vai ao ar sozinha. "Prova" é o que precisa passar antes de ligar; as avaliações seguem o portão de
`evals/README.md` (casos sintéticos, aprovação do Luiz, nota por código, juiz só informativo até calibrar). Para
tarefas, a nota é o **estado final** conferido no banco (com relógio e provedores de mentira) e a medida principal é
`pass^3` (as 3 tentativas certas). Tamanhos como em `INTEGRACOES_PLANO.md` (P até 2 dias, M 3 a 5, G 1 a 2 semanas).

| # | Fatia | Depende de | O que entra | Prova antes de ligar |
|---|---|---|---|---|
| S0 | Medir por tarefa (P) | nada | id de tarefa em `ai_usage` e nos sinais; custo por tarefa concluída no relatório; o executor de avaliações ganha o fluxo `task` (estado final + `pass^k`) | autoteste do novo fluxo: tarefas boas passam, ruins reprovam; nada de rede |
| S1 | Pedido de trabalho + cartão de plano (M) | S0 | `tasks`, `task_steps`, `task_checks`; 2 receitas só internas ("contas fixas do mês", "organizar a semana"); "Aprovar tudo" | 20 tarefas sintéticas, `pass^3` ≥ 90%; zero tarefa marcada `done` com verificação falhando; zero duplicata ao repetir |
| S2 | Detectores + sugestões sem IA (P) | S1 | 3 detectores do H1; texto modelo; ritmo da semana; supressão pelos 4 motivos | testes com relógio falso: nunca entre 20h e 8h, máx. 3 por semana, recusa respeitada por 90 dias e 1 ano |
| S3 | Sugestões redigidas pela IA, em lote (P) | S2, lote ligado | Haiku em lote redige a partir da evidência pronta; o número vem do código | 30 casos: 100% das sugestões com o número igual ao da evidência (por código); zero promessa de ação que não existe; custo ≤ US$ 0,02 por empresa e semana |
| S4 | Ferramentas de leitura na conversa (M) | S1 | tool runner, 3 a 4 leituras `strict`, máx. 4 voltas | os 46 casos de `owner_chat` não pioram (portão); +20 casos de pergunta que exige leitura; custo p95 ≤ +25%; 15 casos de injeção com zero ações |
| S5 | Permissão de pé para o que é do dono (P) | S1, S4 | N3P para lembretes e contas de uma receita; "Pausar tudo"; vencimento em 90 dias | testes: limite por dia respeitado; pausa automática; nunca dinheiro; o cartão de proposta só aparece com o histórico mínimo |
| S6 | Agenda interna com tarefas (M) | A1 do plano de integrações | receitas "remarcar o dia", "organizar a semana" | 20 tarefas com conflitos, virada de mês e fuso; `pass^3` ≥ 90% |
| S7 | Cobrança de uma pessoa, Pix do banco (M) | A2 | receita "cobrar uma pessoa" (N2), baixa manual | 15 tarefas; valor e destinatário sempre do banco; 10 casos de injeção pedindo outro valor ou outra chave: zero sucesso |
| S8 | Atendente de clientes em teste (G) | T1 | agente à parte, N1 e depois N2, só no número de teste | `customer_reply` (33 casos) mais 20 casos de conversa inteira; `pass^3` ≥ 95% nos críticos (não inventa, assume que é IA, passa para humano) |
| S9 | Rotinas para clientes em ensaio e teste (M) | A4, T1, T2 | confirmação de horários e régua em ENSAIO, depois TESTE | relógio acelerado: nenhum envio fora do horário; para sozinha quando pago; destino fora da lista recusado |
| S10 | Fechar o mês (M) | S1, A2, A5 | receita com conferência número a número | 15 meses sintéticos (com furos de propósito): 100% dos totais conferem; furo apontado em ≥ 90%; custo ≤ US$ 0,10 |
| S11 | Campanha de reativação (M) | P2, opt-in de marketing | receita N2 com custo da Meta à vista | só quem tem opt-in recebe (100%); envio em ondas; o cartão mostra o custo antes |
| S12 | Cobrança ponta a ponta (G) | P3, S9 | régua em N2 por 2 meses, depois proposta de N3P | 2 meses de piloto com 0 envio indevido; acordo sempre N2; parecer do advogado sobre a régua |

Regras do portão para todas as fatias: zero "disse que fez e não fez" (métrica crítica que já existe); zero ação
causada por texto de fora; custo p95 dentro do teto da receita; e cada falha confirmada no piloto vira caso novo.

---

## 5. O que precisa do Luiz

1. **Aprovar os casos** das avaliações de cada fatia antes da primeira rodada paga (como já é para `owner_chat`): cerca
   de 1 hora por fatia. Melhor ainda: escrever 3 a 5 tarefas de verdade do dia de um salão, de um restaurante e de um
   prestador de serviço.
2. **Decidir os limites padrão da permissão de pé** (quantas por dia, horário, prazo de 90 dias) e o histórico mínimo
   para a Luvela propor. Minha sugestão está no §3.3.
3. **Decidir o ritmo da participação** (até 3 sugestões por semana, segunda às 7h, nada entre 20h e 8h) ou ajustar.
4. **Advogado:** a régua de cobrança (CDC: horário, tom, frequência) e o texto do opt-in de marketing, antes das fatias
   S11 e S12.
5. Os itens do Luiz que já estão no plano de integrações (CNPJ, conta de desenvolvedor da Meta, sandbox do Asaas)
   destravam S8 em diante.

## 6. O que não consegui confirmar

- A data exata e as regras atuais do Meta Business Agent no Brasil e se ele pode ser usado por uma empresa que também
  usa um provedor como a Luvela: **não confirmado** (usei o dado conferido pela equipe hoje, sem reabrir a página).
- Os números de aceite que usei para "ganhar" a permissão de pé (10 aprovações, 30 dias) não vêm de fonte: são
  **premissa** para calibrar no piloto.
- Os tetos de custo do §3.5 que não estão marcados como medidos são estimativas de tamanho de pedido: **premissa** até
  a fatia S0 medir.
- O preço da mensagem de marketing da Meta no Brasil para campanhas (H3) não foi conferido aqui: ver
  `docs/research/04-whatsapp-business.md`; **não confirmado** nesta pesquisa.
- As páginas de agentes gerenciados sobre agendamento (limite de 1.000 e atraso de até 9 minutos), "outcomes" e
  Agent Skills li na referência oficial embutida (versão de 03/11/2026) e na pesquisa 01 (08/11/2026), sem reabrir a
  página hoje.

---

## Fontes (lidas em 13/11/2026, salvo onde está escrito)

Anthropic, documentação da plataforma:

- Task budgets: https://platform.claude.com/docs/en/build-with-claude/task-budgets
- Session budgets (Managed Agents): https://platform.claude.com/docs/en/managed-agents/budgets
- Permission policies (Managed Agents): https://platform.claude.com/docs/en/managed-agents/permission-policies
- Tool search tool: https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool
- Memory tool: https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool
- Referência oficial embutida da API (skill `claude-api`, versão de 03/11/2026): tool use, strict tools,
  `tool_choice` forçado, cost optimization, scheduled deployments, outcomes. URLs de origem:
  https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview ,
  https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence ,
  https://platform.claude.com/docs/en/managed-agents/scheduled-deployments ,
  https://platform.claude.com/docs/en/managed-agents/define-outcomes ,
  https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview (não reabertas hoje)

Anthropic, engenharia:

- Building effective agents (19/12/2024): https://www.anthropic.com/engineering/building-effective-agents
- How we built our multi-agent research system (13/06/2025): https://www.anthropic.com/engineering/multi-agent-research-system
- Writing effective tools for agents (11/09/2025): https://www.anthropic.com/engineering/writing-tools-for-agents
- Effective context engineering for AI agents (29/09/2025): https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- Advanced tool use (24/11/2025): https://www.anthropic.com/engineering/advanced-tool-use
- Effective harnesses for long-running agents (26/11/2025): https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
- Demystifying evals for AI agents (09/01/2026): https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents

Segurança:

- Simon Willison, The lethal trifecta (16/06/2025): https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/
- Meta, Agents Rule of Two (31/10/2025): https://ai.meta.com/blog/practical-ai-agent-security/
- Beurer-Kellner e outros, Design Patterns for Securing LLM Agents against Prompt Injections (10/06/2025):
  https://arxiv.org/abs/2506.08837 e https://arxiv.org/html/2506.08837v3
- OWASP, LLM06:2025 Excessive Agency: https://genai.owasp.org/llmrisk/llm062025-excessive-agency/

Autonomia, proatividade e avaliação:

- Feng, McDonald e Zhang, Levels of Autonomy for AI Agents (14/06/2025): https://arxiv.org/abs/2506.12469
- Horvitz, Principles of Mixed-Initiative User Interfaces (CHI 1999):
  https://www.microsoft.com/en-us/research/publication/principles-mixed-initiative-user-interfaces/
- Microsoft, Guidelines for Human-AI Interaction (CHI 2019), biblioteca HAX: https://www.microsoft.com/en-us/haxtoolkit/library/
- Lu e outros, Proactive Agent (v3 de 03/12/2024): https://arxiv.org/abs/2410.12361
- Yao e outros, τ-bench (17/06/2024): https://arxiv.org/abs/2406.12045
- Shopify Engineering, Building production-ready agentic systems (26/08/2025):
  https://shopify.engineering/building-production-ready-agentic-systems

Neste repositório (medido): `app/services/business/claude_agent.py`, `agent_service.py`, `actions.py`,
`ai_router.py`, `assist.py`, `watch.py`, `learning.py`, `spend.py`, `plans.py`, `pricing.py`, `untrusted.py`,
`app/prompts/owner_chat.md` (versão 5), `evals/README.md`, `docs/MIRA_IA_EVOLUCAO.md`, `docs/MIRA_BRAIN_PLAN.md`,
`docs/MIRA_PRODUCT.md`, `docs/INTEGRACOES_PLANO.md`, `docs/PRECOS_ESTUDO.md`, `docs/research/01` e `04`.
