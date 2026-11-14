import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import scrub, { scrubProgress } from './scrub'
import tilt from './tilt'
import { SCRUB_END } from './types'
import type { EnhanceContext } from './types'

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

describe('scrubProgress: o --p de cada tipo', () => {
  const desktop = { width: 1440, height: 900 }

  it('hero: a rolagem de 0 a 80% da altura do herói; no celular fica em 0', () => {
    const hero = (top: number) => scrubProgress('hero', { top, height: 1000 }, desktop)
    expect(hero(0)).toBe(0)
    expect(hero(-400)).toBeCloseTo(0.5, 5)
    expect(hero(-800)).toBe(1)
    expect(hero(-2000)).toBe(1)
    expect(hero(50)).toBe(0)
    expect(scrubProgress('hero', { top: -400, height: 1000 }, { width: 390, height: 844 })).toBe(0)
  })

  it('rise: o topo do elemento de 100% a 35% da janela', () => {
    const rise = (top: number) => scrubProgress('rise', { top, height: 700 }, desktop)
    expect(rise(900)).toBe(0)
    expect(rise(1200)).toBe(0)
    expect(rise(315)).toBeCloseTo(1, 5)
    expect(rise(607.5)).toBeCloseTo(0.5, 5)
    expect(rise(-100)).toBe(1)
  })

  it('open: de 85% a 40% da janela', () => {
    const open = (top: number) => scrubProgress('open', { top, height: 460 }, desktop)
    expect(open(765)).toBeCloseTo(0, 5)
    expect(open(360)).toBeCloseTo(1, 5)
    expect(open(562.5)).toBeCloseTo(0.5, 5)
  })
})

describe('realce scrub', () => {
  let frames: FrameRequestCallback[]
  let top: number

  beforeEach(() => {
    frames = []
    top = 2000
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => frames.push(cb))
    vi.stubGlobal('cancelAnimationFrame', () => undefined)
    window.requestAnimationFrame = globalThis.requestAnimationFrame
    window.cancelAnimationFrame = globalThis.cancelAnimationFrame
    Object.defineProperty(window, 'innerHeight', { value: 900, configurable: true })
    Object.defineProperty(window, 'innerWidth', { value: 1440, configurable: true })
    document.body.innerHTML = '<section><div id="e" data-scrub="open" style="--p:1"></div></section>'
    const el = document.getElementById('e') as HTMLElement
    el.getBoundingClientRect = () => ({ top, height: 460, bottom: top + 460, left: 0, right: 0, width: 440, x: 0, y: top, toJSON: () => ({}) })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  const run = () => {
    const pending = frames
    frames = []
    for (const cb of pending) cb(0)
  }

  it('escreve o primeiro valor na hora, acompanha a rolagem num rAF e avisa uma vez quando chega a 1', () => {
    const el = document.getElementById('e') as HTMLElement
    const ended = vi.fn()
    document.body.addEventListener(SCRUB_END, ended)
    const stop = scrub(el, FULL)
    // Abaixo da dobra: o envelope já espera fechado.
    expect(el.style.getPropertyValue('--p')).toBe('0')
    top = 562.5
    window.dispatchEvent(new Event('scroll'))
    window.dispatchEvent(new Event('scroll'))
    // Vários eventos de rolagem, um quadro só.
    expect(frames).toHaveLength(1)
    run()
    expect(el.style.getPropertyValue('--p')).toBe('0.5')
    expect(ended).not.toHaveBeenCalled()
    top = 300
    window.dispatchEvent(new Event('scroll'))
    run()
    expect(el.style.getPropertyValue('--p')).toBe('1')
    expect(ended).toHaveBeenCalledOnce()
    // Voltar e chegar de novo não avisa outra vez.
    top = 700
    window.dispatchEvent(new Event('scroll'))
    run()
    top = 100
    window.dispatchEvent(new Event('scroll'))
    run()
    expect(ended).toHaveBeenCalledOnce()
    stop()
    // Desligado: volta ao descanso e não ouve mais.
    expect(el.style.getPropertyValue('--p')).toBe('1')
    top = 700
    window.dispatchEvent(new Event('scroll'))
    expect(frames).toHaveLength(0)
    document.body.removeEventListener(SCRUB_END, ended)
  })

  it('com menos movimento: o valor de descanso, e nenhum ouvinte', () => {
    const el = document.getElementById('e') as HTMLElement
    scrub(el, REDUCED)
    expect(el.style.getPropertyValue('--p')).toBe('1')
    window.dispatchEvent(new Event('scroll'))
    expect(frames).toHaveLength(0)

    document.body.innerHTML = '<section><div id="h" data-scrub="hero" style="--p:0"></div></section>'
    const hero = document.getElementById('h') as HTMLElement
    scrub(hero, REDUCED)
    expect(hero.style.getPropertyValue('--p')).toBe('0')
  })

  it('um data-scrub desconhecido não faz nada', () => {
    document.body.innerHTML = '<div id="x" data-scrub="outro" style="--p:1"></div>'
    const el = document.getElementById('x') as HTMLElement
    scrub(el, FULL)()
    expect(el.style.getPropertyValue('--p')).toBe('1')
  })
})

describe('realce tilt', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  const pointer = (fine: boolean) => {
    const media = vi.fn((query: string) => ({ matches: fine && query.includes('pointer: fine') }))
    vi.stubGlobal('matchMedia', media)
    window.matchMedia = media as unknown as typeof window.matchMedia
  }

  it('só liga com ponteiro fino e movimento permitido', () => {
    document.body.innerHTML = '<div id="t" data-enhance="tilt"></div>'
    const el = document.getElementById('t') as HTMLElement
    const add = vi.spyOn(el, 'addEventListener')
    pointer(false)
    tilt(el, FULL)()
    expect(add).not.toHaveBeenCalled()
    pointer(true)
    tilt(el, REDUCED)()
    expect(add).not.toHaveBeenCalled()
    const stop = tilt(el, FULL)
    expect(add.mock.calls.map((call) => call[0])).toEqual(['pointermove', 'pointerleave', 'pointercancel'])
    stop()
  })
})
