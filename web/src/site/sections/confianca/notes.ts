/**
 * O texto da Confiança (spec v2, 2.6): a frase do painel (as quatro promessas, em dois tons), o que os quatro cartões
 * que flutuam em volta dela dizem e as três notas embaixo. Os cartões são desenho (`aria-hidden`): quem carrega o
 * sentido é a frase e as notas.
 */

export const STATEMENT = {
  label: 'Confiança',
  lines: ['É uma IA. Pede o seu ok.', 'Deixa recibo. Seus dados são seus.'],
} as const

/** Os quatro cartões de prova. */
export const PROOF = {
  badge: 'Sou a Luvela, uma IA.',
  approval: { question: 'Marcar este lembrete?', accept: 'Marcar' },
  receipt: 'Lembrete marcado',
  data: { title: 'Seus dados', actions: ['Baixar', 'Apagar'] },
} as const

export interface TrustNote {
  readonly title: string
  readonly text: string
}

export const TRUST_NOTES: readonly TrustNote[] = [
  {
    title: 'Só você dá as ordens.',
    text: 'Um site, uma nota fiscal ou a mensagem de alguém são lidos como informação, nunca como pedido.',
  },
  {
    title: 'Tudo fica no Histórico.',
    text: 'O que ela fez aparece na conversa, com Desfazer, e fica guardado para você conferir.',
  },
  {
    title: 'Seus dados, do seu jeito.',
    text: 'Seguimos a LGPD. Em Privacidade e segurança, você baixa ou apaga seus dados quando quiser.',
  },
]
