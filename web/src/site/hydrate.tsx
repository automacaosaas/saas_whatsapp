import type { ComponentType } from 'react'
import { hydrateRoot } from 'react-dom/client'
import { islandPrefix } from './islands'
import type { IslandName } from './islands'

/**
 * Hidrata uma ilha das cenas (docs/MIRA_SITE.md, anexo A.1.2). Só este arquivo (e as ilhas) traz o React para o
 * navegador; `main.ts` o importa sob demanda, quando a ilha chega a uma tela de distância. Frente PLAT.
 */
const ISLANDS: Record<IslandName, () => Promise<ComponentType>> = {
  comoFunciona: () => import('./mock/Chapters').then((m) => m.Chapters),
  confianca: () => import('./mock/S6Confianca').then((m) => m.S6Confianca),
}

/** As ilhas que já começaram a hidratar (a mesma ilha nunca hidrata duas vezes). */
const started = new WeakSet<Element>()

const isIslandName = (name: string): name is IslandName => Object.hasOwn(ISLANDS, name)

export async function hydrateIsland(el: HTMLElement, name: string): Promise<void> {
  if (!isIslandName(name) || started.has(el)) return
  started.add(el)
  const Component = await ISLANDS[name]()
  hydrateRoot(el, <Component />, {
    identifierPrefix: islandPrefix(name),
    // O React se recupera sozinho de uma diferença entre o servidor e o navegador (desenha de novo no navegador). Em
    // produção não há o que fazer com o aviso; em desenvolvimento ele aparece para quem está mexendo.
    onRecoverableError: (error) => {
      if (import.meta.env.DEV) console.error(`[site] ilha "${name}":`, error)
    },
  })
  el.dataset.hydrated = 'true'
}
