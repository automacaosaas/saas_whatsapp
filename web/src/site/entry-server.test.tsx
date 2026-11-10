import { describe, expect, it } from 'vitest'
import { render, renderIslands } from './entry-server'
import { ISLAND_NAMES } from './islands'
import { duplicateIds } from './prerender'

// A página que o build grava (docs/MIRA_SITE.md, anexo A.1.1). O build roda o mesmo render() no Node e para com erro
// se algo tocar em `window` ou repetir um id; aqui fica a conferência rápida do resultado.
describe('render() do site', () => {
  const page = render()

  it('traz o "Pular para o conteúdo", o <main> e as ilhas já desenhadas', () => {
    expect(page.body).toMatch(/^<a href="#conteudo" class="skip-link">Pular para o conteúdo<\/a>/)
    expect(page.body).toContain('<main id="conteudo" tabindex="-1" data-enhance="fio">')
    const islands = renderIslands()
    for (const name of ISLAND_NAMES) {
      expect(page.body).toContain(`data-island="${name}" data-hydrate="visible"`)
      // O HTML da ilha entra inteiro (é o que o hydrateRoot do navegador encontra).
      expect(page.body).toContain(islands[name])
    }
  })

  it('o <head> tem título, descrição e o JSON-LD', () => {
    expect(page.head).toMatch(/^<title>.+<\/title>/)
    expect(page.head).toContain('<meta name="description"')
    expect(page.head).toContain('<script type="application/ld+json">')
  })

  it('sem ids repetidos e igual a cada chamada (nada de sorteio ou relógio no HTML)', () => {
    expect(duplicateIds(page.body)).toEqual([])
    expect(render()).toEqual(page)
  })
})
