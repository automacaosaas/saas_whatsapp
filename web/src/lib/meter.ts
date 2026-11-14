// A lua do mês em palavras (docs: a especificação "A lua do mês", seção 5). Funções puras do `UsageMeter` que o
// servidor manda: o rótulo ao lado da lua, o nome para o leitor de tela, a dica, as linhas do detalhe, o aviso falado, o
// aviso da caixa pausada e o caminho para os planos.
//
// Tom calmo, curto, honesto e sem culpa. A Luvela fala em primeira pessoa quando é ela quem age ("eu sigo", "volto",
// "Pausei"); rótulos são neutros. "1º de dezembro" nas frases, "dia 1º" nos rótulos. Nunca: dinheiro, "token",
// "crédito", "franquia", "energia", "excedeu", "estourou", "bloqueado" nem culpa. Os textos não citam o nome da Luvela.
import { isFull } from './moon'
import { planNames } from './plans'
import type { MeterPart, MeterPartUsage, MeterState, Plan, PlanInfo, UsageMeter } from './types'
import { formatResetDay } from './usage'

// ---------- a lua que chega do servidor ----------

const PLANS: readonly Plan[] = ['free', 'pro', 'studio']
const STATES: readonly MeterState[] = ['ok', 'warning', 'economy', 'paused']
const PARTS: readonly MeterPart[] = ['chat', 'voice', 'documents', 'site']
const DAY = /^\d{4}-\d{2}-\d{2}$/

const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value)
const isCount = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value) && value >= 0
const percentOf = (value: number) => Math.max(0, Math.min(100, Math.floor(value)))
const dayOrNull = (value: unknown) => (typeof value === 'string' && DAY.test(value) ? value : null)

/**
 * A lua como o servidor mandou, conferida antes de ir para a tela: um objeto torto (uma versão antiga do servidor, uma
 * resposta pela metade) não derruba a caixa de mensagem. Sem o essencial (plano, estado, porcentagem e a data em que
 * renova), devolve `null` e a lua simplesmente não aparece, como quando a busca falha. O resto é arrumado: a
 * porcentagem fica inteira entre 0 e 100, uma parte desconhecida sai e o que faltar vira o valor neutro.
 */
export function readMeter(value: unknown): UsageMeter | null {
  if (!isRecord(value)) return null
  const { plan, state, percent, resetsOn, period } = value
  if (!PLANS.includes(plan as Plan) || !STATES.includes(state as MeterState)) return null
  if (typeof percent !== 'number' || !Number.isFinite(percent)) return null
  if (typeof resetsOn !== 'string' || !DAY.test(resetsOn)) return null
  const parts: MeterPartUsage[] = []
  for (const part of Array.isArray(value.parts) ? value.parts : []) {
    if (!isRecord(part) || !PARTS.includes(part.key as MeterPart)) continue
    const used = typeof part.percent === 'number' && Number.isFinite(part.percent) ? percentOf(part.percent) : null
    parts.push({ key: part.key as MeterPart, percent: used, tiny: part.tiny === true })
  }
  const c = isRecord(value.carousels) ? value.carousels : null
  const site = isRecord(value.siteRead) ? value.siteRead : {}
  const sitePercent = site.percent
  return {
    plan: plan as Plan,
    period: typeof period === 'string' && period ? period : resetsOn.slice(0, 7),
    resetsOn,
    percent: percentOf(percent),
    tiny: value.tiny === true,
    state: state as MeterState,
    economyReserve: typeof value.economyReserve === 'number' && Number.isFinite(value.economyReserve) ? percentOf(value.economyReserve) : null,
    parts,
    paused: (Array.isArray(value.paused) ? value.paused : []).filter((key): key is MeterPart => PARTS.includes(key as MeterPart)),
    carousels:
      c && isCount(c.used) && isCount(c.limit) && isCount(c.premiumUsed) && isCount(c.premiumLimit)
        ? { used: c.used, limit: c.limit, premiumUsed: c.premiumUsed, premiumLimit: c.premiumLimit }
        : null,
    fillsAround: dayOrNull(value.fillsAround),
    siteRead: {
      firstIsFree: site.firstIsFree === true,
      // Sem a informação, não se promete nem se nega nada no Cérebro: vale o plano (reler é dos planos pagos).
      inPlan: typeof site.inPlan === 'boolean' ? site.inPlan : plan !== 'free',
      percent: typeof sitePercent === 'number' && Number.isFinite(sitePercent) ? percentOf(sitePercent) : null,
    },
    demo: value.demo === true,
  }
}

/** Os nomes das partes do uso, na ordem do servidor. */
export const PART_LABELS: Record<MeterPart, string> = {
  chat: 'Pedidos',
  voice: 'Áudios',
  documents: 'Notas fiscais',
  site: 'Leitura do site',
}

export const DETAIL_TITLE = 'Seu uso deste mês'

/** "Plano Grátis", "Plano Pro", "Plano Studio". */
export const planChip = (plan: Plan) => `Plano ${planNames[plan]}`

/** "dia 1º" (o rótulo curto da renovação; o mês é o de São Paulo, então sempre renova no dia 1º). */
export function resetLabel(resetsOn: string): string {
  const day = Number(resetsOn.split('-')[2])
  return `dia ${day === 1 ? '1º' : day}`
}

/** "1º de dezembro" (nas frases). */
export const resetDay = (meter: Pick<UsageMeter, 'resetsOn'>) => formatResetDay(meter.resetsOn)

/** "23%", "menos de 1%" ou "100%". */
export function percentText(meter: Pick<UsageMeter, 'percent' | 'tiny' | 'state'>): string {
  if (isFull(meter)) return '100%'
  if (meter.tiny && meter.percent < 1) return 'menos de 1%'
  return `${meter.percent}%`
}

// ---------- a caixa e a lua ----------

/** O rótulo ao lado da lua: nada até 79%; "82%"; "Modo econômico" (estreito: "Econômico"); "Volta dia 1º". */
export function moonLabel(meter: UsageMeter): { long: string; short: string } | null {
  switch (meter.state) {
    case 'warning':
      return { long: `${meter.percent}%`, short: `${meter.percent}%` }
    case 'economy':
      return { long: 'Modo econômico', short: 'Econômico' }
    case 'paused': {
      const back = `Volta ${resetLabel(meter.resetsOn)}`
      return { long: back, short: back }
    }
    default:
      return null
  }
}

/** O nome do botão da lua, que começa pelo texto visível (comando de voz, WCAG 2.5.3). */
export function moonName(meter: UsageMeter): string {
  switch (meter.state) {
    case 'warning':
      return `${meter.percent}% do mês usado, perto do limite`
    case 'economy':
      return 'Modo econômico: o uso do mês encheu'
    case 'paused':
      return meter.plan === 'free'
        ? `Volta ${resetLabel(meter.resetsOn)}: o uso grátis do mês acabou`
        : `Volta ${resetLabel(meter.resetsOn)}: o uso do mês encheu`
    default:
      return `Uso do mês: ${percentText(meter)}`
  }
}

/** A dica de quem passa o mouse ou chega pelo teclado. */
export function moonHint(meter: UsageMeter): string {
  const day = resetLabel(meter.resetsOn)
  switch (meter.state) {
    case 'economy':
      return `Mês cheio · modo econômico até ${day}`
    case 'paused':
      return `Mês cheio · volto ${day}`
    default:
      return `${percentText(meter)} do mês usado · renova ${day}`
  }
}

/** A caixa trocada pelo aviso: pausado e fora da demonstração (na demonstração a conversa nunca é pausada). */
export const composerPaused = (meter: UsageMeter | null | undefined): boolean =>
  Boolean(meter && meter.state === 'paused' && !meter.demo)

/** Pausado (com ou sem demonstração): o microfone some. */
export const voicePaused = (meter: UsageMeter | null | undefined): boolean => meter?.state === 'paused'

export interface Destination {
  label: string
  to: string
}

const SEE_PLANS: Destination = { label: 'Ver planos', to: '/planos' }
const MEET_PRO: Destination = { label: 'Conhecer o Pro', to: '/planos?plano=pro' }

/** O aviso no lugar do campo de texto quando o mês encheu (sem a demonstração). */
export function composerNotice(meter: UsageMeter): { text: string; link: Destination | null } {
  const day = resetDay(meter)
  if (meter.plan === 'free') return { text: `O uso grátis deste mês acabou. Eu volto em ${day}.`, link: MEET_PRO }
  if (meter.plan === 'studio') {
    return {
      text: `Seu mês encheu. Eu volto a responder aqui em ${day}. Seus lembretes, avisos e carrosséis continuam.`,
      link: null,
    }
  }
  return { text: `Seu mês encheu. Eu volto a responder aqui em ${day}. Seus lembretes e avisos continuam.`, link: SEE_PLANS }
}

/**
 * Com a caixa pausada, um atalho que só escreveria o pedido nela (um passo dos "Primeiros passos") diz por que espera,
 * em vez de deixar o pedido numa caixa que não está à vista.
 */
export function laterLine(meter: UsageMeter): string {
  const day = resetDay(meter)
  return meter.plan === 'free'
    ? `Este pedido fica para ${day}: o uso grátis deste mês acabou.`
    : `Este pedido fica para ${day}: o mês encheu.`
}

/** O caminho no lugar de "Tentar de novo" quando um envio volta com o mês cheio: nada no Studio (é a data). */
export function blockedAction(plan: Plan | null | undefined): Destination | null {
  if (plan === 'studio') return null
  return plan === 'free' ? MEET_PRO : SEE_PLANS
}

// ---------- o aviso falado (uma vez por limiar por mês) ----------

/** Os limiares, do menor para o maior: 80%, mês cheio (econômico ou pausado) e pausado. */
export const SPOKEN_STEPS = ['warning', 'full', 'paused'] as const
export type SpokenStep = (typeof SPOKEN_STEPS)[number]

/** O que o leitor de tela ouve ao chegar no limiar mais alto de agora; `null` abaixo de 80%. */
export function spokenAlert(meter: UsageMeter): { step: SpokenStep; text: string } | null {
  const day = resetDay(meter)
  switch (meter.state) {
    case 'warning':
      return { step: 'warning', text: `Já usamos ${meter.percent}% do mês. Renova em ${day}.` }
    case 'economy':
      return { step: 'full', text: `O mês encheu. Sigo no modo econômico até ${day}.` }
    case 'paused':
      return {
        step: 'paused',
        text:
          meter.plan === 'free'
            ? `O uso grátis deste mês acabou. Volto em ${day}.`
            : `O mês encheu. Volto a responder aqui em ${day}.`,
      }
    default:
      return null
  }
}

// O que já foi dito neste mês, neste aparelho (e na memória, para quando o armazenamento não deixa guardar): várias
// caixas na tela ao mesmo tempo (a página e o painel) falam uma vez só.
const SAID_KEY = 'luvela-moon-said-v1'
const saidInMemory = new Map<string, Set<SpokenStep>>()

function saidSteps(period: string): Set<SpokenStep> {
  const said = new Set(saidInMemory.get(period) ?? [])
  try {
    const raw = localStorage.getItem(SAID_KEY)
    const data = raw ? (JSON.parse(raw) as { period?: unknown; said?: unknown }) : null
    if (data?.period === period && Array.isArray(data.said)) {
      for (const step of data.said) if ((SPOKEN_STEPS as readonly unknown[]).includes(step)) said.add(step as SpokenStep)
    }
  } catch {
    /* sem armazenamento: vale a memória */
  }
  return said
}

/**
 * O aviso falado de agora, se ainda não foi dito neste mês: devolve o texto e já marca o limiar (e os de baixo, para
 * uma volta abaixo de 80% depois de uma troca de plano não repetir nada). `null`: nada a dizer.
 */
export function takeSpokenAlert(meter: UsageMeter): string | null {
  const alert = spokenAlert(meter)
  if (!alert) return null
  const said = saidSteps(meter.period)
  if (said.has(alert.step)) return null
  for (const step of SPOKEN_STEPS) {
    said.add(step)
    if (step === alert.step) break
  }
  saidInMemory.set(meter.period, said)
  try {
    localStorage.setItem(SAID_KEY, JSON.stringify({ period: meter.period, said: [...said] }))
  } catch {
    /* sem armazenamento: vale a memória */
  }
  return alert.text
}

/** Para os testes: esquece o que já foi dito. */
export function forgetSpokenAlerts() {
  saidInMemory.clear()
  try {
    localStorage.removeItem(SAID_KEY)
  } catch {
    /* sem armazenamento */
  }
}

// ---------- o detalhe ("Seu uso deste mês") ----------

/** O número grande e o que vem embaixo: "23%" · "do mês usado", "100%" · "mês cheio", "menos de 1%" · "do mês usado". */
export function bigNumber(meter: UsageMeter): { value: string; caption: string } {
  return { value: percentText(meter), caption: isFull(meter) ? 'mês cheio' : 'do mês usado' }
}

/** O valor falado da lua grande (`aria-valuetext`). */
export function meterValueText(meter: UsageMeter): string {
  return isFull(meter) ? 'Mês cheio' : `${percentText(meter)} do mês usado`
}

export interface StateLines {
  /** A linha de estado, em destaque (ocre): "Perto do limite.", "Modo econômico até 1º de dezembro."... */
  status: string | null
  /** "Renova em 1º de dezembro." (a página de uso já diz isso no topo e não repete). */
  renew: string | null
  /** O que acontece agora, em primeira pessoa. */
  rest: string | null
  /** Só em `ok`: "Se continuar assim, enche por volta de 24 de novembro." */
  forecast: string | null
}

/** As linhas de estado do detalhe e da página de uso. */
export function stateLines(meter: UsageMeter): StateLines {
  const day = resetDay(meter)
  const renew = `Renova em ${day}.`
  const free = meter.plan === 'free'
  switch (meter.state) {
    case 'warning':
      return {
        status: 'Perto do limite.',
        renew,
        rest: free ? 'Se encher antes, eu paro até lá.' : 'Se encher antes, eu sigo no modo econômico.',
        forecast: null,
      }
    case 'economy':
      return {
        status: `Modo econômico até ${day}.`,
        renew: null,
        rest:
          meter.plan === 'studio'
            ? 'Sigo respondendo, de um jeito mais simples. Ler o site de novo fica para lá; criar carrosséis continua normal.'
            : 'Sigo respondendo, de um jeito mais simples. Ler o site de novo fica para lá.',
        forecast: null,
      }
    case 'paused':
      return free
        ? {
            status: 'O uso grátis deste mês acabou.',
            renew: null,
            rest: `Eu volto em ${day}. No Pro, o mês tem bem mais espaço.`,
            forecast: null,
          }
        : { status: `Pausei as respostas até ${day}.`, renew: null, rest: 'Seus lembretes e avisos continuam.', forecast: null }
    default:
      return {
        status: null,
        renew,
        rest: null,
        forecast: meter.fillsAround ? `Se continuar assim, enche por volta de ${formatResetDay(meter.fillsAround)}.` : null,
      }
  }
}

/** Só no econômico: a reserva do modo econômico e quanto dela já foi. */
export function reserveLine(meter: UsageMeter): { label: string; value: string; percent: number } | null {
  if (meter.state !== 'economy' || meter.economyReserve === null) return null
  const percent = Math.max(0, Math.min(100, meter.economyReserve))
  return { label: 'Reserva do modo econômico', value: `${percent}% usada`, percent }
}

/** O valor de uma parte: "16%", "menos de 1%" ou "No Pro" (o plano não inclui; tudo está no Pro). */
export function partValue(part: MeterPartUsage): string {
  if (part.percent === null) return `No ${planNames.pro}`
  if (part.tiny && part.percent < 1) return 'menos de 1%'
  return `${part.percent}%`
}

/** O rodapé de `ok` e `warning`: o porquê, sem dinheiro. */
export function footNote(meter: UsageMeter): string | null {
  if (meter.state !== 'ok' && meter.state !== 'warning') return null
  return meter.plan === 'free'
    ? 'Pedidos simples usam pouco. Áudios usam mais.'
    : 'Pedidos simples usam pouco. Áudios, notas e leituras do site usam mais.'
}

/** O caminho no fim do detalhe. `strong`: o botão escuro (de 80% em diante); senão, o link discreto. */
export function detailAction(meter: UsageMeter): Destination & { strong: boolean } {
  if (meter.plan === 'studio') return { ...SEE_PLANS, strong: false }
  if (meter.plan === 'free' && meter.state === 'paused') return { ...MEET_PRO, strong: true }
  return { ...SEE_PLANS, strong: meter.state !== 'ok' }
}

/** Na demonstração, uma linha a mais: com a voz ligada, os áudios contam de verdade (vão para o transcritor). */
export function demoLine(meter: UsageMeter, voiceOn: boolean): string | null {
  if (!meter.demo) return null
  return voiceOn ? 'No modo demonstração, só os áudios contam no seu mês.' : 'No modo demonstração, nada conta no seu mês.'
}

/** "Carrosséis · 7 de 20" e "Capricho máximo · 2 de 5" (Studio). */
export function carouselRows(meter: UsageMeter): { label: string; used: number; limit: number; value: string; spoken: string }[] {
  const c = meter.carousels
  if (!c) return []
  return [
    { label: 'Carrosséis', used: c.used, limit: c.limit, value: `${c.used} de ${c.limit}`, spoken: `${c.used} de ${c.limit} carrosséis usados` },
    {
      label: 'Capricho máximo',
      used: c.premiumUsed,
      limit: c.premiumLimit,
      value: `${c.premiumUsed} de ${c.premiumLimit}`,
      spoken: `${c.premiumUsed} de ${c.premiumLimit} carrosséis em capricho máximo usados`,
    },
  ]
}

// ---------- Cérebro: ler o site ----------

/** A linha embaixo do botão de ler o site (o número vem do servidor); `null` quando não há o que dizer. */
export function siteReadLine(meter: UsageMeter): { text: string; link: Destination | null } | null {
  const { siteRead } = meter
  if (siteRead.firstIsFree) return { text: 'A primeira leitura do site não conta no seu uso do mês.', link: null }
  if (!siteRead.inPlan) return { text: 'Ler o site de novo faz parte do Pro.', link: MEET_PRO }
  if (meter.paused.includes('site')) return { text: `Ler o site de novo volta em ${resetDay(meter)}.`, link: null }
  const percent = siteRead.percent
  if (percent === null) return null
  return {
    text: percent < 1 ? 'Ler o site de novo usa menos de 1% do seu mês.' : `Ler o site de novo usa cerca de ${percent}% do seu mês.`,
    link: null,
  }
}

// ---------- Planos ----------

const decimal = (x: number) => x.toLocaleString('pt-BR', { maximumFractionDigits: 2 })

/** Quanto uso o plano tem perto do Pro: "O dobro do uso do Pro", "Quase o dobro do uso do Pro" ou "1,5× o uso do Pro". */
export function usageVsLine(ratio: number | null | undefined): string | null {
  if (ratio === null || ratio === undefined || !Number.isFinite(ratio) || ratio <= 0) return null
  if (ratio >= 1.95) return 'O dobro do uso do Pro'
  if (ratio >= 1.7) return 'Quase o dobro do uso do Pro'
  return `${decimal(ratio)}× o uso do Pro`
}

/** A linha de uso do cartão de cada plano (no lugar de "N pedidos por mês"). */
export function planUsageLine(info: Pick<PlanInfo, 'id' | 'usageVsPrevious'>): string | null {
  if (info.id === 'free') return 'Conversa comigo por texto e áudio, com um uso por mês para me conhecer'
  if (info.id === 'pro') return 'Bem mais uso por mês que no Grátis, com uma IA mais capaz nas conversas'
  return usageVsLine(info.usageVsPrevious)
}

/** As notas sob os cartões de Planos, sobre o uso do mês (o preço de fundador fica na tela). */
export function usageNotes(carousels: { limit: number; premium: number } | null): string[] {
  return [
    'O uso do mês é o que você me pede: mensagens por texto ou áudio, sugestões de resposta, notas fiscais e leituras do site. Pedidos simples usam pouco; áudios, notas e leituras do site usam mais.',
    'Você acompanha na lua, ao lado da caixa de mensagem: ela enche conforme o uso e renova no dia 1º.',
    'Quando o mês enche, no Pro e no Studio eu sigo no modo econômico, com respostas mais simples, até o dia 1º; no Grátis, eu paro até lá.',
    ...(carousels && carousels.limit > 0
      ? [
          `Os carrosséis do Studio contam à parte: ${carousels.limit} por mês${
            carousels.premium > 0 ? `, até ${carousels.premium} no capricho máximo` : ''
          }.`,
        ]
      : []),
  ]
}

/** Palavras que nunca aparecem na lua, no detalhe, nos avisos e nas mensagens de uso. */
export const FORBIDDEN_WORDS = [
  /R\$/,
  /US\$/,
  /\bcusto/i,
  /\bgasto/i,
  /\btoken/i,
  /cr[ée]dito/i,
  /franquia/i,
  /energia/i,
  /excedeu/i,
  /estourou/i,
  /bloquead/i,
  /IA cara/i,
  /usou demais/i,
]
