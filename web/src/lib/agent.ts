// Regras locais da tela de Conversas (clientes no WhatsApp): o plano B quando a Luvela não responde pelo servidor.
// São as mesmas regras do modo demonstração do backend e, como lá, só afirmam o que está no cérebro.
import type { BrainLayer, LayerId } from './types'

export const uid = () => Math.random().toString(36).slice(2, 10)
export const now = () => new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })

const norm = (text: string) =>
  text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')

const has = (text: string, ...words: string[]) => {
  const t = norm(text)
  return words.some((w) => t.includes(w))
}

/** Só o que pode ir para um cliente: uma informação marcada como interna fica entre a Luvela e o dono. */
function publicFacts(brain: BrainLayer[], layer: LayerId): string[] {
  const found = brain.find((l) => l.id === layer)
  if (!found) return []
  return found.items ? found.items.filter((item) => item.visibility !== 'internal').map((item) => item.text) : found.facts
}

const factAbout = (brain: BrainLayer[], layer: LayerId, ...words: string[]) =>
  publicFacts(brain, layer).find((fact) => has(fact, ...words))

// Origens que são o próprio dono falando (ensinou, corrigiu, confirmou ou contou no cadastro).
const OWNER_SOURCES = new Set(['owner', 'owner_edit', 'signup', 'agent'])

/**
 * Como pagar, só quando é seguro repetir para um cliente: uma informação só, pública e que veio do dono. Duas
 * informações diferentes (dois Pix, por exemplo) ou uma que não veio dele: a equipe confirma.
 */
function paymentFact(brain: BrainLayer[], ...words: string[]): string | undefined {
  const finance = brain.find((l) => l.id === 'finance')
  if (!finance) return undefined
  if (!finance.items) {
    const found = finance.facts.filter((fact) => has(fact, ...words))
    return found.length === 1 ? found[0] : undefined
  }
  const found = finance.items.filter((item) => item.visibility !== 'internal' && has(item.text, ...words))
  return found.length === 1 && OWNER_SOURCES.has(found[0].source) ? found[0].text : undefined
}

// "É um robô?", "Estou falando com uma pessoa?", "Você é uma IA?": a mesma regra de demo_agent.py, no servidor.
const ASKS_IF_HUMAN = new RegExp(
  [
    String.raw`\b(robo|robozinho|bot|chatbot)\b`,
    String.raw`\b(inteligencia artificial|assistente virtual|atendente virtual|ser humano|pessoa de verdade|pessoa real|gente de verdade)\b`,
    String.raw`\b(voce|vc|tu|isso|aqui)\s+(e|eh)\s+(um\s+|uma\s+)?(pessoa|humano|humana|ia|real|de verdade)\b`,
    String.raw`\b(e|eh)\s+(um|uma)\s+ia\b`,
    String.raw`\bfalando com\s+(quem|um robo|uma ia|um humano|uma pessoa|alguem de verdade)\b`,
    String.raw`\bcom quem (eu )?(falo|to falando|estou falando)\b`,
    String.raw`\bquem (e|eh) (voce|vc)\b`,
    String.raw`\bquem (esta|ta) (falando|respondendo)\b`,
  ].join('|'),
)

/** Quem pergunta se está falando com uma pessoa ouve a verdade: a Luvela é a assistente virtual (uma IA) da empresa. */
export function asksIfHuman(text: string): boolean {
  return ASKS_IF_HUMAN.test(norm(text))
}

export function replyToCustomer(text: string, company: string, brain: BrainLayer[] = []): string {
  // A Luvela nunca se passa por pessoa: perguntada, diz que é a assistente virtual e oferece alguém da equipe.
  if (asksIfHuman(text)) {
    return `Sou a assistente virtual da ${company}, uma inteligência artificial. Se preferir falar com alguém da equipe, é só me dizer que eu chamo 🙂`
  }
  // Sem o servidor, as regras locais não procuram o preço no Cérebro: não prometem passar valores, confirmam com a equipe.
  if (has(text, 'preco', 'valor', 'quanto')) return 'Vou confirmar o valor com a equipe e já te falo 🙂'
  if (has(text, 'horario', 'agenda', 'amanha', 'hoje')) return 'Vou ver os horários livres e já te passo. Prefere de manhã ou à tarde?'
  if (has(text, 'pagar', 'pix', 'boleto')) {
    const fact = paymentFact(brain, 'pix', 'boleto')
    return fact ? `Claro! ${fact} 😉` : 'Vou confirmar com a equipe as formas de pagamento e já te falo 😉'
  }
  if (has(text, 'cartao', 'parcel')) {
    const fact = factAbout(brain, 'finance', 'cartao', 'parcel')
    return fact ? `Sobre o cartão: ${fact} 💳` : 'Vou confirmar com a equipe as condições no cartão e já te falo 💳'
  }
  if (has(text, 'endereco', 'onde fica', 'local')) {
    const fact = factAbout(brain, 'identity', 'endereco', 'rua ', 'avenida', 'av.')
    return fact ? `${fact} 📍` : `Vou confirmar o endereço da ${company} com a equipe e já te mando 📍`
  }
  return 'Entendi! Já te respondo com todos os detalhes 🙂'
}

export const customerSamples = [
  'Qual o valor da limpeza?',
  'Tem horário hoje?',
  'Onde fica o endereço de vocês?',
  'Posso pagar no Pix?',
  'Vocês parcelam no cartão?',
]
