// A conversa depois da revisão da Fase 1, com a loja de verdade e o servidor de mentira: abrir ou trocar de conversa
// não lê o histórico inteiro para o leitor de tela, só a resposta nova é dita (W6); a caixa é de uma conversa só, e a
// conversa que acabou de nascer continua com o que a pessoa escreveu enquanto eu respondia (W7).
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createRef, useState } from 'react'
import type { RefObject } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, Thread } from '../lib/types'
import { mockApi } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { ChatThread } from './ChatThread'
import type { ChatThreadHandle } from './ChatThread'

const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }
const routes = () => ({ ...workspaceRoutes(makeMe()), 'GET /api/notices': notices })

const user = (id: string, text: string): ChatMessage => ({ id, role: 'user', text, proposal: null })
const mira = (id: string, text: string): ChatMessage => ({ id, role: 'assistant', text, proposal: null })
const thread = (id: string, ...messages: ChatMessage[]): Thread => ({ id, title: `Conversa ${id}`, messages })

/** Uma conversa longa: 30 mensagens, como a do teste da revisão. */
const long = (id: string) =>
  thread(id, ...Array.from({ length: 30 }, (_, i) => (i % 2 ? mira(`${id}-${i}`, `Resposta ${id} ${i}`) : user(`${id}-${i}`, `Pedido ${id} ${i}`))))

const log = () => screen.getByRole('log', { name: 'Conversa com a Luvela' })
const box = () => screen.getByRole('textbox', { name: 'Mensagem para a Luvela' })
const said = () => screen.getByTestId('mira-reply-said')

/** A conversa aberta muda por um botão (como trocar de chat na barra lateral, na mesma tela do Chat). */
function Switcher() {
  const [id, setId] = useState('a')
  return (
    <>
      <ChatThread threadId={id} />
      <button type="button" onClick={() => setId('b')}>
        Abrir B
      </button>
    </>
  )
}

function renderWithStore(ui: React.ReactNode) {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/chat/a']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="*" element={ui} />
        </Routes>
      </MemoryRouter>
    </StoreProvider>,
  )
}

beforeEach(() => localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe('o leitor de tela e o histórico (W6)', () => {
  it('abrir e trocar de conversa não lê o histórico; a resposta nova da Luvela é dita uma vez', async () => {
    const a = long('a')
    mockApi({
      ...routes(),
      'GET /api/threads/a': { body: a },
      'GET /api/threads/b': { body: long('b') },
      'POST /api/threads/a/messages': { body: { ...a, messages: [...a.messages, user('a-30', 'Oi'), mira('a-31', 'Resposta nova')] } },
    })
    renderWithStore(<Switcher />)

    expect(await within(log()).findByText('Resposta a 29')).toBeInTheDocument()
    // O histórico não é uma região viva: abrir a conversa não lê as 30 mensagens.
    expect(log()).toHaveAttribute('aria-live', 'off')
    expect(said()).toHaveTextContent('')

    await userEvent.type(box(), 'Oi{Enter}')
    expect(await within(log()).findByText('Resposta nova')).toBeInTheDocument()
    await waitFor(() => expect(said()).toHaveTextContent('Resposta nova'))

    // Trocar de conversa (o mesmo ChatThread, outra conversa): nada da B é dito.
    await userEvent.click(screen.getByRole('button', { name: 'Abrir B' }))
    expect(await within(log()).findByText('Resposta b 29')).toBeInTheDocument()
    expect(log()).toHaveAttribute('aria-live', 'off')
    expect(said().textContent?.trim()).toBe('Luvela: Resposta nova')
  })
})

describe('a caixa é de uma conversa só (W7)', () => {
  it('o rascunho da conversa A não vai para a B', async () => {
    mockApi({ ...routes(), 'GET /api/threads/a': { body: long('a') }, 'GET /api/threads/b': { body: long('b') } })
    renderWithStore(<Switcher />)
    await within(log()).findByText('Resposta a 29')

    await userEvent.type(box(), 'isto é para a conversa A')
    await userEvent.click(screen.getByRole('button', { name: 'Abrir B' }))

    await within(log()).findByText('Resposta b 29')
    expect(box()).toHaveValue('')
  })

  it('a conversa que acabou de nascer continua com o que foi escrito enquanto eu respondia', async () => {
    const reply = deferred<{ status: number; body: Thread }>()
    mockApi({ ...routes(), 'POST /api/threads': () => reply.promise })
    const handle = createRef<ChatThreadHandle>()
    renderWithStore(<NewConversation handle={handle} />)

    act(() => handle.current!.start('Oi'))
    await userEvent.type(box(), 'e mais uma coisa')
    await act(async () => {
      reply.resolve({ status: 201, body: thread('t1', user('u1', 'Oi'), mira('m1', 'Oi! Em que posso ajudar?')) })
      await reply.promise
    })

    expect(await within(log()).findByText('Oi! Em que posso ajudar?')).toBeInTheDocument()
    expect(box()).toHaveValue('e mais uma coisa')
    // A primeira resposta da conversa nova também é dita.
    await waitFor(() => expect(said()).toHaveTextContent('Oi! Em que posso ajudar?'))
  })
})

/** Como o painel: começa sem conversa e guarda o id quando ela nasce. */
function NewConversation({ handle }: { handle: RefObject<ChatThreadHandle | null> }) {
  const [id, setId] = useState<string | null>(null)
  return <ChatThread ref={handle} threadId={id} compact onCreated={(t) => setId(t.id)} />
}
