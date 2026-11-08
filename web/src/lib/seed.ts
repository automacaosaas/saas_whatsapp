import type { AppState, BrainLayer, Connector, Conversation } from './types'

export const seedConnectors: Connector[] = [
  {
    id: 'site',
    name: 'Site e links',
    description: 'O agente lê seu site, cardápio, catálogo ou qualquer link público.',
    feeds: 'Identidade',
    connected: false,
    permission: 'read',
    proOnly: false,
  },
  {
    id: 'google_maps',
    name: 'Google Maps',
    description: 'Endereço, horários, fotos e avaliações do seu Perfil da Empresa.',
    feeds: 'Identidade',
    connected: false,
    permission: 'read',
    proOnly: false,
  },
  {
    id: 'whatsapp',
    name: 'WhatsApp Business',
    description: 'O agente atende, confirma horários e envia cobranças pelo número oficial.',
    feeds: 'Canais e Clientes',
    connected: false,
    permission: 'approve',
    proOnly: true,
  },
  {
    id: 'payments',
    name: 'Pagamentos',
    description: 'Asaas, Mercado Pago ou Stripe: boletos, Pix e assinaturas renovadas.',
    feeds: 'Financeiro',
    connected: false,
    permission: 'suggest',
    proOnly: true,
  },
  {
    id: 'gmail',
    name: 'Gmail',
    description: 'Contatos que chegam por e-mail entram no mesmo fluxo de atendimento.',
    feeds: 'Canais',
    connected: false,
    permission: 'suggest',
    proOnly: true,
    comingSoon: true,
  },
  {
    id: 'instagram',
    name: 'Instagram',
    description: 'Mensagens diretas e comentários respondidos pelo agente.',
    feeds: 'Canais',
    connected: false,
    permission: 'suggest',
    proOnly: true,
    comingSoon: true,
  },
]

export const seedBrain = (companyName: string): BrainLayer[] => [
  {
    id: 'identity',
    title: 'Identidade',
    description: 'O que a empresa faz, serviços, preços, horários e jeito de falar.',
    facts: [`Nome: ${companyName}`],
  },
  {
    id: 'channels',
    title: 'Canais',
    description: 'Por onde os clientes chegam: WhatsApp, e-mail, site.',
    facts: [],
  },
  {
    id: 'customers',
    title: 'Clientes',
    description: 'Quem são, o que já pediram e o que está pendente.',
    facts: [],
  },
  {
    id: 'finance',
    title: 'Financeiro',
    description: 'Cobranças, assinaturas, vencimentos e quem está em dia.',
    facts: [],
  },
  {
    id: 'routines',
    title: 'Rotinas',
    description: 'O que o agente faz sozinho, todo dia, sem você pedir.',
    facts: [],
  },
]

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

export const emptyState: AppState = {
  user: null,
  company: null,
  plan: 'free',
  mode: 'auto',
  connectors: seedConnectors,
  conversations: seedConversations,
  automations: [],
  threads: [],
  brain: seedBrain('Sua empresa'),
}
