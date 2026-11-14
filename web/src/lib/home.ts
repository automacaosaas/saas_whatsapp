// O que a tela Início mostra: pouco e verdadeiro. Até 3 itens por aba (o resto fica em "Ver tudo") e nada de
// clientes de exemplo como se fossem reais (eles continuam na tela Conversas, marcados como exemplo).
import { needsOwner } from './assist'
import type { Automation, Connector, Conversation } from './types'

/** Quantos itens cada aba do Início mostra. */
export const HOME_TAB_LIMIT = 3

/** As conversas mais recentes com clientes de verdade. As de exemplo moram só na tela Conversas. */
export function homeConversations(conversations: Conversation[], limit = HOME_TAB_LIMIT): Conversation[] {
  return conversations.filter((c) => !c.demo).slice(0, limit)
}

/** As rotinas ligadas primeiro. */
export function homeRoutines(automations: Automation[], limit = HOME_TAB_LIMIT): Automation[] {
  return [...automations.filter((a) => a.active), ...automations.filter((a) => !a.active)].slice(0, limit)
}

/** As ferramentas conectadas primeiro. As que ainda não existem (em breve) só aparecem em Conexões. */
export function homeConnectors(connectors: Connector[], limit = HOME_TAB_LIMIT): Connector[] {
  const usable = connectors.filter((c) => !c.comingSoon)
  return [...usable.filter((c) => c.connected), ...usable.filter((c) => !c.connected)].slice(0, limit)
}

/**
 * O estado de uma conversa em poucas palavras, o mesmo da tela Conversas: "Precisa de você" é o único que chama a
 * atenção (a conversa está com você e o cliente espera).
 */
export function conversationState(c: Conversation, writing: boolean): string {
  if (needsOwner(c)) return 'Precisa de você'
  if (c.control === 'agent') return writing ? 'Luvela respondendo…' : 'Luvela cuidando'
  return c.messages.at(-1)?.from === 'human' ? 'Você respondeu' : 'Com você'
}

/** "Domingo, 8 de novembro": a linha do dia, enquanto o resumo da Luvela não chega. */
export function dayLine(date: Date): string {
  const text = new Intl.DateTimeFormat('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' }).format(date)
  return text.charAt(0).toUpperCase() + text.slice(1)
}

/** O pedido que leva ao painel de avisos do Início (a pílula "De olho"): rolar até ele e pôr o foco nele. */
export const NOTICES_FOCUS = 'avisos'

/** O que vai no `state` da navegação para o Início. */
export interface HomeState {
  focus?: typeof NOTICES_FOCUS
}
