// Abrir uma conversa nova com um pedido pronto (do Início, de Rotinas ou dos Primeiros passos): a tela /chat/novo lê o
// pedido do histórico do navegador e manda ele uma vez só.
import type { MessageVia } from './types'

/** O endereço da conversa que ainda não existe: ela nasce no servidor com o primeiro pedido. */
export const NEW_CHAT_PATH = '/chat/novo'

/** O que /chat/novo guarda no histórico: o pedido, se ele já saiu e se veio de um áudio ("por voz"). */
export interface NewChatState {
  text?: string
  started?: boolean
  via?: MessageVia
}

/** O estado para abrir /chat/novo com este pedido. O "por voz" só vai quando o texto veio de um áudio. */
export function newChatState(text: string, options?: { via?: MessageVia }): NewChatState {
  return options?.via === 'voice' ? { text, via: 'voice' } : { text }
}
