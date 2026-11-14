import { describe, expect, it } from 'vitest'
import { needsOwner, waitingForYou, waitingForYouLabel, waitingMessage } from './assist'
import type { Conversation, PhoneMessage } from './types'

const message = (from: PhoneMessage['from'], id: string = from): PhoneMessage => ({ id, from, text: 'Oi', time: '10:00' })

function conversation(overrides: Partial<Conversation> = {}): Conversation {
  return {
    id: 'c',
    name: 'Cliente',
    phone: '',
    color: 'bg-sky-400',
    tag: 'Dúvida',
    control: 'human',
    unread: 0,
    messages: [message('customer')],
    ...overrides,
  }
}

describe('quem espera resposta', () => {
  it('o cliente espera quando a última mensagem é dele', () => {
    expect(waitingMessage(conversation())?.id).toBe('customer')
    expect(waitingMessage(conversation({ messages: [message('customer'), message('agent')] }))).toBeUndefined()
    expect(waitingMessage(conversation({ messages: [] }))).toBeUndefined()
  })

  it('"Precisa de você" é só a conversa com você em que o cliente espera', () => {
    expect(needsOwner(conversation())).toBe(true)
    // Com a Luvela no controle, quem responde é ela.
    expect(needsOwner(conversation({ control: 'agent' }))).toBe(false)
    // Você já respondeu: ninguém espera.
    expect(needsOwner(conversation({ messages: [message('customer'), message('human')] }))).toBe(false)
  })

  it('a troca de quem responde não conta como mensagem: o cliente continua esperando', () => {
    const c = conversation({ events: [{ id: 'e1', control: 'human', time: '10:01', after: 'customer' }] })
    expect(needsOwner(c)).toBe(true)
  })
})

describe('contadores do menu', () => {
  it('contam conversas que esperam por você, nunca as mensagens que a Luvela já respondeu', () => {
    const conversations = [
      conversation({ id: 'a' }),
      conversation({ id: 'b', messages: [message('customer', 'm1'), message('customer', 'm2')], unread: 2 }),
      conversation({ id: 'c', control: 'agent', unread: 5 }),
      conversation({ id: 'd', messages: [message('customer'), message('agent')], unread: 3 }),
    ]
    expect(waitingForYou(conversations)).toBe(2)
  })

  it('as conversas de exemplo não entram', () => {
    expect(waitingForYou([conversation({ demo: true }), conversation({ id: 'b', demo: true })])).toBe(0)
  })

  it('dizem o número em palavras para quem usa leitor de tela', () => {
    expect(waitingForYouLabel(1)).toBe('1 precisa de você')
    expect(waitingForYouLabel(3)).toBe('3 precisam de você')
  })
})
