import { describe, expect, it } from 'vitest'
import luaRaw from '../../../../../brand/persona/lua-de-pontos.svg?raw'
import { CRESCENT_DOTS, CRESCENT_PATH, MOON, UNKNOWN_DOTS_PATH, UNKNOWN_RINGS_PATH, WAVE_PATHS, circleCenters, dotsPath, moonFill, parseMoonFile, ringsPath } from './moon'

// A lua do Cérebro (spec v2, 2.5; v1, 3.4): o crescente é a lua de pontos da marca, e o lado da noite enche por ondas.

const dist = (a: { x: number; y: number }, b: { x: number; y: number }) => Math.hypot(a.x - b.x, a.y - b.y)

describe('o crescente (brand/persona/lua-de-pontos.svg)', () => {
  it('são os 125 pontos do arquivo da marca, com o centro da lua em 0,0', () => {
    expect(CRESCENT_DOTS).toHaveLength(125)
    expect(CRESCENT_DOTS[0]).toEqual({ x: 48.1, y: 0 })
    // Todos dentro da lua (raio 50) e nenhum repetido.
    for (const dot of CRESCENT_DOTS) expect(Math.hypot(dot.x, dot.y)).toBeLessThanOrEqual(MOON.r)
    expect(new Set(CRESCENT_DOTS.map((d) => `${d.x},${d.y}`)).size).toBe(125)
  })

  it('a luz do arquivo cai onde a seção a desenha: (−2,72; 6), raio 10', () => {
    const { light } = parseMoonFile(luaRaw)
    expect(light).toEqual({ x: MOON.light.x, y: MOON.light.y, r: MOON.light.r })
    // Nenhum ponto do crescente encosta na luz.
    for (const dot of CRESCENT_DOTS) expect(dist(dot, MOON.light)).toBeGreaterThan(MOON.light.r + MOON.dotR)
  })

  it('um arquivo sem a luz ou sem os pontos é erro', () => {
    expect(() => parseMoonFile('<svg viewBox="0 0 1 1"><path d="M1 1a1.5 1.5 0 1 0 3 0"/></svg>')).toThrow()
  })

  it('circleCenters lê o centro e o raio de cada círculo do caminho', () => {
    expect(circleCenters('M98.6 38.72a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0 -3 0ZM2.4 38.72a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0 -3 0Z')).toEqual([
      { x: 100.1, y: 38.72, r: 1.5 },
      { x: 3.9, y: 38.72, r: 1.5 },
    ])
  })
})

describe('os pontos que enchem o lado da noite', () => {
  const fill = moonFill()
  const all = [...fill.waves.flat(), ...fill.unknown]

  it('cinco ondas e o que falta: 86% do total já sabido, o resto oco', () => {
    expect(fill.waves).toHaveLength(MOON.waves)
    const known = fill.waves.reduce((sum, wave) => sum + wave.length, 0)
    expect(known).toBe(Math.round(all.length * MOON.knownShare))
    expect(fill.unknown.length).toBe(all.length - known)
    expect(fill.unknown.length).toBeGreaterThan(10)
    for (const wave of fill.waves) expect(wave.length).toBeGreaterThan(10)
    expect(all.length).toBeGreaterThan(120)
    expect(all.length).toBeLessThan(320)
  })

  it('todos dentro da lua, dentro do recorte (o lado da noite) e longe da luz; nenhum em cima do crescente', () => {
    for (const p of all) {
      expect(Math.hypot(p.x, p.y)).toBeLessThanOrEqual(MOON.r - 2.6 + 0.01)
      expect(dist(p, MOON.cut)).toBeLessThanOrEqual(MOON.cut.r - 2.3 + 0.01)
      expect(dist(p, MOON.light)).toBeGreaterThanOrEqual(MOON.light.r + 2.4 - 0.01)
    }
    for (const p of all) for (const dot of CRESCENT_DOTS) expect(dist(p, dot)).toBeGreaterThan(MOON.dotR + MOON.fillR)
  })

  it('a primeira onda é a mais perto do crescente; o que falta fica no meio do lado da noite', () => {
    const mean = (points: readonly { x: number; y: number }[]) => points.reduce((sum, p) => sum + dist(p, MOON.cut), 0) / points.length
    const means = fill.waves.map(mean)
    for (let i = 1; i < means.length; i += 1) expect(means[i]).toBeLessThan(means[i - 1])
    expect(mean(fill.unknown)).toBeLessThan(means[means.length - 1])
  })

  it('é sempre a mesma (sem sorteio)', () => {
    expect(moonFill()).toEqual(fill)
  })
})

describe('os caminhos do SVG', () => {
  it('um ponto é um traço de comprimento zero; um oco é um círculo de dois arcos', () => {
    expect(dotsPath([{ x: 1, y: 2 }, { x: -3.456, y: 0 }])).toBe('M1 2h0M-3.46 0h0')
    expect(ringsPath([{ x: 10, y: 5 }], 1.15)).toBe('M8.85 5a1.15 1.15 0 1 0 2.3 0a1.15 1.15 0 1 0 -2.3 0Z')
  })

  it('o crescente, as cinco ondas e o que falta têm um ponto por posição', () => {
    const count = (d: string) => (d.match(/M/g) ?? []).length
    const fill = moonFill()
    expect(count(CRESCENT_PATH)).toBe(125)
    expect(WAVE_PATHS.map(count)).toEqual(fill.waves.map((w) => w.length))
    expect(count(UNKNOWN_RINGS_PATH)).toBe(fill.unknown.length)
    expect(count(UNKNOWN_DOTS_PATH)).toBe(fill.unknown.length)
    // Só números com até duas casas (o HTML fica leve).
    expect(CRESCENT_PATH).toMatch(/^(M-?\d+(\.\d{1,2})? -?\d+(\.\d{1,2})?h0)+$/)
  })
})
