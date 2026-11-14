/**
 * As duas formações do herói (spec v2, 1.4 e 1.7), em px do palco de referência (`computeSystem`, hero/system.ts):
 *
 * - `ceu`: o céu de dados. Cada partícula é um dígito (0 ou 1): 40% numa nuvem solta em volta de onde o planeta vai
 *   ficar (sigma = 1,6 R), o resto espalhado pelo palco, e uma estrela quente (chama) acima e à esquerda.
 * - `planeta`: o crescente numa grade hexagonal, a malha pontilhada do lado da noite, os pontos das duas órbitas e a
 *   luz. Os pontos das órbitas e da malha caem exatamente em cima dos pontos do SVG (o mesmo passo, a partir do mesmo
 *   começo): a troca do canvas pelo desenho nítido não treme.
 *
 * Cada partícula tem o próprio sorteio (`hashSeed(semente, índice)`): a partícula `i` cai no mesmo lugar com qualquer
 * quantidade, então o cartaz do servidor (1 a cada 4) e o motor batem. As espalhadas são sorteadas em fração do palco
 * (`u`, `v`): o mesmo cartaz serve às quatro larguras. Sem DOM.
 */
import { PARTICLE_CLASSES } from '../brand'
import type { ParticleClass } from '../brand'
import { PARTICLES } from '../hero/config'
import { LATTICE, ORBIT_DOTS } from '../hero/system'
import type { System } from '../hero/system'
import { fract } from './motion'
import { gaussian, hashSeed, mulberry32 } from './random'

export const CLASS_IDS: readonly ParticleClass[] = PARTICLE_CLASSES.map((c) => c.id)

const classDef = (cls: ParticleClass) => PARTICLE_CLASSES[CLASS_IDS.indexOf(cls)]

/** A partícula 0 é a luz (exatamente uma, em qualquer quantidade e com "um ponto sim, um não"). */
export const CHAMA_INDEX = 0

const COMMON = PARTICLE_CLASSES.filter((c) => c.share > 0)
const CUMULATIVE = COMMON.reduce<number[]>((acc, c) => [...acc, (acc.at(-1) ?? 0) + c.share], [])

/**
 * A classe de cor da partícula `index`. Uma sequência de baixa discrepância (razão áurea): as partes (88% luar, 12%
 * apagado) valem para qualquer começo da lista e também para "um ponto sim, um não".
 */
export function classOf(index: number): ParticleClass {
  if (index === CHAMA_INDEX) return 'chama'
  const u = fract(index * 0.6180339887498949 + 0.31)
  for (let k = 0; k < CUMULATIVE.length; k += 1) if (u < CUMULATIVE[k]) return COMMON[k].id
  return COMMON[COMMON.length - 1].id
}

// ---------- o céu de dados ----------

const smooth = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t))

/**
 * As bordas do palco apagam os dígitos (em fração do palco: 5% dos lados, 16% do alto, onde fica o botão, e 10% de
 * baixo): nenhum dígito cortado pela borda do canvas, nenhum colado no texto.
 */
export function edgeFade(u: number, v: number): number {
  return Math.min(smooth(u / 0.05), smooth((1 - u) / 0.05), smooth(v / 0.16), smooth((1 - v) / 0.1))
}

export interface SkyPoint {
  readonly index: number
  readonly cls: ParticleClass
  readonly kind: 'star' | 'scatter' | 'cloud'
  /** Fração do palco (0..1). */
  readonly u: number
  readonly v: number
  /** Px do palco de referência. */
  readonly x: number
  readonly y: number
  /** O raio (px de CSS) do ponto em que o dígito se desfaz. */
  readonly px: number
  /** Opacidade (já com as bordas). */
  readonly a: number
  /** 0..1: o flutuar, o brilho e o lado do arco. */
  readonly seed: number
  /** O dígito: 0 ou 1; −1 na luz (que nunca é dígito). */
  readonly glyph: -1 | 0 | 1
  /** Quando o dígito troca 0 ↔ 1 (ms), ou −1 se não troca. */
  readonly flipAt: number
}

const round2 = (value: number) => {
  const r = Math.round(value * 100) / 100
  return Object.is(r, -0) ? 0 : r
}

/** A parte das partículas que não vão para o cartaz e ficam na nuvem (para a nuvem ter 40% do total). */
const CLOUD_PICK = PARTICLES.cloudShare / (1 - 1 / PARTICLES.posterEvery)

/** A partícula `index` do céu, sempre a mesma para a mesma semente. */
export function skyPoint(index: number, seed: number, system: System): SkyPoint {
  const random = mulberry32(hashSeed(seed, index))
  const cls = classOf(index)
  if (cls === 'chama') {
    const x = system.cx + PARTICLES.star.dxR * system.R
    const y = system.cy + PARTICLES.star.dyR * system.R
    return { index, cls, kind: 'star', u: x / system.w, v: y / system.h, x: round2(x), y: round2(y), px: PARTICLES.star.px, a: 1, seed: random(), glyph: -1, flipAt: -1 }
  }
  // Os sorteios fixos primeiro, sempre na mesma ordem (o cartaz não depende da largura).
  const pick = random()
  let u = 0.015 + 0.97 * random()
  let v = 0.03 + 0.94 * random()
  const def = classDef(cls)
  const px = def.radius[0] + (def.radius[1] - def.radius[0]) * random()
  const alpha = def.alpha[0] + (def.alpha[1] - def.alpha[0]) * random()
  const own = random()
  const glyph = random() < 0.5 ? 0 : 1
  const flips = random() < 1 / PARTICLES.flipEvery
  const flipAt = PARTICLES.flipWindow[0] + (PARTICLES.flipWindow[1] - PARTICLES.flipWindow[0]) * random()
  // As do cartaz (1 a cada 4) são sempre espalhadas; das outras, o bastante para a nuvem ter 40% do total.
  let kind: SkyPoint['kind'] = 'scatter'
  if (index % PARTICLES.posterEvery !== 0 && pick < CLOUD_PICK) {
    const sigma = PARTICLES.cloudSigmaR * system.R
    for (let attempt = 0; attempt < 6; attempt += 1) {
      const cu = (system.cx + gaussian(random) * sigma) / system.w
      const cv = (system.cy + gaussian(random) * sigma) / system.h
      if (cu > 0.02 && cu < 0.98 && cv > 0.04 && cv < 0.96) {
        u = cu
        v = cv
        kind = 'cloud'
        break
      }
    }
  }
  return {
    index,
    cls,
    kind,
    u,
    v,
    x: round2(u * system.w),
    y: round2(v * system.h),
    px: round2(px),
    a: round2(alpha * edgeFade(u, v)),
    seed: own,
    glyph,
    flipAt: flips ? Math.round(flipAt) : -1,
  }
}

// ---------- o planeta ----------

/** Um alvo: posição (px do palco de referência), tamanho, opacidade e a ordem de chegada. */
export interface Target {
  readonly x: number
  readonly y: number
  /** Raio em px de CSS (não muda com a largura do palco) e em px do palco (cresce com ele). Na tela: `r + ru · escala`. */
  readonly r: number
  readonly ru: number
  readonly a: number
  /** Ordem de chegada (0..1): do centro para fora. Vira o atraso de cada partícula. */
  readonly d: number
}

export type TargetsByClass = Record<ParticleClass, Target[]>

/** O crescente: dentro do disco do planeta e fora do círculo do lado da noite. */
function crescentGrid(system: System, step: number): { x: number; y: number }[] {
  const { cx, cy, R, night } = system
  const margin = 0.36 * step
  const rowStep = (step * Math.sqrt(3)) / 2
  const out: { x: number; y: number }[] = []
  const rows = Math.ceil(R / rowStep)
  for (let j = -rows; j <= rows; j += 1) {
    const y = cy + j * rowStep
    const shift = j % 2 === 0 ? 0 : step / 2
    const cols = Math.ceil(R / step) + 1
    for (let i = -cols; i <= cols; i += 1) {
      const x = cx + i * step + shift
      if (Math.hypot(x - cx, y - cy) > R - margin) continue
      if (Math.hypot(x - night.x, y - night.y) < night.r + margin) continue
      out.push({ x, y })
    }
  }
  return out
}

/**
 * Pontos a cada `step` ao longo de uma elipse, medidos pelo comprimento do arco a partir do ângulo `fromRad`, no
 * sentido horário da tela (o mesmo de um `<ellipse>` e dos arcos do SVG), por `sweepRad`.
 */
function alongEllipse(cx: number, cy: number, rx: number, ry: number, step: number, fromRad = 0, sweepRad = 2 * Math.PI): { x: number; y: number }[] {
  const out: { x: number; y: number }[] = []
  if (rx <= 0 || ry <= 0 || step <= 0) return out
  const parts = 720
  let prevX = cx + rx * Math.cos(fromRad)
  let prevY = cy + ry * Math.sin(fromRad)
  out.push({ x: prevX, y: prevY })
  let walked = 0
  let next = step
  for (let k = 1; k <= parts; k += 1) {
    const t = fromRad + (sweepRad * k) / parts
    const x = cx + rx * Math.cos(t)
    const y = cy + ry * Math.sin(t)
    const seg = Math.hypot(x - prevX, y - prevY)
    while (walked + seg >= next) {
      const f = (next - walked) / seg
      out.push({ x: prevX + (x - prevX) * f, y: prevY + (y - prevY) * f })
      next += step
    }
    walked += seg
    prevX = x
    prevY = y
  }
  return out
}

const rotate = (p: { x: number; y: number }, cx: number, cy: number, deg: number) => {
  const t = (deg * Math.PI) / 180
  const dx = p.x - cx
  const dy = p.y - cy
  return { x: cx + dx * Math.cos(t) - dy * Math.sin(t), y: cy + dx * Math.sin(t) + dy * Math.cos(t) }
}

/** Um a cada `k` (o passo dobra, triplica…): os que ficam continuam em cima dos pontos do SVG. */
const everyNth = <T,>(list: readonly T[], k: number): T[] => (k <= 1 ? [...list] : list.filter((_, i) => i % k === 0))

/** Os pontos das duas órbitas fora do disco do planeta (o desenho nítido põe a órbita por cima do crescente em noite). */
export function orbitDots(system: System, scale: number): { inner: { x: number; y: number }[]; outer: { x: number; y: number }[] } {
  // O traço do SVG não escala (`non-scaling-stroke`): 7,5 px de tela são 7,5 / escala no palco de referência.
  const step = ORBIT_DOTS.dash / Math.max(scale, 0.01)
  const half = (orbit: 'inner' | 'outer') => {
    const { rx, ry } = system[orbit]
    // A metade da frente sai da direita e passa por baixo; a de trás sai da esquerda e passa por cima.
    const front = alongEllipse(system.cx, system.cy, rx, ry, step, 0, Math.PI)
    const back = alongEllipse(system.cx, system.cy, rx, ry, step, Math.PI, Math.PI)
    return [...front, ...back].filter((p) => Math.hypot(p.x - system.cx, p.y - system.cy) > system.R + 2)
  }
  return { inner: half('inner'), outer: half('outer') }
}

/** Os pontos da malha do lado da noite: seis latitudes e um meridiano, girados −22°, só dentro do corte da lua. */
export function latticeDots(system: System): { x: number; y: number }[] {
  const { cx, cy, R, night } = system
  const step = system.size === 'phone' ? LATTICE.dashPhone : LATTICE.dash
  const rings = LATTICE.latitudes.map((deg) => {
    const p = (deg * Math.PI) / 180
    return alongEllipse(cx, cy + R * Math.sin(p), R * Math.cos(p), R * Math.cos(p) * LATTICE.squash, step)
  })
  rings.push(alongEllipse(cx, cy, R * LATTICE.meridian, R, step))
  return rings
    .flat()
    .map((p) => rotate(p, cx, cy, LATTICE.tiltDeg))
    .filter((p) => Math.hypot(p.x - cx, p.y - cy) < R - 1 && Math.hypot(p.x - night.x, p.y - night.y) < night.r - 1)
}

/**
 * Os alvos do planeta para `counts` partículas de cada classe, com o palco na escala `scale` (largura ÷ largura de
 * referência). O crescente fica com no máximo 72% das luar (a grade abre até caber); as órbitas, com o resto (um
 * ponto a cada `k`); a malha, com as apagadas; a luz, com a chama.
 */
export function planetTargets(system: System, counts: { luar: number; apagado: number }, scale = 1): TargetsByClass {
  const { cx, cy, R, light } = system
  const far = system.outer.rx
  const order = (p: { x: number; y: number }) => Math.min(1, Math.hypot(p.x - cx, p.y - cy) / far)

  let step: number = system.size === 'phone' ? PARTICLES.gridPx.crescentPhone : PARTICLES.gridPx.crescent
  let crescent = crescentGrid(system, step)
  const cap = Math.max(1, Math.floor(counts.luar * PARTICLES.crescentShare))
  while (crescent.length > cap && step < R) {
    step += 0.5
    crescent = crescentGrid(system, step)
  }
  const luar: Target[] = crescent.map((p) => ({ x: round2(p.x), y: round2(p.y), r: 0, ru: round2(0.36 * step), a: 0.92, d: order(p) }))

  const orbits = orbitDots(system, scale)
  const left = Math.max(0, counts.luar - luar.length)
  const total = orbits.inner.length + orbits.outer.length
  const k = left > 0 ? Math.max(1, Math.ceil(total / left)) : 0
  if (k > 0) {
    const radius = ORBIT_DOTS.width / 2
    for (const p of everyNth(orbits.inner, k)) luar.push({ x: round2(p.x), y: round2(p.y), r: radius, ru: 0, a: ORBIT_DOTS.inner, d: order(p) })
    for (const p of everyNth(orbits.outer, k)) luar.push({ x: round2(p.x), y: round2(p.y), r: radius, ru: 0, a: ORBIT_DOTS.outer, d: order(p) })
  }

  const lattice = latticeDots(system)
  const kl = counts.apagado > 0 ? Math.max(1, Math.ceil(lattice.length / counts.apagado)) : 0
  const width = system.size === 'phone' ? LATTICE.widthPhone : LATTICE.width
  const apagado: Target[] = kl > 0 ? everyNth(lattice, kl).map((p) => ({ x: round2(p.x), y: round2(p.y), r: 0, ru: width / 2, a: LATTICE.particleAlpha, d: order(p) })) : []

  return { luar, apagado, chama: [{ x: light.x, y: light.y, r: 0, ru: light.r, a: 1, d: 0 }] }
}
