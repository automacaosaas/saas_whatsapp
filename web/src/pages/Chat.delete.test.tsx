// "Apagar conversa" (rodada de segurança da IA, achado A5): pergunta antes, diz o que fica (o Cérebro e os lembretes),
// apaga no servidor e volta para o Início. Uma conversa nova (ainda sem id) não tem o botão.
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../lib/api'
import type { Me, Thread } from '../lib/types'
import { makeMe } from '../test/fixtures'
import { Chat } from './Chat'

const store = vi.hoisted(() => ({
  me: null as Me | null,
  threads: {} as Record<string, Thread>,
  threadList: [] as { id: string; title: string }[],
  connectors: [] as { id: string; connected: boolean }[],
  loadThread: vi.fn(),
  createThread: vi.fn(),
  sendMessage: vi.fn(),
  decide: vi.fn(),
  deleteThread: vi.fn(),
}))
vi.mock('../lib/store', () => ({ useStore: () => store }))

function renderChat(path = '/chat/abc') {
  return render(
    <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Routes>
        <Route path="/chat/:id" element={<Chat />} />
        <Route path="/" element={<h1>Início</h1>} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  store.me = makeMe({ agentMode: 'demo' })
  store.threads = { abc: { id: 'abc', title: 'Conversa sobre o Pix', messages: [{ id: 'm1', role: 'assistant', text: 'Oi!', proposal: null }] } }
  store.threadList = [{ id: 'abc', title: 'Conversa sobre o Pix' }]
  store.loadThread.mockImplementation(() => new Promise(() => {}))
  store.deleteThread.mockReset()
})

describe('Apagar conversa', () => {
  it('pergunta antes, diz o que continua e, confirmado, apaga e volta para o Início', async () => {
    store.deleteThread.mockResolvedValue(undefined)
    renderChat()

    await userEvent.click(await screen.findByRole('button', { name: 'Apagar conversa' }))
    const ask = await screen.findByRole('alertdialog', { name: 'Apagar esta conversa?' })
    expect(ask).toHaveTextContent('As mensagens saem de vez')
    expect(ask).toHaveTextContent('O que eu anotei no Cérebro e os lembretes continuam lá')
    expect(store.deleteThread).not.toHaveBeenCalled()

    await userEvent.click(screen.getAllByRole('button', { name: 'Apagar conversa' }).at(-1)!)
    await waitFor(() => expect(store.deleteThread).toHaveBeenCalledWith('abc'))
    expect(await screen.findByRole('heading', { name: 'Início' })).toBeInTheDocument()
  })

  it('se não der certo, avisa e continua na conversa', async () => {
    store.deleteThread.mockRejectedValue(new ApiError(404, 'Não achei essa conversa.'))
    renderChat()

    await userEvent.click(await screen.findByRole('button', { name: 'Apagar conversa' }))
    await screen.findByRole('alertdialog', { name: 'Apagar esta conversa?' })
    await userEvent.click(screen.getAllByRole('button', { name: 'Apagar conversa' }).at(-1)!)
    expect(await screen.findByText('Não achei essa conversa.')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Início' })).not.toBeInTheDocument()
  })

  it('uma conversa nova, que ainda não existe no servidor, não tem o botão', () => {
    renderChat('/chat/novo')
    expect(screen.queryByRole('button', { name: 'Apagar conversa' })).not.toBeInTheDocument()
  })
})
