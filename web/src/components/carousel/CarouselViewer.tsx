import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useReducedMotion } from 'motion/react'
import { memo, useCallback, useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, MouseEvent, PointerEvent } from 'react'
import type { CarouselStyle, Slide } from '../../lib/types'
import { SlideCanvas } from './SlideCanvas'
import { SlideFrame } from './SlideFrame'

const AUTOPLAY_MS = 3200
// Arrasto de mouse: abaixo disso é clique (ex.: tocar num texto para editar).
const DRAG_START_PX = 6
// Puxar 15% da largura já passa de lâmina, como no celular.
const DRAG_TURN = 0.15
// Tempo da rolagem suave até a lâmina, antes de devolver o encaixe nativo.
const SETTLE_MS = 450

const arrow =
  'h-11 w-11 shrink-0 items-center justify-center rounded-full bg-white text-mira-ink shadow-soft ring-1 ring-black/5 transition hover:ring-mira-ink/25 disabled:opacity-40 disabled:shadow-none'

interface Props {
  /** Nome do carrossel para leitores de tela. */
  label: string
  slides: Slide[]
  style: CarouselStyle
  company: string
  index: number
  onIndexChange: (index: number) => void
  /** Liga a edição no lugar dos textos. */
  onSlideChange?: (index: number, slide: Slide) => void
  /** Passa sozinho (vitrine); para de vez quando a pessoa mexe e fica parado para quem prefere menos movimento. */
  autoplay?: boolean
  /** Miniaturas no lugar dos pontinhos (editor): a história inteira de relance, e um toque leva a qualquer lâmina. */
  thumbnails?: boolean
}

/** Lâminas lado a lado: arrastar ou deslizar no celular, setas e teclado no computador. */
export function CarouselViewer({
  label,
  slides,
  style,
  company,
  index,
  onIndexChange,
  onSlideChange,
  autoplay = false,
  thumbnails = false,
}: Props) {
  const track = useRef<HTMLDivElement>(null)
  const reduceMotion = useReducedMotion()
  const [hovering, setHovering] = useState(false)
  const [stopped, setStopped] = useState(false)
  const last = slides.length - 1
  const rotating = autoplay && !stopped && !reduceMotion

  const goTo = useCallback(
    (target: number) => {
      const i = Math.max(0, Math.min(last, target))
      onIndexChange(i)
      const el = track.current
      el?.scrollTo({ left: i * el.clientWidth, behavior: reduceMotion ? 'auto' : 'smooth' })
    },
    [last, onIndexChange, reduceMotion],
  )

  useEffect(() => {
    if (!rotating || hovering) return
    const id = setTimeout(() => goTo(index >= last ? 0 : index + 1), AUTOPLAY_MS)
    return () => clearTimeout(id)
  }, [rotating, hovering, index, last, goTo])

  const onScroll = () => {
    const el = track.current
    if (!el?.clientWidth) return
    const i = Math.round(el.scrollLeft / el.clientWidth)
    // Só vale quando a lâmina encaixou; no meio de uma rolagem animada, a contagem ficaria piscando.
    if (Math.abs(el.scrollLeft - i * el.clientWidth) < 4 && i !== index) onIndexChange(i)
  }

  const step = (delta: number) => {
    setStopped(true)
    goTo(index + delta)
  }

  const pick = useCallback(
    (target: number) => {
      setStopped(true)
      goTo(target)
    },
    [goTo],
  )

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.target instanceof HTMLTextAreaElement) return // no texto em edição, as setas andam pelo texto
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return
    e.preventDefault()
    step(e.key === 'ArrowRight' ? 1 : -1)
  }

  // No celular, o dedo rola a faixa com o encaixe nativo. Com mouse, o arrasto é feito aqui.
  const drag = useRef<{ x: number; left: number; from: number; moved: boolean } | null>(null)
  const dragged = useRef(false)
  const settle = useRef<ReturnType<typeof setTimeout>>(undefined)
  useEffect(() => () => clearTimeout(settle.current), [])

  const onDragStart = (e: PointerEvent<HTMLDivElement>) => {
    dragged.current = false // um arrasto anterior que não terminou em clique não pode engolir este
    const el = track.current
    if (!el || e.pointerType !== 'mouse' || e.button !== 0 || e.target instanceof HTMLTextAreaElement) return
    drag.current = { x: e.clientX, left: el.scrollLeft, from: index, moved: false }
  }

  const onDragMove = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current
    const el = track.current
    if (!d || !el) return
    const dx = e.clientX - d.x
    if (!d.moved) {
      if (Math.abs(dx) < DRAG_START_PX) return
      d.moved = true
      el.setPointerCapture(e.pointerId)
      // Sem o encaixe durante o arrasto, a faixa acompanha o mouse em vez de pular de lâmina em lâmina.
      el.style.scrollSnapType = 'none'
    }
    el.scrollLeft = d.left - dx
  }

  const onDragEnd = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current
    const el = track.current
    drag.current = null
    if (!d?.moved || !el) return
    dragged.current = true
    setStopped(true)
    const dx = e.clientX - d.x
    const nearest = el.clientWidth ? Math.round(el.scrollLeft / el.clientWidth) : d.from
    goTo(nearest !== d.from ? nearest : Math.abs(dx) > el.clientWidth * DRAG_TURN ? d.from + (dx < 0 ? 1 : -1) : d.from)
    clearTimeout(settle.current)
    settle.current = setTimeout(() => {
      el.style.scrollSnapType = ''
    }, SETTLE_MS)
  }

  // O clique que encerra um arrasto não pode abrir a edição do texto embaixo do mouse.
  const onClickCapture = (e: MouseEvent<HTMLDivElement>) => {
    if (!dragged.current) return
    dragged.current = false
    e.preventDefault()
    e.stopPropagation()
  }

  return (
    <section
      aria-roledescription="carrossel"
      aria-label={label}
      onPointerDown={() => setStopped(true)}
      onPointerEnter={(e) => e.pointerType === 'mouse' && setHovering(true)}
      onPointerLeave={() => setHovering(false)}
      onFocus={() => setStopped(true)}
    >
      {/* Um grupo com nome: um <div> focável só com aria-label não tem papel, e o nome dele não seria lido. */}
      <div
        ref={track}
        role="group"
        tabIndex={0}
        aria-label="Lâminas: use as setas para passar"
        onScroll={onScroll}
        onKeyDown={onKeyDown}
        onPointerDown={onDragStart}
        onPointerMove={onDragMove}
        onPointerUp={onDragEnd}
        onPointerCancel={onDragEnd}
        onClickCapture={onClickCapture}
        className="scrollbar-none flex cursor-grab select-none snap-x snap-mandatory overflow-x-auto overscroll-x-contain rounded-[22px] shadow-float active:cursor-grabbing"
      >
        {slides.map((slide, i) => (
          <div
            key={i}
            role="group"
            aria-roledescription="lâmina"
            aria-label={`${i + 1} de ${slides.length}`}
            // Só a lâmina à vista recebe foco: o Tab não passa pelos textos das outras (as setas trocam de lâmina).
            inert={i !== index}
            className="w-full shrink-0 snap-center snap-always"
          >
            <SlideFrame>
              <SlideCanvas
                slide={slide}
                index={i}
                total={slides.length}
                style={style}
                company={company}
                onChange={onSlideChange && ((changed) => onSlideChange(i, changed))}
              />
            </SlideFrame>
          </div>
        ))}
      </div>

      {thumbnails ? (
        // Com as miniaturas, deslizar na lâmina e tocar numa miniatura bastam no celular: as setas ficam onde há mouse.
        <div className="mt-3 flex items-center gap-2">
          <button
            type="button"
            onClick={() => step(-1)}
            disabled={index === 0}
            aria-label="Lâmina anterior"
            className={`${arrow} hidden [@media(pointer:fine)]:flex`}
          >
            <ChevronLeft size={20} />
          </button>
          <Thumbnails slides={slides} style={style} company={company} index={index} onPick={pick} />
          <button
            type="button"
            onClick={() => step(1)}
            disabled={index === last}
            aria-label="Próxima lâmina"
            className={`${arrow} hidden [@media(pointer:fine)]:flex`}
          >
            <ChevronRight size={20} />
          </button>
          <span className="sr-only" aria-live="polite">
            Lâmina {index + 1} de {slides.length}
          </span>
        </div>
      ) : (
        <div className="mt-3 flex items-center justify-between gap-3">
          <button type="button" onClick={() => step(-1)} disabled={index === 0} aria-label="Lâmina anterior" className={`${arrow} flex`}>
            <ChevronLeft size={20} />
          </button>
          <div className="flex min-w-0 items-center gap-3">
            <span className="flex items-center gap-1.5" aria-hidden="true">
              {slides.map((_, i) => (
                <span
                  key={i}
                  className={`h-1.5 rounded-full transition-all duration-300 ease-mira ${i === index ? 'w-5 bg-mira-blue' : 'w-1.5 bg-slate-300'}`}
                />
              ))}
            </span>
            <span className="text-xs font-semibold tabular-nums text-mira-muted" aria-hidden="true">
              {index + 1}/{slides.length}
            </span>
            <span className="sr-only" aria-live={rotating ? 'off' : 'polite'}>
              Lâmina {index + 1} de {slides.length}
            </span>
          </div>
          <button type="button" onClick={() => step(1)} disabled={index === last} aria-label="Próxima lâmina" className={`${arrow} flex`}>
            <ChevronRight size={20} />
          </button>
        </div>
      )}
    </section>
  )
}

interface ThumbnailsProps {
  slides: Slide[]
  style: CarouselStyle
  company: string
  index: number
  onPick: (index: number) => void
}

/**
 * Fileira de mini lâminas. Rola quando 8 a 10 não cabem, e a atual fica sempre à vista. No teclado é uma parada só:
 * as setas, Home e End andam entre as miniaturas.
 */
function Thumbnails({ slides, style, company, index, onPick }: ThumbnailsProps) {
  const strip = useRef<HTMLDivElement>(null)
  const buttons = useRef<(HTMLButtonElement | null)[]>([])
  const reduceMotion = useReducedMotion()
  const last = slides.length - 1

  const register = useCallback((i: number, el: HTMLButtonElement | null) => {
    buttons.current[i] = el
  }, [])

  // Só a fileira rola (nunca a página): a miniatura atual vai para o meio.
  useEffect(() => {
    const el = strip.current
    const thumb = buttons.current[index]
    if (!el || !thumb) return
    el.scrollTo({ left: thumb.offsetLeft - (el.clientWidth - thumb.offsetWidth) / 2, behavior: reduceMotion ? 'auto' : 'smooth' })
  }, [index, reduceMotion])

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    let target: number
    if (e.key === 'ArrowRight') target = Math.min(last, index + 1)
    else if (e.key === 'ArrowLeft') target = Math.max(0, index - 1)
    else if (e.key === 'Home') target = 0
    else if (e.key === 'End') target = last
    else return
    e.preventDefault()
    onPick(target)
    buttons.current[target]?.focus()
  }

  return (
    <div
      ref={strip}
      role="group"
      aria-label="Escolher lâmina"
      onKeyDown={onKeyDown}
      className="scrollbar-none relative min-w-0 flex-1 overflow-x-auto p-1.5"
    >
      <div className="mx-auto flex w-max gap-2">
        {slides.map((slide, i) => (
          <Thumb
            key={i}
            slide={slide}
            index={i}
            total={slides.length}
            style={style}
            company={company}
            current={i === index}
            onPick={onPick}
            register={register}
          />
        ))}
      </div>
    </div>
  )
}

interface ThumbProps {
  slide: Slide
  index: number
  total: number
  style: CarouselStyle
  company: string
  current: boolean
  onPick: (index: number) => void
  register: (index: number, el: HTMLButtonElement | null) => void
}

// Só redesenha a miniatura da lâmina que mudou: digitar numa lâmina não refaz as outras.
const Thumb = memo(function Thumb({ slide, index, total, style, company, current, onPick, register }: ThumbProps) {
  return (
    <button
      ref={(el) => register(index, el)}
      type="button"
      tabIndex={current ? 0 : -1}
      aria-label={`Lâmina ${index + 1}: ${slide.headline}`}
      aria-current={current ? 'true' : undefined}
      onClick={() => onPick(index)}
      // 36 px de largura na tela e 44 px de área de toque (o ::before invisível cobre o espaço até a vizinha).
      className={`relative block w-9 shrink-0 rounded-[7px] transition-shadow duration-200 ease-mira before:absolute before:-inset-x-1 before:inset-y-0 before:content-[''] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-mira-ink focus-visible:ring-offset-2 ${
        current ? 'ring-2 ring-mira-ink ring-offset-2' : 'ring-1 ring-black/10 hover:ring-mira-ink/30'
      }`}
    >
      <span aria-hidden="true" className="block overflow-hidden rounded-[7px]">
        <SlideFrame>
          <SlideCanvas slide={slide} index={index} total={total} style={style} company={company} />
        </SlideFrame>
      </span>
    </button>
  )
})
