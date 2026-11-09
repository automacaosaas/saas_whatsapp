import { describe, expect, it } from 'vitest'
// Os preços do servidor, como texto: a fonte única fica lá; as frases curtas do app precisam bater com ela.
import serverPlans from '../../app/services/business/plans.py?raw'
import { PRO_PRICE, STUDIO_PRICE } from './config'
import { formatPrice } from './lib/usage'

describe('preços fora da tela Planos', () => {
  it('batem com os do servidor', () => {
    const match = serverPlans.match(/MONTHLY_PRICE_CENTS = \{"free": ([\d_]+), "pro": ([\d_]+), "studio": ([\d_]+)\}/)
    expect(match).not.toBeNull()
    const [, , pro, studio] = (match ?? []).map((value) => Number(String(value).replaceAll('_', '')))
    expect(PRO_PRICE).toBe(formatPrice(pro))
    expect(STUDIO_PRICE).toBe(formatPrice(studio))
  })
})
