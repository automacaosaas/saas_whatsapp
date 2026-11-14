// A conversa e a lua do mês: a lua anda com a resposta (sem outra ida ao servidor), a espera no modo econômico é a
// resposta rápida, e um envio que volta da lua (429 com X-Usage-State) mostra a frase do servidor com o caminho dos
// planos no lugar de "Tentar de novo" (nada no Studio); a caixa vira o aviso com a data de volta.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, Me, Plan, Thread, UsageMeter } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe, makeMeter, workspaceRoutes } from '../test/fixtures'
import { ChatThread } from './ChatThread'

const notices = { body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } }
const user = (id: string, text: string): ChatMessage => ({ id, role: 'user', text, proposal: null })
const mira = (id: string, text: string): ChatMessage => ({ id, role: 'assistant', text, proposal: null })
const thread = (id: string, ...messages: ChatMessage[]): Thread => ({ id, title: messages[0]?.text ?? 'Conversa', messages })

function Panel() {
  const [id, setId] = useState<string | null>(null)
  return <ChatThread threadId={id} compact onCreated={(t) => setId(t.id)} />
}

function renderChat(me: Me, routes: Record<string, Reply | ((body: unknown) => Reply | Promise<Reply>)>) {
  const server = mockApi({ ...workspaceRoutes(me), 'GET /api/notices': notices, ...routes })
  render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/chat']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="/planos" element={<h1>Planos</h1>} />
          <Route path="*" element={<Panel />} />
        </Routes>
      </MemoryRouter>
    </StoreProvider>,
  )
  return server
}

const box = () => screen.findByRole('textbox', { name: 'Mensagem para a Luvela' })

async function send(text: string) {
  await userEvent.type(await box(), `${text}{Enter}`)
}

const pausedFor = (plan: Plan): UsageMeter =>
  makeMeter({ plan, percent: 100, state: 'paused', paused: ['chat', 'voice', 'documents', 'site'] })

const PAUSED_PRO = 'O uso de novembro acabou, inclusive o modo econômico. Eu volto a responder no dia 1º de dezembro; no Studio, o mês tem quase o dobro de espaço.'

beforeEach(() => localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe('a lua anda com a conversa', () => {
  it('a resposta da mensagem traz a lua: ela anda sem outra ida ao servidor', async () => {
    const me = makeMe({ plan: 'pro', agentMode: 'ai', meter: makeMeter({ percent: 23 }) })
    const server = renderChat(me, {
      'POST /api/threads': {
        status: 201,
        body: { ...thread('t1', user('u1', 'Oi'), mira('m1', 'Oi! Em que posso ajudar?')), meter: makeMeter({ percent: 24 }) },
      },
      'GET /api/usage/meter': { body: makeMeter({ percent: 23 }) },
    })
    expect(await screen.findByRole('button', { name: 'Uso do mês: 23%' })).toBeInTheDocument()

    await send('Oi')

    expect(await screen.findByRole('button', { name: 'Uso do mês: 24%' })).toBeInTheDocument()
    expect(await screen.findByText('Oi! Em que posso ajudar?')).toBeInTheDocument()
    expect(server.called('GET', '/api/usage/meter')).toHaveLength(0)
  })
})

describe('a espera no modo econômico', () => {
  it('nos planos pagos, "Pensando a fundo…"; no modo econômico, "Resposta rápida…"', async () => {
    const reply = deferred<Reply>()
    const me = makeMe({ plan: 'pro', agentMode: 'ai', meter: makeMeter({ percent: 100, state: 'economy', economyReserve: 5, paused: ['site'] }) })
    renderChat(me, { 'POST /api/threads': () => reply.promise })
    await screen.findByRole('button', { name: 'Modo econômico: o uso do mês encheu' })

    await send('Quem pagou hoje?')

    expect(await screen.findByText('Resposta rápida…')).toBeInTheDocument()
    expect(screen.queryByText('Pensando a fundo…')).not.toBeInTheDocument()
    reply.resolve({ status: 201, body: thread('t1', user('u1', 'Quem pagou hoje?'), mira('m1', 'Ninguém ainda.')) })
    expect(await screen.findByText('Ninguém ainda.')).toBeInTheDocument()
  })

  it('fora do econômico, o Pro pensa a fundo', async () => {
    const reply = deferred<Reply>()
    renderChat(makeMe({ plan: 'pro', agentMode: 'ai', meter: makeMeter({ percent: 40 }) }), {
      'POST /api/threads': () => reply.promise,
    })
    await screen.findByRole('button', { name: 'Uso do mês: 40%' })
    await send('Oi')
    expect(await screen.findByText('Pensando a fundo…')).toBeInTheDocument()
    reply.resolve({ status: 201, body: thread('t1', user('u1', 'Oi'), mira('m1', 'Oi!')) })
    expect(await screen.findByText('Oi!')).toBeInTheDocument()
  })
})

describe('o mês encheu no meio da conversa (429 da lua)', () => {
  it('Pro: a frase do servidor e "Ver planos" no lugar de "Tentar de novo"; a caixa vira o aviso', async () => {
    let meter = makeMeter({ percent: 99, state: 'warning' })
    const server = renderChat(makeMe({ plan: 'pro', agentMode: 'ai', meter }), {
      'POST /api/threads': () => {
        meter = pausedFor('pro')
        return { status: 429, body: { detail: PAUSED_PRO }, headers: { 'X-Usage-State': 'paused' } }
      },
      'GET /api/usage/meter': () => ({ body: meter }),
    })
    await screen.findByRole('button', { name: '99% do mês usado, perto do limite' })

    await send('Cobre quem está atrasado')

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(PAUSED_PRO)
    // Calmo: não é um erro de quem pediu.
    expect(alert).toHaveClass('text-luvela-atencao-texto')
    expect(within(alert).queryByRole('button', { name: 'Tentar de novo' })).not.toBeInTheDocument()
    expect(within(alert).getByRole('link', { name: 'Ver planos' })).toHaveAttribute('href', '/planos')
    // O que a pessoa escreveu continua à vista, no balão.
    expect(screen.getByText('Cobre quem está atrasado')).toBeInTheDocument()

    // A lua é buscada de novo (o erro veio dela) e a caixa vira o aviso, com a data de volta.
    await waitFor(() => expect(server.called('GET', '/api/usage/meter').length).toBeGreaterThan(0))
    expect(await screen.findByRole('button', { name: 'Volta dia 1º: o uso do mês encheu' })).toBeInTheDocument()
    expect(await screen.findByTestId('composer-paused')).toHaveTextContent('Seu mês encheu. Eu volto a responder aqui em 1º de dezembro.')
    expect(screen.queryByRole('textbox', { name: 'Mensagem para a Luvela' })).not.toBeInTheDocument()
  })

  it('Grátis: "Conhecer o Pro"', async () => {
    renderChat(makeMe({ plan: 'free', agentMode: 'ai', meter: makeMeter({ plan: 'free', percent: 90, state: 'warning' }) }), {
      'POST /api/threads': {
        status: 429,
        body: { detail: 'O uso grátis de novembro acabou. Eu volto no dia 1º de dezembro; no Pro, o mês tem bem mais espaço.' },
        headers: { 'X-Usage-State': 'paused' },
      },
      'GET /api/usage/meter': { body: pausedFor('free') },
    })
    await send('Oi')
    const alert = await screen.findByRole('alert')
    expect(within(alert).getByRole('link', { name: 'Conhecer o Pro' })).toHaveAttribute('href', '/planos?plano=pro')
    expect(within(alert).queryByRole('button', { name: 'Tentar de novo' })).not.toBeInTheDocument()
  })

  it('Studio: só a frase (a saída é a data; não há plano acima)', async () => {
    const detail = 'O uso de novembro acabou, inclusive o modo econômico. Eu volto a responder no dia 1º de dezembro.'
    renderChat(makeMe({ plan: 'studio', agentMode: 'ai', meter: makeMeter({ plan: 'studio', percent: 100, state: 'economy', economyReserve: 99 }) }), {
      'POST /api/threads': { status: 429, body: { detail }, headers: { 'X-Usage-State': 'paused' } },
      'GET /api/usage/meter': { body: pausedFor('studio') },
    })
    await send('Oi')
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(detail)
    expect(within(alert).queryByRole('link')).not.toBeInTheDocument()
    expect(within(alert).queryByRole('button')).not.toBeInTheDocument()
  })

  it('as respostas rápidas saem quando a caixa vira o aviso: um toque não manda um pedido que eu não posso responder', async () => {
    const answer: ChatMessage = { ...mira('m1', 'Três clientes atrasaram. Preparo os lembretes?'), suggestions: ['Sim, prepare', 'Agora não'] }
    let meter = makeMeter({ percent: 99, state: 'warning' })
    const server = renderChat(makeMe({ plan: 'pro', agentMode: 'ai', meter }), {
      'POST /api/threads': () => ({ status: 201, body: { ...thread('t1', user('u1', 'Quem atrasou?'), answer), meter } }),
      'GET /api/usage/meter': () => ({ body: meter }),
    })
    await send('Quem atrasou?')
    // Com a lua normal, as respostas rápidas estão lá.
    expect(await screen.findByRole('button', { name: 'Sim, prepare' })).toBeInTheDocument()

    // O mês encheu (a lua é buscada de novo ao abrir o detalhe): a caixa vira o aviso e as respostas rápidas saem.
    meter = pausedFor('pro')
    await userEvent.click(screen.getByRole('button', { name: '99% do mês usado, perto do limite' }))
    expect(await screen.findByTestId('composer-paused')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Sim, prepare' })).not.toBeInTheDocument())
    expect(screen.queryByRole('button', { name: 'Agora não' })).not.toBeInTheDocument()
    // A resposta continua na tela, e nada mais foi mandado.
    expect(screen.getByText('Três clientes atrasaram. Preparo os lembretes?')).toBeInTheDocument()
    expect(server.called('POST', '/api/threads/t1/messages')).toHaveLength(0)
  })

  it('um 429 que não veio da lua (o limite por hora) continua com "Tentar de novo"', async () => {
    renderChat(makeMe({ plan: 'pro', agentMode: 'ai', meter: makeMeter({ percent: 10 }) }), {
      'POST /api/threads': { status: 429, body: { detail: 'Muitas mensagens em pouco tempo. Tente de novo em alguns minutos.' } },
    })
    await send('Oi')
    const alert = await screen.findByRole('alert')
    expect(within(alert).getByRole('button', { name: 'Tentar de novo' })).toBeInTheDocument()
    expect(within(alert).queryByRole('link', { name: 'Ver planos' })).not.toBeInTheDocument()
  })
})
