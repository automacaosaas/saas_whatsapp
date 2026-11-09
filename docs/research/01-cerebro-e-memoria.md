# Pesquisa 01 — Cérebro e memória da Mira

> **Tema:** como construir o "cérebro" de cada empresa (que entende, rotula e continua aprendendo sobre um negócio) e o agente que opera o próprio app.
> **Data da pesquisa:** 08/11/2026 · **Para:** Luiz (decisões) e quem for implementar · **Natureza:** pesquisa; nenhum código do repositório foi alterado.
> **Convenções:** todo preço, limite ou lei vem com fonte e data. O que não deu para verificar está marcado **a confirmar**. Contas feitas por nós estão marcadas **estimativa** e mostram as premissas. Preços em US$ convertidos a **R$ 5,50/US$** (câmbio conservador; ver §5.1).

---

## Resumo

O cérebro de cada empresa deve morar no **nosso banco**: fatos com origem, data e validade; clientes, produtos, fornecedores e suas relações; a linha do tempo do que aconteceu; resumos; e **playbooks por tipo de negócio**.
A Claude recebe uma **"foto" compacta e estável** desse cérebro, com cache, e **ferramentas pequenas** para consultar e agir — o caminho que Anthropic, Shopify e os estudos de memória de 2025–2026 apontam.
O agente roda na **Messages API com nossas ferramentas**, com quatro níveis de autonomia e aprovação de um toque no que sai da empresa ou mexe com dinheiro.
**Managed Agents** fica para tarefas longas e opcionais: é beta, sem ZDR, guarda transcrições e limita a 300 criações por minuto por organização.
Tudo que entra (mensagens, áudios, notas, site) passa por uma **triagem barata (Haiku 5.5)** com validação por código, e um **"sono da Mira"** noturno (Batch, −50%) arruma o cérebro.
A melhora vira número: **"Nota do cérebro"** por empresa e avaliações por segmento antes de trocar prompt ou modelo.
Maior risco: **custo** — no limite do Pro, responder todo cliente com Sonnet custaria ~US$ 40/mês; com Haiku primeiro e cache, ~US$ 2–10 (estimativas, §5.2).

---

## 1. O que existe hoje no mercado

### 1.1 As formas de memória de agentes (2025–2026)

| Tipo | O que guarda | Exemplo de pesquisa ou mercado | Força | Fraqueza |
|---|---|---|---|---|
| **Fatos estruturados** (memória semântica) | "Abre de 9h às 18h", "Corte masculino R$ 45", com chave, origem e data | Mem0 extrai e consolida fatos de conversas: no benchmark LOCOMO, +26% (relativo) na nota do juiz LLM sobre a memória da OpenAI, p95 de latência 91% menor e mais de 90% de economia de tokens contra "conversa inteira no contexto" (paper, 28/04/2025) | barato, auditável, o dono corrige | precisa de esquema e de regra para conflitos |
| **Busca semântica (RAG com embeddings)** | trechos de site, cardápio, contratos, conversas antigas | *Contextual Retrieval* da Anthropic: −49% de falhas de busca (embeddings + BM25 com contexto) e −67% com reranking (19/09/2024) | escala para muito texto | custo de indexar; pode trazer o trecho errado; risco de vazar entre clientes se o filtro falhar (OWASP LLM08:2025) |
| **Grafo de conhecimento temporal** | cliente ↔ pedidos ↔ produtos; fornecedor ↔ notas; "o que mudou e quando" | Zep/Graphiti: 94,8% vs 93,4% do MemGPT no DMR; no LongMemEval, até +18,5% de acerto e −90% de latência (paper, 20/01/2025). No Graphiti, fatos têm janela de validade e são invalidados, não apagados (licença Apache-2.0; Neo4j, FalkorDB, Neptune) | responde perguntas de relação e de histórico | infraestrutura extra e mais complexidade |
| **Memória episódica** (linha do tempo) | o que aconteceu, quando, com quem | LongMemEval (ICLR 2025): 500 perguntas em 5 habilidades — extração, raciocínio entre sessões, temporal, atualização de conhecimento e abstenção; assistentes comerciais perdem ~30% de acerto em interações longas | base para métricas e para "lembrar do cliente" | cresce sem parar; precisa de resumo |
| **Resumos e reflexões** (consolidação) | "estado da empresa", resumo por cliente, o que falta | Letta *sleep-time compute* (arXiv 2504.13171, 17/04/2025): agentes trabalham o contexto antes da pergunta chegar (números de ganho só em resumos de terceiros — **a confirmar**). Anthropic *Dreams* (prévia de pesquisa, 2026): reorganiza a memória a partir de 1 a 100 sessões, gerando um novo "store" sem mexer no original | mantém o contexto pequeno e atual | um erro de resumo se espalha; precisa de revisão |
| **Procedural** (como agir) | roteiros por tipo de negócio, preferências do dono | Agent Skills da Anthropic (pastas com `SKILL.md` carregadas sob demanda); "Sidekick Skills" da Shopify (prompts reutilizáveis, Winter '26 Edition, 10/12/2025) | conhecimento de domínio sem inflar o prompt | precisa de curadoria |

Lições que valem para a Mira:

- **Base pequena vai inteira no prompt.** A Anthropic recomenda pular o RAG quando a base de conhecimento tem menos de 200 mil tokens (~500 páginas) e colocá-la toda no prompt com cache (19/09/2024). O cérebro de uma pequena empresa (serviços, preços, horários, regras) cabe com folga.
- **Memória ganha em custo e latência, nem sempre em acerto.** O paper do Mem0 mostra economia forte contra o contexto completo; uma transcrição de terceiros da tabela do paper indica nota maior para o contexto completo (72,9 vs 66,9) — **a confirmar no PDF**. Números mais novos do blog do Mem0 (92,5 no LoCoMo, 94,4 no LongMemEval) são do próprio fornecedor.
- **Validade no tempo importa.** Preço e horário mudam; a memória precisa guardar "valia até quando" e não apenas sobrescrever (Graphiti).
- **Grafo não precisa ser caro.** O LazyGraphRAG da Microsoft Research indexa ao mesmo custo do RAG vetorial, 0,1% do GraphRAG completo (nov/2024): dá para montar relações sob demanda.
- **Contexto enxuto e ferramentas boas vencem prompt gigante.** Anthropic, *Effective context engineering* (29/09/2025): buscar "na hora certa" com ferramentas, compactar conversas longas, notas estruturadas fora da janela e subagentes que devolvem resumos de 1.000–2.000 tokens.

### 1.2 O que a Claude oferece hoje (verificado em 08/11/2026)

Fontes principais: referência local `claude-api` (skill 2.1.317) e páginas oficiais em platform.claude.com (lista completa em §8).

| Recurso | Situação | O que faz | Usar na Mira? |
|---|---|---|---|
| **Tool use + tool runner** (SDK Python, `client.beta.messages.tool_runner`, `@beta_tool`) | runner em beta no SDK | o SDK roda o laço chamar → executar → devolver; dá para aprovar ou negar antes de executar; retoma `pause_turn` sozinho desde `anthropic` 1.1.0 (o repo usa 2.6.0) | **Sim, base do agente** |
| **Ferramentas `strict: true` + saídas estruturadas** (`output_config.format`) | disponível | JSON sempre válido no esquema; sem esquemas recursivos, sem `minLength`/`maximum` (o SDK valida no cliente) | **Sim** (triagem, ações) |
| **`tool_choice` forçado** | proibido no Opus 5.5, Sonnet 5.5 e Fable 5.1 (erro 400) | — | usar `auto` + instrução + `strict` |
| **Prompt caching** | disponível | leitura custa 0,05× da entrada no Opus 5.5 e no Sonnet 5.5 (0,1× na maioria); escrita 1,25× (5 min) ou 2× (1 h); mínimo de 512 tokens nos modelos 5.x; até 4 marcadores; cache separado por workspace da Anthropic | **Sim, maior alavanca de custo** |
| **Mensagens `role: "system"` no meio da conversa** | sem beta no Opus 5.5 e Sonnet 5.5 (não no Haiku 5.5) | nova instrução sem invalidar o cache | **Sim** (contexto da tela, correções) |
| **Context editing** (beta `context-management-2025-06-27`) e **compaction** (beta `compact-2026-01-12`) | beta | limpa resultados antigos / resume a conversa | só em conversas longas; o guia de custo avisa que limpar não economiza (quebra o cache) |
| **Memory tool** (`memory_20250818`) | estável; elegível a ZDR | Claude lê/escreve arquivos em `/memories`; nós guardamos. Com context editing, +39% numa avaliação interna de busca agêntica (só context editing: +29%) e −84% de tokens numa avaliação de 100 turnos (29/09/2025) | **Não no chat**: a API injeta "veja sua memória antes de tudo", o que soma uma chamada por tarefa. Opcional em jobs longos |
| **Agent Skills** | estável; não elegível a ZDR | ~100 tokens por skill até ser usada, <5 mil ao carregar; exige *code execution*; na API não tem rede nem instala pacotes; compartilhadas no workspace inteiro | **Agora não**: playbooks ficam como arquivos nossos, injetados na hora |
| **Tool search / `defer_loading`** | disponível | carrega ferramentas sob demanda; compensa acima de ~10 mil tokens de esquemas | depois de ~20–30 ferramentas |
| **Programmatic tool calling** | disponível | scripts chamam ferramentas no container; a doc relata 24% menos tokens de entrada em busca agêntica | fase 3 (análises) |
| **Advisor tool** (beta `advisor-tool-2026-03-01`) | beta | modelo barato executa e consulta um modelo forte; pares válidos incluem Haiku 5.5 ou Sonnet 5.5 com conselheiro Opus 5.5 | **testar** no chat do dono |
| **Batch API** | disponível | −50% em todos os tokens, inclusive cache; resultado em até 24 h; retém 29 dias | **Sim** para jobs noturnos/semanais |
| **Web fetch / web search** | disponível | fetch sem custo extra além dos tokens; busca US$ 10 por 1.000 | já usado para ler o site |
| **Visão e PDF** | estável | imagem custa ⌈largura/28⌉ × ⌈altura/28⌉ tokens (até 2.576 px e 4.784 tokens nos modelos 4.7+); PDF até 600 páginas, ~1.500–3.000 tokens de texto por página | notas fiscais em foto/PDF |
| **User profiles** (`/v1/user_profiles`) | disponível | marca de qual cliente final é cada chamada; uma punição de segurança atinge só aquele perfil, não a organização inteira; não muda preço | **Sim**: um perfil por empresa |
| **Managed Agents** (beta `managed-agents-2026-04-01`) | beta, todas as contas | agente versionado + sessão com container; tokens no preço normal + **US$ 0,08 por hora de sessão em execução**; sem desconto de Batch; **sem ZDR** (transcrições ficam até você apagar); criar agentes/sessões: **300/min por organização**; leitura: 1.200/min | só tarefas longas opcionais (fase 3) |
| ↳ Memory stores (beta `agent-memory-2026-07-22`) | beta | arquivos de até 100 KB montados na sessão; até 8 por sessão, anexados só na criação; versões imutáveis e "redact" | não para o cérebro principal |
| ↳ Dreams (beta `dreaming-2026-04-21`) | prévia de pesquisa, com pedido de acesso | reorganiza memória (duplicados, contradições, vencidos) a partir de 1 a 100 sessões | ideia aproveitada no nosso "sono da Mira" |
| ↳ Scheduled deployments | beta | cron por minuto; **máx. 1.000 por organização**; atraso proposital de até 9 min | não (precisamos de um agendamento por empresa) |
| ↳ Webhooks | beta | avisos mínimos, assinados; até 3 tentativas e depois o evento se perde; sem ordem garantida | só se usarmos Managed Agents |
| ↳ Outcomes | beta | rubrica + avaliador independente; padrão 3 iterações, máximo 20 | bom para entregáveis (ex.: relatório mensal) |
| ↳ Permission policies | beta | `always_allow` / `always_ask` / `auto` (o `auto` não é revisão humana) | — |

Duas consequências importantes do recurso "preserved thinking" (Opus 5.5, Sonnet 5.5, Haiku 5.5 e Fable 5.1): **editar turnos anteriores, o system ou a lista de ferramentas invalida o raciocínio e o cache** daquele ponto em diante. A disciplina é a mesma para custo e qualidade: system e ferramentas fixos durante a conversa e histórico só por acréscimo (*append-only*).

### 1.3 Produtos parecidos e o que aprender com eles

- **Shopify Sidekick** (blog de engenharia, 26/08/2025; Winter '26 Edition, 10/12/2025). Age dentro do admin da loja, tem o *Pulse* (sugestões proativas) e *Skills* reutilizáveis. Lições publicadas: de 0 a 20 ferramentas as fronteiras são claras, de 20 a 50 ficam confusas, acima de 50 o sistema fica difícil de entender; **instruções "na hora certa"** voltam junto com o resultado da ferramenta, em vez de lotar o system (preserva o cache); juízes LLM só valem calibrados com humanos (kappa de 0,02 para 0,61, contra 0,69 entre especialistas); simulador de lojista antes de ir para produção; cuidado com *reward hacking* (ex.: usar etiquetas de cliente no lugar do campo certo).
- **WhatsApp Business AI (Meta).** Anunciado em 23/04/2025: aprende com o catálogo e o conteúdo da empresa na Meta, responde, recomenda produtos e manda links. Chegou ao Brasil para PMEs em fevereiro de 2026 (Canaltech e Forbes Brasil; dia exato **a confirmar**). É concorrente direto no "responder clientes", mas não opera o resto do negócio (cobranças, notas, rotinas, métricas).
- **Política do WhatsApp para IA.** Desde 15/01/2026, os termos proíbem provedores de IA cuja função principal é a própria IA (assistentes genéricos); empresas que usam IA para atender os próprios clientes continuam permitidas (TechCrunch, 18/10/2025). No Brasil, o CADE suspendeu cautelarmente os novos termos em janeiro de 2026 (Teletime, 16/01/2026); a situação atual é **a confirmar**. A Mira deve se posicionar como **a assistente da própria empresa**, nunca como chatbot genérico.
- **Zapia** (assistente pessoal no WhatsApp com lembretes; o Brasil era 35–40% da base em 2025) foi afetada por essa política: mostra o risco de depender de um canal.
- **Memória como serviço.** Zep: Flex US$ 125/mês com 50 mil créditos (1 crédito = episódio de até 350 bytes), Flex Plus US$ 375/mês, HIPAA só no Enterprise (página oficial, 08/11/2026). Mem0: a página oficial mostra plano gratuito e "Custom"; sites de terceiros citam Starter US$ 19 e Pro US$ 249 — **as fontes divergem**. Graphiti é código aberto (Apache-2.0).
- **Comportamento do usuário brasileiro:** brasileiros enviam quatro vezes mais mensagens de voz no WhatsApp do que qualquer outro país (Mark Zuckerberg no Meta Conversations, São Paulo, 06/06/2024, via SBT News). Áudio precisa ser entrada de primeira classe, para o dono e para os clientes.

### 1.4 O que já existe no repositório (ponto de partida)

- **Cérebro atual:** tabela `brain_facts` (`app/models/business_brain.py`) com `workspace_id`, `layer` (5 camadas), `text` (até 500 caracteres), `source` e `created_at`; único por texto. Fatos vêm do site (`claude_agent.read_site`, com `web_fetch_20260209`, até 3 páginas de 20 mil tokens) e das conexões (`catalog.CONNECT_FACTS`). `GET /brain` devolve só textos; não há corrigir/apagar (proposta RC4 em `docs/MIRA_UI_REFERENCES.md`).
- **Chat do dono:** `claude_agent.claude_turn` com saída estruturada (`reply` + `proposal` dos tipos `automation`, `connect`, `brain`); nada executa sem aprovação (`agent_service.decide`). O system diz, com honestidade, que o que o dono conta no chat ainda não fica guardado.
- **Contexto:** `agent_service.build_context` coloca empresa, plano, conexões, rotinas e o cérebro inteiro num segundo bloco de system depois do bloco fixo com cache; o histórico usa as últimas 30 mensagens (janela que desliza).
- **Roteador de IA:** `ai_router.py` com níveis `fast`/`reply`/`deep`/`creative`, `effort` explícito, fallback de servidor e log de uso (`_log_call`), mas o uso não é gravado por empresa.
- **Avisos:** `watch.py` (regras + resumo pelo Haiku), rodando a cada 30 min no `scheduler_service.py`, junto do job de lembretes vencidos (60 s).
- **Motor antigo reaproveitável:** envio pela **WhatsApp Cloud API da Meta** (`whatsapp_service.py`, `graph.facebook.com`, modo mock por padrão e envio real só com `WHATSAPP_REAL_SEND_ENABLED`); webhook com idempotência; `Event`, `NotificationRecipient`, `ReminderRule`, `ReminderJob`; `ConsentLog`, `OptOutLog`, `MessageTemplate`, `ChannelPolicyRule` e os guardas (`ConsentGuard`, `OptOutGuard`, `TemplateGuard`, `ChannelPolicyGuard`, `DeliveryEligibilityService`, `DeliveryGuard`); claim/lease e preparação até a fila de saída (ainda sem despachante); `inbound_events`/`inbound_messages` com claim de processamento. O desenho em `docs/INBOUND_MESSAGING_AND_CONFIGURABLE_AI_FLOWS_DESIGN.md` (modos de autonomia 0–3, "a IA propõe, o motor determinístico executa") **bate com esta pesquisa**.
- **Banco:** SQLite por padrão no `docker-compose.yml` (volume `mira-data`); a suíte também roda em PostgreSQL 16.

---

## 2. Opções comparadas

### 2.1 Onde e como guardar o cérebro

| Opção | Qualidade para uma PME | Custo mensal por empresa | Complexidade | Isolamento e LGPD | Veredito |
|---|---|---|---|---|---|
| **A. Atual** (frases soltas em `brain_facts`) | baixa: sem chave, sem validade, sem correção | ~0 | já existe | bom (nosso banco) | evoluir |
| **B. Cérebro v2 no nosso banco**: fatos com chave/origem/validade + entidades e relações + episódios + resumos + playbooks; "foto" no prompt com cache | **alta** para o volume de uma PME (cabe no contexto) | centavos de token (cache) | média | **ótimo**: exportar e apagar já existem | **recomendado (fase 1)** |
| **C. B + busca híbrida** (pgvector + Voyage + busca de texto em português) | alta para muitos documentos e conversas | `voyage-4-lite` US$ 0,02/milhão de tokens, 200 milhões grátis por conta (Voyage, 08/11/2026) | média-alta | bom, com filtro por empresa em toda busca | **fase 3, se as medições pedirem** |
| **D. Grafo temporal dedicado** (Graphiti + Neo4j/FalkorDB) | alta para relações complexas | servidor de grafo + chamadas de extração | alta | dado no nosso servidor | só se B não bastar |
| **E. Memória terceirizada** (Mem0 / Zep na nuvem) | boa | Zep Flex US$ 125/mês (créditos) | baixa para começar | mais um operador nos EUA: contrato, transferência internacional, apagar em dois lugares | não recomendado |
| **F. Memory stores do Managed Agents** (+ Dreams) | boa para agentes longos | tokens + US$ 0,08/h de sessão | média | sem ZDR; dado na Anthropic até apagar; teto de stores por organização **a confirmar** | não para o cérebro principal |

### 2.2 Como rodar o agente

| Critério | **Messages API + nossas ferramentas** (tool runner) | **Managed Agents** |
|---|---|---|
| Latência | só a chamada ao modelo (+ ferramentas locais) | sessão com container e fila de eventos (tempo de criação **a confirmar**) |
| Custo | tokens; cache; Batch −50% nos jobs | tokens + US$ 0,08/hora de sessão em execução; **sem Batch** |
| Isolamento entre empresas | nosso código fixa a empresa em cada ferramenta; o modelo nunca escolhe a empresa | tudo no mesmo workspace da Anthropic; um memory store por empresa; ferramentas próprias voltam para nós por eventos |
| Controle | total: prompt, cache, modelo por tarefa, aprovação, recibos | harness da Anthropic, versões de agente, permission policies |
| LGPD e retenção | quase tudo elegível a ZDR; conteúdo não retido por padrão, exceto modelos "Covered" (Fable 5.1 etc., 30 dias) | **não ZDR**; transcrições persistem até apagar |
| Limites | rate limits por tier | 300 criações/min por organização; 1.000 agendamentos por organização |
| Maturidade | estável (o tool runner é beta no SDK) | beta |
| Melhor uso na Mira | chat do dono, Mira flutuante, respostas no WhatsApp, triagem, jobs | tarefas longas e raras: importar um catálogo grande do site, relatório mensal com rubrica (*outcomes*) |

**Conclusão:** Messages API para tudo que é tempo real e por empresa; Managed Agents opcional, atrás de chave de configuração, na fase 3.

### 2.3 Modelo certo para cada tarefa (proposta a validar com avaliação)

| Tarefa | Hoje no código | Proposta | Por quê | Custo por unidade (estimativa, §5.2) |
|---|---|---|---|---|
| Triagem e extração de mensagens | — | Haiku 5.5, `effort` low | alto volume, saída estruturada, "classificação, roteamento, extração" é o uso descrito pela Anthropic para o Haiku 5.5 | ~US$ 0,0002/mensagem |
| Resposta a clientes no WhatsApp | Sonnet 5.5 (`reply`) | **Haiku 5.5 primeiro**; Sonnet 5.5 só quando o Haiku marcar "difícil" ou "sem certeza" | ~17× mais barato por resposta | Haiku ~US$ 0,00024; Sonnet ~US$ 0,0042 |
| Chat do dono / Mira flutuante | Opus 5.5 medium | Sonnet 5.5 no dia a dia; **Opus 5.5 em "pensar a fundo"** (planejar, analisar, montar o cérebro); testar Haiku/Sonnet com conselheiro Opus | equilíbrio entre julgamento e custo | Sonnet ~US$ 0,016/turno; Opus ~US$ 0,031/turno |
| Ler o site | Opus 5.5 | manter (1×/mês) ou Sonnet se a avaliação empatar | qualidade de extração | até ~US$ 0,28/leitura (Opus) |
| Notas fiscais | — | XML: **sem IA** (leitura por código); foto/PDF: Sonnet 5.5 (Haiku se a avaliação passar) | números exigem precisão | ~US$ 0,014/nota (Sonnet) |
| "Sono da Mira" (noturno) | — | Sonnet 5.5 via Batch | −50% | ~US$ 0,02/noite |
| Revisão semanal | — | Opus 5.5 via Batch | julgamento | ~US$ 0,08/semana |
| Vigia (resumo dos avisos) | Haiku 5.5 | manter | — | — |
| Carrossel (Studio) | Fable 5.1 | manter (outro estudo) | — | — |

---

## 3. Recomendação para a Mira

| # | Recomendação | Por quê |
|---|---|---|
| R1 | **O cérebro é nosso.** Fica no nosso banco (cérebro v2), não na memória do modelo nem num serviço terceiro. | Controle de LGPD (exportar e apagar já existem), isolamento por empresa, o dono corrige na hora, custo baixo. A Anthropic recomenda pôr bases abaixo de 200 mil tokens inteiras no prompt com cache. |
| R2 | **Quatro memórias no mesmo banco + playbooks:** fatos, entidades e relações (grafo leve com validade), episódios (linha do tempo), resumos; e roteiros por segmento. | Cobre as cinco habilidades que o LongMemEval mede (inclusive "atualização" e "saber que não sabe") sem infraestrutura nova. |
| R3 | **"Foto do cérebro" estável + ferramentas finas.** Ferramentas e system fixos (cache compartilhado entre empresas), foto da empresa (cache por empresa), conversa por acréscimo. Detalhes por ferramenta, com instruções que voltam junto do resultado. | Cache é a maior alavanca de custo; editar o prefixo invalida cache e raciocínio (preserved thinking); método da Shopify. |
| R4 | **Motor: Messages API + tool runner + nossas ferramentas.** Managed Agents só para tarefas longas opcionais na fase 3. | Tabela 2.2: latência, custo, ZDR, limites por organização e controle. |
| R5 | **Autonomia em 4 níveis + "nunca"**, aprovação de um toque e recibo. As permissões que já existem na tela Conexões (Só ler, Sugerir, Agir com aprovação, Agir sozinha) viram regras do servidor, nunca do modelo. | OWASP LLM06:2025 (excesso de autonomia) pede o mínimo de funções e permissões, aprovação humana no que tem impacto e autorização no sistema, não no LLM. Feng, McDonald e Zhang (2025): autonomia é decisão de design separada da capacidade. |
| R6 | **Triagem de tudo que entra com um modelo "em quarentena"** (sem ferramentas, só JSON), validação por código e promoção de fatos pela autoridade da fonte. | Conteúdo de cliente, site e nota é dado não confiável (OWASP LLM01, injeção de prompt). O CaMeL (Google/ETH, 2025) mostra o valor de separar o fluxo de controle dos dados não confiáveis. |
| R7 | **Proatividade com o nosso agendador + Batch:** sono da Mira, revisão semanal, perguntas sem resposta, contas a receber e a pagar, lembretes. Tudo que envia mensagem passa pelos guardas do motor antigo. | Os guardas de consentimento, opt-out, template e política de canal já existem e testados. |
| R8 | **Medir:** "Nota do cérebro" por empresa + avaliação por segmento (20–50 tarefas tiradas de falhas reais) + juízes calibrados. | Anthropic, *Demystifying evals* (09/01/2026); Shopify. Sem medir, não dá para provar que "fica melhor com o tempo". |
| R9 | **Rede Mira:** aprender com números agregados e anônimos por segmento, sem nunca copiar fatos de uma empresa para outra; o resultado vira novas versões dos playbooks. | Mira é operadora dos dados dos clientes das empresas (LGPD); dado anonimizado deixa de ser pessoal (art. 12), desde que a anonimização não possa ser revertida. |
| R10 | **Custo sob controle desde o dia 1:** gravar o uso por empresa, teto por plano, Haiku primeiro onde a qualidade empatar, um *user profile* por empresa. | §5.2: sem isso, o plano Pro pode não se pagar no limite de 1.000 conversas. |

---

## 4. Como implementar na Mira

### 4.1 Visão geral

```
ENTRADAS                    TRIAGEM ("quarentena")                 CÉREBRO (nosso banco, por empresa)
WhatsApp (texto/áudio) ─┐   Haiku 5.5, JSON estrito, sem ferramentas  ┌─▶ fatos (chave, valor, origem, validade, status)
Chat e voz do dono  ────┤ ─▶ normalizar ─▶ extrair ─▶ validar ─▶ política ─┼─▶ entidades + relações
Site, cardápio      ────┤   (áudio → transcrição antes)                ├─▶ episódios (linha do tempo)
Notas (XML/PDF/foto) ───┤                                             ├─▶ lacunas ("o que falta saber")
Pagamentos (webhooks) ──┘                                             └─▶ resumos (sono da Mira, Batch)
                                                                            │  foto estável (hash/versão)
MIRA DO DONO: Messages API + tool runner ◀──────────────────────────────────┘
  ├─ ferramentas: N0 ler · N1 rascunhar · N2 com aprovação · N3 sozinha (se o dono ligar)
  ├─ ação pendente → cartão de aprovação → executor determinístico → recibo + Histórico
  └─ envio a clientes → guardas do motor antigo (consentimento, opt-out, template, janela 24 h) → WhatsApp
ATENDENTE DO CLIENTE (WhatsApp): agente separado, só ferramentas públicas (ler cérebro público, rascunho de pedido, passar para humano)
JOBS: vigia 30 min · triagem contínua · lembretes/cobranças (sem IA) · sono da Mira · revisão semanal · sentinelas
```

### 4.2 Modelo de dados do cérebro v2 (migração nova, ex.: `alembic/versions/0024_brain_v2.py`)

**`brain_facts` (evoluir a tabela atual, sem perder as linhas que existem):**

| Coluna | Para quê |
|---|---|
| `key` | slot canônico, ex.: `hours.sat`, `service.corte-masculino.price`, `policy.delivery_fee`, `brand.tone`, `brand.logo` |
| `value_json` | valor tipado, ex.: `{"amount_cents": 4500}` ou `{"open": "09:00", "close": "18:00"}` |
| `text` | frase em pt-BR mostrada ao dono e usada no prompt (até 500 caracteres; já existe) |
| `status` | `proposed`, `confirmed`, `rejected`, `superseded` |
| `confidence` | 0 a 1 |
| `source_type` + `source_ref` + `evidence` | `owner_chat`, `site`, `google_maps`, `connector`, `document`, `customer_message`, `mira_inference`, `system`; link ou id de origem; trecho curto que prova o fato |
| `visibility` | `public` (pode aparecer para clientes) ou `internal` — substitui a lista fixa `PUBLIC_LAYERS` |
| `sensitivity` | `normal`, `personal`, `sensitive` (dados de saúde, documentos etc., LGPD art. 11) |
| `observed_at`, `valid_from`, `valid_to`, `superseded_by_id` | validade no tempo: o fato antigo é encerrado, não apagado |
| `confirmed_at`, `confirmed_by` | `owner` ou `rule` |
| `last_used_at`, `use_count` | frescor e relevância |

Regra: no máximo um valor vigente por slot (`status = 'confirmed'` e `valid_to` nulo), com índice único parcial.

**Tabelas novas:**

| Tabela | Campos principais | Observação |
|---|---|---|
| `brain_entities` | `type` (`customer`, `product`, `service`, `supplier`, `employee`, `freelancer`, `location`, `competitor`), `name`, `aliases_json`, `attributes_json`, `contact_id` (liga a `contacts`, que já existe), `summary`, `first_seen_at`, `last_seen_at` | o "grafo leve" |
| `brain_relations` | `from_entity_id`, `to_entity_id`, `type` (`buys`, `supplies`, `works_for`, `prefers`, `owes`), `attributes_json`, `valid_from`, `valid_to`, `source_ref` | relações com validade (ideia do Graphiti) |
| `brain_episodes` | `occurred_at`, `kind` (`message_in`, `message_out`, `order`, `payment`, `invoice`, `owner_decision`, `routine_run`, `site_read`), `actor`, `entity_ids_json`, `summary`, `amount_cents`, `labels_json`, `source_ref` | só acréscimo; base das métricas |
| `brain_documents` (+ `brain_chunks` na fase 3) | `kind` (`site_page`, `menu`, `catalog`, `invoice_xml`, `invoice_pdf`, `invoice_photo`, `contract`), `uri` ou arquivo, `content_hash`, `status`; chunks com `text`, `context_header`, `tsv` (busca em português) e `embedding` | fase 3 só se necessário |
| `fiscal_documents` | tipo (NF-e, NFC-e, NFS-e, recibo), chave, emitente e destinatário, data, valor total, categoria sugerida, situação, origem (XML/PDF/foto), validações | detalhamento no estudo fiscal |
| `brain_gaps` | `key`, `question` (pt-BR), `importance`, `reason` (`asked_by_customer`, `playbook_required`, `conflict`, `stale`), `occurrences`, `status` | alimenta "o que falta" e avisos |
| `mira_actions` | `thread_id`, `tool_name`, `input_json`, `autonomy_level`, `status` (`pending`, `approved`, `executed`, `failed`, `dismissed`, `expired`), `idempotency_key` (único), `approved_at/by`, `executed_at`, `result_json`, `receipt_text` | substitui e generaliza o campo `proposal` de `agent_messages` |
| `owner_reminders` (ou reaproveitar `Event` + `ReminderRule`) | `text`, `due_at`, `rrule`, `channel` (`in_app`, `whatsapp_owner`), `status` | "me lembre de pagar o freelancer" |
| `ai_usage` | `workspace_id`, `task`, `model`, tokens por tipo (entrada, leitura e escrita de cache, saída), `cost_usd_micros`, `request_id` | custo por empresa e teto por plano |
| `brain_scores` | semana, cobertura, frescor, precisão, acerto em sentinelas, taxa de "não sei", nota | histórico da "Nota do cérebro" |
| `mira_feedback` | `segment`, `kind` (`gap`, `integration_request`, `capability_gap`, `correction`, `declined_proposal`), `code` normalizado, contagem | Rede Mira, sem texto livre |

**Playbooks (procedural):** arquivos versionados em `app/services/business/playbooks/<segmento>.yaml`, cada um com: slots obrigatórios (chave, camada, pergunta em pt-BR, importância), intenções típicas dos clientes, rotinas sugeridas, indicadores (KPIs), alertas e instruções curtas que a ferramenta devolve na hora certa. Começar por 3 segmentos (proposta): **restaurante/delivery**, **beleza (salão e barbearia)** e **prestador de serviços**. Clínicas ficam para depois (dados de saúde são sensíveis, LGPD art. 11).

### 4.3 Montagem do contexto, cache e regras de "só acrescentar"

Ordem do pedido (o cache é um prefixo: qualquer byte diferente invalida tudo depois dele):

1. **Ferramentas:** lista fixa, ordenada por nome, **igual para todas as empresas e planos** (o plano é conferido dentro da ferramenta, que responde "seu plano não inclui isso").
2. **System fixo** (persona, regras, autonomia) → marcador de cache 1, compartilhado por todas as empresas no mesmo workspace da Anthropic.
3. **Foto do cérebro** (renderização determinística: camadas e chaves em ordem, JSON com chaves ordenadas, sem data e hora do pedido; inclui plano, conexões, rotinas, 3 lacunas principais e a versão/hash) → marcador 2, por empresa. TTL de 1 h no chat do dono se as voltas dele ficarem entre 5 e 60 min (medir) e 5 min no WhatsApp.
4. **Mensagens** (histórico + nova) → cache automático no fim (`cache_control` no topo do pedido, como `ai_router` já faz para `owner_chat`).

Regras:

- **A foto fica congelada por conversa** (guardar `snapshot_hash` no `agent_threads`). Mudanças durante a conversa entram como mensagem: `role: "system"` no Opus 5.5 e no Sonnet 5.5; texto no turno do usuário no Haiku 5.5. Nunca reescrever o system no meio.
- **Contexto da tela** ("o dono está em Conexões › WhatsApp, desconectado") entra como mensagem, não no system. É assim que a Mira flutuante "sabe onde o dono está".
- **Histórico por páginas, não janela deslizante.** Hoje `_history` corta nas últimas 30 mensagens: depois da 30ª, cada turno muda o começo da conversa e perde o cache. Proposta: deixar crescer até ~40; ao passar, resumir numa mensagem + últimas 10 e seguir por acréscimo (uma perda de cache por página, não por turno).
- **Um modelo por conversa** (cache é por modelo). Tarefas baratas no meio viram chamadas separadas (subagente), não troca de modelo.
- Sem `tool_choice` forçado no Opus/Sonnet 5.5: usar `strict: true` + instrução clara de quando chamar cada ferramenta.
- Enviar `user_profile_id` (perfil da empresa) em toda chamada.
- **Teste automático de cache:** a segunda chamada idêntica precisa ler do cache (`cache_read_input_tokens > 0`).
- **Tamanho:** foto pública (atendimento) até ~4–6 mil tokens; foto completa (dono) até ~10–15 mil. Acima disso, o detalhe (cardápio inteiro, lista de clientes) sai da foto e vai para ferramentas (`brain_search`, `customer_lookup`).

### 4.4 Catálogo de ferramentas da Mira ("Mira tools")

**Níveis de autonomia** (os rótulos já existem em `catalog.PERMISSION_LABELS`):

| Nível | Na tela | O que a Mira pode | Exemplo |
|---|---|---|---|
| **N0** | Só ler | consultar, explicar, abrir telas | "Quanto vendi esta semana?" |
| **N1** | Sugerir | preparar rascunho sem efeito | rascunho de mensagem ou de rotina |
| **N2** | Agir com aprovação | cria uma ação pendente; o dono aprova com um toque; um executor por código faz e devolve o recibo | cobrança recorrente, enviar notas ao contador |
| **N3** | Agir sozinha | só quando o dono liga aquele tipo de ação, com limites (valor, horário, só clientes que pediram); recibo e "desfazer" quando possível | lembrete do próprio dono, registrar pedido completo |
| — | Nunca | mover dinheiro, apagar a conta, trocar plano ou senha, marketing sem opt-in, prometer o que não está no cérebro, pedir senha ou token no chat | — |

Padrão: **tudo que sai da empresa ou mexe com dinheiro começa em N2**. Em termos aproximados do framework de Feng et al. (2025), que descreve a autonomia pelo papel do usuário (operador, colaborador, consultor, aprovador, observador), N0/N1 deixam o dono no comando, N2 o coloca como quem aprova e N3 como quem observa dentro de limites.

**Ferramentas do dono** (agrupadas por prefixo, como recomenda a Anthropic em *Writing tools for agents*, 11/09/2025; ~20 no total, no limite "claro" da Shopify):

| Ferramenta | O que faz | Nível padrão | Precisa de | Observação |
|---|---|---|---|---|
| `brain_search(query, layer?, limit=8)` | busca fatos, entidades e documentos | N0 | — | resposta curta por padrão |
| `brain_get(key \| entity_id)` | detalhe com origem e data | N0 | — | — |
| `brain_learn(key, value, text, evidence)` | grava o que **o dono** contou | N3 (fonte é o dono) | — | conflito com fato confirmado → pergunta antes; recibo "Anotei no Cérebro: …" |
| `brain_correct(fact_id, value)` / `brain_forget(fact_id)` | corrige ou apaga a pedido do dono | N3 | — | registra no Histórico; validade encerrada, não apagada |
| `site_read(url)` | lê site, cardápio ou catálogo | N3 se o dono mandou o link; N2 se a ideia foi da Mira | — | já existe como proposta `brain` |
| `reminder_create(text, due_at \| rrule, channel)` | lembrete do dono ("pagar o freelancer dia 15") | N3 | — | pergunta o que faltar (dia, valor); também propõe a entidade "freelancer" |
| `billing_plan_create(customer_id, amount, due_day, method, start, channel)` | cobrança recorrente por cliente (dia 5 para um, 10 ou 30 para outros) | **N2 sempre** | Pro + Pagamentos + WhatsApp + consentimento | cria regra no motor de lembretes; Pix/boleto no estudo de pagamentos |
| `charge_create(customer_id, amount, due_date, method)` | cobrança avulsa | N2 | idem | — |
| `order_register(customer_ref, items[], notes, source_message_id)` | registra pedido feito no WhatsApp (na Mira; depois no sistema do dono por conector) | N2; N3 se o dono ligar e todos os itens baterem com o catálogo e os preços do cérebro | catálogo no cérebro | idempotente por mensagem de origem |
| `customer_upsert(phone, name, tags, prefs)` | ficha do cliente | N3 (dado interno, mínimo necessário) | — | sem dados sensíveis |
| `message_draft(customer_id, purpose)` / `message_send(customer_id, text \| template)` | rascunho e envio de mensagem a um cliente | rascunho N1; envio N2 (N3 só na janela de 24 h, com a conexão em "Agir sozinha" e conteúdo apoiado no cérebro) | WhatsApp | envio sempre pelos guardas do motor antigo |
| `document_ingest(file_id)` | lê nota, comprovante ou cardápio | N3 (registro interno) | — | se a validação falhar → pendente para o dono |
| `accountant_send(period, format)` | manda as notas do período ao contador | N2 | contato do contador | — |
| `connection_start(connector_id)` | devolve o link direto (tela Conexões ou autorização do provedor) | N1 | — | o dono conclui; a Mira nunca vê senha ou token |
| `requirements_check(goal)` | diz "o que falta para X": conexões, plano, fatos, consentimentos | N0 | — | **por código**, a partir do playbook: a Mira explica o que falta sem inventar |
| `metrics_query(metric, period, group_by?)` | faturamento, pedidos, ticket médio, tempo de resposta, inadimplência | N0 | dados | consultas estreitas, nunca "traga tudo" |
| `routine_create` / `routine_pause` / `routine_resume` | rotinas | criar N2; pausar N3; retomar N2 | Pro | — |
| `carousel_create(topic, goal, slides, style)` | carrossel com logo, cores e serviços da empresa | N2 (custo) | Studio + marca no cérebro (`brand.*`) | carrossel único por empresa |
| `ui_show(route, focus?)` | abre ou destaca uma tela do app | N0 | — | executada pelo front |
| `handoff_to_human(conversation_id, reason)` | passa a conversa para a equipe | N3 | — | — |

**Atendente do cliente (WhatsApp):** agente separado, com o mínimo de poder: `brain_search_public`, `catalog_lookup`, `order_draft`, `booking_draft` (depois) e `handoff_to_human`. Nenhuma ferramenta do dono; nunca consulta outro cliente.

**Como cada ferramenta se protege** (exemplo de forma, não de código final):

```python
def make_owner_tools(db, account, thread):
    # A empresa vem da sessão do servidor, nunca de um argumento que o modelo preencha.
    @beta_tool
    def reminder_create(text: str, due_at: str, channel: str = "in_app") -> str:
        """Cria um lembrete para o próprio dono. Use quando o dono pedir para ser
        lembrado de algo (ex.: pagar alguém, renovar algo). Não use para clientes.
        due_at: data e hora em America/Sao_Paulo, formato ISO."""
        return actions.run(db, account, thread, tool="reminder_create", level="N3",
                           payload={"text": text, "due_at": due_at, "channel": channel})
        # actions.run: valida a entrada, confere plano e permissão, grava mira_actions com
        # chave de idempotência, executa (N3) ou deixa pendente (N2) e devolve o recibo,
        # com a instrução curta da vez ("diga a data por extenso").
    ...
```

- **Ações N2** devolvem ao modelo "pendente de aprovação: cartão #123 na tela"; o front mostra o cartão (reaproveitando o cartão de proposta do `Chat.tsx`). Ao aprovar, o **executor por código** faz a ação, grava o recibo e acrescenta uma mensagem na conversa (sem editar o que já existe).
- **Idempotência:** chave por (conversa, turno, ferramenta, entrada normalizada); a segunda tentativa devolve o mesmo resultado.
- **Mira flutuante:** um componente `MiraDock` em `AppLayout.tsx` (abre de qualquer tela, inclusive Conexões), com texto e botão de áudio. A resposta traz `text` + `ui_actions` (ex.: `{"type": "navigate", "to": "/conexoes", "focus": "whatsapp"}`) + cartões pendentes. Identidade visual e animação ficam no estudo de interface.

### 4.5 Triagem automática: rotular e extrair tudo que entra

**Fluxo:** entrada → `inbound_events`/`inbound_messages` (já existem, com claim) → normalizar (áudio vira texto por um serviço de transcrição; a referência da API Claude consultada não lista entrada de áudio — **a confirmar** no estudo de voz) → **extrator em quarentena** (Haiku 5.5, sem ferramentas, saída em JSON estrito) → **validação por código** → **resolução de entidades** (cliente pelo telefone; produto pelo nome e apelidos; fornecedor pelo CNPJ) → **política de promoção** → gravação + Histórico → gatilhos (avisos, rotinas, lacunas).

**Esquema de saída** (resumido; objetos com `additionalProperties: false`; atributos livres vão como texto JSON para respeitar as regras das saídas estruturadas):

```json
{
  "type": "object", "additionalProperties": false,
  "required": ["intent", "labels", "entities", "fact_candidates", "episode", "needs_human", "sensitive"],
  "properties": {
    "intent": {"type": "string", "enum": ["pedido", "orcamento", "preco", "horario", "agendamento",
      "remarcacao", "pagamento", "segunda_via", "reclamacao", "elogio", "duvida_produto",
      "entrega", "troca_devolucao", "outro"]},
    "labels": {"type": "array", "items": {"type": "string", "enum": ["urgente", "irritado",
      "primeiro_contato", "cliente_recorrente", "menciona_valor", "pede_humano"]}},
    "entities": {"type": "array", "items": {"type": "object", "additionalProperties": false,
      "required": ["type", "name", "attributes_json"],
      "properties": {"type": {"type": "string", "enum": ["customer", "product", "service", "supplier", "person", "place"]},
                     "name": {"type": "string"}, "attributes_json": {"type": "string"}}}},
    "fact_candidates": {"type": "array", "items": {"type": "object", "additionalProperties": false,
      "required": ["key", "text", "evidence", "confidence"],
      "properties": {"key": {"type": "string"}, "text": {"type": "string"},
                     "evidence": {"type": "string"}, "confidence": {"type": "number"}}}},
    "episode": {"type": "object", "additionalProperties": false, "required": ["kind", "summary", "amount_cents"],
      "properties": {"kind": {"type": "string"}, "summary": {"type": "string"},
                     "amount_cents": {"anyOf": [{"type": "integer"}, {"type": "null"}]}}},
    "needs_human": {"type": "boolean"},
    "sensitive": {"type": "array", "items": {"type": "string", "enum": ["saude", "documento_pessoal", "dado_bancario", "menor_de_idade"]}}
  }
}
```

No WhatsApp, **a mesma chamada que escreve a resposta devolve os rótulos** (metade das chamadas). Para documentos, site e chat do dono, a extração é uma chamada própria.

**Validações por código:** telefone no formato brasileiro (E.164); dígitos verificadores de CPF e CNPJ; chave de acesso da NF-e com 44 dígitos e dígito verificador por módulo 11 sobre os 43 primeiros (fontes secundárias concordam; conferir no Manual de Orientação do Contribuinte — **a confirmar**); datas em America/Sao_Paulo; valores em centavos; itens contra o catálogo; soma dos itens igual ao total.

**Notas fiscais:** com o XML (NF-e, ou NFS-e do padrão nacional — a LC 214/2025 marcou 1º/01/2026 para os municípios aderirem, e o uso do emissor nacional por ME/EPP do Simples foi adiado para novembro de 2026 pela Resolução CGSN 191/2026, segundo fontes secundárias, **a confirmar**), a leitura é **por código, sem IA**. Com foto ou PDF, visão do Sonnet 5.5 + validações; se algo não bater, fica pendente para o dono.

**Política de promoção (autoridade da fonte):**

| Fonte | O que vira | Regra |
|---|---|---|
| Dono, explicitamente no chat | fato confirmado | grava na hora (N3) e mostra o recibo com "Corrigir" |
| Conexão oficial (pagamentos, ERP, WhatsApp) | fato confirmado | dado de sistema |
| Documento fiscal validado | registro fiscal confirmado; fatos derivados (ex.: fornecedor) como propostos | — |
| Site ou Google Maps oficial | confirmado se confiança ≥ 0,8 e sem conflito; senão proposto | — |
| Inferência da Mira | proposto | o dono confirma |
| Mensagem de cliente | **nunca vira fato da empresa**; só episódio e preferência do cliente | pergunta de cliente sem resposta → lacuna para o dono |

Conflito com fato confirmado de fonte menos forte → pergunta ao dono; de fonte igual ou mais forte → encerra a validade do antigo e grava o novo (histórico preservado). Dados sensíveis (saúde, documento completo, dados bancários) não entram no cérebro; ficam só o necessário, mascarado, em tabelas de domínio com acesso restrito.

### 4.6 Jobs proativos

| Job | Quando | Como | Modelo | O que gera |
|---|---|---|---|---|
| Vigia (já existe) | a cada 30 min | regras + resumo | Haiku 5.5 | avisos |
| Triagem contínua | a cada entrada | fila com claim (padrão que o repo já tem) | Haiku 5.5 | fatos propostos, episódios, lacunas |
| Lembretes e cobranças | a cada minuto (já existe o job de vencidos) | **sem IA**, por código | — | aviso no app; WhatsApp pelos guardas |
| **Sono da Mira** | 1×/noite (ex.: 3h) | Batch API | Sonnet 5.5 | junta duplicados, aponta contradições, encerra fatos vencidos, resume por camada e por cliente, novas lacunas, Nota do cérebro |
| Revisão semanal | segunda, 7h | Batch API | Opus 5.5 | 3 sugestões com ação, a partir do playbook e das métricas |
| Perguntas sem resposta | diária | agrupa os "não sei" | Haiku 5.5 | "Seus clientes perguntaram 5 vezes se tem estacionamento. Me conta?" |
| Contas a receber e a pagar | diária | por código + resumo | Haiku 5.5 | avisos D-3, D0, D+1 |
| Sentinelas do cérebro | semanal | perguntas geradas dos fatos confirmados | Haiku 5.5 (responde e confere) | acerto; aviso se cair |
| Rede Mira | mensal | agregação anônima | Sonnet 5.5 (Batch) | relatório interno |

Com muitas empresas, o agendador dentro do processo (APScheduler) deve virar workers com claim no banco (o padrão de claim/lease já está no repo); detalhe no estudo de infraestrutura. Resultados do Batch são aplicados numa transação com `lock_account` (como hoje), e os avisos aparecem de manhã.

### 4.7 Como o cérebro fica mensuravelmente melhor

| Métrica | Definição | Tendência desejada | Mostrar ao dono? |
|---|---|---|---|
| Cobertura | slots essenciais do playbook confirmados ÷ total | ↑ | sim ("Falta: horário de domingo") |
| Frescor | % de fatos confirmados vistos ou verificados nos últimos 90 dias | ↑ | não |
| Precisão | 1 − (corrigidos + apagados pelo dono ÷ fatos usados no período) | ↑ | não |
| Contradições abertas | fatos em conflito sem decisão | ↓ | sim, como pergunta |
| Taxa de "não sei" | conversas em que faltou informação ÷ conversas | ↓ | sim ("respondi sozinha 92% das dúvidas") |
| Fidelidade | % de respostas cujas afirmações estão no cérebro (juiz em amostra de 5%, calibrado com rótulos humanos) | ↑ | não |
| Acerto nas sentinelas | pass^k nos fatos críticos (preço, horário): todas as k tentativas certas | ↑ | não |
| Aceite de propostas | propostas aceitas ÷ feitas | ↑ | não |
| Rotinas sem erro | execuções ok ÷ total | ↑ | sim |

**Nota do cérebro** (proposta para calibrar): 40% cobertura + 20% frescor + 20% precisão + 20% sentinelas. Para o dono aparece só a nota e a próxima peça que falta, com um botão (padrão de `docs/MIRA_UI_REFERENCES.md`).

**Avaliação por segmento:** 20–50 tarefas tiradas de falhas reais (Anthropic, 09/01/2026), com casos em que a ferramenta deve e não deve ser chamada; três tipos de avaliador (código para JSON e ações; modelo para tom e fidelidade; humano para calibrar); medir **custo por tarefa concluída**; rodar a cada troca de prompt, ferramenta ou modelo. Chamadas pagas só com orçamento aprovado (§6).

### 4.8 Rede Mira: aprender com todos sem misturar empresas

- **O que sobe:** só contagens por segmento de lacunas (chave normalizada), intenções sem resposta, integrações pedidas ("conectar o iFood"), falhas de ferramenta e motivos de recusa. Nada de texto livre por padrão.
- **Anonimato:** só mostrar padrões vistos em pelo menos N empresas (proposta: N = 20).
- **O que volta:** novas versões dos playbooks (slots, perguntas, rotinas padrão), referências por segmento ("restaurantes parecidos respondem em X min"), prioridades do produto. Mudança de playbook passa por revisão humana e pela avaliação do segmento.
- **Legal:** a Mira é operadora dos dados dos clientes das empresas; usar esses dados para melhorar o serviço para todos exige autorização no contrato e anonimização real (LGPD art. 12) — **validar com advogado**. O guia de anonimização da ANPD esteve em consulta pública em jan–fev/2024; versão final **a confirmar**. A Anthropic não usa dados retidos para treinar modelos sem permissão expressa (página oficial de retenção).

### 4.9 Endpoints e arquivos afetados

**Endpoints (prefixo `/api`; entram no contrato do `docs/MIRA_PRODUCT.md` §9 quando implementados):**

| Método e rota | O que faz |
|---|---|
| `GET /brain` (estender) | camadas + `items` com `id`, `key`, `text`, `source`, `observedAt`, `status`; mantém `facts` (textos) por compatibilidade |
| `PATCH /brain/facts/{id}` · `DELETE /brain/facts/{id}` | corrigir e apagar (RC4), com Histórico |
| `GET /brain/gaps` · `GET /brain/score` | o que falta; Nota do cérebro |
| `POST /mira/turns` (streaming) | turno da Mira flutuante e do chat: `{threadId?, text, context: {route, entityType?, entityId?}}` → texto + `uiActions` + ações pendentes |
| `POST /mira/voice` | áudio → transcrição → mesmo fluxo (fase 2) |
| `GET /mira/actions?status=pending` · `POST /mira/actions/{id}/decision` | cartões de aprovação (generaliza `/threads/{id}/messages/{mid}/decision`) |
| `POST /brain/documents` · `GET /brain/documents` | enviar nota, comprovante, cardápio |
| `GET /reminders` · `PATCH /reminders/{id}` | lembretes do dono |

**Arquivos:**

- Backend novo: `app/services/business/brain/` (`facts.py`, `entities.py`, `episodes.py`, `snapshot.py`, `triage.py`, `policy.py`, `consolidation.py`, `metrics.py`), `app/services/business/mira_tools/` (`registry.py` + um módulo por grupo), `app/services/business/orchestrator.py` (tool runner), `app/services/business/actions.py` (executor + idempotência), `app/services/business/playbooks/*.yaml`, `app/api/mira.py`, `app/models/brain_v2.py`, `alembic/versions/0024_brain_v2.py`, `app/tests/evals/` (sem chamadas pagas no CI por padrão).
- Backend alterado: `ai_router.py` (tarefas novas `triage`, `consolidate`, `weekly_review`; `user_profile_id`; marcadores de cache; gravar `ai_usage`), `agent_service.py` (histórico por páginas, foto congelada, ações), `claude_agent.py` (novo system, sem a frase "não consigo guardar o que você conta"), `workspace_state.py` (`brain_layers` com itens), `watch.py` (regras a partir de lacunas e contas), `scheduler_service.py` (jobs novos), `assist.py` (Haiku primeiro), `app/api/business.py`, `app/schemas/business.py`, `app/models/account.py` (`anthropic_profile_id`).
- Front: `web/src/components/MiraDock.tsx` (novo), `AppLayout.tsx`, `PromptBox.tsx` (áudio), `pages/Brain.tsx` (folha do fato com Corrigir/Apagar), `pages/Chat.tsx` (cartões de ação), `lib/api.ts`, `lib/types.ts`, `lib/store.tsx`.

### 4.10 Fases (durações são estimativas)

| Fase | Duração | Entregas |
|---|---|---|
| **0 — higiene** | 1–2 semanas | `ai_usage` + custo por empresa; *user profile* por empresa; histórico por páginas; foto congelada; teste de cache; `GET /brain` com itens + corrigir/apagar |
| **1 — cérebro v2 + agente** | 4–6 semanas | migração 0024; 3 playbooks; orquestrador com ~10 ferramentas iniciais (`brain_*`, `reminder_create`, `requirements_check`, `connection_start`, `ui_show`, `routine_create`); `mira_actions` + cartões; MiraDock; avaliação v0 |
| **2 — triagem e proatividade** | 4–6 semanas | triagem de mensagens e documentos; notas por XML e foto; sono da Mira, revisão semanal, "não sei", contas; Nota do cérebro; áudio; avaliação v1 |
| **3 — escala** | depois | Postgres + pgvector + Voyage (busca híbrida) se o conteúdo passar de ~100 mil tokens por empresa ou a avaliação mostrar falhas de busca; Rede Mira; teste do advisor; Managed Agents para tarefas longas (com *outcomes* e limite de gasto) se fizer sentido |

Na fase 3: pgvector 0.8.7 (HNSW; buscas filtradas com *iterative index scans* desde a 0.8.0; combinar com a busca de texto do Postgres via Reciprocal Rank Fusion), `to_tsvector('portuguese', …)` para a parte de palavras, `voyage-4-lite` com 512 dimensões (os modelos Voyage 4 aceitam 256/512/1024/2048) e *Contextual Retrieval* para documentos longos. Em produção multiempresa, Row Level Security do Postgres como segunda trava (com RLS ligado e sem política, nada é visível; o dono da tabela ignora o RLS a menos que se use `FORCE ROW LEVEL SECURITY`).

---

## 5. Custos e riscos

### 5.1 Preços usados (página oficial de preços da Anthropic, acessada em 08/11/2026; US$ por milhão de tokens)

| Modelo | Entrada | Escrita de cache 5 min / 1 h | Leitura de cache | Saída | Batch (entrada/saída) |
|---|---|---|---|---|---|
| Opus 5.5 | 4 | 5 / 8 | 0,20 | 20 | 2 / 10 |
| Sonnet 5.5 | 2 | 2,50 / 4 | 0,10 | 10 | 1 / 5 |
| Haiku 5.5 (prompt até 100 mil tokens) | 0,10 | 0,125 / 0,20 | 0,01 | 0,50 | 0,05 / 0,25 |
| Fable 5.1 | 10 | 12,50 / 20 | 0,25 | 50 | 5 / 25 |

- A referência local `shared/models.md` diz US$ 0,20 de leitura de cache para o Sonnet 5.5; a página oficial diz **US$ 0,10** (0,05× da entrada). Vale a página.
- Outros: web search US$ 10/1.000; web fetch sem custo extra; Managed Agents US$ 0,08 por hora de sessão; `inference_geo: "us"` multiplica por 1,1; *code execution* grátis com web search/fetch, senão 1.550 h grátis/mês e US$ 0,05/h; ferramentas acrescentam ~286 tokens de system nos modelos 5.5; Voyage `voyage-4-lite` US$ 0,02 e `voyage-4` US$ 0,06 por milhão (200 milhões grátis).
- **Câmbio:** R$ 5,50/US$ por prudência (PTAX de venda de 28/09/2026 em torno de R$ 5,21 segundo Renova Invest; mediana do Focus para o fim de 2026 em R$ 5,20 segundo Canal Rural — conferir a PTAX do dia).

### 5.2 Estimativa por empresa (premissas explícitas)

**Por unidade** (estimativa):

| Item | Premissas | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
|---|---|---|---|---|
| Resposta a cliente | 6.000 tokens em cache (ferramentas + system + foto pública), 800 novos, 200 de saída | US$ 0,00024 | US$ 0,0042 | US$ 0,0084 |
| Escrita do cache frio (prefixo de 6.000 tokens, 5 min) | quando ninguém falou nos últimos 5 min | US$ 0,00075 | US$ 0,015 | US$ 0,030 |
| Turno do dono | 17.500 em cache, 300 novos, 600 escritos, 1.000 de saída; 30% dos turnos com mais uma volta de ferramenta | US$ 0,0009 | US$ 0,0156 | US$ 0,0312 |
| Volta fria do dono (14.500 tokens escritos) | dono volta depois de 5 min | US$ 0,0018 | US$ 0,036 | US$ 0,073 |
| Nota fiscal em foto | ~3.900 tokens de imagem + 600 de saída | US$ 0,0007 | US$ 0,014 | — |
| Ler o site (configuração atual: até 3 páginas × 20 mil) | até 60 mil de entrada, 2 mil de saída | ~US$ 0,007 | ~US$ 0,14 | ~US$ 0,28 |
| Sono da Mira (Batch) | 12 mil de entrada, 1.500 de saída | — | US$ 0,02/noite | US$ 0,04/noite |
| Revisão semanal (Batch) | 25 mil de entrada, 3 mil de saída | — | — | US$ 0,08/semana |

O raciocínio (*thinking*) conta como saída e não dá para prever bem: medir com `usage` (o roteador já registra) antes de fixar limites.

**Por mês** (estimativa):

| Cenário | Premissas | Custo de IA/mês |
|---|---|---|
| **Moderado** | 300 conversas × 6 respostas (Haiku, 15% sobem para Sonnet); 90 turnos do dono (Sonnet) com 30 voltas frias; 10 notas; 1 leitura de site; jobs | **~US$ 7** (~R$ 38); com Opus no chat do dono, ~US$ 9,5 (~R$ 52) |
| **Limite do Pro** | 1.000 conversas × 6 respostas (Haiku, 15% Sonnet); 300 turnos do dono (Sonnet) com 60 voltas frias; 30 notas; jobs | **~US$ 19** (~R$ 103); com 5% de subida para Sonnet, ~US$ 13 (~R$ 74); só Haiku nas respostas, ~US$ 11 (~R$ 59); Opus no chat do dono soma ~US$ 7 |
| **Limite do Pro, tudo em Sonnet** | 6.000 respostas em Sonnet + cache frio por conversa | **~US$ 40 só nas respostas** (~R$ 220) — acima do preço do plano |

Leitura: o cérebro em cache e o Haiku primeiro tornam o Pro viável; no limite do plano, a margem depende da proporção que sobe para Sonnet e do uso do chat do dono. Fora daqui (taxas da Meta por template, infraestrutura, impostos, meios de pagamento) fica para o estudo de preços.

### 5.3 Riscos

| Risco | Impacto | Mitigação |
|---|---|---|
| Custo no limite do plano | prejuízo por cliente pesado | Haiku primeiro; cache; teto de gasto por plano com degradação suave; medir por empresa (`ai_usage`) |
| Fato errado no cérebro (erro que persiste) | Mira promete o que não é | origem e evidência; status "proposto"; autoridade da fonte; sentinelas; Corrigir/Apagar |
| Injeção de prompt por cliente, site ou nota (OWASP LLM01) | ação indevida | extrator sem ferramentas; permissão no servidor; N2 no que tem impacto; guardas de envio |
| Vazamento entre empresas (OWASP LLM08) | grave (LGPD) | empresa só da sessão; filtro em toda consulta; testes de isolamento; RLS no Postgres; perfil por empresa |
| Excesso de autonomia (OWASP LLM06) | cobrança ou mensagem errada | N2 como padrão; limites; desfazer; registro; limite de ações por hora |
| Cache quebrando sem ninguém ver | conta sobe | foto congelada; histórico por páginas; teste automático de cache |
| Política do WhatsApp/Meta e decisão do CADE | canal afetado | posicionar como assistente da empresa; acompanhar; outros canais no roadmap |
| LGPD: transferência internacional (EUA), dados sensíveis, retenção, incidentes | multa e confiança | contrato com a Anthropic e cláusulas-padrão (Res. CD/ANPD 19/2024, prazo encerrado em 23/08/2025); minimização; prazos de retenção; plano de incidente em 3 dias úteis (Res. CD/ANPD 15/2024) |
| Recursos beta mudarem (Managed Agents, betas de contexto) | retrabalho | caminho crítico só com recursos estáveis; betas atrás de chave |
| Modelo novo mudar comportamento | regressão | avaliação por segmento antes de trocar |
| Regulação de IA (PL 2338/2023) | novas obrigações | aprovado no Senado em 10/12/2024; na Câmara, a expectativa em 28/05/2026 era votar ainda em 2026 (Teletime) — **situação atual a confirmar**; o Histórico e as explicações já ajudam (LGPD art. 20) |
| Depender de um único provedor | indisponibilidade | modo demonstração (já existe); fallback do servidor (já usado); filas com nova tentativa |

---

## 6. O que o Luiz precisa providenciar

1. **Conta de organização na Anthropic** para produção, **separada do uso interno** (os *user profiles* exigem: perfis são da organização, não do workspace), com chave de produção guardada em cofre, limite de gasto no workspace e uma **Admin API key** para relatórios de custo (não existe para conta individual).
2. **Decidir se pede ZDR à Anthropic** (via vendas). Atenção: o Fable 5.1 (usado no Studio) exige 30 dias de retenção e não roda em ZDR sem autorização expressa; Managed Agents não é ZDR.
3. **Contratos e LGPD (com advogado):** Termos Comerciais e DPA da Anthropic; mecanismo de transferência internacional (cláusulas-padrão da Res. CD/ANPD 19/2024); para os clientes da Mira, Termos de Uso + contrato de tratamento de dados (Mira como operadora, lista de suboperadores: Anthropic, banco de dados, transcrição de áudio, Voyage), cláusula de melhoria do serviço com dados anonimizados (Rede Mira), Política de Privacidade atualizada, canal do encarregado e plano de incidentes. Como agente de pequeno porte, a Mira pode ter regras simplificadas (Res. CD/ANPD 2/2022), desde que o tratamento não seja considerado de alto risco (**a confirmar** com o advogado, por envolver IA em escala), e continua sujeita ao resto da LGPD.
4. **Banco PostgreSQL gerenciado** em produção (com pgvector disponível para a fase 3) — escolha no estudo de infraestrutura.
5. **Fase 2:** conta num provedor de transcrição de áudio em pt-BR (preços de terceiros em jul/2026 entre ~US$ 0,003 e ~US$ 0,009 por minuto, **a confirmar** nas páginas oficiais; escolha no estudo de voz).
6. **Fase 3:** conta Voyage AI (MongoDB Atlas, "AI Model APIs") e chave.
7. **Orçamento de avaliação:** ~US$ 50 por rodada completa (estimativa: 50 tarefas × 5 configurações × 5 repetições × ~US$ 0,04).
8. **3 a 5 empresas piloto por segmento**, com autorização por escrito, para montar playbooks e casos de teste reais.
9. As decisões da seção 7.

---

## 7. Perguntas em aberto

| # | Pergunta | Quem decide |
|---|---|---|
| 1 | O Pro mantém 1.000 conversas a R$ 97 com "Haiku primeiro", ou muda o limite, o preço ou cobra o excedente? | Luiz (com o estudo de preços) |
| 2 | "Opus 5.5 em tudo do dono" ou "Opus onde faz diferença, Sonnet no dia a dia"? (diferença de ~US$ 7/mês no limite do Pro) | Luiz, depois da avaliação |
| 3 | Quais ações o dono poderá ligar em "Agir sozinha" no lançamento? (proposta: lembretes, registrar pedido completo, ficha de cliente, pausar rotina) | Luiz |
| 4 | Onde ficam os pedidos: só na Mira no começo, ou já integrar com algum sistema (qual primeiro)? | Luiz (com o estudo de integrações) |
| 5 | Por quanto tempo guardar conversas e episódios (ex.: 12 meses) e o que anonimizar depois? | Luiz + advogado |
| 6 | Pedir ZDR? (afeta o Fable 5.1 no Studio e descarta Managed Agents) | Luiz |
| 7 | Atender clínicas (dados de saúde) já no lançamento, ou deixar para depois? | Luiz |
| 8 | Guardar o áudio original ou só a transcrição? (proposta: só a transcrição) | Luiz + advogado |
| 9 | Quando a resposta a clientes deixa de ser "sugestão revisada pela equipe" (como no `assist.py` hoje) e passa a ser automática? | Luiz |
| 10 | Limite de memory stores por organização no Managed Agents e tempo de criação de sessão | técnica (**a confirmar**) |
| 11 | Suporte a `user_profile_id` no `anthropic==2.6.0` usado no repo, e se o cabeçalho de perfil separa o cache entre empresas (a documentação de perfis não fala de cache) | técnica (**a confirmar**) |
| 12 | Situação atual dos termos do WhatsApp no Brasil depois da decisão cautelar do CADE | estudo de WhatsApp (**a confirmar**) |

---

## 8. Fontes (todas acessadas em 2026-11-08)

**Claude / Anthropic**

- Referência local `claude-api` (skill 2.1.317): `shared/models.md`, `shared/tool-use-concepts.md`, `shared/prompt-caching.md`, `shared/cost-optimization.md`, `shared/agent-design.md`, `shared/managed-agents-overview.md`, `shared/managed-agents-core.md`, `shared/managed-agents-memory.md`, `shared/managed-agents-scheduled-deployments.md`, `shared/managed-agents-webhooks.md`, `shared/managed-agents-outcomes.md`, `shared/managed-agents-tools.md`, `shared/message-threads.md`, `shared/preserved-thinking-migration.md`, `python/claude-api/tool-use.md`, `shared/live-sources.md` — `C:\Users\LUIZ\AppData\Local\Temp\claude\bundled-skills\2.1.317\e18da47e006194b7c1337bc60d9cd66e\claude-api\`
- Pricing — https://platform.claude.com/docs/en/about-claude/pricing
- Claude Managed Agents overview — https://platform.claude.com/docs/en/managed-agents/overview
- Managed Agents reference (rate limits) — https://platform.claude.com/docs/en/managed-agents/reference
- Dreams — https://platform.claude.com/docs/en/managed-agents/dreams
- Memory tool — https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool
- Agent Skills — https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview
- API and data retention — https://platform.claude.com/docs/en/manage-claude/api-and-data-retention
- User profiles for end-customer attribution — https://platform.claude.com/docs/en/manage-claude/user-profiles
- Embeddings — https://platform.claude.com/docs/en/build-with-claude/embeddings
- Vision — https://platform.claude.com/docs/en/build-with-claude/vision
- PDF support — https://platform.claude.com/docs/en/build-with-claude/pdf-support
- Managing context on the Claude Developer Platform (29/09/2025) — https://claude.com/blog/context-management
- Effective context engineering for AI agents (29/09/2025) — https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- Introducing Contextual Retrieval (19/09/2024) — https://www.anthropic.com/news/contextual-retrieval
- Writing effective tools for agents (11/09/2025) — https://www.anthropic.com/engineering/writing-tools-for-agents
- Demystifying evals for AI agents (09/01/2026) — https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents
- Built-in memory for Claude Managed Agents — https://claude.com/blog/claude-managed-agents-memory
- Commercial Terms of Service — https://www.anthropic.com/legal/commercial-terms

**Memória, busca e banco**

- Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory (28/04/2025) — https://arxiv.org/abs/2504.19413
- Mem0 pricing — https://mem0.ai/pricing
- Zep: A Temporal Knowledge Graph Architecture for Agent Memory (20/01/2025) — https://arxiv.org/abs/2501.13956
- Zep pricing — https://www.getzep.com/pricing
- Graphiti (GitHub) — https://github.com/getzep/graphiti
- LongMemEval (ICLR 2025) — https://arxiv.org/abs/2410.10813
- Letta, Sleep-time compute — https://www.letta.com/blog/sleep-time-compute
- LazyGraphRAG (Microsoft Research, nov/2024) — https://www.microsoft.com/en-us/research/blog/lazygraphrag-setting-a-new-standard-for-quality-and-cost/
- Voyage AI pricing — https://docs.voyageai.com/docs/pricing
- pgvector — https://github.com/pgvector/pgvector
- PostgreSQL 18: Row Security Policies — https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- PostgreSQL 18: Controlling Text Search — https://www.postgresql.org/docs/current/textsearch-controls.html

**Agentes, autonomia e segurança**

- Building production-ready agentic systems: Lessons from Shopify Sidekick (26/08/2025) — https://shopify.engineering/building-production-ready-agentic-systems
- Shopify Winter '26 Edition (10/12/2025) — https://www.shopify.com/news/winter-26-edition-merchant
- Levels of Autonomy for AI Agents (Feng, McDonald, Zhang, 2025) — https://arxiv.org/abs/2506.12469
- OWASP LLM06:2025 Excessive Agency — https://genai.owasp.org/llmrisk/llm062025-excessive-agency/
- OWASP Top 10 for LLM Applications 2025 (resumo Qualys) — https://blog.qualys.com/vulnerabilities-threat-research/2024/11/25/ai-under-the-microscope-whats-changed-in-the-owasp-top-10-for-llms-2025
- Defeating Prompt Injections by Design (CaMeL, 2025) — https://arxiv.org/abs/2503.18813

**Brasil: lei, mercado e fiscal**

- Lei 13.709/2018 (LGPD) — https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm
- Transferência internacional: prazo das cláusulas-padrão da ANPD (Lefosse) — https://lefosse.com/noticias/transferencia-internacional-de-dados-prazo-para-adocao-das-clausulas-padrao-da-anpd-se-encerra-em-23-de-agosto/
- End of grace period: Brazil's SCCs (Mayer Brown, ago/2025) — https://www.mayerbrown.com/pt/insights/publications/2025/08/end-of-grace-period-implementation-of-brazils-standard-contractual-clauses-in-international-transfers-of-personal-data
- Resolução CD/ANPD nº 15/2024 (DOU) — https://www.in.gov.br/en/web/dou/-/resolucao-cd/anpd-n-15-de-24-de-abril-de-2024-556243024
- Regulamento de comunicação de incidente (Mattos Filho) — https://www.mattosfilho.com.br/unico/regulamento-incidente-seguranca/
- LGPD para agentes de pequeno porte (Demarest) — https://www.demarest.com.br/aplicacao-da-lgpd-para-agentes-de-tratamento-de-pequeno-porte/
- ANPD: consultas sobre anonimização e pseudonimização (Mattos Filho) — https://www.mattosfilho.com.br/unico/anonimizacao-pseudonimizacao-direitos-titulares/
- ANPD e treinamento de IA (Mobile Time, 29/04/2026) — https://www.mobiletime.com.br/noticias/29/04/2026/anpd-treinamento-ia/
- PL da IA: votação (Teletime, 28/05/2026) — https://teletime.com.br/28/05/2026/motta-votacao-pl-da-ia-junho/
- PL da IA fica para 2026 (Teletime, 16/12/2025) — https://teletime.com.br/16/12/2025/pl-de-inteligencia-artificial-fica-para-fevereiro-de-2026/
- WhatsApp changes its terms to bar general-purpose chatbots (TechCrunch, 18/10/2025) — https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform
- Zapia comemora decisão do Cade (Teletime, 16/01/2026) — https://teletime.com.br/16/01/2026/zapia-comemora-decisao-do-cade-sobre-ia-de-terceiros-no-whatsapp/
- Zapia segue no WhatsApp e critica regras da Meta (Startups) — https://startups.com.br/negocios/zapia-segue-no-whatsapp-e-critica-regras-da-meta-apos-intervencao-do-cade/
- Business AI no WhatsApp (WhatsApp Business, 23/04/2025) — https://whatsappbusiness.com/pt-br/blog/business-ai-whatsapp/
- WhatsApp Business ganha agente de IA (Canaltech) — https://canaltech.com.br/apps/whatsapp-business-ganha-agente-de-ia-para-responder-mensagens-de-clientes/
- WhatsApp Business lança IA agêntica para PMEs (Forbes Brasil, fev/2026) — https://forbes.com.br/forbes-tech/2026/02/whatsapp-business-lanca-ia-agentica-para-pmes/
- Brasil envia 4 vezes mais áudios (SBT News, 07/06/2024) — https://sbtnews.sbt.com.br/noticia/tecnologia/pais-do-zap-zap-brasil-envia-4-vezes-mais-audios-de-whats-app-do-que-em-qualquer-outro-pais-diz-mark-zuckerberg
- NFS-e nacional obrigatória para municípios a partir de 2026 (Contábeis) — https://www.contabeis.com.br/noticias/71679/nfs-e-nacional-sera-obrigatoria-para-municipios-a-partir-de-2026/
- Resolução CGSN 191/2026: emissor nacional da NFS-e a partir de novembro (Senior) — https://documentacao.senior.com.br/exigenciaslegais/noticias/federal/2026/2026-08-11-simples-nacional-resolucao-cgsn-no-191-2026-utilizacao-do-emissor-da-nfs-e-de-padrao-nacional-sera-a-partir-de-novembro
- Chave de acesso da NF-e (Qive) — https://qive.com.br/blog/descobrir-chave-de-acesso-nfe
- Chave de acesso da NF-e (Dootax) — https://dootax.com.br/chave-de-acesso-da-nf-e/
- Dólar hoje / PTAX (Renova Invest) — https://renovainvest.com.br/dolar-hoje/
- Focus mantém dólar de 2026 em R$ 5,20 (Canal Rural) — https://www.canalrural.com.br/economia/focus-mantem-dolar-de-2026-em-r-520-e-ajusta-2027-para-r-528/
- Preços de transcrição (terceiros, jul/2026; a confirmar) — https://perkstack.co/blog/cheapest-gpt-4o-transcribe-api · https://soniox.com/compare/stt/pricing

**Repositório (lido, não alterado):** `docs/MIRA_PRODUCT.md`, `docs/MIRA_UI_REFERENCES.md`, `docs/PROJECT_MAP.md`, `docs/AI_AUTOMATION_ARCHITECTURE.md`, `docs/INBOUND_MESSAGING_AND_CONFIGURABLE_AI_FLOWS_DESIGN.md`, `app/services/business/*.py`, `app/models/business_brain.py`, `app/services/whatsapp_service.py`, `app/services/scheduler_service.py`, `docker-compose.yml`.
