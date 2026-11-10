# Tipografia da Luvela

## O nome é desenhado

O nome "luvela" é um desenho próprio (`brand/logo/wordmark.svg`), não uma fonte. Para mostrar a marca, use sempre o
arquivo. No meio de uma frase, escreva **Luvela**, com L maiúsculo, na fonte do texto.

Medidas do desenho (para quem for redesenhar ou registrar):

- altura-x 100, haste 19, ascendente do "l" 140;
- topo dos dois "l" cortado a 22°, a mesma inclinação da lua do símbolo;
- cantos de raio 6,5; bojos em superelipse n = 2,25; "a" de dois andares;
- contornos unidos (um por letra, mais os furos do "e" e do "a"), sem fonte embutida.

## As três fontes

Todas com licença aberta (SIL Open Font License 1.1), servidas pelo próprio site com @fontsource, sem CDN. São as
mesmas que o app e o site já usam (`web/package.json`, versão 5.3.0), então a marca nova não acrescenta nenhum
arquivo.

| Papel | Fonte | Pacote | Arquivo (só o subconjunto latin) |
|---|---|---|---|
| Títulos, manifesto, números grandes | **Newsreader 400** | `@fontsource/newsreader@5.3.0` | `newsreader-latin-400-normal.woff2` (22,5 KB) |
| Texto e interface | **Plus Jakarta Sans** (variável, 200–800) | `@fontsource-variable/plus-jakarta-sans@5.3.0` | `plus-jakarta-sans-latin-wght-normal.woff2` (27,3 KB) |
| Rótulos e dados | **IBM Plex Mono 400** | `@fontsource/ibm-plex-mono@5.3.0` | `ibm-plex-mono-latin-400-normal.woff2` (14,7 KB) |

Por que combinam com o nome:

- **Plus Jakarta Sans** tem a mesma construção do nome: bojos redondos, aberturas largas e terminais macios. Texto e
  marca parecem da mesma família sem serem iguais.
- **Newsreader** dá a voz calma e confiável dos títulos e faz contraste com o nome sem serifa (a página clara com
  título em serifa, como no Antimetal).
- **IBM Plex Mono** é a voz de tecnologia: datas, números, rótulos. Pouca, sempre pequena.

## Como carregar

```css
@import '@fontsource/newsreader/400.css';
@import '@fontsource-variable/plus-jakarta-sans';
@import '@fontsource/ibm-plex-mono/400.css';

:root {
  --luvela-fonte-titulo: "Newsreader", Georgia, "Times New Roman", serif;
  --luvela-fonte-texto: "Plus Jakarta Sans Variable", system-ui, -apple-system, "Segoe UI", sans-serif;
  --luvela-fonte-dados: "IBM Plex Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
}
```

No site, as regras de carregamento (pré-carga, fallback métrico, `font-display`) estão na seção 2.3 do
`docs/MIRA_SITE.md` e continuam valendo.

## Escala

A mesma do site (em px, nas larguras 375 / 768 / 1280):

| Estilo | Tamanho | Fonte |
|---|---|---|
| H1 | 40 / 60 / 84, entrelinha 1,02–1,05, −0,02em | Newsreader |
| H2 | 32 / 42 / 56, −0,015em | Newsreader |
| Título de cartão | 26 / 28 / 32 | Newsreader |
| Número grande | 48 / 56 / 72, algarismos tabulares | Newsreader |
| Texto | 16 / 17 / 17, entrelinha 1,6 | Plus Jakarta Sans 400 |
| Interface e botões | 14–15, peso 600 | Plus Jakarta Sans |
| Rótulo | 12, maiúsculas pelo CSS, +0,08em | IBM Plex Mono |

## Regras

- Nenhum texto abaixo de 12 px.
- Títulos com só a primeira letra maiúscula ("A IA que aprende a sua empresa.").
- Newsreader só no peso 400 e sem itálico.
- Rótulos em maiúsculas só pelo CSS (`text-transform`); no HTML o texto fica normal, para os leitores de tela.
- Cor do texto: noite `#0B1530` nos títulos, `#26282E` no texto corrido, `#5E5D56` no secundário (contrastes em
  `colors.json`).
