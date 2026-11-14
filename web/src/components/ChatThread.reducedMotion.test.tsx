// Para quem pede menos movimento no aparelho, a conversa pula para o fim, sem rolar animada (W10). Arquivo próprio: o
// motion lê a preferência uma vez por arquivo de teste, e aqui ela vale desde o começo.
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import type { Thread } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { ChatThread } from './ChatThread'

const conversation: Thread = {
  id: 'abc',
  title: 'Conversa',
  messages: [
    { id: 'u1', role: 'user', text: 'Oi', proposal: null },
    { id: 'm1', role: 'assistant', text: 'Oi! Em que posso ajudar?', proposal: null },
  ],
}

beforeAll(() => {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({
      matches: query.includes('prefers-reduced-motion'),
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
      addListener: () => {},
      removeListener: () => {},
    })),
  )
})

afterAll(() => vi.unstubAllGlobals())

describe('menos movimento', () => {
  it('abrir a conversa leva ao fim sem animar a rolagem', async () => {
    const scroll = vi.spyOn(Element.prototype, 'scrollIntoView')
    mockApi({
      ...workspaceRoutes(makeMe()),
      'GET /api/notices': { body: { brief: 'Tudo certo!', checkedAt: new Date().toISOString(), notices: [] } },
      'GET /api/threads/abc': { body: conversation },
    })
    render(
      <StoreProvider>
        <MemoryRouter initialEntries={['/chat/abc']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <Routes>
            <Route path="*" element={<ChatThread threadId="abc" />} />
          </Routes>
        </MemoryRouter>
      </StoreProvider>,
    )

    expect(await within(screen.getByRole('log', { name: 'Conversa com a Luvela' })).findByText('Oi! Em que posso ajudar?')).toBeInTheDocument()
    expect(scroll).toHaveBeenCalled()
    for (const [options] of scroll.mock.calls) expect(options).toEqual({ behavior: 'auto' })
  })
})
