import { stagger } from 'motion/react'
import type { Transition, Variants } from 'motion/react'

// Movimento da Luvela: curto (150–350 ms) e com a mesma curva em todo lugar.
export const EASE = [0.22, 1, 0.36, 1] as const

export const transition: Transition = { duration: 0.25, ease: EASE }

/** Lista que entra em cascata: use com `listItem` nos filhos. */
export const list: Variants = {
  hidden: {},
  show: { transition: { delayChildren: stagger(0.05) } },
}

export const listItem: Variants = {
  hidden: { opacity: 0, y: 8 },
  show: { opacity: 1, y: 0, transition: { duration: 0.3, ease: EASE } },
}

/** Um menu ou detalhe que abre da caixa de mensagem (o "+" e a lua): sobe um pouco ao entrar e desce ao sair. */
export const menuMotion = {
  initial: { opacity: 0, y: 6, scale: 0.98 },
  animate: { opacity: 1, y: 0, scale: 1 },
  exit: { opacity: 0, y: 4, scale: 0.98, transition: { duration: 0.15 } },
}

/** O mesmo, para o que abre para baixo (quando não cabe em cima). */
export const menuMotionBelow = {
  initial: { opacity: 0, y: -6, scale: 0.98 },
  animate: { opacity: 1, y: 0, scale: 1 },
  exit: { opacity: 0, y: -4, scale: 0.98, transition: { duration: 0.15 } },
}
