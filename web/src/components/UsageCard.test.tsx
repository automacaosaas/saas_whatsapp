import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { MonthUsage, UsageItem } from '../lib/types'
import { mockApi } from '../test/api'
import { renderAt } from '../test/utils'
import { UsageCard } from './UsageCard'

afterEach(() => {
  vi.unstubAllGlobals()
})

const item = (metric: UsageItem['metric'], overrides: Partial<UsageItem> = {}): UsageItem => ({
  metric,
  used: 0,
  limit: 0,
  remaining: 0,
  percent: 100,
  period: '2026-11',
  state: 'not_included',
  includedIn: 'studio',
  ...overrides,
})

function usage(plan: MonthUsage['plan'], items: UsageItem[], demo = false): MonthUsage {
  return { plan, period: '2026-11', resetsOn: '2026-12-01', meters: ['customer_replies', 'owner_requests', 'carousels'], items, demo }
}

const freeUsage = usage('free', [
  item('customer_replies', { state: 'soon', includedIn: 'pro' }),
  item('owner_requests', { used: 12, limit: 30, remaining: 18, percent: 40, state: 'ok', includedIn: 'free' }),
  item('carousels'),
  item('carousels_premium'),
])

const rows = () => within(screen.getByRole('region', { name: 'Seu uso este mês' })).getAllByRole('listitem')

describe('Seu uso este mês', () => {
  it('mostra os 3 medidores com os números do servidor e quando a franquia renova', async () => {
    mockApi({ 'GET /api/usage': { body: freeUsage } })
    renderAt(<UsageCard />)

    expect(await screen.findByText('Renova em 1º de dezembro.')).toBeInTheDocument()
    expect(rows().map((row) => row.textContent)).toEqual([
      'AtendimentosEm breve, no Pro',
      'Pedidos à Mira12 de 30',
      'CarrosséisNo Studio',
    ])
    // Só o que conta de verdade ganha a barra, com o número para o leitor de tela.
    const [meter] = screen.getAllByRole('meter')
    expect(meter).toHaveAccessibleName('Pedidos à Mira')
    expect(meter).toHaveAttribute('aria-valuenow', '12')
    expect(meter).toHaveAttribute('aria-valuemax', '30')
    expect(meter).toHaveAttribute('aria-valuetext', '12 de 30 pedidos usados')
    expect(screen.getByRole('link', { name: 'Ver planos' })).toHaveAttribute('href', '/planos')
  })

  it('a partir de 80% o número fica em destaque, e no fim diz que acabou', async () => {
    mockApi({
      'GET /api/usage': {
        body: usage('studio', [
          item('customer_replies', { limit: 800, state: 'soon', includedIn: 'pro' }),
          item('owner_requests', { used: 600, limit: 600, remaining: 0, percent: 100, state: 'limit', includedIn: 'free' }),
          item('carousels', { used: 17, limit: 20, remaining: 3, percent: 85, state: 'warning' }),
          item('carousels_premium', { used: 2, limit: 5, remaining: 3, percent: 40, state: 'ok' }),
        ]),
      },
    })
    renderAt(<UsageCard />)

    await screen.findByText('Renova em 1º de dezembro.')
    const [replies, requests, carousels] = rows()
    expect(replies).toHaveTextContent('Em breve: 800 por mês, com o WhatsApp')
    expect(requests).toHaveTextContent('Acabou este mês')
    expect(requests).toHaveTextContent('Usei os 600 deste mês.')
    expect(within(requests).getByText('Acabou este mês')).toHaveClass('text-amber-800')
    expect(within(carousels).getByText('17 de 20')).toHaveClass('text-amber-800')
    expect(carousels).toHaveTextContent('Capricho máximo: 2 de 5')
    expect(screen.getAllByRole('meter').map((m) => m.getAttribute('aria-valuenow'))).toEqual(['600', '17'])
  })

  it('no modo demonstração avisa que nada conta', async () => {
    mockApi({ 'GET /api/usage': { body: { ...freeUsage, demo: true } } })
    renderAt(<UsageCard />)
    expect(await screen.findByText('No modo demonstração, nada conta na franquia.')).toBeInTheDocument()
  })

  it('enquanto carrega diz isso ao leitor de tela; se falhar, oferece tentar de novo', async () => {
    let fail = true
    const api = mockApi({ 'GET /api/usage': () => (fail ? { status: 500, body: {} } : { body: freeUsage }) })
    renderAt(<UsageCard />)
    expect(screen.getByRole('region', { name: 'Seu uso este mês' })).toHaveAttribute('aria-busy', 'true')
    expect(screen.getByText('Carregando seu uso…')).toBeInTheDocument()

    const retry = await screen.findByRole('button', { name: 'Tentar de novo' })
    expect(screen.getByText(/Não consegui ver seu uso agora/)).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument() // calmo: não interrompe quem está no Início
    fail = false
    await userEvent.click(retry)
    expect(await screen.findByText('12 de 30')).toBeInTheDocument()
    expect(api.called('GET', '/api/usage')).toHaveLength(2)
  })

  it('busca de novo quando o app volta a ficar à vista', async () => {
    const api = mockApi({ 'GET /api/usage': { body: freeUsage } })
    renderAt(<UsageCard />)
    await screen.findByText('12 de 30')

    Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' })
    document.dispatchEvent(new Event('visibilitychange'))
    await waitFor(() => expect(api.called('GET', '/api/usage')).toHaveLength(2))
    Reflect.deleteProperty(document, 'visibilityState')
  })
})
