import { useContext } from 'react'
import { IslandHtmlContext } from './islands'
import type { IslandName } from './islands'

export interface IslandProps {
  name: IslandName
  /**
   * Classes do invólucro (a seção dona da ilha reserva aqui a altura das molduras, se quiser). O HTML do servidor já
   * vem no estado final das cenas, então a altura certa existe antes da hidratação: o CLS fica zero.
   */
  className?: string
}

/**
 * O lugar de uma ilha na página. No servidor, embute o HTML que o `entry-server` renderizou à parte para ela; no
 * navegador, `main.ts` chama `hydrate.tsx` quando ela chega a uma tela de distância. Frente PLAT.
 */
export function Island({ name, className }: IslandProps) {
  const html = useContext(IslandHtmlContext)[name] ?? ''
  return <div data-island={name} data-hydrate="visible" className={className} dangerouslySetInnerHTML={{ __html: html }} />
}
