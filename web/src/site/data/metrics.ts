/**
 * Os números do site (docs/MIRA_SITE.md, seção 10): só o que medimos de verdade, com data, amostras e método. A fonte é
 * `metrics.json` (o `scripts/site_metrics.py check` confere o mesmo arquivo do lado do Python). Um número que falta
 * ou que não passa nas regras não aparece: nada de valor fixo no código.
 */
import raw from './metrics.json'

export type MetricKind = 'medicao' | 'fato'
export type MetricPlan = 'free' | 'pro' | 'studio'

export interface SiteMetric {
  readonly id: string
  /** `medicao`: um teste nosso (data, amostras e método obrigatórios). `fato`: como funciona (só o método). */
  readonly kind: MetricKind
  readonly label: string
  /** O que aparece grande ("~7 s"). */
  readonly display: string
  readonly value?: number
  readonly unit?: string
  /** Aproximado: o `display` começa com "~". */
  readonly approx?: boolean
  readonly description: string
  /** AAAA-MM-DD. */
  readonly measuredOn?: string
  readonly plan?: MetricPlan
  readonly samples?: number
  /** Como contar as amostras na nota ("1 medição", "2 áudios"). */
  readonly sampleLabel?: { readonly one: string; readonly other: string }
  /** Como medimos, sem ponto final (vira o fim da nota de um `fato`). */
  readonly method: string
  readonly source: 'manual' | 'ai_usage'
}

export const METRICS_VERSION = 1

const PLAN_NAMES: Record<MetricPlan, string> = { free: 'Grátis', pro: 'Pro', studio: 'Studio' }
const MONTHS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/

const isText = (value: unknown): value is string => typeof value === 'string' && value.trim().length > 0

/** "2026-11-09" → "9 nov 2026" (nulo se a data não existe). */
export function formatMeasuredOn(iso: string): string | null {
  const m = ISO_DATE.exec(iso)
  if (!m) return null
  const [year, month, day] = [Number(m[1]), Number(m[2]), Number(m[3])]
  const date = new Date(Date.UTC(year, month - 1, day))
  if (date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) return null
  return `${day} ${MONTHS[month - 1]} ${year}`
}

/** O que impede o número de aparecer (vazio = pode mostrar). As regras da seção 10. */
export function metricProblems(m: SiteMetric): string[] {
  const problems: string[] = []
  for (const field of ['id', 'label', 'display', 'description', 'method'] as const) {
    if (!isText(m[field])) problems.push(`${field} vazio`)
  }
  if (m.kind !== 'medicao' && m.kind !== 'fato') problems.push('kind inválido')
  if (m.source !== 'manual' && m.source !== 'ai_usage') problems.push('source inválido')
  if (m.plan !== undefined && !(m.plan in PLAN_NAMES)) problems.push('plano inválido')
  if (m.kind === 'medicao') {
    if (!m.measuredOn || formatMeasuredOn(m.measuredOn) === null) problems.push('medição sem data válida')
    if (!Number.isInteger(m.samples) || (m.samples ?? 0) < 1) problems.push('medição sem amostras')
  }
  if (m.kind === 'fato' && (m.measuredOn !== undefined || m.samples !== undefined)) {
    problems.push('fato não leva data nem amostras')
  }
  const display = typeof m.display === 'string' ? m.display : ''
  if (m.approx && !display.startsWith('~')) problems.push('aproximado precisa começar com "~"')
  if (/\bm[ée]dia\b/i.test(display) && (m.samples ?? 0) < 10) problems.push('"média" só com 10 amostras ou mais')
  if (/%|\bvezes\b|\d\s*x\b/i.test(`${display} ${m.description ?? ''}`)) problems.push('sem porcentagem nem "x vezes"')
  return problems
}

/** A nota de rodapé do cartão: "Teste interno · 9 nov 2026 · plano Studio · 1 medição". */
export function metricFootnote(m: SiteMetric): string {
  if (m.kind === 'fato') return `Como funciona: ${m.method.charAt(0).toLocaleLowerCase('pt-BR')}${m.method.slice(1)}`
  const parts = ['Teste interno']
  const when = m.measuredOn ? formatMeasuredOn(m.measuredOn) : null
  if (when) parts.push(when)
  if (m.plan) parts.push(`plano ${PLAN_NAMES[m.plan]}`)
  const n = m.samples ?? 0
  const noun = m.sampleLabel ?? { one: 'medição', other: 'medições' }
  parts.push(`${n} ${n === 1 ? noun.one : noun.other}`)
  return parts.join(' · ')
}

function looksLikeMetric(value: unknown): value is SiteMetric {
  if (typeof value !== 'object' || value === null) return false
  const v = value as Record<string, unknown>
  return isText(v.id) && isText(v.display) && (v.kind === 'medicao' || v.kind === 'fato')
}

/** Os números que podem aparecer, na ordem do arquivo (os que têm problema ficam de fora). */
export function readMetrics(data: unknown = raw): SiteMetric[] {
  const list = (data as { version?: unknown; metrics?: unknown } | null)?.metrics
  if ((data as { version?: unknown } | null)?.version !== METRICS_VERSION || !Array.isArray(list)) return []
  return list.filter(looksLikeMetric).filter((m) => metricProblems(m).length === 0)
}

export const SITE_METRICS: readonly SiteMetric[] = readMetrics()

export function metricById(id: string): SiteMetric | undefined {
  return SITE_METRICS.find((m) => m.id === id)
}
