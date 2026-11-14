// Os cartões que pedem o ok do dono antes de mexer no Cérebro ou nos lembretes (rodada de segurança da IA, decisões D1
// e D3): apagar mostra o texto exato e o botão vermelho; anotar mostra o texto e a camada; a conta a pagar mostra o
// valor e diz que a Luvela não paga nada. Aprovar busca o Cérebro de novo; "Agora não" deixa o texto no descarte.
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, MiraAction, Thread } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { ChatThread } from './ChatThread'

const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }
const PIX = 'Pix: chave loja@paobom.example'

let seq = 0
function card(type: string, payload: Record<string, unknown>): MiraAction {
  seq += 1
  return {
    id: `card-${seq}`,
    type,
    level: 'N2',
    status: 'pending',
    payload,
    receipt: null,
    error: null,
    result: null,
    canUndo: false,
    threadId: 'abc',
    messageId: 'm1',
    createdAt: '2026-11-09T12:00:00+00:00',
    decidedAt: null,
    executedAt: null,
    undoneAt: null,
  }
}

const user = (id: string, text: string): ChatMessage => ({ id, role: 'user', text, proposal: null })
const mira = (id: string, text: string, actions: MiraAction[]): ChatMessage => ({ id, role: 'assistant', text, proposal: null, actions })
const thread = (...messages: ChatMessage[]): Thread => ({ id: 'abc', title: 'Conversa', messages })

function serve(action: MiraAction, extra: Record<string, Reply | ((body: unknown) => Reply)> = {}) {
  return mockApi({
    ...workspaceRoutes(makeMe()),
    'GET /api/notices': notices,
    'GET /api/threads/abc': { body: thread(user('u1', 'Oi'), mira('m1', 'Confira aqui embaixo.', [action])) },
    ...extra,
  })
}

function renderChat() {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/chat/abc']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="*" element={<ChatThread threadId="abc" />} />
        </Routes>
      </MemoryRouter>
    </StoreProvider>,
  )
}

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('cartões que pedem o seu ok', () => {
  it('apagar mostra o texto exato, diz que não tem volta e só apaga com o toque', async () => {
    const action = card('forget_fact', { factId: 7, layer: 'finance', key: null, match: PIX })
    const done = {
      ...action,
      status: 'executed',
      payload: { ...action.payload, match: null },
      receipt: 'Apaguei do Cérebro uma informação de Financeiro',
      decidedAt: '2026-11-09T12:01:00+00:00',
      executedAt: '2026-11-09T12:01:00+00:00',
    }
    const server = serve(action, {
      [`POST /api/mira/actions/${action.id}/decision`]: { body: { action: done } },
      'GET /api/brain': { body: { layers: [] } },
    })
    renderChat()

    expect(await screen.findByText('Apagar esta informação do Cérebro?')).toBeInTheDocument()
    expect(screen.getByText(PIX)).toBeInTheDocument()
    expect(screen.getByText(/Não dá para desfazer/)).toBeInTheDocument()
    expect(server.called('POST', `/api/mira/actions/${action.id}/decision`)).toEqual([])

    const erase = screen.getByRole('button', { name: 'Apagar' })
    expect(erase).toHaveClass('btn-danger', 'min-h-11')
    await userEvent.click(erase)

    expect(await screen.findByText('Apaguei do Cérebro uma informação de Financeiro')).toBeInTheDocument()
    expect(server.called('POST', `/api/mira/actions/${action.id}/decision`).map((c) => c.body)).toEqual([{ decision: 'accept' }])
    expect(server.called('GET', '/api/brain').length).toBeGreaterThan(0) // o Cérebro da tela é buscado de novo
    expect(screen.queryByRole('button', { name: 'Desfazer' })).not.toBeInTheDocument()
  })

  it('anotar um dado de pagamento mostra o texto e a camada; "Agora não" deixa o texto no descarte', async () => {
    const action = card('remember_fact', { layer: 'finance', key: null, text: PIX })
    serve(action, {
      [`POST /api/mira/actions/${action.id}/decision`]: {
        body: { action: { ...action, status: 'dismissed', decidedAt: '2026-11-09T12:01:00+00:00' } },
      },
    })
    renderChat()

    expect(await screen.findByText('Anotar em Financeiro?')).toBeInTheDocument()
    expect(screen.getByText(PIX)).toBeInTheDocument()
    expect(screen.getByText(/pode aparecer nas respostas para clientes/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Anotar' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Agora não' }))
    expect(await screen.findByText('Descartado')).toBeInTheDocument()
    expect(screen.getByText(`Anotar em Financeiro? ${PIX}`)).toBeInTheDocument()
  })

  it('a conta a pagar mostra o valor e para quem, e diz que a Luvela não paga nada', async () => {
    const action = card('create_payable', {
      title: 'boleto do Moinho Sul',
      dueAt: '2027-03-05T09:00',
      repeat: 'none',
      amountCents: 480000,
      payee: 'Moinho Sul',
    })
    serve(action)
    renderChat()

    expect(await screen.findByText('Marcar esta conta a pagar?')).toBeInTheDocument()
    expect(screen.getByText(/boleto do Moinho Sul · R\$\s4\.800,00 · para Moinho Sul · sex\., 5 mar de 2027, 9h/)).toBeInTheDocument()
    expect(screen.getByText('Eu só lembro você na hora marcada: não pago nada.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Marcar' })).toBeInTheDocument()
  })
})
