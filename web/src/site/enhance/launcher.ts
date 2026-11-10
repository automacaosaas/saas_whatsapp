import type { Enhancer } from './types'

/**
 * Robô flutuante (fase 2; docs/MIRA_SITE.md, seção 4.13). Frente HERO, depois do resto.
 *
 * TODO(site:HERO, fase 2): aparece quando o herói sai da tela e some com o `#comecar` à vista; clique rola até o chat
 * e foca a caixa; os olhos seguem o ponteiro (`robotController`); 52 px, variante cheia, `aria-label` "Falar com
 * {a nome}" (por `fill`).
 */
const enhance: Enhancer = (root, ctx) => {
  void root
  void ctx
  return () => undefined
}

export default enhance
