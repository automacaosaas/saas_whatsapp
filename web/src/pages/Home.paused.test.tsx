// O Início com o mês cheio: a caixa de mensagem vira o aviso com a data de volta, e os atalhos de um toque (as
// sugestões embaixo da caixa, as ideias de rotina, o "Escrever o pedido" dos Primeiros passos) não levam a um beco sem
// saída: saem, ou dizem por que esperam. Na demonstração a conversa nunca é pausada, e tudo continua. A loja é a de
// verdade; o servidor, de mentira.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FORBIDDEN_WORDS, laterLine } from '../lib/meter'
import { StoreProvider } from '../lib/store'
import type { CompanyProfile, FirstStep, UsageMeter } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe, makeMeter, workspaceRoutes } from '../test/fixtures'
import { Home } from './Home'

const CHIPS = ['Leia meu site e monte o cérebro da empresa', 'Cobre quem está atrasado todo dia 5', 'Lembre os clientes 1 dia antes do horário']

const pausedPro = makeMeter({ percent: 100, state: 'paused', paused: ['chat', 'voice', 'documents', 'site'] })
const pausedFree = makeMeter({
  plan: 'free',
  percent: 100,
  state: 'paused',
  paused: ['chat', 'voice'],
  parts: [
    { key: 'chat', percent: 88, tiny: false },
    { key: 'voice', percent: 12, tiny: false },
    { key: 'documents', percent: null, tiny: false },
    { key: 'site', percent: null, tiny: false },
  ],
  siteRead: { firstIsFree: false, inPlan: false, percent: null },
})

const step = (id: string, title: string, action: FirstStep['action'], done = false, active = false): FirstStep => ({
  id,
  title,
  detail: `Detalhe de ${title}`,
  done,
  active,
  action,
})

const asking: CompanyProfile = {
  segment: 'servicos',
  segmentLabel: 'Serviços e autônomos',
  guess: null,
  segments: [{ id: 'servicos', label: 'Serviços e autônomos', hint: 'Eletricista, diarista' }],
  firstSteps: {
    segment: 'servicos',
    segmentLabel: 'Serviços e autônomos',
    done: 1,
    total: 2,
    steps: [
      step('site', 'Me mostrar seu site', { type: 'site' }, true),
      step('reminder', 'Marcar um lembrete seu', { type: 'ask', text: 'Me lembre de pagar o contador todo dia 10' }, false, true),
    ],
  },
}

function Where() {
  const location = useLocation()
  return <output data-testid="where">{location.pathname}</output>
}

function renderHome(meter: UsageMeter, profile?: CompanyProfile) {
  const api = mockApi({
    ...workspaceRoutes(makeMe({ plan: meter.plan, agentMode: meter.demo ? 'demo' : 'ai', meter })),
    'GET /api/notices': { body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } },
    'GET /api/usage/meter': { body: meter },
    ...(profile ? { 'GET /api/company': { body: profile } } : {}),
  })
  render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="*" element={null} />
        </Routes>
        <Where />
      </MemoryRouter>
    </StoreProvider>,
  )
  return api
}

beforeEach(() => localStorage.clear())

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('o Início com o mês cheio', () => {
  it('com a lua normal, as sugestões e as ideias de rotina estão lá (um toque abre o pedido no chat)', async () => {
    renderHome(makeMeter({ percent: 37 }))
    for (const chip of CHIPS) expect(await screen.findByRole('button', { name: chip })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Rotinas' }))
    expect(within(screen.getByRole('list', { name: 'Ideias de rotina' })).getAllByRole('button')).toHaveLength(2)
    expect(screen.getByText(/Toque numa ideia/)).toBeInTheDocument()
  })

  it('pausado: a caixa diz por quê e quando volta, e nenhuma sugestão fica para levar a um pedido sem resposta', async () => {
    const api = renderHome(pausedPro)

    const notice = await screen.findByTestId('composer-paused')
    expect(notice).toHaveTextContent('Seu mês encheu. Eu volto a responder aqui em 1º de dezembro. Seus lembretes e avisos continuam.')
    expect(within(notice).getByRole('link', { name: 'Ver planos' })).toHaveAttribute('href', '/planos')
    for (const chip of CHIPS) expect(screen.queryByRole('button', { name: chip })).not.toBeInTheDocument()

    // As ideias de rotina (que também abrem um pedido no chat) saem junto; a frase não manda tocar em nada.
    await userEvent.click(screen.getByRole('button', { name: 'Rotinas' }))
    expect(screen.getByText('Nenhuma rotina ainda.')).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'Ideias de rotina' })).not.toBeInTheDocument()
    expect(screen.queryByText(/Toque numa ideia/)).not.toBeInTheDocument()

    // Nada na tela levou ao chat novo, e nenhuma conversa foi pedida ao servidor.
    expect(screen.getByTestId('where')).toHaveTextContent('/')
    expect(api.called('POST', '/api/threads')).toHaveLength(0)
  })

  it('Grátis cheio: o aviso leva ao Pro, e as sugestões saem', async () => {
    renderHome(pausedFree)

    const notice = await screen.findByTestId('composer-paused')
    expect(notice).toHaveTextContent('O uso grátis deste mês acabou. Eu volto em 1º de dezembro.')
    expect(within(notice).getByRole('link', { name: 'Conhecer o Pro' })).toHaveAttribute('href', '/planos?plano=pro')
    for (const chip of CHIPS) expect(screen.queryByRole('button', { name: chip })).not.toBeInTheDocument()
  })

  it('na demonstração a conversa nunca é pausada: mesmo com a lua cheia, as sugestões continuam', async () => {
    renderHome({ ...pausedFree, demo: true })

    for (const chip of CHIPS) expect(await screen.findByRole('button', { name: chip })).toBeInTheDocument()
    expect(screen.queryByTestId('composer-paused')).not.toBeInTheDocument()
  })

  it('a lua esvazia (plano novo ou dia 1º): as sugestões voltam', async () => {
    let current: UsageMeter = pausedPro
    mockApi({
      ...workspaceRoutes(makeMe({ plan: 'pro', agentMode: 'ai', meter: pausedPro })),
      'GET /api/notices': { body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } },
      'GET /api/usage/meter': () => ({ body: current }),
    })
    render(
      <StoreProvider>
        <MemoryRouter initialEntries={['/']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <Home />
        </MemoryRouter>
      </StoreProvider>,
    )
    await screen.findByTestId('composer-paused')
    expect(screen.queryByRole('button', { name: CHIPS[1] })).not.toBeInTheDocument()

    // Abrir o detalhe da lua busca o uso de novo: a lua nova chegou.
    current = makeMeter({ period: '2026-12', resetsOn: '2027-01-01', percent: 0 })
    await userEvent.click(screen.getByRole('button', { name: 'Volta dia 1º: o uso do mês encheu' }))
    expect(await screen.findByRole('button', { name: CHIPS[1] })).toBeInTheDocument()
    expect(screen.queryByTestId('composer-paused')).not.toBeInTheDocument()
  })

  it('Primeiros passos: "Escrever o pedido" não escreve numa caixa que não está à vista; o passo diz quando volta', async () => {
    renderHome(pausedFree, asking)

    const card = await screen.findByRole('region', { name: 'Vamos começar, Luiz' })
    await waitFor(() => expect(within(card).getByTestId('step-paused')).toBeInTheDocument())
    expect(within(card).getByTestId('step-paused')).toHaveTextContent('Este pedido fica para 1º de dezembro: o uso grátis deste mês acabou.')
    expect(within(card).queryByRole('button', { name: 'Escrever o pedido' })).not.toBeInTheDocument()
    expect(within(card).queryByText(/Eu deixo o pedido na caixa de mensagem/)).not.toBeInTheDocument()
  })

  it('a frase do passo que espera é calma e sem palavra proibida, nos três planos', () => {
    expect(laterLine(pausedPro)).toBe('Este pedido fica para 1º de dezembro: o mês encheu.')
    expect(laterLine({ ...pausedPro, plan: 'studio' })).toBe('Este pedido fica para 1º de dezembro: o mês encheu.')
    expect(laterLine(pausedFree)).toBe('Este pedido fica para 1º de dezembro: o uso grátis deste mês acabou.')
    for (const meter of [pausedPro, pausedFree]) for (const word of FORBIDDEN_WORDS) expect(laterLine(meter)).not.toMatch(word)
  })
})
