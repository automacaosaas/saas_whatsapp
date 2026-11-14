import { SITE_MODE } from './brand'
import { settleAnchors } from './enhance/anchors'
import { readContext, watchMotion } from './enhance/prefs'
import type { EnhanceContext, EnhanceName, Enhancer, EnhancerModule } from './enhance/types'
import { INTRO_SEEN_KEY } from './hero/seen'

export { FULL_LAYOUT_CLASS, settleAnchors } from './enhance/anchors'

/**
 * O cliente do site (spec v2, D7 e 5.1): sem React no começo. Liga os realces de cada `[data-enhance]` (importados
 * sob demanda) e, para a ilha de "A Luvela em ação", carrega `hydrate.tsx` (que traz o React) só quando a ilha entra
 * na tela ou a pessoa mexe nela.
 *
 * - `data-enhance` aceita uma lista: `data-enhance="hero scrub"`.
 * - Os realces da fundação: `hero`, `scrub`, `reveal`, `tilt`, `faq`. Os das seções são achados pelo nome do arquivo:
 *   `sections/<pasta>/<nome>Client.ts` vira o realce `<nome>` (`import.meta.glob`). Um cliente que ainda não existe
 *   não quebra o build nem a página.
 * - Quando cada um liga: `hero` depois do `load`, quando o navegador folga (`requestIdleCallback`, até 1,5 s): não
 *   atrasa a primeira pintura nem o H1 (o LCP). Os outros, quando a raiz chega a meia tela de distância, ou na hora se
 *   o endereço aponta para dentro dela (`#instalar`).
 * - A ilha hidrata quando a caixa dela cruza a tela (margem 0), ou no primeiro `pointerdown` ou `focusin` dentro
 *   dela; depois ganha `data-hydrated="true"` (hydrate.tsx). Com economia de dados (`saveData`), só quando a pessoa
 *   mexe nela. Um toque no seletor antes de o React chegar fica anotado em `data-pending-pick`; se a ilha não
 *   carregar, ela ganha `data-island-failed` e os controles dela somem.
 * - A página ganha a classe `js-on` assim que este script roda: os controles `[data-js-only]` só aparecem com ela.
 * - Antes de tudo, três coisas pequenas que não podem esperar um realce: as âncoras (enhance/anchors.ts), a classe
 *   `at-prop` (o navegador sabe animar `@property`: o brilho do botão principal só existe com ela) e, no build do
 *   app, a segunda visita na mesma aba (o herói já aparece pronto, sem o cartaz).
 *
 * Nada aqui pode quebrar a página: o erro de um realce não derruba os outros (e só aparece no console em
 * desenvolvimento). Se a pessoa liga ou desliga "reduzir movimento" com a página aberta, cada realce é desligado e
 * ligado de novo com o contexto novo.
 */
export type Loader = () => Promise<EnhancerModule>

const CORE: Record<string, Loader> = {
  hero: () => import('./hero/heroClient'),
  scrub: () => import('./enhance/scrub'),
  reveal: () => import('./enhance/reveal'),
  tilt: () => import('./enhance/tilt'),
  faq: () => import('./enhance/faq'),
}

/**
 * Os clientes das seções. Na vitrine o chat do "Começar" fica de fora do pacote (ele guarda o primeiro pedido no
 * `sessionStorage`, e a vitrine não guarda nada): como `SITE_MODE` é trocado por texto no build, o ramo que não vale
 * some, com os arquivos dele.
 */
const SECTION_CLIENTS: Record<string, Loader> =
  SITE_MODE === 'vitrine'
    ? import.meta.glob<EnhancerModule>(['./sections/*/*Client.ts', '!./sections/comecar/chatClient.ts'])
    : import.meta.glob<EnhancerModule>('./sections/*/*Client.ts')

/** `./sections/tudo/notaClient.ts` → `nota`. Um caminho fora do padrão não vira realce. */
export function clientName(path: string): string | null {
  return /\/([A-Za-z][A-Za-z0-9]*)Client\.ts$/.exec(path)?.[1] ?? null
}

/** Os realces das seções, pelo nome. Um nome da fundação nunca é trocado por um cliente de seção. */
export function sectionLoaders(modules: Record<string, Loader>): Record<string, Loader> {
  const out: Record<string, Loader> = {}
  for (const [path, loader] of Object.entries(modules)) {
    const name = clientName(path)
    if (name && !Object.hasOwn(CORE, name)) out[name] = loader
  }
  return out
}

/** Todos os realces que a página conhece. */
export const ENHANCERS: Record<string, Loader> = { ...sectionLoaders(SECTION_CLIENTS), ...CORE }

/** `idle`: depois do load, na folga do navegador. Todo o resto é `near`: quando a raiz chega perto da tela. */
export const SCHEDULE: Record<string, 'idle' | 'near'> = { hero: 'idle' }
export const scheduleOf = (name: EnhanceName): 'idle' | 'near' => SCHEDULE[name] ?? 'near'

/** A distância (margem do IntersectionObserver) em que cada coisa começa a carregar. */
export const NEAR_MARGIN = '50% 0px'
/**
 * A ilha: só quando a própria caixa cruza a tela. Não dá para adiantar: a ilha começa a menos de uma tela do fim do
 * herói em qualquer janela comum (uns 350 px abaixo da dobra em 1440 × 900), então qualquer margem útil traria o React
 * (69 kB) já na abertura da página, no meio da história do herói e dentro da medição de bloqueio do Lighthouse. A
 * cena só toca quando o pé da conversa aparece (useScenePlayer.ts), uns 600 px de rolagem depois: é o tempo que o
 * React tem para chegar.
 */
export const ISLAND_MARGIN = '0px'
/** A classe que o script põe na página assim que roda: os controles `[data-js-only]` só aparecem com ela (site.css). */
export const JS_ON_CLASS = 'js-on'
const IDLE_TIMEOUT_MS = 1500

/** Os nomes de um `data-enhance` (lista separada por espaços, sem repetir). */
export function enhanceNames(value: string | undefined): string[] {
  return Array.from(new Set((value ?? '').split(/\s+/).filter(Boolean)))
}

export interface BootOptions {
  /** Os carregadores dos realces (os testes trocam ou somam). */
  enhancers?: Record<string, Loader>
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

function report(what: string, error: unknown): void {
  if (import.meta.env.DEV) console.error(`[site] ${what}:`, error)
}

const loadIsland = (el: HTMLElement, name: string) => import('./hydrate').then(({ hydrateIsland }) => hydrateIsland(el, name))

/** A classe da página quando o navegador sabe animar propriedades registradas com `@property` (o brilho do botão). */
export const AT_PROPERTY_CLASS = 'at-prop'

/**
 * O que a página precisa saber antes do primeiro realce. `@property`: sem ele o brilho do botão não corre a borda,
 * então nem aparece (site.css só o liga dentro de `.at-prop`). Segunda visita na mesma aba (só no build do app; a
 * vitrine não guarda nada e este ramo some do pacote dela): o palco do herói já nasce pronto.
 */
export function primePage(doc: Document): void {
  const css = doc.defaultView?.CSS as { registerProperty?: unknown } | undefined
  if (css && typeof css.registerProperty === 'function') doc.documentElement.classList.add(AT_PROPERTY_CLASS)
  if (SITE_MODE === 'app') {
    try {
      if (doc.defaultView?.sessionStorage.getItem(INTRO_SEEN_KEY) === '1') {
        const stage = doc.querySelector<HTMLElement>('[data-enhance~="hero"]')
        if (stage) stage.dataset.phase = 'done'
      }
    } catch {
      // Sem armazenamento (aba privada): a história toca de novo, sem problema.
    }
  }
}

/** Liga o site. Devolve a função que desliga tudo (os testes usam; a página nunca chama). */
export function boot(doc: Document = document, options: BootOptions = {}): () => void {
  const win = doc.defaultView
  // Antes de tudo: o script rodou, os controles que dependem dele podem aparecer. Se ele nunca rodar (bloqueado, erro
  // de rede, navegador sem módulos), nenhum controle morto fica à vista.
  doc.documentElement.classList.add(JS_ON_CLASS)
  primePage(doc)
  const unsettle = settleAnchors(doc)
  const loaders: Record<string, Loader> = { ...ENHANCERS, ...options.enhancers }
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

  /** Roda `run` quando `el` chega a `margin` da tela (sem IntersectionObserver: na hora). Devolve como desistir. */
  const whenNear = (el: HTMLElement, margin: string, run: () => void): (() => void) => {
    if (typeof IntersectionObserver !== 'function') {
      run()
      return () => undefined
    }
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
    return () => observer.disconnect()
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

  for (const el of doc.querySelectorAll<HTMLElement>('[data-enhance]')) {
    for (const name of enhanceNames(el.dataset.enhance)) {
      if (!Object.hasOwn(loaders, name)) continue
      // Uma raiz dentro de outra com o mesmo realce: a de fora já cuida dela.
      if (el.parentElement?.closest(`[data-enhance~="${name}"]`)) continue
      const go = () => void start(name, el)
      if (scheduleOf(name) === 'idle') whenIdle(go)
      else if (targetInside(el)) go()
      else whenNear(el, NEAR_MARGIN, go)
    }
  }

  for (const el of doc.querySelectorAll<HTMLElement>('[data-island]')) {
    const name = el.dataset.island ?? ''
    let asked = false
    let forget = () => undefined as void
    const go = () => {
      if (asked) return
      asked = true
      forget()
      hydrate(el, name).catch((error: unknown) => {
        // A ilha não carregou: os controles dela não fazem nada, então saem da tela (site.css). O HTML do servidor (a
        // conversa terminada) fica.
        el.dataset.islandFailed = 'true'
        report(`ilha "${name}"`, error)
      })
    }
    // Um toque numa situação antes de o React chegar não se perde: a ilha lê `data-pending-pick` ao montar e toca a
    // situação escolhida (sections/acao/AcaoStage.tsx).
    const remember = (event: Event) => {
      if (el.dataset.hydrated === 'true') return
      const id = (event.target as Element | null)?.closest?.('[data-scene-pick]')?.getAttribute('data-scene-pick')
      if (id) el.dataset.pendingPick = id
    }
    el.addEventListener('click', remember)
    timers.push(() => el.removeEventListener('click', remember))
    // A pessoa mexeu na ilha antes de ela cruzar a tela (um toque, o Tab): hidrata já.
    el.addEventListener('pointerdown', go, { once: true, passive: true })
    el.addEventListener('focusin', go, { once: true })
    // Com economia de dados, o React só vem se a pessoa mexer na ilha: o HTML do servidor já mostra a conversa pronta.
    const unobserve = ctx.saveData ? () => undefined : whenNear(el, ISLAND_MARGIN, go)
    forget = () => {
      el.removeEventListener('pointerdown', go)
      el.removeEventListener('focusin', go)
      unobserve()
    }
    timers.push(() => forget())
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
