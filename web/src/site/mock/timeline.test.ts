import { describe, expect, it, vi } from 'vitest'
import { createTimeline } from './timeline'
import type { SceneStep } from './timeline'
import { fakeClock } from './testClock'
import { seeded, typedCount, typedText, typingSchedule } from './typing'

type Act = 'a' | 'b' | 'c'
const STEPS: SceneStep<Act>[] = [
  { at: 100, do: 'a' },
  { at: 500, do: 'b' },
  { at: 500, do: 'c' },
]

describe('createTimeline', () => {
  it('dispara cada passo na hora, na ordem do roteiro, e termina', () => {
    const clock = fakeClock()
    const seen: string[] = []
    const done = vi.fn()
    const t = createTimeline(STEPS, (s) => seen.push(s.do), { clock, onDone: done })
    t.play()
    clock.advance(90)
    expect(seen).toEqual([])
    clock.advance(20)
    expect(seen).toEqual(['a'])
    expect(t.playing).toBe(true)
    clock.advance(400)
    expect(seen).toEqual(['a', 'b', 'c'])
    expect(t.done).toBe(true)
    expect(t.playing).toBe(false)
    expect(done).toHaveBeenCalledTimes(1)
    expect(clock.pending).toBe(0)
  })

  it('ordena por hora sem perder a ordem de quem empata', () => {
    const seen: string[] = []
    const t = createTimeline([{ at: 300, do: 'c' }, { at: 0, do: 'a' }, { at: 300, do: 'b' }], (s) => seen.push(s.do), {
      clock: fakeClock(),
    })
    t.finish()
    expect(seen).toEqual(['a', 'c', 'b'])
  })

  it('pausa e continua de onde parou', () => {
    const clock = fakeClock()
    const seen: string[] = []
    const t = createTimeline(STEPS, (s) => seen.push(s.do), { clock })
    t.play()
    clock.advance(200)
    t.pause()
    const at = t.elapsed
    clock.advance(5000)
    expect(seen).toEqual(['a'])
    expect(t.elapsed).toBe(at)
    t.play()
    clock.advance(320)
    expect(seen).toEqual(['a', 'b', 'c'])
  })

  it('reset volta ao começo sem tocar; finish aplica o que falta de uma vez', () => {
    const clock = fakeClock()
    const seen: string[] = []
    const tick = vi.fn()
    const t = createTimeline(STEPS, (s) => seen.push(s.do), { clock, onTick: tick })
    t.play()
    clock.advance(150)
    t.reset()
    expect(t.fired).toBe(0)
    expect(t.elapsed).toBe(0)
    expect(t.playing).toBe(false)
    clock.advance(1000)
    expect(seen).toEqual(['a'])
    t.finish()
    expect(seen).toEqual(['a', 'a', 'b', 'c'])
    expect(t.done).toBe(true)
    expect(tick).toHaveBeenLastCalledWith(500)
    // Terminada, tocar não faz nada.
    t.play()
    expect(clock.pending).toBe(0)
  })

  it('o tempo que as peças contínuas recebem nunca passa do fim', () => {
    const clock = fakeClock()
    const ticks: number[] = []
    const t = createTimeline(STEPS, () => undefined, { clock, onTick: (e) => ticks.push(e) })
    t.play()
    clock.advance(800)
    expect(Math.max(...ticks)).toBe(500)
  })
})

describe('a digitação com semente', () => {
  const text = 'me lembra de pagar a conta de luz dia 20 às 10h, por favor.'

  it('é igual toda vez (sem Math.random) e cresce a cada letra', () => {
    const a = typingSchedule(text, 7)
    expect(typingSchedule(text, 7)).toEqual(a)
    expect(a).toHaveLength(Array.from(text).length)
    for (let i = 1; i < a.length; i++) expect(a[i]).toBeGreaterThan(a[i - 1])
    expect(typingSchedule(text, 8)).not.toEqual(a)
  })

  it('32 ms ± 12 por letra e uma pausa de 120 ms depois da pontuação', () => {
    const plain = typingSchedule('abcdefghij', 3)
    const gaps = plain.map((t, i) => t - (plain[i - 1] ?? 0))
    for (const gap of gaps) {
      expect(gap).toBeGreaterThanOrEqual(19)
      expect(gap).toBeLessThanOrEqual(45)
    }
    const paused = typingSchedule('a,b', 3, { jitterMs: 0 })
    expect(paused).toEqual([32, 64, 216])
  })

  it('acelera por igual para caber no tempo do roteiro', () => {
    const fit = typingSchedule(text, 7, { maxMs: 1000 })
    expect(fit[fit.length - 1]).toBeLessThanOrEqual(1000)
    const free = typingSchedule('oi', 7, { maxMs: 1000 })
    expect(free).toEqual(typingSchedule('oi', 7))
  })

  it('quantas letras já apareceram, e o texto até ali (sem partir emoji)', () => {
    const s = typingSchedule('oi 👋', 1, { jitterMs: 0 })
    expect(typedCount(s, 0)).toBe(0)
    expect(typedCount(s, 32)).toBe(1)
    expect(typedCount(s, 10_000)).toBe(4)
    expect(typedText('oi 👋', 4)).toBe('oi 👋')
    expect(typedText('oi 👋', 3)).toBe('oi ')
  })

  it('o gerador com semente fica entre 0 e 1', () => {
    const next = seeded(42)
    for (let i = 0; i < 100; i++) {
      const v = next()
      expect(v).toBeGreaterThanOrEqual(0)
      expect(v).toBeLessThan(1)
    }
  })
})
