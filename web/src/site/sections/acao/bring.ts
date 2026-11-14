/**
 * Trazer o palco para a tela depois de uma escolha (spec v2, 3.2 e 3.3): quem escolhe uma situação ou pede para ver de
 * novo precisa VER a cena, e os celulares são altos. Depois do toque (ou do Enter), a página rola até o palco caber.
 * O palco (`stageSpan`) é, a partir de 1024 px, a fileira inteira (as duas colunas: os celulares dão a altura); de 768
 * a 1023 px, das situações à legenda; no celular, das situações ao seletor do baralho (a legenda pode ficar embaixo).
 *
 * - se o palco cabe abaixo das pílulas do topo, o alto dele para logo abaixo delas;
 * - se não cabe (celular baixo), o fim encosta no fim da janela: o cartão e o pé das conversas ficam à vista, e as
 *   situações ficam presas logo abaixo das pílulas (no celular baixo elas são `sticky`, site.css);
 * - se tudo já está à vista, a página não se mexe.
 *
 * A rolagem é suave e só começa com a página PARADA (um pulo no meio de outra rolagem suave se soma a ela no Chrome e
 * passa do ponto). Com menos movimento, é direta. Só acontece em resposta a um gesto do visitante: a cena que toca
 * sozinha nunca rola a página.
 */

/** A folga entre o fim do palco e o fim da janela (px). */
export const EDGE_PX = 8
/** Sem o `scroll-padding-top` da página (teste, navegador antigo): a altura das pílulas do topo com a folga delas. */
export const NAV_FALLBACK_PX = 88
/** Quando não cabe e o fim já está perto do fim da janela (até tanto acima dele), a página fica onde está. */
export const NEAR_BOTTOM_PX = 160
/** O intervalo entre duas leituras da posição: iguais, a página parou (ms). */
export const QUIET_MS = 120
const MAX_WAITS = 25

export interface Span {
  top: number
  bottom: number
}

/**
 * Quanto a página precisa rolar (px; positivo = para baixo) para o palco ficar no lugar, ou `null` se já está.
 * `span`: o alto e o fim do palco, em px da janela.
 */
export function landingScroll(span: Span, viewportHeight: number, navOffset: number): number | null {
  const height = span.bottom - span.top
  const floor = viewportHeight - EDGE_PX
  if (height <= floor - navOffset) {
    if (span.top >= navOffset - 1 && span.bottom <= floor + 1) return null
    return span.top - navOffset
  }
  if (span.bottom <= floor + 1 && span.bottom >= floor - NEAR_BOTTOM_PX) return null
  return span.bottom - floor
}

export interface StageParts {
  /** O título (nunca preso): no celular baixo, é dele que se tira o lugar de verdade das situações. */
  head: HTMLElement | null
  /** As situações. */
  pick: HTMLElement | null
  /** A caixa dos celulares. */
  box: HTMLElement | null
  /** O seletor do baralho (só no celular). */
  deck: HTMLElement | null
  /** A linha da legenda. */
  hint: HTMLElement | null
}

/** Desenhado (não `display: none`, nem dentro de algo escondido assim). */
const drawn = (el: HTMLElement | null): el is HTMLElement => Boolean(el && el.getClientRects().length > 0)

/**
 * O palco em px da janela: do alto das situações (ou dos celulares, o que vier antes) ao fim do seletor do baralho
 * (celular) ou da legenda (768 px ou mais). Com as situações presas no alto (`sticky`, celular baixo), o lugar delas é
 * medido a partir do título, que nunca prende. `null` sem a caixa dos celulares.
 */
export function stageSpan({ head, pick, box, deck, hint }: StageParts): Span | null {
  if (!drawn(box)) return null
  const stage = box.getBoundingClientRect()
  let top = stage.top
  if (drawn(pick)) {
    const view = pick.ownerDocument.defaultView
    const style = view?.getComputedStyle(pick)
    const stuck = style?.position === 'sticky' && drawn(head)
    const pickTop = stuck && head ? head.getBoundingClientRect().bottom + (Number.parseFloat(style?.marginTop ?? '') || 0) : pick.getBoundingClientRect().top
    top = Math.min(top, pickTop)
  }
  const end = drawn(deck) ? deck : drawn(hint) ? hint : null
  const bottom = Math.max(stage.bottom, end ? end.getBoundingClientRect().bottom : stage.bottom)
  return { top, bottom }
}

function navOffsetOf(doc: Document): number {
  const view = doc.defaultView
  if (!view) return NAV_FALLBACK_PX
  try {
    const value = Number.parseFloat(view.getComputedStyle(doc.documentElement).scrollPaddingTop)
    return Number.isFinite(value) && value > 0 ? value : NAV_FALLBACK_PX
  } catch {
    return NAV_FALLBACK_PX
  }
}

/**
 * Rola a página até o palco (`measure`, lido na hora de rolar) caber na janela. Devolve a função que desiste (uma
 * escolha nova, ou a ilha saindo da página).
 */
export function bringIntoView(measure: () => Span | null, view: Window | null | undefined, reduced: boolean): () => void {
  if (!view || typeof view.scrollTo !== 'function') return () => undefined
  let timer: ReturnType<typeof setTimeout> | null = null
  let lastY = view.scrollY
  let waits = 0

  const go = () => {
    timer = null
    const y = view.scrollY
    if (y !== lastY && waits < MAX_WAITS) {
      // A página ainda está andando (outra rolagem suave, o dedo): espera parar.
      lastY = y
      waits += 1
      timer = setTimeout(go, QUIET_MS)
      return
    }
    const span = measure()
    if (!span) return
    const delta = landingScroll(span, view.innerHeight, navOffsetOf(view.document))
    if (delta === null) return
    const top = Math.max(0, y + delta)
    if (Math.abs(top - y) < 2) return
    try {
      view.scrollTo({ top, behavior: reduced ? 'auto' : 'smooth' })
    } catch {
      // Navegador sem as opções de `scrollTo`: a página fica onde está.
    }
  }

  timer = setTimeout(go, QUIET_MS)
  return () => {
    if (timer) clearTimeout(timer)
    timer = null
  }
}
