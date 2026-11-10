import { renderToString } from 'react-dom/server'
import { createElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { RobotController, RobotControllerOptions } from '../../components/robot/robotController'
import { fill } from '../brand'
import type { EnhanceContext } from '../enhance/types'
import type { EngineOptions, ParticleEngine } from '../particles/engine'
import { HeroStage } from './HeroStage'
import { INTRO_SEEN_KEY, PARTICLES, TIMELINE } from './config'
import { GREETING } from './phrases'
import type { StepId } from './config'
import { compactCaption, deviceProfile, enhanceHero, introSeen, scrolledPast } from './heroClient'

// O realce do herói no jsdom: o motor e o robô são falsos (o motor de verdade precisa de GPU; o robô tem os testes
// dele). Confere o roteiro: o que aparece, quando, e o que volta ao estado do servidor.

const GREET = fill(GREETING)
const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

class FakeEngine implements ParticleEngine {
  readonly kind = 'webgl' as const
  step: StepId = 'pontos'
  started = 0
  paused = 0
  resumed = 0
  jumps: (number | undefined)[] = []
  destroyed = 0
  private steps = new Set<(s: StepId) => void>()
  private morphs = new Set<(to: StepId, from: StepId) => void>()
  private dones = new Set<() => void>()
  private losts = new Set<() => void>()
  start() {
    this.started += 1
  }
  pause() {
    this.paused += 1
  }
  resume() {
    this.resumed += 1
  }
  jumpToFace(ms?: number) {
    this.jumps.push(ms)
  }
  onStep(cb: (s: StepId) => void) {
    this.steps.add(cb)
    return () => this.steps.delete(cb)
  }
  onMorph(cb: (to: StepId, from: StepId) => void) {
    this.morphs.add(cb)
    return () => this.morphs.delete(cb)
  }
  onDone(cb: () => void) {
    this.dones.add(cb)
    return () => this.dones.delete(cb)
  }
  onLost(cb: () => void) {
    this.losts.add(cb)
    return () => this.losts.delete(cb)
  }
  destroy() {
    this.destroyed += 1
  }
  emitStep(s: StepId) {
    this.step = s
    for (const cb of this.steps) cb(s)
  }
  emitMorph(to: StepId) {
    for (const cb of this.morphs) cb(to, this.step)
  }
  emitDone() {
    for (const cb of this.dones) cb()
  }
  emitLost() {
    for (const cb of this.losts) cb()
  }
}

function fakeRobot() {
  const calls: string[] = []
  const created: RobotControllerOptions[] = []
  const make = (_svg: SVGSVGElement, options: RobotControllerOptions): RobotController => {
    created.push(options)
    return {
      state: 'idle',
      setState: (s) => calls.push(`state:${s}`),
      lookAt: () => calls.push('lookAt'),
      lookAtElement: () => calls.push('lookAtElement'),
      glance: () => calls.push('glance'),
      blink: () => calls.push('blink'),
      wink: () => calls.push('wink'),
      attention: () => calls.push('attention'),
      pulse: () => calls.push('pulse'),
      setLevel: () => calls.push('level'),
      speak: (text, onChar) => {
        calls.push(`speak:${text}`)
        onChar?.(text.slice(0, 3))
        onChar?.(text)
        return Promise.resolve()
      },
      destroy: () => calls.push('destroy'),
    }
  }
  return { make, calls, created }
}

function memoryStorage(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial))
  return {
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => {
      data.set(k, v)
    },
    data,
  }
}

function mount() {
  const host = document.createElement('section')
  host.innerHTML = `<a href="/criar-conta" data-handoff="criar-conta">Criar conta grátis</a>${renderToString(createElement(HeroStage))}`
  document.body.append(host)
  const root = host.querySelector<HTMLElement>('[data-enhance="hero"]')
  if (!root) throw new Error('sem palco')
  const draw = root.querySelector<HTMLElement>('[data-hero="draw"]')
  // O jsdom não mede nada: o palco "está à vista".
  draw!.getBoundingClientRect = () => ({ top: 100, bottom: 620, left: 0, right: 560, height: 520, width: 560, x: 0, y: 100, toJSON: () => ({}) })
  const $ = <T extends Element>(sel: string) => root.querySelector<T>(sel)
  return {
    root,
    faceButton: $<HTMLButtonElement>('[data-hero="facebtn"]')!,
    pause: $<HTMLButtonElement>('[data-control="pause"]')!,
    replay: $<HTMLButtonElement>('[data-control="replay"]')!,
    controls: $<HTMLElement>('[data-hero="controls"]')!,
    bubble: $<HTMLElement>('[data-hero="bubble"]')!,
    live: $<HTMLElement>('[data-bubble="live"]')!,
    typed: $<HTMLElement>('[data-bubble="typed"]')!,
    compact: $<HTMLElement>('[data-hero="caption-compact"]')!,
    active: () => Array.from(root.querySelectorAll<HTMLElement>('[data-step][data-active="true"]')).map((el) => el.dataset.step),
  }
}

const settle = async (ms = 0) => {
  await vi.advanceTimersByTimeAsync(ms)
}

beforeEach(() => {
  vi.useFakeTimers()
})

afterEach(() => {
  vi.useRealTimers()
  document.body.innerHTML = ''
})

describe('funções puras', () => {
  it('quantidade de pontos por tela e aparelho (seção 5.2)', () => {
    expect(deviceProfile(1280, 'high', 2)).toEqual({ count: PARTICLES.count.desktop, stride: 1, dpr: 2 })
    expect(deviceProfile(900, 'high', 3)).toEqual({ count: PARTICLES.count.tablet, stride: 1, dpr: 2 })
    expect(deviceProfile(375, 'mid', 3)).toEqual({ count: PARTICLES.count.phone, stride: 1, dpr: 2 })
    expect(deviceProfile(375, 'low', 3)).toEqual({ count: PARTICLES.count.phone / 2, stride: 2, dpr: PARTICLES.dprLow })
    expect(deviceProfile(1280, 'high', Number.NaN).dpr).toBe(1)
  })

  it('legenda curta, rolagem de 40% e segunda visita', () => {
    expect(compactCaption('empresa')).toBe('2/4 · sua empresa')
    expect(compactCaption('rosto')).toBe(`4/4 · ${fill('{nome}')}`)
    expect(scrolledPast({ top: -300, height: 700 })).toBe(true)
    expect(scrolledPast({ top: -200, height: 700 })).toBe(false)
    expect(scrolledPast({ top: 0, height: 0 })).toBe(false)
    expect(introSeen(memoryStorage({ [INTRO_SEEN_KEY]: '1' }))).toBe(true)
    expect(introSeen(memoryStorage())).toBe(false)
    expect(introSeen(null)).toBe(false)
    expect(
      introSeen({
        getItem: () => {
          throw new Error('bloqueado')
        },
      }),
    ).toBe(false)
  })
})

describe('com menos movimento', () => {
  it('o rosto parado, sem motor nem controles; as frases trocam sem digitar e o balão vira vivo no 1º toque', async () => {
    const ui = mount()
    const robot = fakeRobot()
    const loadEngine = vi.fn()
    const cleanup = enhanceHero(ui.root, REDUCED, { createRobot: robot.make, storage: memoryStorage(), loadEngine })
    expect(ui.root.dataset.phase).toBe('face')
    expect(ui.root.dataset.engine).toBe('static')
    expect(loadEngine).not.toHaveBeenCalled()
    expect(robot.created[0]).toEqual({ motion: 'reduced' })
    expect(ui.faceButton.hidden).toBe(false)
    expect(ui.controls.hidden).toBe(true)
    expect(ui.typed.textContent).toBe(GREET)
    expect(ui.live.getAttribute('aria-live')).toBeNull()
    expect(ui.bubble.classList.contains('invisible')).toBe(false)

    ui.faceButton.click()
    expect(ui.live.getAttribute('aria-live')).toBe('polite')
    await settle(100)
    expect(ui.live.textContent).toBe('Você me conta uma vez, e eu anoto no Cérebro.')
    expect(ui.typed.textContent).toBe('Você me conta uma vez, e eu anoto no Cérebro.')
    expect(robot.calls.some((c) => c.startsWith('speak'))).toBe(false)

    for (let i = 0; i < 4; i += 1) ui.faceButton.click()
    expect(ui.live.textContent).toBe('Quer conversar de verdade? Comece por aqui.')
    const link = ui.bubble.querySelector('a')
    expect(link?.getAttribute('href')).toBe('#comecar')
    expect(link?.textContent).toBe('Comece por aqui.')
    // Depois da 5ª, volta à 1ª (e o link sai).
    ui.faceButton.click()
    expect(ui.typed.textContent).toBe('Você me conta uma vez, e eu anoto no Cérebro.')
    expect(ui.bubble.querySelector('a')).toBeNull()
    cleanup()
  })
})

describe('com movimento', () => {
  async function play() {
    const ui = mount()
    const robot = fakeRobot()
    const engine = new FakeEngine()
    const options: EngineOptions[] = []
    const storage = memoryStorage()
    const loadEngine = vi.fn(async () => ({
      createEngine: (_canvas: HTMLCanvasElement, o: EngineOptions) => {
        options.push(o)
        return engine
      },
    }))
    const cleanup = enhanceHero(ui.root, FULL, { createRobot: robot.make, storage, loadEngine })
    await settle()
    return { ui, robot, engine, options, storage, loadEngine, cleanup }
  }

  it('toca a animação: legenda, nomes do nexo e, no fim, a troca para o robô, a piscadela e o balão', async () => {
    const { ui, robot, engine, options, storage, cleanup } = await play()
    expect(engine.started).toBe(1)
    expect(options[0].seed).toBeGreaterThan(0)
    expect(ui.root.dataset.engine).toBe('webgl')
    expect(ui.root.dataset.phase).toBe('poster')
    expect(ui.controls.hidden).toBe(false)
    expect(ui.replay.hidden).toBe(true)
    expect(ui.faceButton.hidden).toBe(true)

    engine.emitStep('pontos')
    expect(ui.root.dataset.phase).toBe('live')
    engine.emitStep('empresa')
    expect(ui.active()).toEqual(['empresa'])
    expect(ui.compact.textContent).toBe('2/4 · sua empresa')
    engine.emitStep('nexo')
    expect(ui.root.dataset.labels).toBe('on')
    engine.emitMorph('rosto')
    expect(ui.root.dataset.labels).toBeUndefined()

    engine.emitStep('rosto')
    engine.emitDone()
    expect(storage.data.get(INTRO_SEEN_KEY)).toBe('1')
    await settle(TIMELINE.p4.crossfadeAfter)
    expect(ui.root.dataset.phase).toBe('face')
    expect(ui.faceButton.hidden).toBe(false)
    await settle(TIMELINE.p4.crossfadeMs + 60)
    expect(engine.destroyed).toBe(1)
    expect(ui.replay.hidden).toBe(false)
    await settle(TIMELINE.p4.bubbleAfter)
    expect(robot.calls).toContain('wink')
    expect(robot.calls).toContain(`speak:${GREET}`)
    expect(ui.typed.textContent).toBe(GREET)
    // O balão não fala sozinho com o leitor de tela antes de um toque.
    expect(ui.live.getAttribute('aria-live')).toBeNull()
    cleanup()
  })

  it('Pausar congela o motor (e o nome não muda: é um botão de alternar)', async () => {
    const { ui, engine, cleanup } = await play()
    engine.emitStep('pontos')
    ui.pause.click()
    expect(ui.pause.getAttribute('aria-pressed')).toBe('true')
    expect(ui.pause.getAttribute('aria-label')).toBe('Pausar animação')
    expect(engine.paused).toBeGreaterThan(0)
    const resumed = engine.resumed
    ui.pause.click()
    expect(ui.pause.getAttribute('aria-pressed')).toBe('false')
    expect(engine.resumed).toBeGreaterThan(resumed)
    cleanup()
  })

  it('depois do fim, Pausar para o robô e "Ver de novo" recomeça num canvas novo', async () => {
    const { ui, robot, engine, loadEngine, cleanup } = await play()
    engine.emitStep('pontos')
    engine.emitDone()
    await settle(2000)
    ui.pause.click()
    expect(robot.created.at(-1)).toEqual({ motion: 'reduced' })
    ui.pause.click()
    expect(robot.created.at(-1)?.motion).toBe('full')

    const firstCanvas = ui.root.querySelector('canvas')
    ui.replay.click()
    await settle()
    expect(loadEngine).toHaveBeenCalledTimes(2)
    expect(ui.root.dataset.phase).toBe('poster')
    expect(ui.typed.textContent).toBe('')
    expect(ui.replay.hidden).toBe(true)
    expect(ui.faceButton.hidden).toBe(true)
    expect(ui.root.querySelector('canvas')).not.toBe(firstCanvas)
    expect(ui.root.querySelectorAll('canvas')).toHaveLength(1)
    cleanup()
  })

  it('sem WebGL nem Canvas 2D (ou com a GPU caindo): o rosto parado, sem "Ver de novo"', async () => {
    const ui = mount()
    const robot = fakeRobot()
    const cleanup = enhanceHero(ui.root, FULL, {
      createRobot: robot.make,
      storage: memoryStorage(),
      loadEngine: async () => ({ createEngine: () => null }),
    })
    await settle()
    expect(ui.root.dataset.phase).toBe('face')
    expect(ui.replay.hidden).toBe(true)
    expect(ui.typed.textContent).toBe(GREET)
    cleanup()

    const again = await (async () => {
      document.body.innerHTML = ''
      const ui2 = mount()
      const engine = new FakeEngine()
      const stop = enhanceHero(ui2.root, FULL, {
        createRobot: fakeRobot().make,
        storage: memoryStorage(),
        loadEngine: async () => ({ createEngine: () => engine }),
      })
      await settle()
      engine.emitLost()
      return { ui2, engine, stop }
    })()
    expect(again.ui2.root.dataset.phase).toBe('face')
    expect(again.engine.destroyed).toBe(1)
    again.stop()
  })

  it('segunda visita na aba: o rosto direto, com "Ver de novo", sem baixar o motor', async () => {
    const ui = mount()
    const loadEngine = vi.fn()
    const cleanup = enhanceHero(ui.root, FULL, {
      createRobot: fakeRobot().make,
      storage: memoryStorage({ [INTRO_SEEN_KEY]: '1' }),
      loadEngine,
    })
    await settle()
    expect(loadEngine).not.toHaveBeenCalled()
    expect(ui.root.dataset.phase).toBe('face')
    expect(ui.replay.hidden).toBe(false)
    cleanup()
  })

  it('desligar volta ao HTML do servidor (o main.ts religa quando "reduzir movimento" muda)', async () => {
    const { ui, engine, robot, cleanup } = await play()
    engine.emitStep('pontos')
    engine.emitDone()
    await settle(2000)
    cleanup()
    expect(ui.root.dataset.phase).toBe('poster')
    expect(ui.root.dataset.engine).toBe('static')
    expect(ui.root.dataset.step).toBe('pontos')
    expect(ui.faceButton.hidden).toBe(true)
    expect(ui.controls.hidden).toBe(true)
    expect(ui.typed.textContent).toBe('')
    expect(ui.bubble.classList.contains('invisible')).toBe(true)
    expect(robot.calls).toContain('destroy')
    // E liga de novo, agora com menos movimento.
    const again = enhanceHero(ui.root, REDUCED, { createRobot: fakeRobot().make, storage: memoryStorage() })
    expect(ui.root.dataset.phase).toBe('face')
    again()
  })
})
