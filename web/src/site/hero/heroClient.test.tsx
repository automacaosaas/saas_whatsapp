import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EnhanceContext } from '../enhance/types'
import type { EngineOptions, ParticleEngine } from '../particles/engine'
import { HeroSection } from './HeroSection'
import { CUES, INTRO_SEEN_KEY, PARTICLES, SEED, STORY, TIMELINE } from './config'
import type { CueId } from './config'
import heroClient, { deviceProfile, enhanceHero, stageGone } from './heroClient'
import type { EngineModule } from './heroClient'

// O realce do herói (spec v2, 1.4 e 1.5) com um motor de mentira: o que cada deixa escreve no palco, quando a
// história começa, pausa, pula e termina, e o que fica sem ela.

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

class FakeEngine implements ParticleEngine {
  readonly kind: 'webgl' | 'canvas2d'
  elapsed = 0
  started = false
  paused = false
  destroyed = false
  finishCalls = 0
  private fired = -1
  private readonly cues = new Set<(cue: CueId) => void>()
  private readonly lost = new Set<() => void>()
  constructor(kind: 'webgl' | 'canvas2d' = 'webgl') {
    this.kind = kind
  }
  start() {
    this.started = true
  }
  pause() {
    this.paused = true
  }
  resume() {
    this.paused = false
  }
  finish() {
    this.finishCalls += 1
    while (this.fired + 1 < CUES.length && !this.destroyed) this.emit(CUES[this.fired + 1].id, this.elapsed)
  }
  onCue(cb: (cue: CueId) => void) {
    this.cues.add(cb)
    return () => this.cues.delete(cb)
  }
  onLost(cb: () => void) {
    this.lost.add(cb)
    return () => this.lost.delete(cb)
  }
  destroy() {
    this.destroyed = true
  }
  /** A deixa `cue` no instante `at` (por padrão, a hora dela na linha do tempo). */
  emit(cue: CueId, at: number = CUES.find((c) => c.id === cue)?.at ?? 0) {
    this.fired = CUES.findIndex((c) => c.id === cue)
    this.elapsed = at
    for (const cb of [...this.cues]) cb(cue)
  }
  /** A história inteira, do começo ao fim. */
  playAll() {
    for (const cue of CUES) if (!this.destroyed) this.emit(cue.id)
  }
  lose() {
    for (const cb of [...this.lost]) cb()
  }
}

class FakeObserver {
  static last: FakeObserver | null = null
  readonly options: IntersectionObserverInit
  disconnected = false
  private readonly callback: IntersectionObserverCallback
  constructor(callback: IntersectionObserverCallback, options: IntersectionObserverInit = {}) {
    this.callback = callback
    this.options = options
    FakeObserver.last = this
  }
  observe() {}
  unobserve() {}
  disconnect() {
    this.disconnected = true
  }
  /** O palco passa a ter `ratio` à vista. */
  static see(ratio: number) {
    const o = FakeObserver.last
    if (!o || o.disconnected) return
    o.callback([{ intersectionRatio: ratio, isIntersecting: ratio > 0 } as IntersectionObserverEntry], o as unknown as IntersectionObserver)
  }
}

const flush = async () => {
  for (let i = 0; i < 6; i += 1) await Promise.resolve()
}

let frames: FrameRequestCallback[] = []
const runFrames = () => {
  const run = frames
  frames = []
  for (const cb of run) cb(0)
}

interface World {
  hero: HTMLElement
  stage: HTMLElement
  sky: HTMLElement
  replay: HTMLButtonElement
  engines: FakeEngine[]
  created: { canvas: HTMLCanvasElement; options: EngineOptions }[]
  loads: number
  store: Map<string, string>
  stop: () => void
  now: { value: number }
}

function mount(
  ctx: EnhanceContext = FULL,
  options: { engine?: 'webgl' | 'canvas2d' | 'none' | 'reject'; seen?: boolean; now?: number; phase?: string; stageBottom?: number } = {},
): World {
  document.body.innerHTML = renderToStaticMarkup(<HeroSection />)
  const hero = document.querySelector('section') as HTMLElement
  const stage = hero.querySelector('.hero__stage') as HTMLElement
  if (options.phase) stage.dataset.phase = options.phase
  const box = { left: 0, top: 463, width: 1440, height: 460, right: 1440, bottom: options.stageBottom ?? 923 }
  stage.getBoundingClientRect = () => ({ ...box, x: box.left, y: box.top, toJSON: () => box }) as DOMRect
  hero.getBoundingClientRect = () => ({ left: 0, top: 0, width: 1440, height: 995, right: 1440, bottom: 995, x: 0, y: 0, toJSON: () => ({}) }) as DOMRect
  const engines: FakeEngine[] = []
  const created: World['created'] = []
  const store = new Map<string, string>()
  if (options.seen) store.set(INTRO_SEEN_KEY, '1')
  const now = { value: options.now ?? 400 }
  const world: World = { hero, stage, sky: stage.querySelector('[data-hero-sky]') as HTMLElement, replay: stage.querySelector('[data-hero-replay]') as HTMLButtonElement, engines, created, loads: 0, store, stop: () => undefined, now }
  const mod: EngineModule = {
    createEngine(canvas, engineOptions) {
      created.push({ canvas, options: engineOptions })
      if (options.engine === 'none') return null
      const engine = new FakeEngine(options.engine === 'canvas2d' ? 'canvas2d' : 'webgl')
      engines.push(engine)
      return engine
    },
  }
  world.stop = enhanceHero(stage, ctx, {
    loadEngine: () => {
      world.loads += 1
      return options.engine === 'reject' ? Promise.reject(new Error('rede')) : Promise.resolve(mod)
    },
    storage: { getItem: (key) => store.get(key) ?? null, setItem: (key, value) => void store.set(key, value) },
    now: () => now.value,
  })
  return world
}

/** Liga, põe o palco à vista e espera o motor chegar. */
async function playing(ctx: EnhanceContext = FULL, options: Parameters<typeof mount>[1] = {}): Promise<World & { engine: FakeEngine }> {
  const world = mount(ctx, options)
  FakeObserver.see(1)
  await flush()
  return { ...world, engine: world.engines[0] }
}

let finePointer = false

beforeEach(() => {
  frames = []
  finePointer = false
  FakeObserver.last = null
  vi.useFakeTimers()
  vi.stubGlobal('IntersectionObserver', FakeObserver)
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => frames.push(cb))
  vi.stubGlobal('cancelAnimationFrame', () => {
    frames = []
  })
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: finePointer && query.includes('pointer: fine'), media: query, addEventListener: () => undefined, removeEventListener: () => undefined }))
  Object.defineProperty(window, 'innerWidth', { value: 1440, configurable: true })
  Object.defineProperty(window, 'innerHeight', { value: 900, configurable: true })
  Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true })
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('herói: o quadro parado', () => {
  it('menos movimento: o sistema pronto, motor "static", sem canvas, sem ícone, sem lanterna; o motor nem é pedido', async () => {
    const w = mount(REDUCED)
    FakeObserver.see(1)
    await flush()
    expect(w.stage.dataset.engine).toBe('static')
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.stage.dataset.end).toBeUndefined()
    expect(w.loads).toBe(0)
    expect(w.stage.querySelector('canvas')).toBeNull()
    expect(w.replay.hidden).toBe(true)
    expect(w.stage.dataset.startedAt).toBeUndefined()
    expect(FakeObserver.last).toBeNull()
  })

  it('economia de dados: o mesmo quadro parado (com uma entrada curta, só opacidade)', () => {
    const w = mount({ ...FULL, saveData: true })
    expect(w.stage.dataset.engine).toBe('static')
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.stage.dataset.end).toBe('cut')
    vi.advanceTimersByTime(700)
    expect(w.stage.dataset.end).toBeUndefined()
    expect(w.loads).toBe(0)
    expect(w.replay.hidden).toBe(true)
  })

  it('o realce padrão liga a mesma coisa (é o que o main.ts chama)', () => {
    document.body.innerHTML = renderToStaticMarkup(<HeroSection />)
    const stage = document.querySelector('.hero__stage') as HTMLElement
    const stop = heroClient(stage, REDUCED)
    expect(stage.dataset.phase).toBe('done')
    stop()
  })
})

describe('herói: a história', () => {
  it('espera 35% do palco à vista para começar', async () => {
    const w = mount()
    expect(FakeObserver.last?.options.threshold).toEqual([STORY.startVisible])
    expect(w.stage.dataset.phase).toBeUndefined()
    FakeObserver.see(0.2)
    await flush()
    expect(w.stage.dataset.phase).toBeUndefined()
    expect(w.loads).toBe(0)
    FakeObserver.see(0.36)
    await flush()
    expect(w.stage.dataset.phase).toBe('playing')
    expect(w.loads).toBe(1)
  })

  it('ao começar: fase "playing", o cartaz no céu, um canvas decorativo no céu e o motor com a conta do aparelho', async () => {
    const w = await playing()
    expect(w.stage.dataset.phase).toBe('playing')
    expect(w.stage.dataset.sky).toBe('poster')
    expect(w.stage.dataset.cards).toBeUndefined()
    const canvas = w.sky.querySelector('canvas') as HTMLCanvasElement
    expect(canvas).toBe(w.created[0].canvas)
    expect(canvas.className).toBe('hero__canvas')
    expect(canvas.getAttribute('aria-hidden')).toBe('true')
    expect(canvas.closest('[role="img"]')).toBeNull()
    expect(w.created[0].options).toMatchObject({ count: PARTICLES.count.desktop, stride: 1, seed: SEED, size: 'desktop', prefer: 'webgl' })
    expect(w.engine.started).toBe(true)
    expect(w.engine.paused).toBe(false)
    // O relógio do palco só é marcado no primeiro quadro.
    expect(w.stage.dataset.startedAt).toBeUndefined()
  })

  it('cada deixa troca um atributo do palco: sky → fade, poster → live, cards, crossfade → svg', async () => {
    const w = await playing()
    w.now.value = 812
    w.engine.emit('sky')
    expect(w.stage.dataset.engine).toBe('webgl')
    expect(w.stage.dataset.startedAt).toBe('812')
    expect(w.stage.dataset.sky).toBe('fade')
    w.engine.emit('poster')
    expect(w.stage.dataset.sky).toBe('live')
    expect(w.stage.dataset.cards).toBeUndefined()
    w.engine.emit('cards')
    expect(w.stage.dataset.cards).toBe('in')
    expect(w.stage.dataset.sky).toBe('live')
    w.engine.emit('crossfade')
    expect(w.stage.dataset.sky).toBe('svg')
    expect(w.stage.dataset.phase).toBe('playing')
  })

  it('no fim: motor destruído, canvas fora, fase "done", marca de fim, ícone de ver de novo e a visita anotada', async () => {
    const w = await playing()
    w.now.value = 500
    w.engine.emit('sky')
    w.engine.emit('poster')
    w.engine.emit('cards')
    w.engine.emit('crossfade')
    w.now.value = 500 + TIMELINE.stop
    w.engine.emit('done')
    expect(w.engine.destroyed).toBe(true)
    expect(w.stage.querySelector('canvas')).toBeNull()
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.stage.dataset.sky).toBeUndefined()
    expect(w.stage.dataset.cards).toBeUndefined()
    expect(w.stage.dataset.end).toBeUndefined()
    expect(Number(w.stage.dataset.doneAt) - Number(w.stage.dataset.startedAt)).toBe(TIMELINE.stop)
    expect(Number(w.stage.dataset.doneAt) - Number(w.stage.dataset.startedAt)).toBeLessThanOrEqual(3700)
    expect(w.stage.dataset.engine).toBe('webgl')
    expect(w.replay.hidden).toBe(false)
    expect(w.replay.hasAttribute('aria-disabled')).toBe(false)
    expect(w.store.get(INTRO_SEEN_KEY)).toBe('1')
  })

  it('no celular o motor é o Canvas 2D, com 320 partículas; aparelho fraco, metade', async () => {
    Object.defineProperty(window, 'innerWidth', { value: 390, configurable: true })
    const w = await playing({ ...FULL, tier: 'low' }, { engine: 'canvas2d' })
    expect(w.created[0].options).toMatchObject({ count: 160, stride: 2, size: 'phone', prefer: 'canvas2d' })
    w.engine.emit('sky')
    expect(w.stage.dataset.engine).toBe('canvas2d')
  })

  it('o brilho corre a borda do botão uma vez, no fim natural (só existe no build do app), e a classe sai depois', async () => {
    const w = await playing()
    const button = w.hero.querySelector('.lv-glint') as HTMLElement
    expect(button).not.toBeNull()
    w.engine.playAll()
    expect(button.classList.contains('is-glinting')).toBe(true)
    vi.advanceTimersByTime(TIMELINE.glintMs + 200)
    expect(button.classList.contains('is-glinting')).toBe(false)
  })

  it('fora da tela ou com a aba escondida, pausa; de volta, continua', async () => {
    const w = await playing()
    FakeObserver.see(0.2)
    expect(w.engine.paused).toBe(true)
    FakeObserver.see(0.5)
    expect(w.engine.paused).toBe(false)
    Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true })
    document.dispatchEvent(new Event('visibilitychange'))
    expect(w.engine.paused).toBe(true)
    Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true })
    document.dispatchEvent(new Event('visibilitychange'))
    expect(w.engine.paused).toBe(false)
  })
})

describe('herói: pular para o fim', () => {
  it('se o fim do palco sobe acima de 30% da janela, a história termina na hora (sem brilho)', async () => {
    const w = await playing()
    w.engine.emit('sky')
    w.stage.getBoundingClientRect = () => ({ bottom: 0.29 * 900 }) as DOMRect
    window.dispatchEvent(new Event('scroll'))
    runFrames()
    expect(w.engine.finishCalls).toBe(1)
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.engine.destroyed).toBe(true)
    expect(w.hero.querySelector('.is-glinting')).toBeNull()
    expect(w.replay.hidden).toBe(false)
  })

  it('rolar pouco não pula', async () => {
    const w = await playing()
    w.stage.getBoundingClientRect = () => ({ bottom: 0.31 * 900 }) as DOMRect
    window.dispatchEvent(new Event('scroll'))
    runFrames()
    expect(w.engine.finishCalls).toBe(0)
    expect(w.stage.dataset.phase).toBe('playing')
  })

  it('a regra, pura: o fim do palco acima de 30% da altura da janela', () => {
    expect(stageGone({ bottom: 269 }, 900)).toBe(true)
    expect(stageGone({ bottom: 270 }, 900)).toBe(false)
    expect(stageGone({ bottom: -50 }, 900)).toBe(true)
    expect(stageGone({ bottom: 100 }, 0)).toBe(false)
  })

  it('se a pessoa já rolou para longe quando o motor chega, o sistema aparece sem a história', async () => {
    const w = mount(FULL, { stageBottom: 100 })
    FakeObserver.see(1)
    await flush()
    expect(w.created).toHaveLength(0)
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.stage.dataset.end).toBe('cut')
    expect(w.stage.querySelector('canvas')).toBeNull()
  })

  it('a janela mudou de faixa de largura no meio: termina onde está', async () => {
    const w = await playing()
    Object.defineProperty(window, 'innerWidth', { value: 1500, configurable: true })
    window.dispatchEvent(new Event('resize'))
    expect(w.engine.finishCalls).toBe(0)
    Object.defineProperty(window, 'innerWidth', { value: 1000, configurable: true })
    window.dispatchEvent(new Event('resize'))
    expect(w.engine.finishCalls).toBe(1)
    expect(w.stage.dataset.phase).toBe('done')
  })

  it('o prazo do motor (ele pula sozinho) também termina a história, com as deixas na ordem', async () => {
    const w = await playing()
    w.engine.emit('sky')
    w.engine.elapsed = TIMELINE.deadline
    w.engine.finish()
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.replay.hidden).toBe(false)
  })
})

describe('herói: sem motor', () => {
  it('sem WebGL nem Canvas 2D: fica o SVG, com entrada curta, e não há ícone de ver de novo', async () => {
    const w = await playing(FULL, { engine: 'none' })
    expect(w.created).toHaveLength(1)
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.stage.dataset.engine).toBe('static')
    expect(w.stage.dataset.end).toBe('cut')
    expect(w.stage.querySelector('canvas')).toBeNull()
    expect(w.replay.hidden).toBe(true)
  })

  it('o arquivo do motor não chegou: o mesmo', async () => {
    const w = await playing(FULL, { engine: 'reject' })
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.stage.dataset.engine).toBe('static')
    expect(w.replay.hidden).toBe(true)
  })

  it('a GPU caiu no meio: o sistema pronto, sem canvas', async () => {
    const w = await playing()
    w.engine.emit('sky')
    w.engine.emit('poster')
    w.engine.lose()
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.engine.destroyed).toBe(true)
    expect(w.stage.querySelector('canvas')).toBeNull()
  })
})

describe('herói: quando não há história por conta própria', () => {
  it('segunda visita na mesma aba: o sistema pronto, com o ícone; o motor nem é pedido', async () => {
    const w = mount(FULL, { seen: true })
    FakeObserver.see(1)
    await flush()
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.stage.dataset.end).toBe('cut')
    expect(w.loads).toBe(0)
    expect(w.replay.hidden).toBe(false)
  })

  it('o palco já estava pronto (o main.ts marcou, ou o realce religou): nada muda, só o ícone aparece', async () => {
    const w = mount(FULL, { phase: 'done' })
    await flush()
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.stage.dataset.end).toBeUndefined()
    expect(w.loads).toBe(0)
    expect(w.replay.hidden).toBe(false)
  })

  it('o realce chegou depois de 6 s (o CSS já mostrou o sistema sozinho): não desfaz o que a pessoa já vê', async () => {
    const w = mount(FULL, { now: STORY.failSafeMs + 1 })
    FakeObserver.see(1)
    await flush()
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.stage.dataset.end).toBeUndefined()
    expect(w.loads).toBe(0)
    expect(w.replay.hidden).toBe(false)
  })
})

describe('herói: ver de novo', () => {
  it('toca a história inteira de novo, sem o cartaz; enquanto toca, o botão fica indisponível', async () => {
    const w = await playing()
    w.engine.playAll()
    expect(w.replay.hidden).toBe(false)
    w.replay.click()
    expect(w.stage.dataset.phase).toBe('playing')
    expect(w.stage.dataset.sky).toBe('replay')
    expect(w.stage.dataset.doneAt).toBeUndefined()
    expect(w.replay.getAttribute('aria-disabled')).toBe('true')
    expect(w.replay.hidden).toBe(false)
    await flush()
    expect(w.engines).toHaveLength(2)
    // Um canvas novo (o anterior devolveu a GPU e não abre outro contexto).
    expect(w.created[1].canvas).not.toBe(w.created[0].canvas)
    expect(w.stage.querySelectorAll('canvas')).toHaveLength(1)
    const second = w.engines[1]
    w.now.value = 9000
    second.emit('sky')
    expect(w.stage.dataset.sky).toBe('live')
    expect(w.stage.dataset.startedAt).toBe('9000')
    // Um segundo clique no meio não faz nada.
    w.replay.click()
    await flush()
    expect(w.engines).toHaveLength(2)
    second.emit('poster')
    second.emit('cards')
    second.emit('crossfade')
    second.emit('done')
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.replay.hasAttribute('aria-disabled')).toBe(false)
  })
})

describe('herói: desligar', () => {
  it('no meio da história: motor destruído, canvas fora, sistema pronto, ícone escondido, nada mais ouve', async () => {
    const w = await playing()
    w.engine.emit('sky')
    w.stop()
    expect(w.engine.destroyed).toBe(true)
    expect(w.stage.querySelector('canvas')).toBeNull()
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.stage.dataset.sky).toBeUndefined()
    expect(w.replay.hidden).toBe(true)
    expect(FakeObserver.last?.disconnected).toBe(true)
    // Depois de desligado, a rolagem e as deixas atrasadas não mexem em mais nada.
    w.stage.getBoundingClientRect = () => ({ bottom: 0 }) as DOMRect
    window.dispatchEvent(new Event('scroll'))
    runFrames()
    w.engine.emit('cards')
    expect(w.stage.dataset.cards).toBeUndefined()
    expect(w.engine.finishCalls).toBe(0)
  })

  it('desligado antes de o motor chegar: o motor nunca é criado', async () => {
    const w = mount()
    FakeObserver.see(1)
    w.stop()
    await flush()
    expect(w.created).toHaveLength(0)
    expect(w.stage.dataset.phase).toBe('done')
  })

  it('religado com menos movimento (a pessoa trocou a preferência): quadro parado', async () => {
    const w = await playing()
    w.engine.emit('sky')
    w.stop()
    const stop = enhanceHero(w.stage, REDUCED, { loadEngine: () => Promise.reject(new Error('não deve pedir')), storage: null })
    expect(w.stage.dataset.engine).toBe('static')
    expect(w.stage.dataset.phase).toBe('done')
    expect(w.replay.hidden).toBe(true)
    stop()
  })
})

describe('herói: o ponteiro (depois do fim, só a pessoa mexe)', () => {
  const move = (target: Element, x: number, y: number, pointerType = 'mouse') => {
    const event = new Event('pointermove', { bubbles: true })
    Object.assign(event, { clientX: x, clientY: y, pointerType })
    target.dispatchEvent(event)
  }

  it('com ponteiro fino: a lanterna segue o ponteiro (--mx, --my) e os cartões recebem a posição (--ptx, --pty)', async () => {
    finePointer = true
    const w = await playing()
    w.engine.playAll()
    move(w.hero, 360, 600)
    runFrames()
    expect(w.hero.dataset.lantern).toBe('on')
    expect(w.hero.style.getPropertyValue('--mx')).toBe('360px')
    expect(w.hero.style.getPropertyValue('--my')).toBe('600px')
    // O palco vai de 0 a 1440 e de 463 a 923: (360, 600) fica a −0,5 e −0,404 do meio.
    expect(Number(w.stage.style.getPropertyValue('--ptx'))).toBeCloseTo(-0.5, 3)
    expect(Number(w.stage.style.getPropertyValue('--pty'))).toBeCloseTo((600 - 693) / 230, 3)
    // Fora do palco, o deslocamento não passa de 1.
    move(w.hero, 1440, 100)
    runFrames()
    expect(Number(w.stage.style.getPropertyValue('--ptx'))).toBe(1)
    expect(Number(w.stage.style.getPropertyValue('--pty'))).toBe(-1)
  })

  it('quando o ponteiro sai, a lanterna apaga e os cartões voltam ao lugar', async () => {
    finePointer = true
    const w = await playing()
    move(w.hero, 360, 600)
    runFrames()
    w.hero.dispatchEvent(new Event('pointerleave'))
    runFrames()
    expect(w.hero.dataset.lantern).toBeUndefined()
    expect(w.stage.style.getPropertyValue('--ptx')).toBe('0')
    expect(w.stage.style.getPropertyValue('--pty')).toBe('0')
  })

  it('um toque não acende a lanterna; sem ponteiro fino, nada ouve', async () => {
    finePointer = true
    const touch = await playing()
    move(touch.hero, 100, 100, 'touch')
    runFrames()
    expect(touch.hero.dataset.lantern).toBeUndefined()
    touch.stop()

    finePointer = false
    const coarse = await playing()
    move(coarse.hero, 100, 100)
    runFrames()
    expect(coarse.hero.dataset.lantern).toBeUndefined()
    expect(coarse.hero.style.getPropertyValue('--mx')).toBe('')
  })

  it('ao desligar, as variáveis do ponteiro somem', async () => {
    finePointer = true
    const w = await playing()
    move(w.hero, 360, 600)
    runFrames()
    w.stop()
    expect(w.hero.dataset.lantern).toBeUndefined()
    expect(w.hero.style.getPropertyValue('--mx')).toBe('')
    expect(w.stage.style.getPropertyValue('--ptx')).toBe('')
  })
})

describe('herói: a conta do aparelho', () => {
  it('900 no desktop e no laptop, 700 no tablet, 320 no celular; fraco, metade com um sim, um não', () => {
    expect(deviceProfile(1440, 'high', 1)).toEqual({ size: 'desktop', count: 900, stride: 1, dpr: 1, prefer: 'webgl' })
    expect(deviceProfile(1024, 'high', 2)).toEqual({ size: 'laptop', count: 900, stride: 1, dpr: 2, prefer: 'webgl' })
    expect(deviceProfile(800, 'mid', 2)).toEqual({ size: 'tablet', count: 700, stride: 1, dpr: 2, prefer: 'webgl' })
    expect(deviceProfile(390, 'mid', 3)).toEqual({ size: 'phone', count: 320, stride: 1, dpr: 2, prefer: 'canvas2d' })
    expect(deviceProfile(390, 'low', 3)).toEqual({ size: 'phone', count: 160, stride: 2, dpr: 2, prefer: 'canvas2d' })
    expect(deviceProfile(1440, 'low', 1.25)).toEqual({ size: 'desktop', count: 450, stride: 2, dpr: 1.25, prefer: 'webgl' })
  })

  it('o devicePixelRatio fica entre 1 e 2, mesmo com um valor estranho', () => {
    expect(deviceProfile(1440, 'high', 0).dpr).toBe(1)
    expect(deviceProfile(1440, 'high', Number.NaN).dpr).toBe(1)
    expect(deviceProfile(1440, 'high', 0.5).dpr).toBe(1)
    expect(deviceProfile(1440, 'high', 4).dpr).toBe(PARTICLES.dprMax)
  })
})
