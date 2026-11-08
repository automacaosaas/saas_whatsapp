// Agente simulado. Mantém o mesmo formato de resposta que o agente real (Claude com ferramentas)
// vai devolver pelo backend: um texto e, quando houver ação, uma proposta para o dono aprovar.
import type { AppState, ChatMessage, ConnectorId, Proposal } from './types'

export const uid = () => Math.random().toString(36).slice(2, 10)
export const now = () =>
  new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })

const has = (text: string, ...words: string[]) => {
  const t = text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
  return words.some((w) => t.includes(w))
}

const isConnected = (state: AppState, id: ConnectorId) =>
  state.connectors.find((c) => c.id === id)?.connected ?? false

const needsConnector = (state: AppState, id: ConnectorId, label: string): ChatMessage | null => {
  if (isConnected(state, id)) return null
  return {
    id: uid(),
    role: 'assistant',
    text: `Consigo fazer isso, mas antes preciso que você conecte o ${label}. É rápido e você escolhe exatamente o que eu posso fazer nele.`,
    proposal: {
      kind: 'connect',
      title: `Conectar ${label}`,
      steps: ['Você autoriza o acesso', 'Escolhe o nível de permissão', 'Eu volto aqui e monto a automação'],
      connectorId: id,
      status: 'pending',
    },
  }
}

const automation = (
  title: string,
  description: string,
  schedule: string,
  channel: string,
  steps: string[],
): Proposal => ({
  kind: 'automation',
  title,
  steps,
  automation: { title, description, schedule, channel },
  status: 'pending',
})

export function respond(text: string, state: AppState): ChatMessage {
  const company = state.company?.name ?? 'sua empresa'
  const urlMatch = text.match(/https?:\/\/[^\s]+|[\w-]+\.(com|com\.br|net|app|site|io)(\/[^\s]*)?/i)

  if (urlMatch || has(text, 'site', 'link', 'cerebro', 'leia', 'ler ')) {
    return {
      id: uid(),
      role: 'assistant',
      text: urlMatch
        ? `Vou ler ${urlMatch[0]} e organizar o que eu encontrar no cérebro da ${company}: serviços, preços, horários e o jeito de vocês falarem.`
        : `Me manda o link do site (ou do Google Maps) da ${company} que eu leio tudo e monto o cérebro em camadas.`,
      proposal: urlMatch
        ? {
            kind: 'brain',
            title: 'Montar o cérebro a partir do site',
            url: urlMatch[0],
            steps: ['Ler as páginas públicas', 'Separar serviços, preços e horários', 'Guardar na camada Identidade'],
            status: 'pending',
          }
        : undefined,
    }
  }

  if (has(text, 'cobr', 'boleto', 'pix', 'mensalidade', 'pagamento', 'atrasad', 'vencid')) {
    const missing = needsConnector(state, 'whatsapp', 'WhatsApp')
    if (missing) return missing
    const day = text.match(/dia\s*(\d{1,2})/i)?.[1] ?? '5'
    return {
      id: uid(),
      role: 'assistant',
      text: `Montei a rotina de cobrança. Nada sai sem a sua aprovação nesta primeira vez.`,
      proposal: automation(
        `Cobrança mensal no dia ${day}`,
        'Envia o boleto ou Pix para quem tem mensalidade em aberto e lembra de novo 2 dias depois.',
        `Todo dia ${day}, às 9h`,
        'WhatsApp',
        [
          `Dia ${day} às 9h: encontro quem está com a mensalidade em aberto`,
          'Envio a mensagem com o boleto ou Pix',
          'Sem pagamento em 2 dias: mando um lembrete gentil',
          'Pediu para pagar depois: te aviso antes de responder',
        ],
      ),
    }
  }

  if (has(text, 'lembr', 'consulta', 'agend', 'horario', 'confirm')) {
    const missing = needsConnector(state, 'whatsapp', 'WhatsApp')
    if (missing) return missing
    return {
      id: uid(),
      role: 'assistant',
      text: 'Boa! Lembrete reduz muita falta. Assim que eu faria:',
      proposal: automation(
        'Lembrete 1 dia antes do horário',
        'Confirma o horário com o cliente e libera a vaga se ele cancelar.',
        'Todo dia, às 10h',
        'WhatsApp',
        [
          'Todo dia às 10h vejo os horários de amanhã',
          'Mando mensagem pedindo confirmação',
          'Cancelou: libero a vaga e te aviso',
          'Não respondeu até 18h: mando um último lembrete',
        ],
      ),
    }
  }

  if (has(text, 'avalia', 'google', 'review', 'estrela')) {
    const missing = needsConnector(state, 'google_maps', 'Google Maps')
    if (missing) return missing
    return {
      id: uid(),
      role: 'assistant',
      text: 'Posso cuidar das avaliações do Google para você:',
      proposal: automation(
        'Responder avaliações do Google',
        'Agradece avaliações positivas e te avisa das negativas antes de responder.',
        'Assim que chegar uma avaliação',
        'Google Maps',
        [
          '4 ou 5 estrelas: agradeço com o tom da empresa',
          '3 estrelas ou menos: escrevo um rascunho e espero você aprovar',
          'Toda segunda: te mando um resumo da semana',
        ],
      ),
    }
  }

  if (has(text, 'responde', 'atend', 'whatsapp', 'mensage', 'cliente')) {
    const missing = needsConnector(state, 'whatsapp', 'WhatsApp')
    if (missing) return missing
    return {
      id: uid(),
      role: 'assistant',
      text: 'Já estou atendendo pelo WhatsApp. Você acompanha tudo em Conversas e pode assumir qualquer conversa com um toque.',
    }
  }

  return {
    id: uid(),
    role: 'assistant',
    text: `Sou o agente da ${company}. Posso ler seu site e montar o cérebro da empresa, atender clientes no WhatsApp, cobrar mensalidades, confirmar horários e responder avaliações do Google. Me diz o que você quer resolver primeiro.`,
  }
}

/** Resposta do agente para um cliente final na tela de Conversas. */
export function replyToCustomer(text: string, state: AppState): string {
  const company = state.company?.name ?? 'a gente'
  if (has(text, 'preco', 'valor', 'quanto')) return 'Te passo os valores agora mesmo! Qual serviço você quer?'
  if (has(text, 'horario', 'agenda', 'amanha', 'hoje')) return 'Tenho horário amanhã às 10h, 14h e 16h30. Qual prefere?'
  if (has(text, 'pagar', 'pix', 'boleto')) return 'Claro! Vou te mandar o Pix copia e cola em seguida 😉'
  if (has(text, 'cartao', 'parcel')) return 'Aceitamos cartão em até 3x sem juros 💳'
  if (has(text, 'endereco', 'onde fica', 'local')) return `Te mando a localização da ${company} no Maps agora 📍`
  return 'Entendi! Já te respondo com todos os detalhes 🙂'
}

export const customerSamples = [
  'Qual o valor da limpeza?',
  'Tem horário hoje?',
  'Onde fica o endereço de vocês?',
  'Posso pagar no Pix?',
  'Vocês parcelam no cartão?',
]
