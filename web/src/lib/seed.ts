import type { Conversation } from './types'

const t = (h: number, m: number) => `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`

// Conversas de exemplo (marcadas com `demo`). A Luvela daqui segue a regra de verdade: não inventa horário, valor nem
// forma de pagamento que não estejam no cérebro; quando não sabe, diz que vai confirmar com a equipe. Também não manda
// lembrete nem cobrança por conta própria (as rotinas ainda não rodam): toda conversa começa pelo cliente.
// Uma de cada estado: a Luvela já respondeu (c1), o cliente espera a Luvela (c2) e o cliente espera você (c3).
export const seedConversations: Conversation[] = [
  {
    id: 'c1',
    name: 'Mariana Souza',
    phone: '+55 11 98765-4321',
    color: 'bg-violet-700',
    tag: 'Agendamento',
    control: 'agent',
    unread: 2,
    demo: true,
    messages: [
      { id: 'm1', from: 'customer', text: 'Oi! Vocês têm horário amanhã à tarde?', time: t(9, 12) },
      {
        id: 'm2',
        from: 'agent',
        text: 'Oi, Mariana! Vou ver os horários livres de amanhã à tarde e já te passo 😊',
        time: t(9, 12),
      },
      { id: 'm3', from: 'customer', text: 'Pode ser depois das 16h? 🙏', time: t(9, 14) },
      {
        id: 'm4',
        from: 'agent',
        text: 'Anotado! Assim que a equipe confirmar um horário depois das 16h, eu te aviso por aqui 😉',
        time: t(9, 14),
      },
    ],
  },
  {
    id: 'c2',
    name: 'Carlos Lima',
    phone: '+55 21 99876-1122',
    color: 'bg-sky-700',
    tag: 'Cobrança',
    control: 'agent',
    unread: 1,
    demo: true,
    messages: [{ id: 'm1', from: 'customer', text: 'Oi! Posso pagar a mensalidade no Pix?', time: t(8, 41) }],
  },
  {
    id: 'c3',
    name: 'Ana Beatriz',
    phone: '+55 31 97654-3388',
    color: 'bg-emerald-700',
    tag: 'Dúvida',
    control: 'human',
    unread: 1,
    demo: true,
    messages: [{ id: 'm1', from: 'customer', text: 'Vocês aceitam cartão em 3x?', time: t(10, 3) }],
  },
]
