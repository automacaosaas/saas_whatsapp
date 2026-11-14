import { render } from '@testing-library/react'
import axe from 'axe-core'
import { describe, expect, it } from 'vitest'
import { HANDOFF_MAX_CHARS } from '../../handoff'
import { Comecar } from './Comecar'
import { CHAT_COPY, HELLO, PLACEHOLDER, SUGGESTIONS } from './copy'

/**
 * As medidas do envelope (spec v2, 2.9), em px: celular (abaixo de 768 px) e o resto. A aba ocupa 52% da altura e o V
 * do bolso desce até 46%; a aba gira de `--p` 0 a 0,45 e o cartão sobe de 0,3 a 1, de 18% a −58% da altura dele. O
 * teste confere que as classes de comecar/Envelope.tsx escrevem estes números (o Tailwind precisa delas por extenso).
 */
const ENVELOPE = {
  sm: { box: [300, 330], body: [300, 206], card: [260, 172], face: 72 },
  md: { box: [440, 460], body: [440, 300], card: [380, 250], face: 96 },
  flap: 52,
  pocketV: 46,
  flapEnd: 0.45,
  cardStart: 0.3,
  cardFrom: 18,
  cardTo: -58,
} as const

// Começar (spec v2, 2.9), como sai do servidor, nos dois builds: o envelope aberto com o cartão e o rosto da Luvela
// (que se apresenta como uma IA), e a ação que fecha a página. App: a caixa do primeiro pedido. Vitrine: só o estado.

async function violations(container: HTMLElement): Promise<string[]> {
  const results = await axe.run(container, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  })
  return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(' | ')}`)
}

describe.each(['app', 'vitrine'] as const)('Começar (%s): o envelope', (mode) => {
  it('é a seção #comecar; o envelope é desenho, aberto no HTML do servidor, e abre com a rolagem', () => {
    const { container } = render(<Comecar mode={mode} />)
    const section = container.querySelector('section') as HTMLElement
    expect(section.id).toBe('comecar')
    expect(section.getAttribute('aria-labelledby')).toBe('comecar-titulo')
    const envelope = section.querySelector('[data-envelope]') as HTMLElement
    // O corpo do envelope é quem acompanha a rolagem; a caixa em volta reserva o espaço do cartão e esconde tudo do leitor de tela.
    const box = envelope.closest('[data-envelope-box]') as HTMLElement
    expect(box.getAttribute('aria-hidden')).toBe('true')
    expect(envelope.getAttribute('data-scrub')).toBe('open')
    expect(envelope.getAttribute('data-enhance')).toBe('scrub face')
    // O valor de descanso: aberto, com o cartão para fora (sem JavaScript e com menos movimento, é o que fica).
    expect(envelope.style.getPropertyValue('--p')).toBe('1')
    // Nada dentro dele recebe foco.
    expect(box.querySelectorAll('a, button, input, textarea, [tabindex]')).toHaveLength(0)
    // O envelope vem antes do título.
    expect(box.compareDocumentPosition(section.querySelector('#comecar-titulo') as HTMLElement) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('o cartão papel traz o rosto de pontos em repouso, com a luz acesa, e a frase em que ela diz que é uma IA', () => {
    const { container } = render(<Comecar mode={mode} />)
    const card = container.querySelector('[data-envelope-card]') as HTMLElement
    expect(card.className).toContain('lv-card--papel')
    expect(card.className).toContain('lv-card--t2')
    expect(card.className).toContain('lv-card--e3')
    const face = card.querySelector('svg[data-robot]') as SVGElement
    expect(face.getAttribute('data-variant')).toBe('dots')
    expect(face.getAttribute('data-state')).toBe('idle')
    expect(face.hasAttribute('data-lit')).toBe(false)
    expect(face.querySelector('[data-part="tip"]')?.getAttribute('fill')).toBe('#D9481C')
    expect(card.textContent).toBe(HELLO)
    expect(HELLO).toBe('Oi! Eu sou a Luvela, uma IA.')
    // A mesma frase em texto de verdade, fora do desenho.
    const spoken = Array.from(container.querySelectorAll('p.sr-only')).find((p) => p.textContent === HELLO) as HTMLElement
    expect(spoken.closest('[aria-hidden="true"]')).toBeNull()
  })

  it('uma luz só: a ponta da antena (a âncora fica em cima dela)', () => {
    const { container } = render(<Comecar mode={mode} />)
    const lights = Array.from(container.querySelectorAll<HTMLElement>('[data-light]'))
    expect(lights.map((l) => l.getAttribute('data-light'))).toEqual(['comecar'])
    const tip = container.querySelector('[data-part="tip"]') as SVGElement
    expect(parseFloat(lights[0].style.left)).toBeCloseTo((Number(tip.getAttribute('cx')) / 120) * 100, 3)
    expect(parseFloat(lights[0].style.top)).toBeCloseTo((Number(tip.getAttribute('cy')) / 120) * 100, 3)
    expect(container.innerHTML).not.toMatch(/#F5A23A/i)
  })

  it('as duas faces da aba e o bolso em V; as classes escrevem as medidas de measures.ts', () => {
    const { container } = render(<Comecar mode={mode} />)
    const envelope = container.querySelector('[data-envelope]') as HTMLElement
    expect(Array.from(envelope.querySelectorAll('[data-envelope-flap]'), (f) => f.getAttribute('data-envelope-flap'))).toEqual(['aberta', 'fechada'])
    // A aba fechada leva o símbolo em luar, uma cor só.
    expect(envelope.querySelector('[data-envelope-flap="fechada"] [data-logo="symbol-small"]')?.getAttribute('fill')).toBe('#F6EDD8')
    const html = (envelope.closest('[data-envelope-box]') as HTMLElement).outerHTML
    const { sm, md } = ENVELOPE
    for (const cls of [`w-[${sm.box[0]}px]`, `h-[${sm.box[1]}px]`, `md:w-[${md.box[0]}px]`, `md:h-[${md.box[1]}px]`, `h-[${sm.body[1]}px]`, `md:h-[${md.body[1]}px]`]) {
      expect(html, cls).toContain(cls)
    }
    for (const cls of [`w-[${sm.card[0]}px]`, `h-[${sm.card[1]}px]`, `md:w-[${md.card[0]}px]`, `md:h-[${md.card[1]}px]`, `h-[${sm.face}px]`, `w-[${sm.face}px]`]) {
      expect(html, cls).toContain(cls)
    }
    expect(html).toContain(`h-[${ENVELOPE.flap}%]`)
    expect(html).toContain(`50%_${ENVELOPE.pocketV}%`)
    // O movimento só usa transform, lendo `--p`.
    expect(html).toContain(`calc(var(--p)/${String(ENVELOPE.flapEnd).replace(/^0/, '')})`)
    expect(html).toContain(`translateY(calc(${ENVELOPE.cardFrom}%_-_var(--u)*${ENVELOPE.cardFrom - ENVELOPE.cardTo}%))`)
  })
})

describe('Começar (app): a caixa do primeiro pedido', () => {
  it('o título, a caixa sem `name` (o texto nunca vai na URL), a dica e o botão de enviar', () => {
    const { container } = render(<Comecar mode="app" />)
    const section = container.querySelector('section') as HTMLElement
    expect(section.getAttribute('data-enhance')).toBe('reveal chat')
    expect(section.querySelector('#comecar-titulo')?.textContent).toBe('Por onde começamos?')
    const form = section.querySelector('form[data-chat]') as HTMLFormElement
    expect(form.hasAttribute('action')).toBe(false)
    expect(form.hasAttribute('method')).toBe(false)
    const box = form.querySelector('textarea') as HTMLTextAreaElement
    expect(box.hasAttribute('name')).toBe(false)
    expect(box.placeholder).toBe(PLACEHOLDER)
    expect(box.maxLength).toBe(HANDOFF_MAX_CHARS)
    expect((form.querySelector(`label[for="${box.id}"]`) as HTMLElement).textContent).toBe('O que você precisa?')
    expect(box.getAttribute('aria-describedby')).toBe('comecar-privacidade')
    expect(form.querySelector('#comecar-privacidade')?.textContent).toBe(CHAT_COPY.privacy)
    const send = form.querySelector('[data-chat-send]') as HTMLButtonElement
    expect(send.type).toBe('submit')
    expect(send.getAttribute('aria-label')).toBe('Continuar para criar a conta')
    expect(send.getAttribute('formaction')).toBe('/criar-conta')
    expect(send.className).toMatch(/h-11 w-11/)
  })

  it('três sugestões num grupo, o botão "Criar conta grátis", o link "Entrar" e o aviso de que o texto vai junto', () => {
    const { container } = render(<Comecar mode="app" />)
    const group = container.querySelector('[role="group"]') as HTMLElement
    expect(group.getAttribute('aria-label')).toBe('Sugestões')
    const suggestions = Array.from(group.querySelectorAll('button'))
    expect(suggestions.map((b) => [b.textContent, b.getAttribute('data-chat-suggestion'), b.type])).toEqual(SUGGESTIONS.map((s) => [s.label, s.text, 'button']))
    expect(suggestions).toHaveLength(3)
    const links = Array.from(container.querySelectorAll('a'))
    expect(links.map((a) => [a.getAttribute('href'), a.textContent, a.getAttribute('data-handoff')])).toEqual([
      ['/criar-conta', 'Criar conta grátis', 'criar-conta'],
      ['/entrar', 'Entrar', 'entrar'],
    ])
    const carries = container.querySelector('[data-chat-carries]') as HTMLElement
    expect(carries.textContent).toBe('Seu texto vai junto.')
    // Reserva o espaço e só aparece com texto (por `visibility`, sem empurrar nada).
    expect(carries.className).toContain('invisible')
    expect(carries.hidden).toBe(false)
    expect(container.querySelector('[data-chat-status]')?.getAttribute('role')).toBe('status')
  })

  it('sem violações do axe', async () => {
    const { container } = render(<Comecar mode="app" />)
    expect(await violations(container)).toEqual([])
  })
})

describe('Começar (vitrine): só o estado', () => {
  it('o título, a pílula "Abre em breve" (nem link nem botão) e o link para as cenas', () => {
    const { container } = render(<Comecar mode="vitrine" />)
    const section = container.querySelector('section') as HTMLElement
    expect(section.getAttribute('data-enhance')).toBe('reveal')
    expect(section.querySelector('#comecar-titulo')?.textContent).toBe('Pode deixar, eu fico de olho.')
    const status = section.querySelector('[data-status]') as HTMLElement
    expect(status.textContent).toBe('Abre em breve')
    expect(status.tagName).toBe('SPAN')
    expect(status.closest('a, button')).toBeNull()
    const links = Array.from(section.querySelectorAll('a'))
    expect(links.map((a) => [a.getAttribute('href'), a.textContent])).toEqual([['#acao', 'Ver a Luvela em ação']])
  })

  it('sem caixa, sem sugestões, sem nota, sem link de conta, sem nada que guarde texto', () => {
    const { container } = render(<Comecar mode="vitrine" />)
    expect(container.querySelectorAll('form, textarea, input, button')).toHaveLength(0)
    expect(container.innerHTML).not.toMatch(/\/entrar|\/criar-conta|data-handoff|data-chat/)
    expect(container.textContent).not.toMatch(/Entrar|Criar conta|navegador|Sugest/)
  })

  it('sem violações do axe', async () => {
    const { container } = render(<Comecar mode="vitrine" />)
    expect(await violations(container)).toEqual([])
  })
})
