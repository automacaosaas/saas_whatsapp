// Os cartões da Luvela depois da revisão da Fase 1, com a loja de verdade e o servidor de mentira: o foco não cai no
// começo da página quando o botão tocado some (W8), e o "Sim, acertou" de uma conversa atualiza o tipo de negócio em
// quem mostra o perfil da empresa, sem esperar a tela abrir de novo (K5).
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useCompanyProfile } from '../lib/company'
import { StoreProvider, useStore } from '../lib/store'
import type { ChatMessage, CompanyProfile, MiraAction, Thread } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { ChatThread } from './ChatThread'

const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }

let seq = 0
function makeAction(overrides: Partial<MiraAction> = {}): MiraAction {
  seq += 1
  return {
    id: `fix-${seq}`,
    type: 'confirm_segment',
    level: 'N2',
    status: 'pending',
    payload: { segment: 'beleza', basis: 'site', question: 'Pelo seu site, vocês são um salão. Acertei?' },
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
    ...overrides,
  }
}

const user = (id: string, text: string): ChatMessage => ({ id, role: 'user', text, proposal: null })
const mira = (id: string, text: string, actions: MiraAction[]): ChatMessage => ({ id, role: 'assistant', text, proposal: null, actions })
const thread = (...messages: ChatMessage[]): Thread => ({ id: 'abc', title: 'Conversa', messages })

function profile(segment: CompanyProfile['segment'], segmentLabel: string | null): CompanyProfile {
  return {
    segment,
    segmentLabel,
    guess: null,
    segments: [],
    firstSteps: { segment: segment ?? 'generico', segmentLabel: segmentLabel ?? '', done: 0, total: 3, steps: [] },
  }
}

/** Quem mostra o tipo de negócio na mesma tela da conversa (o "Tipo de negócio" do Cérebro, com o painel aberto). */
function SegmentLabel() {
  const { me } = useStore()
  const { profile: current } = useCompanyProfile('fixo', me?.user.email)
  return <p data-testid="segment">{current?.segmentLabel ?? 'Ainda não escolhido'}</p>
}

function renderChat(withLabel = false) {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/chat/abc']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route
            path="*"
            element={
              <>
                {withLabel && <SegmentLabel />}
                <ChatThread threadId="abc" />
              </>
            }
          />
        </Routes>
      </MemoryRouter>
    </StoreProvider>,
  )
}

function serve(current: Thread, extra: Record<string, Reply | ((body: unknown) => Reply)> = {}) {
  return mockApi({ ...workspaceRoutes(makeMe()), 'GET /api/notices': notices, 'GET /api/threads/abc': { body: current }, ...extra })
}

beforeEach(() => localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe('o foco depois do toque (W8)', () => {
  it('depois do motivo de um toque, o foco vai para o "Obrigada", não para o <body>', async () => {
    const action = makeAction()
    serve(thread(user('u1', 'Leia meu site'), mira('m1', 'Li o site.', [action])), {
      [`POST /api/mira/actions/${action.id}/decision`]: {
        body: { action: { ...action, status: 'dismissed', decidedAt: '2026-11-09T12:01:00+00:00' } },
      },
    })
    renderChat()

    await userEvent.click(await screen.findByRole('button', { name: 'Agora não' }))
    const reasons = await screen.findByRole('group', { name: 'Quer me dizer por quê?' })
    within(reasons).getByRole('button', { name: 'Está errado' }).focus()
    await userEvent.keyboard('{Enter}')

    const thanks = await screen.findByText('Obrigada, anotei o motivo.')
    await waitFor(() => expect(thanks).toHaveFocus())
  })

  it('depois do "Quero quando ficar pronto", o foco vai para o "Anotei que você quer isso"', async () => {
    const action = makeAction({
      type: 'show_requirements',
      level: 'N0',
      status: 'executed',
      payload: { job: 'charge_customers', goal: 'cobrar meus clientes' },
      receipt: 'Para cobrar seus clientes, faltam os pagamentos.',
      result: {
        job: 'charge_customers',
        goal: 'cobrar meus clientes',
        known: true,
        ready: false,
        summary: null,
        items: [{ id: 'connector:payments', label: 'Pagamentos', status: 'soon', detail: 'em breve', href: null }],
      },
      executedAt: '2026-11-09T12:00:01+00:00',
    })
    serve(thread(user('u1', 'O que falta?'), mira('m1', 'Fiz a conta:', [action])), {
      [`POST /api/mira/actions/${action.id}/interest`]: { body: { action: { ...action, result: { ...action.result, interested: true } } } },
    })
    renderChat()

    const want = await screen.findByRole('button', { name: 'Quero quando ficar pronto' })
    want.focus()
    await userEvent.keyboard('{Enter}')

    const noted = await screen.findByText(/Anotei que você quer isso/)
    await waitFor(() => expect(noted).toHaveFocus())
  })
})

describe('"Sim, acertou" numa conversa (K5)', () => {
  it('o tipo de negócio mostrado em outra parte da tela muda na hora', async () => {
    const action = makeAction()
    let segment: CompanyProfile = profile(null, null)
    serve(thread(user('u1', 'Leia meu site'), mira('m1', 'Li o site.', [action])), {
      'GET /api/company': () => ({ body: segment }),
      [`POST /api/mira/actions/${action.id}/decision`]: () => {
        segment = profile('beleza', 'Beleza')
        return {
          body: {
            action: {
              ...action,
              status: 'executed',
              receipt: 'Ramo confirmado: Beleza',
              decidedAt: '2026-11-09T12:01:00+00:00',
              executedAt: '2026-11-09T12:01:00+00:00',
            },
          },
        }
      },
    })
    renderChat(true)
    await waitFor(() => expect(screen.getByTestId('segment')).toHaveTextContent('Ainda não escolhido'))

    await userEvent.click(await screen.findByRole('button', { name: 'Sim, acertou' }))

    expect(await screen.findByText('Ramo confirmado: Beleza')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByTestId('segment')).toHaveTextContent('Beleza'))
  })
})
