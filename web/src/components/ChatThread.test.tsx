// A conversa com a Luvela fora da página do Chat (como o painel da Luvela vai usar), com a loja de verdade e o servidor de
// mentira: conversa nova, contexto da tela, layout compacto e conectar uma ferramenta sem sair da conversa.
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createRef, useState } from 'react'
import type { ReactElement, RefObject } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { MiraContext } from '../lib/screens'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, Connector, Me, PermissionLevel, Proposal, Thread } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { LocationProbe } from '../test/LocationProbe'
import { ChatThread } from './ChatThread'
import type { ChatThreadHandle } from './ChatThread'

const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }
const routes = (me: Me = makeMe()) => ({ ...workspaceRoutes(me), 'GET /api/notices': notices })

const user = (id: string, text: string): ChatMessage => ({ id, role: 'user', text, proposal: null })
const mira = (id: string, text: string, proposal: Proposal | null = null): ChatMessage => ({ id, role: 'assistant', text, proposal })
const thread = (id: string, ...messages: ChatMessage[]): Thread => ({ id, title: messages[0]?.text ?? 'Conversa', messages })

const box = () => screen.getByRole('textbox', { name: 'Mensagem para a Luvela' })
const log = () => screen.getByRole('log', { name: 'Conversa com a Luvela' })
const where = () => screen.getByTestId('location').textContent

function renderWithStore(ui: ReactElement, path = '/chat/abc') {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="/conexoes" element={<h1>Conexões</h1>} />
          <Route path="/planos" element={<h1>Planos</h1>} />
          <Route path="*" element={ui} />
        </Routes>
        <LocationProbe />
      </MemoryRouter>
    </StoreProvider>,
  )
}

interface PanelProps {
  context?: MiraContext
  handle?: RefObject<ChatThreadHandle | null>
  onStart?: (text: string) => void
  onCreated?: (thread: Thread) => void
}

/** Como o painel da Luvela vai usar a conversa: começa sem nenhuma e guarda o id quando ela nasce. */
function Panel({ context, handle, onStart, onCreated }: PanelProps) {
  const [id, setId] = useState<string | null>(null)
  return (
    <ChatThread
      ref={handle}
      threadId={id}
      context={context}
      compact
      onStart={onStart}
      onCreated={(t) => {
        onCreated?.(t)
        setId(t.id)
      }}
    />
  )
}

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('conversa nova, fora da página do Chat', () => {
  const created = thread('t1', user('u1', 'Oi'), mira('m1', 'Oi! Em que posso ajudar?'))

  it('o primeiro pedido cria a conversa; sem contexto, só o texto vai, e ninguém muda de tela', async () => {
    const server = mockApi({ ...routes(), 'POST /api/threads': { status: 201, body: created } })
    const onStart = vi.fn()
    const onCreated = vi.fn()
    renderWithStore(<Panel onStart={onStart} onCreated={onCreated} />, '/conexoes/painel')

    await userEvent.type(box(), 'Oi{Enter}')

    expect(onStart).toHaveBeenCalledExactlyOnceWith('Oi')
    expect(await within(log()).findByText('Oi! Em que posso ajudar?')).toBeInTheDocument()
    expect(onCreated).toHaveBeenCalledExactlyOnceWith(created)
    expect(server.called('POST', '/api/threads').map((c) => c.body)).toEqual([{ text: 'Oi' }])
    expect(where()).toBe('/conexoes/painel')
  })

  it('o contexto da tela vai junto de cada mensagem: na conversa nova e nas seguintes', async () => {
    const answered = thread('t1', user('u1', 'O que falta eu conectar?'), mira('m1', 'Falta o WhatsApp.'))
    const server = mockApi({
      ...routes(),
      'POST /api/threads': { status: 201, body: answered },
      'POST /api/threads/t1/messages': {
        body: { ...answered, messages: [...answered.messages, user('u2', 'E o Pix?'), mira('m2', 'Pagamentos chegam em breve.')] },
      },
    })
    renderWithStore(<Panel context={{ screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' }} />)

    await userEvent.type(box(), 'O que falta eu conectar?{Enter}')
    expect(await within(log()).findByText('Falta o WhatsApp.')).toBeInTheDocument()
    await userEvent.type(box(), 'E o Pix?{Enter}')
    expect(await within(log()).findByText('Pagamentos chegam em breve.')).toBeInTheDocument()

    const context = { screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' }
    expect(server.called('POST', '/api/threads').map((c) => c.body)).toEqual([{ text: 'O que falta eu conectar?', context }])
    expect(server.called('POST', '/api/threads/t1/messages').map((c) => c.body)).toEqual([{ text: 'E o Pix?', context }])
  })

  it('quem usa começa a conversa e envia por fora da caixa; enquanto a Luvela responde, outro pedido espera', async () => {
    const reply = deferred<Reply>()
    mockApi({
      ...routes(),
      'POST /api/threads': () => reply.promise,
      'POST /api/threads/t1/messages': () => new Promise<Reply>(() => {}),
    })
    const handle = createRef<ChatThreadHandle>()
    const onStart = vi.fn()
    renderWithStore(<Panel handle={handle} onStart={onStart} />)

    act(() => handle.current!.start('Oi'))

    expect(onStart).toHaveBeenCalledExactlyOnceWith('Oi')
    expect(within(log()).getByText('Oi')).toBeInTheDocument()
    expect(within(log()).getByRole('status')).toHaveTextContent('Preparando um exemplo…')
    let sent = true
    act(() => {
      sent = handle.current!.send('Mais uma coisa')
    })
    expect(sent).toBe(false)

    await act(async () => reply.resolve({ status: 201, body: created }))
    expect(await within(log()).findByText('Oi! Em que posso ajudar?')).toBeInTheDocument()

    act(() => {
      sent = handle.current!.send('Mais uma coisa')
    })
    expect(sent).toBe(true)
    expect(within(log()).getByText('Mais uma coisa')).toBeInTheDocument()
  })

  it('se a conversa nova não sair, o pedido fica com "Tentar de novo", e tentar de novo cria uma vez só', async () => {
    let fail = true
    const limit = 'Você conversou bastante comigo na última hora. Tente de novo daqui a pouco.'
    const server = mockApi({
      ...routes(),
      'POST /api/threads': () => (fail ? { status: 429, body: { detail: limit } } : { status: 201, body: created }),
    })
    const onCreated = vi.fn()
    renderWithStore(<Panel onCreated={onCreated} />)

    await userEvent.type(box(), 'Oi{Enter}')

    const alert = await within(log()).findByRole('alert')
    expect(alert).toHaveTextContent(limit)
    expect(within(log()).getByText('Oi')).toBeInTheDocument()
    fail = false
    await userEvent.click(within(alert).getByRole('button', { name: 'Tentar de novo' }))

    expect(await within(log()).findByText('Oi! Em que posso ajudar?')).toBeInTheDocument()
    expect(onCreated).toHaveBeenCalledOnce()
    expect(server.called('POST', '/api/threads')).toHaveLength(2)
  })
})

describe('layout', () => {
  const open = thread('abc', mira('m1', 'Oi! Em que posso ajudar?'))

  it('compacto (o painel): sem o título da conversa, com o aviso do modo demonstração, a conversa e a caixa', async () => {
    mockApi({ ...routes(), 'GET /api/threads/abc': { body: open } })
    renderWithStore(<ChatThread threadId="abc" compact />)

    expect(await within(log()).findByText('Oi! Em que posso ajudar?')).toBeInTheDocument()
    expect((await screen.findByText('Modo demonstração:')).parentElement).toHaveTextContent(
      'Modo demonstração: por enquanto eu respondo com exemplos.',
    )
    expect(screen.queryByRole('heading')).not.toBeInTheDocument()
    // O histórico não é lido de novo a cada troca de conversa: só a resposta nova é dita (região própria).
    expect(log()).toHaveAttribute('aria-live', 'off')
    expect(box()).toBeInTheDocument()
  })

  it('na página, o título da conversa nova é o pedido, até ela existir', () => {
    mockApi({ ...routes(), 'POST /api/threads': () => new Promise<Reply>(() => {}) })
    renderWithStore(<ChatThread threadId={null} draftTitle="Cobre quem atrasou todo dia 5" />)

    expect(screen.getByRole('heading', { level: 1, name: 'Cobre quem atrasou todo dia 5' })).toBeInTheDocument()
  })
})

describe('conectar sem sair da conversa', () => {
  const tool = (overrides: Partial<Connector>): Connector => ({
    id: 'whatsapp',
    name: 'WhatsApp Business',
    description: 'Em breve, a Luvela vai atender pelo número oficial.',
    feeds: 'Canais e Clientes',
    connected: false,
    permission: 'approve',
    proOnly: true,
    comingSoon: false,
    ...overrides,
  })
  const ask = (connectorId: Connector['id'], status: Proposal['status'] = 'pending') =>
    thread(
      'abc',
      mira('m1', 'Para lembrar seus clientes, preciso do WhatsApp.', {
        kind: 'connect',
        title: 'Conectar WhatsApp',
        steps: ['Você autoriza o acesso', 'Escolhe o nível de permissão'],
        description: null,
        schedule: null,
        channel: null,
        connectorId,
        url: null,
        status,
      }),
    )

  /** O servidor de verdade: conectar dá como feito o pedido "connect" da mesma ferramenta. */
  function connectServer(me: Me, connectors: Connector[], put: (permission: PermissionLevel) => Reply | null = () => null) {
    const linked = new Set(connectors.filter((c) => c.connected).map((c) => c.id))
    const list = () => connectors.map((c) => ({ ...c, connected: linked.has(c.id) }))
    return mockApi({
      ...routes(me),
      'GET /api/connections': () => ({ body: { connectors: list() } }),
      'GET /api/threads/abc': () => ({ body: ask(connectors[0].id, linked.has(connectors[0].id) ? 'accepted' : 'pending') }),
      'PUT /api/connections/whatsapp': (body) => {
        const { permission } = body as { permission: PermissionLevel }
        const refused = put(permission)
        if (refused) return refused
        linked.add('whatsapp')
        return { body: { connectors: list().map((c) => (c.id === 'whatsapp' ? { ...c, permission } : c)) } }
      },
    })
  }

  it('"Conectar" abre a folha ali mesmo; conectar vira o recibo, com o foco nele, e o dono continua no chat', async () => {
    const server = connectServer(makeMe({ plan: 'pro' }), [tool({})])
    renderWithStore(<ChatThread threadId="abc" />)

    const connect = await screen.findByRole('button', { name: 'Conectar WhatsApp Business' })
    expect(connect).toHaveClass('min-h-11')
    expect(screen.getByText('Você muda a permissão ou desconecta quando quiser.')).toBeInTheDocument()
    await userEvent.click(connect)

    const sheet = screen.getByRole('dialog', { name: 'Conectar WhatsApp Business' })
    expect(where()).toBe('/chat/abc')
    // Do chat não se desconecta nada: a folha só conecta.
    expect(within(sheet).queryByRole('button', { name: 'Desconectar' })).not.toBeInTheDocument()
    await userEvent.click(within(sheet).getByRole('radio', { name: /^Sugerir/ }))
    await userEvent.click(within(sheet).getByRole('button', { name: 'Autorizar WhatsApp Business' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    const receipt = screen.getByRole('link', { name: 'Ver em Conexões' }).closest('[data-anchor]')
    // Conectar, hoje, guarda a permissão: o recibo não diz que a ligação foi feita.
    expect(receipt).toHaveTextContent('Permissão guardada')
    expect(receipt).toHaveFocus()
    expect(screen.queryByRole('button', { name: 'Agora não' })).not.toBeInTheDocument()
    expect(where()).toBe('/chat/abc')
    expect(server.called('PUT', '/api/connections/whatsapp').map((c) => c.body)).toEqual([{ connected: true, permission: 'suggest' }])
    // O servidor já deu o pedido como feito ao conectar: nenhuma decisão a mais.
    expect(server.calls.filter((c) => c.path.endsWith('/decision'))).toEqual([])
  })

  it('fechar a folha sem conectar não muda nada e devolve o foco para "Conectar"', async () => {
    const server = connectServer(makeMe({ plan: 'pro' }), [tool({})])
    renderWithStore(<ChatThread threadId="abc" />)

    await userEvent.click(await screen.findByRole('button', { name: 'Conectar WhatsApp Business' }))
    await userEvent.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: 'Conectar WhatsApp Business' })).toHaveFocus()
    expect(server.called('PUT', '/api/connections/whatsapp')).toHaveLength(0)
  })

  it('se não salvar, o motivo aparece na folha e o pedido continua esperando', async () => {
    connectServer(makeMe({ plan: 'pro' }), [tool({})], () => ({ status: 500, body: { detail: 'Não consegui salvar agora.' } }))
    renderWithStore(<ChatThread threadId="abc" />)

    await userEvent.click(await screen.findByRole('button', { name: 'Conectar WhatsApp Business' }))
    const sheet = screen.getByRole('dialog', { name: 'Conectar WhatsApp Business' })
    await userEvent.click(within(sheet).getByRole('button', { name: 'Autorizar WhatsApp Business' }))

    expect(await within(sheet).findByRole('alert')).toHaveTextContent('Não consegui salvar agora.')
    await userEvent.click(within(sheet).getByRole('button', { name: 'Fechar' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: 'Conectar WhatsApp Business' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Ver em Conexões' })).not.toBeInTheDocument()
  })

  it('ferramenta do Pro no Grátis: "Ativar no plano Pro", sem folha e sem promessa, e o "Agora não" continua', async () => {
    connectServer(makeMe({ plan: 'free' }), [tool({})])
    renderWithStore(<ChatThread threadId="abc" />)

    expect(await screen.findByRole('link', { name: /Ativar no plano Pro/ })).toHaveAttribute('href', '/planos')
    expect(screen.queryByRole('button', { name: /^Conectar/ })).not.toBeInTheDocument()
    expect(screen.queryByText('Você muda a permissão ou desconecta quando quiser.')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Agora não' })).toBeInTheDocument()
  })

  it('ferramenta que ainda não existe: diz que chega em breve, sem botão de conectar', async () => {
    const instagram = tool({ id: 'instagram', name: 'Instagram', comingSoon: true })
    connectServer(makeMe({ plan: 'pro' }), [instagram])
    renderWithStore(<ChatThread threadId="abc" />)

    expect(await screen.findByText('Ainda não dá para conectar Instagram: chega em breve.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Conectar/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Ativar no plano Pro/ })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Agora não' })).toBeInTheDocument()
  })

  it('sem a lista de conexões (não carregou), o pedido leva para Conexões', async () => {
    mockApi({
      ...routes(makeMe({ plan: 'pro' })),
      'GET /api/connections': { status: 500, body: {} },
      'GET /api/threads/abc': { body: ask('whatsapp') },
    })
    renderWithStore(<ChatThread threadId="abc" />)

    await userEvent.click(await screen.findByRole('button', { name: 'Ir para Conexões' }))

    expect(await screen.findByRole('heading', { name: 'Conexões' })).toBeInTheDocument()
    expect(where()).toBe('/conexoes')
  })
})
