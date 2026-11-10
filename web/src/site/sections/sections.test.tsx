import { render } from '@testing-library/react'
import axe from 'axe-core'
import type { ComponentType } from 'react'
import { renderToString } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { BRAND, fill } from '../brand'
import { SECTIONS } from '../data/sections'
import { IslandHtmlContext, islandPrefix } from '../islands'
import { Chapters } from '../mock/Chapters'
import { S6Confianca } from '../mock/S6Confianca'
import { Comecar } from './Comecar'
import { ComoFunciona } from './ComoFunciona'
import { Conexoes } from './Conexoes'
import { Confianca } from './Confianca'
import { Footer } from './Footer'
import { Numeros } from './Numeros'
import { ParaQuem } from './ParaQuem'
import { Perguntas } from './Perguntas'
import { Planos } from './Planos'
import { PorQue } from './PorQue'
import { footerColumns } from './footer/links'
import { SOON_MARK_FILL } from './conexoes/NexoDiagram'
import { SOON_NODES } from './conexoes/nodes'

// As seções depois do herói (docs/MIRA_SITE.md, seção 4), como saem do servidor: estrutura acessível (um H2 por seção,
// rótulos, listas, nomes), só o que é verdade hoje ("em breve" onde ainda não funciona, números do plans.json e do
// metrics.json) e nada que dependa de script para funcionar.

/** O HTML das ilhas, como o entry-server faz (cada uma com o próprio prefixo de ids). */
const ISLANDS = {
  comoFunciona: renderToString(<Chapters />, { identifierPrefix: islandPrefix('comoFunciona') }),
  confianca: renderToString(<S6Confianca />, { identifierPrefix: islandPrefix('confianca') }),
}

const ORDERED: readonly [string, ComponentType][] = [
  ['por-que', PorQue],
  ['para-quem', ParaQuem],
  ['como-funciona', ComoFunciona],
  ['numeros', Numeros],
  ['conexoes', Conexoes],
  ['confianca', Confianca],
  ['planos', Planos],
  ['perguntas', Perguntas],
  ['comecar', Comecar],
]

function Page() {
  return (
    <IslandHtmlContext.Provider value={ISLANDS}>
      <main>
        {ORDERED.map(([id, Section]) => (
          <Section key={id} />
        ))}
      </main>
      <Footer />
    </IslandHtmlContext.Provider>
  )
}

/** A página das seções como o servidor manda (sem hidratar). */
function serverPage(): HTMLElement {
  const root = document.createElement('div')
  root.innerHTML = renderToString(<Page />)
  return root
}

const text = (el: Element | null | undefined) => (el?.textContent ?? '').replace(/\s+/g, ' ').trim()

describe('a estrutura de cada seção', () => {
  const page = serverPage()

  it('as nove seções na ordem do mapa, cada uma com o H2 que dá o nome dela', () => {
    const sections = Array.from(page.querySelectorAll('main > section'))
    expect(sections.map((s) => s.id)).toEqual(SECTIONS.map((s) => s.id))
    for (const section of sections) {
      const h2 = section.querySelectorAll('h2')
      expect(h2, section.id).toHaveLength(1)
      expect(section.getAttribute('aria-labelledby')).toBe(h2[0].id)
      expect(h2[0].id).toBe(`${section.id}-titulo`)
    }
    expect(page.querySelector('#por-que-titulo')).toHaveClass('sr-only')
  })

  it('o rótulo "01 · Por quê" com o porto do fio (decoração) em cada seção', () => {
    for (const s of SECTIONS) {
      const port = page.querySelector(`[data-port="${s.id}"]`)
      expect(port, s.id).toHaveAttribute('aria-hidden', 'true')
      expect(text(port?.parentElement)).toBe(`${s.n} · ${s.label}`)
    }
  })

  it('nenhum marcador de nome sobra no texto e o nome sai de BRAND', () => {
    expect(page.innerHTML).not.toMatch(/\{(a nome|A nome|nome|ela|Ela|dela|à nome|da nome)\}/)
    expect(text(page)).toContain(fill('{A nome} é uma IA e pode errar.'))
  })

  it('nada inventado: sem porcentagem, estrelas, depoimentos ou "empresas confiam"', () => {
    const all = text(page)
    expect(all).not.toMatch(/%|★|estrelas|depoimento|confiam em|clientes satisfeitos|vezes mais rápid/i)
  })

  it('todo link e botão de verdade tem 44 px de altura (ou mais)', () => {
    const controls = Array.from(page.querySelectorAll('a, button, summary'))
    expect(controls.length).toBeGreaterThan(20)
    for (const el of controls) {
      expect(el.className, el.outerHTML.slice(0, 120)).toMatch(/\b(min-h-11|min-h-12|min-h-14|h-11|h-12)\b/)
    }
  })
})

describe('01 a 04', () => {
  const page = serverPage()

  it('01: o manifesto e o gráfico (desenho com legenda honesta)', () => {
    const section = page.querySelector('#por-que') as HTMLElement
    expect(text(section)).toContain('Tocar uma pequena empresa é lembrar de mil coisas')
    expect(section.querySelector('figure')).toHaveAttribute('aria-hidden', 'true')
    expect(text(section.querySelector('figure'))).toContain('Ilustração, sem escala.')
  })

  it('02: três exemplos com pessoas desenhadas e a nota de que são fictícias', () => {
    const section = page.querySelector('#para-quem') as HTMLElement
    expect(Array.from(section.querySelectorAll('h3')).map(text)).toEqual(['Carla', 'Antônio', 'Rafa'])
    expect(section.querySelectorAll('[data-avatar]')).toHaveLength(3)
    section.querySelectorAll('[data-avatar]').forEach((a) => expect(a).toHaveAttribute('alt', ''))
    expect(text(section)).toContain('Pessoas e empresas fictícias. Os recibos seguem o formato do app.')
    expect(text(section)).toContain('Carla (exemplo):')
  })

  it('03: os três passos e a ilha dos capítulos já pronta no HTML', () => {
    const section = page.querySelector('#como-funciona') as HTMLElement
    expect(Array.from(section.querySelectorAll('ol[aria-label="Três passos"] h3')).map(text)).toEqual([
      'Conte',
      fill('{Ela} organiza'),
      'Você confere',
    ])
    const island = section.querySelector('[data-island="comoFunciona"]') as HTMLElement
    expect(island.querySelectorAll('figure')).toHaveLength(5)
    expect(island.querySelectorAll('h3')).toHaveLength(5)
  })

  it('04: os números do metrics.json com a nota de rodapé, e o "Como medimos" nativo', () => {
    const section = page.querySelector('#numeros') as HTMLElement
    expect(section.querySelector('#numero-resposta')).not.toBeNull()
    expect(section.querySelector('#numero-audio')).not.toBeNull()
    expect(section.querySelector('#numero-nota-xml')).not.toBeNull()
    expect(text(section)).toContain('Teste interno · 9 nov 2026 · plano Studio · 1 medição')
    expect(text(section.querySelector('#numero-resposta'))).toContain('cerca de 7 segundos')
    const details = section.querySelector('details') as HTMLDetailsElement
    expect(text(details.querySelector('summary'))).toContain('Como medimos')
    expect(details.open).toBe(false)
  })
})

describe('05 · Conexões', () => {
  const page = serverPage()
  const section = page.querySelector('#conexoes') as HTMLElement

  it('duas listas: o que está pronto e o que vem em breve (títulos para o leitor de tela)', () => {
    const titles = Array.from(section.querySelectorAll('h3')).map(text)
    expect(titles).toEqual(['Pronto hoje', 'Em breve'])
    expect(section.querySelectorAll('[data-nexo-node]')).toHaveLength(6)
    expect(section.querySelectorAll('[data-nexo-soon]')).toHaveLength(3)
    for (const li of section.querySelectorAll('[data-nexo-node]')) expect(text(li)).toMatch(/Pronto$/)
    for (const li of section.querySelectorAll('[data-nexo-soon]')) expect(text(li)).toMatch(/Em breve$/)
    expect(text(section)).toContain('Em breve quer dizer: ainda não funciona hoje.')
  })

  it('WhatsApp, Pix e Google Maps só como "em breve", com a marca oficial em cinza (sem a cor do serviço)', () => {
    for (const node of SOON_NODES) {
      const li = section.querySelector(`[data-nexo-soon="${node.id}"]`) as HTMLElement
      const svg = li.querySelector('svg') as SVGSVGElement
      expect(svg).toHaveAttribute('aria-hidden', 'true')
      expect(svg).toHaveAttribute('fill', SOON_MARK_FILL)
      expect(svg.querySelector('path')).toHaveAttribute('d', node.mark.path)
    }
    const ready = text(section.querySelector('ul'))
    expect(ready).not.toMatch(/WhatsApp|Pix|Maps/)
  })

  it('as ligações e o robô do centro são decoração', () => {
    expect(section.querySelector('[data-nexo-lines]')).toHaveAttribute('aria-hidden', 'true')
    expect(section.querySelector('[data-nexo-hub] svg')).toHaveAttribute('aria-hidden', 'true')
  })
})

describe('06 a 08', () => {
  const page = serverPage()

  it('06: seis pontos (com H3), a cena com os quatro passos e a LGPD', () => {
    const section = page.querySelector('#confianca') as HTMLElement
    expect(section.querySelectorAll('ul[aria-label="Como funciona a segurança"] h3')).toHaveLength(6)
    expect(text(section)).toContain('Seguimos a LGPD')
    expect(text(section)).toContain('Não mexe no seu dinheiro.')
    expect(section.querySelector('[data-island="confianca"] figure')).not.toBeNull()
  })

  it('07: os preços e os limites do plans.json; o que não funciona é "em breve"; nada em destaque', () => {
    const section = page.querySelector('#planos') as HTMLElement
    const cards = Array.from(section.querySelectorAll('ul > li[data-reveal]'))
    expect(cards.map((c) => text(c.querySelector('h3')))).toEqual(['Grátis', 'Pro', 'Studio'])
    expect(text(cards[0])).toContain('R$ 0')
    expect(text(cards[1])).toContain('R$ 97/mês')
    expect(text(cards[1])).toContain('ou R$ 970 por ano (2 meses grátis)')
    expect(text(cards[2])).toContain('ou R$ 1.970 por ano (2 meses grátis)')
    expect(text(cards[0])).toContain(fill('30 pedidos {à nome} por mês'))
    expect(text(cards[1])).toContain('Em breve: WhatsApp Business, com 400 atendimentos por mês')
    expect(text(cards[2])).toContain('Criar: 20 carrosséis por mês')
    expect(text(cards[2])).toContain('Capricho máximo: a IA mais capaz em até 5 deles')
    expect(text(section).match(/Assinatura em breve/g)).toHaveLength(2)
    expect(cards.map((c) => text(c.querySelector('a')))).toEqual(['Criar conta grátis', 'Começar no Grátis', 'Começar no Grátis'])
    for (const card of cards) expect(card.querySelector('a')).toHaveAttribute('href', BRAND.links.signUp)
    expect(text(section)).toContain('Hoje, todo mundo começa no Grátis.')
    expect(text(section)).toContain('preço de fundador por 12 meses')
  })

  it('08: nove perguntas em `details` nativos (abrir uma fecha a outra), a primeira aberta e a âncora #instalar', () => {
    const section = page.querySelector('#perguntas') as HTMLElement
    const items = Array.from(section.querySelectorAll('details'))
    expect(items).toHaveLength(9)
    items.forEach((d) => expect(d.getAttribute('name')).toBe('faq'))
    expect(items.map((d) => d.open)).toEqual([true, false, false, false, false, false, false, false, false])
    expect(items[6].querySelector('#instalar')).not.toBeNull()
    expect(text(items[4])).toContain('Ainda não. O atendimento pelo WhatsApp Business está em breve.')
  })
})

describe('09 · Começar (o chat) e o rodapé', () => {
  const page = serverPage()
  const section = page.querySelector('#comecar') as HTMLElement

  it('sem script, o texto nunca vai na URL: caixa sem `name`, formulário sem `action` nem `method`', () => {
    const form = section.querySelector('form[data-chat]') as HTMLFormElement
    const box = form.querySelector('textarea') as HTMLTextAreaElement
    expect(box.hasAttribute('name')).toBe(false)
    expect(form.hasAttribute('action')).toBe(false)
    expect(form.hasAttribute('method')).toBe(false)
    expect(box.maxLength).toBe(1000)
    // O enviar leva ao cadastro mesmo sem script (sem o texto).
    expect(form.querySelector('[data-chat-send]')).toHaveAttribute('formaction', BRAND.links.signUp)
  })

  it('nomes e papéis: a caixa com rótulo, o enviar, as sugestões em grupo e a região de status', () => {
    const { getByRole, getAllByRole } = render(
      <IslandHtmlContext.Provider value={ISLANDS}>
        <Comecar />
      </IslandHtmlContext.Provider>,
    )
    expect(getByRole('heading', { level: 2, name: 'Por onde começamos?' })).toBeInTheDocument()
    expect(getByRole('textbox', { name: 'O que você precisa?' })).toHaveAccessibleDescription(
      'Nada do que você escrever aqui vai para a IA antes do cadastro. O texto fica só neste navegador até lá.',
    )
    expect(getByRole('button', { name: 'Continuar para criar a conta' })).toBeInTheDocument()
    const group = getByRole('group', { name: 'Sugestões' })
    expect(group.querySelectorAll('button')).toHaveLength(4)
    expect(getByRole('link', { name: 'Criar conta grátis' })).toHaveAttribute('data-handoff', 'criar-conta')
    expect(getByRole('link', { name: 'Entrar' })).toHaveAttribute('data-handoff', 'entrar')
    expect(getAllByRole('status')).toHaveLength(1)
  })

  it('o robô do chat é decoração, pronto para o controlador', () => {
    const svg = section.querySelector('[data-chat-robot] svg[data-robot]')
    expect(svg).toHaveAttribute('aria-hidden', 'true')
  })

  it('rodapé: produto e conta; a coluna Legal só com os endereços', () => {
    const footer = page.querySelector('footer') as HTMLElement
    expect(footer.querySelector('nav')).toHaveAttribute('aria-label', 'Rodapé')
    expect(Array.from(footer.querySelectorAll('nav ul')).map((ul) => ul.getAttribute('aria-labelledby'))).toEqual([
      'rodape-produto',
      'rodape-conta',
    ])
    expect(text(footer)).toContain(fill(`© ${BRAND.year} {nome}. Feito no Brasil.`))
    expect(footer.querySelector('div[aria-hidden="true"]')?.textContent).toContain(BRAND.name)
    const withLegal = footerColumns({ privacyUrl: '/privacidade-publica', termsUrl: '/termos' })
    expect(withLegal.map((c) => c.title)).toEqual(['Produto', 'Conta', 'Legal'])
    expect(withLegal[2].links.map((l) => l.label)).toEqual(['Política de privacidade', 'Termos de uso'])
    expect(footerColumns({ privacyUrl: null, termsUrl: null }).map((c) => c.title)).toEqual(['Produto', 'Conta'])
  })
})

describe('acessibilidade (axe no jsdom; o contraste é medido no navegador, pela suíte e2e)', () => {
  it('as seções e o rodapé, como saem do servidor, sem violações', async () => {
    const { container } = render(<Page />)
    const results = await axe.run(container, {
      runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
      rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
    })
    const found = results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(' | ')}`)
    expect(found).toEqual([])
  }, 60_000)
})
