// Um lembrete marcado (ou desfeito) pela conversa avisa a lista "Seus lembretes" de Rotinas na hora (F1.4 ligada na
// F1.3 pela integração), em vez de esperar a próxima verificação dos avisos.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { onRemindersChanged } from '../lib/reminders'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, MiraAction, Thread } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { ChatThread } from './ChatThread'

const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }

function reminderAction(id: string, overrides: Partial<MiraAction> = {}): MiraAction {
  return {
    id,
    type: 'create_reminder',
    level: 'N3',
    status: 'executed',
    payload: { title: 'pagar o freelancer', dueAt: '2027-03-05T09:00', repeat: 'none' },
    receipt: 'Lembrete marcado: pagar o freelancer · sex., 5 mar, 9h',
    error: null,
    result: { reminderId: 'r1' },
    canUndo: true,
    threadId: 'abc',
    messageId: 'm1',
    createdAt: '2026-11-09T12:00:00+00:00',
    decidedAt: null,
    executedAt: '2026-11-09T12:00:01+00:00',
    undoneAt: null,
    ...overrides,
  }
}

const user = (id: string, text: string): ChatMessage => ({ id, role: 'user', text, proposal: null })
const mira = (id: string, text: string, actions: MiraAction[]): ChatMessage => ({
  id,
  role: 'assistant',
  text,
  proposal: null,
  actions,
})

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

let stop: () => void = () => {}

beforeEach(() => localStorage.clear())
afterEach(() => {
  stop()
  vi.unstubAllGlobals()
})

describe('lembretes da conversa e a lista de Rotinas', () => {
  it('o recibo novo de um lembrete avisa a lista uma vez; desfazer avisa de novo', async () => {
    const action = reminderAction('act-lembrete-1')
    const current: Thread = {
      id: 'abc',
      title: 'Conversa',
      messages: [user('u1', 'Me lembre de pagar o freelancer'), mira('m1', 'Entendi.', [action])],
    }
    mockApi({
      ...workspaceRoutes(makeMe()),
      'GET /api/notices': notices,
      'GET /api/threads/abc': { body: current },
      [`POST /api/mira/actions/${action.id}/undo`]: {
        body: { action: { ...action, status: 'undone', canUndo: false, undoneAt: '2026-11-09T12:05:00+00:00' } },
      },
    })
    const changed = vi.fn()
    stop = onRemindersChanged(changed)
    renderChat()

    expect(await screen.findByText('Lembrete marcado: pagar o freelancer · sex., 5 mar, 9h')).toBeInTheDocument()
    await waitFor(() => expect(changed).toHaveBeenCalledTimes(1))

    const log = screen.getByRole('log', { name: 'Conversa com a Luvela' })
    await userEvent.click(within(log).getByRole('button', { name: 'Desfazer' }))

    expect(await screen.findByText('Lembrete desfeito: pagar o freelancer')).toBeInTheDocument()
    expect(changed).toHaveBeenCalledTimes(2)
  })
})
