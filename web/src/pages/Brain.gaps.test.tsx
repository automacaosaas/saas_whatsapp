import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { BrainFact, BrainGap, BrainLayer, CompanyProfile, Connector, GapReport, Me } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe } from '../test/fixtures'
import { LocationProbe } from '../test/LocationProbe'
import { renderAt } from '../test/utils'
import { Brain } from './Brain'

const state = vi.hoisted(() => ({
  me: null as Me | null,
  brain: [] as BrainLayer[],
  connectors: [] as Connector[],
  readSite: vi.fn(),
  readingSite: false,
  reloadWorkspace: vi.fn(),
  teachFact: vi.fn(),
  correctFact: vi.fn(),
  forgetFact: vi.fn(),
}))

vi.mock('../lib/store', () => ({ useStore: () => state }))

const NOV_3 = `${new Date().getFullYear()}-11-03T15:00:00+00:00`
const THREAD = '0b8e8a3e-4c1f-4f7e-9d6a-2f1d3c4b5a69'

const fact = (id: string, text: string, source: string, extra: Partial<BrainFact> = {}): BrainFact => ({
  id,
  text,
  source,
  createdAt: NOV_3,
  ...extra,
})

function layer(id: BrainLayer['id'], title: string, items: BrainFact[], proposals: BrainFact[] = []): BrainLayer {
  return { id, title, description: `Sobre ${title}`, facts: items.map((i) => i.text), items, proposals }
}

function makeBrain(): BrainLayer[] {
  return [
    layer('identity', 'Identidade', [
      fact('11', 'Sábado: 9h às 13h', 'owner', { key: 'hours.sat', sourceRef: `thread:${THREAD}/message:m1` }),
      fact('12', 'Atende em Pinheiros', 'maps'),
      fact('13', 'Pix: chave loja@exemplo.com', 'owner', { sourceRef: `thread:${THREAD}/message:m2/approved` }),
    ]),
    layer('channels', 'Canais', []),
    layer('customers', 'Clientes', []),
    layer('finance', 'Financeiro', [], [fact('21', 'Fornecedor: Distribuidora Boa', 'document', { status: 'proposed' })]),
    layer('routines', 'Rotinas', []),
  ]
}

const hoursGap: BrainGap = {
  key: 'hours.week',
  layer: 'identity',
  question: 'Em que dias e horários vocês atendem, inclusive no fim de semana?',
  label: 'seus horários',
  importance: 'high',
  reason: 'playbook',
  occurrences: 1,
}

const askedGap: BrainGap = {
  key: 'hours.sun',
  layer: 'identity',
  question: 'Vocês abrem no domingo?',
  label: null,
  importance: 'medium',
  reason: 'owner_chat',
  occurrences: 1,
}

function report(gaps: BrainGap[], percent = 33): GapReport {
  return {
    segment: 'restaurante_delivery',
    segmentLabel: 'Restaurante e delivery',
    playbook: { name: 'restaurante-delivery', version: '0.1.0' },
    known: 3,
    total: 9,
    percent,
    gaps,
  }
}

function profile(segment: CompanyProfile['segment'] = 'restaurante_delivery'): CompanyProfile {
  const labels = {
    restaurante_delivery: 'Restaurante e delivery',
    beleza: 'Beleza',
    servicos: 'Serviços e autônomos',
    generico: 'Outro tipo de negócio',
  } as const
  return {
    segment,
    segmentLabel: segment ? labels[segment] : null,
    guess: null,
    segments: (Object.keys(labels) as (keyof typeof labels)[]).map((id) => ({ id, label: labels[id], hint: `Ex. ${id}` })),
    firstSteps: { segment: segment ?? 'generico', segmentLabel: 'x', done: 0, total: 3, steps: [] },
  }
}

let gaps: GapReport
let company: CompanyProfile

function server(extra: Parameters<typeof mockApi>[0] = {}) {
  return mockApi({
    'GET /api/brain/gaps': () => ({ body: gaps }),
    'GET /api/company': () => ({ body: company }),
    ...extra,
  })
}

beforeEach(() => {
  state.me = makeMe()
  state.brain = makeBrain()
  state.connectors = []
  state.readingSite = false
  state.reloadWorkspace = vi.fn().mockResolvedValue(undefined)
  state.teachFact = vi.fn().mockResolvedValue(undefined)
  state.correctFact = vi.fn().mockResolvedValue(undefined)
  state.forgetFact = vi.fn().mockResolvedValue(undefined)
  gaps = report([hoursGap, askedGap])
  company = profile()
})

afterEach(() => vi.unstubAllGlobals())

describe('Cérebro: o que falta', () => {
  it('uma linha só com o que falta e "Me contar", no lugar das barras; o % é do essencial do roteiro', async () => {
    server()
    renderAt(<Brain />, '/cerebro')

    expect(await screen.findByText('Ainda não sei seus horários.')).toBeInTheDocument()
    expect(screen.getByText('33%')).toBeInTheDocument()
    expect(screen.getByText('do essencial')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Me contar' })).toHaveClass('min-h-11')
    // A pergunta seguinte não aparece junto: uma peça por vez.
    expect(screen.queryByText('Vocês abrem no domingo?')).not.toBeInTheDocument()
  })

  it('"Me contar" abre a pergunta, guarda a resposta no lugar dela e fecha a folha', async () => {
    server()
    renderAt(<Brain />, '/cerebro')

    await userEvent.click(await screen.findByRole('button', { name: 'Me contar' }))
    const sheet = await screen.findByRole('dialog', { name: 'Ensinar a Luvela' })
    const box = within(sheet).getByRole('textbox', { name: hoursGap.question })
    await waitFor(() => expect(box).toHaveFocus())
    await userEvent.type(box, 'Segunda a sábado, das 9h às 18h{Enter}')

    expect(state.teachFact).toHaveBeenCalledWith('identity', 'Segunda a sábado, das 9h às 18h', { key: 'hours.week' })
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByText('Aprendi! Anotei no Cérebro.')).toHaveAttribute('role', 'status')
  })

  it('uma lacuna anotada no chat aparece pela pergunta, quando não tem rótulo', async () => {
    gaps = report([askedGap])
    server()
    renderAt(<Brain />, '/cerebro')

    expect(await screen.findByText('Vocês abrem no domingo?')).toBeInTheDocument()
  })

  it('sem nada faltando, diz que já sabe o essencial, sem botão', async () => {
    gaps = report([], 100)
    server()
    renderAt(<Brain />, '/cerebro')

    expect(await screen.findByText('Já sei o essencial da Clínica Sorriso. Quando quiser, me conte mais.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Me contar' })).not.toBeInTheDocument()
  })

  it('o endereço /cerebro?contar=<lugar> abre a pergunta desse lugar e limpa o endereço', async () => {
    server()
    renderAt(
      <>
        <Brain />
        <LocationProbe />
      </>,
      '/cerebro?contar=hours.week',
    )

    const sheet = await screen.findByRole('dialog', { name: 'Ensinar a Luvela' })
    expect(within(sheet).getByRole('textbox', { name: hoursGap.question })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent(/^\/cerebro$/))
  })

  it('aberta direto pelo endereço, a pergunta espera o Cérebro chegar antes de abrir', async () => {
    server()
    state.brain = []
    // Um elemento novo a cada render: com o mesmo objeto, o React não redesenha a tela (a loja de mentira não avisa).
    const page = () => (
      <MemoryRouter initialEntries={['/cerebro?contar=hours.week']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Brain />
      </MemoryRouter>
    )
    const { rerender } = render(page())

    await waitFor(() => expect(screen.getByText('33%')).toBeInTheDocument())
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByText(/Isso eu já sei/)).not.toBeInTheDocument()

    state.brain = makeBrain()
    rerender(page())

    expect(await screen.findByRole('dialog', { name: 'Ensinar a Luvela' })).toBeInTheDocument()
  })

  it('se o lugar pedido já está no Cérebro, avisa que já sabe e não abre nada', async () => {
    server()
    renderAt(<Brain />, '/cerebro?contar=menu.items')

    expect(await screen.findByText('Isso eu já sei. Se quiser mudar, toque na informação.')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})

describe('Cérebro: tipo de negócio', () => {
  it('mostra o tipo de negócio e troca numa folha, com o atual marcado', async () => {
    const api = server({ 'PUT /api/company/segment': (body) => ({ body: profile((body as { segment: 'beleza' }).segment) }) })
    renderAt(<Brain />, '/cerebro')

    const open = await screen.findByRole('button', { name: 'Tipo de negócio: Restaurante e delivery. Mudar' })
    expect(open).toHaveClass('min-h-11')
    await userEvent.click(open)
    const sheet = await screen.findByRole('dialog', { name: 'Tipo de negócio' })
    expect(within(sheet).getByRole('button', { name: /Restaurante e delivery/ })).toHaveAttribute('aria-pressed', 'true')
    await userEvent.click(within(sheet).getByRole('button', { name: /^Beleza/ }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.called('PUT', '/api/company/segment').map((c) => c.body)).toEqual([{ segment: 'beleza', source: 'owner' }])
    expect(screen.getByText('Pronto: agora eu sigo o roteiro de Beleza.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Tipo de negócio: Beleza. Mudar' })).toBeInTheDocument()
  })

  it('sem tipo escolhido, o botão diz "Escolher"', async () => {
    company = profile(null)
    server()
    renderAt(<Brain />, '/cerebro')

    expect(await screen.findByRole('button', { name: 'Tipo de negócio: ainda não escolhido. Escolher' })).toBeInTheDocument()
  })
})

describe('Cérebro: de onde veio cada informação', () => {
  it('o que você me contou no chat diz isso e leva à conversa', async () => {
    server()
    renderAt(<Brain />, '/cerebro')

    await userEvent.click(screen.getByRole('button', { name: 'Sábado: 9h às 13h' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/Você me contou no chat · 3 nov/)).toBeInTheDocument()
    expect(within(sheet).getByRole('link', { name: '· Ver a conversa' })).toHaveAttribute('href', `/chat/${THREAD}`)
  })

  it('o que você aprovou num cartão do chat diz isso (não saiu das suas palavras)', async () => {
    server()
    renderAt(<Brain />, '/cerebro')

    await userEvent.click(screen.getByRole('button', { name: 'Pix: chave loja@exemplo.com' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/Você aprovou no chat · 3 nov/)).toBeInTheDocument()
    expect(within(sheet).queryByText(/Você me contou no chat/)).not.toBeInTheDocument()
  })

  it('o que veio do Google Maps diz isso', async () => {
    server()
    renderAt(<Brain />, '/cerebro')

    await userEvent.click(screen.getByRole('button', { name: 'Atende em Pinheiros' }))
    expect(within(await screen.findByRole('dialog')).getByText('Do Google Maps · 3 nov')).toBeInTheDocument()
  })
})

describe('Cérebro: o que eu propus', () => {
  it('a sugestão aparece marcada; "Está certo" confirma e o Cérebro do app acompanha', async () => {
    const api = server({ 'POST /api/brain/facts/21/confirm': { body: { layers: [] } } })
    renderAt(<Brain />, '/cerebro')

    await userEvent.click(screen.getByRole('button', { name: 'Fornecedor: Distribuidora Boa (para confirmar)' }))
    const sheet = await screen.findByRole('dialog', { name: 'Informação de Financeiro' })
    expect(within(sheet).getByText('De uma nota fiscal · 3 nov')).toBeInTheDocument()
    expect(within(sheet).getByText('Ainda não uso isso nas minhas respostas. Está certo?')).toBeInTheDocument()
    await userEvent.click(within(sheet).getByRole('button', { name: 'Está certo' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.called('POST', '/api/brain/facts/21/confirm')).toHaveLength(1)
    expect(state.reloadWorkspace).toHaveBeenCalled()
    expect(screen.getByText('Confirmei: agora eu uso essa informação.')).toBeInTheDocument()
  })

  it('"Não está certo" recusa; se der erro, a folha fica com a mensagem', async () => {
    const api = server({ 'POST /api/brain/facts/21/reject': { status: 404, body: { detail: 'Não achei essa informação no Cérebro.' } } })
    renderAt(<Brain />, '/cerebro')

    await userEvent.click(screen.getByRole('button', { name: 'Fornecedor: Distribuidora Boa (para confirmar)' }))
    const sheet = await screen.findByRole('dialog')
    await userEvent.click(within(sheet).getByRole('button', { name: 'Não está certo' }))

    expect(await within(sheet).findByRole('alert')).toHaveTextContent('Não achei essa informação no Cérebro.')
    expect(api.called('POST', '/api/brain/facts/21/reject')).toHaveLength(1)
    expect(state.reloadWorkspace).not.toHaveBeenCalled()
  })
})

describe('Cérebro: corrigir cria uma versão nova', () => {
  it('a folha acompanha o texto novo mesmo com o id novo do servidor', async () => {
    server()
    state.correctFact = vi.fn(async (id: string, text: string) => {
      // O servidor encerra o fato antigo e devolve o novo com outro id.
      state.brain = state.brain.map((l) =>
        l.id === 'identity'
          ? { ...l, items: l.items!.map((i) => (i.id === id ? fact('99', text, 'owner_edit') : i)), facts: [] }
          : l,
      )
    })
    renderAt(<Brain />, '/cerebro')

    await userEvent.click(screen.getByRole('button', { name: 'Atende em Pinheiros' }))
    const sheet = await screen.findByRole('dialog')
    await userEvent.click(within(sheet).getByRole('button', { name: 'Corrigir' }))
    const box = within(sheet).getByRole('textbox', { name: 'Corrigir a informação' })
    await userEvent.clear(box)
    await userEvent.type(box, 'Atende em Pinheiros e Vila Madalena{Enter}')

    expect(await within(screen.getByRole('dialog')).findByText('Atende em Pinheiros e Vila Madalena')).toBeInTheDocument()
    expect(screen.getByText('Pronto, corrigi. A versão antiga fica no histórico.')).toBeInTheDocument()
    expect(within(screen.getByRole('dialog')).getByText(/^Você corrigiu · /)).toBeInTheDocument()
  })
})
