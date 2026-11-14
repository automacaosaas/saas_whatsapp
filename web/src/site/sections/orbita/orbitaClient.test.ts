import { createElement } from 'react'
import { renderToString } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EnhanceContext } from '../../enhance/types'
import { Orbita } from './Orbita'
import enhance, { ORBIT_ENTER_RATIO } from './orbitaClient'

// O realce `orbita`: só os estados do palco (o CSS gira). A entrada só toca se o palco começou fora da tela; com o
// palco já à vista, gira de onde está (a partir de 768 px) ou espera sair da tela (celular). Fora da tela e com a aba
// escondida, para. O botão pausa e retoma. Menos movimento, economia de dados e navegador sem trigonometria no CSS:
// nada liga.

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }

type Observed = { callback: IntersectionObserverCallback; options?: IntersectionObserverInit; target?: Element; disconnect: () => void }
let observers: Observed[] = []
let root: HTMLElement
let cleanup: (() => void) | null = null
let wide = true
let supports = true

const stage = () => root.querySelector('[data-orbit-stage]') as HTMLElement
const button = () => root.querySelector('button[data-orbit-toggle]') as HTMLButtonElement
const mount = (ctx: EnhanceContext = FULL) => {
  cleanup = enhance(root, ctx)
}
function see(isIntersecting: boolean, intersectionRatio = isIntersecting ? 1 : 0) {
  const entry = { isIntersecting, intersectionRatio } as IntersectionObserverEntry
  observers[observers.length - 1].callback([entry], {} as IntersectionObserver)
}
function setHidden(hidden: boolean) {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (hidden ? 'hidden' : 'visible') })
  document.dispatchEvent(new Event('visibilitychange'))
}

beforeEach(() => {
  observers = []
  wide = true
  supports = true
  vi.stubGlobal(
    'IntersectionObserver',
    class {
      private readonly self: Observed
      constructor(callback: IntersectionObserverCallback, options?: IntersectionObserverInit) {
        this.self = { callback, options, disconnect: vi.fn<() => void>() }
        observers.push(this.self)
      }
      observe(target: Element) {
        this.self.target = target
      }
      unobserve() {}
      disconnect() {
        this.self.disconnect()
      }
    },
  )
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('min-width: 768px') ? wide : false }))
  Object.defineProperty(window, 'CSS', { configurable: true, value: { supports: () => supports } })
  document.body.innerHTML = renderToString(createElement(Orbita))
  root = document.querySelector('#orbita') as HTMLElement
})

afterEach(() => {
  cleanup?.()
  cleanup = null
  vi.unstubAllGlobals()
  Reflect.deleteProperty(document, 'visibilityState')
  document.body.innerHTML = ''
})

describe('a entrada', () => {
  it('observa o palco (não a seção) e espera fora da tela com as pílulas no planeta; entra com 35% à vista', () => {
    mount()
    expect(observers).toHaveLength(1)
    expect(observers[0].target).toBe(stage())
    expect(observers[0].options?.threshold).toEqual([0, ORBIT_ENTER_RATIO])
    expect(stage().dataset.orbit).toBeUndefined()
    see(false)
    expect(stage().dataset.orbit).toBe('ready')
    expect(stage().hasAttribute('data-orbit-off')).toBe(true)
    expect(button().hidden).toBe(true)
    see(true, 0.1)
    expect(stage().dataset.orbit).toBe('ready')
    see(true, ORBIT_ENTER_RATIO)
    expect(stage().dataset.orbit).toBe('run')
    expect(stage().hasAttribute('data-orbit-off')).toBe(false)
    expect(button().hidden).toBe(false)
  })

  it('a entrada toca uma vez: sair e voltar só para e retoma o giro', () => {
    mount()
    see(false)
    see(true, 0.6)
    see(false)
    expect(stage().dataset.orbit).toBe('run')
    expect(stage().hasAttribute('data-orbit-off')).toBe(true)
    see(true, 0.6)
    expect(stage().dataset.orbit).toBe('run')
    expect(stage().hasAttribute('data-orbit-off')).toBe(false)
  })

  it('a partir de 768 px, com o palco já à vista: gira de onde está, sem a entrada', () => {
    mount()
    see(true, 0.8)
    expect(stage().dataset.orbit).toBe('spin')
    expect(button().hidden).toBe(false)
  })

  it('no celular, com o palco já à vista: as fileiras ficam; quando ele sai da tela, a órbita se arma', () => {
    wide = false
    mount()
    see(true, 0.8)
    expect(stage().dataset.orbit).toBeUndefined()
    expect(button().hidden).toBe(true)
    see(false)
    expect(stage().dataset.orbit).toBe('ready')
    see(true, 0.5)
    expect(stage().dataset.orbit).toBe('run')
  })
})

describe('parar e pausar', () => {
  it('com a aba escondida, para; de volta, segue', () => {
    mount()
    see(false)
    see(true, 1)
    setHidden(true)
    expect(stage().hasAttribute('data-orbit-off')).toBe(true)
    setHidden(false)
    expect(stage().hasAttribute('data-orbit-off')).toBe(false)
  })

  it('o botão alterna `aria-pressed` e `data-orbit-paused`', () => {
    mount()
    see(false)
    see(true, 1)
    button().click()
    expect(button().getAttribute('aria-pressed')).toBe('true')
    expect(stage().hasAttribute('data-orbit-paused')).toBe(true)
    button().click()
    expect(button().getAttribute('aria-pressed')).toBe('false')
    expect(stage().hasAttribute('data-orbit-paused')).toBe(false)
  })

  it('desligar devolve a versão parada do servidor', () => {
    mount()
    see(false)
    see(true, 1)
    button().click()
    cleanup?.()
    cleanup = null
    expect(stage().dataset.orbit).toBeUndefined()
    expect(stage().hasAttribute('data-orbit-off')).toBe(false)
    expect(stage().hasAttribute('data-orbit-paused')).toBe(false)
    expect(button().hidden).toBe(true)
    expect(button().getAttribute('aria-pressed')).toBe('false')
    expect(observers[0].disconnect).toHaveBeenCalled()
  })
})

describe('quando nada liga', () => {
  it.each([
    ['menos movimento', { ...FULL, motion: 'reduced' as const }],
    ['economia de dados', { ...FULL, saveData: true }],
  ])('%s: nenhum observador, nenhum estado, o botão escondido', (_, ctx) => {
    mount(ctx)
    expect(observers).toHaveLength(0)
    expect(stage().dataset.orbit).toBeUndefined()
    expect(button().hidden).toBe(true)
  })

  it('sem trigonometria no CSS: fica parado', () => {
    supports = false
    mount()
    expect(observers).toHaveLength(0)
    expect(stage().dataset.orbit).toBeUndefined()
    expect(button().hidden).toBe(true)
  })
})
