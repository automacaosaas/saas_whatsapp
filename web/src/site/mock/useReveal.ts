import { useInView } from 'motion/react'
import { useEffect, useRef, useState } from 'react'

/**
 * Revelar ao entrar na tela dentro das ilhas (docs/MIRA_SITE.md, seção 2.5): opacidade + 8 px, 350 ms, uma vez só.
 * O HTML do servidor já vem visível; depois de hidratar, só o que está FORA da tela se esconde para entrar quando a
 * rolagem chegar (nada que já está à vista pisca). Com menos movimento, nada se esconde.
 */
export function useReveal<T extends Element>(reduced: boolean) {
  const ref = useRef<T>(null)
  const inView = useInView(ref, { once: true, amount: 0.25 })
  const [waiting, setWaiting] = useState(false)
  const checked = useRef(false)

  useEffect(() => {
    if (checked.current || reduced) return
    checked.current = true
    const el = ref.current
    if (!el || typeof IntersectionObserver === 'undefined') return
    // A primeira medida diz se começou fora da tela.
    const observer = new IntersectionObserver((entries) => {
      observer.disconnect()
      if (!entries[0]?.isIntersecting) setWaiting(true)
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [reduced])

  const hidden = waiting && !inView && !reduced
  return {
    ref,
    animate: hidden ? { opacity: 0, y: 8 } : { opacity: 1, y: 0 },
  }
}
