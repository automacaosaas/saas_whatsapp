import { CELULAR_DO_FORNECEDOR, EMPRESAS, IDENTIDADE_IA, NOTA, PESSOAS, PIX, SEU_CELULAR } from '../../data/cenario'

/**
 * Os cinco roteiros de "A Luvela em ação" (spec v2, 3.1), como dados: nada de rede, nada de IA, nada guardado. Cada
 * situação tem dois celulares: `cliente` (o de quem fala com a empresa) e `dono` (o app da Luvela, o do visitante).
 *
 * Um roteiro tem quatro trechos:
 * - `historico`: o que já está na conversa do cliente desde o primeiro quadro;
 * - `entrada`: toca sozinha, mensagem por mensagem, e termina no cartão em que a Luvela pede o ok (menos de 5 s);
 * - `aceito`: o que acontece depois do toque em Marcar ou Enviar (o primeiro passo é o recibo, no lugar do cartão);
 * - `recusado`: o que acontece depois de "Agora não".
 *
 * `at` é o instante do passo, em ms desde o começo do trecho; `typing`, quanto tempo os três pontinhos aparecem antes
 * (só a Luvela digita). As regras que todo roteiro segue estão em scenes.test.ts.
 */

export const SCENE_IDS = ['horario', 'pix', 'nota', 'lembrete', 'sumiu'] as const
export type SceneId = (typeof SCENE_IDS)[number]

/** `cliente`: o celular de quem fala com a empresa. `dono`: o celular do dono, com o app da Luvela. */
export type PhoneId = 'cliente' | 'dono'

/** Quem fala: a Luvela ou a outra pessoa da conversa (cliente, paciente, fornecedor). */
export type Speaker = 'luvela' | 'outro'

interface StepBase {
  /** Único na página: vira `data-msg`. */
  id: string
  phone: PhoneId
  /** ms desde o começo do trecho. */
  at: number
  /** ms de pontinhos antes da mensagem (só a Luvela). */
  typing?: number
}

export interface TextStep extends StepBase {
  kind: 'texto'
  who: Speaker
  text: string
  /** A miniatura da nota impressa ao lado do texto (cena 3). */
  thumb?: 'nota'
}

/** Um arquivo enviado pela outra pessoa (a nota em PDF). */
export interface FileStep extends StepBase {
  kind: 'arquivo'
  who: 'outro'
  name: string
}

/** A cobrança no Pix que a Luvela envia ao cliente (o cartão compacto, com QR genérico). */
export interface PixStep extends StepBase {
  kind: 'pix'
  who: 'luvela'
  payee: string
  amount: string
}

/** O dia no meio da conversa ("Segunda", "Hoje"). */
export interface DayStep extends StepBase {
  kind: 'dia'
  text: string
}

/** O cartão em que a Luvela pede o ok do dono. Um por situação, sempre no celular do dono. */
export interface CardStep extends StepBase {
  kind: 'cartao'
  phone: 'dono'
  question: string
  detail: string
  /** O detalhe como se fala (sem abreviação): vai para o registro lido pelo leitor de tela. */
  spoken: string
  accept: 'Marcar' | 'Enviar'
}

/** O recibo do que a Luvela fez, no celular do dono. */
export interface ReceiptStep extends StepBase {
  kind: 'recibo'
  phone: 'dono'
  text: string
  /** O recibo como se fala (sem abreviação). */
  spoken: string
  undo?: boolean
  tone?: 'feito' | 'recebido'
}

export type Step = TextStep | FileStep | PixStep | DayStep | CardStep | ReceiptStep

export type Weekday = 'segunda' | 'terça' | 'quarta' | 'quinta' | 'sexta' | 'sábado' | 'domingo'

export interface Scene {
  id: SceneId
  /** O texto da pílula no seletor de situações. */
  pick: string
  /** A empresa do dono (o visitante faz o papel dele). */
  empresa: { nome: string; artigo: 'o' | 'a'; de: string }
  /** Quem fala com a empresa. */
  outro: {
    /** O nome que aparece antes das falas dela ("Marina", "Fornecedor"). */
    nome: string
    /** Como a Luvela se dirige a ela no registro ("Luvela para Marina", "Luvela para o fornecedor"). */
    para: string
    /** O rótulo embaixo do celular ("Celular da Marina"). */
    celular: string
    /** O botão do baralho no celular: "Cliente" (ou "Fornecedor" na cena da nota). */
    papel: 'Cliente' | 'Fornecedor'
  }
  /** A hora na barra de cada celular. */
  horas: Record<PhoneId, string>
  /** O dia da semana de "amanhã", quando o roteiro fala em amanhã (os dias citados têm de bater). */
  amanha?: Weekday
  historico: readonly Step[]
  entrada: readonly Step[]
  aceito: readonly Step[]
  recusado: readonly Step[]
}

const { studioBela, doceMaria, cantinaDaPraca, clinicaSorriso, petDaVila } = EMPRESAS
const { marina, juliana, carlos, renata, thor } = PESSOAS

/** A pergunta que a Luvela faz à Renata (o cartão mostra a mensagem antes de ela sair). */
const OI_RENATA = `Faz um tempinho que o ${thor.nome} não vem para o banho. Quer um horário esta semana?`

const horario: Scene = {
  id: 'horario',
  pick: 'Cliente pede horário',
  empresa: studioBela,
  outro: { nome: marina.nome, para: marina.nome, celular: marina.celular, papel: 'Cliente' },
  horas: { cliente: '10:02', dono: '10:03' },
  amanha: 'sexta',
  historico: [],
  entrada: [
    { id: 'horario-1', kind: 'texto', phone: 'cliente', who: 'outro', at: 400, text: 'Oi! Tem horário amanhã à tarde pra corte?' },
    {
      id: 'horario-2',
      kind: 'texto',
      phone: 'cliente',
      who: 'luvela',
      at: 1700,
      typing: 700,
      text: `Oi, ${marina.nome}! Sou a Luvela, ${IDENTIDADE_IA} ${studioBela.de}. Amanhã tem 14h ou 16h30. Qual prefere?`,
    },
    { id: 'horario-3', kind: 'texto', phone: 'cliente', who: 'outro', at: 2600, text: '14h, por favor.' },
    { id: 'horario-4', kind: 'texto', phone: 'cliente', who: 'luvela', at: 3300, typing: 400, text: 'Só um instante, já confirmo.' },
    { id: 'horario-5', kind: 'texto', phone: 'dono', who: 'luvela', at: 3800, text: `A ${marina.nome} quer corte amanhã, às 14h. O horário está livre.` },
    {
      id: 'horario-cartao',
      kind: 'cartao',
      phone: 'dono',
      at: 4200,
      question: 'Marcar este horário?',
      detail: `${marina.nome} · corte · sex., 14h`,
      spoken: `${marina.nome}, corte, sexta, 14h`,
      accept: 'Marcar',
    },
  ],
  aceito: [
    {
      id: 'horario-recibo',
      kind: 'recibo',
      phone: 'dono',
      at: 250,
      text: `Horário marcado: ${marina.nome}, sex., 14h`,
      spoken: `horário marcado: ${marina.nome}, sexta, 14h`,
      undo: true,
    },
    { id: 'horario-6', kind: 'texto', phone: 'cliente', who: 'luvela', at: 1100, typing: 500, text: `Prontinho, ${marina.nome}! Sexta, às 14h. Até lá!` },
    { id: 'horario-7', kind: 'texto', phone: 'dono', who: 'luvela', at: 1900, text: `Avisei a ${marina.nome}. Já está na sua agenda.` },
  ],
  recusado: [
    { id: 'horario-nao-1', kind: 'texto', phone: 'dono', who: 'luvela', at: 250, text: `Combinado, não marquei. Digo à ${marina.nome} que você já responde.` },
    {
      id: 'horario-nao-2',
      kind: 'texto',
      phone: 'cliente',
      who: 'luvela',
      at: 1100,
      typing: 500,
      text: `${marina.nome}, a equipe ${studioBela.de} já te responde por aqui.`,
    },
  ],
}

const pix: Scene = {
  id: 'pix',
  pick: 'Cobrança no Pix',
  empresa: doceMaria,
  outro: { nome: juliana.nome, para: juliana.nome, celular: juliana.celular, papel: 'Cliente' },
  horas: { cliente: '16:20', dono: '16:21' },
  historico: [],
  entrada: [
    { id: 'pix-1', kind: 'texto', phone: 'cliente', who: 'outro', at: 400, text: 'Oi! Me passa o Pix do bolo de sábado?' },
    {
      id: 'pix-2',
      kind: 'texto',
      phone: 'cliente',
      who: 'luvela',
      at: 1700,
      typing: 700,
      text: `Oi, ${juliana.nome}! Sou a Luvela, ${IDENTIDADE_IA} ${doceMaria.de}. Já te envio.`,
    },
    { id: 'pix-3', kind: 'texto', phone: 'dono', who: 'luvela', at: 2400, text: `A ${juliana.nome} pediu o Pix do bolo de sábado. No pedido: ${PIX.valor}.` },
    {
      id: 'pix-cartao',
      kind: 'cartao',
      phone: 'dono',
      at: 2800,
      question: 'Enviar esta cobrança?',
      detail: `Pix · ${PIX.valor} · ${juliana.nome}`,
      spoken: `Pix, ${PIX.valor}, ${juliana.nome}`,
      accept: 'Enviar',
    },
  ],
  aceito: [
    {
      id: 'pix-recibo',
      kind: 'recibo',
      phone: 'dono',
      at: 250,
      text: `Cobrança enviada: ${PIX.valor} · ${juliana.nome}`,
      spoken: `cobrança enviada: ${PIX.valor}, ${juliana.nome}`,
      undo: true,
    },
    { id: 'pix-4', kind: 'pix', phone: 'cliente', who: 'luvela', at: 900, payee: PIX.recebedor, amount: PIX.valor },
    { id: 'pix-5', kind: 'texto', phone: 'cliente', who: 'outro', at: 2300, text: 'Paguei!' },
    {
      id: 'pix-recebido',
      kind: 'recibo',
      phone: 'dono',
      at: 3100,
      text: `Pix recebido: ${PIX.valor} · ${juliana.nome}`,
      spoken: `Pix recebido: ${PIX.valor}, ${juliana.nome}`,
      tone: 'recebido',
    },
    { id: 'pix-6', kind: 'texto', phone: 'cliente', who: 'luvela', at: 3700, typing: 400, text: `Recebido. Obrigada, ${juliana.nome}!` },
  ],
  recusado: [
    { id: 'pix-nao-1', kind: 'texto', phone: 'dono', who: 'luvela', at: 250, text: 'Combinado, não enviei. A cobrança fica pronta, é só pedir.' },
    { id: 'pix-nao-2', kind: 'texto', phone: 'cliente', who: 'luvela', at: 1100, typing: 500, text: `${juliana.nome}, a equipe ${doceMaria.de} já te passa o Pix.` },
  ],
}

const nota: Scene = {
  id: 'nota',
  pick: 'Chegou uma nota fiscal',
  empresa: cantinaDaPraca,
  outro: { nome: 'Fornecedor', para: 'o fornecedor', celular: CELULAR_DO_FORNECEDOR, papel: 'Fornecedor' },
  horas: { cliente: '8:40', dono: '8:41' },
  historico: [],
  entrada: [
    { id: 'nota-1', kind: 'texto', phone: 'cliente', who: 'outro', at: 400, text: 'Bom dia! Segue a nota da entrega de hoje.' },
    { id: 'nota-2', kind: 'arquivo', phone: 'cliente', who: 'outro', at: 1000, name: NOTA.arquivo },
    {
      id: 'nota-3',
      kind: 'texto',
      phone: 'cliente',
      who: 'luvela',
      at: 2300,
      typing: 700,
      text: `Recebi, obrigada! Sou a Luvela, ${IDENTIDADE_IA} ${cantinaDaPraca.de}. Já está com o responsável.`,
    },
    {
      id: 'nota-4',
      kind: 'texto',
      phone: 'dono',
      who: 'luvela',
      at: 3000,
      thumb: 'nota',
      text: `Chegou uma nota ${EMPRESAS.hortifrutiBomDia.de}: ${NOTA.valor}, vence dia 20.`,
    },
    {
      id: 'nota-cartao',
      kind: 'cartao',
      phone: 'dono',
      at: 3400,
      question: 'Marcar esta conta a pagar?',
      detail: `${NOTA.fornecedor} · ${NOTA.valor} · vence ${NOTA.vence}`,
      spoken: `${NOTA.fornecedor}, ${NOTA.valor}, vence dia 20 de novembro`,
      accept: 'Marcar',
    },
  ],
  aceito: [
    {
      id: 'nota-recibo',
      kind: 'recibo',
      phone: 'dono',
      at: 250,
      text: `Conta a pagar marcada: ${NOTA.valor} · ${NOTA.vence}`,
      spoken: `conta a pagar marcada: ${NOTA.valor}, dia 20 de novembro`,
      undo: true,
    },
    { id: 'nota-5', kind: 'texto', phone: 'dono', who: 'luvela', at: 1100, text: 'Guardei a nota no pacote do contador. Na véspera eu te lembro.' },
  ],
  recusado: [
    { id: 'nota-nao-1', kind: 'texto', phone: 'dono', who: 'luvela', at: 250, text: 'Combinado, não marquei. A nota fica guardada em Notas fiscais.' },
  ],
}

const lembrete: Scene = {
  id: 'lembrete',
  pick: 'Lembrete do dia',
  empresa: clinicaSorriso,
  outro: { nome: carlos.nome, para: carlos.nome, celular: carlos.celular, papel: 'Cliente' },
  horas: { cliente: '8:01', dono: '8:00' },
  amanha: 'quinta',
  historico: [
    { id: 'lembrete-dia-1', kind: 'dia', phone: 'cliente', at: 0, text: 'Segunda' },
    { id: 'lembrete-0', kind: 'texto', phone: 'cliente', who: 'outro', at: 0, text: 'Quinta às 10h está ótimo. Obrigado!' },
  ],
  entrada: [
    { id: 'lembrete-1', kind: 'texto', phone: 'dono', who: 'luvela', at: 500, text: 'Bom dia! Amanhã tem 5 consultas. Lembro cada paciente e peço a confirmação?' },
    {
      id: 'lembrete-cartao',
      kind: 'cartao',
      phone: 'dono',
      at: 1000,
      question: 'Enviar os lembretes?',
      detail: '5 pacientes · consultas de quinta',
      spoken: '5 pacientes, consultas de quinta',
      accept: 'Enviar',
    },
  ],
  aceito: [
    { id: 'lembrete-recibo', kind: 'recibo', phone: 'dono', at: 250, text: '5 lembretes enviados', spoken: '5 lembretes enviados' },
    { id: 'lembrete-dia-2', kind: 'dia', phone: 'cliente', at: 700, text: 'Hoje' },
    {
      id: 'lembrete-2',
      kind: 'texto',
      phone: 'cliente',
      who: 'luvela',
      at: 1300,
      typing: 500,
      text: `Oi, ${carlos.nome}! Sou a Luvela, ${IDENTIDADE_IA} ${clinicaSorriso.de}. Sua limpeza é amanhã, às 10h. Posso confirmar?`,
    },
    { id: 'lembrete-3', kind: 'texto', phone: 'cliente', who: 'outro', at: 2500, text: 'Confirmado!' },
    { id: 'lembrete-4', kind: 'texto', phone: 'cliente', who: 'luvela', at: 3200, typing: 400, text: `Combinado. Até amanhã, ${carlos.nome}!` },
    { id: 'lembrete-5', kind: 'texto', phone: 'dono', who: 'luvela', at: 3800, text: `O ${carlos.nome} confirmou. Faltam 4, eu te aviso.` },
  ],
  recusado: [{ id: 'lembrete-nao-1', kind: 'texto', phone: 'dono', who: 'luvela', at: 250, text: 'Combinado, não enviei nada. Se quiser, é só pedir.' }],
}

const sumiu: Scene = {
  id: 'sumiu',
  pick: 'Cliente sumiu',
  empresa: petDaVila,
  outro: { nome: renata.nome, para: renata.nome, celular: renata.celular, papel: 'Cliente' },
  horas: { cliente: '11:16', dono: '11:15' },
  historico: [
    { id: 'sumiu-dia-1', kind: 'dia', phone: 'cliente', at: 0, text: 'Há 6 semanas' },
    { id: 'sumiu-0', kind: 'texto', phone: 'cliente', who: 'outro', at: 0, text: `O ${thor.nome} amou o banho. Obrigada!` },
  ],
  entrada: [
    {
      id: 'sumiu-1',
      kind: 'texto',
      phone: 'dono',
      who: 'luvela',
      at: 500,
      text: `A ${renata.nome} trazia o ${thor.nome} todo mês e não aparece há 6 semanas. Mando um oi?`,
    },
    {
      id: 'sumiu-cartao',
      kind: 'cartao',
      phone: 'dono',
      at: 1000,
      question: 'Enviar esta mensagem?',
      detail: `“${OI_RENATA}”`,
      spoken: OI_RENATA.replace(/[.?]$/, ''),
      accept: 'Enviar',
    },
  ],
  aceito: [
    {
      id: 'sumiu-recibo',
      kind: 'recibo',
      phone: 'dono',
      at: 250,
      text: `Mensagem enviada para a ${renata.nome}`,
      spoken: `mensagem enviada para a ${renata.nome}`,
    },
    { id: 'sumiu-dia-2', kind: 'dia', phone: 'cliente', at: 700, text: 'Hoje' },
    {
      id: 'sumiu-2',
      kind: 'texto',
      phone: 'cliente',
      who: 'luvela',
      at: 1300,
      typing: 500,
      text: `Oi, ${renata.nome}! Sou a Luvela, ${IDENTIDADE_IA} ${petDaVila.de}. ${OI_RENATA}`,
    },
    { id: 'sumiu-3', kind: 'texto', phone: 'cliente', who: 'outro', at: 2700, text: 'Oi! Quero sim. Tem sábado de manhã?' },
    {
      id: 'sumiu-4',
      kind: 'texto',
      phone: 'dono',
      who: 'luvela',
      at: 3500,
      text: `A ${renata.nome} respondeu: quer sábado de manhã. Já vejo o horário com ela.`,
    },
  ],
  recusado: [{ id: 'sumiu-nao-1', kind: 'texto', phone: 'dono', who: 'luvela', at: 250, text: 'Combinado, não enviei. Semana que vem eu te lembro de novo.' }],
}

export const SCENES: Record<SceneId, Scene> = { horario, pix, nota, lembrete, sumiu }

/** As situações, na ordem do seletor. */
export const SCENE_LIST: readonly Scene[] = SCENE_IDS.map((id) => SCENES[id])

/** A situação que a página mostra antes de qualquer escolha (o HTML do servidor é ela, terminada). */
export const FIRST_SCENE: SceneId = 'horario'

export const DECLINE_LABEL = 'Agora não'

/** O cartão do roteiro: o último passo da entrada (a cena espera nele). */
export function cardOf(scene: Scene): CardStep {
  const card = scene.entrada[scene.entrada.length - 1]
  if (card.kind !== 'cartao') throw new Error(`a entrada da cena "${scene.id}" tem de terminar no cartão`)
  return card
}

/** O nome acessível de cada celular (o grupo). */
export const phoneLabel = (scene: Scene, phone: PhoneId): string =>
  phone === 'dono' ? `${SEU_CELULAR}: app da Luvela` : `${scene.outro.celular}: conversa com ${scene.empresa.artigo} ${scene.empresa.nome}`

/** O rótulo embaixo de cada celular. */
export const phoneCaption = (scene: Scene, phone: PhoneId): string => (phone === 'dono' ? SEU_CELULAR : scene.outro.celular)

/** Quem fala num passo, para o leitor de tela (antes de cada item da conversa). */
export function speakerOf(scene: Scene, step: Step): string {
  switch (step.kind) {
    case 'cartao':
      return 'Luvela pede o seu ok'
    case 'recibo':
      return 'Recibo'
    case 'dia':
      return 'Dia'
    default:
      return step.who === 'luvela' ? 'Luvela' : scene.outro.nome
  }
}

/** Uma linha do registro que o leitor de tela recebe quando o passo acontece (spec 3.4). `null`: o passo não é dito. */
export function logLine(scene: Scene, step: Step): string | null {
  switch (step.kind) {
    case 'dia':
      return null
    case 'cartao':
      return `Cartão para você: ${step.question} ${step.spoken}. Botões ${step.accept} e ${DECLINE_LABEL}.`
    case 'recibo':
      return `Recibo: ${step.spoken}.`
    case 'arquivo':
      return `${scene.outro.nome}: arquivo ${step.name}.`
    case 'pix':
      return `Luvela para ${scene.outro.para}: cobrança no Pix, ${step.amount}, para ${step.payee}, com o código para copiar.`
    case 'texto':
      if (step.who === 'outro') return `${scene.outro.nome}: ${step.text}`
      return step.phone === 'dono' ? `Luvela para você: ${step.text}` : `Luvela para ${scene.outro.para}: ${step.text}`
  }
}
