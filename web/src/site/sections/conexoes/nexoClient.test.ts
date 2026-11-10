import { createElement } from 'react'
import { renderToString } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EnhanceContext } from '../../enhance/types'
import { Conexoes } from '../Conexoes'
import enhance, { SIGNAL_FADE, signalKeyframes, signalPath } from './nexoClient'
import { SIGNAL_CYCLES, SIGNAL_THRESHOLD } from './signals'

// Os sinais do nexo (docs/MIRA_SITE.md, seção 4.7): correm dos nós prontos ao centro por 3 ciclos quando o diagrama
// entra na tela, um sinal no hover, nada nos "em breve" e nada com menos movimento.

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const rect = (left: number, top: number, width: number, height: number) =>
  ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top }) as DOMRect

describe('o caminho de um sinal', () => {
  const box = rect(100, 1000, 800, 460)
  const hub = rect(440, 1170, 120, 120)

  it('no quadro largo: em linha reta, do meio do nó ao meio do robô', () => {
    expect(signalPath(rect(120, 1020, 236, 56), hub, box, true)).toEqual([
      { x: 138, y: 48 },
      { x: 400, y: 230 },
    ])
  })

  it('numa coluna: sai do topo da pílula e sobe pela espinha até o robô', () => {
    const path = signalPath(rect(400 + 100 - 160, 1600, 320, 56), hub, box, false)
    expect(path).toEqual([
      { x: 400, y: 600 },
      { x: 400, y: 280 },
    ])
  })

  it('em duas colunas: vai até a espinha e sobe (com um canto)', () => {
    const path = signalPath(rect(110, 1500, 300, 56), hub, box, false)
    expect(path).toEqual([
      { x: 310, y: 528 },
      { x: 400, y: 528 },
      { x: 400, y: 280 },
    ])
  })

  it('cada trecho leva o tempo do tamanho dele; aparece e some nas pontas', () => {
    const frames = signalKeyframes([
      { x: 0, y: 0 },
      { x: 30, y: 0 },
      { x: 30, y: 90 },
    ])
    expect(frames.map((f) => f.offset)).toEqual([0, 0.25, 1])
    expect(frames[2].transform).toBe('translate(30.0px, 90.0px)')
    expect(SIGNAL_FADE[0].opacity).toBe(0)
    expect(SIGNAL_FADE[SIGNAL_FADE.length - 1].opacity).toBe(0)
  })
})

class FakeObserver {
  static all: FakeObserver[] = []
  readonly targets = new Set<Element>()
  readonly callback: IntersectionObserverCallback
  constructor(callback: IntersectionObserverCallback) {
    this.callback = callback
    FakeObserver.all.push(this)
  }
  observe(el: Element) {
    this.targets.add(el)
  }
  disconnect() {
    this.targets.clear()
  }
  unobserve() {}
  takeRecords() {
    return []
  }
  static show(el: Element, ratio: number) {
    for (const io of FakeObserver.all) {
      if (io.targets.has(el)) {
        io.callback([{ target: el, isIntersecting: ratio > 0, intersectionRatio: ratio } as unknown as IntersectionObserverEntry], io as never)
      }
    }
  }
}

describe('o realce', () => {
  let root: HTMLElement
  const animations: { cancel: ReturnType<typeof vi.fn> }[] = []
  const animate = vi.fn(() => {
    const animation = { cancel: vi.fn(), onfinish: null, oncancel: null }
    animations.push(animation)
    return animation as unknown as Animation
  })

  beforeEach(() => {
    animations.length = 0
    animate.mockClear()
    FakeObserver.all = []
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    vi.stubGlobal('matchMedia', () => ({ matches: true }))
    Object.defineProperty(Element.prototype, 'animate', { value: animate, configurable: true, writable: true })
    document.body.innerHTML = renderToString(createElement(Conexoes))
    root = document.querySelector('#conexoes') as HTMLElement
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    delete (Element.prototype as { animate?: unknown }).animate
    document.body.innerHTML = ''
  })

  it('com menos movimento, nada anima e nada é acrescentado', () => {
    const off = enhance(root, { ...FULL, motion: 'reduced' })
    expect(root.querySelector('[data-nexo] > div[aria-hidden="true"]')).toBeNull()
    off()
    expect(animate).not.toHaveBeenCalled()
  })

  it('ao entrar na tela: 3 ciclos por nó pronto (posição e brilho) e o robô respira; uma vez só', () => {
    const off = enhance(root, FULL)
    const diagram = root.querySelector('[data-nexo]') as HTMLElement
    FakeObserver.show(diagram, SIGNAL_THRESHOLD / 2)
    expect(animate).not.toHaveBeenCalled()
    FakeObserver.show(diagram, 0.6)
    const nodes = root.querySelectorAll('[data-nexo-node]').length
    expect(nodes).toBe(6)
    expect(animate).toHaveBeenCalledTimes(SIGNAL_CYCLES * nodes * 2 + SIGNAL_CYCLES)
    // Os pontos de sinal ficam numa camada decorativa.
    const layer = diagram.querySelector(':scope > div[aria-hidden="true"]') as HTMLElement
    expect(layer.querySelectorAll('span')).toHaveLength(SIGNAL_CYCLES * nodes)
    FakeObserver.show(diagram, 1)
    expect(animate).toHaveBeenCalledTimes(SIGNAL_CYCLES * nodes * 2 + SIGNAL_CYCLES)
    off()
    expect(animations.every((a) => a.cancel.mock.calls.length > 0)).toBe(true)
    expect(diagram.querySelector(':scope > div[aria-hidden="true"]')).toBeNull()
  })

  it('o mouse numa pílula pronta manda um sinal só dela; os "em breve" não mandam nada', () => {
    const off = enhance(root, FULL)
    const node = root.querySelector('[data-nexo-node]') as HTMLElement
    node.dispatchEvent(Object.assign(new Event('pointerenter'), { pointerType: 'mouse' }))
    expect(animate).toHaveBeenCalledTimes(2)
    node.dispatchEvent(Object.assign(new Event('pointerenter'), { pointerType: 'touch' }))
    expect(animate).toHaveBeenCalledTimes(2)
    const soon = root.querySelector('[data-nexo-soon]') as HTMLElement
    soon.dispatchEvent(Object.assign(new Event('pointerenter'), { pointerType: 'mouse' }))
    expect(animate).toHaveBeenCalledTimes(2)
    off()
  })
})
