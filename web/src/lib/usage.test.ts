import { describe, expect, it } from 'vitest'
import { makeMeter } from '../test/fixtures'
import type { MonthUsage, UsageItem } from './types'
import { formatPrice, formatResetDay, meterLabels, meterSpoken, meterValue, premiumAllowance } from './usage'

const item = (overrides: Partial<UsageItem>): UsageItem => ({
  metric: 'owner_requests',
  used: 0,
  limit: 30,
  remaining: 30,
  percent: 0,
  period: '2026-11',
  state: 'ok',
  includedIn: 'free',
  ...overrides,
})

describe('formatar planos e uso', () => {
  it.each([
    [0, 'R$ 0'],
    [9700, 'R$ 97'],
    [97000, 'R$ 970'],
    [197000, 'R$ 1.970'],
    [4990, 'R$ 49,90'],
  ])('%i centavos viram "%s"', (cents, text) => {
    expect(formatPrice(cents)).toBe(text)
  })

  it('diz o dia em que o mês renova', () => {
    expect(formatResetDay('2026-12-01')).toBe('1º de dezembro')
    expect(formatResetDay('2027-01-01')).toBe('1º de janeiro')
    expect(formatResetDay('2026-03-15')).toBe('15 de março')
  })

  it('cada estado do medidor tem a sua frase', () => {
    expect(meterValue(item({ used: 12, limit: 300 }))).toBe('12 de 300')
    expect(meterValue(item({ used: 1200, limit: 3000, state: 'warning' }))).toBe('1.200 de 3.000')
    expect(meterValue(item({ used: 30, state: 'limit' }))).toBe('Acabou este mês')
    expect(meterValue(item({ metric: 'carousels', limit: 0, state: 'not_included', includedIn: 'studio' }))).toBe('No Studio')
    expect(meterValue(item({ metric: 'customer_replies', limit: 400, state: 'soon', includedIn: 'pro' }))).toBe(
      'Em breve: 400 por mês, com o WhatsApp',
    )
    expect(meterValue(item({ metric: 'customer_replies', limit: 0, state: 'soon', includedIn: 'pro' }))).toBe('Em breve, no Pro')
  })

  it('o leitor de tela ouve a frase inteira', () => {
    expect(meterSpoken(item({ used: 12, limit: 300 }))).toBe('12 de 300 pedidos usados')
    expect(meterSpoken(item({ metric: 'carousels', used: 3, limit: 20 }))).toBe('3 de 20 carrosséis usados')
  })

  it('"Pedidos à Mira" (ou à Luvela) não tem mais nome na tela: o que se vê é o uso do mês (a lua)', () => {
    expect(Object.keys(meterLabels)).not.toContain('owner_requests')
    expect(Object.values(meterLabels).join(' ')).not.toMatch(/pedidos/i)
    expect(meterLabels.carousels_premium).toBe('Capricho máximo')
  })

  it('o capricho máximo sabe quando acabou', () => {
    const usage = (state: UsageItem['state']): MonthUsage => ({
      plan: 'studio',
      period: '2026-11',
      resetsOn: '2026-12-01',
      meters: ['carousels'],
      items: [item({ metric: 'carousels_premium', limit: 5, used: state === 'limit' ? 5 : 1, state })],
      demo: false,
      meter: makeMeter({ plan: 'studio', carousels: { used: 1, limit: 20, premiumUsed: state === 'limit' ? 5 : 1, premiumLimit: 5 } }),
    })
    expect(premiumAllowance(null)).toBeNull()
    expect(premiumAllowance(usage('ok'))).toEqual({ limit: 5, exhausted: false, resetsOn: '2026-12-01' })
    expect(premiumAllowance(usage('limit'))).toEqual({ limit: 5, exhausted: true, resetsOn: '2026-12-01' })
  })
})
