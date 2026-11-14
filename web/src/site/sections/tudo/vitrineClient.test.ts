import { createElement } from 'react'
import { renderToString } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EnhanceContext } from '../../enhance/types'
import { Tudo } from './Tudo'
import { VITRINE, VITRINE_DWELL_MS } from './tiles'
import enhance from './vitrineClient'

// A vitrine de "Tudo o que ela faz": a órbita (as variáveis de distância em cada tarefa), a tarefa à mostra, as setas,
// os planetas, o teclado e a troca sozinha (que para de vez no primeiro gesto). O jsdom não tem layout: as medidas da
// lista são postas à mão (cada tarefa com 500 px, a lista com 1000 px de largura, a primeira no centro com rolagem 0).

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }
const W = 500
const VIEW = 1000

type Observed = { callback: IntersectionObserverCallback }
let observers: Observed[] = []
let frames: FrameRequestCallback[] = []
let root: HTMLElement
let track: HTMLElement
let slides: HTMLElement[]
let cleanup: (() => void) | null = null

const flush = () => {
  for (const frame of frames.splice(0)) frame(0)
}
const onScreen = (ratio = 1) => {
  const entry = { isIntersecting: ratio > 0, intersectionRatio: ratio } as IntersectionObserverEntry
  observers[observers.length - 1].callback([entry], {} as IntersectionObserver)
}
/** A lista anda até `left` (o evento de rolagem e o quadro seguinte). */
const move = (left: number) => {
  track.scrollLeft = left
  track.dispatchEvent(new Event('scroll'))
  flush()
}
/** O visitante rola a lista até `left`, e a rolagem assenta. */
const scrollTo = (left: number) => {
  move(left)
  vi.advanceTimersByTime(200)
  flush()
}
const current = () => slides.findIndex((li) => li.hasAttribute('data-current'))
const dots = () => Array.from(root.querySelectorAll<HTMLButtonElement>('[data-vitrine-go]'))
const pressedDot = () => dots().findIndex((dot) => dot.getAttribute('aria-current') === 'true')
const autoButton = () => root.querySelector('[data-vitrine-auto]') as HTMLButtonElement
const step = (n: 1 | -1) => root.querySelector(`[data-vitrine-step="${n}"]`) as HTMLButtonElement

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
  observers = []
  frames = []
  vi.stubGlobal(
    'IntersectionObserver',
    class {
      constructor(callback: IntersectionObserverCallback) {
        observers.push({ callback })
      }
      observe() {}
      disconnect() {}
    },
  )
  vi.stubGlobal('ResizeObserver', undefined)
  window.requestAnimationFrame = (cb: FrameRequestCallback) => frames.push(cb)
  window.cancelAnimationFrame = () => undefined
  document.body.innerHTML = renderToString(createElement(Tudo))
  root = document.querySelector('[data-enhance="vitrine"]') as HTMLElement
  track = root.querySelector('[data-vitrine-track]') as HTMLElement
  slides = Array.from(track.querySelectorAll<HTMLElement>(':scope > li'))
  // O layout: a lista tem a metade de uma tarefa de folga de cada lado (padding), e a rolagem é programada à mão.
  Object.defineProperty(track, 'clientWidth', { configurable: true, value: VIEW })
  slides.forEach((li, i) => {
    Object.defineProperty(li, 'offsetLeft', { configurable: true, value: (VIEW - W) / 2 + i * W })
    Object.defineProperty(li, 'offsetWidth', { configurable: true, value: W })
  })
  track.scrollTo = ((options: ScrollToOptions) => move(options.left ?? 0)) as typeof track.scrollTo
})

afterEach(() => {
  cleanup?.()
  cleanup = null
  vi.useRealTimers()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('realce vitrine', () => {
  it('escreve a distância de cada tarefa até o centro e acompanha a rolagem', () => {
    cleanup = enhance(root, FULL)
    expect(slides.map((li) => li.style.getPropertyValue('--d'))).toEqual(['0.000', '1.000', '2.000', '2.500', '2.500', '2.500'])
    scrollTo(W * 1.4)
    expect(slides[1].style.getPropertyValue('--d')).toBe('-0.400')
    expect(slides[1].style.getPropertyValue('--a')).toBe('0.400')
    expect(slides[0].style.getPropertyValue('--a')).toBe('1.400')
    // A do centro é a mais perto: ela ganha data-current e o planeta dela aria-current.
    expect(current()).toBe(1)
    expect(pressedDot()).toBe(1)
  })

  it('setas, planetas e teclado levam à tarefa; a seta da ponta volta à outra ponta apagando e acendendo', () => {
    cleanup = enhance(root, FULL)
    step(1).click()
    expect(current()).toBe(1)
    expect(track.scrollLeft).toBe(W)
    dots()[4].click()
    expect(current()).toBe(4)
    expect(track.scrollLeft).toBe(4 * W)
    track.dispatchEvent(new KeyboardEvent('keydown', { key: 'End', bubbles: true }))
    expect(current()).toBe(5)
    track.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true }))
    expect(current()).toBe(4)
    track.dispatchEvent(new KeyboardEvent('keydown', { key: 'Home', bubbles: true }))
    expect(current()).toBe(0)
    // Da primeira, "anterior" vai à última: apaga a lista, pula, acende.
    step(-1).click()
    expect(root.hasAttribute('data-fade')).toBe(true)
    expect(current()).toBe(0)
    vi.advanceTimersByTime(250)
    expect(current()).toBe(5)
    expect(track.scrollLeft).toBe(5 * W)
    vi.advanceTimersByTime(50)
    expect(root.hasAttribute('data-fade')).toBe(false)
  })

  it('um toque numa vizinha a traz para o centro; o foco no interruptor da nota também', () => {
    cleanup = enhance(root, FULL)
    slides[1].querySelector('.vt__float')?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    expect(current()).toBe(1)
    ;(root.querySelector('[data-nota-pick="lida"]') as HTMLButtonElement).focus()
    expect(current()).toBe(3)
  })

  it('troca sozinha a cada VITRINE_DWELL_MS só com a vitrine na tela; volta à primeira depois da sexta', () => {
    cleanup = enhance(root, FULL)
    expect(root.dataset.auto).toBe('hold')
    vi.advanceTimersByTime(VITRINE_DWELL_MS * 2)
    expect(current()).toBe(0)
    onScreen(1)
    expect(root.dataset.auto).toBe('run')
    vi.advanceTimersByTime(VITRINE_DWELL_MS)
    expect(current()).toBe(1)
    for (let i = 2; i <= 5; i++) vi.advanceTimersByTime(VITRINE_DWELL_MS)
    expect(current()).toBe(5)
    vi.advanceTimersByTime(VITRINE_DWELL_MS)
    expect(root.hasAttribute('data-fade')).toBe(true)
    vi.advanceTimersByTime(300)
    expect(current()).toBe(0)
    expect(track.scrollLeft).toBe(0)
  })

  it('fica parada com o mouse em cima, fora da tela e com a aba escondida, e continua de onde parou', () => {
    cleanup = enhance(root, FULL)
    onScreen(1)
    vi.advanceTimersByTime(VITRINE_DWELL_MS - 1000)
    track.dispatchEvent(Object.assign(new Event('pointerenter'), { pointerType: 'mouse' }))
    expect(root.dataset.auto).toBe('hold')
    vi.advanceTimersByTime(VITRINE_DWELL_MS * 3)
    expect(current()).toBe(0)
    track.dispatchEvent(new Event('pointerleave'))
    expect(root.dataset.auto).toBe('run')
    vi.advanceTimersByTime(1000)
    expect(current()).toBe(1)
    onScreen(0.2)
    expect(root.dataset.auto).toBe('hold')
    vi.advanceTimersByTime(VITRINE_DWELL_MS * 2)
    expect(current()).toBe(1)
    onScreen(1)
    Object.defineProperty(document, 'hidden', { configurable: true, value: true })
    document.dispatchEvent(new Event('visibilitychange'))
    expect(root.dataset.auto).toBe('hold')
    Object.defineProperty(document, 'hidden', { configurable: true, value: false })
    document.dispatchEvent(new Event('visibilitychange'))
    expect(root.dataset.auto).toBe('run')
  })

  it('o primeiro gesto (apertar, tecla, foco) para de vez; o pausar desliga e liga e troca o próprio nome', () => {
    cleanup = enhance(root, FULL)
    onScreen(1)
    expect(autoButton().getAttribute('aria-label')).toBe(VITRINE.pause)
    // Apertar o pausar não conta como o gesto que para de vez: ele mesmo decide.
    autoButton().dispatchEvent(new Event('pointerdown', { bubbles: true }))
    autoButton().click()
    expect(root.dataset.auto).toBe('off')
    expect(autoButton().getAttribute('aria-label')).toBe(VITRINE.play)
    vi.advanceTimersByTime(VITRINE_DWELL_MS * 2)
    expect(current()).toBe(0)
    autoButton().click()
    expect(root.dataset.auto).toBe('run')
    expect(autoButton().getAttribute('aria-label')).toBe(VITRINE.pause)
    vi.advanceTimersByTime(VITRINE_DWELL_MS)
    expect(current()).toBe(1)
    // Um toque na lista para de vez.
    track.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    expect(root.dataset.auto).toBe('off')
    vi.advanceTimersByTime(VITRINE_DWELL_MS * 2)
    expect(current()).toBe(1)
  })

  it('a roda para o lado para de vez; a roda para baixo (rolar a página) não', () => {
    cleanup = enhance(root, FULL)
    onScreen(1)
    track.dispatchEvent(Object.assign(new Event('wheel'), { deltaX: 0, deltaY: 40 }))
    expect(root.dataset.auto).toBe('run')
    track.dispatchEvent(Object.assign(new Event('wheel'), { deltaX: 30, deltaY: 2 }))
    expect(root.dataset.auto).toBe('off')
  })

  it('arrastar com o mouse rola a lista e solta na tarefa seguinte; o clique do fim do arrasto não escolhe vizinha', () => {
    cleanup = enhance(root, FULL)
    const pointer = (type: string, x: number) =>
      Object.assign(new Event(type, { bubbles: true }), { pointerType: 'mouse', button: 0, pointerId: 1, clientX: x })
    track.setPointerCapture = () => undefined
    track.releasePointerCapture = () => undefined
    const object = slides[0].querySelector('.vt__float') as HTMLElement
    object.dispatchEvent(pointer('pointerdown', 600))
    object.dispatchEvent(pointer('pointermove', 560))
    expect(root.hasAttribute('data-drag')).toBe(true)
    expect(track.scrollLeft).toBe(40)
    object.dispatchEvent(pointer('pointermove', 500))
    expect(track.scrollLeft).toBe(100)
    object.dispatchEvent(pointer('pointerup', 500))
    // Pouco mais de 40 px de arrasto: vai para a próxima, e o encaixe volta quando a rolagem assenta.
    expect(current()).toBe(1)
    expect(track.scrollLeft).toBe(W)
    slides[0].dispatchEvent(new MouseEvent('click', { bubbles: true }))
    expect(current()).toBe(1)
    vi.advanceTimersByTime(300)
    expect(root.hasAttribute('data-drag')).toBe(false)
  })

  it('a seta num botão de dentro (o interruptor da nota) não rola a lista', () => {
    cleanup = enhance(root, FULL)
    const lida = root.querySelector('[data-nota-pick="lida"]') as HTMLButtonElement
    const key = new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true, cancelable: true })
    lida.dispatchEvent(key)
    expect(key.defaultPrevented).toBe(true)
  })

  it('com menos movimento: não troca sozinha, o pausar some (data-auto="none") e as setas pulam sem rolagem suave', () => {
    const calls: ScrollToOptions[] = []
    track.scrollTo = ((options: ScrollToOptions) => {
      calls.push(options)
      move(options.left ?? 0)
    }) as typeof track.scrollTo
    cleanup = enhance(root, REDUCED)
    onScreen(1)
    expect(root.dataset.auto).toBe('none')
    vi.advanceTimersByTime(VITRINE_DWELL_MS * 3)
    expect(current()).toBe(0)
    step(1).click()
    expect(current()).toBe(1)
    expect(calls.at(-1)?.behavior).toBe('auto')
  })

  it('desligar tira os ouvintes e o estado da raiz; sem a lista, não quebra', () => {
    cleanup = enhance(root, FULL)
    onScreen(1)
    cleanup()
    cleanup = null
    expect(root.hasAttribute('data-auto')).toBe(false)
    vi.advanceTimersByTime(VITRINE_DWELL_MS * 2)
    expect(current()).toBe(0)
    step(1).click()
    expect(current()).toBe(0)
    expect(() => enhance(document.createElement('div'), FULL)()).not.toThrow()
  })
})
