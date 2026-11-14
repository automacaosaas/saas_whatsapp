/**
 * Realces: os scripts pequenos, sem React, que dão vida ao HTML do servidor (spec v2, 5.1). Cada elemento com
 * `data-enhance="<nome> [<nome>…]"` (uma lista separada por espaços) recebe os seus, importados sob demanda por
 * `main.ts`.
 *
 * Nomes da fundação: `hero`, `scrub`, `reveal`, `tilt`, `faq`. Os das seções vêm dos arquivos
 * `sections/<pasta>/<nome>Client.ts` (por exemplo `sections/tudo/notaClient.ts` → `nota`): o `export default` é um
 * `Enhancer`. Um cliente que ainda não existe não quebra o build nem a página.
 */
export type EnhanceName = string

/** Os realces que a fundação entrega. */
export type CoreEnhanceName = 'hero' | 'scrub' | 'reveal' | 'tilt' | 'faq'

export interface EnhanceContext {
  /** `reduced`: `prefers-reduced-motion: reduce` (a versão parada de tudo). */
  motion: 'full' | 'reduced'
  /** Força do aparelho (núcleos, memória, tela): decide a quantidade de partículas do herói. */
  tier: 'high' | 'mid' | 'low'
  /** `navigator.connection.saveData`: como menos movimento (sem canvas). */
  saveData: boolean
}

/** Liga o realce no elemento e devolve a função que desliga (tira ouvintes, para laços, devolve a GPU). */
export type Enhancer = (root: HTMLElement, ctx: EnhanceContext) => () => void

/** O módulo de um realce: `export default` é o `Enhancer`. */
export interface EnhancerModule {
  default: Enhancer
}

/** O evento que o `scrub` solta no elemento na primeira vez que `--p` chega a 1 (borbulha). */
export const SCRUB_END = 'scrub:end'
