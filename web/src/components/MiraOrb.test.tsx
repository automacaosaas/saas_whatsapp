import { act, cleanup, render } from '@testing-library/react'
import { MotionConfig } from 'motion/react'
import type { ReactElement } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { IrisState } from '../lib/iris'
import { MiraOrb } from './MiraOrb'
import { ROBOT_COLORS } from './robot/geometry'

const STATES: IrisState[] = ['idle', 'attention', 'listening', 'thinking', 'acting', 'done', 'error']

/** O robô de um render: o elemento de fora (diz o estado) e o desenho. */
const iris = (container: HTMLElement) => container.querySelector<HTMLElement>('[data-iris]')!
const face = (container: HTMLElement) => container.querySelector<SVGSVGElement>('svg[data-robot]')!
const part = (container: HTMLElement, name: string) => face(container).querySelector(`[data-part="${name}"]`)!
const shown = (el: Element) => el.getAttribute('display') !== 'none'

/** Com "menos movimento" pedido pelo aparelho (o app usa `MotionConfig reducedMotion="user"`). */
const lessMotion = (ui: ReactElement) => <MotionConfig reducedMotion="always">{ui}</MotionConfig>
const withLessMotion = (ui: ReactElement) => render(lessMotion(ui))

/** Relógio de mentira, com os quadros de animação e o `performance.now()` (o controlador do robô usa os dois). */
function fakeClock() {
  vi.useFakeTimers({
    toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'requestAnimationFrame', 'cancelAnimationFrame', 'performance', 'Date'],
  })
}

/** Anda `ms` de quadro em quadro, guardando o que `read` vê depois de cada um. */
function watch<T>(ms: number, read: () => T): T[] {
  const seen: T[] = []
  for (let t = 0; t < ms; t += 16) {
    act(() => {
      vi.advanceTimersByTime(16)
    })
    seen.push(read())
  }
  return seen
}

/** Onde a pupila esquerda está: o translate do grupo dela. */
function pupil(container: HTMLElement) {
  const m = /translate\(([-\d.]+) ([-\d.]+)\)/.exec(part(container, 'pupil-left').getAttribute('transform')!)!
  return { x: Number(m[1]), y: Number(m[2]) }
}

/** O quanto o rosto virou (o olho esquerdo andando junto com o olhar). */
function eyeTurn(container: HTMLElement) {
  const t = part(container, 'eye-left').getAttribute('transform')
  if (!t) return { dx: 0, dy: 0 }
  const [, , , , e, f] = /matrix\(([^)]+)\)/.exec(t)![1].split(' ').map(Number)
  return { dx: e, dy: f }
}

/** A escala vertical do olho esquerdo (1 = aberto; piscando chega a 0,08). */
function eyeScale(container: HTMLElement) {
  const t = part(container, 'eye-left').getAttribute('transform')
  return t ? Number(/matrix\(1 0 0 ([-\d.]+)/.exec(t)![1]) : 1
}

function fineMouse() {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({ matches: query.includes('pointer: fine'), media: query, addEventListener() {}, removeEventListener() {} })),
  )
}

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('MiraOrb, o robô da Mira no app', () => {
  it('é decoração: o leitor de tela não lê o desenho (o estado vem em texto de quem usa)', () => {
    const { container } = render(<MiraOrb state="thinking" />)

    expect(iris(container)).toHaveAttribute('aria-hidden', 'true')
    expect(face(container)).toHaveAttribute('aria-hidden', 'true')
    expect(iris(container).textContent).toBe('')
  })

  it.each(STATES)('desenha o estado %s', (state) => {
    const { container } = render(<MiraOrb state={state} />)

    expect(iris(container)).toHaveAttribute('data-iris', state)
    expect(face(container)).toHaveAttribute('data-state', state)
  })

  it('o rosto do site, na variante cheia abaixo de 64 px e de pontos acima', () => {
    const small = render(<MiraOrb size={28} />)
    expect(face(small.container)).toHaveAttribute('data-variant', 'solid')
    small.unmount()

    const big = render(<MiraOrb size={96} />)
    expect(face(big.container)).toHaveAttribute('data-variant', 'dots')
  })

  it('em repouso, nada se move sozinho: é só um desenho, sem relógio nem quadro', () => {
    fakeClock()
    const { container } = render(<MiraOrb />)
    const before = container.innerHTML

    act(() => {
      vi.advanceTimersByTime(10_000)
    })

    expect(iris(container)).toHaveAttribute('data-iris-motion', 'still')
    expect(iris(container)).not.toHaveAttribute('data-iris-alive')
    expect(vi.getTimerCount()).toBe(0)
    expect(container.innerHTML).toBe(before)
  })

  it('pensando, a pupila dá voltas enquanto a Mira trabalha', () => {
    fakeClock()
    const { container } = render(<MiraOrb state="thinking" />)

    expect(iris(container)).toHaveAttribute('data-iris-motion', 'loop')
    const places = new Set(watch(1200, () => JSON.stringify(pupil(container))))
    expect(places.size).toBeGreaterThan(5)
  })

  it('agindo, o arco corre em volta da cabeça', () => {
    fakeClock()
    const { container } = render(<MiraOrb state="acting" />)

    expect(iris(container)).toHaveAttribute('data-iris-motion', 'loop')
    const offsets = new Set(watch(600, () => part(container, 'ring').getAttribute('stroke-dashoffset')))
    expect(offsets.size).toBeGreaterThan(5)
  })

  it('ouvindo, a boca abre com a voz', () => {
    fakeClock()
    const { container, rerender } = render(<MiraOrb state="listening" level={0} />)
    const quiet = part(container, 'mouth').getAttribute('d')

    expect(iris(container)).toHaveAttribute('data-iris-motion', 'loop')
    rerender(<MiraOrb state="listening" level={1} />)
    watch(400, () => null)
    expect(part(container, 'mouth').getAttribute('d')).not.toBe(quiet)
  })

  it.each(STATES)('com menos movimento, %s fica parado (nenhum relógio, nenhum quadro)', (state) => {
    fakeClock()
    const { container } = withLessMotion(<MiraOrb state={state} count={2} level={1} lookKey="/conexoes" alive />)
    const before = container.innerHTML

    act(() => {
      vi.advanceTimersByTime(8000)
    })

    expect(iris(container)).toHaveAttribute('data-iris-motion', 'still')
    expect(iris(container)).not.toHaveAttribute('data-iris-alive')
    expect(vi.getTimerCount()).toBe(0)
    expect(container.innerHTML).toBe(before)
  })

  it('com menos movimento, a troca de estado continua valendo, na hora', () => {
    fakeClock()
    const { container, rerender } = withLessMotion(<MiraOrb />)

    rerender(lessMotion(<MiraOrb state="thinking" />))

    expect(face(container)).toHaveAttribute('data-state', 'thinking')
    expect(part(container, 'tip')).toHaveAttribute('opacity', '0.4')
    expect(vi.getTimerCount()).toBe(0)
  })

  it('a troca de estado depois de montado chega ao desenho (o React não redesenha o robô)', () => {
    const { container, rerender } = render(<MiraOrb />)

    rerender(<MiraOrb state="done" />)
    expect(face(container)).toHaveAttribute('data-state', 'done')
    expect(shown(part(container, 'arc-left'))).toBe(true)

    rerender(<MiraOrb state="error" />)
    expect(face(container)).toHaveAttribute('data-state', 'error')
    expect(shown(part(container, 'arc-left'))).toBe(false)
    expect(shown(part(container, 'line-left'))).toBe(true)
  })

  it('o robô vivo (botão e painel) pisca de vez em quando, e só pisca: nenhum quadro entre as piscadas', () => {
    fakeClock()
    const { container } = render(<MiraOrb alive size={46} />)

    expect(iris(container)).toHaveAttribute('data-iris-alive', 'true')
    expect(iris(container)).toHaveAttribute('data-iris-motion', 'still')
    // O piscar sozinho vem a cada 3,5–7 s.
    const scales = watch(7400, () => eyeScale(container))
    expect(Math.min(...scales)).toBeLessThan(0.2)
    expect(scales.at(-1)).toBe(1)
  })

  it('o robô vivo segue o mouse', () => {
    fineMouse()
    fakeClock()
    const { container } = render(<MiraOrb alive size={46} />)
    const rest = pupil(container)

    act(() => {
      window.dispatchEvent(new PointerEvent('pointermove', { clientX: 4000, clientY: 0, pointerType: 'mouse' }))
    })
    watch(400, () => null)

    expect(pupil(container).x).toBeGreaterThan(rest.x)
  })

  it('os avatares (sem `alive`) não seguem o mouse', () => {
    fineMouse()
    fakeClock()
    const { container } = render(<MiraOrb size={28} />)
    const before = container.innerHTML

    act(() => {
      window.dispatchEvent(new PointerEvent('pointermove', { clientX: 4000, clientY: 0, pointerType: 'mouse' }))
    })
    watch(400, () => null)

    expect(container.innerHTML).toBe(before)
  })

  it('ao trocar de tela, o robô dá uma olhada para o conteúdo (para cima e para a esquerda) e volta', () => {
    fakeClock()
    const { container, rerender } = render(<MiraOrb lookKey="/conexoes" size={46} />)
    const rest = pupil(container)

    rerender(<MiraOrb lookKey="/rotinas" size={46} />)
    const path = watch(1600, () => ({ pupil: pupil(container), turn: eyeTurn(container) }))

    // A pupila vai para a esquerda e o rosto vira para cima e para a esquerda; no fim, tudo como antes.
    expect(Math.min(...path.map((p) => p.pupil.x))).toBeLessThan(rest.x - 1)
    expect(Math.min(...path.map((p) => p.turn.dx))).toBeLessThan(-1)
    expect(Math.min(...path.map((p) => p.turn.dy))).toBeLessThan(-1)
    expect(path.at(-1)).toEqual({ pupil: rest, turn: { dx: 0, dy: 0 } })
  })

  it('com menos movimento, trocar de tela não mexe em nada', () => {
    fakeClock()
    const { container, rerender } = withLessMotion(<MiraOrb lookKey="/conexoes" />)
    const before = container.innerHTML

    rerender(lessMotion(<MiraOrb lookKey="/rotinas" />))
    watch(600, () => null)

    expect(container.innerHTML).toBe(before)
  })

  it('tem o tamanho pedido: 28 px no chat, 46 px no botão', () => {
    const { container, rerender } = render(<MiraOrb size={28} />)
    expect(iris(container).style.width).toBe('28px')
    expect(face(container)).toHaveAttribute('width', '28')

    rerender(<MiraOrb size={46} />)
    expect(iris(container).style.height).toBe('46px')
    expect(face(container)).toHaveAttribute('height', '46')
  })

  it('tem algo para você: o ponto âmbar com o número de avisos (no botão)', () => {
    const { container, rerender } = render(<MiraOrb state="attention" count={2} size={46} />)
    expect(container.querySelector('.bg-amber-700')?.textContent).toBe('2')

    rerender(<MiraOrb state="attention" count={12} size={46} />)
    expect(container.querySelector('.bg-amber-700')?.textContent).toBe('9+')

    // Uma resposta nova sem avisos: o ponto sozinho.
    rerender(<MiraOrb state="attention" count={0} size={46} />)
    expect(container.querySelector('.bg-amber-700')?.textContent).toBe('')
  })

  it('sem nada para você, não há ponto', () => {
    const { container } = render(<MiraOrb state="idle" count={3} size={46} />)

    expect(container.querySelector('.bg-amber-700')).toBeNull()
  })

  it('não deu: o rosto fica acinzentado e a luz da antena apaga', () => {
    const { container } = render(<MiraOrb state="error" />)

    expect(part(container, 'face').getAttribute('filter')).toMatch(/^url\(#/)
    expect(part(container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.error)
  })

  it('feito: os olhos viram "^ ^" (sem a pupila) e a luz fica verde', () => {
    const { container } = render(<MiraOrb state="done" />)

    expect(shown(part(container, 'arc-left'))).toBe(true)
    expect(shown(part(container, 'open-left'))).toBe(false)
    expect(part(container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.done)
  })

  it('dois robôs na mesma tela não dividem os degradês', () => {
    const { container } = render(
      <>
        <MiraOrb />
        <MiraOrb />
      </>,
    )
    const ids = [...container.querySelectorAll('linearGradient')].map((g) => g.id)

    expect(ids).toHaveLength(2)
    expect(new Set(ids).size).toBe(2)
    expect(ids.every((id) => /^[a-zA-Z0-9-]+$/.test(id))).toBe(true)
  })
})
