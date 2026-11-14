import { render } from '@testing-library/react'
import axe from 'axe-core'
import { describe, expect, it } from 'vitest'
import { Confianca } from './Confianca'
import { TRUST_NOTES } from './notes'

// Confiança (spec v2, 2.6), como sai do servidor: a frase das quatro promessas num painel noite, quatro cartões de
// prova flutuando em volta (desenho) e três notas embaixo. Nenhum dígito da poeira de dados entra no painel.

async function violations(container: HTMLElement): Promise<string[]> {
  const results = await axe.run(container, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  })
  return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(' | ')}`)
}

describe('Confiança', () => {
  it('é a seção #confianca; a frase é o H2, em duas linhas e dois tons sobre a noite', () => {
    const { container } = render(<Confianca />)
    const section = container.querySelector('section') as HTMLElement
    expect(section.id).toBe('confianca')
    expect(section.getAttribute('aria-labelledby')).toBe('confianca-titulo')
    const title = section.querySelector('#confianca-titulo') as HTMLElement
    expect(title.tagName).toBe('H2')
    expect(title.className).toContain('t-statement')
    expect(title.className).toContain('tt--noite')
    expect(Array.from(title.children, (c) => [c.className, c.textContent])).toEqual([
      ['tt-1', 'É uma IA. Pede o seu ok.'],
      ['tt-2', 'Deixa recibo. Seus dados são seus.'],
    ])
    expect(section.querySelectorAll('h2')).toHaveLength(1)
  })

  it('o painel é noite (data-surface) e acompanha o ponteiro só pelo reflexo; o rótulo não se resolve em dígitos', () => {
    const { container } = render(<Confianca />)
    const panel = container.querySelector('[data-trust-panel]') as HTMLElement
    expect(panel.getAttribute('data-surface')).toBe('noite')
    expect(panel.getAttribute('data-enhance')).toBe('tilt')
    expect(panel.getAttribute('data-tilt')).toBe('glare')
    expect(panel.contains(container.querySelector('#confianca-titulo'))).toBe(true)
    expect(panel.querySelector('.t-label')?.textContent).toBe('Confiança')
    // Spec 4.7: nenhum dígito no painel da Confiança.
    expect(panel.querySelector('[data-decode]')).toBeNull()
  })

  it('quatro cartões de prova, todos desenho: o crachá, o pedido de ok, o recibo e os dados', () => {
    const { container } = render(<Confianca />)
    const panel = container.querySelector('[data-trust-panel]') as HTMLElement
    const proofs = Array.from(panel.querySelectorAll('[data-proof]'))
    expect(proofs.map((p) => p.textContent)).toEqual(['Sou a Luvela, uma IA.', 'Marcar este lembrete?MarcarAgora não', 'Lembrete marcadoDesfazer', 'Seus dadosBaixarApagar'])
    for (const proof of proofs) {
      expect(proof.closest('[aria-hidden="true"]')).not.toBeNull()
      expect(proof.hasAttribute('data-reveal')).toBe(true)
    }
    expect(proofs.map((p) => p.getAttribute('data-reveal-delay'))).toEqual(['0', '80', '160', '240'])
    // Nenhum controle de verdade no painel, nenhum cartão desfocado.
    expect(panel.querySelectorAll('a, button, input')).toHaveLength(0)
    expect(panel.querySelector('.lv-card--back, .lv-back')).toBeNull()
    expect(proofs[0].querySelector('.lv-card--luar .lv-icon-tile--anil svg')).not.toBeNull()
    expect(proofs[1].querySelector('[data-object="aprovacao"]')).not.toBeNull()
    expect(proofs[2].querySelector('[data-object="recibo"]')).not.toBeNull()
  })

  it('as três notas embaixo do painel, no presente', () => {
    const { container } = render(<Confianca />)
    const notes = Array.from(container.querySelectorAll('ul > li')).filter((li) => li.querySelector('h3'))
    expect(notes.map((li) => li.querySelector('h3')?.textContent)).toEqual(['Só você dá as ordens.', 'Tudo fica no Histórico.', 'Seus dados, do seu jeito.'])
    expect(notes.map((li) => li.querySelector('p')?.textContent)).toEqual(TRUST_NOTES.map((n) => n.text))
    expect(container.textContent).toContain('Seguimos a LGPD.')
    for (const li of notes) expect(li.closest('[data-trust-panel]')).toBeNull()
  })

  it('sem luz quente, sem símbolo da marca e sem palavra de estado', () => {
    const { container } = render(<Confianca />)
    expect(container.querySelector('[data-light]')).toBeNull()
    expect(container.querySelector('[data-logo]')).toBeNull()
    expect(container.innerHTML).not.toMatch(/#D9481C|#F5A23A/i)
    expect(container.textContent).not.toMatch(/em breve|em teste|exemplo|simulaç|demonstraç|\d\s?%/i)
  })

  it('sem violações do axe', async () => {
    const { container } = render(<Confianca />)
    expect(await violations(container)).toEqual([])
  })
})
