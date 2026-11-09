import { useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { SLIDE_W } from './SlideCanvas'

/** Caixa 4:5 que mostra a lâmina de 1080 px reduzida para caber na largura disponível. */
export function SlideFrame({ children, className = '' }: { children: ReactNode; className?: string }) {
  const box = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0)

  useLayoutEffect(() => {
    const el = box.current
    if (!el) return
    const measure = () => setScale(el.clientWidth / SLIDE_W)
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  return (
    <div ref={box} className={`relative aspect-[4/5] w-full overflow-hidden ${className}`}>
      <div className="absolute left-0 top-0 origin-top-left" style={{ transform: `scale(${scale})` }}>
        {children}
      </div>
    </div>
  )
}
