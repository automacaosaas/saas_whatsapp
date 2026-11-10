import type { Enhancer } from '../../enhance/types'
import { SIGNAL_CYCLES, SIGNAL_PERIOD_MS, SIGNAL_STAGGER_MS, SIGNAL_THRESHOLD, SIGNAL_TRAVEL_MS } from './signals'

/**
 * O realce do diagrama das Conexões (docs/MIRA_SITE.md, seção 4.7), sem React e sem biblioteca (Web Animations do
 * próprio navegador): quando o diagrama entra na tela, um ponto de sinal corre de cada nó pronto até o centro, em
 * cascata, por 3 ciclos, e para; passar o mouse numa pílula pronta manda um sinal só dela. Nada nos "em breve". Com
 * menos movimento, nada anima (o diagrama do servidor já está inteiro).
 *
 * No quadro largo o sinal vai em linha reta do nó ao robô; no vertical, ele sobe pela espinha (e some atrás das
 * pílulas, aparecendo nos vãos).
 */

interface Point {
  x: number
  y: number
}

const EASING = 'cubic-bezier(0.65, 0, 0.35, 1)'
// Escritas por extenso para o Tailwind gerar as classes deste arquivo.
const LAYER_CLASS = 'pointer-events-none absolute inset-0 z-[5] overflow-visible'
const DOT_CLASS = {
  blue: 'absolute left-0 top-0 -ml-[3px] -mt-[3px] h-[6px] w-[6px] rounded-full bg-[#2563EB] shadow-[0_0_0_3px_rgba(37,99,235,.18)]',
  green: 'absolute left-0 top-0 -ml-[3px] -mt-[3px] h-[6px] w-[6px] rounded-full bg-[#10B981] shadow-[0_0_0_3px_rgba(16,185,129,.2)]',
} as const

/** O caminho de um sinal, em px dentro do diagrama: do nó ao centro (com um canto quando sobe pela espinha). */
export function signalPath(node: DOMRect, hub: DOMRect, box: DOMRect, wide: boolean): Point[] {
  const rel = (x: number, y: number): Point => ({ x: x - box.left, y: y - box.top })
  const hubCenter = rel(hub.left + hub.width / 2, hub.top + hub.height / 2)
  const nodeCenter = rel(node.left + node.width / 2, node.top + node.height / 2)
  if (wide) return [nodeCenter, hubCenter]
  const spineX = hubCenter.x
  const end = { x: spineX, y: hub.bottom - box.top - 10 }
  // Uma coluna: a pílula está em cima da espinha; o sinal sai do topo dela e sobe.
  if (Math.abs(nodeCenter.x - spineX) < 8) return [{ x: spineX, y: node.top - box.top }, end]
  // Duas colunas: sai da borda que dá para a espinha, vai até ela e sobe.
  const edgeX = nodeCenter.x < spineX ? node.right - box.left : node.left - box.left
  return [
    { x: edgeX, y: nodeCenter.y },
    { x: spineX, y: nodeCenter.y },
    end,
  ]
}

const distance = (a: Point, b: Point) => Math.hypot(b.x - a.x, b.y - a.y)

/** Os quadros-chave da posição ao longo do caminho (o tempo de cada trecho é proporcional ao tamanho dele). */
export function signalKeyframes(path: readonly Point[]): Keyframe[] {
  const lengths = path.slice(1).map((p, i) => distance(path[i], p))
  const total = lengths.reduce((sum, l) => sum + l, 0) || 1
  let walked = 0
  return path.map((p, i) => {
    if (i > 0) walked += lengths[i - 1]
    const offset = i === path.length - 1 ? 1 : Math.round((walked / total) * 1000) / 1000
    return { transform: `translate(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px)`, offset }
  })
}

/** O sinal aparece logo depois de sair e some ao chegar. */
export const SIGNAL_FADE: Keyframe[] = [
  { opacity: 0, offset: 0 },
  { opacity: 1, offset: 0.12 },
  { opacity: 1, offset: 0.86 },
  { opacity: 0, offset: 1 },
]

const enhance: Enhancer = (root, ctx) => {
  const diagram = root.querySelector<HTMLElement>('[data-nexo]')
  const hub = root.querySelector<HTMLElement>('[data-nexo-hub]')
  if (ctx.motion === 'reduced' || !diagram || !hub || typeof diagram.animate !== 'function') return () => undefined

  const nodes = Array.from(root.querySelectorAll<HTMLElement>('[data-nexo-node]'))
  const robot = hub.querySelector<SVGSVGElement>('svg')
  const layer = document.createElement('div')
  layer.setAttribute('aria-hidden', 'true')
  layer.className = LAYER_CLASS
  diagram.appendChild(layer)
  const running = new Set<Animation>()
  const wideQuery = typeof matchMedia === 'function' ? matchMedia('(min-width: 1024px)') : null

  const track = (animation: Animation, after?: () => void) => {
    running.add(animation)
    const done = () => {
      running.delete(animation)
      after?.()
    }
    animation.onfinish = done
    animation.oncancel = done
  }

  const send = (node: HTMLElement, delay: number, color: keyof typeof DOT_CLASS) => {
    const path = signalPath(node.getBoundingClientRect(), hub.getBoundingClientRect(), diagram.getBoundingClientRect(), Boolean(wideQuery?.matches))
    const dot = document.createElement('span')
    dot.className = DOT_CLASS[color]
    dot.style.opacity = '0'
    layer.appendChild(dot)
    const timing: KeyframeAnimationOptions = { duration: SIGNAL_TRAVEL_MS, delay, fill: 'both' }
    track(dot.animate(SIGNAL_FADE, timing))
    track(dot.animate(signalKeyframes(path), { ...timing, easing: EASING }), () => dot.remove())
  }

  const breathe = (delay: number) => {
    if (!robot) return
    track(
      robot.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.06)' }, { transform: 'scale(1)' }], {
        duration: 600,
        delay,
        easing: 'ease-out',
      }),
    )
  }

  // Os 3 ciclos, uma vez, quando o diagrama entra na tela.
  let played = false
  const observer =
    typeof IntersectionObserver === 'function'
      ? new IntersectionObserver(
          (entries) => {
            if (played || !entries.some((e) => e.isIntersecting && e.intersectionRatio >= SIGNAL_THRESHOLD)) return
            played = true
            observer?.disconnect()
            for (let cycle = 0; cycle < SIGNAL_CYCLES; cycle++) {
              nodes.forEach((node, i) => send(node, cycle * SIGNAL_PERIOD_MS + i * SIGNAL_STAGGER_MS, i % 2 ? 'green' : 'blue'))
              breathe(cycle * SIGNAL_PERIOD_MS + (nodes.length - 1) * SIGNAL_STAGGER_MS + SIGNAL_TRAVEL_MS - 200)
            }
          },
          { threshold: [0, SIGNAL_THRESHOLD] },
        )
      : null
  observer?.observe(diagram)

  // Passar o mouse numa pílula pronta: um sinal só dela (um por vez por pílula).
  const busy = new WeakSet<HTMLElement>()
  const onEnter = (event: PointerEvent) => {
    if (event.pointerType !== 'mouse') return
    const node = event.currentTarget as HTMLElement
    if (busy.has(node)) return
    busy.add(node)
    send(node, 0, 'blue')
    setTimeout(() => busy.delete(node), SIGNAL_TRAVEL_MS)
  }
  nodes.forEach((node) => node.addEventListener('pointerenter', onEnter))

  return () => {
    observer?.disconnect()
    nodes.forEach((node) => node.removeEventListener('pointerenter', onEnter))
    running.forEach((animation) => animation.cancel())
    layer.remove()
  }
}

export default enhance
