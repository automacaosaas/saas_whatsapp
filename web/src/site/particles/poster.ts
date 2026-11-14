/**
 * O cartaz do herói, gerado no servidor (spec v2, 1.4): o céu de dados com 1 a cada 4 partículas, da mesma semente do
 * motor. É o que o palco mostra antes de o motor chegar; o canvas aparece por cima (300 ms) exatamente no mesmo lugar
 * e só ganha densidade.
 *
 * As partículas do cartaz são sempre as espalhadas, sorteadas em fração do palco: as posições saem em % e os dígitos
 * ficam em 12 px em qualquer largura, então UM cartaz serve às quatro. Ele vem em três levas (as que o celular mostra,
 * as que entram a partir de 768 px e as que entram a partir de 1024 px, como as quantidades do motor) e cada leva em
 * três passos de opacidade: um `<text>` com listas de posição por passo. Poucos nós e poucos bytes no HTML.
 */
import { PARTICLES, SEED } from '../hero/config'
import { referenceSystem } from '../hero/system'
import type { SystemSize } from '../hero/system'
import { skyPoint } from './formations'
import type { SkyPoint } from './formations'
import { particleIndices } from './sampler'

/** A menor largura de palco que mostra a leva. */
export type PosterTier = 'phone' | 'tablet' | 'laptop'

export const POSTER_TIERS: readonly PosterTier[] = ['phone', 'tablet', 'laptop']

export interface PosterGroup {
  readonly tier: PosterTier
  /** A opacidade do passo (a média das partículas dele). */
  readonly opacity: number
  /** Os dígitos, numa string só, e as listas `x` e `y` em % do palco (um valor por dígito). */
  readonly text: string
  readonly x: string
  readonly y: string
  readonly count: number
}

/** Onde cada passo de opacidade termina. */
const ALPHA_STEPS = [0.5, 0.7, Number.POSITIVE_INFINITY]

/** Abaixo disto o dígito não se vê (as bordas do palco apagam): fica fora do cartaz. */
const MIN_ALPHA = 0.04

const tierOf = (index: number): PosterTier => (index < PARTICLES.count.phone ? 'phone' : index < PARTICLES.count.tablet ? 'tablet' : 'laptop')

/** As partículas do cartaz: os índices 4, 8, 12… até a quantidade do desktop (o 0 é a estrela quente, à parte). */
export function posterPoints(seed: number = SEED): SkyPoint[] {
  const every = PARTICLES.posterEvery
  // As espalhadas não dependem do palco: qualquer um serve para sortear.
  const system = referenceSystem('desktop')
  return particleIndices(Math.ceil(PARTICLES.count.desktop / every), every)
    .map((index) => skyPoint(index, seed, system))
    .filter((p) => p.kind === 'scatter' && p.a >= MIN_ALPHA)
}

const pct = (value: number) => `${Math.round(value * 1000) / 10}%`

/** O cartaz em grupos (leva × passo de opacidade), na ordem em que o HTML os escreve. */
export function posterGroups(seed: number = SEED): PosterGroup[] {
  const points = posterPoints(seed)
  const out: PosterGroup[] = []
  for (const tier of POSTER_TIERS) {
    let from = 0
    for (const until of ALPHA_STEPS) {
      const list = points.filter((p) => tierOf(p.index) === tier && p.a >= from && p.a < until)
      from = until
      if (!list.length) continue
      out.push({
        tier,
        opacity: Math.round((list.reduce((sum, p) => sum + p.a, 0) / list.length) * 100) / 100,
        text: list.map((p) => p.glyph).join(''),
        x: list.map((p) => pct(p.u)).join(' '),
        y: list.map((p) => pct(p.v)).join(' '),
        count: list.length,
      })
    }
  }
  return out
}

/** A estrela quente do céu (a partícula 0) em % do palco de referência de cada largura. */
export function posterStar(size: SystemSize, seed: number = SEED): { xPct: number; yPct: number } {
  const star = skyPoint(0, seed, referenceSystem(size))
  return { xPct: Math.round(star.u * 10000) / 100, yPct: Math.round(star.v * 10000) / 100 }
}
