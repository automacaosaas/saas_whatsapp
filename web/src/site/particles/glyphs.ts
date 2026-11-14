/**
 * Os dígitos do céu de dados desenhados uma vez num canvas 2D (spec v2, 1.7): 12 px, na mono do sistema, a MESMA
 * lista de fontes do cartaz e da poeira de dados (hero/digits.ts: eles são imagens SVG, que não enxergam as fontes da
 * página). Assim o canvas nasce com o mesmo desenho de dígito do cartaz que ele cobre. O WebGL usa o resultado como
 * um atlas de duas casas ("0" e "1", lado a lado); o Canvas 2D recorta cada casa como um sprite. Só roda no navegador.
 */
import { PARTICLES } from '../hero/config'
import { DIGIT_FONT_STACK } from '../hero/digits'

/** As duas casas do atlas, da esquerda para a direita. */
export const DIGITS = ['0', '1'] as const

/**
 * O atlas na cor `color`: `2 · casa` × `casa` px de dispositivo (a casa tem 16 px de CSS). `null` sem Canvas 2D.
 */
export function glyphAtlas(doc: Document, dpr: number, color = '#fff'): HTMLCanvasElement | null {
  const cell = Math.round(PARTICLES.glyphCellPx * dpr)
  const atlas = doc.createElement('canvas')
  atlas.width = cell * DIGITS.length
  atlas.height = cell
  let ctx: CanvasRenderingContext2D | null = null
  try {
    ctx = atlas.getContext('2d')
  } catch {
    ctx = null
  }
  if (!ctx) return null
  ctx.font = `${PARTICLES.glyphPx * dpr}px ${DIGIT_FONT_STACK}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillStyle = color
  for (let k = 0; k < DIGITS.length; k += 1) ctx.fillText(DIGITS[k], cell * (k + 0.5), cell * 0.5 + 0.5 * dpr)
  return atlas
}
