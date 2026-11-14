import { render } from '@testing-library/react'
import axe from 'axe-core'
import { describe, expect, it } from 'vitest'
import { Cerebro } from './Cerebro'
import { FACTS, GAP } from './facts'
import { MOON } from './moon'

// O Cérebro (spec v2, 2.5), como sai do servidor: o estado final (cinco informações com a origem, a lua cheia até a
// quinta onda, os pontos ocos do que falta) e uma luz só, a urucum da lua.

async function violations(container: HTMLElement): Promise<string[]> {
  const results = await axe.run(container, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  })
  return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(' | ')}`)
}

describe('O Cérebro', () => {
  it('é a seção #cerebro, com os realces reveal e cerebro, o rótulo, o título de dois tons e a linha de apoio', () => {
    const { container } = render(<Cerebro />)
    const section = container.querySelector('section') as HTMLElement
    expect(section.id).toBe('cerebro')
    expect(section.getAttribute('aria-labelledby')).toBe('cerebro-titulo')
    expect(section.getAttribute('data-enhance')).toBe('reveal cerebro')
    const title = section.querySelector('#cerebro-titulo') as HTMLElement
    expect(Array.from(title.children, (c) => c.textContent)).toEqual(['Quanto mais você conta,', 'mais ela sabe.'])
    expect(section.textContent).toContain('Cada informação fica guardada com a origem: da conversa, do site ou de uma nota. Você confere, corrige ou apaga quando quiser.')
    expect(Array.from(section.querySelectorAll('[data-decode]'), (el) => el.textContent)).toEqual(['Cérebro', 'A Luvela em ação'])
  })

  it('o cartão: Cérebro da Clínica Sorriso, cinco informações com a origem e a linha do que falta com "Me contar"', () => {
    const { container } = render(<Cerebro />)
    const card = container.querySelector('.lv-card') as HTMLElement
    expect(card.className).toContain('lv-card--branco')
    expect(card.className).toContain('lv-card--t2')
    expect(card.textContent).toContain('Clínica Sorriso')
    const rows = Array.from(card.querySelectorAll('[data-fact]'))
    expect(rows.map((row) => [row.querySelector('[data-fact-text]')?.textContent, row.querySelector('[data-fact-source]')?.textContent])).toEqual([
      ['Atendemos de segunda a sexta, das 8h às 18h.', 'conversa'],
      ['Clareamento, implante e limpeza.', 'site'],
      ['Limpeza a partir de R$ 150.', 'site'],
      ['Aceitamos Pix e cartão em até 3x.', 'site'],
      ['Jeito de falar: leve e próximo.', 'conversa'],
    ])
    expect(FACTS).toHaveLength(5)
    const gap = card.querySelector('[data-fact-gap]') as HTMLElement
    expect(gap.querySelector('[data-fact-text]')?.textContent).toBe('Ainda não sei o horário de sábado.')
    const button = gap.querySelector('button') as HTMLButtonElement
    expect(button.textContent).toBe(GAP.action)
    expect(button.type).toBe('button')
    // Sem JavaScript o botão não aparece (ele não faria nada).
    expect(button.hasAttribute('data-js-only')).toBe(true)
    // As seis linhas são itens de uma lista só.
    expect(card.querySelectorAll('ul > li')).toHaveLength(6)
    // Nada vem escondido do servidor.
    expect(container.querySelector('[data-off]')).toBeNull()
  })

  it('a lua: desenho, com o contador em texto; cinco ondas, os ocos do que falta e a sexta onda esperando', () => {
    const { container } = render(<Cerebro />)
    const moon = container.querySelector('[data-moon]') as HTMLElement
    expect(moon.getAttribute('data-facts')).toBe('5')
    expect(moon.querySelector('figcaption')?.textContent).toBe('Cérebro · 5 informações')
    expect(moon.querySelector('[data-moon-n]')?.textContent).toBe('5')
    const svg = moon.querySelector('svg') as SVGElement
    expect(svg.getAttribute('aria-hidden')).toBe('true')
    expect(svg.getAttribute('viewBox')).toBe(MOON.viewBox)
    const waves = Array.from(svg.querySelectorAll('[data-moon-wave]'))
    expect(waves.map((w) => w.getAttribute('data-moon-wave'))).toEqual(['1', '2', '3', '4', '5', '6'])
    // A sexta onda (os pontos do que falta, cheios) só aparece com a sexta informação.
    expect(waves[5].getAttribute('class')).toContain('opacity-0')
    for (const wave of waves.slice(0, 5)) expect(wave.getAttribute('class') ?? '').not.toContain('opacity-0')
    expect(svg.querySelector('[data-moon-rings]')?.getAttribute('fill')).toBe('none')
    // O DOM fica leve: um caminho por grupo de pontos.
    expect(svg.querySelectorAll('*').length).toBeLessThanOrEqual(12)
  })

  it('uma luz só: a urucum da lua', () => {
    const { container } = render(<Cerebro />)
    const lights = container.querySelectorAll('[data-light]')
    expect(lights).toHaveLength(1)
    expect(lights[0].getAttribute('data-light')).toBe('cerebro')
    expect(lights[0].getAttribute('fill')).toBe('#D9481C')
    expect(Number(lights[0].getAttribute('r'))).toBe(MOON.light.r)
    expect((container.innerHTML.match(/#D9481C/gi) ?? []).length).toBe(1)
    expect(container.innerHTML).not.toMatch(/#F5A23A/i)
  })

  it('nenhum dígito solto no HTML do servidor, nenhuma palavra de estado', () => {
    const { container } = render(<Cerebro />)
    const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT)
    for (let node = walker.nextNode(); node; node = walker.nextNode()) expect((node.textContent ?? '').trim()).not.toMatch(/^[01\s]{4,}$/)
    expect(container.textContent).not.toMatch(/em breve|em teste|exemplo|simulaç|demonstraç|testes internos|\d\s?%/i)
  })

  it('sem violações do axe', async () => {
    const { container } = render(<Cerebro />)
    expect(await violations(container)).toEqual([])
  })
})
