// A Íris dentro da conversa (a mesma no Chat e no painel): no lugar do avatar da Luvela, pensando enquanto ela responde e
// agindo no cartão de uma proposta aprovada. O estado continua em texto, do jeito que já era.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MotionConfig } from 'motion/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, MiraAction, Proposal, Thread } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { ChatThread } from './ChatThread'
import type { ThreadActivity } from './ChatThread'

const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }
const routes = () => ({ ...workspaceRoutes(makeMe()), 'GET /api/notices': notices })

const routine: Proposal = {
  kind: 'automation',
  title: 'Cobrança mensal no dia 5',
  steps: ['Encontro quem está em aberto'],
  description: null,
  schedule: 'Todo dia 5, às 9h',
  channel: 'WhatsApp',
  connectorId: 'whatsapp',
  url: null,
  status: 'pending',
}
const mira = (id: string, text: string, proposal: Proposal | null = null): ChatMessage => ({ id, role: 'assistant', text, proposal })
const thread = (...messages: ChatMessage[]): Thread => ({ id: 'abc', title: 'Cobrança', messages })

let seq = 0
/** Uma ação da resposta: por padrão, uma anotação feita pelo servidor (N3, executada). */
function action(type: string, overrides: Partial<MiraAction> = {}): MiraAction {
  seq += 1
  return {
    id: `act-${seq}`,
    type,
    level: 'N3',
    status: 'executed',
    payload: { layer: 'identity', key: null, text: 'Sábado, 9h às 13h' },
    receipt: 'Anotei no Cérebro: Sábado, 9h às 13h',
    error: null,
    result: null,
    canUndo: false,
    threadId: 'abc',
    messageId: 'm2',
    createdAt: '2026-11-09T12:00:00+00:00',
    decidedAt: null,
    executedAt: '2026-11-09T12:00:01+00:00',
    undoneAt: null,
    ...overrides,
  }
}
/** Um cartão N2 esperando o ok do dono. */
const pendingCard = (type: string) =>
  action(type, { level: 'N2', status: 'pending', receipt: null, executedAt: null, payload: { layer: 'finance', key: null, text: 'Pix: loja@exemplo' } })
/** Uma anotação feita no Financeiro: o recibo mostra dinheiro (a chave Pix). */
const financeFact = () =>
  action('remember_fact', {
    payload: { layer: 'finance', key: 'pix', text: 'Pix: loja@exemplo' },
    receipt: 'Anotei no Cérebro: Pix: loja@exemplo',
    result: { factId: 7, layer: 'finance', outcome: 'created' },
  })
/** Uma correção feita no Financeiro: o pedido de corrigir não traz a camada; o resultado traz. */
const financeCorrection = () =>
  action('correct_fact', {
    payload: { match: 'Corte: R$ 40', key: null, text: 'Corte: R$ 45' },
    receipt: 'Corrigi no Cérebro: Corte: R$ 45',
    result: { factId: 8, layer: 'finance', outcome: 'superseded', replacedId: 3 },
  })

function renderThread(ui: ReactElement) {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/chat/abc']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        {ui}
      </MemoryRouter>
    </StoreProvider>,
  )
}

const log = () => screen.getByRole('log', { name: 'Conversa com a Luvela' })
const irises = (root: HTMLElement) => [...root.querySelectorAll<HTMLElement>('[data-iris]')]

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('a Íris na conversa', () => {
  it('no lugar do avatar de cada resposta da Luvela, parada e escondida do leitor de tela', async () => {
    mockApi({ ...routes(), 'GET /api/threads/abc': { body: thread(mira('m1', 'Oi!'), mira('m2', 'Tudo certo.')) } })
    renderThread(<ChatThread threadId="abc" />)

    await within(log()).findByText('Tudo certo.')
    const avatars = irises(log())
    expect(avatars).toHaveLength(2)
    for (const iris of avatars) {
      expect(iris).toHaveAttribute('data-iris', 'idle')
      expect(iris).toHaveAttribute('data-iris-motion', 'still')
      expect(iris.closest('[aria-hidden="true"]')).not.toBeNull()
      expect(iris.style.width).toBe('28px')
    }
  })

  it('cada avatar é o robô pequeno, só desenho: não pisca nem segue o mouse (o vivo é o do botão e do painel)', async () => {
    mockApi({ ...routes(), 'GET /api/threads/abc': { body: thread(mira('m1', 'Oi!'), mira('m2', 'Tudo certo.')) } })
    renderThread(<ChatThread threadId="abc" />)

    await within(log()).findByText('Tudo certo.')
    for (const iris of irises(log())) {
      expect(iris).not.toHaveAttribute('data-iris-alive')
      const face = iris.querySelector('svg[data-robot]')!
      expect(face).toHaveAttribute('data-variant', 'solid')
      expect(face).toHaveAttribute('data-state', 'idle')
      expect(face.querySelector('[data-part="eye-left"]')).not.toHaveAttribute('transform')
    }
  })

  it('pensando enquanto ela responde; o texto da espera continua o mesmo', async () => {
    mockApi({
      ...routes(),
      'GET /api/threads/abc': { body: thread(mira('m1', 'Oi!')) },
      'POST /api/threads/abc/messages': () => new Promise<Reply>(() => {}),
    })
    renderThread(<ChatThread threadId="abc" />)
    await within(log()).findByText('Oi!')

    await userEvent.type(screen.getByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Tudo bem?{Enter}')

    const waiting = within(log()).getByRole('status')
    expect(waiting.textContent).toBe('Preparando um exemplo…')
    expect(irises(waiting).map((i) => [i.dataset.iris, i.dataset.irisMotion])).toEqual([['thinking', 'loop']])
    // O robô pensando (boca reta, luz da antena mais fraca), não o de repouso.
    expect(irises(waiting)[0].querySelector('svg[data-robot]')).toHaveAttribute('data-state', 'thinking')
  })

  it('com menos movimento, a Íris pensando fica parada', async () => {
    mockApi({
      ...routes(),
      'GET /api/threads/abc': { body: thread(mira('m1', 'Oi!')) },
      'POST /api/threads/abc/messages': () => new Promise<Reply>(() => {}),
    })
    renderThread(
      <MotionConfig reducedMotion="always">
        <ChatThread threadId="abc" />
      </MotionConfig>,
    )
    await within(log()).findByText('Oi!')

    await userEvent.type(screen.getByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Tudo bem?{Enter}')

    expect(irises(within(log()).getByRole('status'))[0]).toHaveAttribute('data-iris-motion', 'still')
  })

  it('agindo no cartão enquanto a proposta aprovada é feita', async () => {
    mockApi({
      ...routes(),
      'GET /api/session': { body: { me: makeMe({ plan: 'pro' }) } },
      'GET /api/me': { body: makeMe({ plan: 'pro' }) },
      'GET /api/connections': {
        body: {
          connectors: [
            {
              id: 'whatsapp',
              name: 'WhatsApp Business',
              description: '',
              feeds: '',
              connected: true,
              permission: 'approve',
              proOnly: true,
              comingSoon: false,
            },
          ],
        },
      },
      'GET /api/threads/abc': { body: thread(mira('m1', 'Montei a rotina.', routine)) },
      'POST /api/threads/abc/messages/m1/decision': () => new Promise<Reply>(() => {}),
    })
    renderThread(<ChatThread threadId="abc" />)

    await userEvent.click(await screen.findByRole('button', { name: 'Aprovar' }))

    const working = within(log()).getByRole('status')
    expect(working.textContent).toBe('Salvando a rotina…')
    expect(irises(working).map((i) => i.dataset.iris)).toEqual(['acting'])
  })
})

describe('o que o painel usa da conversa', () => {
  it('conta quando a Luvela começa e termina de responder', async () => {
    let answer: (reply: Reply) => void = () => {}
    mockApi({
      ...routes(),
      'GET /api/threads/abc': { body: thread(mira('m1', 'Oi!')) },
      'POST /api/threads/abc/messages': () => new Promise<Reply>((resolve) => (answer = resolve)),
    })
    const onActivity = vi.fn<(activity: ThreadActivity) => void>()
    renderThread(<ChatThread threadId="abc" onActivity={onActivity} />)
    await within(log()).findByText('Oi!')
    await waitFor(() => expect(onActivity).toHaveBeenLastCalledWith({ waitingSince: null, failed: false, reply: 'other' }))

    await userEvent.type(screen.getByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Tudo bem?{Enter}')
    expect(onActivity).toHaveBeenLastCalledWith({ waitingSince: expect.any(Number), failed: false, reply: null })

    answer({ body: thread(mira('m1', 'Oi!'), mira('m2', 'Tudo ótimo.')) })
    await waitFor(() => expect(onActivity).toHaveBeenLastCalledWith({ waitingSince: null, failed: false, reply: 'other' }))
  })

  it.each([
    ['uma anotação feita', [action('remember_fact')], null, 'task'],
    ['uma correção feita', [action('correct_fact')], null, 'task'],
    ['um lembrete marcado', [action('create_reminder')], null, 'task'],
    ['só texto', [], null, 'other'],
    ['uma tela aberta (N0), sem tarefa', [action('open_screen', { level: 'N0' })], null, 'other'],
    ['uma anotação feita e um cartão esperando o ok', [action('remember_fact'), pendingCard('remember_fact')], null, 'other'],
    ['uma anotação feita e outra que falhou', [action('remember_fact'), action('correct_fact', { status: 'failed', receipt: null, error: 'Não achei.' })], null, 'other'],
    ['um lembrete marcado junto de uma conta a pagar', [action('create_reminder'), action('create_payable')], null, 'other'],
    ['uma anotação feita junto de uma nota fiscal', [action('remember_fact'), action('ingest_document')], null, 'other'],
    ['uma anotação feita junto do pacote do contador', [action('remember_fact'), action('accountant_package')], null, 'other'],
    ['uma anotação feita no Financeiro (a chave Pix)', [financeFact()], null, 'other'],
    ['uma correção feita no Financeiro (o preço)', [financeCorrection()], null, 'other'],
    ['uma anotação feita junto de outra no Financeiro', [action('remember_fact'), financeFact()], null, 'other'],
    ['uma correção feita fora do Financeiro (o resultado diz a camada)', [action('correct_fact', { payload: { match: 'Sábado, 9h', key: null, text: 'Sábado, 9h às 13h' }, result: { factId: 9, layer: 'identity', outcome: 'superseded' } })], null, 'task'],
    ['uma anotação feita e uma proposta esperando', [action('remember_fact')], routine, 'other'],
  ] as const)('a resposta com %s conta como %s para quem está de fora', async (_name, actions, proposal, kind) => {
    let answer: (reply: Reply) => void = () => {}
    mockApi({
      ...routes(),
      'GET /api/threads/abc': { body: thread(mira('m1', 'Oi!')) },
      'POST /api/threads/abc/messages': () => new Promise<Reply>((resolve) => (answer = resolve)),
    })
    const onActivity = vi.fn<(activity: ThreadActivity) => void>()
    renderThread(<ChatThread threadId="abc" onActivity={onActivity} />)
    await within(log()).findByText('Oi!')
    await userEvent.type(screen.getByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Anota aí{Enter}')

    const reply: ChatMessage = { ...mira('m2', 'Feito.', proposal), actions: [...actions] }
    answer({ body: thread(mira('m1', 'Oi!'), { id: 'u2', role: 'user', text: 'Anota aí', proposal: null }, reply) })

    await waitFor(() => expect(onActivity).toHaveBeenLastCalledWith({ waitingSince: null, failed: false, reply: kind }))
    // A primeira chamada sem espera depois do envio já traz a resposta nova (nunca a de antes).
    const calls = onActivity.mock.calls.map(([a]) => a)
    const sent = calls.findIndex((a) => a.waitingSince !== null)
    expect(calls.slice(sent).find((a) => a.waitingSince === null)?.reply).toBe(kind)
  })

  it('o que vem antes das mensagens fica dentro da rolagem, fora da região que o leitor de tela anuncia', async () => {
    mockApi(routes())
    renderThread(<ChatThread threadId={null} compact lead={<p>Oi, Luiz! Como posso ajudar?</p>} />)

    const lead = await screen.findByText('Oi, Luiz! Como posso ajudar?')
    expect(log()).not.toContainElement(lead)
    expect(lead.parentElement).toBe(log().parentElement)
  })
})
