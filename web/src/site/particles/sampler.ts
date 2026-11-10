/**
 * Formas → alvos (docs/MIRA_SITE.md, seção 5.3). Frente HERO.
 *
 * - F1: cada ponto tem o próprio sorteio (`hashSeed(SEED, índice)`): três nuvens gaussianas + poeira, com profundidade
 *   z. O ponto `i` cai no mesmo lugar com qualquer quantidade de pontos, então o cartaz do servidor (poucos pontos) e o
 *   motor (muitos) batem.
 * - F2 e F3: pontos numa grade (6 px; 5 no celular) ao longo das linhas, contornos e preenchimentos de formations.ts.
 * - F4: `ROBOT_PARTS` de components/robot/geometry.ts, as mesmas posições que o `RobotFace` desenha (os discos dos
 *   olhos com `discGrid`, deixando vazios o anel e a pupila, que o SVG pinta de branco).
 * - Tudo em unidades do quadro 120 × 120; px só no motor, por `fitToStage()`.
 * - `mapTargets`: por classe, origens e alvos ordenados pelo ângulo em volta do centro (depois o raio), ligados i → i,
 *   com trocas locais com semente; alvos sobrando são subamostrados por igual, faltando, repetidos.
 */
import { EYE, ROBOT_PARTS, discGrid } from '../../components/robot/geometry'
import type { Point } from '../../components/robot/geometry'
import { PARTICLE_CLASSES } from '../brand'
import type { ParticleClass } from '../brand'
import { PARTICLES, TIMELINE } from '../hero/config'
import { F1, F1_SIGMA_UNITS, F2_STOREFRONT, F3_NEXO, F4_EYE, FRAME_CENTER, FX, nexoLinks } from './formations'
import type { FormationId, Shape } from './formations'
import { fract } from './motion'
import { gaussian, hashSeed, mulberry32 } from './random'

/** Um alvo: posição (unidades), tamanho, opacidade, efeito e a ordem de chegada. */
export interface Target extends Point {
  /** Raio em unidades do quadro (cresce com o palco). */
  readonly r: number
  /** Raio em px CSS (a F1 e os pontos finos das ligações). O raio na tela é `px + r · escala`. */
  readonly px: number
  /** Opacidade final do ponto (antes de empilhar). */
  readonly a: number
  /** Efeito (`FX`) e o parâmetro dele (posição no toldo, distância do centro). */
  readonly fx: number
  readonly fp: number
  /** Ordem de chegada (0..1): vira o atraso de cada ponto na transformação. */
  readonly d: number
}

export type TargetsByClass = Record<ParticleClass, Target[]>

export interface SampleOptions {
  /** Passo da grade em unidades do quadro (6 px ÷ escala; 5 px no celular). */
  gridUnits: number
  seed: number
  /** F1: quantos pontos (índices `0, stride, 2·stride…`). */
  count?: number
  stride?: number
}

export const CLASS_IDS: readonly ParticleClass[] = PARTICLE_CLASSES.map((c) => c.id)

const emptyTargets = (): TargetsByClass => ({ ink: [], blue: [], green: [], accent: [] })

const round2 = (v: number) => {
  const r = Math.round(v * 100) / 100
  return Object.is(r, -0) ? 0 : r
}

// ---------- classes ----------

const CUMULATIVE = PARTICLE_CLASSES.reduce<number[]>((acc, c) => [...acc, (acc.at(-1) ?? 0) + c.share], [])

/**
 * A classe de cor do ponto `index`, fixa em todas as formações. Uma sequência de baixa discrepância (razão áurea): as
 * partes (72/14/12/2%) valem para qualquer começo da lista e também para "um ponto sim, um não".
 */
export function classOf(index: number): ParticleClass {
  const u = fract(index * 0.6180339887498949 + 0.31)
  for (let k = 0; k < CUMULATIVE.length; k += 1) if (u < CUMULATIVE[k]) return CLASS_IDS[k]
  return CLASS_IDS[CLASS_IDS.length - 1]
}

/** Os índices dos pontos do motor: `count` pontos, um a cada `stride` (o aparelho fraco usa um sim, um não). */
export function particleIndices(count: number, stride = 1): number[] {
  const n = Math.max(0, Math.floor(count))
  const step = Math.max(1, Math.floor(stride))
  return Array.from({ length: n }, (_, k) => k * step)
}

// ---------- F1 ----------

export interface F1Point extends Point {
  readonly index: number
  readonly cls: ParticleClass
  /** Profundidade 0..1 (tamanho × (0,8 + 0,4z), alfa × (0,6 + 0,4z)). */
  readonly z: number
  /** Raio em px CSS. */
  readonly px: number
  readonly a: number
  /** 0..1: o flutuar e o lado da curvinha de cada ponto. */
  readonly seed: number
}

const classDef = (cls: ParticleClass) => PARTICLE_CLASSES[CLASS_IDS.indexOf(cls)]

/** O ponto `index` da F1, sempre o mesmo para a mesma semente. A poeira laranja (destaque) fica sempre espalhada. */
export function f1Point(index: number, seed: number): F1Point {
  const random = mulberry32(hashSeed(seed, index))
  const cls = classOf(index)
  const dust = cls === 'accent' || random() < F1.dustShare
  let x: number
  let y: number
  if (dust) {
    const box = F1.dustBox
    if (random() < F1.dustNearShare) {
      x = FRAME_CENTER.x + gaussian(random) * F1.dustNearSigma.x
      y = FRAME_CENTER.y + gaussian(random) * F1.dustNearSigma.y
    } else {
      x = box.x0 + random() * (box.x1 - box.x0)
      y = box.y0 + random() * (box.y1 - box.y0)
    }
    x = Math.min(box.x1, Math.max(box.x0, x))
    y = Math.min(box.y1, Math.max(box.y0, y))
  } else {
    const pick = random()
    let b = 0
    let acc = F1.blobWeights[0]
    while (pick >= acc && b < F1.blobs.length - 1) {
      b += 1
      acc += F1.blobWeights[b]
    }
    x = F1.blobs[b].x + gaussian(random) * F1_SIGMA_UNITS
    y = F1.blobs[b].y + gaussian(random) * F1_SIGMA_UNITS
  }
  const z = random()
  const def = classDef(cls)
  const radius = def.radius[0] + (def.radius[1] - def.radius[0]) * random()
  const alpha = def.alpha[0] + (def.alpha[1] - def.alpha[0]) * random()
  return {
    index,
    cls,
    x: round2(x),
    y: round2(y),
    z,
    px: round2(radius * (0.8 + 0.4 * z)),
    a: round2(alpha * (0.6 + 0.4 * z)),
    seed: random(),
  }
}

/** Os pontos da F1 para estes índices. */
export function f1Points(indices: readonly number[], seed: number): F1Point[] {
  return indices.map((i) => f1Point(i, seed))
}

// ---------- F2 e F3: formas numa grade ----------

function lineTargets(a: Point, b: Point, step: number): Point[] {
  const len = Math.hypot(b.x - a.x, b.y - a.y)
  const n = Math.max(2, Math.round(len / step) + 1)
  return Array.from({ length: n }, (_, k) => ({ x: a.x + ((b.x - a.x) * k) / (n - 1), y: a.y + ((b.y - a.y) * k) / (n - 1) }))
}

function outlineTargets(x0: number, x1: number, y0: number, y1: number, step: number): Point[] {
  const c = [
    { x: x0, y: y0 },
    { x: x1, y: y0 },
    { x: x1, y: y1 },
    { x: x0, y: y1 },
  ]
  return c.flatMap((p, k) => lineTargets(p, c[(k + 1) % 4], step).slice(0, -1))
}

function fillTargets(x0: number, x1: number, y0: number, y1: number, step: number): Point[] {
  const nx = Math.max(1, Math.round((x1 - x0) / step))
  const ny = Math.max(1, Math.round((y1 - y0) / step))
  const out: Point[] = []
  for (let j = 0; j < ny; j += 1) {
    for (let i = 0; i < nx; i += 1) out.push({ x: x0 + ((i + 0.5) * (x1 - x0)) / nx, y: y0 + ((j + 0.5) * (y1 - y0)) / ny })
  }
  return out
}

function discTargets(c: Point, r: number, step: number): Point[] {
  const grid = discGrid({ x: c.x, y: c.y, r }, step)
  return grid.length ? grid : [{ x: c.x, y: c.y }]
}

/** Opacidade padrão das formas: tinta firme, cores um pouco mais. */
const shapeAlpha = (cls: ParticleClass) => (cls === 'ink' ? 0.85 : cls === 'accent' ? 1 : 0.9)

interface Draft extends Point {
  cls: ParticleClass
  r: number
  px: number
  a: number
  fx: number
  fp: number
}

function storefrontDrafts(g: number): Draft[] {
  const dot = PARTICLES.dotRatio * g
  const out: Draft[] = []
  const push = (points: readonly Point[], cls: ParticleClass, a: number, fx: number = FX.none, r = dot) => {
    for (const p of points) out.push({ x: p.x, y: p.y, cls, r, px: 0, a, fx, fp: fx === FX.awning ? (p.x - 10) / 100 : 0 })
  }
  for (const s of F2_STOREFRONT as readonly Shape[]) {
    switch (s.kind) {
      case 'line':
        push(lineTargets(s.from, s.to, g), s.cls, s.alpha ?? shapeAlpha(s.cls))
        break
      case 'rect':
        push(s.fill ? fillTargets(s.x0, s.x1, s.y0, s.y1, g) : outlineTargets(s.x0, s.x1, s.y0, s.y1, g), s.cls, shapeAlpha(s.cls))
        break
      case 'stripes':
        // Uma faixa de cada vez: as colunas de pontos batem com as bordas das listras.
        for (let k = 0; s.x0 + k * s.width < s.x1 - 1e-6; k += 1) {
          const cls = s.classes[k % s.classes.length]
          const x0 = s.x0 + k * s.width
          push(fillTargets(x0, Math.min(s.x1, x0 + s.width), s.y0, s.y1, g), cls, cls === 'ink' ? 0.8 : 0.9, FX.awning, dot * 1.1)
        }
        break
      case 'scallops': {
        const n = Math.floor((s.x1 - s.x0) / s.step)
        const first = s.x0 + (s.x1 - s.x0 - n * s.step) / 2 + s.step / 2
        const arc = Math.PI * s.r
        const m = Math.max(3, Math.round(arc / g) + 1)
        for (let k = 0; k < n; k += 1) {
          const cx = first + k * s.step
          const cls = s.classes[Math.floor((cx - s.x0) / s.step) % s.classes.length]
          const points: Point[] = []
          // Só o arco de baixo, sem as pontas (que encostam na última fileira do toldo).
          for (let j = 1; j < m - 1; j += 1) {
            const t = (Math.PI * j) / (m - 1)
            points.push({ x: cx + s.r * Math.cos(t), y: s.y + s.r * Math.sin(t) })
          }
          push(points, cls, cls === 'ink' ? 0.8 : 0.9, FX.awning, dot * 1.1)
        }
        break
      }
      case 'blob':
        push(discTargets(s.c, s.r, g * 0.9), s.cls, shapeAlpha(s.cls))
        break
      case 'dot':
        push([s.c], s.cls, 1, s.cls === 'accent' ? FX.lamp : FX.none, s.r)
        break
    }
  }
  return out
}

function nexoDrafts(g: number): Draft[] {
  const { hub, core, satellites } = F3_NEXO
  const dot = 0.36 * g
  const out: Draft[] = []
  // O centro: disco azul e verde (como a aurora do olho), com o miolo de destaque no meio.
  for (const p of discTargets(hub, hub.r, g)) {
    if (Math.hypot(p.x - core.x, p.y - core.y) < core.r + 0.9) continue
    out.push({ ...p, cls: auroraClass(p, hub, hub.r), r: dot, px: 0, a: 0.92, fx: FX.hub, fp: 0 })
  }
  out.push({ x: core.x, y: core.y, cls: 'accent', r: core.r, px: 0, a: 1, fx: FX.hub, fp: 0 })
  for (const s of satellites) {
    const points = discTargets(s, s.r, g * 0.95).filter((_, k) => !s.soon || k % 2 === 0)
    for (const p of points) out.push({ ...p, cls: s.cls, r: dot, px: 0, a: s.soon ? F3_NEXO.soonAlpha : 0.9, fx: FX.none, fp: 0 })
  }
  for (const link of nexoLinks()) {
    for (const p of lineTargets(link.from, link.to, F3_NEXO.linkStep)) {
      const dist = Math.hypot(p.x - hub.x, p.y - hub.y)
      out.push({
        ...p,
        cls: 'ink',
        r: 0.1,
        px: 1,
        a: link.soon ? F3_NEXO.soonLinkAlpha : F3_NEXO.linkAlpha,
        fx: FX.link,
        fp: Math.min(1, dist / 60),
      })
    }
  }
  return out
}

/** Azul no alto à esquerda, verde embaixo à direita (a diagonal do degradê dos olhos). */
function auroraClass(p: Point, c: Point, r: number, blueUntil: number = F4_EYE.blueUntil): ParticleClass {
  const t = (p.x - c.x + (p.y - c.y)) / (2 * Math.SQRT2 * r) + 0.5
  return t < blueUntil ? 'blue' : 'green'
}

// ---------- F4: o rosto ----------

const M3 = TIMELINE.m3.partDelay
const M3_MAX = M3.tip

function faceDrafts(g: number): (Draft & { d: number })[] {
  const out: (Draft & { d: number })[] = []
  for (const part of ROBOT_PARTS) {
    switch (part.id) {
      case 'head':
        part.points.forEach((p, k) => {
          // Pelo ângulo, no sentido horário a partir das 12 h: `headDots` já vem nessa ordem.
          const d = (M3.head[0] + ((M3.head[1] - M3.head[0]) * k) / part.points.length) / M3_MAX
          out.push({ ...p, cls: 'ink', r: part.r, px: 0, a: part.opacity, fx: FX.none, fp: 0, d })
        })
        break
      case 'ears':
      case 'stem': {
        const d = (part.id === 'ears' ? M3.ears : M3.stem) / M3_MAX
        for (const p of part.points) out.push({ ...p, cls: 'ink', r: part.r, px: 0, a: part.opacity, fx: FX.none, fp: 0, d })
        break
      }
      case 'eye-left':
      case 'eye-right': {
        const c = part.points[0]
        const ringIn = EYE.ringR - EYE.ringWidth / 2 - F4_EYE.carveMargin
        const ringOut = EYE.ringR + EYE.ringWidth / 2 + F4_EYE.carveMargin
        const pupil = { x: c.x + EYE.pupilRest.x, y: c.y + EYE.pupilRest.y }
        for (const p of discGrid({ x: c.x, y: c.y, r: part.r - 0.2 }, g)) {
          const dist = Math.hypot(p.x - c.x, p.y - c.y)
          if (dist > ringIn && dist < ringOut) continue
          if (Math.hypot(p.x - pupil.x, p.y - pupil.y) < EYE.pupilR + F4_EYE.carveMargin) continue
          out.push({ ...p, cls: auroraClass(p, c, part.r), r: F4_EYE.dotRatio * g, px: 0, a: F4_EYE.alpha, fx: FX.none, fp: 0, d: M3.eyes / M3_MAX })
        }
        break
      }
      case 'mouth':
        for (const p of part.points) out.push({ ...p, cls: 'ink', r: part.r, px: 0, a: part.opacity, fx: FX.none, fp: 0, d: M3.mouth / M3_MAX })
        break
      case 'tip':
        for (const p of part.points) out.push({ ...p, cls: 'accent', r: part.r, px: 0, a: 1, fx: FX.none, fp: 0, d: 1 })
        break
    }
  }
  return out
}

// ---------- juntando ----------

function byClass(drafts: readonly (Draft & { d: number })[]): TargetsByClass {
  const out = emptyTargets()
  for (const t of drafts) {
    out[t.cls].push({ x: round2(t.x), y: round2(t.y), r: t.r, px: t.px, a: t.a, fx: t.fx, fp: t.fp, d: t.d })
  }
  return out
}

/** "Do chão para cima" (F2): o que está mais embaixo chega primeiro. */
function orderByHeight(drafts: readonly Draft[]): (Draft & { d: number })[] {
  const ys = drafts.map((t) => t.y)
  const top = Math.min(...ys)
  const bottom = Math.max(...ys)
  return drafts.map((t) => ({ ...t, d: bottom > top ? (bottom - t.y) / (bottom - top) : 0 }))
}

/** "Do centro para fora" (F3). */
function orderByDistance(drafts: readonly Draft[]): (Draft & { d: number })[] {
  const dist = drafts.map((t) => Math.hypot(t.x - FRAME_CENTER.x, t.y - FRAME_CENTER.y))
  const far = Math.max(...dist)
  return drafts.map((t, k) => ({ ...t, d: far > 0 ? dist[k] / far : 0 }))
}

/**
 * Os alvos de uma formação, por classe de cor, em unidades do quadro. A F1 usa `count`/`stride` (um alvo por ponto,
 * com o tamanho em px); as outras, a grade `gridUnits`.
 */
export function sampleFormation(id: FormationId, options: SampleOptions): TargetsByClass {
  const g = Math.max(0.5, options.gridUnits)
  switch (id) {
    case 'f1': {
      const out = emptyTargets()
      for (const p of f1Points(particleIndices(options.count ?? PARTICLES.posterBase, options.stride ?? 1), options.seed)) {
        out[p.cls].push({ x: p.x, y: p.y, r: 0, px: p.px, a: p.a, fx: FX.none, fp: 0, d: 0 })
      }
      return out
    }
    case 'f2':
      return byClass(orderByHeight(storefrontDrafts(g)))
    case 'f3':
      return byClass(orderByDistance(nexoDrafts(g)))
    case 'f4':
      return byClass(faceDrafts(g))
  }
}

// ---------- ligar origens a alvos ----------

const angleKey = (p: Point) => {
  const dx = p.x - FRAME_CENTER.x
  const dy = p.y - FRAME_CENTER.y
  return { a: Math.atan2(dy, dx), r: dx * dx + dy * dy }
}

function sortByAngle(points: readonly Point[], ids: readonly number[]): number[] {
  const keys = ids.map((i) => angleKey(points[i]))
  return ids
    .map((id, k) => ({ id, k }))
    .sort((p, q) => keys[p.k].a - keys[q.k].a || keys[p.k].r - keys[q.k].r || p.id - q.id)
    .map((e) => e.id)
}

/** Parte das ligações trocadas de lugar com um vizinho próximo (o desenho fica orgânico sem cruzar o palco todo). */
export const SWAP_SHARE = 0.3

/**
 * Liga cada origem a um alvo da mesma classe (índices de `to`). Ordena origens e alvos pelo ângulo em volta do centro
 * do palco (depois o raio) e liga i → i, com `swapShare` de trocas entre vizinhos (com semente). Com mais alvos que
 * origens, os alvos são subamostrados por igual (na ordem da forma); com menos, repetidos (pontos empilhados).
 */
export function mapTargets(from: readonly Point[], to: readonly Point[], seed: number, swapShare: number = SWAP_SHARE): number[] {
  const n = from.length
  const m = to.length
  if (n === 0) return []
  if (m === 0) return from.map(() => -1)
  const slots = Array.from({ length: n }, (_, k) => Math.min(m - 1, Math.floor((k * m) / n)))
  const origins = sortByAngle(from, Array.from({ length: n }, (_, k) => k))
  const slotPoints = slots.map((s) => to[s])
  const slotOrder = sortByAngle(slotPoints, Array.from({ length: n }, (_, k) => k))
  const result = new Array<number>(n)
  for (let k = 0; k < n; k += 1) result[origins[k]] = slots[slotOrder[k]]
  const random = mulberry32(seed)
  const swaps = Math.floor((n * swapShare) / 2)
  const window = Math.max(2, Math.round(n * 0.04))
  for (let s = 0; s < swaps; s += 1) {
    const i = Math.floor(random() * n)
    const j = i + 1 + Math.floor(random() * window)
    if (j >= n) continue
    const a = origins[i]
    const b = origins[j]
    const t = result[a]
    result[a] = result[b]
    result[b] = t
  }
  return result
}

/**
 * A opacidade de cada um de `k` pontos empilhados para o conjunto parecer um ponto só com opacidade `alpha`
 * (k camadas de α' compõem 1 − (1 − α')^k).
 */
export function stackedAlpha(alpha: number, k: number): number {
  if (k <= 1 || alpha >= 1) return alpha
  return 1 - Math.pow(1 - alpha, 1 / k)
}
