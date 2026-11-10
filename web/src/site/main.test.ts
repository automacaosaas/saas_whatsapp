import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EnhanceContext, EnhanceName, Enhancer } from './enhance/types'
import { FULL_LAYOUT_CLASS, ISLAND_MARGIN, NEAR_MARGIN, boot, settleAnchors } from './main'

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

/** Um realce de mentira que anota cada vez que liga e desliga. */
function fakeEnhancer() {
  const log: string[] = []
  const enhance = vi.fn<Enhancer>((root, ctx) => {
    log.push(`on:${root.id}:${ctx.motion}`)
    return () => log.push(`off:${root.id}`)
  })
  return { enhance, log, loader: () => Promise.resolve({ default: enhance }) }
}

/** IntersectionObserver de mentira: o teste diz quando cada elemento entra. */
class FakeObserver {
  static all: FakeObserver[] = []
  targets = new Set<Element>()
  private readonly callback: IntersectionObserverCallback
  readonly options: IntersectionObserverInit
  constructor(callback: IntersectionObserverCallback, options: IntersectionObserverInit = {}) {
    this.callback = callback
    this.options = options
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
  static enter(el: Element) {
    for (const o of FakeObserver.all.filter((x) => x.targets.has(el))) {
      o.callback([{ target: el, isIntersecting: true } as IntersectionObserverEntry], o as unknown as IntersectionObserver)
    }
  }
}

const flush = () => new Promise((resolve) => setTimeout(resolve, 5))

beforeEach(() => {
  document.body.innerHTML = ''
  FakeObserver.all = []
})

afterEach(() => {
  vi.unstubAllGlobals()
  window.location.hash = ''
})

describe('cliente do site (main.ts)', () => {
  it('sem IntersectionObserver, os realces de perto ligam na hora; os de folga, depois do load', async () => {
    document.body.innerHTML = `
      <section id="r" data-enhance="reveal"></section>
      <div id="h" data-enhance="hero"></div>
      <main id="f" data-enhance="fio"></main>`
    const reveal = fakeEnhancer()
    const hero = fakeEnhancer()
    const fio = fakeEnhancer()
    const stop = boot(document, {
      enhancers: { reveal: reveal.loader, hero: hero.loader, fio: fio.loader },
      context: () => FULL,
      watch: () => () => undefined,
    })
    await flush()
    expect(reveal.log).toEqual(['on:r:full'])
    expect(hero.log).toEqual(['on:h:full'])
    expect(fio.log).toEqual(['on:f:full'])
    stop()
    expect([...reveal.log, ...hero.log, ...fio.log]).toEqual(['on:r:full', 'off:r', 'on:h:full', 'off:h', 'on:f:full', 'off:f'])
  })

  it('com IntersectionObserver, cada raiz espera chegar perto da tela; a ilha, a uma tela de distância', async () => {
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    document.body.innerHTML = `
      <section id="chat" data-enhance="chat"></section>
      <div id="ilha" data-island="comoFunciona"></div>`
    const chat = fakeEnhancer()
    const hydrate = vi.fn(() => Promise.resolve())
    boot(document, { enhancers: { chat: chat.loader }, hydrate, context: () => FULL, watch: () => () => undefined })
    await flush()
    expect(chat.log).toEqual([])
    expect(hydrate).not.toHaveBeenCalled()
    expect(FakeObserver.all.map((o) => o.options.rootMargin).sort()).toEqual([ISLAND_MARGIN, NEAR_MARGIN].sort())

    const section = document.getElementById('chat') as HTMLElement
    const island = document.getElementById('ilha') as HTMLElement
    FakeObserver.enter(section)
    FakeObserver.enter(island)
    await flush()
    expect(chat.log).toEqual(['on:chat:full'])
    expect(hydrate).toHaveBeenCalledExactlyOnceWith(island, 'comoFunciona')
    // Entrar de novo não liga outra vez.
    FakeObserver.enter(section)
    await flush()
    expect(chat.enhance).toHaveBeenCalledTimes(1)
  })

  it('endereço apontando para dentro da raiz (#instalar): liga já, sem esperar a rolagem', async () => {
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    document.body.innerHTML = `<section id="faq" data-enhance="faq"><details><summary>Tem app?</summary><p id="instalar">Tem.</p></details></section>`
    window.location.hash = '#instalar'
    const faq = fakeEnhancer()
    boot(document, { enhancers: { faq: faq.loader }, context: () => FULL, watch: () => () => undefined })
    await flush()
    expect(faq.log).toEqual(['on:faq:full'])
  })

  it('uma raiz dentro de outra com o mesmo realce não liga duas vezes', async () => {
    document.body.innerHTML = `<main id="fora" data-enhance="fio"><span id="dentro" data-enhance="fio"></span></main>`
    const fio = fakeEnhancer()
    boot(document, { enhancers: { fio: fio.loader }, context: () => FULL, watch: () => () => undefined })
    await flush()
    expect(fio.log).toEqual(['on:fora:full'])
  })

  it('um realce que falha não derruba os outros (nem a página)', async () => {
    document.body.innerHTML = `
      <section id="a" data-enhance="nexo"></section>
      <section id="b" data-enhance="reveal"></section>
      <section id="c" data-enhance="chat"></section>
      <section id="d" data-enhance="inexistente"></section>`
    const ok = fakeEnhancer()
    const broken: Enhancer = () => {
      throw new Error('quebrou')
    }
    const error = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    boot(document, {
      enhancers: {
        nexo: () => Promise.reject(new Error('sem rede')),
        reveal: () => Promise.resolve({ default: broken }),
        chat: ok.loader,
      },
      context: () => FULL,
      watch: () => () => undefined,
    })
    await flush()
    expect(ok.log).toEqual(['on:c:full'])
    error.mockRestore()
  })

  it('trocar "reduzir movimento" com a página aberta religa cada realce com o contexto novo', async () => {
    document.body.innerHTML = `<section id="r" data-enhance="reveal"></section>`
    const reveal = fakeEnhancer()
    let change: ((ctx: EnhanceContext) => void) | null = null
    const unwatch = vi.fn()
    const stop = boot(document, {
      enhancers: { reveal: reveal.loader },
      context: () => FULL,
      watch: (onChange) => {
        change = onChange
        return unwatch
      },
    })
    await flush()
    ;(change as unknown as (ctx: EnhanceContext) => void)(REDUCED)
    expect(reveal.log).toEqual(['on:r:full', 'off:r', 'on:r:reduced'])
    stop()
    expect(unwatch).toHaveBeenCalledOnce()
    expect(reveal.log.at(-1)).toBe('off:r')
  })

  it('cada nome de realce tem quando ligar', async () => {
    const { SCHEDULE } = await import('./main')
    const names: EnhanceName[] = ['hero', 'fio', 'reveal', 'nexo', 'chat', 'faq', 'launcher']
    expect(Object.keys(SCHEDULE).sort()).toEqual([...names].sort())
    expect(SCHEDULE.hero).toBe('idle')
  })
})

describe('âncoras da própria página', () => {
  afterEach(() => {
    document.documentElement.classList.remove(FULL_LAYOUT_CLASS)
    document.body.innerHTML = ''
  })

  it('um clique num link #seção faz as seções abaixo da dobra se desenharem inteiras antes do pulo', () => {
    document.body.innerHTML = '<a id="ir" href="#planos"><span>Planos</span></a><a id="topo" href="#">Topo</a><a id="app" href="/entrar">Entrar</a>'
    // Sem # no endereço (outro teste pode ter deixado um).
    history.replaceState(null, '', '/')
    document.documentElement.classList.remove(FULL_LAYOUT_CLASS)
    const stop = settleAnchors(document)
    const html = document.documentElement
    document.getElementById('app')?.addEventListener('click', (e) => e.preventDefault())
    document.getElementById('app')?.click()
    expect(html.classList.contains(FULL_LAYOUT_CLASS)).toBe(false)
    document.getElementById('topo')?.click()
    expect(html.classList.contains(FULL_LAYOUT_CLASS)).toBe(false)
    document.querySelector('#ir span')?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    expect(html.classList.contains(FULL_LAYOUT_CLASS)).toBe(true)
    stop()
  })

  it('a página que já abre com um # no endereço se desenha inteira na hora', () => {
    history.replaceState(null, '', '/#perguntas')
    const stop = settleAnchors(document)
    expect(document.documentElement.classList.contains(FULL_LAYOUT_CLASS)).toBe(true)
    stop()
    history.replaceState(null, '', '/')
  })
})
