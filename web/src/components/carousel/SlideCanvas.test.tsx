import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { CarouselStyle, Slide } from '../../lib/types'
import { makeCarousel } from '../../test/fixtures'
import { SLIDE_H, SLIDE_W, SlideCanvas } from './SlideCanvas'

const slides = makeCarousel().slides
const styles: CarouselStyle[] = ['mira', 'light', 'night']

function renderSlide(slide: Slide, index: number, style: CarouselStyle = 'mira') {
  return render(<SlideCanvas slide={slide} index={index} total={5} style={style} company="Clínica Sorriso" />)
}

describe('SlideCanvas', () => {
  it.each(styles)('todo tipo de lâmina sai em 1080×1350 com o rodapé da empresa (estilo %s)', (style) => {
    slides.forEach((slide, i) => {
      const { container, unmount } = renderSlide(slide, i, style)
      const canvas = container.firstElementChild as HTMLElement

      expect(canvas.style.width).toBe(`${SLIDE_W}px`)
      expect(canvas.style.height).toBe(`${SLIDE_H}px`)
      expect(screen.getByRole('heading', { level: 2, name: slide.headline })).toBeInTheDocument()
      expect(screen.getByText('Clínica Sorriso')).toBeInTheDocument()
      expect(screen.getByText(`${i + 1}/5`)).toBeInTheDocument()
      unmount()
    })
  })

  it.each([
    ['capa', 0, '😁'],
    ['texto', 1, '02'],
    ['citação', 3, 'Equipe da clínica'],
    ['chamada', 4, '📅'],
  ])('a lâmina de %s tem o seu desenho', (_kind, i, mark) => {
    renderSlide(slides[i], i)

    expect(screen.getByText(mark)).toBeInTheDocument()
  })

  it('a lista mostra cada item com o sinal de feito', () => {
    renderSlide(slides[2], 2)

    expect(screen.getAllByRole('listitem').map((li) => li.textContent)).toEqual(['Fio dental', 'Água'])
  })

  it('o estilo Luar (o padrão, id "mira") é o luar liso com tinta noite e o texto apagado', () => {
    const { container } = renderSlide(slides[0], 0, 'mira')
    const canvas = container.firstElementChild as HTMLElement

    expect(canvas.style.background).toMatch(/#F6EDD8|rgb\(246, 237, 216\)/i)
    expect(canvas).toHaveClass('text-mira-ink')
    expect(screen.getByText('Três hábitos simples.')).toHaveClass('text-luvela-apagado')
  })

  it.each(styles)('o estilo %s é liso: sem degradê, brilho, sombra no texto nem os anéis antigos do canto', (style) => {
    slides.forEach((slide, i) => {
      const { container, unmount } = renderSlide(slide, i, style)
      const canvas = container.firstElementChild as HTMLElement

      expect(canvas.getAttribute('style') ?? '').not.toMatch(/gradient/i)
      expect(container.innerHTML).not.toMatch(/gradient\(|text-shadow|shadow-\[|border-\[6px\]/)
      unmount()
    })
  })

  it.each([
    ['light', /#FFFFFF|rgb\(255, 255, 255\)/i, 'text-mira-ink'],
    ['night', /#0B1530|rgb\(11, 21, 48\)/i, 'text-luvela-luar'],
  ] as const)('o estilo %s tem o fundo e a tinta da marca', (style, background, text) => {
    const { container } = renderSlide(slides[0], 0, style)
    const canvas = container.firstElementChild as HTMLElement

    expect(canvas.style.background).toMatch(background)
    expect(canvas).toHaveClass(text)
  })

  it('sem o nome da empresa, a inicial do rodapé é "E" (de empresa)', () => {
    render(<SlideCanvas slide={slides[0]} index={0} total={5} style="mira" company="  " />)

    expect(screen.getByText('E')).toBeInTheDocument()
  })

  it('na imagem final, item em branco e texto vazio não aparecem e nada é editável', () => {
    renderSlide({ kind: 'list', headline: 'Lista', body: '', bullets: ['Um', '  ', 'Dois'], emoji: null }, 0)

    expect(screen.getAllByRole('listitem').map((li) => li.textContent)).toEqual(['Um', 'Dois'])
    expect(screen.queryByText('Toque para escrever um texto')).not.toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })
})
