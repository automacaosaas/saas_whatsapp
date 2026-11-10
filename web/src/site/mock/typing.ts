/**
 * A digitação das cenas (docs/MIRA_SITE.md, seção 9.2): 32 ms por letra ± 12 (com semente), +120 ms depois de
 * pontuação. Pura e determinística (sem `Math.random`): o mesmo texto digita igual em todo aparelho e nos testes.
 */
import { MOTION } from '../brand'

/** Gerador com semente (mulberry32): números de 0 a 1, sempre os mesmos para a mesma semente. */
export function seeded(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const PUNCTUATION = /[.,;:!?…]/

export interface TypingOptions {
  charMs?: number
  jitterMs?: number
  punctuationMs?: number
  /** Se a digitação passar disso, ela acelera por igual para caber (o roteiro manda). */
  maxMs?: number
}

/**
 * Quando cada letra aparece, em ms desde o começo da digitação: `schedule[i]` é a hora da letra `i` (a primeira sai
 * no tempo dela, não no zero). Crescente e com o mesmo tamanho do texto.
 */
export function typingSchedule(text: string, seed: number, options: TypingOptions = {}): number[] {
  const { charMs = MOTION.typing.charMs, jitterMs = MOTION.typing.jitterMs, punctuationMs = MOTION.typing.punctuationMs } =
    options
  const random = seeded(seed)
  const times: number[] = []
  let t = 0
  const chars = Array.from(text)
  for (let i = 0; i < chars.length; i++) {
    t += Math.max(8, charMs + (random() * 2 - 1) * jitterMs)
    if (i > 0 && PUNCTUATION.test(chars[i - 1])) t += punctuationMs
    times.push(t)
  }
  const total = times.length ? times[times.length - 1] : 0
  const { maxMs } = options
  if (maxMs !== undefined && total > maxMs && total > 0) {
    const k = maxMs / total
    return times.map((value) => Math.round(value * k))
  }
  return times.map((value) => Math.round(value))
}

/** Quantas letras já apareceram `elapsed` ms depois do começo. */
export function typedCount(schedule: readonly number[], elapsed: number): number {
  if (elapsed <= 0) return 0
  let lo = 0
  let hi = schedule.length
  while (lo < hi) {
    const mid = (lo + hi) >> 1
    if (schedule[mid] <= elapsed) lo = mid + 1
    else hi = mid
  }
  return lo
}

/** O texto até a letra `count` (contando letras de verdade, não metades de emoji). */
export function typedText(text: string, count: number): string {
  return Array.from(text).slice(0, count).join('')
}
