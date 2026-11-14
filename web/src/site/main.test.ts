import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EnhanceContext, Enhancer } from './enhance/types'
import { INTRO_SEEN_KEY } from './hero/config'
import { AT_PROPERTY_CLASS, ENHANCERS, FULL_LAYOUT_CLASS, ISLAND_MARGIN, JS_ON_CLASS, NEAR_MARGIN, SCHEDULE, boot, clientName, enhanceNames, primePage, scheduleOf, sectionLoaders, settleAnchors } from './main'
import type { Loader } from './main'

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

/** Um realce de mentira que anota cada vez que liga e desliga. */
function fakeEnhancer(tag = '') {
  const log: string[] = []
  const enhance = vi.fn<Enhancer>((root, ctx) => {
    log.push(`on:${tag}${root.id}:${ctx.motion}`)
    return () => log.push(`off:${tag}${root.id}`)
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
const quiet = { context: () => FULL, watch: () => () => undefined }

beforeEach(() => {
  document.body.innerHTML = ''
  FakeObserver.all = []
})

afterEach(() => {
  vi.unstubAllGlobals()
  window.location.hash = ''
})

describe('o registro dos realces', () => {
  it('a fundação entrega hero, scrub, reveal, tilt e faq; só o herói espera a folga do navegador', () => {
    for (const name of ['hero', 'scrub', 'reveal', 'tilt', 'faq']) expect(ENHANCERS[name], name).toBeTypeOf('function')
    expect(SCHEDULE).toEqual({ hero: 'idle' })
    expect(scheduleOf('hero')).toBe('idle')
    expect(scheduleOf('scrub')).toBe('near')
    expect(scheduleOf('nota')).toBe('near')
  })

  it('o cliente de uma seção é achado pelo nome do arquivo', () => {
    expect(clientName('./sections/tudo/notaClient.ts')).toBe('nota')
    expect(clientName('./sections/cerebro/cerebroClient.ts')).toBe('cerebro')
    expect(clientName('./sections/comecar/faceClient.ts')).toBe('face')
    expect(clientName('./sections/comecar/chatClient.test.ts')).toBeNull()
    expect(clientName('./sections/comecar/copy.ts')).toBeNull()
    const loader: Loader = () => Promise.resolve({ default: () => () => undefined })
    const found = sectionLoaders({ './sections/tudo/notaClient.ts': loader, './sections/x/heroClient.ts': loader, './sections/x/util.ts': loader })
    // Um cliente de seção nunca toma o lugar de um realce da fundação.
    expect(Object.keys(found)).toEqual(['nota'])
  })

  it('os clientes que já existem nas pastas das seções entram no registro (um que não existe não quebra nada)', () => {
    // Hoje a pasta `comecar` tem o chatClient.ts; os outros chegam com as seções.
    expect(ENHANCERS.chat).toBeTypeOf('function')
    expect(ENHANCERS.inexistente).toBeUndefined()
  })

  it('data-enhance aceita uma lista separada por espaços, sem repetir', () => {
    expect(enhanceNames('hero scrub')).toEqual(['hero', 'scrub'])
    expect(enhanceNames('  tilt   tilt reveal ')).toEqual(['tilt', 'reveal'])
    expect(enhanceNames(undefined)).toEqual([])
  })
})

describe('cliente do site (main.ts)', () => {
  it('sem IntersectionObserver, os realces de perto ligam na hora; o herói, depois do load', async () => {
    document.body.innerHTML = `
      <section id="r" data-enhance="reveal"></section>
      <div id="h" data-enhance="hero scrub" data-scrub="hero"></div>`
    const reveal = fakeEnhancer()
    const hero = fakeEnhancer('hero:')
    const scrub = fakeEnhancer('scrub:')
    const stop = boot(document, { enhancers: { reveal: reveal.loader, hero: hero.loader, scrub: scrub.loader }, ...quiet })
    await flush()
    expect(reveal.log).toEqual(['on:r:full'])
    // Os dois nomes da lista ligam no mesmo elemento.
    expect(hero.log).toEqual(['on:hero:h:full'])
    expect(scrub.log).toEqual(['on:scrub:h:full'])
    stop()
    expect([...reveal.log, ...hero.log, ...scrub.log]).toEqual(['on:r:full', 'off:r', 'on:hero:h:full', 'off:hero:h', 'on:scrub:h:full', 'off:scrub:h'])
  })

  it('um realce de seção (nota) liga pelo nome; nome desconhecido é ignorado', async () => {
    document.body.innerHTML = `<div id="n" data-enhance="nota tilt"></div><div id="x" data-enhance="inexistente"></div>`
    const nota = fakeEnhancer('nota:')
    const tilt = fakeEnhancer('tilt:')
    boot(document, { enhancers: { nota: nota.loader, tilt: tilt.loader }, ...quiet })
    await flush()
    expect(nota.log).toEqual(['on:nota:n:full'])
    expect(tilt.log).toEqual(['on:tilt:n:full'])
  })

  it('com IntersectionObserver, cada raiz espera chegar perto da tela', async () => {
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    document.body.innerHTML = `<section id="chat" data-enhance="chat"></section>`
    const chat = fakeEnhancer()
    boot(document, { enhancers: { chat: chat.loader }, ...quiet })
    await flush()
    expect(chat.log).toEqual([])
    expect(FakeObserver.all.map((o) => o.options.rootMargin)).toEqual([NEAR_MARGIN])
    const section = document.getElementById('chat') as HTMLElement
    FakeObserver.enter(section)
    await flush()
    expect(chat.log).toEqual(['on:chat:full'])
    FakeObserver.enter(section)
    await flush()
    expect(chat.enhance).toHaveBeenCalledTimes(1)
  })

  it('a página ganha a classe js-on assim que o script roda (os controles [data-js-only] só aparecem com ela)', () => {
    document.documentElement.classList.remove(JS_ON_CLASS)
    document.body.innerHTML = '<main></main>'
    const stop = boot(document, quiet)
    expect(JS_ON_CLASS).toBe('js-on')
    expect(document.documentElement.classList.contains(JS_ON_CLASS)).toBe(true)
    stop()
  })

  it('um toque numa situação antes de a ilha hidratar fica anotado (data-pending-pick); depois de hidratada, não', async () => {
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    document.body.innerHTML = `<div id="ilha" data-island="acao"><button data-scene-pick="pix"><span id="texto">Cobrança no Pix</span></button><button id="outro">Você</button></div>`
    const hydrate = vi.fn(() => Promise.resolve())
    boot(document, { hydrate, ...quiet })
    const island = document.getElementById('ilha') as HTMLElement
    document.getElementById('outro')?.click()
    expect(island.dataset.pendingPick).toBeUndefined()
    document.getElementById('texto')?.click()
    expect(island.dataset.pendingPick).toBe('pix')
    delete island.dataset.pendingPick
    island.dataset.hydrated = 'true'
    document.getElementById('texto')?.click()
    expect(island.dataset.pendingPick).toBeUndefined()
    await flush()
  })

  it('se a ilha não carrega, ela ganha data-island-failed (os controles dela saem da tela)', async () => {
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    document.body.innerHTML = `<div id="ilha" data-island="acao"><button data-js-only="">Cliente pede horário</button></div>`
    const hydrate = vi.fn(() => Promise.reject(new Error('sem rede')))
    boot(document, { hydrate, ...quiet })
    const island = document.getElementById('ilha') as HTMLElement
    expect(island.dataset.islandFailed).toBeUndefined()
    FakeObserver.enter(island)
    await flush()
    expect(island.dataset.islandFailed).toBe('true')
  })

  it('com economia de dados a ilha não hidrata ao chegar perto da tela, só quando a pessoa mexe nela', async () => {
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    FakeObserver.all = []
    document.body.innerHTML = `<div id="ilha" data-island="acao"><button id="dentro">Cliente pede horário</button></div>`
    const hydrate = vi.fn(() => Promise.resolve())
    boot(document, { hydrate, context: () => ({ ...FULL, saveData: true }), watch: () => () => undefined })
    const island = document.getElementById('ilha') as HTMLElement
    expect(FakeObserver.all).toHaveLength(0)
    await flush()
    expect(hydrate).not.toHaveBeenCalled()
    document.getElementById('dentro')?.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    await flush()
    expect(hydrate).toHaveBeenCalledExactlyOnceWith(island, 'acao')
  })

  it('a ilha hidrata quando a própria caixa cruza a tela (margem 0), uma vez só', async () => {
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    FakeObserver.all = []
    document.body.innerHTML = `<div id="ilha" data-island="acao"><button id="dentro">Cliente pede horário</button></div>`
    const hydrate = vi.fn(() => Promise.resolve())
    boot(document, { hydrate, ...quiet })
    await flush()
    expect(hydrate).not.toHaveBeenCalled()
    expect(ISLAND_MARGIN).toBe('0px')
    expect(FakeObserver.all.map((o) => o.options.rootMargin)).toEqual([ISLAND_MARGIN])
    const island = document.getElementById('ilha') as HTMLElement
    FakeObserver.enter(island)
    await flush()
    expect(hydrate).toHaveBeenCalledExactlyOnceWith(island, 'acao')
    // Depois disso, um toque ou o foco não hidratam de novo.
    island.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    document.getElementById('dentro')?.focus()
    await flush()
    expect(hydrate).toHaveBeenCalledTimes(1)
  })

  it('a ilha também hidrata no primeiro toque ou foco dentro dela, antes de cruzar a tela', async () => {
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    for (const act of ['pointerdown', 'focusin'] as const) {
      FakeObserver.all = []
      document.body.innerHTML = `<div id="ilha" data-island="acao"><button id="dentro">Marcar</button></div>`
      const hydrate = vi.fn(() => Promise.resolve())
      const stop = boot(document, { hydrate, ...quiet })
      const island = document.getElementById('ilha') as HTMLElement
      const inside = document.getElementById('dentro') as HTMLElement
      if (act === 'pointerdown') inside.dispatchEvent(new Event('pointerdown', { bubbles: true }))
      else inside.focus()
      await flush()
      expect(hydrate, act).toHaveBeenCalledExactlyOnceWith(island, 'acao')
      // O observador da ilha é solto: entrar na tela depois não hidrata outra vez.
      FakeObserver.enter(island)
      await flush()
      expect(hydrate).toHaveBeenCalledTimes(1)
      stop()
    }
  })

  it('endereço apontando para dentro da raiz (#instalar): liga já, sem esperar a rolagem', async () => {
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    document.body.innerHTML = `<section id="faq" data-enhance="faq"><details><summary>Tem app?</summary><p id="instalar">Tem.</p></details></section>`
    window.location.hash = '#instalar'
    const faq = fakeEnhancer()
    boot(document, { enhancers: { faq: faq.loader }, ...quiet })
    await flush()
    expect(faq.log).toEqual(['on:faq:full'])
  })

  it('uma raiz dentro de outra com o mesmo realce não liga duas vezes', async () => {
    document.body.innerHTML = `<main id="fora" data-enhance="reveal scrub"><span id="dentro" data-enhance="reveal"></span></main>`
    const reveal = fakeEnhancer()
    boot(document, { enhancers: { reveal: reveal.loader, scrub: fakeEnhancer().loader }, ...quiet })
    await flush()
    expect(reveal.log).toEqual(['on:fora:full'])
  })

  it('um realce que falha não derruba os outros (nem a página)', async () => {
    document.body.innerHTML = `
      <section id="a" data-enhance="nota"></section>
      <section id="b" data-enhance="reveal"></section>
      <section id="c" data-enhance="chat"></section>`
    const ok = fakeEnhancer()
    const broken: Enhancer = () => {
      throw new Error('quebrou')
    }
    const error = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    boot(document, {
      enhancers: { nota: () => Promise.reject(new Error('sem rede')), reveal: () => Promise.resolve({ default: broken }), chat: ok.loader },
      ...quiet,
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
})

describe('âncoras da própria página', () => {
  afterEach(() => {
    document.documentElement.classList.remove(FULL_LAYOUT_CLASS)
    document.body.innerHTML = ''
  })

  it('um clique num link #seção faz as seções abaixo da dobra se desenharem inteiras antes do pulo', () => {
    document.body.innerHTML = '<a id="ir" href="#planos"><span>Planos</span></a><a id="topo" href="#">Topo</a><a id="app" href="/entrar">Entrar</a>'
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

describe('antes do primeiro realce (primePage)', () => {
  afterEach(() => {
    document.documentElement.classList.remove(AT_PROPERTY_CLASS)
    sessionStorage.clear()
    document.body.innerHTML = ''
  })

  it('marca a página quando o navegador sabe animar @property (o brilho do botão só existe com a marca)', () => {
    vi.stubGlobal('CSS', { registerProperty: () => undefined })
    primePage(document)
    expect(document.documentElement.classList.contains(AT_PROPERTY_CLASS)).toBe(true)
  })

  it('sem @property, a página fica sem a marca', () => {
    vi.stubGlobal('CSS', {})
    primePage(document)
    expect(document.documentElement.classList.contains(AT_PROPERTY_CLASS)).toBe(false)
  })

  it('segunda visita na mesma aba (build do app): o palco do herói já nasce pronto, sem esperar o realce', () => {
    document.body.innerHTML = '<div id="palco" data-enhance="hero scrub"></div>'
    const stage = document.getElementById('palco') as HTMLElement
    primePage(document)
    expect(stage.dataset.phase).toBeUndefined()
    sessionStorage.setItem(INTRO_SEEN_KEY, '1')
    primePage(document)
    expect(stage.dataset.phase).toBe('done')
  })

  it('o boot faz as duas coisas antes de ligar os realces', async () => {
    vi.stubGlobal('CSS', { registerProperty: () => undefined })
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    sessionStorage.setItem(INTRO_SEEN_KEY, '1')
    document.body.innerHTML = '<div id="palco" data-enhance="hero"></div>'
    const seen: (string | undefined)[] = []
    const stop = boot(document, {
      ...quiet,
      enhancers: {
        hero: () =>
          Promise.resolve({
            default: (root) => {
              seen.push(root.dataset.phase)
              return () => undefined
            },
          }),
      },
    })
    expect(document.documentElement.classList.contains(AT_PROPERTY_CLASS)).toBe(true)
    expect((document.getElementById('palco') as HTMLElement).dataset.phase).toBe('done')
    stop()
  })
})
