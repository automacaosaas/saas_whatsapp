import { render } from '@testing-library/react'
import axe from 'axe-core'
import { describe, expect, it } from 'vitest'
import { tokensOf } from '../../brand'
import { Perguntas } from './Perguntas'
import { FAQ, faqItems } from './faq'

// Perguntas (spec v2, 2.8), como sai do servidor, nos dois builds: `<details>` nativos (funciona sem JavaScript), a
// primeira aberta, tudo no presente. Oito no build do app, sete na vitrine.

async function violations(container: HTMLElement): Promise<string[]> {
  const results = await axe.run(container, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  })
  return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(' | ')}`)
}

const QUESTIONS = [
  'A Luvela é uma pessoa?',
  'Preciso entender de tecnologia?',
  'O que ela faz sem perguntar?',
  'Ela atende os meus clientes no WhatsApp?',
  'Ela mexe no meu dinheiro?',
  'Tem aplicativo para o celular?',
  'Meus dados ficam seguros?',
  'Quanto custa?',
]

describe('faqItems', () => {
  it('oito perguntas no app, sete na vitrine (sem a do aplicativo), com o nome e os preços no lugar', () => {
    expect(faqItems('app').map((item) => item.q)).toEqual(QUESTIONS)
    expect(faqItems('vitrine').map((item) => item.q)).toEqual(QUESTIONS.filter((q) => q !== 'Tem aplicativo para o celular?'))
    for (const item of [...faqItems('app'), ...faqItems('vitrine')]) {
      expect(tokensOf(item.q)).toEqual([])
      expect(tokensOf(item.a)).toEqual([])
    }
    expect(faqItems('app').at(-1)?.a).toBe('Você começa grátis. O Pro custa R$ 97 por mês e o Studio, R$ 197.')
    expect(faqItems('app')[3].a).toContain('assistente virtual (IA)')
    expect(FAQ.filter((item) => item.appOnly).map((item) => item.id)).toEqual(['instalar'])
  })

  it('os preços vêm do catálogo', () => {
    const plan = (id: string, name: string, monthlyCents: number) => ({ id, name, monthlyCents, annualCents: monthlyCents * 10, limits: {}, usageVsPrevious: null })
    const items = faqItems('app', { annualMonthsFree: 2, founderMonths: 12, plans: [plan('free', 'Grátis', 0), plan('pro', 'Pro', 12900), plan('studio', 'Studio', 24900)] })
    expect(items.at(-1)?.a).toBe('Você começa grátis. O Pro custa R$ 129 por mês e o Studio, R$ 249.')
  })

  it('tudo no presente: nenhum "em breve", "ainda não" ou "chega"', () => {
    const all = faqItems('app')
      .map((item) => `${item.q} ${item.a}`)
      .join(' ')
    expect(all).not.toMatch(/em breve|ainda não|em teste|chega em|vai ser|exemplo|simulaç|demonstraç|\d\s?%/i)
    expect(all).toContain('O pagamento cai direto na sua conta.')
  })
})

describe.each(['app', 'vitrine'] as const)('Perguntas (%s)', (mode) => {
  const expected = mode === 'app' ? QUESTIONS : QUESTIONS.filter((q) => q !== 'Tem aplicativo para o celular?')

  it('é a seção #perguntas, com o rótulo e o título de dois tons', () => {
    const { container } = render(<Perguntas mode={mode} />)
    const section = container.querySelector('section') as HTMLElement
    expect(section.id).toBe('perguntas')
    expect(section.getAttribute('aria-labelledby')).toBe('perguntas-titulo')
    const title = section.querySelector('#perguntas-titulo') as HTMLElement
    expect(Array.from(title.children, (c) => c.textContent)).toEqual(['Ficou alguma dúvida?', 'A gente responde.'])
    expect(section.querySelector('[data-decode]')?.textContent).toBe('Perguntas')
  })

  it(`${mode === 'app' ? 'oito' : 'sete'} <details> nativos do mesmo grupo, só o primeiro aberto, cada pergunta num título`, () => {
    const { container } = render(<Perguntas mode={mode} />)
    const list = container.querySelector('[data-enhance="faq"]') as HTMLElement
    const rows = Array.from(list.querySelectorAll('details'))
    expect(rows).toHaveLength(expected.length)
    expect(rows.map((d) => d.querySelector('summary h3')?.textContent)).toEqual(expected)
    expect(rows.map((d) => d.open)).toEqual(expected.map((_, i) => i === 0))
    for (const row of rows) {
      expect(row.getAttribute('name')).toBe('faq')
      expect(row.querySelector('summary')).not.toBeNull()
      expect((row.querySelector('summary ~ p')?.textContent ?? '').length).toBeGreaterThan(30)
      // O "+" é desenho.
      expect(row.querySelector('summary > span')?.getAttribute('aria-hidden')).toBe('true')
    }
    // Nada depende de script: nenhum botão, nenhum link.
    expect(container.querySelectorAll('button, a')).toHaveLength(0)
  })

  it(mode === 'app' ? 'app: a âncora #instalar é a pergunta do aplicativo' : 'vitrine: sem a pergunta do aplicativo e sem a âncora', () => {
    const { container } = render(<Perguntas mode={mode} />)
    const target = container.querySelector('#instalar')
    if (mode === 'app') {
      expect(target?.tagName).toBe('DETAILS')
      expect(target?.textContent).toContain('Tem aplicativo para o celular?')
      expect(target?.textContent).toContain('“Instalar app”')
    } else {
      expect(target).toBeNull()
      expect(container.textContent).not.toMatch(/Instalar app|aplicativo/)
    }
  })

  it('sem luz quente e sem palavra de estado', () => {
    const { container } = render(<Perguntas mode={mode} />)
    expect(container.querySelector('[data-light]')).toBeNull()
    expect(container.textContent).not.toMatch(/em breve|em teste|exemplo|simulaç|demonstraç|\bMira\b|\d\s?%/i)
  })

  it('sem violações do axe', async () => {
    const { container } = render(<Perguntas mode={mode} />)
    expect(await violations(container)).toEqual([])
  })
})
