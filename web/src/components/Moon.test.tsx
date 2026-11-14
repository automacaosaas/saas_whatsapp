import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MOON_DISC, TINY_FRACTION, litPath, threadFraction } from '../lib/moon'
import { Moon } from './Moon'

// O desenho da lua (o mesmo SVG do estudo de UX, ux/build/runtime.js `svg(p, tamanho)`), com as cores no CSS.

const svgOf = (p: number, size: number, strong = false) => render(<Moon p={p} size={size} strong={strong} />).container.querySelector('svg')!

describe('a lua desenhada', () => {
  it('a 23% e 18 px: o disco, o contorno meio apagado e a parte cheia, iguais ao estudo', () => {
    const svg = svgOf(0.23, 18)
    expect(svg).toHaveAttribute('viewBox', '0 0 100 100')
    expect(svg).toHaveAttribute('width', '18')
    expect(svg).toHaveAttribute('aria-hidden', 'true')
    expect(svg.querySelector('.moon-disc')).toHaveAttribute('d', MOON_DISC)
    const rim = svg.querySelector('.moon-rim')
    expect(rim).toHaveAttribute('r', '46.94')
    expect(rim).toHaveAttribute('stroke-width', '6.11')
    expect(rim).toHaveAttribute('stroke-opacity', '0.34')
    expect(svg.querySelector('.moon-lit')).toHaveAttribute('d', 'M92.19 23.16A50 50 0 1 1 1.01 60A50 50 0 0 0 92.19 23.16Z')
    expect(svg.querySelector('.moon-lit')).not.toHaveClass('is-strong')
  })

  it('lua nova: só o disco e o contorno inteiro; cheia e forte: o disco pintado de noite, sem contorno', () => {
    const empty = svgOf(0, 40)
    expect(empty.querySelector('.moon-rim')).not.toHaveAttribute('stroke-opacity')
    expect(empty.querySelector('.moon-rim')).toHaveAttribute('stroke-width', '3.75')
    expect(empty.querySelector('.moon-lit')).toBeNull()

    const full = svgOf(1, 48, true)
    expect(full.querySelector('.moon-rim')).toBeNull()
    expect(full.querySelector('.moon-lit')).toHaveAttribute('d', MOON_DISC)
    expect(full.querySelector('.moon-lit')).toHaveClass('is-strong')
  })

  it('uso ínfimo e de poucos por cento: o fio, um crescente que dá para ver no tamanho da lua (nunca um caminho sem área)', () => {
    for (const size of [18, 40, 48]) {
      const thread = litPath(threadFraction(size))
      for (const p of [TINY_FRACTION, 0.01, 0.02]) {
        const svg = svgOf(p, size)
        // O valor de verdade fica no atributo (e no nome do botão); o desenho é o fio.
        expect(svg).toHaveAttribute('data-moon', String(p))
        expect(svg.querySelector('.moon-lit')).toHaveAttribute('d', thread)
        expect(svg.querySelector('.moon-lit')).not.toHaveAttribute('d', litPath(p))
        // A lua nova ainda aparece por baixo: o contorno segue o uso de verdade (quase inteiro).
        expect(svg.querySelector('.moon-rim')).not.toBeNull()
      }
    }
    // O fio de 18 px é mais grosso (em unidades do desenho) que o de 48 px: a tela é que manda.
    expect(threadFraction(18)).toBeGreaterThan(threadFraction(48))
    // A partir do fio, o desenho volta a ser o uso exato.
    expect(svgOf(0.23, 18).querySelector('.moon-lit')).toHaveAttribute('d', litPath(0.23))
    expect(svgOf(0.1, 48).querySelector('.moon-lit')).toHaveAttribute('d', litPath(0.1))
  })

  it('nunca leva o ponto de luz do símbolo (é medidor, não logo): só o disco, o contorno e a parte cheia', () => {
    for (const p of [0, 0.23, 0.4, 0.82, 1]) {
      const svg = svgOf(p, 18, p >= 0.8)
      const parts = Array.from(svg.querySelectorAll('*')).map((el) => el.getAttribute('class'))
      expect(parts.every((c) => c === 'moon-disc' || c === 'moon-rim' || c?.startsWith('moon-lit'))).toBe(true)
      expect(svg.innerHTML).not.toMatch(/urucum|chama|#D9481C|#F5A23A/i)
    }
    // Depois de 35%, a parte cheia já desenha a lua: o contorno sai.
    expect(svgOf(0.4, 18).querySelector('.moon-rim')).toBeNull()
  })
})
