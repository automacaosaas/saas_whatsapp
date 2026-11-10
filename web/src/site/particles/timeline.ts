/**
 * A linha do tempo do herói como função pura do tempo (docs/MIRA_SITE.md, seção 5.4): em que trecho estamos, quanto
 * da transformação andou e o estado de cada efeito (lâmpada, brilho do toldo, ligações, sinais, respiro do centro,
 * nomes, ponteiro, flutuar). O motor (WebGL ou Canvas 2D) só lê daqui; os testes conferem sem DOM. Frente HERO.
 */
import { PARTICLES, POINTER, TIMELINE } from '../hero/config'
import type { StepId } from '../hero/config'
import { F1, F3_NEXO } from './formations'
import type { FormationId } from './formations'

export interface Segment {
  readonly kind: 'hold' | 'morph'
  readonly from: FormationId
  readonly to: FormationId
  /** ms desde o começo. */
  readonly start: number
  /** ms; o último trecho (o rosto) não acaba. */
  readonly end: number
  /** Maior atraso de um ponto na transformação (ms). */
  readonly maxDelay: number
}

const T = TIMELINE

/** Os sete trechos: P1, M1, P2, M2, P3, M3 e o rosto parado (P4). */
export const SEGMENTS: readonly Segment[] = [
  { kind: 'hold', from: 'f1', to: 'f1', start: T.p1.from, end: T.p1.to, maxDelay: 0 },
  { kind: 'morph', from: 'f1', to: 'f2', start: T.m1.from, end: T.m1.to, maxDelay: T.m1.maxDelay },
  { kind: 'hold', from: 'f2', to: 'f2', start: T.p2.from, end: T.p2.to, maxDelay: 0 },
  { kind: 'morph', from: 'f2', to: 'f3', start: T.m2.from, end: T.m2.to, maxDelay: T.m2.maxDelay },
  { kind: 'hold', from: 'f3', to: 'f3', start: T.p3.from, end: T.p3.to, maxDelay: 0 },
  { kind: 'morph', from: 'f3', to: 'f4', start: T.m3.from, end: T.m3.to, maxDelay: T.m3.partDelay.tip },
  { kind: 'hold', from: 'f4', to: 'f4', start: T.p4.at, end: Number.POSITIVE_INFINITY, maxDelay: 0 },
]

/** O passo da legenda de cada formação. */
export const STEP_OF: Readonly<Record<FormationId, StepId>> = { f1: 'pontos', f2: 'empresa', f3: 'nexo', f4: 'rosto' }

/** As formações na ordem da história. */
export const STEPS: readonly StepId[] = ['pontos', 'empresa', 'nexo', 'rosto']

/** Quando o rosto fica pronto (fim do M3): a hora da troca para o SVG. */
export const FACE_AT = T.p4.at

/** O índice do trecho em `ms` (antes do começo, o primeiro). */
export function segmentIndexAt(ms: number): number {
  for (let i = SEGMENTS.length - 1; i >= 0; i -= 1) if (ms >= SEGMENTS[i].start) return i
  return 0
}

/** Quanto da transformação andou (0..1); num trecho parado, 1. */
export function segmentProgress(segment: Segment, ms: number): number {
  if (segment.kind === 'hold') return 1
  return clamp01((ms - segment.start) / (segment.end - segment.start))
}

/** A fração do trecho que é atraso: cada ponto anda `1 − isto` da transformação. */
export function delayFraction(segment: Segment): number {
  if (segment.kind === 'hold') return 0
  return segment.maxDelay / (segment.end - segment.start)
}

/** O que acontece de um quadro para o outro: passos alcançados e transformações que começaram. */
export interface TimelineEvent {
  readonly type: 'step' | 'morph'
  readonly step: StepId
  /** Na transformação: de onde ela sai. */
  readonly from?: StepId
}

/**
 * Os eventos entre `prevMs` (exclusivo) e `ms` (inclusivo), na ordem. Com `prevMs` negativo, o começo (o passo
 * "pontos") também conta.
 */
export function eventsBetween(prevMs: number, ms: number): TimelineEvent[] {
  const out: TimelineEvent[] = []
  for (const s of SEGMENTS) {
    if (s.start > prevMs && s.start <= ms) {
      if (s.kind === 'hold') out.push({ type: 'step', step: STEP_OF[s.to] })
      else out.push({ type: 'morph', step: STEP_OF[s.to], from: STEP_OF[s.from] })
    }
  }
  return out
}

export interface Signal {
  /** Índice do satélite de onde o sinal sai (F3_NEXO.satellites). */
  readonly from: number
  /** 0..1, do satélite ao centro. */
  readonly t: number
}

export interface Effects {
  /** Giro do aglomerado (rad), só na F1. */
  readonly spin: number
  /** A lâmpada da loja: 0 apagada, 1 acesa. */
  readonly lamp: number
  /** O clarão enquanto ela acende (0..1..0). */
  readonly lampPulse: number
  /** O brilho do toldo: posição 0..1 da esquerda para a direita; −1 sem brilho. */
  readonly shimmer: number
  /** O respiro do centro do nexo (escala). */
  readonly hubScale: number
  /** As ligações do nexo: quanto delas está desenhado (do centro para fora) e a opacidade da camada. */
  readonly lineReveal: number
  readonly lineAlpha: number
  readonly signals: readonly Signal[]
  /** O empurrão máximo do ponteiro neste trecho (px). */
  readonly pointerMax: number
  /** O flutuar (px) no começo e no fim do trecho (numa transformação, cada ponto passa de um ao outro). */
  readonly drift: readonly [number, number]
  /** Os nomes do nexo (a partir de 768 px). */
  readonly labels: boolean
}

const DRIFT: Readonly<Record<FormationId, number>> = PARTICLES.driftPx

const POINTER_HOLD: Readonly<Record<FormationId, number>> = {
  f1: POINTER.pushPx,
  f2: POINTER.storefrontMaxPx,
  f3: POINTER.pushPx,
  f4: 0,
}

/** O estado de cada efeito em `ms`. */
export function effectsAt(ms: number): Effects {
  const segment = SEGMENTS[segmentIndexAt(ms)]

  const spin = segment.kind === 'hold' && segment.to === 'f1' ? (F1.spinRadPerS * Math.max(0, ms)) / 1000 : 0

  const lampStart = T.p2.from + T.p2.lampAt
  const lampRaw = ms < T.p2.from ? 0 : clamp01((ms - lampStart) / T.p2.lampMs)
  const lampPulse = lampRaw > 0 && lampRaw < 1 ? Math.sin(Math.PI * lampRaw) : 0

  const shimmerStart = T.p2.from + T.p2.shimmerAt
  const shimmerT = (ms - shimmerStart) / T.p2.shimmerMs
  const shimmer = shimmerT >= 0 && shimmerT <= 1 ? -0.15 + 1.3 * shimmerT : -1

  const breatheStart = T.p3.from + T.p3.breatheAt
  const breatheT = (ms - breatheStart) / T.p3.breatheMs
  const hubScale = breatheT > 0 && breatheT < 1 ? 1 + (T.p3.breatheScale - 1) * Math.sin(Math.PI * breatheT) : 1

  const revealStart = T.m2.to - T.m2.linksMs
  const lineReveal = clamp01((ms - revealStart) / T.m2.linksMs)
  const lineAlpha =
    ms < revealStart ? 0 : ms < T.m3.from ? 1 : clamp01(1 - (ms - T.m3.from) / T.m3.linesFadeMs)

  const signals: Signal[] = []
  for (let k = 0; k < T.p3.signals; k += 1) {
    const start = T.p3.from + T.p3.signalsAt + k * T.p3.signalGap
    const t = (ms - start) / T.p3.signalMs
    if (t >= 0 && t <= 1) signals.push({ from: F3_NEXO.signalFrom[k % F3_NEXO.signalFrom.length], t })
  }

  const pointerMax =
    segment.kind === 'hold' ? POINTER_HOLD[segment.to] : segment.to === 'f4' ? POINTER.pushPx * POINTER.morphStrength * 0.5 : POINTER.pushPx * POINTER.morphStrength

  return {
    spin,
    lamp: lampRaw,
    lampPulse,
    shimmer,
    hubScale,
    lineReveal,
    lineAlpha,
    signals,
    pointerMax,
    drift: [DRIFT[segment.from], DRIFT[segment.to]],
    labels: ms >= T.p3.from && ms < T.m3.from,
  }
}

/** Os efeitos da pulada para o rosto: tudo apagando, sem ponteiro nem nomes. */
export function jumpEffects(previous: Effects, progress: number): Effects {
  return {
    spin: 0,
    lamp: 1,
    lampPulse: 0,
    shimmer: -1,
    hubScale: 1,
    lineReveal: previous.lineReveal,
    lineAlpha: previous.lineAlpha * clamp01(1 - progress * 2),
    signals: [],
    pointerMax: 0,
    drift: [previous.drift[0], 0],
    labels: false,
  }
}

export const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v)

/** Onde um sinal está (unidades), quão aceso e se é verde (o satélite de onde ele sai). */
export function signalState(signal: Signal): { x: number; y: number; alpha: number; green: number } {
  const sat = F3_NEXO.satellites[signal.from]
  const hub = F3_NEXO.hub
  const dx = hub.x - sat.x
  const dy = hub.y - sat.y
  const len = Math.hypot(dx, dy) || 1
  const from = { x: sat.x + (dx / len) * (sat.r + 1.4), y: sat.y + (dy / len) * (sat.r + 1.4) }
  const to = { x: hub.x - (dx / len) * (hub.r + 1.8), y: hub.y - (dy / len) * (hub.r + 1.8) }
  // Sai devagar, acelera no meio e chega suave; acende e apaga nas pontas.
  const t = signal.t < 0.5 ? 2 * signal.t * signal.t : 1 - (-2 * signal.t + 2) ** 2 / 2
  return {
    x: from.x + (to.x - from.x) * t,
    y: from.y + (to.y - from.y) * t,
    alpha: Math.min(1, Math.sin(Math.PI * signal.t) * 1.6),
    green: sat.cls === 'green' ? 1 : 0,
  }
}
