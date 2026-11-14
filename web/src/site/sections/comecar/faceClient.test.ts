import { createElement } from 'react'
import { renderToString } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { RobotController } from '../../../components/robot/robotController'
import { SCRUB_END } from '../../enhance/types'
import type { EnhanceContext } from '../../enhance/types'
import { Comecar } from './Comecar'
import defaultEnhance, { enhanceFace } from './faceClient'

// O rosto no cartão do envelope (spec v2, 2.9): uma piscadela quando o cartão termina de sair, os olhos seguem o
// ponteiro, e nada em laço.

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

function fakeRobot() {
  const robot = {
    state: 'idle',
    setState: vi.fn(),
    lookAt: vi.fn(),
    lookAtElement: vi.fn(),
    glance: vi.fn(),
    blink: vi.fn(),
    wink: vi.fn(),
    attention: vi.fn(),
    pulse: vi.fn(),
    setLevel: vi.fn(),
    speak: vi.fn(async () => undefined),
    destroy: vi.fn(),
  }
  return robot as typeof robot & RobotController
}

let root: HTMLElement
let cleanup: (() => void) | null = null

/** Põe o envelope num lugar da janela (o jsdom não mede nada; por padrão a caixa tem altura 0). */
function place(top: number, height = 460) {
  root.getBoundingClientRect = () => ({ top, bottom: top + height, left: 0, right: 440, width: 440, height, x: 0, y: top, toJSON: () => ({}) })
}

beforeEach(() => {
  document.body.innerHTML = renderToString(createElement(Comecar, { mode: 'vitrine' }))
  root = document.querySelector('[data-envelope]') as HTMLElement
})

afterEach(() => {
  cleanup?.()
  cleanup = null
  document.body.innerHTML = ''
})

describe('realce face', () => {
  it('liga o controlador no rosto do cartão e dá uma piscadela só, quando o envelope termina de abrir', () => {
    const robot = fakeRobot()
    const make = vi.fn(() => robot)
    place(window.innerHeight + 300)
    cleanup = enhanceFace(root, FULL, { robot: make })
    expect(make).toHaveBeenCalledTimes(1)
    expect((make.mock.calls[0] as unknown[])[0]).toBe(root.querySelector('svg[data-robot]'))
    expect(robot.wink).not.toHaveBeenCalled()
    root.dispatchEvent(new CustomEvent(SCRUB_END, { bubbles: true }))
    expect(robot.wink).toHaveBeenCalledTimes(1)
    // Rolar para cima e para baixo de novo não repete.
    root.dispatchEvent(new CustomEvent(SCRUB_END, { bubbles: true }))
    expect(robot.wink).toHaveBeenCalledTimes(1)
    // Nada em laço: nenhum outro gesto é pedido.
    expect(robot.blink).not.toHaveBeenCalled()
    expect(robot.attention).not.toHaveBeenCalled()
    expect(robot.setState).not.toHaveBeenCalled()
  })

  it('a página já abre com o envelope aberto e na tela: a piscadela acontece ao ligar', () => {
    const robot = fakeRobot()
    place(window.innerHeight * 0.2)
    cleanup = enhanceFace(root, FULL, { robot: () => robot })
    expect(robot.wink).toHaveBeenCalledTimes(1)
    root.dispatchEvent(new CustomEvent(SCRUB_END, { bubbles: true }))
    expect(robot.wink).toHaveBeenCalledTimes(1)
  })

  it('envelope na tela mas ainda abrindo (ou já acima da tela): espera o evento', () => {
    const robot = fakeRobot()
    place(window.innerHeight * 0.7)
    cleanup = enhanceFace(root, FULL, { robot: () => robot })
    expect(robot.wink).not.toHaveBeenCalled()
    cleanup()
    place(-900)
    cleanup = enhanceFace(root, FULL, { robot: () => robot })
    expect(robot.wink).not.toHaveBeenCalled()
  })

  it('com menos movimento: nenhum controlador, nenhuma piscadela', () => {
    const make = vi.fn(() => fakeRobot())
    cleanup = enhanceFace(root, REDUCED, { robot: make })
    root.dispatchEvent(new CustomEvent(SCRUB_END, { bubbles: true }))
    expect(make).not.toHaveBeenCalled()
  })

  it('desligar solta o robô e para de ouvir', () => {
    const robot = fakeRobot()
    place(window.innerHeight + 300)
    cleanup = enhanceFace(root, FULL, { robot: () => robot })
    cleanup()
    cleanup = null
    expect(robot.destroy).toHaveBeenCalledTimes(1)
    root.dispatchEvent(new CustomEvent(SCRUB_END, { bubbles: true }))
    expect(robot.wink).not.toHaveBeenCalled()
  })

  it('sem o rosto no HTML, ou se o controlador falhar, não quebra', () => {
    expect(() => enhanceFace(document.createElement('div'), FULL)()).not.toThrow()
    expect(() => enhanceFace(root, FULL, { robot: () => null })()).not.toThrow()
  })

  it('com o controlador de verdade: segue o ponteiro, sem piscar nem olhar sozinho (nenhum relógio fica rodando)', () => {
    vi.useFakeTimers()
    try {
      place(window.innerHeight + 300)
      cleanup = defaultEnhance(root, FULL)
      const face = root.querySelector('svg[data-robot]') as SVGElement
      expect(face.getAttribute('data-state')).toBe('idle')
      // Depois do primeiro quadro, parado, nada agendado: sem piscar sozinho (`idleBlink`) e sem olhar sozinho (`wander`).
      vi.advanceTimersByTime(10_000)
      expect(vi.getTimerCount()).toBe(0)
      root.dispatchEvent(new CustomEvent(SCRUB_END, { bubbles: true }))
      vi.advanceTimersByTime(2000)
      // Depois da piscadela, volta ao repouso com os olhos abertos e nada rodando.
      expect(face.querySelector('[data-part="open-left"]')?.getAttribute('display')).not.toBe('none')
      expect(vi.getTimerCount()).toBe(0)
    } finally {
      vi.useRealTimers()
    }
  })
})
