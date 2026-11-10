// A Íris dentro da conversa (a mesma no Chat e no painel): no lugar do avatar da Mira, pensando enquanto ela responde e
// agindo no cartão de uma proposta aprovada. O estado continua em texto, do jeito que já era.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MotionConfig } from 'motion/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, Proposal, Thread } from '../lib/types'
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

function renderThread(ui: ReactElement) {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/chat/abc']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        {ui}
      </MemoryRouter>
    </StoreProvider>,
  )
}

const log = () => screen.getByRole('log', { name: 'Conversa com a Mira' })
const irises = (root: HTMLElement) => [...root.querySelectorAll<HTMLElement>('[data-iris]')]

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('a Íris na conversa', () => {
  it('no lugar do avatar de cada resposta da Mira, parada e escondida do leitor de tela', async () => {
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

    await userEvent.type(screen.getByRole('textbox', { name: 'Mensagem para a Mira' }), 'Tudo bem?{Enter}')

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

    await userEvent.type(screen.getByRole('textbox', { name: 'Mensagem para a Mira' }), 'Tudo bem?{Enter}')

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
  it('conta quando a Mira começa e termina de responder', async () => {
    let answer: (reply: Reply) => void = () => {}
    mockApi({
      ...routes(),
      'GET /api/threads/abc': { body: thread(mira('m1', 'Oi!')) },
      'POST /api/threads/abc/messages': () => new Promise<Reply>((resolve) => (answer = resolve)),
    })
    const onActivity = vi.fn<(activity: ThreadActivity) => void>()
    renderThread(<ChatThread threadId="abc" onActivity={onActivity} />)
    await within(log()).findByText('Oi!')
    expect(onActivity).toHaveBeenLastCalledWith({ waitingSince: null, failed: false })

    await userEvent.type(screen.getByRole('textbox', { name: 'Mensagem para a Mira' }), 'Tudo bem?{Enter}')
    expect(onActivity).toHaveBeenLastCalledWith({ waitingSince: expect.any(Number), failed: false })

    answer({ body: thread(mira('m1', 'Oi!'), mira('m2', 'Tudo ótimo.')) })
    await waitFor(() => expect(onActivity).toHaveBeenLastCalledWith({ waitingSince: null, failed: false }))
  })

  it('o que vem antes das mensagens fica dentro da rolagem, fora da região que o leitor de tela anuncia', async () => {
    mockApi(routes())
    renderThread(<ChatThread threadId={null} compact lead={<p>Oi, Luiz! Como posso ajudar?</p>} />)

    const lead = await screen.findByText('Oi, Luiz! Como posso ajudar?')
    expect(log()).not.toContainElement(lead)
    expect(lead.parentElement).toBe(log().parentElement)
  })
})
