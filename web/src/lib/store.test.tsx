import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe, makeNotice, workspaceRoutes } from '../test/fixtures'
import { seedConversations } from './seed'
import { StoreProvider, useStore } from './store'

function Probe() {
  const { watch, setPlan } = useStore()
  return (
    <>
      <p>{watch ? `${watch.notices.length} avisos` : 'sem vigia'}</p>
      <button type="button" onClick={() => void setPlan('pro')}>
        Mudar plano
      </button>
    </>
  )
}

function setVisibility(state: 'visible' | 'hidden') {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => state })
  document.dispatchEvent(new Event('visibilitychange'))
}

function server() {
  return mockApi({
    ...workspaceRoutes(),
    'GET /api/notices': () => ({ body: { brief: 'Um aviso.', checkedAt: new Date().toISOString(), notices: [makeNotice()] } }),
    'POST /api/account/plan': { body: makeMe({ plan: 'pro' }) },
  })
}

beforeEach(() => {
  // Só o relógio da vigia é de mentira; o resto (respostas, esperas dos testes) segue normal.
  vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  Reflect.deleteProperty(document, 'visibilityState')
})

describe('vigia da Luvela na loja', () => {
  it('verifica ao entrar e a cada minuto, só com a tela à vista', async () => {
    const api = server()
    const notices = () => api.called('GET', '/api/notices').length
    render(
      <StoreProvider>
        <Probe />
      </StoreProvider>,
    )

    expect(await screen.findByText('1 avisos')).toBeInTheDocument()
    expect(notices()).toBe(1)

    await act(() => vi.advanceTimersByTimeAsync(60_000))
    await vi.waitFor(() => expect(notices()).toBe(2))

    // Tela escondida (outra aba, app em segundo plano): a vigia para.
    setVisibility('hidden')
    await act(() => vi.advanceTimersByTimeAsync(180_000))
    expect(notices()).toBe(2)

    // De volta: verifica na hora e retoma o ritmo.
    act(() => setVisibility('visible'))
    await vi.waitFor(() => expect(notices()).toBe(3))
    await act(() => vi.advanceTimersByTimeAsync(60_000))
    await vi.waitFor(() => expect(notices()).toBe(4))
  })

  it('sair zera as conversas de exemplo: quem entra depois no aparelho não vê o que foi escrito', async () => {
    localStorage.clear()
    mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': () => ({ body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } }),
      'POST /api/auth/logout': { status: 204 },
      'POST /api/auth/login': { body: makeMe({ user: { name: 'Bia Lima', email: 'bia@exemplo.com' } }) },
    })
    let current: ReturnType<typeof useStore> | null = null
    function Demo() {
      current = useStore()
      return <p>{current.me ? `Conta de ${current.me.user.name}` : 'Sem conta'}</p>
    }
    render(
      <StoreProvider>
        <Demo />
      </StoreProvider>,
    )
    await screen.findByText('Conta de Luiz Souza')

    act(() => current!.sendAsHuman('c3', 'Recado particular do Luiz'))
    expect(JSON.stringify(current!.conversations)).toContain('Recado particular do Luiz')

    await act(() => current!.signOut())
    expect(await screen.findByText('Sem conta')).toBeInTheDocument()
    await act(() => current!.logIn({ email: 'bia@exemplo.com', password: 'x' }))

    expect(await screen.findByText('Conta de Bia Lima')).toBeInTheDocument()
    expect(current!.conversations).toEqual(seedConversations)
    expect(localStorage.getItem('mira-demo-conversations-v2')).not.toContain('Recado particular do Luiz')
  })

  it('verifica de novo logo depois de uma ação que muda os avisos', async () => {
    const api = server()
    render(
      <StoreProvider>
        <Probe />
      </StoreProvider>,
    )
    await screen.findByText('1 avisos')

    await userEvent.click(screen.getByRole('button', { name: 'Mudar plano' }))

    await vi.waitFor(() => expect(api.called('GET', '/api/notices')).toHaveLength(2))
    expect(api.called('POST', '/api/account/plan')).toHaveLength(1)
  })

  it('voltar para o Grátis mostra as rotinas pausadas e as conexões desligadas pelo servidor', async () => {
    let downgraded = false
    const routine = { id: '7', title: 'Cobrança do mês', description: '', schedule: 'Todo dia 5', channel: 'WhatsApp' }
    const whatsapp = {
      id: 'whatsapp',
      name: 'WhatsApp Business',
      description: '',
      feeds: 'Canais e Clientes',
      permission: 'approve',
      proOnly: true,
      comingSoon: false,
    }
    mockApi({
      ...workspaceRoutes(makeMe({ plan: 'pro' })),
      'GET /api/notices': () => ({ body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } }),
      'GET /api/automations': () => ({ body: { automations: [{ ...routine, active: !downgraded }] } }),
      'GET /api/connections': () => ({ body: { connectors: [{ ...whatsapp, connected: !downgraded }] } }),
      'POST /api/account/plan': () => {
        downgraded = true // o servidor pausa a rotina e desliga o WhatsApp junto com a troca
        return { body: makeMe({ plan: 'free' }) }
      },
    })
    let current: ReturnType<typeof useStore> | null = null
    function Routines() {
      current = useStore()
      const [first] = current.automations
      const [link] = current.connectors
      if (!first || !link) return <p>carregando</p>
      return <p>{`rotina ${first.active ? 'ligada' : 'pausada'}, WhatsApp ${link.connected ? 'conectado' : 'desligado'}`}</p>
    }
    render(
      <StoreProvider>
        <Routines />
      </StoreProvider>,
    )
    expect(await screen.findByText('rotina ligada, WhatsApp conectado')).toBeInTheDocument()

    await act(() => current!.setPlan('free'))

    expect(screen.getByText('rotina pausada, WhatsApp desligado')).toBeInTheDocument()
    expect(current!.me?.plan).toBe('free')
  })
})

describe('loja: conexões e leitura do site', () => {
  const noNotices = () => ({ body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } })
  const whatsapp = {
    id: 'whatsapp',
    name: 'WhatsApp Business',
    description: '',
    feeds: 'Canais',
    permission: 'approve',
    proOnly: true,
    comingSoon: false,
  }

  function renderStore() {
    let current: ReturnType<typeof useStore> | null = null
    function Probe() {
      current = useStore()
      return <p>{current.me ? `Conta de ${current.me.user.name}` : 'Sem conta'}</p>
    }
    render(
      <StoreProvider>
        <Probe />
      </StoreProvider>,
    )
    return () => current!
  }

  it('conectar não dá erro quando só a atualização do Cérebro falha: a conexão já ficou salva', async () => {
    let brainCalls = 0
    mockApi({
      ...workspaceRoutes(makeMe({ plan: 'pro' })),
      'GET /api/notices': noNotices,
      'GET /api/brain': () => (++brainCalls === 1 ? { body: { layers: [] } } : { status: 500, body: { detail: 'Erro.' } }),
      'PUT /api/connections/whatsapp': { body: { connectors: [{ ...whatsapp, connected: true }] } },
    })
    const store = renderStore()
    await screen.findByText('Conta de Luiz Souza')

    await act(() => store().setConnection('whatsapp', true, 'approve'))

    expect(store().connectors[0]?.connected).toBe(true)
    expect(brainCalls).toBe(2)
  })

  it('conectar mostra como feito o pedido da Luvela no chat que já estava aberto', async () => {
    let connected = false
    const thread = (id: string, connectorId: string, status: string) => ({
      id,
      title: 'Cobrança',
      messages: [
        {
          id: `${id}-m1`,
          role: 'assistant',
          text: 'Antes preciso que você conecte a ferramenta.',
          proposal: { kind: 'connect', title: 'Conectar', steps: [], description: null, schedule: null, channel: null, connectorId, url: null, status },
        },
      ],
    })
    const api = mockApi({
      ...workspaceRoutes(makeMe({ plan: 'pro' })),
      'GET /api/notices': noNotices,
      // O servidor aprova o pedido "connect" pendente da mesma ferramenta quando ela é conectada.
      'GET /api/threads/t1': () => ({ body: thread('t1', 'whatsapp', connected ? 'accepted' : 'pending') }),
      'GET /api/threads/t2': { body: thread('t2', 'google_maps', 'pending') },
      'PUT /api/connections/whatsapp': () => {
        connected = true
        return { body: { connectors: [{ ...whatsapp, connected: true }] } }
      },
    })
    const store = renderStore()
    await screen.findByText('Conta de Luiz Souza')
    await act(async () => {
      await store().loadThread('t1')
      await store().loadThread('t2')
    })
    expect(store().threads.t1.messages[0].proposal?.status).toBe('pending')

    await act(() => store().setConnection('whatsapp', true, 'approve'))

    expect(store().threads.t1.messages[0].proposal?.status).toBe('accepted')
    expect(api.called('GET', '/api/threads/t1')).toHaveLength(2)
    // O pedido de outra ferramenta continua esperando, sem buscar a conversa de novo.
    expect(store().threads.t2.messages[0].proposal?.status).toBe('pending')
    expect(api.called('GET', '/api/threads/t2')).toHaveLength(1)
  })

  it('a leitura do site que termina depois de sair não vai para a próxima conta do aparelho', async () => {
    const read = deferred<Reply>()
    let who: 'luiz' | 'bia' = 'luiz'
    const bia = makeMe({ user: { name: 'Bia Lima', email: 'bia@exemplo.com' }, company: { name: 'Ateliê da Bia', site: '' } })
    const identity = (fact: string) => ({ id: 'identity', title: 'Identidade', description: '', facts: [fact], items: [] })
    mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': noNotices,
      'GET /api/brain': () => ({ body: { layers: [identity(who === 'luiz' ? 'Nome: Clínica Sorriso' : 'Nome: Ateliê da Bia')] } }),
      'POST /api/brain/site': () => read.promise,
      'POST /api/auth/logout': { status: 204 },
      'POST /api/auth/login': () => {
        who = 'bia'
        return { body: bia }
      },
    })
    const store = renderStore()
    await screen.findByText('Conta de Luiz Souza')

    // O cadastro pede a leitura sem esperar; a pessoa sai e outra entra antes de a leitura terminar.
    const reading = store().readSite('clinicasorriso.com.br')
    await act(() => store().signOut())
    await act(() => store().logIn({ email: 'bia@exemplo.com', password: 'x' }))
    expect(await screen.findByText('Conta de Bia Lima')).toBeInTheDocument()

    await act(async () => {
      read.resolve({ body: { layers: [identity('Serviços: limpeza e clareamento')], note: 'Li o site.' } })
      await reading
    })

    expect(store().brain[0]?.facts).toEqual(['Nome: Ateliê da Bia'])
  })
})
