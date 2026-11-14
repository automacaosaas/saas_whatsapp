import { afterEach, describe, expect, it, vi } from 'vitest'
import { SECTIONS } from './data/sections'
import { render, renderIslands } from './entry-server'
import { ISLAND_NAMES } from './islands'
import { duplicateIds } from './prerender'

// A página que o build grava. O build roda o mesmo render() no Node e para com erro se algo tocar em `window` ou
// repetir um id; aqui fica a conferência rápida do resultado, nos dois modos.

const parse = (body: string) => new DOMParser().parseFromString(`<body>${body}</body>`, 'text/html')

/** Renderiza a página como o build da vitrine: a troca de texto do build vira uma global, e os módulos recarregam. */
async function renderVitrine() {
  vi.resetModules()
  vi.stubGlobal('__SITE_MODE__', 'vitrine')
  const mod = await import('./entry-server')
  return mod.render()
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.resetModules()
})

describe('render() do site (build do app)', () => {
  const page = render()
  const doc = parse(page.body)

  it('traz o "Pular para o conteúdo", o <main> com o modo e a ilha já desenhada', () => {
    expect(page.mode).toBe('app')
    expect(page.body).toMatch(/^<a href="#conteudo" class="skip-link">Pular para o conteúdo<\/a>/)
    expect(page.body).toContain('<main id="conteudo" tabindex="-1" data-site-mode="app">')
    expect(ISLAND_NAMES).toEqual(['acao'])
    const islands = renderIslands()
    for (const name of ISLAND_NAMES) {
      expect(page.body).toContain(`data-island="${name}" data-hydrate="visible"`)
      // O HTML da ilha entra inteiro (é o que o hydrateRoot do navegador encontra).
      expect(page.body).toContain(islands[name])
    }
  })

  it('as nove seções, na ordem, cada uma com o título `<id>-titulo`', () => {
    const sections = Array.from(doc.querySelectorAll('main > section'))
    expect(sections.map((s) => s.id)).toEqual(['inicio', 'acao', 'orbita', 'tudo', 'cerebro', 'confianca', 'planos', 'perguntas', 'comecar'])
    expect(sections.map((s) => s.id)).toEqual(SECTIONS.map((s) => s.id))
    for (const section of sections) {
      expect(section.getAttribute('aria-labelledby'), section.id).toBe(`${section.id}-titulo`)
      expect(section.querySelector(`#${section.id}-titulo`), section.id).not.toBeNull()
    }
    expect(doc.querySelector('body > header.nav nav[aria-label="Principal"]')).not.toBeNull()
    expect(doc.querySelector('body > footer')).not.toBeNull()
  })

  it('um H1 só, em duas linhas e dois tons', () => {
    const h1 = doc.querySelectorAll('h1')
    expect(h1).toHaveLength(1)
    expect(h1[0].textContent).toBe('Sua empresa em órbita. A Luvela no centro.')
    expect(Array.from(h1[0].children, (c) => c.className)).toEqual(['tt-1', 'tt-2'])
  })

  it('a seção de ação segue o contrato: scrub "rise" em descanso com a ilha dentro, cena horario no estado final', () => {
    const rise = doc.querySelector('#acao [data-scrub="rise"]') as HTMLElement
    expect(rise.getAttribute('data-enhance')).toContain('scrub')
    expect(rise.getAttribute('style')).toContain('--p:1')
    expect(rise.querySelector('[data-island="acao"] [data-acao-stage][data-scene="horario"][data-state="final"]')).not.toBeNull()
  })

  it('o <head> tem título, descrição e o JSON-LD', () => {
    expect(page.head).toMatch(/^<title>Luvela · a IA no centro da sua empresa<\/title>/)
    expect(page.head).toContain('<meta name="description"')
    expect(page.head).toContain('<script type="application/ld+json">')
  })

  it('sem ids repetidos e igual a cada chamada (nada de sorteio ou relógio no HTML)', () => {
    expect(duplicateIds(page.body)).toEqual([])
    expect(render()).toEqual(page)
  })

  it('o logo é sempre o arquivo desenhado, em uma cor; a navegação tem a conta', () => {
    const logo = doc.querySelector('.nav__logo') as HTMLElement
    expect(logo.getAttribute('aria-label')).toBe('Luvela, início')
    expect(logo.getAttribute('href')).toBe('#inicio')
    expect(logo.textContent).toBe('')
    expect(logo.querySelector('[data-logo="lockup-small"]')?.getAttribute('fill')).toBe('#0B1530')
    expect(Array.from(doc.querySelectorAll('.nav a[data-handoff]'), (a) => a.getAttribute('href'))).toEqual(['/entrar', '/criar-conta'])
    expect(Array.from(doc.querySelectorAll('.nav__links a'), (a) => [a.getAttribute('href'), a.textContent])).toEqual([
      ['#acao', 'Em ação'],
      ['#tudo', 'O que ela faz'],
      ['#planos', 'Planos'],
      ['#perguntas', 'Perguntas'],
    ])
  })
})

describe('render() do site (vitrine)', () => {
  it('sem conta, sem links de conta, com o estado "Abre em breve" e o endereço público', async () => {
    const page = await renderVitrine()
    const doc = parse(page.body)
    expect(page.mode).toBe('vitrine')
    expect(doc.querySelector('main')?.getAttribute('data-site-mode')).toBe('vitrine')
    expect(page.body).not.toMatch(/\/entrar|\/criar-conta|data-handoff/)
    expect(doc.querySelector('.nav__conta')).toBeNull()
    expect(doc.querySelector('.nav__logo')).not.toBeNull()
    const hero = doc.querySelector('#inicio [data-cta="hero"]') as HTMLElement
    expect(hero.querySelector('[data-status]')?.textContent).toBe('Abre em breve')
    expect(hero.querySelector('a')?.getAttribute('href')).toBe('#acao')
    expect(page.head).toContain('<link rel="canonical" href="https://luvela.com.br/" />')
    expect(page.head).toContain('<meta property="og:url" content="https://luvela.com.br/" />')
    expect(page.head).toContain('<meta property="og:image" content="https://luvela.com.br/og-image.png" />')
    expect(page.head).not.toContain('Comece grátis')
    expect(duplicateIds(page.body)).toEqual([])
    // As mesmas nove seções.
    expect(Array.from(doc.querySelectorAll('main > section'), (s) => s.id)).toEqual(SECTIONS.map((s) => s.id))
  })
})
