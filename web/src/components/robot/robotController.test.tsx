// O controlador do robô com um relógio de mentira: cada `advance` anda o tempo em quadros de 16 ms, rodando os relógios
// vencidos e o quadro pedido. Sem React no meio, como no site (o SVG vem do HTML do servidor).
import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { EYE, EYE_CENTERS, MOUTH, ROBOT_COLORS, SOLID } from './geometry'
import { ROBOT_STATES, ROBOT_TIMING, maxTravel, unlitTip } from './look'
import type { RobotState, RobotVariant } from './look'
import { RobotFace } from './RobotFace'
import { createRobotController } from './robotController'
import type { RobotController, RobotControllerOptions, RobotEnv } from './robotController'

function fakeEnv() {
  let now = 1000
  let next = 0
  const frames = new Map<number, () => void>()
  const timers = new Map<number, { at: number; run: () => void }>()
  const env: RobotEnv = {
    now: () => now,
    requestFrame: (run) => {
      next += 1
      frames.set(next, run)
      return next
    },
    cancelFrame: (handle) => {
      frames.delete(handle as number)
    },
    setTimer: (run, ms) => {
      next += 1
      timers.set(next, { at: now + ms, run })
      return next
    },
    clearTimer: (handle) => {
      timers.delete(handle as number)
    },
    random: () => 0.5,
  }
  return {
    env,
    frames,
    timers,
    /** Anda `ms` em quadros de 16 ms; `each` olha o desenho depois de cada quadro. */
    advance(ms: number, each?: () => void) {
      const end = now + ms
      while (now < end) {
        now = Math.min(end, now + 16)
        for (const [id, timer] of [...timers]) {
          if (timer.at <= now) {
            timers.delete(id)
            timer.run()
          }
        }
        const pending = [...frames.values()]
        frames.clear()
        for (const run of pending) run()
        each?.()
      }
    },
  }
}

/** O SVG como o servidor entrega (sem React no navegador). */
function mount(state: RobotState = 'idle', size = 120, variant?: RobotVariant, lit = true): SVGSVGElement {
  const host = document.createElement('div')
  host.innerHTML = renderToStaticMarkup(<RobotFace size={size} state={state} variant={variant} lit={lit} />)
  document.body.appendChild(host)
  return host.querySelector('svg')!
}

const part = (svg: Element, name: string) => svg.querySelector(`[data-part="${name}"]`)!
const shown = (el: Element) => el.getAttribute('display') !== 'none'

/** Onde a pupila está (relativo ao centro do olho) e a escala dela. */
function pupil(svg: Element, side: 'left' | 'right' = 'left') {
  const t = part(svg, `pupil-${side}`).getAttribute('transform')!
  const m = /translate\(([-\d.]+) ([-\d.]+)\)(?: scale\(([-\d.]+)\))?/.exec(t)!
  return { x: Number(m[1]) - EYE_CENTERS[side].x, y: Number(m[2]) - EYE_CENTERS[side].y, scale: m[3] ? Number(m[3]) : 1 }
}

/** A escala vertical do olho (1 = aberto) e o quanto ele virou. */
function eye(svg: Element, side: 'left' | 'right' = 'left') {
  const t = part(svg, `eye-${side}`).getAttribute('transform')
  if (!t) return { scaleY: 1, dx: 0 }
  const [, , , d, e] = /matrix\(([^)]+)\)/.exec(t)![1].split(' ').map(Number)
  return { scaleY: d, dx: e }
}

const QUIET: Partial<RobotControllerOptions> = { follow: false, idleBlink: false, wander: false }

let live: RobotController[] = []
function control(svg: SVGSVGElement, clock: ReturnType<typeof fakeEnv>, options: Partial<RobotControllerOptions> = {}) {
  const robot = createRobotController(svg, { motion: 'full', ...QUIET, ...options, env: clock.env })
  live.push(robot)
  return robot
}

/** Mouse ou caneta (o padrão do jsdom é sem `matchMedia`, como uma tela de toque). */
function fineMouse(fine = true) {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({ matches: fine && query.includes('pointer: fine'), media: query, addEventListener() {}, removeEventListener() {} })),
  )
}

/** Uma caixa de elemento (o jsdom não mede nada). */
function rect(x: number, y: number, width = 10, height = 10): DOMRect {
  return { x, y, width, height, left: x, top: y, right: x + width, bottom: y + height, toJSON: () => ({}) } as DOMRect
}

function movePointer(x: number, y: number, pointerType = 'mouse') {
  window.dispatchEvent(new PointerEvent('pointermove', { clientX: x, clientY: y, pointerType }))
}

afterEach(() => {
  for (const robot of live) robot.destroy()
  live = []
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('com menos movimento', () => {
  it('a troca de estado é na hora, sem quadro, sem relógio e sem ouvinte', () => {
    const onWindow = vi.spyOn(window, 'addEventListener')
    const onDocument = vi.spyOn(document, 'addEventListener')
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock, { motion: 'reduced', follow: true, idleBlink: true, wander: true, doneMs: null })

    for (const state of ROBOT_STATES) {
      robot.setState(state)
      expect(svg).toHaveAttribute('data-state', state)
      expect(robot.state).toBe(state)
    }
    robot.setState('thinking')

    expect(clock.frames.size).toBe(0)
    expect(clock.timers.size).toBe(0)
    expect(onWindow).not.toHaveBeenCalled()
    expect(onDocument).not.toHaveBeenCalled()
    // Pensando, parado: a pupila no ponto de partida, sem dar voltas.
    const before = pupil(svg)
    clock.advance(3000)
    expect(pupil(svg)).toEqual(before)
  })

  it('gestos e olhar não fazem nada; a fala sai inteira de uma vez', async () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock, { motion: 'reduced' })
    const before = svg.outerHTML

    robot.blink()
    robot.wink()
    robot.attention()
    robot.pulse()
    robot.lookAt({ x: 900, y: 10 })
    robot.glance({ x: -900, y: 10 })
    clock.advance(500)
    expect(svg.outerHTML).toBe(before)

    const onChar = vi.fn()
    await robot.speak('Oi! Eu sou uma IA.', onChar)
    expect(onChar.mock.calls).toEqual([['Oi! Eu sou uma IA.']])
    expect(svg).toHaveAttribute('data-state', 'idle')
  })
})

describe('parado não custa nada', () => {
  it('sem gesto, sem laço e com o olhar assentado, nenhum quadro fica rodando', () => {
    const clock = fakeEnv()
    control(mount(), clock)

    clock.advance(1000)

    expect(clock.frames.size).toBe(0)
    expect(clock.timers.size).toBe(0)
  })

  it('o piscar sozinho é um relógio de 3,5–7 s; entre as piscadas, nenhum quadro', () => {
    const clock = fakeEnv()
    const svg = mount()
    control(svg, clock, { idleBlink: true })
    expect(clock.timers.size).toBe(1)

    let closed = 1
    // Com o acaso em 0,5: a primeira piscada em 5,25 s.
    clock.advance(5200, () => (closed = Math.min(closed, eye(svg).scaleY)))
    expect(closed).toBe(1)
    clock.advance(400, () => (closed = Math.min(closed, eye(svg).scaleY)))

    expect(closed).toBeLessThan(0.2)
    expect(eye(svg).scaleY).toBe(1)
    expect(clock.frames.size).toBe(0)
    expect(clock.timers.size).toBe(1)
  })
})

describe('piscar e piscadela', () => {
  it('piscar: fecha até 8%, em volta do centro do olho, e abre de novo em ~220 ms', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)
    let min = 1

    robot.blink()
    clock.advance(260, () => (min = Math.min(min, eye(svg).scaleY)))

    expect(min).toBeCloseTo(0.08, 2)
    expect(part(svg, 'eye-left')).not.toHaveAttribute('transform')
  })

  it('a piscadinha troca o olho esquerdo pela pálpebra de lua por 400 ms; o direito fica igual', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)

    robot.wink()
    clock.advance(32)
    expect(shown(part(svg, 'arc-left'))).toBe(true)
    expect(shown(part(svg, 'open-left'))).toBe(false)
    expect(shown(part(svg, 'open-right'))).toBe(true)

    clock.advance(ROBOT_TIMING.winkMs)
    expect(shown(part(svg, 'arc-left'))).toBe(false)
    expect(shown(part(svg, 'open-left'))).toBe(true)
  })

  it('com os olhos fechados na pálpebra (feito) ou no traço (não deu), nem pisca nem dá piscadinha', () => {
    const clock = fakeEnv()
    const svg = mount('done')
    const robot = control(svg, clock, { doneMs: null })

    robot.blink()
    robot.wink()
    clock.advance(300)

    expect(part(svg, 'eye-left')).not.toHaveAttribute('transform')
    expect(shown(part(svg, 'arc-left'))).toBe(true)
  })
})

describe('olhar', () => {
  it('segue o mouse e vira o rosto junto; o brilho nunca encosta na borda do disco', () => {
    fineMouse()
    const clock = fakeEnv()
    const svg = mount()
    control(svg, clock, { follow: true })

    movePointer(2000, 66)
    clock.advance(600)
    expect(pupil(svg).x).toBeCloseTo(EYE.pupilTravel, 1)
    expect(eye(svg).dx).toBeGreaterThan(1)
    expect(part(svg, 'mouth').getAttribute('transform')).toMatch(/^translate\(/)

    // Em qualquer direção, perto ou longe: o centro anda no máximo `pupilTravel`, e o brilho inteiro fica no disco.
    const limit = EYE.discR - EYE.pupilR - 0.4
    for (let a = 0; a < 360; a += 30) {
      for (const d of [20, 200, 4000]) {
        const rad = (a * Math.PI) / 180
        movePointer(43 + d * Math.cos(rad), 66 + d * Math.sin(rad))
        clock.advance(48, () => {
          for (const side of ['left', 'right'] as const) {
            const p = pupil(svg, side)
            expect(Math.hypot(p.x, p.y)).toBeLessThanOrEqual(EYE.pupilTravel + 1e-6)
            expect(Math.hypot(p.x, p.y)).toBeLessThanOrEqual(limit + 1e-6)
          }
        })
      }
    }
  })

  it('o dedo não move os olhos, e sem mouse nem há ouvinte', () => {
    fineMouse()
    const clock = fakeEnv()
    const svg = mount()
    control(svg, clock, { follow: true })
    const rest = pupil(svg)

    movePointer(2000, 66, 'touch')
    clock.advance(400)
    expect(pupil(svg)).toEqual(rest)

    fineMouse(false)
    const onWindow = vi.spyOn(window, 'addEventListener')
    control(mount(), clock, { follow: true })
    expect(onWindow).not.toHaveBeenCalledWith('pointermove', expect.anything(), expect.anything())
  })

  it('o ponteiro saiu da janela: o olhar volta ao repouso e os quadros param', () => {
    fineMouse()
    const clock = fakeEnv()
    const svg = mount()
    control(svg, clock, { follow: true })
    const rest = pupil(svg)
    movePointer(-2000, 66)
    clock.advance(400)
    expect(pupil(svg).x).toBeLessThan(0)

    document.dispatchEvent(new MouseEvent('mouseout', { relatedTarget: null }))
    clock.advance(1200)

    expect(pupil(svg)).toEqual(rest)
    expect(clock.frames.size).toBe(0)
  })

  it('lookAt e lookAtElement seguram o olhar até `null`; a olhada vai e volta sozinha', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)
    const rest = pupil(svg)

    // O brilho anda até 4,677 do centro (saindo do repouso, do outro lado): ~1 s para assentar.
    robot.lookAt({ x: 43, y: 3000 })
    clock.advance(900)
    expect(pupil(svg).y).toBeCloseTo(EYE.pupilTravel, 1)
    robot.lookAt(null)
    clock.advance(1200)
    expect(pupil(svg)).toEqual(rest)

    const box = document.body.appendChild(document.createElement('textarea'))
    vi.spyOn(box, 'getBoundingClientRect').mockReturnValue(rect(-3000, 60))
    robot.lookAtElement(box)
    clock.advance(900)
    expect(pupil(svg).x).toBeCloseTo(-EYE.pupilTravel, 1)
    robot.lookAtElement(null)

    robot.glance({ x: 43, y: -3000 }, 300)
    clock.advance(250)
    expect(pupil(svg).y).toBeLessThan(-1.5)
    clock.advance(1200)
    expect(pupil(svg)).toEqual(rest)
    expect(clock.frames.size).toBe(0)
  })

  it('sem o ponteiro por perto, uma olhada sozinha de vez em quando (site), e volta', () => {
    const clock = fakeEnv()
    const svg = mount()
    const target = document.body.appendChild(document.createElement('button'))
    vi.spyOn(target, 'getBoundingClientRect').mockReturnValue(rect(3000, 60))
    control(svg, clock, { wander: () => [target] })
    const rest = pupil(svg)
    let furthest = 0

    // Com o acaso em 0,5: a primeira olhada em 7 s (e a volta antes da próxima, em 14 s).
    clock.advance(9000, () => (furthest = Math.max(furthest, pupil(svg).x)))

    expect(furthest).toBeGreaterThan(2)
    expect(pupil(svg)).toEqual(rest)
  })
})

describe('estados', () => {
  it('pensando: a pupila dá voltas em cima à direita sem passar do limite; a luz respira; os pontinhos ondulam', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)
    const xs = new Set<number>()
    const tips = new Set<string | null>()
    const dots = new Set<string | null>()

    robot.setState('thinking')
    clock.advance(ROBOT_TIMING.thinkingOrbitMs, () => {
      const p = pupil(svg)
      xs.add(Math.round(p.x * 10))
      expect(Math.hypot(p.x, p.y)).toBeLessThanOrEqual(maxTravel('dots', 0.85) + 1e-6)
      tips.add(part(svg, 'tip').getAttribute('opacity'))
      dots.add(part(svg, 'thought').querySelector('circle')!.getAttribute('opacity'))
    })

    expect(xs.size).toBeGreaterThan(5)
    expect(tips.size).toBeGreaterThan(5)
    expect(dots.size).toBeGreaterThan(5)
    expect(clock.frames.size).toBe(1)
    // Pronto: volta ao repouso e para.
    robot.setState('idle')
    clock.advance(1500)
    expect(clock.frames.size).toBe(0)
  })

  it('agindo: olhos apertados e o arco dá a volta na cabeça em 1,2 s', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)
    const offsets: number[] = []

    robot.setState('acting')
    clock.advance(ROBOT_TIMING.actingLapMs - 16, () => offsets.push(Number(part(svg, 'ring').getAttribute('stroke-dashoffset'))))

    expect(shown(part(svg, 'ring'))).toBe(true)
    expect(eye(svg).scaleY).toBeCloseTo(0.7, 3)
    expect(Math.min(...offsets)).toBeLessThan(-90)
    expect(Math.max(...offsets)).toBeGreaterThan(-10)
  })

  it('ouvindo: a boca abre e a luz cresce com a voz; cada tecla faz a luz pulsar', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)
    robot.setState('listening')
    const quiet = part(svg, 'mouth').getAttribute('d')

    robot.setLevel(1)
    clock.advance(400)
    expect(part(svg, 'mouth').getAttribute('d')).not.toBe(quiet)
    expect(part(svg, 'tip').getAttribute('transform')).toMatch(/^matrix\(1\.3/)

    robot.setLevel(0)
    clock.advance(1000)
    expect(part(svg, 'tip')).not.toHaveAttribute('transform')
    let biggest = 1
    robot.pulse()
    clock.advance(ROBOT_TIMING.pulseMs, () => {
      const t = part(svg, 'tip').getAttribute('transform')
      if (t) biggest = Math.max(biggest, Number(/matrix\(([\d.]+)/.exec(t)![1]))
    })
    expect(biggest).toBeGreaterThan(1.3)
    expect(part(svg, 'tip')).not.toHaveAttribute('transform')
  })

  it('feito: "^ ^", luz verde e, 600 ms depois, o repouso (sem `doneMs`, fica)', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)

    robot.setState('done')
    expect(part(svg, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.done)
    clock.advance(ROBOT_TIMING.doneMs + 20)
    expect(svg).toHaveAttribute('data-state', 'idle')
    expect(part(svg, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.accent)

    const kept = mount()
    const keeper = control(kept, clock, { doneMs: null })
    keeper.setState('done')
    clock.advance(2000)
    expect(kept).toHaveAttribute('data-state', 'done')
  })

  it('tem algo para você: um anel sai da luz uma vez e some', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)
    const radii = new Set<string | null>()

    robot.attention()
    clock.advance(ROBOT_TIMING.attentionMs / 2, () => radii.add(part(svg, 'halo').getAttribute('r')))
    expect(shown(part(svg, 'halo'))).toBe(true)
    clock.advance(ROBOT_TIMING.attentionMs)

    expect(radii.size).toBeGreaterThan(5)
    expect(shown(part(svg, 'halo'))).toBe(false)
    expect(clock.frames.size).toBe(0)
  })

  it('não deu: rosto a 75% (sem filtro), olhos em traço e a lua de cabeça para baixo', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)

    robot.setState('error')

    expect(part(svg, 'face')).toHaveAttribute('opacity', '0.75')
    expect(part(svg, 'face')).not.toHaveAttribute('filter')
    expect(shown(part(svg, 'line-left'))).toBe(true)
    expect(part(svg, 'mouth')).toHaveAttribute('d', MOUTH.frown)
    expect(part(svg, 'mouth')).toHaveAttribute('fill', ROBOT_COLORS.ink)
    expect(part(svg, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.error)
  })

  it('o mesmo estado de novo não recomeça nada', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)
    robot.setState('done')
    clock.advance(400)

    robot.setState('done')
    clock.advance(260)

    expect(svg).toHaveAttribute('data-state', 'idle')
  })
})

describe('fala', () => {
  it('digita 24 ms por letra (+120 depois de pontuação), mexe a boca e volta a sorrir no fim', async () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)
    const typed: string[] = []
    const mouths = new Set<string | null>()

    const done = robot.speak('Oi! Tudo bem?', (t) => typed.push(t))
    expect(svg).toHaveAttribute('data-state', 'speaking')
    clock.advance(200, () => mouths.add(part(svg, 'mouth').getAttribute('d')))
    // "O", "i", "!" e a pausa da pontuação: ainda não chegou no "T".
    expect(typed.at(-1)).toBe('Oi! ')
    clock.advance(600, () => mouths.add(part(svg, 'mouth').getAttribute('d')))
    await done

    expect(typed.at(-1)).toBe('Oi! Tudo bem?')
    expect(typed).toHaveLength('Oi! Tudo bem?'.length)
    expect(mouths.size).toBeGreaterThan(2)
    expect(svg).toHaveAttribute('data-state', 'idle')
    expect(part(svg, 'mouth')).toHaveAttribute('d', MOUTH.smile)
    expect(part(svg, 'mouth')).toHaveAttribute('fill', ROBOT_COLORS.ink)
    expect(part(svg, 'mouth')).toHaveAttribute('stroke', 'none')
  })

  it('outra ordem interrompe: a fala de antes resolve e não digita mais', async () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)
    const typed: string[] = []

    const first = robot.speak('Uma frase bem comprida para ser interrompida.', (t) => typed.push(t))
    clock.advance(100)
    robot.setState('thinking')
    await first
    const count = typed.length
    clock.advance(1000)

    expect(typed).toHaveLength(count)
    expect(svg).toHaveAttribute('data-state', 'thinking')
  })

  it('palavras longas ganham uma piscada', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock)
    let min = 1

    void robot.speak('Lembretes', () => undefined)
    clock.advance(600, () => (min = Math.min(min, eye(svg).scaleY)))

    expect(min).toBeLessThan(0.2)
  })
})

describe('escondido não anima', () => {
  it('aba em segundo plano: para quadros e relógios; na volta, continua', () => {
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock, { idleBlink: true })
    robot.setState('thinking')
    const visibility = vi.spyOn(document, 'visibilityState', 'get')

    visibility.mockReturnValue('hidden')
    document.dispatchEvent(new Event('visibilitychange'))
    clock.advance(100)
    expect(clock.frames.size).toBe(0)
    expect(clock.timers.size).toBe(0)

    visibility.mockReturnValue('visible')
    document.dispatchEvent(new Event('visibilitychange'))
    expect(clock.frames.size).toBe(1)
    expect(clock.timers.size).toBe(1)
  })

  it('fora da tela: o mesmo, pelo IntersectionObserver', () => {
    let report: (visible: boolean) => void = () => undefined
    vi.stubGlobal(
      'IntersectionObserver',
      class {
        constructor(cb: (entries: { isIntersecting: boolean }[]) => void) {
          report = (visible) => cb([{ isIntersecting: visible }])
        }
        observe() {}
        disconnect() {}
      },
    )
    const clock = fakeEnv()
    const robot = control(mount(), clock)
    robot.setState('acting')

    report(false)
    clock.advance(100)
    expect(clock.frames.size).toBe(0)

    report(true)
    expect(clock.frames.size).toBe(1)
  })
})

describe('destroy', () => {
  it('solta tudo e deixa o desenho parado do estado atual', () => {
    fineMouse()
    const offWindow = vi.spyOn(window, 'removeEventListener')
    const clock = fakeEnv()
    const svg = mount()
    const robot = control(svg, clock, { follow: true, idleBlink: true })
    robot.setState('acting')
    movePointer(2000, 0)
    clock.advance(200)

    robot.destroy()

    expect(clock.frames.size).toBe(0)
    expect(clock.timers.size).toBe(0)
    expect(offWindow).toHaveBeenCalledWith('pointermove', expect.any(Function))
    expect(part(svg, 'mouth')).not.toHaveAttribute('transform')
    expect(eye(svg)).toEqual({ scaleY: 0.7, dx: 0 })
    expect(part(svg, 'ring')).not.toHaveAttribute('stroke-dashoffset')
    robot.setState('idle')
    robot.blink()
    expect(svg).toHaveAttribute('data-state', 'acting')
    expect(clock.frames.size).toBe(0)
  })
})

describe('variante cheia', () => {
  it('a mesma vida no robô pequeno, sem a pupila sair do disco dele', () => {
    fineMouse()
    const clock = fakeEnv()
    const svg = mount('idle', 46)
    control(svg, clock, { follow: true })

    movePointer(-2000, -2000)
    clock.advance(600)

    const p = pupil(svg)
    expect(Math.hypot(p.x, p.y)).toBeCloseTo(SOLID.pupilTravel, 1)
    expect(Math.hypot(p.x, p.y) + SOLID.pupilR).toBeLessThanOrEqual(SOLID.eyeDiscR - 0.4)
  })

  it('ouvindo, a pupila maior (× 1,2) anda menos, para caber no disco de raio 10', () => {
    fineMouse()
    const clock = fakeEnv()
    const svg = mount('listening', 46)
    control(svg, clock, { follow: true })

    movePointer(4000, 66)
    clock.advance(600)

    const p = pupil(svg)
    expect(p.scale).toBe(1.2)
    expect(Math.hypot(p.x, p.y)).toBeCloseTo(maxTravel('solid', 1.2), 1)
    expect(Math.hypot(p.x, p.y) + SOLID.pupilR * 1.2).toBeLessThanOrEqual(SOLID.eyeDiscR - 0.4 + 1e-6)
  })
})

describe('a luz apagada (`data-lit="false"`: os avatares, uma luz por tela)', () => {
  it.each<[RobotVariant, number]>([
    ['solid', 46],
    ['dots', 120],
  ])('%s: a ponta fica da cor do corpo em todos os estados, também com o controlador trocando o estado', (variant, size) => {
    const clock = fakeEnv()
    const svg = mount('idle', size, undefined, false)
    const robot = control(svg, clock, { doneMs: null })
    const want = unlitTip(variant)

    expect(svg).toHaveAttribute('data-variant', variant)
    for (const state of ROBOT_STATES) {
      robot.setState(state)
      clock.advance(300, () => {
        expect(part(svg, 'tip'), state).toHaveAttribute('fill', want.color)
        expect(part(svg, 'tip').getAttribute('opacity'), state).toBe(want.opacity === 1 ? null : String(want.opacity))
      })
    }
  })

  it('pensando, a ponta apagada não respira (nem fica a 40%); a pupila continua dando voltas', () => {
    const clock = fakeEnv()
    const svg = mount('idle', 46, undefined, false)
    const robot = control(svg, clock)
    const tips = new Set<string | null>()
    const xs = new Set<number>()

    robot.setState('thinking')
    clock.advance(ROBOT_TIMING.thinkingBreathMs, () => {
      tips.add(part(svg, 'tip').getAttribute('opacity'))
      xs.add(Math.round(pupil(svg).x * 10))
    })

    expect([...tips]).toEqual([null])
    expect(xs.size).toBeGreaterThan(5)
  })

  it('o anel do "tem algo para você" e o pulso da tecla não saem de uma luz apagada; a voz não faz a ponta crescer', () => {
    const clock = fakeEnv()
    const svg = mount('idle', 46, undefined, false)
    const robot = control(svg, clock)
    const before = svg.outerHTML

    robot.attention()
    robot.pulse()
    clock.advance(ROBOT_TIMING.attentionMs)
    expect(svg.outerHTML).toBe(before)
    expect(clock.frames.size).toBe(0)

    robot.setState('listening')
    const quiet = part(svg, 'mouth').getAttribute('d')
    robot.setLevel(1)
    clock.advance(400, () => expect(part(svg, 'tip')).not.toHaveAttribute('transform'))
    // A boca continua abrindo com a voz.
    expect(part(svg, 'mouth').getAttribute('d')).not.toBe(quiet)
  })

  it('a piscadinha continua valendo com a luz apagada (é dos olhos)', () => {
    const clock = fakeEnv()
    const svg = mount('idle', 46, undefined, false)
    const robot = control(svg, clock)

    robot.wink()
    clock.advance(32)
    expect(shown(part(svg, 'arc-left'))).toBe(true)
    expect(shown(part(svg, 'open-left'))).toBe(false)
  })
})
