import type { CSSProperties } from 'react'
import { POSTER_TIERS, posterGroups, posterStar } from '../particles/poster'
import type { PosterTier } from '../particles/poster'
import { digitsImage } from './digits'
import { DUST_SIZE_IDS, dustField } from './dust'
import type { DustSize } from './dust'
import { HERO_CARDS, SYSTEM_SIZES, SYSTEM_SIZE_IDS, cardPlacement, referenceSystem } from './system'
import type { HeroCard, SystemSize } from './system'

/**
 * As variáveis CSS que o servidor escreve no herói (o `style` de cada elemento): onde cada cartão fica, a âncora da
 * luz, a estrela do cartaz e as imagens de máscara dos dígitos (a poeira de dados e o cartaz do céu). site.css escolhe
 * a variável de cada largura. Só o servidor e os testes importam este arquivo (o realce do herói não precisa dele).
 */

/** A letra de cada tamanho de palco nas variáveis CSS: `--xp`, `--xt`, `--xl`, `--xd` (site.css escolhe pela largura). */
export const LETTER: Record<SystemSize, string> = { phone: 'p', tablet: 't', laptop: 'l', desktop: 'd' }

/**
 * As variáveis CSS de um cartão, por tamanho de palco: o centro em % (`--x`, `--y`), o tamanho em px (`--w`, `--h`),
 * o passo da rolagem (`--sx`, `--sy`) e de onde ele chega na história (`--lx`, `--ly`). `--i` é a vez dele no pouso.
 */
export function cardVars(card: HeroCard): { style: CSSProperties; off: string } {
  const vars: Record<string, string> = {}
  const off: string[] = []
  for (const size of SYSTEM_SIZE_IDS) {
    const place = cardPlacement(card, size)
    const l = LETTER[size]
    if (!place) {
      off.push(l)
      continue
    }
    vars[`--x${l}`] = `${place.xPct}%`
    vars[`--y${l}`] = `${place.yPct}%`
    vars[`--w${l}`] = `${place.w}px`
    vars[`--h${l}`] = `${place.h}px`
    if (place.sx || place.sy) {
      vars[`--sx${l}`] = `${place.sx}px`
      vars[`--sy${l}`] = `${place.sy}px`
    }
    vars[`--lx${l}`] = `${place.lx}px`
    vars[`--ly${l}`] = `${place.ly}px`
  }
  // A vez do cartão no pouso (0 = o primeiro): o CSS multiplica pelo intervalo da história.
  vars['--i'] = String(Math.max(0, HERO_CARDS.indexOf(card)))
  return { style: vars as CSSProperties, off: off.join(' ') }
}

const pct = (value: number) => `${Math.round(value * 100) / 100}%`

/** As variáveis da âncora da luz (`data-light="heroi"`): o centro da luz em % do palco, por tamanho. */
export function lightVars(): CSSProperties {
  const vars: Record<string, string> = {}
  for (const size of SYSTEM_SIZE_IDS) {
    const s = referenceSystem(size)
    const ref = SYSTEM_SIZES[size]
    vars[`--x${LETTER[size]}`] = pct((s.light.x / ref.width) * 100)
    vars[`--y${LETTER[size]}`] = pct((s.light.y / ref.height) * 100)
  }
  return vars as CSSProperties
}

/** As variáveis da estrela quente do cartaz (a partícula 0 do céu de dados): o centro em % do palco, por tamanho. */
export function starVars(): CSSProperties {
  const vars: Record<string, string> = {}
  for (const size of SYSTEM_SIZE_IDS) {
    const star = posterStar(size)
    vars[`--x${LETTER[size]}`] = pct(star.xPct)
    vars[`--y${LETTER[size]}`] = pct(star.yPct)
  }
  return vars as CSSProperties
}

/** A variável CSS que leva a imagem de cada campo da poeira (a poeira e a lanterna usam a mesma). */
export const DUST_VAR: Record<DustSize, string> = { phone: '--poeira-p', mid: '--poeira-m', desktop: '--poeira-d' }

/** As variáveis da poeira de dados, postas na seção do herói: uma imagem de máscara por largura. */
export function dustVars(): CSSProperties {
  const vars: Record<string, string> = {}
  for (const size of DUST_SIZE_IDS) {
    const field = dustField(size)
    vars[DUST_VAR[size]] = digitsImage(field.width, field.height, [{ text: field.text, x: field.x, y: field.y }])
  }
  return vars as CSSProperties
}

/** A variável CSS que leva a imagem de cada leva do cartaz (site.css soma as levas conforme a largura). */
export const POSTER_VAR: Record<PosterTier, string> = { phone: '--ceu-p', tablet: '--ceu-t', laptop: '--ceu-l' }

/** As variáveis do cartaz, postas no céu do palco: uma imagem de máscara por leva, com um `<text>` por passo de opacidade. */
export function posterVars(): CSSProperties {
  const groups = posterGroups()
  const vars: Record<string, string> = {}
  for (const tier of POSTER_TIERS) {
    const runs = groups.filter((group) => group.tier === tier).map((group) => ({ text: group.text, x: group.x, y: group.y, opacity: group.opacity }))
    vars[POSTER_VAR[tier]] = digitsImage('100%', '100%', runs)
  }
  return vars as CSSProperties
}
