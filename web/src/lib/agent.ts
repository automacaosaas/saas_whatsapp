// Respostas de demonstração para a tela de Conversas (clientes no WhatsApp).
// O agente do chat com o dono roda no backend; este arquivo só cobre a simulação do celular.

export const uid = () => Math.random().toString(36).slice(2, 10)
export const now = () => new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })

const has = (text: string, ...words: string[]) => {
  const t = text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
  return words.some((w) => t.includes(w))
}

export function replyToCustomer(text: string, company: string): string {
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
