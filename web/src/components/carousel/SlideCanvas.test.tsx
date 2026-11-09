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

  it('o estilo Mira usa os tons fundos da marca, para o texto branco ficar legível', () => {
    const { container } = renderSlide(slides[0], 0, 'mira')
    const canvas = container.firstElementChild as HTMLElement

    const style = canvas.getAttribute('style') ?? ''
    expect(style).toMatch(/#1D4ED8|rgb\(29, 78, 216\)/i)
    expect(style).toMatch(/#047857|rgb\(4, 120, 87\)/i)
    expect(style).not.toMatch(/#14B8A6|rgb\(20, 184, 166\)/i)
    expect(screen.getByText('Três hábitos simples.')).toHaveClass('text-white/90')
  })

  it('na imagem final, item em branco e texto vazio não aparecem e nada é editável', () => {
    renderSlide({ kind: 'list', headline: 'Lista', body: '', bullets: ['Um', '  ', 'Dois'], emoji: null }, 0)

    expect(screen.getAllByRole('listitem').map((li) => li.textContent)).toEqual(['Um', 'Dois'])
    expect(screen.queryByText('Toque para escrever um texto')).not.toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })
})
