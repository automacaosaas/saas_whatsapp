import axe from 'axe-core'
import { createElement } from 'react'
import { renderToString } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EnhanceContext } from '../../enhance/types'
import { Cerebro } from './Cerebro'
import { enhanceCerebro } from './cerebroClient'
import { DECODE, ENTRANCE, FACTS, GAP } from './facts'

// O realce do Cérebro (spec v2, 2.5 e 4.7): a entrada (uma vez, só quando a arte começa abaixo da tela) e o "Me
// contar". O texto de verdade nunca sai do DOM: o `decode` aqui é um espião.

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

type Observed = { callback: IntersectionObserverCallback; disconnect: () => void }
let observers: Observed[] = []
let root: HTMLElement
let cleanup: (() => void) | null = null
let decode: ReturnType<typeof vi.fn<(el: HTMLElement, opts?: { ms?: number }) => () => void>>

const rows = () => Array.from(root.querySelectorAll<HTMLElement>('[data-facts-list] > li'))
const waves = () => Array.from(root.querySelectorAll<SVGElement>('[data-moon-wave]'))
const counter = () => (root.querySelector('[data-moon-n]') as HTMLElement).textContent
const moon = () => root.querySelector('[data-moon]') as HTMLElement
const tellButton = () => root.querySelector('[data-me-contar]') as HTMLButtonElement | null
const status = () => root.querySelector('[data-cerebro-status]') as HTMLElement
const hidden = (els: Element[]) => els.map((el) => el.hasAttribute('data-off'))

/** Põe a arte abaixo (ou dentro) da tela: o jsdom não mede nada. */
function place(top: number) {
  const art = root.querySelector('[data-cerebro-art]') as HTMLElement
  art.getBoundingClientRect = () => ({ top, bottom: top + 400, left: 0, right: 800, width: 800, height: 400, x: 0, y: top, toJSON: () => ({}) })
}

function mount(ctx: EnhanceContext = FULL) {
  cleanup = enhanceCerebro(root, ctx, { decode })
}

/** A arte entrou na tela com a parte pedida à vista. */
function enter(ratio = 0.35) {
  const entry = { isIntersecting: true, intersectionRatio: ratio } as IntersectionObserverEntry
  observers[observers.length - 1].callback([entry], {} as IntersectionObserver)
}

beforeEach(() => {
  vi.useFakeTimers()
  observers = []
  vi.stubGlobal(
    'IntersectionObserver',
    class {
      private readonly self: Observed
      constructor(callback: IntersectionObserverCallback) {
        this.self = { callback, disconnect: vi.fn<() => void>() }
        observers.push(this.self)
      }
      observe() {}
      unobserve() {}
      disconnect() {
        this.self.disconnect()
      }
    },
  )
  decode = vi.fn(() => () => undefined)
  document.body.innerHTML = renderToString(createElement(Cerebro))
  root = document.querySelector('#cerebro') as HTMLElement
})

afterEach(() => {
  cleanup?.()
  cleanup = null
  vi.useRealTimers()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('a entrada', () => {
  it('abaixo da tela: rebobina (linhas e ondas escondidas, contador em 0) e espera a arte entrar', () => {
    place(window.innerHeight + 200)
    mount()
    expect(hidden(rows())).toEqual([true, true, true, true, true, true])
    expect(hidden(waves())).toEqual([true, true, true, true, true, false])
    expect(counter()).toBe('0')
    expect(moon().dataset.facts).toBe('0')
    expect(observers).toHaveLength(1)
    // Pouco à vista ainda não começa.
    enter(0.1)
    vi.advanceTimersByTime(3000)
    expect(counter()).toBe('0')
  })

  it('ao entrar, cada linha chega em 150 + i × 320 ms com a onda dela, o contador anda e a frase se resolve em 600 ms', () => {
    place(window.innerHeight + 200)
    mount()
    enter()
    expect(observers[0].disconnect).toHaveBeenCalled()
    vi.advanceTimersByTime(ENTRANCE.firstMs - 1)
    expect(counter()).toBe('0')
    vi.advanceTimersByTime(1)
    expect(hidden(rows())).toEqual([false, true, true, true, true, true])
    expect(hidden(waves()).slice(0, 5)).toEqual([false, true, true, true, true])
    expect(counter()).toBe('1')
    expect(decode).toHaveBeenCalledTimes(1)
    expect(decode.mock.calls[0][0]).toBe(rows()[0].querySelector('[data-fact-text]'))
    expect(decode.mock.calls[0][1]).toEqual({ ms: DECODE.fact })
    vi.advanceTimersByTime(ENTRANCE.stepMs * 2)
    expect(counter()).toBe('3')
    vi.advanceTimersByTime(ENTRANCE.stepMs * 2)
    expect(counter()).toBe('5')
    expect(moon().dataset.facts).toBe('5')
    expect(hidden(rows())).toEqual([false, false, false, false, false, true])
    // A linha do que falta vem por último, e não se resolve.
    vi.advanceTimersByTime(ENTRANCE.stepMs)
    expect(hidden(rows())).toEqual([false, false, false, false, false, false])
    expect(decode).toHaveBeenCalledTimes(FACTS.length)
    vi.advanceTimersByTime(5000)
    expect(root.querySelector('[data-off]')).toBeNull()
    expect(rows().map((row) => row.style.height)).toEqual(['', '', '', '', '', ''])
  })

  it('o texto de verdade nunca sai do DOM enquanto as linhas chegam', () => {
    place(window.innerHeight + 200)
    mount()
    const texts = () => rows().map((row) => row.querySelector('[data-fact-text]')?.textContent)
    const expected = [...FACTS.map((f) => f.text), GAP.text]
    expect(texts()).toEqual(expected)
    enter()
    for (let t = 0; t < 2600; t += 100) {
      vi.advanceTimersByTime(100)
      expect(texts()).toEqual(expected)
    }
  })

  it('já à vista ao ligar (âncora, recarga): fica como o servidor desenhou, sem esconder nada', () => {
    place(120)
    mount()
    expect(root.querySelector('[data-off]')).toBeNull()
    expect(counter()).toBe('5')
    expect(observers).toHaveLength(0)
    vi.advanceTimersByTime(3000)
    expect(decode).not.toHaveBeenCalled()
  })

  it('com menos movimento: nada esconde, nada se resolve', () => {
    place(window.innerHeight + 200)
    mount(REDUCED)
    expect(root.querySelector('[data-off]')).toBeNull()
    expect(counter()).toBe('5')
    expect(observers).toHaveLength(0)
  })

  it('desligar no meio mostra o estado final e cancela o que faltava', () => {
    place(window.innerHeight + 200)
    mount()
    enter()
    vi.advanceTimersByTime(ENTRANCE.firstMs + ENTRANCE.stepMs)
    expect(counter()).toBe('2')
    cleanup?.()
    cleanup = null
    expect(root.querySelector('[data-off]')).toBeNull()
    expect(counter()).toBe('5')
    const calls = decode.mock.calls.length
    vi.advanceTimersByTime(5000)
    expect(decode.mock.calls.length).toBe(calls)
  })
})

describe('"Me contar"', () => {
  it('a linha do que falta vira a sexta informação, com a origem; a lua enche, o contador marca 6, o botão sai e o foco vai para a linha', () => {
    place(120)
    mount()
    const gap = root.querySelector('[data-fact-gap]') as HTMLElement
    tellButton()?.click()
    expect(root.querySelector('[data-fact-gap]')).toBeNull()
    expect(gap.hasAttribute('data-fact')).toBe(true)
    expect(gap.querySelector('[data-fact-text]')?.textContent).toBe('Sábado, das 9h às 13h.')
    expect(gap.querySelector('[data-fact-source]')?.textContent).toBe('conversa')
    expect(tellButton()).toBeNull()
    expect(root.querySelectorAll('[data-fact]')).toHaveLength(6)
    expect(counter()).toBe('6')
    expect(moon().dataset.facts).toBe('6')
    expect(moon().querySelector('figcaption')?.textContent).toBe('Cérebro · 6 informações')
    expect(document.activeElement).toBe(gap)
    expect(gap.tabIndex).toBe(-1)
    expect(status().textContent).toBe('Anotado: sábado, das 9h às 13h. O Cérebro tem 6 informações.')
    expect(status().getAttribute('role')).toBe('status')
    // A frase nova se resolve de 0s e 1s em 900 ms.
    expect(decode).toHaveBeenCalledTimes(1)
    expect(decode.mock.calls[0][0]).toBe(gap.querySelector('[data-fact-text]'))
    expect(decode.mock.calls[0][1]).toEqual({ ms: DECODE.tell })
  })

  it('com menos movimento: o mesmo, na hora, sem resolver', () => {
    place(120)
    mount(REDUCED)
    tellButton()?.click()
    expect(counter()).toBe('6')
    expect(root.querySelectorAll('[data-fact]')).toHaveLength(6)
    expect(status().textContent).toBe(GAP.status)
    expect(decode).not.toHaveBeenCalled()
  })

  it('no meio da entrada: termina a entrada e conta a sexta', () => {
    place(window.innerHeight + 200)
    mount()
    enter()
    vi.advanceTimersByTime(ENTRANCE.firstMs)
    tellButton()?.click()
    expect(root.querySelector('[data-off]')).toBeNull()
    expect(counter()).toBe('6')
    vi.advanceTimersByTime(5000)
    expect(counter()).toBe('6')
  })

  it('depois de contar, sem violações do axe', async () => {
    place(120)
    mount()
    tellButton()?.click()
    vi.useRealTimers()
    const results = await axe.run(document.body, {
      runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
      rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
    })
    expect(results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
  })
})

describe('com o decode de verdade', () => {
  it('depois da entrada, cada linha tem exatamente o texto final e nenhum span sobrando', async () => {
    place(window.innerHeight + 200)
    cleanup = enhanceCerebro(root, FULL)
    enter()
    vi.advanceTimersByTime(6000)
    for (const [index, row] of rows().slice(0, 5).entries()) {
      const text = row.querySelector('[data-fact-text]') as HTMLElement
      expect(text.textContent).toBe(FACTS[index].text)
      expect(text.children).toHaveLength(0)
    }
  })
})
