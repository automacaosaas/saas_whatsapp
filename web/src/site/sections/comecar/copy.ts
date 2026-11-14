/**
 * O texto de "Começar" (spec v2, 2.9). Sem dependências: o realce do navegador (chatClient.ts) importa daqui.
 *
 * Build do app: a caixa do primeiro pedido (o texto fica só neste navegador até o cadastro). Vitrine: só a frase e o
 * estado, sem caixa (uma caixa que não guarda nada não deveria existir).
 */

/** O que a Luvela diz no cartão que sai do envelope. Ela se apresenta como uma IA. */
export const HELLO = 'Oi! Eu sou a Luvela, uma IA.'

/** O título da seção em cada build. */
export const TITLES = { app: 'Por onde começamos?', vitrine: 'Pode deixar, eu fico de olho.' } as const

/** Sugestões: o rótulo da pílula e o texto que vai para a caixa (tocar põe o texto e foca; nunca envia). */
export const SUGGESTIONS: readonly { readonly label: string; readonly text: string }[] = [
  { label: 'Lembrar de pagar o freelancer', text: 'Me lembre de pagar o freelancer sexta às 9h' },
  { label: 'Anotar nosso horário', text: 'Anote nosso horário: de segunda a sexta, das 8h às 18h' },
  { label: 'Ler meu site', text: 'Leia o site da minha empresa e aprenda o que a gente faz' },
]

/** A dica da caixa (parada: nada troca sozinho). */
export const PLACEHOLDER = 'Me lembre de pagar o freelancer na sexta…'

/** O contador aparece a partir de tantos caracteres ("812/1000"). */
export const COUNTER_FROM = 800

export const CHAT_COPY = {
  formLabel: 'Comece pelo que você precisa',
  fieldLabel: 'O que você precisa?',
  suggestionsLabel: 'Sugestões',
  sendLabel: 'Continuar para criar a conta',
  carries: 'Seu texto vai junto.',
  privacy: 'Nada do que você escrever aqui vai para a IA antes do cadastro. O texto fica só neste navegador até lá.',
  empty: 'Escreva um pedido ou escolha uma sugestão.',
} as const
