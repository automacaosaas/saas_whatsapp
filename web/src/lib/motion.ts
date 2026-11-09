import { stagger } from 'motion/react'
import type { Transition, Variants } from 'motion/react'

// Movimento da Mira: curto (150–350 ms) e com a mesma curva em todo lugar.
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
