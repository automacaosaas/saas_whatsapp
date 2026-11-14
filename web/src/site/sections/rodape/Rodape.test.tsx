import { render } from '@testing-library/react'
import axe from 'axe-core'
import { describe, expect, it } from 'vitest'
import { LOCKUP, WORDMARK } from '../../ui/brandSvg'
import { Rodape } from './Rodape'
import { footerLinks } from './links'
import { DOTS_ID, NAME_DOTS, NAME_ID, NAME_OFFSET } from './name'

// O rodapé (spec v2, 2.10), como sai do servidor, nos dois builds: a assinatura em uma cor, os links, a linha legal
// "A Luvela é uma IA e pode errar." e o nome gigante de pontos. Sem luz, sem movimento.

async function violations(container: HTMLElement): Promise<string[]> {
  const results = await axe.run(container, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  })
  return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(' | ')}`)
}

describe.each(['app', 'vitrine'] as const)('Rodapé (%s)', (mode) => {
  it('a raiz é o <footer>; a assinatura é o arquivo desenhado, em uma cor, com o nome "Luvela"; a frase ao lado', () => {
    const { container } = render(<Rodape mode={mode} />)
    const footer = container.firstElementChild as HTMLElement
    expect(footer.tagName).toBe('FOOTER')
    const logo = footer.querySelector('[data-logo="lockup"]') as SVGElement
    expect(logo.getAttribute('role')).toBe('img')
    expect(logo.getAttribute('aria-label')).toBe('Luvela')
    expect(logo.getAttribute('height')).toBe('30')
    expect(logo.getAttribute('fill')).toBe('#0B1530')
    expect(logo.getAttribute('viewBox')).toBe(`0 0 ${LOCKUP.box[0]} ${LOCKUP.box[1]}`)
    // Todos os caminhos do arquivo, nenhum com cor própria (uma cor só: sem a luz urucum).
    const paths = Array.from(logo.querySelectorAll('path'))
    expect(paths.map((p) => p.getAttribute('d'))).toEqual([...LOCKUP.paths])
    for (const path of paths) expect(path.hasAttribute('fill')).toBe(false)
    expect(footer.innerHTML).not.toMatch(/#D9481C|#F5A23A/i)
    // O nome nunca é digitado: nenhum texto "Luvela" solto além das frases.
    expect(footer.textContent).toContain('Assistente de IA para pequenas empresas.')
  })

  it('a linha legal: o ano, "Feito no Brasil" e "A Luvela é uma IA e pode errar."', () => {
    const { container } = render(<Rodape mode={mode} />)
    const legal = container.querySelector('p.t-mono') as HTMLElement
    expect(Array.from(legal.children, (c) => c.textContent)).toEqual(['© 2026 Luvela. Feito no Brasil.', 'A Luvela é uma IA e pode errar.'])
    // Privacidade e termos só aparecem quando existirem (BRAND.legal).
    expect(legal.querySelectorAll('a')).toHaveLength(0)
  })

  it('o nome gigante de pontos é desenho e reaproveita o caminho da assinatura (o HTML não leva o nome duas vezes)', () => {
    const { container } = render(<Rodape mode={mode} />)
    const big = container.querySelector('[data-footer-name]') as SVGElement
    expect(big.closest('[aria-hidden="true"]')).not.toBeNull()
    expect(big.getAttribute('viewBox')).toBe(`${NAME_OFFSET} 0 ${WORDMARK.box[0]} ${WORDMARK.box[1]}`)
    const use = big.querySelector('use') as SVGUseElement
    expect(use.getAttribute('href')).toBe(`#${NAME_ID}`)
    expect(use.getAttribute('fill')).toBe(`url(#${DOTS_ID})`)
    const pattern = big.querySelector(`pattern#${DOTS_ID}`) as SVGPatternElement
    expect(pattern.getAttribute('width')).toBe(String(NAME_DOTS.step))
    expect(pattern.getAttribute('patternUnits')).toBe('userSpaceOnUse')
    expect(pattern.querySelector('circle')?.getAttribute('fill')).toBe('#0B1530')
    expect(big.querySelectorAll('path')).toHaveLength(0)
    expect(container.querySelectorAll(`#${NAME_ID}`)).toHaveLength(1)
    expect(container.querySelector(`#${NAME_ID}`)?.getAttribute('d')).toBe(LOCKUP.paths.at(-1))
  })

  it(mode === 'app' ? 'app: os quatro links da página, os da conta e o de instalar' : 'vitrine: só os quatro links da página, nenhum de conta', () => {
    const { container } = render(<Rodape mode={mode} />)
    const nav = container.querySelector('nav') as HTMLElement
    expect(nav.getAttribute('aria-label')).toBe('Rodapé')
    const links = Array.from(nav.querySelectorAll('li > a'), (a) => [a.getAttribute('href'), a.textContent, a.getAttribute('data-handoff')])
    const sections = [
      ['#acao', 'Em ação', null],
      ['#tudo', 'O que ela faz', null],
      ['#planos', 'Planos', null],
      ['#perguntas', 'Perguntas', null],
    ]
    if (mode === 'app') {
      expect(links).toEqual([...sections, ['/entrar', 'Entrar', 'entrar'], ['/criar-conta', 'Criar conta grátis', 'criar-conta'], ['#instalar', 'Instalar no celular', null]])
    } else {
      expect(links).toEqual(sections)
      expect(container.innerHTML).not.toMatch(/\/entrar|\/criar-conta|data-handoff|#instalar/)
      expect(container.textContent).not.toMatch(/Entrar|Criar conta|Instalar/)
    }
    // Alvos de 44 px (a classe do kit).
    for (const a of nav.querySelectorAll('a')) expect(a.className).toContain('lv-link')
    expect(footerLinks(mode)).toHaveLength(links.length)
  })

  it('sem luz, sem movimento, sem palavra de estado', () => {
    const { container } = render(<Rodape mode={mode} />)
    expect(container.querySelector('[data-light], [data-enhance], [data-reveal], [data-decode]')).toBeNull()
    expect(container.textContent).not.toMatch(/em breve|em teste|exemplo|simulaç|demonstraç|\bMira\b|\d\s?%/i)
  })

  it('sem violações do axe', async () => {
    const { container } = render(<Rodape mode={mode} />)
    expect(await violations(container)).toEqual([])
  })
})

describe('o nome dentro da assinatura', () => {
  it('o último caminho de lockup-horizontal.svg é o nome de wordmark.svg, deslocado para a direita do símbolo', () => {
    expect(NAME_OFFSET).toBe(215.2)
    expect(LOCKUP.box[1]).toBe(WORDMARK.box[1])
    expect(WORDMARK.paths).toHaveLength(1)
    const start = (d: string) => (/^M(-?[\d.]+) (-?[\d.]+)/.exec(d) ?? []).slice(1).map(Number)
    const [wx, wy] = start(WORDMARK.paths[0])
    const [lx, ly] = start(LOCKUP.paths.at(-1) ?? '')
    expect(lx - wx).toBeCloseTo(NAME_OFFSET, 5)
    expect(ly).toBe(wy)
    // O mesmo desenho: a mesma sequência de comandos.
    const shape = (d: string) => d.replace(/-?[\d.]+/g, '').replace(/\s+/g, '')
    expect(shape(LOCKUP.paths.at(-1) ?? '')).toBe(shape(WORDMARK.paths[0]))
  })
})
