import { useReducedMotionConfig } from 'motion/react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { RefObject } from 'react'
import type { IrisState } from '../lib/iris'
import { RobotFace } from './robot/RobotFace'
import { variantFor } from './robot/look'
import type { RobotVariant } from './robot/look'
import { createRobotController } from './robot/robotController'
import type { RobotController } from './robot/robotController'

interface Props {
  /** O que a Luvela está fazendo (veja `IrisState`). Sem estado, repouso. */
  state?: IrisState
  /** Lado em px: 22–28 (avatar no chat), 32 (cabeçalho do painel), 42–46 (botão flutuante), 64+ (modo voz). */
  size?: number
  /** Volume da voz, de 0 a 1, enquanto grava (ouvindo). */
  level?: number
  /** Avisos abertos, no ponto noite (tem algo para você). Sem número, o ponto aparece sozinho. */
  count?: number
  /** Muda quando o dono troca de tela: em repouso, o robô dá uma olhada para o conteúdo novo e volta. */
  lookKey?: string
  /**
   * O robô "vivo" da tela (o botão flutuante e o cabeçalho do painel): pisca de vez em quando, com mouse os olhos
   * seguem o ponteiro, e só ele acende a luz da antena (uma luz por tela). Os avatares da conversa não usam: lá eles
   * são só um desenho, com a ponta da antena apagada.
   */
  alive?: boolean
  className?: string
}

/** Estados que rodam enquanto a Luvela trabalha. */
const LOOPING: ReadonlySet<IrisState> = new Set<IrisState>(['thinking', 'acting', 'listening'])

/**
 * O robô da Luvela no app: o mesmo rosto do site (`RobotFace`), na variante cheia abaixo de 64 px. É decoração
 * (`aria-hidden`): quem usa diz o estado em texto (veja `irisText`). Os gestos e os laços de cada estado vêm do
 * `robotController`, que só nasce quando há o que mexer: parado (um avatar da conversa, ou qualquer robô com "menos
 * movimento"), ele é só um desenho, sem nenhuma animação montada, e pode haver muitos na tela sem custo.
 */
export function MiraOrb({
  state = 'idle',
  size = 28,
  level = 0,
  count = 0,
  lookKey,
  alive = false,
  className = '',
}: Props) {
  const still = useReducedMotionConfig() ?? false
  const variant = variantFor(size)
  const svg = useRef<SVGSVGElement>(null)
  // O que o React desenhou; depois disso, quem troca o desenho é o controlador (o React não mexe mais nele). Mudou a
  // variante ou a luz: um desenho novo, a partir do estado de agora.
  const [drawn, setDrawn] = useState({ variant, lit: alive, state })
  if (drawn.variant !== variant || drawn.lit !== alive) setDrawn({ variant, lit: alive, state })

  const moving = !still && LOOPING.has(state)
  const lively = !still && alive
  // Sem movimento, um controlador só para trocar o desenho na hora; com movimento, também para os laços e gestos.
  const needed = moving || lively || state !== drawn.state
  const robotFor = useRobot(svg, still, alive, variant)
  const pulse = useArrivalPulse(state === 'attention' ? count : 0)

  useLayoutEffect(() => {
    robotFor(needed)?.setState(state)
  }, [robotFor, needed, state])

  // Ouvindo: a boca abre e a luz da antena cresce com a voz.
  useEffect(() => {
    if (state === 'listening') robotFor(false)?.setLevel(level)
  }, [robotFor, state, level])

  // Chegou algo: um anel sai da luz da antena, uma vez (a própria luz chama atenção, sem outro ponto quente na tela).
  // Só no robô aceso; com menos movimento, fica só o ponto com o número.
  const seenPulse = useRef(0)
  useEffect(() => {
    if (pulse === seenPulse.current) return
    seenPulse.current = pulse
    if (!still && alive) robotFor(true)?.attention()
  }, [robotFor, pulse, still, alive])

  // Trocou de tela: em repouso, uma olhada para o conteúdo novo (o meio da área principal; sem medida, para cima e
  // para a esquerda, que é onde fica a tela vista do canto de baixo) e de volta. Com menos movimento, nada.
  const seenLook = useRef(lookKey)
  useEffect(() => {
    if (lookKey === seenLook.current) return
    seenLook.current = lookKey
    const restful = state === 'idle' || state === 'attention' || state === 'error'
    const el = svg.current
    if (still || lookKey === undefined || !restful || !el) return
    const content = (el.closest('main') ?? document.querySelector('main'))?.getBoundingClientRect()
    const own = el.getBoundingClientRect()
    robotFor(true)?.glance(
      content && content.width > 0
        ? { x: content.left + content.width / 2, y: content.top + content.height / 2 }
        : { x: own.left - 300, y: own.top - 300 },
    )
  }, [robotFor, lookKey, state, still])

  const dot = state === 'attention'
  const badge = count > 9 ? '9+' : count > 0 ? String(count) : ''
  const big = size >= 40

  return (
    <span
      aria-hidden="true"
      data-iris={state}
      data-iris-motion={moving ? 'loop' : 'still'}
      data-iris-alive={lively ? 'true' : undefined}
      className={`relative inline-flex shrink-0 ${className}`}
      style={{ width: size, height: size }}
    >
      {/* Trocou de variante (passou de 64 px) ou de luz: um desenho novo, sem nada do controlador anterior. */}
      <RobotFace
        key={`${drawn.variant}-${drawn.lit ? 'lit' : 'unlit'}`}
        ref={svg}
        size={size}
        variant={drawn.variant}
        state={drawn.state}
        lit={drawn.lit}
        className="block"
      />

      {/* O ponto noite com o número de avisos (o mesmo da pílula "De olho"). */}
      {dot && (
        <span
          className={`absolute -right-0.5 -top-0.5 flex items-center justify-center rounded-full bg-mira-ink font-semibold leading-none text-white ring-2 ring-white ${
            badge && big ? 'h-5 min-w-5 px-1 text-[11px]' : big ? 'h-3.5 w-3.5' : 'h-2.5 w-2.5'
          }`}
        >
          {big ? badge : null}
        </span>
      )}
    </span>
  )
}

/**
 * O controlador do robô, criado só quando pedido (`robotFor(true)`) e refeito quando muda o que ele leva de nascença
 * (movimento, "vivo", variante). `robotFor(false)` devolve o que já existe, sem criar.
 */
function useRobot(svg: RefObject<SVGSVGElement | null>, still: boolean, alive: boolean, variant: RobotVariant) {
  const robot = useRef<RobotController | null>(null)

  useLayoutEffect(() => {
    void variant
    return () => {
      robot.current?.destroy()
      robot.current = null
    }
  }, [still, alive, variant])

  return useCallback(
    (create: boolean): RobotController | null => {
      void variant
      if (!robot.current && create && svg.current) {
        robot.current = createRobotController(svg.current, {
          motion: still ? 'reduced' : 'full',
          follow: alive,
          idleBlink: alive,
          wander: false,
          // Quem usa já volta do "feito" no tempo dele (IRIS_DONE_MS): o desenho segue a prop.
          doneMs: null,
        })
      }
      return robot.current
    },
    [svg, still, alive, variant],
  )
}

/** Cada vez que o número sobe (chegou um aviso), um pulso novo; o primeiro número também conta. */
function useArrivalPulse(count: number): number {
  const [pulse, setPulse] = useState(0)
  const last = useRef(0)
  useEffect(() => {
    if (count > last.current) setPulse((p) => p + 1)
    last.current = count
  }, [count])
  return pulse
}
