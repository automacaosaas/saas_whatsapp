// Planos e uso do mês (GET /plans e GET /usage): os números vêm sempre do servidor; aqui só se formata e se busca. A lua
// do mês (o limite que a pessoa vê) tem as palavras dela em lib/meter.ts.
import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import { planNames } from './plans'
import type { MonthUsage, PlansCatalog, UsageItem, UsageMetric } from './types'

const MONTHS = [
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

/** "R$ 97", "R$ 1.970", "R$ 0": centavos de real, sem os centavos quando o valor é redondo. */
export function formatPrice(cents: number): string {
  const reais = cents / 100
  const whole = Number.isInteger(reais)
  return `R$ ${reais.toLocaleString('pt-BR', { minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: 2 })}`
}

/** "1.000" no jeito brasileiro. */
export const formatCount = (n: number) => n.toLocaleString('pt-BR')

/** "1º de dezembro", a partir de "2026-12-01" (a data em que o mês renova, ou qualquer outro dia do ano). */
export function formatResetDay(isoDay: string): string {
  const [, month, day] = isoDay.split('-').map(Number)
  const ordinal = day === 1 ? '1º' : String(day)
  return `${ordinal} de ${MONTHS[month - 1] ?? ''}`.trim()
}

/**
 * Nome de cada medida na tela, sem jargão. Os pedidos não têm nome aqui: o que a pessoa vê é o uso do mês (a lua), e
 * "Pedidos" é só uma das partes dele (lib/meter.ts).
 */
export const meterLabels: Record<Exclude<UsageMetric, 'owner_requests'>, string> = {
  customer_replies: 'Atendimentos',
  carousels: 'Carrosséis',
  carousels_premium: 'Capricho máximo',
  documents: 'Notas fiscais',
  voice_seconds: 'Áudio',
  site_reads: 'Leituras do site',
}

/** Substantivo para o leitor de tela: "12 de 300 pedidos usados". */
const meterNouns: Record<UsageMetric, string> = {
  customer_replies: 'atendimentos',
  owner_requests: 'pedidos',
  carousels: 'carrosséis',
  carousels_premium: 'carrosséis em capricho máximo',
  documents: 'notas',
  voice_seconds: 'segundos de áudio',
  site_reads: 'leituras do site',
}

/** O que o medidor diz em uma linha. */
export function meterValue(item: UsageItem): string {
  const plan = item.includedIn ? planNames[item.includedIn] : null
  switch (item.state) {
    case 'soon':
      return item.limit ? `Em breve: ${formatCount(item.limit)} por mês, com o WhatsApp` : `Em breve${plan ? `, no ${plan}` : ''}`
    case 'not_included':
      return plan ? `No ${plan}` : 'Fora do seu plano'
    case 'limit':
      return 'Acabou este mês'
    default:
      return item.limit === null ? `${formatCount(item.used)} usados` : `${formatCount(item.used)} de ${formatCount(item.limit)}`
  }
}

/** Frase completa para o leitor de tela. */
export function meterSpoken(item: UsageItem): string {
  if (item.limit === null) return `${formatCount(item.used)} ${meterNouns[item.metric]} usados`
  return `${formatCount(item.used)} de ${formatCount(item.limit)} ${meterNouns[item.metric]} usados`
}

/** A medida do mês, quando a resposta tem. */
export function usageItem(usage: MonthUsage | null | undefined, metric: UsageMetric): UsageItem | undefined {
  return usage?.items.find((item) => item.metric === metric)
}

interface Loaded<T> {
  data: T | null
  failed: boolean
  /** Busca de novo (depois de um erro, ou quando o uso pode ter mudado). */
  refresh: () => void
}

function useLoad<T>(load: () => Promise<T>, enabled: boolean): Loaded<T> {
  const [data, setData] = useState<T | null>(null)
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!enabled) return
    let current = true
    load()
      .then((value) => {
        if (!current) return
        setData(value)
        setFailed(false)
      })
      .catch(() => current && setFailed(true))
    return () => {
      current = false
    }
  }, [load, enabled, attempt])

  const refresh = useCallback(() => setAttempt((n) => n + 1), [])
  return { data, failed, refresh }
}

/** Planos, preços e franquias. */
export function usePlansCatalog(): Loaded<PlansCatalog> {
  return useLoad(api.plans, true)
}

/** O uso do mês da empresa. Com `enabled` falso, nada é buscado (ex.: fora do Studio, para o capricho máximo). */
export function useMonthUsage(enabled = true): Loaded<MonthUsage> {
  return useLoad(api.usage, enabled)
}

/** O que o seletor "Capricho máximo" do Criar precisa saber da franquia dele. */
export interface PremiumAllowance {
  limit: number | null
  /** Acabou este mês: o seletor fica desligado, com a data em que volta. */
  exhausted: boolean
  resetsOn: string
}

export function premiumAllowance(usage: MonthUsage | null | undefined): PremiumAllowance | null {
  const item = usageItem(usage, 'carousels_premium')
  if (!usage || !item) return null
  return { limit: item.limit, exhausted: item.state === 'limit', resetsOn: usage.resetsOn }
}
