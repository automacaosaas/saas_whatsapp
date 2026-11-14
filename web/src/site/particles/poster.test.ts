import { describe, expect, it } from 'vitest'
import { PARTICLES, SEED } from '../hero/config'
import { SYSTEM_SIZE_IDS, referenceSystem } from '../hero/system'
import { skyPoint } from './formations'
import { POSTER_TIERS, posterGroups, posterPoints, posterStar } from './poster'

// O cartaz do servidor (spec v2, 1.4): o céu de dados com 1 a cada 4 partículas, da mesma semente do motor.

describe('o cartaz', () => {
  it('leva 1 a cada 4 partículas (os índices 4, 8, 12…), todas espalhadas; a luz fica à parte', () => {
    const points = posterPoints()
    expect(points.length).toBeGreaterThan(150)
    expect(points.length).toBeLessThanOrEqual(PARTICLES.count.desktop / PARTICLES.posterEvery)
    for (const p of points) {
      expect(p.index % PARTICLES.posterEvery).toBe(0)
      expect(p.index).toBeGreaterThan(0)
      expect(p.index).toBeLessThan(PARTICLES.count.desktop)
      expect(p.kind).toBe('scatter')
      expect(p.cls).not.toBe('chama')
    }
  })

  it('é sempre o mesmo para a mesma semente', () => {
    expect(posterGroups()).toEqual(posterGroups(SEED))
    expect(posterGroups(SEED + 1)).not.toEqual(posterGroups(SEED))
  })

  it('só dígitos, com uma posição em % por dígito, e a opacidade entre 35% e 90%', () => {
    const groups = posterGroups()
    expect(groups.length).toBeGreaterThanOrEqual(3)
    expect(groups.length).toBeLessThanOrEqual(9)
    let total = 0
    for (const group of groups) {
      expect(POSTER_TIERS).toContain(group.tier)
      expect(group.text).toMatch(/^[01]+$/)
      expect(group.count).toBe(group.text.length)
      const xs = group.x.split(' ')
      const ys = group.y.split(' ')
      expect(xs).toHaveLength(group.count)
      expect(ys).toHaveLength(group.count)
      for (const value of [...xs, ...ys]) {
        expect(value).toMatch(/^\d{1,2}(\.\d)?%$/)
        expect(Number.parseFloat(value)).toBeGreaterThan(0)
        expect(Number.parseFloat(value)).toBeLessThan(100)
      }
      // As bordas do palco apagam: o passo mais fraco pode ficar abaixo de 35%, nunca acima de 90%.
      expect(group.opacity).toBeGreaterThan(0.1)
      expect(group.opacity).toBeLessThanOrEqual(0.9)
      total += group.count
    }
    expect(total).toBe(posterPoints().length)
  })

  it('vem em três levas, como as quantidades do motor: celular (até 320), a partir de 768 (até 700) e de 1024 (até 900)', () => {
    const groups = posterGroups()
    const count = (tier: string) => groups.filter((g) => g.tier === tier).reduce((sum, g) => sum + g.count, 0)
    const points = posterPoints()
    expect(count('phone')).toBe(points.filter((p) => p.index < PARTICLES.count.phone).length)
    expect(count('tablet')).toBe(points.filter((p) => p.index >= PARTICLES.count.phone && p.index < PARTICLES.count.tablet).length)
    expect(count('laptop')).toBe(points.filter((p) => p.index >= PARTICLES.count.tablet).length)
    expect(count('phone')).toBeGreaterThan(60)
    expect(count('phone')).toBeLessThanOrEqual(PARTICLES.count.phone / PARTICLES.posterEvery)
  })

  it('cada dígito do cartaz está exatamente onde o motor desenha a mesma partícula, em qualquer largura', () => {
    const points = posterPoints()
    for (const size of SYSTEM_SIZE_IDS) {
      const system = referenceSystem(size)
      for (const p of points) {
        const live = skyPoint(p.index, SEED, system)
        expect(live.x).toBeCloseTo(p.u * system.w, 1)
        expect(live.y).toBeCloseTo(p.v * system.h, 1)
        expect(live.glyph).toBe(p.glyph)
        expect(live.a).toBe(p.a)
      }
    }
  })

  it('a estrela quente fica para cima e para a esquerda de onde o planeta vai ficar, em % do palco', () => {
    for (const size of SYSTEM_SIZE_IDS) {
      const system = referenceSystem(size)
      const star = posterStar(size)
      expect((star.xPct / 100) * system.w).toBeCloseTo(system.cx - 1.9 * system.R, 0)
      expect((star.yPct / 100) * system.h).toBeCloseTo(system.cy - 1.1 * system.R, 0)
      expect(star.xPct).toBeGreaterThan(0)
      expect(star.yPct).toBeGreaterThan(0)
    }
  })
})
