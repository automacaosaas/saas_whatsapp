/*
 * tilt: a mola e o reflexo dos objetos físicos (spec v2 4.7).
 *
 * Feito à moda do "Tilted Card" e do "Glare Hover" do React Bits (https://reactbits.dev/components/tilted-card e
 * https://reactbits.dev/animations/glare-hover), de David Haz, licença MIT + Commons Clause
 * (ui/bits/LICENSE-react-bits.md). Trazido em 12/11/2026 como comportamento, não como componente: só a mola e o
 * reflexo. Sem giroscópio (ele pede permissão no iOS), sem flutuar parado, sem conteúdo por cima, sem React. O código
 * abaixo foi escrito para este site (a regra de rede do trabalho não deixou baixar a fonte original, então nenhuma
 * linha dela está aqui). O cabeçalho fica para dar o crédito da ideia.
 */

/** Uma mola de um eixo: posição, velocidade e alvo. */
export interface Spring {
  x: number
  v: number
  target: number
}

/** Rigidez e amortecimento crítico (massa 1): chega sem passar do ponto e descansa em cerca de 400 ms. */
export const SPRING = { stiffness: 220, damping: 2 * Math.sqrt(220), restDelta: 0.002, maxStepS: 1 / 30 } as const

/** Avança a mola `dt` segundos (integração semi-implícita, em passos de no máximo 1/30 s: estável em aba lenta). */
export function stepSpring(spring: Spring, dt: number, stiffness: number = SPRING.stiffness, damping: number = SPRING.damping): Spring {
  let left = Math.max(0, dt)
  while (left > 0) {
    const h = Math.min(left, SPRING.maxStepS)
    const force = -stiffness * (spring.x - spring.target) - damping * spring.v
    spring.v += force * h
    spring.x += spring.v * h
    left -= h
  }
  return spring
}

/** A mola parou (perto do alvo e quase sem velocidade)? */
export const atRest = (spring: Spring, delta: number = SPRING.restDelta): boolean =>
  Math.abs(spring.x - spring.target) < delta && Math.abs(spring.v) < delta * 10

export interface TiltOptions {
  /**
   * `tilt`: escreve `--tx`, `--ty` (a inclinação, de −1 a 1) e `--gx`, `--gy` (o reflexo). `glare`: só o reflexo
   * (o palco dos celulares: eles não inclinam).
   */
  mode?: 'tilt' | 'glare'
}

export interface Tilt {
  /** Solta os ouvintes, para os quadros e tira as variáveis do elemento. */
  destroy: () => void
}

const VARS = { tilt: ['--tx', '--ty', '--gx', '--gy'], glare: ['--gx', '--gy'] } as const
const clamp = (value: number) => Math.min(1, Math.max(-1, value))

/**
 * Liga a inclinação no elemento: com o ponteiro em cima, as variáveis CSS seguem o ponteiro por uma mola; quando ele
 * sai, voltam a zero. O CSS faz o resto (`.lv-tile__obj`, `.lv-sheen`, `.lv-phone__glare` leem as variáveis).
 *
 * - Só quadros enquanto algo se mexe: parado, não há `requestAnimationFrame` rodando.
 * - Toque não inclina (`pointerType === 'touch'` é ignorado). Quem chama decide se liga (ponteiro fino, movimento
 *   permitido): enhance/tilt.ts faz isso para o HTML do servidor; dentro de uma ilha, use num `useEffect`.
 */
export function createTilt(el: HTMLElement, options: TiltOptions = {}): Tilt {
  const mode = options.mode ?? 'tilt'
  const view = el.ownerDocument.defaultView
  if (!view || typeof view.requestAnimationFrame !== 'function') return { destroy: () => undefined }

  const sx: Spring = { x: 0, v: 0, target: 0 }
  const sy: Spring = { x: 0, v: 0, target: 0 }
  let frame = 0
  let last: number | null = null
  let written = ''

  const write = () => {
    const x = sx.x.toFixed(2)
    const y = sy.x.toFixed(2)
    const key = `${x},${y}`
    if (key === written) return
    written = key
    if (mode === 'tilt') {
      el.style.setProperty('--tx', x)
      el.style.setProperty('--ty', y)
    }
    el.style.setProperty('--gx', x)
    el.style.setProperty('--gy', y)
  }

  const clear = () => {
    for (const name of VARS[mode]) el.style.removeProperty(name)
    written = ''
  }

  const tick = (now: number) => {
    const dt = last === null ? 1 / 60 : (now - last) / 1000
    last = now
    stepSpring(sx, dt)
    stepSpring(sy, dt)
    if (atRest(sx) && atRest(sy)) {
      sx.x = sx.target
      sy.x = sy.target
      sx.v = 0
      sy.v = 0
      frame = 0
      last = null
      // De volta ao repouso: sem variáveis no elemento (o CSS usa o padrão, 0).
      if (sx.target === 0 && sy.target === 0) clear()
      else write()
      return
    }
    write()
    frame = view.requestAnimationFrame(tick)
  }

  const wake = () => {
    if (!frame) frame = view.requestAnimationFrame(tick)
  }

  const onMove = (event: PointerEvent) => {
    if (event.pointerType === 'touch') return
    const box = el.getBoundingClientRect()
    if (box.width <= 0 || box.height <= 0) return
    sx.target = clamp(((event.clientX - box.left) / box.width) * 2 - 1)
    sy.target = clamp(((event.clientY - box.top) / box.height) * 2 - 1)
    wake()
  }

  const onLeave = () => {
    sx.target = 0
    sy.target = 0
    wake()
  }

  el.addEventListener('pointermove', onMove)
  el.addEventListener('pointerleave', onLeave)
  el.addEventListener('pointercancel', onLeave)

  return {
    destroy: () => {
      el.removeEventListener('pointermove', onMove)
      el.removeEventListener('pointerleave', onLeave)
      el.removeEventListener('pointercancel', onLeave)
      if (frame) view.cancelAnimationFrame(frame)
      frame = 0
      clear()
    },
  }
}
