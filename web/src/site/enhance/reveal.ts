import type { Enhancer } from './types'

/**
 * Revelar ao entrar na tela (docs/MIRA_SITE.md, seção 2.5): opacidade + 8 px, 350 ms, cascata de 60 ms, uma vez só.
 * Frente PLAT; o CSS está em site.css (`.reveal-pending`, `.is-visible`).
 *
 * - O HTML do servidor já vem visível. Só o que começa abaixo da tela ganha `reveal-pending` (escondido); o que já está
 *   à vista, ou acima, nunca pisca. O H1 nunca leva `data-reveal`.
 * - Ao entrar (a parte `data-reveal-threshold`, padrão 0,15), ganha `is-visible`. Quem entra junto entra em cascata
 *   (60 ms entre um e outro); `data-reveal-delay="120"` fixa o atraso em ms (as etiquetas da bola de neve).
 * - O que está dentro pode animar junto: o gráfico da bola de neve (seção 4.3) e a marca dos ~7 s (seção 4.6) usam o
 *   par `reveal-pending` (antes) / `is-visible` (depois) no próprio CSS.
 * - Com menos movimento (ou sem IntersectionObserver), nada esconde e tudo já fica `is-visible`.
 */
const STAGGER_MS = 60
const MAX_STAGGER_STEPS = 8
const DEFAULT_THRESHOLD = 0.15
const THRESHOLDS = [0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.75, 1]

function thresholdOf(el: HTMLElement): number {
  const value = Number(el.dataset.revealThreshold)
  return Number.isFinite(value) && value > 0 && value <= 1 ? value : DEFAULT_THRESHOLD
}

function explicitDelay(el: HTMLElement): number | null {
  const raw = el.dataset.revealDelay
  if (raw === undefined || raw === '') return null
  const value = Number(raw)
  return Number.isFinite(value) && value >= 0 ? value : null
}

const show = (el: HTMLElement) => {
  el.classList.add('is-visible')
}

const enhance: Enhancer = (root, ctx) => {
  const items = Array.from(root.querySelectorAll<HTMLElement>('[data-reveal]'))
  if (root.matches('[data-reveal]')) items.unshift(root)
  if (!items.length) return () => undefined

  if (ctx.motion === 'reduced' || typeof IntersectionObserver !== 'function') {
    for (const el of items) {
      el.classList.remove('reveal-pending')
      show(el)
    }
    return () => undefined
  }

  const viewportHeight = root.ownerDocument.defaultView?.innerHeight || root.ownerDocument.documentElement.clientHeight
  const waiting = new Set<HTMLElement>()
  for (const el of items) {
    const box = el.getBoundingClientRect()
    // Abaixo da tela (e com tamanho): esconde até entrar. O resto fica como o servidor desenhou.
    if (box.height > 0 && box.top >= viewportHeight) {
      el.classList.add('reveal-pending')
      waiting.add(el)
    } else {
      show(el)
    }
  }
  if (!waiting.size) return () => undefined

  const observer = new IntersectionObserver(
    (entries) => {
      const arriving = entries
        .filter((entry) => {
          const el = entry.target as HTMLElement
          if (!entry.isIntersecting || !waiting.has(el)) return false
          // Elemento mais alto que a tela nunca chega à parte pedida: vale a parte que cabe.
          const tall = entry.boundingClientRect.height > 0 ? viewportHeight / entry.boundingClientRect.height : 1
          return entry.intersectionRatio >= Math.min(thresholdOf(el), tall * 0.9)
        })
        .map((entry) => entry.target as HTMLElement)
        // A cascata segue a ordem da página.
        .sort((a, b) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1))
      arriving.forEach((el, index) => {
        const delay = explicitDelay(el) ?? Math.min(index, MAX_STAGGER_STEPS) * STAGGER_MS
        el.style.setProperty('--reveal-delay', `${delay}ms`)
        show(el)
        waiting.delete(el)
        observer.unobserve(el)
      })
      if (!waiting.size) observer.disconnect()
    },
    { threshold: THRESHOLDS },
  )
  for (const el of waiting) observer.observe(el)

  return () => {
    observer.disconnect()
    // Desligado no meio (troca de "reduzir movimento"): nada fica escondido.
    for (const el of waiting) {
      el.classList.remove('reveal-pending')
      show(el)
    }
    waiting.clear()
  }
}

export default enhance
