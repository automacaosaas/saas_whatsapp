import { RotateCcw } from 'lucide-react'
import { m } from 'motion/react'
import { useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode, RefObject } from 'react'
import { EASE } from '../../lib/motion'
import { PersonaAvatar } from '../avatars/Avatar'
import { CHIP } from '../sections/kit/tw'
import { SHADOW_FLOAT } from './classes'
import { PERSONA, SPEED } from './scripts'
import type { TimeBarSpec } from './scripts'
import { useSceneValue } from './useScene'
import type { SceneTime } from './useScene'

/**
 * A moldura do app em que cada cena acontece (docs/MIRA_SITE.md, seção 9.2): o "aparelho" com a barra de cima (tela,
 * a pessoa do exemplo e o selo "Exemplo"), alturas fixas (520 até 1024 px e 560 depois: tocar a cena não mexe a página; no celular, 520 em vez dos 480 da
 * spec para a conversa da S1 caber inteira) e a
 * conversa presa embaixo; na legenda, a frase honesta (o que é teste e o que é exemplo), a barra de tempo das cenas
 * que repetem uma medição, o "Ver de novo" e uma região `status` que fala o resultado da interação, uma vez.
 */

export interface SceneFrameProps {
  /** O nome da tela do app na barra ("Conversa", "Cérebro", "Notas de novembro", "Início"). */
  screen: string
  caption: string
  /** O que a região `status` fala (uma vez por mudança). */
  status?: string
  /** Selo opcional na barra (a partir de 640 px; no celular, o capítulo já mostra). */
  badge?: string
  /** "Ver de novo" (aparece no fim, com movimento permitido). */
  onReplay?: (() => void) | null
  replayLabel?: string
  timeBar?: TimeBarSpec | null
  time: SceneTime
  playing: boolean
  /** Por cima da conversa: o ponteiro fantasma, o que "cai" na tela. */
  overlay?: ReactNode
  /** Embaixo da conversa, fora da lista (a caixa de escrever). */
  footer?: ReactNode
  /** O corpo da moldura (o ponteiro fantasma mede os alvos a partir dele). */
  bodyRef?: RefObject<HTMLDivElement | null>
  sceneRef?: (el: HTMLElement | null) => void
  children: ReactNode
}

export function SceneFrame({
  screen,
  caption,
  status = '',
  badge,
  onReplay,
  replayLabel = 'Ver de novo',
  timeBar,
  time,
  playing,
  overlay,
  footer,
  bodyRef,
  sceneRef,
  children,
}: SceneFrameProps) {
  return (
    <figure ref={sceneRef} className="m-0 w-full">
      <div
        className={`relative flex h-[520px] flex-col overflow-hidden rounded-[28px] bg-[#F5F8FC] text-[#0B1530] ${SHADOW_FLOAT} ring-1 ring-black/5 lg:h-[560px]`}
      >
        <div className="flex h-11 shrink-0 items-center justify-between gap-2 border-b border-slate-200/70 bg-white/80 pl-4 pr-3">
          <p className="min-w-0 truncate text-[14px] font-semibold">{screen}</p>
          <div className="flex shrink-0 items-center gap-2">
            {badge ? <span className={`${CHIP.label} hidden lg:inline-flex`}>{badge}</span> : null}
            <PersonaAvatar persona={PERSONA.id} size={24} />
            <span className="hidden text-[13px] text-[#5B6B86] sm:inline">{`${PERSONA.name} · ${PERSONA.business}`}</span>
            <span className={CHIP.example}>Exemplo</span>
          </div>
        </div>
        <div ref={bodyRef} className="relative flex min-h-0 flex-1 flex-col justify-end gap-3 overflow-hidden px-3 pb-3 pt-4 md:px-4 md:pb-4">
          {children}
          {footer}
          {overlay}
        </div>
      </div>
      <figcaption className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1">
        <span className="min-w-0 flex-[1_1_16rem] text-[13px] leading-[1.5] text-[#5E5D56]">{caption}</span>
        {timeBar ? <TimeBar spec={timeBar} time={time} playing={playing} /> : null}
        {onReplay ? (
          <button
            type="button"
            onClick={onReplay}
            aria-label={replayLabel}
            className={`inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-full px-3 text-[14px] font-semibold text-[#0B1530] ring-1 ring-inset ring-[#CFCEC6] transition-colors hover:bg-[#F2F1EC]`}
          >
            <RotateCcw size={15} aria-hidden="true" />
            Ver de novo
          </button>
        ) : null}
      </figcaption>
      <p role="status" className="sr-only">
        {status}
      </p>
    </figure>
  )
}

/** A barra de tempo (anotação do site): segundos de verdade, com o "2×" enquanto toca. */
function TimeBar({ spec, time, playing }: { spec: TimeBarSpec; time: SceneTime; playing: boolean }) {
  const span = Math.max(1, spec.to - spec.from)
  // Em décimos de segundo: re-renderiza 10 vezes por segundo de verdade, não a cada quadro.
  const tenths = useSceneValue(time, (t) => Math.round(Math.min(1, Math.max(0, (t - spec.from) / span)) * spec.seconds * 10))
  const progress = tenths / (spec.seconds * 10)
  // Tocando, mostra o tempo ("0,0 s" antes de começar a contar); parada, o resultado do teste.
  const running = playing && progress < 1
  return (
    <span className="flex shrink-0 items-center gap-2 font-mono text-[12px] leading-none text-[#5E5D56]">
      <span aria-hidden="true" className="relative h-[3px] w-20 overflow-hidden rounded-full bg-[#CFCEC6]">
        <span className="absolute inset-0 origin-left bg-[#2563EB]" style={{ transform: `scaleX(${progress})` }} />
      </span>
      <span aria-hidden="true" className="tabular-nums">
        {running ? `${(tenths / 10).toFixed(1).replace('.', ',')} s` : spec.end}
      </span>
      {running ? (
        <span aria-hidden="true" className="rounded-full border border-[#7A7970] px-1.5 py-[3px]">
          {`${SPEED}×`}
        </span>
      ) : null}
      <span className="sr-only">{spec.spoken}</span>
    </span>
  )
}

/**
 * O ponteiro fantasma (`aria-hidden`): um círculo de 14 px, tinta a 20% com anel de 1,5 px, que desliza 600 ms até o
 * alvo (`[data-ghost="<alvo>"]` dentro do corpo da moldura) e aperta. Sem alvo, some.
 */
export function GhostPointer({
  target,
  pressing,
  container,
  layoutKey,
}: {
  target: string | null
  pressing: boolean
  container: RefObject<HTMLDivElement | null>
  /** Muda quando o conteúdo mexe (mede o alvo de novo). */
  layoutKey?: unknown
}) {
  const [pos, setPos] = useState<{ x: number; y: number } | null>(null)
  const start = useRef<{ x: number; y: number } | null>(null)
  useLayoutEffect(() => {
    const box = container.current
    const el = target && box ? box.querySelector<HTMLElement>(`[data-ghost="${target}"]`) : null
    if (!box || !el) {
      setPos(null)
      return
    }
    const outer = box.getBoundingClientRect()
    const rect = el.getBoundingClientRect()
    start.current ??= { x: outer.width * 0.82, y: outer.height + 24 }
    setPos({ x: rect.left - outer.left + rect.width / 2, y: rect.top - outer.top + rect.height / 2 })
  }, [target, container, layoutKey])
  if (!pos) return null
  return (
    <m.span
      aria-hidden="true"
      className="pointer-events-none absolute left-0 top-0 z-30 -ml-[7px] -mt-[7px] block h-[14px] w-[14px] rounded-full bg-[#0B1530]/20 ring-[1.5px] ring-[#0B1530]/70"
      initial={start.current ?? false}
      animate={{ x: pos.x, y: pos.y, scale: pressing ? 0.78 : 1 }}
      transition={{ duration: pressing ? 0.12 : 0.6, ease: EASE }}
    />
  )
}
