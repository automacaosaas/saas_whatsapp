import type { Enhancer } from './types'

/**
 * Links para uma pergunta (`#instalar`, no rodapé e no FAQ) abrem o `details` dela (docs/MIRA_SITE.md, seção 4.10).
 * Sem este script, o navegador só rola até ela. Frente PLAT.
 *
 * - No clique de um link `#…` de qualquer lugar da página cujo alvo está dentro de um `details` da raiz: abre o
 *   `details` antes da rolagem (o alvo fica visível) e, depois, põe o foco no `summary`;
 * - no `hashchange` e ao ligar (a página abriu com `#instalar` no endereço): o mesmo.
 */
function idFromHash(hash: string | null): string | null {
  if (!hash || !hash.startsWith('#') || hash.length < 2) return null
  try {
    return decodeURIComponent(hash.slice(1))
  } catch {
    return null
  }
}

const enhance: Enhancer = (root) => {
  const doc = root.ownerDocument
  const win = doc.defaultView

  /** Abre o `details` que contém o alvo do endereço; devolve o `summary` dele (ou nulo, se não é uma pergunta). */
  const open = (hash: string | null): HTMLElement | null => {
    const id = idFromHash(hash)
    const target = id ? doc.getElementById(id) : null
    if (!target || !root.contains(target)) return null
    const details = target.closest('details')
    if (!details || !root.contains(details)) return null
    details.open = true
    return details.querySelector<HTMLElement>(':scope > summary')
  }

  const focusLater = (summary: HTMLElement | null) => {
    if (!summary) return
    const focus = () => summary.focus({ preventScroll: true })
    if (win && typeof win.requestAnimationFrame === 'function') win.requestAnimationFrame(focus)
    else focus()
  }

  const onClick = (event: MouseEvent) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    const link = event.target instanceof Element ? event.target.closest<HTMLAnchorElement>('a[href^="#"]') : null
    if (!link) return
    focusLater(open(link.getAttribute('href')))
  }
  const onHashChange = () => focusLater(open(win?.location.hash ?? null))

  // Na captura: abre antes de o navegador rolar até o alvo.
  doc.addEventListener('click', onClick, true)
  win?.addEventListener('hashchange', onHashChange)
  onHashChange()

  return () => {
    doc.removeEventListener('click', onClick, true)
    win?.removeEventListener('hashchange', onHashChange)
  }
}

export default enhance
