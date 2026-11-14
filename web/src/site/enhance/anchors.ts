/**
 * Âncoras da própria página (a navegação, "Ver a Luvela em ação", o rodapé, `#instalar`): o destino fica sempre no
 * mesmo lugar, logo abaixo das pílulas do topo, em qualquer largura.
 *
 * Duas coisas tiravam o destino do lugar:
 * 1. As seções abaixo da dobra só se desenham perto da tela (`content-visibility`, site.css) e até lá ocupam uma
 *    altura estimada. Antes do pulo, a página ganha a classe `cv-full` e elas passam a se desenhar inteiras: o
 *    navegador calcula o destino com as alturas de verdade.
 * 2. A rolagem suave mira uma posição fixa, calculada no começo. Se algo acima do destino muda de altura no caminho
 *    (uma fonte que chega, uma ilha que hidrata, um realce que liga), ela termina fora do lugar. Por isso, quando a
 *    rolagem para, o destino é conferido; se saiu do lugar, a página mira nele de novo (por até 4 s depois do
 *    clique), e confere outra vez 1,2 s depois de chegar (o que ainda estava carregando já assentou).
 *
 * Como a conferência não atrapalha a rolagem:
 * - Só confere com a página PARADA: o evento `scrollend`, ou duas leituras iguais da posição com 160 ms entre elas
 *   (num aparelho engasgado os eventos de rolagem falham; a posição não mente).
 * - A correção é outra rolagem SUAVE até o alvo, nunca um pulo: um pulo no meio de uma rolagem suave se soma a ela
 *   (o Chrome desloca a animação em curso) e a página passa do ponto. Mirar de novo só troca o destino da animação.
 *   Com "reduzir movimento" não há animação nenhuma, e a correção é direta.
 * - Se a pessoa assumiu a rolagem no meio (roda, toque, teclado), nada é corrigido por cima dela.
 *
 * O mesmo vale quando a página abre com um `#` no endereço (conferido depois do `load` e das fontes) e no
 * `hashchange` (voltar e avançar). Onde o destino deve ficar é o CSS que diz: `scroll-padding-top` da página mais o
 * `scroll-margin-top` do alvo. Faz parte do `main.ts` (o cliente inicial): pequeno e sem dependências.
 */

/** A classe que faz as seções abaixo da dobra se desenharem inteiras (site.css). */
export const FULL_LAYOUT_CLASS = 'cv-full'

/** O destino está no lugar se ficou a até isto do ponto certo (px). */
export const ALIGN_TOLERANCE_PX = 1.5

/** O intervalo entre duas leituras da posição: iguais, a página parou (ms). */
export const SCROLL_QUIET_MS = 160

/** Depois de chegar, a página confere o destino mais uma vez passado este tempo (ms). */
export const SETTLE_MS = 1200

/**
 * Por quanto tempo, depois do clique, a página ainda mira de novo num destino que saiu do lugar (ms). Um limite de
 * tempo, não de vezes: num aparelho engasgado, várias miradas podem cair dentro de um único quadro travado e não
 * valer nada; o tempo não se gasta assim. Passado ele, um alvo que nunca chega é deixado em paz (nada de laço).
 */
export const AIM_BUDGET_MS = 4000

const px = (value: string | null | undefined) => {
  const n = Number.parseFloat(value ?? '')
  return Number.isFinite(n) ? n : 0
}

/** O elemento de um `#id` (ou nulo: endereço vazio, mal escrito, ou alvo que não existe). */
export function hashTarget(doc: Document, hash: string | null | undefined): HTMLElement | null {
  if (!hash || !hash.startsWith('#') || hash.length < 2) return null
  try {
    return doc.getElementById(decodeURIComponent(hash.slice(1)))
  } catch {
    return null
  }
}

/** A que distância do alto da janela o alvo deve parar: `scroll-padding-top` da página + `scroll-margin-top` dele. */
export function landingTop(el: Element): number {
  const view = el.ownerDocument.defaultView
  if (!view) return 0
  return px(view.getComputedStyle(el.ownerDocument.documentElement).scrollPaddingTop) + px(view.getComputedStyle(el).scrollMarginTop)
}

/** Liga o cuidado com as âncoras. Devolve a função que desliga. */
export function settleAnchors(doc: Document): () => void {
  const view = doc.defaultView
  const root = doc.documentElement
  const offs: (() => void)[] = []
  const on = (target: EventTarget, type: string, fn: (event: Event) => void, options?: AddEventListenerOptions | boolean) => {
    target.addEventListener(type, fn, options)
    offs.push(() => target.removeEventListener(type, fn, options))
  }

  let target: HTMLElement | null = null
  let timer: ReturnType<typeof setTimeout> | null = null
  let taken = false
  /** Quando o destino foi pedido, quando a primeira conferência deu certo, e a última posição lida. */
  let aimedAt = 0
  let okAt: number | null = null
  let lastY: number | null = null

  const stopTimer = () => {
    if (timer) clearTimeout(timer)
    timer = null
  }
  const forget = () => {
    target = null
    stopTimer()
  }
  const later = (ms: number) => {
    stopTimer()
    timer = setTimeout(check, ms)
  }
  const still = () => {
    try {
      return typeof view?.matchMedia === 'function' && view.matchMedia('(prefers-reduced-motion: reduce)').matches
    } catch {
      return false
    }
  }

  /**
   * Confere o destino. `stopped`: quem chama sabe que a rolagem parou (`scrollend`); sem isso, só vale com duas
   * leituras iguais da posição.
   */
  function check(stopped = false): void {
    // Chamado pelo `scrollend` com um timer ainda marcado: o timer sai (senão as duas conferências correm em paralelo).
    stopTimer()
    const el = target
    if (!el || !el.isConnected || typeof el.scrollIntoView !== 'function') {
      forget()
      return
    }
    const y = view ? view.scrollY : 0
    if (!stopped && lastY !== y) {
      // Ainda andando (ou é a primeira leitura): olha de novo daqui a pouco.
      lastY = y
      later(SCROLL_QUIET_MS)
      return
    }
    lastY = y
    const now = Date.now()
    if (Math.abs(el.getBoundingClientRect().top - landingTop(el)) <= ALIGN_TOLERANCE_PX) {
      // No lugar. A segunda conferência só vale `SETTLE_MS` depois da primeira (o `scrollend` e o timer chegam quase
      // juntos e não contam como duas): o que ainda estava chegando pode ter mexido na altura.
      if (okAt === null) okAt = now
      const left = SETTLE_MS - (now - okAt)
      if (left <= 0) forget()
      else later(left)
      return
    }
    okAt = null
    if (now - aimedAt >= AIM_BUDGET_MS) {
      forget()
      return
    }
    lastY = null
    el.scrollIntoView({ block: 'start', behavior: still() ? 'instant' : 'smooth' })
    later(SCROLL_QUIET_MS)
  }

  const aim = (el: HTMLElement | null) => {
    root.classList.add(FULL_LAYOUT_CLASS)
    if (!el) return
    taken = false
    target = el
    aimedAt = Date.now()
    okAt = null
    lastY = null
    later(SCROLL_QUIET_MS)
  }

  on(
    doc,
    'click',
    (event) => {
      const link = (event.target as Element | null)?.closest?.('a[href^="#"]')
      const href = link?.getAttribute('href') ?? ''
      if (href.length > 1) aim(hashTarget(doc, href))
    },
    true,
  )

  if (view) {
    // Enquanto a página anda, a conferência espera.
    on(view, 'scroll', () => target && later(SCROLL_QUIET_MS), { passive: true })
    if ('onscrollend' in view) on(view, 'scrollend', () => target && check(true), { passive: true })
    on(view, 'hashchange', () => aim(hashTarget(doc, view.location.hash)))
    // A pessoa assumiu a rolagem: o destino deixa de ser nosso.
    const take = () => {
      taken = true
      forget()
    }
    // (O `pointerdown` vem antes do `click`: o clique numa âncora desiste do destino antigo e logo pede o novo. Um
    // clique em qualquer outra coisa, como o seletor das cenas, que rola a página por conta própria, também desiste.)
    on(view, 'pointerdown', take, { passive: true })
    on(view, 'wheel', take, { passive: true })
    on(view, 'touchstart', take, { passive: true })
    on(view, 'keydown', take, { passive: true })

    // A página abriu com um `#` no endereço: o navegador já pulou; depois do `load` e das fontes, confere o lugar.
    const opened = hashTarget(doc, view.location.hash)
    if (view.location.hash.length > 1) root.classList.add(FULL_LAYOUT_CLASS)
    if (opened) {
      const recheck = () => {
        if (!taken) aim(opened)
      }
      if (doc.readyState === 'complete') recheck()
      else on(view, 'load', recheck, { once: true })
      void doc.fonts?.ready?.then(recheck).catch(() => undefined)
    }
  }

  return () => {
    forget()
    for (const off of offs.splice(0)) off()
  }
}
