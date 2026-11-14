import { createRobotController } from '../../../components/robot/robotController'
import type { RobotController } from '../../../components/robot/robotController'
import { scrubProgress } from '../../enhance/scrub'
import { SCRUB_END } from '../../enhance/types'
import type { EnhanceContext, Enhancer } from '../../enhance/types'

/**
 * O rosto no cartão do envelope (spec v2, 2.9; realce `face`), sem React. A raiz é o envelope (`[data-envelope]`, que
 * também é o `[data-scrub="open"]`).
 *
 * - Quando o cartão termina de sair (o evento `scrub:end`, na primeira vez que `--p` chega a 1), ela dá UMA piscadela
 *   (400 ms, do `robotController`). Se a página já abre com o envelope aberto e na tela (uma âncora para o fim da
 *   página), a piscadela acontece ao ligar.
 * - Com ponteiro fino, os olhos seguem o ponteiro (`follow`). Nada em laço: sem piscar sozinho, sem olhar sozinho.
 * - Com menos movimento: nada (o controlador nem é criado).
 */
export interface FaceDeps {
  /** Cria o controlador do robô (os testes trocam por um espião). */
  robot?: (svg: SVGSVGElement, ctx: EnhanceContext) => RobotController | null
}

const makeRobot: NonNullable<FaceDeps['robot']> = (svg, ctx) => {
  try {
    return createRobotController(svg, { motion: ctx.motion, follow: true, idleBlink: false, wander: false })
  } catch {
    return null
  }
}

/**
 * O envelope já está aberto e na tela? Pela mesma conta do `scrub` (e não pelo `--p` do elemento, que antes de o
 * `scrub` ligar ainda é o valor de descanso do servidor).
 */
function openInView(root: HTMLElement): boolean {
  const view = root.ownerDocument.defaultView
  if (!view) return false
  const box = root.getBoundingClientRect()
  if (box.height <= 0 || box.bottom <= 0) return false
  return scrubProgress('open', box, { width: view.innerWidth, height: view.innerHeight }) >= 1
}

export function enhanceFace(root: HTMLElement, ctx: EnhanceContext, deps: FaceDeps = {}): () => void {
  if (ctx.motion === 'reduced') return () => undefined
  const svg = root.querySelector<SVGSVGElement>('svg[data-robot]')
  const robot = svg ? (deps.robot ?? makeRobot)(svg, ctx) : null
  if (!robot) return () => undefined

  let winked = false
  const wink = () => {
    if (winked) return
    winked = true
    robot.wink()
  }
  root.addEventListener(SCRUB_END, wink)
  if (openInView(root)) wink()

  return () => {
    root.removeEventListener(SCRUB_END, wink)
    robot.destroy()
  }
}

const enhance: Enhancer = (root, ctx) => enhanceFace(root, ctx)

export default enhance
