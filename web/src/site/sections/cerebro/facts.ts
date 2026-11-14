/**
 * O que o Cérebro da cena sabe (spec v2, 2.5): cinco informações, cada uma com a origem, e uma que ela ainda não sabe.
 * Sem dependências: o realce do navegador (cerebroClient.ts) importa daqui.
 */

export type FactSource = 'conversa' | 'site'

export interface Fact {
  readonly text: string
  readonly source: FactSource
}

export const FACTS: readonly Fact[] = [
  { text: 'Atendemos de segunda a sexta, das 8h às 18h.', source: 'conversa' },
  { text: 'Clareamento, implante e limpeza.', source: 'site' },
  { text: 'Limpeza a partir de R$ 150.', source: 'site' },
  { text: 'Aceitamos Pix e cartão em até 3x.', source: 'site' },
  { text: 'Jeito de falar: leve e próximo.', source: 'conversa' },
]

/** A linha do que falta, o botão e o que acontece quando o visitante conta. */
export const GAP = {
  text: 'Ainda não sei o horário de sábado.',
  action: 'Me contar',
  answer: 'Sábado, das 9h às 13h.',
  source: 'conversa' as FactSource,
  status: 'Anotado: sábado, das 9h às 13h. O Cérebro tem 6 informações.',
} as const

/** A entrada, uma vez: a linha `i` chega em `firstMs + i × stepMs`; a linha do que falta vem por último. */
export const ENTRANCE = { firstMs: 150, stepMs: 320, visible: 0.3 } as const

/** Quanto dura cada texto se resolvendo de 0s e 1s (ms): os fatos e o "Me contar". */
export const DECODE = { fact: 600, tell: 900 } as const
