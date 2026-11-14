import { describe, expect, it } from 'vitest'
import { conversationState, dayLine, homeConnectors, homeConversations, homeRoutines } from './home'
import type { Automation, Connector, Conversation } from './types'

const conversation = (overrides: Partial<Conversation>): Conversation => ({
  id: 'c',
  name: 'Cliente',
  phone: '',
  color: 'bg-sky-400',
  tag: 'Dúvida',
  control: 'agent',
  unread: 0,
  messages: [{ id: 'm1', from: 'customer', text: 'Oi?', time: '10:00' }],
  ...overrides,
})

const routine = (id: string, active: boolean): Automation => ({
  id,
  title: `Rotina ${id}`,
  description: '',
  schedule: 'Todo dia 5',
  channel: 'WhatsApp',
  active,
})

const tool = (id: Connector['id'], connected: boolean, comingSoon = false): Connector => ({
  id,
  name: id,
  description: '',
  feeds: '',
  connected,
  permission: 'read',
  proOnly: false,
  comingSoon,
})

describe('o que o Início mostra', () => {
  it('conversas: só de clientes de verdade, no máximo 3', () => {
    const all = [
      conversation({ id: 'exemplo', demo: true }),
      conversation({ id: 'a' }),
      conversation({ id: 'b' }),
      conversation({ id: 'c' }),
      conversation({ id: 'd' }),
    ]

    expect(homeConversations(all).map((c) => c.id)).toEqual(['a', 'b', 'c'])
    expect(homeConversations([conversation({ demo: true })])).toEqual([])
  })

  it('rotinas: as ligadas primeiro, no máximo 3', () => {
    const all = [routine('1', false), routine('2', true), routine('3', false), routine('4', true)]

    expect(homeRoutines(all).map((a) => a.id)).toEqual(['2', '4', '1'])
  })

  it('conexões: as conectadas primeiro, sem as que ainda não existem, no máximo 3', () => {
    const all = [
      tool('site', false),
      tool('gmail', false, true),
      tool('whatsapp', true),
      tool('google_maps', false),
      tool('payments', true),
    ]

    expect(homeConnectors(all).map((c) => c.id)).toEqual(['whatsapp', 'payments', 'site'])
  })

  it('o estado de uma conversa é o mesmo da tela Conversas', () => {
    expect(conversationState(conversation({ control: 'human' }), false)).toBe('Precisa de você')
    expect(conversationState(conversation({ control: 'agent' }), true)).toBe('Luvela respondendo…')
    expect(conversationState(conversation({ control: 'agent' }), false)).toBe('Luvela cuidando')
    const answered = conversation({
      control: 'human',
      messages: [
        { id: 'm1', from: 'customer', text: 'Oi?', time: '10:00' },
        { id: 'm2', from: 'human', text: 'Oi!', time: '10:01' },
      ],
    })
    expect(conversationState(answered, false)).toBe('Você respondeu')
    expect(conversationState(conversation({ control: 'human', messages: [] }), false)).toBe('Com você')
  })

  it('a linha do dia, enquanto o resumo não chega', () => {
    expect(dayLine(new Date(2026, 10, 8, 12))).toBe('Domingo, 8 de novembro')
    expect(dayLine(new Date(2026, 0, 1, 12))).toBe('Quinta-feira, 1 de janeiro')
  })
})
