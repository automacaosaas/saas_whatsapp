// O Cérebro com as notas fiscais (F1.7 montada pela integração): "Notas de <mês>" mora dentro da camada Financeiro,
// e só nela. A loja é de mentira; o servidor das notas também.
import { screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { BrainLayer, Me } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Brain } from './Brain'

const state = vi.hoisted(() => ({
  me: null as Me | null,
  brain: [] as BrainLayer[],
  connectors: [],
  readSite: vi.fn(),
  readingSite: false,
  reloadWorkspace: vi.fn(),
  teachFact: vi.fn(),
  correctFact: vi.fn(),
  forgetFact: vi.fn(),
}))

vi.mock('../lib/store', () => ({ useStore: () => state }))

const layer = (id: BrainLayer['id'], title: string): BrainLayer => ({
  id,
  title,
  description: `Sobre ${title}`,
  facts: [],
  items: [],
})

const month = {
  month: '2026-11',
  label: 'novembro',
  currentMonth: '2026-11',
  documents: [],
  savedCount: 0,
  reviewCount: 0,
  savedTotalCents: 0,
}

beforeEach(() => {
  state.me = makeMe({ plan: 'pro' })
  state.brain = [layer('identity', 'Identidade'), layer('finance', 'Financeiro')]
})

afterEach(() => vi.unstubAllGlobals())

describe('Cérebro › Financeiro', () => {
  it('as notas do mês e o pacote do contador ficam dentro do Financeiro', async () => {
    mockApi({ 'GET /api/documents': { body: month } })
    renderAt(<Brain />, '/cerebro')

    const notes = await screen.findByRole('heading', { level: 3, name: 'Notas de novembro' })
    const finance = screen.getByRole('heading', { level: 2, name: 'Financeiro' }).closest('section') as HTMLElement
    expect(finance).toContainElement(notes)
    expect(within(finance).getByRole('button', { name: 'Baixar para o contador' })).toBeDisabled()
    expect(within(finance).getByRole('button', { name: 'Enviar nota ou recibo' })).toBeInTheDocument()

    const identity = screen.getByRole('heading', { level: 2, name: 'Identidade' }).closest('section') as HTMLElement
    expect(within(identity).queryByText(/Notas de/)).not.toBeInTheDocument()
  })
})
