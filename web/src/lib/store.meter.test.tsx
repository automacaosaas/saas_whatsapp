// A lua do mês na loja: uma só para todas as caixas. Chega com a conta, anda com a resposta de cada mensagem (sem outra
// ida ao servidor), é buscada de novo na volta da aba, a cada 10 minutos com a tela à vista, depois de qualquer erro que
// veio dela (429 com X-Usage-State) e depois de uma nota; muda na hora com a troca de plano e some ao sair.
import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe, makeMeter, workspaceRoutes } from '../test/fixtures'
import { ApiError, api } from './api'
import { documentsApi } from './documents'
import { StoreProvider, useStore } from './store'
import type { Me, UsageMeter } from './types'

function Probe() {
  const { me, meter, createThread, sendMessage, setPlan, signOut, refreshMeter } = useStore()
  return (
    <>
      <p data-testid="meter">{meter ? `${meter.plan} ${meter.state} ${meter.percent}%` : 'sem lua'}</p>
      <p data-testid="me-has-meter">{me ? String('meter' in me) : '-'}</p>
      <button type="button" onClick={() => void createThread('Oi').catch(() => undefined)}>
        Conversa nova
      </button>
      <button type="button" onClick={() => void sendMessage('t1', 'E agora?').catch(() => undefined)}>
        Mandar
      </button>
      <button type="button" onClick={() => void setPlan('studio')}>
        Studio
      </button>
      <button type="button" onClick={() => void signOut()}>
        Sair
      </button>
      <button type="button" onClick={() => void refreshMeter()}>
        Buscar a lua
      </button>
    </>
  )
}

const notices = { body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } }
const reply = { id: 't1', title: 'Oi', messages: [] }

function setVisibility(state: 'visible' | 'hidden') {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => state })
  document.dispatchEvent(new Event('visibilitychange'))
}

function start(me: Me, routes: Record<string, Reply | ((body: unknown) => Reply | Promise<Reply>)> = {}) {
  const server = mockApi({ ...workspaceRoutes(me), 'GET /api/notices': notices, ...routes })
  render(
    <StoreProvider>
      <Probe />
    </StoreProvider>,
  )
  return server
}

const shown = () => screen.getByTestId('meter').textContent

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  Reflect.deleteProperty(document, 'visibilityState')
})

describe('a lua do mês na loja', () => {
  it('chega com a conta (sem outra ida ao servidor) e fica à parte da conta', async () => {
    const server = start(makeMe({ meter: makeMeter({ percent: 37 }) }))
    await waitFor(() => expect(shown()).toBe('pro ok 37%'))
    expect(screen.getByTestId('me-has-meter')).toHaveTextContent('false')
    expect(server.called('GET', '/api/usage/meter')).toHaveLength(0)
  })

  it('um servidor sem a lua na conta: ela é buscada à parte', async () => {
    const server = start(makeMe(), { 'GET /api/usage/meter': { body: makeMeter({ percent: 12 }) } })
    await waitFor(() => expect(shown()).toBe('pro ok 12%'))
    expect(server.called('GET', '/api/usage/meter')).toHaveLength(1)
  })

  it('uma lua torta na conta não vai para a tela: vale a busca à parte; torta também, a lua não aparece', async () => {
    const good = start(makeMe({ meter: { percent: 37 } as unknown as UsageMeter }), {
      'GET /api/usage/meter': { body: makeMeter({ percent: 12 }) },
    })
    await waitFor(() => expect(shown()).toBe('pro ok 12%'))
    expect(good.called('GET', '/api/usage/meter')).toHaveLength(1)
    cleanup()

    const bad = start(makeMe({ meter: {} as unknown as UsageMeter }), {
      'GET /api/usage/meter': { body: { ...makeMeter(), state: 'blocked' } },
    })
    await waitFor(() => expect(bad.called('GET', '/api/usage/meter')).toHaveLength(1))
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(shown()).toBe('sem lua')
  })

  it('uma resposta torta da busca vale como falha: fica a lua que já estava', async () => {
    const server = start(makeMe({ meter: makeMeter({ percent: 37 }) }), {
      'GET /api/usage/meter': { body: { plan: 'pro', state: 'ok' } },
      'POST /api/threads/t1/messages': { body: { ...reply, meter: { ...makeMeter({ percent: 44 }), resetsOn: null } } },
    })
    await waitFor(() => expect(shown()).toBe('pro ok 37%'))
    await userEvent.click(screen.getByRole('button', { name: 'Buscar a lua' }))
    await waitFor(() => expect(server.called('GET', '/api/usage/meter')).toHaveLength(1))
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(shown()).toBe('pro ok 37%')
    // A lua torta que veio com a mensagem também não entra: a tela pede a lua de novo e fica com a que tinha.
    await userEvent.click(screen.getByRole('button', { name: 'Mandar' }))
    await waitFor(() => expect(server.called('GET', '/api/usage/meter')).toHaveLength(2))
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(shown()).toBe('pro ok 37%')
  })

  it('anda com a resposta da conversa nova e de cada mensagem, sem outra ida ao servidor', async () => {
    const server = start(makeMe({ meter: makeMeter({ percent: 37 }) }), {
      'POST /api/threads': { status: 201, body: { ...reply, meter: makeMeter({ percent: 38 }) } },
      'POST /api/threads/t1/messages': { body: { ...reply, meter: makeMeter({ percent: 82, state: 'warning' }) } },
    })
    await waitFor(() => expect(shown()).toBe('pro ok 37%'))

    await userEvent.click(screen.getByRole('button', { name: 'Conversa nova' }))
    await waitFor(() => expect(shown()).toBe('pro ok 38%'))
    await userEvent.click(screen.getByRole('button', { name: 'Mandar' }))
    await waitFor(() => expect(shown()).toBe('pro warning 82%'))
    expect(server.called('GET', '/api/usage/meter')).toHaveLength(0)
  })

  it('a conversa guardada na loja não leva a lua junto', async () => {
    let stored: unknown = null
    function Threads() {
      const { threads } = useStore()
      stored = threads.t1 ?? null
      return null
    }
    mockApi({
      ...workspaceRoutes(makeMe({ meter: makeMeter() })),
      'GET /api/notices': notices,
      'POST /api/threads': { status: 201, body: { ...reply, meter: makeMeter({ percent: 40 }) } },
    })
    render(
      <StoreProvider>
        <Probe />
        <Threads />
      </StoreProvider>,
    )
    await waitFor(() => expect(shown()).toBe('pro ok 37%'))
    await userEvent.click(screen.getByRole('button', { name: 'Conversa nova' }))
    await waitFor(() => expect(stored).toEqual(reply))
  })

  it('na volta da aba e a cada 10 minutos com a tela à vista; escondida, para', async () => {
    let percent = 37
    const server = start(makeMe({ meter: makeMeter({ percent }) }), {
      'GET /api/usage/meter': () => ({ body: makeMeter({ percent }) }),
    })
    await waitFor(() => expect(shown()).toBe('pro ok 37%'))
    const calls = () => server.called('GET', '/api/usage/meter').length

    percent = 40
    await act(() => vi.advanceTimersByTimeAsync(10 * 60_000))
    await waitFor(() => expect(shown()).toBe('pro ok 40%'))
    expect(calls()).toBe(1)

    setVisibility('hidden')
    await act(() => vi.advanceTimersByTimeAsync(30 * 60_000))
    expect(calls()).toBe(1)

    percent = 45
    act(() => setVisibility('visible'))
    await waitFor(() => expect(shown()).toBe('pro ok 45%'))
    expect(calls()).toBe(2)
  })

  it('depois de qualquer erro que veio da lua (429 com X-Usage-State), ela é buscada de novo', async () => {
    let meter: UsageMeter = makeMeter({ percent: 99, state: 'warning' })
    start(makeMe({ meter }), {
      'POST /api/brain/site': () => {
        meter = makeMeter({ percent: 100, state: 'economy', economyReserve: 2, paused: ['site'] })
        return { status: 429, body: { detail: 'Ler o site de novo fica para 1º de dezembro.' }, headers: { 'X-Usage-State': 'economy' } }
      },
      'GET /api/usage/meter': () => ({ body: meter }),
    })
    await waitFor(() => expect(shown()).toBe('pro warning 99%'))

    const error = await api.readSite('sorriso.com.br').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).usageState).toBe('economy')
    await waitFor(() => expect(shown()).toBe('pro economy 100%'))
  })

  it('um 429 que não veio da lua não busca nada', async () => {
    const server = start(makeMe({ meter: makeMeter() }), {
      'POST /api/brain/site': { status: 429, body: { detail: 'Já li muitos sites hoje.' } },
    })
    await waitFor(() => expect(shown()).toBe('pro ok 37%'))
    const error = (await api.readSite('sorriso.com.br').catch((e: unknown) => e)) as ApiError
    expect(error.usageState).toBeNull()
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(server.called('GET', '/api/usage/meter')).toHaveLength(0)
  })

  it('a nota fiscal que volta com o mês cheio (envio por fora da API) também avisa a lua', async () => {
    let meter: UsageMeter = makeMeter({ percent: 100, state: 'economy', economyReserve: 99 })
    start(makeMe({ meter }), {
      'POST /api/documents': () => {
        meter = makeMeter({ percent: 100, state: 'paused', paused: ['chat', 'voice', 'documents', 'site'] })
        return { status: 429, body: { detail: 'O uso de novembro acabou.' }, headers: { 'X-Usage-State': 'paused' } }
      },
      'GET /api/usage/meter': () => ({ body: meter }),
    })
    await waitFor(() => expect(shown()).toBe('pro economy 100%'))
    const error = (await documentsApi.upload(new Blob(['x'], { type: 'image/jpeg' }), 'nota.jpg').catch((e: unknown) => e)) as ApiError
    expect(error.usageState).toBe('paused')
    await waitFor(() => expect(shown()).toBe('pro paused 100%'))
  })

  it('a troca de plano recalcula na hora (a lua vem com a conta)', async () => {
    start(makeMe({ meter: makeMeter({ percent: 90, state: 'warning' }) }), {
      'POST /api/account/plan': { body: makeMe({ plan: 'studio', meter: makeMeter({ plan: 'studio', percent: 51 }) }) },
      'GET /api/connections': { body: { connectors: [] } },
      'GET /api/automations': { body: { automations: [] } },
    })
    await waitFor(() => expect(shown()).toBe('pro warning 90%'))
    await userEvent.click(screen.getByRole('button', { name: 'Studio' }))
    await waitFor(() => expect(shown()).toBe('studio ok 51%'))
  })

  it('uma busca que saiu antes de uma lua mais nova (a da resposta) não a troca pela velha', async () => {
    const slow = deferred<Reply>()
    start(makeMe({ meter: makeMeter({ percent: 37 }) }), {
      'GET /api/usage/meter': () => slow.promise,
      'POST /api/threads': { status: 201, body: { ...reply, meter: makeMeter({ percent: 39 }) } },
    })
    await waitFor(() => expect(shown()).toBe('pro ok 37%'))
    await userEvent.click(screen.getByRole('button', { name: 'Buscar a lua' }))
    await userEvent.click(screen.getByRole('button', { name: 'Conversa nova' }))
    await waitFor(() => expect(shown()).toBe('pro ok 39%'))
    slow.resolve({ body: makeMeter({ percent: 38 }) })
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(shown()).toBe('pro ok 39%')
  })

  it('ao sair, a lua some (quem entra depois no aparelho não vê a da outra conta)', async () => {
    start(makeMe({ meter: makeMeter({ percent: 37 }) }), { 'POST /api/auth/logout': { status: 204 } })
    await waitFor(() => expect(shown()).toBe('pro ok 37%'))
    await userEvent.click(screen.getByRole('button', { name: 'Sair' }))
    await waitFor(() => expect(shown()).toBe('sem lua'))
  })
})
