/**
 * A linha do tempo da história como função pura do tempo (spec v2, 1.4): quanto da transformação andou, até quando
 * o canvas ainda aparece e quais deixas (`CUES`, hero/config.ts) caem entre dois instantes. O motor só lê daqui; os
 * testes conferem sem DOM. O tempo é sempre o de relógio de parede, sem contar as pausas.
 */
import { CUES, TIMELINE } from '../hero/config'
import type { CueId } from '../hero/config'

export const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v)

/** A fração da transformação que é atraso (300 de 1.600 ms): cada partícula anda `1 − isto`. */
export const MORPH_DELAY = TIMELINE.morph.maxDelay / (TIMELINE.morph.to - TIMELINE.morph.from)

/** Quanto da transformação "os dados viram o planeta" andou em `ms` (0 no céu de dados, 1 a partir de 2.200 ms). */
export function morphProgress(ms: number): number {
  return clamp01((ms - TIMELINE.morph.from) / (TIMELINE.morph.to - TIMELINE.morph.from))
}

/** Depois da troca para o SVG nítido o canvas está invisível: não há mais o que desenhar. */
export const DRAW_UNTIL = TIMELINE.crossfade[1]

/** As deixas entre `prevMs` (exclusivo) e `ms` (inclusivo), na ordem. Com `prevMs` negativo, a primeira também conta. */
export function cuesBetween(prevMs: number, ms: number): CueId[] {
  return CUES.filter((cue) => cue.at > prevMs && cue.at <= ms).map((cue) => cue.id)
}

/** Quando o cartão `i` (na ordem de pouso) começa a pousar, e quando termina. */
export function landingWindow(i: number): readonly [number, number] {
  const at = TIMELINE.cards.at[Math.min(Math.max(0, i), TIMELINE.cards.at.length - 1)]
  return [at, at + TIMELINE.cards.ms]
}

/** O intervalo entre um pouso e o seguinte (ms): o CSS usa o mesmo número (`--i` × 140 ms). */
export const LANDING_GAP = TIMELINE.cards.at[1] - TIMELINE.cards.at[0]
