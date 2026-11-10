/**
 * O texto do 09 · Começar, o chat do site (docs/MIRA_SITE.md, seção 4.11). Modelos com marcadores: passe por
 * `fill()`. Sem dependências: o realce do navegador (chatClient.ts) importa daqui.
 */

/** Sugestões: o rótulo da pílula e o texto que vai para a caixa (tocar põe o texto e foca; nunca envia). */
export const SUGGESTIONS: readonly { readonly label: string; readonly text: string }[] = [
  { label: 'Lembrar de pagar o freelancer', text: 'Me lembre de pagar o freelancer sexta às 9h' },
  { label: 'Anotar nosso horário', text: 'Anote nosso horário: de segunda a sexta, das 8h às 18h' },
  { label: 'Ler meu site', text: 'Leia o site da minha empresa e aprenda o que a gente faz' },
  { label: 'Organizar as notas do mês', text: 'Quero organizar as notas fiscais do mês para o contador' },
]

/** Dicas da caixa: trocam a cada 3,5 s a partir de 768 px (paradas em 375, com menos movimento e depois do foco). */
export const PLACEHOLDERS = [
  'Me lembre de pagar o freelancer na sexta…',
  'Anote que fechamos no feriado…',
  'Leia meu site e monte o Cérebro…',
] as const

export const PLACEHOLDER_INTERVAL_MS = 3500

/** O contador aparece a partir de tantos caracteres ("812/1000"). */
export const COUNTER_FROM = 800

/** Quanto o robô fica "feito" antes de a página ir para o cadastro (sem menos movimento). */
export const DONE_BEFORE_NAVIGATE_MS = 380

export const CHAT_COPY = {
  title: 'Por onde começamos?',
  sub: 'Escreva o que você precisa. Quando você criar sua conta grátis, {a nome} começa a conversa daí.',
  formLabel: 'Comece pelo que você precisa',
  fieldLabel: 'O que você precisa?',
  suggestionsLabel: 'Sugestões',
  anotherIdea: 'Outra ideia',
  sendLabel: 'Continuar para criar a conta',
  signUp: 'Criar conta grátis',
  signIn: 'Entrar',
  carries: 'Seu texto vai junto.',
  privacy: 'Nada do que você escrever aqui vai para a IA antes do cadastro. O texto fica só neste navegador até lá.',
  empty: 'Escreva um pedido ou escolha uma sugestão.',
} as const
