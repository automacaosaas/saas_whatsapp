import { useCallback, useEffect, useMemo, useReducer, useRef, useState, useSyncExternalStore } from 'react'
import type { RefObject } from 'react'
import { initialState, nextWake, step, view } from './player'
import type { PlayerEvent, PlayerState, StageView } from './player'
import { FIRST_SCENE } from './scenes'
import type { SceneId } from './scenes'

/**
 * O relógio das cenas (spec v2, 3.3): liga o tocador puro (player.ts) ao relógio de parede, à visibilidade do palco e
 * à preferência por menos movimento.
 *
 * - Toca sozinha uma vez só: na primeira vez que o PÉ da conversa do dono (onde o cartão aparece) entra na janela com
 *   80 px de folga, a cena `horario` vai até o cartão e espera. Assim as mensagens e o cartão aparecem onde o
 *   visitante está olhando (os celulares são altos: com "metade do palco" a cena tocava abaixo da dobra).
 *   Se o pé já estava à vista quando a ilha hidratou porque a página ABRIU ali (link direto com `#`, recarregar,
 *   voltar), fica terminada: o seletor e o botão de repetir começam as coisas. Quem chegou rolando (ou pelo link "Ver
 *   a Luvela em ação") vê a cena tocar, mesmo que a ilha só termine de carregar depois de o palco aparecer.
 * - A cena que tocou sozinha para quando menos de 35% do palco está à vista, e volta do mesmo passo. A que o visitante
 *   começou (o seletor, o repetir) não para por isso: o palco vem para a tela (bring.ts) e a cena segue. A aba
 *   escondida para as duas.
 * - Com menos movimento: nada toca; o seletor troca conversas terminadas, na hora. Com economia de dados
 *   (`saveData`): nada toca sozinho; o seletor e o repetir funcionam.
 * - Nada de rede, de IA ou de guardar: só timers.
 */
export const PAUSE_RATIO = 0.35
/** A folga embaixo: o pé da conversa precisa estar tanto acima do fim da janela para a cena tocar sozinha (px). */
export const AUTOPLAY_FOOT_MARGIN_PX = 80
/** O pé da conversa do dono, dentro da caixa dos celulares. */
export const FOOT_SELECTOR = '[data-phone="dono"] [data-acao-foot]'

const REDUCED_MOTION = '(prefers-reduced-motion: reduce)'

/**
 * A página abriu já neste ponto? Recarregar e voltar devolvem a rolagem de antes; um endereço com `#` abre na âncora.
 * Em qualquer outro caso a página abriu no topo, e quem está vendo o palco chegou até ele rolando.
 */
export function openedHere(view: Window | null | undefined): boolean {
  if (!view) return false
  try {
    const entry = view.performance?.getEntriesByType?.('navigation')[0] as PerformanceNavigationTiming | undefined
    // Sem a medição da navegação (navegador antigo): um `#` no endereço conta como link direto.
    if (!entry) return view.location.hash.length > 1
    return entry.type === 'reload' || entry.type === 'back_forward' || entry.name.includes('#')
  } catch {
    return false
  }
}

/** O visitante pediu economia de dados (`navigator.connection.saveData`)? */
export function savesData(view: Window | null | undefined): boolean {
  try {
    return Boolean((view?.navigator as (Navigator & { connection?: { saveData?: boolean } }) | undefined)?.connection?.saveData)
  } catch {
    return false
  }
}

function reducedQuery(): MediaQueryList | null {
  try {
    return typeof window !== 'undefined' && typeof window.matchMedia === 'function' ? window.matchMedia(REDUCED_MOTION) : null
  } catch {
    return null
  }
}

function subscribeReduced(onChange: () => void): () => void {
  const list = reducedQuery()
  if (!list || typeof list.addEventListener !== 'function') return () => undefined
  list.addEventListener('change', onChange)
  return () => list.removeEventListener('change', onChange)
}

const readReduced = () => reducedQuery()?.matches ?? false
// No servidor (e no primeiro desenho da hidratação) vale "movimento permitido": o HTML é o mesmo para todo mundo.
const readReducedOnServer = () => false

interface Action {
  event: PlayerEvent
  now: number
}

const reduce = (state: PlayerState, action: Action): PlayerState => step(state, action.event, action.now)

export interface ScenePlayer {
  state: PlayerState
  view: StageView
  /** `prefers-reduced-motion: reduce`. */
  reduced: boolean
  /** Escolhe uma situação (a mesma de novo: toca outra vez). */
  pick: (scene: SceneId) => void
  /** Toca a situação atual do começo. */
  replay: () => void
  accept: () => void
  decline: () => void
}

/** `target`: a caixa dos celulares, cuja visibilidade manda no relógio. */
export function useScenePlayer(target: RefObject<HTMLElement | null>): ScenePlayer {
  const [state, dispatch] = useReducer(reduce, FIRST_SCENE, initialState)
  const reduced = useSyncExternalStore(subscribeReduced, readReduced, readReducedOnServer)
  // Cada vez que o timer dispara, o efeito do relógio roda de novo, mesmo que o estado não tenha mudado.
  const [beat, setBeat] = useState(0)

  const send = useCallback((event: PlayerEvent) => dispatch({ event, now: Date.now() }), [])

  // O visitante já começou alguma coisa (ou o palco já estava à vista ao hidratar): a cena não toca mais sozinha.
  const autoplayUsed = useRef(false)
  // A cena em curso foi o visitante que começou: sair da tela não a para.
  const byVisitor = useRef(false)
  const reducedRef = useRef(reduced)
  reducedRef.current = reduced

  // O relógio: um timer só, para o próximo instante em que algo muda.
  useEffect(() => {
    if (state.pausedAt !== null) return
    const next = nextWake(state)
    if (next === null) return
    const delay = Math.max(0, state.startedAt + next - Date.now())
    const id = setTimeout(() => {
      send({ type: 'tick' })
      setBeat((n) => n + 1)
    }, delay)
    return () => clearTimeout(id)
  }, [state, beat, send])

  // Menos movimento ligado no meio de uma cena: a conversa terminada, na hora.
  useEffect(() => {
    if (reduced) send({ type: 'show' })
  }, [reduced, send])

  // A visibilidade: toca sozinha (uma vez), para e volta.
  useEffect(() => {
    const el = target.current
    const doc = el?.ownerDocument
    if (!el || !doc) return
    let inView = true
    let first = true
    const sync = () => send({ type: (inView || byVisitor.current) && doc.visibilityState !== 'hidden' ? 'resume' : 'pause' })

    let observer: IntersectionObserver | null = null
    let footObserver: IntersectionObserver | null = null
    const foot = el.querySelector(FOOT_SELECTOR)
    if (typeof IntersectionObserver === 'function') {
      observer = new IntersectionObserver(
        (entries) => {
          const entry = entries[entries.length - 1]
          if (!entry) return
          inView = (entry.isIntersecting ? entry.intersectionRatio : 0) >= PAUSE_RATIO
          sync()
        },
        { threshold: [0, PAUSE_RATIO, 1] },
      )
      observer.observe(el)
      if (foot) {
        footObserver = new IntersectionObserver(
          (entries) => {
            const entry = entries[entries.length - 1]
            if (!entry) return
            const wasFirst = first
            first = false
            if (!entry.isIntersecting || autoplayUsed.current) return
            autoplayUsed.current = true
            // A página abriu com o pé da conversa à vista (link direto, recarregar): fica terminada, para não tirar da
            // frente o que a pessoa está lendo. Em todos os outros casos, a primeira vez toca.
            const alreadyThere = wasFirst && openedHere(doc.defaultView)
            if (!alreadyThere && !reducedRef.current && !savesData(doc.defaultView)) send({ type: 'play' })
          },
          { rootMargin: `0px 0px -${AUTOPLAY_FOOT_MARGIN_PX}px 0px`, threshold: 0 },
        )
        footObserver.observe(foot)
      } else {
        autoplayUsed.current = true
      }
    } else {
      // Sem IntersectionObserver não dá para saber quando o palco aparece: nada toca sozinho.
      autoplayUsed.current = true
    }

    doc.addEventListener('visibilitychange', sync)
    return () => {
      observer?.disconnect()
      footObserver?.disconnect()
      doc.removeEventListener('visibilitychange', sync)
    }
  }, [target, send])

  /** O visitante começou a cena: ela anda mesmo com o palco fora da tela (ele está vindo para ela). */
  const start = useCallback(
    (event: PlayerEvent) => {
      autoplayUsed.current = true
      byVisitor.current = true
      send(event)
      if (target.current?.ownerDocument.visibilityState !== 'hidden') send({ type: 'resume' })
    },
    [send, target],
  )
  const pick = useCallback((scene: SceneId) => start(reducedRef.current ? { type: 'show', scene } : { type: 'play', scene }), [start])
  const replay = useCallback(() => start(reducedRef.current ? { type: 'show' } : { type: 'play' }), [start])
  const accept = useCallback(() => send({ type: 'accept' }), [send])
  const decline = useCallback(() => send({ type: 'decline' }), [send])

  const stage = useMemo(() => view(state), [state])

  return { state, view: stage, reduced, pick, replay, accept, decline }
}
