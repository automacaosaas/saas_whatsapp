import { render } from '@testing-library/react'
import axe from 'axe-core'
import { describe, expect, it } from 'vitest'
import { Planos } from './Planos'
import { START_LINE, USAGE_NOTE, planCards, plansSub } from './cards'

// Planos (spec v2, 2.7), como sai do servidor, nos dois builds: três cartões sem botão, o uso do mês em palavras e uma
// ação só embaixo dos três (só no build do app).

async function violations(container: HTMLElement): Promise<string[]> {
  const results = await axe.run(container, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  })
  return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(' | ')}`)
}

describe.each(['app', 'vitrine'] as const)('Planos (%s)', (mode) => {
  it('é a seção #planos, com o rótulo, o título de dois tons e o subtítulo do catálogo', () => {
    const { container } = render(<Planos mode={mode} />)
    const section = container.querySelector('section') as HTMLElement
    expect(section.id).toBe('planos')
    expect(section.getAttribute('aria-labelledby')).toBe('planos-titulo')
    const title = section.querySelector('#planos-titulo') as HTMLElement
    expect(Array.from(title.children, (c) => c.textContent)).toEqual(['Comece grátis.', 'Cresça quando quiser.'])
    expect(section.textContent).toContain(plansSub())
    expect(section.querySelector('[data-decode]')?.textContent).toBe('Planos')
  })

  it('três cartões físicos numa lista, com nome, preço, frase e itens; nenhum botão ou link dentro deles', () => {
    const { container } = render(<Planos mode={mode} />)
    const cards = Array.from(container.querySelectorAll('[data-plan]'))
    expect(cards.map((c) => c.getAttribute('data-plan'))).toEqual(['free', 'pro', 'studio'])
    const copy = planCards()
    cards.forEach((card, index) => {
      expect(card.tagName).toBe('LI')
      expect(card.className).toContain('lv-card--branco')
      expect(card.className).toContain('lv-card--t2')
      expect(card.className).toContain('lv-card--lg')
      expect(card.querySelector('h3')?.textContent).toBe(copy[index].name)
      expect(card.querySelector('.t-price')?.textContent).toBe(copy[index].price)
      expect(card.textContent).toContain(copy[index].phrase)
      expect(Array.from(card.querySelectorAll('ul > li'), (li) => li.textContent)).toEqual(copy[index].features)
      for (const item of card.querySelectorAll('ul > li')) expect(item.querySelector('svg[aria-hidden="true"]')).not.toBeNull()
      expect(card.querySelectorAll('a, button')).toHaveLength(0)
    })
    expect(cards[0].textContent).not.toContain('/mês')
    expect(cards[1].textContent).toContain('R$ 97/mês')
    expect(cards[1].textContent).toContain('ou R$ 970 por ano (2 meses grátis)')
    expect(cards[2].textContent).toContain('R$ 197/mês')
    expect(cards[2].textContent).toContain('Quase o dobro do uso do Pro')
  })

  it('a nota do uso do mês; nenhuma contagem de pedidos ou atendimentos, nenhuma porcentagem, nenhum estado', () => {
    const { container } = render(<Planos mode={mode} />)
    const text = container.textContent ?? ''
    expect(text).toContain(USAGE_NOTE)
    expect(text).not.toMatch(/pedidos|atendimentos por mês|\d\s?%/i)
    expect(text).not.toMatch(/em breve|em teste|exemplo|assinatura em|\bMira\b/i)
    expect(container.querySelector('[data-light]')).toBeNull()
    expect(container.innerHTML).not.toMatch(/#D9481C|#F5A23A|stroke-dasharray/i)
  })

  if (mode === 'app') {
    it('app: uma ação só, embaixo dos três cartões, e a linha de quem começa no Grátis', () => {
      const { container } = render(<Planos mode="app" />)
      const links = Array.from(container.querySelectorAll('a'))
      expect(links.map((a) => [a.getAttribute('href'), a.textContent, a.getAttribute('data-handoff')])).toEqual([['/criar-conta', 'Criar conta grátis', 'criar-conta']])
      const action = container.querySelector('[data-plans-action]') as HTMLElement
      expect(action.querySelector('[data-cta="planos"]')).not.toBeNull()
      expect(action.textContent).toContain(START_LINE)
      expect(container.querySelectorAll('button')).toHaveLength(0)
      // A ação vem depois dos cartões.
      const lastCard = container.querySelector('[data-plan="studio"]') as HTMLElement
      expect(lastCard.compareDocumentPosition(action) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    })
  } else {
    it('vitrine: nenhuma ação, nenhum link de conta, nenhuma linha sobre começar', () => {
      const { container } = render(<Planos mode="vitrine" />)
      expect(container.querySelectorAll('a, button')).toHaveLength(0)
      expect(container.querySelector('[data-plans-action]')).toBeNull()
      expect(container.innerHTML).not.toMatch(/\/entrar|\/criar-conta|data-handoff/)
      expect(container.textContent).not.toMatch(/Criar conta|Entrar|Abre em breve/)
      expect(container.textContent).not.toContain(START_LINE)
    })
  }

  it('sem violações do axe', async () => {
    const { container } = render(<Planos mode={mode} />)
    expect(await violations(container)).toEqual([])
  })
})
