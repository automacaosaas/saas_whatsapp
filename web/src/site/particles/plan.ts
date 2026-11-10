/**
 * O plano de cada transformação (docs/MIRA_SITE.md, seção 5.3): de onde cada ponto sai, para onde vai, com que
 * tamanho, opacidade, atraso e efeito. Um `Float32Array` intercalado que o WebGL sobe de uma vez e o Canvas 2D lê na
 * CPU. Feito só no começo de cada transformação (≈2 ms); durante os quadros, só os uniforms mudam. Frente HERO.
 */
import { PARTICLE_CLASSES } from '../brand'
import type { ParticleClass } from '../brand'
import { F1, FX } from './formations'
import { curveSide, easeMorph, particleProgress, pathPoint } from './motion'
import { CLASS_IDS, f1Point, mapTargets, stackedAlpha } from './sampler'
import type { Target, TargetsByClass } from './sampler'

/** Floats por ponto no plano (a ordem é a dos atributos do shader). */
export const STRIDE = 17
export const O = {
  fromX: 0,
  fromY: 1,
  toX: 2,
  toY: 3,
  sizeFromPx: 4,
  sizeFromU: 5,
  sizeToPx: 6,
  sizeToU: 7,
  alphaFrom: 8,
  alphaTo: 9,
  delay: 10,
  seed: 11,
  fx: 12,
  fxParam: 13,
  r: 14,
  g: 15,
  b: 16,
} as const

/** A lâmpada apagada: 35% da opacidade e 75% do tamanho (shader e CPU). */
export const LAMP_DIM = { alpha: 0.35, size: 0.75 } as const

export interface ParticleSet {
  readonly n: number
  /** Índice global de cada ponto (o mesmo da F1 e do cartaz). */
  readonly index: Int32Array
  /** Classe de cor (posição em `CLASS_IDS`). */
  readonly cls: Uint8Array
  /** 0..1 por ponto. */
  readonly seed: Float32Array
  /** F1 por ponto: x, y (unidades), raio px, alfa. */
  readonly f1: Float32Array
  /** Pontos que ainda contam (o "um ponto sim, um não" do aparelho lento apaga os outros na próxima transformação). */
  readonly active: Uint8Array
}

/** Os pontos de `indices` (sempre os mesmos para a mesma semente). Pelo menos 2 pontos de destaque. */
export function makeParticles(indices: readonly number[], seed: number): ParticleSet {
  const n = indices.length
  const set: ParticleSet = {
    n,
    index: Int32Array.from(indices),
    cls: new Uint8Array(n),
    seed: new Float32Array(n),
    f1: new Float32Array(n * 4),
    active: new Uint8Array(n).fill(1),
  }
  for (let k = 0; k < n; k += 1) {
    const p = f1Point(indices[k], seed)
    set.cls[k] = CLASS_IDS.indexOf(p.cls)
    set.seed[k] = p.seed
    set.f1.set([p.x, p.y, p.px, p.a], k * 4)
  }
  // Conjuntos pequenos (testes, aparelho muito fraco) ainda mostram a luz: no mínimo 2 pontos de destaque.
  const accent = CLASS_IDS.indexOf('accent')
  const def = PARTICLE_CLASSES[accent]
  let missing = ('min' in def ? def.min : 0) - set.cls.filter((c) => c === accent).length
  for (let k = n - 1; k >= 0 && missing > 0 && n >= 8; k -= 1) {
    if (set.cls[k] === 0) {
      set.cls[k] = accent
      missing -= 1
    }
  }
  return set
}

/** Um ponto sim, um não (o aparelho que passou de 22 ms por quadro): vale a partir da próxima transformação. */
export function thinOut(set: ParticleSet): void {
  let k = 0
  for (let i = 0; i < set.n; i += 1) {
    if (!set.active[i]) continue
    if (k % 2 === 1) set.active[i] = 0
    k += 1
  }
}

export interface Plan {
  readonly n: number
  readonly data: Float32Array
  /** Classe de cada ponto (o Canvas 2D escolhe o sprite por ela). */
  readonly cls: Uint8Array
  /** Fração da transformação que é atraso (cada ponto anda `1 − isto`). */
  readonly maxDelay: number
}

const RGB: readonly (readonly [number, number, number])[] = PARTICLE_CLASSES.map((c) => hexRgb(c.color))

function hexRgb(hex: string): [number, number, number] {
  const v = Number.parseInt(hex.slice(1), 16)
  return [((v >> 16) & 255) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255]
}

function writeCommon(data: Float32Array, k: number, set: ParticleSet, i: number): void {
  const o = k * STRIDE
  data[o + O.seed] = set.seed[i]
  const [r, g, b] = RGB[set.cls[i]]
  data[o + O.r] = r
  data[o + O.g] = g
  data[o + O.b] = b
}

/** O plano parado da F1 (P1): cada ponto no seu lugar sorteado. */
export function holdF1(set: ParticleSet): Plan {
  const data = new Float32Array(set.n * STRIDE)
  for (let i = 0; i < set.n; i += 1) {
    const o = i * STRIDE
    const [x, y, px, a] = [set.f1[i * 4], set.f1[i * 4 + 1], set.f1[i * 4 + 2], set.f1[i * 4 + 3]]
    const alpha = set.active[i] ? a : 0
    data.set([x, y, x, y, px, 0, px, 0, alpha, alpha, 0], o)
    writeCommon(data, i, set, i)
  }
  return { n: set.n, data, cls: set.cls.slice(), maxDelay: 0 }
}

/** O estado visível de cada ponto (sem flutuar nem ponteiro): x, y (unidades), raio px, raio unidades, alfa. */
export const MIRROR_STRIDE = 5

export interface MirrorEffects {
  /** Giro da F1 (rad) em volta de `F1.spinCenter`. */
  readonly spin: number
  readonly hubScale: number
  readonly lamp: number
}

const NO_EFFECTS: MirrorEffects = { spin: 0, hubScale: 1, lamp: 1 }

/**
 * Onde cada ponto do plano está com o progresso `progress` (a mesma conta do shader, sem o flutuar, o ponteiro e o
 * anel do toque). É o ponto de partida da transformação seguinte, mesmo quando uma é interrompida (a pulada).
 */
export function mirror(plan: Plan, progress: number, effects: MirrorEffects = NO_EFFECTS, out?: Float32Array): Float32Array {
  const result = out ?? new Float32Array(plan.n * MIRROR_STRIDE)
  const span = 1 - plan.maxDelay
  const cos = Math.cos(effects.spin)
  const sin = Math.sin(effects.spin)
  const { x: sx, y: sy } = F1.spinCenter
  for (let i = 0; i < plan.n; i += 1) {
    const o = i * STRIDE
    const d = plan.data
    const e = easeMorph(particleProgress(progress, d[o + O.delay], span))
    let { x, y } = pathPoint(d[o + O.fromX], d[o + O.fromY], d[o + O.toX], d[o + O.toY], e, curveSide(d[o + O.seed]))
    if (effects.spin !== 0) {
      const dx = x - sx
      const dy = y - sy
      x = sx + dx * cos - dy * sin
      y = sy + dx * sin + dy * cos
    }
    const fx = d[o + O.fx]
    if (fx === FX.hub && effects.hubScale !== 1) {
      const k = 1 + (effects.hubScale - 1) * e
      x = 60 + (x - 60) * k
      y = 60 + (y - 60) * k
    }
    let sPx = d[o + O.sizeFromPx] + (d[o + O.sizeToPx] - d[o + O.sizeFromPx]) * e
    let sU = d[o + O.sizeFromU] + (d[o + O.sizeToU] - d[o + O.sizeFromU]) * e
    let a = d[o + O.alphaFrom] + (d[o + O.alphaTo] - d[o + O.alphaFrom]) * e
    if (fx === FX.lamp) {
      const lit = effects.lamp
      a *= LAMP_DIM.alpha + (1 - LAMP_DIM.alpha) * lit
      const k = LAMP_DIM.size + (1 - LAMP_DIM.size) * lit
      sPx *= k
      sU *= k
    }
    result.set([x, y, sPx, sU, a], i * MIRROR_STRIDE)
  }
  return result
}

export interface PlanOptions {
  /** Atraso máximo como fração da transformação. */
  readonly maxDelay: number
  readonly seed: number
}

/**
 * O plano de uma transformação: de `from` (o espelho do quadro atual) para os alvos, classe por classe. Pontos que
 * dividem um alvo ficam com a opacidade que, empilhada, dá a do alvo. Pontos sem alvo (ou desligados) apagam onde
 * estão.
 */
export function buildPlan(set: ParticleSet, from: Float32Array, targets: TargetsByClass, options: PlanOptions): Plan {
  const data = new Float32Array(set.n * STRIDE)
  const chosen: (Target | null)[] = new Array(set.n).fill(null)
  const stack = new Map<Target, number>()

  CLASS_IDS.forEach((cls: ParticleClass, c) => {
    const ids: number[] = []
    for (let i = 0; i < set.n; i += 1) if (set.cls[i] === c && set.active[i]) ids.push(i)
    const list = targets[cls]
    const origins = ids.map((i) => ({ x: from[i * MIRROR_STRIDE], y: from[i * MIRROR_STRIDE + 1] }))
    const map = mapTargets(origins, list, options.seed + c * 7919)
    ids.forEach((i, k) => {
      const t = map[k] >= 0 ? list[map[k]] : null
      chosen[i] = t
      if (t) stack.set(t, (stack.get(t) ?? 0) + 1)
    })
  })

  for (let i = 0; i < set.n; i += 1) {
    const o = i * STRIDE
    const m = i * MIRROR_STRIDE
    const t = chosen[i]
    const fx = from[m]
    const fy = from[m + 1]
    data[o + O.fromX] = fx
    data[o + O.fromY] = fy
    data[o + O.sizeFromPx] = from[m + 2]
    data[o + O.sizeFromU] = from[m + 3]
    data[o + O.alphaFrom] = from[m + 4]
    if (t) {
      data[o + O.toX] = t.x
      data[o + O.toY] = t.y
      data[o + O.sizeToPx] = t.px
      data[o + O.sizeToU] = t.r
      data[o + O.alphaTo] = stackedAlpha(t.a, stack.get(t) ?? 1)
      data[o + O.delay] = t.d * options.maxDelay
      data[o + O.fx] = t.fx
      data[o + O.fxParam] = t.fp
    } else {
      data[o + O.toX] = fx
      data[o + O.toY] = fy
      data[o + O.sizeToPx] = from[m + 2]
      data[o + O.sizeToU] = from[m + 3]
      data[o + O.alphaTo] = 0
    }
    writeCommon(data, i, set, i)
  }
  return { n: set.n, data, cls: set.cls.slice(), maxDelay: options.maxDelay }
}
