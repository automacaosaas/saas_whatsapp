import { act, cleanup, render } from '@testing-library/react'
import { MotionConfig } from 'motion/react'
import type { ReactElement } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { IrisState } from '../lib/iris'
import { MiraOrb } from './MiraOrb'
import { ROBOT_COLORS } from './robot/geometry'
import { ROBOT_TIMING } from './robot/look'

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

describe('MiraOrb, o robô da Luvela no app', () => {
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

  it('pensando, a pupila dá voltas enquanto a Luvela trabalha', () => {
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

  it('com menos movimento, a troca de estado continua valendo, na hora (a luz acesa fica a 40% pensando)', () => {
    fakeClock()
    const { container, rerender } = withLessMotion(<MiraOrb alive />)

    rerender(lessMotion(<MiraOrb state="thinking" alive />))

    expect(face(container)).toHaveAttribute('data-state', 'thinking')
    expect(part(container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.accent)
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

  it('uma luz por tela: só o robô vivo (botão e painel) acende a antena; os avatares ficam apagados', () => {
    const lit = render(<MiraOrb alive size={46} />)
    expect(face(lit.container)).not.toHaveAttribute('data-lit')
    expect(part(lit.container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.accent)
    lit.unmount()

    const avatar = render(<MiraOrb size={28} />)
    expect(face(avatar.container)).toHaveAttribute('data-lit', 'false')
    expect(part(avatar.container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.anilNoite)
    avatar.unmount()

    // O "agindo" de 22 px da conversa também.
    const acting = render(<MiraOrb size={22} state="acting" />)
    expect(face(acting.container)).toHaveAttribute('data-lit', 'false')
    expect(part(acting.container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.anilNoite)
  })

  it.each(STATES)('apagada, a ponta é anil-noite em %s também (sem os 40%%, o verde ou o cinza), com ou sem movimento', (state) => {
    const moving = render(<MiraOrb state={state} />)
    expect(part(moving.container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.anilNoite)
    expect(part(moving.container, 'tip')).not.toHaveAttribute('opacity')
    moving.unmount()

    const { container, rerender } = withLessMotion(<MiraOrb />)
    rerender(lessMotion(<MiraOrb state={state} />))
    expect(face(container)).toHaveAttribute('data-state', state)
    expect(part(container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.anilNoite)
    expect(part(container, 'tip')).not.toHaveAttribute('opacity')
  })

  it('mudou de vivo para avatar: um desenho novo, apagado, no estado de agora', () => {
    const { container, rerender } = render(<MiraOrb alive size={46} />)
    rerender(<MiraOrb state="thinking" alive size={46} />)

    rerender(<MiraOrb state="thinking" size={46} />)

    expect(face(container)).toHaveAttribute('data-lit', 'false')
    expect(face(container)).toHaveAttribute('data-state', 'thinking')
    expect(part(container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.anilNoite)
    expect(part(container, 'tip')).not.toHaveAttribute('opacity')
    expect(container.querySelectorAll('svg[data-robot]')).toHaveLength(1)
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
    // Vai, fica 700 ms e volta (a pupila anda até 4,677 do centro: ~1 s para assentar de novo no repouso).
    const path = watch(2000, () => ({ pupil: pupil(container), turn: eyeTurn(container) }))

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

  it('tem algo para você: o ponto noite com o número de avisos (no botão)', () => {
    const { container, rerender } = render(<MiraOrb state="attention" count={2} size={46} />)
    const badge = () => container.querySelector('.bg-mira-ink')
    expect(badge()?.textContent).toBe('2')
    expect(badge()).toHaveClass('text-white', 'ring-2', 'ring-white', 'h-5', 'min-w-5')
    // Nenhum outro ponto quente perto da luz da antena.
    expect(container.querySelector('[class*="amber"]')).toBeNull()

    rerender(<MiraOrb state="attention" count={12} size={46} />)
    expect(badge()?.textContent).toBe('9+')

    // Uma resposta nova sem avisos: o ponto sozinho.
    rerender(<MiraOrb state="attention" count={0} size={46} />)
    expect(badge()?.textContent).toBe('')
    expect(badge()).toHaveClass('h-3.5', 'w-3.5')
  })

  it('sem nada para você, não há ponto', () => {
    const { container } = render(<MiraOrb state="idle" count={3} size={46} />)

    expect(container.querySelector('.bg-mira-ink')).toBeNull()
  })

  it('chegou um aviso: um anel sai da luz da antena, uma vez (no lugar do anel âmbar)', () => {
    fakeClock()
    const { container, rerender } = render(<MiraOrb state="attention" count={1} size={46} alive />)
    const halo = () => part(container, 'halo')

    const first = watch(ROBOT_TIMING.attentionMs + 200, () => shown(halo()))
    expect(first.some(Boolean)).toBe(true)
    expect(first.at(-1)).toBe(false)

    // O número subiu: outro anel. O mesmo número de novo: nada.
    rerender(<MiraOrb state="attention" count={2} size={46} alive />)
    expect(watch(400, () => shown(halo())).some(Boolean)).toBe(true)
    watch(ROBOT_TIMING.attentionMs, () => null)
    rerender(<MiraOrb state="attention" count={2} size={46} alive />)
    expect(watch(400, () => shown(halo())).some(Boolean)).toBe(false)
  })

  it('chegou um aviso num robô apagado ou com menos movimento: só o ponto, sem anel', () => {
    fakeClock()
    const unlit = render(<MiraOrb state="attention" count={1} size={46} />)
    expect(watch(600, () => shown(part(unlit.container, 'halo'))).some(Boolean)).toBe(false)
    expect(unlit.container.querySelector('.bg-mira-ink')?.textContent).toBe('1')
    unlit.unmount()

    const still = withLessMotion(<MiraOrb state="attention" count={1} size={46} alive />)
    expect(watch(600, () => shown(part(still.container, 'halo'))).some(Boolean)).toBe(false)
    expect(still.container.querySelector('.bg-mira-ink')?.textContent).toBe('1')
  })

  it('não deu: o rosto fica a 75%, sem filtro, e a luz da antena fica cinza', () => {
    const { container } = render(<MiraOrb state="error" alive />)

    expect(part(container, 'face')).toHaveAttribute('opacity', '0.75')
    expect(part(container, 'face')).not.toHaveAttribute('filter')
    expect(part(container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.error)
  })

  it('feito: os olhos viram as pálpebras de lua (sem a pupila) e a luz fica verde', () => {
    const { container } = render(<MiraOrb state="done" alive />)

    expect(shown(part(container, 'arc-left'))).toBe(true)
    expect(shown(part(container, 'arc-right'))).toBe(true)
    expect(shown(part(container, 'open-left'))).toBe(false)
    expect(part(container, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.done)
  })

  it('dois robôs na mesma tela não dividem nada: cores chapadas, sem degradê nem id', () => {
    const { container } = render(
      <>
        <MiraOrb alive />
        <MiraOrb />
      </>,
    )

    const tags = new Set([...container.querySelectorAll('svg *')].map((el) => el.tagName.toLowerCase()))

    expect(container.querySelectorAll('svg[data-robot]')).toHaveLength(2)
    // Só formas: nada de <defs>, degradê ou filtro, e nenhum id para colidir.
    expect([...tags].sort()).toEqual(['circle', 'g', 'path', 'rect'])
    expect(container.querySelectorAll('[id]')).toHaveLength(0)
  })
})
