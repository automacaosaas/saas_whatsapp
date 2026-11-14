# Marca Luvela

Identidade visual da Luvela, versão 1 (09/11/2026), **aprovada pelo Luiz em 09/11/2026**. Abra `board.html` no navegador para
ver tudo numa página. O resumo em linguagem simples está em `docs/LUVELA_MARCA.md`.

**A ideia:** a lua deitada segura uma luz acesa. Lua + vela, as duas luzes da noite, e "velar": cuidar, ficar de
olho. São só três círculos (lua de raio 50; corte de raio 40 a 20 do centro, girado 22°; luz de raio 10 no colo).

## Regras curtas

- **Uma luz por peça.** O ponto quente aparece uma vez só: no símbolo, ou na antena do robô.
- **No claro, a luz é urucum `#D9481C`. No escuro, ela acende e vira chama `#F5A23A`.**
- O nome é sempre o arquivo desenhado, nunca digitado com uma fonte.
- Respiro: a altura do x do nome em volta da assinatura. Mínimo: símbolo com 16 px; assinatura horizontal ou vertical
  com 80 px de largura (20 mm impressa).
- Até 31 px use o corte pequeno do símbolo; de 32 a 63 px, o médio; daí para cima, o mestre. Vale também em uma cor
  (`symbol-small-black.svg` etc.).
- Assinatura horizontal com menos de 30 px de altura (o menu do site tem 22 px, a assinatura de e-mail também é
  pequena): use `lockup-horizontal-small`. Em uma cor, a luz do corte mestre gruda na lua nesse tamanho; a do corte
  pequeno não. No menu do site, todas as partes em noite (uma luz por tela: no site ela fica com o conteúdo; veja
  `persona/README.md`).

## Arquivos

### `logo/` (só caminhos, sem fonte, sem `transform`, viewBox justo)

O viewBox encosta na tinta em cima, embaixo e dos lados. Nos símbolos, a largura é sempre 100 (o diâmetro da lua).

| Arquivo | O que é |
|---|---|
| `symbol.svg` | O símbolo (lua noite, luz urucum), para fundo claro. Traz a construção em `<desc>`. |
| `symbol-on-dark.svg` | O símbolo para fundo escuro (lua luar, luz chama). |
| `symbol-black.svg`, `symbol-white.svg` | Em uma cor: preto e branco. |
| `symbol-medium.svg` (+ `-on-dark`, `-black`, `-white`) | Corte médio, para 32 a 63 px (lua mais grossa, luz maior). |
| `symbol-small.svg` (+ `-on-dark`, `-black`, `-white`) | Corte pequeno, até 31 px (no favicon de 16 px: luz de 3 px e folga de 1,5 px). |
| `wordmark.svg` (+ `-on-dark`, `-black`, `-white`) | O nome "luvela" desenhado. |
| `lockup-horizontal.svg` (+ `-on-dark`, `-black`, `-white`) | Símbolo + nome lado a lado: a lua apoia na linha de base e a ponta chega quase ao topo do "l"; vão de 0,62 x entre a lua e o nome. |
| `lockup-horizontal-small.svg` (+ `-on-dark`, `-black`, `-white`) | A mesma assinatura, com a lua do corte pequeno no mesmo lugar: para menos de 30 px de altura. |
| `lockup-vertical.svg` (+ `-on-dark`, `-black`, `-white`) | Símbolo em cima (44% da largura do nome), nome embaixo, vão de 0,5 x. |

### `icons/`

| Arquivo | O que é |
|---|---|
| `app-icon.svg` | Ícone mestre: fundo anil-noite no formato da cabeça do robô (superelipse n = 4), lua luar, luz chama. O desenho cabe num círculo de 60% do lado. |
| `app-icon-square.svg` | O mesmo em quadrado sangrado (iOS e lojas aplicam a máscara). |
| `favicon.svg` | Favicon (corte pequeno). |
| `favicon.ico` | Favicon para navegador antigo (16, 32 e 48 px dentro). |
| `favicon-16.png`, `favicon-32.png`, `favicon-48.png` | Favicons em PNG (16: corte pequeno; 32 e 48: corte médio). |
| `apple-touch-icon.png` | 180 × 180, quadrado sangrado (o iPhone arredonda). |
| `icon-192.png`, `icon-512.png` | Ícones do app instalado (PWA, propósito "any"), com o formato e cantos transparentes. |
| `icon-1024.png` | 1024 × 1024 sangrado, para lojas. |
| `maskable-icon.svg`, `maskable-icon-512.png` | Ícone mascarável do Android: o desenho fica dentro do círculo seguro (80%), com sobra. |
| `whatsapp-profile.svg`, `whatsapp-profile-640.png` | Foto de perfil do WhatsApp (640 × 640). O WhatsApp corta em círculo; o desenho fica com folga em volta. |

### `social/`

| Arquivo | O que é |
|---|---|
| `og-image.png`, `og-image.svg` | Imagem de compartilhamento 1200 × 630: assinatura vertical, "A IA que aprende a sua empresa." e "Assistente de IA para pequenas empresas". O SVG traz as fontes embutidas (Newsreader e IBM Plex Mono, OFL); o logo dentro dele é o mesmo da pasta `logo/`, reduzido (o `transform` está comentado). |
| `avatar.svg`, `avatar-800.png` | Avatar para redes sociais (Instagram, LinkedIn, Google). |

### `tokens/`

| Arquivo | O que é |
|---|---|
| `colors.json` | A paleta (marca, luz, neutros, interface, avisos, escuro), o uso de cada cor e o contraste WCAG de cada par usado. |
| `colors.css` | As mesmas cores em variáveis CSS (`--luvela-*`), com papéis (`--luvela-cor-*`) e um tema escuro opcional (`data-tema="escuro"`). |
| `typography.md` | O nome desenhado e as três fontes livres (Newsreader, Plus Jakarta Sans, IBM Plex Mono). |

### `persona/`

O rosto da assistente no estilo da marca (variante cheia, pontos, escuro e piscadinha), `estados.png`,
`lua-de-pontos.svg` e `README.md` com a especificação do rosto, já integrada no app e no site.

### `inpi/`

| Arquivo | O que é |
|---|---|
| `simbolo-inpi.jpg` | O símbolo em preto no branco, 945 × 945, para o pedido de marca figurativa. |
| `assinatura-inpi.jpg` | A assinatura horizontal em preto no branco (se quiser também a marca mista). |

### `board.html`

A prancha da marca numa página só (SVG e CSS em linha, fontes embutidas, nenhum pedido externo): a história, o
sistema do logo, respiro e tamanhos mínimos, cores e contraste, tipografia, o ícone na tela do celular, o WhatsApp, o
cabeçalho do site, o rosto da Luvela e o faça e não faça.

## De onde veio

Nove propostas em três caminhos (rosto, luz de vigília, nome com luz) foram julgadas por dois avaliadores (agentes de
IA, não clientes: o teste com donos de verdade está em `docs/LUVELA_MARCA.md`). A lua deitada que segura a luz (B1
"Berço") teve a maior nota somada e ficou entre as duas primeiras dos dois. Dela ficaram a ideia e os três círculos,
refinados: 22° de inclinação (parece "lua" antes de "sorriso"), corte mais fino, luz mais funda no colo e três cortes
ópticos. Da "Piscadinha" (A2) veio a personalidade: a piscadinha do robô e as suas regras. Do "Pingo nos is" (C1)
veio o desenho das letras do nome, mais largo e mais forte, sem o pingo (a luz é uma só).

Ferramentas: SVG gerado por código próprio (círculos e arcos no símbolo; as letras por um motor de traço próprio,
depois unidas e ajustadas em curvas), renderizado no Chrome instalado (Playwright) para conferir em tamanho real. Sem
geração de imagem por IA e sem ferramenta paga. Os scripts de geração ficam fora do repositório.

Revisão (09/11/2026): o viewBox dos símbolos, da assinatura vertical e da lua de pontos tinha uma folga em cima (a
caixa contava a ponta afiada que o arredondamento corta); agora encosta na tinta. A largura do nome e das assinaturas passou a cobrir a
ponta do "a" (antes cortava 0,1). Entraram os cortes pequeno e médio em uma cor e a assinatura horizontal pequena. O
desenho do símbolo, do nome, dos ícones e das proporções das assinaturas não mudou.
