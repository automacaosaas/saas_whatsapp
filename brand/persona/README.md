# O rosto da Luvela

Especificação curta do robô assistente (o rosto do site e do app) no estilo da marca, aprovada pelo Luiz em
09/11/2026. É a referência da integração no app e no site, que já foi feita (`web/src/components/robot/`).

![Estados do rosto](estados.png)

## Como o rosto se liga ao símbolo

O símbolo é **a lua deitada que segura a luz**. O rosto é feito das mesmas peças:

| No símbolo | No rosto |
|---|---|
| A lua deitada (crescente) | O **sorriso**: o mesmo crescente, sem a inclinação de 22°. |
| A lua, de cabeça para baixo | A **pálpebra fechada** da piscadinha e do "feito". |
| A lua cheia | Os **olhos**, em repouso. |
| A luz (urucum no claro, chama no escuro) | A **luz da antena**. É a única luz do rosto. |
| O ícone do app (superelipse anil-noite) | A **cabeça**: a mesma forma. |

No site (versão 2, 13/11/2026) a história do herói mudou: agora é "o céu vira o planeta" (0s e 1s viram pontos, os
pontos viram a lua que segura a luz), sem o rosto. O rosto aparece uma vez, no cartão que sai do envelope em
"Começar", e é ali que ela dá a piscadinha (`docs/MIRA_SITE.md`, seções 5 e 6).

## Geometria

É a de `web/src/components/robot/geometry.ts`, sem mudar nenhum número de posição: viewBox `0 0 120 120`, cabeça
superelipse n = 4 em (60, 70) com raios 46 × 40, olhos em (43, 66) e (77, 66), antena com a ponta em (60, 10,83)
(pontos) ou (60, 13) (cheia). Muda só o desenho de três partes e as cores:

| Parte | Antes (Mira) | Luvela |
|---|---|---|
| Cabeça, variante cheia | degradê azul → verde | anil-noite `#14215A` chapado (no escuro, anil `#1B2B6E`) |
| Orelhas, variante cheia | `#1D4ED8` | noite `#0B1530` (no escuro, anil-noite) |
| Haste, variante cheia | tinta | anil-noite (no escuro, anil) |
| Olhos, variante cheia | anel branco e pupila | disco luar `#F6EDD8` de raio 10 e pupila noite de raio 4,4, em repouso a (+2,1; −1,9) |
| Olhos, variante pontos | disco com a aurora, anel e pupila | disco noite de raio 12,5 e brilho luar de raio 3,9, em repouso a (+2,4; −2,2) (as partículas dos olhos passam da classe azul/verde para tinta) |
| Boca | traço `M51 90 Q60 97 69 90` | **lua deitada** preenchida: lua de raio 11 com a base em y = 95,5, corte de raio 0,84 × 11 a 0,34 × 11 acima, pontas de raio 1,3 (no "feito", raio 12,5 e base em 97) |
| Piscadinha e "feito" | arco `EYE_ARC` | **pálpebra de lua**: crescente de raio 9,6 (cheia) ou 11,5 (pontos) com o corte embaixo |
| Luz da antena | urucum | urucum `#D9481C` no claro, chama `#F5A23A` no escuro; verde no "feito" (600 ms); cinza `#7A7970` no erro |

Os SVGs desta pasta são a referência exata (`data-part` igual ao `RobotFace`: `head`, `ears`, `stem`, `tip`,
`eye-left`, `eye-right`, `pupil-left`, `pupil-right`, `mouth`).

## Estados

| Estado | Olhos | Boca | Luz |
|---|---|---|---|
| Repouso | luas cheias, olhando para cima e à direita | lua deitada | acesa |
| Piscadinha (gesto, 400 ms) | o esquerdo vira a pálpebra de lua | lua deitada | acesa |
| Feito | as duas pálpebras de lua | lua deitada maior | verde por 600 ms |
| Pensando | pupilas menores, para cima | reta | 40% |
| Ouvindo | pupilas maiores, no centro | "o" pequeno | pulsa com a voz |
| Falando | piscam em palavra longa | elipse que abre e fecha | acesa |
| Não deu | traços retos | lua de cabeça para baixo | cinza; rosto a 75% |

## A piscadinha: regras de tom

É a assinatura dela: "pode deixar, eu fico de olho". Cumplicidade calma, nunca paquera.

- **Pisca:** ao se apresentar ("Oi! Eu sou a Luvela, uma IA."; no site, quando o cartão termina de sair do envelope em
  "Começar") e quando conclui uma tarefa ("Anotado", "Lembrete criado").
- **Nunca pisca:** ao pedir o ok do dono para algo sensível, ao mostrar dinheiro, imposto ou nota fiscal, e quando
  algo deu errado.
- Sem cílios, sem boca de beijo, sem bochecha rosada. Em repouso, os dois olhos ficam abertos.
- Teste antes de lançar: mostrar a piscadinha a 5–8 donos de salão e restaurante por 5 segundos e perguntar "o que
  essa carinha está dizendo?". Bom: "pode deixar", "está tudo certo". Alerta: "paquera", "malandragem".

## Uma luz por tela (recomendação para o site)

O site permite a luz quente uma vez por tela, e a navegação é fixa. Por isso o logo da navegação vai **em uma cor**
(noite) e a luz fica com o conteúdo. É o padrão de mymind, Mora, Equals, Intercom e Clay no Mobbin (logo em uma cor no
menu, a cor de destaque em outro lugar; Ada, Coda e Frontify fazem o mesmo). Na versão 2 do site são três luzes na
página inteira: a do planeta do herói (chama, sobre a noite), a da lua do Cérebro e a antena do robô em "Começar"
(urucum, sobre o claro). O rodapé também usa o logo em uma cor. O logo em cores aparece no ícone, no WhatsApp, no app
(Entrar e a abertura) e nas peças fora do site.

No menu (22 px de altura) use `logo/lockup-horizontal-small.svg` com todas as partes em noite: em uma cor e nesse
tamanho, a luz do corte mestre quase encosta na lua (folga de 1 px); a do corte pequeno fica solta. Abaixo de 360 px,
só o símbolo do corte pequeno (`logo/symbol-small.svg`, também em noite).

A seção 6 do `docs/MIRA_SITE.md` já descreve o rosto novo: os olhos são luas cheias, e o logo é a lua que segura a
luz.

## Arquivos

| Arquivo | O que é |
|---|---|
| `rosto-cheio.svg` | Variante cheia (menos de 64 px), fundo claro. |
| `rosto-cheio-escuro.svg` | Variante cheia, fundo escuro (luz chama). |
| `rosto-cheio-piscadinha.svg` | Piscadinha, variante cheia. |
| `rosto-pontos.svg` | Variante pontos (64 px ou mais), fundo claro. |
| `rosto-pontos-piscadinha.svg` | Piscadinha, variante pontos (no site, o rosto do cartão de "Começar" ao piscar). |
| `lua-de-pontos.svg` | O símbolo na linguagem das partículas do site (a luz continua sólida). |
| `estados.png` | Todos os estados nas três versões. |
