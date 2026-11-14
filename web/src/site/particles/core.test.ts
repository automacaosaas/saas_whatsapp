import { afterEach, describe, expect, it } from 'vitest'
import { SEED, TIMELINE } from '../hero/config'
import type { CueId } from '../hero/config'
import { BOOT_DEADLINE_MS, createCore } from './core'
import type { Env, FrameState, Renderer } from './core'
import type { EngineOptions } from './engine'
import type { Plan } from './plan'

// O miolo dos motores sem GPU: um desenhista falso e um relógio na mão. O tempo é o de parede: `advance(ms)` anda o
// relógio (e solta os temporizadores vencidos); `frame()` roda os quadros pedidos, no instante em que o relógio está.

class FakeRenderer implements Renderer {
  readonly kind = 'webgl' as const
  plans: Plan[] = []
  frames: FrameState[] = []
  destroyed = false
  destroyCalls = 0
  lost: (() => void) | null = null
  size = { w: 0, h: 0, dpr: 0 }
  ready: Promise<void> = Promise.resolve()
  prepare() {
    return this.ready
  }
  resize(w: number, h: number, dpr: number) {
    this.size = { w, h, dpr }
  }
  upload(plan: Plan) {
    this.plans.push(plan)
  }
  draw(frame: FrameState) {
    this.frames.push(frame)
  }
  destroy() {
    this.destroyed = true
    this.destroyCalls += 1
  }
  onLost(cb: () => void) {
    this.lost = cb
  }
}

function manualEnv() {
  let frames: ((t: number) => void)[] = []
  let timers: { id: number; at: number; cb: () => void }[] = []
  let now = 1000
  let ids = 0
  const env: Env = {
    now: () => now,
    raf: (cb) => {
      frames.push(cb)
      return frames.length
    },
    caf: () => {
      frames = []
    },
    setTimer: (cb, ms) => {
      ids += 1
      timers.push({ id: ids, at: now + ms, cb })
      return ids
    },
    clearTimer: (id) => {
      timers = timers.filter((t) => t.id !== id)
    },
  }
  return {
    env,
    pendingFrames: () => frames.length,
    pendingTimers: () => timers.length,
    /** Anda o relógio; os temporizadores vencidos disparam na ordem. Os quadros NÃO rodam sozinhos. */
    advance(ms: number) {
      const until = now + ms
      for (;;) {
        const next = timers.filter((t) => t.at <= until).sort((a, b) => a.at - b.at)[0]
        if (!next) break
        timers = timers.filter((t) => t !== next)
        now = next.at
        next.cb()
      }
      now = until
    },
    /** Roda os quadros pedidos (um por pedido). */
    frame() {
      const run = frames
      frames = []
      for (const cb of run) cb(now)
    },
    /** `ms` de história com um quadro a cada `step` ms. */
    run(ms: number, step = 16) {
      for (let t = 0; t < ms; t += step) {
        this.advance(Math.min(step, ms - t))
        this.frame()
      }
    },
  }
}

function setup(options: Partial<EngineOptions> = {}, width = 1440) {
  const canvas = document.createElement('canvas')
  document.body.append(canvas)
  Object.defineProperty(canvas, 'clientWidth', { value: width, configurable: true })
  Object.defineProperty(canvas, 'clientHeight', { value: Math.round((width * 460) / 1440), configurable: true })
  const renderer = new FakeRenderer()
  const clock = manualEnv()
  const engine = createCore(canvas, renderer, { count: 300, dpr: 2, seed: SEED, size: 'desktop', ...options }, clock.env)
  const cues: CueId[] = []
  const at: number[] = []
  engine.onCue((cue) => {
    cues.push(cue)
    at.push(Math.round(engine.elapsed))
  })
  let lost = 0
  engine.onLost(() => {
    lost += 1
  })
  /** Liga e deixa o desenho ficar pronto (a promessa do `prepare`), sem rodar quadro nenhum. */
  const boot = async () => {
    engine.start()
    await Promise.resolve()
    await Promise.resolve()
  }
  return { canvas, renderer, clock, engine, cues, at, boot, lostCount: () => lost }
}

afterEach(() => {
  document.body.innerHTML = ''
})

describe('o motor: começo', () => {
  it('faz o plano uma vez, com o tamanho do palco, e só desenha depois de pronto', async () => {
    const { renderer, clock, engine, boot } = setup()
    expect(engine.kind).toBe('webgl')
    expect(renderer.plans).toHaveLength(0)
    await boot()
    expect(renderer.plans).toHaveLength(1)
    expect(renderer.plans[0].n).toBe(300)
    expect(renderer.size).toEqual({ w: 1440, h: 460, dpr: 2 })
    expect(renderer.frames).toHaveLength(0)
    clock.frame()
    expect(renderer.frames).toHaveLength(1)
    expect(renderer.frames[0]).toMatchObject({ progress: 0, timeS: 0, scale: 1, width: 1440, height: 460, dpr: 2 })
  })

  it('a escala é a largura do palco ÷ a largura de referência', async () => {
    const { renderer, clock, boot } = setup({}, 1280)
    await boot()
    clock.frame()
    expect(renderer.frames[0].scale).toBeCloseTo(1280 / 1440, 6)
  })

  it('aparelho fraco: metade das partículas, uma sim, uma não', async () => {
    const { renderer, boot } = setup({ count: 150, stride: 2 })
    await boot()
    expect(renderer.plans[0].n).toBe(150)
  })

  it('o relógio começa no primeiro quadro desenhado, e a primeira deixa é `sky`', async () => {
    const { clock, engine, cues, boot } = setup()
    await boot()
    // O desenho demorou 400 ms para ficar pronto: isso não entra na história.
    clock.advance(400)
    expect(engine.elapsed).toBe(0)
    expect(cues).toEqual([])
    clock.frame()
    expect(cues).toEqual(['sky'])
    expect(engine.elapsed).toBe(0)
    clock.advance(100)
    expect(engine.elapsed).toBe(100)
  })
})

describe('o motor: a história', () => {
  it('solta as deixas na ordem e na hora, e para em 3,4 s', async () => {
    const { renderer, clock, cues, at, boot } = setup()
    await boot()
    clock.frame()
    clock.run(3500)
    expect(cues).toEqual(['sky', 'poster', 'cards', 'crossfade', 'done'])
    expect(at[0]).toBe(0)
    expect(at[1]).toBeGreaterThanOrEqual(350)
    expect(at[1]).toBeLessThan(350 + 17)
    expect(at[2]).toBeGreaterThanOrEqual(2000)
    expect(at[2]).toBeLessThan(2000 + 17)
    expect(at[3]).toBeGreaterThanOrEqual(2200)
    expect(at[4]).toBeGreaterThanOrEqual(TIMELINE.stop)
    expect(at[4]).toBeLessThan(TIMELINE.stop + 17)
    // Parou: nenhum quadro pedido, nenhum temporizador pendurado.
    expect(clock.pendingFrames()).toBe(0)
    expect(clock.pendingTimers()).toBe(0)
    const drawn = renderer.frames.length
    clock.run(500)
    expect(renderer.frames).toHaveLength(drawn)
  })

  it('a transformação vai de 0 a 1 entre 600 e 2.200 ms; depois da troca para o SVG nada mais é desenhado', async () => {
    const { renderer, clock, boot } = setup()
    await boot()
    clock.frame()
    clock.run(3500)
    const frames = renderer.frames
    expect(frames.every((f, i) => i === 0 || f.progress >= frames[i - 1].progress)).toBe(true)
    expect(frames.filter((f) => f.timeS <= 0.6).every((f) => f.progress === 0)).toBe(true)
    expect(frames.find((f) => f.timeS >= 2.2)?.progress).toBe(1)
    expect(Math.max(...frames.map((f) => f.timeS))).toBeLessThan(TIMELINE.crossfade[1] / 1000)
  })

  it('o desenhista é desligado logo depois do último quadro (2,6 s), com a GPU acordada; a deixa `done` vem depois', async () => {
    const { renderer, clock, engine, cues, boot } = setup()
    await boot()
    clock.frame()
    clock.run(TIMELINE.crossfade[1] - 20)
    expect(renderer.destroyed).toBe(false)
    clock.run(60)
    expect(renderer.destroyed).toBe(true)
    expect(cues).toEqual(['sky', 'poster', 'cards', 'crossfade'])
    const drawn = renderer.frames.length
    clock.run(1000)
    expect(cues.at(-1)).toBe('done')
    expect(renderer.frames).toHaveLength(drawn)
    // Quem usa ainda chama `destroy` no fim: o desenhista não é desligado duas vezes.
    engine.destroy()
    expect(renderer.destroyCalls).toBe(1)
  })

  it('o relógio é o de parede: um quadro que demora não estica a história', async () => {
    const { renderer, clock, cues, boot } = setup()
    await boot()
    clock.frame()
    // Um engasgo de 1,4 s: o quadro seguinte já está no meio da transformação.
    clock.advance(1400)
    clock.frame()
    expect(renderer.frames.at(-1)?.timeS).toBeCloseTo(1.4, 3)
    expect(renderer.frames.at(-1)?.progress).toBeCloseTo(0.5, 3)
    expect(cues).toEqual(['sky', 'poster'])
    // Dois quadros por segundo: mesmo assim termina no tempo.
    clock.run(2100, 500)
    expect(cues).toEqual(['sky', 'poster', 'cards', 'crossfade', 'done'])
  })

  it('pausado, o relógio para; ao voltar, continua de onde estava', async () => {
    const { clock, engine, cues, boot } = setup()
    await boot()
    clock.frame()
    clock.run(1000)
    engine.pause()
    expect(clock.pendingFrames()).toBe(0)
    expect(clock.pendingTimers()).toBe(0)
    const stopped = engine.elapsed
    clock.advance(60_000)
    clock.frame()
    expect(engine.elapsed).toBe(stopped)
    expect(cues).toEqual(['sky', 'poster'])
    engine.resume()
    clock.run(900)
    expect(engine.elapsed).toBeCloseTo(stopped + 900, 0)
    clock.run(1600)
    expect(cues).toEqual(['sky', 'poster', 'cards', 'crossfade', 'done'])
  })
})

describe('o motor: o prazo', () => {
  it('sem quadros, a história termina sozinha no fim dela (3,4 s de tempo visível), dentro do prazo de 3,6 s, com as deixas na ordem', async () => {
    const { clock, cues, at, boot } = setup()
    await boot()
    clock.frame()
    // A aba continua à vista, mas os quadros pararam de chegar.
    clock.advance(TIMELINE.stop - 1)
    expect(cues).toEqual(['sky'])
    clock.advance(1)
    expect(cues).toEqual(['sky', 'poster', 'cards', 'crossfade', 'done'])
    expect(at.at(-1)).toBe(TIMELINE.stop)
    expect(at.at(-1)).toBeLessThanOrEqual(TIMELINE.deadline)
    expect(clock.pendingFrames()).toBe(0)
    expect(clock.pendingTimers()).toBe(0)
  })

  it('com poucos quadros (um a cada 700 ms) o fim também não espera o quadro seguinte', async () => {
    const { clock, cues, engine, boot } = setup()
    await boot()
    clock.frame()
    for (let i = 0; i < 4; i += 1) {
      clock.advance(700)
      clock.frame()
    }
    expect(cues).toEqual(['sky', 'poster', 'cards', 'crossfade'])
    clock.advance(TIMELINE.stop - 2800)
    expect(cues.at(-1)).toBe('done')
    expect(engine.elapsed).toBeLessThanOrEqual(TIMELINE.deadline)
  })

  it('o fim só conta o tempo visível: uma pausa o empurra', async () => {
    const { clock, engine, cues, boot } = setup()
    await boot()
    clock.frame()
    clock.advance(2000)
    engine.pause()
    clock.advance(10_000)
    expect(cues).toEqual(['sky'])
    engine.resume()
    clock.advance(TIMELINE.stop - 2000 - 1)
    expect(cues).toEqual(['sky'])
    clock.advance(1)
    expect(cues.at(-1)).toBe('done')
  })

  it('se o desenho nunca fica pronto, em 1,5 s a história pula para o fim', async () => {
    const { renderer, clock, engine, cues } = setup()
    renderer.ready = new Promise<void>(() => undefined)
    engine.start()
    await Promise.resolve()
    clock.advance(BOOT_DEADLINE_MS - 1)
    expect(cues).toEqual([])
    clock.advance(1)
    expect(cues).toEqual(['sky', 'poster', 'cards', 'crossfade', 'done'])
  })
})

describe('o motor: pular, perder e desligar', () => {
  it('`finish` solta as deixas que faltam, na ordem, uma vez só', async () => {
    const { clock, engine, cues, boot } = setup()
    await boot()
    clock.frame()
    clock.run(500)
    engine.finish()
    expect(cues).toEqual(['sky', 'poster', 'cards', 'crossfade', 'done'])
    engine.finish()
    clock.run(4000)
    expect(cues).toHaveLength(5)
    expect(clock.pendingFrames()).toBe(0)
    expect(clock.pendingTimers()).toBe(0)
  })

  it('`finish` também vale pausado e antes do primeiro quadro', async () => {
    const paused = setup()
    await paused.boot()
    paused.clock.frame()
    paused.engine.pause()
    paused.engine.finish()
    expect(paused.cues.at(-1)).toBe('done')

    const early = setup()
    await early.boot()
    early.engine.finish()
    expect(early.cues).toEqual(['sky', 'poster', 'cards', 'crossfade', 'done'])
  })

  it('destruir dentro da deixa `done` é seguro, e devolve o desenhista', async () => {
    const { renderer, clock, engine, boot } = setup()
    const seen: CueId[] = []
    engine.onCue((cue) => {
      seen.push(cue)
      if (cue === 'done') engine.destroy()
    })
    await boot()
    clock.frame()
    clock.run(3600)
    expect(seen.at(-1)).toBe('done')
    expect(renderer.destroyed).toBe(true)
    expect(clock.pendingFrames()).toBe(0)
    expect(clock.pendingTimers()).toBe(0)
  })

  it('destruído no meio: nenhuma deixa a mais, nenhum quadro a mais', async () => {
    const { renderer, clock, engine, cues, boot } = setup()
    await boot()
    clock.frame()
    clock.run(800)
    engine.destroy()
    const drawn = renderer.frames.length
    clock.run(5000)
    engine.finish()
    engine.resume()
    expect(cues).toEqual(['sky', 'poster'])
    expect(renderer.frames).toHaveLength(drawn)
    expect(renderer.destroyed).toBe(true)
  })

  it('a GPU caiu: avisa quem ouve e para de desenhar', async () => {
    const { renderer, clock, cues, boot, lostCount } = setup()
    await boot()
    clock.frame()
    clock.run(300)
    renderer.lost?.()
    expect(lostCount()).toBe(1)
    const drawn = renderer.frames.length
    clock.run(5000)
    expect(renderer.frames).toHaveLength(drawn)
    expect(cues).toEqual(['sky'])
    expect(clock.pendingTimers()).toBe(0)
  })

  it('se o desenho falha ao ficar pronto, também avisa a perda', async () => {
    const { renderer, engine, lostCount } = setup()
    renderer.ready = Promise.reject(new Error('shaders'))
    engine.start()
    await Promise.resolve()
    await Promise.resolve()
    await Promise.resolve()
    expect(lostCount()).toBe(1)
  })

  it('ligar duas vezes não recomeça', async () => {
    const { renderer, clock, engine, boot } = setup()
    await boot()
    clock.frame()
    engine.start()
    await Promise.resolve()
    expect(renderer.plans).toHaveLength(1)
  })
})
