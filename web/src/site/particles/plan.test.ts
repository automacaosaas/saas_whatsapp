import { describe, expect, it } from 'vitest'
import { SEED } from '../hero/config'
import { F1, FX } from './formations'
import { CURVE, drift, easeMorph, particleProgress, pathPoint, pointerPush, ringPush } from './motion'
import { LAMP_DIM, MIRROR_STRIDE, O, STRIDE, buildPlan, holdF1, makeParticles, mirror, thinOut } from './plan'
import { CLASS_IDS, classOf, f1Point, particleIndices, sampleFormation } from './sampler'

describe('a curva e a conta de cada ponto (iguais no shader)', () => {
  it('cubic-bezier(.65, 0, .35, 1): começa e termina parada, simétrica, sempre subindo', () => {
    expect(easeMorph(0)).toBe(0)
    expect(easeMorph(1)).toBe(1)
    expect(easeMorph(0.5)).toBeCloseTo(0.5, 4)
    let last = 0
    for (let x = 0.01; x < 1; x += 0.01) {
      const y = easeMorph(x)
      expect(y).toBeGreaterThanOrEqual(last - 1e-9)
      expect(y + easeMorph(1 - x)).toBeCloseTo(1, 3)
      last = y
    }
    expect(easeMorph(0.1)).toBeLessThan(0.05)
  })

  it('cada ponto começa no seu atraso e anda o resto', () => {
    expect(particleProgress(0.2, 0.25, 0.75)).toBe(0)
    expect(particleProgress(0.625, 0.25, 0.75)).toBeCloseTo(0.5, 9)
    expect(particleProgress(1, 0.25, 0.75)).toBe(1)
    expect(particleProgress(0.5, 0, 0)).toBe(1)
  })

  it('a curvinha perpendicular: nada nas pontas, ±15% da distância no meio', () => {
    expect(pathPoint(0, 0, 100, 0, 0, 1)).toEqual({ x: 0, y: 0 })
    const end = pathPoint(0, 0, 100, 0, 1, 1)
    expect(end.x).toBeCloseTo(100, 9)
    expect(end.y).toBeCloseTo(0, 9)
    expect(pathPoint(0, 0, 100, 0, 0.5, 1).y).toBeCloseTo(CURVE * 100, 9)
    expect(pathPoint(0, 0, 100, 0, 0.5, -1).y).toBeCloseTo(-CURVE * 100, 9)
  })

  it('o flutuar é zero no instante 0 (o canvas nasce em cima do cartaz) e fica em ±2 × amplitude', () => {
    expect(drift(0.37, 0, 3)).toEqual({ x: 0, y: 0 })
    for (let t = 0; t < 20; t += 0.7) {
      const d = drift(0.81, t, 3)
      expect(Math.abs(d.x)).toBeLessThanOrEqual(6)
      expect(Math.abs(d.y)).toBeLessThanOrEqual(6)
    }
    expect(drift(0.5, 5, 0)).toEqual({ x: 0, y: 0 })
  })

  it('o ponteiro empurra até o máximo colado e nada a partir do raio; o anel empurra na frente dele', () => {
    expect(pointerPush(0, 72, 9)).toBe(9)
    expect(pointerPush(72, 72, 9)).toBe(0)
    expect(pointerPush(36, 72, 9)).toBeCloseTo(2.25, 9)
    expect(ringPush(100, 100, 6)).toBe(6)
    expect(ringPush(160, 100, 6)).toBeLessThan(0.01)
    expect(ringPush(100, 100, 0)).toBe(0)
  })
})

describe('os pontos e os planos', () => {
  it('o conjunto guarda a F1, a classe e a semente de cada índice', () => {
    const set = makeParticles(particleIndices(520), SEED)
    expect(set.n).toBe(520)
    for (const k of [0, 13, 519]) {
      const p = f1Point(k, SEED)
      expect(set.f1[k * 4]).toBeCloseTo(p.x, 4)
      expect(set.f1[k * 4 + 1]).toBeCloseTo(p.y, 4)
      expect(CLASS_IDS[set.cls[k]]).toBe(classOf(k))
    }
  })

  it('conjuntos pequenos ainda têm 2 pontos de destaque', () => {
    const set = makeParticles(particleIndices(20), SEED)
    expect(Array.from(set.cls).filter((c) => CLASS_IDS[c] === 'accent').length).toBeGreaterThanOrEqual(2)
  })

  it('o plano parado da F1 é o próprio ponto, com o tamanho em px', () => {
    const set = makeParticles(particleIndices(100), SEED)
    const plan = holdF1(set)
    expect(plan.data).toHaveLength(100 * STRIDE)
    const o = 7 * STRIDE
    expect(plan.data[o + O.fromX]).toBe(plan.data[o + O.toX])
    expect(plan.data[o + O.sizeToPx]).toBeCloseTo(set.f1[7 * 4 + 2], 5)
    expect(plan.data[o + O.sizeToU]).toBe(0)
    const m = mirror(plan, 1)
    expect(m[7 * MIRROR_STRIDE]).toBeCloseTo(set.f1[28], 4)
  })

  it('uma transformação liga cada ponto a um alvo da mesma classe, e o espelho chega exatamente nele', () => {
    const set = makeParticles(particleIndices(900), SEED)
    const start = mirror(holdF1(set), 1)
    const targets = sampleFormation('f2', { gridUnits: 1.6, seed: SEED })
    const plan = buildPlan(set, start, targets, { maxDelay: 0.28, seed: SEED })
    const end = mirror(plan, 1)
    for (let i = 0; i < set.n; i += 1) {
      const cls = CLASS_IDS[set.cls[i]]
      const x = end[i * MIRROR_STRIDE]
      const y = end[i * MIRROR_STRIDE + 1]
      expect(targets[cls].some((t) => Math.abs(t.x - x) < 1e-3 && Math.abs(t.y - y) < 1e-3)).toBe(true)
    }
    // No começo, o espelho é a partida.
    const begin = mirror(plan, 0)
    for (let i = 0; i < set.n; i += 37) {
      expect(begin[i * MIRROR_STRIDE]).toBeCloseTo(start[i * MIRROR_STRIDE], 4)
      expect(begin[i * MIRROR_STRIDE + 1]).toBeCloseTo(start[i * MIRROR_STRIDE + 1], 4)
    }
    // Atrasos dentro do máximo.
    for (let i = 0; i < set.n; i += 1) {
      expect(plan.data[i * STRIDE + O.delay]).toBeGreaterThanOrEqual(0)
      expect(plan.data[i * STRIDE + O.delay]).toBeLessThanOrEqual(0.28 + 1e-6)
    }
  })

  it('pontos empilhados num alvo compõem a opacidade dele', () => {
    const set = makeParticles(particleIndices(1400), SEED)
    const targets = sampleFormation('f4', { gridUnits: 1.6, seed: SEED })
    const plan = buildPlan(set, mirror(holdF1(set), 1), targets, { maxDelay: 0.4, seed: SEED })
    const end = mirror(plan, 1)
    // A luz da antena: todos os pontos de destaque vão para ela, e juntos ficam opacos.
    const tip = targets.accent[0]
    const alphas: number[] = []
    for (let i = 0; i < set.n; i += 1) {
      if (Math.abs(end[i * MIRROR_STRIDE] - tip.x) < 1e-3 && Math.abs(end[i * MIRROR_STRIDE + 1] - tip.y) < 1e-3) alphas.push(end[i * MIRROR_STRIDE + 4])
    }
    expect(alphas.length).toBeGreaterThanOrEqual(2)
    expect(1 - alphas.reduce((acc, a) => acc * (1 - a), 1)).toBeCloseTo(tip.a, 3)
    // Um ponto da cabeça (tinta a 0,9) feito de vários pontos.
    const head = targets.ink[0]
    const stack: number[] = []
    for (let i = 0; i < set.n; i += 1) {
      if (Math.abs(end[i * MIRROR_STRIDE] - head.x) < 1e-3 && Math.abs(end[i * MIRROR_STRIDE + 1] - head.y) < 1e-3) stack.push(end[i * MIRROR_STRIDE + 4])
    }
    expect(stack.length).toBeGreaterThan(1)
    expect(1 - stack.reduce((acc, a) => acc * (1 - a), 1)).toBeCloseTo(head.a, 3)
  })

  it('o giro da F1 e o respiro do centro entram no espelho; a lâmpada apagada fica mais fraca e menor', () => {
    const set = makeParticles(particleIndices(200), SEED)
    const hold = holdF1(set)
    const spun = mirror(hold, 1, { spin: Math.PI / 2, hubScale: 1, lamp: 1 })
    const i = 5
    const { x: cx, y: cy } = F1.spinCenter
    const dx = set.f1[i * 4] - cx
    const dy = set.f1[i * 4 + 1] - cy
    expect(spun[i * MIRROR_STRIDE]).toBeCloseTo(cx - dy, 3)
    expect(spun[i * MIRROR_STRIDE + 1]).toBeCloseTo(cy + dx, 3)

    const f2 = buildPlan(set, mirror(hold, 1), sampleFormation('f2', { gridUnits: 1.6, seed: SEED }), { maxDelay: 0.2, seed: 1 })
    const lampIdx = Array.from({ length: set.n }, (_, k) => k).find((k) => f2.data[k * STRIDE + O.fx] === FX.lamp)
    expect(lampIdx).toBeDefined()
    if (lampIdx === undefined) return
    const lit = mirror(f2, 1, { spin: 0, hubScale: 1, lamp: 1 })
    const off = mirror(f2, 1, { spin: 0, hubScale: 1, lamp: 0 })
    expect(off[lampIdx * MIRROR_STRIDE + 4]).toBeCloseTo(lit[lampIdx * MIRROR_STRIDE + 4] * LAMP_DIM.alpha, 5)
    expect(off[lampIdx * MIRROR_STRIDE + 3]).toBeCloseTo(lit[lampIdx * MIRROR_STRIDE + 3] * LAMP_DIM.size, 5)
  })

  it('"um ponto sim, um não": os desligados apagam onde estão na transformação seguinte', () => {
    const set = makeParticles(particleIndices(400), SEED)
    thinOut(set)
    expect(Array.from(set.active).filter(Boolean)).toHaveLength(200)
    const start = mirror(holdF1(set), 1)
    const plan = buildPlan(set, start, sampleFormation('f2', { gridUnits: 1.6, seed: SEED }), { maxDelay: 0.2, seed: 3 })
    for (let i = 0; i < set.n; i += 1) {
      if (set.active[i]) continue
      expect(plan.data[i * STRIDE + O.alphaTo]).toBe(0)
      expect(plan.data[i * STRIDE + O.toX]).toBeCloseTo(start[i * MIRROR_STRIDE], 5)
    }
  })
})
