/**
 * Os números do site como as seções e as cenas usam (docs/MIRA_SITE.md, seções 4.5, 4.6, 9 e 10).
 *
 * A fonte é uma só: `data/metrics.json`, lido e conferido por `data/metrics.ts` (o contrato pronto: só passa número com
 * data, amostras e método). Este módulo só monta, a partir dele, o que aparece na página: os cartões do 04, as fichas
 * de prova dos capítulos, as legendas das cenas que repetem um teste e o texto do "Como medimos".
 *
 * Plano B seguro: nada aqui tem número escrito. Se um número some do arquivo (ou não passa nas regras), o cartão, a
 * ficha, a barra de tempo e a frase de teste que dependem dele somem junto, e a cena vira um exemplo comum.
 */
import { SITE_METRICS, formatMeasuredOn, metricFootnote } from './data/metrics'
import type { MetricPlan, SiteMetric } from './data/metrics'

export type { SiteMetric } from './data/metrics'

/** O minigráfico de cada cartão: linha do tempo (resposta), onda que vira texto (áudio), "</>" que vira tabela (XML). */
export type ChartKind = 'timeline' | 'wave' | 'xml'

const CHARTS: Readonly<Record<string, ChartKind>> = { resposta: 'timeline', audio: 'wave', 'nota-xml': 'xml' }

export interface NumberCard {
  readonly metric: SiteMetric
  /** O `id` do cartão na página (as fichas de prova levam a `#numeros`; o cartão tem o próprio `id`). */
  readonly anchor: string
  readonly chart: ChartKind | null
  readonly footnote: string
}

/** Os cartões do 04, na ordem do arquivo. Lista vazia quando não há número que possa aparecer. */
export function numberCards(metrics: readonly SiteMetric[] = SITE_METRICS): NumberCard[] {
  return metrics.map((metric) => ({
    metric,
    anchor: `numero-${metric.id}`,
    chart: CHARTS[metric.id] ?? null,
    footnote: metricFootnote(metric),
  }))
}

/** Como o leitor de tela fala o número ("~7 s" vira "cerca de 7 segundos"; "0:07", "7 segundos"). */
export function spokenValue(metric: SiteMetric): string {
  if (metric.unit === 's' && typeof metric.value === 'number') {
    const unit = metric.value === 1 ? 'segundo' : 'segundos'
    return `${metric.approx ? 'cerca de ' : ''}${metric.value} ${unit}`
  }
  return metric.display
}

const find = (metrics: readonly SiteMetric[], id: string) => metrics.find((m) => m.id === id)

/** Segundos de um número medido em segundos ("~7 s" → 7); nulo se o número não existe ou não é em segundos. */
function seconds(metric: SiteMetric | undefined): number | null {
  if (!metric || metric.kind !== 'medicao' || metric.unit !== 's') return null
  return typeof metric.value === 'number' && Number.isFinite(metric.value) && metric.value > 0 ? metric.value : null
}

/** O teste da resposta (S1 e a ficha do capítulo 1): segundos, como aparece e a data. */
export function responseTest(metrics: readonly SiteMetric[] = SITE_METRICS) {
  const metric = find(metrics, 'resposta')
  const value = seconds(metric)
  if (!metric || value === null || !metric.measuredOn) return null
  const date = formatMeasuredOn(metric.measuredOn)
  return date ? { seconds: value, display: metric.display, date } : null
}

/** O teste do áudio (S2 e a ficha do capítulo 2): a duração do áudio e a data. */
export function audioTest(metrics: readonly SiteMetric[] = SITE_METRICS) {
  const metric = find(metrics, 'audio')
  const value = seconds(metric)
  if (!metric || value === null || !metric.measuredOn) return null
  const date = formatMeasuredOn(metric.measuredOn)
  return date ? { seconds: value, display: metric.display, date } : null
}

export interface ProofChip {
  readonly label: string
  readonly href: '#numeros'
}

/** A ficha de prova de um capítulo (link de 44 px para `#numeros`), ou nada se o número não está no site. */
export function proofChip(id: 'resposta' | 'audio', metrics: readonly SiteMetric[] = SITE_METRICS): ProofChip | null {
  if (id === 'resposta') {
    const test = responseTest(metrics)
    return test ? { label: `Teste interno: ${test.display} do pedido aos recibos`, href: '#numeros' } : null
  }
  const test = audioTest(metrics)
  return test ? { label: `Teste interno: áudio de ${test.seconds} s entendido certo`, href: '#numeros' } : null
}

/** A legenda da S1: diz o que é do teste e o que é exemplo; sem o teste, é só um exemplo. */
export function s1Caption(metrics: readonly SiteMetric[] = SITE_METRICS): string {
  const test = responseTest(metrics)
  return test
    ? `Simulação de um teste interno de ${test.date}. O recibo do lembrete e o tempo são do teste; o horário da clínica é um exemplo.`
    : 'Exemplo do app. Os recibos seguem o formato do app.'
}

/** A legenda da S2. */
export function s2Caption(metrics: readonly SiteMetric[] = SITE_METRICS): string {
  const test = audioTest(metrics)
  return test
    ? `O áudio de ${test.seconds} s entendido certo é do teste interno de ${test.date}; a frase é um exemplo.`
    : 'Exemplo do app. A frase é um exemplo.'
}

const MONTHS_LONG = [
  'janeiro',
  'fevereiro',
  'março',
  'abril',
  'maio',
  'junho',
  'julho',
  'agosto',
  'setembro',
  'outubro',
  'novembro',
  'dezembro',
]
const PLAN_NAMES: Record<MetricPlan, string> = { free: 'Grátis', pro: 'Pro', studio: 'Studio' }

/** "2026-11-09" → "9 de novembro de 2026" (nulo se a data não existe). */
export function longDate(iso: string): string | null {
  if (formatMeasuredOn(iso) === null) return null
  const [year, month, day] = iso.split('-').map(Number)
  return `${day} de ${MONTHS_LONG[month - 1]} de ${year}`
}

/**
 * O texto do "Como medimos" (seção 4.6), montado dos próprios números: a data, o plano e quantas medições. Nulo
 * quando não há medição no site (aí o 04 mostra só o aviso de que os números voltam depois).
 */
export function howWeMeasured(metrics: readonly SiteMetric[] = SITE_METRICS): string | null {
  const measured = metrics.filter((m) => m.kind === 'medicao' && m.measuredOn)
  if (!measured.length) return null
  const dates = [...new Set(measured.map((m) => m.measuredOn as string))]
  const when = dates.length === 1 ? longDate(dates[0]) : null
  const plan = measured.find((m) => m.plan)?.plan
  const parts = [
    'Medimos no nosso ambiente de teste',
    plan ? `, com a IA do plano ${PLAN_NAMES[plan]}` : '',
    when ? `, em ${when}` : '',
    ': do envio da mensagem até os recibos aparecerem na tela do app.',
  ]
  const single = measured.every((m) => m.samples === 1)
  const samples = single
    ? ' Foi uma medição de cada; o tempo muda com a internet e com o tamanho do pedido.'
    : ' Cada nota diz quantas medições entraram; o tempo muda com a internet e com o tamanho do pedido.'
  return `${parts.join('')}${samples} Quando medirmos mais, atualizamos aqui.`
}

/** O que o 04 diz quando não há nenhum número que possa aparecer (o plano B, sem valor inventado). */
export const NO_NUMBERS_TEXT = 'Estamos refazendo as medições desta versão. Os números voltam aqui assim que forem conferidos.'
