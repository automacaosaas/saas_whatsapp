import { useEffect } from 'react'
import type { ComponentType, ReactNode } from 'react'
import { hydrateRoot } from 'react-dom/client'
import { islandPrefix } from './islands'
import type { IslandName } from './islands'

/**
 * Hidrata a ilha de "A Luvela em ação" (spec v2, 5.1). Só este arquivo (e a ilha) traz o React para o navegador;
 * `main.ts` o importa sob demanda, quando a ilha cruza a tela ou a pessoa mexe nela.
 *
 * - `data-hydrated="true"` é posto de DENTRO do React, depois do primeiro commit: quando a marca aparece, a árvore já
 *   é dele (um teste que espera a marca nunca age numa árvore que o React ainda não assumiu).
 * - Uma diferença entre o servidor e o navegador fica anotada em `data-hydration-error` (o começo da mensagem), em
 *   qualquer modo: os testes de ponta a ponta conferem que a marca não existe.
 */
const ISLANDS: Record<IslandName, () => Promise<ComponentType>> = {
  acao: () => import('./sections/acao/AcaoStage').then((m) => m.AcaoStage),
}

/** As ilhas que já começaram a hidratar (a mesma ilha nunca hidrata duas vezes). */
const started = new WeakSet<Element>()

const isIslandName = (name: string): name is IslandName => Object.hasOwn(ISLANDS, name)

/** Não desenha nada: só marca a ilha como hidratada depois que o React assumiu a árvore. */
// eslint-disable-next-line react-refresh/only-export-components -- peça interna da hidratação, não um componente de página
function Hydrated({ el, children }: { el: HTMLElement; children: ReactNode }) {
  useEffect(() => {
    el.dataset.hydrated = 'true'
  }, [el])
  return children
}

export async function hydrateIsland(el: HTMLElement, name: string): Promise<void> {
  if (!isIslandName(name) || started.has(el)) return
  started.add(el)
  let Component: ComponentType
  try {
    Component = await ISLANDS[name]()
  } catch (error) {
    // O pedaço não chegou (rede): uma segunda tentativa pode dar certo.
    started.delete(el)
    throw error
  }
  hydrateRoot(
    el,
    <Hydrated el={el}>
      <Component />
    </Hydrated>,
    {
      identifierPrefix: islandPrefix(name),
      // O React se recupera sozinho de uma diferença entre o servidor e o navegador (desenha de novo no navegador). A
      // marca fica para os testes; em desenvolvimento o aviso também aparece no console.
      onRecoverableError: (error) => {
        el.dataset.hydrationError = String((error as { message?: unknown } | null)?.message ?? error).slice(0, 80)
        if (import.meta.env.DEV) console.error(`[site] ilha "${name}":`, error)
      },
    },
  )
}
