/**
 * O cenário de faz de conta da página (spec v2, seção 4.6): as empresas e as pessoas que aparecem nas cenas de "A Luvela
 * em ação" e nos objetos físicos. Um arquivo só: trocar um nome é trocar aqui. Nenhum deles é cliente de verdade, e a
 * página nunca diz que é.
 */

export const EMPRESAS = {
  studioBela: { nome: 'Studio Bela', ramo: 'salão', artigo: 'o', de: 'do Studio Bela' },
  doceMaria: { nome: 'Doce Maria', ramo: 'confeitaria', artigo: 'a', de: 'da Doce Maria' },
  cantinaDaPraca: { nome: 'Cantina da Praça', ramo: 'restaurante', artigo: 'a', de: 'da Cantina da Praça' },
  clinicaSorriso: { nome: 'Clínica Sorriso', ramo: 'clínica', artigo: 'a', de: 'da Clínica Sorriso' },
  petDaVila: { nome: 'Pet da Vila', ramo: 'banho e tosa', artigo: 'o', de: 'do Pet da Vila' },
  /** O fornecedor da nota fiscal (cena 3 e o objeto `NotaFiscal`). */
  hortifrutiBomDia: { nome: 'Hortifruti Bom Dia', ramo: 'fornecedor', artigo: 'o', de: 'do Hortifruti Bom Dia' },
} as const

export type EmpresaId = keyof typeof EMPRESAS

export const PESSOAS = {
  marina: { nome: 'Marina', celular: 'Celular da Marina' },
  juliana: { nome: 'Juliana', celular: 'Celular da Juliana' },
  carlos: { nome: 'Carlos', celular: 'Celular do Carlos' },
  renata: { nome: 'Renata', celular: 'Celular da Renata' },
  /** O cachorro da Renata. */
  thor: { nome: 'Thor' },
} as const

/** O rótulo do celular do dono (o visitante), em todas as cenas. */
export const SEU_CELULAR = 'Seu celular'
/** O rótulo do outro celular na cena da nota fiscal. */
export const CELULAR_DO_FORNECEDOR = 'Celular do fornecedor'

/** Como a Luvela se identifica para quem fala com a empresa: toda primeira mensagem dela leva esta expressão. */
export const IDENTIDADE_IA = 'assistente virtual (IA)'
/** O subtítulo do cabeçalho da conversa do cliente. */
export const CABECALHO_IA = 'Luvela · assistente virtual (IA)'
/** A etiqueta acima de um balão da Luvela fora das cenas (azulejo 01). */
export const ETIQUETA_IA = 'Luvela · IA'

/** A nota fiscal de faz de conta (o objeto `NotaFiscal`, a cena 3 e o azulejo 04 mostram os mesmos dados). */
export const NOTA = {
  numero: 'NF-e 4821',
  arquivo: 'NF-e 4821.pdf',
  fornecedor: EMPRESAS.hortifrutiBomDia.nome,
  entrega: 'Entrega 12/11',
  valor: 'R$ 486,90',
  vence: '20 nov',
} as const

/** A cobrança no Pix de faz de conta (cena 2 e o azulejo 03). */
export const PIX = { recebedor: EMPRESAS.doceMaria.nome, valor: 'R$ 180,00', pagador: PESSOAS.juliana.nome } as const

/**
 * A página de agenda de faz de conta (herói e azulejo 02): sexta, dia 13. As datas da página são de novembro de 2026
 * (a nota é entregue em 12/11 e vence em 20 nov), e nesse mês a sexta é o dia 13.
 */
export const AGENDA = {
  diaDaSemana: 'sex.',
  dia: '13',
  linhas: [
    { time: '9h', who: PESSOAS.carlos.nome },
    { time: '14h', who: PESSOAS.marina.nome, state: 'marcado' },
    { time: '16h30', who: 'livre', state: 'livre' },
  ],
} as const
