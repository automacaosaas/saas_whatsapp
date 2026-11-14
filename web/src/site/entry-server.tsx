import { renderToString } from 'react-dom/server'
import { Site } from './Site'
import { SITE_MODE } from './brand'
import type { SiteMode } from './brand'
import { headHtml } from './head'
import { IslandHtmlContext, islandPrefix } from './islands'
import type { IslandName } from './islands'
import { AcaoStage } from './sections/acao/AcaoStage'

export interface SiteRender {
  /** O que entra no lugar de `<!--site-head-->` (título, metas, Open Graph, JSON-LD). */
  head: string
  /** O que entra no lugar de `<!--site-body-->`. */
  body: string
  /** O build que foi renderizado. */
  mode: SiteMode
}

/**
 * As ilhas, cada uma renderizada à parte com o próprio `identifierPrefix` (os ids do `useId` batem com a hidratação
 * do `hydrate.tsx`, que usa o mesmo prefixo).
 */
export function renderIslands(): Record<IslandName, string> {
  return {
    acao: renderToString(<AcaoStage />, { identifierPrefix: islandPrefix('acao') }),
  }
}

/**
 * A página pronta, para o build. O plugin do build (web/vite-plugin-site.ts) chama `render()`, embute o CSS do site,
 * põe os preloads das fontes e grava `dist/site.html` (ou `dist-vitrine/index.html` no `build:vitrine`). Em
 * desenvolvimento, o mesmo plugin mostra o resultado em /site.html.
 *
 * O HTML do servidor é sempre o estado final (spec v2, D6): herói assentado, cena 1 terminada, envelope aberto, lua
 * cheia. Roda no Node: nada aqui (nem nas seções) pode tocar em `window` ou `document` ao importar ou ao renderizar.
 */
export function render(): SiteRender {
  const body = renderToString(
    <IslandHtmlContext.Provider value={renderIslands()}>
      <Site />
    </IslandHtmlContext.Provider>,
  )
  return { head: headHtml(), body, mode: SITE_MODE }
}
