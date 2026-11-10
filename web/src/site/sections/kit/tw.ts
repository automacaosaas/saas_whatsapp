/**
 * As classes do site, num lugar só (docs/MIRA_SITE.md, seção 2). As cores são os tokens de `brand.ts` (COLORS)
 * escritos como valores do Tailwind (`bg-[#E8E7E1]`): assim as seções não dependem do nome que cada token ganha na
 * configuração do Tailwind do site, e `kit.test.ts` confere que toda cor usada aqui existe em `brand.ts` (ou na paleta
 * do app, dentro das molduras). O Tailwind lê este arquivo inteiro: cada classe precisa estar escrita por extenso.
 *
 * Fontes: `font-serif` (Newsreader), `font-sans` (Plus Jakarta Sans) e `font-mono` (IBM Plex Mono), como a
 * configuração do site mapeia a partir de `FONTS`.
 */

/** O invólucro de cada seção: margens 16 / 32 / 40 px e conteúdo até 1200 px (seção 2.4). */
export const CONTAINER = 'mx-auto w-full max-w-[1280px] px-4 md:px-8 xl:px-10'

/**
 * A seção: 72 / 96 / 128 px em cima e embaixo e a linha tracejada que separa as seções. O respiro da navegação fixa
 * para as âncoras (88 px) vem do `scroll-padding-top` da página (site.css).
 */
export const SECTION =
  'relative border-t border-dashed border-[#C9C8C0] py-[72px] md:py-24 xl:py-32 [overflow-x:clip]'

// Foco visível: global no site.css (2 px blueText, afastado 2 px, seção 12); nenhuma classe repete.

/** Rótulo mono 12, maiúsculas pelo CSS (no DOM fica em caixa normal), `muted`. */
export const LABEL = 'font-mono text-[12px] uppercase leading-[1.3] tracking-[0.08em] text-[#5E5D56]'

/** Nota mono 13, caixa normal. */
export const NOTE = 'font-mono text-[13px] leading-[1.45] text-[#5E5D56]'

export const H2 =
  'font-serif text-[clamp(32px,2.6vw+22px,56px)] font-normal leading-[1.1] tracking-[-0.015em] text-[#0B1530] md:leading-[1.08]'

/** Título de capítulo, cartão grande e plano (Newsreader 26 / 28 / 32). */
export const H3_SERIF = 'font-serif text-[26px] font-normal leading-[1.15] text-[#0B1530] md:text-[28px] xl:text-[32px]'

/** Texto corrido (Jakarta 16 / 17, 1,6). */
export const BODY = 'text-[16px] leading-[1.6] text-[#26282E] md:text-[17px]'

/** Texto secundário (15, `muted`). */
export const SMALL = 'text-[15px] leading-[1.55] text-[#5E5D56]'

/** Link no meio do texto: sublinhado e na cor de link. */
export const INLINE_LINK = `rounded-sm font-medium text-[#1D4ED8] underline decoration-1 underline-offset-[3px] hover:text-[#0B1530]`

/** Cartão `paper` do site (raio 20, linha de 1 px). */
export const CARD = 'rounded-[20px] border border-[#CFCEC6] bg-[#F2F1EC]'

/** Sombra das pílulas (seção 2.4). */
export const PILL_SHADOW =
  'shadow-[inset_0_1px_0_rgba(255,255,255,.7),0_1px_2px_rgba(11,21,48,.06),0_8px_24px_-12px_rgba(11,21,48,.18)]'

const PILL_BASE = `inline-flex items-center justify-center gap-2 rounded-full text-[15px] font-semibold leading-tight transition-colors duration-200 ease-mira`

/** Botões em pílula, sempre `<a>` (seção 4): principal, secundário e só texto. */
export const PILL = {
  ink: `${PILL_BASE} bg-[#0B1530] text-white hover:bg-[#1D4ED8]`,
  paper: `${PILL_BASE} bg-[#F2F1EC] text-[#0B1530] ring-1 ring-inset ring-[#7A7970] hover:bg-white`,
  text: `${PILL_BASE} text-[#0B1530] underline-offset-4 hover:underline`,
} as const

export const PILL_SIZE = {
  md: 'min-h-11 px-5',
  lg: 'min-h-12 px-6',
} as const

/**
 * Chips mono (seção 4): `label` (selos e fichas, borda tracejada `lineStrong`), `soon` ("Em breve": tracejado e
 * `muted`, nunca com ✓) e `example` ("Exemplo" nos cartões e molduras).
 */
export const CHIP = {
  label:
    'inline-flex items-center gap-1.5 rounded-full border border-dashed border-[#7A7970] px-2.5 py-1 font-mono text-[12px] uppercase leading-none tracking-[0.08em] text-[#5E5D56]',
  soon: 'inline-flex items-center gap-1.5 rounded-full border border-dashed border-[#7A7970] px-2 py-[3px] font-mono text-[12px] uppercase leading-none tracking-[0.08em] text-[#5E5D56]',
  example:
    'inline-flex items-center rounded-full border border-[#CFCEC6] bg-white px-2 py-[3px] font-mono text-[12px] uppercase leading-none tracking-[0.08em] text-[#5E5D56]',
} as const

/** Grade das colunas (4 / 8 / 12; vãos 16 / 24 / 24). */
export const GRID12 = 'grid grid-cols-4 gap-4 md:grid-cols-8 md:gap-6 xl:grid-cols-12'
