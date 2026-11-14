// Se a parte do painel não chegar (sem internet, ou uma versão nova entrou no ar), o painel explica e deixa fechar,
// sem derrubar a tela que está aberta atrás dele.
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { StoreProvider } from '../lib/store'
import { mockApi } from '../test/api'
import { workspaceRoutes } from '../test/fixtures'
import { HINT_KEY } from './AssistantLauncher'

vi.mock('./AssistantPanel', () => {
  throw new Error('Failed to fetch dynamically imported module')
})

beforeEach(() => {
  localStorage.clear()
  localStorage.setItem(HINT_KEY, '1')
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('o painel que não chegou', () => {
  it('diz o que houve, oferece atualizar e fecha sem levar a tela junto', async () => {
    mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } },
    })
    // O erro de propósito do teste aparece no console do React; aqui ele não interessa.
    vi.spyOn(console, 'error').mockImplementation(() => {})
    render(
      <StoreProvider>
        <MemoryRouter initialEntries={['/conexoes']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <AppRoutes />
        </MemoryRouter>
      </StoreProvider>,
    )

    await userEvent.click(await screen.findByRole('button', { name: /^Falar com a Luvela/ }))

    const message = await screen.findByText('Não consegui abrir a Luvela aqui agora.')
    expect(message.closest('[role=alert]')).not.toBeNull()
    expect(screen.getByRole('button', { name: 'Atualizar' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: 'Conexões' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Fechar' }))

    await waitFor(() => expect(screen.queryByText('Não consegui abrir a Luvela aqui agora.')).not.toBeInTheDocument())
    expect(await screen.findByRole('button', { name: /^Falar com a Luvela/ })).toBeInTheDocument()
    vi.restoreAllMocks()
  })
})
