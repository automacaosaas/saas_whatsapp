// A marca "por voz" na conversa (F1.6 ligada no ChatThread): um áudio que virou texto vai com `via: "voice"` (na
// conversa nova, nas seguintes e no "Tentar de novo"), a mensagem do dono volta com "por voz · Corrigir" e o que foi
// digitado continua indo só com o texto. A loja é a de verdade; o servidor, de mentira.
import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createRef, useState } from 'react'
import type { ReactElement, RefObject } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, Thread } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { ChatThread } from './ChatThread'
import type { ChatThreadHandle } from './ChatThread'

const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }
const routes = () => ({ ...workspaceRoutes(makeMe()), 'GET /api/notices': notices })

const user = (id: string, text: string, via: ChatMessage['via'] = 'text'): ChatMessage => ({
  id,
  role: 'user',
  text,
  proposal: null,
  via,
})
const mira = (id: string, text: string): ChatMessage => ({ id, role: 'assistant', text, proposal: null, via: 'text' })
const thread = (id: string, ...messages: ChatMessage[]): Thread => ({ id, title: messages[0]?.text ?? 'Conversa', messages })

const log = () => screen.getByRole('log', { name: 'Conversa com a Luvela' })
const box = () => screen.getByRole('textbox', { name: 'Mensagem para a Luvela' })

function renderWithStore(ui: ReactElement) {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/chat/novo']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="*" element={ui} />
        </Routes>
      </MemoryRouter>
    </StoreProvider>,
  )
}

function Panel({ handle }: { handle: RefObject<ChatThreadHandle | null> }) {
  const [id, setId] = useState<string | null>(null)
  return <ChatThread ref={handle} threadId={id} compact onCreated={(t) => setId(t.id)} />
}

beforeEach(() => localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe('mensagem por voz', () => {
  const spoken = 'Me lembre de pagar o freelancer sexta'
  const created = thread('t1', user('u1', spoken, 'voice'), mira('m1', 'Entendi: lembrar você de pagar o freelancer.'))

  it('vai com via "voice" e volta marcada "por voz", com "Corrigir" no balão do dono', async () => {
    const server = mockApi({
      ...routes(),
      'POST /api/threads': { status: 201, body: created },
      'POST /api/threads/t1/messages': {
        body: { ...created, messages: [...created.messages, user('u2', 'Obrigado'), mira('m2', 'Por nada!')] },
      },
    })
    const handle = createRef<ChatThreadHandle>()
    renderWithStore(<Panel handle={handle} />)

    act(() => handle.current!.start(spoken, { via: 'voice' }))

    expect(await within(log()).findByText('Entendi: lembrar você de pagar o freelancer.')).toBeInTheDocument()
    expect(server.called('POST', '/api/threads').map((c) => c.body)).toEqual([{ text: spoken, via: 'voice' }])
    const bubble = within(log()).getByText(spoken)
    expect(bubble).toHaveTextContent('por voz')
    expect(within(bubble).getByRole('button', { name: `Corrigir: ${spoken.slice(0, 40).trimEnd()}` })).toBeInTheDocument()

    // Digitado: só o texto, e sem a marca.
    await userEvent.type(box(), 'Obrigado{Enter}')
    expect(await within(log()).findByText('Por nada!')).toBeInTheDocument()
    expect(server.called('POST', '/api/threads/t1/messages').map((c) => c.body)).toEqual([{ text: 'Obrigado' }])
    expect(within(log()).getByText('Obrigado')).not.toHaveTextContent('por voz')
  })

  it('"Tentar de novo" manda de novo como voz', async () => {
    let fail = true
    const server = mockApi({
      ...routes(),
      'POST /api/threads': () => (fail ? { status: 503, body: { detail: 'Fora do ar.' } } : { status: 201, body: created }),
    })
    const handle = createRef<ChatThreadHandle>()
    renderWithStore(<Panel handle={handle} />)

    act(() => handle.current!.start(spoken, { via: 'voice' }))
    const alert = await within(log()).findByRole('alert')
    fail = false
    await userEvent.click(within(alert).getByRole('button', { name: 'Tentar de novo' }))

    expect(await within(log()).findByText('Entendi: lembrar você de pagar o freelancer.')).toBeInTheDocument()
    expect(server.called('POST', '/api/threads').map((c) => c.body)).toEqual([
      { text: spoken, via: 'voice' },
      { text: spoken, via: 'voice' },
    ])
  })
})
