// As ações tipadas da Luvela dentro da conversa (F1.3), com a loja de verdade e o servidor de mentira: o recibo de uma
// linha com Desfazer e Corrigir, o cartão de aprovação com a linha do que está em jogo e o motivo do "Agora não", o
// cartão "o que falta", o botão de abrir uma tela, as respostas rápidas, o "útil / não ajudou" e a leitura do site.
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactElement } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, MiraAction, Proposal, Thread } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { ChatThread } from './ChatThread'

const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }

let seq = 0
function makeAction(overrides: Partial<MiraAction> = {}): MiraAction {
  seq += 1
  return {
    id: `act-${seq}`,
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
const mira = (id: string, text: string, extra: Partial<ChatMessage> = {}): ChatMessage => ({
  id,
  role: 'assistant',
  text,
  proposal: null,
  ...extra,
})
const thread = (...messages: ChatMessage[]): Thread => ({ id: 'abc', title: 'Conversa', messages })

function renderChat(ui: ReactElement = <ChatThread threadId="abc" />) {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/chat/abc']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="/conexoes" element={<h1>Conexões</h1>} />
          <Route path="/planos" element={<h1>Planos</h1>} />
          <Route path="*" element={ui} />
        </Routes>
      </MemoryRouter>
    </StoreProvider>,
  )
}

function serve(current: Thread, extra: Record<string, Reply | ((body: unknown) => Reply)> = {}) {
  return mockApi({ ...workspaceRoutes(makeMe()), 'GET /api/notices': notices, 'GET /api/threads/abc': { body: current }, ...extra })
}

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('recibo de uma linha', () => {
  it('lembrete: o recibo diz o que foi marcado e "Desfazer" desfaz, com o foco no que ficou', async () => {
    const action = makeAction()
    const server = serve(thread(user('u1', 'Me lembre de pagar o freelancer sexta'), mira('m1', 'Entendi.', { actions: [action] })), {
      [`POST /api/mira/actions/${action.id}/undo`]: {
        body: { action: { ...action, status: 'undone', canUndo: false, undoneAt: '2026-11-09T12:05:00+00:00' } },
      },
    })
    renderChat()

    expect(await screen.findByText('Lembrete marcado: pagar o freelancer · sex., 5 mar, 9h')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Corrigir' })).not.toBeInTheDocument() // lembrete não tem Corrigir
    const undo = screen.getByRole('button', { name: 'Desfazer' })
    expect(undo).toHaveClass('min-h-11')
    await userEvent.click(undo)

    const undone = await screen.findByText('Lembrete desfeito: pagar o freelancer')
    expect(undone.closest('[data-anchor]')).toHaveFocus()
    expect(screen.queryByRole('button', { name: 'Desfazer' })).not.toBeInTheDocument()
    expect(server.called('POST', `/api/mira/actions/${action.id}/undo`)).toHaveLength(1)
  })

  it('anotação: "Corrigir" abre o campo ali mesmo, salva e o Cérebro da tela é buscado de novo', async () => {
    const action = makeAction({
      type: 'remember_fact',
      payload: { layer: 'identity', key: 'hours.sat', text: 'Sábado, 9h às 13h' },
      receipt: 'Anotei no Cérebro: Sábado, 9h às 13h',
      result: { factId: 7, layer: 'identity', outcome: 'confirmed' },
    })
    const corrected = { ...action, receipt: 'Corrigi no Cérebro: Sábado, 9h às 14h', payload: { ...action.payload, text: 'Sábado, 9h às 14h' } }
    const server = serve(thread(user('u1', 'Sábado agora é das 9h às 13h'), mira('m1', 'Entendi.', { actions: [action] })), {
      [`POST /api/mira/actions/${action.id}/correct`]: { body: { action: corrected } },
    })
    renderChat()

    await userEvent.click(await screen.findByRole('button', { name: 'Corrigir' }))
    const field = screen.getByRole('textbox', { name: 'Como fica certo?' })
    expect(field).toHaveValue('Sábado, 9h às 13h')
    expect(field).toHaveFocus()
    await userEvent.clear(field)
    await userEvent.type(field, 'Sábado, 9h às 14h{Enter}')

    expect(await screen.findByText('Corrigi no Cérebro: Sábado, 9h às 14h')).toBeInTheDocument()
    expect(server.called('POST', `/api/mira/actions/${action.id}/correct`).map((c) => c.body)).toEqual([{ text: 'Sábado, 9h às 14h' }])
    // Uma vez ao ver a anotação e outra depois de corrigir.
    await waitFor(() => expect(server.called('GET', '/api/brain').length).toBeGreaterThanOrEqual(3))
  })

  it('o que não deu fica dito, sem botões', async () => {
    const failed = makeAction({ status: 'failed', receipt: null, error: 'Essa data já passou. Me diz outra?', canUndo: false, executedAt: null })
    serve(thread(user('u1', 'Me lembre ontem'), mira('m1', 'Entendi.', { actions: [failed] })))
    renderChat()
    expect(await screen.findByText('Essa data já passou. Me diz outra?')).toBeInTheDocument()
    expect(screen.getByText('Não deu:')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Desfazer' })).not.toBeInTheDocument()
  })

  it('abrir uma tela é um botão para ela', async () => {
    const open = makeAction({ type: 'open_screen', level: 'N0', payload: { screen: 'conexoes' }, receipt: 'Abrir Conexões', result: { screen: 'conexoes', path: '/conexoes', title: 'Conexões' }, canUndo: false })
    serve(thread(user('u1', 'Onde conecto?'), mira('m1', 'Aqui:', { actions: [open] })))
    renderChat()
    await userEvent.click(await screen.findByRole('link', { name: 'Abrir Conexões' }))
    expect(await screen.findByRole('heading', { name: 'Conexões' })).toBeInTheDocument()
  })
})

describe('cartão de aprovação', () => {
  const card = () =>
    makeAction({
      type: 'confirm_segment',
      level: 'N2',
      status: 'pending',
      payload: { segment: 'beleza', basis: 'site', question: 'Pelo seu site, vocês são um salão, barbearia ou estética. Acertei?' },
      receipt: null,
      result: null,
      canUndo: false,
      executedAt: null,
    })

  it('diz o que está em jogo; "Sim, acertou" aprova e vira o recibo', async () => {
    const action = card()
    const server = serve(thread(user('u1', 'Leia meu site'), mira('m1', 'Li o site.', { actions: [action] })), {
      [`POST /api/mira/actions/${action.id}/decision`]: {
        body: { action: { ...action, status: 'executed', receipt: 'Ramo confirmado: Beleza', decidedAt: '2026-11-09T12:01:00+00:00', executedAt: '2026-11-09T12:01:00+00:00' } },
      },
    })
    renderChat()

    expect(await screen.findByText('Pelo seu site, vocês são um salão, barbearia ou estética. Acertei?')).toBeInTheDocument()
    expect(screen.getByText('Isso muda as perguntas e as sugestões que eu faço para a sua empresa.')).toBeInTheDocument()
    const yes = screen.getByRole('button', { name: 'Sim, acertou' })
    expect(yes).toHaveClass('min-h-11')
    expect(screen.getByRole('button', { name: 'Agora não' })).toHaveClass('min-h-11')
    await userEvent.click(yes)

    expect(await screen.findByText('Ramo confirmado: Beleza')).toBeInTheDocument()
    expect(server.called('POST', `/api/mira/actions/${action.id}/decision`).map((c) => c.body)).toEqual([{ decision: 'accept' }])
  })

  it('"Agora não" descarta na hora e o motivo de um toque é opcional, uma vez', async () => {
    const action = card()
    const dismissed = { ...action, status: 'dismissed' as const, decidedAt: '2026-11-09T12:01:00+00:00' }
    const server = serve(thread(user('u1', 'Leia meu site'), mira('m1', 'Li o site.', { actions: [action] })), {
      [`POST /api/mira/actions/${action.id}/decision`]: { body: { action: dismissed } },
    })
    renderChat()

    await userEvent.click(await screen.findByRole('button', { name: 'Agora não' }))
    expect(await screen.findByText('Descartado')).toBeInTheDocument()
    const reasons = screen.getByRole('group', { name: 'Quer me dizer por quê?' })
    await userEvent.click(within(reasons).getByRole('button', { name: 'Está errado' }))

    expect(await screen.findByText('Obrigada, anotei o motivo.')).toBeInTheDocument()
    expect(server.called('POST', `/api/mira/actions/${action.id}/decision`).map((c) => c.body)).toEqual([
      { decision: 'dismiss' },
      { decision: 'dismiss', reason: 'wrong' },
    ])
  })

  it('um cartão descartado antes (ao abrir a conversa) não pergunta o motivo', async () => {
    const old = makeAction({ type: 'confirm_segment', level: 'N2', status: 'dismissed', payload: { segment: 'beleza', question: 'Acertei?' }, receipt: null, canUndo: false })
    serve(thread(user('u1', 'Oi'), mira('m1', 'Oi!', { actions: [old] })))
    renderChat()
    expect(await screen.findByText('Descartado')).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: 'Quer me dizer por quê?' })).not.toBeInTheDocument()
  })
})

describe('o que falta', () => {
  it('mostra cada peça com o estado, leva ao plano e anota o "quero quando ficar pronto"', async () => {
    const action = makeAction({
      type: 'show_requirements',
      level: 'N0',
      payload: { job: 'charge_customers', goal: 'cobrar meus clientes todo dia 5' },
      receipt: 'Para cobrar seus clientes, falta o plano Pro.',
      canUndo: false,
      result: {
        job: 'charge_customers',
        goal: 'cobrar meus clientes todo dia 5',
        known: true,
        ready: false,
        summary: 'Para cobrar seus clientes, falta o plano Pro. Pagamentos e WhatsApp Business chegam em breve.',
        items: [
          { id: 'plan:pro', label: 'Plano Pro', status: 'plan', detail: 'você está no Grátis', href: '/planos?plano=pro' },
          { id: 'connector:payments', label: 'Pagamentos', status: 'soon', detail: 'em breve', href: null },
          { id: 'site', label: 'Seu site', status: 'ok', detail: null, href: null },
        ],
      },
    })
    const server = serve(thread(user('u1', 'O que falta?'), mira('m1', 'Fiz a conta do que falta:', { actions: [action] })), {
      [`POST /api/mira/actions/${action.id}/interest`]: { body: { action: { ...action, result: { ...action.result, interested: true } } } },
    })
    renderChat()

    const card = await screen.findByRole('region', { name: 'Para cobrar meus clientes todo dia 5' })
    const rows = within(card).getAllByRole('listitem')
    expect(rows.map((row) => row.textContent)).toEqual([
      expect.stringContaining('Plano Pro'),
      expect.stringContaining('Em breve'),
      expect.stringContaining('Pronto'),
    ])
    expect(within(card).getByRole('link', { name: 'Ver planos: Plano Pro' })).toHaveAttribute('href', '/planos?plano=pro')
    expect(within(card).getByText(/Pagamentos e WhatsApp Business chegam em breve/)).toBeInTheDocument()
    await userEvent.click(within(card).getByRole('button', { name: 'Quero quando ficar pronto' }))

    expect(await within(card).findByText(/Anotei que você quer isso/)).toBeInTheDocument()
    expect(server.called('POST', `/api/mira/actions/${action.id}/interest`)).toHaveLength(1)
  })
})

describe('respostas rápidas e útil / não ajudou', () => {
  it('as respostas rápidas aparecem só na última resposta e tocar manda o texto', async () => {
    const asked = thread(
      user('u1', 'Oi'),
      mira('m1', 'Oi!', { suggestions: ['Antiga'] }),
      user('u2', 'Me lembre de renovar o alvará'),
      mira('m2', 'Para quando eu marco?', { suggestions: ['Amanhã, 9h', 'Sexta, 9h'] }),
    )
    const server = serve(asked, {
      'POST /api/threads/abc/messages': {
        body: { ...asked, messages: [...asked.messages, user('u3', 'Sexta, 9h'), mira('m3', 'Entendi.')] },
      },
    })
    renderChat()

    const replies = await screen.findByRole('group', { name: 'Respostas rápidas' })
    expect(within(replies).getAllByRole('button').map((b) => b.textContent)).toEqual(['Amanhã, 9h', 'Sexta, 9h'])
    expect(screen.queryByRole('button', { name: 'Antiga' })).not.toBeInTheDocument()
    await userEvent.click(within(replies).getByRole('button', { name: 'Sexta, 9h' }))

    expect(await screen.findByText('Entendi.')).toBeInTheDocument()
    expect(server.called('POST', '/api/threads/abc/messages').map((c) => c.body)).toEqual([{ text: 'Sexta, 9h' }])
    expect(screen.queryByRole('group', { name: 'Respostas rápidas' })).not.toBeInTheDocument()
  })

  it('"útil / não ajudou": o toque fica marcado, vai ao servidor e volta atrás se não salvou', async () => {
    let fail = false
    const server = serve(thread(user('u1', 'Oi'), mira('m1', 'Oi! Em que posso ajudar?', { feedback: null })), {
      'POST /api/threads/abc/messages/m1/feedback': (body) =>
        fail ? { status: 500, body: { detail: 'erro' } } : { body: { feedback: (body as { value: string }).value } },
    })
    renderChat()

    const useful = await screen.findByRole('button', { name: 'Útil' })
    const notUseful = screen.getByRole('button', { name: 'Não ajudou' })
    expect(useful).toHaveAttribute('aria-pressed', 'false')
    expect(useful).toHaveClass('h-11', 'w-11')
    await userEvent.click(useful)
    expect(useful).toHaveAttribute('aria-pressed', 'true')
    expect(await screen.findByText('Que bom!')).toBeInTheDocument()

    fail = true
    await userEvent.click(notUseful)
    expect(await screen.findByText('Não consegui guardar agora.')).toBeInTheDocument()
    expect(useful).toHaveAttribute('aria-pressed', 'true')
    expect(notUseful).toHaveAttribute('aria-pressed', 'false')
    expect(server.called('POST', '/api/threads/abc/messages/m1/feedback').map((c) => c.body)).toEqual([
      { value: 'useful' },
      { value: 'not_useful' },
    ])
  })

  it('sem nada para tocar, a resposta não mostra respostas rápidas', async () => {
    serve(thread(user('u1', 'Oi'), mira('m1', 'Oi!')))
    renderChat()
    expect(await screen.findByText('Oi!')).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: 'Respostas rápidas' })).not.toBeInTheDocument()
  })
})

describe('proposta do site sendo lida', () => {
  const brain = (status: Proposal['status']): Proposal => ({
    kind: 'brain',
    title: 'Montar o cérebro a partir do site',
    steps: ['Ler as páginas'],
    description: null,
    schedule: null,
    channel: null,
    connectorId: null,
    url: 'https://sorriso.com.br',
    status,
    readingSince: status === 'reading' ? new Date().toISOString() : null,
  })

  it('recarregar no meio da leitura mostra a Luvela lendo (sem recibo nem botões) até a leitura acabar', async () => {
    let status: Proposal['status'] = 'reading'
    mockApi({
      ...workspaceRoutes(makeMe({ agentMode: 'ai' })),
      'GET /api/notices': notices,
      'GET /api/threads/abc': () => ({ body: thread(user('u1', 'Leia sorriso.com.br'), mira('m1', 'Posso ler?', { proposal: brain(status) })) }),
    })
    renderChat()

    expect(await screen.findByText('Lendo seu site…')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Pode fazer' })).not.toBeInTheDocument()
    expect(screen.queryByText('Site adicionado ao Cérebro')).not.toBeInTheDocument()

    status = 'accepted'
    expect(await screen.findByText('Site adicionado ao Cérebro', {}, { timeout: 6000 })).toBeInTheDocument()
  }, 10000)

  it('"Agora não" numa proposta também pergunta o motivo, uma vez', async () => {
    const connect: Proposal = { ...brain('pending'), kind: 'connect', title: 'Conectar WhatsApp', url: null, connectorId: null }
    const server = serve(thread(user('u1', 'Quero cobrar'), mira('m1', 'Preciso do WhatsApp.', { proposal: connect })), {
      'POST /api/threads/abc/messages/m1/decision': (body) => {
        const { reason } = body as { reason?: string }
        return { body: { message: mira('m1', 'Preciso do WhatsApp.', { proposal: { ...connect, status: 'dismissed' } }), note: reason ? null : null } }
      },
    })
    renderChat()

    await userEvent.click(await screen.findByRole('button', { name: 'Agora não' }))
    const reasons = await screen.findByRole('group', { name: 'Quer me dizer por quê?' })
    await act(async () => {
      await userEvent.click(within(reasons).getByRole('button', { name: 'Não preciso' }))
    })
    expect(await screen.findByText('Obrigada, anotei o motivo.')).toBeInTheDocument()
    expect(server.called('POST', '/api/threads/abc/messages/m1/decision').map((c) => c.body)).toEqual([
      { decision: 'dismiss' },
      { decision: 'dismiss', reason: 'not_needed' },
    ])
  })
})
