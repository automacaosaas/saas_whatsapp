// A resposta que a Luvela preparou para um cliente no WhatsApp (o laço do atendimento): o cartão mostra a pergunta, o
// texto exato que vai sair, o que o cliente escreveu e por onde sai; só o "Enviar" manda, e o recibo é o do servidor.
import { render, screen, within } from '@testing-library/react'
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
const DRAFT = 'Sou a Luvela, assistente virtual (uma IA) da Clínica Sorriso.\n\nOi! Abrimos às 9h.'

// O cartão lembra a última resposta do servidor por id enquanto o app está aberto: cada teste usa um id novo.
let seq = 0
function replyCard(overrides: Partial<MiraAction> = {}): MiraAction {
  seq += 1
  return {
    id: `act-wa-${seq}`,
    type: 'whatsapp_reply',
    level: 'N2',
    status: 'pending',
    payload: {
      conversationId: 7,
      customerMessageId: 11,
      customerLabel: 'Maria (final 1234)',
      customerText: 'Que horas vocês abrem?',
      text: DRAFT,
      channel: 'whatsapp',
      mode: 'test',
      windowClosesAt: '2026-11-14T12:00:00+00:00',
    },
    receipt: null,
    error: null,
    result: null,
    canUndo: false,
    threadId: 'abc',
    messageId: 'm1',
    createdAt: '2026-11-13T12:00:00+00:00',
    decidedAt: null,
    executedAt: null,
    undoneAt: null,
    ...overrides,
  }
}

const intro = (actions: MiraAction[]): ChatMessage => ({
  id: 'm1',
  role: 'assistant',
  text: 'Um cliente (cliente final 1234) escreveu no WhatsApp. Preparei uma resposta: confira antes de enviar.',
  proposal: null,
  actions,
})
const thread = (actions: MiraAction[]): Thread => ({ id: 'abc', title: 'WhatsApp · cliente final 1234', messages: [intro(actions)] })

function serve(current: Thread, extra: Record<string, Reply | ((body: unknown) => Reply | Promise<Reply>)> = {}) {
  return mockApi({ ...workspaceRoutes(makeMe()), 'GET /api/notices': notices, 'GET /api/threads/abc': { body: current }, ...extra })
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

// O campo de escrever também tem um botão "Enviar": os botões do cartão são procurados dentro da conversa.
const log = () => within(screen.getByRole('log', { name: 'Conversa com a Luvela' }))

beforeEach(() => localStorage.clear())
afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('resposta no WhatsApp', () => {
  it('o cartão mostra a pergunta, o texto exato, o que o cliente escreveu e o número de teste', async () => {
    serve(thread([replyCard()]))
    renderChat()

    expect(await screen.findByText('Enviar esta resposta para Maria (final 1234)?')).toBeInTheDocument()
    const detail = screen.getByText((_, node) => node?.tagName === 'Q' && node.textContent === DRAFT)
    expect(detail).toBeInTheDocument()
    expect(
      screen.getByText('Maria (final 1234) escreveu: “Que horas vocês abrem?”. Sai pelo número de teste do WhatsApp.'),
    ).toBeInTheDocument()
    const send = log().getByRole('button', { name: 'Enviar' })
    expect(send).toHaveClass('min-h-11')
    expect(log().getByRole('button', { name: 'Agora não' })).toHaveClass('min-h-11')
  })

  it('no número da empresa, a linha diz que sai pelo WhatsApp da empresa', async () => {
    serve(thread([replyCard({ payload: { ...replyCard().payload, mode: 'live' } })]))
    renderChat()
    expect(
      await screen.findByText('Maria (final 1234) escreveu: “Que horas vocês abrem?”. Sai pelo WhatsApp da empresa.'),
    ).toBeInTheDocument()
  })

  it('no modo simulado, o cartão não promete que sai pelo número de teste', async () => {
    serve(thread([replyCard({ payload: { ...replyCard().payload, simulated: true } })]))
    renderChat()
    expect(
      await screen.findByText(
        'Maria (final 1234) escreveu: “Que horas vocês abrem?”. Modo simulado: ao enviar, nada sai de verdade.',
      ),
    ).toBeInTheDocument()
    expect(screen.queryByText(/Sai pelo número de teste/)).not.toBeInTheDocument()
    expect(log().getByRole('button', { name: 'Enviar' })).toBeInTheDocument()
  })

  it('com "simulated" falso, a linha continua dizendo por onde sai', async () => {
    serve(thread([replyCard({ payload: { ...replyCard().payload, simulated: false } })]))
    renderChat()
    expect(
      await screen.findByText('Maria (final 1234) escreveu: “Que horas vocês abrem?”. Sai pelo número de teste do WhatsApp.'),
    ).toBeInTheDocument()
  })

  it('o rascunho mantém as quebras de linha: o dono aprova o mesmo desenho que o cliente recebe', async () => {
    serve(thread([replyCard()]))
    renderChat()
    await screen.findByText('Enviar esta resposta para Maria (final 1234)?')
    const quote = screen.getByText((_, node) => node?.tagName === 'Q' && node.textContent === DRAFT)
    expect(quote.parentElement).toHaveClass('whitespace-pre-wrap')
  })

  it('mostra até quando dá para responder por aqui (relógio fixo)', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-11-13T15:00:00-03:00'))
    serve(thread([replyCard()]))
    renderChat()
    // windowClosesAt 2026-11-14T12:00:00+00:00 = sábado, 9h em Brasília.
    expect(await screen.findByText('Dá para responder por aqui até sáb., 09:00.')).toBeInTheDocument()
    expect(screen.queryByText(/A janela de 24 horas fechou/)).not.toBeInTheDocument()
  })

  it('depois do prazo, avisa que a janela fechou e deixa o servidor decidir (o botão continua)', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-11-14T12:00:01+00:00'))
    serve(thread([replyCard()]))
    renderChat()
    expect(await screen.findByText('A janela de 24 horas fechou: responda pelo celular.')).toBeInTheDocument()
    expect(screen.queryByText(/Dá para responder por aqui/)).not.toBeInTheDocument()
    expect(log().getByRole('button', { name: 'Enviar' })).toBeInTheDocument()
  })

  it('com o cartão aberto, o aviso troca sozinho quando o prazo passa', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(Date.parse('2026-11-14T12:00:00+00:00') - 30))
    serve(thread([replyCard()]))
    renderChat()
    expect(await screen.findByText('Dá para responder por aqui até sáb., 09:00.')).toBeInTheDocument()
    vi.setSystemTime(new Date('2026-11-14T12:00:05+00:00'))
    expect(await screen.findByText('A janela de 24 horas fechou: responda pelo celular.')).toBeInTheDocument()
  })

  it('sem prazo no pedido (ou com um prazo estragado), não inventa nenhum', async () => {
    serve(
      thread([
        replyCard({ payload: { ...replyCard().payload, windowClosesAt: null } }),
        replyCard({ payload: { ...replyCard().payload, windowClosesAt: 'amanhã' } }),
      ]),
    )
    renderChat()
    expect(await screen.findAllByText('Enviar esta resposta para Maria (final 1234)?')).toHaveLength(2)
    expect(screen.queryByText(/Dá para responder por aqui/)).not.toBeInTheDocument()
    expect(screen.queryByText(/A janela de 24 horas fechou/)).not.toBeInTheDocument()
  })

  it('"Enviar" aprova uma vez, mostra "Enviando…" e vira o recibo do servidor', async () => {
    const action = replyCard()
    let release: () => void = () => {}
    const sent = {
      ...action,
      status: 'executed' as const,
      receipt: 'Modo simulado: a resposta para cliente final 1234 não saiu de verdade.',
      result: { customerMessageId: 12, simulated: true, undoable: false },
      decidedAt: '2026-11-13T12:01:00+00:00',
      executedAt: '2026-11-13T12:01:00+00:00',
    }
    const server = serve(thread([action]), {
      [`POST /api/mira/actions/${action.id}/decision`]: () =>
        new Promise<Reply>((resolve) => {
          release = () => resolve({ body: { action: sent } })
        }),
    })
    renderChat()

    await screen.findByText('Enviar esta resposta para Maria (final 1234)?')
    await userEvent.click(log().getByRole('button', { name: 'Enviar' }))
    expect(await screen.findByText('Enviando…')).toBeInTheDocument()
    expect(log().queryByRole('button', { name: 'Enviar' })).not.toBeInTheDocument()
    release()

    expect(await screen.findByText('Modo simulado: a resposta para cliente final 1234 não saiu de verdade.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Desfazer' })).not.toBeInTheDocument()
    expect(server.called('POST', `/api/mira/actions/${action.id}/decision`).map((c) => c.body)).toEqual([{ decision: 'accept' }])
  })

  it('uma resposta já enviada aparece como recibo, sem botões', async () => {
    const done = replyCard({
      status: 'executed',
      receipt: 'Resposta enviada para cliente final 1234 pelo número de teste.',
      result: { customerMessageId: 12, simulated: false, undoable: false },
      decidedAt: '2026-11-13T12:01:00+00:00',
      executedAt: '2026-11-13T12:01:00+00:00',
    })
    serve(thread([done]))
    renderChat()
    expect(await screen.findByText('Resposta enviada para cliente final 1234 pelo número de teste.')).toBeInTheDocument()
    // O prazo da janela só vale enquanto o cartão espera o "Enviar".
    expect(screen.queryByText(/Dá para responder por aqui/)).not.toBeInTheDocument()
    expect(log().queryByRole('button', { name: 'Enviar' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Desfazer' })).not.toBeInTheDocument()
  })

  it('o que não deu fica dito (janela fechada), sem botões', async () => {
    const failed = replyCard({
      status: 'failed',
      error:
        'A janela de 24 horas com esse cliente fechou. Fora dela o WhatsApp só aceita um modelo aprovado pela Meta. Responda pelo seu celular.',
      decidedAt: '2026-11-13T12:01:00+00:00',
    })
    serve(thread([failed]))
    renderChat()
    expect(await screen.findByText(/A janela de 24 horas com esse cliente fechou/)).toBeInTheDocument()
    expect(screen.getByText('Não deu:')).toBeInTheDocument()
    expect(log().queryByRole('button', { name: 'Enviar' })).not.toBeInTheDocument()
  })

  it('"Agora não" descarta sem enviar e pergunta o motivo, uma vez', async () => {
    const action = replyCard()
    const dismissed = { ...action, status: 'dismissed' as const, decidedAt: '2026-11-13T12:01:00+00:00' }
    const server = serve(thread([action]), {
      [`POST /api/mira/actions/${action.id}/decision`]: { body: { action: dismissed } },
    })
    renderChat()

    await userEvent.click(await screen.findByRole('button', { name: 'Agora não' }))
    expect(await screen.findByText('Descartado')).toBeInTheDocument()
    expect(within(screen.getByRole('group', { name: 'Quer me dizer por quê?' })).getAllByRole('button')).toHaveLength(3)
    expect(server.called('POST', `/api/mira/actions/${action.id}/decision`).map((c) => c.body)).toEqual([{ decision: 'dismiss' }])
  })
})
