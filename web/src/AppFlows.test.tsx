// O app inteiro (loja de verdade + rotas), com o servidor de mentira: sessão, abertura e conversa nova.
import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { render } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from './App'
import { StoreProvider } from './lib/store'
import type { Thread } from './lib/types'
import { mockApi } from './test/api'
import type { Reply } from './test/api'
import { deferred, sleep } from './test/deferred'
import { makeMe, workspaceRoutes } from './test/fixtures'
import { LocationProbe } from './test/LocationProbe'

function renderApp(entry: string | { pathname: string; state: unknown } = '/') {
  render(
    <StoreProvider>
      <MemoryRouter initialEntries={[entry]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AppRoutes />
        <LocationProbe />
      </MemoryRouter>
    </StoreProvider>,
  )
}

const where = () => screen.getByTestId('location').textContent
const signUpHeading = () => screen.queryByRole('heading', { name: 'Oi! Eu sou a Luvela, uma IA.' })
const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }
const expired = { status: 401, body: { detail: 'Sua sessão expirou. Entre de novo.' } }

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('sessão que acaba com o app aberto', () => {
  it('um 401 (senha trocada em outro aparelho, "sair de todos") volta para Entrar, com o aviso', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': expired })
    renderApp('/')

    expect(await screen.findByRole('heading', { name: 'Oi! Eu sou a Luvela, uma IA.' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Entrar', pressed: true })).toBeInTheDocument()
    expect(screen.getByText('Sua sessão terminou. Entre de novo.')).toBeInTheDocument()
    expect(screen.queryByLabelText('Seu nome')).not.toBeInTheDocument()
  })

  it('senha errada no login mostra o erro e fica na tela, sem dar voltas', async () => {
    const api = mockApi({
      'GET /api/session': { body: { me: null } },
      'GET /api/me': { status: 401, body: { detail: 'Faça login para continuar.' } },
      'POST /api/auth/login': { status: 401, body: { detail: 'E-mail ou senha incorretos.' } },
    })
    renderApp('/')
    await screen.findByRole('heading', { name: 'Oi! Eu sou a Luvela, uma IA.' })
    // Quem nunca entrou vê o cadastro, sem o aviso de sessão encerrada.
    expect(screen.queryByText('Sua sessão terminou. Entre de novo.')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Entrar', pressed: false }))
    await userEvent.type(screen.getByLabelText('E-mail'), 'ana@clinica.com')
    await userEvent.type(screen.getByLabelText('Senha'), 'errada')
    const submit = screen.getAllByRole('button', { name: 'Entrar' }).find((b) => b.getAttribute('type') === 'submit')!
    await userEvent.click(submit)

    expect((await screen.findByRole('alert')).textContent).toBe('E-mail ou senha incorretos.')
    await sleep(50)
    expect(api.called('GET', '/api/session')).toHaveLength(1)
    expect(api.called('GET', '/api/me')).toHaveLength(0)
    expect(api.called('POST', '/api/auth/login')).toHaveLength(1)
  })
})

describe('abrir o app sem internet ou com o servidor com problema', () => {
  it('sem internet: "Sem conexão" com "Tentar de novo", e não o cadastro', async () => {
    const offline = vi.fn(() => Promise.reject(new TypeError('Failed to fetch')))
    vi.stubGlobal('fetch', offline)
    renderApp('/')

    expect(await screen.findByRole('heading', { name: 'Sem conexão agora' })).toBeInTheDocument()
    expect(signUpHeading()).not.toBeInTheDocument()

    mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices })
    await userEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Oi, Luiz! Como posso ajudar?' })).toBeInTheDocument()
  })

  it('servidor fora (502) na abertura: explica e deixa tentar de novo', async () => {
    mockApi({ 'GET /api/session': { status: 502, body: { detail: 'Fora do ar.' } } })
    renderApp('/')

    expect(await screen.findByRole('heading', { name: 'Não consegui abrir agora' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Tentar de novo' })).toBeInTheDocument()
    expect(signUpHeading()).not.toBeInTheDocument()
  })

  it('se só os chats falharem, o app abre (sem o cadastro) e avisa com "Tentar de novo"', async () => {
    let threadsFail = true
    mockApi({
      ...workspaceRoutes(),
      'GET /api/threads': () => (threadsFail ? { status: 500, body: {} } : { body: { threads: [{ id: 't1', title: 'Cobrança' }] } }),
      'GET /api/notices': notices,
    })
    renderApp('/')

    expect(await screen.findByRole('heading', { level: 1, name: 'Oi, Luiz! Como posso ajudar?' })).toBeInTheDocument()
    expect(signUpHeading()).not.toBeInTheDocument()
    const warning = screen.getByText(/Não consegui carregar tudo agora/).closest('[role="alert"]') as HTMLElement

    threadsFail = false
    await userEvent.click(within(warning).getByRole('button', { name: 'Tentar de novo' }))

    expect(await screen.findByRole('link', { name: 'Cobrança' })).toBeInTheDocument()
    expect(screen.queryByText(/Não consegui carregar tudo agora/)).not.toBeInTheDocument()
  })

  it('login certo com as conexões fora: entra e mostra o aviso, em vez de telas vazias sem explicação', async () => {
    mockApi({
      ...workspaceRoutes(),
      'GET /api/session': { body: { me: null } },
      'GET /api/me': { status: 401, body: { detail: 'Faça login para continuar.' } },
      'POST /api/auth/login': { body: makeMe() },
      'GET /api/connections': { status: 500, body: {} },
      'GET /api/notices': notices,
    })
    renderApp('/')
    await userEvent.click(await screen.findByRole('button', { name: 'Entrar', pressed: false }))
    await userEvent.type(screen.getByLabelText('E-mail'), 'luiz@exemplo.com')
    await userEvent.type(screen.getByLabelText('Senha'), 'certa')
    await userEvent.click(screen.getAllByRole('button', { name: 'Entrar' }).find((b) => b.getAttribute('type') === 'submit')!)

    expect(await screen.findByText(/Não consegui carregar tudo agora/)).toBeInTheDocument()
    expect(signUpHeading()).not.toBeInTheDocument()
  })
})

describe('conversa nova com a Luvela', () => {
  const created: Thread = {
    id: 't1',
    title: 'Cobre quem está atrasado todo dia 5',
    messages: [
      { id: 'm0', role: 'user', text: 'Cobre quem está atrasado todo dia 5', proposal: null },
      { id: 'm1', role: 'assistant', text: 'Posso montar essa rotina.', proposal: null },
    ],
  }

  it('sair para Conexões enquanto a Luvela escreve leva para Conexões, e a resposta não puxa de volta', async () => {
    const post = deferred<Reply>()
    const api = mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices, 'POST /api/threads': () => post.promise })
    renderApp('/')

    await userEvent.click(await screen.findByRole('button', { name: 'Cobre quem está atrasado todo dia 5' }))
    await waitFor(() => expect(api.called('POST', '/api/threads')).toHaveLength(1))
    expect(where()).toBe('/chat/novo')

    fireEvent.click(screen.getAllByRole('link', { name: 'Conexões' })[0])
    await sleep(300)
    expect(where()).toBe('/conexoes')
    expect(await screen.findByRole('heading', { level: 1, name: 'Conexões' })).toBeInTheDocument()

    post.resolve({ status: 201, body: created })
    // A conversa aparece nos chats recentes, e a pessoa continua onde estava.
    expect(await screen.findByRole('link', { name: 'Cobre quem está atrasado todo dia 5' })).toBeInTheDocument()
    await sleep(100)
    expect(where()).toBe('/conexoes')
    expect(api.called('POST', '/api/threads')).toHaveLength(1)
  })

  it('quem espera na tela vai para a conversa nova quando a resposta chega', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices, 'POST /api/threads': { status: 201, body: created } })
    renderApp('/')

    await userEvent.click(await screen.findByRole('button', { name: 'Cobre quem está atrasado todo dia 5' }))

    expect(await screen.findByText('Posso montar essa rotina.')).toBeInTheDocument()
    expect(where()).toBe('/chat/t1')
  })

  it('limite de conversas com a Luvela (429) a partir do Início: o aviso do servidor, em tom calmo, e o pedido guardado', async () => {
    const limit = 'Você conversou bastante comigo na última hora. Tente de novo daqui a pouco.'
    let blocked = true
    const api = mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': notices,
      'POST /api/threads': () => (blocked ? { status: 429, body: { detail: limit } } : { status: 201, body: created }),
    })
    renderApp('/')

    await userEvent.click(await screen.findByRole('button', { name: 'Cobre quem está atrasado todo dia 5' }))

    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain(limit)
    expect(alert.className).toContain('bg-luvela-atencao-fundo')
    expect(where()).toBe('/chat/novo')
    expect(screen.getAllByText('Cobre quem está atrasado todo dia 5').length).toBeGreaterThan(0)

    blocked = false
    await userEvent.click(within(alert).getByRole('button', { name: 'Tentar de novo' }))
    expect(await screen.findByText('Posso montar essa rotina.')).toBeInTheDocument()
    expect(api.called('POST', '/api/threads').map((c) => c.body)).toEqual([
      { text: 'Cobre quem está atrasado todo dia 5' },
      { text: 'Cobre quem está atrasado todo dia 5' },
    ])
  })

  it('recarregar depois do envio não manda a primeira mensagem de novo', async () => {
    const api = mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices, 'POST /api/threads': { status: 201, body: created } })
    renderApp({ pathname: '/chat/novo', state: { text: 'Cobre quem está atrasado todo dia 5', started: true } })

    expect(await screen.findByRole('heading', { level: 1, name: 'Oi, Luiz! Como posso ajudar?' })).toBeInTheDocument()
    expect(where()).toBe('/')
    expect(api.called('POST', '/api/threads')).toHaveLength(0)
  })

  it('pedido de conexão: "Agora não" descarta a proposta no servidor', async () => {
    const thread: Thread = {
      id: 't2',
      title: 'Lembrar clientes',
      messages: [
        {
          id: 'm1',
          role: 'assistant',
          text: 'Para lembrar seus clientes, preciso do WhatsApp.',
          proposal: {
            kind: 'connect',
            title: 'Conectar WhatsApp Business',
            steps: [],
            description: null,
            schedule: null,
            channel: null,
            connectorId: 'whatsapp',
            url: null,
            status: 'pending',
          },
        },
      ],
    }
    const api = mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': notices,
      'GET /api/threads/t2': { body: thread },
      'POST /api/threads/t2/messages/m1/decision': {
        body: { message: { ...thread.messages[0], proposal: { ...thread.messages[0].proposal, status: 'dismissed' } }, note: null },
      },
    })
    renderApp('/chat/t2')

    await userEvent.click(await screen.findByRole('button', { name: 'Agora não' }))

    expect(await screen.findByText('Descartado')).toBeInTheDocument()
    expect(api.called('POST', '/api/threads/t2/messages/m1/decision')[0].body).toEqual({ decision: 'dismiss' })
  })
})
