import { render, waitFor } from '@testing-library/react'
import { MotionConfig } from 'motion/react'
import type { ReactElement } from 'react'
import { describe, expect, it } from 'vitest'
import type { IrisState } from '../lib/iris'
import { MiraOrb } from './MiraOrb'

const STATES: IrisState[] = ['idle', 'attention', 'listening', 'thinking', 'acting', 'done', 'error']

/** A Íris de um render: o elemento de fora, que diz o estado. */
const iris = (container: HTMLElement) => container.querySelector<HTMLElement>('[data-iris]')!

/** Com "menos movimento" pedido pelo aparelho (o app usa `MotionConfig reducedMotion="user"`). */
const withLessMotion = (ui: ReactElement) => render(<MotionConfig reducedMotion="always">{ui}</MotionConfig>)

describe('MiraOrb, a Íris', () => {
  it('é decoração: o leitor de tela não lê o desenho (o estado vem em texto de quem usa)', () => {
    const { container } = render(<MiraOrb state="thinking" />)

    expect(iris(container)).toHaveAttribute('aria-hidden', 'true')
    expect(iris(container).textContent).toBe('')
  })

  it.each(STATES)('desenha o estado %s', (state) => {
    const { container } = render(<MiraOrb state={state} />)

    expect(iris(container)).toHaveAttribute('data-iris', state)
  })

  it('em repouso, nada se move sozinho: é só um desenho, sem nenhuma parte animada', () => {
    const { container } = render(<MiraOrb />)

    expect(iris(container)).toHaveAttribute('data-iris', 'idle')
    expect(iris(container)).toHaveAttribute('data-iris-motion', 'still')
    expect(container.querySelectorAll('[style*="transform"]')).toHaveLength(0)
  })

  it.each<IrisState>(['thinking', 'acting', 'listening'])('%s roda enquanto a Mira trabalha', async (state) => {
    const { container } = render(<MiraOrb state={state} level={1} />)

    expect(iris(container)).toHaveAttribute('data-iris-motion', 'loop')
    await waitFor(() => expect(container.querySelectorAll('[style*="transform"]').length).toBeGreaterThan(0))
  })

  it.each(STATES)('com menos movimento, %s fica parado (nenhuma parte animada)', async (state) => {
    const { container } = withLessMotion(<MiraOrb state={state} count={2} level={1} lookKey="/conexoes" />)

    expect(iris(container)).toHaveAttribute('data-iris-motion', 'still')
    // Dá tempo a qualquer animação de começar: nada se mexe.
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(container.querySelectorAll('[style*="transform"]')).toHaveLength(0)
  })

  it('ao trocar de tela, a pupila olha para o conteúdo (só com movimento)', () => {
    const { container, rerender } = render(<MiraOrb lookKey="/conexoes" />)
    rerender(<MiraOrb lookKey="/rotinas" />)

    expect(container.querySelectorAll('[style*="transform"]').length).toBeGreaterThan(0)
  })

  it('tem o tamanho pedido: 28 px no chat, 56 px no botão', () => {
    const { container, rerender } = render(<MiraOrb size={28} />)
    expect(iris(container).style.width).toBe('28px')
    expect(container.querySelector('svg')).toHaveAttribute('width', '28')

    rerender(<MiraOrb size={56} />)
    expect(iris(container).style.height).toBe('56px')
  })

  it('tem algo para você: o ponto âmbar com o número de avisos (no botão)', () => {
    const { container, rerender } = render(<MiraOrb state="attention" count={2} size={56} />)
    expect(container.querySelector('.bg-amber-700')?.textContent).toBe('2')

    rerender(<MiraOrb state="attention" count={12} size={56} />)
    expect(container.querySelector('.bg-amber-700')?.textContent).toBe('9+')

    // Uma resposta nova sem avisos: o ponto sozinho.
    rerender(<MiraOrb state="attention" count={0} size={56} />)
    expect(container.querySelector('.bg-amber-700')?.textContent).toBe('')
  })

  it('sem nada para você, não há ponto', () => {
    const { container } = render(<MiraOrb state="idle" count={3} size={56} />)

    expect(container.querySelector('.bg-amber-700')).toBeNull()
  })

  it('não deu: a Íris fica acinzentada', () => {
    const { container } = render(<MiraOrb state="error" />)

    expect(container.querySelector('.grayscale')).not.toBeNull()
  })

  it('feito: o olho vira um ✓ (sem a pupila)', () => {
    const { container } = render(<MiraOrb state="done" />)

    expect(container.querySelector('path')).not.toBeNull()
  })

  it('duas Íris na mesma tela não dividem os degradês', () => {
    const { container } = render(
      <>
        <MiraOrb />
        <MiraOrb />
      </>,
    )
    const ids = [...container.querySelectorAll('clipPath')].map((c) => c.id)

    expect(ids).toHaveLength(2)
    expect(new Set(ids).size).toBe(2)
    expect(ids.every((id) => /^[a-zA-Z0-9-]+$/.test(id))).toBe(true)
  })
})
