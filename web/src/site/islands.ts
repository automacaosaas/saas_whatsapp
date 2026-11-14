import { createContext } from 'react'

/**
 * As ilhas React do site (spec v2, D7 e 5.1): só uma, "A Luvela em ação". O resto da página é HTML do servidor com
 * realces sem React (`enhance/`).
 *
 * - `acao`: o seletor de situações e os dois celulares (`sections/acao/AcaoStage.tsx`). O HTML do servidor é a cena
 *   `horario` no estado `final`.
 */
export const ISLAND_NAMES = ['acao'] as const
export type IslandName = (typeof ISLAND_NAMES)[number]

/**
 * O `identifierPrefix` de cada ilha: o mesmo no `renderToString` do servidor e no `hydrateRoot` do navegador, para os
 * ids do `useId` baterem.
 */
export const islandPrefix = (name: IslandName) => `${name}-`

/** O HTML de cada ilha, renderizado à parte no servidor e entregue ao `<Island>` (que só o embute). */
export const IslandHtmlContext = createContext<Partial<Record<IslandName, string>>>({})
