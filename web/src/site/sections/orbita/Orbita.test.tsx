import { render } from '@testing-library/react'
import axe from 'axe-core'
import { describe, expect, it } from 'vitest'
import { ICON_NAMES } from '../../ui/Icon'
import { SYMBOL } from '../../ui/brandSvg'
import { Orbita } from './Orbita'
import { ORBIT_PILLS } from './pills'

// "Na órbita da sua empresa", como sai do servidor: o título, e embaixo o palco com o planeta da Luvela e as onze
// pílulas em duas órbitas pontilhadas. Só nomes (nenhum link; o único botão é o de pausar, escondido sem script),
// nenhum logo de terceiros, nenhuma luz.

async function violations(container: HTMLElement): Promise<string[]> {
  const results = await axe.run(container, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  })
  return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(' | ')}`)
}

const NAMES = ['WhatsApp', 'Agenda', 'Pix', 'Notas fiscais', 'Contas a pagar', 'Lembretes', 'Avisos', 'Áudios', 'Seu site', 'Google', 'Instagram']

describe('Na órbita da sua empresa', () => {
  it('é a seção #orbita, com o rótulo, o título de dois tons e a linha de apoio; o realce é reveal + orbita', () => {
    const { container } = render(<Orbita />)
    const section = container.querySelector('section') as HTMLElement
    expect(section.id).toBe('orbita')
    expect(section.getAttribute('aria-labelledby')).toBe('orbita-titulo')
    expect(section.getAttribute('data-enhance')).toBe('reveal orbita')
    const title = section.querySelector('#orbita-titulo') as HTMLElement
    expect(title.tagName).toBe('H2')
    expect(Array.from(title.children, (c) => c.textContent)).toEqual(['Na órbita da sua empresa.', 'Tudo o que gira no seu dia.'])
    expect(section.querySelector('[data-decode]')?.textContent).toBe('O dia a dia')
    expect(section.textContent).toContain('Clientes, horários, cobranças, notas: a Luvela acompanha cada coisa e te chama quando precisa.')
    // O símbolo que ficava em cima do rótulo virou o planeta do palco; o campo de elipses atrás do título saiu.
    expect(section.querySelector('[data-logo]')).toBeNull()
    expect(section.querySelector('[data-orbit-field]')).toBeNull()
  })

  it('onze pílulas, na ordem, numa lista de verdade, cada uma com o nome escrito e um ícone genérico, sempre de pé', () => {
    const { container } = render(<Orbita />)
    const list = container.querySelector('[data-orbit-stage] ul[data-orbit-pills]') as HTMLElement
    const items = Array.from(list.querySelectorAll(':scope > li'))
    expect(items.map((li) => li.textContent)).toEqual(NAMES)
    expect(ORBIT_PILLS.map((p) => p.name)).toEqual(NAMES)
    for (const pill of ORBIT_PILLS) expect(ICON_NAMES).toContain(pill.icon)
    for (const li of items) {
      expect(li.querySelectorAll('svg[aria-hidden="true"]')).toHaveLength(1)
      const pill = li.querySelector('.lv-pill--branco') as HTMLElement
      expect(pill.tagName).toBe('SPAN')
      // Nada de adesivo girado: o texto fica sempre na horizontal.
      expect(pill.classList.contains('lv-rot')).toBe(false)
    }
    expect(container.querySelectorAll('a, input')).toHaveLength(0)
    expect(container.innerHTML).not.toMatch(/simple-icons|#25D366|<img/i)
  })

  it('cada pílula leva a órbita, o lugar e a ordem: 5 dentro (os nomes curtos), 6 fora, lugares espaçados por igual', () => {
    const { container } = render(<Orbita />)
    const items = Array.from(container.querySelectorAll<HTMLElement>('[data-orbit-pills] > li'))
    expect(items.map((li) => li.dataset.ring)).toEqual(ORBIT_PILLS.map((p) => p.ring))
    // O lugar vai em voltas (0,25 = frente), para o atraso das animações sair dele.
    expect(items.map((li) => Number(li.style.getPropertyValue('--s')))).toEqual(ORBIT_PILLS.map((p) => +(p.slot / 360).toFixed(4)))
    // Dentro de cada <li>: o passo no eixo x, o passo no eixo y (com a escala e a tinta) e a pílula.
    for (const li of items) expect(li.querySelector(':scope > .orb__x > .orb__y > .lv-pill')).not.toBeNull()
    expect(items.map((li) => li.style.getPropertyValue('--i'))).toEqual(NAMES.map((_, i) => String(i)))
    const ring = (r: 'in' | 'out') => ORBIT_PILLS.filter((p) => p.ring === r)
    expect(ring('in').map((p) => p.name)).toEqual(['Agenda', 'Pix', 'Avisos', 'Áudios', 'Google'])
    expect(ring('out')).toHaveLength(6)
    // O WhatsApp abre a frente da órbita de fora; em cada órbita, os lugares andam na ordem da lista e por igual.
    expect(ORBIT_PILLS[0]).toMatchObject({ name: 'WhatsApp', ring: 'out', slot: 90 })
    for (const [r, step] of [['in', 72], ['out', 60]] as const) {
      const slots = ring(r).map((p) => p.slot)
      for (let i = 1; i < slots.length; i++) expect((slots[i] - slots[i - 1] + 360) % 360).toBe(step)
    }
  })

  it('o palco: as órbitas pontilhadas (atrás e na frente do planeta) e o planeta são decoração, em noite e luar', () => {
    const { container } = render(<Orbita />)
    const stage = container.querySelector('[data-orbit-stage]') as HTMLElement
    const rings = Array.from(stage.querySelectorAll<SVGElement>('svg[data-orbit-rings]'))
    expect(rings.map((svg) => svg.getAttribute('data-orbit-rings'))).toEqual(['back', 'front'])
    for (const svg of rings) {
      expect(svg.getAttribute('aria-hidden')).toBe('true')
      expect(Array.from(svg.querySelectorAll('ellipse'), (e) => e.getAttribute('class'))).toEqual(['orb__ring orb__ring--in', 'orb__ring orb__ring--out'])
    }
    // Camadas fixas, na ordem do HTML: arco de trás, planeta, arco da frente, pílulas, metade de cima do planeta.
    const order = Array.from(stage.children, (el) => el.getAttribute('data-orbit-rings') ?? (el.classList.contains('orb__planet--top') ? 'top' : el.hasAttribute('data-orbit-planet') ? 'planet' : el.tagName.toLowerCase()))
    expect(order).toEqual(['back', 'planet', 'front', 'ul', 'top', 'button'])
    // A metade de cima é a mesma figura (um <use>), não um segundo desenho.
    const top = stage.querySelector('.orb__planet--top') as HTMLElement
    expect(top.getAttribute('aria-hidden')).toBe('true')
    expect(top.querySelector('use')?.getAttribute('href')).toBe('#orbita-planeta')
    expect(top.querySelectorAll('path, circle')).toHaveLength(0)
    const planet = stage.querySelector('[data-orbit-planet]') as HTMLElement
    expect(planet.getAttribute('aria-hidden')).toBe('true')
    expect(planet.querySelector('circle')?.getAttribute('fill')).toBe('#0B1530')
    const crescent = planet.querySelector('path') as SVGPathElement
    expect(crescent.getAttribute('d')).toBe(SYMBOL.paths[0])
    expect(crescent.getAttribute('fill')).toBe('#F6EDD8')
  })

  it('o botão de pausar: pequeno, com nome, `aria-pressed`, escondido até o script ligar o giro', () => {
    const { container } = render(<Orbita />)
    const buttons = container.querySelectorAll('button')
    expect(buttons).toHaveLength(1)
    const button = buttons[0]
    expect(button.getAttribute('type')).toBe('button')
    expect(button.hasAttribute('data-orbit-toggle')).toBe(true)
    expect(button.getAttribute('aria-label')).toBe('Pausar a órbita')
    expect(button.getAttribute('aria-pressed')).toBe('false')
    expect(button.hidden).toBe(true)
    // É o mesmo botão de pausar da vitrine: o ícone é do CSS (um `<span>` vazio), sem SVG.
    expect(button.className).toBe('vt__btn vt__btn--auto orb__toggle')
    expect(button.innerHTML).toBe('<span></span>')
  })

  it('sem luz quente e sem palavra de estado', () => {
    const { container } = render(<Orbita />)
    expect(container.querySelector('[data-light]')).toBeNull()
    expect(container.innerHTML).not.toMatch(/#D9481C|#F5A23A/i)
    expect(container.textContent).not.toMatch(/em breve|em teste|exemplo|simulaç|demonstraç|\d\s?%/i)
  })

  it('sem violações do axe', async () => {
    const { container } = render(<Orbita />)
    expect(await violations(container)).toEqual([])
  })
})
