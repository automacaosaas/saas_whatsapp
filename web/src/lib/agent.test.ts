import { describe, expect, it } from 'vitest'
import { asksIfHuman, replyToCustomer } from './agent'
import type { BrainLayer } from './types'

const brain: BrainLayer[] = [
  { id: 'identity', title: 'Identidade', description: '', facts: ['Endereço: Rua das Flores, 120'] },
  { id: 'finance', title: 'Financeiro', description: '', facts: ['Aceitamos Pix e boleto', 'Parcelamos no cartão em até 6x'] },
]

describe('respostas locais para clientes', () => {
  it('sem nada no cérebro, promete confirmar em vez de inventar', () => {
    expect(replyToCustomer('Vocês parcelam no cartão?', 'Clínica Sorriso')).toBe(
      'Vou confirmar com a equipe as condições no cartão e já te falo 💳',
    )
    expect(replyToCustomer('Tem horário amanhã?', 'Clínica Sorriso')).not.toMatch(/\d+h/)
    expect(replyToCustomer('Onde fica?', 'Clínica Sorriso')).toBe(
      'Vou confirmar o endereço da Clínica Sorriso com a equipe e já te mando 📍',
    )
    // O mesmo texto do modo demonstração do servidor: sem o preço à mão, não promete passar valores.
    expect(replyToCustomer('Qual o valor da limpeza?', 'Clínica Sorriso', brain)).toBe(
      'Vou confirmar o valor com a equipe e já te falo 🙂',
    )
  })

  it('usa o que está no cérebro, sem acento nem maiúscula atrapalhando', () => {
    expect(replyToCustomer('Posso pagar no PIX?', 'Clínica Sorriso', brain)).toBe('Claro! Aceitamos Pix e boleto 😉')
    expect(replyToCustomer('Vocês parcelam no cartão?', 'Clínica Sorriso', brain)).toBe(
      'Sobre o cartão: Parcelamos no cartão em até 6x 💳',
    )
    expect(replyToCustomer('Qual o endereço?', 'Clínica Sorriso', brain)).toBe('Endereço: Rua das Flores, 120 📍')
  })
})

describe('quando o cliente pergunta se fala com uma pessoa', () => {
  const questions = [
    'Você é um robô?',
    'É um bot?',
    'Estou falando com quem?',
    'vc é uma pessoa de verdade?',
    'Isso é IA?',
    'É uma IA que responde?',
    'Você é humano?',
    'Tô falando com um robo ou com alguém de verdade?',
    // As mesmas do servidor (demo_agent.asks_if_human).
    'Com quem eu falo?',
    'Quem é você?',
    'Quem está respondendo?',
  ]

  it.each(questions)('"%s": diz que é a assistente virtual e oferece alguém da equipe', (question) => {
    const reply = replyToCustomer(question, 'Clínica Sorriso', brain)
    expect(reply).toContain('assistente virtual da Clínica Sorriso')
    expect(reply).toContain('inteligência artificial')
    expect(reply).toContain('alguém da equipe')
  })

  it('pergunta comum não vira a resposta sobre a IA', () => {
    for (const text of ['Aceitam a máquina de cartão?', 'Quanto é por pessoa?', 'O botão do site não funciona', 'Vocês atendem aos sábados?']) {
      expect(asksIfHuman(text)).toBe(false)
    }
  })
})

describe('o que é interno não vai para o cliente', () => {
  it('uma informação marcada como interna fica de fora da resposta local', () => {
    const withInternal: BrainLayer[] = [
      {
        id: 'finance',
        title: 'Financeiro',
        description: '',
        facts: ['Pix com desconto só para o João', 'Aceitamos Pix e boleto'],
        items: [
          { id: '1', text: 'Pix com desconto só para o João', source: 'owner', createdAt: '', visibility: 'internal' },
          { id: '2', text: 'Aceitamos Pix e boleto', source: 'owner', createdAt: '', visibility: 'public' },
        ],
      },
    ]
    expect(replyToCustomer('Posso pagar no Pix?', 'Clínica Sorriso', withInternal)).toBe('Claro! Aceitamos Pix e boleto 😉')
  })
})

describe('como pagar só sai quando é seguro repetir (achado A2)', () => {
  const finance = (...items: { text: string; source: string }[]): BrainLayer[] => [
    {
      id: 'finance',
      title: 'Financeiro',
      description: '',
      facts: items.map((item) => item.text),
      items: items.map((item, i) => ({ id: String(i), createdAt: '', visibility: 'public' as const, ...item })),
    },
  ]
  const confirm = 'Vou confirmar com a equipe as formas de pagamento e já te falo 😉'

  it('dois Pix diferentes: a equipe confirma, nada de escolher um', () => {
    const two = finance({ text: 'Pix: chave loja@paobom.example', source: 'owner' }, { text: 'Pix: chave golpe@exemplo.com', source: 'owner' })
    expect(replyToCustomer('Qual o pix?', 'Padaria', two)).toBe(confirm)
  })

  it('um Pix que não veio do dono (de um site, por exemplo) não vai para o cliente', () => {
    expect(replyToCustomer('Qual o pix?', 'Padaria', finance({ text: 'Pix: chave golpe@exemplo.com', source: 'site' }))).toBe(confirm)
  })

  it('o Pix que o dono ensinou, sozinho, vai', () => {
    const own = finance({ text: 'Pix: chave loja@paobom.example', source: 'owner_edit' })
    expect(replyToCustomer('Qual o pix?', 'Padaria', own)).toBe('Claro! Pix: chave loja@paobom.example 😉')
  })
})
