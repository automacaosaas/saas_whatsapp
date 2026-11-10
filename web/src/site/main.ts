import { readContext, watchMotion } from './enhance/prefs'
import type { EnhanceContext, EnhanceName, Enhancer } from './enhance/types'

/**
 * O cliente do site (docs/MIRA_SITE.md, anexo A.1.2): sem React no começo. Liga os realces de cada `[data-enhance]`
 * (importados sob demanda) e, para as ilhas das cenas, carrega `hydrate.tsx` (que traz o React) só quando a ilha chega
 * a uma tela de distância. Frente PLAT.
 *
 * Quando cada um liga:
 * - `hero`, `fio` e `launcher`: depois do `load`, quando o navegador folga (`requestIdleCallback`, até 1,5 s). Nada
 *   disso atrasa a primeira pintura nem o H1 (o LCP);
 * - os outros (`reveal`, `nexo`, `chat`, `faq`): quando a raiz chega a meia tela de distância, ou na hora se o
 *   endereço aponta para dentro dela (`#instalar`);
 * - as ilhas: a uma tela de distância.
 *
 * Nada aqui pode quebrar a página: o erro de um realce não derruba os outros (e só aparece no console em
 * desenvolvimento). Se a pessoa liga ou desliga "reduzir movimento" com a página aberta, cada realce é desligado e
 * ligado de novo com o contexto novo.
 */
type Loader = () => Promise<{ default: Enhancer }>

const ENHANCERS: Record<EnhanceName, Loader> = {
  hero: () => import('./hero/heroClient'),
  fio: () => import('./enhance/fio'),
  reveal: () => import('./enhance/reveal'),
  nexo: () => import('./sections/conexoes/nexoClient'),
  chat: () => import('./sections/comecar/chatClient'),
  faq: () => import('./enhance/faq'),
  launcher: () => import('./enhance/launcher'),
}

/** `idle`: depois do load, na folga do navegador. `near`: quando a raiz chega perto da tela. */
export const SCHEDULE: Record<EnhanceName, 'idle' | 'near'> = {
  hero: 'idle',
  fio: 'idle',
  launcher: 'idle',
  reveal: 'near',
  nexo: 'near',
  chat: 'near',
  faq: 'near',
}

/** A distância (margem do IntersectionObserver) em que cada coisa começa a carregar. */
export const NEAR_MARGIN = '50% 0px'
export const ISLAND_MARGIN = '100% 0px'
const IDLE_TIMEOUT_MS = 1500

export interface BootOptions {
  /** Os carregadores dos realces (os testes trocam). */
  enhancers?: Partial<Record<EnhanceName, Loader>>
  /** A hidratação das ilhas (os testes trocam). */
  hydrate?: (el: HTMLElement, name: string) => Promise<void>
  context?: () => EnhanceContext
  watch?: (onChange: (ctx: EnhanceContext) => void) => () => void
}

interface Running {
  el: HTMLElement
  enhance: Enhancer
  cleanup: () => void
}

const isEnhanceName = (value: string | undefined): value is EnhanceName =>
  value !== undefined && Object.hasOwn(ENHANCERS, value)

function report(what: string, error: unknown): void {
  if (import.meta.env.DEV) console.error(`[site] ${what}:`, error)
}

const loadIsland = (el: HTMLElement, name: string) => import('./hydrate').then(({ hydrateIsland }) => hydrateIsland(el, name))

/** A classe que faz as seções abaixo da dobra se desenharem inteiras (site.css). */
export const FULL_LAYOUT_CLASS = 'cv-full'

/**
 * Âncoras da própria página (a navegação, "Ver como funciona", o rodapé, `#instalar`): as seções abaixo da dobra só se
 * desenham perto da tela (`content-visibility`, site.css), e até lá ocupam uma altura estimada. Antes do pulo, elas
 * passam a se desenhar inteiras: o navegador calcula o destino com as alturas de verdade, e o pulo (suave) termina no
 * lugar certo. O mesmo quando a página já abre com um `#` no endereço. Devolve a função que para de ouvir.
 */
export function settleAnchors(doc: Document): () => void {
  const full = () => doc.documentElement.classList.add(FULL_LAYOUT_CLASS)
  if ((doc.defaultView?.location.hash.length ?? 0) > 1) full()
  const onClick = (event: Event) => {
    const link = (event.target as Element | null)?.closest?.('a[href^="#"]')
    if (link && (link.getAttribute('href') ?? '').length > 1) full()
  }
  doc.addEventListener('click', onClick, true)
  return () => doc.removeEventListener('click', onClick, true)
}

/** Liga o site. Devolve a função que desliga tudo (os testes usam; a página nunca chama). */
export function boot(doc: Document = document, options: BootOptions = {}): () => void {
  const win = doc.defaultView
  const unsettle = settleAnchors(doc)
  const loaders: Record<EnhanceName, Loader> = { ...ENHANCERS, ...options.enhancers }
  const hydrate = options.hydrate ?? loadIsland
  const context = options.context ?? readContext
  let ctx = context()
  const running: Running[] = []
  const observers: IntersectionObserver[] = []
  const timers: (() => void)[] = []
  let stopped = false

  /** Roda `run` quando o navegador folga depois do load (ou na hora, num navegador sem as duas coisas). */
  const whenIdle = (run: () => void) => {
    if (!win) return run()
    const idle = () => {
      if (typeof requestIdleCallback === 'function') {
        const id = requestIdleCallback(run, { timeout: IDLE_TIMEOUT_MS })
        timers.push(() => cancelIdleCallback(id))
      } else {
        const id = setTimeout(run, 1)
        timers.push(() => clearTimeout(id))
      }
    }
    if (doc.readyState === 'complete') idle()
    else {
      win.addEventListener('load', idle, { once: true })
      timers.push(() => win.removeEventListener('load', idle))
    }
  }

  /** Roda `run` quando `el` chega a `margin` da tela (sem IntersectionObserver: na hora). */
  const whenNear = (el: HTMLElement, margin: string, run: () => void) => {
    if (typeof IntersectionObserver !== 'function') return run()
    const observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return
        observer.disconnect()
        run()
      },
      { rootMargin: margin },
    )
    observer.observe(el)
    observers.push(observer)
  }

  /** O endereço aponta para dentro da raiz (#instalar): liga já, para a pergunta abrir. */
  const targetInside = (el: HTMLElement) => {
    const hash = win?.location.hash ?? ''
    if (hash.length < 2) return false
    let id = hash.slice(1)
    try {
      id = decodeURIComponent(id)
    } catch {
      return false
    }
    const target = doc.getElementById(id)
    return Boolean(target && el.contains(target))
  }

  const start = async (name: EnhanceName, el: HTMLElement) => {
    try {
      const { default: enhance } = await loaders[name]()
      if (stopped) return
      const cleanup = enhance(el, ctx)
      running.push({ el, enhance, cleanup: typeof cleanup === 'function' ? cleanup : () => undefined })
    } catch (error) {
      report(`realce "${name}"`, error)
    }
  }

  const seen = new Set<Element>()
  for (const el of doc.querySelectorAll<HTMLElement>('[data-enhance]')) {
    const name = el.dataset.enhance
    if (!isEnhanceName(name) || seen.has(el)) continue
    seen.add(el)
    // Uma raiz dentro de outra com o mesmo realce: a de fora já cuida dela.
    if (el.parentElement?.closest(`[data-enhance="${name}"]`)) continue
    const go = () => void start(name, el)
    if (SCHEDULE[name] === 'idle') whenIdle(go)
    else if (targetInside(el)) go()
    else whenNear(el, NEAR_MARGIN, go)
  }

  for (const el of doc.querySelectorAll<HTMLElement>('[data-island]')) {
    const name = el.dataset.island ?? ''
    whenNear(el, ISLAND_MARGIN, () => {
      hydrate(el, name).catch((error: unknown) => report(`ilha "${name}"`, error))
    })
  }

  const unwatch = (options.watch ?? watchMotion)((next) => {
    ctx = next
    for (const item of running) {
      try {
        item.cleanup()
      } catch (error) {
        report('desligar um realce', error)
      }
      try {
        const cleanup = item.enhance(item.el, ctx)
        item.cleanup = typeof cleanup === 'function' ? cleanup : () => undefined
      } catch (error) {
        item.cleanup = () => undefined
        report('religar um realce', error)
      }
    }
  })

  return () => {
    stopped = true
    unsettle()
    unwatch()
    for (const observer of observers) observer.disconnect()
    for (const cancel of timers) cancel()
    for (const item of running.splice(0)) {
      try {
        item.cleanup()
      } catch (error) {
        report('desligar um realce', error)
      }
    }
  }
}

// Na página de verdade (nos testes, quem chama é o teste).
if (typeof document !== 'undefined' && import.meta.env.MODE !== 'test') boot()
