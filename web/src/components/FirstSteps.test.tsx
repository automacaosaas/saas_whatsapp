import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { BrainLayer, CompanyProfile, FirstStep, Me, SegmentId } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { FirstSteps } from './FirstSteps'

const state = vi.hoisted(() => ({
  me: null as Me | null,
  brain: [] as BrainLayer[],
  connectors: [],
  automations: [],
  threadList: [],
  readingSite: false,
  readSite: vi.fn(),
}))

vi.mock('../lib/store', () => ({ useStore: () => state }))

const SEGMENTS = [
  { id: 'restaurante_delivery', label: 'Restaurante e delivery', hint: 'Restaurante, lanchonete, pizzaria' },
  { id: 'beleza', label: 'Beleza', hint: 'Salão, barbearia' },
  { id: 'servicos', label: 'Serviços e autônomos', hint: 'Eletricista, diarista' },
  { id: 'generico', label: 'Outro tipo de negócio', hint: 'Loja, ateliê' },
] as const

const step = (id: string, title: string, action: FirstStep['action'], extra: Partial<FirstStep> = {}): FirstStep => ({
  id,
  title,
  detail: `Detalhe de ${title}`,
  done: false,
  active: false,
  action,
  ...extra,
})

const restaurantSteps = (done: number): FirstStep[] => {
  const steps = [
    step('menu', 'Me mostrar seu cardápio', { type: 'site' }),
    step('whatsapp', 'Me dizer o WhatsApp dos pedidos', {
      type: 'teach',
      place: 'contact.whatsapp',
      layer: 'channels',
      question: 'Qual é o número de WhatsApp que os clientes usam para pedir?',
      label: 'o WhatsApp dos pedidos',
    }),
    step('orders', 'Me contar como funcionam os pedidos', {
      type: 'teach',
      place: 'delivery.area',
      layer: 'identity',
      question: 'Em quais bairros vocês entregam?',
      label: 'onde vocês entregam',
    }),
  ]
  return steps.map((s, i) => ({ ...s, done: i < done, active: i === done }))
}

function profile(overrides: Partial<CompanyProfile> = {}, done = 1, segment: SegmentId = 'restaurante_delivery'): CompanyProfile {
  const steps = restaurantSteps(done)
  return {
    segment,
    segmentLabel: 'Restaurante e delivery',
    guess: null,
    segments: SEGMENTS.map((s) => ({ ...s })),
    firstSteps: { segment, segmentLabel: 'Restaurante e delivery', done, total: 3, steps },
    ...overrides,
  }
}

let company: CompanyProfile

function server() {
  return mockApi({
    'GET /api/company': () => ({ body: company }),
    'PUT /api/company/segment': (body) => {
      const { segment } = body as { segment: SegmentId }
      company = profile({ segment, segmentLabel: SEGMENTS.find((s) => s.id === segment)!.label }, 1, segment)
      return { body: company }
    },
  })
}

beforeEach(() => {
  localStorage.clear()
  state.me = makeMe({ agentMode: 'ai' })
  state.readingSite = false
  state.readSite = vi.fn().mockResolvedValue('Li o site.')
  company = profile()
})

afterEach(() => vi.unstubAllGlobals())

describe('Primeiros passos', () => {
  it('mostra o progresso, um passo da vez e os feitos riscados', async () => {
    server()
    renderAt(<FirstSteps />)

    const card = await screen.findByRole('region', { name: 'Vamos começar, Luiz' })
    expect(within(card).getByText('1 de 3 feitos')).toBeInTheDocument()
    const items = within(within(card).getByRole('list', { name: 'Primeiros passos' })).getAllByRole('listitem')
    expect(items).toHaveLength(3)
    expect(within(items[0]).getByText('Me mostrar seu cardápio')).toHaveClass('line-through')
    expect(items[0]).toHaveTextContent('(feito)')
    expect(items[1]).toHaveTextContent('(agora)')
    expect(within(items[1]).getByText('Detalhe de Me dizer o WhatsApp dos pedidos')).toBeInTheDocument()
    // Só o passo da vez tem ação: o próximo fica em cinza, sem botão.
    expect(within(items[1]).getByRole('link', { name: 'Me contar' })).toHaveAttribute('href', '/cerebro?contar=contact.whatsapp')
    expect(within(items[2]).queryByRole('link')).not.toBeInTheDocument()
    expect(within(items[2]).queryByText(/Detalhe/)).not.toBeInTheDocument()
  })

  it('"Agora não" esconde o cartão e ele continua escondido para esta conta', async () => {
    server()
    const { unmount } = renderAt(<FirstSteps />)

    const dismiss = await screen.findByRole('button', { name: 'Agora não' })
    expect(dismiss).toHaveClass('min-h-11')
    await userEvent.click(dismiss)
    expect(screen.queryByRole('region')).not.toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Combinado: deixo os primeiros passos para depois.')
    unmount()

    renderAt(<FirstSteps />)
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(screen.queryByRole('region')).not.toBeInTheDocument()
  })

  it('com tudo feito e o ramo escolhido, o cartão sai de vez', async () => {
    company = profile({}, 3)
    const api = server()
    renderAt(<FirstSteps />)

    await waitFor(() => expect(api.called('GET', '/api/company')).toHaveLength(1))
    expect(screen.queryByRole('region')).not.toBeInTheDocument()
  })
})

describe('Primeiros passos: o tipo de negócio', () => {
  it('com palpite, pergunta "Acertei?" e "Sim" grava como confirmação do palpite', async () => {
    company = profile({
      segment: null,
      segmentLabel: null,
      guess: {
        segment: 'restaurante_delivery',
        label: 'Restaurante e delivery',
        basis: 'site',
        question: 'Pelo seu site, vocês são um restaurante ou delivery. Acertei?',
      },
    })
    const api = server()
    renderAt(<FirstSteps />)

    expect(await screen.findByText('Pelo seu site, vocês são um restaurante ou delivery. Acertei?')).toBeInTheDocument()
    // Enquanto a pergunta está aberta, ela é a vez: nenhum passo tem ação.
    expect(screen.queryByRole('link', { name: 'Me contar' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Sim, acertou' }))

    await waitFor(() => expect(screen.queryByText(/Acertei\?/)).not.toBeInTheDocument())
    expect(api.called('PUT', '/api/company/segment').map((c) => c.body)).toEqual([
      { segment: 'restaurante_delivery', source: 'mira' },
    ])
    expect(screen.getByRole('link', { name: 'Me contar' })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('list', { name: 'Primeiros passos' })).toHaveFocus())
  })

  it('"Não, é outro" mostra a lista, com o foco nela, e a escolha grava como do dono', async () => {
    company = profile({
      segment: null,
      segmentLabel: null,
      guess: { segment: 'beleza', label: 'Beleza', basis: 'name', question: 'Pelo nome da empresa, vocês são um salão. Acertei?' },
    })
    const api = server()
    renderAt(<FirstSteps />)

    await userEvent.click(await screen.findByRole('button', { name: 'Não, é outro' }))
    const group = screen.getByRole('group', { name: 'Que tipo de negócio é o seu?' })
    const options = within(group).getAllByRole('button')
    expect(options).toHaveLength(4)
    expect(options[0]).toHaveFocus()
    options.forEach((option) => expect(option).toHaveClass('min-h-11'))
    await userEvent.click(within(group).getByRole('button', { name: /Serviços e autônomos/ }))

    await waitFor(() => expect(api.called('PUT', '/api/company/segment')).toHaveLength(1))
    expect(api.called('PUT', '/api/company/segment')[0].body).toEqual({ segment: 'servicos', source: 'owner' })
  })

  it('sem palpite, pergunta direto o tipo de negócio', async () => {
    company = profile({ segment: null, segmentLabel: null, guess: null })
    server()
    renderAt(<FirstSteps />)

    expect(await screen.findByRole('group', { name: 'Que tipo de negócio é o seu?' })).toBeInTheDocument()
  })

  it('enquanto o site é lido, diz que está lendo em vez de perguntar', async () => {
    company = profile({ segment: null, segmentLabel: null, guess: null })
    state.readingSite = true
    server()
    renderAt(<FirstSteps />)

    expect(await screen.findByRole('status')).toHaveTextContent('Estou lendo seu site…')
    expect(screen.queryByRole('group')).not.toBeInTheDocument()
  })
})

describe('Primeiros passos: cada tipo de passo', () => {
  it('o passo do site tem o campo ali mesmo e lê pelo mesmo caminho do Cérebro', async () => {
    company = profile({}, 0)
    server()
    renderAt(<FirstSteps />)

    const box = await screen.findByRole('textbox', { name: 'Link do site' })
    expect(box).toHaveClass('text-[16px]', 'min-h-11')
    await userEvent.type(box, 'pizzariabella.com.br{Enter}')

    expect(state.readSite).toHaveBeenCalledWith('pizzariabella.com.br')
  })

  it('com a leitura do site a caminho, o passo do site mostra "Estou lendo seu site…"', async () => {
    company = profile({}, 0)
    state.readingSite = true
    server()
    renderAt(<FirstSteps />)

    expect(await screen.findByRole('status')).toHaveTextContent('Estou lendo seu site…')
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
  })

  it('no modo demonstração, o passo do site promete só guardar o link', async () => {
    company = profile({}, 0)
    state.me = makeMe({ agentMode: 'demo' })
    state.readingSite = true
    server()
    renderAt(<FirstSteps />)

    expect(await screen.findByRole('status')).toHaveTextContent('Guardando o link do seu site…')
  })

  it('se a leitura falhar, o erro aparece no passo', async () => {
    company = profile({}, 0)
    state.readSite = vi.fn().mockRejectedValue(new Error('x'))
    server()
    renderAt(<FirstSteps />)

    await userEvent.type(await screen.findByRole('textbox', { name: 'Link do site' }), 'pizzaria.com.br{Enter}')

    expect(await screen.findByRole('alert')).toHaveTextContent('Não consegui me conectar agora')
  })

  it('o passo de pedir um lembrete põe o pedido na caixa, sem enviar', async () => {
    const reminder = step('reminder', 'Me pedir um lembrete', { type: 'ask', text: 'Me lembre de pagar o freelancer na sexta às 9h' })
    company = profile()
    company.firstSteps.steps = [
      { ...company.firstSteps.steps[0], done: true, active: false },
      { ...company.firstSteps.steps[1], done: true, active: false },
      { ...reminder, active: true },
    ]
    company.firstSteps.done = 2
    const onAsk = vi.fn()
    server()
    renderAt(<FirstSteps onAsk={onAsk} />)

    await userEvent.click(await screen.findByRole('button', { name: 'Escrever o pedido' }))

    expect(onAsk).toHaveBeenCalledWith('Me lembre de pagar o freelancer na sexta às 9h')
  })

  it('sem a caixa por perto, o passo de pedir mostra o exemplo para escrever', async () => {
    const reminder = step('reminder', 'Me pedir um lembrete', { type: 'ask', text: 'Me lembre de pagar o freelancer na sexta às 9h' })
    company = profile()
    company.firstSteps.steps = [{ ...reminder, active: true }]
    company.firstSteps.done = 0
    company.firstSteps.total = 1
    server()
    renderAt(<FirstSteps />)

    expect(await screen.findByText('Escreva na caixa de mensagem: “Me lembre de pagar o freelancer na sexta às 9h”')).toBeInTheDocument()
  })
})
