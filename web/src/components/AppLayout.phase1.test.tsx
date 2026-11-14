// O que a integração da Fase 1 montou na moldura do app: a folha das notas fiscais atende o "+" de qualquer tela, a
// folha de avisos (aberta pela pílula "De olho" fora do Início) mostra o resumo da Luvela, e o número da pílula segue a
// mesma lista dos avisos. A loja é a de verdade; o servidor, de mentira.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { openDocumentUpload } from '../lib/events'
import { StoreProvider } from '../lib/store'
import type { Notice } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe, makeNotice, workspaceRoutes } from '../test/fixtures'
import { HINT_KEY } from './AssistantLauncher'

const SLOW = { timeout: 8000 }

function routes(notices: Notice[] = [], brief = 'Tudo certo por aqui!') {
  return {
    ...workspaceRoutes(makeMe({ plan: 'free' })),
    'GET /api/notices': { body: { brief, checkedAt: new Date().toISOString(), notices } },
  }
}

function renderApp(path: string) {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AppRoutes />
      </MemoryRouter>
    </StoreProvider>,
  )
}

function phone() {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({ matches: false, media: query, addEventListener: () => {}, removeEventListener: () => {} })),
  )
}

beforeEach(() => {
  localStorage.clear()
  localStorage.setItem(HINT_KEY, '1')
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('as notas fiscais na moldura do app', () => {
  it('"Enviar nota ou recibo" sempre encontra quem atenda; no Grátis, a folha explica o plano', async () => {
    mockApi(routes())
    renderApp('/rotinas')
    await screen.findByRole('heading', { level: 1, name: 'Rotinas' }, SLOW)

    let answered = false
    await waitFor(() => {
      answered = openDocumentUpload()
      expect(answered).toBe(true)
    })

    const sheet = await screen.findByRole('dialog', { name: 'Notas fiscais' }, SLOW)
    expect(within(sheet).getByText('Ler notas fiscais faz parte do plano Pro.', { exact: false })).toBeInTheDocument()
  })
})

describe('a folha de avisos fora do Início', () => {
  it('mostra o resumo da Luvela junto dos avisos', async () => {
    phone()
    const notice = makeNotice()
    mockApi(routes([notice], 'Separei 1 aviso para você. O mais importante: falta conectar o WhatsApp.'))
    renderApp('/rotinas')

    const appBar = () => document.querySelector('main > header')
    await waitFor(() => expect(appBar()).not.toBeNull(), SLOW)
    await userEvent.click(
      await within(appBar() as HTMLElement).findByRole('button', { name: /^De olho, .*1 aviso\. Ver avisos$/ }, SLOW),
    )

    const sheet = await screen.findByRole('dialog', { name: 'Avisos' })
    expect(within(sheet).getByText('Separei 1 aviso para você. O mais importante: falta conectar o WhatsApp.')).toBeInTheDocument()
    expect(within(sheet).getByText(notice.title)).toBeInTheDocument()
  })
})
