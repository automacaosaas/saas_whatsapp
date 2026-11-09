import type { Connector, ConnectorId } from './types'

/**
 * Rotina pronta para começar com um toque: o pedido vai para o chat, eu monto a rotina e você aprova (nada é guardado
 * sem o seu ok). Usada no vazio da tela Rotinas e, depois, na aba Rotinas do Início.
 */
export interface RoutineSuggestion {
  id: string
  /** Nome curto do cartão. */
  title: string
  /** Quando ela roda, em palavras. */
  schedule: string
  /** O pedido completo que eu recebo no chat. */
  prompt: string
  /** Canal da rotina: a conexão de que ela precisa. */
  channel: ConnectorId
}

// Pedidos que viram uma proposta de rotina para você aprovar. Nenhum texto promete que ela já roda: as rotinas
// aprovadas ficam guardadas e só começam a rodar quando o canal estiver conectado de verdade. Nada de avaliações do
// Google aqui: sem a integração, eu não leio as avaliações (o Início segue a mesma regra).
export const routineSuggestions: RoutineSuggestion[] = [
  {
    id: 'cobrar-atrasados',
    title: 'Cobrar quem atrasou',
    schedule: 'Todo dia 5',
    prompt: 'Cobre quem está atrasado todo dia 5',
    channel: 'whatsapp',
  },
  {
    id: 'lembrar-horario',
    title: 'Lembrar o cliente do horário',
    schedule: '1 dia antes',
    prompt: 'Lembre os clientes 1 dia antes do horário',
    channel: 'whatsapp',
  },
  {
    id: 'chamar-quem-sumiu',
    title: 'Chamar quem sumiu',
    schedule: 'Toda segunda',
    prompt: 'Toda segunda, mande um oi para os clientes que não aparecem há 2 meses',
    channel: 'whatsapp',
  },
]

/**
 * Até `limit` sugestões, primeiro as que usam um canal já conectado. Canal que ainda não existe (em breve) fica de fora:
 * ninguém começa uma rotina que não tem como valer.
 */
export function pickRoutineSuggestions(
  connectors: Connector[],
  limit = 3,
  all: RoutineSuggestion[] = routineSuggestions,
): RoutineSuggestion[] {
  const byId = new Map(connectors.map((c) => [c.id, c]))
  const usable = all.filter((s) => !byId.get(s.channel)?.comingSoon)
  const ready = usable.filter((s) => byId.get(s.channel)?.connected)
  const rest = usable.filter((s) => !byId.get(s.channel)?.connected)
  return [...ready, ...rest].slice(0, Math.max(0, limit))
}
