/**
 * A conta do movimento de cada ponto (docs/MIRA_SITE.md, seção 5.1), igual na GPU (o shader de engine-webgl.ts), na
 * CPU (engine-2d.ts) e nos testes. Frente HERO.
 *
 * Posição = mix(de, para, e) + uma curvinha perpendicular (±0,15 · distância · sin(π·e)), com
 * e = curva((progresso − atraso) / (1 − atrasoMáximo)). A curva é a das transformações, `cubic-bezier(.65, 0, .35, 1)`.
 */
import { MOTION } from '../brand'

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

/** Quanto da curvinha perpendicular (fração da distância percorrida). */
export const CURVE = 0.15

/** O progresso próprio de um ponto: começa no seu atraso e anda o resto da transformação. */
export function particleProgress(progress: number, delay: number, span: number): number {
  if (span <= 0) return progress >= delay ? 1 : 0
  return Math.min(1, Math.max(0, (progress - delay) / span))
}

/**
 * Onde o ponto está (em unidades do quadro) com progresso próprio `e` já com a curva: no meio do caminho, a curvinha
 * para um dos lados (`side` = −1 ou 1).
 */
export function pathPoint(
  fromX: number,
  fromY: number,
  toX: number,
  toY: number,
  e: number,
  side: number,
): { x: number; y: number } {
  const dx = toX - fromX
  const dy = toY - fromY
  const len = Math.hypot(dx, dy)
  let x = fromX + dx * e
  let y = fromY + dy * e
  if (len > 1e-3) {
    const bend = CURVE * len * Math.sin(Math.PI * e) * side
    x += (-dy / len) * bend
    y += (dx / len) * bend
  }
  return { x, y }
}

/** O lado da curvinha a partir da semente do ponto (0..1). */
export const curveSide = (seed: number) => (seed < 0.5 ? -1 : 1)

/**
 * O flutuar (px): duas senoides lentas por ponto (períodos de 6 a 10 s), zeradas no instante 0 (o canvas nasce
 * exatamente em cima do cartaz). Mesmos números no shader.
 */
export function drift(seed: number, timeS: number, amplitude: number): { x: number; y: number } {
  if (amplitude === 0) return { x: 0, y: 0 }
  const w1 = (2 * Math.PI) / (6 + 4 * fract(seed * 13.7))
  const w2 = (2 * Math.PI) / (6 + 4 * fract(seed * 29.3))
  const p1 = seed * 43.1
  const p2 = seed * 71.7
  return {
    x: amplitude * (Math.sin(timeS * w1 + p1) - Math.sin(p1)),
    y: amplitude * (Math.sin(timeS * w2 + p2) - Math.sin(p2)),
  }
}

export const fract = (v: number) => v - Math.floor(v)

/**
 * O empurrão do ponteiro (px) num ponto a `dist` px dele: até `push` px colado ao ponteiro, zero a partir de `radius`.
 * Mesma forma no shader.
 */
export function pointerPush(dist: number, radius: number, push: number): number {
  if (radius <= 0 || dist >= radius) return 0
  const f = 1 - dist / radius
  return push * f * f
}

/** O anel do toque: empurra os pontos perto da frente do anel (largura ~14 px). Mesma forma no shader. */
export function ringPush(dist: number, ringRadius: number, push: number): number {
  if (push <= 0) return 0
  const d = (dist - ringRadius) / 14
  return push * Math.exp(-d * d)
}
