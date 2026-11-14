// Cérebro e a lua do mês: embaixo do botão de ler o site, quanto ler o site usa do mês (o número vem do servidor), que
// a primeira leitura não conta, que no modo econômico reler volta no dia 1º e que no Grátis reler é do Pro.
import { screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { BrainLayer, Me, UsageMeter } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe, makeMeter } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Brain } from './Brain'

const state = vi.hoisted(() => ({
  me: null as Me | null,
  meter: null as UsageMeter | null,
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

beforeEach(() => {
  state.me = makeMe({ plan: 'pro' })
  state.meter = null
  // O resto da tela (o ramo e o que falta saber) não importa aqui.
  mockApi({})
})

afterEach(() => vi.unstubAllGlobals())

const line = () => screen.queryByTestId('site-read-line')

describe('Cérebro: ler o site e o uso do mês', () => {
  it('a primeira leitura não conta no uso do mês', () => {
    state.meter = makeMeter({ plan: 'free', siteRead: { firstIsFree: true, inPlan: true, percent: null } })
    renderAt(<Brain />, '/cerebro')
    expect(line()).toHaveTextContent('A primeira leitura do site não conta no seu uso do mês.')
  })

  it('no Pro, reler usa cerca de 5% do mês (o número do servidor)', () => {
    state.meter = makeMeter({ siteRead: { firstIsFree: false, inPlan: true, percent: 5 } })
    renderAt(<Brain />, '/cerebro')
    expect(line()).toHaveTextContent('Ler o site de novo usa cerca de 5% do seu mês.')
  })

  it('no modo econômico, reler volta no dia 1º', () => {
    state.meter = makeMeter({ percent: 100, state: 'economy', economyReserve: 20, paused: ['site'] })
    renderAt(<Brain />, '/cerebro')
    expect(line()).toHaveTextContent('Ler o site de novo volta em 1º de dezembro.')
  })

  it('no Grátis, depois da primeira, reler é do Pro', () => {
    state.me = makeMe({ plan: 'free' })
    state.meter = makeMeter({ plan: 'free', siteRead: { firstIsFree: false, inPlan: false, percent: null } })
    renderAt(<Brain />, '/cerebro')
    expect(line()).toHaveTextContent('Ler o site de novo faz parte do Pro. Conhecer o Pro')
    expect(within(line()!).getByRole('link', { name: 'Conhecer o Pro' })).toHaveAttribute('href', '/planos?plano=pro')
  })

  it('sem a lua (ainda não chegou), nada aparece', () => {
    renderAt(<Brain />, '/cerebro')
    expect(line()).not.toBeInTheDocument()
  })
})
