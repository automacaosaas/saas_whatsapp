import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Me, PlansCatalog } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Plans } from './Plans'

const store = vi.hoisted(() => ({ me: null as Me | null, setPlan: vi.fn(() => Promise.resolve()) }))
vi.mock('../lib/store', () => ({ useStore: () => store }))

afterEach(() => {
  vi.unstubAllGlobals()
  store.setPlan.mockClear()
})

// O que o servidor manda em GET /api/plans (app/services/business/plans.py e quota.PLAN_LIMITS).
const catalog: PlansCatalog = {
  currency: 'BRL',
  annualMonthsFree: 2,
  founderMonths: 12,
  subscriptionOpen: false,
  meters: ['customer_replies', 'owner_requests', 'carousels'],
  liveMetrics: ['owner_requests', 'carousels', 'carousels_premium', 'documents', 'voice_seconds', 'site_reads'],
  plans: [
    {
      id: 'free',
      name: 'Grátis',
      monthlyCents: 0,
      annualCents: 0,
      limits: { owner_requests: 30, customer_replies: 0, carousels: 0, carousels_premium: 0, documents: 0, voice_seconds: 600, site_reads: 1 },
    },
    {
      id: 'pro',
      name: 'Pro',
      monthlyCents: 9700,
      annualCents: 97000,
      limits: { owner_requests: 300, customer_replies: 400, carousels: 0, carousels_premium: 0, documents: 100, voice_seconds: 3600, site_reads: 4 },
    },
    {
      id: 'studio',
      name: 'Studio',
      monthlyCents: 19700,
      annualCents: 197000,
      limits: { owner_requests: 600, customer_replies: 800, carousels: 20, carousels_premium: 5, documents: 200, voice_seconds: 7200, site_reads: 6 },
    },
  ],
}

const card = (name: string) => screen.getByRole('region', { name: `Plano ${name}` })

async function open(me: Me, body: PlansCatalog = catalog) {
  store.me = me
  const api = mockApi({ 'GET /api/plans': { body } })
  renderAt(<Plans />, '/planos')
  await screen.findByRole('region', { name: 'Plano Grátis' })
  return api
}

describe('Planos', () => {
  it('mostra os três planos com os preços do servidor, o anual e o plano atual', async () => {
    await open(makeMe({ plan: 'pro', canSwitchPlan: true }))

    expect(within(card('Grátis')).getByText('R$ 0')).toBeInTheDocument()
    expect(within(card('Pro')).getByText('R$ 97')).toBeInTheDocument()
    expect(within(card('Studio')).getByText('R$ 197')).toBeInTheDocument()
    expect(within(card('Pro')).getByText('ou R$ 970 por ano (2 meses grátis)')).toBeInTheDocument()
    expect(within(card('Studio')).getByText('ou R$ 1.970 por ano (2 meses grátis)')).toBeInTheDocument()
    expect(within(card('Grátis')).queryByText(/por ano/)).not.toBeInTheDocument()
    expect(within(card('Studio')).getByText('Mais completo')).toBeInTheDocument()
    expect(within(card('Pro')).getByText('Seu plano')).toBeInTheDocument()
    expect(within(card('Pro')).getByRole('button', { name: 'Seu plano atual' })).toBeDisabled()
  })

  it('mostra as franquias novas do servidor e nunca as antigas "conversas por mês"', async () => {
    await open(makeMe({ plan: 'free' }))

    expect(within(card('Grátis')).getByText('30 pedidos à Mira por mês')).toBeInTheDocument()
    expect(within(card('Pro')).getByText('300 pedidos à Mira por mês')).toBeInTheDocument()
    expect(within(card('Studio')).getByText('600 pedidos à Mira por mês')).toBeInTheDocument()
    expect(within(card('Pro')).getByText('Em breve: WhatsApp Business, com 400 atendimentos por mês')).toBeInTheDocument()
    expect(within(card('Studio')).getByText('Em breve: WhatsApp Business, com 800 atendimentos por mês')).toBeInTheDocument()
    expect(
      within(card('Studio')).getByText('Criar: 20 carrosséis por mês, com legenda e hashtags prontas para postar'),
    ).toBeInTheDocument()
    expect(within(card('Studio')).getByText('Capricho máximo: a IA mais capaz em até 5 deles')).toBeInTheDocument()
    expect(screen.queryByText(/conversas por mês/)).not.toBeInTheDocument()
    expect(screen.queryByText(/1\.000|3\.000/)).not.toBeInTheDocument()
  })

  it('os números seguem o servidor (a tela não guarda franquia nenhuma)', async () => {
    const changed = structuredClone(catalog)
    changed.plans[1].limits.owner_requests = 350
    changed.plans[1].monthlyCents = 12700
    changed.plans[1].annualCents = 127000
    await open(makeMe({ plan: 'free' }), changed)
    expect(within(card('Pro')).getByText('R$ 127')).toBeInTheDocument()
    expect(within(card('Pro')).getByText('350 pedidos à Mira por mês')).toBeInTheDocument()
  })

  it('o que ainda não funciona de verdade aparece como "Em breve"', async () => {
    await open(makeMe({ plan: 'free' }))

    const pro = card('Pro')
    for (const feature of [/WhatsApp Business/, /pagamentos/, /rotinas automáticas/]) {
      expect(within(pro).getByText(feature).textContent).toMatch(/^Em breve: /)
    }
    expect(within(card('Grátis')).getByText('Cérebro montado a partir do seu site')).toBeInTheDocument()
    expect(within(card('Grátis')).getByText('Conversas de demonstração')).toBeInTheDocument()
    expect(screen.queryByText(/Google Maps/)).not.toBeInTheDocument()
  })

  it('explica uma vez o preço de fundador, o que é pedido e o que é atendimento', async () => {
    await open(makeMe({ plan: 'free' }))
    expect(
      screen.getByText('Preço de fundador: quando a assinatura abrir, quem assinar primeiro fica com esse preço por 12 meses.'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Pedido é cada mensagem que você me manda e cada sugestão de resposta que eu escrevo nas Conversas.'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Atendimento é uma conversa com um cliente no WhatsApp em até 24 horas, com até 30 respostas minhas.'),
    ).toBeInTheDocument()
  })

  it('no ambiente de teste, troca o plano sem cobrança', async () => {
    await open(makeMe({ plan: 'free', canSwitchPlan: true }))

    expect(within(card('Studio')).getByText('Ambiente de teste: o plano muda sem cobrança.')).toBeInTheDocument()
    await userEvent.click(within(card('Studio')).getByRole('button', { name: 'Assinar o Studio' }))

    expect(store.setPlan).toHaveBeenCalledExactlyOnceWith('studio')
  })

  it('sem troca liberada, os botões esperam a assinatura pelo app', async () => {
    await open(makeMe({ plan: 'studio', canSwitchPlan: false }))

    expect(within(card('Grátis')).getByRole('button', { name: 'Voltar para o Grátis' })).toBeDisabled()
    expect(within(card('Pro')).getByRole('button', { name: 'Mudar para o Pro' })).toBeDisabled()
    expect(screen.getAllByText('Assinatura pelo app em breve.')).toHaveLength(2)
    expect(screen.queryByText(/Checkout/)).not.toBeInTheDocument()
    expect(screen.queryByText(/Ambiente de teste/)).not.toBeInTheDocument()
  })

  it('enquanto carrega, avisa; se falhar, oferece tentar de novo', async () => {
    store.me = makeMe({ plan: 'free' })
    let fail = true
    const api = mockApi({ 'GET /api/plans': () => (fail ? { status: 500, body: {} } : { body: catalog }) })
    renderAt(<Plans />, '/planos')
    expect(screen.getByText('Carregando os planos…')).toBeInTheDocument()

    const retry = await screen.findByRole('button', { name: 'Tentar de novo' })
    expect(screen.getByRole('alert')).toHaveTextContent('Não consegui carregar os planos agora.')
    fail = false
    await userEvent.click(retry)
    expect(await screen.findByRole('region', { name: 'Plano Studio' })).toBeInTheDocument()
    expect(api.called('GET', '/api/plans')).toHaveLength(2)
  })
})
