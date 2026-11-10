/**
 * Os roteiros das cenas como dados (docs/MIRA_SITE.md, seções 9.3 a 9.8): textos e tempos. Todo texto que imita o app
 * é o texto do código (recibos, avisos, cartões, a caixa de escrever); os testes conferem as frases e que as datas
 * batem com o dia da semana. Modelos com marcadores ("{a nome}") passam por `fill()` na hora de mostrar.
 *
 * O dia das cenas: os pedidos são feitos na segunda, 9 nov 2026 (o dia do teste interno); a S5 acontece na sexta,
 * 13 nov, às 9h (o dia do freelancer).
 *
 * As cenas que repetem uma medição (S1 e S2) leem o número de `metrics.ts`: o tempo da barra e a ficha de prova saem
 * de lá. Sem o número, a cena vira um exemplo comum, sem barra e sem dizer "teste".
 */
import { audioTest, proofChip, responseTest, s1Caption, s2Caption } from '../metrics'
import type { ProofChip } from '../metrics'
import type { SceneStep } from './timeline'

// Valores em reais como o app e o servidor escrevem: "R$" e o número unidos por um espaço que não quebra (\u00a0).

/** As cenas que repetem uma medição tocam em 2× (a barra mostra os segundos de verdade). */
export const SPEED = 2

/** A dica da caixa de escrever compacta do app. */
export const COMPOSER_PLACEHOLDER = 'Escreva para {a nome}…'

/** A barra de tempo das cenas que repetem uma medição (anotação do site, embaixo da moldura). */
export interface TimeBarSpec {
  /** Segundos de verdade. */
  readonly seconds: number
  readonly speed: number
  /** De quando a quando (ms da cena) a barra anda. */
  readonly from: number
  readonly to: number
  /** O que fica escrito no fim ("~7 s · teste interno"). */
  readonly end: string
  /** O que o leitor de tela lê (sem o número correndo). */
  readonly spoken: string
}

export const PERSONA = { id: 'paula', name: 'Paula', business: 'clínica' } as const

// ---------- S1 · Conversa (o teste real) ----------

export type S1Action = 'type' | 'ghostSend' | 'send' | 'think' | 'reply' | 'receiptReminder' | 'receiptNote' | 'end'

export const S1_TEXT = {
  screen: 'Conversa',
  typed:
    'me lembra de pagar a conta de luz dia 20 às 10h e anota que a clínica abre de segunda a sexta, das 8h às 18h',
  thinking: 'Pensando a fundo…',
  reply: 'Pronto! Marquei o lembrete e anotei o horário da clínica. No dia 20, às 10h, eu te aviso aqui no app.',
  reminder: {
    title: 'pagar a conta de luz',
    /** Quando o lembrete toca (hora de Brasília). */
    due: '2026-11-20T10:00:00-03:00',
    receipt: 'Lembrete marcado: pagar a conta de luz · sex., 20 nov, 10h',
    undone: 'Lembrete desfeito: pagar a conta de luz',
  },
  note: { receipt: 'Anotei no Cérebro: a clínica abre de segunda a sexta, das 8h às 18h' },
} as const

export interface S1Script {
  readonly steps: readonly SceneStep<S1Action>[]
  readonly timeBar: TimeBarSpec | null
  readonly caption: string
  readonly proof: ProofChip | null
  /** Até quando a digitação precisa acabar (ms desde o começo dela). */
  readonly typingMaxMs: number
}

export function buildS1(test = responseTest()): S1Script {
  const think = 4200
  // O teste: "~7 s" do envio aos recibos, mostrado em 2×. Sem o teste, uma espera curta de exemplo.
  const waiting = test ? Math.round((test.seconds * 1000) / SPEED) : 1600
  const reply = think + waiting
  return {
    steps: [
      { at: 300, do: 'type' },
      { at: 3500, do: 'ghostSend' },
      { at: 3900, do: 'send' },
      { at: think, do: 'think' },
      { at: reply, do: 'reply' },
      { at: reply + 300, do: 'receiptReminder' },
      { at: reply + 600, do: 'receiptNote' },
      { at: reply + 900, do: 'end' },
    ],
    timeBar: test
      ? {
          seconds: test.seconds,
          speed: SPEED,
          from: think,
          to: reply,
          end: `${test.display} · teste interno`,
          spoken: `No teste interno, ${test.display.replace('~', 'cerca de ').replace(/ s$/, ' segundos')} do pedido aos recibos.`,
        }
      : null,
    caption: s1Caption(),
    proof: proofChip('resposta'),
    typingMaxMs: 3400 - 300,
  }
}

// ---------- S2 · Voz ----------

export type S2Action = 'mic' | 'record' | 'ghostSend' | 'sending' | 'bubble' | 'think' | 'reply' | 'end'

export const S2_TEXT = {
  screen: 'Conversa',
  heard: 'me lembra de pagar o freelancer sexta às 9h, são 350 reais',
  thinking: 'Pensando a fundo…',
  reply: 'Marquei! Na sexta, às 9h, eu te lembro de pagar o freelancer.',
  payable: {
    title: 'pagar o freelancer',
    due: '2026-11-13T09:00:00-03:00',
    amountCents: 35000,
    receipt: 'Conta a pagar marcada: pagar o freelancer · R$\u00a0350,00 · sex., 13 nov, 9h',
  },
  /** O que a caixa diz quando o texto de um áudio volta para conferir (voiceCopy.check do app). */
  check: 'Confira o que eu entendi e envie quando estiver certo.',
} as const

export interface S2Script {
  readonly steps: readonly SceneStep<S2Action>[]
  readonly timeBar: TimeBarSpec | null
  readonly caption: string
  readonly proof: ProofChip | null
  /** A duração do áudio, em segundos de verdade (o relógio da gravação vai de 0:00 até ela). */
  readonly audioSeconds: number
  readonly recordFrom: number
  readonly recordTo: number
}

export function buildS2(test = audioTest()): S2Script {
  const seconds = test?.seconds ?? 5
  const recordFrom = 400
  const recordTo = recordFrom + Math.round((seconds * 1000) / SPEED)
  const sending = recordTo + 100
  return {
    steps: [
      { at: 0, do: 'mic' },
      { at: recordFrom, do: 'record' },
      { at: recordTo - 400, do: 'ghostSend' },
      { at: sending, do: 'sending' },
      { at: sending + 600, do: 'bubble' },
      { at: sending + 1000, do: 'think' },
      { at: sending + 2000, do: 'reply' },
      { at: sending + 2300, do: 'end' },
    ],
    timeBar: test
      ? {
          seconds,
          speed: SPEED,
          from: recordFrom,
          to: recordTo,
          end: `áudio de ${seconds} s · teste interno`,
          spoken: `No teste interno, um áudio de ${seconds} segundos foi entendido certo.`,
        }
      : null,
    caption: s2Caption(),
    proof: proofChip('audio'),
    audioSeconds: seconds,
    recordFrom,
    recordTo,
  }
}

/** "0:07" (o relógio da gravação, como o `formatClock` do app). */
export function clockText(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

// ---------- S3 · Cérebro (a bola de neve) ----------

export type S3Action = 'ask' | 'card' | 'ghostAccept' | 'accept' | 'receipt' | 'brain' | 'rows' | 'end'

export const S3_TEXT = {
  ask: 'Leia meu site: seusite.com.br',
  reply: 'Posso ler o site e montar o Cérebro da empresa?',
  proposal: {
    title: 'Ler o site e montar o Cérebro',
    detail: 'seusite.com.br',
    stake: 'Eu só leio o site, não mudo nada nele.',
    working: 'Lendo seu site…',
    receipt: 'Li o site e guardei 5 informações novas no Cérebro',
    link: 'Ver no Cérebro',
  },
  gap: 'Ainda não sei o horário de sábado.',
  teach: 'Me contar',
  teachResult: 'No app, isso abre o Cérebro para você me ensinar.',
  identity: [
    { text: 'Atendemos de segunda a sexta, das 8h às 18h.', origin: 'chat', date: '9 nov' },
    { text: 'Fisioterapia, pilates e RPG.', origin: 'site', date: '9 nov' },
    { text: 'Atendimento com hora marcada.', origin: 'site', date: '9 nov' },
    { text: 'Rua das Palmeiras, 120, Centro.', origin: 'site', date: '9 nov' },
  ],
  finance: [
    { text: 'Aceitamos Pix e cartão em até 3x.', origin: 'site', date: '9 nov' },
    { text: 'Avaliação inicial: R$ 120,00.', origin: 'site', date: '9 nov' },
  ],
  caption: 'Exemplo do app. Paula, a clínica e o site são fictícios.',
} as const

export const S3_STEPS: readonly SceneStep<S3Action>[] = [
  { at: 0, do: 'ask' },
  { at: 600, do: 'card' },
  { at: 1500, do: 'ghostAccept' },
  { at: 2000, do: 'accept' },
  { at: 3600, do: 'receipt' },
  { at: 4400, do: 'brain' },
  { at: 4700, do: 'rows' },
  { at: 5400, do: 'end' },
]

/** As linhas do Cérebro entram 60 ms uma depois da outra (o número de cada camada sobe junto). */
export const S3_ROW_STAGGER_MS = 60

// ---------- S4 · Notas (lendo → confira → guardar) ----------

export type S4Action =
  | 'xmlDrop'
  | 'ghostSaveXml'
  | 'saveXml'
  | 'closeXml'
  | 'photoDrop'
  | 'photoRead'
  | 'ghostCheck'
  | 'check'
  | 'ghostSavePhoto'
  | 'savePhoto'
  | 'closePhoto'
  | 'ready'
  | 'end'

export const S4_TEXT = {
  screen: 'Notas de novembro',
  card: 'Notas de novembro',
  badge: 'Nos planos Pro e Studio',
  first: { issuer: 'Papelaria Exemplo', detail: '3 nov · NFC-e 77', total: 'R$\u00a0212,40' },
  xml: {
    file: 'nota.xml',
    chip: 'XML · lido na hora',
    readFrom: 'NF-e · Li o XML',
    issuer: 'Distribuidora Exemplo Ltda',
    number: 'NF-e 4521',
    date: '12 nov',
    total: 'R$\u00a0842,50',
    detail: '12 nov · NF-e 4521',
  },
  photo: {
    file: 'foto da nota',
    chip: 'Foto · lida com IA',
    readFrom: 'NFS-e · Li a foto',
    issuer: 'Gráfica Exemplo',
    number: 'NFS-e 118',
    date: '10 nov',
    total: 'R$\u00a0230,00',
    detail: '10 nov · NFS-e 118',
    /** O campo que a leitura não garantiu, com o motivo padrão do servidor. */
    flagged: 'Valor',
    flag: 'Confira esse campo.',
  },
  summaries: ['1 guardada · R$\u00a0212,40', '2 guardadas · R$\u00a01.054,90', '3 guardadas · R$\u00a01.284,90'],
  reading: 'Lendo sua nota…',
  review: 'Confira a nota',
  saved: 'Nota guardada',
  save: 'Guardar para o contador',
  dontSave: 'Não guardar',
  checkOk: 'Está certo',
  correct: 'Corrigir',
  pendingOne: 'Confira o campo marcado antes de eu guardar.',
  nothingPending: 'Nada ficou marcado. Guardada, ela entra no pacote do mês para o seu contador.',
  download: 'Baixar para o contador',
  packing: 'Montando o pacote…',
  packageDone: 'Pacote do contador · 3 notas + planilha (exemplo)',
  packageHint: 'Vão os arquivos das notas que você conferiu e guardou, com uma planilha para o contador.',
  caption: 'Exemplo do app. As empresas das notas são fictícias.',
} as const

export const S4_STEPS: readonly SceneStep<S4Action>[] = [
  { at: 400, do: 'xmlDrop' },
  { at: 1100, do: 'ghostSaveXml' },
  { at: 1600, do: 'saveXml' },
  { at: 2100, do: 'closeXml' },
  { at: 2700, do: 'photoDrop' },
  { at: 4100, do: 'photoRead' },
  { at: 4500, do: 'ghostCheck' },
  { at: 4900, do: 'check' },
  { at: 5200, do: 'ghostSavePhoto' },
  { at: 5600, do: 'savePhoto' },
  { at: 6100, do: 'closePhoto' },
  { at: 6600, do: 'ready' },
  { at: 6700, do: 'end' },
]

/** Quanto o "Montando o pacote…" fica na tela (ms). */
export const PACKING_MS = 600

// ---------- S5 · De olho (sexta, 13 nov, 9h) ----------

export type S5Action = 'panel' | 'billNotice' | 'proposalNotice' | 'end'

export const S5_TEXT = {
  screen: 'Início',
  status: 'verifiquei agora',
  bill: {
    title: 'Pagar o freelancer',
    body: 'Você me pediu para lembrar hoje às 9h. R$\u00a0350,00.',
    done: 'Feito: “Pagar o freelancer”.',
  },
  proposal: {
    title: 'Uma proposta está esperando você',
    body: 'Na conversa “Horário de sábado”, sugeri “Anotar o horário de sábado” e estou esperando o seu ok.',
    action: 'Ver proposta',
    result: 'No app, isso abre a conversa “Horário de sábado” com a proposta.',
  },
  /** O "Adiar" na sexta, 13 nov, 9h (snoozeOptions do app nesse instante). */
  snooze: [
    { id: 'hour', label: 'Em 1 hora (10h)', receipt: 'Pronto! Te lembro de “Pagar o freelancer” hoje às 10h.' },
    { id: 'tomorrow', label: 'Amanhã às 9h', receipt: 'Pronto! Te lembro de “Pagar o freelancer” amanhã às 9h.' },
    { id: 'monday', label: 'Segunda às 9h', receipt: 'Pronto! Te lembro de “Pagar o freelancer” seg., 16 nov às 9h.' },
  ],
  /** O instante da cena (para os testes compararem com o app). */
  now: '2026-11-13T09:00:00-03:00',
  caption: 'Exemplo do app. Os avisos seguem o formato do app.',
} as const

export const S5_STEPS: readonly SceneStep<S5Action>[] = [
  { at: 0, do: 'panel' },
  { at: 200, do: 'billNotice' },
  { at: 280, do: 'proposalNotice' },
  { at: 600, do: 'end' },
]

// ---------- S6 · Confiança (o cartão espera o seu ok) ----------

export type S6Action = 'ask' | 'reply' | 'end'

export const S6_TEXT = {
  screen: 'Conversa',
  ask: 'anota nossa chave pix: pix@exemplo.com.br',
  reply: 'Dado de pagamento eu só anoto com o seu ok. Confira:',
  card: {
    question: 'Anotar em Financeiro?',
    detail: 'Chave Pix: pix@exemplo.com.br',
    stake: 'Confira antes. Depois de anotado, vale como informação sua e pode aparecer nas respostas para clientes.',
    accept: 'Anotar',
    dismiss: 'Agora não',
  },
  saving: 'Salvando…',
  receipt: 'Anotei no Cérebro: Chave Pix: pix@exemplo.com.br',
  steps: [
    { title: 'Entendi o pedido', waiting: 'Feito', done: 'Feito' },
    { title: 'Preparei o cartão', waiting: 'Feito', done: 'Feito' },
    { title: 'Esperando o seu ok', waiting: 'Esperando', done: 'Feito' },
    { title: 'Recibo, com Desfazer', waiting: 'Depois do ok', done: 'Feito' },
  ],
  nothing: 'Nada foi anotado',
  caption: 'Exemplo do app. Dados de pagamento sempre esperam o seu ok.',
} as const

export const S6_STEPS: readonly SceneStep<S6Action>[] = [
  { at: 0, do: 'ask' },
  { at: 600, do: 'reply' },
  { at: 900, do: 'end' },
]

/** Sem toque em tanto tempo com a cena à vista, o ponteiro fantasma faz a ação (S5 e S6; nunca com menos movimento). */
export const IDLE_GHOST_MS = 6000
/** O "Salvando…" do cartão de aprovação (ms). */
export const SAVING_MS = 400
