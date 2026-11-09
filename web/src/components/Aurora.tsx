import { useReducedMotion } from 'motion/react'
import { useEffect, useRef } from 'react'

/**
 * Fundo vivo da Mira: manchas azul/verde que derivam devagar e seguem o ponteiro com um parallax leve.
 * Ocupa o pai inteiro (que precisa ser `relative`); o conteúdo vai por cima com `relative`.
 */
export function Aurora({ className = '' }: { className?: string }) {
  const ref = useRef<HTMLDivElement>(null)
  const reduceMotion = useReducedMotion()

  useEffect(() => {
    const el = ref.current
    if (!el || reduceMotion) return
    let frame = 0
    let x = 0
    let y = 0
    const paint = () => {
      frame = 0
      el.style.setProperty('--aurora-x', x.toFixed(3))
      el.style.setProperty('--aurora-y', y.toFixed(3))
    }
    const onMove = (e: PointerEvent) => {
      x = (e.clientX / window.innerWidth) * 2 - 1
      y = (e.clientY / window.innerHeight) * 2 - 1
      if (!frame) frame = requestAnimationFrame(paint)
    }
    window.addEventListener('pointermove', onMove, { passive: true })
    return () => {
      window.removeEventListener('pointermove', onMove)
      cancelAnimationFrame(frame)
    }
  }, [reduceMotion])

  return (
    <div ref={ref} aria-hidden="true" className={`aurora ${className}`}>
      <span className="aurora-blob aurora-sky" />
      <span className="aurora-blob aurora-blue" />
      <span className="aurora-blob aurora-teal" />
      <span className="aurora-blob aurora-green" />
      <span className="aurora-haze" />
    </div>
  )
}
