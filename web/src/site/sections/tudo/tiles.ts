/**
 * As seis tarefas de "Tudo o que ela faz" (spec v2, 2.4), no presente. Cada uma tem um azulejo com o objeto de verdade
 * (os objetos são desenho, `aria-hidden`): `alt` é a frase que o leitor de tela ouve no lugar do objeto.
 * Modelos com marcadores: passam por `fill()` na hora de mostrar.
 */
import { AGENDA, EMPRESAS, NOTA, PESSOAS, PIX } from '../../data/cenario'

export type TileId = '01' | '02' | '03' | '04' | '05' | '06'

export interface TileCopy {
  readonly n: TileId
  readonly title: string
  /**
   * O nome curto no marcador da vitrine (a partir de 1024 px). Fica sempre dentro do título (WCAG 2.5.3, o rótulo à
   * vista está no nome): o nome acessível do botão é o título inteiro.
   */
  readonly short: string
  readonly lines: readonly [string, string]
  readonly alt: string
}

/** As duas mensagens do azulejo 01. */
export const ATENDE = { pergunta: 'Vocês abrem sábado?', resposta: 'Abrimos, das 9h às 13h.' } as const

/** O aviso do azulejo 05. */
export const AVISO = { titulo: 'Ligar para o fornecedor', motivo: 'Você me pediu para lembrar hoje às 9h.' } as const

/** O perfil do azulejo 06. */
export const PERFIL = { nome: EMPRESAS.studioBela.nome, estado: 'Aberto agora · fecha às 19h' } as const

/** O que o leitor de tela ouve no azulejo 04, em cada face da nota. */
export const NOTA_ALT = {
  papel: `Uma nota fiscal impressa: ${NOTA.numero}, ${NOTA.fornecedor}, total ${NOTA.valor}.`,
  lida: `A nota lida: fornecedor ${NOTA.fornecedor}, valor ${NOTA.valor}, vence ${NOTA.vence}.`,
} as const

export type NotaFace = keyof typeof NOTA_ALT

/** O interruptor do azulejo 04. */
export const NOTA_SWITCH = { group: 'Nota fiscal', papel: 'Papel', lida: 'Lida' } as const

/** Os nomes da lista e dos controles da vitrine (as setas e o pausar só mostram o ícone). */
export const VITRINE = {
  list: 'As seis tarefas',
  pager: 'Escolher a tarefa',
  prev: 'Tarefa anterior',
  next: 'Próxima tarefa',
  pause: 'Pausar a troca automática',
  play: 'Retomar a troca automática',
} as const

/** Quanto tempo cada tarefa fica no centro antes de a vitrine passar à próxima (o `vt-fill` do site.css usa o mesmo). */
export const VITRINE_DWELL_MS = 5000

export const TILES: readonly TileCopy[] = [
  {
    n: '01',
    short: 'Atende',
    title: 'Atende seus clientes',
    lines: ['Responde no WhatsApp da sua empresa, do seu jeito.', 'E sempre diz que é uma IA.'],
    alt: `Duas mensagens: a cliente pergunta “${ATENDE.pergunta}” e {a nome}, que avisa que é uma IA, responde “${ATENDE.resposta}”`,
  },
  {
    n: '02',
    short: 'Agenda',
    title: 'Organiza a agenda',
    lines: ['Marca, remarca e confirma os horários.', 'Você vê o dia inteiro num lugar só.'],
    alt: `Uma página de agenda de sexta, dia ${AGENDA.dia}: 9h, ${PESSOAS.carlos.nome}; 14h, ${PESSOAS.marina.nome}; 16h30, livre.`,
  },
  {
    n: '03',
    short: 'Pix',
    title: 'Cobra no Pix',
    lines: ['Gera a cobrança e envia para o cliente.', 'O dinheiro cai direto na sua conta.'],
    alt: `Uma cobrança no Pix de ${PIX.valor}, com QR code.`,
  },
  {
    n: '04',
    short: 'Notas',
    title: 'Lê as notas fiscais',
    lines: ['Foto, PDF ou XML: ela lê e guarda.', 'E deixa o pacote do contador pronto.'],
    alt: NOTA_ALT.papel,
  },
  {
    n: '05',
    short: 'Lembra',
    title: 'Lembra e avisa',
    lines: ['Lembra na hora certa e fica de olho.', 'Só te chama quando algo precisa de você.'],
    alt: `Um aviso {da nome}: ${AVISO.titulo.toLowerCase()}, com os botões Feito e Adiar.`,
  },
  {
    n: '06',
    short: 'Vitrine',
    title: 'Cuida da sua vitrine',
    lines: ['Mantém seu perfil no Google em dia.', 'E prepara os posts do Instagram para você aprovar.'],
    alt: `O perfil ${EMPRESAS.studioBela.de} no Google, aberto até as 19h, e um post pronto para o Instagram.`,
  },
]
