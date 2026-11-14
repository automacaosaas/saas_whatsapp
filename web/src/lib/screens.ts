/**
 * As telas do app numa lista fechada, a mesma do servidor (SCREENS em app/services/business/screens.py; um teste
 * confere). É por ela que a Luvela sabe de onde o dono a chamou: o contexto que vai junto das mensagens só aceita uma
 * destas, e o servidor recusa o resto.
 */
export const SCREENS = [
  'inicio',
  'chat',
  'conversas',
  'criar',
  'rotinas',
  'cerebro',
  'conexoes',
  'planos',
  'privacidade',
] as const

export type Screen = (typeof SCREENS)[number]

/** O que pode estar aberto em cada tela, igual ao servidor (por exemplo, a conexão do WhatsApp em Conexões). */
export const screenEntities = {
  inicio: [],
  chat: ['thread'],
  conversas: [],
  criar: ['carousel'],
  rotinas: ['automation', 'reminder'],
  cerebro: ['layer', 'fact'],
  conexoes: ['connector'],
  planos: ['plan'],
  privacidade: [],
} as const satisfies Record<Screen, readonly string[]>

/** O tipo da coisa aberta numa tela (sem tela, qualquer uma da lista). */
export type ScreenEntity<S extends Screen = Screen> = (typeof screenEntities)[S][number]

/**
 * De onde o dono chamou a Luvela: a tela e, se houver, a coisa aberta nela, com tipo e id juntos (o servidor recusa um
 * sem o outro, e um tipo que a tela não abre). O servidor busca a coisa dentro da própria conta: a empresa nunca vem
 * daqui.
 */
export type MiraContext = {
  [S in Screen]:
    | { screen: S; entityType?: undefined; entityId?: undefined }
    | { screen: S; entityType: ScreenEntity<S>; entityId: string }
}[Screen]

const known: ReadonlySet<string> = new Set(SCREENS)

export function isScreen(value: unknown): value is Screen {
  return typeof value === 'string' && known.has(value)
}

/**
 * A tela de um endereço do app: "/" é o Início e "/chat/123" é o Chat. Um endereço que não é tela (antigo ou
 * desconhecido) dá `null`. Maiúsculas não contam, como nas rotas.
 */
export function screenFromPath(pathname: string): Screen | null {
  const first = pathname.split('/').find(Boolean)?.toLowerCase()
  if (!first) return 'inicio'
  // O Início mora em "/"; "/inicio" não é um endereço do app.
  return first !== 'inicio' && isScreen(first) ? first : null
}

/** O nome de cada tela, como no menu. */
export const screenNames: Record<Screen, string> = {
  inicio: 'Início',
  chat: 'Chat',
  conversas: 'Conversas',
  criar: 'Criar',
  rotinas: 'Rotinas',
  cerebro: 'Cérebro',
  conexoes: 'Conexões',
  planos: 'Planos',
  privacidade: 'Privacidade e segurança',
}

/** Onde o dono está, na etiqueta do painel da Luvela: "Em Conexões", "No Cérebro". */
export const screenPlaces: Record<Screen, string> = {
  inicio: 'No Início',
  chat: 'No Chat',
  conversas: 'Em Conversas',
  criar: 'Em Criar',
  rotinas: 'Em Rotinas',
  cerebro: 'No Cérebro',
  conexoes: 'Em Conexões',
  planos: 'Em Planos',
  privacidade: 'Em Privacidade e segurança',
}
