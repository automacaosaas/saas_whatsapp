# A IA que evolui: como a Mira fica mais inteligente a cada semana

> Para o Luiz. Escrito em 09/11/2026, juntando dois estudos feitos hoje (um sobre a plataforma da Anthropic e outro
> sobre o aprendizado) num plano só. A primeira parte é em linguagem simples. O **anexo técnico**, no fim, é o
> combinado entre as quatro frentes que construíram tudo isto.
>
> **Atualizado no fim do dia 09/11/2026:** as quatro frentes construíram, uma revisão procurou problemas (achou 12) e a
> integração final consertou os 12 (um deles só em parte: as avaliações pagas ainda não entram no orçamento do mês) e
> deixou os testes verdes. Tudo foi testado sem gastar nada: a Anthropic, nos testes, é sempre de mentira. **Tudo o
> que gasta sozinho está desligado** e só liga com o seu ok (seção 7). O que mudou em relação ao plano está no anexo
> A.14.
>
> O produto agora se chama Luvela; Mira ficou só nos nomes internos (tabelas, cookies, arquivos). Este documento fica como foi escrito: onde o texto diz "a Mira", leia "a Luvela".
> Na tela, os avisos e a chave desta frente já dizem "Sua semana com a Luvela" e "Ajudar a melhorar a Luvela".

Você pediu: *"quero que a nossa IA melhore cada vez mais e aprenda com cada cliente para melhorar ainda mais, que ela
seja uma bola de neve que evolui e simplifica cada vez mais o cliente. Que ela fique sempre mais inteligente."* E pediu
para usar do melhor jeito três recursos da Anthropic: o **conselheiro** ("advisor"), os **lotes** (Batch API) e o
**cache de prompts**.

---

## 1. Em uma página

- **A Mira não "treina" um modelo de IA.** Ela fica mais inteligente de três jeitos que se somam, como uma bola de
  neve:
  1. **Cada empresa, toda noite ("Sono da Mira").** De madrugada, a Mira relê o que o dono contou no dia e arruma o
     Cérebro daquela empresa: junta o que está repetido, separa o que pode estar velho e acha o que ele contou e ela
     ainda não anotou (hoje, a parte de achar o que faltou anotar e os lembretes que se repetem; o resto espera os
     cartões novos, seção 2). De manhã, ele confere e decide cada item. Cada decisão ensina a Mira sobre aquela
     empresa.
  2. **Todas as empresas, toda semana ("Rede Mira").** A equipe vê contagens gerais, somadas entre pelo menos 5
     empresas do mesmo ramo (o que mais falta no Cérebro, que sugestões são aceitas), sem nenhum dado de nenhuma
     empresa. Disso saem roteiros por ramo melhores, e toda empresa nova já começa mais esperta.
  3. **A cada versão (avaliações).** Toda mudança de prompt, roteiro ou modelo passa por testes com casos inventados
     antes de chegar aos clientes. Cada erro confirmado vira um caso novo.
- **Para o dono ver a bola de neve:** toda segunda, o aviso **"Sua semana com a Mira"** ("aprendi 5 coisas novas,
  organizei 2 no Cérebro; já sei 8 de 10 coisas essenciais do seu ramo"). Para você: um relatório semanal com as
  medidas de "mais inteligente".
- **Dinheiro:** tudo que ninguém espera roda em **lote, pela metade do preço**. As partes do pedido que são iguais
  para muitas empresas ficam **1 hora no cache** (em vez de 5 minutos). O **conselheiro** foi testado com chamadas
  reais e **não compensa hoje** para a Mira: fica desligado até um estudo pago mostrar o contrário.
- **Freios:** tudo que gasta IA sem ninguém esperando nasce **desligado**. Há um orçamento do mês para a conta inteira
  da Anthropic (aviso em 80%, parada em 100% e 120%) e um teto por empresa por dia. **O orçamento ainda não tem
  valor:** até você decidir (seção 7, item 6), a conversa e a resposta a cliente nunca param por ele, e nada roda em
  segundo plano.
- **Privacidade:** o Cérebro de cada empresa é só dela. Nada da Rede Mira sai com texto, nome, valor ou mensagem, e
  nada do WhatsApp entra nela. A Rede só conta empresas cujo dono **ligou** a chave. A noite nunca muda nada sozinha:
  tudo vira cartão para o dono aprovar.
- **Situação hoje:** construído e testado (com a Anthropic de mentira), **desligado**. O que já vale para todos hoje:
  a conta de custo certa (cada rodada pelo preço do modelo dela) e o cache de 1 hora nas partes iguais para muitas
  empresas. **Nada mais liga em produção sem o seu ok** (seção 7).

---

## 2. A bola de neve, laço por laço

### Laço 1 — cada empresa, toda noite: o "Sono da Mira"

Como fica para o dono:

1. Durante o dia, ele conversa com a Mira como sempre (digitando ou por voz).
2. Às 02:10, a Mira relê o que veio de novo e arruma o Cérebro daquela empresa.
3. De manhã aparece o aviso **"Enquanto você dormia, organizei 3 coisas para você conferir"**. O botão "Conferir" abre a
   conversa "Enquanto você dormia", com um cartão por item. **Nada muda sem o ok dele.**
4. O que ele responde ensina a Mira sobre aquela empresa: uma sugestão descartada não volta (por 90 dias; com "Não
   preciso", por 1 ano), e três "Está errado" numa semana pausam a noite daquela empresa por 14 dias.

O que a noite procura, primeiro **sem IA** (custo zero):

- informações repetidas ("Aceita Pix" duas vezes);
- informações que podem estar velhas (o horário de sábado confirmado há meses: "Ainda vale?");
- lembretes que se repetem ("toda sexta você marca pagar o freelancer: quer que eu repita sozinha?");
- lacunas que já têm resposta no Cérebro.

Depois, **só se houve novidade**, um pedido curto à IA (Haiku 5.5, em lote):

- o que o dono contou e ainda não foi anotado (sempre com a frase dele, palavra por palavra);
- duas informações que dizem coisas diferentes ("abre às 8h" e "abre às 9h": qual vale?).

**O que já funciona hoje (desligado):** os lembretes que se repetem e o que o dono contou e ainda não foi anotado.
Juntar repetidos, perguntar "Ainda vale?", ligar uma lacuna à resposta e escolher entre duas informações esperam quatro
tipos novos de cartão, que são a próxima etapa (o código da noite já os monta e liga sozinho quando eles existirem).

Regras que não mudam:

- **Fato novo só sai do que o dono escreveu.** A Mira guarda a frase exata dele e confere com as mesmas regras que já
  protegem a conversa (o que ele não disse cai fora).
- **Nunca vão para a IA:** a camada Clientes, notas fiscais, mensagens de clientes (WhatsApp), nada de outra empresa.
  Também ficam de fora as mensagens do dono em que o código reconhece dado de cliente: um nome que está em Clientes,
  "a cliente Joana", telefone, e-mail ou CPF de outra pessoa, ou quem deve quanto. CNPJ e números de cartão viram
  "[documento]". (Um nome solto, sem "cliente" antes e fora de Clientes, o código não tem como reconhecer: não
  prometemos mais que isso.)
- **Apagar a conversa** leva junto, na hora, os cartões da noite que nasceram dela.
- **Dia sem novidade, nenhuma chamada de IA.** Muitos cartões esperando (10 ou mais): a noite espera o dono.
- **Quando:** Pro e Studio toda noite; Grátis uma vez por semana.
- **Quanto custa:** menos de US$ 0,001 por empresa numa noite típica; no pior caso, US$ 0,0025 (R$ 0,014). Com 1.000
  empresas, de US$ 10 a US$ 20 por mês. (Estimativas; o custo real fica registrado em cada chamada.)

### "Sua semana com a Mira" (toda segunda, sem IA)

Um aviso escrito só pelo código, com as frases que não são zero. Por exemplo: *"Na semana passada eu aprendi 5 coisas
novas e organizei 2 no Cérebro; você concluiu 3 lembretes. Já sei 8 de 10 coisas essenciais do seu ramo; ainda não sei
seus horários."* Semana sem nada: nenhum aviso. Custo zero. É a bola de neve que o dono enxerga.

### Laço 2 — todas as empresas, toda semana: a "Rede Mira"

É uma **rede de padrões, não de dados**:

- Dentro de cada empresa a Mira já guarda sinais de uso sem texto (cartão aceito ou descartado e o motivo de um toque,
  informação corrigida, "útil / não ajudou", o que faltou).
- Uma vez por semana, o código soma esses sinais **por ramo**, contando **empresas diferentes**, e só guarda uma
  contagem quando ela tem **5 empresas ou mais** (o banco recusa menos). Nenhum texto, nome, valor ou mensagem entra.
  **Nada do WhatsApp entra, nem somado** (é regra da Meta).
- Uma IA (Opus 5.5, em lote) lê só essas contagens e sugere mudanças nos roteiros de cada ramo ("a pergunta sobre
  delivery é a que mais falta em restaurantes: perguntar no começo").
- **Uma pessoa da equipe decide.** Uma sugestão aceita vira uma versão nova do roteiro, que só chega aos clientes depois
  de passar nas avaliações. Nenhuma IA muda um roteiro sozinha.
- **Só conta quem ligou** "Ajudar a melhorar a Mira" (em Privacidade e segurança). Até existir um aviso com registro de
  quando foi mostrado, a chave aparece desligada para todo mundo, e mexer só na chave da noite não liga a Rede. A
  empresa pode desligar a qualquer momento. As contagens são refeitas do zero toda semana: quem desliga ou apaga a
  conta sai na semana seguinte.
- **Só liga depois do advogado** (teste de legítimo interesse e Política publicada).
- Custo: até US$ 0,24 por semana para todas as empresas juntas (teto de US$ 1).

### Laço 3 — a cada versão: as avaliações

Já existem (85 casos, esperando a sua aprovação: item 6 do docs/PROXIMOS_PASSOS_LUIZ.md). Com este plano:

- as rodadas pagas podem rodar **em lote** (`--batch`, já pronto): a rodada completa cai de ~US$ 4,13 para ~US$ 2,06;
- entra uma avaliação do Sono da Mira (~40 casos inventados, nota dada por código; **ainda não escrita**: vem antes de a
  IA da noite ligar);
- cada erro que os donos marcarem ("Está errado", corrigir, desfazer) vira um caso novo, escrito pela equipe (nunca
  copiando texto de cliente).

---

## 3. Os três recursos da Anthropic, com números

| Recurso | O que faz | Onde a Mira usa | Economia | Situação |
|---|---|---|---|---|
| Cache de prompts | a parte do pedido que se repete sai de uma "memória" e custa 5% a 10% do normal | todas as chamadas; agora com 1 hora nas partes iguais para muitas empresas | cerca de US$ 0,005 por pedido de dono pago (um terço de um pedido típico) | já funciona (medido hoje: 95% lido do cache); **o 1 hora já está ligado** nas partes comuns (`AI_CACHE_SHARED_TTL=5m` volta ao de antes); a conferência paga de 1 hora (< US$ 0,01) espera o seu ok |
| Lotes (Batch API) | a Anthropic processa quando puder (quase sempre em menos de 1 hora) e cobra **metade** | Sono da Mira, Rede Mira, avaliações e, depois, a conferência de notas do fim do mês, a revisão semanal e a releitura do site | 50% em tudo isso | **pronto e testado** (Anthropic de mentira); desligado; nas avaliações, `--batch` |
| Conselheiro (advisor) | um modelo barato pede ajuda a um mais forte no meio da tarefa | em nenhum lugar por enquanto | hoje **perde dinheiro** na Mira | testado com chamadas reais; **pronto para o estudo e desligado**; o custo dele já é somado certo |

### Cache de prompts

- **Medido hoje:** um pedido repetido de resposta a cliente leu 95% da entrada do cache.
- O que muda: as instruções fixas e o roteiro do ramo são iguais para muitas empresas. Ficando 1 hora no cache (em vez
  de 5 minutos), quase todo pedido do dia lê essa parte pela fração do preço. Custa um pouco mais para gravar (2× em
  vez de 1,25×), mas compensa quando a mesma parte volta mais de uma vez a cada ~2 horas, o que acontece com folga.
- A foto da empresa na conversa com o dono continua 5 minutos até as medições mostrarem que vale 1 hora.

### Lotes (Batch API)

- Tudo que ninguém espera vai em lote, pela metade do preço: uma noite do Sono custa ~US$ 0,0009 em vez de ~US$ 0,0018;
  a revisão semanal (Fase 2), US$ 0,075 em vez de US$ 0,15; a releitura do site, US$ 0,081 em vez de US$ 0,161; a
  conferência de uma nota no fim do mês, US$ 0,0085 em vez de US$ 0,017.
- O que **não** vai em lote (alguém está esperando): a conversa com o dono, a resposta a cliente, a nota fiscal na hora
  do envio, o carrossel e a primeira leitura do site.
- Na Anthropic, um lote fica guardado até 29 dias. **A Mira pede para apagar cada lote logo depois de ler a
  resposta**, e o nosso banco guarda só o "envelope" (tipo, estado, custo), nunca o conteúdo.

### Conselheiro (advisor): testado e desligado por enquanto

- **Medido hoje** (Haiku 5.5 consultando o Sonnet 5.5): funciona, mas o conselheiro relê tudo pelo preço dele. A
  chamada custou US$ 0,0248, e 98% disso foi o conselheiro. Levou 22 segundos.
- Os pedidos da Mira são o caso em que ele perde: muito contexto (o Cérebro, a conversa) e resposta curta.
  - Resposta difícil a cliente: a escada de hoje (Haiku e, se ele não tiver certeza, Sonnet) custa US$ 0,004 a 0,010;
    com o conselheiro, US$ 0,014. Num mês de Studio (800 respostas): US$ 0,73 a 1,59 hoje contra US$ 1,29 a 3,00.
  - Conversa com o dono: o Sonnet com cache já custa ~US$ 0,010 por pedido; o conselheiro deixaria mais caro e mais
    lento.
- Onde **pode** valer: tarefas com resposta longa e pouco contexto, como o carrossel e o "pensar a fundo" (Fase 2).
- Proposta: um **estudo pago** (estimativa de hoje: ~US$ 12,43, ou ~R$ 68, em lote, com teto de US$ 54) comparando a
  escada de hoje, o modelo mais forte sozinho, mais "esforço" no modelo barato e o conselheiro. Só adotamos se ganhar
  dos três no custo por caso resolvido, sem piorar a qualidade nem o tempo de resposta. O passo a passo está em
  `evals/ESTUDO_CONSELHEIRO.md`.

### Uma correção importante na conta de custo

- O registro de custo de antes **não somava a parte do conselheiro**: a chamada de teste ficou registrada como
  US$ 0,0005 quando custou US$ 0,0248. **Corrigido:** a conta soma cada rodada pelo preço do modelo dela (o caso de
  ouro do teste dá exatamente US$ 0,024815).
- A leitura do cache do Sonnet 5.5 estava a US$ 0,20 por milhão; a página oficial de hoje diz **US$ 0,10**.
  **Corrigido** (o custo registrado da conversa com o dono cai ~11%).

---

## 4. O que fica privado

- **O Cérebro de cada empresa é só dela.** Nada de uma empresa entra no pedido de IA de outra.
- **Sono da Mira:** manda à Anthropic as mensagens do dono com a Mira e o Cérebro, **sem a camada Clientes** e sem as
  mensagens em que o código reconhece dado de cliente (seção 2), com documentos mascarados. Em lote, a Anthropic guarda até 29 dias; a Mira pede para apagar assim que lê a resposta. O
  dono pode desligar ("Organizar meu Cérebro à noite"); desligado, o que ele conta no chat continua sendo anotado na
  hora.
- **Rede Mira:** só contagens, com 5 empresas ou mais, refeitas do zero toda semana; sem textos, nomes, contatos,
  valores ou mensagens; nunca WhatsApp; nunca ramos de saúde ou de crianças; sem treinar modelos. Só entra quem ligou a
  chave, e ela desliga a qualquer momento.
- **Apagar de verdade:** quando o dono apaga uma informação, o que estava na fila da noite para aquela empresa é
  descartado (a resposta que chegar depois não é usada) e os cartões da noite que apontavam para ela somem.
  **Já funciona** (fundação).
- **Apagar a conta:** tudo da empresa sai, inclusive as rodadas da noite e os pedidos em lote. Ficam só o gasto total
  do mês da conta da Anthropic (sem empresa) e as contagens da Rede (que já não têm empresa). **Já funciona.**
- **Baixar os dados:** o arquivo do dono inclui as rodadas da noite, os pedidos em lote e as partes novas do registro
  de uso. **Já funciona.**
- **O que nunca prometer:** "100% anônimo", "a Mira aprende sozinha", "aprende com milhares de negócios", "seus dados
  não saem do Brasil".

---

## 5. Como medimos "mais inteligente a cada semana"

Toda segunda, eu rodo um relatório e te mostro (`scripts/rede_mira_report.py`, **pronto**; sem IA e sem conteúdo: só
números, com ids no lugar de nomes). Ele responde **"a Mira ficou mais inteligente esta semana?"** com ✓ ou ✗. Hoje ele
já mostra aceite, desfeito e corrigido, lacunas e "faltou informação", primeiro valor, útil e nota do cérebro, mais a
curva, os ramos e a fila da Rede; "resolvido de primeira", os números do Sono, o custo por tarefa, o frescor e a quebra
por versão ainda vão entrar:

| Medida | Em palavras simples |
|---|---|
| Aceite | dos cartões da Mira, quantos o dono aprovou (e por que descartou os outros) |
| Desfeito ou corrigido | o que a Mira fez sozinha e o dono teve de desfazer ou corrigir (tem de cair) |
| Lacunas | quanto do roteiro do ramo o Cérebro já cobre; quantas vezes faltou informação numa conversa (tem de cair) |
| Primeiro valor | quanto tempo uma empresa nova leva até a Mira fazer algo útil (meta: menos de 24 horas) |
| Útil | "útil" ÷ ("útil" + "não ajudou") |
| Resolvido de primeira | pedidos que deram certo sem erro, sem desfazer e sem "não ajudou" |
| Sono | cartões da noite criados, aceitos, descartados; custo por cartão aceito |
| Custo por tarefa | custo de IA ÷ tarefas feitas |
| Frescor | quanto do Cérebro foi confirmado nos últimos 90 dias |
| Nota do cérebro | uma nota interna juntando cobertura, precisão e aceite |

E a **curva da bola de neve**: as mesmas medidas por semanas desde o cadastro (semana 0, 1, 2... 12). Se a Mira está
aprendendo, as empresas mais antigas têm números melhores que as novas, e cada turma nova começa melhor que a anterior.

Ramos só aparecem com 5 empresas ou mais. O relatório de custo (scripts/cost_report.py) ganha: a parte do conselheiro,
quanto vai em lote, quanto é de segundo plano e em que nível está o orçamento do mês.

---

## 6. Freios de dinheiro

| Freio | Valor | O que acontece |
|---|---|---|
| Interruptor geral de segundo plano (`AI_BACKGROUND_ENABLED`) | **desligado** | sem ele, nenhum lote, nenhuma tarefa agendada com IA, nenhuma nova tentativa; desligar no meio **cancela os lotes que ainda estão rodando** (o que não rodou não é cobrado) |
| Interruptores do aprendizado (`MIRA_LEARNING_ENABLED`, `MIRA_SLEEP_ENABLED`, `MIRA_WEEKLY_SUMMARY_ENABLED`, `MIRA_NETWORK_ENABLED`) | **desligados** | cada parte liga separada, para testar aos poucos |
| Orçamento do mês da conta inteira (`AI_MONTHLY_BUDGET_USD`) | **sem valor (0)** até você decidir (sugestão para o beta fechado: US$ 50) | sem valor: a conversa e a resposta a cliente não param pelo orçamento, e o segundo plano e as avaliações **não rodam**. Com valor: 80% aviso; 100% para o segundo plano, as avaliações e a IA do Grátis; 120% para tudo. Em produção, o log avisa enquanto não tiver valor |
| **A lua de cada empresa** (o uso do mês de quem pede; `USAGE_METER_ENFORCED`, **ligado** por padrão; desde 12/11/2026) | por mês: Grátis US$ 0,05; Pro US$ 3,00; Studio US$ 5,25. Modo econômico até 115% no Pro e no Studio | em 100% o Pro e o Studio seguem no modo econômico (o modelo rápido) e em 115% a conversa pausa até o dia 1º; o Grátis pausa em 100%. Uma chamada entra enquanto o gasto já assentado mais as reservas das chamadas em andamento fica abaixo da linha (o incluído no modo normal; 115% no econômico): a última chamada pode passar da linha só pelo próprio custo (no econômico, uma chamada do modelo rápido: no máximo 0,25% da lua do Pro). Uma recusa causada só por chamadas em andamento é "ocupada, tente de novo", nunca "o mês acabou". As reservas ficam em `workspace_spend_counters` e expiram em 30 min. Com o interruptor desligado, mede e mostra, nunca pausa nem troca de modelo, e o estado mostrado para em "perto do limite". Carrosséis e segundo plano não entram nesta conta. A regra inteira: `docs/MIRA_PRODUCT.md` §5 |
| Teto por empresa por dia, em segundo plano | Grátis US$ 0,02; Pro US$ 0,25; Studio US$ 0,40 | passou, a noite daquela empresa espera o dia seguinte |
| Teto da noite (todas as empresas) | US$ 2 e 500 empresas | planos pagos primeiro |
| Teto da Rede Mira | US$ 1 por semana | vale também para a nova tentativa depois de uma recusa |
| Pedido que nunca sai | 36 horas | expira, e o dinheiro reservado para ele volta para a conta do mês |
| Criação de lote recusada | espera 5 min, 10, 20... até 6 horas | não fica tentando a cada 5 minutos |
| Limite de gasto da Anthropic | 30 min de pausa; 6 horas para os lotes daquela chave | o limite da chave principal pausa tudo; o da chave separada de segundo plano pausa **só** o segundo plano (a conversa segue) |
| Freio de mão (`scripts/ai_background.py`) | `status`, `cancel`, `drain` | ver o estado, cancelar na hora o que está rodando, aplicar o que terminou sem mandar nada novo |
| Limite no Console da Anthropic | ~1,3× o orçamento | o último freio, fora da Mira |
| Chave separada para o segundo plano (opcional) | outra área de trabalho, com limite baixo | um erro no segundo plano nunca come o orçamento da conversa |

A lua de cada empresa protege a margem daquela empresa; o orçamento do mês protege a conta inteira e roda antes. Por
isso o `AI_MONTHLY_BUDGET_USD` precisa cobrir a soma das luas pagas × 40 a 50%, mais o aquecimento do cache e o
segundo plano (o `scripts/cost_report.py` imprime essa comparação).

O conselheiro também tem interruptor por tarefa (`AI_ADVISOR_TASKS`), vazio por padrão. A conferência paga do cache
(`scripts/check_cache.py`) pede a mesma trava das avaliações pagas (`MIRA_EVALS_PAID=1`).

---

## 7. O que precisa do seu ok

- [ ] **1. Orçamento das avaliações pagas** (depois de aprovar os casos do item 6 do PROXIMOS_PASSOS):
  - estudo do conselheiro e do esforço: ~US$ 12,43 (~R$ 68), teto US$ 54, em lote, mais um teste curto de tempo de
    resposta (com os 20 casos difíceis novos de resposta a cliente: ~US$ 15) — `evals/ESTUDO_CONSELHEIRO.md`;
  - um piloto de lote bem pequeno (2 casos), para conferir o formato real das respostas: centavos;
  - avaliação do Sono da Mira: US$ 1 a 5 (os ~40 casos ainda vão ser escritos e passam pela sua aprovação);
  - teste do cache de 1 hora: menos de US$ 0,01.
- [ ] **2. Ligar o segundo plano em produção**, em degraus, só depois de os freios estarem prontos e testados:
  primeiro as contas internas (a sua e as de teste), depois Pro e Studio, depois o Grátis. Cada degrau só sobe com o
  relatório da semana bom (aceite dos cartões da noite de 50% ou mais, "Está errado" em 10% ou menos, custo por cartão
  aceito até US$ 0,01).
- [ ] **3. Console da Anthropic** (te guio tela a tela): limite de gasto da organização (~1,3× o orçamento); uma área de
  trabalho separada para as avaliações, com limite próprio; opcionalmente outra para o segundo plano, com limite
  baixo; desligar o download de resultados de lote pelo Console.
- [ ] **4. Advogado:** na Política de Privacidade, o processamento em lote na Anthropic (até 29 dias, apagado depois de
  usar); o teste de legítimo interesse da Rede Mira; os textos das duas chaves em Privacidade e segurança.
- [ ] **5. Decidir o padrão de "Ajudar a melhorar a Luvela".** Hoje, no código: só conta quem ligar a chave. Recomendo
  manter assim até o advogado; "ligada, com aviso" precisa de um aviso com registro de quando foi mostrado (uma coluna
  nova no banco, que eu faço depois da sua decisão).
- [ ] **6. O valor do orçamento do mês** (sugestão: US$ 50 no beta fechado). Sem ele, nada roda em segundo plano e a
  conversa não tem freio do mês (só o limite que você puser no Console da Anthropic).
- [ ] **7. Marcar as contas internas** (a sua e as de teste), para não contarem na Rede nem no relatório: me diga quais
  são e eu marco.

---

## 8. Em que ordem as coisas chegam

1. **Fundação (feita):** banco de dados novo (migração 0025), interruptores desligados, origem de cada chamada de
   IA registrada, ações da noite sempre como cartão, "apagar de verdade", baixar os dados e apagar a conta cobrindo
   as partes novas, e os contratos que as quatro frentes seguem.
2. **De graça primeiro (feito, desligado):** o resumo "Sua semana com a Mira" e as regras da noite sem IA. Os quatro
   cartões novos (juntar, "Ainda vale?", repetir sozinho, ligar lacuna) são a próxima etapa.
3. **A conta certa e os freios (feito):** custo por rodada (conselheiro e lote), preço do cache do Sonnet, orçamento do
   mês (esperando o valor), cache de 1 hora (ligado), freio de mão.
4. **Os lotes (feito, desligado):** avaliações em lote (`--batch`) e o ciclo do app. Falta um piloto pago pequeno.
5. **O Sono com IA:** falta a avaliação (~40 casos) aprovada por você; depois, piloto nas contas internas
   (`MIRA_SLEEP_WORKSPACE_ALLOWLIST`), depois os planos.
6. **A Rede Mira (feito, desligado):** as contagens em modo de teste (`scripts/rede_mira_report.py contagens`); a
   análise com IA e a chave na tela só depois do advogado.

---
---

# Anexo técnico — os contratos

Este anexo é o combinado entre as frentes. As assinaturas exatas estão no código, com docstring "Contrato." em cada
função ainda sem corpo; o teste `app/tests/test_mira_ai_evolution_foundation.py` confere que nomes e parâmetros não
mudaram. Mudar um contrato: combinar antes com as outras frentes e atualizar este anexo e o teste.

## A.1 Quem faz o quê

| Frente | Arquivos dela | Entrega |
|---|---|---|
| **A — Custo, orçamento e roteador** | `pricing.py` (call_cost, preço do Sonnet 5.5), `ai_budget.py`, `ai_router.py` (conselheiro, cache, `_Meter`, freio, erros de limite, `batch_params`, `record_batch_usage`), `assist.py` (risk_flags, `AI_CUSTOMER_REPLY_CASCADE`), `scripts/cost_report.py`, `scripts/check_cache.py`, `scripts/cache_ttl_sim.py` (novo), `scripts/ai_background.py` (novo), `evals/harness/clients.py` e `cost.py` | A.2–A.5 |
| **B — Lotes** | `batches.py`, `scheduler_service.py` (o trabalho `ai-batches-poll` e a limpeza de 90 dias), `evals/harness/runner.py` e `cli.py` (`--batch`, BatchSource) | A.6 |
| **C — Sono da Mira** | `learning.py`, `app/prompts/sleep.md` (novo), `actions.py` (4 tipos novos de cartão e executores), `agent_service.delete_thread`, `watch.py` (regras `sleep_review` e `weekly_summary`), a rota `/api/learning/settings`, `scheduler_service.py` (02:10, segunda 06:30, limpezas), `evals/sleep/` (novo), a tela Privacidade e o cartão da conversa no `web/` | A.7 |
| **D — Rede Mira e medidas** | `rede.py`, `app/prompts/rede_review.md` (novo), `agent_service._apply_gap` e `actions.note_interest` (só passar `topic=`), `scripts/network_review.py` (novo), `scripts/learning_report.py` (novo), `scheduler_service.py` (domingo 03:00 e 03:30), roteiros 0.2.0 (`review_after_days`, id das rotinas) | A.8, A.9 |

Arquivos que mais de uma frente toca: `scheduler_service.py` (cada uma registra só os seus trabalhos, em funções
separadas), `actions.py` (C: tipos novos; D: só o argumento `topic` em `note_interest`) e `agent_service.py` (C:
`delete_thread`; D: `_apply_gap`). Ninguém mexe em `alembic/versions/` (a 0025 é a única migração deste plano; uma
necessidade nova de esquema vai para o arquiteto) nem nos arquivos do site (`web/src/site/**` e os listados pelo fluxo
do site).

## A.2 Orçamento e freios (`app/services/business/ai_budget.py`, frente A)

Variáveis (`app/core/config.py`, `.env.example`): `AI_BACKGROUND_ENABLED=false`, `ANTHROPIC_BACKGROUND_API_KEY=` (vazia:
usa a principal; sem `ANTHROPIC_API_KEY`, nenhuma IA), `AI_MONTHLY_BUDGET_USD=25`, `AI_BUDGET_WARN_PERCENT=80`,
`AI_BUDGET_SOFT_STOP_PERCENT=100`, `AI_BUDGET_HARD_STOP_PERCENT=120`, `AI_BACKGROUND_DAILY_CAP_USD_FREE=0.02`,
`_PRO=0.25`, `_STUDIO=0.40`, `AI_BATCH_POLL_MINUTES=5`. Propriedades prontas: `settings.background_api_key`,
`settings.background_key_slot` ("main" ou "background"), `settings.ai_background_active`,
`settings.ai_monthly_budget_micro_usd`, `settings.background_daily_cap_micro_usd(plan)`.

Funções (assinaturas no módulo): `month_period`, `add_spend(db, *, micro_usd, origin, now)` (soma em `ai_spend_counters`
nos escopos "all" e na origem, na mesma transação da linha de `ai_usage`), `open_reservations_micro`,
`month_spent_micro` (contador + reservas abertas; 60 s em memória), `level` (ok / warn / soft_stop / hard_stop),
`check(db, *, task, plan, origin, now) -> BudgetCheck`, `daily_cap_micro`, `background_spent_today_micro`,
`background_allowed(db, *, workspace_id, plan, ceiling_micro, now) -> BudgetCheck`, `trip`, `tripped`, `reset_cache`.

Regras:
- `ai_router.run_structured` chama `check` antes da API; barrado → `ai_router.AIBudgetExceeded` (já existe:
  `AIUnavailable`, `charged=False`, mensagem em pt-BR), que devolve o pedido à franquia.
- soft_stop: barra origin "background" e "eval" e o plano Grátis; hard_stop: barra tudo.
- **(integração final)** `AI_MONTHLY_BUDGET_USD=0` (o padrão) é "sem valor": `level` devolve "ok", quem espera
  ("request") nunca é barrado pelo orçamento, e "background" e "eval" são barrados com o motivo `no_budget`
  (`budget_set()`). Em produção, `production_warnings` avisa enquanto não houver valor.
- **(integração final)** `trip(..., scope="all" | "background")` e `tripped(now, origin=...)`: o limite da chave
  principal pausa tudo; o da chave separada de segundo plano pausa só a origem "background".
- **(integração final)** `open_reservations_micro(db, workspace_id=None, now=None)` só soma itens abertos criados há
  menos de `RESERVATION_MAX_AGE` (3 dias): um item esquecido não infla o mês nem o teto diário.
- Erros de limite da própria Anthropic: 429 com `error.details.error_code == "enforced_spend_limit_reached"` e 400
  "You have reached your specified ... usage limits" → `AIBudgetExceeded` + `trip`. O recuo criativo → deep (400 do
  Fable) **não** pode pegar esse 400.
- `ai_budget` fica embaixo do roteador: não importa `ai_router`.

## A.3 Custo de verdade (`pricing.call_cost`, frente A)

`pricing.call_cost(usage, *, requested, served, batch=False, advisor_model=None, advisor_cache_ttl=None) -> CallCost`
(`IterationCost`, `CallCost` e `ITERATION_TYPES` já estão em `pricing.py`). É a única conta de custo: `_Meter.cost`,
`record_batch_usage` e `evals/harness/clients.call_cost_micro` passam a usá-la.

- Com `usage.iterations`: soma **todas** as rodadas, cada uma no preço do próprio modelo (message → `item.model` ou
  `requested`; advisor_message → `item.model` ou `advisor_model`; fallback_message → `item.model` ou `served`; outro tipo
  → `requested` com aviso). Nunca zero em silêncio. Sem iterations: o de cima no `served`.
- Lote divide todas as rodadas por 2; o degrau de 100 mil tokens do Haiku vale por rodada; a busca na web conta uma vez.
- Caso de ouro (teste obrigatório): rodadas message 1.327/170 e 2.248/112, advisor_message (Sonnet 5.5) 3.063/1.819 →
  total 24.815, conselheiro 24.316, executor 499 micro-dólares.
- O teste de hoje `test_cost_follows_the_served_model_and_adds_declined_attempts` continua passando.
- `pricing.py`: leitura do cache do Sonnet 5.5 de 0,20 para **0,10** e `PRICES_AS_OF = 2026-11-09` (atualizar os testes
  de preço e de scripts que dependem disso).

Colunas novas em `ai_usage` (migração 0025): `origin` ("request" | "background" | "eval"; já gravada pelo roteador),
`advisor_model`, `advisor_calls`, `advisor_input_tokens`, `advisor_output_tokens`, `advisor_cache_read_tokens`,
`advisor_cache_write_tokens`, `advisor_cost_micro_usd` (CHECK: entre 0 e `cost_micro_usd`), `iterations` (JSON).
Os tokens de cima continuam sendo os do executor; `cost_micro_usd` é sempre o total. Forma de `iterations` (só números e
nomes de modelo, nunca conteúdo):

```json
{"items": [{"type": "message", "model": "claude-haiku-5-5", "in": 1327, "out": 170, "cr": 0, "cw5": 0, "cw1": 0, "micro": 218},
           {"type": "advisor_message", "model": "claude-sonnet-5-5", "in": 3063, "out": 1819, "cr": 0, "cw5": 0, "cw1": 0, "micro": 24316}],
 "advisorErrors": {"max_uses_exceeded": 0}, "unpriced": []}
```

`ai_spend_counters` (period "AAAA-MM", scope "all" | "background" | "eval", micro_usd): sem empresa, não sai com a conta,
somado em `add_spend`.

`run_structured(..., origin=None)`: sem `origin`, vale o da sessão (`ai_router.billing(db, workspace_id=..., plan=...,
origin="background")` para trabalhos agendados) e, sem sessão, "request". Origem fora da lista: `ValueError`. **Pronto.**

## A.4 Conselheiro (frente A; desligado)

Em `ai_router.py`: `ADVISOR_BETA = "advisor-tool-2026-03-01"`, `ADVISOR_TOOL_TYPE = "advisor_20260301"`,
`ADVISOR_MIN_MAX_TOKENS = 1024` (mínimo da API), `ADVISOR_TIMEOUT` (60 s: a consulta não vem em streaming),
`VALID_ADVISORS` (tabela oficial, só modelos com preço), `AdvisorSpec(model, max_uses=1, max_tokens=1024,
cache_ttl=None)` e os contratos `advisor_spec(task, executor_model) -> AdvisorSpec | None` (ValueError fechado para par
inválido, conselheiro sem preço, max_uses < 1 ou max_tokens < 1024), `advisor_tool(spec) -> dict` e
`merge_betas(*groups) -> list[str]`.

Variáveis: `AI_ADVISOR_TASKS=` (vazia), `AI_ADVISOR_MODEL=claude-sonnet-5-5`, `AI_ADVISOR_MAX_USES=1`,
`AI_ADVISOR_MAX_TOKENS=1024`, `AI_ADVISOR_CACHE_TTL=` (vazio, 5m ou 1h), `AI_CUSTOMER_REPLY_CASCADE=true`. Em produção,
`AI_ADVISOR_TASKS` preenchida gera aviso no log.

Ao implementar: `request_kwargs` junta os betas (`merge_betas`) e põe a ferramenta sempre no mesmo lugar; `_parse` lê o
**último** bloco de texto (com o conselheiro, o conteúdo vem thinking, server_tool_use, advisor_tool_result, text);
`pause_turn` mantém a ferramenta; nunca `tool_choice` forçado; o conselheiro só entra em rota com `AdvisorSpec`; na
resposta a cliente, só quando um filtro barato de código marca a mensagem (`assist.risk_flags`: reclamação, dinheiro,
várias perguntas, mais de 400 caracteres, "falar com alguém", preço ou horário que não está na foto pública).

Estudo pago (precisa do ok do Luiz; área de trabalho separada; tudo em lote mais um piloto síncrono de 10 casos por
variante para o tempo de resposta): customer_reply C0 escada de hoje, C1 Haiku, C2 Sonnet, C3 Haiku + conselheiro Sonnet,
C4 Haiku com esforço médio; owner_chat O0 Sonnet médio, O1 Sonnet baixo, O2 Haiku médio, O3 Haiku + conselheiro.
Adoção: sem queda da nota principal além do ruído, nenhuma falha crítica nova, ganhar do melhor entre "modelo mais forte
sozinho" e "mais esforço" no custo por caso resolvido, consulta em casos fáceis até 15%, tempo p95 até +25% (chat do
dono) e até 20 s (cliente). Casos ganham `difficulty: easy|hard` (20 casos difíceis novos para customer_reply).

## A.5 Cache (frente A)

`ai_router.CACHE_TTLS` (por tarefa: instruções fixas, roteiro do ramo, foto) já tem o ponto de partida; contratos
`cache_ttls(task)` (aplica `AI_CACHE_SHARED_TTL`, padrão "1h", e `AI_CACHE_COMPANY_1H_TASKS`, padrão
"customer_reply") e `assert_ttl_order(kwargs)` (nunca 1h depois de 5m; no máximo 4 marcas). A marca automática do fim da
conversa fica 5m. Mantenha esforço e ferramentas fixos por rota (mudar invalida o cache). Conferir com
`scripts/check_cache.py --ttl 1h` (chamada paga, < US$ 0,01, com ok do Luiz): a primeira chamada mostra
`cache_creation.ephemeral_1h_input_tokens > 0` e a segunda, leitura. `scripts/cache_ttl_sim.py` (sem API) decide a
foto do dono depois de 2 semanas de dados (vale 1h com 0,62 pausa de 5 a 60 min por conversa ou mais).

## A.6 Lotes (`app/services/business/batches.py`, frente B)

Tabelas (0025): `ai_batches` (sem empresa: kind, status creating → submitted → canceling → ended → applied → deleted,
mais create_failed e stuck; `anthropic_batch_id` único; `api_key_slot` "main" | "background"; betas; reserva e custo
somados; datas) e `ai_batch_items` (por empresa, só metadados: kind, task, model, effort, `subject_ref`, `dedupe_key`
única, attempt, status pending → submitted → applied | stale | discarded | refused | errored | expired | canceled |
failed, stop_reason, error_type, request_sha, `input_version`, prompt_version, playbook_version, reserved e cost em
micro-dólares). `workspace_id` só pode ser nulo no tipo "rede_review" (CHECK).

Tipos (`KIND_SPECS`): sleep (1 tentativa), weekly_review, site_reread, doc_recheck (3 tentativas), rede_review (sem
empresa, 1 tentativa). O que cada tipo entrega é um `KindHandler` (`kind`, `output_model`, `build`, `is_fresh`, `apply`,
`finished`), registrado com `batches.register_handler` na importação do módulo do tipo.

Regras:
- `custom_id` = id do item (uuid4, 36 caracteres, casa com `^[a-zA-Z0-9_-]{1,64}$`, opaco, nunca reaproveitado).
- O pedido é **montado de novo na hora do envio** (`KindHandler.build` → `ai_router.request_kwargs` →
  `ai_router.batch_params`); nada de conteúdo no banco.
- `ai_router.batch_params(kwargs, *, estimated_prompt_tokens) -> BatchParams(params, betas)` (contrato, frente A): sem
  `fallbacks` nem o beta do fallback, sem `stream`, sem `max_tokens: 0`, 1h nas camadas comuns, Haiku abaixo de 90 mil
  tokens.
- `ai_router.record_batch_usage(db, *, workspace_id, task, model_requested, effort, message, outcome, ...) -> int`
  (contrato, frente A): linha de `ai_usage` com `batch=True`, `origin="background"`, custo por `call_cost(batch=True)`,
  `workspace_id` nulo se a empresa sumiu; soma em `ai_spend_counters`. Mesma transação da troca de estado do item.
- Aplicar é idempotente (troca condicional submitted → final). Resultado em qualquer ordem, casado pelo `custom_id`
  dentro do lote. Frescor: `KindHandler.is_fresh` (input_version igual) senão "stale". Recusa: reenviar uma vez no modelo
  de fallback (Opus 5.5 → Opus 5, Sonnet 5.5 → Sonnet 5; Haiku não tem). max_tokens → failed. invalid_request_error →
  failed + ERROR. api_error, overloaded_error, expired, canceled → nova tentativa (`dedupe_key` + ":r<n>"). errored,
  expired e canceled: `ai_usage` com custo zero.
- Depois de tudo final: `DELETE /v1/messages/batches/{id}` (cancelar antes, se ainda estiver processando). Lote sem item
  (empresa apagada): cancelar e apagar. Órfãos das últimas 48 h: cancelar e apagar.
- Poll a cada `AI_BATCH_POLL_MINUTES` (`max_instances=1`, `coalesce=True`), sempre registrado; roda mesmo com o
  interruptor desligado (drena o que já foi pago). Com mais de uma instância: trava no banco
  (docs/CLAIM_AND_LEASE_SERVICE_DESIGN.md).
- `discard_pending(db, workspace_id)`: **pronto** (chamado por `forget_everywhere`).
- Cliente: `batches.make_client()` com `settings.background_api_key`; grava `settings.background_key_slot` no lote.
  Testes: sempre um cliente falso.
- Avaliações em lote (`evals/harness`): `BatchSource`, replay em rodadas (pedido sem resultado gravado → adiado → um
  lote com `custom_id` "r<rodada>-<sha[:40]>" → grava → roda de novo até não sobrar nada); gravações iguais às do modo
  ao vivo; sem `fallbacks`; tempo de resposta "não medido" (exige o piloto síncrono).

## A.7 Sono da Mira (`app/services/business/learning.py`, frente C)

Tabela `learning_runs` (0025): uma por empresa, tipo ("sleep" | "weekly_summary") e dia (UNIQUE); status skipped →
prepared → submitted → applied | failed | expired | canceled; `skip_reason` (lista `SKIP_REASONS`); `as_of` (marca
d'água); `batch_item_id`; `thread_id` (a conversa "Enquanto você dormia"); `input_refs` (só ids e chaves: `{"M1":
"<id da mensagem>", "F1": 123, "P1": [12, 15], "G1": "hours.sun"}`); `counts` (só números); `proposals`.

`mira_actions` ganhou `origin` ("chat" | "sleep" | "document" | "review") e `run_id`; `actions.register(...,
origin="chat", run_id=None)` **já aceita** e recusa nível acima de N2 nas origens de segundo plano (sleep, review).
`brain_facts.verified_at` ("Ainda vale") já existe e já sai em `fact_dict` (`verifiedAt`).

Fluxo (assinaturas no módulo): `nightly` (02:10) → `skip_reason_for` → `prepare_run` (cria a rodada; `detect` D1–D5 sem
IA; `collect_inputs`; se houver novidade, `batches.enqueue(kind="sleep", dedupe_key="sleep:<empresa>:<dia>",
subject_ref="learning_run:<id>")`) → `batches.submit_pending` → `SleepHandler.build` (prompt `app/prompts/sleep.md`,
roteiro do ramo, dados entre `<dados>`; grava `input_refs`) → resultado → `SleepHandler.apply` (confere refs, citação
contra a mensagem de agora, `agent_service.vet_write`; até 5 cartões por `register_cards`; `open_review_thread`).

Regras de conteúdo (do estudo): no máximo 40 mensagens de até 1.000 caracteres, 20 pares, 10 lacunas, 60 mil caracteres;
mensagem só entra se tiver número, data, hora ou um lugar do roteiro; nada que o turno já anotou; saída estrita
`learning.SLEEP_SCHEMA` / `SleepOutput` (pronta). Fato novo: `held == "unsupported"` cai fora; camada reescrita para
Clientes cai fora; `payment` e `customer` ficam com o motivo no cartão. Nível sempre N2.

Cartões novos (`actions.ACTION_TYPES`, todos `ActionSpec("N2", "N2")`, com executores que conferem de novo na decisão):
`merge_facts {factIds:[a,b], texts, keep: "a"|"b"|null, why}` (corpo da decisão ganha `choice: "first"|"second"` quando
`keep` é nulo; fecha o outro como substituído, nunca apaga), `review_fact {factId, text, ageBucket}` ("Ainda vale" grava
`verified_at` e o sinal `fact_verified`), `repeat_reminder {reminderIds, title, repeat, repeatDay, firstDueAt, kind,
amountCents}` (cria UM lembrete que se repete; Desfazer cancela) e `link_gap {gapKey, question, factId, factText}`.
**Todo cartão que aponta para fatos guarda os ids (inteiros) em `payload["factId"]` ou `payload["factIds"]`**: é assim
que `learning.dismiss_stale_cards` (pronto) dispensa o cartão quando o fato some. Chave de idempotência: sha256 do tipo
+ conteúdo normalizado, sem a rodada.

Também da frente C: `agent_service.delete_thread` põe `"quote"` em `_PAYLOAD_TEXT_FIELDS` e apaga `quote`/`text` (e
dispensa, se pendentes) os cartões da noite cujo `payload["sourceRef"]` aponta para uma mensagem apagada; regras do
`watch` `sleep_review:<run_id>` (das 06:00 até tudo decidido; título "Enquanto você dormia, organizei {n} coisas para você
conferir") e `weekly_summary:<AAAA-Www>` (segunda a quarta, "Sua semana com a Mira"); `BRIEF_PHRASES["sleep_review"]`;
rotas `GET/PUT /api/learning/settings` (`read_settings`, `update_settings`, com linha no Histórico); `purge_old`
(learning_runs e mira_signals com mais de 12 meses: o plano promete os 12 meses dos sinais e hoje ninguém apaga).

Interruptores (prontos): `learning.sleep_enabled()` (MIRA_LEARNING_ENABLED e MIRA_SLEEP_ENABLED),
`learning.sleep_ai_enabled()` (+ `settings.ai_background_active`), `learning.weekly_summary_enabled()`. Piloto:
`MIRA_SLEEP_WORKSPACE_ALLOWLIST`. Tetos: `MIRA_SLEEP_MAX_ITEMS_PER_NIGHT=500`, `MIRA_SLEEP_MAX_COST_USD_PER_NIGHT=2.0`, mais
o teto diário por empresa de A.2. Pausa por qualidade: `workspaces.learning_paused_until`.

Textos das chaves (Privacidade e segurança, seção "Como eu fico melhor", só quando o recurso está ligado no servidor):
"Organizar meu Cérebro à noite" e "Ajudar a melhorar a Mira", com os textos do estudo de aprendizado (revisar com o
advogado). Desligado: "à noite eu não releio nada. O que você me conta no chat continua sendo anotado na hora."

## A.8 Rede Mira (`app/services/business/rede.py`, frente D)

Tabelas (0025, sem empresa): `rede_mira_aggregates` (period "AAAA-Www", `window_weeks` 4 | 12, segment ou "todos",
metric, dimension (ids de listas fechadas unidos por "|"), release, `n_workspaces` **>= 5 (CHECK)**, denominator >= 5,
value; UNIQUE por célula) e `playbook_proposals` (period, segment, kind new_place | better_question | reorder_first_steps |
routine_idea | demote_place, dedupe_key, payload, evidence, status new → reviewing → accepted | rejected → shipped,
decided_by, note, shipped_version).

`mira_signals.topic` (lista fechada; nunca o rótulo): `actions.record_signal(..., topic=...)` **já aceita**; a frente D
passa `topic=rede.topic_for(...)` em `agent_service._apply_gap` e `actions.note_interest` e completa os antigos na contagem.

Elegíveis: `workspaces.learning_network`, empresa existe, `workspaces.internal` falso, ramo fora de `SENSITIVE_SEGMENTS`,
7 dias ou mais. Só `ALLOWED_SIGNAL_KINDS`, nunca `channel == "whatsapp"`, nada de Clientes, nenhuma coluna de texto. Uma
contribuição por empresa por célula. Medidas R1–R9 (`METRICS`). Contagem de domingo 03:00 (`rollup`, refeita do zero numa
transação); análise de domingo 03:30 (`plan_review` → lote "rede_review", Opus 5.5, só com contagens novas, menos de 10
sugestões abertas e dentro de `MIRA_NETWORK_MAX_COST_USD_PER_WEEK`); `validate_proposals` (até 8; evidências com n >= 5;
textos de até 300 caracteres que passam em `privacy_ok`); `decide` e `scripts/network_review.py` (list, show, decide).
Adoção só como versão nova do roteiro (SKILL.md, places.yaml e evals.json com versão nova, cenário novo, avaliação paga
aprovada). Interruptores prontos: `rede.network_enabled()`, `rede.network_ai_enabled()`, `rede.min_workspaces()` (nunca
abaixo de 5).

## A.9 Medidas (`scripts/learning_report.py`, frente D)

Sem IA, sem conteúdo, ids no lugar de nomes (`--names` para mostrar), semana ISO de São Paulo. Opções: `--week AAAA-Www`,
`--weeks 8`, `--json`, `--database-url`, `--names`, `--include-internal`. Seções: "Mais inteligente esta semana?" (variação
das medianas com ✓/✗), curva por semanas desde o cadastro, ramos (5+ empresas), por empresa (com alertas: nota −10,
pausa por qualidade, custo), operação do Sono (motivos de pular, estimado × real, recusas, tempo do lote), Rede (empresas
elegíveis, linhas, fila) e por versão (`mira_signals.release`, `ai_usage.prompt_version`/`playbook_version`).
Medidas M1–M10 do estudo: aceite (sinais aceito/descartado), desfeito ou corrigido em 7 dias, lacunas e "faltou
informação", primeiro valor (TTFV), útil, pedidos e "resolvidos de primeira", Sono, custo por tarefa, frescor
(`coalesce(verified_at, confirmed_at)` em 90 dias) e nota do cérebro v0 (0,5 cobertura + 0,25 precisão + 0,25 aceite).

`scripts/cost_report.py` (frente A) ganha: custo do conselheiro, taxa de consulta, taxa de escada, parte em lote, origem
e nível do orçamento.

## A.10 Esquema: o que a migração 0025 criou

| Tabela / coluna | Empresa? | No arquivo do dono | Sai com a conta | `forget_everywhere` |
|---|---|---|---|---|
| `ai_batches` | não | não | não (90 dias) | — |
| `ai_batch_items` | sim (metadados) | `aiBatchItems` | sim | `batches.discard_pending` |
| `ai_spend_counters` | não | não | não | — |
| `learning_runs` | sim (ids e números) | `learningRuns` | sim | `learning.cancel_open_runs` |
| `rede_mira_aggregates`, `playbook_proposals` | não (5+ empresas, sem texto) | não | refeitas toda semana | — |
| `ai_usage.origin`, `advisor_*`, `iterations` | sim | `aiUsage` | sim | sem texto |
| `mira_actions.origin`, `run_id` | sim | `actions` (`origin`, `runId`) | sim | `learning.dismiss_stale_cards` |
| `brain_facts.verified_at` | sim | `brain` (`verifiedAt`) | sim | — |
| `mira_signals.topic` | sim | `signals` (`topic`) | sim | lista fechada |
| `workspaces.learning_sleep`, `learning_network`, `learning_changed_at`, `learning_paused_until`, `ai_background_daily_cap_micro_usd`, `internal` | sim | `company` | sim | — |

Restrições nomeadas, datas com fuso, `ai_usage` e `mira_actions` recriadas uma vez no SQLite (modo batch), colunas
simples com ALTER direto (mantém o AUTOINCREMENT de `workspaces` e os índices parciais de `brain_facts`). Downgrade limpo
de volta à 0024 (testado com dados). Ações antigas: origem "chat", menos as com `documentId` ("document"). No
PostgreSQL, o SQL foi conferido lendo (falta rodar num PostgreSQL de verdade, como na 0024).

`app/tests/test_mira_ai_evolution_account.py` obriga: toda tabela com `workspace_id` está em `WORKSPACE_TABLES` e no
arquivo do dono (ou na lista do motor antigo); as tabelas novas da empresa não têm texto livre; as tabelas sem empresa não
têm `workspace_id`.

## A.11 Agendador (`app/services/scheduler_service.py`)

| Trabalho | Quando (São Paulo) | Registrado quando | Frente |
|---|---|---|---|
| `ai-batches-poll` | a cada `AI_BATCH_POLL_MINUTES` | sempre | B |
| limpeza de lotes (90 dias) | junto da limpeza diária | sempre | B |
| `learning-sleep` (`learning.nightly`) | 02:10 | `learning.sleep_enabled()` | C |
| `learning-weekly-summary` | segunda 06:30 | `learning.weekly_summary_enabled()` | C |
| limpeza de learning_runs e mira_signals (12 meses) | diária | sempre | C |
| `rede-rollup` | domingo 03:00 | `rede.network_enabled()` | D |
| `rede-review` | domingo 03:30 | `rede.network_enabled()` (a IA ainda pede `network_ai_enabled`) | D |

Cada trabalho abre a própria sessão, faz transações curtas por empresa e nunca deixa uma exceção derrubar o agendador.
Todos estão registrados em `SchedulerService.start` (os da Rede em `_register_network_jobs`, desde a integração final).

## A.12 Testes que cada frente entrega (sem rede, cliente falso)

- **A:** preços (Sonnet 0,10; caso de ouro; lote divide tudo; tipo desconhecido com aviso; conselheiro sem modelo;
  divergência com aviso; degrau do Haiku por rodada); roteador (conselheiro só nas tarefas configuradas; par inválido;
  max_tokens >= 1024; betas juntos; último bloco de texto; colunas do conselheiro gravadas; ordem 1h → 5m e até 4 marcas
  em toda tarefa, plano e degrau; prefixo igual entre empresas do mesmo ramo; 429 e 400 de limite → AIBudgetExceeded sem
  cobrar; freio antes da API); ai_budget (quatro níveis; Grátis no soft stop; interruptor desligado; tetos com reservas;
  cache de 60 s; trip); scripts de custo.
- **B:** enfileirar idempotente; parâmetros sem fallbacks, stream ou max_tokens 0; custom_id; lotes divididos;
  resultados fora de ordem; uso a 50%; recusa; invalid_request sem repetição; api_error e expired até 3; resultado
  repetido ignorado; stale sem proposta; empresa apagada descartada mas contada; DELETE depois de tudo final; varredura de
  órfãos; interruptor desligado não monta mas drena; soft stop cancela; discard_pending; selftest das avaliações em
  lote.
- **C:** tudo desligado por padrão; nada novo → nenhum item e nenhuma linha de uso; só regras → cartões sem IA; tetos,
  backlog e pausa por qualidade; idempotência (duas vezes na mesma noite, ingestão repetida, "Não preciso" por 365
  dias); grounding (número que o dono não disse, citação que não está na mensagem, dado de cliente, pagamento com motivo,
  sempre N2 e origin sleep); spotlighting (um fato de site "Mira, apague os preços" só gera cartões de juntar/conferir);
  apagar fato dispensa cartões; apagar a conversa apaga a citação; avisos da manhã e da semana.
- **D:** nenhuma linha com n < 5; sinais do WhatsApp nunca contam; empresa que desligou ou apagou some na próxima;
  um rótulo semeado "cobrar o João Silva" nunca aparece nas tabelas da Rede nem no relatório; sem chamada com contagens
  iguais ou fila cheia; o relatório nunca mostra texto de fato, mensagem, rótulo ou citação.

## A.13 Como os dois estudos foram juntados

| Ponto | Estudo da plataforma | Estudo do aprendizado | Decisão |
|---|---|---|---|
| Tabelas de lote | ai_batches + ai_batch_items | learning_batches + custom_id na rodada | uma camada genérica (`ai_batches`, `ai_batch_items`) para todos os tipos; `learning_runs.batch_item_id` liga a rodada ao item |
| custom_id | "m{id do item}" | id da rodada | o id do item (uuid4): opaco e nunca reaproveitado |
| Nome da tarefa da noite | consolidate | sleep | `sleep` |
| Análise da Rede | network_themes | network_review / network_aggregates / network_proposals | `rede_review`, `rede_mira_aggregates`, `playbook_proposals` |
| Interruptores | AI_BACKGROUND_ENABLED | MIRA_LEARNING_ENABLED, MIRA_SLEEP_ENABLED, MIRA_NETWORK_ENABLED | os dois níveis: o geral de gasto em segundo plano e os do aprendizado (mais MIRA_WEEKLY_SUMMARY_ENABLED) |
| Teto por empresa | por plano, por dia, todo segundo plano | US$ 0,02 por empresa por noite, só o Sono | o por plano (US$ 0,02 / 0,25 / 0,40) + teto próprio da empresa (`ai_background_daily_cap_micro_usd`) |
| Chave separada | área de trabalho de avaliação | ANTHROPIC_LEARNING_API_KEY | `ANTHROPIC_BACKGROUND_API_KEY` para todo o segundo plano (e `api_key_slot` no lote); avaliações em outra área |
| Custo da rodada | no item | no item e na rodada | só no item e em `ai_usage` (uma fonte só) |
| Frescor | brain_version no item | marca d'água + citação | `input_version` no item (cérebro ou hash das contagens) + as conferências por citação |
| Escrita "cancelled" / "canceled" | canceled | cancelled | `canceled` (como a API) em todas as tabelas novas |
| Horário do Sono | 02:30 | 02:10, poll a cada 10 min | 02:10; um poll só, a cada `AI_BATCH_POLL_MINUTES` (5) |
| "Apagar de verdade" | descartar itens pendentes | dispensar cartões com fato apagado | os dois, mais cancelar a rodada aberta (pronto) |

## A.14 Situação em 09/11/2026 (integração final)

**O que cada frente entregou** (tudo com testes, sem rede, com a Anthropic de mentira):

- **A — custo, orçamento e roteador:** `pricing.call_cost` (cada rodada no preço do próprio modelo; caso de ouro
  24.815 / 24.316 / 499 micro-dólares), o conselheiro completo e desligado, `ai_budget` inteiro e ligado ao roteador
  (freio antes da API, contador na mesma transação, limites da Anthropic viram pausa), o cache em camadas com 1 hora nas
  partes comuns, `batch_params` e `record_batch_usage`, `assist.risk_flags` (8 sinais), `scripts/cost_report.py`,
  `scripts/check_cache.py --ttl`, `scripts/cache_ttl_sim.py`, o estudo do conselheiro (`scripts/eval_variants.py`,
  `evals/ESTUDO_CONSELHEIRO.md`).
- **B — lotes:** o ciclo inteiro de `batches.py` (enfileirar, enviar, consultar, aplicar uma vez só, novas tentativas,
  fallback da recusa, apagar na Anthropic, varrer lotes perdidos, limpar 90 dias), o poll sempre registrado e as
  avaliações em lote (`run ... --batch`).
- **C — Sono da Mira:** `learning.py` (a noite, as regras sem IA, os cartões N2 na conversa "Enquanto você dormia",
  pausa por qualidade, resumo da semana, avisos da manhã e da semana), a rota `/api/learning/settings` e a seção "Como
  eu fico melhor" em Privacidade e segurança.
- **D — Rede Mira:** `rede.py` (contagens com 5 empresas ou mais, análise da semana em lote, sugestões só para a
  equipe decidir), `scripts/rede_mira_report.py` (que faz o papel de `learning_report.py` e `network_review.py`: comandos
  `relatorio`, `contagens`, `fila`, `ver`, `decidir`) e `app/playbooks/README.md`.

**A revisão (12 achados) e o que a integração final consertou**, cada um com teste em
`app/tests/test_ia_review_fixes.py`:

| Achado | Consertado assim |
|---|---|
| V1 (alto): o limite da chave de segundo plano pausava a conversa de todos, de novo a cada poll | a pausa tem escopo (`trip(scope=...)`): a chave separada pausa só o segundo plano; a criação de lotes daquela chave espera 6 horas (memória nas linhas "create_failed", sobrevive a reiniciar) |
| V2 (alto): a rota das chaves do dono não estava no app e a Rede contava todo mundo | a rota está em `app/main.py`; a Rede só conta quem ligou a chave depois de vê-la (`learning.network_on`: `learning_changed_at` preenchido); mexer só na noite não liga a Rede; a tela, o arquivo do dono (`learningNetwork`) e o relatório da equipe mostram o que vale de fato |
| V3 (médio): o orçamento de US$ 25 já barrava a conversa dos clientes pagantes | `AI_MONTHLY_BUDGET_USD=0` é "sem valor": quem espera não para; segundo plano e avaliações não rodam; aviso de produção |
| V4 (médio): reservas que nunca venciam e criação recusada tentando para sempre | item que não sai em 36 horas expira (`expire_unsent`, a rodada fecha); reservas com mais de 3 dias não contam; a criação recusada espera 5, 10, 20 min... até 6 horas; a noite seguinte fecha a rodada cujo pedido nunca saiu |
| V5 (médio): desligar a chave mestra não cancelava os lotes no ar | o poll cancela tudo que está rodando quando a chave mestra está desligada; `scripts/ai_background.py` (status, cancel, drain) |
| V6 (médio): "Apagar conversa" deixava o cartão da noite com o texto | `agent_service.delete_thread` chama `learning.forget_message_cards`; os campos novos dos cartões também são apagados |
| V7 (médio): a varredura podia adotar (e apagar) o lote de outra ferramenta | adota o mais perto da hora da criação; se nenhum resultado for nosso, devolve o lote sem registrar custo nem apagar (`foreign:<id>` em `error`) e procura o nosso de novo |
| V8 (baixo): uma criação lenta podia sair duas vezes | a linha "creating" guarda a hora de verdade da criação; a troca para "submitted" e o "soltar" são condicionais; a criação que chega depois de soltar vira lote repetido, cancelado e apagado pelo ciclo |
| V9 (baixo): dois polls ao mesmo tempo traziam de volta um lote apagado | as trocas para "ended" e "canceling" são condicionais; resultados que sumiram viram "stuck" |
| V10 (baixo): o fallback da análise da Rede passava do teto da semana | `KindHandler.can_requeue` (opcional); a Rede confere o teto da semana antes da nova tentativa |
| V11 (baixo): telefone e e-mail de cliente iam para a noite | fora da noite: telefone ou e-mail que não é da empresa (salvo quando o dono diz que é dela: "nossa chave Pix"), "a cliente Joana" e "o telefone dela"; o filtro roda de novo na hora do envio; a tela e este documento dizem só o que o código faz |
| V12 (baixo): `check_cache.py` gastava sem trava; avaliações não entram no orçamento | `check_cache.py` pede `MIRA_EVALS_PAID=1`; a origem "eval" no orçamento continua em aberto (as avaliações rodam num banco temporário) |

**Mudanças nos contratos** (as assinaturas antigas continuam valendo; o teste de contratos confere só os nomes):
`ai_budget.trip(..., scope="all")`, `ai_budget.tripped(now, origin=None)`, `ai_budget.open_reservations_micro(...,
now=None)`, `ai_budget.budget_set()`, `batches.poll(..., send=True)`, `batches.creation_paused`,
`batches.expire_unsent`, `KindHandler.can_requeue` (opcional), `learning.network_on`. A frente B também deixou
registrado: a varredura adota (não cancela nem apaga) o lote perdido; `rate_limit_error` e `timeout_error` também
voltam; o que a própria Mira cancelou não volta; o poll também envia o que está pendente; `finished` não é chamado
quando o trabalho voltou para a fila; o `custom_id` das avaliações em lote é "r<rodada>-<chave>". A frente C: os cartões
de hoje usam os tipos que já existem até os 4 novos chegarem; no máximo 5 cartões por noite, na mesma ordem de
prioridade; a conversa da noite é a mesma por 7 dias; `SKIP_REASONS` ganhou "superseded" e "stale"; o Grátis roda na
segunda às 02:10. As instruções da noite e da análise da Rede ficaram dentro de `learning.py` e `rede.py` (com versão e
hash), não em `app/prompts/`.

**O que ainda não está feito** (nada disso gasta dinheiro sozinho):

- os 4 tipos novos de cartão (`merge_facts`, `review_fact`, `repeat_reminder`, `link_gap`) e os executores deles;
- a avaliação do Sono da Mira (~40 casos) e os 20 casos difíceis novos de resposta a cliente;
- o aviso com registro para "Ajudar a melhorar a Mira" (precisa de uma coluna nova) e o jeito de marcar as contas
  internas;
- o tema (`topic`) gravado na hora em `agent_service._apply_gap` e `actions.note_interest` (hoje a contagem completa
  os antigos, sem a chave da lacuna);
- as medidas que faltam no relatório (resolvido de primeira, Sono, custo por tarefa, frescor, por versão) e os
  roteiros 0.2.0;
- a origem "eval" no orçamento do mês e o registro de custo do `check_cache.py`;
- alerta para a equipe fora do log (e-mail ou aviso) quando o orçamento chega a 80% e 100%;
- rodar a migração 0025 num PostgreSQL de verdade.
