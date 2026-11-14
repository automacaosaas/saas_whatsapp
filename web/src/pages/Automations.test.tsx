import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Automation, Connector, Me, Reminder, UsageMeter, Watch } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { makeMe, makeMeter } from '../test/fixtures'
import { iso, makeReminder, sp } from '../test/reminders'
import { renderAt } from '../test/utils'
import { Automations } from './Automations'

const state = vi.hoisted(() => ({
  me: null as Me | null,
  meter: null as UsageMeter | null,
  automations: [] as Automation[],
  connectors: [] as Connector[],
  toggleAutomation: vi.fn(),
  watch: null as Watch | null,
  refreshNotices: vi.fn(),
}))

vi.mock('../lib/store', () => ({ useStore: () => state }))

function routine(overrides: Partial<Automation> = {}): Automation {
  return {
    id: 'a1',
    title: 'Cobrar mensalidades atrasadas',
    description: 'Lembra quem está com a mensalidade atrasada.',
    schedule: 'Todo dia 5',
    channel: 'WhatsApp',
    active: true,
    connectorId: 'whatsapp',
    blockedBy: null,
    ...overrides,
  }
}

function whatsapp(overrides: Partial<Connector> = {}): Connector {
  return {
    id: 'whatsapp',
    name: 'WhatsApp Business',
    description: '',
    feeds: 'Canais e Clientes',
    connected: true,
    permission: 'approve',
    proOnly: true,
    comingSoon: false,
    ...overrides,
  }
}

/** Mostra o pedido que a tela levou para o chat novo. */
function NewChat() {
  const location = useLocation()
  return <output data-testid="new-chat">{JSON.stringify(location.state)}</output>
}

function renderRoutines(path = '/rotinas') {
  return renderAt(
    <Routes>
      <Route path="/rotinas" element={<Automations />} />
      <Route path="/chat/novo" element={<NewChat />} />
    </Routes>,
    path,
  )
}

interface RemindersServer {
  /** Os lembretes abertos que o GET devolve (as rotas do teste mudam a lista, como o servidor). */
  open: Reminder[]
  api: ReturnType<typeof mockApi>
}

/** O servidor dos lembretes: a lista aberta e o que as rotas fazem com ela. */
function remindersServer(list: Reminder[], extra: Record<string, Reply | ((body: unknown) => Reply)> = {}): RemindersServer {
  const server = { open: list } as RemindersServer
  server.api = mockApi({ 'GET /api/reminders': (): Reply => ({ body: { reminders: server.open } }), ...extra })
  return server
}

const row = (title: string) => screen.getByText(title).closest('div.rounded-2xl') as HTMLElement

beforeEach(() => {
  state.me = makeMe({ plan: 'pro' })
  state.meter = null
  state.automations = [routine()]
  state.connectors = [whatsapp()]
  state.toggleAutomation = vi.fn()
  state.watch = null
  state.refreshNotices = vi.fn()
  remindersServer([])
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('Rotinas', () => {
  it('diz com honestidade que as rotinas ainda não rodam sozinhas', () => {
    renderRoutines()

    expect(
      screen.getByText(/Por enquanto eu guardo e organizo cada rotina aqui. Elas começam a rodar quando o WhatsApp estiver conectado de verdade./),
    ).toBeInTheDocument()
    expect(screen.queryByText(/cumpro sozinha/)).not.toBeInTheDocument()
  })

  it('cada rotina tem uma linha de estado só: a agenda em palavras, sem repetir a chave nem inventar execução', () => {
    renderRoutines()

    const card = row('Cobrar mensalidades atrasadas')
    expect(within(card).getByText('Todo dia 5 · WhatsApp')).toBeInTheDocument()
    // A chave é o único controle; "Ligada" ou "Pausada" só repetiriam o que ela já mostra.
    expect(within(card).getByRole('switch', { name: 'Ativar Cobrar mensalidades atrasadas' })).toHaveAttribute('aria-checked', 'true')
    for (const word of [/Ligada/, /Pausada/, /Ativa\b/, /Parada/, /[Pp]róxima/, /[Úú]ltima/, /rodou/]) {
      expect(within(card).queryByText(word)).not.toBeInTheDocument()
    }
  })

  it('com o canal desconectado, a rotina diz que está parada e leva para Conexões', () => {
    state.automations = [routine({ blockedBy: 'whatsapp' })]
    state.connectors = [whatsapp({ connected: false })]
    renderRoutines()

    const card = row('Cobrar mensalidades atrasadas')
    expect(within(card).getByText('Parada: o WhatsApp Business não está conectado')).toBeInTheDocument()
    expect(within(card).getByRole('link', { name: 'Conectar o WhatsApp Business' })).toHaveAttribute('href', '/conexoes')
    expect(within(card).queryByText(/Todo dia 5/)).not.toBeInTheDocument() // uma linha de estado, nunca duas
    expect(within(card).getByRole('switch')).toHaveAttribute('aria-checked', 'true') // a chave fica como você deixou
  })

  it('desconectar em Conexões para a rotina na hora, sem esperar o servidor', () => {
    state.automations = [routine({ blockedBy: null })] // o servidor viu o WhatsApp ligado
    state.connectors = [whatsapp({ connected: false })] // e agora ele foi desligado
    renderRoutines()

    expect(screen.getByText('Parada: o WhatsApp Business não está conectado')).toBeInTheDocument()
  })

  it('conectado de novo, a rotina volta a mostrar a agenda', () => {
    state.automations = [routine({ blockedBy: 'whatsapp' })]
    state.connectors = [whatsapp({ connected: true })]
    renderRoutines()

    expect(screen.queryByText(/Parada/)).not.toBeInTheDocument()
    expect(screen.getByText('Todo dia 5 · WhatsApp')).toBeInTheDocument()
  })

  it('sem a lista de conexões, vale o que o servidor disse', () => {
    state.connectors = []
    state.automations = [routine({ blockedBy: 'whatsapp' })]
    renderRoutines()

    expect(screen.getByText('Parada: o WhatsApp não está conectado')).toBeInTheDocument()
  })

  it('canal que ainda não existe: parada, sem botão que não leva a nada', () => {
    state.automations = [routine({ channel: 'Instagram', connectorId: 'instagram', blockedBy: 'instagram' })]
    state.connectors = [
      { ...whatsapp(), id: 'instagram', name: 'Instagram', connected: false, comingSoon: true, permission: 'suggest' },
    ]
    renderRoutines()

    expect(screen.getByText('Parada: o Instagram ainda não está disponível')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Conectar/ })).not.toBeInTheDocument()
  })

  it('rotina sem conexão necessária nunca aparece como parada', () => {
    state.automations = [routine({ channel: '', connectorId: null, blockedBy: null, schedule: 'Toda segunda' })]
    state.connectors = []
    renderRoutines()

    expect(screen.getByText('Toda segunda')).toBeInTheDocument()
    expect(screen.queryByText(/Parada/)).not.toBeInTheDocument()
  })

  it('a área de toque do "Conectar" passa de 44 px sem aumentar a linha', () => {
    state.automations = [routine({ blockedBy: 'whatsapp' })]
    state.connectors = [whatsapp({ connected: false })]
    renderRoutines()

    expect(screen.getByRole('link', { name: 'Conectar o WhatsApp Business' })).toHaveClass('before:-inset-y-3.5', 'relative')
  })

  it('pausar continua pela chave', async () => {
    renderRoutines()

    await userEvent.click(screen.getByRole('switch', { name: 'Ativar Cobrar mensalidades atrasadas' }))

    expect(state.toggleAutomation).toHaveBeenCalledWith('a1', false)
  })
})

describe('Rotinas vazias', () => {
  beforeEach(() => {
    state.automations = []
  })

  it('mostra até 3 ideias prontas, com o nome e a agenda em palavras', () => {
    renderRoutines()

    expect(screen.getByText('Nenhuma rotina ainda')).toBeInTheDocument()
    expect(screen.getByText('Toque numa ideia: eu monto a rotina no chat e só guardo depois do seu ok.')).toBeInTheDocument()
    const ideas = within(screen.getByRole('list', { name: 'Ideias de rotina' })).getAllByRole('button')
    expect(ideas).toHaveLength(3)
    expect(ideas[0]).toHaveTextContent('Cobrar quem atrasou')
    expect(ideas[0]).toHaveTextContent('Todo dia 5')
    for (const idea of ideas) expect(idea).toHaveClass('min-h-11')
    // Nada de exemplos entre aspas para redigitar.
    expect(screen.queryByText(/Tente:/)).not.toBeInTheDocument()
  })

  it('um toque leva o pedido completo para um chat novo, onde eu proponho e você aprova', async () => {
    renderRoutines()

    await userEvent.click(screen.getByRole('button', { name: /Lembrar o cliente do horário/ }))

    expect(JSON.parse(screen.getByTestId('new-chat').textContent ?? 'null')).toEqual({
      text: 'Lembre os clientes 1 dia antes do horário',
    })
  })

  it('com o mês cheio (a caixa virou o aviso), as ideias de um toque saem: nenhum atalho leva a um pedido sem resposta', async () => {
    state.meter = makeMeter({ percent: 100, state: 'paused', paused: ['chat', 'voice', 'documents', 'site'] })
    renderRoutines()

    expect(screen.getByText('Nenhuma rotina ainda')).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'Ideias de rotina' })).not.toBeInTheDocument()
    expect(screen.queryByText(/Toque numa ideia/)).not.toBeInTheDocument()
    // O exemplo de lembrete fica como texto, não como botão que abre um pedido no chat.
    expect(await screen.findByText('“Me lembre de pagar o freelancer sexta às 9h”')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Me lembre de pagar o freelancer/ })).not.toBeInTheDocument()
    // A caixa diz por quê e quando volta.
    expect(screen.getByTestId('composer-paused')).toHaveTextContent('Seu mês encheu. Eu volto a responder aqui em 1º de dezembro.')
  })

  it('na demonstração a conversa nunca é pausada: mesmo com a lua cheia, as ideias continuam', () => {
    state.meter = makeMeter({ percent: 100, state: 'paused', demo: true })
    renderRoutines()

    expect(within(screen.getByRole('list', { name: 'Ideias de rotina' })).getAllByRole('button')).toHaveLength(3)
  })

  it('as ideias somem quando já existe uma rotina', () => {
    state.automations = [routine()]
    renderRoutines()

    expect(screen.queryByRole('list', { name: 'Ideias de rotina' })).not.toBeInTheDocument()
  })
})

describe('Seus lembretes', () => {
  /** Sexta, 10h15 em Brasília (só a data é falsa; as esperas do teste seguem normais). */
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(sp(2026, 11, 13, 10, 15))
  })

  const late = makeReminder({ id: 'r1', title: 'Pagar o freelancer', dueAt: iso(sp(2026, 11, 13, 9)) })
  const rent = makeReminder({
    id: 'r2',
    kind: 'payable',
    title: 'Pagar o aluguel',
    dueAt: iso(sp(2026, 12, 5, 9)),
    repeat: 'monthly',
    repeatDay: 5,
    amountCents: 120000,
    payee: 'Imobiliária Sol',
    note: 'Pix: chave do contrato',
  })
  const snoozed = makeReminder({
    id: 'r3',
    title: 'Ligar para o contador',
    dueAt: iso(sp(2026, 11, 13, 8)),
    remindAt: iso(sp(2026, 11, 14, 9)),
  })

  // A Testing Library junta os espaços (o que não quebra também): nos textos da tela, "R$ 1.200,00" com espaço comum.
  const reminderRow = (title: string) => screen.getByText(title).closest('li') as HTMLElement
  /** Tocar no lembrete (o título e a linha de estado são um botão só) abre a folha dele. */
  const openSheet = async (title: string) =>
    userEvent.click(within(reminderRow(title)).getAllByRole('button').find((b) => b.getAttribute('aria-haspopup') === 'dialog')!)

  it('diz o que é verdade hoje: eu aviso no Início, ainda não no celular', async () => {
    renderRoutines()

    expect(screen.getByRole('heading', { name: 'Seus lembretes' })).toBeInTheDocument()
    expect(screen.getByText('Na hora marcada, eu te aviso no Início. Ainda não mando aviso no celular.')).toBeInTheDocument()
    expect(await screen.findByText('Nenhum lembrete por enquanto')).toBeInTheDocument()
  })

  it('cada lembrete tem uma linha de estado, na ordem do servidor', async () => {
    remindersServer([late, snoozed, rent])
    renderRoutines()

    expect(await screen.findByText('Pagar o freelancer')).toBeInTheDocument()
    const rows = within(screen.getByRole('list', { name: 'Seus lembretes' })).getAllByRole('listitem')
    expect(rows.map((li) => within(li).getAllByRole('button')[0].querySelector('span')?.textContent)).toEqual([
      'Pagar o freelancer',
      'Ligar para o contador',
      'Conta a pagar: Pagar o aluguel',
    ])

    expect(within(reminderRow('Pagar o freelancer')).getByText('Atrasado: era para hoje às 9h')).toHaveClass('text-luvela-atencao-texto')
    expect(within(reminderRow('Ligar para o contador')).getByText('Adiado para amanhã às 9h')).toBeInTheDocument()
    expect(within(reminderRow('Pagar o aluguel')).getByText(/^Sáb\., 5 dez às 9h/)).toHaveTextContent(
      'Sáb., 5 dez às 9h · todo dia 5 · R$ 1.200,00 · para Imobiliária Sol',
    )
    for (const done of screen.getAllByRole('button', { name: /^Feito: / })) expect(done).toHaveClass('min-h-11')
  })

  it('"Feito" na linha conclui a vez que a tela mostra, deixa um recibo com o foco e atualiza os avisos', async () => {
    const server = remindersServer([late], {
      'POST /api/reminders/r1/done': () => {
        server.open = []
        return { body: { reminder: { ...late, status: 'done' } } }
      },
    })
    renderRoutines()

    await userEvent.click(await screen.findByRole('button', { name: 'Feito: Pagar o freelancer' }))

    const receipt = await screen.findByText('Feito: “Pagar o freelancer”.')
    expect(server.api.called('POST', '/api/reminders/r1/done')[0].body).toEqual({ dueAt: late.dueAt })
    await waitFor(() => expect(document.activeElement).toBe(receipt.closest('[data-reminder-receipt]')))
    expect(state.refreshNotices).toHaveBeenCalled()
    expect(await screen.findByText('Nenhum lembrete por enquanto')).toBeInTheDocument() // a lista buscou de novo
  })

  it('tocar abre a folha com os detalhes; "Adiar" (já avisando) mostra os horários exatos', async () => {
    const server = remindersServer([late], {
      'POST /api/reminders/r1/snooze': (body) => {
        const until = (body as { until: string }).until
        server.open = [{ ...late, remindAt: iso(sp(2026, 11, 16, 9)), snoozedUntil: until }]
        return { body: { reminder: server.open[0] } }
      },
    })
    renderRoutines()

    await screen.findByText('Pagar o freelancer')
    await openSheet('Pagar o freelancer')
    const sheet = within(screen.getByRole('dialog', { name: 'Pagar o freelancer' }))
    expect(sheet.getByText('Atrasado: era para hoje às 9h')).toBeInTheDocument()
    await userEvent.click(sheet.getByRole('button', { name: 'Adiar' }))
    await userEvent.click(sheet.getByRole('button', { name: 'Segunda às 9h' }))

    expect(server.api.called('POST', '/api/reminders/r1/snooze')[0].body).toEqual({ until: '2026-11-16T09:00:00' })
    expect(await screen.findByText('Pronto! Te lembro de “Pagar o freelancer” seg., 16 nov às 9h.')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(await screen.findByText('Adiado para seg., 16 nov às 9h')).toBeInTheDocument()
  })

  it('a folha de uma conta mostra o valor, para quem e a nota; antes da hora não tem "Adiar"', async () => {
    remindersServer([rent])
    renderRoutines()

    await screen.findByText('Pagar o aluguel')
    await openSheet('Pagar o aluguel')
    const sheet = within(screen.getByRole('dialog', { name: 'Pagar o aluguel' }))
    expect(sheet.getByText('todo dia 5 · R$ 1.200,00 · para Imobiliária Sol')).toBeInTheDocument()
    expect(sheet.getByText('Pix: chave do contrato')).toBeInTheDocument()
    expect(sheet.getByRole('button', { name: 'Feito' })).toHaveClass('btn-primary')
    expect(sheet.queryByRole('button', { name: 'Adiar' })).not.toBeInTheDocument()
  })

  it('apagar pede uma confirmação ali mesmo, em vermelho, e deixa um recibo', async () => {
    const server = remindersServer([late], {
      'DELETE /api/reminders/r1': () => {
        server.open = []
        return { status: 204 }
      },
    })
    renderRoutines()

    await screen.findByText('Pagar o freelancer')
    await openSheet('Pagar o freelancer')
    const sheet = within(screen.getByRole('dialog', { name: 'Pagar o freelancer' }))
    await userEvent.click(sheet.getByRole('button', { name: 'Apagar lembrete' }))
    expect(sheet.getByText('Apagar “Pagar o freelancer”? Eu tiro da lista e não te aviso mais.')).toBeInTheDocument()
    expect(server.api.called('DELETE', '/api/reminders/r1')).toHaveLength(0)
    await userEvent.click(sheet.getByRole('button', { name: 'Apagar' }))

    expect(await screen.findByText('Apaguei “Pagar o freelancer”.')).toBeInTheDocument()
    expect(server.api.called('DELETE', '/api/reminders/r1')).toHaveLength(1)
    expect(await screen.findByText('Nenhum lembrete por enquanto')).toBeInTheDocument()
  })

  it('a pergunta de apagar recebe o foco, e "Cancelar" devolve o foco ao "Apagar lembrete"', async () => {
    remindersServer([late])
    renderRoutines()

    await screen.findByText('Pagar o freelancer')
    await openSheet('Pagar o freelancer')
    const sheet = within(screen.getByRole('dialog', { name: 'Pagar o freelancer' }))
    await userEvent.click(sheet.getByRole('button', { name: 'Apagar lembrete' }))
    expect(document.activeElement).toHaveTextContent('Apagar “Pagar o freelancer”? Eu tiro da lista e não te aviso mais.')

    await userEvent.click(sheet.getByRole('button', { name: 'Cancelar' }))
    expect(document.activeElement).toBe(sheet.getByRole('button', { name: 'Apagar lembrete' }))
  })

  it('já concluído em outro lugar: a lista busca de novo e diz o motivo', async () => {
    const server = remindersServer([late], {
      'POST /api/reminders/r1/done': () => {
        server.open = []
        return { status: 409, body: { detail: 'Esse lembrete já foi concluído.' } }
      },
    })
    renderRoutines()

    await userEvent.click(await screen.findByRole('button', { name: 'Feito: Pagar o freelancer' }))

    expect(await screen.findByText('Esse lembrete já foi concluído.')).toBeInTheDocument()
    expect(await screen.findByText('Nenhum lembrete por enquanto')).toBeInTheDocument()
  })

  it('se não der para guardar, o erro fica na linha e o lembrete continua', async () => {
    remindersServer([late], {
      'POST /api/reminders/r1/done': { status: 500, body: { detail: 'Algo deu errado. Tente de novo.' } },
    })
    renderRoutines()

    await userEvent.click(await screen.findByRole('button', { name: 'Feito: Pagar o freelancer' }))

    expect(await within(reminderRow('Pagar o freelancer')).findByRole('alert')).toHaveTextContent(
      'Algo deu errado. Tente de novo.',
    )
  })

  it('vazio: um pedido de exemplo que abre o chat, onde eu marco o lembrete', async () => {
    renderRoutines()

    await userEvent.click(await screen.findByRole('button', { name: /Me lembre de pagar o freelancer sexta às 9h/ }))

    expect(JSON.parse(screen.getByTestId('new-chat').textContent ?? 'null')).toEqual({
      text: 'Me lembre de pagar o freelancer sexta às 9h',
    })
  })

  it('sem conseguir buscar, diz o motivo e deixa tentar de novo', async () => {
    let calls = 0
    mockApi({
      'GET /api/reminders': () =>
        ++calls === 1 ? { status: 502, body: { detail: 'Não consegui agora.' } } : { body: { reminders: [late] } },
    })
    renderRoutines()

    expect(await screen.findByRole('alert')).toHaveTextContent('Não consegui agora.')
    await userEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))
    expect(await screen.findByText('Pagar o freelancer')).toBeInTheDocument()
  })

  it('a cada verificação dos avisos, a lista busca de novo', async () => {
    const server = remindersServer([])
    const view = renderRoutines()
    await screen.findByText('Nenhum lembrete por enquanto')

    server.open = [late] // a Luvela marcou um lembrete pelo chat (no painel da Íris)
    state.watch = { brief: '', checkedAt: new Date(Date.now() + 60_000), notices: [] }
    view.rerender(
      <MemoryRouter initialEntries={['/rotinas']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="/rotinas" element={<Automations />} />
          <Route path="/chat/novo" element={<NewChat />} />
        </Routes>
      </MemoryRouter>,
    )
    expect(await screen.findByText('Pagar o freelancer')).toBeInTheDocument()
  })

  it('"/rotinas#lembretes" (o recibo do chat e o aviso levam para cá) rola até a seção', async () => {
    const scroll = vi.spyOn(Element.prototype, 'scrollIntoView')
    renderRoutines('/rotinas#lembretes')

    await waitFor(() => expect(scroll).toHaveBeenCalled())
    expect(scroll.mock.contexts[0]).toBe(document.getElementById('lembretes'))
    scroll.mockRestore()
  })
})
