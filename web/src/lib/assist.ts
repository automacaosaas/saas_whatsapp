// Atendimento dos clientes no WhatsApp: quem espera resposta e a próxima mensagem para ele. A Luvela escreve no servidor
// (modo "Resposta rápida") e, se não der, as regras locais respondem para a demonstração nunca travar.
import { replyToCustomer } from './agent'
import { api, ApiError } from './api'
import type { BrainLayer, Conversation, PhoneMessage } from './types'

// Limites de POST /assist/reply.
const MAX_MESSAGES = 20
const MAX_TEXT = 1000
const MAX_NAME = 80

/** A mensagem do cliente que ainda espera resposta (a última da conversa), ou nada. */
export function waitingMessage(c: Conversation): PhoneMessage | undefined {
  const last = c.messages.at(-1)
  return last?.from === 'customer' ? last : undefined
}

/**
 * A conversa está com o dono e o cliente espera resposta: "Precisa de você", o único estado que chama a atenção.
 * Com a Luvela no controle, quem responde é ela, então não entra aqui.
 */
export function needsOwner(c: Conversation): boolean {
  return c.control === 'human' && waitingMessage(c) !== undefined
}

/**
 * Número dos contadores do menu: conversas em que um cliente espera por você (nunca mensagens que a Luvela já
 * respondeu). As de exemplo não entram, para a demonstração não parecer cliente de verdade.
 */
export function waitingForYou(conversations: Conversation[]): number {
  return conversations.filter((c) => !c.demo && needsOwner(c)).length
}

/** Texto do contador para leitores de tela: "1 precisa de você", "3 precisam de você". */
export function waitingForYouLabel(count: number): string {
  return `${count} ${count === 1 ? 'precisa' : 'precisam'} de você`
}

/** Resposta para uma conversa que termina numa mensagem do cliente (veja `waitingMessage`). */
export async function writeReply(c: Conversation, company: string, brain: BrainLayer[]): Promise<string> {
  const messages = c.messages.slice(-MAX_MESSAGES).map((m) => ({ from: m.from, text: m.text.slice(0, MAX_TEXT) }))
  try {
    return (await api.assistReply(c.name.slice(0, MAX_NAME), messages)).reply
  } catch (err) {
    // Sessão encerrada: o app já voltou para a tela de entrar, então ninguém mais espera esta resposta.
    if (err instanceof ApiError && err.status === 401) throw err
    return replyToCustomer(messages.at(-1)?.text ?? '', company, brain)
  }
}
