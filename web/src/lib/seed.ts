import type { Conversation } from './types'

const t = (h: number, m: number) => `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`

export const seedConversations: Conversation[] = [
  {
    id: 'c1',
    name: 'Mariana Souza',
    phone: '+55 11 98765-4321',
    color: 'bg-rose-400',
    tag: 'Agendamento',
    control: 'agent',
    unread: 2,
    messages: [
      { id: 'm1', from: 'customer', text: 'Oi! Vocês têm horário amanhã à tarde?', time: t(9, 12) },
      {
        id: 'm2',
        from: 'agent',
        text: 'Oi, Mariana! Temos às 14h e às 16h30. Qual fica melhor pra você?',
        time: t(9, 12),
      },
      { id: 'm3', from: 'customer', text: '16h30 por favor 🙏', time: t(9, 14) },
      {
        id: 'm4',
        from: 'agent',
        text: 'Prontinho, agendado amanhã às 16h30. Te mando um lembrete 2h antes 😉',
        time: t(9, 14),
      },
    ],
  },
  {
    id: 'c2',
    name: 'Carlos Lima',
    phone: '+55 21 99876-1122',
    color: 'bg-sky-400',
    tag: 'Cobrança',
    control: 'agent',
    unread: 0,
    messages: [
      {
        id: 'm1',
        from: 'agent',
        text: 'Oi, Carlos! Sua mensalidade de novembro vence hoje. Segue o Pix copia e cola 👇',
        time: t(8, 0),
      },
      { id: 'm2', from: 'customer', text: 'Consigo pagar só sexta, pode ser?', time: t(8, 41) },
    ],
  },
  {
    id: 'c3',
    name: 'Ana Beatriz',
    phone: '+55 31 97654-3388',
    color: 'bg-amber-400',
    tag: 'Dúvida',
    control: 'human',
    unread: 1,
    messages: [
      { id: 'm1', from: 'customer', text: 'Vocês aceitam cartão em 3x?', time: t(10, 3) },
    ],
  },
]
