import { describe, expect, it } from 'vitest'
import { MOTION } from '../brand'
import { CUES, PARTICLES, STORY, TIMELINE } from '../hero/config'
import { HERO_CARDS } from '../hero/system'
import { EASE_ITERATIONS, driftRamp, easeMorph, glyphMix, particleProgress, twinkle } from './motion'
import { DRAW_UNTIL, LANDING_GAP, MORPH_DELAY, clamp01, cuesBetween, landingWindow, morphProgress } from './timeline'

// A linha do tempo da história (spec v2, 1.4) e as peças da conta do movimento.

describe('a linha do tempo', () => {
  it('os números da spec: céu até 600, transformação até 2.200, cartões de 2.000 a 3.260, troca até 2.600, fim em 3.400', () => {
    expect(TIMELINE.canvasFadeIn).toBe(300)
    expect(TIMELINE.posterHideAt).toBe(350)
    expect(TIMELINE.ceu).toEqual([0, 600])
    expect(TIMELINE.morph).toMatchObject({ from: 600, to: 2200, maxDelay: 300, arc: 0.12 })
    expect(TIMELINE.cards).toMatchObject({ at: [2000, 2140, 2280, 2420, 2560], ms: 700, behindDeg: 26, scaleFrom: 0.9 })
    expect(TIMELINE.crossfade).toEqual([2200, 2600])
    expect(TIMELINE.glowMs).toBe(600)
    expect(TIMELINE.stop).toBe(3400)
    expect(TIMELINE.deadline).toBe(3600)
    expect(TIMELINE.glintMs).toBe(900)
  })

  it('a história se resolve sozinha em menos de 5 s, e o prazo cabe nos 3,7 s da aceitação', () => {
    expect(TIMELINE.stop).toBeLessThan(5000)
    expect(TIMELINE.deadline).toBeGreaterThan(TIMELINE.stop)
    expect(TIMELINE.deadline).toBeLessThanOrEqual(3700)
    // O último cartão termina de pousar antes do fim.
    expect(landingWindow(HERO_CARDS.length - 1)[1]).toBeLessThanOrEqual(TIMELINE.stop)
    // Sem o motor, o CSS mostra o sistema depois (6 s): nunca antes do fim da história.
    expect(STORY.failSafeMs).toBeGreaterThan(TIMELINE.deadline)
  })

  it('um cartão pousa a cada 140 ms, na ordem da lista (o CSS usa o mesmo intervalo)', () => {
    expect(TIMELINE.cards.at).toHaveLength(HERO_CARDS.length)
    expect(LANDING_GAP).toBe(140)
    TIMELINE.cards.at.forEach((at, i) => {
      expect(at).toBe(TIMELINE.cards.at[0] + i * LANDING_GAP)
      expect(landingWindow(i)).toEqual([at, at + 700])
    })
    expect(landingWindow(99)).toEqual(landingWindow(HERO_CARDS.length - 1))
  })

  it('a transformação anda de 600 a 2.200 ms; o atraso máximo é 300 ms dela', () => {
    expect(morphProgress(0)).toBe(0)
    expect(morphProgress(600)).toBe(0)
    expect(morphProgress(1400)).toBeCloseTo(0.5, 6)
    expect(morphProgress(2200)).toBe(1)
    expect(morphProgress(9000)).toBe(1)
    expect(MORPH_DELAY).toBeCloseTo(0.1875, 6)
    expect(DRAW_UNTIL).toBe(2600)
    expect(clamp01(-1)).toBe(0)
    expect(clamp01(2)).toBe(1)
  })

  it('as deixas, na ordem: sky, poster, cards, crossfade e done', () => {
    expect(CUES.map((c) => c.id)).toEqual(['sky', 'poster', 'cards', 'crossfade', 'done'])
    expect(CUES.map((c) => c.at)).toEqual([0, 350, 2000, 2200, 3400])
    expect(cuesBetween(-1, 0)).toEqual(['sky'])
    expect(cuesBetween(0, 349)).toEqual([])
    expect(cuesBetween(0, 350)).toEqual(['poster'])
    expect(cuesBetween(350, 2300)).toEqual(['cards', 'crossfade'])
    expect(cuesBetween(-1, Number.POSITIVE_INFINITY)).toEqual(['sky', 'poster', 'cards', 'crossfade', 'done'])
    expect(cuesBetween(3400, 9999)).toEqual([])
  })
})

describe('as peças do movimento', () => {
  it('a curva é a das transformações, cubic-bezier(.65, 0, .35, 1): pontas, meio e simetria', () => {
    expect(MOTION.morph).toEqual([0.65, 0, 0.35, 1])
    expect(EASE_ITERATIONS).toBe(6)
    expect(easeMorph(-1)).toBe(0)
    expect(easeMorph(0)).toBe(0)
    expect(easeMorph(1)).toBe(1)
    expect(easeMorph(2)).toBe(1)
    expect(easeMorph(0.5)).toBeCloseTo(0.5, 4)
    let last = 0
    for (let x = 0; x <= 1.0001; x += 0.05) {
      const y = easeMorph(x)
      expect(y).toBeGreaterThanOrEqual(last - 1e-9)
      expect(y + easeMorph(1 - x)).toBeCloseTo(1, 3)
      last = y
    }
    // Sai devagar e chega devagar.
    expect(easeMorph(0.2)).toBeLessThan(0.1)
    expect(easeMorph(0.8)).toBeGreaterThan(0.9)
  })

  it('o progresso próprio começa no atraso da partícula', () => {
    expect(particleProgress(0.1, 0.1875, 0.8125)).toBe(0)
    expect(particleProgress(0.1875, 0.1875, 0.8125)).toBe(0)
    expect(particleProgress(1, 0.1875, 0.8125)).toBe(1)
    expect(particleProgress(0.5, 0, 1)).toBe(0.5)
    expect(particleProgress(0.5, 0.6, 0)).toBe(0)
    expect(particleProgress(0.7, 0.6, 0)).toBe(1)
  })

  it('o dígito cai de 1 a 0 nos primeiros 40% do caminho', () => {
    expect(PARTICLES.glyphFadeUntil).toBe(0.4)
    expect(glyphMix(0)).toBe(1)
    expect(glyphMix(0.1)).toBeCloseTo(0.75, 6)
    expect(glyphMix(0.4)).toBeCloseTo(0, 6)
    expect(glyphMix(0.41)).toBe(0)
    expect(glyphMix(1)).toBe(0)
    expect(glyphMix(-0.2)).toBe(1)
  })

  it('o flutuar só começa depois que o cartaz saiu', () => {
    expect(PARTICLES.driftRampS[0]).toBeGreaterThanOrEqual(TIMELINE.posterHideAt / 1000)
    expect(driftRamp(0)).toBe(0)
    expect(driftRamp(PARTICLES.driftRampS[0])).toBe(0)
    expect(driftRamp(PARTICLES.driftRampS[1])).toBe(1)
    expect(driftRamp(3)).toBe(1)
  })

  it('o brilho fica entre 80% e 100%, e é 100% no instante 0 (igual ao cartaz)', () => {
    for (const seed of [0, 0.13, 0.5, 0.97]) {
      expect(twinkle(seed, 0)).toBe(1)
      for (let t = 0; t < 3; t += 0.07) {
        expect(twinkle(seed, t)).toBeGreaterThanOrEqual(0.8 - 1e-9)
        expect(twinkle(seed, t)).toBeLessThanOrEqual(1 + 1e-9)
      }
    }
  })
})
