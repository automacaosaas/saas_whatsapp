/**
 * Realces: os scripts pequenos, sem React, que dão vida ao HTML do servidor (docs/MIRA_SITE.md, anexo A.1.2). Cada
 * elemento com `data-enhance="<nome>"` recebe o seu, importado sob demanda por `main.ts`.
 */
export type EnhanceName = 'hero' | 'fio' | 'reveal' | 'nexo' | 'chat' | 'faq' | 'launcher'

export interface EnhanceContext {
  /** `reduced`: `prefers-reduced-motion: reduce` (a versão parada de tudo). */
  motion: 'full' | 'reduced'
  /** Força do aparelho (núcleos, memória, tela): decide a quantidade de pontos do herói. */
  tier: 'high' | 'mid' | 'low'
  /** `navigator.connection.saveData`: como menos movimento (sem canvas). */
  saveData: boolean
}

/** Liga o realce no elemento e devolve a função que desliga (tira ouvintes, para laços, devolve a GPU). */
export type Enhancer = (root: HTMLElement, ctx: EnhanceContext) => () => void
