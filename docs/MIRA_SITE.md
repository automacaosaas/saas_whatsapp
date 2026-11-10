# Site de apresentação — spec final

Documento canônico do site público (a página em `/` para quem ainda não entrou). Quem mexe no site segue este
documento; mudança de direção entra aqui primeiro. Revisado em 09/11/2026, depois do build final: o texto descreve o
que o código faz, e onde a construção mudou o plano original a seção diz (as mudanças estão juntas na seção 16). O nome
do produto vai mudar: no texto abaixo, `{nome}` e os outros marcadores entre chaves (seção 2.1) saem de `BRAND` em
`web/src/site/brand.ts`, a única fonte do nome.

Arquivos que valem como contrato: `web/src/site/brand.ts` (marca, cores, fontes, gramática do nome),
`web/src/components/robot/geometry.ts` (o rosto do robô em números), `web/src/site/handoff.ts` (a passagem do texto
do chat para o cadastro) e `web/src/site/data/metrics.json` e `web/src/site/data/plans.json` (números do site). O mapa
dos arquivos está no anexo, seção A.2; como construir, servir e testar está em `web/README.md`.

---

## 0. A decisão

Dois conceitos foram comparados com o pedido do Luiz e com as referências (Antimetal pelo Mobbin, OpenAI, Zaro,
Runner, Giga, Mistral, Intercom, Town, Aqua, Claude e outros; as imagens baixadas foram conferidas uma a uma).

| Critério (pedido do Luiz) | A · "calma e precisa" | B · "aurora viva" |
|---|---|---|
| A pegada da segunda imagem (Antimetal atual: tela cinza clara, serifa, bolinhas coloridas, pílulas) | 5 | 3 (fundo branco com aurora: é o Antimetal antigo e o app) |
| Bolinhas → empresa → nexo → rosto do robô | 5 | 5 |
| Robô interativo ligado à marca | 4 | 5 (o olho é o logo, piscadela, robô que acorda no fim) |
| Motion graphics "conectando tudo" | 3 (uma linha lateral) | 5 (o fio do nexo que liga o robô do topo ao do fim) |
| O app em ação, seção por seção | 4 | 5 (cenas com interação no fim) |
| Só o que é verdade hoje | 5 | 4 (mostrava limites internos de "uso justo" como números) |
| Simples e calmo | 5 (9 seções) | 3 (16 blocos) |
| Desempenho e robustez | 5 (WebGL1 + Canvas 2D + SVG, ilhas, orçamentos) | 4 |
| Acessibilidade | 5 | 4 |
| **Total** | **41** | **38** |

**Base: o conceito A.** Ele é o que o Luiz pediu (a tela cinza clara, a serifa, as bolinhas, as pílulas, o rótulo
"01 · NOME", as linhas tracejadas) e é o mais honesto e o mais leve. **Do B entram:** o **fio do nexo** (um fio
pontilhado que sai do pescoço do robô no topo, acende com a rolagem, passa por cada seção e termina acendendo a antena
do robô do "Por onde começamos?"); o robô feito do logo, com a **piscadela** ao acordar e o **centro do nexo que vira a
luz da antena**; os **três passos** ("Conte · {Ela} organiza · Você confere"); as **cenas com uma interação real no
fim** (Desfazer, Feito/Adiar, Corrigir), com "(exemplo)" no nome do botão; as **fichas de prova** que levam aos
números; o contrato de dados dos números (data, amostras e método obrigatórios); a lição de casa do servidor
(`Vary: Cookie`, CSP também no HTML do site, o service worker sem baixar o site para quem usa o app); e o **robô
flutuante** (fase 2). Ficaram de fora do B: o fundo branco com aurora, os limites internos de uso justo no Planos e
as cinco seções separadas (aqui são cinco capítulos de uma seção só).

Ajustes do juiz sobre os dois: as datas dos exemplos batem com o dia da semana (o pedido "dia 20" gera "sex., 20 nov";
"sexta" dita na segunda, 9/11, gera 13/11); toda frase das cenas que imita o app usa o texto real do código (recibos,
avisos, cartões); a fonte serifada é a Newsreader estática 400 (22,5 KB, não a variável de 58 KB); e o herói e o chat
rodam sem React no navegador (seção 13), para a nota de desempenho no celular.

---

## 1. Regras que valem para a página inteira

1. **Só o que é verdade hoje.** WhatsApp, Pix e boleto (cobranças) e Google Maps aparecem só como "em breve", sempre
   tracejados e em cinza, nunca com um "✓". Gmail e Instagram também estão "em breve" no app e ficam fora do site.
   O aprendizado da noite ("Sono") e qualquer aprendizado entre empresas ainda não funcionam: não aparecem até
   funcionarem (seção 15).
2. **Nada inventado.** Sem clientes, depoimentos, logos de clientes, estrelas, "empresas confiam" ou números que não
   temos. Pessoas dos exemplos são fictícias, desenhadas (seção 8) e marcadas "exemplo". Toda cena diz "Exemplo" ou
   "Simulação", e o que veio de teste de verdade diz "Teste interno · data".
3. **A IA diz que é IA.** O robô e a página nunca fingem ser gente.
4. **Um nome só.** Nenhum texto visível, título, meta, JSON-LD, `aria-label` ou `alt` digita o nome do produto: tudo
   passa por `fill()` de `brand.ts`. O texto evita adjetivos que concordem com o nome (o nome pode virar masculino).
5. **Movimento calmo.** Uma coisa se mexendo por tela. Nada fica em laço depois de dizer o que tinha a dizer (exceto
   o piscar do robô). Toda animação tem uma versão parada, usada com `prefers-reduced-motion: reduce`, sem JavaScript
   e quando o canvas não roda.
6. **Rápido e acessível.** Metas na seção 12 e 13: Lighthouse no celular 90+ em desempenho e 100 em acessibilidade,
   boas práticas e SEO; 0 violações do axe em 375, 768 e 1280 px; nada de rolagem lateral; alvos de toque de 44 px.

---

## 2. Marca no site

### 2.1 O nome e a gramática (`brand.ts`)

`BRAND.name` ("Mira" por enquanto), `BRAND.article` (`'a'` ou `'o'`) e `BRAND.pronoun` (`'ela'` ou `'ele'`). Todo
texto passa por `fill(texto)`, que troca os marcadores:

| Marcador | Hoje vira | Se o nome for masculino |
|---|---|---|
| `{nome}` · `{NOME}` | Mira · MIRA | Liro · LIRO |
| `{a nome}` · `{A nome}` | a Mira · A Mira | o Liro · O Liro |
| `{da nome}` · `{na nome}` · `{à nome}` · `{pela nome}` | da Mira · na Mira · à Mira · pela Mira | do · no · ao · pelo Liro |
| `{com a nome}` | com a Mira | com o Liro |
| `{ela}` · `{Ela}` · `{dela}` | ela · Ela · dela | ele · Ele · dele |

`fill()` reclama de marcador desconhecido (um teste passa por todo o texto do site). O nome em estudo (seção 15) é
feminino, e a troca é só em `BRAND`.

**Logo no site:** o símbolo do app (quadrado com o degradê azul → verde e a íris branca, `public/logo.svg`) + o nome em
Plus Jakarta Sans 700, `tracking-tight`, como em `web/src/components/Logo.tsx`. O símbolo não depende do nome. O site
tem o próprio `SiteLogo` (o `Logo` do app lê o nome de `config.ts`).

### 2.2 Cores (fundo cinza quente, um destaque só)

Contrastes WCAG medidos no fundo `canvas` (`#E8E7E1`), salvo indicação.

| Token | Valor | Uso e contraste |
|---|---|---|
| `canvas` | `#E8E7E1` | fundo da página |
| `canvasDeep` | `#DEDDD6` | rodapé |
| `paper` | `#F2F1EC` | pílulas, cartões, bandeja do chat |
| `white` · `appBg` | `#FFFFFF` · `#F5F8FC` | só dentro das molduras do app |
| `ink` | `#0B1530` | títulos, botões, pontos; 14,6:1 |
| `text` | `#26282E` | texto corrido; 11,9:1 |
| `muted` | `#5E5D56` | texto secundário e rótulos mono; 5,3:1 (4,9:1 no `canvasDeep`, 5,9:1 no `paper`) |
| `rule` | `#CFCEC6` | linhas finas decorativas |
| `dashed` | `#C9C8C0` | linhas tracejadas das seções, fio apagado |
| `lineStrong` | `#7A7970` | contorno de campo, tracejado do "em breve", cantoneiras; 3,5:1 |
| `blue` | `#2563EB` | pontos, fio aceso; 4,2:1 (só gráfico) |
| `blueText` | `#1D4ED8` | links e foco; 5,4:1 |
| `green` | `#10B981` | pontos e bolinha "pronto" (nunca texto) |
| `greenText` | `#065F46` | texto verde no fundo; 6,2:1 (dentro do app vale o `#047857` do app) |
| `accent` ("urucum") | `#D9481C` | capitular, luz da antena, uma bolinha por formação; 3,5:1 (só gráfico e texto grande); no máximo uma vez por tela |
| `accentText` | `#A8380F` | texto pequeno em destaque; 5,2:1 |

Branco no `ink`: 18:1. `color-scheme: light`, sem modo escuro. Dentro das molduras do app valem as cores do app
(`tailwind.config.js`).

### 2.3 Tipografia

| Papel | Fonte | Arquivo | Como |
|---|---|---|---|
| Títulos e manifesto | **Newsreader 400** (`@fontsource/newsreader` 5.3.0, OFL) | `newsreader-latin-400-normal.woff2`, 22,5 KB | preload; `swap` com fallback métrico (Georgia com `size-adjust`/`ascent-override`) |
| Texto e interface | **Plus Jakarta Sans** variável (já no app, 5.3.0) | `plus-jakarta-sans-latin-wght-normal.woff2`, 27,3 KB | preload; `swap` com fallback métrico (Arial) |
| Dados e rótulos | **IBM Plex Mono 400** (`@fontsource/ibm-plex-mono` 5.3.0, OFL) | `ibm-plex-mono-latin-400-normal.woff2`, 14,7 KB | sem preload; `font-display: optional` (sem troca de fonte, sem CLS) |

Só o subconjunto latin (o português inteiro está nele). Sem itálico. Versões publicadas em 19/07/2026 (mais de duas
semanas). O fallback métrico é ajustado até a largura do H1 diferir menos de 2% nas três larguras (teste do anexo).

| Estilo | 375 | 768 | 1280 | Detalhes |
|---|---|---|---|---|
| H1 | 40/1.05 | 60/1.03 | 84/1.02 | Newsreader 400, `clamp(40px, 5.2vw + 20px, 84px)`, −0,02em |
| H2 | 32/1.1 | 42/1.08 | 56/1.08 | Newsreader 400, `clamp(32px, 2.6vw + 22px, 56px)`, −0,015em |
| Título de capítulo / cartão grande | 26/1.15 | 28 | 32 | Newsreader |
| Manifesto | 21/1.45 | 24/1.42 | 28/1.4 | Newsreader |
| Pergunta do FAQ | 19 | 22 | 22 | Newsreader |
| Número grande | 48 | 56 | 72 | Newsreader, algarismos tabulares |
| Abertura (sub do herói) | 17/1.55 | 18 | 19/1.55 | Jakarta |
| Corpo | 16/1.6 | 17/1.6 | 17/1.6 | Jakarta |
| Interface e botões | 14–15, peso 600 | | | Jakarta |
| Rótulo mono | 12, maiúsculas via CSS, +0,08em | | | Plex Mono; no DOM o texto fica em caixa normal |
| Nota mono | 13, caixa normal | | | Plex Mono |

Nenhum texto abaixo de 12 px. Dentro das molduras do app, os tamanhos do app (15 px nas mensagens, 14 na interface).

### 2.4 Forma, grade e espaço

- Raios: pílulas 999; molduras do app 28; cartões 20; bandeja do chat 32. Cantoneiras: L de 8 × 8 px, 1 px `lineStrong`.
- Sombra das pílulas: `inset 0 1px 0 rgba(255,255,255,.7), 0 1px 2px rgba(11,21,48,.06), 0 8px 24px -12px rgba(11,21,48,.18)`.
  Molduras: a `shadow-float` do app.
- Linhas: seções com 1 px tracejado `dashed`; listas com 1 px `rule`.
- Escala: 4 8 12 16 24 32 48 64 96 128.
- Grade: margens laterais 16 / 32 / 40 px (375 / 768 / 1280); conteúdo até 1200 px; 4 / 8 / 12 colunas; vãos 16 / 24 / 24.
  Seções com 72 / 96 / 128 px em cima e embaixo. A partir de 1024 px, duas linhas verticais tracejadas de 1 px nas
  margens (a "planta" do Antimetal e do Zaro); a da esquerda é o fio do nexo (seção 7).
- A navegação é fixa: um desconto só, `scroll-padding-top` no `html` (`site.css`), vale para as âncoras e para o foco
  do teclado (nada fica escondido sob as pílulas). Antes de um pulo para uma âncora, a página inteira passa a se
  desenhar (`html.cv-full`, seção 13.4), para o pulo terminar no lugar certo.

### 2.5 Movimento

- Interface: a curva do app `[0.22, 1, 0.36, 1]`, 150–350 ms.
- Transformações de pontos: `cubic-bezier(.65, 0, .35, 1)`, 1,4–1,6 s.
- Revelar ao entrar na tela: opacidade + 8 px, 350 ms, cascata de 60 ms, uma vez só. O H1 nunca começa escondido
  (é o LCP).
- Só `transform` e `opacity` animam no CSS. `backdrop-filter` nunca anima.

---

## 3. Mapa da página

Na ordem: **Navegação** · **Herói** `#inicio` · **01 Por quê** `#por-que` · **02 Para quem** `#para-quem` ·
**03 Como funciona** `#como-funciona` · **04 Números** `#numeros` · **05 Conexões** `#conexoes` · **06 Confiança**
`#confianca` · **07 Planos** `#planos` · **08 Perguntas** `#perguntas` · **09 Começar** `#comecar` (o chat) ·
**Rodapé**. A lista mora em `web/src/site/data/sections.ts` (ids, números, rótulos), usada pela navegação, pelos
cabeçalhos, pelo rodapé e pelo fio.

**Cabeçalho de seção** (o "05 · FAQ" do Antimetal):
- Linha do rótulo: o **porto** do fio (anel de 8 px, seção 7) + rótulo mono "01 · POR QUÊ" + linha tracejada até a
  margem direita.
- Abaixo, o H2 (Newsreader) e o sub. A partir de 1280: H2 nas colunas 1–6 e o sub nas colunas 8–12, em Newsreader 20
  `muted`, alinhado à primeira linha do H2. Em 768 e 375, um embaixo do outro (sub em Jakarta 17/16).
- Uma seção sem H2 visível tem H2 `sr-only` (01 Por quê).

---

## 4. Seções: texto exato, layout e movimento

### 4.1 Navegação

- Primeiro foco da página: link "Pular para o conteúdo" (vai para `#conteudo`, o `<main>`).
- Pílulas fixas, `paper` a 85% + `backdrop-filter: blur(12px)` (sem suporte: `paper` cheio), anel 1 px
  `rgba(11,21,48,.06)`, a sombra das pílulas. Altura 44 px; cada link e botão com 44 px de altura.
- **1200 px ou mais:** três pílulas, a 20 px do topo.
  - Esquerda (`nav` "Principal"): "Como funciona" (`#como-funciona`) · "Planos" (`#planos`) · "Segurança"
    (`#confianca`) · "Perguntas" (`#perguntas`), Jakarta 14/500.
  - Centro (≈200 px): `SiteLogo` 22 px, com `aria-label` "{nome}, início" (vai para `#inicio`).
  - Direita: "Entrar" (texto, `/entrar`) + pílula `ink` "Criar conta grátis" (`/criar-conta`).
- **768 a 1199 px:** pílula do logo à esquerda; à direita "Entrar" + "Criar conta grátis". Sem a pílula de links (os
  links estão no rodapé e a página é uma só).
- **375:** a 12 px do topo; pílula do logo (abaixo de 360 px, só o símbolo, com o nome em `sr-only`) + pílula "Entrar"
  + "Criar conta". Largura total até 343 px.
- "Entrar" e "Criar conta…" são `<a>` comuns (navegação inteira para o app). Com texto na caixa do chat (seção 4.11),
  os dois levam o texto junto (seção 11).

### 4.2 Herói (`#inicio`)

**Texto:**
- Sobrelinha (mono 12, maiúsculas via CSS, com um ponto `accent` de 6 px antes): "Assistente de IA para pequenas
  empresas"
- **H1** (o único): "A IA que aprende a sua empresa."
  - Em "aprende", um sublinhado pontilhado em `accent` (fundo com `radial-gradient`, parado; não anima).
- Sub: "Converse por texto ou áudio. {A nome} anota, lembra você na hora certa, lê suas notas fiscais e fica de olho no
  que importa. Quanto mais você usa, menos precisa explicar."
- Botão principal (pílula `ink`, 48 px): "Criar conta grátis" → `/criar-conta`.
- Botão secundário (pílula `paper`, anel 1 px `lineStrong`, 48 px): "Ver como funciona" → `#como-funciona`.
- Linha de confiança (mono 13, `muted`): "É uma IA, e diz isso · Pede o seu ok antes de algo sensível · Segue a LGPD"
- Legenda do palco (mono 12, `aria-hidden`, acompanha as formações; o passo ativo em `ink`, os outros em `muted`):
  "pontos soltos → sua empresa → tudo conectado → {nome}". Em 375, só o passo ativo: "2/4 · sua empresa".
- Controles do palco (pílulas redondas `paper` de 44 × 44, embaixo à direita, como as setas do Antimetal; dica no
  hover e no foco):
  - "Pausar animação" (⏸/▶, `aria-pressed`): o nome fica o mesmo e o estado vai no `aria-pressed` (o padrão dos
    botões de alternar); o ícone vira ▶ quando está pausado.
  - Depois do fim: "Ver de novo" (↺).
- Palco: `figure` com `role="img"` e o nome "Animação: pontos soltos formam uma pequena loja, depois uma rede de pontos
  conectados e, no fim, o rosto do robô {da nome}."
- Balão do robô (branco, Jakarta 15, digitado a 24 ms por letra quando o rosto se forma): "Oi! Eu sou {a nome}, uma IA."
- O rosto é um botão com `aria-label` "Ouvir outra frase {da nome}". Cada toque mostra a próxima frase; o balão vira
  `aria-live="polite"` só depois do primeiro toque. Frases, nesta ordem (`web/src/site/hero/phrases.ts`):
  1. "Você me conta uma vez, e eu anoto no Cérebro."
  2. "Quer um lembrete? É só pedir, do seu jeito."
  3. "Pode mandar áudio. Eu entendo português."
  4. "Antes de algo sensível, eu peço o seu ok."
  5. "Quer conversar de verdade? Comece por aqui." ("Comece por aqui" é um link para `#comecar`.)
  Depois da 5ª, volta à 1ª.

**Layout:**
- **1280:** duas colunas, centradas na altura em `min(100svh, 860px)` menos a navegação.
  - Texto nas colunas 1–6, alinhado à esquerda: sobrelinha → 20 → H1 em 2 linhas ("A IA que aprende / a sua
    empresa.") → 24 → sub (máx. 44ch) → 32 → botões lado a lado (vão 12) → 20 → linha de confiança.
  - Palco nas colunas 7–12: 560 × 520, sem caixa; uma linha tracejada embaixo dele; legenda embaixo à esquerda;
    controles embaixo à direita; balão em cima, à esquerda do rosto.
- **1024 a 1279:** as mesmas duas colunas, com o palco em 460 × 440.
- **768:** tudo centrado, um embaixo do outro; H1 60 px em 2 linhas; sub máx. 40ch; botões lado a lado; palco 704 × 380.
- **375:** centrado; H1 40/1.05; sub 17/1.55; botões em largura total, um embaixo do outro (48 px, vão 12); linha de
  confiança em 2 linhas; palco 343 × 300, com o topo visível na primeira tela de 375 × 812; balão embaixo do rosto
  (máx. 280 px), num espaço de 76 px reservado desde o começo (nada pula quando ele aparece).

Movimento: seção 5 (partículas) e seção 6 (robô).

### 4.3 01 · Por quê (`#por-que`)

- Rótulo "01 · POR QUÊ" e H2 `sr-only` "Por quê".
- **Manifesto** em Newsreader, `ink`, com capitular "T" em `accent`, 3 linhas de altura (2 em 375), dentro de quatro
  cantoneiras `lineStrong` (a referência 02 do Antimetal).
  - P1: "Tocar uma pequena empresa é lembrar de mil coisas ao mesmo tempo: o horário de quem vem amanhã, a conta que
    vence na sexta, a nota que o contador pediu, o preço que a cliente perguntou. Quase tudo isso mora na cabeça do
    dono, ou espalhado pelo celular."
  - P2: "{A nome} é uma IA feita para guardar isso com você. Você conta uma vez, por texto ou áudio, e {ela} anota no
    Cérebro da empresa, com a origem de cada informação."
  - P3: "{Ela} anota. {Ela} lembra. {Ela} lê as notas. E fica de olho. Quanto mais você usa, mais {ela} sabe do seu
    negócio, e menos você precisa explicar."
- **Gráfico "bola de neve"** (o desenho do pedido do Luiz):
  - Eixos pontilhados com marcas; rótulos mono "TEMPO DE USO" (x) e "O QUE {NOME} SABE DA EMPRESA" (y, girado).
  - Uma curva pontilhada que sobe e se desenha (`stroke-dashoffset`, 1,2 s, curva do app) quando 40% do gráfico está
    à vista. Seis etiquetas `paper` aparecem ao longo da curva, 120 ms uma depois da outra: "horários", "preços",
    "endereço", "formas de pagamento", "contas do mês", "jeito de falar".
  - Legenda (mono 12): "Ilustração, sem escala."
  - Com menos movimento: já desenhado, com as etiquetas.
  - O SVG é `aria-hidden`; a ideia está no P3.
- Layout: 1280, gráfico nas colunas 1–5 (altura 420) e texto nas 6–12. 768: texto, depois gráfico 704 × 280. 375:
  texto, depois gráfico 343 × 220.

### 4.4 02 · Para quem (`#para-quem`)

- Rótulo "02 · PARA QUEM". H2: "Para quem toca o negócio no dia a dia." Sub: "Salão, restaurante, delivery, clínica ou
  serviço: se você atende gente e cuida de tudo, {a nome} ajuda."
- **Três cartões de exemplo** (estáticos; só revelam ao entrar). Cartão `paper`, raio 20, 1 px `rule`, mono "EXEMPLO"
  no canto. Cabeçalho: avatar de 40 px + nome (Jakarta 600 15) + negócio (`muted` 13). Dentro, uma conversa branca com
  as classes do app (balão do dono, o olho do app de 28 px e o recibo):
  1. **Carla** · "salão de beleza". Balão: "me lembra de comprar esmalte na quinta de manhã". Recibo: "Lembrete marcado:
     comprar esmalte · qui., 12 nov, 9h".
  2. **Antônio** · "restaurante e delivery". Balão: "anota que no domingo o delivery vai até as 22h". Recibo: "Anotei no
     Cérebro: aos domingos, o delivery vai até as 22h".
  3. **Rafa** · "personal trainer". Balão de áudio 0:05 com a transcrição "me lembra de cobrar a mensalidade do Lucas
     dia 5" e a marca "por voz". Recibo: "Lembrete marcado: cobrar a mensalidade do Lucas · sáb., 5 dez, 9h".
- Nota (mono 12): "Pessoas e empresas fictícias. Os recibos seguem o formato do app."
- Layout: 1280, três colunas (conversa com 188 px de altura). 768 e 375: uma coluna (176 px).

### 4.5 03 · Como funciona (`#como-funciona`)

- Rótulo "03 · COMO FUNCIONA". H2: "Do seu jeito, por texto ou áudio." Sub: "Veja {a nome} trabalhando na tela do app. Os
  exemplos usam pessoas e empresas fictícias; o que está marcado como teste interno foi medido de verdade."
- **Três passos** (fileira; número em círculo mono, título Jakarta 600 17, texto 15 `muted`):
  1. "Conte" — "Escreva ou mande um áudio, em português do dia a dia."
  2. "{Ela} organiza" — "Vira lembrete, anotação no Cérebro ou nota guardada para o contador."
  3. "Você confere" — "Tudo vem com recibo e Desfazer. O que é sensível espera o seu ok."
- **Cinco capítulos**, todos na clínica da **Paula** (exemplo): a mesma empresa ficando mais conhecida a cada capítulo.
  Cada capítulo: porto do fio + rótulo mono ("1/5 · CONVERSA"), título (Newsreader), texto (Jakarta 17/1.6, máx.
  40ch), selo opcional (chip mono 12 em caixa alta, borda tracejada `lineStrong`) e a **moldura do app** com a cena
  (seção 9).
  - **1/5 · CONVERSA** — "Peça como pediria a alguém de confiança." / "Escreva do seu jeito, sem formulário. {A nome}
    entende o pedido, faz na hora o que é só seu, como anotar e marcar um lembrete, e mostra o recibo com Desfazer." /
    ficha de prova (link para `#numeros`, 44 px): "Teste interno: ~7 s do pedido aos recibos" / cena S1.
  - **2/5 · VOZ** — "Sem tempo de digitar? Mande um áudio." / "Grave entre um cliente e outro. {A nome} entende
    português, mostra o que entendeu e marca a mensagem como “por voz”. Se algo saiu diferente, é só tocar em Corrigir."
    / ficha de prova: "Teste interno: áudio de 7 s entendido certo" / cena S2.
  - **3/5 · CÉREBRO** — "Quanto mais você conta, mais {ela} sabe." / "Mande o link do seu site e, com o seu ok, {ela}
    lê. Cada informação vai para o Cérebro com a origem: do site, da conversa ou de uma nota. Você confere, corrige ou
    apaga quando quiser. O que {ela} ainda não sabe, {ela} pergunta." / cena S3.
  - **4/5 · NOTAS** — "As notas do mês, prontas para o contador." / "Mande o XML, a foto ou o PDF da nota. O XML de
    NF-e, NFC-e e NFS-e é lido na hora; foto e PDF, com IA. Você confere, e {a nome} monta o pacote com os arquivos e
    uma planilha." / selo "NOS PLANOS PRO E STUDIO" / cena S4.
  - **5/5 · DE OLHO** — "{A nome} fica de olho e te avisa." / "{Ela} confere a sua empresa e avisa numa lista curta,
    com uma ação por aviso: o lembrete na hora marcada, a conta a pagar, a proposta que espera o seu ok." / cena S5.
- **Layout:**
  - 1280: passos em três colunas (1–4, 5–8, 9–12). Cada capítulo é uma linha: texto nas colunas 1–5 (centrado na
    altura da moldura), moldura nas colunas 6–12 (640 × 560); 96 px entre capítulos. Texto sempre à esquerda (calma).
  - 768: passos em três colunas estreitas; capítulo = texto e, embaixo, a moldura 704 × 520.
  - 375: passos um embaixo do outro; capítulo = texto e moldura 343 × 520. A cena é a interface em tamanho real
    (15 px), não um print reduzido.

### 4.6 04 · Números (`#numeros`)

- Rótulo "04 · NÚMEROS". H2: "Resposta rápida. E a gente mostra como mediu." Sub: "Números dos nossos testes internos com
  a versão atual. Sem clientes inventados, sem estatística de marketing."
- **Cartões** (dados em `metrics.json`, regras na seção 10): cantoneiras, sem fundo; rótulo mono 12; valor em
  Newsreader 72/56/48; texto Jakarta 16; um mini gráfico; nota de rodapé mono 12.
  - "RESPOSTA" · "~7 s" · "Do pedido aos recibos: um lembrete marcado e o horário da clínica anotado, numa mensagem só."
    Gráfico: linha pontilhada de 0 a 10 s com as marcas "pedido" e "recibos"; a marca dos ~7 s desliza uma vez (600 ms).
    Nota: "Teste interno · 9 nov 2026 · plano Studio · 1 medição".
  - "ÁUDIO" · "0:07" · "Um áudio de 7 segundos, em português, transcrito certo." Gráfico: uma onda de pontos que vira uma
    linha de texto. Nota: "Teste interno · 9 nov 2026 · 1 áudio".
  - "NOTA EM XML" · "na hora" · "NF-e, NFC-e e NFS-e em XML são lidas direto do arquivo, sem esperar a IA. Foto e PDF
    passam pela IA." Gráfico: "</>" virando uma linha de tabela. Nota: "Como funciona: leitura direta do arquivo".
- Embaixo, um `details` nativo: resumo "Como medimos"; texto: "Medimos no nosso ambiente de teste, com a IA do plano
  Studio, em 9 de novembro de 2026: do envio da mensagem até os recibos aparecerem na tela do app. Foi uma medição de
  cada; o tempo muda com a internet e com o tamanho do pedido. Quando medirmos mais, atualizamos aqui."
- Os valores nunca "contam" a partir do zero.
- Layout: 1280, três colunas. 768, uma coluna com o valor à esquerda (200 px) e texto e gráfico à direita. 375, uma coluna.

### 4.7 05 · Conexões (`#conexoes`)

- Rótulo "05 · CONEXÕES". H2: "Tudo ligado ao mesmo Cérebro." Sub: "O que você conta, o seu site, seus áudios e suas
  notas viram uma coisa só: o Cérebro da sua empresa. Para ligar, basta colar o link do site, mandar um áudio ou enviar
  uma nota."
- **Diagrama do nexo** (o mesmo nexo do herói, agora com nomes):
  - Centro: o robô em miniatura (72 px, variante pontos) num anel tracejado.
  - Nós prontos (pílula `paper`: nome Jakarta 600 14 + mono 12 "PRONTO" com bolinha `green`):
    "Conversa · texto, do seu jeito" · "Áudio · entende português" · "Seu site · lido com o seu ok" ·
    "Notas fiscais · XML, foto e PDF (Pro)" · "Lembretes · avisam na hora, no app" · "No celular · instala como app".
  - Nós em breve (pílula tracejada, `muted`, mono "EM BREVE", sem bolinha): "WhatsApp Business" · "Pix e boleto" ·
    "Google Maps".
  - Ligações dos prontos: 1 px `ink` a 30%; um ponto de sinal de 3 px (`blue` ou `green`) vai do nó ao centro, em
    cascata, por **3 ciclos** quando o diagrama entra na tela e depois para. Passar o mouse numa pílula manda um sinal
    só dela (as pílulas não são controles, então não recebem foco). Ligações dos "em breve": 1 px tracejado
    `lineStrong`, sem sinal.
- Nota (mono 13): "Em breve quer dizer: ainda não funciona hoje."
- Os nós prontos usam ícones próprios. **Em aberto (seção 15):** as três pílulas "em breve" mostram hoje, em cinza, os
  símbolos oficiais do WhatsApp, do Pix e do Google Maps (pacote `simple-icons`, sem alteração), como a tela Conexões
  do app. O plano era só o nome em texto; tirar os símbolos é um lugar só, em
  `web/src/site/sections/conexoes/NexoDiagram.tsx`.
- Acessibilidade: o SVG das linhas é `aria-hidden`; as pílulas são duas listas ("Pronto hoje" e "Em breve", títulos
  `sr-only`).
- Layout: 1280, 1120 × 460 (prontos num arco à esquerda e em cima, "em breve" agrupados à direita). 768: 704 × 440. 375:
  vertical (rosto no topo, espinha tracejada descendo, linhas de pílulas: prontos, divisória mono "EM BREVE", tracejados).

### 4.8 06 · Confiança (`#confianca`)

- Rótulo "06 · CONFIANÇA". H2: "Uma IA que pergunta antes." Sub: "{A nome} só faz sem perguntar o que é seu e tem volta.
  O resto, {ela} prepara e espera o seu ok."
- **Cena S6** (seção 9) com quatro passos embaixo (linhas brancas do Runner: círculo numerado e chip mono de status),
  que avançam com a cena:
  1. "Entendi o pedido" [✓]
  2. "Preparei o cartão" [✓]
  3. "Esperando o seu ok" [Esperando]
  4. "Recibo, com Desfazer" [Depois do ok]
- **Seis pontos** (H3 Jakarta 600 16, texto 15 `muted`, grade 2 × 3 com linhas de 1 px):
  - "É uma IA, e diz isso." — "Nunca se passa por pessoa. Se alguém perguntar, {a nome} responde que é uma IA."
  - "Pergunta antes do que é sensível." — "Dado de pagamento, apagar uma informação ou algo que você não disse com essas
    palavras vira um cartão. Você decide."
  - "Tudo tem recibo." — "O que {a nome} fez aparece na conversa, com Desfazer, e fica no Histórico."
  - "Texto de fora não dá ordens." — "Um site, uma nota fiscal ou a mensagem de alguém são lidos como informação, nunca
    como pedido."
  - "Não mexe no seu dinheiro." — "{A nome} lembra das contas, mas não paga nem transfere nada."
  - "Seus dados, do seu jeito." — "Seguimos a LGPD. Em Privacidade e segurança, você baixa ou apaga seus dados quando
    quiser."
- Layout: 1280, cena e passos nas colunas 1–6, pontos nas 7–12 (2 × 3). 768: cena inteira, pontos em 2 colunas. 375:
  uma coluna.

### 4.9 07 · Planos (`#planos`)

- Rótulo "07 · PLANOS". H2: "Comece grátis. Cresça quando quiser." Sub: "Preços por mês, em reais. No anual, 2 meses
  grátis. Quando a assinatura abrir, quem assinar primeiro fica com o preço de fundador por 12 meses."
- Linha acima dos cartões (mono 12): "Em todos os planos: conversa por texto e áudio · lembretes · Cérebro · avisos ·
  app no celular"
- **Cartão:** `paper`, raio 20, 28 de respiro. Nome do plano em mono maiúsculo; preço em Newsreader 56; "/mês" Jakarta
  15 `muted`; linha do anual Jakarta 13 `muted`; frase Jakarta 15; uma linha de 1 px; lista em Jakarta 15 com "✓"
  `ink`. Itens "Em breve:" ganham um círculo tracejado no lugar do ✓ e texto `muted`.
  - **GRÁTIS** · "R$ 0" · "Para conhecer {a nome}" · "30 pedidos à {nome} por mês" · "Cérebro montado a partir do seu
    site" · "Avisos: {a nome} fica de olho e te conta o que importa" · "Conversas de exemplo, para ver como vai ser o
    atendimento" · botão `ink` "Criar conta grátis".
  - **PRO** · "R$ 97" "/mês" · "ou R$ 970 por ano (2 meses grátis)" · "{A nome} cuidando da sua empresa" · "Tudo do
    Grátis" · "300 pedidos à {nome} por mês" · "Leitura de notas fiscais e pacote para o contador" · "Em breve:
    WhatsApp Business, com 400 atendimentos por mês" · "Em breve: pagamentos com boletos, Pix e assinaturas" · "Em breve:
    rotinas automáticas de cobranças, lembretes e confirmações" · status mono "ASSINATURA EM BREVE" · botão secundário
    "Começar no Grátis".
  - **STUDIO** · "R$ 197" "/mês" · "ou R$ 1.970 por ano (2 meses grátis)" · "Para aparecer mais nas redes" · "Tudo do
    Pro" · "600 pedidos à {nome} por mês" · "Em breve: WhatsApp Business, com 800 atendimentos por mês" · "Criar: 20
    carrosséis por mês, com legenda e hashtags prontas para postar" · "Capricho máximo: a IA mais capaz em até 5 deles"
    · "ASSINATURA EM BREVE" · "Começar no Grátis".
- Nota (mono 13): "A assinatura do Pro e do Studio pelo app chega em breve. Hoje, todo mundo começa no Grátis."
- Nenhum cartão em destaque (os extras pagos ainda são quase todos "em breve": destacar venderia mais do que há).
- Números (preços, pedidos, atendimentos, carrosséis, "assinatura aberta") vêm de `plans.json`, gerado de
  `app/services/business/plans.py` e `quota.py` (anexo A.3.8). Os limites de "uso justo" (notas, áudio, leituras do
  site) não aparecem como número, como no app. Quando `subscriptionOpen` virar `true`, os botões pagos viram
  "Assinar o Pro" / "Assinar o Studio" (ainda sem rota: fica para quando a assinatura existir).
- Layout: 1280, três colunas iguais. 768 e 375, uma coluna (máx. 560 em 768).

### 4.10 08 · Perguntas (`#perguntas`)

- Rótulo "08 · PERGUNTAS". H2: "Antes de começar". Sub à direita (Newsreader 20 `muted`): "Respostas curtas para as
  dúvidas mais comuns."
- Acordeão com `details`/`summary` nativos (`name="faq"`), sem JavaScript: pergunta em Newsreader 22 (19 em 375), "+"/"−"
  mono à direita, resposta Jakarta 16 (máx. 70ch); linhas de 1 px entre as perguntas; a primeira aberta; `summary`
  com no mínimo 56 px.
  1. "{A nome} é uma pessoa?" — "Não. {A nome} é uma inteligência artificial e diz isso sempre que perguntam. As
     decisões importantes continuam com você."
  2. "Preciso entender de tecnologia?" — "Não. Você conversa por texto ou áudio, como numa troca de mensagens. Não tem
     planilha nem configuração para montar."
  3. "O que {a nome} faz sem perguntar?" — "Só o que é seu e tem volta: anotar no Cérebro, marcar um lembrete ou uma
     conta a pagar com o que você disse. Tudo aparece com recibo e Desfazer. Dado de pagamento, apagar uma informação e
     o que você não disse com essas palavras viram um cartão, e você decide."
  4. "E se {ela} entender errado?" — "Toque em Corrigir ou em Desfazer no recibo. Você também pode responder “não foi
     isso”, e {ela} ajusta."
  5. "Funciona no WhatsApp?" — "Ainda não. O atendimento pelo WhatsApp Business está em breve. Hoje você conversa com
     {a nome} pelo app, no celular ou no computador."
  6. "{A nome} cobra os meus clientes?" — "Ainda não. Cobranças por Pix e boleto estão em breve, e cada uma vai esperar
     o seu ok. Dinheiro, {a nome} não move."
  7. (`id="instalar"` no conteúdo) "Tem aplicativo para o celular?" — "Tem. Abra o site no celular e escolha “Instalar
     app” ou “Adicionar à tela de início” no menu do navegador. Ele abre como um app, sem passar pela loja."
  8. "Meus dados ficam seguros?" — "Seguimos a LGPD. Em Privacidade e segurança, você baixa ou apaga seus dados quando
     quiser."
  9. "Quanto custa?" — "Você começa grátis. O Pro custa R$ 97 por mês e o Studio, R$ 197. A assinatura pelo app chega em
     breve."
- Um link para `#instalar` abre o item 7 (um script pequeno põe `open`; sem script, a página rola até ele).

### 4.11 09 · Começar (`#comecar`) — o chat

- Rótulo "09 · COMEÇAR". O **robô** (variante pontos) acima do H2: 112 px em 1280 e 768, 88 px em 375. O fio chega na
  antena dele (seção 7).
- H2 (centrado): "Por onde começamos?"
- Sub: "Escreva o que você precisa. Quando você criar sua conta grátis, {a nome} começa a conversa daí."
- **Bandeja** (Zaro): `paper`, raio 32, respiro 8, em volta da caixa no formato do `PromptBox` do app:
  - Caixa branca, raio 28, `shadow-float`, anel 1 px `lineStrong` a 35%, foco com anel 2 px `blueText`.
  - `textarea` de 16 px (o iPhone não dá zoom), cresce com o texto até 200 px, `maxLength` 1000, rótulo `sr-only` "O
    que você precisa?". 3 linhas em 1280, 2 em 375.
  - Dicas que trocam a cada 3,5 s (só a partir de 768; paradas em 375, com menos movimento e depois do foco): "Me lembre
    de pagar o freelancer na sexta…" · "Anote que fechamos no feriado…" · "Leia meu site e monte o Cérebro…"
  - Fileira de baixo, dentro da caixa: à esquerda, botão de texto "Outra ideia" (ícone de embaralhar) que põe a próxima
    sugestão; à direita, contador mono 12 a partir de 800 letras ("812/1000") e o botão de enviar (círculo `ink` de 44
    px com seta para cima, `aria-label` "Continuar para criar a conta").
- **Sugestões** (grupo com rótulo `sr-only` "Sugestões"; pílulas de 44 px, `paper` + linha). Tocar põe o texto completo
  na caixa e foca; nunca envia:
  - "Lembrar de pagar o freelancer" → "Me lembre de pagar o freelancer sexta às 9h"
  - "Anotar nosso horário" → "Anote nosso horário: de segunda a sexta, das 8h às 18h"
  - "Ler meu site" → "Leia o site da minha empresa e aprenda o que a gente faz"
  - "Organizar as notas do mês" → "Quero organizar as notas fiscais do mês para o contador"
- **Botões:** `ink` "Criar conta grátis" (`/criar-conta`) + pílula clara "Entrar" (`/entrar`; era um link de texto
  no plano, virou pílula para ter os 44 px). Com texto na caixa, os dois levam o texto (seção 11) e aparece a dica
  mono "Seu texto vai junto." Qualquer link da página com `data-handoff` (os da navegação também) leva o texto.
- Microtexto (mono 13 `muted`): "Nada do que você escrever aqui vai para a IA antes do cadastro. O texto fica só neste
  navegador até lá."
- Enviar vazio: região `role="status"` diz "Escreva um pedido ou escolha uma sugestão." e o foco volta para a caixa.
- O robô reage: foco ou digitação → `listening` (a luz da antena pulsa a cada tecla); passar o mouse ou focar uma
  sugestão → olha para ela; enviar → `done` enquanto a página navega (com menos movimento, navega na hora). Ele acorda
  quando o fio chega na antena (o evento `site:fio-chegou` no `#comecar`, a partir de 1024 px) ou, sem o fio, quando
  metade da seção está à vista.
- Layout: coluna centrada, máx. 720 em 1280 e 640 em 768. Em 375, largura total, botões um embaixo do outro, sugestões
  quebrando linha.

### 4.12 Rodapé

- Fundo `canvasDeep` e linha de 1 px em cima.
- Chamada: Newsreader 36/28 "Sua empresa, de olho em tudo." + botão `ink` "Criar conta grátis" (à direita em 1280,
  embaixo em 375).
- Colunas (títulos mono 12 `muted`, links Jakarta 14, cada link com 44 px de altura):
  - "PRODUTO": Como funciona · Conexões · Segurança · Planos · Perguntas.
  - "CONTA": Entrar · Criar conta grátis · Instalar no celular (`#instalar`).
  - "LEGAL" (só quando `BRAND.legal` tiver os endereços): Política de privacidade · Termos de uso.
- Linha final (mono 12): "© 2026 {nome}. Feito no Brasil." e "{A nome} é uma IA e pode errar." Com o CNPJ, entra a
  razão social e o número.
- **Marca pontilhada gigante** com `BRAND.name`: Jakarta 800, tamanho pelo número de letras do nome
  (`brandMarkSize()` em `sections/footer/links.ts`: `clamp(64px, <90 / (letras × 0,66)>vw, 360px)`; "Mira" dá
  `clamp(64px, 34.1vw, 360px)`, que em 1280 px ocupa uns 55% da largura por causa do teto), preenchida de pontos
  (`background: radial-gradient(#0B1530 1.3px, transparent 1.6px) 0 0 / 7px 7px; background-clip: text; color:
  transparent`), `aria-hidden`, cortada embaixo. Funciona com qualquer nome; sem canvas e sem imagem.
- Layout: 375, duas colunas de links; 768, três; 1280, três colunas + a chamada em cima da marca.

### 4.13 Robô flutuante (fase 2, depois do resto)

- O robô cheio de 52 px no canto de baixo à direita (16 px + área segura). Aparece quando o herói sai da tela e some
  enquanto `#comecar` está à vista. `aria-label` "Falar com {a nome}"; dica a partir de 768. Clique: rola até `#comecar`
  e foca a caixa. Os olhos seguem o ponteiro. O rodapé ganha um respiro embaixo para nada ficar coberto no fim da
  rolagem.
- **Hoje:** não feito. `web/src/site/enhance/launcher.ts` é um esqueleto vazio e nenhum elemento da página usa
  `data-enhance="launcher"`, então nada dele carrega.

---

## 5. Herói: storyboard das partículas

### 5.1 Desenho e cartaz

- Módulo TypeScript sem biblioteca (sem three.js), carregado **depois da primeira pintura**: `load` →
  `requestIdleCallback(init, { timeout: 1500 })`, só se o herói está à vista, o movimento é permitido e o
  `saveData` está desligado.
- Corrente de quedas: **WebGL2**, depois **WebGL1** (os mesmos shaders GLSL ES 1.00 rodam nos dois) com `GL_POINTS`
  (pontos redondos no fragment shader) → **Canvas 2D** (sprites de ponto pré-desenhados, viram `ImageBitmap`, com
  `drawImage`) → **SVG parado**. `data-engine="webgl|canvas2d|static"` no palco (gancho dos testes).
- **Abaixo de 768 px, Canvas 2D direto** (`EngineOptions.prefer`), a 30 quadros por segundo: abrir o contexto WebGL
  travava a página 135–250 ms no celular do teste. O WebGL pede `failIfMajorPerformanceCaveat` (sem GPU de verdade,
  como no Chrome sem cabeça do Lighthouse, cai no Canvas 2D), `antialias: false` e `powerPreference: 'low-power'`, e
  compila os shaders com `KHR_parallel_shader_compile` quando há.
- Para não pesar no carregamento: o motor nasce numa folga do navegador; os planos de cada transformação são montados
  antes, em fatias pequenas na folga (um teste confere que são iguais aos montados na hora); o motor não lê o layout a
  cada quadro (o tamanho vem de um `ResizeObserver`); e o controlador do robô (o rosto em SVG) só carrega quando a
  loja aparece (passo 2), longe do carregamento da página.
- `devicePixelRatio` limitado a 2 (1,5 no aparelho fraco).
- A transformação roda na GPU, ponto a ponto. Atributos: `aFrom`, `aTo`, `aDelay`, `aSeed`, `aColor`, `aSize`.
  Uniforms: `uProgress`, `uTime`, `uPointer`, `uResolution`, `uDpr`. Posição: `mix(from, to, ease(clamp((t − delay) /
  (1 − maxDelay))))`, com uma curvinha perpendicular (`±0,15 · sin(π·e)`), o flutuar e o empurrão do ponteiro. A CPU
  só atualiza uniforms; um `drawArrays(POINTS)` por quadro.
- **Cartaz:** o HTML do servidor já traz um SVG da formação F1 com 1 a cada 4 pontos (≈140), num `<path>` por classe de
  cor (`circlesPath` de `geometry.ts`: menos nós na página). Sai do mesmo gerador com semente (`mulberry32(20261109)`),
  então o canvas aparece por cima (300 ms) exatamente no mesmo lugar e só ganha densidade.

### 5.2 Partículas

- Quantidade: 1400 no computador, 900 no tablet, 520 no celular. Metade com `deviceMemory < 4`,
  `hardwareConcurrency < 4` ou `saveData`. O Canvas 2D vai até 600 (360 no celular). Se a mediana do quadro passar de
  22 ms em 45 quadros, desenha um ponto sim, um não (as formações são estratificadas: com menos pontos, o desenho
  continua inteiro).
- Cada ponto tem uma classe de cor que o acompanha em todas as formações:

| Classe | Parte | Tamanho (px CSS) |
|---|---|---|
| tinta `ink` | 72%, alfa 0,55–0,95 | raio 1,4–2,2 |
| azul `blue` | 14% | raio 2,0 |
| verde `green` | 12% | raio 2,0 |
| destaque `accent` | 2% (no mínimo 2 pontos) | raio 2,6 |

- Profundidade z ∈ [0, 1] só na F1: tamanho × (0,8 + 0,4z), alfa × (0,6 + 0,4z). Nas outras formações, o tamanho é o
  da forma (contornos nítidos). Mistura alfa normal (o aditivo some no fundo claro).
- **A bolinha de destaque conta a história:** é uma poeira laranja na F1, a lâmpada da loja na F2, o miolo do nexo na
  F3 e a luz da antena do robô na F4. "A luz da sua empresa" vira a luz de quem cuida dela.

### 5.3 Formações (unidades do quadro 120 × 120 de `geometry.ts`)

Todas as formações usam o mesmo quadro do robô, encaixado no palco por `fitToStage()` (folga de 7%). A poeira da F1 se
espalha pelo palco inteiro (em 768 o palco é largo).

- **F1 · pontos soltos.** Um aglomerado como o do Antimetal: 3 nuvens gaussianas (σ = 0,10 · menor lado; o 0,18 do
  plano virava uma bola chapada ocupando o palco) um pouco à
  direita do centro, centros em (52, 54), (70, 62) e (60, 74), mais 15% de poeira espalhada. Flutua ±3 px com ruído
  suave de 6–10 s; o conjunto gira 0,02 rad/s.
- **F2 · sua empresa** (uma fachada de comércio de bairro, de frente), numa grade de pontos de 6 px (5 no celular):
  - Chão: y 100, de x 6 a 114 (tinta a 0,45).
  - Fachada: paredes em x 16 e x 104, de y 26 a y 100; cornija em y 26, de x 12 a 108.
  - Placa: retângulo 30→90 × 32→44, com duas linhas curtas de "letreiro" (y 36,5 de x 38 a 74; y 40 de x 42 a 66).
  - Toldo: 10→110 × 50→60, listras de 8 unidades alternando azul e tinta, borda de baixo em meias-luas de raio 4 a cada
    8 unidades.
  - Vitrine: 24→58 × 66→88, com cruz (x 41 e y 77).
  - Porta: 70→92 × 66→100; plaquinha verde "ABERTO" em 73→89 × 72→77.
  - Lâmpada da porta em (88, 86): a bolinha de destaque.
  - Vasos de planta (verde): nuvenzinhas em (22, 96), (60, 96) e (96, 94).
- **F3 · tudo conectado (o nexo):**
  - Centro em (60, 60), raio 8, azul e verde, com o miolo `accent` (raio 2,5).
  - 8 satélites (raio ≈ 2,5–3,5): (18, 36) (36, 28) (88, 30) (106, 42) (108, 78) (84, 92) (30, 90) (12, 70).
  - Ligações pontilhadas (tinta 0,35, um ponto a cada 3 unidades): o centro com cada satélite, mais 4 na borda:
    (18,36)–(36,28), (88,30)–(106,42), (108,78)–(84,92), (30,90)–(12,70).
  - O satélite (12, 70) é o "em breve": poucos pontos, alfa 0,35.
  - Nomes (a partir de 768, pílulas `paper` em HTML por cima, `aria-hidden`, aparecem 80 ms um depois do outro):
    centro "Sua empresa"; (36,28) "Conversa"; (88,30) "Áudio"; (106,42) "Seu site"; (108,78) "Notas fiscais"; (30,90)
    "Lembretes"; (12,70) "WhatsApp · em breve" (tracejada).
- **F4 · o rosto:** exatamente `ROBOT_PARTS` de `geometry.ts` (seção 6). Os discos dos olhos são preenchidos com
  `discGrid` (azul e verde); contorno, orelhas, haste e boca em tinta; a ponta da antena com os pontos de destaque.

**Mapeamento** (para os pontos varrerem em vez de se cruzarem): por classe de cor, ordene origens e alvos pelo ângulo
em volta do centro do palco (depois pelo raio) e ligue i → i, com 30% de trocas aleatórias com semente, sempre entre
pontos vizinhos (nenhum ponto cruza o palco inteiro). A lâmpada da loja tem raio 1,35. Alvos sobrando
são subamostrados por igual; faltando, são repetidos (pontos empilhados parecem um só). Os alvos são gerados uma vez
(≈2 ms).

### 5.4 Linha do tempo (toca uma vez e para; ≈12 s)

| Passo | Tempo | O que acontece | Legenda |
|---|---|---|---|
| P1 | 0–1,8 s | Aglomerado vivo (flutua e foge do ponteiro). O canvas surge por cima do cartaz em 300 ms. | "pontos soltos" |
| M1 | 1,8–3,4 s | Aglomerado → loja. Curva `(.65,0,.35,1)`; atraso de 0–450 ms pelo y do alvo, do chão para cima (a loja se constrói). | |
| P2 | 3,4–5,6 s | Pausa. Em +0,4 s a lâmpada acende (400 ms); um brilho corre pelo toldo (600 ms). | "sua empresa" |
| M2 | 5,6–7,1 s | Loja → nexo; atraso de 0–350 ms pela distância do centro (do centro para fora). As ligações se desenham ponto a ponto, do centro para fora (500 ms). | |
| P3 | 7,1–9,5 s | Pausa. Três sinais correm satélite → centro (900 ms cada, 300 ms entre eles); o centro respira 1 → 1,15 → 1; os nomes aparecem (≥ 768). | "tudo conectado" |
| M3 | 9,5–11,1 s | Nexo → rosto, por partes: contorno pelo ângulo, no sentido horário a partir das 12 h (0–300 ms), orelhas e haste (350), olhos (450), boca (600) e, por último, o miolo de destaque sobe e vira a luz da antena (700). Nomes somem. | |
| P4 | 11,1 s | +0,3 s: troca de 350 ms para o `RobotFace` em SVG (mesma geometria); o canvas para e devolve a GPU (`WEBGL_lose_context`). +0,6 s: **piscadela** (o olho esquerdo vira arco por 400 ms; o direito fica igual ao logo). +0,9 s: o balão digita "Oi! Eu sou {a nome}, uma IA." com a boca falando. Depois, repouso. | "{nome}" |

### 5.5 Ponteiro, toque, rolagem, pausa

- **Ponteiro:** pontos a até 72 px são empurrados até 9 px e voltam com mola (~300 ms); 40% da força durante as
  transformações; na F2, no máximo 4 px (a loja continua legível).
- **Toque:** cada `pointerdown` manda um anel (raio 0 → 160 px em 500 ms, 6 px). Depois da troca para o SVG, o
  ponteiro e o toque movem os olhos do robô.
- **Rolagem:** sem parallax e sem prender a rolagem. Se a pessoa passar de 40% do herói antes do P4, a sequência pula
  para o rosto (600 ms) e para. `IntersectionObserver` pausa abaixo de 1% de visibilidade e retoma na volta;
  `visibilitychange` pausa em aba escondida.
- **Pausar animação** congela o quadro (WCAG 2.2.2). **Ver de novo** recomeça do P1 e cria o contexto de novo. Depois
  do rosto, Pausar também para o robô: o controlador não tem pausa, então o realce o desliga e liga de novo com menos
  movimento (sem piscar nem olhar), e volta ao normal ao continuar.
- No celular, os olhos não seguem o toque (o controlador ignora toque de propósito): cada toque faz o robô dar uma
  olhada (`glance()`) para o ponto tocado.
- **Segunda visita na mesma aba** (`sessionStorage` "site:intro" = "1"): o rosto aparece direto, sem canvas, com "Ver
  de novo" disponível.

### 5.6 Versão parada (menos movimento, sem JS, sem canvas)

- Escolhida no CSS do HTML do servidor (`@media (prefers-reduced-motion: reduce)`), sem piscar a tela.
- Sem canvas: o palco mostra o rosto final parado (pupilas em repouso, para cima e para a direita como no logo; sem
  piscar; sem seguir).
- Embaixo, um ministoryboard: quatro miniaturas de pontos de 64 × 44 (pontos → loja → nexo → rosto) ligadas por setas
  finas, com as mesmas legendas.
- O botão do rosto continua trocando as frases, sem digitação.
- Sem JavaScript (com movimento permitido): o cartaz da F1 e a legenda; o resto da página funciona igual.

---

## 6. O robô

O robô é feito dos pontos do herói, e os olhos são o olho do logo (o mesmo desenho do `MiraOrb` do app): o mascote, o
logo e o avatar do app são uma família. Ele deixa de se chamar "Íris" em público: é a própria persona, `{nome}`.

### 6.1 Geometria (`web/src/components/robot/geometry.ts`, viewBox 0 0 120 120)

| Parte | Números |
|---|---|
| Cabeça | superelipse n = 4, centro (60, 70), raios 46 × 40 (x 14–106, y 30–110); **48 pontos** de raio 1,9, tinta a 0,9, igualmente espaçados pelo contorno (passo ≈ 6,29), a partir do topo no sentido horário (`headDots`) |
| Respiro entre pontos | 2,49 entre as bordas, igual em todo o robô (`DOT_GAP`) |
| Orelhas | 3 pontos de cada lado, raio 1,6, tinta a 0,6, em x ≈ 8 e 112, y ≈ 64,3 / 70 / 75,7 |
| Antena | haste: pontos de raio 1,6 em (60, 24,01) e (60, 18,32), tinta a 0,75; ponta (luz de status) em (60, 10,83), raio 3,4, `accent` |
| Olhos | centros (43, 66) e (77, 66); disco raio 12,5 com o degradê do `MiraOrb` (`#38BDF8` 0, `#2563EB` .42, `#14B8A6` .75, `#10B981` 1); anel branco raio 7,6, traço 2,6; pupila branca raio 3,2 em repouso a (+1,6, −1,4) do centro; miolo `#1D4ED8` raio 1 a (−1,1, −1,1) da pupila |
| Olhar | a pupila anda até 2,5 do centro do olho (nunca encosta no anel, cuja borda interna está em 6,3); `pupilOffset()` |
| Boca | sorriso `M51 90 Q60 97 69 90`, tinta, traço 3, pontas redondas |
| Pescoço | (60, 110): de onde sai o fio do nexo |
| Caixa | x 6,41–113,59, y 7,43–111,9 (`ROBOT_BOUNDS`) |

`ROBOT_PARTS` lista as partes na ordem do "acordar"; o `RobotFace` desenha exatamente essas partes, e o sampler das
partículas usa as mesmas posições (discos preenchidos com `discGrid`, boca amostrada a cada 1,5 unidade). Os 48 pontos
da cabeça vão num `<path>` só (`circlesPath`).

### 6.2 Variantes

- **Pontos** (64 px ou mais: herói, chat, centro do nexo): como acima.
- **No app, hoje:** o `MiraOrb` desenha o robô (mesma API de antes). O botão flutuante do app é um círculo branco de
  52 px no celular e 56 px no computador, com o robô cheio de 42/46 px dentro; o cabeçalho do painel tem o robô de
  32 px. Só esses dois estão "vivos" (piscam e seguem o mouse, prop `alive`); os avatares das conversas são desenhos
  parados. Ao trocar de tela, o robô do botão dá uma olhada para o conteúdo novo e volta.
- **Cheia** (menos de 64 px: botão e painel do app, robô flutuante do site): a cabeça (`HEAD_PATH`) com o degradê do logo
  (`#2563EB` → `#14B8A6` → `#10B981`, na diagonal); olhos = anel branco raio 8,6 (traço 3,6) + pupila branca raio 3,9
  + miolo `#1D4ED8`; boca branca traço 4; haste tinta de 3,6 e luz `accent` raio 5,2; orelhas como retângulos
  arredondados `#1D4ED8`. É o logo com dois olhos (`SOLID` em `geometry.ts`).

### 6.3 Estados

`state` = os 7 estados do app (`IrisState`) + `speaking`; `wink` e `blink` são gestos.

| Estado | Boca | Olhos | Antena e extras |
|---|---|---|---|
| `idle` | sorriso | piscam; seguem o ponteiro | luz parada |
| `listening` (foco ou digitação no chat) | "o" pequeno (raio 3,2, traço 2,6) | pupilas no centro, × 1,2, olhando a caixa | a luz pulsa 1 → 1,35 (900 ms) a cada tecla |
| `thinking` | reta | pupilas × 0,85, a 1,5 do centro do olho, em cima à direita, girando em raio 1 a cada 2,4 s (nunca passam de `pupilTravel`) | luz a 40%; "…" mono à direita da cabeça (`aria-hidden`) |
| `speaking` | elipse rx 7 com ry pulando entre 1 e 4,5 a cada 90–160 ms, junto com as letras do balão | piscam a cada palavra longa | termina no sorriso |
| `acting` | sorriso | apertados (escala y 0,7) | um arco azul de 2 px (28% do contorno) corre em volta da cabeça, 1,2 s por volta |
| `done` | sorriso largo | arcos "^ ^" (`EYE_ARC`, traço 2,8) | luz `green` por 600 ms, depois `idle` |
| `error` | leve tristeza | traços retos | rosto a 75% e em cinza (`grayscale(.7)`); luz `lineStrong`; o texto ao lado diz "Não consegui agora. Tento de novo?" |
| `attention` | sorriso | normais | um anel sai da luz (1 → 2,4 em 1,2 s; com 1,6 ele mal saía da luz), uma vez |

Como ficou no código (`web/src/components/robot/look.ts`, a tabela pura que o servidor e o controlador usam):
`setState('attention')` não solta o anel sozinho (chame `attention()`); o "…" do `thinking` é desenhado como três
pontos no SVG, em cima à direita, só na variante pontos; e o `done` volta sozinho ao `idle` depois de 600 ms
(`doneMs`; o `MiraOrb` do app passa `null`, porque o `AppLayout` já cuida do tempo).

### 6.4 Olhar, piscar, falar

- **Olhar:** `pupilOffset(olho, alvo)` em unidades do robô (o controlador converte o ponteiro de px para unidades pela
  caixa do SVG); suavização criticamente amortecida (meia-vida ~90 ms) em `requestAnimationFrame`, só enquanto o
  ponteiro se mexe e por 400 ms depois. Sem ponteiro por 3 s, ou em tela de toque: uma olhada sozinha a cada 5–9 s (o
  botão principal, as sugestões, em volta) e volta.
- **Piscar:** a cada 3,5–7 s ao acaso, 15% de chance de piscar duas vezes; os olhos achatam até `BLINK_SCALE_Y` (0,08)
  em volta do centro: fecha 70 ms, segura 40, abre 110. Para em aba escondida.
- **Piscadela:** o olho esquerdo vira `EYE_ARC` por 400 ms (ao acordar no herói e quando o fio acende a antena no chat).
- **Falar:** o balão digita (24 ms por letra; +120 ms depois de pontuação) e a boca fica em `speaking`.

### 6.5 Acessibilidade e movimento

- O SVG é sempre `aria-hidden`; o sentido está em texto (o nome do botão do rosto, o balão, as regiões `status`).
- Com menos movimento: sem seguir, sem piscar, sem laços; troca de estado instantânea.
- Como botão (herói): foco de 2 px `blueText`, afastado 4 px, raio 32.

---

## 7. O fio do nexo

O "motion graphics conectando tudo" do pedido: um fio pontilhado que nasce no pescoço do robô do herói, desce pela
página passando por cada seção e acende a antena do robô do chat.

- **Visual:** pontos de 1,5 px a cada 6 px (`stroke-dasharray: 0 6`, pontas redondas). Apagado: `dashed`. Aceso:
  `blue`. A ponta acesa tem um ponto de 5 px `blue` com um halo suave.
- **Portos:** anel de 8 px (1 px `lineStrong`) no começo do rótulo de cada seção e de cada capítulo do 03. Acende
  (preenche de `blue`, 200 ms) quando o topo da seção passa de 70% da altura da tela (ganchos: `[data-port=<id>]` e
  `[data-port=como-funciona-<capítulo>]`, acesos com `is-lit` no porto ou num ancestral). Os rótulos ficam acima do
  fio, para os pontos nunca riscarem o texto. Os observadores do fio só começam na primeira rolagem (nada disso pesa no
  carregamento).
- **1024 px ou mais:** o fio é a linha tracejada da margem esquerda (20 px à esquerda do conteúdo), um segmento por
  seção (`::before` da seção, de cima a baixo). O porto fica sobre a linha, e a linha tracejada do rótulo se estende
  até ele: cada seção "pendura" no fio.
  - **Ramo do herói:** aparece junto com o rosto do robô e vai do pescoço até a linha tracejada embaixo do palco,
    desce pelo vão entre o texto e o palco, corre pela base do herói e chega ao fio (nunca cruza o texto do herói;
    conferido em 1024 e 1280, com e sem movimento). O pescoço fica exposto como `[data-hero="neck"]` e
    `--hero-neck-y`. Acende conforme o herói sai da tela.
  - **Ramo do chat:** no porto do 09, o fio sai para a direita pela linha tracejada do topo do `#comecar` até o centro e
    desce até a ponta da antena. Quando acende inteiro (a seção ≥ 50% à vista), a luz da antena faz o pulso de
    `attention` e o robô dá a piscadela: acordou.
- **Abaixo de 1024 px:** sem a linha contínua. Cada seção começa com um trecho pontilhado de 48 px descendo até o porto
  (alinhado ao começo do rótulo). No herói, um trecho curto sai do pescoço até a base do palco; no chat, a luz da
  antena pulsa quando a seção entra.
- **Como anda:** onde houver `animation-timeline: view()`, o aceso de cada segmento é contínuo (`scaleY` de 0 a 1 em
  `animation-range: cover 50vh cover calc(100% - 50vh)`, ou seja, acompanha o meio da tela). Sem suporte, um
  `IntersectionObserver` acende por seção (classe `is-lit`).
- **Com menos movimento:** tudo aceso e parado; sem pulso.
- Tudo `aria-hidden` e `pointer-events: none`. O fio não liga as cenas: cada cena começa sozinha quando fica ≥ 55% à
  vista (seção 9).

---

## 8. Avatares (pessoas fictícias)

- Retratos geométricos chapados: sem contorno, sem foto, sem rosto realista. Partes: círculo de fundo, oval do rosto,
  forma do cabelo, ombros, dois pontos de 1,6 px nos olhos e um sorrisinho (traço 1,2 a 70%).
- Paleta — fundos: areia `#E9DCCB`, sálvia `#D8E3D3`, céu `#D9E4F2`, argila `#E7D6CC`, lavanda `#E3DDEF`; pele:
  `#F1D3B5`, `#D9A77C`, `#A86F4C`, `#6B4532`; cabelo: `#1F1A17`, `#3B2A20`, `#6B4A2E`, `#9A9590`; roupa: `#5E5D56`,
  `#2F5D50`, `#34507A`, `#8A5A44`.
- Tamanhos: 24 no cabeçalho das molduras, 28 nas conversas, 40 nos cartões.
- Elenco (`web/src/site/data/personas.ts`), sempre com "exemplo" por perto:
  - **Paula** · clínica · fundo sálvia, coque escuro, pele 2.
  - **Carla** · salão de beleza · fundo lavanda, cabelo cacheado, pele 3.
  - **Antônio** · restaurante e delivery · fundo areia, cabelo curto grisalho e bigode, pele 1.
  - **Rafa** · personal trainer · fundo céu, cabelo curto, pele 4.
- Desenhados em SVG e postos como `<img alt="">` com a imagem em data-URI (`web/src/site/avatars/`; menos nós no DOM e
  menos bytes que o SVG em linha), sempre com o nome em texto ao lado. O lado de {nome} nas conversas usa o robô: uma
  cópia leve e parada feita de `geometry.ts` (`mock/RobotAvatar.tsx`) e o `MiraOrb` do app só quando {ela} está
  pensando ou agindo.

---

## 9. Cenas simuladas (o app em ação)

### 9.1 Fidelidade

- As cenas são réplicas em `web/src/site/mock/` com as classes e as frases do app (um teste, `mock/scripts.test.ts`,
  confere cada texto e cada data das cenas com as funções do app e com o código do app e do servidor, lido como
  texto: se a frase do app mudar, o teste falha de propósito, para o site não ficar mentindo):
  - Balão do dono: `ml-auto max-w-[85%] rounded-3xl rounded-br-lg bg-slate-100 px-4 py-2.5 text-[15px]`.
  - Linha de {nome}: `MiraOrb` 28 + `text-[15px] leading-relaxed text-slate-800`.
  - Recibo: `Check` 16 `text-emerald-700` + `font-medium text-emerald-700`; "Desfazer" e "Corrigir" em `mira-blue`.
  - Cartão de aprovação: `rounded-2xl bg-white shadow-soft ring-1 ring-black/10` com `border-l-4 border-mira-blue
    bg-mira-blue/5`.
  - Painel de avisos: `rounded-3xl bg-white/90 p-3 shadow-float ring-1 ring-black/5`.
  - Pensando: `MiraOrb` em `thinking` + "Pensando a fundo…".
- Pode importar `MiraOrb`. **Nunca** importe `ChatThread`, `ActionCard`, `NoticeFeed`, `PromptBox` ou páginas: elas
  puxam o store e a API.
- O tempo correndo nunca aparece dentro da interface do app (o app só mostra o tempo depois de 8 s): a barra de tempo
  é uma anotação do site, embaixo da moldura.

### 9.2 Moldura e mecânica comum

- `figure` com a moldura (raio 28, `shadow-float`, fundo `appBg`) e a legenda `figcaption` embaixo.
- Barra de cima da moldura (44 px, dentro): nome da tela ("Conversa", "Cérebro", "Notas de novembro", "Início") em
  Jakarta 600 14; à direita, avatar de 24 + "Paula · clínica" (some em 375) + chip mono "EXEMPLO".
- Alturas fixas (560 / 520 / 520; no celular, 520 em vez dos 480 do plano, para a S1 caber) e a conversa presa
  embaixo: tocar a cena não mexe a página (CLS zero).
- Um executor de linha do tempo por cena (`mock/timeline.ts`, relógio injetável, puro e testável) e o gancho
  `mock/useScene.ts` (estado final no servidor, toca a 55% à vista, pausa fora da tela e em aba escondida, uma cena
  tocando por vez).
- Digitação: 32 ms por letra ± 12 (com semente), +120 ms depois de pontuação. Entrada de balão: opacidade + y 8 → 0,
  250 ms, curva do app.
- Ponteiro fantasma (`aria-hidden`): círculo de 14 px, tinta a 20% com anel de 1,5 px; desliza 600 ms e aperta (escala
  0,96 por 120 ms). No celular, um anel de toque.
- **Quando toca:** a cena toca uma vez quando fica ≥ 55% à vista, pausa fora da tela e termina com o botão "Ver de
  novo" (↺, 44 px, na legenda). O servidor desenha a cena no **estado final** (sem JS, SEO, menos movimento). Ao
  hidratar, se a cena está fora da tela, ela volta ao começo e espera; se já está à vista, fica no final.
- **Acessibilidade:** a réplica é DOM de verdade (uma lista de mensagens, com "Paula (exemplo):" e "{nome}:" em
  `sr-only`); o que ainda não apareceu fica `hidden`; a camada da digitação é `aria-hidden`. Botões que o ponteiro
  fantasma aperta ficam inativos durante a cena. No fim, **uma interação real** por cena, com "(exemplo)" no nome
  acessível, só com estado local (nada vai para servidor), e uma região `role="status"` por cena que fala só o que a
  pessoa fez (nunca a reprodução automática nem o ponteiro fantasma). O "Desfazer (exemplo)" usa `blueText` (5,7:1;
  com o azul do app dava 4,42:1 no axe).
- Cenas que repetem uma medição (S1, S2) mostram, na legenda, a barra de tempo em segundos reais com o chip "2×"
  enquanto toca.

### 9.3 S1 · Conversa (teste real)

| Tempo | Evento |
|---|---|
| 0 | Conversa vazia; dica da caixa "Escreva para {a nome}…" |
| 0,3 s | A dona digita "me lembra de pagar a conta de luz dia 20 às 10h e anota que a clínica abre de segunda a sexta, das 8h às 18h" |
| 3,9 s | Aperta enviar; o balão sobe |
| 4,2 s | "Pensando a fundo…" enquanto a barra de tempo vai de 0 a 7 s em 2× (3,5 s) |
| 7,7 s | {nome}: "Pronto! Marquei o lembrete e anotei o horário da clínica. No dia 20, às 10h, eu te aviso aqui no app." |
| 8,0 s | Recibo "Lembrete marcado: pagar a conta de luz · sex., 20 nov, 10h" [Desfazer] |
| 8,3 s | Recibo "Anotei no Cérebro: a clínica abre de segunda a sexta, das 8h às 18h" [Corrigir] [Desfazer] |
| fim | Barra de tempo para em "~7 s · teste interno" |

- Interação: "Desfazer (exemplo)" no lembrete → a linha vira "Lembrete desfeito: pagar a conta de luz".
- Legenda: "Simulação de um teste interno de 9 nov 2026. O recibo do lembrete e o tempo são do teste; o horário da
  clínica é um exemplo."

### 9.4 S2 · Voz

| Tempo | Evento |
|---|---|
| 0 | O botão do microfone brilha uma vez |
| 0,4 s | Barra de gravação: ponto verde, "Gravando áudio", 0:00 → 0:07 em 2×, ondas de pontos azuis |
| 4,0 s | "Entendendo o áudio…" (600 ms) |
| 4,6 s | Balão "me lembra de pagar o freelancer sexta às 9h, são 350 reais" + "por voz · Corrigir" |
| 5,0 s | Pensando por 1 s, sem tempo na tela |
| 6,0 s | {nome}: "Marquei! Na sexta, às 9h, eu te lembro de pagar o freelancer." + recibo "Conta a pagar marcada: pagar o freelancer · R$ 350,00 · sex., 13 nov, 9h" [Desfazer] |

- Interação: "Corrigir (exemplo)" → o texto volta para a caixa, selecionado, com a frase do app "Confira o que eu
  entendi e envie quando estiver certo."
- Legenda: "O áudio de 7 s entendido certo é do teste interno de 9 nov 2026; a frase é um exemplo." (Dita numa segunda,
  9/11: "sexta" é 13/11.)

### 9.5 S3 · Cérebro (a bola de neve)

| Tempo | Evento |
|---|---|
| 0 | Balão "Leia meu site: seusite.com.br" (texto, não é link) |
| 0,6 s | {nome}: "Posso ler o site e montar o Cérebro da empresa?" + cartão "Ler o site e montar o Cérebro" / "seusite.com.br" / "Eu só leio o site, não mudo nada nele." / [Pode fazer] [Agora não] |
| 2,0 s | O ponteiro fantasma aperta "Pode fazer" → olho do app `acting` 22 + "Lendo seu site…" |
| 3,6 s | Recibo "Li o site e guardei 5 informações novas no Cérebro · seusite.com.br" + "Ver no Cérebro" |
| 4,4 s | A moldura desliza (250 ms) para a tela do Cérebro; as linhas entram com 60 ms entre elas, e o número de cada camada sobe junto |

- Tela do Cérebro:
  - Linha de lacuna: "Ainda não sei o horário de sábado." [Me contar]
  - Camada "Identidade" (ícone de prédio, fundo `blue-50`), "4 informações":
    - "Atendemos de segunda a sexta, das 8h às 18h." — "Você me contou no chat · 9 nov"
    - "Fisioterapia, pilates e RPG." — "Do seu site · 9 nov"
    - "Atendimento com hora marcada." — "Do seu site · 9 nov"
    - "Rua das Palmeiras, 120, Centro." — "Do seu site · 9 nov"
  - Camada "Financeiro" (fundo âmbar), "2 informações":
    - "Aceitamos Pix e cartão em até 3x." — "Do seu site · 9 nov"
    - "Avaliação inicial: R$ 120,00." — "Do seu site · 9 nov"
- Interação: "Me contar (exemplo)" → aparece "No app, isso abre o Cérebro para você me ensinar."
- Legenda: "Exemplo do app. Paula, a clínica e o site são fictícios."

### 9.6 S4 · Notas (fluxo real: lendo → confira → guardar)

| Tempo | Evento |
|---|---|
| 0 | Cartão "Notas de novembro" (‹ ›), resumo "1 guardada · R$ 212,40", linha "Papelaria Exemplo / 3 nov · NFC-e 77 / R$ 212,40" |
| 0,4 s | Chip "nota.xml" cai na tela → folha "Confira a nota": "Distribuidora Exemplo Ltda · NF-e 4521 · 12 nov · R$ 842,50", chip mono do site "XML · LIDO NA HORA", [Guardar para o contador] [Não guardar] |
| 1,6 s | Aperta "Guardar para o contador" → "Nota guardada" → linha nova; resumo "2 guardadas · R$ 1.054,90" |
| 2,6 s | Chip de foto → "Lendo sua nota…" (1,4 s), chip "FOTO · LIDA COM IA" → "Confira a nota": "Gráfica Exemplo · NFS-e 118 · 10 nov · R$ 230,00", um campo com o selo âmbar "Confira" |
| 4,6 s | Aperta "Está certo" no campo marcado (o passo real do app) e depois "Guardar para o contador" → resumo "3 guardadas · R$ 1.284,90" |
| 5,8 s | Botão "Baixar para o contador" fica pronto |

- Interação: "Baixar para o contador (exemplo)" → "Montando o pacote…" (600 ms) → chip "Pacote do contador · 3 notas
  + planilha (exemplo)". Nada é baixado. O nome do arquivo nunca aparece (o app ainda usa "mira-notas-…", seção 15).
- Nenhum CNPJ na tela. A barra de cima mantém o selo "NOS PLANOS PRO E STUDIO".
- Legenda: "Exemplo do app. As empresas das notas são fictícias."

### 9.7 S5 · De olho (sexta, 13 nov)

- Réplica do painel de avisos: "{A nome} está de olho" com "verifiquei agora".
- Avisos (entram com 80 ms entre eles; os textos são os do código):
  - **Conta a pagar** · "Pagar o freelancer" · "Você me pediu para lembrar hoje às 9h. R$ 350,00." · [Feito] (`ink`)
    [Adiar]
  - **Atenção** · "Uma proposta está esperando você" · "Na conversa “Horário de sábado”, sugeri “Anotar o horário de
    sábado” e estou esperando o seu ok." · [Ver proposta]
- A cena espera a pessoa: "Feito", "Adiar" e "Ver proposta" funcionam (com "(exemplo)" no nome). Sem toque por 6 s
  com a cena à vista, o ponteiro fantasma aperta "Feito" (com menos movimento, nunca) → a linha sai (x 24, 200 ms) →
  aparece "Feito: “Pagar o freelancer”."
- "Adiar (exemplo)" abre "Em 1 hora" · "Amanhã às 9h" · "Segunda às 9h" → "Pronto! Te lembro de “Pagar o freelancer”
  amanhã às 9h." (os horários exatos saem das funções do app).
- Legenda: "Exemplo do app. Os avisos seguem o formato do app."

### 9.8 S6 · Confiança

- Cartão N2 (o do app): "Anotar em Financeiro?" / “Chave Pix: pix@exemplo.com.br” / "Confira antes. Depois de
  anotado, vale como informação sua e pode aparecer nas respostas para clientes." / [Anotar] [Agora não].
- Os passos avançam: 1 ✓, 2 ✓, 3 "Esperando".
- Interação (real, sem ponteiro fantasma: a cena espera a pessoa): "Anotar (exemplo)" → "Salvando…" (400 ms) → recibo
  "Anotei no Cérebro: Chave Pix: pix@exemplo.com.br" [Corrigir] [Desfazer] → passos 3 ✓ e 4 ✓. "Agora não (exemplo)"
  → o cartão fica com o título apagado e "Descartado", e o passo 4 vira "Nada foi anotado".
- Se ninguém tocar em 6 s com a cena à vista, o ponteiro fantasma aperta "Anotar" (com menos movimento, não aperta).
- Legenda: "Exemplo do app. Dados de pagamento sempre esperam o seu ok."

---

## 10. Números reais, mostrados com honestidade

- **Uma fonte:** `web/src/site/data/metrics.json` (versão 1). Cada número:

```json
{
  "id": "resposta",
  "kind": "medicao",
  "label": "Resposta",
  "display": "~7 s",
  "value": 7,
  "unit": "s",
  "approx": true,
  "description": "Do pedido aos recibos: um lembrete marcado e o horário da clínica anotado, numa mensagem só.",
  "measuredOn": "2026-11-09",
  "plan": "studio",
  "samples": 1,
  "sampleLabel": { "one": "medição", "other": "medições" },
  "method": "Cronometrado no app, do envio da mensagem até os recibos aparecerem, com a IA ligada",
  "source": "manual"
}
```

- `kind`: `medicao` (precisa de `measuredOn`, `samples` ≥ 1 e `method`) ou `fato` (como funciona: só `method`, sem data
  nem amostras).
- Regras de exibição (`web/src/site/data/metrics.ts`, pronto e testado):
  - Tempo de resposta com poucas medições é aproximado (`approx: true`), e aproximado começa com "~". A duração do
    áudio ("0:07") é exata: é o tamanho do áudio do teste, não um tempo de resposta.
  - Nunca "média" com menos de 10 amostras; nunca arredondar para baixo; nada de "x vezes mais rápido", porcentagem,
    disponibilidade ou número de clientes.
  - A nota mostra sempre data, plano e amostras: "Teste interno · 9 nov 2026 · plano Studio · 1 medição".
  - Número que falta ou não passa nas regras: o cartão some (nada de valor fixo no código).
- Cenas que repetem medições dizem "Simulação", mostram segundos reais e a velocidade "2×", e a legenda diz o que é
  exemplo.
- As seções leem os números por `web/src/site/metrics.ts` (cartões, fichas de prova, legendas das cenas e o "Como
  medimos"), em cima de `data/metrics.ts`: nenhum número fixo no código; um número que falta tira o cartão, a ficha, a
  barra de tempo e a palavra "teste".
- Medir mais: `python scripts/site_metrics.py latency --database-url …` (ou a variável `DATABASE_URL`) lê só a tabela
  `ai_usage` (latência das chamadas interativas com resultado "ok", nunca conteúdo) e imprime quantidade, mediana e p90
  para revisar à mão; quem atualiza os números do site é uma pessoa. Rodar contra o banco de verdade é com o Luiz, com o
  consentimento dele. Detalhes no anexo A.3.8.

---

## 11. Do chat para o cadastro (a passagem)

- **Nenhuma chamada de IA e nenhuma requisição** ao enviar. O texto nunca vai na URL.
- Enviar = Enter (Shift+Enter quebra linha), o botão de enviar, ou "Criar conta grátis" / "Entrar" com texto na caixa.
- `savePendingPrompt(texto)` (`web/src/site/handoff.ts`): limpa (tira espaços nas pontas e caracteres de controle,
  mantém quebras de linha, no máximo 2 seguidas), corta em 1000 caracteres e grava em `sessionStorage` na chave
  `site:prompt` o JSON `{ "v": 1, "text": "…", "at": "<ISO>" }`. Tudo em try/catch: se o armazenamento falhar, navega
  do mesmo jeito.
- Depois, navegação inteira para `/criar-conta` ou `/entrar`.
- A caixa não tem `name` e o formulário não tem `action` nem `method`: sem JavaScript, o navegador nunca manda o texto
  na URL (os botões continuam funcionando como links comuns, sem o texto).
- No app, depois do cadastro ou do login: `takePendingPrompt()` lê **uma vez**, **apaga antes de enviar** (recarregar
  não manda de novo), ignora se tiver mais de 30 minutos ou outra versão, e começa uma conversa nova pelo mesmo caminho
  do `start()` do `ChatThread` (`/chat/<id>`). O texto é entrada de visitante: segue o caminho normal de mensagem do dono
  e é mostrado só como texto. A decisão (conversa nova ou Início) é tomada uma vez só
  (`web/src/lib/siteHandoff.ts`), para o `StrictMode` e a animação de saída não mandarem duas vezes.
- A tela de cadastro mostra, quando houver, "Seu pedido: “…” — começamos por ele." (`peekPendingPrompt()`, sem
  consumir; até 140 caracteres).
- Opcional (só CSS): `@view-transition { navigation: auto; }` nas duas páginas, para a troca site → app ser suave.

---

## 12. Acessibilidade

- `lang="pt-BR"`; um H1; um H2 por seção; H3 para capítulos, cartões e pontos. Pontos de referência: `header`/`nav`
  ("Principal"), `main#conteudo`, `footer`; link "Pular para o conteúdo".
- Foco visível: 2 px `blueText`, afastado 2 px (4 px no rosto do robô). Alvos de 44 px em tudo (navegação, sugestões,
  controles, `summary`, links do rodapé com `min-h-11`).
- Links no meio do texto sublinhados.
- Contraste da seção 2.2 (teste automático dos tokens).
- Menos movimento: versão parada de tudo; o herói tem Pausar e Ver de novo (WCAG 2.2.2).
- Cenas: réplica em DOM de verdade, uma região `status` por cena, botões "(exemplo)", ponteiro fantasma `aria-hidden`.
- O balão do robô só vira região viva depois de um toque. O canvas fica dentro do `figure` com `role="img"` e nome.
- Nada de rolagem lateral: decorações que vazam usam `overflow-x: clip` no próprio invólucro; nada usa `100vw`.
- Viewport sem `user-scalable=no`.
- **Metas:** 0 violações do axe (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`, `best-practice`) em 375 × 812,
  768 × 1024 e 1280 × 800; Lighthouse acessibilidade 100.

---

## 13. Desempenho

### 13.1 Como a página carrega

- HTML pronto no build (React no servidor) com o CSS do site **embutido** num `<style>` (a CSP permite estilo em linha)
  e os preloads das duas fontes principais.
- **No navegador, React só nas cenas.** O herói, o fio, as revelações, o diagrama do nexo e o chat são HTML do servidor
  + scripts pequenos sem React (os "realces"). As cenas (03 e 06) são ilhas React hidratadas quando chegam a uma tela
  de distância. O Lighthouse não rola a página: o React nem chega a carregar no teste.
- O motor de partículas é um pedaço separado, baixado no `requestIdleCallback` depois do `load`.
- Nada aleatório ou com hora no render (geradores com semente, textos fixos): o HTML do servidor e o do navegador batem.

### 13.2 Orçamentos (gzip)

| Item | Teto | Medido no build final (09/11/2026) |
|---|---|---|
| HTML (sem o CSS) | 25 KB | **32,2 KB** em gzip, acima do teto; 22,0 KB em brotli, que é o que o servidor manda a quem aceita (todos os navegadores atuais) |
| CSS embutido (Tailwind só do site) | 12 KB | 12,1 KB (10,0 KB em brotli) |
| JS inicial (o cliente do site) | 15 KB | 2,7 KB (`site-*.js` 1,8 + `preload-helper` 0,9) |
| Herói e robô (preguiçosos) | — | `heroClient` 3,8 KB + `robotController` 5,4 KB + `geometry` 2,3 KB |
| Motor de partículas (preguiçoso) | 10 KB | **13,8 KB**, acima do teto (WebGL e Canvas 2D no mesmo pedaço; separar o Canvas 2D pouparia ~1,2 KB e tiraria o `createEngine` síncrono) |
| Cenas (preguiçosas; React e motion vêm dos pedaços compartilhados com o app) | 35 KB | ≈ 22,4 KB só do site (`Chapters` 6,8 + `S6Confianca` 2,0 + `ui` 12,9 + `hydrate` 0,7), mais o `MiraOrb` 4,1 que o app também usa |
| Fontes | ≈ 64,5 KB | igual: Jakarta 27,3 e Newsreader 22,5 com preload; Plex Mono 14,7 sem |
| Imagens rasterizadas | nenhuma | nenhuma (avatares e robô são SVG) |
| Nós no DOM | até 1500 | 1441 elementos no HTML do servidor |

Valores em gzip nível 9, medidos no `dist/site.html` e em `dist/assets` do build (o script está no relatório da
integração). Nenhum arquivo do build passa de 500 kB (o maior é o React, 224 kB sem compressão). Dois tetos ficam
estourados de propósito por enquanto: o HTML (as cinco cenas e a S6 vêm desenhadas no estado final, para quem não roda
JavaScript e para o SEO) e o motor; nenhum dos dois derruba a nota do Lighthouse no celular.

- **Lighthouse no celular:** desempenho ≥ 90 (alvo 95), LCP = o H1, ≤ 2,2 s; TBT ≤ 150 ms (alvo < 50); CLS ≤ 0,02.
  Acessibilidade, boas práticas e SEO: 100. No computador, tudo ≥ 95.

### 13.3 Regras do canvas

Começa depois da primeira pintura; pausa fora da tela e em aba escondida; quantidade de pontos conforme o aparelho;
DPR até 2; WebGL → Canvas 2D → SVG; devolve a GPU depois da troca para o SVG; nenhuma tarefa acima de 50 ms (shaders
com `KHR_parallel_shader_compile` quando houver).

### 13.4 Estabilidade

Tamanhos reservados em tudo (palco, molduras, nexo, gráficos com `aspect-ratio` ou altura fixa);
`content-visibility: auto` com `contain-intrinsic-size` abaixo da dobra (antes de um pulo para uma âncora, a classe
`cv-full` no `html` faz a página inteira se desenhar, senão o pulo terminava uns 2.000 px fora; `settleAnchors()` em
`main.ts`); fontes com fallback métrico (Georgia a 94,92%, largura do H1 a 0,1% da Newsreader; Arial a 103,68% para
a Jakarta); navegação de altura fixa.

---

## 14. SEO

- `title`: "{nome} · a IA que aprende a sua empresa"
- `description`: "Converse por texto ou áudio: {a nome} anota, lembra, lê notas fiscais e fica de olho na sua empresa.
  Uma IA que pede o seu ok. Comece grátis."
- `canonical`, `og:url` e `og:image` só quando `BRAND.siteUrl` existir (o domínio ainda não está decidido); `og:title`,
  `og:description`, `og:locale` `pt_BR` e `twitter:card` `summary` desde já.
- JSON-LD `SoftwareApplication` (`applicationCategory` "BusinessApplication", `operatingSystem` "Web", ofertas em BRL de
  0, 97 e 197 vindas de `plans.json`; sem nota nem avaliação). É bloco de dados (`application/ld+json`), que a CSP não
  executa.
- `robots.txt` continua liberando `/` e bloqueando `/api/`. O mapa do site entra junto com o domínio.

---

## 15. Em aberto (para o Luiz e para a equipe)

1. **Nome.** O site ainda mostra o marcador "Mira" (`BRAND.name`). `docs/PROXIMOS_PASSOS_LUIZ.md` registra **Luvela**
   (feminino: "a Luvela") como decidido em 09/11. Confirmado, a troca no site é uma linha: `name: 'Luvela'` em
   `web/src/site/brand.ts` (artigo e pronome já são "a" e "ela"; o manifesto do PWA também lê daí). O app, não: ele
   ainda escreve "Mira" no `web/index.html` (título e metas), no `APP_NAME` de `web/src/config.ts`, no "Oi! Eu sou a
   Mira." da tela de entrar, nos títulos das abas ("Início · Mira"), nos avisos ("A Mira está de olho"), no ZIP do
   contador ("mira-notas-…") e nos textos do servidor e da IA. Até a troca do app, quem se cadastrar pelo site com o
   nome novo cai num app que se chama Mira: as duas trocas devem sair juntas.
2. **H1.** Recomendado (e no ar): "A IA que aprende a sua empresa." Alternativas: "Conte uma vez. {Ela} não esquece." e
   "Sua empresa, de olho em tudo."
3. **Publicar quando?** O site vai junto com o app. Publicar para o público só com a política de privacidade e os
   termos (a LGPD pede a política antes do lançamento; o texto precisa do Luiz) e, de preferência, depois do CNPJ. O
   rodapé já mostra a coluna "LEGAL" sozinho quando `BRAND.legal.privacyUrl` e `termsUrl` tiverem os endereços.
4. **Condições do "~7 s".** Confirmar que o teste de 09/11 foi no plano Studio e registrar o método no `metrics.json`
   (está como "cronometrado no app, do envio aos recibos").
5. **Símbolos de terceiros no "em breve".** As pílulas "em breve" do 05 · Conexões mostram, em cinza, os símbolos do
   WhatsApp, do Pix e do Google Maps (como a tela Conexões do app). O plano dizia "só o nome em texto". Manter ou tirar
   (um lugar só, `sections/conexoes/NexoDiagram.tsx`)?
6. **Textos para aprovar.** Todo o texto do site está nas seções 4 e 9 (e no código, em `web/src/site/sections/**` e
   `web/src/site/mock/**`). Os que mais pedem o olho do Luiz: o H1 e o sub do herói, as frases do robô, o manifesto do
   01, as perguntas do 08 e a linha de baixo do rodapé ("{A nome} é uma IA e pode errar.").
7. **A bola de neve, quando ligar.** O plano de evolução da IA (`docs/MIRA_IA_EVOLUCAO.md`) tem três jeitos de ficar
   mais inteligente: a noite que organiza o Cérebro, o aviso das segundas com o que aprendeu e a rede de ramos (somas
   entre empresas, sem dado de nenhuma). Hoje só a fundação está pronta, então o site fala só do Cérebro de cada
   empresa. Cada um tem uma chave em `web/src/site/data/features.ts` (todas `false`) e uma frase pronta:
   - noite → no fim do P3 do 01 e no texto do capítulo 3/5: "Toda noite, {ela} organiza o Cérebro da sua empresa. De
     manhã, você confere e decide.";
   - semana → no capítulo 5/5: "Toda segunda, {ela} conta o que aprendeu sobre a sua empresa na semana.";
   - rede → no 06 Confiança, como sétimo ponto: "Cada empresa nova já começa sabendo o básico do seu ramo, sem usar
     dado de nenhuma outra empresa."
   Quem liga a chave é a frente de evolução da IA, com o Luiz, no dia em que a função valer para os clientes.
8. **Domínio.** Com o domínio no ar, preencher `BRAND.siteUrl` (canonical, Open Graph, `sitemap.xml` e a linha dele no
   `robots.txt`, que o build já grava sozinho) e gerar a imagem de 1200 × 630 a partir do SVG do robô.
9. **Assinatura.** Enquanto `subscriptionOpen` for falso, os planos pagos dizem "Começar no Grátis".
10. **Fase 2.** O robô flutuante (seção 4.13), a transição de página (`@view-transition`) e a imagem do Open Graph.

## 16. O que a construção mudou e a verificação final (09/11/2026)

**Mudanças em relação ao plano** (todas já estão no texto das seções acima):
- Herói: aglomerado da F1 mais fechado (σ 0,10); palco de 460 × 440 entre 1024 e 1279 px; "Pausar animação" fica com
  o mesmo nome e usa `aria-pressed`; as trocas do mapeamento são entre vizinhos; abaixo de 768 px o motor é Canvas 2D a
  30 quadros por segundo; os planos das transformações são montados antes, na folga; o controlador do robô carrega no
  passo 2; depois do rosto, Pausar também para o robô; no celular, cada toque faz o robô olhar para o ponto tocado.
- Robô: o anel de `attention` vai até 2,4×; `attention()` é chamado à parte; o "…" do `thinking` são três pontos no
  SVG; o `done` volta sozinho ao repouso em 600 ms; a API ganhou `glance`, `pulse`, `setLevel` e `state` (A.3.2). No
  app, o `MiraOrb` desenha o robô (seção 6.2).
- Navegação e rolagem: um desconto só (`scroll-padding-top`), `content-visibility: auto` abaixo da dobra e a página
  inteira se desenhando antes de um pulo para âncora (`cv-full`).
- Fio do nexo: o ramo do herói aparece com o rosto e corre pelo vão e pela base do herói; o ramo do chat avisa o robô
  com o evento `site:fio-chegou`; os observadores começam na primeira rolagem.
- Cenas: moram em `web/src/site/mock/`; a S5 espera a pessoa (o ponteiro fantasma só aperta "Feito" depois de 6 s); a
  S4 tem o "Está certo" do app; a moldura do celular tem 520 px; o "Desfazer (exemplo)" usa `blueText`.
- Conexões: o sinal sai só com o mouse em cima; as pílulas "em breve" mostram os símbolos em cinza (decisão do Luiz,
  seção 15). Chat: "Entrar" virou pílula.
- App: `/entrar`, `/criar-conta` e `/inicio` na rota "pega-tudo"; apagar a conta também volta para o site.
- PWA e servidor: o `/` do service worker é uma função própria (não o `NetworkOnly` do Workbox), `directoryIndex: null`
  e a lista do precache sai do grafo do build; o servidor entrega as cópias `.br` e `.gz` de todo o build.
- Integração: os esqueletos sem uso saíram (A.2); o teste de troca de tela do app (`AppLayout.fixes.test.tsx`) passou
  a preparar antes as telas sob demanda que abre, porque falhava com a máquina carregada; o `axe-core` (que o
  `sections.test.tsx` usa) virou dependência declarada, na versão que já estava instalada (4.14.0).

**Verificação final** (build de 09/11/2026, máquina de desenvolvimento, Chrome instalado):
- `npm run lint` e os três `tsc` (app, node, e2e): limpos.
- Vitest: 115 arquivos e 1308 testes passando (numa primeira rodada, um teste do app que dependia do tempo falhou
  com a máquina carregada; foi consertado, veja acima).
- Build (`tsc -b` + `vite build`, com a pré-renderização): passa; nenhum arquivo acima de 500 kB; tamanhos na seção
  13.2.
- `npm run e2e`: 107 de 107 (cadastro, acessibilidade, fluxos e os 8 testes do site), nenhum erro no console, aviso
  do React ou 5xx. `npm run e2e:a11y`: 91 de 91. Nas duas, 90 varreduras do axe com 0 violações e 0 problemas de
  layout; 15 delas são do site (topo, página inteira, rosto com frase, Tab e versão parada, em 375, 768 e 1280 px).
- Página inteira no Chrome, rolando até o fim em 375 e 1280 px, com e sem menos movimento: nenhum erro no console,
  nenhuma rolagem lateral; motor `canvas2d` em 375, `webgl` em 1280 e `static` com menos movimento.
- Lighthouse no `/` sem sessão: `npm run lighthouse` deu **100 / 100 / 100 / 100** no celular e no computador
  (desempenho, acessibilidade, boas práticas, SEO); duas rodadas a mais deram 93 e 99 no celular e 100 e 94 no
  computador, sempre com 100 nas outras três. No computador, a nota depende de quanto o Chrome leva para abrir o
  contexto WebGL (uma tarefa de 60 a 250 ms nesta máquina).
- Lighthouse nas telas do app, comparado com a medição antes do site (09/11, manhã): Entrar 89 no celular (era 72–75)
  e 99 no computador (98); Início 66 e 83 no celular (era 48 e 80; as notas baixas das duas medições vêm do mesmo
  deslocamento do cartão "Seu uso este mês", que não mudou nesta obra) e 96 no computador (96–98); Chat 81 e 98 (75–79
  e 96); Cérebro 70 e 80 no celular (77) e 97 no computador (95–99). Acessibilidade, boas práticas e SEO: 100 em todas,
  como antes. Nesta máquina, carregada por outra frente ao mesmo tempo, o Lighthouse às vezes não grava o carregamento
  (`NO_NAVSTART`); as rodadas que falharam assim foram repetidas.
- Backend (com o banco de guarda e as chaves vazias): `test_web_build_site.py`, `test_site_data.py`,
  `test_web_delivery.py`, `test_security_headers_and_docs.py`, `test_session_cookie_and_origin.py`,
  `test_fix_security_web_build.py` e `test_fix_security_docker.py`: 194 passaram.

---

# Anexo técnico

## A.1 Arquitetura

### A.1.1 Build e pré-renderização

- Uma entrada nova do Vite: `web/site.html` (com `<!--site-head-->` e `<!--site-body-->`, o link do `site.css` e uma
  regra em `<noscript>` que esconde `[data-js-only]`) e o cliente em `web/src/site/main.ts`, sem React.
  `rollupOptions.input = { index: 'index.html', site: 'site.html' }`: o app e o site compartilham os pedaços `react` e
  `motion` (quem se cadastra já tem tudo em cache).
- **Um `vite build` só faz tudo** (o `npm run build`, o Dockerfile e a suíte e2e continuam com um comando): um plugin
  do Vite no `closeBundle` carrega `web/src/site/entry-server.tsx` (por `ssrLoadModule` num servidor Vite em modo
  middleware, ou por um build SSR em pasta temporária), chama `render()`, embute o CSS do site, põe os preloads das
  fontes (do manifesto do build) e grava `dist/site.html` final. Respeita `--outDir` (a suíte e2e builda numa pasta
  temporária). O plugin é `web/vite-plugin-site.ts` (as partes puras, testadas, em `web/src/site/prerender.ts`): carrega
  por `ssrLoadModule` num servidor auxiliar com `optimizeDeps: { noDiscovery: true }` (senão o scanner de dependências
  tropeça no `virtual:pwa-register` do app); **falha o build** se o render quebrar, se faltar o `<main>` ou se um `id`
  se repetir; grava as cópias `.br` e `.gz` de tudo o que é texto (o servidor entrega a menor); e grava o `sitemap.xml`
  e a linha dele no `robots.txt` só quando `BRAND.siteUrl` existir. Em `npm run dev`, `/site.html` mostra a página
  renderizada na hora, com o CSS e os realces do Vite.
- Tailwind do site: `web/tailwind.site.config.js` (reaproveita o `theme.extend` do app e soma os tokens de `brand.ts`
  como cores `site-*`, as famílias `font-serif`/`font-sans`/`font-mono` e as animações `animate-site-pulse`,
  `animate-site-ring` e `animate-site-reveal`; `content` só com `src/site/**`, `src/components/robot/**`,
  `src/components/MiraOrb.tsx` e `src/components/VoiceMark.tsx`, sem os testes). **Se uma cena passar a importar outro
  componente do app, ele entra nessa lista**, senão as classes dele faltam no CSS do site. O `site.css` começa com
  `@config "../../tailwind.site.config.js";`. O `tailwind.config.js` do app ignora `src/site/**`. O site **não**
  importa o `index.css` do app (as regras de `#root` quebrariam a página).
- Fontes novas (versão exata): `@fontsource/newsreader@5.3.0` e `@fontsource/ibm-plex-mono@5.3.0`. A Plex Mono ganha um
  `@font-face` próprio com `font-display: optional`.
- Os arquivos que só o site usa saem do grafo do build (o plugin anota tudo o que se alcança a partir do `site.html` e
  não do `index.html`) e ficam fora do precache do service worker do app (`manifestTransforms`), além do `site.html` e
  das fontes `newsreader-*` e `ibm-plex-mono-*` (`globIgnores`). Quem usa só o app não baixa nada do site.

### A.1.2 Ilhas e realces

- **Realces** (sem React): elementos com `data-enhance="hero|fio|reveal|nexo|chat|faq|launcher"`. `main.ts` importa o
  módulo de cada um sob demanda e chama `enhance(raiz, ctx)`, que devolve a limpeza. `ctx = { motion: 'full' |
  'reduced', tier: 'high' | 'mid' | 'low', saveData: boolean }` (`enhance/prefs.ts`, que lê a largura por
  `matchMedia`, nunca `innerWidth`). Quando cada um liga (`SCHEDULE` em `main.ts`): `hero`, `fio` e `launcher` depois do
  `load`, na folga do navegador (`requestIdleCallback`, até 1,5 s); `reveal`, `nexo`, `chat` e `faq` quando a raiz chega
  a meia tela (`NEAR_MARGIN = '50% 0px'`), ou na hora se o endereço aponta para dentro dela (`#instalar`); as ilhas a
  uma tela (`ISLAND_MARGIN = '100% 0px'`). O erro de um realce não derruba os outros. Ligar ou desligar "reduzir
  movimento" com a página aberta reinicia cada realce com o contexto novo. O `<main>` inteiro é a raiz do fio (raízes
  do mesmo realce dentro de outra rodam uma vez só). `main.ts` exporta `boot(doc, options)` para os testes.
- Ganchos de CSS: `data-reveal` (com `data-reveal-threshold` e `data-reveal-delay`; classes `reveal-pending` e
  `is-visible`, variável `--reveal-delay`; só o que está fora da tela começa escondido, em cascata de 60 ms) e
  `[data-js-only]` (some sem JavaScript).
- **Ilhas** (React, só as cenas): `<Island name="comoFunciona|confianca" className?>` (nomes em `islands.ts`;
  componentes `mock/Chapters.tsx` para o 03 e `mock/S6Confianca.tsx` para o 06, ligados em `entry-server.tsx` e em
  `hydrate.tsx`, que exporta `hydrateIsland(el, name)` e hidrata cada ilha uma vez só). No servidor, o `entry-server` renderiza
  cada ilha com o seu próprio `renderToString(<C />, { identifierPrefix: '<nome>-' })` e o `<Island>` põe o HTML
  dentro de `<div data-island="<nome>" data-hydrate="visible">`. No navegador, `main.ts` espera a ilha chegar a uma
  tela de distância (`rootMargin: '100% 0px'`), importa o componente e chama `hydrateRoot(div, <C />, {
  identifierPrefix: '<nome>-' })`. Ilhas não recebem props (leem os dados dos módulos) e trazem os próprios provedores
  (`MotionConfig reducedMotion="user"`, `LazyMotion` com `domAnimation`).
- Sem script em linha (CSP `'self'`): nada de `<script>` com código no HTML; o JSON-LD é bloco de dados.

### A.1.3 Servidor (`app/core/web_build.py`)

- `GET`/`HEAD` em `/` exatamente:
  - com o cookie de sessão (`settings.session_cookie`: `mira_session` no desenvolvimento, `__Host-mira_session` em
    produção) com valor → `index.html` (o app), como hoje;
  - sem ele → `site.html`; se o `site.html` não existir no build, `index.html`.
  - Só a presença do cookie (sem ir ao banco). Cookie vencido cai no app, que mostra "Entrar" (a sessão terminou):
    certo para quem já tem conta.
- Nos dois casos em `/`: `Cache-Control: no-cache`, `Vary: Cookie` e a mesma CSP do app. O `site.html` entra em
  `NO_CACHE` e recebe a CSP também quando pedido direto. A revalidação de `/` vale só pela ETag (o
  `If-Modified-Since` é ignorado ali: a data poderia confirmar a cópia da outra versão).
- Cópias comprimidas: para qualquer arquivo do build com `.br` ou `.gz` ao lado, quem aceita recebe a menor (brotli
  antes de gzip), com o mesmo tipo e os mesmos cabeçalhos de cache e `Vary: Accept-Encoding`; pedido com `Range` recebe
  o original; pedir o `.br` ou o `.gz` direto responde 404. Vale também para o app.
- `/entrar`, `/criar-conta` e `/inicio` são rotas do app (sem ponto no nome: caem no `index.html`, como hoje).
- Testes em `app/tests/` (anexo A.4).

### A.1.4 App

- Rotas: `/entrar` (Auth em "Entrar"), `/criar-conta` (Auth em "Criar conta") e `/inicio` (com sessão: vai para `/`
  sem recarregar; sem sessão: Auth em "Entrar"). Com sessão, `/entrar` e `/criar-conta` vão para `/` (ou para a
  conversa nova, quando há um pedido do site). Sem sessão, o endereço acompanha a troca de aba do Auth. As três ficam
  na rota "pega-tudo" de quem entrou (`SignedInLanding`), não como rotas próprias: o teste `screens.test.ts` conta as
  rotas do `App.tsx` contra as telas.
- Sair (`logout` e `logout-all` no store) e apagar a conta: navegação inteira para `/` (`window.location.assign('/')`),
  para o servidor entregar o site.
- A passagem do chat: `takePendingPrompt()` depois do cadastro e do login (seção 11).

### A.1.5 PWA e service worker

- `navigateFallbackDenylist` ganha `^/$` (e `^/site\.html$`).
- `runtimeCaching` para navegação em `/`: uma função própria (`rootFromNetwork` em `web/vite.config.ts`), porque o
  Workbox só aceita tempo-limite no `NetworkFirst`, que guardaria cópia. Online, o servidor decide (site ou app);
  offline ou sem resposta em 3 s, o app abre do `index.html` do cache, como antes. Nada de guardar `/` em cache (evita
  HTML velho apontando para arquivos que já saíram). `directoryIndex: null`: sem isso, o precache respondia `/` com o
  `index.html` antes de qualquer regra.
- `start_url` passa para `/inicio` (o app instalado abre direto do cache, sem esperar a rede); `id` continua `/` (a
  instalação existente não muda de identidade).
- `globIgnores` para os pedaços do site (A.1.1).

## A.2 Arquivos (como ficou)

A obra foi feita por frentes (plataforma, app, herói e robô, seções, cenas, chat e nexo, QA) e integrada em 09/11. O
mapa final, por pasta:

| Onde | O quê |
|---|---|
| `web/site.html`, `web/vite-plugin-site.ts`, `web/vite.config.ts`, `web/tailwind.site.config.js` | Entrada do site, pré-renderização no build, PWA e o Tailwind só do site (A.1.1, A.1.5) |
| `web/src/site/{main.ts, Site.tsx, Island.tsx, islands.ts, hydrate.tsx, entry-server.tsx, head.ts, prerender.ts, site.css}` | O cliente sem React, a página, as ilhas, o render do servidor, o `<head>` (título, Open Graph, JSON-LD) e o CSS |
| `web/src/site/enhance/` | Os realces sem React: `prefs`, `reveal`, `faq`, `fio` (o fio do nexo) e `launcher` (fase 2, vazio) |
| `web/src/site/hero/` e `web/src/site/particles/` | O herói (texto, palco, frases, o realce `heroClient.ts`) e o motor de partículas (WebGL e Canvas 2D, formações, cartaz do servidor) |
| `web/src/site/sections/` | Navegação, herói e as seções 01 a 09 e o rodapé, cada uma com a sua pasta de dados e peças (`kit/` tem o cabeçalho de seção, as pílulas e as classes comuns; `comecar/chatClient.ts` e `conexoes/nexoClient.ts` são os realces do chat e do nexo) |
| `web/src/site/mock/` | As cenas do app em ação (S1 a S6), as ilhas `Chapters.tsx` e `S6Confianca.tsx`, a linha do tempo, a digitação e o `useScene` |
| `web/src/site/ui/` | `SiteLogo.tsx` e `Fio.tsx` (o desenho do fio) |
| `web/src/site/avatars/` e `web/src/site/metrics.ts` | Os retratos desenhados e o adaptador dos números para as seções |
| `web/src/site/{brand.ts, handoff.ts}` e `web/src/site/data/` | Contratos: marca, passagem do chat, seções, números, planos (gerado), pessoas e as chaves do aprendizado |
| `web/src/components/robot/` | O robô: `geometry.ts` (números), `look.ts` (a aparência de cada estado), `RobotFace.tsx` (SVG) e `robotController.ts` (movimento, sem React); o `MiraOrb` do app desenha o robô |
| `web/src/App.tsx`, `web/src/pages/Auth.tsx`, `web/src/lib/{siteHandoff.ts, store.tsx}` | O lado do app: rotas `/entrar`, `/criar-conta` e `/inicio`, "Seu pedido", a conversa que começa com o texto do site e sair para o site |
| `app/core/web_build.py` | O servidor: `/` pelo cookie, CSP, `Vary`, cópias comprimidas (A.1.3) |
| `scripts/site_metrics.py` | `plans`, `check` e `latency` (A.3.8) |
| `web/e2e/{site.e2e.ts, support/site.ts}`, `web/e2e/a11y.e2e.ts`, `web/e2e/lighthouse.ts` | O projeto "site" do Playwright, as varreduras do site na matriz de acessibilidade e o alvo `/` do Lighthouse |

Os esqueletos do começo da obra que ficaram sem uso (`web/src/site/scenes/`, `chat/`, `connections/`,
`ui/{SectionHeader, Brackets, Badge, Pill, Avatar}.tsx` e `data/plans.ts`) saíram na integração: as peças de verdade
estão em `mock/`, `sections/comecar/`, `sections/conexoes/`, `sections/kit/` e `sections/planos/cards.ts`.

Prontos (contratos, deste documento; quem precisar mudar um deles muda este documento junto):
`web/src/site/brand.ts` (+ `brand.test.ts`), `web/src/site/handoff.ts` (+ `handoff.test.ts`),
`web/src/site/data/{sections.ts, metrics.json, metrics.ts, plans.json, features.ts}` (+ `data/data.test.ts`),
`web/src/components/robot/geometry.ts` (+ `web/src/site/geometry.contract.test.ts`). O `plans.json` passa a ser
gerado pelo `site_metrics.py` (frente PLAT), no mesmo formato: `json.dumps(catalog(), ensure_ascii=False, indent=2)`
+ quebra de linha final.

Fora do alcance desta obra (frente de evolução da IA): `app/services/business/**`, `app/models/**`, `alembic/**`,
`app/core/config.py`, `app/main.py`, `app/services/scheduler_service.py`, `app/prompts/**`, `app/playbooks/**`,
`evals/**`, `scripts/*` (menos `site_metrics.py`), `docs/MIRA_IA_EVOLUCAO.md`, `docs/MIRA_BRAIN_PLAN.md`,
`web/src/pages/Privacy.tsx`, `web/src/lib/api.ts`, `web/src/lib/types.ts`, `web/src/components/NoticeFeed.tsx`.

## A.3 Contratos

### A.3.1 Marca (`brand.ts`, pronto)

```ts
BRAND: { name, article: 'a' | 'o', pronoun: 'ela' | 'ele', tagline, description, siteUrl: string | null,
         links: { home: '/', signIn: '/entrar', signUp: '/criar-conta' },
         legal: { privacyUrl: string | null, termsUrl: string | null }, locale: 'pt-BR', year: 2026 }
fill(text: string, brand?: Brand): string          // marcadores da seção 2.1; marcador desconhecido = erro
COLORS, PARTICLE_CLASSES, FONTS, TYPE, LAYOUT, MOTION   // tokens das seções 2.2–2.5
```

### A.3.2 Robô

- `geometry.ts` (pronto): `ROBOT_VIEWBOX`, `HEAD`, `headDots`, `HEAD_PATH`, `EARS`, `ANTENNA`, `NECK`, `EYE_CENTERS`,
  `EYE`, `EYE_GRADIENT`, `EYE_ARC`, `BLINK_SCALE_Y`, `MOUTH`, `SOLID`, `ROBOT_PARTS`, `ROBOT_BOUNDS`, `ROBOT_COLORS`,
  `DOTS_MIN_PX`, `STAGE_PADDING`, `fitToStage()`, `pupilOffset()`, `circlesPath()`, `discGrid()`, `sampleQuad()`,
  `quadPath()`, `offsetQuad()`. Na integração ganhou um cache das amostras (mesma saída, mais rápido).
- `look.ts`: `RobotState = IrisState | 'speaking'`, `RobotVariant`, `variantFor(size)`, `robotLook(state, variant)` (a
  tabela da seção 6.3, pura: o servidor e o controlador escrevem os mesmos atributos), as transformações dos olhos e da
  boca, `maxTravel`, `ROBOT_TIMING` e `THOUGHT_DOTS`.
- `RobotFace.tsx`:

```ts
interface RobotFaceProps {
  size: number                      // px; abaixo de DOTS_MIN_PX (64) usa a variante cheia
  variant?: 'dots' | 'solid'
  state?: RobotState                // estado desenhado no servidor
  className?: string
  style?: CSSProperties
}
// memo; SVG aria-hidden e focusable=false, viewBox ROBOT_VIEWBOX, ids próprios (useId). Ganchos: data-robot,
// data-variant, data-state e data-part="face|head|ring|ears|stem|halo|tip|eye-*|open-*|pupil-*|arc-*|line-*|mouth|
// thought|gray" (* = left|right). Nada de animação no React.
```

- `robotController.ts`, sem React:

```ts
createRobotController(svg: SVGSVGElement, opts: {
  motion: 'full' | 'reduced'
  follow?: boolean                                   // olhos seguem mouse ou caneta (nunca toque); padrão true
  idleBlink?: boolean                                // pisca a cada 3,5–7 s; padrão true
  wander?: boolean | (() => readonly Element[])      // olhadas sozinhas sem ponteiro; padrão true
  doneMs?: number | null                             // quanto o 'done' dura; padrão 600, null = fica
}): {
  readonly state: RobotState
  setState(s: RobotState): void
  lookAt(point: { x: number; y: number } | null): void   // px da janela (clientX/clientY); null = repouso
  lookAtElement(el: Element | null): void
  glance(target: { x: number; y: number } | Element, holdMs?: number): void
  blink(): void; wink(): void; attention(): void; pulse(): void
  setLevel(level: number): void                      // 0 a 1, ouvindo
  speak(text: string, onChar?: (typed: string) => void): Promise<void>
  destroy(): void                                    // deixa o desenho parado no estado atual
}
```

Um quadro de cada vez, só enquanto algo se mexe; escreve só o atributo que mudou; pausa em aba escondida e fora da
tela (`IntersectionObserver`). Em repouso não custa nada (0 escritas no DOM em 1 s, medido no Chrome). Com menos
movimento, nada roda e as trocas de estado são na hora.

### A.3.3 Partículas

```ts
type StepId = 'pontos' | 'empresa' | 'nexo' | 'rosto'
interface EngineOptions { count: number; dpr: number; seed: number; stride?: number; prefer?: 'webgl' | 'canvas2d' }
interface ParticleEngine {
  readonly kind: 'webgl' | 'canvas2d'
  readonly step: StepId
  start(): void; pause(): void; resume(): void
  jumpToFace(ms?: number): void                            // a pulada da rolagem (600 ms)
  onStep(cb: (step: StepId) => void): () => void
  onMorph(cb: (to: StepId, from: StepId) => void): () => void
  onDone(cb: () => void): () => void                       // fim do M3: hora da troca para o SVG
  onLost(cb: () => void): () => void                       // o contexto WebGL caiu
  destroy(): void                                          // devolve a GPU
}
createEngine(canvas: HTMLCanvasElement, opts: EngineOptions): ParticleEngine | null
posterSvg({ seed, base?, every? }): string                 // o cartaz do servidor, no quadro de 120 do robô
```

`stride` é 2 no aparelho fraco (um ponto sim, um não, sem perder nenhum ponto do cartaz). O cartaz é desenhado no
quadro de 120 unidades do robô, com o tamanho dos pontos fixo em px de tela: um SVG só serve para todo tamanho de
palco. `hero/config.ts` guarda os números da seção 5 (palco, quantidades, linha do tempo, ponteiro);
`particles/formations.ts` as formas da seção 5.3; `particles/random.ts` o `mulberry32`; `particles/sampler.ts` formas →
alvos; `particles/plan.ts` os planos de cada transformação; `particles/timeline.ts` a linha do tempo (pura);
`particles/core.ts` o relógio, os eventos e o ponteiro; `engine-webgl.ts` e `engine-2d.ts` os dois desenhos.

### A.3.4 Cenas

```ts
interface SceneStep { at: number; do: string }          // ms desde o começo; ação nomeada
createTimeline(steps, onStep, { clock?, onTick?, onDone? })  // mock/timeline.ts: play, pause, reset, finish, done
<SceneFrame screen="Conversa" persona="paula" caption="…" status={texto} onReplay={…} timeBar?={…}>…</SceneFrame>
```

Os roteiros ficam como dados em `mock/scripts.ts` (textos, tempos e datas que o `mock/scripts.test.ts` confere contra o
app); os componentes `S1Conversa` … `S6Confianca` leem de lá; `mock/chapterData.ts` tem o texto dos capítulos;
`mock/ui.tsx` as peças das réplicas; `mock/Chapters.tsx` é a ilha do 03 e `mock/S6Confianca.tsx` a do 06.

### A.3.5 Passagem (`handoff.ts`, pronto)

```ts
HANDOFF_KEY = 'site:prompt'; HANDOFF_VERSION = 1; HANDOFF_MAX_CHARS = 1000; HANDOFF_TTL_MS = 30 * 60 * 1000
type StorageLike = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>   // padrão: o sessionStorage da aba
cleanPrompt(raw: string): string
savePendingPrompt(text: string, storage?: StorageLike | null, now?: Date): boolean
takePendingPrompt(storage?: StorageLike | null, now?: Date): string | null   // lê uma vez e apaga
peekPendingPrompt(storage?: StorageLike | null, now?: Date): string | null   // não apaga
```

O app importa de `web/src/site/handoff.ts` (módulo puro, sem React e sem DOM além do `sessionStorage`).

### A.3.6 Seções (`data/sections.ts`, pronto)

`SECTIONS: readonly { id, n, label }[]` na ordem da página (`por-que` 01 … `comecar` 09) e `sectionById(id)`.

### A.3.7 Números (`metrics.json` e `metrics.ts`, prontos)

```ts
interface SiteMetric { id; kind: 'medicao' | 'fato'; label; display; value?; unit?; approx?; description;
                       measuredOn?; plan?: 'free' | 'pro' | 'studio'; samples?; sampleLabel?: { one; other };
                       method; source: 'manual' | 'ai_usage' }
SITE_METRICS: readonly SiteMetric[]       // só os que passam nas regras, na ordem do arquivo
metricById(id): SiteMetric | undefined    // o cartão some quando não há
metricProblems(m: SiteMetric): string[]   // vazio = pode mostrar
metricFootnote(m: SiteMetric): string     // "Teste interno · 9 nov 2026 · plano Studio · 1 medição"
formatMeasuredOn('2026-11-09')            // "9 nov 2026"
```

### A.3.8 `scripts/site_metrics.py`

```
python scripts/site_metrics.py plans [--write]   # gera web/src/site/data/plans.json de plans.catalog() (só imports, sem banco)
python scripts/site_metrics.py check             # confere metrics.json (campos e regras) e se plans.json bate com o servidor; sai 1 se não
python scripts/site_metrics.py latency [--database-url <url>] [--days 30 | --since AAAA-MM-DD] [--task owner_chat] [--json] [--write]
                                                 # só agregados da tabela ai_usage: n, mediana e p90 por tarefa
```

`latency` usa `--database-url` ou a variável `DATABASE_URL` (nunca lê o `.env` por conta própria, nunca imprime a URL e
nunca cria um banco: o SQLite abre só para leitura). Conta as chamadas interativas com resultado "ok" (origem
"pedido", fora dos lotes, nos últimos 30 dias ou desde `--since`) e os áudios. `--json` imprime o resumo;
`--write` grava o resumo num bloco `aiUsage` do `metrics.json` e não mexe na lista `metrics` (os números que o site
mostra continuam escolhidos por uma pessoa). Rodar contra o banco de verdade é com o Luiz, com o consentimento dele. Os
testes usam um SQLite novo numa pasta temporária, nunca o `app.db`.

### A.3.9 `plans.json` (gerado, pronto na versão de hoje)

A saída de `plans.catalog()`: `currency`, `annualMonthsFree`, `founderMonths`, `subscriptionOpen`, `liveMetrics` e, por
plano, `id`, `name`, `monthlyCents`, `annualCents` e `limits`. O texto dos cartões fica em
`sections/planos/cards.ts` e lê os números daqui; o JSON-LD do `head.ts` também.

## A.4 Testes (como ficaram)

**Vitest** (`npm test`, de `web/`):
- Contratos: `brand.test.ts` (`fill()` com nome feminino e masculino, marcador desconhecido, contraste dos tokens),
  `data/data.test.ts` (seções, números e `plans.json` igual a `plans.py`/`quota.py`), `handoff.test.ts`,
  `geometry.contract.test.ts` e `metrics.test.ts`.
- Plataforma: `head.test.ts`, `prerender.test.ts`, `entry-server.test.tsx` (ids únicos, `<main>`, ilhas),
  `main.test.ts` (quando cada realce liga, erro isolado, troca de "reduzir movimento", `settleAnchors`) e
  `enhance/{prefs, reveal, faq, fio}.test.ts`.
- Herói e partículas: `hero/heroClient.test.ts` e `hero/HeroSection.test.tsx`; `particles/{sampler, timeline, plan,
  core, poster}.test.ts` (mesma semente = mesmos pontos, divisão das cores, cartaz = 1 a cada 4 pontos, ordem dos
  eventos, planos montados antes iguais aos montados na hora).
- Seções e cenas: `sections/sections.test.tsx` (estrutura, "em breve" no que não funciona, alvos de 44 px, nada do chat
  na URL e o axe no jsdom), `sections/kit/kit.test.ts`, `sections/comecar/chatClient.test.ts`,
  `sections/conexoes/nexoClient.test.ts`, `mock/{scripts, scenes, timeline}` e `avatars/Avatar.test.tsx`. O
  `mock/scripts.test.ts` lê o código do app e do servidor como texto: se uma frase do app mudar, ele falha de propósito.
- Robô e app: `components/robot/{look, RobotFace, robotController}`, `MiraOrb`, `AssistantLauncher`, `AssistantPanel`,
  `ChatThread.iris`, `AppSite.test.tsx` (cadastro e login com o pedido do site, uma vez só, também no `StrictMode`),
  `pages/Auth.site.test.tsx`, `lib/siteHandoff.test.ts` e `lib/store.leave.test.tsx`.

**Pytest** (alvos, com `DATABASE_URL=sqlite:///<pasta temporária>/guard.db` e as chaves vazias):
- `test_web_build_site.py`: `/` sem cookie = site com CSP, `Vary: Cookie` e `no-cache`; com cookie = app; sem
  `site.html` = app; `HEAD /`; `/site.html` com CSP; `/entrar`, `/criar-conta` e `/inicio` = app; cópias `.br` e `.gz`;
  caminhos do backend intactos.
- `test_site_data.py`: `site_metrics.py check` passa; `plans.json` = `plans.catalog()`; `latency` só com agregados.
- Junto: `test_web_delivery.py`, `test_security_headers_and_docs.py`, `test_session_cookie_and_origin.py` e
  `test_fix_security_web_build.py`.

**Playwright** (Chrome instalado, porta e pasta próprias; `web/e2e/README.md`):
- Projeto "site" (`npm run e2e:site`, `web/e2e/site.e2e.ts`, 8 testes; erro no console, aviso do React ou 5xx
  reprova): cabeçalhos do servidor em `/`; o herói até o rosto (`data-engine` WebGL ou Canvas 2D, Pausar, Ver de novo,
  a pulada pela rolagem, as frases); as âncoras da navegação; a página inteira sem rolagem lateral e sem arquivo
  faltando; a passagem (escrever, "Criar conta grátis", nenhuma requisição e nada na URL, cadastro, a conversa começa
  com o texto uma vez só, recarregar não manda de novo, sair volta ao site); o chat vazio e as sugestões; a versão
  parada; e `/` com sessão abrindo o app.
- Na matriz de acessibilidade (`npm run e2e:a11y`), cinco varreduras do site em 375, 768 e 1280 px: o topo, a página
  inteira, o rosto com a frase, o passeio de Tab e a versão parada (axe com `wcag2a`, `wcag2aa`, `wcag21a`,
  `wcag21aa`, `wcag22aa` e `best-practice`, mais as sondas de layout).
- Nos fluxos, o manifesto (`start_url` `/inicio`) e o service worker.

**Lighthouse** (`npm run lighthouse`): o site (`/` sem sessão) ao lado de Entrar, Início, Chat e Cérebro, no celular e
no computador. Metas do site: celular ≥ 90 em desempenho e 100 nas outras três; computador ≥ 95. A execução tenta de
novo quando o Chrome não grava o carregamento (`NO_NAVSTART`), alternando o perfil temporário e um perfil próprio.

## A.5 Ordem e marcos

1. Feito: a plataforma (build único, pré-renderização, servidor, service worker, `plans.json`), o lado do app (rotas e
   passagem) e o robô.
2. Feito: as seções, as cenas, o chat, o nexo, o motor de partículas e a linha do tempo.
3. Feito: a integração (09/11/2026): ligação das peças, navegação, fio do nexo, acessibilidade, desempenho e testes.
4. Fase 2: robô flutuante, transição de página, imagem do Open Graph.

## A.6 Referências usadas

Os links para cada referência no Mobbin (e o que ficou de fora de propósito) estão em `docs/MIRA_UI_REFERENCES.md`,
seção 6.

| Fonte (Mobbin) | O que veio |
|---|---|
| Antimetal (atual) | fundo cinza quente, navegação em três pílulas, "05 · FAQ", serifa com capitular em cantoneiras, linhas tracejadas, controles redondos, pontos que formam figuras, marca gigante no rodapé |
| Antimetal (antigo) | ramos de linhas que descem até os cartões, cartões flutuando sobre a interface, números com conectores |
| OpenAI / ChatGPT | a pergunta grande com a caixa e as sugestões ("Por onde começamos?") |
| Zaro | bandeja da caixa, "Outra ideia", linha de confiança em mono, linhas de margem |
| Runner | passos numerados com status ("Esperando"), revisar antes de sair |
| Giga · Front · Voiceflow | números reais com rótulo mono, data e minigráfico |
| Mistral | caixa no centro de nós ligados (o nexo das Conexões) |
| Intercom · Serus | um destaque quente só; "em breve" honesto |
| Town · Aqua | janela do app como prova; a barra de gravação de voz |
| Claude · SpaceXAI · Jasper | planos calmos, "Tudo do X" |
| Framer · Slack | lista de passos ao lado da janela (os capítulos do 03) |
| Notion | pessoas desenhadas ao lado de um agente |
| Squarespace | pontos formando uma figura calma |
