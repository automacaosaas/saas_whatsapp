import { afterEach, describe, expect, it } from 'vitest'
import { SEED } from '../hero/config'
import type { StepId } from '../hero/config'
import { createCore } from './core'
import type { Env, FrameState, Renderer } from './core'
import { F1 } from './formations'
import { O, STRIDE } from './plan'
import type { Plan } from './plan'
import { FACE_AT } from './timeline'

// O miolo dos motores sem GPU: um desenhista falso e um relógio na mão (cada `frame()` é um quadro de 16 ms).

class FakeRenderer implements Renderer {
  readonly kind = 'webgl' as const
  plans: Plan[] = []
  frames: FrameState[] = []
  destroyed = false
  lost: (() => void) | null = null
  size = { w: 0, h: 0, dpr: 0 }
  prepare() {
    return Promise.resolve()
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
  }
  onLost(cb: () => void) {
    this.lost = cb
  }
}

function manualEnv() {
  let queue: ((t: number) => void)[] = []
  let now = 1000
  const env: Env = {
    now: () => now,
    raf: (cb) => {
      queue.push(cb)
      return queue.length
    },
    caf: () => {
      queue = []
    },
  }
  return {
    env,
    pending: () => queue.length,
    frame(ms = 16) {
      now += ms
      const run = queue
      queue = []
      for (const cb of run) cb(now)
    },
    run(ms: number, step = 16) {
      for (let t = 0; t < ms; t += step) this.frame(step)
    },
  }
}

function setup(count = 300) {
  const canvas = document.createElement('canvas')
  const parent = document.createElement('div')
  parent.append(canvas)
  document.body.append(parent)
  Object.defineProperty(canvas, 'clientWidth', { value: 560 })
  Object.defineProperty(canvas, 'clientHeight', { value: 520 })
  const renderer = new FakeRenderer()
  const clock = manualEnv()
  const engine = createCore(canvas, renderer, { count, dpr: 2, seed: SEED }, clock.env)
  const steps: StepId[] = []
  const morphs: string[] = []
  let done = 0
  engine.onStep((s) => steps.push(s))
  engine.onMorph((to, from) => morphs.push(`${from}>${to}`))
  engine.onDone(() => {
    done += 1
  })
  return { canvas, renderer, clock, engine, steps, morphs, done: () => done }
}

const flush = () => new Promise((resolve) => setTimeout(resolve, 0))

afterEach(() => {
  document.body.innerHTML = ''
})

describe('o motor (miolo comum)', () => {
  it('toca a história inteira uma vez: passos, transformações e o fim', async () => {
    const t = setup()
    t.engine.start()
    await flush()
    expect(t.renderer.size).toEqual({ w: 560, h: 520, dpr: 2 })
    t.clock.run(FACE_AT + 600)
    expect(t.steps).toEqual(['pontos', 'empresa', 'nexo', 'rosto'])
    expect(t.morphs).toEqual(['pontos>empresa', 'empresa>nexo', 'nexo>rosto'])
    expect(t.done()).toBe(1)
    expect(t.engine.step).toBe('rosto')
    // Um plano para a F1 parada e um para cada transformação.
    expect(t.renderer.plans).toHaveLength(4)
    // Parado no rosto, o laço para sozinho.
    t.clock.run(1000)
    expect(t.clock.pending()).toBe(0)
  })

  it('cada transformação parte de onde os pontos estão (sem pulo)', async () => {
    const t = setup()
    t.engine.start()
    await flush()
    t.clock.run(1900)
    const [hold, m1] = t.renderer.plans
    // A partida do M1 é a F1 girada (0,02 rad/s por 1,8 s em volta do meio do aglomerado), ponto a ponto.
    const angle = (F1.spinRadPerS * 1800) / 1000
    for (const i of [0, 17, 123]) {
      const x = hold.data[i * STRIDE + O.toX] - F1.spinCenter.x
      const y = hold.data[i * STRIDE + O.toY] - F1.spinCenter.y
      expect(m1.data[i * STRIDE + O.fromX]).toBeCloseTo(F1.spinCenter.x + x * Math.cos(angle) - y * Math.sin(angle), 3)
      expect(m1.data[i * STRIDE + O.fromY]).toBeCloseTo(F1.spinCenter.y + x * Math.sin(angle) + y * Math.cos(angle), 3)
    }
    expect(m1.maxDelay).toBeCloseTo(450 / 1600, 9)
  })

  it('Pausar congela: nada de quadro nem de tempo; Continuar segue de onde parou', async () => {
    const t = setup()
    t.engine.start()
    await flush()
    t.clock.run(2500)
    t.engine.pause()
    const drawn = t.renderer.frames.length
    const progress = t.renderer.frames.at(-1)?.progress
    t.clock.run(5000)
    expect(t.renderer.frames.length).toBe(drawn)
    expect(t.clock.pending()).toBe(0)
    t.engine.resume()
    t.clock.frame()
    expect(t.renderer.frames.at(-1)?.progress).toBeCloseTo(progress ?? 0, 1)
    expect(t.steps).toEqual(['pontos'])
  })

  it('a pulada da rolagem vai ao rosto em 600 ms e termina', async () => {
    const t = setup()
    t.engine.start()
    await flush()
    t.clock.run(4000)
    t.engine.jumpToFace()
    expect(t.morphs.at(-1)).toBe('empresa>rosto')
    t.clock.run(300)
    expect(t.done()).toBe(0)
    t.clock.run(400)
    expect(t.done()).toBe(1)
    expect(t.steps.at(-1)).toBe('rosto')
    // Uma pulada só.
    t.engine.jumpToFace()
    expect(t.done()).toBe(1)
  })

  it('a pulada na hora (0 ms) termina sem quadro de transformação', async () => {
    const t = setup()
    t.engine.start()
    await flush()
    t.clock.run(500)
    t.engine.pause()
    t.engine.jumpToFace(0)
    expect(t.done()).toBe(1)
    const last = t.renderer.frames.at(-1)
    expect(last?.progress).toBe(1)
  })

  it('o quadro lento (mediana acima de 22 ms) apaga um ponto sim, um não na transformação seguinte', async () => {
    const t = setup(400)
    t.engine.start()
    await flush()
    t.clock.run(1500, 30)
    t.clock.run(500, 16)
    const m1 = t.renderer.plans[1]
    let off = 0
    for (let i = 0; i < m1.n; i += 1) if (m1.data[i * STRIDE + O.alphaTo] === 0) off += 1
    expect(off).toBeGreaterThanOrEqual(180)
  })

  it('perder a GPU avisa e para; destruir devolve tudo', async () => {
    const t = setup()
    let lost = 0
    t.engine.onLost(() => {
      lost += 1
    })
    t.engine.start()
    await flush()
    t.clock.run(200)
    t.renderer.lost?.()
    expect(lost).toBe(1)
    t.clock.run(200)
    const frames = t.renderer.frames.length
    t.clock.run(200)
    expect(t.renderer.frames.length).toBe(frames)
    t.engine.destroy()
    expect(t.renderer.destroyed).toBe(true)
  })

  it('o toque manda um anel que cresce e some em 500 ms', async () => {
    const t = setup()
    t.engine.start()
    await flush()
    t.clock.run(100)
    const down = new Event('pointerdown') as PointerEvent
    Object.assign(down, { clientX: 100, clientY: 120 })
    t.canvas.parentElement?.dispatchEvent(down)
    t.clock.run(160)
    const mid = t.renderer.frames.at(-1)
    expect(mid?.ring.push).toBeGreaterThan(0)
    expect(mid?.ring.radius).toBeGreaterThan(0)
    t.clock.run(600)
    expect(t.renderer.frames.at(-1)?.ring.push).toBe(0)
  })

  it('com folga (requestIdleCallback), os planos são feitos antes e saem iguais aos feitos na hora', async () => {
    // Sem folga: cada transformação faz o plano quando começa.
    const plain = setup()
    plain.engine.start()
    await flush()
    plain.clock.run(FACE_AT + 600)

    // Com folga: o boot e os planos vão para a fila; a fila roda inteira antes de cada quadro.
    const idleQueue: (() => void)[] = []
    const canvas = document.createElement('canvas')
    document.body.append(canvas)
    Object.defineProperty(canvas, 'clientWidth', { value: 560 })
    Object.defineProperty(canvas, 'clientHeight', { value: 520 })
    const renderer = new FakeRenderer()
    const clock = manualEnv()
    let jobs = 0
    const env: Env = {
      ...clock.env,
      idle: (cb) => {
        idleQueue.push(cb)
        return () => undefined
      },
    }
    const engine = createCore(canvas, renderer, { count: 300, dpr: 2, seed: SEED }, env)
    const drain = () => {
      while (idleQueue.length) {
        jobs += 1
        idleQueue.shift()?.()
      }
    }
    engine.start()
    // Nada de pontos nem de quadros antes da folga do boot.
    expect(renderer.plans).toHaveLength(0)
    drain()
    await flush()
    drain()
    // Os alvos e os planos das três transformações: três passos cada, além do boot.
    expect(jobs).toBe(1 + 9)
    for (let t = 0; t < FACE_AT + 600; t += 16) {
      drain()
      clock.frame(16)
    }
    expect(renderer.plans).toHaveLength(plain.renderer.plans.length)
    renderer.plans.forEach((plan, i) => {
      expect(Array.from(plan.data)).toEqual(Array.from(plain.renderer.plans[i].data))
    })
    engine.destroy()
  })
})
