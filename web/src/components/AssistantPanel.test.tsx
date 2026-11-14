// O painel da Luvela com a loja de verdade e o servidor de mentira: a etiqueta da tela, as sugestões, o contexto que vai
// junto da mensagem, fechar e abrir de novo, e o painel em tela cheia no celular.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { MiraContext } from '../lib/screens'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, Me, Notice, Thread } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe, makeMeter, makeNotice, workspaceRoutes } from '../test/fixtures'
import { LocationProbe } from '../test/LocationProbe'
import { AssistantPanel } from './AssistantPanel'
import type { ThreadActivity } from './ChatThread'

const user = (id: string, text: string): ChatMessage => ({ id, role: 'user', text, proposal: null })
const mira = (id: string, text: string): ChatMessage => ({ id, role: 'assistant', text, proposal: null })
const thread = (id: string, ...messages: ChatMessage[]): Thread => ({ id, title: messages[0]?.text ?? 'Conversa', messages })

function routes(me: Me = makeMe(), notices: Notice[] = []) {
  return {
    ...workspaceRoutes(me),
    'GET /api/notices': {
      body: { brief: notices.length ? 'Separei 1 aviso para você.' : 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices },
    },
  }
}

interface HarnessProps {
  context?: MiraContext | null
  onActivity?: (activity: ThreadActivity) => void
  onOpenNotices?: () => void
}

/** Quem monta o painel: abre, fecha e conta cada abertura (como o AppLayout). */
function Harness({ context = { screen: 'conexoes' }, onActivity = () => {}, onOpenNotices = () => {} }: HarnessProps) {
  const [open, setOpen] = useState(true)
  const [openId, setOpenId] = useState(1)
  return (
    <>
      <button
        type="button"
        onClick={() => {
          setOpen(true)
          setOpenId((n) => n + 1)
        }}
      >
        Abrir a Luvela
      </button>
      <AssistantPanel
        id="painel-da-mira"
        open={open}
        openId={openId}
        context={context}
        onClose={() => setOpen(false)}
        onActivity={onActivity}
        onOpenNotices={onOpenNotices}
      />
    </>
  )
}

function renderPanel(props: HarnessProps = {}, path = '/conexoes') {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Harness {...props} />
        <LocationProbe />
      </MemoryRouter>
    </StoreProvider>,
  )
}

const panel = () => screen.getByRole('complementary', { name: 'Luvela' })
const box = () => within(panel()).getByRole('textbox', { name: 'Mensagem para a Luvela' })
const greeting = () => screen.queryByText('Oi, Luiz! Como posso ajudar?')
const where = () => screen.getByTestId('location').textContent

function phone() {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({ matches: false, media: query, addEventListener: () => {}, removeEventListener: () => {} })),
  )
}

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('o painel abre onde o dono está', () => {
  it('com a Íris, "Luvela", a etiqueta da tela, a saudação e as sugestões da tela', async () => {
    mockApi(routes())
    renderPanel()

    expect(await screen.findByText('Oi, Luiz! Como posso ajudar?')).toBeInTheDocument()
    expect(within(panel()).getByRole('heading', { level: 2, name: 'Luvela' })).toBeInTheDocument()
    expect(within(panel()).getByText('Em Conexões')).toBeInTheDocument()
    const ideas = within(panel()).getByRole('list', { name: 'Sugestões para esta tela' })
    expect(within(ideas).getAllByRole('button').map((b) => b.textContent)).toEqual([
      'O que falta eu conectar?',
      'O que falta para eu cobrar meus clientes todo dia 5?',
    ])
    for (const b of within(ideas).getAllByRole('button')) expect(b).toHaveClass('min-h-11')
    // Ainda sem conversa, não há o que abrir no Chat.
    expect(within(panel()).queryByRole('button', { name: 'Abrir no Chat' })).not.toBeInTheDocument()
  })

  it('no cabeçalho, o robô vivo da tela (o do botão some com o painel aberto): decoração, 32 px', async () => {
    mockApi(routes())
    renderPanel()
    await screen.findByText('Oi, Luiz! Como posso ajudar?')

    const robot = panel().querySelector('[data-iris]')!
    expect(robot).toHaveAttribute('aria-hidden', 'true')
    expect(robot).toHaveAttribute('data-iris-alive', 'true')
    expect(robot).toHaveStyle({ width: '32px', height: '32px' })
    // O nome do painel vem do título, não do desenho.
    expect(within(panel()).getByRole('heading', { level: 2, name: 'Luvela' })).toBeInTheDocument()
  })

  it('o foco entra no painel (sem mouse, sem abrir o teclado sozinho)', async () => {
    mockApi(routes())
    renderPanel()

    await screen.findByText('Oi, Luiz! Como posso ajudar?')
    expect(panel()).toHaveFocus()
  })

  it('a sugestão manda o pedido com a tela, e a conversa começa no painel', async () => {
    const created = thread('t1', user('u1', 'O que falta eu conectar?'), mira('m1', 'Falta o WhatsApp: ele chega em breve.'))
    const server = mockApi({ ...routes(), 'POST /api/threads': { status: 201, body: created } })
    renderPanel()

    await userEvent.click(await screen.findByRole('button', { name: 'O que falta eu conectar?' }))

    expect(await within(panel()).findByText('Falta o WhatsApp: ele chega em breve.')).toBeInTheDocument()
    expect(server.called('POST', '/api/threads').map((c) => c.body)).toEqual([
      { text: 'O que falta eu conectar?', context: { screen: 'conexoes' } },
    ])
    expect(greeting()).not.toBeInTheDocument()
    expect(where()).toBe('/conexoes')
  })

  it('o × tira a tela: a mensagem vai só com o texto, e a etiqueta volta na próxima vez que o painel abre', async () => {
    const created = thread('t1', user('u1', 'Oi'), mira('m1', 'Oi!'))
    const server = mockApi({ ...routes(), 'POST /api/threads': { status: 201, body: created } })
    renderPanel()
    await screen.findByText('Em Conexões')

    await userEvent.click(within(panel()).getByRole('button', { name: 'Não usar esta tela' }))

    expect(within(panel()).queryByText('Em Conexões')).not.toBeInTheDocument()
    // O botão sumiu: o foco vai para o título do painel, sem cair no começo da página.
    expect(within(panel()).getByRole('heading', { name: 'Luvela' })).toHaveFocus()
    await userEvent.type(box(), 'Oi{Enter}')
    expect(await within(panel()).findByText('Oi!')).toBeInTheDocument()
    expect(server.called('POST', '/api/threads').map((c) => c.body)).toEqual([{ text: 'Oi' }])

    await userEvent.click(within(panel()).getByRole('button', { name: 'Fechar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Abrir a Luvela' }))
    expect(await within(panel()).findByText('Em Conexões')).toBeInTheDocument()
  })

  it('a coisa aberta na tela vai junto; um id fora do formato não vai (para a mensagem não voltar com erro)', async () => {
    const answer = thread('t1', user('u1', 'E agora?'), mira('m1', 'Certo.'))
    const server = mockApi({ ...routes(), 'POST /api/threads': { status: 201, body: answer } })
    const { unmount } = renderPanel({ context: { screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' } })
    await userEvent.type(await screen.findByRole('textbox', { name: 'Mensagem para a Luvela' }), 'E agora?{Enter}')
    await screen.findByText('Certo.')
    unmount()

    renderPanel({ context: { screen: 'conexoes', entityType: 'connector', entityId: 'telegram' } })
    await userEvent.type(await screen.findByRole('textbox', { name: 'Mensagem para a Luvela' }), 'E agora?{Enter}')
    await screen.findByText('Certo.')

    expect(server.called('POST', '/api/threads').map((c) => c.body)).toEqual([
      { text: 'E agora?', context: { screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' } },
      { text: 'E agora?', context: { screen: 'conexoes' } },
    ])
  })

  it('com o mês cheio (a caixa virou o aviso), as sugestões de um toque saem; na demonstração, ficam', async () => {
    const paused = makeMeter({ percent: 100, state: 'paused', paused: ['chat', 'voice', 'documents', 'site'] })
    const api = mockApi({ ...routes(makeMe({ plan: 'pro', agentMode: 'ai', meter: paused })), 'GET /api/usage/meter': { body: paused } })
    const view = renderPanel()

    await screen.findByText('Oi, Luiz! Como posso ajudar?')
    expect(await within(panel()).findByTestId('composer-paused')).toHaveTextContent('Seu mês encheu. Eu volto a responder aqui em 1º de dezembro.')
    expect(within(panel()).queryByRole('list', { name: 'Sugestões para esta tela' })).not.toBeInTheDocument()
    expect(within(panel()).queryByRole('button', { name: 'O que falta eu conectar?' })).not.toBeInTheDocument()
    expect(api.called('POST', '/api/threads')).toHaveLength(0)
    view.unmount()

    // Na demonstração a conversa nunca é pausada pela lua: as sugestões continuam.
    const demo = { ...paused, plan: 'free' as const, demo: true }
    mockApi({ ...routes(makeMe({ meter: demo })), 'GET /api/usage/meter': { body: demo } })
    renderPanel()
    await screen.findByText('Oi, Luiz! Como posso ajudar?')
    expect(within(panel()).getByRole('list', { name: 'Sugestões para esta tela' })).toBeInTheDocument()
  })

  it('sem tela (fora das telas do app), nada de etiqueta nem sugestões', async () => {
    mockApi(routes())
    renderPanel({ context: null })

    await screen.findByText('Oi, Luiz! Como posso ajudar?')
    expect(within(panel()).queryByText(/^(Em|No) /)).not.toBeInTheDocument()
    expect(within(panel()).queryByRole('list', { name: 'Sugestões para esta tela' })).not.toBeInTheDocument()
  })

  it('com avisos abertos, o resumo da Luvela e "Ver avisos"', async () => {
    mockApi(routes(makeMe(), [makeNotice()]))
    const onOpenNotices = vi.fn()
    renderPanel({ onOpenNotices })

    await userEvent.click(await within(panel()).findByRole('button', { name: 'Ver avisos' }))

    expect(within(panel()).getByText('Separei 1 aviso para você.')).toBeInTheDocument()
    expect(onOpenNotices).toHaveBeenCalledOnce()
  })
})

describe('fechar, abrir de novo e continuar', () => {
  it('Esc fecha; um menu aberto dentro do painel (o "+" da caixa) fecha antes', async () => {
    mockApi(routes())
    renderPanel()
    await screen.findByText('Oi, Luiz! Como posso ajudar?')

    await userEvent.click(within(panel()).getByRole('button', { name: 'Adicionar' }))
    expect(within(panel()).getByRole('button', { name: 'Adicionar' })).toHaveAttribute('aria-expanded', 'true')
    await userEvent.keyboard('{Escape}')
    expect(panel()).toBeInTheDocument()
    expect(within(panel()).getByRole('button', { name: 'Adicionar' })).toHaveAttribute('aria-expanded', 'false')

    await userEvent.click(box())
    await userEvent.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('complementary', { name: 'Luvela' })).not.toBeInTheDocument())
  })

  it('fechado, ele só some: a conversa e o rascunho continuam ao abrir de novo', async () => {
    const created = thread('t1', user('u1', 'Oi'), mira('m1', 'Oi! Em que posso ajudar?'))
    mockApi({ ...routes(), 'POST /api/threads': { status: 201, body: created } })
    renderPanel()
    await userEvent.type(await screen.findByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Oi{Enter}')
    await screen.findByText('Oi! Em que posso ajudar?')
    await userEvent.type(box(), 'um rascunho')

    await userEvent.click(within(panel()).getByRole('button', { name: 'Fechar' }))
    await waitFor(() => expect(screen.queryByRole('complementary', { name: 'Luvela' })).not.toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: 'Abrir a Luvela' }))

    expect(within(panel()).getByText('Oi! Em que posso ajudar?')).toBeInTheDocument()
    expect(box()).toHaveValue('um rascunho')
  })

  it('a resposta que chega com o painel fechado aparece quando ele abre de novo, e quem está fora fica sabendo', async () => {
    const reply = deferred<Reply>()
    mockApi({ ...routes(), 'POST /api/threads': () => reply.promise })
    const onActivity = vi.fn()
    renderPanel({ onActivity })
    await userEvent.type(await screen.findByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Oi{Enter}')
    await waitFor(() => expect(onActivity).toHaveBeenLastCalledWith({ waitingSince: expect.any(Number), failed: false, reply: null }))

    await userEvent.click(within(panel()).getByRole('button', { name: 'Fechar' }))
    reply.resolve({ status: 201, body: thread('t1', user('u1', 'Oi'), mira('m1', 'Cheguei!')) })
    // Uma resposta só com texto: não concluiu tarefa nenhuma (o robô do botão não mostra o "feito").
    await waitFor(() => expect(onActivity).toHaveBeenLastCalledWith({ waitingSince: null, failed: false, reply: 'other' }))
    await userEvent.click(screen.getByRole('button', { name: 'Abrir a Luvela' }))

    expect(within(panel()).getByText('Cheguei!')).toBeInTheDocument()
  })

  it('o envio que não saiu fica como falha para quem está fora (a Íris acinzentada)', async () => {
    mockApi({ ...routes(), 'POST /api/threads': { status: 502, body: { detail: 'Não consegui responder agora.' } } })
    const onActivity = vi.fn()
    renderPanel({ onActivity })

    await userEvent.type(await screen.findByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Oi{Enter}')

    await waitFor(() => expect(onActivity).toHaveBeenLastCalledWith({ waitingSince: null, failed: true, reply: null }))
    expect(within(panel()).getByRole('alert')).toHaveTextContent('Não consegui responder agora.')
  })

  it('"Abrir no Chat" leva à mesma conversa; "Nova conversa" volta para as sugestões', async () => {
    const created = thread('t1', user('u1', 'Oi'), mira('m1', 'Oi!'))
    mockApi({ ...routes(), 'POST /api/threads': { status: 201, body: created } })
    renderPanel()
    await userEvent.type(await screen.findByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Oi{Enter}')
    await screen.findByText('Oi!')

    await userEvent.click(within(panel()).getByRole('button', { name: 'Nova conversa' }))
    expect(greeting()).toBeInTheDocument()
    expect(within(panel()).queryByText('Oi!')).not.toBeInTheDocument()
    expect(within(panel()).getByRole('heading', { name: 'Luvela' })).toHaveFocus()
  })

  it('"Abrir no Chat" vai para /chat/<id>', async () => {
    const created = thread('t1', user('u1', 'Oi'), mira('m1', 'Oi!'))
    mockApi({ ...routes(), 'POST /api/threads': { status: 201, body: created } })
    renderPanel()
    await userEvent.type(await screen.findByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Oi{Enter}')
    await screen.findByText('Oi!')

    await userEvent.click(within(panel()).getByRole('button', { name: 'Abrir no Chat' }))

    expect(where()).toBe('/chat/t1')
  })

  it('enquanto a Luvela responde, "Nova conversa" e "Abrir no Chat" esperam', async () => {
    const created = thread('t1', user('u1', 'Oi'), mira('m1', 'Oi!'))
    mockApi({
      ...routes(),
      'POST /api/threads': { status: 201, body: created },
      'POST /api/threads/t1/messages': () => new Promise<Reply>(() => {}),
    })
    renderPanel()
    await userEvent.type(await screen.findByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Oi{Enter}')
    await screen.findByText('Oi!')

    await userEvent.type(box(), 'Mais uma{Enter}')

    expect(within(panel()).getByRole('button', { name: 'Nova conversa' })).toBeDisabled()
    expect(within(panel()).getByRole('button', { name: 'Abrir no Chat' })).toBeDisabled()
  })
})

describe('no celular, a tela cheia', () => {
  it('é um diálogo modal com nome; o Tab dá a volta dentro dele', async () => {
    phone()
    mockApi(routes())
    renderPanel()
    await screen.findByText('Oi, Luiz! Como posso ajudar?')

    const dialog = screen.getByRole('dialog', { name: 'Luvela' })
    expect(dialog).toHaveAttribute('aria-modal', 'true')
    expect(dialog).toHaveFocus()
    for (let i = 0; i < 12; i++) {
      await userEvent.tab()
      expect(dialog).toContainElement(document.activeElement as HTMLElement)
    }
    for (let i = 0; i < 12; i++) {
      await userEvent.tab({ shift: true })
      expect(dialog).toContainElement(document.activeElement as HTMLElement)
    }
  })
})
