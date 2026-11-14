import { AnimatePresence, MotionGlobalConfig, animate, motion } from 'motion/react'
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import type { KeyboardEvent as ReactKeyboardEvent, PointerEvent as ReactPointerEvent } from 'react'
import { useIsDesktop, useMediaQuery } from '../lib/assistant'
import { DETAIL_TITLE, moonHint, moonLabel, moonName, takeSpokenAlert } from '../lib/meter'
import { isStrong, moonFraction } from '../lib/moon'
import { EASE, menuMotion, menuMotionBelow } from '../lib/motion'
import { useStore } from '../lib/store'
import type { UsageMeter } from '../lib/types'
import { Moon } from './Moon'
import { Sheet } from './Sheet'
import { UsageDetails, UsageDetailsHeading } from './UsageDetails'

/** A dica de quem passa o mouse espera um pouco (quem só cruza a caixa não vê nada piscar). */
const HINT_DELAY_MS = 400
/** O ponteiro saiu: um instante para ele chegar na dica (ela pode ser apontada, WCAG 1.4.13). */
const HINT_GRACE_MS = 150
/** A lua anda do valor antigo ao novo só quando a mudança aparece (1 ponto ou mais); um pedido move ~0,2%. */
const ANIMATE_FROM = 0.01
/** Espaço em volta do detalhe para decidir se ele abre para cima ou para baixo. */
const POPOVER_GAP_PX = 16

interface Props {
  /** Gravando um áudio: só a lua, sem o rótulo (para caber com "Cancelar" e "Enviar"). */
  compact?: boolean
  /**
   * A caixa está à vista (o painel da Luvela fechado só some). Escondida, a lua não fala: o aviso falado fica para a
   * caixa à vista (ou para quando esta voltar a aparecer).
   */
  active?: boolean
}

/**
 * A lua do mês na caixa de mensagem: um botão de 44 px com a lua de 18 px, que enche como as fases da lua conforme a
 * empresa usa a Luvela. Até 79% é cinza e quieta; de 80% em diante, a tinta noite e o rótulo em ocre ("82%", "Modo
 * econômico", "Volta dia 1º"). Um clique abre "Seu uso deste mês": popover não modal no computador (768 px ou mais),
 * a folha de sempre no celular. Enquanto a lua não chegou (ou se a busca falhou), nada aparece: o grupo da direita é
 * alinhado à direita, então o microfone e o enviar não pulam.
 */
export function MoonGauge({ compact = false, active = true }: Props) {
  const { me, meter, refreshMeter } = useStore()
  if (!meter) return null
  return (
    <Gauge meter={meter} compact={compact} active={active} voiceOn={Boolean(me?.voice?.enabled)} refreshMeter={refreshMeter} />
  )
}

/** O primeiro ancestral que corta o que passa dele (a rolagem da página): o detalhe precisa caber dentro dele. */
function clipBounds(from: Element): { top: number; bottom: number } {
  for (let node = from.parentElement; node && node !== document.body; node = node.parentElement) {
    const overflow = getComputedStyle(node).overflowY
    if (overflow === 'auto' || overflow === 'scroll' || overflow === 'hidden' || overflow === 'clip') {
      const rect = node.getBoundingClientRect()
      return { top: Math.max(0, rect.top), bottom: Math.min(window.innerHeight, rect.bottom) }
    }
  }
  return { top: 0, bottom: window.innerHeight }
}

interface GaugeProps {
  meter: UsageMeter
  compact: boolean
  active: boolean
  voiceOn: boolean
  refreshMeter: () => Promise<boolean>
}

function Gauge({ meter, compact, active, voiceOn, refreshMeter }: GaugeProps) {
  const desktop = useIsDesktop()
  const reduce = useMediaQuery('(prefers-reduced-motion: reduce)', false) || MotionGlobalConfig.skipAnimations
  const [open, setOpen] = useState(false)
  const [hint, setHint] = useState(false)
  const [below, setBelow] = useState(false)
  const [caret, setCaret] = useState<number | null>(null)
  const [maxHeight, setMaxHeight] = useState<number | undefined>(undefined)
  const [said, setSaid] = useState('')
  const button = useRef<HTMLButtonElement>(null)
  const pop = useRef<HTMLDivElement>(null)
  const dialog = useRef<HTMLDivElement>(null)
  const hintTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const titleId = useId()
  const descId = useId()
  const dialogId = useId()

  // ---------- a parte cheia anda do valor antigo ao novo (450 ms), ou muda na hora ----------
  const target = moonFraction(meter)
  const [shown, setShown] = useState(target)
  const shownRef = useRef(target)
  useEffect(() => {
    const from = shownRef.current
    if (reduce || Math.abs(target - from) < ANIMATE_FROM) {
      shownRef.current = target
      setShown(target)
      return
    }
    const controls = animate(from, target, {
      duration: 0.45,
      ease: EASE,
      onUpdate: (value) => {
        shownRef.current = value
        setShown(value)
      },
    })
    return () => controls.stop()
  }, [target, reduce])

  // ---------- o aviso falado, uma vez por limiar por mês ----------
  // Só a caixa à vista fala (o painel fechado, ou a tela atrás de uma folha, não): o aviso não se perde escondido.
  useEffect(() => {
    if (!active || button.current?.closest('[hidden], [inert]')) return
    const text = takeSpokenAlert(meter)
    if (text) setSaid(text)
  }, [meter, active])

  // ---------- a dica ----------
  const clearHintTimer = () => {
    if (hintTimer.current) clearTimeout(hintTimer.current)
    hintTimer.current = null
  }
  const hideHint = useCallback(() => {
    if (hintTimer.current) clearTimeout(hintTimer.current)
    hintTimer.current = null
    setHint(false)
  }, [])
  useEffect(() => () => {
    if (hintTimer.current) clearTimeout(hintTimer.current)
  }, [])
  // Com o mouse em cima (o foco em outro lugar), o Esc também apaga a dica.
  useEffect(() => {
    if (!hint) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') hideHint()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [hint, hideHint])

  const onPointerEnter = (e: ReactPointerEvent) => {
    // No toque, a dica não abre: o toque já abre o detalhe.
    if (e.pointerType === 'touch' || open) return
    clearHintTimer()
    hintTimer.current = setTimeout(() => setHint(true), HINT_DELAY_MS)
  }
  const onPointerLeave = () => {
    clearHintTimer()
    hintTimer.current = setTimeout(() => setHint(false), HINT_GRACE_MS)
  }
  const onFocus = () => {
    if (open || !button.current) return
    let keyboard = false
    try {
      keyboard = button.current.matches(':focus-visible')
    } catch {
      keyboard = false
    }
    if (keyboard) setHint(true)
  }

  // ---------- abrir e fechar ----------
  const toggle = () => {
    hideHint()
    if (open) {
      setOpen(false)
      return
    }
    setOpen(true)
    // Abre na hora com o que já se sabe, e busca o uso de novo sem esperar.
    void refreshMeter()
  }

  const closeToMoon = useCallback(() => {
    setOpen(false)
    button.current?.focus({ preventScroll: true })
  }, [])

  // A caixa saiu da vista (o painel da Luvela fechou): o detalhe e a dica fecham junto, para não voltarem abertos.
  useEffect(() => {
    if (active) return
    setOpen(false)
    hideHint()
  }, [active, hideHint])

  // Esc fecha e devolve o foco para a lua. Marcado como tratado: o painel da Luvela em volta não fecha junto, e uma
  // gravação em curso não é cancelada por ele.
  const onKeyDown = (e: ReactKeyboardEvent) => {
    if (e.key !== 'Escape') return
    if (open) {
      e.preventDefault()
      closeToMoon()
    } else if (hint) {
      e.preventDefault()
      hideHint()
    }
  }

  // No computador o detalhe não é modal: o foco vai para ele ao abrir; um toque fora ou o foco saindo (Tab) fecha.
  const popover = open && desktop
  useEffect(() => {
    if (!popover) return
    dialog.current?.focus({ preventScroll: true })
    const inside = (node: EventTarget | null) =>
      node instanceof Node && Boolean(button.current?.contains(node) || pop.current?.contains(node))
    const onPointerDown = (e: PointerEvent) => {
      if (!inside(e.target)) setOpen(false)
    }
    const onFocusIn = (e: FocusEvent) => {
      if (!inside(e.target)) setOpen(false)
    }
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('focusin', onFocusIn)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('focusin', onFocusIn)
    }
  }, [popover])

  // Abre para cima (como o menu "+"); quando não cabe em cima e cabe melhor embaixo (Rotinas, o Início), abre para
  // baixo. Se nem assim couber inteiro (uma tela baixa), ele rola por dentro. A seta aponta para o meio da lua.
  useLayoutEffect(() => {
    if (!popover) return
    const place = () => {
      const el = pop.current
      const moon = button.current
      if (!el || !moon) return
      const m = moon.getBoundingClientRect()
      const clip = clipBounds(moon)
      const above = m.top - clip.top
      const under = clip.bottom - m.bottom
      // A altura inteira do conteúdo (mesmo quando ele já está rolando por dentro).
      const height = dialog.current?.scrollHeight ?? el.offsetHeight
      const down = above < height + POPOVER_GAP_PX && under > above
      setBelow(down)
      setMaxHeight(Math.max(200, Math.floor((down ? under : above) - POPOVER_GAP_PX)))
      setCaret(Math.round(m.left + m.width / 2 - el.getBoundingClientRect().left - 6))
    }
    place()
    window.addEventListener('resize', place)
    return () => window.removeEventListener('resize', place)
  }, [popover, meter])

  const label = compact ? null : moonLabel(meter)
  const strong = isStrong(meter)
  const motionProps = reduce ? {} : below ? menuMotionBelow : menuMotion

  return (
    <>
      {/* `moon-slot`, `moon-button` e `moon-label-fold`: a caixa estreita encolhe a lua pelo CSS (index.css). */}
      <span
        className={`moon-slot relative inline-flex shrink-0 ${compact ? 'is-compact' : ''}`}
        onPointerEnter={onPointerEnter}
        onPointerLeave={onPointerLeave}
      >
        <button
          ref={button}
          type="button"
          onClick={toggle}
          onFocus={onFocus}
          onBlur={hideHint}
          onKeyDown={onKeyDown}
          aria-label={moonName(meter)}
          aria-haspopup="dialog"
          aria-expanded={open}
          aria-controls={popover ? dialogId : undefined}
          data-moon-state={meter.state}
          className={`moon-button inline-flex h-11 min-w-11 shrink-0 items-center justify-center gap-1.5 rounded-full transition-colors duration-150 hover:bg-[var(--luvela-papel)] aria-expanded:bg-[var(--luvela-papel)] ${
            label ? 'px-3' : ''
          }`}
        >
          <Moon p={shown} size={18} strong={strong} />
          {label && (
            // O nome do botão já diz o rótulo (e mais): o leitor de tela não ouve duas vezes.
            <span
              key={meter.state}
              aria-hidden="true"
              className={`moon-label whitespace-nowrap text-[13px] font-[650] tabular-nums text-luvela-atencao-texto ${
                label.long === label.short ? '' : 'moon-label-fold'
              }`}
            >
              {label.long === label.short ? (
                label.long
              ) : (
                <>
                  <span className="moon-label-long">{label.long}</span>
                  <span className="moon-label-short">{label.short}</span>
                </>
              )}
            </span>
          )}
        </button>
        {hint && !open && (
          // A faixa de baixo é transparente: o ponteiro vai da lua até a dica sem ela sumir no caminho.
          <span aria-hidden="true" data-testid="moon-hint" className="absolute bottom-full right-0 z-30 pb-2">
            <span className="block whitespace-nowrap rounded-lg bg-[#26282e] px-2.5 py-1.5 text-xs font-semibold leading-snug text-white shadow-soft">
              {moonHint(meter)}
            </span>
          </span>
        )}
      </span>

      {/* No DOM, o detalhe vem logo depois da lua: o Tab vai da lua para o detalhe e dele para o microfone. */}
      <AnimatePresence>
        {popover && (
          <motion.div
            ref={pop}
            key="moon-details"
            {...motionProps}
            onKeyDown={onKeyDown}
            data-moon-open=""
            className={`absolute right-[-4px] z-20 w-80 max-w-[calc(100vw-32px)] ${
              below ? 'top-[calc(100%+10px)] origin-top-right' : 'bottom-[calc(100%+10px)] origin-bottom-right'
            }`}
          >
            <UsageDetails
              meter={meter}
              variant="popover"
              id={dialogId}
              dialogRef={dialog}
              maxHeight={maxHeight}
              titleId={titleId}
              descId={descId}
              voiceOn={voiceOn}
              onNavigate={() => setOpen(false)}
            />
            {caret !== null && (
              <span
                aria-hidden="true"
                className={`absolute h-3 w-3 rotate-45 bg-white ${
                  below ? '-top-1.5 shadow-[-1px_-1px_0_rgba(11,21,48,0.08)]' : '-bottom-1.5 shadow-[1px_1px_0_rgba(11,21,48,0.08)]'
                }`}
                style={{ left: caret }}
              />
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {!desktop && (
        <Sheet
          open={open}
          onClose={() => setOpen(false)}
          title={DETAIL_TITLE}
          heading={<UsageDetailsHeading meter={meter} titleId={titleId} variant="sheet" />}
          describedBy={descId}
        >
          <UsageDetails
            meter={meter}
            variant="sheet"
            titleId={titleId}
            descId={descId}
            voiceOn={voiceOn}
            onNavigate={() => setOpen(false)}
          />
        </Sheet>
      )}

      {/* O aviso falado: uma vez por limiar por mês (80%, mês cheio e pausado), guardado no aparelho. */}
      <p aria-live="polite" className="sr-only" data-testid="moon-said">
        {said}
      </p>
    </>
  )
}
