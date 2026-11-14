/**
 * Como o robô fica parado em cada estado (docs/MIRA_SITE.md, seção 6.3, e a tabela de estados de
 * brand/persona/README.md). Puro, sem DOM e sem React: o `RobotFace` desenha com isto (no servidor e no React) e o
 * `robotController` aplica exatamente os mesmos valores no DOM. Assim o desenho de um estado é o mesmo venha de onde
 * vier, e a troca entre o desenho do servidor e o controlador não pula.
 *
 * O movimento (piscar, olhar, falar, os laços) mora no controlador; aqui só o quadro parado de cada estado e as contas
 * que os dois usam (caminhos e transformações em unidades do viewBox 0 0 120 120).
 */
import type { IrisState } from '../../lib/iris'
import { ANTENNA, DOTS_MIN_PX, EYE, EYE_LID, MOUTH, MOUTH_WIDTH, ROBOT_COLORS, SOLID } from './geometry'
import type { Circle, Point } from './geometry'

/** Os 7 estados do app (`IrisState`) e o `speaking` do site (a boca acompanha as letras do balão). */
export type RobotState = IrisState | 'speaking'

/** `dots`: o robô feito de pontos (64 px ou mais); `solid`: a cabeça cheia anil-noite (menos de 64 px). */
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

// ---------- cores do rosto ----------

/**
 * A cor do rosto (os discos dos olhos, as pálpebras, os traços e a boca): noite na variante pontos, sobre o fundo
 * claro; luar na cheia, sobre a cabeça anil-noite.
 */
export function featureColor(variant: RobotVariant): string {
  return variant === 'solid' ? ROBOT_COLORS.luar : ROBOT_COLORS.ink
}

/** A pupila, no outro tom: o brilho luar no olho noite (pontos), a pupila noite no olho luar (cheia). */
export function pupilColor(variant: RobotVariant): string {
  return variant === 'solid' ? ROBOT_COLORS.ink : ROBOT_COLORS.luar
}

// ---------- olhos ----------

/** As medidas do olho de cada variante (relativas ao centro do olho). */
export interface EyeSpec {
  /** O disco: a lua cheia. */
  readonly discR: number
  /** A pupila (o brilho luar, na variante pontos). */
  readonly pupilR: number
  readonly rest: Point
  readonly travel: number
  /** A pálpebra de lua do "feito" e da piscadinha, cheia, relativa ao centro do olho. */
  readonly lid: string
  /** O traço reto do "não deu". */
  readonly lineWidth: number
  readonly lineHalf: number
}

const DOTS_EYE: EyeSpec = {
  discR: EYE.discR,
  pupilR: EYE.pupilR,
  rest: EYE.pupilRest,
  travel: EYE.pupilTravel,
  lid: EYE_LID,
  lineWidth: 2.8,
  lineHalf: 5.5,
}

const SOLID_EYE: EyeSpec = {
  discR: SOLID.eyeDiscR,
  pupilR: SOLID.pupilR,
  rest: SOLID.pupilRest,
  travel: SOLID.pupilTravel,
  lid: SOLID.lid,
  // Na cheia, o traço é um pouco maior e mais grosso, para ler a 22–56 px.
  lineWidth: 3.6,
  lineHalf: 7,
}

export function eyeSpec(variant: RobotVariant): EyeSpec {
  return variant === 'solid' ? SOLID_EYE : DOTS_EYE
}

/** Folga mínima entre a pupila e a borda do disco (a mesma do teste do contrato). */
const DISC_CLEARANCE = 0.4

/**
 * O máximo que o centro da pupila (na escala `scale`) anda a partir do centro do olho sem chegar perto da borda do
 * disco: o `travel` da geometria, menor quando o disco não comporta (a pupila maior da cheia ouvindo, × 1,2).
 */
export function maxTravel(variant: RobotVariant, scale = 1): number {
  const e = eyeSpec(variant)
  return Math.max(0, Math.min(e.travel, e.discR - e.pupilR * scale - DISC_CLEARANCE))
}

/**
 * Pensando: o centro da volta da pupila, em cima à direita, a (travel − 1) do centro do olho (seção 6.3): (2,6; −2,6)
 * nas duas variantes, como no quadro da marca.
 */
export const THINKING_ORBIT_R = 1
const THINKING_PUPIL_SCALE = 0.85

export function thinkingCenter(variant: RobotVariant): Point {
  const d = maxTravel(variant, THINKING_PUPIL_SCALE) - THINKING_ORBIT_R
  return { x: round(d * Math.SQRT1_2), y: round(-d * Math.SQRT1_2) }
}

// ---------- boca ----------

export type MouthLook =
  /** Uma lua cheia: a deitada do repouso, a maior do "feito" ou a de cabeça para baixo do "não deu" (`MOUTH`). */
  | { readonly kind: 'moon'; readonly d: string }
  /** A reta do "pensando", em traço. */
  | { readonly kind: 'line'; readonly d: string }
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
    case 'moon':
    case 'line':
      return m.d
    case 'open':
      return ellipsePath(MOUTH.open.x, MOUTH.open.y, m.r, m.r)
    case 'talk':
      return ellipsePath(MOUTH.talk.cx, MOUTH.talk.cy, MOUTH.talk.rx, m.ry)
  }
}

/**
 * Noite na variante pontos; luar na cheia. As luas e a boca falando são cheias; a reta e o "o", traço (a reta com 3
 * na pontos e 4 na cheia).
 */
export function mouthPaint(m: MouthLook, variant: RobotVariant): MouthPaint {
  const color = featureColor(variant)
  switch (m.kind) {
    case 'moon':
      return { fill: color, stroke: 'none', width: 0 }
    case 'line':
      return { fill: 'none', stroke: color, width: variant === 'solid' ? SOLID.mouthWidth : MOUTH_WIDTH }
    case 'open':
      return { fill: 'none', stroke: color, width: variant === 'solid' ? 3.4 : MOUTH_OPEN_WIDTH }
    case 'talk':
      return { fill: color, stroke: color, width: variant === 'solid' ? 1.6 : 1.2 }
  }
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

export interface TipLook {
  readonly color: string
  readonly opacity: number
}

/**
 * A ponta da antena apagada (uma luz por tela: só o robô vivo da tela acende a dele). Fica da cor do corpo, a mesma em
 * todos os estados: anil-noite na cheia (como a haste) e noite na opacidade dos pontos da haste na de pontos. Apagada,
 * ela não segue o estado: nem os 40% do "pensando", nem o verde do "feito", nem o cinza do "não deu".
 */
export function unlitTip(variant: RobotVariant): TipLook {
  return variant === 'solid'
    ? { color: ROBOT_COLORS.anilNoite, opacity: 1 }
    : { color: ROBOT_COLORS.ink, opacity: ANTENNA.stemOpacity }
}

// ---------- o quadro parado de cada estado ----------

export type EyeShape = 'open' | 'arc' | 'line'

export interface RobotLook {
  /** `open`: a lua cheia com a pupila; `arc`: a pálpebra de lua (feito); `line`: traço reto (não deu). */
  readonly eyes: EyeShape
  /** Agindo, os olhos ficam apertados (escala vertical). */
  readonly eyeScaleY: number
  /** O centro da pupila, relativo ao centro do olho. */
  readonly pupil: Point
  readonly pupilScale: number
  readonly mouth: MouthLook
  readonly tip: TipLook
  /** Não deu: o rosto a 75%. */
  readonly dim: boolean
  /** Agindo: o arco que corre em volta da cabeça. */
  readonly ring: boolean
  /** Pensando: os três pontinhos acima, à direita (só na variante pontos). */
  readonly thought: boolean
}

/**
 * O robô parado em `state` (a tabela da seção 6.3 e de brand/persona/README.md). Com `lit` (o padrão), a ponta da
 * antena é a luz de status: urucum, a 40% pensando, verde no "feito" e cinza no "não deu". Sem `lit`, é a ponta
 * apagada de `unlitTip` em todos os estados; o resto do rosto não muda.
 */
export function robotLook(state: RobotState, variant: RobotVariant, lit = true): RobotLook {
  const look = litLook(state, variant)
  return lit ? look : { ...look, tip: unlitTip(variant) }
}

function litLook(state: RobotState, variant: RobotVariant): RobotLook {
  const eye = eyeSpec(variant)
  const base: RobotLook = {
    eyes: 'open',
    eyeScaleY: 1,
    pupil: eye.rest,
    pupilScale: 1,
    mouth: { kind: 'moon', d: MOUTH.smile },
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
        mouth: { kind: 'line', d: MOUTH.flat },
        tip: { color: ROBOT_COLORS.accent, opacity: 0.4 },
        thought: variant === 'dots',
      }
    case 'speaking':
      return { ...base, mouth: { kind: 'talk', ry: TALK_REST_RY } }
    case 'acting':
      return { ...base, eyeScaleY: 0.7, ring: true }
    case 'done':
      return { ...base, eyes: 'arc', mouth: { kind: 'moon', d: MOUTH.wide }, tip: { color: ROBOT_COLORS.done, opacity: 1 } }
    case 'error':
      return {
        ...base,
        eyes: 'line',
        mouth: { kind: 'moon', d: MOUTH.frown },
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

/** A cabeça cheia por dentro (o arco do "agindo" na variante cheia corre aqui, em luar). */
export const SOLID_RING_SCALE = 0.84
