import { describe, expect, it } from 'vitest'
import { mulberry32 } from './random'
import { SWAP_SHARE, mapTargets, particleIndices, stackedAlpha } from './sampler'

// Quais partículas existem e para qual alvo cada uma vai.

const CENTER = { x: 0, y: 0 }

const ring = (n: number, radius: number, phase = 0) =>
  Array.from({ length: n }, (_, k) => ({ x: radius * Math.cos((2 * Math.PI * k) / n + phase), y: radius * Math.sin((2 * Math.PI * k) / n + phase) }))

const cloud = (n: number, seed: number) => {
  const random = mulberry32(seed)
  return Array.from({ length: n }, () => ({ x: (random() - 0.5) * 400, y: (random() - 0.5) * 200 }))
}

describe('particleIndices', () => {
  it('uma partícula a cada `stride` índices', () => {
    expect(particleIndices(4)).toEqual([0, 1, 2, 3])
    expect(particleIndices(4, 2)).toEqual([0, 2, 4, 6])
    expect(particleIndices(0)).toEqual([])
    expect(particleIndices(2.9, 0)).toEqual([0, 1])
  })
})

describe('mapTargets', () => {
  it('com a mesma quantidade, cada alvo recebe exatamente uma origem', () => {
    const from = cloud(200, 7)
    const to = ring(200, 80)
    const map = mapTargets(from, to, 11, CENTER)
    expect(map).toHaveLength(200)
    expect(new Set(map).size).toBe(200)
  })

  it('é sempre o mesmo para a mesma semente', () => {
    const from = cloud(120, 3)
    const to = ring(90, 60)
    expect(mapTargets(from, to, 5, CENTER)).toEqual(mapTargets(from, to, 5, CENTER))
    expect(mapTargets(from, to, 6, CENTER)).not.toEqual(mapTargets(from, to, 5, CENTER))
  })

  it('com alvos sobrando, eles são subamostrados por igual (nenhum repetido)', () => {
    const map = mapTargets(cloud(50, 9), ring(200, 80), 1, CENTER)
    expect(new Set(map).size).toBe(50)
    // Espalhados pela forma inteira: um a cada 4.
    expect([...map].sort((a, b) => a - b)).toEqual(Array.from({ length: 50 }, (_, k) => k * 4))
  })

  it('com alvos faltando, todos são usados e alguns repetem', () => {
    const map = mapTargets(cloud(90, 2), ring(30, 80), 1, CENTER)
    expect(new Set(map).size).toBe(30)
    const uses = new Map<number, number>()
    for (const t of map) uses.set(t, (uses.get(t) ?? 0) + 1)
    for (const count of uses.values()) expect(count).toBe(3)
  })

  it('liga pelo ângulo em volta do centro: sem trocas, quem está à direita vai para a direita', () => {
    const from = ring(72, 300, 0.01)
    const to = ring(72, 50)
    const map = mapTargets(from, to, 1, CENTER, 0)
    for (let i = 0; i < from.length; i += 1) {
      const a = Math.atan2(from[i].y, from[i].x)
      const b = Math.atan2(to[map[i]].y, to[map[i]].x)
      const diff = Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)))
      expect(diff).toBeLessThan(0.1)
    }
  })

  it('as trocas (30%) são entre vizinhos: o ângulo médio de desvio continua pequeno', () => {
    expect(SWAP_SHARE).toBe(0.3)
    const from = ring(200, 300, 0.01)
    const to = ring(200, 50)
    const map = mapTargets(from, to, 4, CENTER)
    let sum = 0
    let swapped = 0
    for (let i = 0; i < from.length; i += 1) {
      const a = Math.atan2(from[i].y, from[i].x)
      const b = Math.atan2(to[map[i]].y, to[map[i]].x)
      const diff = Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)))
      sum += diff
      if (diff > 0.02) swapped += 1
    }
    expect(swapped).toBeGreaterThan(0)
    expect(sum / from.length).toBeLessThan(0.1)
  })

  it('sem origens, nada; sem alvos, −1 para todas', () => {
    expect(mapTargets([], ring(4, 1), 1, CENTER)).toEqual([])
    expect(mapTargets(cloud(3, 1), [], 1, CENTER)).toEqual([-1, -1, -1])
  })
})

describe('stackedAlpha', () => {
  it('k camadas compõem a opacidade do alvo', () => {
    for (const [alpha, k] of [[0.5, 2], [0.92, 3], [0.38, 4]] as const) {
      const each = stackedAlpha(alpha, k)
      expect(1 - (1 - each) ** k).toBeCloseTo(alpha, 6)
      expect(each).toBeLessThan(alpha)
    }
    expect(stackedAlpha(0.7, 1)).toBe(0.7)
    expect(stackedAlpha(1, 5)).toBe(1)
  })
})
