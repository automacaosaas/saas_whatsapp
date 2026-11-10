import { createContext } from 'react'

/**
 * As ilhas React do site (docs/MIRA_SITE.md, anexo A.1.2): só as cenas. O resto da página é HTML do servidor com
 * realces sem React (`enhance/`). Frente PLAT.
 *
 * - `comoFunciona`: os cinco capítulos do 03 com as cenas S1–S5 (`mock/Chapters.tsx`).
 * - `confianca`: a cena S6 com os quatro passos (`mock/S6Confianca.tsx`).
 */
export const ISLAND_NAMES = ['comoFunciona', 'confianca'] as const
export type IslandName = (typeof ISLAND_NAMES)[number]

/**
 * O `identifierPrefix` de cada ilha: o mesmo no `renderToString` do servidor e no `hydrateRoot` do navegador, para os
 * ids do `useId` baterem.
 */
export const islandPrefix = (name: IslandName) => `${name}-`

/** O HTML de cada ilha, renderizado à parte no servidor e entregue ao `<Island>` (que só o embute). */
export const IslandHtmlContext = createContext<Partial<Record<IslandName, string>>>({})
