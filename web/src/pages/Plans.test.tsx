import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Me, PlansCatalog, UsageMeter } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe, makeMeter } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Plans } from './Plans'

const store = vi.hoisted(() => ({
  me: null as Me | null,
  setPlan: vi.fn(() => Promise.resolve()),
  // A lua do mês: o "Seu uso deste mês" do topo lê a mesma da caixa de mensagem.
  meter: null as UsageMeter | null,
  refreshMeter: vi.fn(() => Promise.resolve(true)),
}))
vi.mock('../lib/store', () => ({ useStore: () => store }))

afterEach(() => {
  vi.unstubAllGlobals()
  store.setPlan.mockClear()
  store.refreshMeter.mockClear()
  store.meter = null
})

// O que o servidor manda em GET /api/plans (app/services/business/plans.py e quota.PLAN_LIMITS).
const catalog: PlansCatalog = {
  currency: 'BRL',
  annualMonthsFree: 2,
  founderMonths: 12,
  subscriptionOpen: false,
  meters: ['carousels'],
  liveMetrics: ['owner_requests', 'carousels', 'carousels_premium', 'documents', 'voice_seconds', 'site_reads'],
  plans: [
    {
      id: 'free',
      name: 'Grátis',
      monthlyCents: 0,
      annualCents: 0,
      limits: { owner_requests: 400, customer_replies: 0, carousels: 0, carousels_premium: 0, documents: 0, voice_seconds: 900, site_reads: 1 },
      usageVsPrevious: null,
    },
    {
      id: 'pro',
      name: 'Pro',
      monthlyCents: 9700,
      annualCents: 97000,
      limits: { owner_requests: 3000, customer_replies: 400, carousels: 0, carousels_premium: 0, documents: 1000, voice_seconds: 18000, site_reads: 4 },
      usageVsPrevious: null,
    },
    {
      id: 'studio',
      name: 'Studio',
      monthlyCents: 19700,
      annualCents: 197000,
      limits: { owner_requests: 5000, customer_replies: 800, carousels: 20, carousels_premium: 5, documents: 2000, voice_seconds: 36000, site_reads: 6 },
      usageVsPrevious: 1.75,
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

  it('cada plano diz o uso do mês em palavras (sem número de pedidos) e nunca as antigas "conversas por mês"', async () => {
    await open(makeMe({ plan: 'free' }))

    expect(
      within(card('Grátis')).getByText('Conversa comigo por texto e áudio, com um uso por mês para me conhecer'),
    ).toBeInTheDocument()
    expect(
      within(card('Pro')).getByText('Bem mais uso por mês que no Grátis, com uma IA mais capaz nas conversas'),
    ).toBeInTheDocument()
    expect(within(card('Studio')).getByText('Quase o dobro do uso do Pro')).toBeInTheDocument()
    // "Pedidos à Mira" (e "à Luvela") saiu de todas as telas: a unidade é o uso do mês.
    expect(screen.queryByText(/pedidos à/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/franquia/i)).not.toBeInTheDocument()
    // O WhatsApp da Fase 2 vai sem número: nem "400/800 atendimentos por mês", nem a nota que explicava "atendimento".
    expect(within(card('Pro')).getByText('Em breve: WhatsApp Business')).toBeInTheDocument()
    expect(within(card('Studio')).getByText('Em breve: WhatsApp Business')).toBeInTheDocument()
    expect(screen.queryByText(/atendimentos?/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/\b(400|800)\b/)).not.toBeInTheDocument()
    expect(
      within(card('Studio')).getByText('Criar: 20 carrosséis por mês, com legenda e hashtags prontas para postar'),
    ).toBeInTheDocument()
    expect(within(card('Studio')).getByText('Capricho máximo: a IA mais capaz em até 5 deles')).toBeInTheDocument()
    expect(screen.queryByText(/conversas por mês/)).not.toBeInTheDocument()
    expect(screen.queryByText(/1\.000|3\.000/)).not.toBeInTheDocument()
  })

  it('os números seguem o servidor (a tela não guarda limite nenhum)', async () => {
    const changed = structuredClone(catalog)
    changed.plans[1].monthlyCents = 12700
    changed.plans[1].annualCents = 127000
    changed.plans[2].usageVsPrevious = 2
    changed.plans[2].limits.carousels = 25
    await open(makeMe({ plan: 'free' }), changed)
    expect(within(card('Pro')).getByText('R$ 127')).toBeInTheDocument()
    expect(within(card('Studio')).getByText('O dobro do uso do Pro')).toBeInTheDocument()
    expect(screen.getByText('Os carrosséis do Studio contam à parte: 25 por mês, até 5 no capricho máximo.')).toBeInTheDocument()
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

  it('explica uma vez o preço de fundador, o uso do mês (a lua), o modo econômico e os carrosséis', async () => {
    await open(makeMe({ plan: 'free' }))
    expect(
      screen.getByText('Preço de fundador: quando a assinatura abrir, quem assinar primeiro fica com esse preço por 12 meses.'),
    ).toBeInTheDocument()
    expect(
      screen.getByText(
        'O uso do mês é o que você me pede: mensagens por texto ou áudio, sugestões de resposta, notas fiscais e leituras do site. Pedidos simples usam pouco; áudios, notas e leituras do site usam mais.',
      ),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Você acompanha na lua, ao lado da caixa de mensagem: ela enche conforme o uso e renova no dia 1º.'),
    ).toBeInTheDocument()
    expect(
      screen.getByText(
        'Quando o mês enche, no Pro e no Studio eu sigo no modo econômico, com respostas mais simples, até o dia 1º; no Grátis, eu paro até lá.',
      ),
    ).toBeInTheDocument()
    expect(screen.getByText('Os carrosséis do Studio contam à parte: 20 por mês, até 5 no capricho máximo.')).toBeInTheDocument()
    // As notas antigas saíram (a de "Atendimento" só explicava o número que não é mais prometido).
    expect(screen.queryByText(/Atendimento é uma conversa/)).not.toBeInTheDocument()
    expect(screen.getAllByRole('listitem').filter((li) => li.closest('ul')?.className.includes('text-mira-muted'))).toHaveLength(5)
    expect(screen.queryByText(/Pedido é cada mensagem/)).not.toBeInTheDocument()
    expect(screen.queryByText(/também têm limite por mês/)).not.toBeInTheDocument()
  })

  it('no topo, "Seu uso deste mês" (a lua por extenso), buscando a lua de novo ao abrir', async () => {
    store.meter = makeMeter({ percent: 37 })
    await open(makeMe({ plan: 'pro' }))
    const usage = screen.getByRole('region', { name: 'Seu uso deste mês' })
    expect(usage).toHaveAttribute('id', 'uso')
    expect(within(usage).getByRole('meter', { name: 'Uso do mês' })).toHaveAttribute('aria-valuenow', '37')
    expect(store.refreshMeter).toHaveBeenCalled()
    // Vem antes dos cartões dos planos.
    expect(usage.compareDocumentPosition(card('Grátis')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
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
