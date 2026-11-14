import { describe, expect, it } from 'vitest'
import { PARTICLES, SEED } from '../hero/config'
import { LATTICE, ORBIT_DOTS, SYSTEM_SIZE_IDS, referenceSystem } from '../hero/system'
import { CHAMA_INDEX, CLASS_IDS, classOf, edgeFade, latticeDots, orbitDots, planetTargets, skyPoint } from './formations'
import { particleIndices } from './sampler'

// As duas formações do herói (spec v2, 1.4 e 1.7): o céu de dados e o planeta, em px do palco de referência.

const COUNT = { phone: PARTICLES.count.phone, tablet: PARTICLES.count.tablet, laptop: PARTICLES.count.desktop, desktop: PARTICLES.count.desktop } as const

describe('as classes de cor', () => {
  it('luar, apagado e chama; exatamente uma chama, a partícula 0', () => {
    expect(CLASS_IDS).toEqual(['luar', 'apagado', 'chama'])
    expect(classOf(CHAMA_INDEX)).toBe('chama')
    for (const [count, stride] of [[900, 1], [450, 2], [320, 1], [160, 2], [8, 1]] as const) {
      const classes = particleIndices(count, stride).map(classOf)
      expect(classes.filter((c) => c === 'chama')).toHaveLength(1)
    }
  })

  it('88% luar e 12% apagado, com qualquer quantidade e com "um ponto sim, um não"', () => {
    for (const [count, stride] of [[900, 1], [700, 1], [320, 1], [450, 2]] as const) {
      const classes = particleIndices(count, stride).map(classOf)
      const share = classes.filter((c) => c === 'apagado').length / count
      expect(share).toBeGreaterThan(0.1)
      expect(share).toBeLessThan(0.14)
    }
  })
})

describe('o céu de dados (ceu)', () => {
  it('cada partícula é sempre a mesma para a mesma semente', () => {
    const system = referenceSystem('desktop')
    for (const index of [1, 4, 57, 899]) expect(skyPoint(index, SEED, system)).toEqual(skyPoint(index, SEED, system))
    expect(skyPoint(57, SEED + 1, system)).not.toEqual(skyPoint(57, SEED, system))
  })

  it('todo mundo é um dígito (0 ou 1), menos a luz; e cabe no palco', () => {
    for (const size of SYSTEM_SIZE_IDS) {
      const system = referenceSystem(size)
      const points = particleIndices(COUNT[size]).map((i) => skyPoint(i, SEED, system))
      expect(points).toHaveLength(COUNT[size])
      const digits = points.filter((p) => p.cls !== 'chama')
      for (const p of digits) {
        expect([0, 1]).toContain(p.glyph)
        expect(p.x).toBeGreaterThan(0)
        expect(p.x).toBeLessThan(system.w)
        expect(p.y).toBeGreaterThan(0)
        expect(p.y).toBeLessThan(system.h)
        expect(p.x).toBeCloseTo(p.u * system.w, 1)
        expect(p.y).toBeCloseTo(p.v * system.h, 1)
        expect(p.a).toBeLessThanOrEqual(0.9)
        expect(p.px).toBeGreaterThanOrEqual(0.9)
        expect(p.px).toBeLessThanOrEqual(1.6)
      }
      // Os dois dígitos aparecem em partes parecidas.
      const ones = digits.filter((p) => p.glyph === 1).length / digits.length
      expect(ones).toBeGreaterThan(0.4)
      expect(ones).toBeLessThan(0.6)
    }
  })

  it('40% ficam numa nuvem em volta de onde o planeta vai estar (sigma = 1,6 R); as do cartaz são sempre espalhadas', () => {
    for (const size of SYSTEM_SIZE_IDS) {
      const system = referenceSystem(size)
      const points = particleIndices(COUNT[size]).map((i) => skyPoint(i, SEED, system))
      const cloud = points.filter((p) => p.kind === 'cloud')
      // Quem cairia fora do palco volta a ser espalhada: um pouco menos que 40% (bem menos no celular, que é estreito).
      expect(cloud.length / points.length).toBeGreaterThan(size === 'phone' ? 0.26 : 0.33)
      expect(cloud.length / points.length).toBeLessThanOrEqual(PARTICLES.cloudShare + 0.03)
      for (const p of points) if (p.index % PARTICLES.posterEvery === 0) expect(p.kind).not.toBe('cloud')
      // A nuvem é mais densa perto do centro: mais da metade dela a menos de 1,6 R · 1,2.
      const near = cloud.filter((p) => Math.hypot(p.x - system.cx, p.y - system.cy) < PARTICLES.cloudSigmaR * system.R * 1.2)
      expect(near.length / cloud.length).toBeGreaterThan(0.5)
    }
  })

  it('as espalhadas são sorteadas em fração do palco: as mesmas nas quatro larguras (um cartaz só)', () => {
    const base = referenceSystem('desktop')
    for (const size of SYSTEM_SIZE_IDS) {
      const system = referenceSystem(size)
      for (let index = PARTICLES.posterEvery; index < 320; index += PARTICLES.posterEvery) {
        const a = skyPoint(index, SEED, base)
        const b = skyPoint(index, SEED, system)
        expect(b.u).toBe(a.u)
        expect(b.v).toBe(a.v)
        expect(b.a).toBe(a.a)
        expect(b.glyph).toBe(a.glyph)
      }
    }
  })

  it('a luz é uma estrela quente para cima e para a esquerda de onde o planeta vai ficar', () => {
    for (const size of SYSTEM_SIZE_IDS) {
      const system = referenceSystem(size)
      const star = skyPoint(CHAMA_INDEX, SEED, system)
      expect(star).toMatchObject({ cls: 'chama', kind: 'star', glyph: -1, a: 1, px: PARTICLES.star.px, flipAt: -1 })
      expect(star.x).toBeCloseTo(system.cx - 1.9 * system.R, 1)
      expect(star.y).toBeCloseTo(system.cy - 1.1 * system.R, 1)
      // Dentro do palco, fora do disco do planeta.
      expect(star.x).toBeGreaterThan(0)
      expect(star.y).toBeGreaterThan(0)
      expect(Math.hypot(star.x - system.cx, star.y - system.cy)).toBeGreaterThan(system.R)
    }
  })

  it('cerca de 1 em cada 10 dígitos troca 0 ↔ 1 uma vez, dentro do céu de dados', () => {
    const system = referenceSystem('desktop')
    const points = particleIndices(900).map((i) => skyPoint(i, SEED, system)).filter((p) => p.cls !== 'chama')
    const flips = points.filter((p) => p.flipAt >= 0)
    expect(flips.length / points.length).toBeGreaterThan(0.06)
    expect(flips.length / points.length).toBeLessThan(0.14)
    for (const p of flips) {
      expect(p.flipAt).toBeGreaterThanOrEqual(PARTICLES.flipWindow[0])
      expect(p.flipAt).toBeLessThanOrEqual(PARTICLES.flipWindow[1])
    }
  })

  it('as bordas do palco apagam os dígitos; o meio fica inteiro', () => {
    expect(edgeFade(0.5, 0.5)).toBe(1)
    expect(edgeFade(0, 0.5)).toBe(0)
    expect(edgeFade(1, 0.5)).toBe(0)
    expect(edgeFade(0.5, 0)).toBe(0)
    expect(edgeFade(0.5, 1)).toBe(0)
    // O alto (onde fica o botão) apaga numa faixa maior que os lados.
    expect(edgeFade(0.5, 0.08)).toBeLessThan(edgeFade(0.08, 0.5))
  })
})

describe('o planeta (planeta)', () => {
  const counts = (size: (typeof SYSTEM_SIZE_IDS)[number], stride = 1) => {
    const classes = particleIndices(COUNT[size] / stride, stride).map(classOf)
    return { luar: classes.filter((c) => c === 'luar').length, apagado: classes.filter((c) => c === 'apagado').length }
  }

  it.each(SYSTEM_SIZE_IDS)('%s: os alvos cabem nas partículas de cada classe; uma luz só, no colo da lua', (size) => {
    const system = referenceSystem(size)
    const have = counts(size)
    const targets = planetTargets(system, have)
    expect(targets.luar.length).toBeLessThanOrEqual(have.luar)
    expect(targets.luar.length).toBeGreaterThan(have.luar * 0.8)
    expect(targets.apagado.length).toBeLessThanOrEqual(have.apagado)
    expect(targets.apagado.length).toBeGreaterThan(10)
    expect(targets.chama).toEqual([{ x: system.light.x, y: system.light.y, r: 0, ru: system.light.r, a: 1, d: 0 }])
    expect(targets.chama[0].ru).toBeCloseTo(0.2 * system.R, 5)
    for (const t of [...targets.luar, ...targets.apagado]) {
      expect(t.d).toBeGreaterThanOrEqual(0)
      expect(t.d).toBeLessThanOrEqual(1)
    }
  })

  it.each(SYSTEM_SIZE_IDS)('%s: o crescente fica dentro do disco e fora do lado da noite, com no máximo 72% das luar', (size) => {
    const system = referenceSystem(size)
    const have = counts(size)
    const crescent = planetTargets(system, have).luar.filter((t) => t.ru > 0)
    expect(crescent.length).toBeGreaterThan(100)
    expect(crescent.length).toBeLessThanOrEqual(have.luar * PARTICLES.crescentShare)
    for (const t of crescent) {
      expect(Math.hypot(t.x - system.cx, t.y - system.cy)).toBeLessThan(system.R)
      expect(Math.hypot(t.x - system.night.x, t.y - system.night.y)).toBeGreaterThan(system.night.r)
    }
    // A luz não cai em cima de nenhum ponto do crescente.
    for (const t of crescent) expect(Math.hypot(t.x - system.light.x, t.y - system.light.y)).toBeGreaterThan(system.light.r)
  })

  it('a grade do crescente é de 5 px (5,5 no desktop, para sobrar partícula para as órbitas); com metade, ela abre', () => {
    const laptop = planetTargets(referenceSystem('laptop'), counts('laptop')).luar.filter((t) => t.ru > 0)
    expect(laptop[0].ru).toBeCloseTo(0.36 * PARTICLES.gridPx.crescent, 2)
    const system = referenceSystem('desktop')
    const full = planetTargets(system, counts('desktop')).luar.filter((t) => t.ru > 0)
    expect(full[0].ru).toBeCloseTo(0.36 * 5.5, 2)
    const half = planetTargets(system, counts('desktop', 2)).luar.filter((t) => t.ru > 0)
    expect(half.length).toBeLessThan(full.length)
    expect(half[0].ru).toBeGreaterThan(full[0].ru)
  })

  it.each(SYSTEM_SIZE_IDS)('%s: os pontos das órbitas ficam em cima das elipses, fora do disco, a cada 7,5 px de tela', (size) => {
    const system = referenceSystem(size)
    for (const scale of [1, 0.9]) {
      const dots = orbitDots(system, scale)
      for (const orbit of ['inner', 'outer'] as const) {
        const { rx, ry } = system[orbit]
        expect(dots[orbit].length).toBeGreaterThan(20)
        for (const p of dots[orbit]) {
          expect(((p.x - system.cx) / rx) ** 2 + ((p.y - system.cy) / ry) ** 2).toBeCloseTo(1, 2)
          expect(Math.hypot(p.x - system.cx, p.y - system.cy)).toBeGreaterThan(system.R)
        }
      }
      // A metade da frente da órbita de fora começa na ponta direita, como o traço do SVG.
      expect(dots.outer[0].x).toBeCloseTo(system.cx + system.outer.rx, 3)
      expect(dots.outer[0].y).toBeCloseTo(system.cy, 3)
      // Vizinhos a 7,5 px de tela (7,5 ÷ escala no palco de referência), medidos pelo arco: a corda é quase isso.
      const step = Math.hypot(dots.outer[1].x - dots.outer[0].x, dots.outer[1].y - dots.outer[0].y)
      expect(step).toBeCloseTo(ORBIT_DOTS.dash / scale, 0)
    }
  })

  it.each(SYSTEM_SIZE_IDS)('%s: a malha fica só no lado da noite; as partículas apagadas pegam um ponto a cada k', (size) => {
    const system = referenceSystem(size)
    const lattice = latticeDots(system)
    expect(lattice.length).toBeGreaterThan(40)
    for (const p of lattice) {
      expect(Math.hypot(p.x - system.cx, p.y - system.cy)).toBeLessThan(system.R)
      expect(Math.hypot(p.x - system.night.x, p.y - system.night.y)).toBeLessThan(system.night.r)
    }
    const targets = planetTargets(system, counts(size)).apagado
    const at = new Set(lattice.map((p) => `${Math.round(p.x * 100)},${Math.round(p.y * 100)}`))
    for (const t of targets) {
      expect(at.has(`${Math.round(t.x * 100)},${Math.round(t.y * 100)}`)).toBe(true)
      expect(t.a).toBe(LATTICE.particleAlpha)
    }
  })

  it('os alvos das órbitas são pontos do próprio SVG (um a cada k): a troca para o desenho nítido não treme', () => {
    const system = referenceSystem('desktop')
    const dots = orbitDots(system, 1)
    const at = new Set([...dots.inner, ...dots.outer].map((p) => `${Math.round(p.x * 100)},${Math.round(p.y * 100)}`))
    const orbit = planetTargets(system, counts('desktop')).luar.filter((t) => t.ru === 0)
    expect(orbit.length).toBeGreaterThan(100)
    for (const t of orbit) {
      expect(at.has(`${Math.round(t.x * 100)},${Math.round(t.y * 100)}`)).toBe(true)
      expect(t.r).toBeCloseTo(ORBIT_DOTS.width / 2, 5)
      expect([ORBIT_DOTS.inner, ORBIT_DOTS.outer]).toContain(t.a)
    }
  })

  it('quem está mais perto do centro chega antes (o atraso cresce com a distância)', () => {
    const system = referenceSystem('desktop')
    const targets = planetTargets(system, counts('desktop')).luar
    const crescent = targets.filter((t) => t.ru > 0)
    const orbit = targets.filter((t) => t.ru === 0)
    const mean = (list: typeof targets) => list.reduce((sum, t) => sum + t.d, 0) / list.length
    expect(mean(crescent)).toBeLessThan(mean(orbit))
    expect(Math.max(...targets.map((t) => t.d))).toBeLessThanOrEqual(1)
  })
})
