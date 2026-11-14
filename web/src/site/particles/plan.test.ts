import { describe, expect, it } from 'vitest'
import { PARTICLES, SEED } from '../hero/config'
import { referenceSystem } from '../hero/system'
import { CLASS_IDS, planetTargets } from './formations'
import { O, STRIDE, buildPlan, classCounts, makeParticles, particleState } from './plan'
import type { ParticleState } from './plan'
import { particleIndices } from './sampler'
import { MORPH_DELAY } from './timeline'

// O plano da história (spec v2, 1.4 e 1.7): do céu de dados para o planeta, e a conta de cada partícula num quadro.

const system = referenceSystem('desktop')
const setOf = (count: number, stride = 1, sys = system) => makeParticles(particleIndices(count, stride), SEED, sys)
const planOf = (count: number, stride = 1, sys = system, scale = 1) => {
  const set = setOf(count, stride, sys)
  return { set, plan: buildPlan(set, planetTargets(sys, classCounts(set), scale), { maxDelay: MORPH_DELAY, seed: SEED, center: { x: sys.cx, y: sys.cy } }) }
}
const state = (): ParticleState => ({ x: 0, y: 0, radius: 0, alpha: 0, glyph: 0, digit: 0 })
const CHAMA = CLASS_IDS.indexOf('chama')

describe('as partículas', () => {
  it('as quantidades da spec: no máximo 900 no desktop, 700 no tablet, 320 no celular; aparelho fraco, metade', () => {
    expect(PARTICLES.count).toEqual({ desktop: 900, tablet: 700, phone: 320 })
    expect(PARTICLES.lowFactor).toBe(0.5)
    expect(setOf(900).n).toBe(900)
    expect(setOf(450, 2).n).toBe(450)
  })

  it('exatamente uma luz, sempre a última (desenhada por cima)', () => {
    for (const [count, stride] of [[900, 1], [450, 2], [320, 1], [160, 2]] as const) {
      const set = setOf(count, stride)
      expect(Array.from(set.cls).filter((c) => c === CHAMA)).toHaveLength(1)
      expect(set.cls[set.n - 1]).toBe(CHAMA)
      expect(set.sky[set.n - 1].kind).toBe('star')
    }
  })

  it('com "um ponto sim, um não" as partículas do cartaz (múltiplos de 4) continuam todas lá', () => {
    const half = new Set(setOf(450, 2).sky.map((p) => p.index))
    for (let index = 0; index < 900; index += PARTICLES.posterEvery) expect(half.has(index)).toBe(true)
  })
})

describe('o plano (buildPlan)', () => {
  it('16 floats por partícula: sai do céu, chega num alvo do planeta', () => {
    const { set, plan } = planOf(900)
    expect(STRIDE).toBe(16)
    expect(plan.n).toBe(900)
    expect(plan.data).toHaveLength(900 * STRIDE)
    expect(plan.maxDelay).toBeCloseTo(300 / 1600, 6)
    for (let i = 0; i < plan.n; i += 1) {
      const o = i * STRIDE
      expect(plan.data[o + O.fromX]).toBeCloseTo(set.sky[i].x, 2)
      expect(plan.data[o + O.fromY]).toBeCloseTo(set.sky[i].y, 2)
      expect(plan.data[o + O.glyph]).toBe(set.sky[i].glyph)
      expect(plan.data[o + O.delay]).toBeGreaterThanOrEqual(0)
      expect(plan.data[o + O.delay]).toBeLessThanOrEqual(plan.maxDelay + 1e-6)
    }
  })

  it('a luz sai da estrela e vai para o colo da lua, crescendo até 0,2 R, sem atraso', () => {
    const { plan } = planOf(900)
    const o = (plan.n - 1) * STRIDE
    expect(plan.data[o + O.glyph]).toBe(-1)
    expect(plan.data[o + O.toX]).toBeCloseTo(system.light.x, 2)
    expect(plan.data[o + O.toY]).toBeCloseTo(system.light.y, 2)
    expect(plan.data[o + O.sizeFrom]).toBeCloseTo(PARTICLES.star.px, 5)
    expect(plan.data[o + O.sizeToU]).toBeCloseTo(0.2 * system.R, 3)
    expect(plan.data[o + O.delay]).toBe(0)
    // A cor da luz é chama (#F5A23A).
    expect([plan.data[o + O.r], plan.data[o + O.g], plan.data[o + O.b]].map((v) => Math.round(v * 255))).toEqual([0xf5, 0xa2, 0x3a])
  })

  it('nenhuma cor fora de luar, apagado e chama (nada de verde)', () => {
    const { plan } = planOf(320, 1, referenceSystem('phone'))
    const seen = new Set<string>()
    for (let i = 0; i < plan.n; i += 1) {
      const o = i * STRIDE
      seen.add([plan.data[o + O.r], plan.data[o + O.g], plan.data[o + O.b]].map((v) => Math.round(v * 255).toString(16).padStart(2, '0')).join(''))
    }
    expect([...seen].sort()).toEqual(['aeb3c7', 'f5a23a', 'f6edd8'])
  })

  it('quase toda partícula tem alvo; as que dividem um alvo dividem a opacidade dele', () => {
    const { plan } = planOf(900)
    let withTarget = 0
    for (let i = 0; i < plan.n; i += 1) if (plan.data[i * STRIDE + O.alphaTo] > 0) withTarget += 1
    expect(withTarget).toBe(plan.n)
    for (let i = 0; i < plan.n; i += 1) expect(plan.data[i * STRIDE + O.alphaTo]).toBeLessThanOrEqual(1)
  })

  it('sem alvos para uma classe, as partículas dela apagam onde estão', () => {
    const set = setOf(100)
    const plan = buildPlan(set, { luar: [], apagado: [], chama: [] }, { maxDelay: MORPH_DELAY, seed: SEED, center: { x: system.cx, y: system.cy } })
    for (let i = 0; i < plan.n; i += 1) {
      const o = i * STRIDE
      expect(plan.data[o + O.alphaTo]).toBe(0)
      expect(plan.data[o + O.toX]).toBe(plan.data[o + O.fromX])
    }
  })
})

describe('uma partícula num quadro (particleState, a mesma conta do shader)', () => {
  const { plan } = planOf(900)
  const s = state()
  const digitIndex = Array.from({ length: plan.n }, (_, i) => i).find((i) => plan.data[i * STRIDE + O.glyph] >= 0 && plan.data[i * STRIDE + O.flipAt] < 0) as number

  it('no instante 0 está exatamente no lugar do cartaz, como dígito, com a opacidade dele', () => {
    for (const scale of [1, 0.889]) {
      for (let i = 0; i < plan.n; i += 37) {
        const o = i * STRIDE
        particleState(plan, i, 0, 0, scale, s)
        expect(s.x).toBeCloseTo(plan.data[o + O.fromX] * scale, 4)
        expect(s.y).toBeCloseTo(plan.data[o + O.fromY] * scale, 4)
        expect(s.alpha).toBeCloseTo(plan.data[o + O.alphaFrom], 5)
        if (plan.data[o + O.glyph] >= 0) expect(s.glyph).toBe(1)
      }
    }
  })

  it('no fim está no alvo, como ponto, com o tamanho e a opacidade do alvo', () => {
    for (let i = 0; i < plan.n; i += 23) {
      const o = i * STRIDE
      particleState(plan, i, 1, 2.2, 1, s)
      expect(s.x).toBeCloseTo(plan.data[o + O.toX], 4)
      expect(s.y).toBeCloseTo(plan.data[o + O.toY], 4)
      expect(s.glyph).toBe(0)
      expect(s.radius).toBeCloseTo(plan.data[o + O.sizeToPx] + plan.data[o + O.sizeToU], 4)
      expect(s.alpha).toBeCloseTo(plan.data[o + O.alphaTo], 5)
    }
  })

  it('o dígito vira ponto nos primeiros 40% do caminho da PRÓPRIA partícula', () => {
    const o = digitIndex * STRIDE
    const delay = plan.data[o + O.delay]
    const span = 1 - plan.maxDelay
    const at = (own: number) => particleState(plan, digitIndex, delay + own * span, 1, 1, s).glyph
    expect(at(0)).toBe(1)
    expect(at(0.2)).toBeCloseTo(0.5, 5)
    expect(at(PARTICLES.glyphFadeUntil)).toBeCloseTo(0, 5)
    expect(at(0.6)).toBe(0)
    expect(at(1)).toBe(0)
    // Cai sem voltar.
    let last = 1
    for (let own = 0; own <= 1; own += 0.05) {
      const g = at(own)
      expect(g).toBeLessThanOrEqual(last + 1e-9)
      last = g
    }
  })

  it('a luz nunca é dígito e só cresce no fim do caminho', () => {
    const light = plan.n - 1
    const to = plan.data[light * STRIDE + O.sizeToU]
    expect(particleState(plan, light, 0, 0, 1, s).glyph).toBe(0)
    expect(particleState(plan, light, 0.5, 1.4, 1, s).glyph).toBe(0)
    const half = particleState(plan, light, 0.5 * (1 - plan.maxDelay), 1.4, 1, s).radius
    expect(half).toBeLessThan(to * 0.3)
    expect(particleState(plan, light, 1, 2.2, 1, s).radius).toBeCloseTo(to, 3)
    // No palco menor a luz encolhe junto (0,2 R na escala do palco).
    expect(particleState(plan, light, 1, 2.2, 0.5, s).radius).toBeCloseTo(to * 0.5, 3)
  })

  it('o dígito que troca, troca uma vez, no instante dele', () => {
    const flipper = Array.from({ length: plan.n }, (_, i) => i).find((i) => plan.data[i * STRIDE + O.flipAt] >= 0) as number
    const o = flipper * STRIDE
    const glyph = plan.data[o + O.glyph]
    const flipAt = plan.data[o + O.flipAt]
    expect(flipAt).toBeGreaterThanOrEqual(PARTICLES.flipWindow[0] / 1000)
    expect(flipAt).toBeLessThanOrEqual(PARTICLES.flipWindow[1] / 1000)
    expect(particleState(plan, flipper, 0, flipAt - 0.01, 1, s).digit).toBe(glyph)
    expect(particleState(plan, flipper, 0, flipAt + 0.01, 1, s).digit).toBe(1 - glyph)
    expect(particleState(plan, flipper, 0, 5, 1, s).digit).toBe(1 - glyph)
  })

  it('o céu flutua pouco (até 2 px de amplitude) e só depois que o cartaz saiu; o brilho fica entre 80% e 100%', () => {
    const o = digitIndex * STRIDE
    const x0 = plan.data[o + O.fromX]
    const y0 = plan.data[o + O.fromY]
    const a0 = plan.data[o + O.alphaFrom]
    // Enquanto o cartaz aparece (até 0,35 s), parado.
    expect(particleState(plan, digitIndex, 0, PARTICLES.driftRampS[0], 1, s).x).toBeCloseTo(x0, 6)
    let moved = 0
    for (let t = 0; t <= 0.6; t += 0.02) {
      particleState(plan, digitIndex, 0, t, 1, s)
      const dist = Math.hypot(s.x - x0, s.y - y0)
      moved = Math.max(moved, dist)
      expect(dist).toBeLessThanOrEqual(2 * PARTICLES.driftPx * Math.SQRT2 + 1e-6)
      expect(s.alpha).toBeGreaterThanOrEqual(a0 * PARTICLES.twinkle[0] - 1e-6)
      expect(s.alpha).toBeLessThanOrEqual(a0 * PARTICLES.twinkle[1] + 1e-6)
    }
    expect(moved).toBeGreaterThan(0)
  })

  it('no caminho a partícula faz um arco: no meio, sai da reta por 12% da distância', () => {
    const o = digitIndex * STRIDE
    const delay = plan.data[o + O.delay]
    const span = 1 - plan.maxDelay
    // O progresso próprio em que a curva vale 0,5 é 0,5 (a curva é simétrica).
    particleState(plan, digitIndex, delay + 0.5 * span, 0, 1, s)
    const fx = plan.data[o + O.fromX]
    const fy = plan.data[o + O.fromY]
    const tx = plan.data[o + O.toX]
    const ty = plan.data[o + O.toY]
    const len = Math.hypot(tx - fx, ty - fy)
    const off = Math.hypot(s.x - (fx + tx) / 2, s.y - (fy + ty) / 2)
    // No instante 0 do relógio não há flutuar: o desvio é só o arco.
    expect(off).toBeCloseTo(0.12 * len, 1)
  })
})
