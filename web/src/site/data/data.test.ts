import { describe, expect, it } from 'vitest'
// A fonte única dos preços e das franquias fica no servidor; o site lê uma cópia gerada (plans.json). Se o servidor
// mudar, este teste reprova: rode `python scripts/site_metrics.py plans --write` (docs/MIRA_SITE.md, anexo A.3.8).
import serverPlans from '../../../../app/services/business/plans.py?raw'
import serverQuota from '../../../../app/services/business/quota.py?raw'
import { SECTIONS } from './sections'
import { SITE_METRICS, formatMeasuredOn, metricById, metricFootnote, metricProblems, readMetrics } from './metrics'
import type { SiteMetric } from './metrics'
import plans from './plans.json'

describe('números do site (metrics.json)', () => {
  it('os três cartões passam nas regras, na ordem do arquivo', () => {
    expect(SITE_METRICS.map((m) => m.id)).toEqual(['resposta', 'audio', 'nota-xml'])
  })

  it('as notas de rodapé dizem data, plano e amostras', () => {
    expect(metricFootnote(metricById('resposta') as SiteMetric)).toBe('Teste interno · 9 nov 2026 · plano Studio · 1 medição')
    expect(metricFootnote(metricById('audio') as SiteMetric)).toBe('Teste interno · 9 nov 2026 · 1 áudio')
    expect(metricFootnote(metricById('nota-xml') as SiteMetric)).toBe('Como funciona: leitura direta do arquivo, sem IA')
  })

  it('reprova o que não pode aparecer', () => {
    const base = metricById('resposta') as SiteMetric
    expect(metricProblems({ ...base, display: '7 s' })).toContain('aproximado precisa começar com "~"')
    expect(metricProblems({ ...base, measuredOn: undefined })).toContain('medição sem data válida')
    expect(metricProblems({ ...base, measuredOn: '2026-02-30' })).toContain('medição sem data válida')
    expect(metricProblems({ ...base, samples: 0 })).toContain('medição sem amostras')
    expect(metricProblems({ ...base, display: '~7 s em média' })).toContain('"média" só com 10 amostras ou mais')
    expect(metricProblems({ ...base, description: '3x mais rápido' })).toContain('sem porcentagem nem "x vezes"')
    expect(metricProblems({ ...base, method: ' ' })).toContain('method vazio')
  })

  it('arquivo de outra versão ou estragado não mostra nada', () => {
    expect(readMetrics({ version: 2, metrics: [] })).toEqual([])
    expect(readMetrics(null)).toEqual([])
    expect(readMetrics({ version: 1, metrics: [{ id: 'x' }] })).toEqual([])
  })

  it('datas por extenso', () => {
    expect(formatMeasuredOn('2026-11-09')).toBe('9 nov 2026')
    expect(formatMeasuredOn('2026-13-01')).toBeNull()
  })
})

// ---------- planos: plans.json igual ao servidor ----------

/** O texto a partir da definição `NOME: tipo = {` ou `NOME = {` (não de uma menção num comentário). */
function pyDict(source: string, name: string): string {
  const start = source.search(new RegExp(`^${name}(?::[^=\\n]*)?\\s*=\\s*\\{`, 'm'))
  expect(start, `${name} não encontrado`).toBeGreaterThanOrEqual(0)
  return source.slice(start)
}

const pyNumber = (expr: string): number | null => {
  const text = expr.trim().replace(/_/g, '')
  if (text === 'None') return null
  return text.split('*').reduce((acc, part) => acc * Number(part.trim()), 1)
}

describe('planos (plans.json)', () => {
  it('preços, anual, fundador e assinatura batem com plans.py', () => {
    const prices = /MONTHLY_PRICE_CENTS = \{"free": ([\d_]+), "pro": ([\d_]+), "studio": ([\d_]+)\}/.exec(serverPlans)
    expect(prices).not.toBeNull()
    const [free, pro, studio] = (prices ?? []).slice(1).map((v) => Number(v.replace(/_/g, '')))
    expect(plans.plans.map((p) => p.monthlyCents)).toEqual([free, pro, studio])
    const months = Number(/ANNUAL_MONTHS_FREE = (\d+)/.exec(serverPlans)?.[1])
    expect(plans.annualMonthsFree).toBe(months)
    expect(plans.plans.map((p) => p.annualCents)).toEqual([free, pro, studio].map((c) => c * (12 - months)))
    expect(plans.founderMonths).toBe(Number(/FOUNDER_PRICE_MONTHS = (\d+)/.exec(serverPlans)?.[1]))
    expect(plans.subscriptionOpen).toBe(/SUBSCRIPTION_OPEN = True/.test(serverPlans))
  })

  it('as franquias batem com quota.py', () => {
    const block = pyDict(serverQuota, 'PLAN_LIMITS')
    for (const plan of plans.plans) {
      const body = new RegExp(`"${plan.id}":\\s*\\{([^}]*)\\}`).exec(block)?.[1] ?? ''
      const limits = Object.fromEntries(
        Array.from(body.matchAll(/"(\w+)":\s*([^,\n]+)/g), (m) => [m[1], pyNumber(m[2])] as const),
      )
      expect(plan.limits, plan.id).toEqual(limits)
    }
  })
})

describe('seções', () => {
  it('ids únicos e números em ordem', () => {
    expect(new Set(SECTIONS.map((s) => s.id)).size).toBe(SECTIONS.length)
    expect(SECTIONS.map((s) => s.n)).toEqual(SECTIONS.map((_, i) => String(i + 1).padStart(2, '0')))
  })
})
