import { describe, expect, it } from 'vitest'
import { PARTICLES, SEED } from '../hero/config'
import { dotsPath, posterPaths, posterPoints, posterSvg, short, thumbPaths } from './poster'
import { f1Points, particleIndices } from './sampler'

const points = (d: string) =>
  Array.from(d.matchAll(/M(-?[\d.]+) (-?[\d.]+)h0/g), (m) => ({ x: Number(m[1]), y: Number(m[2]) }))

describe('o cartaz da F1 (o HTML do servidor)', () => {
  it('é 1 a cada 4 pontos da F1 do celular (os mesmos do motor)', () => {
    const poster = posterPoints({ seed: SEED })
    expect(poster).toHaveLength(PARTICLES.posterBase / PARTICLES.posterEvery)
    const f1 = f1Points(particleIndices(PARTICLES.posterBase), SEED)
    poster.forEach((p, k) => expect(p).toEqual(f1[k * PARTICLES.posterEvery]))
  })

  it('os caminhos levam exatamente esses pontos, agrupados por cor e profundidade', () => {
    const paths = posterPaths({ seed: SEED })
    const drawn = paths.flatMap((p) => points(p.d))
    const expected = posterPoints({ seed: SEED })
    expect(drawn).toHaveLength(expected.length)
    for (const p of expected) expect(drawn.some((q) => Math.abs(q.x - p.x) < 0.006 && Math.abs(q.y - p.y) < 0.006)).toBe(true)
    expect(paths.length).toBeLessThanOrEqual(12)
    expect(paths.reduce((s, p) => s + p.count, 0)).toBe(expected.length)
    for (const p of paths) {
      expect(p.width).toBeGreaterThan(1.5)
      expect(p.width).toBeLessThan(7)
      expect(p.opacity).toBeGreaterThan(0.2)
      expect(p.opacity).toBeLessThanOrEqual(1)
    }
  })

  it('o SVG é decorativo, sem ids, e sempre o mesmo', () => {
    const svg = posterSvg({ seed: SEED })
    expect(svg).toContain('aria-hidden="true"')
    expect(svg).toContain('vector-effect="non-scaling-stroke"')
    expect(svg).not.toMatch(/\sid=/)
    expect(posterSvg({ seed: SEED })).toBe(svg)
    // Pequeno: cabe folgado no orçamento do HTML.
    expect(svg.length).toBeLessThan(5000)
  })

  it('números curtos', () => {
    expect(short(0.5)).toBe('.5')
    expect(short(-0.25)).toBe('-.25')
    expect(short(12.346)).toBe('12.35')
    expect(short(-0)).toBe('0')
    expect(dotsPath([{ x: 1, y: 2.5 }])).toBe('M1 2.5h0')
  })
})

describe('o ministoryboard (versão parada)', () => {
  it('quatro miniaturas leves, com pontos de cada formação', () => {
    for (const id of ['f1', 'f2', 'f3', 'f4'] as const) {
      const paths = thumbPaths(id, SEED)
      const n = paths.reduce((s, p) => s + p.count, 0)
      expect(n).toBeGreaterThan(20)
      expect(n).toBeLessThanOrEqual(100)
      expect(paths.some((p) => p.cls === 'accent')).toBe(true)
    }
  })
})
