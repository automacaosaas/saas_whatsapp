/**
 * A conta do movimento de cada partícula (spec v2, 1.4 e 1.7), igual na GPU (o shader de engine-webgl.ts), na CPU
 * (engine-2d.ts) e nos testes.
 *
 * Posição = mix(de, para, e) + um arco perpendicular (±12% da distância · sin(π·e)), com
 * e = curva((progresso − atraso) / (1 − atrasoMáximo)). A curva é a das transformações, `cubic-bezier(.65, 0, .35, 1)`.
 * O dígito de cada partícula vira ponto nos primeiros 40% do caminho DELA (`glyphMix`). Aqui ficam as peças; a conta
 * inteira de uma partícula é `particleState` (plan.ts).
 */
import { MOTION } from '../brand'
import { PARTICLES, TIMELINE } from '../hero/config'

const [X1, Y1, X2, Y2] = MOTION.morph

const bez = (a: number, b: number, s: number) => {
  const u = 1 - s
  return 3 * u * u * s * a + 3 * u * s * s * b + s * s * s
}
const bezSlope = (a: number, b: number, s: number) => {
  const u = 1 - s
  return 3 * u * u * a + 6 * u * s * (b - a) + 3 * s * s * (1 - b)
}

/** Iterações de Newton da curva: as mesmas 6 do shader (a inclinação da curva nunca chega a zero). */
export const EASE_ITERATIONS = 6

/** A curva das transformações, `cubic-bezier(.65, 0, .35, 1)`, de x ∈ [0, 1] para y ∈ [0, 1]. */
export function easeMorph(x: number): number {
  if (x <= 0) return 0
  if (x >= 1) return 1
  let s = x
  for (let i = 0; i < EASE_ITERATIONS; i += 1) {
    const slope = bezSlope(X1, X2, s)
    s = Math.min(1, Math.max(0, s - (bez(X1, X2, s) - x) / Math.max(slope, 1e-4)))
  }
  return bez(Y1, Y2, s)
}

/** Quanto do arco perpendicular (fração da distância percorrida): 12%. */
export const ARC = TIMELINE.morph.arc

/** O progresso próprio de uma partícula (0..1): começa no atraso dela e anda o resto da transformação. */
export function particleProgress(progress: number, delay: number, span: number): number {
  if (span <= 0) return progress >= delay ? 1 : 0
  return Math.min(1, Math.max(0, (progress - delay) / span))
}

/**
 * Quanto do DÍGITO ainda aparece (1 = só o dígito, 0 = só o ponto) com o progresso próprio `t` da partícula, sem a
 * curva: cai em linha reta de 1 a 0 nos primeiros 40% do caminho.
 */
export function glyphMix(t: number): number {
  return Math.min(1, Math.max(0, 1 - t / PARTICLES.glyphFadeUntil))
}

export const fract = (v: number) => v - Math.floor(v)

/**
 * Quanto do flutuar já vale em `timeS` (s): 0 enquanto o cartaz ainda aparece, 1 a partir de 0,75 s. O flutuar em si
 * (duas senoides calmas por partícula, períodos de 1,6 a 2,6 s, zeradas no instante 0) está em `particleState`
 * (plan.ts) e no shader, com os mesmos números.
 */
export function driftRamp(timeS: number): number {
  const [from, to] = PARTICLES.driftRampS
  const t = Math.min(1, Math.max(0, (timeS - from) / (to - from)))
  return t * t * (3 - 2 * t)
}

/** O brilho no céu de dados: entre 80% e 100% (1 no instante 0, igual ao cartaz). Mesmos números no shader. */
export function twinkle(seed: number, timeS: number): number {
  const [low, high] = PARTICLES.twinkle
  const w = (2 * Math.PI) / (0.9 + fract(seed * 7.3))
  return high - (high - low) * 0.5 * (1 - Math.cos(timeS * w))
}
