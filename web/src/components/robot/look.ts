/**
 * Como o robô fica parado em cada estado (docs/MIRA_SITE.md, seção 6.3). Puro, sem DOM e sem React: o `RobotFace`
 * desenha com isto (no servidor e no React) e o `robotController` aplica exatamente os mesmos valores no DOM. Assim o
 * desenho de um estado é o mesmo venha de onde vier, e a troca entre o desenho do servidor e o controlador não pula.
 *
 * O movimento (piscar, olhar, falar, os laços) mora no controlador; aqui só o quadro parado de cada estado e as contas
 * que os dois usam (caminhos e transformações em unidades do viewBox 0 0 120 120).
 */
import type { IrisState } from '../../lib/iris'
import {
  ANTENNA,
  DOTS_MIN_PX,
  EYE,
  EYE_ARC,
  EYE_ARC_WIDTH,
  MOUTH,
  MOUTH_WIDTH,
  ROBOT_COLORS,
  SOLID,
  quadPath,
} from './geometry'
import type { Circle, Point, Quad } from './geometry'

/** Os 7 estados do app (`IrisState`) e o `speaking` do site (a boca acompanha as letras do balão). */
export type RobotState = IrisState | 'speaking'

/** `dots`: o robô feito de pontos (64 px ou mais); `solid`: a cabeça cheia com o degradê do logo (menos de 64 px). */
export type RobotVariant = 'dots' | 'solid'

export const ROBOT_STATES: readonly RobotState[] = [
  'idle',
  'attention',
  'listening',
  'thinking',
  'speaking',
  'acting',
  'done',
  'error',
]

/** A variante pelo tamanho na tela: abaixo de `DOTS_MIN_PX`, os pontos ficariam finos demais. */
export function variantFor(size: number): RobotVariant {
  return size < DOTS_MIN_PX ? 'solid' : 'dots'
}

export function isRobotState(value: unknown): value is RobotState {
  return typeof value === 'string' && (ROBOT_STATES as readonly string[]).includes(value)
}

// ---------- tempos (ms) ----------

/** Os tempos do robô (seção 6.4). O balão do site digita no mesmo ritmo (`MOTION.robotCharMs` de site/brand.ts). */
export const ROBOT_TIMING = {
  /** Piscar: fecha, segura, abre. */
  blinkCloseMs: 70,
  blinkHoldMs: 40,
  blinkOpenMs: 110,
  /** Intervalo do piscar sozinho e a chance de piscar duas vezes. */
  blinkEveryMs: [3500, 7000],
  doubleBlinkChance: 0.15,
  /** Entre as duas piscadas de uma piscada dupla. */
  doubleBlinkGapMs: 90,
  winkMs: 400,
  /** O "feito" fica na tela e volta ao repouso. */
  doneMs: 600,
  /** O anel que sai da luz da antena (uma vez). */
  attentionMs: 1200,
  /** A luz da antena a cada tecla, ouvindo. */
  pulseMs: 900,
  /** Meia-vida da suavização do olhar (os quadros param quando ele assenta). */
  gazeHalfLifeMs: 90,
  /** Uma olhada (troca de tela, olhada sozinha): vai, fica e volta. */
  glanceHoldMs: 700,
  /** Olhadas sozinhas sem ponteiro (site): a cada 5–9 s, depois de 3 s sem o ponteiro se mexer. */
  wanderEveryMs: [5000, 9000],
  wanderIdleMs: 3000,
  /** Pensando: a volta da pupila e a respiração da luz. */
  thinkingOrbitMs: 2400,
  thinkingBreathMs: 1600,
  /** Os três pontinhos do "pensando" (variante pontos). */
  thoughtWaveMs: 1200,
  /** Agindo: uma volta do arco em volta da cabeça. */
  actingLapMs: 1200,
  /** Falando: a boca pula a cada 90–160 ms. */
  talkHopMs: [90, 160],
  /** O balão: ms por letra e a pausa depois de pontuação. */
  charMs: 24,
  punctuationMs: 120,
  /** Palavras deste tamanho ou mais ganham uma piscada ao terminar de sair. */
  longWord: 8,
} as const

// ---------- olhos ----------

/** As medidas do olho de cada variante (relativas ao centro do olho). */
export interface EyeSpec {
  readonly ringR: number
  readonly ringWidth: number
  readonly pupilR: number
  readonly rest: Point
  readonly travel: number
  readonly glintR: number
  readonly glintOffset: Point
  /** O arco do "feito" e da piscadela, e o traço do "não deu". */
  readonly arc: Quad
  readonly arcWidth: number
  readonly lineHalf: number
}

const scaleQuad = (q: Quad, k: number): Quad => ({
  from: { x: q.from.x * k, y: q.from.y * k },
  control: { x: q.control.x * k, y: q.control.y * k },
  to: { x: q.to.x * k, y: q.to.y * k },
})

const DOTS_EYE: EyeSpec = {
  ringR: EYE.ringR,
  ringWidth: EYE.ringWidth,
  pupilR: EYE.pupilR,
  rest: EYE.pupilRest,
  travel: EYE.pupilTravel,
  glintR: EYE.glintR,
  glintOffset: EYE.glintOffset,
  arc: EYE_ARC,
  arcWidth: EYE_ARC_WIDTH,
  lineHalf: 5.5,
}

const SOLID_EYE: EyeSpec = {
  ringR: SOLID.eyeRingR,
  ringWidth: SOLID.eyeRingWidth,
  pupilR: SOLID.pupilR,
  rest: SOLID.pupilRest,
  travel: SOLID.pupilTravel,
  glintR: SOLID.glintR,
  glintOffset: SOLID.glintOffset,
  // Na cheia não há o disco: o arco e o traço são um pouco maiores e mais grossos, como o anel.
  arc: scaleQuad(EYE_ARC, 1.25),
  arcWidth: SOLID.eyeRingWidth,
  lineHalf: 7,
}

export function eyeSpec(variant: RobotVariant): EyeSpec {
  return variant === 'solid' ? SOLID_EYE : DOTS_EYE
}

/** Folga mínima entre a pupila e a borda interna do anel (a mesma do teste do contrato). */
const RING_CLEARANCE = 0.4

/**
 * O máximo que o centro da pupila (na escala `scale`) anda a partir do centro do olho sem chegar perto do anel: o
 * `travel` da geometria, menor quando a pupila cresce (ouvindo, × 1,2).
 */
export function maxTravel(variant: RobotVariant, scale = 1): number {
  const e = eyeSpec(variant)
  return Math.max(0, Math.min(e.travel, e.ringR - e.ringWidth / 2 - e.pupilR * scale - RING_CLEARANCE))
}

/** Pensando: o centro da volta da pupila, em cima à direita, a (travel − 1) do centro do olho (seção 6.3). */
export const THINKING_ORBIT_R = 1
const THINKING_PUPIL_SCALE = 0.85

export function thinkingCenter(variant: RobotVariant): Point {
  const d = maxTravel(variant, THINKING_PUPIL_SCALE) - THINKING_ORBIT_R
  return { x: round(d * Math.SQRT1_2), y: round(-d * Math.SQRT1_2) }
}

// ---------- boca ----------

export type MouthLook =
  | { readonly kind: 'curve'; readonly curve: Quad }
  /** O "o" de quem ouve; o raio cresce com a voz. */
  | { readonly kind: 'open'; readonly r: number }
  /** A boca falando: a elipse de `MOUTH.talk` com a altura `ry`. */
  | { readonly kind: 'talk'; readonly ry: number }

/** O traço do "o" de quem ouve (seção 6.3). */
export const MOUTH_OPEN_WIDTH = 2.6
/** A altura da boca falando no quadro parado (o meio entre `ryMin` e `ryMax`). */
export const TALK_REST_RY = 3.2

export interface MouthPaint {
  readonly fill: string
  readonly stroke: string
  readonly width: number
}

export function mouthPath(m: MouthLook): string {
  switch (m.kind) {
    case 'curve':
      return quadPath(m.curve)
    case 'open':
      return ellipsePath(MOUTH.open.x, MOUTH.open.y, m.r, m.r)
    case 'talk':
      return ellipsePath(MOUTH.talk.cx, MOUTH.talk.cy, MOUTH.talk.rx, m.ry)
  }
}

/** Tinta na variante pontos; branco na cheia (como o logo). A boca falando é cheia; as outras, traço. */
export function mouthPaint(m: MouthLook, variant: RobotVariant): MouthPaint {
  const color = variant === 'solid' ? ROBOT_COLORS.white : ROBOT_COLORS.ink
  if (m.kind === 'talk') return { fill: color, stroke: color, width: variant === 'solid' ? 1.6 : 1.2 }
  if (m.kind === 'open') return { fill: 'none', stroke: color, width: variant === 'solid' ? 3.4 : MOUTH_OPEN_WIDTH }
  return { fill: 'none', stroke: color, width: variant === 'solid' ? SOLID.mouthWidth : MOUTH_WIDTH }
}

function ellipsePath(cx: number, cy: number, rx: number, ry: number): string {
  const x = fmt(cx - rx)
  const a = `${fmt(rx)} ${fmt(ry)}`
  return `M${x} ${fmt(cy)}a${a} 0 1 0 ${fmt(2 * rx)} 0a${a} 0 1 0 ${fmt(-2 * rx)} 0Z`
}

// ---------- antena ----------

/** A luz de status na ponta da antena, na posição da variante. */
export function tipCircle(variant: RobotVariant): Circle {
  return variant === 'solid' ? SOLID.tip : ANTENNA.tip
}

// ---------- o quadro parado de cada estado ----------

export type EyeShape = 'open' | 'arc' | 'line'

export interface RobotLook {
  /** `open`: anel e pupila; `arc`: "^" (feito); `line`: traço reto (não deu). */
  readonly eyes: EyeShape
  /** Agindo, os olhos ficam apertados (escala vertical). */
  readonly eyeScaleY: number
  /** O centro da pupila, relativo ao centro do olho. */
  readonly pupil: Point
  readonly pupilScale: number
  readonly mouth: MouthLook
  readonly tip: { readonly color: string; readonly opacity: number }
  /** Não deu: o rosto a 75% e acinzentado. */
  readonly dim: boolean
  /** Agindo: o arco que corre em volta da cabeça. */
  readonly ring: boolean
  /** Pensando: os três pontinhos acima, à direita (só na variante pontos). */
  readonly thought: boolean
}

/** O robô parado em `state` (a tabela da seção 6.3). */
export function robotLook(state: RobotState, variant: RobotVariant): RobotLook {
  const eye = eyeSpec(variant)
  const base: RobotLook = {
    eyes: 'open',
    eyeScaleY: 1,
    pupil: eye.rest,
    pupilScale: 1,
    mouth: { kind: 'curve', curve: MOUTH.smile },
    tip: { color: ROBOT_COLORS.accent, opacity: 1 },
    dim: false,
    ring: false,
    thought: false,
  }
  switch (state) {
    case 'idle':
    case 'attention':
      return base
    case 'listening':
      return { ...base, pupil: { x: 0, y: 0 }, pupilScale: 1.2, mouth: { kind: 'open', r: MOUTH.open.r } }
    case 'thinking':
      return {
        ...base,
        pupil: thinkingCenter(variant),
        pupilScale: THINKING_PUPIL_SCALE,
        mouth: { kind: 'curve', curve: MOUTH.flat },
        tip: { color: ROBOT_COLORS.accent, opacity: 0.4 },
        thought: variant === 'dots',
      }
    case 'speaking':
      return { ...base, mouth: { kind: 'talk', ry: TALK_REST_RY } }
    case 'acting':
      return { ...base, eyeScaleY: 0.7, ring: true }
    case 'done':
      return { ...base, eyes: 'arc', mouth: { kind: 'curve', curve: MOUTH.wide }, tip: { color: ROBOT_COLORS.done, opacity: 1 } }
    case 'error':
      return {
        ...base,
        eyes: 'line',
        mouth: { kind: 'curve', curve: MOUTH.frown },
        tip: { color: ROBOT_COLORS.error, opacity: 1 },
        dim: true,
      }
  }
}

// ---------- o que os dois desenhos escrevem (strings iguais no servidor e no DOM) ----------

/** Número curto para atributos: até 3 casas, sem "-0". */
export function fmt(value: number): string {
  return String(round(value))
}

function round(value: number): number {
  const r = Math.round(value * 1000) / 1000
  return Object.is(r, -0) ? 0 : r
}

/**
 * O olho achatado (`scaleY`, em volta do centro dele) e deslocado (`dx`, `dy`: o rosto virando para onde olha). Sem
 * nada disso, `null`: o atributo some, como no desenho do servidor.
 */
export function eyeTransform(center: Point, scaleY: number, dx = 0, dy = 0): string | null {
  const sy = round(scaleY)
  const tx = round(dx)
  const ty = round(center.y * (1 - sy) + dy)
  if (sy === 1 && tx === 0 && ty === 0) return null
  return `matrix(1 0 0 ${sy} ${tx} ${ty})`
}

/** A pupila (desenhada em volta da origem) no centro do olho + `offset`, na escala `scale`. */
export function pupilTransform(center: Point, offset: Point, scale = 1): string {
  const base = `translate(${fmt(center.x + offset.x)} ${fmt(center.y + offset.y)})`
  const s = round(scale)
  return s === 1 ? base : `${base} scale(${s})`
}

/** Algo deslocado (a boca virando com o rosto). Sem deslocamento, `null`. */
export function translateTransform(dx: number, dy: number): string | null {
  const x = round(dx)
  const y = round(dy)
  return x === 0 && y === 0 ? null : `translate(${x} ${y})`
}

/** A luz da antena maior (`scale`) em volta do centro dela. Sem escala, `null`. */
export function scaleAround(center: Point, scale: number): string | null {
  const s = round(scale)
  if (s === 1) return null
  return `matrix(${s} 0 0 ${s} ${fmt(center.x * (1 - s))} ${fmt(center.y * (1 - s))})`
}

/** O arco do "agindo": 28% do contorno da cabeça (o caminho tem `pathLength` 100). */
export const RING_DASH = '28 72'

/** Os três pontinhos do "pensando", acima e à direita da cabeça (variante pontos), e a opacidade parada de cada um. */
export const THOUGHT_DOTS: readonly (Circle & { readonly opacity: number })[] = [
  { x: 95, y: 24, r: 1.7, opacity: 0.45 },
  { x: 102.5, y: 17, r: 2.2, opacity: 0.7 },
  { x: 110.5, y: 10.5, r: 2.7, opacity: 0.95 },
]

/** A cabeça cheia por dentro (o arco do "agindo" na variante cheia corre aqui, em branco). */
export const SOLID_RING_SCALE = 0.84
