/**
 * O plano da história (spec v2, 1.4 e 1.7): de onde cada partícula sai (o céu de dados), para onde vai (o planeta),
 * com que tamanho, opacidade, atraso e dígito. Um `Float32Array` intercalado que o WebGL sobe de uma vez e o Canvas 2D
 * lê na CPU. Feito uma vez, no começo; durante os quadros, só o progresso e o tempo mudam.
 */
import { PARTICLE_CLASSES } from '../brand'
import { PARTICLES } from '../hero/config'
import type { System } from '../hero/system'
import { CLASS_IDS, skyPoint } from './formations'
import type { SkyPoint, Target, TargetsByClass } from './formations'
import { ARC, driftRamp, easeMorph, fract, glyphMix, particleProgress, twinkle } from './motion'
import { mapTargets, stackedAlpha } from './sampler'

/** Floats por partícula no plano (quatro atributos `vec4` do shader, nesta ordem). */
export const STRIDE = 16
export const O = {
  fromX: 0,
  fromY: 1,
  toX: 2,
  toY: 3,
  /** Raio do ponto no céu (px), raio no planeta em px e em px do palco, e o dígito (0, 1; −1 = nunca é dígito). */
  sizeFrom: 4,
  sizeToPx: 5,
  sizeToU: 6,
  glyph: 7,
  alphaFrom: 8,
  alphaTo: 9,
  /** Atraso como fração da transformação. */
  delay: 10,
  seed: 11,
  /** Quando o dígito troca 0 ↔ 1 (s), ou −1. */
  flipAt: 12,
  r: 13,
  g: 14,
  b: 15,
} as const

export interface ParticleSet {
  readonly n: number
  /** Classe de cor de cada partícula (posição em `CLASS_IDS`). */
  readonly cls: Uint8Array
  /** O céu de dados: uma entrada por partícula. A luz (chama) é sempre a última: desenhada por cima. */
  readonly sky: readonly SkyPoint[]
}

/** As partículas de `indices` (sempre as mesmas para a mesma semente), com a luz por último. */
export function makeParticles(indices: readonly number[], seed: number, system: System): ParticleSet {
  const sky = indices.map((i) => skyPoint(i, seed, system))
  const ordered = [...sky.filter((p) => p.cls !== 'chama'), ...sky.filter((p) => p.cls === 'chama')]
  return { n: ordered.length, cls: Uint8Array.from(ordered, (p) => CLASS_IDS.indexOf(p.cls)), sky: ordered }
}

/** Quantas partículas de cada classe comum o conjunto tem (o planeta é amostrado para caber nelas). */
export function classCounts(set: ParticleSet): { luar: number; apagado: number } {
  const count = (id: string) => set.sky.filter((p) => p.cls === id).length
  return { luar: count('luar'), apagado: count('apagado') }
}

export interface Plan {
  readonly n: number
  readonly data: Float32Array
  /** Classe de cada partícula (o Canvas 2D escolhe o sprite por ela). */
  readonly cls: Uint8Array
  /** Fração da transformação que é atraso (cada partícula anda `1 − isto`). */
  readonly maxDelay: number
}

const RGB: readonly (readonly [number, number, number])[] = PARTICLE_CLASSES.map((c) => {
  const v = Number.parseInt(c.color.slice(1), 16)
  return [((v >> 16) & 255) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255] as const
})

export interface PlanOptions {
  /** Atraso máximo como fração da transformação. */
  readonly maxDelay: number
  readonly seed: number
  /** O centro do planeta (px do palco de referência): origens e alvos são ligados pelo ângulo em volta dele. */
  readonly center: { readonly x: number; readonly y: number }
}

/**
 * O plano: do céu para os alvos do planeta, classe por classe. Partículas que dividem um alvo ficam com a opacidade
 * que, empilhada, dá a do alvo. Partículas sem alvo apagam onde estão.
 */
export function buildPlan(set: ParticleSet, targets: TargetsByClass, options: PlanOptions): Plan {
  const data = new Float32Array(set.n * STRIDE)
  const chosen: (Target | null)[] = new Array<Target | null>(set.n).fill(null)
  const stack = new Map<Target, number>()

  CLASS_IDS.forEach((cls, c) => {
    const ids: number[] = []
    for (let i = 0; i < set.n; i += 1) if (set.cls[i] === c) ids.push(i)
    const list = targets[cls]
    const map = mapTargets(
      ids.map((i) => set.sky[i]),
      list,
      options.seed + c * 7919,
      options.center,
    )
    ids.forEach((i, k) => {
      const t = map[k] >= 0 ? list[map[k]] : null
      chosen[i] = t
      if (t) stack.set(t, (stack.get(t) ?? 0) + 1)
    })
  })

  for (let i = 0; i < set.n; i += 1) {
    const o = i * STRIDE
    const from = set.sky[i]
    const t = chosen[i]
    data[o + O.fromX] = from.x
    data[o + O.fromY] = from.y
    data[o + O.sizeFrom] = from.px
    data[o + O.glyph] = from.glyph
    data[o + O.alphaFrom] = from.a
    data[o + O.seed] = from.seed
    data[o + O.flipAt] = from.flipAt < 0 ? -1 : from.flipAt / 1000
    if (t) {
      data[o + O.toX] = t.x
      data[o + O.toY] = t.y
      data[o + O.sizeToPx] = t.r
      data[o + O.sizeToU] = t.ru
      data[o + O.alphaTo] = stackedAlpha(t.a, stack.get(t) ?? 1)
      data[o + O.delay] = t.d * options.maxDelay
    } else {
      data[o + O.toX] = from.x
      data[o + O.toY] = from.y
      data[o + O.sizeToPx] = from.px
      data[o + O.sizeToU] = 0
      data[o + O.alphaTo] = 0
      data[o + O.delay] = 0
    }
    const [r, g, b] = RGB[set.cls[i]]
    data[o + O.r] = r
    data[o + O.g] = g
    data[o + O.b] = b
  }
  return { n: set.n, data, cls: set.cls.slice(), maxDelay: options.maxDelay }
}

/** O que se vê de uma partícula num quadro (px de CSS). */
export interface ParticleState {
  x: number
  y: number
  /** Raio do ponto (px de CSS). */
  radius: number
  alpha: number
  /** Quanto do dígito ainda aparece (1 = só o dígito, 0 = só o ponto). */
  glyph: number
  /** Qual dígito (0 ou 1), já com a troca. */
  digit: number
}

/**
 * A partícula `i` com a transformação em `progress` (0..1) e o relógio em `timeS` (s), no palco em escala `scale`.
 * A MESMA conta do shader de engine-webgl.ts: é o que o Canvas 2D desenha e o que os testes conferem. Escreve em
 * `out` (sem alocar por quadro).
 */
export function particleState(plan: Plan, i: number, progress: number, timeS: number, scale: number, out: ParticleState): ParticleState {
  const d = plan.data
  const o = i * STRIDE
  const t = particleProgress(progress, d[o + O.delay], 1 - plan.maxDelay)
  const e = easeMorph(t)
  const still = 1 - e
  const seed = d[o + O.seed]
  const fromX = d[o + O.fromX]
  const fromY = d[o + O.fromY]
  const dx = d[o + O.toX] - fromX
  const dy = d[o + O.toY] - fromY
  const len = Math.hypot(dx, dy)
  let x = fromX + dx * e
  let y = fromY + dy * e
  if (len > 1e-3) {
    const bend = ARC * len * Math.sin(Math.PI * e) * (seed < 0.5 ? -1 : 1)
    x += (-dy / len) * bend
    y += (dx / len) * bend
  }
  x *= scale
  y *= scale
  const amp = PARTICLES.driftPx * still * driftRamp(timeS)
  if (amp > 0) {
    const w1 = (2 * Math.PI) / (1.6 + fract(seed * 13.7))
    const w2 = (2 * Math.PI) / (1.6 + fract(seed * 29.3))
    const p1 = seed * 43.1
    const p2 = seed * 71.7
    x += amp * (Math.sin(timeS * w1 + p1) - Math.sin(p1))
    y += amp * (Math.sin(timeS * w2 + p2) - Math.sin(p2))
  }
  const glyph = d[o + O.glyph]
  const flipAt = d[o + O.flipAt]
  out.x = x
  out.y = y
  // A luz (a única que nunca é dígito) só cresce no fim do caminho: chega pequena ao colo da lua e acende ali.
  out.radius = d[o + O.sizeFrom] + (d[o + O.sizeToPx] + d[o + O.sizeToU] * scale - d[o + O.sizeFrom]) * (glyph < 0 ? e * e * e : e)
  out.alpha = (d[o + O.alphaFrom] + (d[o + O.alphaTo] - d[o + O.alphaFrom]) * e) * (1 - (1 - twinkle(seed, timeS)) * still)
  out.glyph = glyph < 0 ? 0 : glyphMix(t)
  out.digit = glyph < 0 ? 0 : flipAt >= 0 && timeS >= flipAt ? 1 - glyph : glyph
  return out
}
