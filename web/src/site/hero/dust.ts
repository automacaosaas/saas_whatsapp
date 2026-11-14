/**
 * A poeira de dados do céu do herói (spec v2, 1.2 e 4.7): 0s e 1s bem fracos e parados, na mono do sistema, 12 px. Fazem
 * parte do quadro parado (o servidor desenha); no navegador só a lanterna do ponteiro mexe neles.
 *
 * - Um campo por largura (`phone`, `mid`, `desktop`), ancorado no alto e no meio do herói, em px (não escala: os
 *   dígitos ficam em 12 px em qualquer janela). O campo inteiro é UM `<text>`: os dígitos são uma string só e cada um
 *   é posto pelas listas `x` e `y` do elemento. Na página ele entra como imagem de máscara (hero/digits.ts).
 * - Uma grade de 64 px; cada casa sorteia (pela semente e pela posição dela a partir do meio) se tem dígito, qual é e
 *   quanto ele sai do lugar (até ±14 px). A casa é a mesma nos três campos: mudar a largura da janela não embaralha.
 * - As máscaras ficam no gerador: nenhum dígito dentro da elipse do texto nem da caixa das linhas dele (a elipse não
 *   cobre as pontas da primeira linha do H1), nenhum a menos de 2,4 R do centro do planeta (em todas as alturas em
 *   que ele pode ficar). O CSS só apaga as bordas do herói (80 px).
 *
 * Sem DOM: o servidor (HeroSection.tsx) e os testes leem daqui.
 */
import { DUST, SEED } from './config'
import { hashSeed, mulberry32 } from '../particles/random'

export type DustSize = 'phone' | 'mid' | 'desktop'

export const DUST_SIZE_IDS: readonly DustSize[] = ['phone', 'mid', 'desktop']

export interface DustLayout {
  /** A menor largura de janela em que o campo vale (o CSS mostra um só). */
  readonly from: number
  /** O campo: `width` centrado no herói, `height` a partir do alto. Larguras múltiplas de duas casas (simetria). */
  readonly width: number
  readonly height: number
  /** A parte das casas livres que fica com dígito. */
  readonly keep: number
  /** A elipse do texto (H1, apoio e botão): o centro em y e os dois semieixos. */
  readonly copy: { readonly cy: number; readonly rx: number; readonly ry: number }
  /**
   * A caixa das linhas do texto, com folga: meia largura a partir do meio do herói e as alturas de cima e de baixo
   * (em todas as larguras e alturas de janela da faixa). No celular o texto ocupa a largura toda.
   */
  readonly box: { readonly halfWidth: number; readonly top: number; readonly bottom: number }
  /** O planeta: entre que alturas o centro dele pode ficar (larguras e alturas de janela da faixa) e a folga em volta. */
  readonly planet: { readonly cyMin: number; readonly cyMax: number; readonly clear: number }
  /** A largura de janela em que a spec conta os dígitos, e a altura do herói nela. */
  readonly reference: { readonly width: number; readonly height: number }
}

/**
 * Os três campos. As alturas saem do layout medido (texto a partir de 96 / 120 / 132 px, palco 24 px abaixo do botão):
 * - celular: o texto vai de 96 a 341 px e ocupa a largura toda (o apoio chega a 520 px nas janelas maiores); o centro
 *   do planeta fica entre 498 px (360 de largura) e 534 px (430); R até 66 px;
 * - 768 a 1279: texto de 104 a 390 px, H1 com 527 px; planeta em 626 (tablet), 631 (laptop) e 615 (laptop baixo); R
 *   até 96 px;
 * - 1280 ou mais: texto de 104 a 439 px, H1 com 677 px; planeta em 679 (1440 × 900), 655 (1280) e até 594 (desktop
 *   baixo); R = 104 px.
 */
export const DUST_LAYOUTS: Record<DustSize, DustLayout> = {
  phone: {
    from: 0,
    width: 768,
    height: 960,
    keep: 0.94,
    copy: { cy: 218, rx: 170, ry: 190 },
    box: { halfWidth: 284, top: 72, bottom: 360 },
    planet: { cyMin: 498, cyMax: 534, clear: DUST.planetClearR * 62 },
    reference: { width: 390, height: 844 },
  },
  mid: {
    from: 768,
    width: 1280,
    height: 1088,
    keep: 0.5,
    copy: { cy: 255, rx: 380, ry: 210 },
    box: { halfWidth: 292, top: 84, bottom: 408 },
    planet: { cyMin: 614, cyMax: 631, clear: DUST.planetClearR * 96 },
    reference: { width: 768, height: 1024 },
  },
  desktop: {
    from: 1280,
    width: 1920,
    height: 1088,
    keep: 0.42,
    copy: { cy: 285, rx: 380, ry: 210 },
    box: { halfWidth: 368, top: 84, bottom: 458 },
    planet: { cyMin: 594, cyMax: 680, clear: DUST.planetClearR * 104 },
    reference: { width: 1440, height: 995 },
  },
}

/** Qual campo vale numa largura de janela. */
export function dustSizeFor(viewportWidth: number): DustSize {
  if (viewportWidth >= DUST_LAYOUTS.desktop.from) return 'desktop'
  if (viewportWidth >= DUST_LAYOUTS.mid.from) return 'mid'
  return 'phone'
}

/** Meio dígito (12 px mono): a folga a mais em volta das máscaras, para nenhum dígito encostar nelas. */
const GLYPH_HALF = DUST.fontPx / 2

/**
 * Um ponto (x a partir do MEIO do herói, y a partir do alto) está numa área sem poeira? A elipse do texto, a caixa
 * das linhas dele e a cápsula do planeta (um círculo de `clear` em volta de cada altura em que o centro pode ficar).
 */
export function inDustMask(layout: DustLayout, xFromCenter: number, y: number): boolean {
  const { copy, box, planet } = layout
  if (Math.abs(xFromCenter) <= box.halfWidth + GLYPH_HALF && y >= box.top - GLYPH_HALF && y <= box.bottom + GLYPH_HALF) return true
  const ex = xFromCenter / (copy.rx + GLYPH_HALF)
  const ey = (y - copy.cy) / (copy.ry + GLYPH_HALF)
  if (ex * ex + ey * ey <= 1) return true
  const nearest = Math.min(planet.cyMax, Math.max(planet.cyMin, y))
  return Math.hypot(xFromCenter, y - nearest) <= planet.clear + GLYPH_HALF
}

export interface DustDigit {
  /** Px a partir da esquerda do campo (o campo tem `width` e fica centrado no herói). */
  readonly x: number
  readonly y: number
  readonly char: '0' | '1'
}

export interface DustField {
  readonly size: DustSize
  readonly width: number
  readonly height: number
  readonly digits: readonly DustDigit[]
  /** A string do `<text>` e as listas dos atributos `x` e `y` (um número por dígito). */
  readonly text: string
  readonly x: string
  readonly y: string
}

const cache = new Map<string, DustField>()

/** O campo de uma largura. Sempre o mesmo para a mesma semente. */
export function dustField(size: DustSize, seed: number = SEED): DustField {
  const key = `${size}:${seed}`
  const cached = cache.get(key)
  if (cached) return cached
  const layout = DUST_LAYOUTS[size]
  const grid = DUST.gridPx
  const cols = Math.ceil(layout.width / grid)
  const rows = Math.ceil(layout.height / grid)
  const digits: DustDigit[] = []
  for (let row = 0; row < rows; row += 1) {
    for (let c = 0; c < cols; c += 1) {
      // A coluna contada a partir do meio: a mesma casa tem o mesmo sorteio nos três campos.
      const col = c - cols / 2
      const random = mulberry32(hashSeed(seed, (row + 1) * 4096 + col + 2048))
      const pick = random()
      const dx = (random() * 2 - 1) * DUST.jitterPx
      const dy = (random() * 2 - 1) * DUST.jitterPx
      const char = random() < 0.5 ? '0' : '1'
      if (pick >= layout.keep) continue
      const fromCenter = (col + 0.5) * grid + dx
      const y = (row + 0.5) * grid + dy
      if (inDustMask(layout, fromCenter, y)) continue
      digits.push({ x: Math.round(layout.width / 2 + fromCenter), y: Math.round(y), char })
    }
  }
  const field: DustField = {
    size,
    width: layout.width,
    height: layout.height,
    digits,
    text: digits.map((d) => d.char).join(''),
    x: digits.map((d) => d.x).join(' '),
    y: digits.map((d) => d.y).join(' '),
  }
  cache.set(key, field)
  return field
}

/** Quantos dígitos do campo aparecem numa janela de `viewportWidth` × `heroHeight` (o campo é centrado e cortado). */
export function visibleDust(field: DustField, viewportWidth: number, heroHeight: number): number {
  const left = (field.width - viewportWidth) / 2
  return field.digits.filter((d) => d.x >= left && d.x <= left + viewportWidth && d.y <= heroHeight).length
}

