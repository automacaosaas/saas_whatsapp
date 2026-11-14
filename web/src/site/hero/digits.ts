/**
 * Os dígitos do céu do herói como IMAGEM de máscara (a poeira de dados e o cartaz do céu de dados; spec v2, 1.2, 1.4
 * e 4.7). Cada campo é um SVG pequeno, com os dígitos numa string só e uma posição por dígito nas listas `x` e `y` de
 * um `<text>`, escrito como `url("data:image/svg+xml,…")`. O HTML põe esse valor numa variável CSS, e um bloco luar
 * recortado por ele (`mask-image`) é o que aparece.
 *
 * Por que máscara, e não um `<text>` solto na página: medido no Chrome, um `<text>` com dígitos espalhados pelo herói
 * vira "o maior texto da tela", e o navegador passa a contar a poeira (e não o H1) como o LCP, em todas as larguras,
 * mesmo com o texto dentro de um `<mask>` de SVG. Como máscara de CSS não há texto nenhum na página: o H1 é o LCP, o
 * leitor de tela não tem o que pular, e continua sendo um nó por campo.
 *
 * A fonte: uma imagem SVG não enxerga as fontes da página, então os dígitos saem na mono do sistema
 * (`DIGIT_FONT_STACK`). O canvas da história (particles/glyphs.ts) usa a MESMA lista: o cartaz e o canvas têm o mesmo
 * desenho de dígito e a troca de um pelo outro não aparece.
 *
 * A política de segurança do site já aceita imagens `data:` (`img-src 'self' data:`); sem isso a máscara não carrega
 * e o bloco simplesmente não aparece. Sem DOM: o servidor e os testes leem daqui.
 */
import { DUST } from './config'

/** A mono do sistema, na ordem: macOS e iOS novos, macOS antigos, Windows, o resto. */
export const DIGIT_FONT_STACK = 'ui-monospace,SFMono-Regular,Menlo,Consolas,monospace'

export interface DigitRun {
  /** Os dígitos, numa string só. */
  readonly text: string
  /** Uma posição por dígito (números em px, ou porcentagens do bloco). */
  readonly x: string
  readonly y: string
  /** A opacidade deste grupo dentro da máscara (padrão: 1). */
  readonly opacity?: number
}

/** O que não pode ir cru numa data URI dentro de `url("…")`. */
const encode = (svg: string) => svg.replace(/%/g, '%25').replace(/#/g, '%23').replace(/</g, '%3C').replace(/>/g, '%3E').replace(/"/g, '%22')

/** O SVG de um campo de dígitos (brancos: a máscara usa o alfa). `width` e `height` em px, ou "100%" para esticar com o bloco. */
export function digitsSvg(width: number | string, height: number | string, runs: readonly DigitRun[]): string {
  const texts = runs.map((run) => `<text x='${run.x}' y='${run.y}'${run.opacity === undefined ? '' : ` fill-opacity='${run.opacity}'`}>${run.text}</text>`).join('')
  return `<svg xmlns='http://www.w3.org/2000/svg' width='${width}' height='${height}' font-family='${DIGIT_FONT_STACK}' font-size='${DUST.fontPx}' fill='#fff' text-anchor='middle'><style>text{dominant-baseline:central}</style>${texts}</svg>`
}

/** O mesmo SVG como valor de CSS: `url("data:image/svg+xml,…")`. */
export function digitsImage(width: number | string, height: number | string, runs: readonly DigitRun[]): string {
  return `url("data:image/svg+xml,${encode(digitsSvg(width, height, runs))}")`
}

/** De volta: o SVG de dentro de um `url("data:image/svg+xml,…")` (os testes conferem o que o HTML carrega). */
export function decodeDigitsImage(value: string): string {
  const match = /^url\("data:image\/svg\+xml,(.*)"\)$/.exec(value.trim())
  if (!match) throw new Error('não é uma imagem de dígitos')
  return decodeURIComponent(match[1])
}
