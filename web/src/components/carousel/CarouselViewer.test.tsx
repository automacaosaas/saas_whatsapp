import { act, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Slide } from '../../lib/types'
import { makeCarousel } from '../../test/fixtures'
import { CarouselViewer } from './CarouselViewer'

const slides = makeCarousel().slides

interface ViewerProps {
  onSlideChange?: (i: number, s: Slide) => void
  autoplay?: boolean
  thumbnails?: boolean
}

function Viewer({ onSlideChange, autoplay, thumbnails }: ViewerProps) {
  const [index, setIndex] = useState(0)
  return (
    <CarouselViewer
      label="Teste"
      slides={slides}
      style="mira"
      company="Clínica Sorriso"
      index={index}
      onIndexChange={setIndex}
      onSlideChange={onSlideChange}
      autoplay={autoplay}
      thumbnails={thumbnails}
    />
  )
}

const thumbs = () => within(screen.getByRole('group', { name: 'Escolher lâmina' })).getAllByRole('button')

const position = () => screen.getByText(/^Lâmina \d+ de 5$/).textContent

afterEach(() => {
  vi.useRealTimers()
})

describe('CarouselViewer', () => {
  it('setas na tela e do teclado passam de lâmina', async () => {
    render(<Viewer />)
    expect(position()).toBe('Lâmina 1 de 5')
    expect(screen.getByRole('button', { name: 'Lâmina anterior' })).toBeDisabled()

    await userEvent.click(screen.getByRole('button', { name: 'Próxima lâmina' }))
    expect(position()).toBe('Lâmina 2 de 5')

    screen.getByLabelText('Lâminas: use as setas para passar').focus()
    await userEvent.keyboard('{ArrowRight}{ArrowRight}{ArrowRight}{ArrowRight}')
    expect(position()).toBe('Lâmina 5 de 5')
    expect(screen.getByRole('button', { name: 'Próxima lâmina' })).toBeDisabled()
  })

  it('arrastar com o mouse passa de lâmina sem abrir a edição do texto', () => {
    const edit = vi.fn()
    render(<Viewer onSlideChange={edit} />)
    const track = screen.getByLabelText('Lâminas: use as setas para passar')
    Object.defineProperty(track, 'clientWidth', { configurable: true, value: 300 })
    const headline = screen.getByRole('button', { name: 'Sorria sem medo' })

    fireEvent.pointerDown(headline, { pointerType: 'mouse', button: 0, clientX: 250, pointerId: 1 })
    fireEvent.pointerMove(headline, { pointerType: 'mouse', clientX: 150, pointerId: 1 })
    fireEvent.pointerUp(headline, { pointerType: 'mouse', clientX: 150, pointerId: 1 })
    fireEvent.click(headline)

    expect(position()).toBe('Lâmina 2 de 5')
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
  })

  it('tocar num texto abre a edição no lugar e devolve a lâmina alterada', async () => {
    const edit = vi.fn()
    render(<Viewer onSlideChange={edit} />)

    await userEvent.click(screen.getByRole('button', { name: 'Sorria sem medo' }))
    await userEvent.type(screen.getByRole('textbox', { name: 'Título da lâmina 1' }), '!')

    expect(edit).toHaveBeenLastCalledWith(0, { ...slides[0], headline: 'Sorria sem medo!' })
  })

  it('só a lâmina à vista recebe foco: o Tab não passa pelos textos das outras', async () => {
    render(<Viewer onSlideChange={vi.fn()} />)
    // As lâminas (a trilha em volta delas também é um grupo, com o nome "Lâminas: use as setas para passar").
    const inert = () =>
      screen
        .getAllByRole('group', { hidden: true })
        .filter((g) => g.getAttribute('aria-roledescription') === 'lâmina')
        .map((g) => g.hasAttribute('inert'))

    expect(inert()).toEqual([false, true, true, true, true])

    await userEvent.click(screen.getByRole('button', { name: 'Próxima lâmina' }))
    expect(inert()).toEqual([true, false, true, true, true])
  })

  it('a trilha que recebe o foco (as setas passam as lâminas) é um grupo com nome', () => {
    render(<Viewer />)
    expect(screen.getByRole('group', { name: 'Lâminas: use as setas para passar' })).toHaveAttribute('tabindex', '0')
  })

  it('a vitrine passa sozinha e para de vez quando a pessoa mexe', () => {
    vi.useFakeTimers()
    render(<Viewer autoplay />)

    act(() => vi.advanceTimersByTime(3200))
    expect(position()).toBe('Lâmina 2 de 5')

    fireEvent.pointerDown(screen.getByLabelText('Lâminas: use as setas para passar'), { pointerType: 'touch' })
    act(() => vi.advanceTimersByTime(10_000))
    expect(position()).toBe('Lâmina 2 de 5')
  })

  it('a vitrine continua com os pontinhos, sem miniaturas', () => {
    render(<Viewer />)
    expect(screen.queryByRole('group', { name: 'Escolher lâmina' })).not.toBeInTheDocument()
    // O "1/5" ao lado dos pontinhos (fora das lâminas, que têm o próprio número no rodapé).
    const counter = screen.getAllByText('1/5').filter((el) => !el.closest('[aria-roledescription="lâmina"]'))
    expect(counter).toHaveLength(1)
  })
})

describe('CarouselViewer com miniaturas (editor)', () => {
  it('mostra a história inteira, marca a atual e um toque leva a qualquer lâmina', async () => {
    render(<Viewer thumbnails onSlideChange={vi.fn()} />)
    expect(thumbs()).toHaveLength(5)
    expect(thumbs()[0]).toHaveAccessibleName('Lâmina 1: Sorria sem medo')
    expect(thumbs()[0]).toHaveAttribute('aria-current', 'true')

    await userEvent.click(thumbs()[3])
    expect(position()).toBe('Lâmina 4 de 5')
    expect(thumbs()[3]).toHaveAttribute('aria-current', 'true')
    expect(thumbs()[0]).not.toHaveAttribute('aria-current')
    // A lâmina grande acompanha: só a da vez recebe foco e edição.
    const inert = screen.getAllByRole('group', { name: /de 5$/, hidden: true }).map((g) => g.hasAttribute('inert'))
    expect(inert).toEqual([true, true, true, false, true])
  })

  it('as miniaturas só mostram: o texto delas não é editável nem lido duas vezes', () => {
    render(<Viewer thumbnails onSlideChange={vi.fn()} />)
    // Só a lâmina grande tem o título como botão de editar.
    expect(screen.getAllByRole('button', { name: 'Sorria sem medo' })).toHaveLength(1)
    for (const thumb of thumbs()) expect(within(thumb).queryByRole('button')).not.toBeInTheDocument()
  })

  it('no teclado é uma parada só: as setas, Home e End andam entre as miniaturas', async () => {
    render(<Viewer thumbnails />)
    expect(thumbs().map((t) => t.tabIndex)).toEqual([0, -1, -1, -1, -1])

    thumbs()[0].focus()
    await userEvent.keyboard('{ArrowRight}')
    expect(position()).toBe('Lâmina 2 de 5')
    expect(thumbs()[1]).toHaveFocus()
    expect(thumbs().map((t) => t.tabIndex)).toEqual([-1, 0, -1, -1, -1])

    await userEvent.keyboard('{End}')
    expect(position()).toBe('Lâmina 5 de 5')
    expect(thumbs()[4]).toHaveFocus()
    await userEvent.keyboard('{ArrowRight}') // já na última: fica
    expect(position()).toBe('Lâmina 5 de 5')

    await userEvent.keyboard('{Home}')
    expect(position()).toBe('Lâmina 1 de 5')
    expect(thumbs()[0]).toHaveFocus()
  })

  it('as setas continuam para quem usa mouse e andam junto com as miniaturas', async () => {
    render(<Viewer thumbnails />)
    await userEvent.click(screen.getByRole('button', { name: 'Próxima lâmina' }))
    expect(thumbs()[1]).toHaveAttribute('aria-current', 'true')
    expect(screen.getByRole('button', { name: 'Próxima lâmina' }).className).toContain('[@media(pointer:fine)]:flex')
  })
})
