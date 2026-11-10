import { describe, expect, it } from 'vitest'
import { ANTENNA, EARS, EYE, EYE_CENTERS, ROBOT_PARTS, headDots } from '../../components/robot/geometry'
import { PARTICLE_CLASSES } from '../brand'
import { SEED } from '../hero/config'
import { F2_STOREFRONT, F3_NEXO, FX, nexoLinks } from './formations'
import { CLASS_IDS, classOf, f1Point, f1Points, mapTargets, particleIndices, sampleFormation, stackedAlpha } from './sampler'
import type { Target, TargetsByClass } from './sampler'

const all = (t: TargetsByClass): Target[] => CLASS_IDS.flatMap((c) => t[c])
const near = (a: { x: number; y: number }, b: { x: number; y: number }, eps = 0.01) =>
  Math.abs(a.x - b.x) < eps && Math.abs(a.y - b.y) < eps

describe('classes de cor', () => {
  it('seguem as partes da marca (72/14/12/2%) em qualquer começo da lista e em "um sim, um não"', () => {
    for (const indices of [particleIndices(1400), particleIndices(520), particleIndices(700, 2), particleIndices(260, 2)]) {
      const counts = Object.fromEntries(CLASS_IDS.map((c) => [c, 0])) as Record<string, number>
      for (const i of indices) counts[classOf(i)] += 1
      for (const def of PARTICLE_CLASSES) {
        expect(Math.abs(counts[def.id] / indices.length - def.share)).toBeLessThan(0.02)
      }
      expect(counts.accent).toBeGreaterThanOrEqual(2)
    }
  })

  it('a classe de um ponto não depende de quantos pontos existem', () => {
    expect(particleIndices(5, 2)).toEqual([0, 2, 4, 6, 8])
    for (const i of [0, 7, 99, 515]) expect(classOf(i)).toBe(classOf(i))
  })
})

describe('F1 · pontos soltos', () => {
  it('é determinística: o mesmo índice e a mesma semente dão o mesmo ponto', () => {
    expect(f1Point(40, SEED)).toEqual(f1Point(40, SEED))
    expect(f1Point(40, SEED)).not.toEqual(f1Point(40, SEED + 1))
  })

  it('o ponto i é o mesmo com 520 ou com 1400 pontos (o cartaz bate com o motor)', () => {
    const small = f1Points(particleIndices(520), SEED)
    const big = f1Points(particleIndices(1400), SEED)
    expect(big.slice(0, 520)).toEqual(small)
  })

  it('tamanho e opacidade seguem a classe e a profundidade', () => {
    for (const p of f1Points(particleIndices(600), SEED)) {
      const def = PARTICLE_CLASSES.find((c) => c.id === p.cls)
      expect(def).toBeDefined()
      if (!def) continue
      expect(p.px).toBeGreaterThanOrEqual(def.radius[0] * 0.8 - 0.01)
      expect(p.px).toBeLessThanOrEqual(def.radius[1] * 1.2 + 0.01)
      expect(p.a).toBeGreaterThanOrEqual(def.alpha[0] * 0.6 - 0.01)
      expect(p.a).toBeLessThanOrEqual(def.alpha[1] + 0.01)
      expect(p.z).toBeGreaterThanOrEqual(0)
      expect(p.z).toBeLessThan(1)
    }
  })

  it('um aglomerado no meio, com poeira até as bordas do palco largo', () => {
    const points = f1Points(particleIndices(1400), SEED)
    const inFrame = points.filter((p) => p.x >= 0 && p.x <= 120 && p.y >= 0 && p.y <= 120).length
    expect(inFrame / points.length).toBeGreaterThan(0.8)
    // Em 768 px o palco é largo (até ~−69 e ~189 unidades): alguma poeira chega lá.
    expect(points.some((p) => p.x < -40)).toBe(true)
    expect(points.some((p) => p.x > 160)).toBe(true)
    const cx = points.reduce((s, p) => s + p.x, 0) / points.length
    const cy = points.reduce((s, p) => s + p.y, 0) / points.length
    expect(Math.abs(cx - 60)).toBeLessThan(6)
    expect(Math.abs(cy - 63)).toBeLessThan(6)
  })
})

describe('F2 · sua empresa', () => {
  const t = sampleFormation('f2', { gridUnits: 1.6, seed: SEED })

  it('desenha a fachada inteira no quadro, com as cores certas', () => {
    const points = all(t)
    expect(points.length).toBeGreaterThan(400)
    for (const p of points) {
      expect(p.x).toBeGreaterThanOrEqual(5.9)
      expect(p.x).toBeLessThanOrEqual(114.1)
      expect(p.y).toBeGreaterThanOrEqual(25.9)
      expect(p.y).toBeLessThanOrEqual(100.1)
    }
    // O toldo listrado: azul e tinta.
    const awning = points.filter((p) => p.fx === FX.awning)
    expect(new Set(awning.map((p) => (t.blue.includes(p) ? 'blue' : 'ink')))).toEqual(new Set(['blue', 'ink']))
    // A plaquinha "ABERTO" e os vasos são verdes.
    expect(t.green.some((p) => p.x > 73 && p.x < 89 && p.y > 72 && p.y < 77)).toBe(true)
    expect(t.green.some((p) => Math.hypot(p.x - 22, p.y - 96) <= 3)).toBe(true)
  })

  it('a lâmpada da porta é a bolinha de destaque, que acende', () => {
    expect(t.accent).toHaveLength(1)
    expect(near(t.accent[0], { x: 88, y: 86 })).toBe(true)
    expect(t.accent[0].fx).toBe(FX.lamp)
  })

  it('o chão é mais claro (0,45) e as listras alternam a cada 8 unidades', () => {
    const ground = t.ink.filter((p) => p.y === 100 && (p.x < 16 || p.x > 104))
    expect(ground.length).toBeGreaterThan(4)
    for (const p of ground) expect(p.a).toBeCloseTo(0.45, 5)
    const stripe = (x: number) => t.blue.some((p) => p.fx === FX.awning && p.y < 60 && Math.floor((p.x - 10) / 8) === Math.floor((x - 10) / 8))
    expect(stripe(12)).toBe(true)
    expect(stripe(20)).toBe(false)
    expect(stripe(28)).toBe(true)
  })

  it('a loja se constrói do chão para cima (o chão chega primeiro)', () => {
    const groundD = t.ink.filter((p) => p.y === 100).map((p) => p.d)
    const cornice = t.ink.filter((p) => p.y === 26).map((p) => p.d)
    expect(Math.max(...groundD)).toBe(0)
    expect(Math.min(...cornice)).toBe(1)
  })

  it('a grade do celular (passo maior) usa menos pontos', () => {
    const phone = sampleFormation('f2', { gridUnits: 2.33, seed: SEED })
    expect(all(phone).length).toBeLessThan(all(t).length)
    expect(F2_STOREFRONT.length).toBeGreaterThan(10)
  })
})

describe('F3 · o nexo', () => {
  const t = sampleFormation('f3', { gridUnits: 1.6, seed: SEED })

  it('o centro azul e verde com o miolo de destaque', () => {
    expect(t.accent).toHaveLength(1)
    expect(near(t.accent[0], F3_NEXO.core)).toBe(true)
    const hub = [...t.blue, ...t.green].filter((p) => p.fx === FX.hub)
    expect(hub.length).toBeGreaterThan(30)
    for (const p of hub) expect(Math.hypot(p.x - 60, p.y - 60)).toBeLessThanOrEqual(F3_NEXO.hub.r + 0.01)
  })

  it('cada satélite tem pontos; o "em breve" tem menos e mais apagados', () => {
    for (const s of F3_NEXO.satellites) {
      const dots = t[s.cls].filter((p) => Math.hypot(p.x - s.x, p.y - s.y) <= s.r + 0.01)
      expect(dots.length).toBeGreaterThan(0)
      if (s.soon) for (const p of dots) expect(p.a).toBeCloseTo(F3_NEXO.soonAlpha, 5)
    }
  })

  it('as ligações são pontilhadas em tinta, um ponto a cada ~3 unidades', () => {
    const links = t.ink.filter((p) => p.fx === FX.link)
    expect(links.length).toBeGreaterThan(80)
    const expected = nexoLinks().reduce((sum, l) => sum + Math.max(2, Math.round(Math.hypot(l.to.x - l.from.x, l.to.y - l.from.y) / 3) + 1), 0)
    expect(links).toHaveLength(expected)
    for (const p of links) expect([F3_NEXO.linkAlpha, F3_NEXO.soonLinkAlpha]).toContain(p.a)
  })

  it('do centro para fora: quanto mais longe, mais tarde', () => {
    const points = all(t)
    const sorted = [...points].sort((a, b) => a.d - b.d)
    expect(Math.hypot(sorted[0].x - 60, sorted[0].y - 60)).toBeLessThan(2)
    expect(Math.hypot(sorted.at(-1)!.x - 60, sorted.at(-1)!.y - 60)).toBeGreaterThan(40)
  })
})

describe('F4 · o rosto (as mesmas posições do RobotFace)', () => {
  const t = sampleFormation('f4', { gridUnits: 1.6, seed: SEED })

  it('os 48 pontos da cabeça, as orelhas, a haste e a boca em tinta', () => {
    for (const p of headDots) expect(t.ink.some((q) => near(q, p) && q.r === 1.9)).toBe(true)
    for (const p of EARS.dots) expect(t.ink.some((q) => near(q, p) && q.r === EARS.r)).toBe(true)
    for (const p of ANTENNA.stem) expect(t.ink.some((q) => near(q, p))).toBe(true)
    const mouth = ROBOT_PARTS.find((p) => p.id === 'mouth')
    for (const p of mouth?.points ?? []) expect(t.ink.some((q) => near(q, p))).toBe(true)
  })

  it('a luz da antena é a bolinha de destaque, por último', () => {
    expect(t.accent).toHaveLength(1)
    expect(near(t.accent[0], ANTENNA.tip)).toBe(true)
    expect(t.accent[0].r).toBe(ANTENNA.tip.r)
    expect(t.accent[0].d).toBe(1)
  })

  it('os olhos: azul e verde dentro do disco, com o anel e a pupila vazios (o branco do SVG)', () => {
    const eyes = [...t.blue, ...t.green]
    expect(eyes.length).toBeGreaterThan(150)
    const ringIn = EYE.ringR - EYE.ringWidth / 2
    const ringOut = EYE.ringR + EYE.ringWidth / 2
    for (const p of eyes) {
      const c = p.x < 60 ? EYE_CENTERS.left : EYE_CENTERS.right
      const d = Math.hypot(p.x - c.x, p.y - c.y)
      expect(d).toBeLessThanOrEqual(EYE.discR)
      expect(d <= ringIn || d >= ringOut).toBe(true)
      expect(Math.hypot(p.x - (c.x + EYE.pupilRest.x), p.y - (c.y + EYE.pupilRest.y))).toBeGreaterThanOrEqual(EYE.pupilR)
    }
    // Azul no alto à esquerda, verde embaixo à direita (a aurora).
    const meanY = (list: Target[]) => list.reduce((s, p) => s + p.y, 0) / list.length
    expect(meanY(t.blue)).toBeLessThan(meanY(t.green))
  })

  it('acorda por partes: cabeça no sentido horário, depois orelhas, olhos, boca e a luz', () => {
    const head = headDots.map((p) => t.ink.find((q) => near(q, p) && q.r === 1.9)?.d ?? -1)
    for (let k = 1; k < head.length; k += 1) expect(head[k]).toBeGreaterThan(head[k - 1])
    const eye = t.blue[0].d
    const mouth = ROBOT_PARTS.find((p) => p.id === 'mouth')?.points[0]
    const mouthD = t.ink.find((q) => mouth && near(q, mouth))?.d ?? -1
    expect(head.at(-1)!).toBeLessThan(eye)
    expect(eye).toBeLessThan(mouthD)
    expect(mouthD).toBeLessThan(1)
  })
})

describe('mapTargets', () => {
  const ring = (n: number, r: number, phase = 0) =>
    Array.from({ length: n }, (_, k) => ({ x: 60 + r * Math.cos(phase + (2 * Math.PI * k) / n), y: 60 + r * Math.sin(phase + (2 * Math.PI * k) / n) }))

  it('sem trocas, liga pelo ângulo: cada origem vai para o alvo do mesmo lado', () => {
    const from = ring(24, 10)
    const to = ring(24, 50)
    const map = mapTargets(from, to, 1, 0)
    map.forEach((t, i) => expect(t).toBe(i))
  })

  it('mais alvos que origens: subamostra por igual, sem repetir', () => {
    const from = ring(10, 5)
    const to = ring(40, 50)
    const map = mapTargets(from, to, 3)
    expect(new Set(map).size).toBe(10)
    for (const t of map) expect(t % 4).toBe(0)
  })

  it('menos alvos que origens: repete (cada alvo recebe 2 ou 3 pontos)', () => {
    const map = mapTargets(ring(25, 5), ring(10, 50), 3)
    const counts = new Map<number, number>()
    for (const t of map) counts.set(t, (counts.get(t) ?? 0) + 1)
    expect(counts.size).toBe(10)
    for (const c of counts.values()) expect([2, 3]).toContain(c)
  })

  it('as trocas com semente são sempre as mesmas e mexem só em parte das ligações', () => {
    const from = ring(200, 10)
    const to = ring(200, 50)
    const a = mapTargets(from, to, 7)
    expect(mapTargets(from, to, 7)).toEqual(a)
    const moved = a.filter((t, i) => t !== i).length
    expect(moved).toBeGreaterThan(20)
    expect(moved).toBeLessThanOrEqual(60)
  })

  it('sem alvos, ninguém tem para onde ir', () => {
    expect(mapTargets([{ x: 1, y: 1 }], [], 1)).toEqual([-1])
    expect(mapTargets([], [{ x: 1, y: 1 }], 1)).toEqual([])
  })
})

describe('pontos empilhados', () => {
  it('k pontos com a opacidade dividida compõem a opacidade do alvo', () => {
    for (const alpha of [0.35, 0.6, 0.9]) {
      for (const k of [1, 2, 7, 14]) {
        const each = stackedAlpha(alpha, k)
        expect(1 - (1 - each) ** k).toBeCloseTo(alpha, 6)
      }
    }
    expect(stackedAlpha(1, 5)).toBe(1)
  })
})
