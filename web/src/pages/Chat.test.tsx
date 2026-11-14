import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { StrictMode } from 'react'
import { Link, MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../lib/api'
import type { Connector, Me, Proposal, Thread } from '../lib/types'
import { deferred } from '../test/deferred'
import { makeMe } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Chat } from './Chat'

const never = () => new Promise<never>(() => {})

const store = vi.hoisted(() => ({
  me: null as Me | null,
  threads: {} as Record<string, Thread>,
  threadList: [] as { id: string; title: string }[],
  connectors: [] as { id: string; connected: boolean }[],
  loadThread: vi.fn(),
  createThread: vi.fn(),
  sendMessage: vi.fn(),
  decide: vi.fn(),
}))
vi.mock('../lib/store', () => ({ useStore: () => store }))

const thread = (id: string, text: string): Thread => ({
  id,
  title: `Conversa ${id}`,
  messages: [{ id: `${id}-1`, role: 'assistant', text, proposal: null }],
})

function routes() {
  return (
    <>
      <Routes>
        <Route path="/chat/:id" element={<Chat />} />
        <Route path="/" element={<h1>Início</h1>} />
      </Routes>
      <nav>
        <Link to="/chat/a">Chat A</Link>
        <Link to="/chat/b">Chat B</Link>
        <Link to="/chat/y">Chat Y</Link>
        <Link to="/chat/abc">Voltar para a conversa</Link>
        <Link to="/">Ir para o Início</Link>
      </nav>
    </>
  )
}

function renderChat(path = '/chat/abc') {
  const view = renderAt(routes(), path)
  return {
    // A loja de verdade redesenha o chat quando uma conversa muda; aqui o teste troca store.threads e pede de novo.
    rerender: () =>
      view.rerender(
        <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          {routes()}
        </MemoryRouter>,
      ),
  }
}

const box = () => screen.getByRole('textbox', { name: 'Mensagem para a Luvela' })

beforeEach(() => {
  store.me = makeMe({ agentMode: 'demo' })
  store.threads = { abc: thread('abc', 'Oi! Em que posso ajudar?') }
  store.threadList = []
  store.connectors = []
  store.loadThread.mockImplementation(never)
  store.createThread.mockImplementation(never)
  store.sendMessage.mockImplementation(never)
  store.decide.mockReset()
})

describe('Chat esperando a Luvela', () => {
  it('com a IA ligada, mostra o modo de trabalho ao lado dos pontinhos', async () => {
    store.me = makeMe({ plan: 'pro', agentMode: 'ai', ai: { deep: 'Pensando a fundo', reply: 'x', fast: 'x', creative: 'x' } })
    renderChat()

    await userEvent.type(box(), 'Oi{Enter}')

    expect(screen.getByRole('status').textContent).toBe('Pensando a fundo…')
  })

  it('no Grátis, a conversa usa a resposta rápida, e a espera diz isso', async () => {
    store.me = makeMe({ plan: 'free', agentMode: 'ai' })
    renderChat()

    await userEvent.type(box(), 'Oi{Enter}')

    expect(screen.getByRole('status').textContent).toBe('Resposta rápida…')
  })

  it('no modo demonstração, avisa que prepara um exemplo e explica o modo na tela', async () => {
    renderChat()

    await userEvent.type(box(), 'Oi{Enter}')

    expect(screen.getByRole('status').textContent).toBe('Preparando um exemplo…')
    expect(screen.getByText('Modo demonstração:').parentElement?.textContent).toBe(
      'Modo demonstração: por enquanto eu respondo com exemplos.',
    )
  })

  it('a conversa é um registro, mas abrir não lê o histórico em voz alta (só a resposta nova é dita)', () => {
    renderChat()

    const log = screen.getByRole('log', { name: 'Conversa com a Luvela' })
    expect(log).toHaveAttribute('aria-live', 'off')
    expect(within(log).getByText('Oi! Em que posso ajudar?')).toBeInTheDocument()
    expect(screen.getByTestId('mira-reply-said')).toHaveTextContent('')
  })

  it('uma segunda mensagem enquanto a Luvela responde fica na caixa, sem sumir', async () => {
    renderChat()

    await userEvent.type(box(), 'primeira{Enter}')
    await userEvent.type(box(), 'segunda{Enter}')

    expect(store.sendMessage).toHaveBeenCalledExactlyOnceWith('abc', 'primeira')
    expect(box()).toHaveValue('segunda')
    expect(screen.getByRole('button', { name: 'Enviar' })).toBeDisabled()
  })

  it('o limite de mensagens (429) aparece em tom calmo, com o texto guardado para tentar de novo', async () => {
    store.sendMessage.mockRejectedValueOnce(new ApiError(429, 'Você pediu muitas vezes seguidas. Tente de novo daqui a pouco.'))
    renderChat()

    await userEvent.type(box(), 'Me ajuda com a agenda{Enter}')

    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Você pediu muitas vezes seguidas. Tente de novo daqui a pouco.')
    expect(alert.className).toContain('bg-luvela-atencao-fundo')
    expect(screen.getByText('Me ajuda com a agenda')).toBeInTheDocument()

    store.sendMessage.mockImplementationOnce(never)
    await userEvent.click(within(alert).getByRole('button', { name: 'Tentar de novo' }))
    expect(store.sendMessage).toHaveBeenLastCalledWith('abc', 'Me ajuda com a agenda')
  })
})

describe('Chat abrindo uma conversa', () => {
  it('enquanto busca, diz que está abrindo (sem os pontinhos de "pensando")', () => {
    store.threadList = [{ id: 'xyz', title: 'Cobrança do dia 5' }]
    renderChat('/chat/xyz')

    expect(screen.getByRole('status').textContent).toBe('Abrindo a conversa…')
    expect(screen.queryByText('Preparando um exemplo…')).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: 'Cobrança do dia 5' })).toBeInTheDocument()
  })

  it('"Não achei essa conversa" só quando ela não existe (404)', async () => {
    store.loadThread.mockRejectedValueOnce(new ApiError(404, 'Conversa não encontrada.'))
    renderChat('/chat/xyz')

    expect(await screen.findByText('Não achei essa conversa')).toBeInTheDocument()
  })

  it('outra falha mostra "Não consegui abrir" e deixa tentar de novo', async () => {
    store.loadThread.mockRejectedValueOnce(new ApiError(0, 'Não consegui me conectar agora. Confira sua internet e tente de novo.'))
    renderChat('/chat/xyz')

    expect(await screen.findByText('Não consegui abrir essa conversa agora.')).toBeInTheDocument()
    expect(screen.queryByText('Não achei essa conversa')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))
    await waitFor(() => expect(store.loadThread).toHaveBeenCalledTimes(2))
    expect(screen.getByText('Abrindo a conversa…')).toBeInTheDocument()
  })
})

/** O que a entrada atual do histórico guarda (é o que volta quando a página recarrega). */
function HistoryState() {
  const { state } = useLocation()
  return <pre data-testid="history-state">{JSON.stringify(state ?? null)}</pre>
}

describe('Chat abrindo uma conversa nova', () => {
  const renderNew = (state: unknown) =>
    render(
      <MemoryRouter initialEntries={[{ pathname: '/chat/novo', state }]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        {routes()}
        <HistoryState />
      </MemoryRouter>,
    )

  it('o pedido que saiu fica marcado no histórico: recarregar a página não manda de novo', () => {
    renderNew({ text: 'Cobre quem atrasou todo dia 5' })

    expect(JSON.parse(screen.getByTestId('history-state').textContent ?? '')).toEqual({
      text: 'Cobre quem atrasou todo dia 5',
      started: true,
    })
    expect(store.createThread).toHaveBeenCalledTimes(1)
  })

  it('o pedido que veio do Início sai uma vez só, dá o título, e a conversa pronta troca o endereço', async () => {
    const created = deferred<Thread>()
    store.createThread.mockReturnValue(created.promise)
    renderNew({ text: 'Cobre quem atrasou todo dia 5' })

    expect(screen.getByRole('heading', { level: 1, name: 'Cobre quem atrasou todo dia 5' })).toBeInTheDocument()
    expect(store.createThread).toHaveBeenCalledExactlyOnceWith('Cobre quem atrasou todo dia 5')
    expect(screen.getByRole('status').textContent).toBe('Preparando um exemplo…')

    store.threads = { t1: thread('t1', 'Posso montar essa rotina.') }
    await act(async () => created.resolve(store.threads.t1))

    expect(await screen.findByText('Posso montar essa rotina.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: 'Conversa t1' })).toBeInTheDocument()
    expect(store.createThread).toHaveBeenCalledTimes(1)
  })

  it('com o modo estrito do React (o app roda nele, e os efeitos rodam duas vezes), o pedido sai uma vez só', () => {
    render(
      <StrictMode>
        <MemoryRouter
          initialEntries={[{ pathname: '/chat/novo', state: { text: 'Cobre quem atrasou todo dia 5' } }]}
          future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
        >
          {routes()}
        </MemoryRouter>
      </StrictMode>,
    )

    expect(store.createThread).toHaveBeenCalledExactlyOnceWith('Cobre quem atrasou todo dia 5')
    expect(screen.getByRole('status').textContent).toBe('Preparando um exemplo…')
  })

  it('recarregada depois do envio (ou sem pedido), volta para o Início sem mandar nada', async () => {
    renderNew({ text: 'Cobre quem atrasou todo dia 5', started: true })

    expect(await screen.findByRole('heading', { name: 'Início' })).toBeInTheDocument()
    expect(store.createThread).not.toHaveBeenCalled()
  })

  it('o pedido que veio de um áudio (no Início ou em Rotinas) sai marcado "por voz"', () => {
    renderNew({ text: 'Me lembre de pagar o freelancer sexta', via: 'voice' })

    expect(store.createThread).toHaveBeenCalledExactlyOnceWith('Me lembre de pagar o freelancer sexta', { via: 'voice' })
  })
})

const proposal = (overrides: Partial<Proposal>): Proposal => ({
  kind: 'connect',
  title: 'Conectar WhatsApp Business',
  steps: [],
  description: null,
  schedule: null,
  channel: null,
  connectorId: 'whatsapp',
  url: null,
  status: 'pending',
  ...overrides,
})

const routine = (overrides: Partial<Proposal> = {}) =>
  proposal({
    kind: 'automation',
    title: 'Cobrança mensal no dia 5',
    schedule: 'Todo dia 5, às 9h',
    channel: 'WhatsApp',
    steps: ['Encontro quem está com a mensalidade em aberto', 'Envio a mensagem com o boleto ou Pix'],
    connectorId: null,
    ...overrides,
  })

const siteRead = (overrides: Partial<Proposal> = {}) =>
  proposal({
    kind: 'brain',
    title: 'Montar o cérebro a partir do site',
    steps: ['Ler as páginas públicas', 'Separar serviços, preços e horários'],
    connectorId: null,
    url: 'https://www.clinicasorriso.com.br/servicos',
    ...overrides,
  })

// O cartão guarda o que está vivendo (a decisão a caminho, a nota da Luvela) pelo id da mensagem enquanto o app está
// aberto, e o módulo do chat vale para o arquivo inteiro: cada teste usa um id novo para não herdar o de outro.
let lastId = 0
function withProposal(p: Proposal) {
  const id = `m${++lastId}`
  store.threads = { abc: { id: 'abc', title: 'Cobrança', messages: [{ id, role: 'assistant', text: 'Posso ajudar.', proposal: p }] } }
  return id
}

/** O que a loja faz quando o servidor decide: a mensagem volta com o status novo. */
function setStatus(id: string, status: Proposal['status']) {
  const t = store.threads.abc
  store.threads = {
    abc: { ...t, messages: t.messages.map((m) => (m.id === id && m.proposal ? { ...m, proposal: { ...m.proposal, status } } : m)) },
  }
}

describe('Propostas no chat', () => {
  it('pedido de conexão sem a lista de conexões: leva às Conexões ou aceita um "Agora não"', async () => {
    const id = withProposal(proposal({}))
    store.decide.mockResolvedValue(null)
    renderChat()

    expect(screen.getByRole('button', { name: 'Ir para Conexões' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Agora não' }))

    expect(store.decide).toHaveBeenCalledExactlyOnceWith('abc', id, 'dismiss')
  })

  it('pedido de conexão: "Conectar" abre a folha de conectar ali mesmo, sem sair do chat', async () => {
    const whatsapp: Connector = {
      id: 'whatsapp',
      name: 'WhatsApp Business',
      description: 'Em breve, a Luvela vai atender pelo número oficial.',
      feeds: 'Canais e Clientes',
      connected: false,
      permission: 'approve',
      proOnly: true,
      comingSoon: false,
    }
    store.me = makeMe({ plan: 'pro' })
    withProposal(proposal({}))
    store.connectors = [whatsapp]
    renderChat()

    await userEvent.click(screen.getByRole('button', { name: 'Conectar WhatsApp Business' }))

    expect(screen.getByRole('dialog', { name: 'Conectar WhatsApp Business' })).toBeInTheDocument()
    expect(screen.getByRole('log', { name: 'Conversa com a Luvela' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ir para Conexões' })).not.toBeInTheDocument()
    expect(store.decide).not.toHaveBeenCalled()
  })

  it('com a ferramenta já conectada, "Pronto, conectei" dá a proposta como feita', async () => {
    const id = withProposal(proposal({}))
    store.connectors = [{ id: 'whatsapp', connected: true }]
    store.decide.mockResolvedValue(null)
    renderChat()

    await userEvent.click(screen.getByRole('button', { name: 'Pronto, conectei' }))

    expect(store.decide).toHaveBeenCalledExactlyOnceWith('abc', id, 'accept')
  })

  it('rotina no Grátis: "Ativar no plano Pro" e também "Agora não"', async () => {
    const id = withProposal(routine())
    store.decide.mockResolvedValue(null)
    renderChat()

    expect(screen.getByRole('link', { name: /Ativar no plano Pro/ })).toHaveAttribute('href', '/planos')
    await userEvent.click(screen.getByRole('button', { name: 'Agora não' }))
    expect(store.decide).toHaveBeenCalledExactlyOnceWith('abc', id, 'dismiss')
  })

  it('no celular, as duas decisões são pílulas iguais de 44 px lado a lado; no computador, o par compacto', () => {
    store.me = makeMe({ plan: 'pro' })
    withProposal(routine())
    renderChat()

    for (const name of ['Aprovar', 'Agora não']) {
      expect(screen.getByRole('button', { name })).toHaveClass('min-h-11', 'flex-1', 'min-w-fit', 'sm:flex-none')
    }
    // "Agora não" é uma pílula de contorno no celular e volta a ser discreto no computador.
    expect(screen.getByRole('button', { name: 'Agora não' })).toHaveClass('rounded-full', 'ring-1', 'sm:ring-0')
  })
})

describe('O que está em jogo, antes de decidir', () => {
  it.each([
    {
      kind: 'rotina',
      p: routine(),
      me: { plan: 'pro' },
      line: 'Eu guardo em Rotinas, e você pausa quando quiser.',
    },
    {
      kind: 'leitura do site',
      p: siteRead(),
      me: { agentMode: 'ai' },
      line: 'Eu só leio o site, não mudo nada nele.',
    },
    {
      kind: 'leitura do site no modo demonstração (só guarda o link)',
      p: siteRead(),
      me: { agentMode: 'demo' },
      line: 'Por enquanto eu só guardo o link. Nada muda no seu site.',
    },
    {
      kind: 'conexão',
      p: proposal({}),
      me: {},
      line: 'Você muda a permissão ou desconecta quando quiser.',
    },
  ] satisfies { kind: string; p: Proposal; me: Partial<Me>; line: string }[])('$kind: uma linha verdadeira, acima dos botões', ({ p, me, line }) => {
    store.me = makeMe(me)
    withProposal(p)
    renderChat()

    const stake = screen.getByText(line)
    const later = screen.getByRole('button', { name: 'Agora não' })
    expect(stake.compareDocumentPosition(later) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('rotina no Grátis não promete nada: o botão já diz que ela é do Pro', () => {
    withProposal(routine())
    renderChat()

    expect(screen.queryByText(/pausa quando quiser/)).not.toBeInTheDocument()
  })

  it('depois de decidida, a linha some junto com os botões', () => {
    store.me = makeMe({ plan: 'pro' })
    withProposal(routine({ status: 'accepted' }))
    renderChat()

    expect(screen.queryByText(/pausa quando quiser/)).not.toBeInTheDocument()
  })
})

describe('Proposta decidida vira um recibo', () => {
  it('rotina aprovada: "Rotina salva", a agenda, o canal e o link para Rotinas (ela ainda não roda sozinha)', () => {
    store.me = makeMe({ plan: 'pro' })
    withProposal(routine({ status: 'accepted' }))
    renderChat()

    const link = screen.getByRole('link', { name: 'Ver em Rotinas' })
    expect(link).toHaveAttribute('href', '/rotinas')
    expect(link.closest('[data-anchor]')).toHaveTextContent('Rotina salva · Todo dia 5, às 9h · WhatsApp')
    // O detalhe aparece uma vez só, no recibo; os passos se recolheram.
    expect(screen.getAllByText(/Todo dia 5, às 9h/)).toHaveLength(1)
    // Cada "·" fica junto do que vem depois (espaço que não quebra): no celular, ele não sobra no fim da linha.
    const nbsp = String.fromCharCode(160)
    expect(screen.getByText(/Todo dia 5, às 9h/).textContent).toBe(` ·${nbsp}Todo dia 5, às 9h ·${nbsp}WhatsApp`)
    expect(screen.queryByText('Envio a mensagem com o boleto ou Pix')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Aprovar' })).not.toBeInTheDocument()
    expect(screen.queryByText(/ativada/i)).not.toBeInTheDocument()
  })

  it('leitura do site aprovada: o endereço do jeito que o dono fala e o link para o Cérebro', () => {
    withProposal(siteRead({ status: 'accepted' }))
    renderChat()

    const link = screen.getByRole('link', { name: 'Ver no Cérebro' })
    expect(link).toHaveAttribute('href', '/cerebro')
    expect(link.closest('[data-anchor]')).toHaveTextContent('Site adicionado ao Cérebro · clinicasorriso.com.br')
    expect(screen.queryByText('Ler as páginas públicas')).not.toBeInTheDocument()
  })

  it('conexão feita leva a Conexões', () => {
    withProposal(proposal({ status: 'accepted' }))
    renderChat()

    const link = screen.getByRole('link', { name: 'Ver em Conexões' })
    expect(link).toHaveAttribute('href', '/conexoes')
    // Conectar, hoje, guarda a permissão: o recibo não diz que a ligação foi feita.
    expect(link.closest('[data-anchor]')).toHaveTextContent('Permissão guardada')
  })

  it('descartada: fica só o título apagado e "Descartado", sem passos, botões ou link', () => {
    withProposal(routine({ status: 'dismissed' }))
    renderChat()

    expect(screen.getByText('Cobrança mensal no dia 5')).toHaveClass('text-mira-muted')
    expect(screen.getByText('Descartado')).toBeInTheDocument()
    expect(screen.queryByText(/Todo dia 5/)).not.toBeInTheDocument()
    expect(screen.queryByText('Envio a mensagem com o boleto ou Pix')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Agora não' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /^Ver / })).not.toBeInTheDocument()
  })

  it('ao aprovar, a Luvela diz a tarefa; quando o servidor responde, os passos se recolhem e fica o recibo com a nota', async () => {
    store.me = makeMe({ agentMode: 'ai' })
    const id = withProposal(siteRead())
    const reading = deferred<string | null>()
    store.decide.mockReturnValue(reading.promise)
    const view = renderChat()

    await userEvent.click(screen.getByRole('button', { name: 'Pode fazer' }))

    const working = screen.getByRole('status')
    expect(working.textContent).toBe('Lendo seu site…')
    expect(working).toHaveFocus()
    expect(screen.queryByText('Fazendo…')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Pode fazer' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Agora não' })).not.toBeInTheDocument()

    // A loja já trocou o status, mas o pedido ainda não voltou: a Luvela continua trabalhando, sem recibo pela metade.
    setStatus(id, 'accepted')
    view.rerender()
    expect(screen.getByRole('status').textContent).toBe('Lendo seu site…')
    expect(screen.queryByRole('link', { name: 'Ver no Cérebro' })).not.toBeInTheDocument()

    await act(async () => reading.resolve('Li o site e guardei 5 informações novas no cérebro.'))

    const link = await screen.findByRole('link', { name: 'Ver no Cérebro' })
    const receipt = link.closest('[data-anchor]')
    expect(receipt).toHaveTextContent('Li o site e guardei 5 informações novas no cérebro · clinicasorriso.com.br')
    await waitFor(() => expect(screen.queryByText('Ler as páginas públicas')).not.toBeInTheDocument())
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
    // Quem decidiu pelo teclado continua no cartão, não volta para o começo da página.
    expect(receipt).toHaveFocus()
  })

  it('quem foi escrever na caixa enquanto a Luvela trabalhava continua na caixa quando o recibo chega', async () => {
    store.me = makeMe({ agentMode: 'ai' })
    const id = withProposal(siteRead())
    const reading = deferred<string | null>()
    store.decide.mockReturnValue(reading.promise)
    const view = renderChat()

    await userEvent.click(screen.getByRole('button', { name: 'Pode fazer' }))
    await userEvent.click(box())
    setStatus(id, 'accepted')
    view.rerender()
    await act(async () => reading.resolve(null))

    expect(await screen.findByRole('link', { name: 'Ver no Cérebro' })).toBeInTheDocument()
    expect(box()).toHaveFocus()
  })

  it('depois do "Agora não", o foco fica no cartão recolhido', async () => {
    store.me = makeMe({ plan: 'pro' })
    const id = withProposal(routine())
    const answer = deferred<null>()
    store.decide.mockReturnValue(answer.promise)
    const view = renderChat()

    await userEvent.click(screen.getByRole('button', { name: 'Agora não' }))
    setStatus(id, 'dismissed')
    view.rerender()
    await act(async () => answer.resolve(null))

    expect(screen.getByText('Descartado').parentElement).toHaveFocus()
  })
})

describe('A Luvela trabalhando numa proposta', () => {
  it.each([
    { kind: 'leitura do site', p: siteRead(), me: { agentMode: 'ai' }, button: 'Pode fazer', label: 'Lendo seu site…' },
    {
      kind: 'leitura no modo demonstração',
      p: siteRead(),
      me: { agentMode: 'demo' },
      button: 'Pode fazer',
      label: 'Guardando o link…',
    },
    { kind: 'rotina', p: routine(), me: { plan: 'pro' }, button: 'Aprovar', label: 'Salvando a rotina…' },
    { kind: 'conexão já feita', p: proposal({}), me: {}, button: 'Pronto, conectei', label: 'Salvando…' },
  ] satisfies { kind: string; p: Proposal; me: Partial<Me>; button: string; label: string }[])(
    '$kind: diz a tarefa em vez de "Fazendo…"',
    async ({ p, me, button, label }) => {
      store.me = makeMe(me)
      store.connectors = [{ id: 'whatsapp', connected: true }]
      withProposal(p)
      store.decide.mockImplementation(never)
      renderChat()

      await userEvent.click(screen.getByRole('button', { name: button }))

      expect(screen.getByRole('status').textContent).toBe(label)
      expect(screen.queryByRole('button', { name: button })).not.toBeInTheDocument()
    },
  )

  it('"Agora não" a caminho só desliga os botões: o principal não finge que está fazendo algo', async () => {
    store.me = makeMe({ plan: 'pro' })
    withProposal(routine())
    store.decide.mockImplementation(never)
    renderChat()

    await userEvent.click(screen.getByRole('button', { name: 'Agora não' }))

    expect(screen.getByRole('button', { name: 'Aprovar' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Agora não' })).toBeDisabled()
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('quem sai da conversa e volta continua vendo a Luvela trabalhar, e não os botões de novo', async () => {
    store.me = makeMe({ agentMode: 'ai' })
    withProposal(siteRead())
    store.decide.mockImplementation(never)
    renderChat()

    await userEvent.click(screen.getByRole('button', { name: 'Pode fazer' }))
    await userEvent.click(screen.getByRole('link', { name: 'Ir para o Início' }))
    expect(await screen.findByRole('heading', { name: 'Início' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('link', { name: 'Voltar para a conversa' }))

    expect((await screen.findByRole('status')).textContent).toBe('Lendo seu site…')
    expect(screen.queryByRole('button', { name: 'Pode fazer' })).not.toBeInTheDocument()
    expect(store.decide).toHaveBeenCalledTimes(1)
  })

  it('a leitura que falha volta aos botões, com o motivo e o caminho para tentar de novo', async () => {
    store.me = makeMe({ agentMode: 'ai' })
    withProposal(siteRead())
    store.decide.mockRejectedValueOnce(new ApiError(502, 'Não consegui ler o site agora. Tente de novo daqui a pouco.'))
    renderChat()

    await userEvent.click(screen.getByRole('button', { name: 'Pode fazer' }))

    expect((await screen.findByRole('alert')).textContent).toBe('Não consegui ler o site agora. Tente de novo daqui a pouco.')
    expect(screen.getByRole('button', { name: 'Pode fazer' })).toHaveFocus()
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })
})

describe('O tempo passando enquanto a Luvela trabalha', () => {
  // Relógio falso só para a hora e o contador (setInterval). O setTimeout continua de verdade: a Testing Library espera
  // por ele entre um gesto e outro, e as animações seguem o quadro de verdade.
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] })
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  const tick = (ms: number) =>
    act(() => {
      vi.advanceTimersByTime(ms)
    })

  it('depois de uns 8 s, a espera mostra o tempo, escondido do leitor de tela', async () => {
    store.me = makeMe({ plan: 'pro', agentMode: 'ai' })
    renderChat()

    await userEvent.type(box(), 'Oi{Enter}')
    const status = screen.getByRole('status')

    tick(7000)
    expect(status.textContent).toBe('Pensando a fundo…')

    tick(5000)
    expect(within(status).getByText('· 12 s')).toHaveAttribute('aria-hidden', 'true')

    tick(63_000)
    expect(within(status).getByText('· 1 min 15 s')).toBeInTheDocument()
  })

  it('no cartão, a leitura do site mostra a tarefa e o tempo', async () => {
    store.me = makeMe({ agentMode: 'ai' })
    withProposal(siteRead())
    store.decide.mockImplementation(never)
    renderChat()

    await userEvent.click(screen.getByRole('button', { name: 'Pode fazer' }))
    tick(12_000)

    const status = screen.getByRole('status')
    expect(status.textContent).toBe('Lendo seu site… · 12 s')
    expect(within(status).getByText('· 12 s')).toHaveAttribute('aria-hidden', 'true')
  })
})

describe('Chat trocando de conversa', () => {
  it('o erro da conversa A não aparece na conversa B', async () => {
    store.threads = { a: thread('a', 'Conversa A aqui.'), b: thread('b', 'Conversa B aqui.') }
    store.sendMessage.mockRejectedValueOnce(new ApiError(502, 'A IA está ocupada agora.'))
    renderChat('/chat/a')

    await userEvent.type(box(), 'Oi{Enter}')
    expect(await screen.findByRole('alert')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('link', { name: 'Chat B' }))

    expect(await screen.findByText('Conversa B aqui.')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(screen.queryByText('Oi')).not.toBeInTheDocument()
  })

  it('depois de uma conversa que não existe, a próxima abre normalmente', async () => {
    store.threads = { y: thread('y', 'Conversa Y aqui.') }
    store.loadThread.mockRejectedValueOnce(new ApiError(404, 'Conversa não encontrada.'))
    renderChat('/chat/x')
    expect(await screen.findByText('Não achei essa conversa')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('link', { name: 'Chat Y' }))

    expect(await screen.findByText('Conversa Y aqui.')).toBeInTheDocument()
    expect(screen.queryByText('Não achei essa conversa')).not.toBeInTheDocument()
  })
})
