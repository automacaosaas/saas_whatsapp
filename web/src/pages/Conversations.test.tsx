import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { StrictMode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { seedConversations } from '../lib/seed'
import { StoreProvider, useStore } from '../lib/store'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred, sleep } from '../test/deferred'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Conversations } from './Conversations'

const offline = { status: 502, body: { detail: 'A IA está ocupada agora.' } }
// As conversas de exemplo moram no navegador, nesta chave da loja.
const DEMO_KEY = 'mira-demo-conversations-v2'

type AssistBody = { customerName: string; messages: { from: string; text: string }[] }

/** O servidor responde por cliente; quem não está no mapa recebe uma resposta genérica. */
const replies = (byCustomer: Record<string, string>) => (body: unknown) => ({
  body: { reply: byCustomer[(body as AssistBody).customerName] ?? 'Oi! Já te respondo.' },
})

/** Pedidos de resposta para um cliente (a Luvela também responde quem já estava esperando nas outras conversas). */
const assistCalls = (api: ReturnType<typeof mockApi>, customerName: string) =>
  api
    .called('POST', '/api/assist/reply')
    .map((c) => c.body as AssistBody)
    .filter((b) => b.customerName === customerName)

/** O que aparece na conversa aberta (a lista ao lado repete a última mensagem). */
const phone = (name: string) => within(screen.getByRole('log', { name: `Conversa com ${name}` }))

const customers = ['Mariana Souza', 'Carlos Lima', 'Ana Beatriz']
const row = (name: string) => screen.getByRole('button', { name: new RegExp(name) })
const rowNames = () =>
  screen
    .getAllByRole('button', { name: new RegExp(customers.join('|')) })
    .map((b) => customers.find((name) => b.textContent?.includes(name)))

function renderPhone(conversationId: string, { strict = false } = {}) {
  const ui = (
    <StoreProvider>
      <Conversations />
    </StoreProvider>
  )
  renderAt(strict ? <StrictMode>{ui}</StrictMode> : ui, `/conversas?c=${conversationId}`)
}

function renderList() {
  renderAt(
    <StoreProvider>
      <Conversations />
    </StoreProvider>,
    '/conversas',
  )
}

beforeEach(() => {
  // As conversas de demonstração moram no navegador: cada teste começa das de exemplo.
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('Conversas: a lista', () => {
  it('diz um estado por conversa, e só "Precisa de você" chama a atenção', async () => {
    mockApi({ ...workspaceRoutes(), 'POST /api/assist/reply': replies({ 'Carlos Lima': 'Vou confirmar com a equipe e já te falo!' }) })
    renderList()

    expect(within(row('Ana Beatriz')).getByText('Precisa de você')).toHaveClass('text-luvela-atencao-texto')
    expect(within(row('Ana Beatriz')).getByText('· Dúvida')).toBeInTheDocument()
    expect(within(row('Mariana Souza')).getByText('Luvela cuidando')).toHaveClass('text-mira-muted')
    // Carlos chegou esperando numa conversa da Luvela: ela responde assim que as conversas abrem.
    expect(within(row('Carlos Lima')).getByText('Luvela respondendo…')).toBeInTheDocument()
    expect(await within(row('Carlos Lima')).findByText('Luvela cuidando')).toBeInTheDocument()
    expect(within(row('Carlos Lima')).getByText('Vou confirmar com a equipe e já te falo!')).toBeInTheDocument()
    // Sem contador de não lidas nas linhas: o que a Luvela já respondeu não chama você.
    expect(within(row('Mariana Souza')).queryByText('2')).not.toBeInTheDocument()
  })

  it('o filtro "Precisam de você" mostra só quem espera por você, e esvazia quando você responde', async () => {
    mockApi({ ...workspaceRoutes(), 'POST /api/assist/reply': replies({}) })
    renderList()
    const forYou = screen.getByRole('button', { name: /^Precisam de você/ })

    expect(screen.getByRole('group', { name: 'Filtrar conversas' })).toContainElement(forYou)
    expect(forYou).toHaveAccessibleName('Precisam de você 1')
    expect(screen.getByRole('button', { name: 'Todas' })).toHaveAttribute('aria-pressed', 'true')
    expect(forYou).toHaveClass('min-h-11')

    await userEvent.click(forYou)

    expect(forYou).toHaveAttribute('aria-pressed', 'true')
    expect(rowNames()).toEqual(['Ana Beatriz'])

    await userEvent.click(row('Ana Beatriz'))
    await userEvent.type(screen.getByRole('textbox', { name: 'Mensagem para o cliente' }), 'Aceitamos sim, Ana!')
    await userEvent.click(screen.getByRole('button', { name: 'Enviar' }))

    // Aberta, ela continua na lista (nada some de repente), já com o estado novo.
    expect(within(row('Ana Beatriz')).getByText('Você respondeu')).toBeInTheDocument()
    expect(row('Ana Beatriz')).toHaveAttribute('aria-current', 'true')

    await userEvent.click(screen.getByRole('button', { name: 'Voltar para a lista' }))

    expect(screen.getByText('Ninguém está esperando por você agora.')).toBeInTheDocument()
    expect(screen.getByText('Quando um cliente precisar de você, a conversa aparece aqui.')).toBeInTheDocument()
    expect(forYou).toHaveAccessibleName('Precisam de você')

    await userEvent.click(screen.getByRole('button', { name: 'Todas' }))
    expect(rowNames()).toHaveLength(3)
  })

  it('as conversas de exemplo ficam marcadas como exemplo, mesmo com o WhatsApp ligado em Conexões', async () => {
    const whatsapp = {
      id: 'whatsapp',
      name: 'WhatsApp Business',
      description: '',
      feeds: '',
      connected: true,
      permission: 'approve',
      proOnly: true,
      comingSoon: false,
    }
    mockApi({ ...workspaceRoutes(), 'GET /api/connections': { body: { connectors: [whatsapp] } } })
    renderList()

    expect(await screen.findByText(/Estas conversas são um exemplo para você ver como eu atendo/)).toBeInTheDocument()
    const rows = screen.getAllByRole('button', { name: /Mariana Souza|Carlos Lima|Ana Beatriz/ })
    expect(rows).toHaveLength(3)
    for (const r of rows) expect(within(r).getByText('Exemplo')).toBeInTheDocument()
  })

  it('o exemplo não inventa horário marcado, Pix nem lembrete: toda conversa começa pelo cliente', () => {
    for (const c of seedConversations) {
      expect(c.messages[0].from).toBe('customer')
      const mira = c.messages
        .filter((m) => m.from === 'agent')
        .map((m) => m.text)
        .join(' ')
      expect(mira).not.toMatch(/agendado|Temos às|Pix copia|lembrar|vence/i)
    }
  })
})

describe('Conversas: quem responde', () => {
  it('um só controle, no cabeçalho, e a troca fica escrita na conversa', async () => {
    mockApi({ ...workspaceRoutes(), 'POST /api/assist/reply': replies({}) })
    renderPhone('c1')
    const log = screen.getByRole('log', { name: 'Conversa com Mariana Souza' })

    expect(screen.getByText('A Luvela está respondendo')).toBeInTheDocument()
    // Com a Luvela respondendo, não há caixa de mensagem nem os controles antigos.
    expect(screen.queryByRole('textbox', { name: 'Mensagem para o cliente' })).not.toBeInTheDocument()
    expect(screen.queryByText(/Manual/)).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Assumir conversa' })).not.toBeInTheDocument()

    const control = screen.getByRole('button', { name: 'Assumir' })
    expect(control).toHaveClass('min-h-11')
    await userEvent.click(control)

    expect(screen.getByText('Você está respondendo')).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Mensagem para o cliente' })).toBeInTheDocument()
    expect(log.lastElementChild?.textContent).toMatch(/^Você assumiu a conversa · \d{2}:\d{2}$/)
    // O mesmo botão agora devolve: um controle só.
    expect(screen.getAllByRole('button', { name: /^(Assumir|Devolver para a Luvela)$/ })).toEqual([control])
    expect(control).toHaveTextContent('Devolver para a Luvela')

    await userEvent.click(control)

    expect(screen.getByText('A Luvela está respondendo')).toBeInTheDocument()
    expect(screen.queryByRole('textbox', { name: 'Mensagem para o cliente' })).not.toBeInTheDocument()
    expect(log.lastElementChild?.textContent).toMatch(/^A Luvela voltou a responder · \d{2}:\d{2}$/)
    expect(phone('Mariana Souza').getAllByText(/ · \d{2}:\d{2}$/)).toHaveLength(2)
  })

  it('pedir de novo o mesmo controle não escreve nada na conversa', async () => {
    mockApi(workspaceRoutes())
    let current: ReturnType<typeof useStore> | null = null
    function Probe() {
      current = useStore()
      return null
    }
    render(
      <StoreProvider>
        <Probe />
      </StoreProvider>,
    )
    const events = () => current!.conversations.find((c) => c.id === 'c1')?.events ?? []

    act(() => current!.setControl('c1', 'agent'))
    expect(events()).toEqual([])

    // Dois toques seguidos (antes de a tela mudar) valem por um.
    act(() => {
      current!.setControl('c1', 'human')
      current!.setControl('c1', 'human')
    })
    expect(events()).toEqual([{ id: expect.any(String), control: 'human', time: expect.stringMatching(/^\d{2}:\d{2}$/), after: 'm4' }])
    // A troca não vira mensagem: nada dela vai para o cliente nem para o servidor.
    expect(current!.conversations.find((c) => c.id === 'c1')?.messages).toEqual(seedConversations[0].messages)
  })

  it('assumir enquanto a Luvela escreve: ela não envia, e manda a mesma resposta se a conversa voltar para ela', async () => {
    const reply = deferred<Reply>()
    const api = mockApi({
      ...workspaceRoutes(),
      'POST /api/assist/reply': (body) => ((body as AssistBody).customerName === 'Carlos Lima' ? reply.promise : { body: { reply: 'Oi!' } }),
    })
    renderPhone('c2')

    expect(phone('Carlos Lima').getByRole('status')).toHaveTextContent('A Luvela está escrevendo')
    await userEvent.click(screen.getByRole('button', { name: 'Assumir' }))
    // Os pontinhos somem: com você no controle, a Luvela não envia nada.
    expect(phone('Carlos Lima').queryByRole('status')).not.toBeInTheDocument()

    reply.resolve({ body: { reply: 'Pode sim, Carlos! Vou confirmar a chave com a equipe.' } })
    // A resposta que ela escrevia vira a sugestão para você, sem novo pedido.
    expect(await screen.findByText('Pode sim, Carlos! Vou confirmar a chave com a equipe.')).toBeInTheDocument()
    await act(() => sleep(800))
    expect(phone('Carlos Lima').queryByText('Pode sim, Carlos! Vou confirmar a chave com a equipe.')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Devolver para a Luvela' }))

    expect(await phone('Carlos Lima').findByText('Pode sim, Carlos! Vou confirmar a chave com a equipe.')).toBeInTheDocument()
    expect(assistCalls(api, 'Carlos Lima')).toHaveLength(1)
  })

  it('abrir a conversa rola só a conversa, sem esconder o voltar e quem responde', () => {
    const scrollIntoView = vi.spyOn(Element.prototype, 'scrollIntoView')
    const scrollTo = vi.spyOn(Element.prototype, 'scrollTo')
    mockApi(workspaceRoutes())
    renderPhone('c1')

    const log = screen.getByRole('log', { name: 'Conversa com Mariana Souza' })
    expect(scrollTo.mock.contexts).toContain(log)
    expect(scrollIntoView).not.toHaveBeenCalled()
    const header = screen.getByRole('button', { name: 'Voltar para a lista' }).closest('header')
    expect(header).toHaveClass('sticky', 'top-0')
    expect(header).toContainElement(screen.getByRole('button', { name: 'Assumir' }))
  })
})

describe('Conversas: a Luvela responde', () => {
  it('conversa da Luvela que já termina com o cliente esperando: ela responde uma vez ao abrir, mesmo no StrictMode', async () => {
    const api = mockApi({
      ...workspaceRoutes(),
      'POST /api/assist/reply': replies({ 'Carlos Lima': 'Vou confirmar com a equipe as formas de pagamento!' }),
    })
    renderPhone('c2', { strict: true })

    expect(phone('Carlos Lima').getByText('Oi! Posso pagar a mensalidade no Pix?')).toBeInTheDocument()
    expect(phone('Carlos Lima').getByRole('status')).toHaveTextContent('A Luvela está escrevendo')
    expect(await phone('Carlos Lima').findByText('Vou confirmar com a equipe as formas de pagamento!')).toBeInTheDocument()

    // Tempo de uma segunda resposta aparecer, se houvesse.
    await act(() => sleep(800))
    expect(phone('Carlos Lima').getAllByText('Vou confirmar com a equipe as formas de pagamento!')).toHaveLength(1)
    expect(assistCalls(api, 'Carlos Lima')).toEqual([
      { customerName: 'Carlos Lima', messages: [{ from: 'customer', text: 'Oi! Posso pagar a mensalidade no Pix?' }] },
    ])
  })

  it('com a Luvela no controle, ela responde o cliente mesmo com o servidor fora', async () => {
    const api = mockApi({ ...workspaceRoutes(), 'POST /api/assist/reply': offline })
    renderPhone('c1')
    // Ao abrir, a Luvela responde o Carlos, que já esperava, e o id dessa resposta também sai do Math.random. Ela
    // assenta antes do sorteio fixo abaixo: senão, numa máquina carregada, a resposta dele levava o 0 e a mensagem
    // simulada saía outra.
    expect(await within(row('Carlos Lima')).findByText('Luvela cuidando')).toBeInTheDocument()

    vi.spyOn(Math, 'random').mockReturnValueOnce(0) // a primeira mensagem de exemplo: "Qual o valor da limpeza?"
    await userEvent.click(screen.getByRole('button', { name: 'Testar: simular mensagem do cliente' }))

    expect(phone('Mariana Souza').getByText('Qual o valor da limpeza?')).toBeInTheDocument()
    expect(phone('Mariana Souza').getByText(/Luvela · Resposta rápida/)).toBeInTheDocument()
    expect(await phone('Mariana Souza').findByText('Vou confirmar o valor com a equipe e já te falo 🙂')).toBeInTheDocument()
    expect(assistCalls(api, 'Mariana Souza')).toHaveLength(1)
    expect(assistCalls(api, 'Mariana Souza')[0]).toMatchObject({
      customerName: 'Mariana Souza',
      messages: expect.arrayContaining([{ from: 'customer', text: 'Qual o valor da limpeza?' }]),
    })
  })

  it('o teste de simular mensagem só aparece enquanto as conversas são de exemplo', () => {
    const real = { ...seedConversations[0], id: 'r1', demo: false }
    localStorage.setItem(DEMO_KEY, JSON.stringify([real]))
    mockApi(workspaceRoutes())
    renderPhone('r1')

    expect(screen.getByRole('log', { name: 'Conversa com Mariana Souza' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /simular mensagem/i })).not.toBeInTheDocument()
  })

  it('a resposta que chega depois de sair não vai para a próxima conta do aparelho', async () => {
    const reply = deferred<Reply>()
    let signedOut = false
    const api = mockApi({
      ...workspaceRoutes(),
      // O pedido feito antes de sair ainda volta com a resposta; depois de sair, o servidor recusa (sem sessão).
      'POST /api/assist/reply': () => (signedOut ? { status: 401, body: { detail: 'Faça login para continuar.' } } : reply.promise),
      'POST /api/auth/logout': () => {
        signedOut = true
        return { status: 204 }
      },
    })
    let current: ReturnType<typeof useStore> | null = null
    // Como no app: a tela de Conversas só existe com alguém dentro.
    function Gate() {
      current = useStore()
      return current.me ? <Conversations /> : <p>Sem conta</p>
    }
    renderAt(
      <StoreProvider>
        <Gate />
      </StoreProvider>,
      '/conversas?c=c2',
    )
    // A conversa só aparece depois que a conta abre; aí a Luvela já está escrevendo para o Carlos.
    expect(await screen.findByRole('status')).toHaveTextContent('A Luvela está escrevendo')
    expect(phone('Carlos Lima').getByRole('status')).toBeInTheDocument()

    await act(() => current!.signOut())
    expect(screen.getByText('Sem conta')).toBeInTheDocument()
    reply.resolve({ body: { reply: 'Resposta escrita para a conta anterior' } })
    await act(() => sleep(800))

    expect(api.called('POST', '/api/auth/logout')).toHaveLength(1)
    expect(JSON.stringify(current!.conversations)).not.toContain('Resposta escrita para a conta anterior')
    expect(current!.conversations).toEqual(seedConversations)
  })
})

describe('Conversas: a sugestão da Luvela', () => {
  it('vem do servidor com um pedido só; "Usar" põe o texto na caixa e quem envia é você', async () => {
    const api = mockApi({ ...workspaceRoutes(), 'POST /api/assist/reply': replies({ 'Ana Beatriz': 'Aceitamos sim, Ana! 💳' }) })
    renderPhone('c3')

    expect(await screen.findByText('Aceitamos sim, Ana! 💳')).toBeInTheDocument()
    expect(screen.getByText('Sugestão da Luvela')).toBeInTheDocument()
    // No modo demonstração a sugestão segue regras fixas: pedir outra traria a mesma.
    expect(screen.queryByRole('button', { name: 'Outra' })).not.toBeInTheDocument()

    const use = screen.getByRole('button', { name: 'Usar' })
    expect(use).toHaveClass('min-h-11')
    await userEvent.click(use)

    const box = screen.getByRole('textbox', { name: 'Mensagem para o cliente' }) as HTMLInputElement
    expect(box).toHaveValue('Aceitamos sim, Ana! 💳')
    expect(box).toHaveFocus()
    expect(box.selectionStart).toBe('Aceitamos sim, Ana! 💳'.length)
    expect(screen.queryByText('Sugestão da Luvela')).not.toBeInTheDocument()
    // Nada saiu ainda: só você envia.
    expect(phone('Ana Beatriz').queryByText('Aceitamos sim, Ana! 💳')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Enviar' }))

    expect(phone('Ana Beatriz').getByText('Aceitamos sim, Ana! 💳')).toBeInTheDocument()
    expect(box).toHaveValue('')
    expect(assistCalls(api, 'Ana Beatriz')).toEqual([
      { customerName: 'Ana Beatriz', messages: [{ from: 'customer', text: 'Vocês aceitam cartão em 3x?' }] },
    ])
  })

  it('se o servidor falhar, a sugestão sai das regras locais (sem inventar condições)', async () => {
    mockApi({ ...workspaceRoutes(), 'POST /api/assist/reply': offline })
    renderPhone('c3')

    expect(await screen.findByText(/Vou confirmar com a equipe as condições no cartão e já te falo/)).toBeInTheDocument()
  })

  it('"Outra" pede uma nova (com a IA ligada), e é ela que a Luvela envia se a conversa voltar para ela', async () => {
    let round = 0
    const api = mockApi({
      ...workspaceRoutes(makeMe({ agentMode: 'ai' })),
      'POST /api/assist/reply': (body) => {
        if ((body as AssistBody).customerName !== 'Ana Beatriz') return { body: { reply: 'Oi!' } }
        round += 1
        return { body: { reply: round === 1 ? 'Primeira sugestão' : 'Segunda sugestão' } }
      },
    })
    renderPhone('c3')

    expect(await screen.findByText('Primeira sugestão')).toBeInTheDocument()
    await userEvent.click(await screen.findByRole('button', { name: 'Outra' }))

    expect(await screen.findByText('Segunda sugestão')).toBeInTheDocument()
    expect(screen.queryByText('Primeira sugestão')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Devolver para a Luvela' }))

    expect(await phone('Ana Beatriz').findByText('Segunda sugestão')).toBeInTheDocument()
    expect(phone('Ana Beatriz').getByText(/^A Luvela voltou a responder · \d{2}:\d{2}$/)).toBeInTheDocument()
    expect(assistCalls(api, 'Ana Beatriz')).toHaveLength(2)
    // A linha da troca é só para o dono: nunca vai para o servidor.
    expect(JSON.stringify(api.calls)).not.toMatch(/assumiu|voltou a responder/)
  })
})
