import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { browserClock, createTimeline } from './timeline'
import type { Clock, SceneStep, Timeline } from './timeline'

/*
 * Como cada cena toca (docs/MIRA_SITE.md, seção 9.2):
 * - o servidor (e a hidratação) desenham o ESTADO FINAL: sem script, para buscadores e com menos movimento, a cena já
 *   está inteira;
 * - hidratada fora da tela, ela volta ao começo e espera; hidratada já à vista, fica no final (com "Ver de novo");
 * - toca uma vez quando fica ≥ 55% à vista, pausa fora da tela e em aba escondida;
 * - uma cena toca por vez: a que começa a tocar pausa a outra;
 * - com menos movimento, nunca toca (a interação do fim continua).
 */

/** A fração da cena à vista para ela tocar. */
export const PLAY_THRESHOLD = 0.55

/** A cena tocando agora (uma por vez na página). */
let activeTimeline: Timeline | null = null

/** O tempo da cena, para as peças que andam continuamente (digitação, barra de tempo, relógio da gravação). */
export interface SceneTime {
  subscribe(listener: () => void): () => void
  get(): number
}

export interface Scene<Action extends string> {
  /** Quantos passos já aconteceram, na ordem do roteiro. */
  readonly step: number
  has(action: Action): boolean
  /** Hidratada: só aí os botões de verdade aparecem (no HTML do servidor, tudo é desenho). */
  readonly hydrated: boolean
  readonly reduced: boolean
  readonly playing: boolean
  /** No fim (no servidor e depois de tocar). */
  readonly finished: boolean
  /** A cena está ≥ 55% à vista (para o ponteiro fantasma esperar a pessoa). */
  readonly inView: boolean
  /** Recomeça e toca (o "Ver de novo"). */
  replay(): void
  readonly time: SceneTime
  /** Para o `IntersectionObserver`: ponha no elemento da cena. */
  readonly ref: (el: HTMLElement | null) => void
}

export interface SceneOptions {
  clock?: Clock
  /** Força o "menos movimento" (testes); sem isto, vale a preferência do sistema. */
  reduced?: boolean
  /** Chamado ao recomeçar (a cena desfaz a interação do fim). */
  onReset?: () => void
}

function prefersReducedMotion(): boolean {
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
    : false
}

export function useScene<Action extends string>(steps: readonly SceneStep<Action>[], options: SceneOptions = {}): Scene<Action> {
  const ordered = useMemo(
    () => steps.map((s, i) => ({ s, i })).sort((a, b) => a.s.at - b.s.at || a.i - b.i).map(({ s }) => s),
    [steps],
  )
  const total = ordered.length ? ordered[ordered.length - 1].at : 0
  const [step, setStep] = useState(ordered.length)
  const [hydrated, setHydrated] = useState(false)
  const [reduced, setReduced] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [inView, setInView] = useState(false)
  const [node, setNode] = useState<HTMLElement | null>(null)

  const elapsed = useRef(total)
  const listeners = useRef(new Set<() => void>())
  const timeline = useRef<Timeline | null>(null)
  /** Já decidiu o que fazer na primeira vez que viu a tela (ficar no fim ou voltar ao começo e esperar). */
  const settled = useRef(false)
  /** Pronta para tocar quando ficar à vista. */
  const armed = useRef(false)
  const visible = useRef(false)
  const onReset = useRef(options.onReset)
  onReset.current = options.onReset
  const clock = options.clock ?? browserClock

  const time = useMemo<SceneTime>(
    () => ({
      subscribe(listener) {
        listeners.current.add(listener)
        return () => listeners.current.delete(listener)
      },
      get: () => elapsed.current,
    }),
    [],
  )

  const emit = useCallback((value: number) => {
    elapsed.current = value
    listeners.current.forEach((listener) => listener())
  }, [])

  // A linha do tempo só existe no navegador (o servidor desenha o fim).
  useEffect(() => {
    const t = createTimeline(ordered, (_s, index) => setStep(index + 1), {
      clock,
      onTick: emit,
      onDone: () => {
        setPlaying(false)
        if (activeTimeline === t) activeTimeline = null
      },
    })
    timeline.current = t
    t.finish()
    return () => {
      t.pause()
      if (activeTimeline === t) activeTimeline = null
      timeline.current = null
    }
  }, [ordered, clock, emit])

  useEffect(() => {
    setHydrated(true)
    if (options.reduced !== undefined) {
      setReduced(options.reduced)
      return
    }
    setReduced(prefersReducedMotion())
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return
    const query = window.matchMedia('(prefers-reduced-motion: reduce)')
    const change = () => setReduced(query.matches)
    query.addEventListener?.('change', change)
    return () => query.removeEventListener?.('change', change)
  }, [options.reduced])

  const play = useCallback(() => {
    const t = timeline.current
    if (!t || t.done) return
    if (activeTimeline && activeTimeline !== t) activeTimeline.pause()
    activeTimeline = t
    t.play()
    setPlaying(true)
  }, [])

  const pause = useCallback(() => {
    const t = timeline.current
    if (!t) return
    t.pause()
    setPlaying(false)
  }, [])

  const rewind = useCallback(() => {
    const t = timeline.current
    if (!t) return
    t.reset()
    setStep(0)
    emit(0)
    onReset.current?.()
  }, [emit])

  // Com menos movimento: o fim, parado (e quem estava tocando para).
  useEffect(() => {
    if (!reduced) return
    const t = timeline.current
    if (t && !t.done) t.finish()
    armed.current = false
    setPlaying(false)
  }, [reduced])

  // Onde a cena está na tela.
  useEffect(() => {
    if (!node || !hydrated || reduced || typeof IntersectionObserver === 'undefined') return
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[entries.length - 1]
        if (!entry) return
        const enough = entry.isIntersecting && entry.intersectionRatio >= PLAY_THRESHOLD
        visible.current = enough
        setInView(enough)
        if (!settled.current) {
          settled.current = true
          // Já à vista ao hidratar (mesmo que só um pedaço): fica no fim, nada some diante da pessoa. Fora da tela: volta
          // ao começo e espera.
          if (!entry.isIntersecting) {
            rewind()
            armed.current = true
          }
          return
        }
        if (enough && armed.current && !document.hidden) play()
        else if (!entry.isIntersecting) pause()
      },
      { threshold: [0, PLAY_THRESHOLD] },
    )
    observer.observe(node)
    return () => observer.disconnect()
  }, [node, hydrated, reduced, play, pause, rewind])

  // Aba escondida: pausa; de volta, continua se a cena está à vista.
  useEffect(() => {
    if (!hydrated || reduced) return
    const change = () => {
      if (document.hidden) pause()
      else if (visible.current && armed.current) play()
    }
    document.addEventListener('visibilitychange', change)
    return () => document.removeEventListener('visibilitychange', change)
  }, [hydrated, reduced, play, pause])

  const replay = useCallback(() => {
    if (reduced) return
    rewind()
    armed.current = true
    play()
  }, [reduced, rewind, play])

  const fired = useMemo(() => new Set(ordered.slice(0, step).map((s) => s.do)), [ordered, step])
  const has = useCallback((action: Action) => fired.has(action), [fired])

  return {
    step,
    has,
    hydrated,
    reduced,
    playing,
    finished: step >= ordered.length,
    inView,
    replay,
    time,
    ref: setNode,
  }
}

/** Um valor que depende do tempo da cena (só re-renderiza quando o valor muda). */
export function useSceneValue<T>(time: SceneTime, select: (elapsed: number) => T): T {
  return useSyncExternalStore(
    time.subscribe,
    () => select(time.get()),
    () => select(time.get()),
  )
}

/**
 * O ponteiro fantasma das cenas que esperam a pessoa (S5 e S6): com a cena à vista e sem toque por `delay` ms, faz a
 * ação. Nunca com menos movimento, nunca antes de hidratar e nunca depois que a pessoa mexeu.
 */
export function useIdleAction(enabled: boolean, delay: number, run: () => void): void {
  const latest = useRef(run)
  latest.current = run
  useEffect(() => {
    if (!enabled) return
    const timer = setTimeout(() => latest.current(), delay)
    return () => clearTimeout(timer)
  }, [enabled, delay])
}
