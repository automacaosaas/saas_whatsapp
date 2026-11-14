# Site de apresentação — spec final

> O produto agora se chama Luvela; Mira ficou só nos nomes internos (tabelas, cookies, arquivos, como o nome deste).

Documento canônico do site público, **versão 2** ("Sua empresa em órbita"), como foi construído em 12 e 13/11/2026,
já com as correções da revisão e os testes de ponta a ponta de 13/11/2026. Quem mexe no site segue este documento;
mudança de direção entra aqui primeiro. Ele descreve o que o código faz. Onde a construção saiu diferente do plano, a
seção 16 diz; o que foi medido e decidido sobre o peso da página está na seção 13; o que ainda não foi conferido está
na seção 15.

A versão 1 (o herói com as partículas que viravam uma loja, o nexo e o rosto do robô; as seções 01 a 09 com as cenas
emolduradas) saiu da página. A especificação dela continua no histórico do git (este arquivo no commit `d656d50`).

O site existe em **dois builds**, feitos do mesmo código (seção 10):

- o **build do app**: a página em `/` para quem ainda não entrou, com "Entrar" e "Criar conta grátis";
- a **vitrine**: uma pasta estática para `https://luvela.com.br`, sem cadastro, com o botão "Abre em breve". Como
  publicar essa pasta está em `docs/PUBLICAR_VITRINE.md`.

Arquivos que valem como contrato: `web/src/site/brand.ts` (nome, modo do build, cores, fontes),
`web/src/site/data/sections.ts` (as seções e a ordem), `web/src/site/data/cenario.ts` (os nomes fictícios),
`web/src/site/sections/acao/scenes.ts` (os roteiros das cenas), `web/src/site/hero/config.ts` e `hero/system.ts` (a
história e a geometria do herói), `web/src/site/handoff.ts` (a passagem do texto para o cadastro) e
`web/src/site/data/plans.json` (preços, gerado do servidor). Como construir, servir e testar: seção A.4 e
`web/README.md`.

---

## 0. A decisão

O pedido do Luiz (12/11/2026): um site limpo e direto, em que **o produto é o objeto principal da tela**, dentro do
universo da Luvela. As duas referências que ele mandou (um plano de celular e um app de dinheiro) deram os princípios,
nunca os desenhos nem os textos: uma ideia por tela, título curto em duas linhas e dois tons, um botão, muito ar;
celulares e cartões "físicos" com a nossa interface; objetos pequenos dentro de bandejas claras; pontos como textura.

| # | Decisão |
|---|---|
| D1 | **Título:** "Sua empresa em órbita." / "A Luvela no centro." Duas frases, duas linhas, dois tons. |
| D2 | **O herói tem quatro coisas:** o título, uma frase, um botão e uma composição (o planeta, duas órbitas de pontos, cinco cartões). Sem caixa de texto, sem legenda, sem etiquetas, sem linha de estado. |
| D3 | **Depois do herói a página é clara.** Fundo `papel`, bandejas `canvas`, objetos brancos. A noite volta duas vezes: o painel de "Confiança" e o envelope de "Começar". A página clara sobe sobre o herói como uma folha de cantos redondos. |
| D4 | **Três luzes quentes na página inteira:** a do planeta (chama), a da lua do Cérebro (urucum) e a antena do robô em "Começar" (urucum). Toda outra marca da Luvela é de uma cor só. No código: `data-light` existe exatamente três vezes. |
| D5 | **"A Luvela em ação": o visitante é o dono.** A cena toca até a Luvela pedir o ok (menos de 5 s) e espera. O visitante toca em **Marcar** ou **Enviar** e o resto acontece. |
| D6 | **O HTML do servidor é sempre o estado pronto** (herói assentado, cena 1 terminada, envelope aberto, lua cheia de fatos). O JavaScript volta ao começo e toca; "menos movimento" e sem JavaScript ficam com a página pronta. |
| D7 | **React só roda no navegador em "A Luvela em ação"** (uma ilha, hidratada quando chega à tela). O resto é HTML do servidor com realces pequenos em JavaScript puro. O site não importa a biblioteca `motion`. |
| D8 | **Uma linguagem de rolagem:** `[data-scrub]` recebe a variável CSS `--p` (0 a 1) de um realce só. O herói, os celulares subindo e o envelope abrindo leem `--p`. |
| D9 | **Os objetos físicos são um kit só** (`ui/objects/`): cartão de aprovação, recibo, aviso, balão, cartão do Pix, nota impressa, folha de agenda. O herói, os celulares e as bandejas usam os mesmos componentes. |
| D10 | **Os cartões de plano não têm botão.** Uma ação só embaixo dos três, e só no build do app. |
| D11 | **"Começar" só tem a caixa do primeiro pedido no build do app.** A vitrine mostra o rosto, a frase e o estado. |
| D12 | **Ordem da página:** `inicio, acao, orbita, tudo, cerebro, confianca, planos, perguntas, comecar`. |
| D13 | **O motivo binário é a "poeira de dados", em três lugares só:** o céu do herói, os fatos do Cérebro e os rótulos mono, que se resolvem uma vez de 0s e 1s para o texto. Luar sobre noite ou cinza sobre claro, parado e calmo. Nunca verde, nunca chuva, nunca atrás de texto corrido nem sobre os celulares. |
| D14 | **React Bits: ficamos com o efeito e escrevemos o código** (seção 9). |

O que saiu da versão 1: a caixa de texto e a frase viva do herói, os onze corpos com etiqueta e a legenda, as cenas
emolduradas, toda palavra de estado ("hoje", "em teste", "em breve", "plano Pro"), as notas de "dados de teste", as
linhas de prova com data, as seções "Por quê", "Para quem" e "Números", o diagrama do nexo, o fio, os avatares de
pessoas e os ícones de marcas de terceiros.

---

## 1. Regras que valem para a página inteira

1. **Tudo no presente.** O site descreve o que a Luvela faz, inclusive atender no WhatsApp, marcar horário, cobrar no
   Pix e cuidar do Google e do Instagram. Nenhuma etiqueta "em breve", "em teste", "exemplo", "simulação" ou
   "demonstração" em função ou cena. **O estado do lançamento é dito uma vez, pelo botão:** na vitrine ele diz "Abre
   em breve" (no alto e no fim da página, o mesmo componente).
2. **Nada inventado.** Sem números, clientes, depoimentos, imprensa, logos, "empresas que usam" ou porcentagens.
3. **A Luvela é uma IA e diz isso.** Em toda cena com alguém de fora da empresa, a primeira mensagem dela contém
   "assistente virtual (IA)" e o nome da empresa. Ela nunca aparece como pessoa. Sem foto e sem avatar de gente.
4. **Ela pede o ok do dono antes do que é sensível.** É o que a seção "A Luvela em ação" faz o visitante viver.
5. **Marcas de terceiros** (WhatsApp, Pix, Google, Instagram) aparecem só como nome escrito, com um ícone genérico. A
   conversa do cliente é uma tela genérica de mensagens, nos nossos tons: sem verde, sem dois tiques. O QR code não
   codifica nada. Nenhum objeto parece cartão de banco (sem número, sem chip).
6. **O logo é sempre o arquivo desenhado** (`brand/logo/`), nunca o nome digitado. Na navegação e no rodapé, em uma
   cor (noite).
7. **Uma luz quente por tela** (D4).
8. **O movimento toca uma vez e para sozinho.** Depois, só o visitante mexe nas coisas (rolagem, ponteiro, toque). Não
   há botão de pausar; há um ícone pequeno de "ver de novo" no herói e na cena.
9. **Nenhum texto abaixo de 12 px**, nos celulares e nos objetos também. Alvos de toque de 44 px. Foco visível.
10. **Nomes fictícios** só nas cenas e nos objetos, todos num arquivo (`data/cenario.ts`): Studio Bela, Doce Maria,
    Cantina da Praça, Clínica Sorriso, Pet da Vila, Hortifruti Bom Dia; Marina, Juliana, Carlos, Renata e o cachorro
    Thor.

Um teste (`copy.test.ts`) lê o HTML renderizado dos dois builds e falha se aparecer "em teste", "exemplo",
"simulação", "demonstração", "Mira", "pedidos à", "atendimentos por mês" ou um "em breve" que não seja o "Abre em
breve" da vitrine (exatamente dois).

---

## 2. Marca no site

### 2.1 O nome e o modo (`brand.ts`)

- `BRAND.name` é `"Luvela"`. Os textos com o nome passam por `fill()` (`{nome}`, `{a nome}`, `{A nome}`…).
- `SITE_MODE` é `"app"` ou `"vitrine"`. O `vite.config.ts` troca o texto `__SITE_MODE__` pelo modo do build
  (`vite build --mode vitrine` é a vitrine; qualquer outro é o app). Todo componente que muda com o modo aceita a
  propriedade `mode` e usa `SITE_MODE` como padrão: os testes renderizam os dois.
- `VITRINE_URL` é `https://luvela.com.br/`. No build do app, `BRAND.siteUrl` continua nulo até o app ter endereço.

### 2.2 Cores

| Nome | Hex | Papel |
|---|---|---|
| noite | `#0B1530` | Céu do herói, painel de Confiança, envelope, moldura do celular, cartão do Pix, botões principais, títulos no claro |
| anil-noite | `#14215A` | Balão enviado, ladrilhos de ícone |
| anil | `#1B2B6E` | Lado noturno do planeta, dentro da aba do envelope |
| luar | `#F6EDD8` | Linha 1 do H1, crescente, pontos das órbitas, botão do herói |
| escuro-apagado | `#AEB3C7` | Segundo tom sobre noite |
| chama | `#F5A23A` | A luz sobre noite: só o planeta |
| urucum | `#D9481C` | A luz sobre claro: a lua do Cérebro e a antena do robô |
| papel | `#F2F1EC` | **Fundo da página**, pílulas, o cartão do envelope |
| canvas | `#E8E7E1` | **Bandejas** sobre o papel |
| canvas-fundo | `#DEDDD6` | Rodapé |
| branco | `#FFFFFF` | Objetos físicos, perguntas, cartões de plano, balões recebidos |
| fundo-app | `#F5F8FC` | Fundo da tela do app da Luvela no celular |
| texto | `#26282E` | Texto corrido no claro |
| apagado | `#5E5D56` | Segundo tom no claro, rótulos mono |
| azul-texto | `#1D4ED8` | Anel de foco no claro, "Desfazer" |
| verde-texto | `#047857` | O tique do recibo, "Lida" |

Todo par de texto e fundo usado passa em AA; a tabela completa, com as razões calculadas, está em `brand.ts` e
`brand.test.ts` confere. Proibido: chama sobre fundo claro, urucum em texto pequeno, baixar contraste com opacidade.

### 2.3 Tipografia

Newsreader 400 (títulos, a frase de Confiança, preços, perguntas). Plus Jakarta Sans (texto e interface). IBM Plex
Mono 400 (rótulos, legendas, etiquetas de origem; 12 px, maiúsculas só pelo CSS). Sem itálico.

| Estilo | 390 px | 768 px | 1280 px ou mais |
|---|---|---|---|
| H1 | `clamp(32px, 9.4vw, 36px)` | 56 | 72 |
| H2 em dois tons | `clamp(28px, 7.6vw, 32px)` | 40 | 52 |
| Frase de Confiança | 30 | 44 | 60 |
| Frase de apoio | 17 | 18 | 19 |
| Texto | 16 | 16 | 17 |

**Regra dos dois tons:** um título são duas frases curtas. A primeira na tinta da faixa (luar sobre noite, noite sobre
claro), a segunda no segundo tom. Cada linha é um `span.block`. Nunca uma palavra colorida dentro da linha.

### 2.4 Forma e material

- Conteúdo com no máximo 1.200 px; margens de 16 / 32 / 40 px; respiro vertical das seções de 88 / 112 / 152 px.
- Raios: pílulas e botões 999 · objeto pequeno 16 · objeto grande e cartão de plano 20 · bandeja 28 · folha 40 (28 no
  celular) · painel de Confiança 36 · pergunta 18 · envelope 14.
- Sombras: `--sombra-1` (pousado), `--sombra-2` (flutuando), `--sombra-3` (aparelhos e o cartão do envelope),
  `--sombra-noite` (o que flutua sobre a noite). Papel e objetos brancos têm uma "borda de espessura" de 1 ou 2 px.
- Curvas de movimento: `--ease-ui`, `--ease-morph` (as partículas) e `--ease-pop` (o que "gruda": cartões, pílulas,
  pontos da lua). Durações de 150 a 420 ms. Só `transform` e `opacity` animam (duas exceções na seção 16).

---

## 3. Mapa da página

`Site.tsx`: link "Pular para o conteúdo" → `<Nav />` → `<main id="conteudo" data-site-mode>` com as nove seções →
`<Rodape />`.

| # | id | Seção | Fundo | Luz | O que o visitante faz |
|---|---|---|---|---|---|
| 1 | `inicio` | Herói: o planeta | noite | chama | vê a história uma vez; pode ver de novo |
| 2 | `acao` | A Luvela em ação | papel (a folha) | — | escolhe uma situação e dá o ok com um toque |
| 3 | `orbita` | Na órbita da sua empresa | papel | — | vê as pílulas girando; pode pausar |
| 4 | `tudo` | Tudo o que ela faz | papel | — | anda pela vitrine; vira a nota fiscal (Papel / Lida) |
| 5 | `cerebro` | O Cérebro | papel | urucum | toca em "Me contar" |
| 6 | `confianca` | Confiança | painel noite | — | — |
| 7 | `planos` | Planos | papel | — | — |
| 8 | `perguntas` | Perguntas | papel | — | abre as perguntas |
| 9 | `comecar` | Começar: o envelope | papel | urucum | no app, escreve o primeiro pedido |
| — | — | Rodapé | canvas-fundo | — | — |

Cada seção é `<section id aria-labelledby="<id>-titulo">`. As seções depois de `#acao` usam `content-visibility:
auto` (só se desenham perto da tela).

---

## 4. Seções: texto, layout e movimento

O texto é final e está no código; aqui fica o essencial de cada seção. Entradas que acontecem uma vez usam
`[data-reveal]` (opacidade e 8 px, 350 ms). Todo rótulo mono tem `data-decode`: ao entrar na tela, resolve-se uma vez
de 0s e 1s para o texto (seção 9).

### 4.1 Navegação

Pílulas fixas em papel a 94%, com desfoque parado; papel sólido para quem pede menos transparência.

| Largura | Esquerda | Centro | Direita (build do app) |
|---|---|---|---|
| 1200 px ou mais | **Em ação** · **O que ela faz** · **Planos** · **Perguntas** | o logo (`lockup-horizontal-small.svg`, noite, 22 px, leva a `#inicio`) | **Entrar** + **Criar conta grátis** |
| 768 a 1199 | o logo | — | a pílula da conta |
| abaixo de 768 | o logo (abaixo de 360 px, só o símbolo) | — | a pílula da conta; abaixo de 480 px o botão diz **Criar conta** |

Na vitrine não há pílula da direita. Nenhuma luz na navegação. As larguras mínimas da pílula da conta são medidas
para o texto de hoje: quem mudar o texto da navegação mede de novo, senão a troca de fonte desloca a página.

**Âncoras** (`enhance/anchors.ts`): todo link interno pousa com o conteúdo da seção a 96 px do alto, logo abaixo das
pílulas, em qualquer largura. Antes do pulo a página ganha a classe `cv-full` (as seções passam a se desenhar
inteiras, para o navegador calcular o destino com as alturas de verdade); quando a rolagem para, o destino é
conferido e, se saiu do lugar, a página mira nele de novo com rolagem suave, por até 4 s depois do clique (o limite é
de tempo, não de tentativas). Depois de chegar, confere mais uma vez, 1,2 s mais tarde. Se o visitante assume a
rolagem no meio, nada é corrigido por cima dele. Regra para quem escreve seção: o respiro `.secao` fica no primeiro
filho de cada `<section>`, e nunca se chama `scrollIntoView` ou `scrollTo` instantâneo enquanto uma rolagem suave pode
estar andando (no Chrome os dois se somam e a página passa do ponto).

### 4.2 Herói (`#inicio`)

| Peça | Texto |
|---|---|
| H1, linha 1 (luar) | **Sua empresa em órbita.** |
| H1, linha 2 (escuro-apagado) | **A Luvela no centro.** |
| Frase | **A IA que gerencia o dia a dia: atende seus clientes, organiza a agenda, cobra e avisa. Você só confirma.** |
| Botão, app | **Criar conta grátis** (`/criar-conta`) |
| Botão, vitrine | o estado **Abre em breve** (não é link nem botão) + o link **Ver a Luvela em ação** (`#acao`) |

O H1 é texto do servidor, nunca animado: é o maior elemento da primeira tela (LCP). Composição, história e versão
parada: seção 5.

### 4.3 A Luvela em ação (`#acao`)

A folha de papel que sobe 40 px sobre o fim do herói. H2 **A Luvela em ação.** / **Escolha uma situação.**, as cinco
pílulas das situações e o palco com dois celulares: à esquerda o de quem fala com a empresa (grafite, a tela genérica
de mensagens), à direita o do dono (titânio, o app da Luvela, com a caixa "Escreva para a Luvela…", o microfone e a
lua do uso do mês em cinza). Roteiros e comportamento: seção 7.

**A escolha e a conversa cabem numa tela só** (refeito em 13/11/2026, depois do pedido do Luiz: "ficou muito grande").
O título mora dentro da ilha (`AcaoStage.tsx`), porque divide a coluna com as situações; o HTML do servidor já traz
o título, com o `id` `acao-titulo` que a `<section>` cita, e já vem no layout de cada largura (hidratar não mexe em
nada). O desenho de cada largura fica num bloco só do `site.css`, entre "BEGIN A Luvela em ação" e "END A Luvela em
ação" (`lv-acao`, `lv-acao__col`, `lv-acao__tilt`, `lv-acao__cap`).

- **A partir de 1024 px, duas colunas.** À esquerda, o título alinhado à esquerda, as cinco situações numa lista
  vertical de pílulas de 300 px e a legenda, com o ícone de ver de novo logo depois do texto. Essa coluna fica
  centrada na altura dos celulares. À direita, os dois celulares como antes (o giro, a sobreposição, a subida na
  rolagem e o rótulo embaixo de cada um). Em 1366 × 768 e em 1440 × 900, com a seção no lugar, aparecem juntos o
  título, as situações, os dois celulares até o rótulo e a legenda.
- **De 768 a 1023 px, empilhado e justo:** o título centrado, as situações em até duas linhas centradas (uma linha a
  partir de cerca de 900 px), os celulares lado a lado e a legenda com o ver de novo ao lado do texto.
- **Abaixo de 768 px, o baralho:** um celular na frente, o outro atrás, e o seletor **Cliente / Você** para trocar.
  Do aparelho de trás só aparece uma tira, e um véu da cor da tela apaga o texto cortado dela; o véu sai quando o
  aparelho vem para a frente. Cada situação mostra um nome curto: **Horário**, **Pix**, **Nota fiscal**,
  **Lembrete** e **Cliente sumiu**. O nome inteiro continua sendo o nome acessível e contém o curto. As cinco cabem
  em duas linhas, nunca numa rolagem lateral escondida. Depois de um toque, numa janela de 390 × 844, aparecem juntos
  as situações, o celular da frente inteiro e o seletor.
- **Celular baixo (abaixo de 768 px de largura e de 820 px de altura):** as situações ficam presas logo abaixo das
  pílulas do topo (`position: sticky`, a 88 px), sobre uma faixa de papel de lado a lado que some num degradê: o
  aparelho passa por baixo dela como por baixo de um cabeçalho. Assim, em 360 × 640, as situações e o pé da conversa
  com o cartão ficam à vista juntos. Os botões do cartão têm `scroll-margin-top: 120px`, para o Tab não deixar um
  botão escondido debaixo da faixa.

Os aparelhos têm 262 × 540 px em toda largura e não encolhem. Só numa janela de 1280 × 950 px ou mais eles crescem
para 300 × 620 px (de 1024 a 1279 px de largura as duas colunas não cabem com eles); a seta de voltar no cabeçalho
da conversa e os balões de 14 px seguem a mesma regra, no `site.css`. `data-phone-size` sempre lê `sm`.

Ao rolar, os celulares sobem e endireitam (`data-scrub="rise"`). Com mouse, o reflexo do vidro acompanha o ponteiro;
os celulares não inclinam. Nenhuma luz quente.

### 4.4 Na órbita da sua empresa (`#orbita`)

Rótulo **O dia a dia** · H2 **Na órbita da sua empresa.** / **Tudo o que gira no seu dia.** · **Clientes, horários,
cobranças, notas: a Luvela acompanha cada coisa e te chama quando precisa.** O cabeçalho fica centrado, como antes.

**Um sistema que gira em torno da Luvela** (refeito em 13/11/2026, depois do pedido do Luiz: as pílulas entram na
órbita uma por vez e o sistema gira). Embaixo do título há um palco (`[data-orbit-stage]`): o planeta da Luvela no
meio e as onze pílulas, de pé, em órbitas pontilhadas, um sistema visto de lado. O símbolo que ficava em cima do
rótulo e o campo de elipses atrás do título saíram (`Field.tsx` foi apagado).

- **As pílulas:** WhatsApp · Agenda · Pix · Notas fiscais · Contas a pagar · Lembretes · Avisos · Áudios · Seu site
  · Google · Instagram, nessa ordem. A lista é uma `<ul>` de onze nomes (não são links nem botões) e é lida uma vez.
  A órbita de dentro tem os 5 nomes mais curtos (Agenda, Pix, Avisos, Áudios, Google); a de fora, os outros 6.
- **O planeta:** o símbolo como um planeta pequeno, um disco noite com o crescente luar, sombra macia e um brilho luar
  bem fraco. Uma cor só, sem luz quente. Planeta e órbitas são decoração (`aria-hidden`).
- **As órbitas** são pontilhadas como as do herói (traço `0 9`, ponta redonda). Cada elipse é desenhada no tamanho de
  verdade em cada largura (o CSS dá `rx` e `ry`), então os pontos ficam redondos.
- **Medidas:** a partir de 1024 px, duas órbitas inteiras na tela (palco de 380 px; a de fora com até 960 px de
  largura). De 768 a 1023 px, as mesmas duas, na largura da tela (palco de 340 px). Abaixo de 768 px, uma órbita só,
  300 px mais larga que a tela, em volta de um planeta de 80 px (palco de 272 px): as pílulas, na versão compacta de
  36 px, entram por um lado, passam uma a uma logo abaixo do planeta e voltam por trás dele, logo acima, menores
  (0,86) e mais claras. A seção não rola para o lado.
- **Profundidade:** na frente (o arco de baixo), escala 1 e tinta cheia, por cima do planeta. No fundo (o arco de
  cima), escala 0,82 e tinta 0,62, por trás do planeta. As pílulas ficam sempre de pé, sem o giro de adesivo.
- **Movimento** (`orbitaClient.ts`, o realce `orbita`, na seção): quando 35% do palco está à vista, as pílulas saem
  do planeta uma por vez, na ordem (o WhatsApp primeiro; 700 ms cada, 120 ms entre uma e outra). Depois o sistema
  gira devagar e sem parar: 90 s por volta na órbita de fora, 72 s na de dentro. Só `transform` e `opacity`, no
  compositor, sem JavaScript por quadro. Com mouse, o ponteiro em cima do palco pausa. Fora da tela e com a aba
  escondida, tudo para (`data-orbit-off`).
- **Pausar:** um botão pequeno (`[data-orbit-toggle]`, **Pausar a órbita**, com `aria-pressed`), o mesmo da vitrine
  da seção 4.5: 28 px à vista num alvo de 44 × 44. Fica embaixo, no fim da órbita de fora (no celular, no canto do
  palco), e só aparece quando há giro.
- **Versão parada** (sem JavaScript, com menos movimento, com economia de dados ou num navegador sem trigonometria no
  CSS): o mesmo palco, da mesma altura, com o sistema parado. No celular, as onze ficam em fileiras dentro do palco,
  sem planeta nem órbitas. Passar da versão parada para a órbita não muda a altura da seção (CLS 0).

Altura da seção, igual parada e girando: 947 px em 1366 e 1440, 840 em 1024, 800 em 768, 661 em 390 e 658 em 360.

### 4.5 Tudo o que ela faz (`#tudo`)

Rótulo **O que ela faz** · H2 **Tudo o que ela faz.** / **Seis tarefas a menos para você.** Embaixo, uma **vitrine**
com as seis tarefas, cada uma com o objeto de verdade (refeita em 13/11/2026, depois do pedido do Luiz: "esse tanto de
card empilhado acaba poluindo"):

| Nº | Título (o nome curto no planeta) | Objeto |
|---|---|---|
| 01 | **Atende seus clientes** (Atende) | dois balões: "Vocês abrem sábado?" e a resposta com a etiqueta "Luvela · IA" |
| 02 | **Organiza a agenda** (Agenda) | a folha de agenda de sexta, 13 (na folha, "sex. 13") |
| 03 | **Cobra no Pix** (Pix) | o cartão de cobrança de R$ 180,00 com o QR genérico |
| 04 | **Lê as notas fiscais** (Notas) | a nota impressa, com o seletor **Papel / Lida** |
| 05 | **Lembra e avisa** (Lembra) | o cartão de aviso "Ligar para o fornecedor" |
| 06 | **Cuida da sua vitrine** (Vitrine) | um cartão de perfil e um post quadrado |

- **O palco:** uma lista de rolagem lateral com encaixe (`ul[data-vitrine-track]`, seis `li`, na mesma ordem, com
  todo o texto no HTML). A tarefa do centro é a principal: o objeto dela, maior, e embaixo, centrados, o número, o
  título (Newsreader 26 / 30 px) e as duas linhas. A mesma composição em toda largura. As bandejas cinza saíram: o
  objeto fica direto no papel, com a própria sombra (o componente `Tile` saiu do kit).
- **A escala do objeto no centro:** 1,08 no celular, 1,15 no tablet, 1,3 a partir de 1024 px, 1,2 em notebook baixo
  (até 820 px de altura) e 1,45 numa janela de 1280 × 880 ou mais.
- **A órbita:** as vizinhas espiam dos dois lados, menores (0,75), mais claras e um pouco mais altas, como se os seis
  objetos andassem numa órbita pontilhada (uma elipse só, `svg.vt__orbit`, no pontilhado das órbitas do herói, atrás
  do palco). Ao arrastar, ou quando a vitrine anda, o próximo objeto vem pela órbita até o centro, cresce e passa a ser
  a tarefa principal. Só a do centro mostra o texto e o seletor da nota. O `vitrineClient.ts` escreve em cada `li` a
  distância até o centro (`--d` e `--a`) enquanto a lista rola; o resto é `transform`, `opacity` e um filtro nas
  vizinhas.
- **Como andar:** arrastar para o lado (nativo no toque e no trackpad; com o mouse, o cursor de pegar); as setas
  **Tarefa anterior** e **Próxima tarefa** (na ponta, voltam à outra ponta apagando e acendendo a lista, sem
  rebobinar); o teclado na lista focada (setas, Home, End); um toque numa vizinha; e os seis **planetas** numa linha
  pontilhada embaixo (grupo **Escolher a tarefa**). O planeta da tarefa à mostra é maior. A partir de 1024 px cada
  planeta mostra o nome curto; o nome acessível é o título inteiro.
- **Troca sozinha:** com a vitrine pelo menos metade na tela, passa à próxima a cada 5 s; depois da sexta, volta à
  primeira apagando e acendendo. O planeta da vez se enche nesse tempo. Fica parada com o mouse sobre a lista, fora da
  tela e com a aba escondida, e para de vez no primeiro gesto do visitante (apertar, tecla, roda para o lado ou foco
  dentro). O botão pequeno **Pausar / Retomar a troca automática**, ao lado da seta da direita (28 px num alvo de
  44 × 44), liga e desliga e não conta como gesto.
- **Com menos movimento:** nada troca sozinho, sem a órbita (uma lista simples com encaixe), e o pausar some.
- **Sem JavaScript:** a mesma lista, com a primeira tarefa no centro e a barra de rolagem nativa; setas, planetas e
  pausar são `data-js-only`.
- **Mantidos:** o seletor **Papel / Lida** da tarefa 04 (`notaClient`) vira o papel e mostra a nota lida (Fornecedor,
  Valor, Vence); tocar nele traz a tarefa 04 para o centro. As duas faces estão no HTML; sem JavaScript só o papel
  aparece e o seletor some. Com mouse, o objeto inclina para o ponteiro (`tilt`). Cada tarefa tem uma frase escondida
  para leitor de tela; a da 04 acompanha o seletor.

Altura da seção: de 787 a 1.024 px (eram uns 2.300 px no celular, com as bandejas empilhadas). A vitrine mede 546 px
numa janela de 1280 × 880 ou mais, 488 px em computador mais baixo e 462 a 463 px abaixo de 1024 px.

### 4.6 O Cérebro (`#cerebro`)

Rótulo **Cérebro** · H2 **Quanto mais você conta,** / **mais ela sabe.** · **Cada informação fica guardada com a
origem: da conversa, do site ou de uma nota. Você confere, corrige ou apaga quando quiser.**

Um cartão "Cérebro · Clínica Sorriso" com cinco fatos e a origem de cada um (`conversa` ou `site`), ao lado da lua de
pontos (`brand/persona/lua-de-pontos.svg`) com a luz urucum e o contador **Cérebro · 5 informações**. Ao entrar na
tela, uma vez: cada fato chega como 0s e 1s e resolve-se na frase, a lua enche onda por onda e o contador vai de 1 a
5. Enquanto a frase se resolve, a parte que ainda é dígito aparece em IBM Plex Mono de 12 px, em cinza (um pedaço
próprio, `[data-decode-rest]`); a parte já resolvida tem a fonte da frase. A entrada só toca quando a seção começa
abaixo da tela; depois de um pulo de âncora ou de recarregar em cima dela, fica no estado pronto.

**Me contar** (`cerebroClient`): resolve "Sábado, das 9h às 13h." na linha que faltava, a linha vira o sexto fato, os
pontos vazios enchem, o contador passa a **6 informações**, o botão some, o foco vai para a linha nova e um aviso
educado diz "Anotado: sábado, das 9h às 13h. O Cérebro tem 6 informações." Sem JavaScript o botão fica escondido.

### 4.7 Confiança (`#confianca`)

Um painel noite com a frase em dois tons: **É uma IA. Pede o seu ok.** / **Deixa recibo. Seus dados são seus.** Junto
dela, quatro cartões inertes: o crachá "Sou a Luvela, uma IA.", o cartão de aprovação, o recibo com "Desfazer" e
o cartão "Seus dados" (Baixar, Apagar). Embaixo do painel, três notas: **Só você dá as ordens.** · **Tudo fica no
Histórico.** · **Seus dados, do seu jeito.** (LGPD; baixar ou apagar em Privacidade e segurança).

Sem dígitos neste painel e sem luz quente. Onde os quatro cartões ficam:

- até 1099 px, embaixo da frase, numa grade de dois por dois (uma fileira de quatro não cabe antes disso);
- de 1100 a 1279 px, embaixo da frase, numa fileira só;
- a partir de 1280 px, em volta da frase.

No celular estreito (abaixo de 420 px) nada vaza da coluna: o "Desfazer" do recibo desce para a linha de baixo, e os
dois botões do cartão de aprovação e do cartão "Seus dados" (Baixar, Apagar) ficam um em cima do outro.

### 4.8 Planos (`#planos`)

Rótulo **Planos** · H2 **Comece grátis.** / **Cresça quando quiser.** · **Preços por mês, em reais. No anual, 2 meses
grátis. Quem assina primeiro fica com o preço de fundador por 12 meses.** Os números vêm de `data/plans.json` por
`planos/cards.ts`.

| Plano | Preço | Frase | Itens |
|---|---|---|---|
| **Grátis** | R$ 0 | Para conhecer a Luvela | Conversa por texto e áudio, com um limite de uso por mês para conhecer a Luvela · Cérebro montado a partir do seu site · Lembretes e avisos |
| **Pro** | R$ 97 /mês, ou R$ 970 por ano | A Luvela cuidando da sua empresa | Tudo do Grátis · Bem mais uso por mês que no Grátis, com uma IA mais capaz nas conversas · Atendimento aos seus clientes no WhatsApp · Agenda e cobranças no Pix, sempre com o seu ok · Leitura de notas fiscais e pacote para o contador |
| **Studio** | R$ 197 /mês, ou R$ 1.970 por ano | Para aparecer mais nas redes | Tudo do Pro · Quase o dobro do uso do Pro · Criar: 20 carrosséis por mês · Capricho máximo em até 5 deles · Seu perfil no Google e no Instagram em dia |

Nota embaixo dos cartões: **Cada plano tem um limite de uso por mês, que você acompanha numa lua ao lado da caixa de
mensagem. Quando enche, o Pro e o Studio seguem no modo econômico até o dia 1º; o Grátis para até lá.** A nota é texto
corrido: Plus Jakarta Sans de 14 px, com linha de 1,5.

- Os três cartões ficam lado a lado a partir de 960 px, com a mesma altura; abaixo disso, um embaixo do outro.
- A página diz "limite de uso por mês" (no Grátis e na nota): "um uso por mês" lia como "uma vez por mês".
- "Quase o dobro do uso do Pro" sai de `usageVsPrevious` (1,75) do catálogo: 1,95 ou mais vira "O dobro", 1,7 ou mais
  "Quase o dobro".
- **A página nunca mostra contagem**: nem "pedidos por mês", nem "400/800 atendimentos", nem porcentagem. O
  `plans.json` carrega os trilhos internos de uso justo (`owner_requests` 3000/5000, `customer_replies` 400/800,
  `documents`, `voice_seconds`); eles nunca viram promessa na tela. A regra do uso do mês está em
  `docs/MIRA_PRODUCT.md` §5.
- Os cartões não têm botão. No build do app, uma ação embaixo dos três: **Criar conta grátis** e a linha **Todo mundo
  começa no Grátis e muda de plano dentro do app.** Na vitrine, nenhuma das duas.

### 4.9 Perguntas (`#perguntas`)

Rótulo **Perguntas** · H2 **Ficou alguma dúvida?** / **A gente responde.** Uma coluna de `<details name="faq">`
nativos, a primeira aberta: A Luvela é uma pessoa? · Preciso entender de tecnologia? · O que ela faz sem perguntar? ·
Ela atende os meus clientes no WhatsApp? · Ela mexe no meu dinheiro? · Tem aplicativo para o celular? (`#instalar`) ·
Meus dados ficam seguros? · Quanto custa? São **oito no build do app e sete na vitrine** (a do aplicativo fala de
instalar o app, que a vitrine ainda não oferece). Os preços da última vêm do catálogo.

### 4.10 Começar (`#comecar`)

Um envelope noite que abre com a rolagem (`data-scrub="open"`): a aba gira e sai dele um cartão de papel com o rosto
do robô e a pílula **Oi! Eu sou a Luvela, uma IA.** Quando o cartão termina de sair, ela pisca uma vez. Com mouse, os
olhos seguem o ponteiro. Nada fica em laço. Com "menos movimento" e sem JavaScript: aberto, cartão para fora, sem
piscar.

- **Build do app:** H2 **Por onde começamos?**, a caixa **O que você precisa?**, três sugestões (preenchem a caixa,
  nunca enviam), **Criar conta grátis**, o link **Entrar** e a nota **Nada do que você escrever aqui vai para a IA
  antes do cadastro. O texto fica só neste navegador até lá.** (texto corrido, como a nota dos planos: Plus Jakarta
  Sans de 14 px, com linha de 1,5). O texto segue para o cadastro pela passagem (seção 11).
- **Vitrine:** H2 **Pode deixar, eu fico de olho.**, o estado **Abre em breve** e o link **Ver a Luvela em ação**. Sem
  caixa, sem sugestões, sem nota.

São dois clientes: `chatClient` (só no build do app: caixa, sugestões, passagem) e `faceClient` (nos dois builds: a
piscada e o olhar).

### 4.11 Rodapé

A assinatura horizontal em uma cor (noite) e **Assistente de IA para pequenas empresas.** · os links das seções e, no
build do app, Entrar · Criar conta grátis · Instalar no celular · a linha legal **© 2026 Luvela. Feito no Brasil.** ·
**A Luvela é uma IA e pode errar.** · o nome gigante feito de pontos, cortado embaixo (o mesmo desenho da assinatura,
reaproveitado com `<use>`). Sem luz e sem movimento.

---

## 5. Herói: o céu vira o planeta

### 5.1 Composição

De trás para a frente: o campo da noite → a poeira de dados → o cartaz ou o canvas → as metades de trás das órbitas →
os cartões de trás → o planeta → as metades da frente das órbitas → os cartões da frente → o texto (sempre acima do
palco no HTML, nunca coberto).

- **O planeta** é o símbolo da Luvela em grande: o disco da noite, uma grade de pontos no lado escuro, o crescente em
  luar e **a luz** em chama no colo dele (`data-light="heroi"`).
- **Duas órbitas** de pontos em luar.
- **Cinco cartões** em órbita, em HTML (nunca escalados, texto de 12 px ou mais), inertes e escondidos do leitor de
  tela: na frente, o cartão de aprovação "Marcar este lembrete?", a mensagem "Tem horário amanhã à tarde?" e a folha
  de agenda; atrás, sem texto e desfocados, o cartão do Pix e a nota. No celular são quatro (sem a agenda); no tablet
  e no laptop, também quatro. Numa janela com menos de 375 px de largura (360 px, por exemplo) a mensagem fica com
  148 px de largura e o cartão de aprovação com 192 px, para um não cobrir o outro.
- **A poeira de dados:** 0s e 1s bem fracos (12% de opacidade) sobre o céu, parados, sorteados por uma semente fixa
  numa grade de 64 px. Nenhum dígito fica perto do texto nem a menos de 2,4 raios do centro do planeta. Com mouse (a
  partir de 1024 px), uma "lanterna" de 140 px mostra os dígitos a 40% em volta do ponteiro.

A geometria vem de `hero/system.ts` (`computeSystem`), com quatro tamanhos de palco: 390 × 380 (celular), 768 × 460,
1024 × 460 e 1440 × 460. O centro de cada cartão é guardado em porcentagem do palco e o tamanho em px; o CSS prende o
cartão dentro do palco com 8 px de folga. Nada é medido no navegador. Um teste confere, em oito larguras de 360 a
1920 px, que todo cartão fica dentro do palco, que nenhum toca o planeta e que a luz nunca é coberta.

### 5.2 A história (toca uma vez, no motor de partículas)

| ms | O que acontece |
|---|---|
| antes | HTML do servidor: o texto e a poeira de dados. O palco mostra o **cartaz**: o céu em que cada partícula é um 0 ou um 1, e uma estrela quente no alto, à esquerda de onde o planeta vai ficar. |
| 0 a 600 | **Céu de dados.** O canvas aparece sobre o cartaz; os dígitos oscilam e alguns trocam de 0 para 1. |
| 600 a 2.200 | **Os dados viram o planeta.** Cada dígito vira um ponto ao sair do lugar, e os pontos varrem até o crescente, a grade do lado escuro e as duas órbitas. A estrela quente desce até o colo e cresce: é a luz. |
| 2.000 a 3.260 | **Os cartões pousam**, um por um: nota, Pix, mensagem, agenda, aprovação. |
| 2.200 a 2.600 | O canvas dá lugar ao SVG nítido; o brilho quente acende. |
| 3.400 | **Fim.** `data-phase="done"`. O ícone de "ver de novo" aparece. No build do app, um brilho luar percorre uma vez a borda do botão. |

- Medido no Chrome em 13/11/2026: a história leva de 3,39 a 3,41 s (o limite é 3,7 s). Depois do fim, zero
  animações rodando e zero quadros pedidos.
- Começa com 35% do palco à vista; pausa abaixo disso e em aba escondida; se o visitante rola para longe antes do fim,
  ela termina em cerca de meio segundo.
- **Motor** (`particles/`): WebGL a partir de 768 px, Canvas 2D abaixo, com queda para WebGL1, Canvas 2D e quadro
  parado. No máximo 900 partículas no computador, 700 no tablet e 320 no celular (metade em aparelho fraco). O motor
  carrega depois do `load`, numa folga do navegador, e devolve a placa de vídeo logo depois do último quadro
  desenhado.
- **Se o script do herói nunca chegar**, uma animação de CSS mostra o sistema pronto 6 s depois da primeira pintura:
  a página nunca fica com o céu vazio.
- **Segunda visita na mesma aba** (só no build do app, chave `site:intro` no `sessionStorage`): o sistema aparece
  pronto. A vitrine não guarda nada, então a história toca a cada visita.
- **Ver de novo:** só o ícone (28 px, alvo de 44 px), no canto de baixo à direita do palco. Mantém o foco do teclado.
  No celular ele fica logo abaixo do palco. A partir de 768 px ele não fica mais escondido abaixo da dobra: enquanto o
  fim do palco está fora da janela (em 1440 × 900, por exemplo), o ícone gruda a 16 px do fim da janela
  (`position: sticky`).

Depois do fim, com 768 px ou mais, a rolagem move cada cartão um pouco na órbita e sobe o sistema (`data-scrub="hero"`,
só `transform`). Com mouse, a partir de 1024 px, os cartões se deslocam alguns px com o ponteiro, por profundidade.

### 5.3 Os dígitos são imagens de máscara (não texto)

A poeira de dados e o cartaz são **imagens SVG usadas como `mask-image`** (`hero/digits.ts`), na fonte mono do
sistema, e não um `<text>` em IBM Plex Mono na página. Motivo, medido no Chrome: com os dígitos como texto, o
navegador passava a contar a poeira, e não o H1, como o maior elemento da tela (LCP), em todas as larguras. Como
máscara não há texto nenhum: o H1 é o LCP e o leitor de tela não tem o que pular. O canvas usa a mesma lista de
fontes, então a troca do cartaz pelo canvas não aparece.

Consequência para quem serve a página: a política de segurança (CSP) precisa permitir `img-src 'self' data:`. A do
app já permite. Sem isso, a poeira e o cartaz não aparecem (nada mais quebra).

### 5.4 Versão parada

Com "menos movimento", economia de dados, sem JavaScript ou sem canvas: o sistema assentado (poeira de dados, planeta,
órbitas e cartões no lugar), sem canvas, sem cartaz, sem ícone de ver de novo, sem lanterna e sem brilho no botão
(`data-engine="static"`). Nada se mexe com a rolagem nem com o ponteiro.

### 5.5 Estabilidade

O palco tem proporção fixa por largura; cartaz, canvas, SVG e cartões ficam posicionados dentro dele; a ação do app e
a da vitrine têm a mesma altura (52 px). Deslocamento de layout medido: 0 em onze janelas, de 360 × 640 a 1920 × 1080.

---

## 6. O robô

O rosto da Luvela é o do app: `web/src/components/robot/` (`RobotFace`, as variantes e os estados), com a
especificação em `brand/persona/README.md`. Os olhos são luas cheias; o logo é a lua que segura a luz. O site não
edita o robô.

Na versão 2 o robô aparece **uma vez**: no cartão que sai do envelope em "Começar" (variante de pontos, 96 px, 72 no
celular, aceso). A antena é a luz daquela tela. Ele pisca uma vez quando o cartão termina de sair
(`createRobotController`, com `follow` ligado e `idleBlink` e `wander` desligados). O herói não tem mais o rosto: a
história dele agora é o céu de dados virando o planeta, e o motor de partículas não usa mais a geometria do robô.

---

## 7. "A Luvela em ação": roteiros e comportamento

### 7.1 As cinco situações (`sections/acao/scenes.ts`)

| id | Pílula | Empresa | Quem fala | O cartão | Botão |
|---|---|---|---|---|---|
| `horario` | Cliente pede horário | Studio Bela (salão) | Marina | Marcar este horário? | Marcar |
| `pix` | Cobrança no Pix | Doce Maria (confeitaria) | Juliana | Enviar esta cobrança? | Enviar |
| `nota` | Chegou uma nota fiscal | Cantina da Praça (restaurante) | o fornecedor Hortifruti Bom Dia | Marcar esta conta a pagar? | Marcar |
| `lembrete` | Lembrete do dia | Clínica Sorriso | Carlos | Enviar os lembretes? | Enviar |
| `sumiu` | Cliente sumiu | Pet da Vila (banho e tosa) | Renata | Enviar esta mensagem? | Enviar |

Regras que todo roteiro segue, conferidas por `scenes.test.ts`: a primeira mensagem da Luvela no celular de fora
contém "assistente virtual (IA)" e o nome da empresa; esse celular tem no máximo cinco balões e 240 caracteres no
estado final; a parte que toca sozinha dura menos de 5.000 ms; há exatamente um cartão; sem emoji; os dias da semana
batem com "amanhã". Cada situação tem dois finais: o do ok e o do "Agora não".

### 7.2 Estados (`data-acao-stage`, com `data-scene` e `data-state`)

| Estado | Na tela | Legenda |
|---|---|---|
| `final` | A conversa terminada (o caminho do ok). É o HTML do servidor. | Você só confirma. O resto ela faz. |
| `playing` | A abertura, mensagem por mensagem. | (vazia) |
| `waiting` | O cartão com os dois botões de verdade. | Sua vez: toque em Marcar (ou Enviar) para confirmar. |
| `resolving` | O que vem depois do toque. | (vazia) |
| `done` | Terminou; aparece o ícone de ver de novo. | Pronto. Foi só um toque. |
| `declined` | O final do "Agora não". | Sem o seu ok, ela não faz. |

- **Toca sozinha uma vez:** na primeira vez em que o pé da conversa do dono (onde o cartão aparece;
  `[data-phone="dono"] [data-acao-foot]`) entra na janela com 80 px de folga, a cena `horario` toca até `waiting`
  (cerca de 4,5 s, medido) e para. Nunca passa disso sozinha. Assim as mensagens e o cartão aparecem onde o visitante
  está olhando: os celulares são altos, e com a regra antiga ("metade do palco à vista") a cena tocava abaixo da dobra.
- **Recarregar a página em cima da seção, voltar, ou abrir um endereço que já chega com `#acao`** mantém `final`, com
  o ícone de ver de novo à vista. Quem chega rolando ou clicando em "Em ação" vê a cena tocar.
- **Escolher uma situação ou pedir para ver de novo traz o palco para a tela** (`sections/acao/bring.ts`), pelo toque
  ou pelo teclado, e a cena toca onde o visitante vê. O alvo segue o layout de cada largura (seção 4.3): no computador,
  a fileira inteira dos celulares (com a coluna do título, das situações e da legenda ao lado); no tablet, das
  situações até a legenda; no celular, das situações até o seletor do baralho. No celular baixo, o lugar de verdade
  das situações é medido a partir do título, que nunca fica preso. A rolagem é suave (direta com "menos movimento") e
  só começa com a página parada. A cena que toca sozinha nunca rola a página. Desde 13/11/2026 o `bring.ts` recebe uma
  função que mede (`bringIntoView(measure, view, reduced)`, com `stageSpan({ head, pick, box, deck, hint })`).
- **Pausa:** a cena que tocou sozinha pausa com menos de 35% do palco à vista e retoma do mesmo passo. A que o
  visitante começou (uma pílula, o ver de novo) não pausa por isso: o palco está vindo para a tela. A aba escondida
  pausa as duas. Escolher outra situação cancela o que estava pendente.
- **Um toque antes de a ilha carregar não se perde:** se o visitante toca numa pílula antes de o React chegar, o
  `main.ts` guarda a escolha em `data-pending-pick` e a ilha toca essa situação assim que monta.
- **Economia de dados** (`saveData`): a ilha não carrega pela rolagem e nada toca sozinho. Um toque numa pílula
  carrega a ilha e a situação toca.
- **Sem rede, sem IA, sem armazenamento:** os roteiros são dados do pacote.
- **O baralho (abaixo de 768 px):** o celular que acabou de receber algo vem para a frente; `waiting` sempre traz o do
  dono. O aparelho de trás leva um véu da cor da tela (seção 4.3).

### 7.3 Teclado, leitor de tela, menos movimento

- Ordem do Tab: as cinco pílulas → os botões do cartão enquanto `waiting` → o seletor do baralho (celular) → o ícone
  de ver de novo. Todo o resto dentro dos celulares é inerte.
- Os botões do cartão são `<button>` de verdade, com nomes que dizem o que fazem ali ("Marcar (confirmar na cena)").
  Depois do toque, o foco vai para o recibo, ou para a resposta do "Agora não".
- Cada celular é um grupo com nome ("Celular da Marina: conversa com o Studio Bela", "Seu celular: app da Luvela").
  Um `role="log"` escondido recebe cada passo; as conversas visíveis não são regiões vivas (nada é lido duas vezes).
- **Menos movimento:** não toca sozinha; fica em `final`; as pílulas trocam conversas prontas na hora; sem pontinhos
  de digitação, sem botões no cartão, sem ícone de ver de novo.
- **Sem JavaScript:** a cena `horario` em `final`; as pílulas, o seletor e o ver de novo ficam escondidos; no celular
  (abaixo de 768 px) os dois aparelhos ficam empilhados, sem o véu. Desde 13/11/2026 quem faz isso é só o
  `<noscript>` de `web/site.html` (as regras `@media (scripting: none)` da seção saíram do `site.css`); ele ainda mira
  `[data-phone] > div` e `[data-phone] > p`, que hoje são `.lv-acao__tilt` e `.lv-acao__cap`.
- **Controles que dependem do script** (`[data-js-only]`: as pílulas, o seletor do baralho, os ícones de ver de novo, o
  seletor da nota, as setas, os planetas e o pausar da vitrine, "Me contar"; o pausar da órbita fica com `hidden` até
  o giro começar): só aparecem depois que o `main.ts` roda e põe a classe `js-on` na página. Se o script
  for bloqueado ou não carregar, nenhum controle morto fica à vista. Se só a ilha falhar ao carregar, ela ganha
  `data-island-failed`, os controles dela saem e a conversa pronta do servidor fica.

---

## 8. O kit (`web/src/site/ui/`)

Peças compartilhadas, todas renderizadas no servidor.

| Peça | O que é |
|---|---|
| `SiteLogo` | O logo desenhado (símbolo, assinatura, assinatura pequena, nome), em uma cor |
| `TwoTone` | Título em dois tons (`h1`, `h2` ou a frase de Confiança) |
| `SectionHeader` | Rótulo mono + `TwoTone` com o id `<id>-titulo` + frase |
| `Pill` | Pílula: adesivo, botão, ou o estado da vitrine (`tone="estado"`, nunca focável) |
| `PhysicalCard` | Cartão com material (branco, papel, luar, noite), espessura e sombra |
| `Phone` | O aparelho, 300 × 620 ou 262 × 540 px, titânio ou grafite; a tela é de quem chama. A tela corta o que passa dela com `overflow: clip`, sem virar uma área de rolagem (um foco não empurra a conversa para o lado) |
| `MainCta` | A ação principal. **O único lugar que conhece o estado do lançamento**: no app, "Criar conta grátis"; na vitrine, "Abre em breve" + "Ver a Luvela em ação" no herói e em Começar, e nada na navegação e nos planos |
| `SceneTag` | A etiqueta mono "A Luvela em ação" |
| `Icon` | Ícones genéricos do `lucide-react` |
| `ui/objects/` | `ApprovalCard`, `Receipt`, `NoticeCard`, `Bubble`, `PixCard`, `GenericQr`, `NotaFiscal`, `AgendaPage` |
| `ui/bits/` | `decode` e `tilt` (seção 9) |
| `ui/kit/KitSheet.tsx` | Uma folha com todas as peças, para conferir o kit de uma vez |

A bandeja numerada (`Tile`) saiu do kit em 13/11/2026, com a vitrine de "Tudo o que ela faz" (seção 4.5): a folha do
kit não tem mais o grupo "Azulejos".

O cartão do Pix não é um cartão de banco: sem chip, sem número, sem bandeira. O QR é um desenho fixo de 21 × 21 que
não codifica nada (um teste fixa o desenho).

O `ApprovalCard` desenha o símbolo pequeno direto do desenho da marca (`ui/brandSvg.ts`), sem passar pelo `SiteLogo`:
assim a ilha de "A Luvela em ação" não carrega os cinco cortes do logo (seção 13.2).

**Cores forçadas** (o "alto contraste" do Windows, `@media (forced-colors: active)`): o sistema tira fundos e sombras,
e era só por eles que as peças tinham contorno. Uma borda de 1 px devolve o limite de pílulas, cartões, bandejas,
balões, recibos, perguntas, molduras e telas dos celulares e pílulas da navegação; o botão ligado (`aria-pressed`) usa
as cores de seleção do sistema (`Highlight`); os cartões de trás do herói deixam de ser desfocados.

---

## 9. Poeira de dados e React Bits

**O motivo.** No universo da Luvela a poeira das estrelas é dado: 0s e 1s pequenos que se assentam em pontos e em
frases. A história é "o dado vira cuidado".

| Regra | Valor |
|---|---|
| Sinais | só "0" e "1", 12 px |
| Cor | luar sobre noite (herói); cinza (apagado), em IBM Plex Mono de 12 px, nos fatos do Cérebro; a fonte e o tom do próprio rótulo nos rótulos mono. Nunca verde, nunca urucum ou chama |
| Onde | 1. o céu do herói · 2. os fatos do Cérebro enquanto se resolvem · 3. os rótulos mono enquanto se resolvem. Em nenhum outro lugar |
| Movimento | Nunca chuva, nunca laço. O campo do herói é parado; as partículas tocam uma vez; o texto resolve-se uma vez |
| Acessibilidade | Todo dígito é `aria-hidden`. O texto de verdade está no HTML desde o começo. Com menos movimento e sem JavaScript: o texto final, sem resolver |

**`decode`** (`ui/bits/DecryptedText/decode.ts`): troca o texto de um elemento por 0s e 1s e revela da esquerda para
a direita, uma vez, mantendo o texto real para leitor de tela; no fim, devolve a marcação exata de antes. O realce
`reveal` chama em todo `[data-decode]` (350 ms); o Cérebro chama em cada fato (600 ms) e em "Me contar" (900 ms).
Enquanto roda, o que já se resolveu é um nó de texto e o que ainda é dígito fica num pedaço próprio,
`<span data-decode-rest>`: é por esse pedaço que o CSS desenha os dígitos do Cérebro na mono de 12 px
(`[data-fact-text] [data-decode-rest]`, em `site.css`).

**`tilt`** (`ui/bits/TiltedCard/tilt.ts`): uma mola amortecida em direção ao ponteiro, que só pede quadros enquanto
se move. Bandejas: até 4°. Celulares: só o reflexo do vidro. Nunca o giroscópio.

**O brilho do botão:** um destaque luar que percorre uma vez a borda do botão principal do app, no fim da história do
herói e a cada passagem do mouse ou foco. É CSS puro e só existe onde o navegador anima `@property` (o `main.ts` põe a
classe `at-prop` na página quando ele sabe). Nunca no estado "Abre em breve".

**React Bits** (reactbits.dev, de David Haz; licença MIT + Commons Clause: usar no nosso site pode, revender os
componentes não). O Luiz pediu a biblioteca como referência; ficamos com o **efeito** de cinco peças (Letter Glitch,
Decrypted Text, Tilted Card, Glare Hover, Star Border) e o código é nosso, sem React, sem `motion` e sem um segundo
contexto WebGL. `decode.ts` e `tilt.ts` foram escritos do zero a partir do comportamento descrito (o código original
não foi baixado), mantêm o cabeçalho de crédito e a pasta tem `LICENSE-react-bits.md`. Esse arquivo diz o que veio
de cada peça (os dígitos do herói são imagens de máscara em CSS, só a ideia do Letter Glitch), a regra para o dia em
que uma linha do código original for adotada (o cabeçalho do arquivo passa a ser `/*! … */`, com o ponto de
exclamação, para o aviso de copyright não ser apagado pelo minificador) e o que falta. O texto da licença que está lá
é a redação padrão e **ainda não foi comparado com o arquivo `LICENSE.md` original**: isso precisa de uma pessoa
(seção 15). Nada de three.js, cursor próprio, laço sem fim ou peça que tome a rolagem.

---

## 10. Os dois builds

| | Build do app | Vitrine |
|---|---|---|
| Comando | `npm --prefix web run build` | `npm --prefix web run build:vitrine` |
| Sai em | `web/dist/` (o app e `site.html`) | `web/dist-vitrine/` (fora do git) |
| Página | `site.html`, servida em `/` pelo backend a quem não tem sessão | `index.html`, para qualquer servidor de arquivos |
| Navegação | Entrar + Criar conta grátis | sem a pílula da direita |
| Ação do herói | **Criar conta grátis** | o estado **Abre em breve** + **Ver a Luvela em ação** |
| Linha de ação dos planos | presente | ausente |
| Pergunta do aplicativo | presente | ausente |
| Começar | "Por onde começamos?", caixa, sugestões, passagem | "Pode deixar, eu fico de olho." + o mesmo estado e link |
| Rodapé | as seções + Entrar, Criar conta grátis, Instalar no celular | só as seções |
| Links para `/entrar` e `/criar-conta` | presentes | nenhum, nem no HTML nem no JavaScript |
| Armazenamento, cookies, rede | `sessionStorage` (a passagem e a marca da segunda visita) | **nada**: sem `fetch`, sem cookie, sem estatística; todo pedido é um arquivo da própria pasta |
| Canonical, `og:url`, `og:image` | só quando o app tiver endereço (`BRAND.siteUrl`) | `https://luvela.com.br/` e `/og-image.png` |
| Todo o resto | igual: mesmas cenas, mesmo texto, mesmo movimento | |

**A pasta da vitrine** contém: `index.html` (a página pronta, com o CSS embutido e o preload das fontes), `assets/`
(os scripts do site e as fontes), `favicon.ico`, `favicon.svg`, `apple-touch-icon-180x180.png`, `og-image.png` (cópia
de `brand/social/og-image.png`), `robots.txt` e `sitemap.xml` para `https://luvela.com.br/`, e as cópias `.br` e `.gz`
de cada arquivo de texto. Neste modo o Vite tem uma entrada só, sem PWA, sem service worker e sem manifesto.

Em `assets/` também fica o arquivo `.css` que o Vite gera, mas a página nunca o pede: o estilo vai inteiro dentro do
HTML, nos dois builds, e o build falha se algum script do site passar a pedir uma folha de estilo (seção A.1).

`web/dist-vitrine` é refeita a cada `build:vitrine`. **Antes de publicar, rode o comando de novo**: a pasta que está
na máquina pode ser de um build antigo.

---

## 11. Do site para o cadastro (a passagem, só no build do app)

O texto que o visitante escreve em "Começar" vai para o cadastro pelo `sessionStorage` (`handoff.ts`): nunca na URL,
até 1.000 caracteres. "Criar conta grátis" leva a `/criar-conta`, que mostra "Seu pedido: …", e o app começa a
conversa com ele depois do cadastro ou do login, uma vez só. Nenhuma chamada de IA e nenhuma chamada a `/api` acontece
antes do cadastro. Enviar a caixa vazia mostra "Escreva um pedido ou escolha uma sugestão." e devolve o foco à caixa.
Na vitrine, `handoff.ts` e `chatClient.ts` não entram no pacote.

---

## 12. Acessibilidade

- Um `<h1>`; cada seção com o seu título; "Pular para o conteúdo"; foco visível (azul no claro, azul claro na noite),
  nunca debaixo das pílulas fixas.
- Canvas, poeira de dados, cartões do herói, objetos das bandejas e cartões de Confiança são decorativos
  (`aria-hidden`); o sentido está no texto. O palco do herói tem um nome que descreve a cena.
- Controles de verdade: as pílulas das situações, os botões do cartão, o seletor do baralho, o seletor da nota, "Me
  contar", as perguntas, a caixa de Começar. Sem JavaScript, o que não funcionaria fica escondido (`data-js-only`).
- "Menos movimento" entrega a página pronta e parada (seções 5.4 e 7.3).
- Cores forçadas (o "alto contraste" do Windows): cada peça ganha uma borda no lugar do fundo e da sombra que o
  sistema tira (seção 8).
- **O que foi conferido (13/11/2026):** axe no Chrome, na página inteira, pela suíte de ponta a ponta
  (`web/e2e/a11y.e2e.ts`), em 375, 768 e 1280 px: o topo como chega, a página inteira depois de rolar, a cena à espera
  do ok e a cena terminada, a nota lida, o Cérebro depois do "Me contar" e a versão parada (menos movimento). Mais o
  passeio de Tab: o primeiro foco é o "Pular para o conteúdo", e o foco aparece, não some da tela e não fica debaixo
  das pílulas. Resultado: 0 violações (seção A.4). Depois das três mudanças de 13/11/2026 a matriz também varre a
  órbita pausada e a vitrine na terceira tarefa: continua com 0 violações do axe, mas acusa os seis planetas da
  vitrine com 26 × 44 px de toque em 375 e 768 px (seção 15, item 9). Os testes de unidade também rodam o axe em jsdom nas seções
  (sem a regra de contraste). O Lighthouse deu acessibilidade 100 antes das correções e não foi rodado de novo
  (seção 13.2). **O que falta:** um leitor de tela de verdade, Safari e Firefox (seção 15).

---

## 13. Desempenho

### 13.1 Como a página carrega

O HTML já vem pronto, com o CSS embutido: o navegador não pede nenhuma folha de estilo, nos dois builds. O JavaScript
inicial (`main.ts`) é pequeno e só liga os realces sob demanda: `hero` depois do `load`, numa folga do navegador; os
outros (`scrub`, `reveal`, `tilt`, `faq`, `orbita`, `vitrine`, `nota`, `cerebro`, `chat`, `face`) quando a raiz
deles chega perto da tela. O React e a ilha só carregam quando "A Luvela em ação" entra na tela ou no primeiro toque
nela (com economia de dados, só no toque).

Nenhum pedaço carregado sob demanda importa a entrada do site: o que a entrada e esses pedaços usam em comum mora num
pedaço à parte, o `site-shared` (`manualChunks` em `web/vite.config.ts`). Antes, cada pedaço importava a entrada e
herdava o CSS dela na lista de dependências, e o navegador baixava e aplicava de novo a folha de estilo que já estava
embutida na página. O build agora falha se um pedaço do site importar a entrada ou listar um `.css` entre as
dependências (`web/vite-plugin-site.ts`).

**Decisão da direção da construção, em 13/11/2026: a ilha continua carregando só quando chega à tela.** A sugestão de
carregá-la uma tela antes foi recusada: a ilha começa a menos de uma tela do fim do herói, então o React seria pedido
já na abertura da página, no meio da história do herói.

### 13.2 Orçamentos e o que foi medido (13/11/2026)

| Item | Limite | Medido | |
|---|---|---|---|
| JavaScript inicial | 6 KB | na vitrine, 3,0 KB da entrada + 0,94 KB do `site-shared` | dentro |
| Motor do herói (carrega na folga) | 10 KB | 8,4 KB (+ 3,3 a 3,4 KB do cliente do herói) | dentro |
| Ilha "A Luvela em ação" | carrega só na tela | 16,03 KB (vitrine) · 14,43 KB (app), depois das três mudanças de 13/11 (eram 16,0 e 14,5; antes, 20,6 e 19,0). Mais o React (69,0 KB na vitrine), pedido só quando a ilha cruza a tela | dentro da regra |
| Clientes novos de 13/11 (carregam perto da tela) | sem limite próprio | `vitrineClient` 2,20 KB · `orbitaClient` 0,71 KB (o `notaClient` segue com 0,42 KB) | para registro |
| **HTML** | **50 KB** (era 30; decisão abaixo) | depois das três mudanças: 48.330 B (vitrine) · 49.338 B (app), medidos na revisão; 48.322 B (vitrine) e 49.329 B (app) no build da suíte de ponta a ponta, depois do ajuste dos alvos de toque da vitrine (seção 16). De manhã eram 47.031 e 48.092 | dentro, com pouca folga |
| Folha de estilo à parte | nenhuma | 0 B na rede, nos dois builds | dentro |
| Nós do DOM | 1.500 | 1.151 (vitrine) · 1.185 (app), cerca de, depois das três mudanças (eram 1.109 e 1.155) | dentro |
| LCP no celular | 2,5 s | 0,70 a 0,72 s nos dois builds, e o elemento é o H1 | dentro |
| CLS | 0,05 | 0 no passeio inteiro pela página | dentro |
| TBT no celular, na abertura | 150 ms | 4 a 11 ms (vitrine) · 0 a 147 ms (app) | dentro |
| Lighthouse no celular | desempenho 90; o resto 100 | **não foi rodado de novo depois das correções.** Antes delas: 100 / 100 / 100 / 100 nos dois builds, com `--disable-gpu` | a refazer |

**Como foi medido.** No Chrome, com o perfil de celular (janela de 390 × 844, processador 4 vezes mais lento, rede 4G
rápida) e renderização por software, três rodadas em cada build. Os tamanhos de arquivo são gzip.

**Outros números da mesma medição**, para registro:

- JavaScript baixado antes de a história do herói terminar: 18.550 B (vitrine) · 20.203 B (app).
- No passeio inteiro pela página: 107.682 B de JavaScript e 210.741 B de transferência total (vitrine); 118.220 B e
  222.008 B (app).
- TBT do passeio inteiro, com a rolagem e a hidratação da ilha: 314 a 336 ms (vitrine) · 436 a 468 ms (app).
- No computador (1440 × 900, vitrine): LCP de 0,18 a 0,21 s, CLS 0, TBT 0.

**Depois das três mudanças de 13/11/2026** ("A Luvela em ação" compacta, a órbita e a vitrine), medido na revisão,
nos dois builds, no Chrome sem tela com renderização por software:

- CLS 0 numa rolagem lenta pela página inteira, em 1440 × 900, 1366 × 768, 1024 × 768, 768 × 1024, 390 × 844 e
  360 × 640. Nenhum erro no console. Nenhuma rolagem lateral em 17 larguras de 360 a 1920 px.
- Fora da tela, nada anima em `#acao`, `#orbita` e `#tudo` (com a página no topo e no fim).
- O giro da órbita (5 s, em 1440 × 900 e 390 × 844): 60 quadros por segundo, o pior quadro com 17 a 18 ms, nenhuma
  tarefa longa.
- O arrasto da vitrine (seis rodadas de quatro arrastos): nenhuma tarefa longa em cinco rodadas, uma de 52 ms numa;
  o pior quadro com 50 a 83 ms no computador e 33 a 34 ms no celular (quadros soltos quando a tarefa do centro troca
  no meio do arrasto). Falta uma pessoa arrastar numa tela de verdade.
- Altura das seções `#acao` / `#orbita` / `#tudo` (igual com movimento e com menos movimento): 1440 × 900, 924 / 947 /
  1.024; 1366 × 768, 924 / 947 / 958; 1024 × 768, 844 / 840 / 854; 768 × 1024, 1.134 / 800 / 836; 390 × 844, 1.049 /
  661 / 792; 360 × 640, 1.046 / 658 / 787.
- O `contain-intrinsic-size` das seções continua em `auto 900px`.

**Decisão da direção da construção, em 13/11/2026: o CSS continua embutido na página e o limite do HTML passa de 30
para 50 KB (gzip).** Em palavras simples: com o estilo dentro da página há um pedido a menos e nada segura a primeira
pintura. Medido no perfil de celular, o texto principal aparece em 0,7 s e nada sai do lugar (CLS 0). O HTML mede
47.031 B na vitrine e 48.092 B no build do app. As duas regras da spec (CSS embutido e HTML até 30 KB) não cabiam
juntas: o CSS embutido pesa cerca de 16 KB e o corpo da página, cerca de 30 KB.

**A ressalva do Lighthouse.** As notas do Lighthouse são de antes das correções: ele não foi rodado de novo. Nesta
máquina, o Chrome sem tela com a placa de vídeo ligada tem uma tarefa de 1 a 5 s sem dono no começo, e a nota de
desempenho oscila entre 66 e 100. A tarefa aparece igual com todo o JavaScript do site bloqueado, então é o arranque
da placa de vídeo do Chrome sem tela, não a página. Os números da tabela são com renderização por software
(`--disable-gpu` nas opções do Chrome). Quem rodar o Lighthouse aqui usa essa opção: o script
`npm --prefix web run lighthouse` (`web/e2e/lighthouse.ts`) já a passa, e mede o site nos dois builds (o `/` do app
e a vitrine).

### 13.3 Regras do canvas

Um canvas só, decorativo, sem foco e sem capturar o ponteiro sobre texto ou botão. Densidade de pixels até 2. Para
fora da tela e em aba escondida, pausa. No fim da história, o motor é destruído.

---

## 14. SEO e cabeçalho

- Título: **Luvela · a IA no centro da sua empresa**.
- Descrição: **A Luvela atende seus clientes, organiza a agenda, cobra no Pix e te avisa do que importa. Uma IA que
  pede o seu ok. Comece grátis.** (na vitrine, sem "Comece grátis.").
- `theme-color` noite. JSON-LD `SoftwareApplication` com os três planos.
- Vitrine: canonical e `og:url` em `https://luvela.com.br/`, `og:image` em `/og-image.png` (1200 × 630), `robots.txt`
  liberando tudo e apontando o `sitemap.xml`, que tem um endereço só.
- A imagem de compartilhamento (`brand/social/og-image.png`) continua com a frase da marca, "A IA que aprende a sua
  empresa." O Luiz decidiu manter.

---

## 15. Em aberto

1. **Só foi testado no Chrome, neste computador.** Faltam Safari (inclusive no iPhone), Firefox, celulares de verdade
   e um leitor de tela. O CSS usa `:is()`, `mask-composite`, `@property` (atrás da classe `at-prop`), `overflow: clip`,
   `position: sticky` (o ícone de ver de novo do herói), `@media (scripting: none)` e
   `@media (forced-colors: active)`.
2. **O Lighthouse não foi rodado de novo depois das correções.** As notas de 100 da seção 13.2 são de antes delas.
3. **A licença do React Bits** em `ui/bits/LICENSE-react-bits.md` é a redação padrão de MIT + Commons Clause. Falta uma
   pessoa compará-la com o arquivo `LICENSE.md` do repositório do projeto (https://github.com/DavidHDev/react-bits) e
   acertar o ano e o nome do titular na linha de copyright, antes de publicar. Quem construiu o site não tinha acesso
   à rede.
4. **Dois alarmes falsos de contraste no axe DevTools.** Com o mouse em cima do herói, a partir de 1024 px de largura,
   a extensão acusa contraste insuficiente na segunda linha do H1 e na frase de apoio. É alarme falso: a "lanterna" do
   ponteiro é um elemento de verdade (um bloco luar) que só aparece através de uma máscara de CSS, num círculo em volta
   do ponteiro, e o axe não enxerga máscaras: ele lê o bloco inteiro como o fundo do texto. As varreduras da suíte de
   ponta a ponta deixam o ponteiro onde está, e por isso não caem nisso. Um conserto possível é desenhar a cor da
   lanterna num pseudo-elemento.
5. **O título.** "Sua empresa em órbita." pode soar como "distraída" para alguém. O planeta logo abaixo deixa o
   sentido literal; um teste de 5 segundos com donos de empresa resolveria.
6. **"O dinheiro cai direto na sua conta"** (bandeja 03; na pergunta 5, "O pagamento cai direto na sua conta") descreve como a cobrança no Pix vai funcionar.
   Aceito pelo Luiz como está.
7. **"Abre em breve" aparece duas vezes** na vitrine (no alto e no fim). Aceito pelo Luiz.
8. Acima de 1920 px de largura a poeira de dados para a 960 px de cada lado do centro (é tão fraca que a borda não
   aparece).
9. **Os seis planetas da vitrine têm 26 × 44 px de toque abaixo de 1024 px** (regra 9: 44 px). Com 44 px cada, as
   setas, os planetas e o pausar não cabem numa linha em 360 px. A decidir pela direção (por exemplo, sem as setas no
   celular, onde arrastar é nativo). A matriz de acessibilidade acusa isso no celular e no tablet.
10. **O arrasto da vitrine só foi medido no Chrome sem tela** (seção 13.2). Falta arrastar numa tela de verdade, e
    conferir a órbita e a vitrine no Safari e no Firefox (a órbita usa `cos()`, `sin()` e `@supports`; sem eles fica
    a versão parada).
11. **No celular, se o realce da órbita liga com o palco já na tela**, as fileiras paradas ficam até o palco sair da
    tela uma vez (assim nada troca à vista).

**Saíram desta lista em 13/11/2026:**

- **O peso do HTML.** Decidido: o CSS continua embutido e o limite passou a 50 KB (seção 13.2).
- **A suíte de ponta a ponta do site.** Foi reescrita para a versão 2, com a vitrine, e passou inteira (seção A.4).
- **O peso da ilha.** Consertado: o `ApprovalCard` desenha o símbolo pequeno direto, e a ilha caiu de 19,0 para 14,5 KB
  no build do app e de 20,6 para 16,0 KB na vitrine.
- **O clique perdido nas pílulas.** Consertado: o toque dado antes de o React chegar fica guardado em
  `data-pending-pick` e a situação toca quando a ilha monta (seção 7.2).
- **O ícone de ver de novo do herói metade abaixo da dobra em 1440 × 900.** Consertado: ele gruda a 16 px do fim da
  janela enquanto o fim do palco está fora dela (seção 5.2).

---

## 16. O que a construção mudou em relação à spec

A spec da versão 2 é de 12/11/2026 (com o adendo do React Bits). Cada diferença abaixo foi de propósito.

**Herói**
- Os dígitos da poeira e do cartaz são imagens de máscara na mono do sistema, não `<text>` em IBM Plex Mono (seção
  5.3). Mantém o H1 como LCP.
- Uma caixa a mais protege as linhas do texto na máscara da poeira (a elipse da spec deixava as pontas do H1
  descobertas). Por isso há menos dígitos do que o previsto no celular e no tablet (27 em 390 px, 41 em 768) e 98 em
  1440.
- O fim é disparado por um relógio aos 3,4 s de tempo visível. O motor devolve a placa de vídeo aos 2,6 s, logo
  depois do último quadro: soltar um contexto parado travava a página por até 0,2 s.
- Os cartões da frente aparecem com `filter: opacity()` em vez de `opacity` (a checagem de contraste do Lighthouse
  pegava um cartão no meio do pouso).
- Medidas ajustadas ao que foi medido: o cartão de aprovação do celular tem 200 × 134 px; a mensagem tem 184 px de
  largura no celular e 216 px nas outras larguras; a grade do crescente é de 5,5 px no computador e 5 nos outros; o
  traço da grade do planeta é de 7 px; o respiro de baixo do herói no celular é de 80 px (para caber o ícone de ver
  de novo). Abaixo de 375 px de largura a mensagem tem 148 px e o cartão de aprovação, 192 px: com as medidas de
  cima, o cartão cobria o fim da mensagem.
- Cada metade de órbita é um `<path>` de arco, não uma `<ellipse>`.

**A Luvela em ação**
- As mensagens entram com um deslize por `transform`, não abrindo a linha da grade (`grid-template-rows`): a técnica
  da spec deslocava o layout a cada quadro (0,08 de CLS em 360 px, acima do limite de 0,05).
- "Fica em `final` se já estava à vista" vale só quando a página **abriu ali** (recarregar, voltar, endereço com
  `#acao`). Lida ao pé da letra, a regra também travava quem chegava rolando antes de o React carregar.
- A cena toca sozinha quando o pé da conversa do dono entra na janela (com 80 px de folga), e não com metade do palco
  à vista, como na primeira construção: os celulares são altos, e a cena tocava abaixo da dobra.
- O ícone de ver de novo também aparece em `final`, quando o movimento é permitido.
- Um celular só na marcação, com o tamanho pequeno ampliado por CSS só numa janela de 1280 px de largura e 950 px de
  altura ou mais (desde 13/11/2026 a regra está no `site.css`; antes era a variante `alto:` do Tailwind, a partir de
  1024 × 950; `data-phone-size` sempre lê `sm`). A variante `alto:` ficou sem uso em `web/tailwind.site.config.js`.
- A legenda e o ver de novo ficam numa faixa de 44 px: abaixo do palco até 1023 px, na coluna da esquerda a partir de
  1024 px.
- O celular do dono nunca mostra uma mensagem escrita pelo dono; os cartões são lidos como "Luvela pede o seu ok:" e
  os recibos como "Recibo:".

**Outras seções**
- Cérebro: a coluna do texto tem 520 px a partir de 1280, para o título ficar em duas linhas.
- Confiança: o rótulo fica dentro do painel e não se resolve em dígitos (a regra proíbe dígitos ali). Os quatro
  cartões ficam numa grade de dois por dois até 1099 px e numa fileira só de 1100 a 1279 px (seção 4.7).
- Órbita: o campo de pontos atrás do título (e a máscara que abria um furo nele) saiu em 13/11/2026; as órbitas agora
  são as do palco (seção 4.4).
- Planos: três colunas a partir de 960 px, não de 1100 (em 1024 px as três cabem; empilhados, a seção ficava com quase
  1.900 px de altura). A página diz "limite de uso por mês" ("um uso por mês" lia como "uma vez por mês"). A nota de
  baixo dos cartões é Plus Jakarta Sans de 14 px, não mono de 12: como parágrafo de várias linhas, a mono era difícil
  de ler.
- Envelope: a rolagem é lida no corpo do envelope (`[data-envelope]`), não na caixa reservada; com a caixa, a aba
  abria antes de o envelope aparecer. Os cantos de cima são retos (a dobra).
- Começar: "Outra ideia", a dica que girava e a quarta sugestão saíram. A nota de privacidade é Plus Jakarta Sans de
  14 px, não mono de 12.
- A nota fiscal troca de face com um esmaecer de 200 ms mesmo com "menos movimento" (a única exceção à regra que zera
  as transições).

**Fundação**
- `SITE_MODE` vem da troca de texto `__SITE_MODE__`, não de `import.meta.env.MODE`.
- `og:image` só sai quando há endereço público (a vitrine).
- No build do app, a ação de "Começar" também mostra o link "Entrar".
- O limite do HTML é de 50 KB (gzip), não de 30: o CSS fica embutido na página (seção 13.2).

**Desvios aceitos pela direção da construção em 13/11/2026:** o texto "limite de uso por mês"; as duas notas (a dos
planos e a de privacidade do Começar) em Plus Jakarta Sans de 14 px, e não em mono de 12; os planos em três colunas a
partir de 960 px, e não de 1100; os aparelhos grandes de "A Luvela em ação" só numa janela de 1024 × 950 px ou mais
(passou a 1280 × 950 no ajuste da tarde, abaixo).

**13/11/2026, os três ajustes que o Luiz pediu depois de ver o site:** "A Luvela em ação" ficou compacta, com a escolha
e a conversa numa tela só (seção 4.3); "Na órbita da sua empresa" virou um sistema que gira em torno da Luvela, com as
pílulas entrando uma por vez (seção 4.4); e "Tudo o que ela faz" virou uma vitrine com uma tarefa por vez, no lugar
das bandejas empilhadas (seção 4.5). O que isso mudou em relação às regras e à spec, de propósito:

- A regra 8 da seção 1 ("o movimento toca uma vez e para sozinho; não há botão de pausar") deixou de valer para a
  órbita e a vitrine: as duas se mexem enquanto estão na tela e cada uma tem um botão pequeno de pausar.
- A regra de não baixar contraste com opacidade foi flexibilizada só para as pílulas do fundo da órbita: tinta 0,62,
  ainda AA (cerca de 4,9:1). Um ponto da órbita pode aparecer de leve através de uma pílula do fundo.
- No celular, as pílulas da órbita passam logo abaixo do planeta e voltam logo acima dele, e não na frente: por cima
  dele, parecia uma batida. O palco do celular tem 272 px (o pedido era cerca de 300).
- As vizinhas da vitrine ficam em 0,75 da escala, então o texto delas aparece abaixo de 12 px (cerca de 9,7 px no
  celular, 10,4 no tablet e 11,7 de 1024 a 1279 px; 12 ou mais a partir de 1280 × 880). São desenho, `aria-hidden`, e
  o mesmo texto fica inteiro quando a tarefa chega ao centro. A decidir pela direção.
- Os aparelhos grandes de "A Luvela em ação" só numa janela de 1280 × 950 px ou mais: de 1024 a 1279 px as duas
  colunas não cabem com eles.
- As setas e os pausar da vitrine e da órbita passaram de 40 e 36 px para 44 px de largura de toque (o desenho, de 32
  e 28 px, não mudou), para cumprir a regra 9. Os seis planetas da vitrine continuam com 26 × 44 px abaixo de
  1024 px (a partir dele têm 84 px): ainda abaixo dos 44 px da regra 9, a decidir (seção 15).

---

## A.1 Arquitetura

- **Build e pré-renderização.** O Vite builda `site.html`; no fim, `vite-plugin-site.ts` renderiza
  `src/site/entry-server.tsx` em Node (React no servidor) e grava a página pronta, com o CSS do site embutido (Tailwind
  próprio, `tailwind.site.config.js`), o preload das fontes e as cópias `.br` e `.gz`. O build falha se o render
  quebrar, se um `id` se repetir, se um pedaço do site importar a entrada do site ou se algum deles listar um `.css`
  entre as dependências (o estilo já vai embutido; seção 13.1). Na vitrine a página vira `index.html` e entram
  `og-image.png`, `robots.txt` e `sitemap.xml`.
- **Pedaços.** `manualChunks`, em `vite.config.ts`, cria o pedaço `site-shared`: o que a entrada do site e os pedaços
  carregados sob demanda usam em comum (o ajudante de preload do Vite, a chave da segunda visita e, na vitrine, a
  marca). Assim nenhum pedaço precisa importar a entrada. O React continua num pedaço próprio.
- **Realces** (`main.ts`). `data-enhance` aceita uma lista (`data-enhance="hero scrub"`). Os da fundação: `hero`,
  `scrub`, `reveal`, `tilt`, `faq`. Os das seções são achados pelo nome do arquivo: `sections/<pasta>/<nome>Client.ts`
  vira o realce `<nome>` (`orbita`, `vitrine`, `nota`, `cerebro`, `chat`, `face`). Na vitrine, `chatClient.ts` fica
  fora do pacote.
- **Ilha.** `islands.ts`: `ISLAND_NAMES = ['acao']`. O `main.ts` chama `hydrate.tsx` quando a caixa da ilha cruza a
  tela (sem margem: seção 13.1) ou no primeiro toque ou foco dentro dela; com economia de dados, só no toque ou no
  foco. `hydrate.tsx` hidrata `AcaoStage` e marca `data-hydrated="true"` de dentro do React, num efeito, depois do
  primeiro commit: quando a marca aparece, a árvore já é dele. Uma diferença entre o HTML do servidor e o do navegador
  fica anotada em `data-hydration-error`, em qualquer modo (os testes de ponta a ponta conferem que a marca não
  existe). Um toque numa pílula antes disso fica em `data-pending-pick`; se a ilha não carregar, ela ganha
  `data-island-failed`.
- **Rolagem.** `enhance/scrub.ts` escreve `--p` em `[data-scrub="hero|rise|open"]` com um ouvinte passivo e um quadro
  de animação, só enquanto o elemento está na tela. O servidor escreve o valor de repouso (`--p:0` no herói, `--p:1`
  nos outros). Com menos movimento, fica no repouso. Dispara `scrub:end` quando `--p` chega a 1 pela primeira vez (a
  piscada escuta).
- **Servidor do app** (`app/core/web_build.py`). Olha só o cookie de sessão em `/`: sem ele, `site.html`; com ele, o
  app. Mesma CSP nas duas respostas.

## A.2 Arquivos (`web/src/site/`)

| Caminho | O que é |
|---|---|
| `Site.tsx`, `entry-server.tsx`, `prerender.ts`, `head.ts` | A página, o render no servidor e o cabeçalho |
| `main.ts`, `hydrate.tsx`, `islands.ts`, `Island.tsx` | O cliente inicial e a ilha |
| `brand.ts`, `site.css`, `ui/tokens.ts` | Nome, modo, cores, fontes; o CSS do site |
| `data/sections.ts`, `data/cenario.ts`, `data/plans.json` | Seções, nomes fictícios, preços (gerado) |
| `data/features.ts`, `data/metrics.json`, `data/metrics.ts` | Mantidos para o script de métricas; a página não lê mais |
| `hero/` | `system.ts` (geometria), `dust.ts` e `digits.ts` (poeira de dados), `config.ts` (a história), `HeroSection.tsx`, `HeroStage.tsx`, `heroClient.ts`, `cardVars.ts`, `seen.ts` |
| `particles/` | O motor: `engine*.ts`, `core.ts`, `formations.ts` (`ceu` e `planeta`), `timeline.ts`, `glyphs.ts`, `poster.ts`, `plan.ts`, `sampler.ts` |
| `enhance/` | `anchors.ts`, `scrub.ts`, `reveal.ts`, `tilt.ts`, `faq.ts`, `prefs.ts` |
| `ui/` | O kit (seção 8) |
| `sections/Nav.tsx`, `sections/Hero.tsx` | Navegação e herói |
| `sections/acao/` | `Acao.tsx`, `AcaoStage.tsx` (a ilha), `scenes.ts`, `player.ts`, `useScenePlayer.ts` (o relógio e a visibilidade), `bring.ts` (traz o palco para a tela depois de uma escolha), `Picker`, `Thread`, `CustomerScreen`, `OwnerScreen`, `Aura` |
| `sections/orbita/`, `tudo/`, `cerebro/`, `confianca/`, `planos/`, `perguntas/`, `comecar/`, `rodape/` | Uma pasta por seção, com os dados e o cliente dela |
| `handoff.ts` | A passagem para o cadastro (só no build do app) |

Fora de `src/site/`: `web/site.html`, `web/vite-plugin-site.ts`, `web/vite.config.ts`, `web/tailwind.site.config.js`.

## A.3 Ganchos para testes

`data-hero-card`, `data-phase` (`playing` ou `done`), `data-engine` (`webgl`, `canvas2d` ou `static`),
`data-started-at` e `data-done-at` (o começo e o fim da história), `data-hero-replay` (o único botão do herói,
escondido até o fim) · `data-island="acao"` com `data-hydrated="true"` (posto pelo React depois do primeiro commit),
`data-hydration-error` (não deve existir), `data-island-failed` e `data-pending-pick` · `data-acao-stage`,
`data-scene`, `data-state`, `data-scene-pick`, `data-phone="cliente|dono"` com `data-deck="front|back"`,
`data-acao-thread`, `data-acao-foot` (o pé de cada conversa; o do dono dispara a cena sozinha), `data-msg` com
`data-from`, `data-acao-confirm`, `data-acao-decline`, `data-acao-focus`, `data-acao-replay`, `data-acao-front`; a ilha
é `div.lv-acao` com `header.lv-acao__head` (o `#acao-titulo`), o grupo "Situações" (`.lv-acao__pick`) e o palco; cada
coluna de celular é `.lv-acao__col` com `.lv-acao__tilt` e `.lv-acao__cap` · `section#orbita[data-enhance="reveal
orbita"]` com o palco `[data-orbit-stage]` e os estados `data-orbit` (sem ele: parado; `ready`: recolhidas no
planeta, só com o palco fora da tela; `run`: entrada e giro; `spin`: giro sem entrada), `data-orbit-off` e
`data-orbit-paused`; `button[data-orbit-toggle]` ("Pausar a órbita", `aria-pressed`, com `hidden` até o giro);
`ul[data-orbit-pills]` com onze `li` (`data-ring="in|out"`, `--s`, `--i`); `[data-orbit-rings="back|front"]` e
`[data-orbit-planet]` (decoração) · a vitrine `[data-enhance="vitrine"]` com `data-auto="run|hold|off|none"`,
`data-drag` e `data-fade`; `ul[data-vitrine-track]` (seis `li`, `data-current` na do centro, `--d` e `--a`);
`button[data-vitrine-go="0"…"5"]` com `aria-current`; `button[data-vitrine-step="-1|1"]`; `button[data-vitrine-auto]`;
`data-tile="01"…"06"` (agora no objeto, `.vt__float`), `data-tile-alt="01"…"06"`, `data-nota`, `data-nota-pick`,
`data-nota-face` · `data-moon` com `data-facts` · `data-decode` (o texto que se resolve) e
`data-decode-rest` (a parte ainda em dígitos, só enquanto ele se resolve) · `data-envelope` (o corpo do envelope, onde
fica `--p`) e `data-envelope-box` (só a caixa reservada) · `data-scrub` · `data-light="heroi|cerebro|comecar"` ·
`data-js-only` (os controles que dependem do script) e a classe `js-on` na página.

Para quem escreve teste de navegador:

- Depois de um clique em âncora, espere a rolagem assentar antes de medir: a página pode mirar de novo por até 4 s
  depois do clique, e confere o destino mais uma vez 1,2 s depois de chegar.
- A cena só toca sozinha quando o pé da conversa do dono entra na janela com 80 px de folga (`scrollToStage`, em
  `web/e2e/support/site.ts`, rola até lá). Uma pílula ou o ver de novo trazem o palco para a tela por conta própria,
  e a cena que o visitante começou não pausa fora da tela.
- Antes de agir na ilha, espere `data-hydrated="true"`: a marca só aparece quando a árvore já é do React.
- O estado escondido do Cérebro é `#cerebro [data-off]` (o herói usa `data-off` para outra coisa).
- Com a página parada, não existe nó de texto só com dígitos em lugar nenhum: os do herói são imagens de máscara, e
  os do Cérebro e dos rótulos só existem enquanto o texto se resolve.
- Nas varreduras do axe no site, deixe o ponteiro onde está (`pointer: 'keep'`, em `web/e2e/support/audit.ts`): o
  canto da janela é o herói, e o ponteiro em cima dele acende a lanterna (seção 15, item 4).
- A matriz de acessibilidade (`a11y.e2e.ts`) varre o site a 375 px, a largura de celular da suíte; o `site.e2e.ts`
  usa 390 px.
- A partir de 1024 px, `[data-acao-stage]` é `display: contents` (não tem caixa): meça a caixa dos celulares
  (`.lv-acao__box`), nunca o palco.
- O texto de cada botão de situação traz o nome curto e o inteiro (o curto é `aria-hidden`): procure pelo nome
  acessível (`getByRole('button', { name })`), nunca pelo texto exato.
- A vitrine troca sozinha a cada 5 s enquanto está na tela: um teste que fica parado nela vê a tarefa mudar. Um
  clique de script sem ponteiro, tecla ou foco não para a troca; um clique de verdade, uma tecla ou o foco param.
- A órbita pausa com o ponteiro em cima do palco: depois de clicar no botão dela, tire o ponteiro de lá antes de medir
  o giro.

## A.4 Como rodar e conferir

Tudo da raiz do projeto. Os testes e os builds não tocam no `app.db`, no `.env` nem nas portas 8000 e 5173.

```bash
npm --prefix web run test -- src/site          # testes de unidade do site (46 arquivos; 706 testes em 13/11/2026)
npm --prefix web exec --no -- tsc -b web       # tipos
npm --prefix web run lint                      # ESLint
npm --prefix web run build                     # app + site.html em web/dist
npm --prefix web run build:vitrine             # a vitrine em web/dist-vitrine
.venv/Scripts/python.exe scripts/site_metrics.py plans --write   # regenera data/plans.json do catálogo do servidor
E2E_PORT=8150 npm --prefix web run e2e:site    # o site de ponta a ponta, nos dois builds (usa o Chrome instalado)
E2E_PORT=8150 npm --prefix web run e2e         # a suíte inteira: cadastro, acessibilidade, fluxos e site
```

Ver o site enquanto mexe: `npm --prefix web run dev` e abra `http://localhost:5173/site.html`. Ver como vai para o ar
no app: build, backend na porta 8000 e `http://localhost:8000/` numa janela anônima. Ver a vitrine: os passos estão em
`web/README.md` ("A vitrine").

**Os testes de ponta a ponta do site** (`web/e2e/site.e2e.ts`, reescrito para a versão 2) são 40 (eram 27 antes das
três mudanças de 13/11/2026). Eles sobem um build
novo numa pasta temporária, com banco próprio, e usam o Chrome instalado (detalhes em `web/e2e/README.md`). No build
do app, conferem: a história do herói, que termina sozinha no prazo, e o ver de novo; as âncoras, cinco vezes cada,
parando a até 2 px do lugar; a cena de "A Luvela em ação" (o ok, o "Agora não", as cinco situações, o caminho só
pelo teclado e o baralho no celular; a escolha e a conversa numa tela só em 1366 × 768, 1440 × 900, 390 × 844 e
360 × 640; as situações em até duas linhas, com o nome curto no celular); a vitrine (uma tarefa no centro; planetas,
setas, teclado, arrasto e um toque numa vizinha; a troca a cada 5 s, o mouse em cima, o pausar e o primeiro gesto); o
seletor da nota na tarefa 04; a órbita (as onze uma vez só, a entrada uma por vez, o giro só na tela, o mouse e o
botão que pausam, a mesma altura parada e girando, as onze em fileiras a 390 px); nada animando nas três seções fora
da tela; o Cérebro (os fatos que se resolvem e o "Me contar"); as
perguntas; o envelope; a passagem do pedido para o cadastro; uma luz por seção; a página inteira em 390, 768 e
1280 px, sem nenhum texto abaixo de 12 px; nenhuma rolagem lateral de 360 a 1920 px; a página sem JavaScript (com a
vitrine rolando para o lado e a órbita parada, também a 390 px); a versão com menos movimento (a vitrine não troca
sozinha, a órbita não gira); e o `/` com sessão, que mostra o app. Na **vitrine**, que o teste builda e serve como arquivos
(`web/e2e/support/vitrine.ts`): nenhum link de conta, "Abre em breve" exatamente duas vezes e nunca como link ou
botão, nenhuma caixa de texto, nenhum pedido para fora nem pedido que falhe, nenhum pedido de `.css`, nenhuma escrita
em cookie ou no armazenamento do navegador, nenhuma violação da política de segurança (CSP) e nenhum
`[data-hydration-error]`.

**Resultado em 13/11/2026**, na suíte inteira: 138 testes passaram e nenhum falhou (cadastro 1, acessibilidade 93,
fluxos 17, site 27). O resumo de acessibilidade da mesma rodada: 107 varreduras e 0 violações do axe. Dessas, 99 são
da matriz de 375, 768 e 1280 px (em cada largura, 29 telas e estados com o axe e 4 passeios de Tab, do site e do app)
e 8 são da lua do uso do mês do app, a 390 e 1440 px. O Lighthouse não entrou nessa rodada (seção 13.2).

**Resultado em 13/11/2026, à tarde, depois das três mudanças** (só os projetos do site e da acessibilidade, com
`E2E_PORT=8150`): `npm run e2e:site` passou inteiro, 41 testes (o cadastro e 40 do site), nenhuma falha, nenhum
instável, nenhum pulado. `npm run e2e:a11y`: 97 testes, 85 passaram e 12 falharam, nenhum instável, nenhum pulado. As
12 falhas são todas a mesma: os seis planetas da vitrine com 26 × 44 px de toque, nos seis estados do site a 375 e a
768 px (seção 15, item 9). As varreduras gravadas foram 105, com 0 violações do axe. **Não foram rodados nessa
rodada:** os fluxos do app (`npm run e2e:flows`), o Lighthouse, Safari, Firefox, um celular de verdade e um leitor de
tela.

O que conferir na vitrine antes de publicar (a lista completa está em `web/README.md`): a página abre sem nenhum
pedido que falhe e sem nenhum pedido para outro endereço; "Abre em breve" aparece exatamente duas vezes e não é
clicável; não há "Entrar", "Criar conta" nem caixa de texto; depois de passear pela página inteira, `document.cookie`
é vazio e `sessionStorage` e `localStorage` têm tamanho 0.

## A.5 Referências

- A spec da versão 2, o roteiro criativo e o adendo do React Bits (12/11/2026) foram documentos de trabalho da
  construção; este arquivo é o que fica.
- Marca: `brand/README.md`, `brand/persona/README.md`, `docs/LUVELA_MARCA.md`.
- Uso do mês (a lua dos planos): `docs/MIRA_PRODUCT.md` §5.
- Referências de design da versão 1 e da versão 2: `docs/MIRA_UI_REFERENCES.md`.
