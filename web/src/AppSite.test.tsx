// O app do lado do site de apresentação (docs/MIRA_SITE.md, seção 11 e anexo A.1.4): as rotas /entrar, /criar-conta e
// /inicio, e a passagem do pedido escrito no chat do site para a primeira conversa, depois do cadastro ou do login.
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { StrictMode } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from './App'
import { StoreProvider } from './lib/store'
import type { Thread } from './lib/types'
import { HANDOFF_KEY, savePendingPrompt } from './site/handoff'
import { mockApi } from './test/api'
import { makeMe, workspaceRoutes } from './test/fixtures'
import { LocationProbe } from './test/LocationProbe'

const PROMPT = 'Me lembre de pagar o freelancer sexta às 9h'
const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }
const signedOut = { 'GET /api/session': { body: { me: null } } }
const created: Thread = {
  id: 't1',
  title: PROMPT,
  messages: [
    { id: 'm0', role: 'user', text: PROMPT, proposal: null },
    { id: 'm1', role: 'assistant', text: 'Marquei! Na sexta, às 9h, eu te lembro.', proposal: null },
  ],
}

function renderApp(path: string, { strict = false } = {}) {
  const tree = (
    <StoreProvider>
      <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AppRoutes />
        <LocationProbe />
      </MemoryRouter>
    </StoreProvider>
  )
  return render(strict ? <StrictMode>{tree}</StrictMode> : tree)
}

const where = () => screen.getByTestId('location').textContent
const pressed = (name: string) => screen.findByRole('button', { name, pressed: true })
/** O parágrafo inteiro do "Seu pedido" (o rótulo fica num <span> dentro dele). */
const pendingNote = async () => (await screen.findByText('Seu pedido:')).closest('p') as HTMLElement

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('telas de entrar pelo endereço', () => {
  it.each([
    ['/criar-conta', 'Criar conta'],
    ['/entrar', 'Entrar'],
    ['/inicio', 'Entrar'],
    ['/', 'Criar conta'],
  ])('%s abre em "%s"', async (path, mode) => {
    mockApi(signedOut)
    renderApp(path)
    expect(await pressed(mode)).toBeInTheDocument()
    expect(where()).toBe(path)
  })

  it('trocar de aba em /criar-conta troca o endereço (recarregar mantém a aba)', async () => {
    mockApi(signedOut)
    renderApp('/criar-conta')
    await userEvent.click(await screen.findByRole('button', { name: 'Entrar', pressed: false }))
    await waitFor(() => expect(where()).toBe('/entrar'))
    expect(screen.getByLabelText('E-mail')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Criar conta', pressed: false }))
    await waitFor(() => expect(where()).toBe('/criar-conta'))
    expect(screen.getByLabelText('Seu nome')).toBeInTheDocument()
  })

  it('fora das telas de entrar, trocar de aba não mexe no endereço (depois de entrar, a pessoa cai onde queria)', async () => {
    mockApi(signedOut)
    renderApp('/cerebro')
    await userEvent.click(await screen.findByRole('button', { name: 'Entrar', pressed: false }))
    expect(where()).toBe('/cerebro')
  })

  it.each(['/entrar', '/criar-conta', '/inicio'])('com a sessão, %s vai para o Início', async (path) => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices })
    renderApp(path)
    expect(await screen.findByRole('heading', { level: 1, name: 'Oi, Luiz! Como posso ajudar?' })).toBeInTheDocument()
    expect(where()).toBe('/')
  })
})

describe('o pedido escrito no site vira a primeira conversa', () => {
  it('cadastro em /criar-conta: mostra o pedido, cria a conta e começa a conversa com ele, uma vez só', async () => {
    savePendingPrompt(PROMPT)
    let signedUp = false
    const me = makeMe({ user: { name: 'Ana Lima', email: 'ana@clinica.com' } })
    const api = mockApi({
      ...workspaceRoutes(me),
      'GET /api/session': () => ({ body: { me: signedUp ? me : null } }),
      'POST /api/auth/signup': () => {
        signedUp = true
        return { status: 201, body: me }
      },
      'GET /api/notices': notices,
      'POST /api/threads': { status: 201, body: created },
    })
    renderApp('/criar-conta', { strict: true })

    expect(await pendingNote()).toHaveTextContent(`Seu pedido: “${PROMPT}” — começamos por ele.`)
    // Antes do cadastro, nada vai para a IA.
    expect(api.called('POST', '/api/threads')).toHaveLength(0)

    await userEvent.type(screen.getByLabelText('Seu nome'), 'Ana Lima')
    await userEvent.type(screen.getByLabelText('E-mail'), 'ana@clinica.com')
    await userEvent.type(screen.getByLabelText('Senha'), '12345678')
    await userEvent.click(screen.getByRole('button', { name: /Continuar/ }))
    await userEvent.type(await screen.findByLabelText('Nome da empresa'), 'Clínica Ana')
    await userEvent.click(screen.getByRole('button', { name: /Criar conta grátis/ }))

    // A conversa nova abre no endereço dela (com o StrictMode rodando os efeitos duas vezes, sai um pedido só).
    await waitFor(() => expect(where()).toBe('/chat/t1'), { timeout: 20_000 })
    expect(api.called('POST', '/api/threads').map((c) => c.body)).toEqual([{ text: PROMPT }])
    // Lido e apagado: recarregar não manda de novo.
    expect(sessionStorage.getItem(HANDOFF_KEY)).toBeNull()
  }, 60_000)

  it('login em /entrar com o pedido: entra e começa a conversa com ele', async () => {
    savePendingPrompt(PROMPT)
    let loggedIn = false
    const api = mockApi({
      ...workspaceRoutes(),
      'GET /api/session': () => ({ body: { me: loggedIn ? makeMe() : null } }),
      'POST /api/auth/login': () => {
        loggedIn = true
        return { body: makeMe() }
      },
      'GET /api/notices': notices,
      'POST /api/threads': { status: 201, body: created },
    })
    renderApp('/entrar')
    expect(await pressed('Entrar')).toBeInTheDocument()
    expect(screen.getByText(/Seu pedido:/)).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('E-mail'), 'luiz@exemplo.com')
    await userEvent.type(screen.getByLabelText('Senha'), 'senha-certa')
    const submit = screen.getAllByRole('button', { name: 'Entrar' }).find((b) => b.getAttribute('type') === 'submit')
    await userEvent.click(submit as HTMLElement)

    await waitFor(() => expect(where()).toBe('/chat/t1'), { timeout: 20_000 })
    expect(await screen.findByText('Marquei! Na sexta, às 9h, eu te lembro.', {}, { timeout: 20_000 })).toBeInTheDocument()
    expect(api.called('POST', '/api/threads').map((c) => c.body)).toEqual([{ text: PROMPT }])
    expect(sessionStorage.getItem(HANDOFF_KEY)).toBeNull()
  }, 60_000)

  it('pedido com mais de 30 minutos: nada é enviado, vai para o Início', async () => {
    savePendingPrompt(PROMPT, sessionStorage, new Date(Date.now() - 31 * 60 * 1000))
    const api = mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices, 'POST /api/threads': { status: 201, body: created } })
    renderApp('/criar-conta')
    expect(await screen.findByRole('heading', { level: 1, name: 'Oi, Luiz! Como posso ajudar?' })).toBeInTheDocument()
    expect(where()).toBe('/')
    expect(api.called('POST', '/api/threads')).toHaveLength(0)
    expect(sessionStorage.getItem(HANDOFF_KEY)).toBeNull()
  })

  it('o pedido só é lido depois de entrar: sem sessão, ele continua guardado', async () => {
    savePendingPrompt(PROMPT)
    mockApi(signedOut)
    renderApp('/criar-conta')
    expect(await screen.findByText(/Seu pedido:/)).toBeInTheDocument()
    expect(JSON.parse(sessionStorage.getItem(HANDOFF_KEY) ?? '{}').text).toBe(PROMPT)
  })

  it('pedido longo aparece cortado na tela de entrar (vai inteiro para a conversa)', async () => {
    const long = `${'Anote que '.repeat(30)}fim`
    savePendingPrompt(long)
    mockApi(signedOut)
    renderApp('/criar-conta')
    const note = await pendingNote()
    expect(note.textContent).toContain('…”')
    expect(note.textContent).not.toContain('fim')
  })
})
