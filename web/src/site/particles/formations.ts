/**
 * As formações do herói em números (docs/MIRA_SITE.md, seção 5.3), no mesmo quadro 120 × 120 do robô
 * (components/robot/geometry.ts). A F4 (o rosto) é `ROBOT_PARTS` da geometria, sem cópia aqui. Frente HERO.
 *
 * O sampler (`sampler.ts`) transforma estas formas em alvos por classe de cor, numa grade de pontos.
 */
import { STAGE_PADDING } from '../../components/robot/geometry'
import type { Point } from '../../components/robot/geometry'
import type { ParticleClass } from '../brand'

export type FormationId = 'f1' | 'f2' | 'f3' | 'f4'

/** O centro do palco no quadro (as origens e os alvos são ordenados pelo ângulo em volta dele). */
export const FRAME_CENTER: Point = { x: 60, y: 60 }

/**
 * Efeitos de cada alvo, lidos pelo shader (e pelo Canvas 2D): a lâmpada que acende (F2), o brilho do toldo (F2), o
 * centro do nexo que respira (F3) e os pontos das ligações (F3).
 */
export const FX = { none: 0, lamp: 1, awning: 2, hub: 3, link: 4 } as const

/** F1 · pontos soltos: três nuvens gaussianas e poeira. */
export const F1 = {
  blobs: [
    { x: 52, y: 54 },
    { x: 70, y: 62 },
    { x: 60, y: 74 },
  ] as readonly Point[],
  /** Peso de cada nuvem (somam 1). */
  blobWeights: [0.36, 0.34, 0.3] as readonly number[],
  /**
   * σ como fração do menor lado do palco. A spec sugeria 0,18; com 0,1 as três nuvens ainda se fundem, mas o
   * aglomerado ganha miolo, lóbulos e borda (com 0,18 virava uma bola uniforme que enchia o palco).
   */
  sigmaFraction: 0.1,
  /** Parte dos pontos espalhada pelo palco inteiro. */
  dustShare: 0.15,
  /**
   * Onde a poeira pode cair, em unidades do quadro: largo o bastante para o palco de 704 × 380 (em 768 px o palco é
   * largo e a poeira vai até as bordas). Num palco mais estreito, o que sobra fica fora e é cortado.
   */
  dustBox: { x0: -72, x1: 192, y0: -12, y1: 132 },
  /** Parte da poeira concentrada em volta das nuvens (o resto, uniforme na caixa). */
  dustNearShare: 0.6,
  dustNearSigma: { x: 58, y: 38 },
  driftPx: 3,
  driftPeriodS: [6, 10],
  spinRadPerS: 0.02,
  /** O aglomerado gira em volta deste ponto (o meio das três nuvens). */
  spinCenter: { x: 60.67, y: 63.33 },
} as const

/** σ das nuvens em unidades do quadro: 0,18 · menor lado do palco, que mede 120 / (1 − 2 · folga) unidades. */
export const F1_SIGMA_UNITS = (F1.sigmaFraction * 120) / (1 - 2 * STAGE_PADDING)

export type Shape =
  | {
      readonly kind: 'line'
      readonly from: Point
      readonly to: Point
      readonly cls: ParticleClass
      readonly alpha?: number
    }
  | {
      readonly kind: 'rect'
      readonly x0: number
      readonly x1: number
      readonly y0: number
      readonly y1: number
      readonly cls: ParticleClass
      /** Cheio (true) ou só o contorno (false). */
      readonly fill: boolean
    }
  | {
      readonly kind: 'stripes'
      readonly x0: number
      readonly x1: number
      readonly y0: number
      readonly y1: number
      readonly width: number
      readonly classes: readonly ParticleClass[]
    }
  | {
      readonly kind: 'scallops'
      readonly x0: number
      readonly x1: number
      readonly y: number
      readonly r: number
      readonly step: number
      readonly classes: readonly ParticleClass[]
    }
  | { readonly kind: 'blob'; readonly c: Point; readonly r: number; readonly cls: ParticleClass }
  | { readonly kind: 'dot'; readonly c: Point; readonly r: number; readonly cls: ParticleClass }

/** F2 · sua empresa: a fachada de um comércio de bairro, de frente. */
export const F2_STOREFRONT: readonly Shape[] = [
  { kind: 'line', from: { x: 6, y: 100 }, to: { x: 114, y: 100 }, cls: 'ink', alpha: 0.45 },
  { kind: 'line', from: { x: 16, y: 26 }, to: { x: 16, y: 100 }, cls: 'ink' },
  { kind: 'line', from: { x: 104, y: 26 }, to: { x: 104, y: 100 }, cls: 'ink' },
  { kind: 'line', from: { x: 12, y: 26 }, to: { x: 108, y: 26 }, cls: 'ink' },
  { kind: 'rect', x0: 30, x1: 90, y0: 32, y1: 44, cls: 'ink', fill: false },
  { kind: 'line', from: { x: 38, y: 36.5 }, to: { x: 74, y: 36.5 }, cls: 'ink' },
  { kind: 'line', from: { x: 42, y: 40 }, to: { x: 66, y: 40 }, cls: 'ink' },
  { kind: 'stripes', x0: 10, x1: 110, y0: 50, y1: 60, width: 8, classes: ['blue', 'ink'] },
  { kind: 'scallops', x0: 10, x1: 110, y: 60, r: 4, step: 8, classes: ['blue', 'ink'] },
  { kind: 'rect', x0: 24, x1: 58, y0: 66, y1: 88, cls: 'ink', fill: false },
  { kind: 'line', from: { x: 41, y: 66 }, to: { x: 41, y: 88 }, cls: 'ink' },
  { kind: 'line', from: { x: 24, y: 77 }, to: { x: 58, y: 77 }, cls: 'ink' },
  { kind: 'rect', x0: 70, x1: 92, y0: 66, y1: 100, cls: 'ink', fill: false },
  { kind: 'rect', x0: 73, x1: 89, y0: 72, y1: 77, cls: 'green', fill: true },
  { kind: 'dot', c: { x: 88, y: 86 }, r: 1.35, cls: 'accent' },
  { kind: 'blob', c: { x: 22, y: 96 }, r: 3, cls: 'green' },
  { kind: 'blob', c: { x: 60, y: 96 }, r: 3, cls: 'green' },
  { kind: 'blob', c: { x: 96, y: 94 }, r: 3.5, cls: 'green' },
]

export interface NexoNode extends Point {
  readonly r: number
  readonly cls: Extract<ParticleClass, 'blue' | 'green'>
  /** O nome que aparece a partir de 768 px (pílula HTML por cima, `aria-hidden`). */
  readonly label?: string
  /** "Em breve": poucos pontos, alfa 0,35, pílula tracejada. */
  readonly soon?: boolean
}

/** F3 · tudo conectado: o centro (a empresa), oito satélites e as ligações pontilhadas. */
export const F3_NEXO = {
  hub: { x: 60, y: 60, r: 8, label: 'Sua empresa' },
  /** O miolo de destaque: depois sobe e vira a luz da antena (M3). */
  core: { x: 60, y: 60, r: 2.5 },
  satellites: [
    { x: 18, y: 36, r: 3, cls: 'blue' },
    { x: 36, y: 28, r: 3.5, cls: 'green', label: 'Conversa' },
    { x: 88, y: 30, r: 3.5, cls: 'blue', label: 'Áudio' },
    { x: 106, y: 42, r: 3, cls: 'green', label: 'Seu site' },
    { x: 108, y: 78, r: 3.5, cls: 'blue', label: 'Notas fiscais' },
    { x: 84, y: 92, r: 3, cls: 'green' },
    { x: 30, y: 90, r: 3.5, cls: 'blue', label: 'Lembretes' },
    { x: 12, y: 70, r: 2.5, cls: 'green', label: 'WhatsApp · em breve', soon: true },
  ] as readonly NexoNode[],
  /** Ligações da borda, por índice dos satélites (além do centro com cada um). */
  rimLinks: [
    [0, 1],
    [2, 3],
    [4, 5],
    [6, 7],
  ] as readonly (readonly [number, number])[],
  linkAlpha: 0.35,
  /** A ligação do "em breve" fica mais apagada. */
  soonAlpha: 0.35,
  soonLinkAlpha: 0.18,
  /** Um ponto a cada tantas unidades nas ligações. */
  linkStep: 3,
  /** Os três sinais do P3 correm destes satélites até o centro (os com nome, prontos). */
  signalFrom: [1, 2, 4] as readonly number[],
} as const

/** Uma ligação do nexo: de borda a borda (do centro ou de um satélite até o outro), em unidades. */
export interface NexoLink {
  readonly from: Point
  readonly to: Point
  readonly soon: boolean
}

/** As ligações do nexo (centro → cada satélite e as quatro da borda), já cortadas nas bordas dos discos. */
export function nexoLinks(): NexoLink[] {
  const { hub, satellites, rimLinks } = F3_NEXO
  const edge = (a: Point & { r: number }, b: Point & { r: number }, gapA: number, gapB: number): NexoLink => {
    const dx = b.x - a.x
    const dy = b.y - a.y
    const len = Math.hypot(dx, dy) || 1
    const ux = dx / len
    const uy = dy / len
    return {
      from: { x: a.x + ux * (a.r + gapA), y: a.y + uy * (a.r + gapA) },
      to: { x: b.x - ux * (b.r + gapB), y: b.y - uy * (b.r + gapB) },
      soon: false,
    }
  }
  const spokes = satellites.map((s) => ({ ...edge(hub, s, 1.8, 1.4), soon: Boolean(s.soon) }))
  const rims = rimLinks.map(([i, j]) => {
    const a = satellites[i]
    const b = satellites[j]
    return { ...edge(a, b, 1.4, 1.4), soon: Boolean(a.soon || b.soon) }
  })
  return [...spokes, ...rims]
}

/** F4 · o rosto: os olhos de pontos deixam vazios o anel e a pupila (o branco do SVG entra exatamente ali). */
export const F4_EYE = {
  /** Folga extra em volta do anel e da pupila (unidades). */
  carveMargin: 0.35,
  /** Raio dos pontos do olho como fração do passo da grade. */
  dotRatio: 0.42,
  alpha: 0.95,
  /** Até onde (0..1, do alto à esquerda para baixo à direita) o olho é azul; depois, verde (como a aurora). */
  blueUntil: 0.56,
} as const
