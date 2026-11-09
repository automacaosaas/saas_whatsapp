// O Início montado com os cartões da Fase 1: "Primeiros passos" (IN3) e "Seu uso este mês". Enquanto o cartão de
// primeiros passos aparece, o Início fica calmo: saem a pílula do topo, as sugestões e as abas, os avisos de primeiro
// uso saem da lista e nenhum aviso tem o botão escuro. A loja é a de verdade; o servidor, de mentira.
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { dayLine } from '../lib/home'
import { StoreProvider } from '../lib/store'
import type { CompanyProfile, FirstStep, MonthUsage, Notice } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe, makeNotice, workspaceRoutes } from '../test/fixtures'
import { Home } from './Home'

const brainThin = makeNotice({
  id: '7',
  kind: 'brain_thin',
  severity: 'tip',
  title: 'Ainda sei pouco sobre a empresa',
  body: 'Me ensine o básico no Cérebro: o que vocês fazem, horários e preços.',
  actionLabel: 'Ensinar',
  actionHref: '/cerebro',
})
const planTip = makeNotice({
  id: '8',
  kind: 'plan_upgrade',
  severity: 'tip',
  title: 'Deixe a Mira cuidar de mais coisas',
  body: 'No Pro, eu atendo pelo WhatsApp quando ele chegar.',
  actionLabel: 'Ver planos',
  actionHref: '/planos',
})

const overview = (list: Notice[], brief = 'Separei avisos para você.') => ({
  body: { brief, checkedAt: new Date().toISOString(), notices: list },
})

const step = (id: string, title: string, action: FirstStep['action'], done = false, active = false): FirstStep => ({
  id,
  title,
  detail: `Detalhe de ${title}`,
  done,
  active,
  action,
})

function company(steps: FirstStep[]): CompanyProfile {
  return {
    segment: 'servicos',
    segmentLabel: 'Serviços e autônomos',
    guess: null,
    segments: [{ id: 'servicos', label: 'Serviços e autônomos', hint: 'Eletricista, diarista' }],
    firstSteps: {
      segment: 'servicos',
      segmentLabel: 'Serviços e autônomos',
      done: steps.filter((s) => s.done).length,
      total: steps.length,
      steps,
    },
  }
}

const halfway = company([
  step('site', 'Me mostrar seu site', { type: 'site' }, true),
  step('reminder', 'Marcar um lembrete seu', { type: 'ask', text: 'Me lembre de pagar o contador todo dia 10' }, false, true),
  step('area', 'Me contar onde você atende', {
    type: 'teach',
    place: 'service.area',
    layer: 'identity',
    question: 'Em quais bairros você atende?',
    label: 'onde você atende',
  }),
])

const usage: MonthUsage = {
  plan: 'free',
  period: '2026-11',
  resetsOn: '2026-12-01',
  meters: ['customer_replies', 'owner_requests', 'carousels'],
  demo: true,
  items: [
    { metric: 'customer_replies', used: 0, limit: 0, remaining: 0, percent: 100, period: '2026-11', state: 'soon', includedIn: 'pro' },
    { metric: 'owner_requests', used: 0, limit: 30, remaining: 30, percent: 0, period: '2026-11', state: 'ok', includedIn: 'free' },
    { metric: 'carousels', used: 0, limit: 0, remaining: 0, percent: 100, period: '2026-11', state: 'not_included', includedIn: 'studio' },
  ],
}

function Where() {
  const location = useLocation()
  return (
    <output data-testid="where">
      {location.pathname}
      {location.state ? ` ${JSON.stringify(location.state)}` : ''}
    </output>
  )
}

function renderHome() {
  return render(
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
}

function server(profile: CompanyProfile, notices: Notice[], brief?: string) {
  return mockApi({
    ...workspaceRoutes(makeMe()),
    'GET /api/notices': overview(notices, brief),
    'GET /api/company': { body: profile },
    'GET /api/usage': { body: usage },
  })
}

const card = () => screen.findByRole('region', { name: 'Vamos começar, Luiz' })
const feed = () => screen.getByRole('group', { name: 'A Mira está de olho' })

beforeEach(() => localStorage.clear())

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('o Início com os Primeiros passos', () => {
  it('fica só a saudação, a caixa, o cartão, os avisos que não repetem o cartão e o uso do mês', async () => {
    server(halfway, [brainThin, planTip])
    renderHome()

    expect(await card()).toBeInTheDocument()
    // Saem a pílula do topo, as sugestões e as abas: o cartão já pede o que elas pediam.
    await waitFor(() => expect(screen.queryByRole('link', { name: /Conecte sua empresa/ })).not.toBeInTheDocument())
    expect(screen.queryByRole('button', { name: 'Cobre quem está atrasado todo dia 5' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Resumo da empresa' })).not.toBeInTheDocument()

    // "Ainda sei pouco" pede o mesmo que o cartão: sai da lista. O outro aviso fica, sem o botão escuro (o forte é o do
    // passo da vez).
    await waitFor(() => expect(within(feed()).getByText('Deixe a Mira cuidar de mais coisas')).toBeInTheDocument())
    expect(within(feed()).queryByText('Ainda sei pouco sobre a empresa')).not.toBeInTheDocument()
    expect(within(feed()).getByRole('link', { name: 'Ver planos' })).not.toHaveClass('btn-primary')

    // O uso do mês fica embaixo dos avisos, calmo (só um link).
    const meters = await screen.findByRole('region', { name: 'Seu uso este mês' })
    expect(await within(meters).findByText('No modo demonstração, nada conta na franquia.')).toBeInTheDocument()
    expect(within(meters).queryAllByRole('button')).toHaveLength(0)
  })

  it('"Agora não" devolve o Início de sempre, com os avisos todos', async () => {
    server(halfway, [brainThin, planTip])
    renderHome()

    await userEvent.click(within(await card()).getByRole('button', { name: 'Agora não' }))

    expect(screen.queryByRole('region', { name: 'Vamos começar, Luiz' })).not.toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Cobre quem está atrasado todo dia 5' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Resumo da empresa' })).toBeInTheDocument()
    expect(within(feed()).getByText('Ainda sei pouco sobre a empresa')).toBeInTheDocument()
    // De volta, o primeiro aviso tem o botão escuro.
    expect(within(feed()).getByRole('link', { name: 'Ensinar' })).toHaveClass('btn-primary')
  })

  it('"Escrever o pedido" deixa o pedido na caixa, sem enviar', async () => {
    server(halfway, [])
    renderHome()

    await userEvent.click(within(await card()).getByRole('button', { name: 'Escrever o pedido' }))

    expect(screen.getByRole('textbox', { name: 'Mensagem para a Mira' })).toHaveValue('Me lembre de pagar o contador todo dia 10')
    expect(screen.getByTestId('where').textContent).toBe('/')
  })

  it('o resumo que fala de um aviso escondido dá lugar à linha do dia', async () => {
    server(halfway, [brainThin], 'Separei 1 aviso para você. O mais importante: me ensinar o básico no Cérebro.')
    renderHome()

    expect(await card()).toBeInTheDocument()
    const heading = screen.getByRole('heading', { level: 1 })
    await waitFor(() => expect(within(feed()).getByText('Tudo certo por aqui.')).toBeInTheDocument())
    expect(heading.nextElementSibling).toHaveTextContent(dayLine(new Date()))
  })

  it('tudo feito: o cartão sai e o Início volta inteiro', async () => {
    const done = company([
      step('site', 'Me mostrar seu site', { type: 'site' }, true),
      step('reminder', 'Marcar um lembrete seu', { type: 'ask', text: 'Me lembre…' }, true),
    ])
    const api = server(done, [planTip])
    renderHome()

    // A loja já busca o perfil ao entrar (o Início abre sabendo se o cartão aparece); o cartão busca de novo ao montar.
    await waitFor(() => expect(api.called('GET', '/api/company').length).toBeGreaterThan(0))
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    expect(screen.queryByRole('region', { name: 'Vamos começar, Luiz' })).not.toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Resumo da empresa' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cobre quem está atrasado todo dia 5' })).toBeInTheDocument()
    expect(await within(feed()).findByRole('link', { name: 'Ver planos' })).toHaveClass('btn-primary')
  })
})
