import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { LOCKUP, SYMBOL } from './brand/logoPaths'
import { Logo } from './Logo'

/** O <svg> desenhado e os seus caminhos, na ordem: lua, luz e (na assinatura) o nome. */
function drawn(container: HTMLElement) {
  const svg = container.querySelector('svg') as SVGSVGElement
  const paths = Array.from(svg.querySelectorAll('path'))
  return { svg, paths, d: paths.map((p) => p.getAttribute('d')), fills: paths.map((p) => p.getAttribute('fill')) }
}

describe('Logo', () => {
  it('por padrão é a assinatura pequena, com 20 px de altura, em uma cor só e com o nome "Luvela"', () => {
    const { container } = render(<Logo />)
    const { svg, d, fills } = drawn(container)

    expect(screen.getByRole('img', { name: 'Luvela' })).toBe(svg)
    expect(svg).toHaveAttribute('height', '20')
    expect(svg).toHaveAttribute('viewBox', '0 0 681.5 144.6')
    expect(svg).toHaveAttribute('focusable', 'false')
    expect(d).toEqual([LOCKUP.small.moon, LOCKUP.small.light, LOCKUP.small.name])
    expect(fills).toEqual(['currentColor', 'currentColor', 'currentColor'])
  })

  it.each([
    [20, LOCKUP.small],
    [29, LOCKUP.small],
    [30, LOCKUP.master],
    [32, LOCKUP.master],
  ])('a assinatura com %i px de altura usa o corte certo', (size, cut) => {
    const { container } = render(<Logo size={size} />)
    const { svg, d } = drawn(container)

    expect(d).toEqual([cut.moon, cut.light, cut.name])
    expect(svg).toHaveAttribute('height', String(size))
    // A largura segue a proporção da caixa (681,5 × 144,6).
    expect(Number(svg.getAttribute('width'))).toBeCloseTo((size * 681.5) / 144.6, 1)
  })

  it.each([
    [24, SYMBOL.small],
    [31, SYMBOL.small],
    [32, SYMBOL.medium],
    [40, SYMBOL.medium],
    [63, SYMBOL.medium],
    [64, SYMBOL.master],
  ])('o símbolo com %i px de largura usa o corte certo (sem o nome)', (size, cut) => {
    const { container } = render(<Logo kind="symbol" size={size} />)
    const { svg, d } = drawn(container)

    expect(d).toEqual([cut.moon, cut.light])
    expect(svg).toHaveAttribute('width', String(size))
    expect(svg).toHaveAttribute('viewBox', `0 0 ${cut.viewBox[0]} ${cut.viewBox[1]}`)
    expect(Number(svg.getAttribute('height'))).toBeCloseTo((size * cut.viewBox[1]) / cut.viewBox[0], 1)
  })

  it('em cores, a lua e o nome ficam em noite e a luz acende em urucum', () => {
    const { container } = render(<Logo size={32} tone="color" />)
    expect(drawn(container).fills).toEqual(['#0B1530', '#D9481C', '#0B1530'])

    const symbol = render(<Logo kind="symbol" size={40} tone="color" label={null} />)
    expect(drawn(symbol.container).fills).toEqual(['#0B1530', '#D9481C'])
  })

  it('sem nome (o texto ao lado já diz), o desenho fica escondido do leitor de tela', () => {
    const { container } = render(<Logo kind="symbol" size={32} label={null} />)
    const { svg } = drawn(container)

    expect(svg).toHaveAttribute('aria-hidden', 'true')
    expect(svg).not.toHaveAttribute('role')
    expect(svg).not.toHaveAttribute('aria-label')
    expect(screen.queryByRole('img')).not.toBeInTheDocument()
  })

  it('nunca tem degradê, <title> ou texto digitado: o nome é sempre o desenho', () => {
    const { container } = render(
      <>
        <Logo />
        <Logo size={32} tone="color" />
        <Logo kind="symbol" size={64} tone="color" />
      </>,
    )

    expect(container.querySelector('defs, linearGradient, radialGradient, title, text')).toBeNull()
    expect(container.textContent).toBe('')
    expect(container.querySelector('[fill^="url("]')).toBeNull()
  })

  it('aceita classes de quem usa (por exemplo, para trocar de corte numa largura)', () => {
    const { container } = render(<Logo kind="symbol" size={24} className="min-[360px]:hidden" />)
    expect(drawn(container).svg).toHaveClass('shrink-0', 'min-[360px]:hidden')
  })
})
