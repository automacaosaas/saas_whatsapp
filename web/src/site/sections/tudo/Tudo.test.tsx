import { render, within } from '@testing-library/react'
import axe from 'axe-core'
import { describe, expect, it } from 'vitest'
import { tokensOf } from '../../brand'
import { NOTA } from '../../data/cenario'
import { Tudo } from './Tudo'
import { NOTA_ALT, TILES, VITRINE } from './tiles'

// "Tudo o que ela faz" (spec v2, 2.4; vitrine desde 13/11), como sai do servidor: seis tarefas numeradas numa lista de
// rolagem lateral, cada uma com um objeto físico do kit (desenho, com uma frase para o leitor de tela) e o interruptor
// Papel / Lida na nota impressa; embaixo, as setas, os planetas e o pausar, que só aparecem com JavaScript.

async function violations(container: HTMLElement): Promise<string[]> {
  const results = await axe.run(container, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  })
  return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(' | ')}`)
}

describe('Tudo o que ela faz', () => {
  it('é a seção #tudo, com o rótulo e o título de dois tons, alinhados à esquerda', () => {
    const { container } = render(<Tudo />)
    const section = container.querySelector('section') as HTMLElement
    expect(section.id).toBe('tudo')
    expect(section.getAttribute('aria-labelledby')).toBe('tudo-titulo')
    const title = section.querySelector('#tudo-titulo') as HTMLElement
    expect(Array.from(title.children, (c) => c.textContent)).toEqual(['Tudo o que ela faz.', 'Seis tarefas a menos para você.'])
    expect(section.querySelector('.lv-head')?.className).not.toContain('lv-head--center')
    expect(section.querySelector('[data-decode]')?.textContent).toBe('O que ela faz')
  })

  it('seis azulejos numerados de 01 a 06, cada um com título, duas linhas e o objeto certo', () => {
    const { container } = render(<Tudo />)
    const tiles = Array.from(container.querySelectorAll('[data-tile]'))
    expect(tiles.map((t) => t.getAttribute('data-tile'))).toEqual(['01', '02', '03', '04', '05', '06'])
    expect(Array.from(container.querySelectorAll('h3'), (h) => h.textContent)).toEqual([
      'Atende seus clientes',
      'Organiza a agenda',
      'Cobra no Pix',
      'Lê as notas fiscais',
      'Lembra e avisa',
      'Cuida da sua vitrine',
    ])
    const object = (n: string) => Array.from(container.querySelectorAll(`[data-tile="${n}"] [data-object]`), (o) => o.getAttribute('data-object'))
    expect(object('01')).toEqual(['balao', 'balao'])
    expect(object('02')).toEqual(['agenda'])
    expect(object('03')).toEqual(['pix'])
    expect(object('04')).toEqual(['nota', 'nota'])
    expect(object('05')).toEqual(['aviso'])
    expect(object('06')).toEqual(['vitrine'])
    // Cada azulejo inclina para o ponteiro (o realce `tilt` do kit).
    for (const tile of tiles) expect(tile.getAttribute('data-enhance')).toBe('tilt')
    const text = container.textContent ?? ''
    for (const tile of TILES) for (const line of tile.lines) expect(text).toContain(line)
    expect(text).toContain('O dinheiro cai direto na sua conta.')
  })

  it('o que os objetos mostram: a IA se identifica, a agenda de sexta, o Pix de R$ 180,00, o aviso e o perfil', () => {
    const { container } = render(<Tudo />)
    const tile = (n: string) => (container.querySelector(`[data-tile="${n}"]`) as HTMLElement).textContent ?? ''
    expect(tile('01')).toContain('Vocês abrem sábado?')
    expect(tile('01')).toContain('Luvela · IA')
    expect(tile('01')).toContain('Abrimos, das 9h às 13h.')
    expect(tile('02')).toMatch(/sex..*13.*9h.*Carlos.*14h.*Marina.*16h30.*livre/)
    expect(tile('03')).toMatch(/Pix.*cobrança.*R\$ 180,00/)
    expect(container.querySelector('[data-tile="03"] [data-qr="generico"]')).not.toBeNull()
    expect(tile('05')).toMatch(/Ligar para o fornecedor.*Você me pediu para lembrar hoje às 9h\..*Feito.*Adiar/)
    expect(tile('06')).toMatch(/Studio Bela.*Aberto agora · fecha às 19h/)
  })

  it('os objetos são desenho (aria-hidden, sem controles); cada azulejo tem a frase do leitor de tela', () => {
    const { container } = render(<Tudo />)
    for (const tile of container.querySelectorAll('[data-tile]')) {
      // Todo texto dentro do azulejo está num objeto escondido do leitor de tela.
      const walker = document.createTreeWalker(tile, NodeFilter.SHOW_TEXT)
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        if (!(node.textContent ?? '').trim()) continue
        expect((node.parentElement as Element).closest('[aria-hidden="true"]'), `${tile.getAttribute('data-tile')}: ${node.textContent}`).not.toBeNull()
      }
      for (const object of tile.querySelectorAll('[data-object]')) expect(object.closest('[aria-hidden="true"]')).not.toBeNull()
      expect(tile.querySelectorAll('a, button, input')).toHaveLength(0)
    }
    const alts = Array.from(container.querySelectorAll('[data-tile-alt]'))
    expect(alts.map((a) => a.getAttribute('data-tile-alt'))).toEqual(['01', '02', '03', '04', '05', '06'])
    for (const alt of alts) {
      expect(alt.className).toContain('sr-only')
      expect((alt.textContent ?? '').length).toBeGreaterThan(20)
      expect(tokensOf(alt.textContent ?? '')).toEqual([])
    }
    expect(alts[2].textContent).toBe('Uma cobrança no Pix de R$ 180,00, com QR code.')
    expect(alts[3].textContent).toBe(NOTA_ALT.papel)
    expect(alts[3].getAttribute('aria-live')).toBe('polite')
  })

  it('a nota (04): as duas faces vêm do servidor, o papel à mostra; o interruptor é um grupo com dois botões e some sem JavaScript', () => {
    const { container } = render(<Tudo />)
    const root = container.querySelector('[data-enhance="nota"]') as HTMLElement
    expect(root.getAttribute('data-nota')).toBe('papel')
    expect(root.querySelector('[data-tile="04"]')).not.toBeNull()
    const paper = root.querySelector('[data-nota-face="papel"]') as HTMLElement
    const read = root.querySelector('[data-nota-face="lida"]') as HTMLElement
    expect(paper.textContent).toContain(NOTA.numero)
    expect(read.textContent).toContain(NOTA.fornecedor)
    expect(read.textContent).toContain(NOTA.valor)
    expect(read.textContent).toContain(NOTA.vence)
    expect(read.textContent).toContain('Lida')
    // A face lida começa invisível (sem JavaScript, só o papel aparece).
    expect(read.className).toContain('invisible')
    expect(paper.className).not.toMatch(/(^| )invisible/)
    const group = root.querySelector('[role="group"]') as HTMLElement
    expect(group.getAttribute('aria-label')).toBe('Nota fiscal')
    expect(group.hasAttribute('data-js-only')).toBe(true)
    const buttons = Array.from(group.querySelectorAll('button'))
    expect(buttons.map((b) => [b.textContent, b.getAttribute('aria-pressed'), b.getAttribute('data-nota-pick'), b.type])).toEqual([
      ['Papel', 'true', 'papel', 'button'],
      ['Lida', 'false', 'lida', 'button'],
    ])
    // Fora da barra da vitrine, os únicos controles são os dois botões do interruptor.
    const outside = Array.from(container.querySelectorAll('a, button, input')).filter((el) => !el.closest('.vt__bar'))
    expect(outside).toHaveLength(2)
  })

  it('a vitrine: uma lista de seis tarefas com rolagem lateral, a primeira no centro, e os controles só com JavaScript', () => {
    const { container } = render(<Tudo />)
    const stage = container.querySelector('[data-enhance="vitrine"]') as HTMLElement
    const list = stage.querySelector('ul[data-vitrine-track]') as HTMLElement
    expect(list.getAttribute('aria-label')).toBe(VITRINE.list)
    // A lista rola para o lado: ela recebe o foco (setas, Home e End).
    expect(list.getAttribute('tabindex')).toBe('0')
    const items = Array.from(list.children)
    expect(items.map((li) => li.tagName)).toEqual(['LI', 'LI', 'LI', 'LI', 'LI', 'LI'])
    // O servidor já escreve a distância de cada tarefa até o centro (a primeira no centro).
    expect(items.map((li) => [(li as HTMLElement).style.getPropertyValue('--d'), (li as HTMLElement).style.getPropertyValue('--a')])).toEqual([
      ['0', '0'],
      ['1', '1'],
      ['2', '2'],
      ['3', '2.5'],
      ['4', '2.5'],
      ['5', '2.5'],
    ])
    expect(items.map((li) => li.hasAttribute('data-current'))).toEqual([true, false, false, false, false, false])
    // A órbita é desenho.
    expect(stage.querySelector('svg.vt__orbit')?.getAttribute('aria-hidden')).toBe('true')

    // A barra: anterior, os seis planetas (o nome é o título; o nome curto à vista está dentro dele), próxima, pausar.
    const bar = stage.querySelector('.vt__bar') as HTMLElement
    expect(bar.hasAttribute('data-js-only')).toBe(true)
    const pager = within(bar).getByRole('group', { name: VITRINE.pager })
    const planets = within(pager).getAllByRole('button')
    expect(planets.map((b) => b.getAttribute('aria-label'))).toEqual(TILES.map((t) => t.title))
    expect(planets.map((b) => b.getAttribute('aria-current'))).toEqual(['true', null, null, null, null, null])
    planets.forEach((b, i) => {
      expect(b.getAttribute('data-vitrine-go')).toBe(String(i))
      const short = b.textContent ?? ''
      expect(short).toBe(TILES[i].short)
      expect(TILES[i].title.toLowerCase()).toContain(short.toLowerCase())
    })
    expect(within(bar).getByRole('button', { name: VITRINE.prev }).getAttribute('data-vitrine-step')).toBe('-1')
    expect(within(bar).getByRole('button', { name: VITRINE.next }).getAttribute('data-vitrine-step')).toBe('1')
    expect(within(bar).getByRole('button', { name: VITRINE.pause }).hasAttribute('data-vitrine-auto')).toBe(true)
    for (const button of bar.querySelectorAll('button')) expect(button.type).toBe('button')
  })

  it('sem luz quente, sem logo de terceiros e sem palavra de estado', () => {
    const { container } = render(<Tudo />)
    expect(container.querySelector('[data-light]')).toBeNull()
    expect(container.innerHTML).not.toMatch(/#D9481C|#F5A23A|simple-icons|#25D366|<img/i)
    expect(container.textContent).not.toMatch(/em breve|em teste|exemplo|simulaç|demonstraç|\d\s?%/i)
  })

  it('sem violações do axe', async () => {
    const { container } = render(<Tudo />)
    expect(await violations(container)).toEqual([])
  })
})
