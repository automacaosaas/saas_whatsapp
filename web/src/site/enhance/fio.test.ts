import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import fio, { FIO_EVENT } from './fio'
import type { EnhanceContext } from './types'

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

type Entry = Partial<IntersectionObserverEntry> & { target: Element }

class FakeObserver {
  static all: FakeObserver[] = []
  targets = new Set<Element>()
  readonly callback: IntersectionObserverCallback
  constructor(callback: IntersectionObserverCallback) {
    this.callback = callback
    FakeObserver.all.push(this)
  }
  observe(el: Element) {
    this.targets.add(el)
  }
  unobserve(el: Element) {
    this.targets.delete(el)
  }
  disconnect() {
    this.targets.clear()
  }
  fire(entries: Entry[]) {
    this.callback(entries as IntersectionObserverEntry[], this as unknown as IntersectionObserver)
  }
}

const rect = (top: number, height: number) => ({ top, height }) as DOMRectReadOnly

let main: HTMLElement

beforeEach(() => {
  FakeObserver.all = []
  vi.stubGlobal('IntersectionObserver', FakeObserver)
  vi.useFakeTimers()
  document.body.innerHTML = `<main id="conteudo">
      <section id="inicio"><div><div data-hero="draw"><span data-fio-branch="hero"></span></div></div></section>
      <section id="por-que"><span data-port="por-que"></span></section>
      <section id="comecar"><span data-port="comecar"></span><div><span data-fio-branch="chat"></span></div></section>
    </main>`
  main = document.getElementById('conteudo') as HTMLElement
  window.scrollTo = vi.fn()
  Object.defineProperty(window, 'scrollY', { value: 0, configurable: true })
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

const $ = (selector: string) => document.querySelector(selector) as HTMLElement

describe('o fio do nexo (enhance/fio.ts)', () => {
  it('com menos movimento: tudo aceso e parado, sem observar nada; desligar volta ao HTML do servidor', () => {
    const stop = fio(main, REDUCED)
    expect(FakeObserver.all).toHaveLength(0)
    expect($('#por-que').classList.contains('fio-lit')).toBe(true)
    expect($('[data-port="por-que"]').classList.contains('is-lit')).toBe(true)
    expect($('[data-fio-branch="chat"]').classList.contains('is-lit')).toBe(true)
    expect($('[data-fio-branch="hero"]').style.getPropertyValue('--fio-p')).toBe('1')
    // O herói não ganha trecho (o fio dele é o ramo do pescoço).
    expect($('#inicio').classList.contains('fio-lit')).toBe(false)
    stop()
    expect($('#por-que').classList.contains('fio-lit')).toBe(false)
    expect($('[data-fio-branch="chat"]').classList.contains('is-lit')).toBe(false)
  })

  it('no topo da página, nada é observado até a primeira rolagem', () => {
    const stop = fio(main, FULL)
    expect(FakeObserver.all).toHaveLength(0)
    window.dispatchEvent(new Event('scroll'))
    expect(FakeObserver.all.length).toBeGreaterThan(0)
    stop()
  })

  it('portos e trechos acendem depois da linha dos 70% e apagam quando a pessoa volta para cima', () => {
    const stop = fio(main, FULL)
    window.dispatchEvent(new Event('scroll'))
    const line = FakeObserver.all[0]
    const port = $('[data-port="por-que"]')
    const section = $('#por-que')
    expect(line.targets.has(port)).toBe(true)
    expect(line.targets.has(section)).toBe(true)
    // Cada um acende a sua classe: a seção (o trecho) e o porto, separados (num capítulo, cada porto é o seu).
    line.fire([
      { target: section, isIntersecting: true, boundingClientRect: rect(300, 900) },
      { target: port, isIntersecting: true, boundingClientRect: rect(320, 8) },
    ])
    expect(section.classList.contains('fio-lit')).toBe(true)
    expect(section.classList.contains('is-lit')).toBe(false)
    expect(port.classList.contains('is-lit')).toBe(true)
    // Rolou para cima: o porto voltou para baixo da linha.
    line.fire([{ target: port, isIntersecting: false, boundingClientRect: rect(700, 8) }])
    expect(port.classList.contains('is-lit')).toBe(false)
    // Já passou da tela por cima: continua aceso.
    line.fire([{ target: port, isIntersecting: false, boundingClientRect: rect(-50, 8) }])
    expect(port.classList.contains('is-lit')).toBe(true)
    // Ainda não desenhado (seção longe, tudo zerado): fica como está.
    line.fire([{ target: port, isIntersecting: false, boundingClientRect: rect(0, 0) }])
    expect(port.classList.contains('is-lit')).toBe(true)
    stop()
  })

  it('o ramo do chat acende com o 09 à vista e avisa o chat quando chega na antena', () => {
    const stop = fio(main, FULL)
    window.dispatchEvent(new Event('scroll'))
    const chat = FakeObserver.all.find((o) => o.targets.has($('#comecar')) && !o.targets.has($('#por-que')))
    expect(chat).toBeDefined()
    const arrived = vi.fn()
    $('#comecar').addEventListener(FIO_EVENT, arrived)
    // Uma seção alta numa tela baixa: 30% da seção, mas mais da metade da tela.
    chat?.fire([
      {
        target: $('#comecar'),
        isIntersecting: true,
        intersectionRatio: 0.3,
        intersectionRect: rect(100, 500),
        rootBounds: rect(0, 800),
      },
    ])
    expect($('[data-fio-branch="chat"]').classList.contains('is-lit')).toBe(true)
    expect(arrived).not.toHaveBeenCalled()
    vi.advanceTimersByTime(900)
    expect(arrived).toHaveBeenCalledTimes(1)
    stop()
    expect($('[data-fio-branch="chat"]').classList.contains('is-lit')).toBe(false)
  })
})
