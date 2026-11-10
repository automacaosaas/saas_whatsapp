import { renderToString } from 'react-dom/server'
import { Site } from './Site'
import { headHtml } from './head'
import { IslandHtmlContext, islandPrefix } from './islands'
import type { IslandName } from './islands'
import { Chapters } from './mock/Chapters'
import { S6Confianca } from './mock/S6Confianca'

export interface SiteRender {
  /** O que entra no lugar de `<!--site-head-->` (título, metas, Open Graph, JSON-LD). */
  head: string
  /** O que entra no lugar de `<!--site-body-->`. */
  body: string
}

/**
 * As ilhas, cada uma renderizada à parte com o próprio `identifierPrefix` (os ids do `useId` batem com a hidratação
 * do `hydrate.tsx`, que usa o mesmo prefixo).
 */
export function renderIslands(): Record<IslandName, string> {
  return {
    comoFunciona: renderToString(<Chapters />, { identifierPrefix: islandPrefix('comoFunciona') }),
    confianca: renderToString(<S6Confianca />, { identifierPrefix: islandPrefix('confianca') }),
  }
}

/**
 * A página pronta, para o build (docs/MIRA_SITE.md, anexo A.1.1). O plugin do build (web/vite-plugin-site.ts) chama
 * `render()`, embute o CSS do site, põe os preloads das fontes e grava `dist/site.html`. Em desenvolvimento, o mesmo
 * plugin mostra o resultado em /site.html. Frente PLAT.
 *
 * Roda no Node: nada aqui (nem nas seções) pode tocar em `window` ou `document` ao importar ou ao renderizar.
 */
export function render(): SiteRender {
  const body = renderToString(
    <IslandHtmlContext.Provider value={renderIslands()}>
      <Site />
    </IslandHtmlContext.Provider>,
  )
  return { head: headHtml(), body }
}
