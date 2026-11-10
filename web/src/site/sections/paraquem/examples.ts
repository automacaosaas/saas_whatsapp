/**
 * Os três cartões de exemplo do 02 (docs/MIRA_SITE.md, seção 4.4). Pessoas e empresas fictícias; os recibos seguem o
 * formato do app e as datas batem com o dia da semana (os pedidos foram feitos na segunda, 9 nov 2026).
 */
import type { PersonaId } from '../../data/personas'

export interface ExampleCard {
  readonly persona: Exclude<PersonaId, 'paula'>
  readonly ask: string
  readonly receipt: string
  /** O pedido veio por áudio (a duração aparece no balão, com a marca "por voz"). */
  readonly voice?: string
}

export const EXAMPLE_CARDS: readonly ExampleCard[] = [
  {
    persona: 'carla',
    ask: 'me lembra de comprar esmalte na quinta de manhã',
    receipt: 'Lembrete marcado: comprar esmalte · qui., 12 nov, 9h',
  },
  {
    persona: 'antonio',
    ask: 'anota que no domingo o delivery vai até as 22h',
    receipt: 'Anotei no Cérebro: aos domingos, o delivery vai até as 22h',
  },
  {
    persona: 'rafa',
    ask: 'me lembra de cobrar a mensalidade do Lucas dia 5',
    receipt: 'Lembrete marcado: cobrar a mensalidade do Lucas · sáb., 5 dez, 9h',
    voice: '0:05',
  },
]
