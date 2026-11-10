import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import reveal from './reveal'
import type { EnhanceContext } from './types'

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

class FakeObserver {
  static last: FakeObserver | null = null
  targets = new Set<Element>()
  readonly callback: IntersectionObserverCallback
  constructor(callback: IntersectionObserverCallback) {
    this.callback = callback
    FakeObserver.last = this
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
  /** Os elementos entram na tela com esta parte visível. */
  enter(els: Element[], ratio = 1) {
    this.callback(
      els.map(
        (target) =>
          ({
            target,
            isIntersecting: true,
            intersectionRatio: ratio,
            boundingClientRect: { height: 200 } as DOMRectReadOnly,
          }) as IntersectionObserverEntry,
      ),
      this as unknown as IntersectionObserver,
    )
  }
}

/** Põe cada elemento numa altura da página (o jsdom não mede nada). */
function place(el: Element, top: number, height = 200) {
  el.getBoundingClientRect = () => ({ top, height, bottom: top + height, left: 0, right: 0, width: 300, x: 0, y: top, toJSON: () => ({}) })
}

let root: HTMLElement
let items: HTMLElement[]

beforeEach(() => {
  document.body.innerHTML = `<section id="raiz">
      <h2 id="a" data-reveal>Visível</h2>
      <p id="b" data-reveal>Abaixo 1</p>
      <p id="c" data-reveal>Abaixo 2</p>
      <svg id="d" data-reveal data-reveal-threshold="0.4" data-reveal-delay="120"></svg>
    </section>`
  root = document.getElementById('raiz') as HTMLElement
  items = ['a', 'b', 'c', 'd'].map((id) => document.getElementById(id) as HTMLElement)
  place(items[0], 100)
  place(items[1], 2000)
  place(items[2], 2300)
  place(items[3], 2600)
  vi.stubGlobal('IntersectionObserver', FakeObserver)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('revelar ao entrar na tela', () => {
  it('só esconde o que começa abaixo da tela; o que já está à vista nunca pisca', () => {
    reveal(root, FULL)
    expect(items[0].className).toBe('is-visible')
    for (const el of items.slice(1)) expect(el).toHaveClass('reveal-pending')
    expect(FakeObserver.last?.targets.size).toBe(3)
  })

  it('ao entrar: is-visible, em cascata de 60 ms (ou o atraso pedido), uma vez só', () => {
    reveal(root, FULL)
    const observer = FakeObserver.last as FakeObserver
    observer.enter([items[2], items[1]])
    expect(items[1]).toHaveClass('is-visible')
    expect(items[2]).toHaveClass('is-visible')
    // A cascata segue a ordem da página, não a da notificação.
    expect(items[1].style.getPropertyValue('--reveal-delay')).toBe('0ms')
    expect(items[2].style.getPropertyValue('--reveal-delay')).toBe('60ms')
    expect(observer.targets.has(items[1])).toBe(false)

    // O gráfico pede 40% à vista antes de entrar.
    observer.enter([items[3]], 0.2)
    expect(items[3]).not.toHaveClass('is-visible')
    observer.enter([items[3]], 0.45)
    expect(items[3]).toHaveClass('is-visible')
    expect(items[3].style.getPropertyValue('--reveal-delay')).toBe('120ms')
  })

  it('com menos movimento, nada esconde: tudo já fica visível', () => {
    reveal(root, REDUCED)
    for (const el of items) {
      expect(el).toHaveClass('is-visible')
      expect(el).not.toHaveClass('reveal-pending')
    }
  })

  it('sem IntersectionObserver, também mostra tudo', () => {
    vi.stubGlobal('IntersectionObserver', undefined)
    reveal(root, FULL)
    for (const el of items) expect(el).toHaveClass('is-visible')
  })

  it('desligado no meio, nada fica escondido', () => {
    const cleanup = reveal(root, FULL)
    cleanup()
    for (const el of items) {
      expect(el).toHaveClass('is-visible')
      expect(el).not.toHaveClass('reveal-pending')
    }
    expect(FakeObserver.last?.targets.size).toBe(0)
  })
})
