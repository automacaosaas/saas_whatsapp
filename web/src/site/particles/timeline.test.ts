import { describe, expect, it } from 'vitest'
import { POINTER, TIMELINE } from '../hero/config'
import { F3_NEXO } from './formations'
import {
  FACE_AT,
  SEGMENTS,
  STEPS,
  delayFraction,
  effectsAt,
  eventsBetween,
  jumpEffects,
  segmentIndexAt,
  segmentProgress,
  signalState,
} from './timeline'

describe('linha do tempo (docs/MIRA_SITE.md, seção 5.4)', () => {
  it('sete trechos contíguos: P1, M1, P2, M2, P3, M3 e o rosto parado', () => {
    expect(SEGMENTS.map((s) => `${s.kind}:${s.from}>${s.to}`)).toEqual([
      'hold:f1>f1',
      'morph:f1>f2',
      'hold:f2>f2',
      'morph:f2>f3',
      'hold:f3>f3',
      'morph:f3>f4',
      'hold:f4>f4',
    ])
    for (let i = 1; i < SEGMENTS.length; i += 1) expect(SEGMENTS[i].start).toBe(SEGMENTS[i - 1].end)
    expect(SEGMENTS[0].start).toBe(0)
    expect(SEGMENTS.at(-1)?.end).toBe(Number.POSITIVE_INFINITY)
    // Toca uma vez e para: ≈ 11 s até o rosto.
    expect(FACE_AT).toBe(TIMELINE.p4.at)
    expect(FACE_AT).toBeGreaterThan(10_000)
    expect(FACE_AT).toBeLessThan(12_500)
  })

  it('as transformações duram 1,4–1,6 s e os atrasos são os da spec', () => {
    for (const s of SEGMENTS.filter((x) => x.kind === 'morph')) {
      expect(s.end - s.start).toBeGreaterThanOrEqual(1400)
      expect(s.end - s.start).toBeLessThanOrEqual(1600)
    }
    expect(SEGMENTS[1].maxDelay).toBe(450)
    expect(SEGMENTS[3].maxDelay).toBe(350)
    expect(SEGMENTS[5].maxDelay).toBe(700)
    expect(delayFraction(SEGMENTS[0])).toBe(0)
    expect(delayFraction(SEGMENTS[5])).toBeCloseTo(700 / 1600, 9)
  })

  it('acha o trecho e o progresso em qualquer instante', () => {
    expect(segmentIndexAt(-50)).toBe(0)
    expect(segmentIndexAt(0)).toBe(0)
    expect(segmentIndexAt(1799)).toBe(0)
    expect(segmentIndexAt(1800)).toBe(1)
    expect(segmentIndexAt(9500)).toBe(5)
    expect(segmentIndexAt(60_000)).toBe(6)
    expect(segmentProgress(SEGMENTS[1], 1800)).toBe(0)
    expect(segmentProgress(SEGMENTS[1], 2600)).toBeCloseTo(0.5, 9)
    expect(segmentProgress(SEGMENTS[1], 9999)).toBe(1)
    expect(segmentProgress(SEGMENTS[2], 4000)).toBe(1)
  })

  it('os eventos saem na ordem: passos no fim de cada transformação, transformações no começo', () => {
    const events = eventsBetween(-1, 20_000)
    expect(events.map((e) => `${e.type}:${e.from ?? ''}>${e.step}`)).toEqual([
      'step:>pontos',
      'morph:pontos>empresa',
      'step:>empresa',
      'morph:empresa>nexo',
      'step:>nexo',
      'morph:nexo>rosto',
      'step:>rosto',
    ])
    expect(STEPS).toEqual(['pontos', 'empresa', 'nexo', 'rosto'])
    // Quadro a quadro: cada evento uma vez só.
    const seen: string[] = []
    for (let t = 0; t <= 12_000; t += 16) for (const e of eventsBetween(t - 16, t)) seen.push(e.step + e.type)
    expect(seen).toHaveLength(7)
    expect(eventsBetween(100, 200)).toEqual([])
  })
})

describe('efeitos', () => {
  it('o aglomerado gira devagar só na F1', () => {
    expect(effectsAt(0).spin).toBe(0)
    expect(effectsAt(1000).spin).toBeCloseTo(0.02, 9)
    expect(effectsAt(2000).spin).toBe(0)
  })

  it('a lâmpada acende em +400 ms (400 ms), com um clarão, e fica acesa', () => {
    expect(effectsAt(3000).lamp).toBe(0)
    expect(effectsAt(3700).lamp).toBe(0)
    expect(effectsAt(4000).lamp).toBeCloseTo(0.5, 9)
    expect(effectsAt(4000).lampPulse).toBeCloseTo(1, 9)
    expect(effectsAt(4300).lamp).toBe(1)
    expect(effectsAt(4300).lampPulse).toBe(0)
    expect(effectsAt(8000).lamp).toBe(1)
  })

  it('um brilho corre pelo toldo uma vez (600 ms)', () => {
    expect(effectsAt(4200).shimmer).toBe(-1)
    const a = effectsAt(4400).shimmer
    const b = effectsAt(4700).shimmer
    expect(a).toBeGreaterThan(-0.2)
    expect(b).toBeGreaterThan(a)
    expect(effectsAt(5000).shimmer).toBe(-1)
  })

  it('as ligações se desenham do centro para fora no fim do M2, ficam no P3 e apagam no M3', () => {
    expect(effectsAt(6500).lineAlpha).toBe(0)
    expect(effectsAt(6850).lineReveal).toBeCloseTo(0.5, 9)
    expect(effectsAt(7100).lineReveal).toBe(1)
    expect(effectsAt(8000).lineAlpha).toBe(1)
    expect(effectsAt(9700).lineAlpha).toBeCloseTo(0.5, 9)
    expect(effectsAt(10_000).lineAlpha).toBe(0)
  })

  it('três sinais correm até o centro, que respira 1 → 1,15 → 1; os nomes aparecem no P3', () => {
    const counts = Array.from({ length: 30 }, (_, k) => effectsAt(7100 + k * 80).signals.length)
    expect(Math.max(...counts)).toBe(3)
    expect(effectsAt(7000).signals).toHaveLength(0)
    expect(effectsAt(9400).signals).toHaveLength(0)
    const peak = Math.max(...Array.from({ length: 100 }, (_, k) => effectsAt(7100 + k * 24).hubScale))
    expect(peak).toBeCloseTo(TIMELINE.p3.breatheScale, 2)
    expect(effectsAt(9400).hubScale).toBe(1)
    expect(effectsAt(7000).labels).toBe(false)
    expect(effectsAt(7200).labels).toBe(true)
    expect(effectsAt(9600).labels).toBe(false)
  })

  it('o ponteiro: 9 px solto, 4 px na loja, 40% nas transformações e nada no rosto', () => {
    expect(effectsAt(500).pointerMax).toBe(POINTER.pushPx)
    expect(effectsAt(2500).pointerMax).toBeCloseTo(POINTER.pushPx * POINTER.morphStrength, 9)
    expect(effectsAt(4500).pointerMax).toBe(POINTER.storefrontMaxPx)
    expect(effectsAt(8000).pointerMax).toBe(POINTER.pushPx)
    expect(effectsAt(10_000).pointerMax).toBeLessThan(POINTER.pushPx * POINTER.morphStrength)
    expect(effectsAt(11_500).pointerMax).toBe(0)
  })

  it('o flutuar some no rosto (a troca para o SVG é exata)', () => {
    expect(effectsAt(500).drift).toEqual([3, 3])
    expect(effectsAt(2500).drift[0]).toBe(3)
    expect(effectsAt(10_000).drift[1]).toBe(0)
    expect(effectsAt(12_000).drift).toEqual([0, 0])
  })

  it('a pulada apaga as ligações, os sinais e o ponteiro', () => {
    const before = effectsAt(8000)
    const mid = jumpEffects(before, 0.25)
    expect(mid.lineAlpha).toBeCloseTo(0.5, 9)
    expect(mid.signals).toEqual([])
    expect(mid.pointerMax).toBe(0)
    expect(mid.labels).toBe(false)
    expect(jumpEffects(before, 1).lineAlpha).toBe(0)
    expect(mid.drift[1]).toBe(0)
  })

  it('cada sinal sai de um satélite com nome e chega no centro, acendendo e apagando', () => {
    for (const from of F3_NEXO.signalFrom) {
      const sat = F3_NEXO.satellites[from]
      expect(sat.label).toBeTruthy()
      const start = signalState({ from, t: 0 })
      const end = signalState({ from, t: 1 })
      expect(Math.hypot(start.x - sat.x, start.y - sat.y)).toBeLessThan(sat.r + 2)
      expect(Math.hypot(end.x - 60, end.y - 60)).toBeLessThan(F3_NEXO.hub.r + 2)
      expect(start.alpha).toBe(0)
      expect(signalState({ from, t: 0.5 }).alpha).toBe(1)
      expect(start.green).toBe(sat.cls === 'green' ? 1 : 0)
    }
  })
})
