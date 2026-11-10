/**
 * O cartaz do herói, gerado no servidor (docs/MIRA_SITE.md, seção 5.1): o SVG da F1 com 1 a cada 4 pontos, da mesma
 * semente do motor. O canvas aparece por cima (300 ms) exatamente no mesmo lugar e só ganha densidade. Também gera as
 * quatro miniaturas da versão parada (seção 5.6). Frente HERO.
 *
 * Cada ponto é um subcaminho de comprimento zero com ponta redonda (`M x y h0`) num `<path>` por cor e profundidade:
 * com `vector-effect: non-scaling-stroke`, a espessura do traço é o diâmetro do ponto em px CSS, igual em qualquer
 * largura de palco (o quadro em unidades encolhe, os pontos não). Poucos nós e poucos bytes no HTML.
 */
import { PARTICLE_CLASSES } from '../brand'
import type { ParticleClass } from '../brand'
import { PARTICLES } from '../hero/config'
import type { FormationId } from './formations'
import { CLASS_IDS, f1Points, particleIndices, sampleFormation } from './sampler'
import type { F1Point } from './sampler'

export interface PosterOptions {
  seed: number
  /** Quantos pontos da F1 a base tem (a do celular: 520). */
  base?: number
  /** Um a cada tantos pontos vai para o cartaz (4). */
  every?: number
}

/** Um grupo de pontos iguais: um `<path>` com o traço na cor da classe. */
export interface DotPath {
  readonly cls: ParticleClass
  readonly color: string
  /** Diâmetro em px CSS (a espessura do traço). */
  readonly width: number
  readonly opacity: number
  readonly d: string
  readonly count: number
}

/** Número curto para o SVG: até `digits` casas (2), sem zeros à toa ("-0.5" → "-.5"). */
export function short(value: number, digits = 2): string {
  const f = 10 ** digits
  const r = Math.round(value * f) / f
  const text = String(Object.is(r, -0) ? 0 : r)
  return text.replace(/^(-?)0\./, '$1.')
}

/** Os pontos como subcaminhos de comprimento zero: "M52.13 54.46h0M…". */
export function dotsPath(points: readonly { x: number; y: number }[], digits = 2): string {
  return points.map((p) => `M${short(p.x, digits)} ${short(p.y, digits)}h0`).join('')
}

const colorOf = (cls: ParticleClass) => PARTICLE_CLASSES[CLASS_IDS.indexOf(cls)].color

/** Os pontos da F1 que vão para o cartaz: `base` pontos, um a cada `every` (os índices 0, 4, 8…). */
export function posterPoints(options: PosterOptions): F1Point[] {
  const base = options.base ?? PARTICLES.posterBase
  const every = options.every ?? PARTICLES.posterEvery
  return f1Points(particleIndices(Math.ceil(base / every), every), options.seed)
}

/**
 * O cartaz em grupos (classe × três profundidades): o tamanho e a opacidade de cada grupo são a média dos pontos dele,
 * os mesmos números que o motor usa ponto a ponto.
 */
export function posterPaths(options: PosterOptions): DotPath[] {
  const groups = new Map<string, F1Point[]>()
  for (const p of posterPoints(options)) {
    const key = `${p.cls}:${Math.min(2, Math.floor(p.z * 3))}`
    const list = groups.get(key) ?? []
    list.push(p)
    groups.set(key, list)
  }
  const out: DotPath[] = []
  for (const cls of CLASS_IDS) {
    for (let depth = 0; depth < 3; depth += 1) {
      const list = groups.get(`${cls}:${depth}`)
      if (!list?.length) continue
      const mean = (pick: (p: F1Point) => number) => list.reduce((sum, p) => sum + pick(p), 0) / list.length
      out.push({
        cls,
        color: colorOf(cls),
        width: Math.round(mean((p) => p.px) * 2 * 100) / 100,
        opacity: Math.round(mean((p) => p.a) * 100) / 100,
        d: dotsPath(list),
        count: list.length,
      })
    }
  }
  return out
}

/** O cartaz como texto SVG (o quadro 120 × 120, com a poeira vazando para o palco todo). */
export function posterSvg(options: PosterOptions): string {
  const paths = posterPaths(options)
    .map(
      (p) =>
        `<path d="${p.d}" fill="none" stroke="${p.color}" stroke-opacity="${p.opacity}" stroke-width="${p.width}" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`,
    )
    .join('')
  return `<svg viewBox="0 0 120 120" overflow="visible" aria-hidden="true" focusable="false">${paths}</svg>`
}

// ---------- miniaturas da versão parada ----------

/** As miniaturas (64 × 44): o quadro do robô no meio, mais largo dos lados (a poeira da F1 vaza). */
export const THUMB = { width: 64, height: 44, viewBox: '-27.3 0 174.6 120' } as const

const THUMB_LIMIT: Readonly<Record<FormationId, number>> = { f1: 48, f2: 70, f3: 56, f4: 72 }

/**
 * Os pontos de uma miniatura, por classe: a mesma formação numa grade grossa, com no máximo `THUMB_LIMIT` pontos
 * (subamostrados por igual, na ordem da forma). Diâmetro fixo, em px.
 */
export function thumbPaths(id: FormationId, seed: number): DotPath[] {
  const targets = sampleFormation(id, { gridUnits: id === 'f4' ? 3.4 : 7, seed, count: 260, stride: 2 })
  const total = CLASS_IDS.reduce((sum, cls) => sum + targets[cls].length, 0)
  const keep = Math.min(1, THUMB_LIMIT[id] / Math.max(1, total))
  const out: DotPath[] = []
  for (const cls of CLASS_IDS) {
    const list = targets[cls]
    if (!list.length) continue
    const n = Math.max(1, Math.round(list.length * keep))
    const picked = Array.from({ length: n }, (_, k) => list[Math.floor((k * list.length) / n)])
    // Na F2 e na F3, a tinta das linhas fica mais clara (como no palco).
    const opacity = cls === 'ink' && id !== 'f4' ? 0.6 : 0.9
    // Na miniatura, 1 unidade ≈ 0,37 px: posições inteiras bastam (e o HTML fica menor).
    out.push({ cls, color: colorOf(cls), width: cls === 'accent' ? 2.4 : 1.6, opacity, d: dotsPath(picked, 0), count: n })
  }
  return out
}

