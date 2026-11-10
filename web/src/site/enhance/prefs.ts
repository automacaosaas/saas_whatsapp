import type { EnhanceContext } from './types'

/**
 * As preferências e a força do aparelho (docs/MIRA_SITE.md, seções 5.2 e 13). Frente PLAT.
 *
 * Tudo com guarda: no build (Node) não há `window`, e um navegador antigo pode não ter `matchMedia`.
 */
const REDUCED_MOTION = '(prefers-reduced-motion: reduce)'
// Pela media query, não por `innerWidth`: ler `innerWidth` no começo força o navegador a calcular o layout da página
// inteira dentro do script (uma tarefa longa a mais no celular).
const NARROW = '(max-width: 767.98px)'

type NavigatorHints = Navigator & {
  deviceMemory?: number
  connection?: { saveData?: boolean }
}

function media(query: string): MediaQueryList | null {
  try {
    return typeof matchMedia === 'function' ? matchMedia(query) : null
  } catch {
    return null
  }
}

export function readContext(): EnhanceContext {
  const reduced = media(REDUCED_MOTION)?.matches ?? false
  const nav = typeof navigator === 'undefined' ? undefined : (navigator as NavigatorHints)
  const saveData = Boolean(nav?.connection?.saveData)
  const weak = (nav?.deviceMemory ?? 8) < 4 || (nav?.hardwareConcurrency ?? 8) < 4
  const narrow = media(NARROW)?.matches ?? false
  return {
    motion: reduced ? 'reduced' : 'full',
    tier: weak ? 'low' : narrow ? 'mid' : 'high',
    saveData,
  }
}

/**
 * Avisa quando a pessoa troca "reduzir movimento" no sistema com a página aberta (o `main.ts` religa os realces com o
 * contexto novo). Devolve a função que para de ouvir.
 */
export function watchMotion(onChange: (ctx: EnhanceContext) => void): () => void {
  const list = media(REDUCED_MOTION)
  if (!list) return () => undefined
  const listener = () => onChange(readContext())
  if (typeof list.addEventListener === 'function') {
    list.addEventListener('change', listener)
    return () => list.removeEventListener('change', listener)
  }
  // Safari antigo: só o addListener.
  list.addListener?.(listener)
  return () => list.removeListener?.(listener)
}
