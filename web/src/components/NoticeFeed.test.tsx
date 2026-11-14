import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import type { Notice, Reminder } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { makeNotice, workspaceRoutes } from '../test/fixtures'
import { iso, makeReminder, reminderNotice, sp } from '../test/reminders'
import { renderAt } from '../test/utils'
import { NoticeFeed } from './NoticeFeed'

const whatsapp = makeNotice()
const routine = makeNotice({
  id: '2',
  kind: 'routine_paused',
  severity: 'info',
  title: 'Uma rotina está pausada',
  body: '“Cobrança do dia 5” está parada.',
  actionLabel: 'Ver rotinas',
  actionHref: '/rotinas',
})
const tip = makeNotice({
  id: '3',
  kind: 'plan_upgrade',
  severity: 'tip',
  title: 'Que tal o plano Pro?',
  body: 'No Pro entram o WhatsApp, os pagamentos e as rotinas automáticas.',
  actionLabel: 'Ver planos',
  actionHref: '/planos',
})

/** Servidor com avisos abertos; dispensar, concluir ou adiar tira o aviso da lista, como o backend faz. */
function serverWith(notices: Notice[], extra: Record<string, Reply | ((body: unknown) => Reply)> = {}) {
  let open = notices
  const drop = (id: string) => {
    open = open.filter((n) => n.id !== id)
  }
  const api = mockApi({
    ...workspaceRoutes(),
    'GET /api/notices': () => ({
      body: {
        brief: open.length ? `Separei ${open.length} avisos para você.` : 'Tudo certo por aqui! Sigo de olho na sua empresa.',
        checkedAt: new Date().toISOString(),
        notices: open,
      },
    }),
    ...Object.fromEntries(
      notices.map((n) => [
        `POST /api/notices/${n.id}/dismiss`,
        () => {
          drop(n.id)
          return { body: { notices: open } }
        },
      ]),
    ),
    ...extra,
  })
  return { api, drop }
}

function renderFeed(props: { showBrief?: boolean } = {}) {
  renderAt(
    <StoreProvider>
      <Routes>
        <Route path="/" element={<NoticeFeed {...props} />} />
        <Route path="/conexoes" element={<h1>Tela de Conexões</h1>} />
      </Routes>
    </StoreProvider>,
  )
}

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('NoticeFeed', () => {
  it('antes da primeira verificação, o painel já aparece "verificando"', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': () => new Promise(() => {}) })
    renderFeed()

    expect(await screen.findByRole('heading', { name: 'A Luvela está de olho' })).toBeInTheDocument()
    expect(screen.getByText('verificando…')).toBeInTheDocument()
  })

  it('se não der para verificar, diz isso em vez de sumir com o painel', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': { status: 502, body: { detail: 'Fora do ar.' } } })
    renderFeed()

    expect(await screen.findByText('Não consegui verificar agora. Tento de novo em 1 minuto.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'A Luvela está de olho' })).toBeInTheDocument()
  })

  it('"verifiquei há…" anda sozinho entre uma verificação e outra', async () => {
    // Só os relógios: o intervalo da vigia, o do "agora" e a data. As esperas do teste seguem normais.
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] })
    let calls = 0
    mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': () =>
        ++calls === 1
          ? { body: { brief: 'Um aviso.', checkedAt: new Date().toISOString(), notices: [whatsapp] } }
          : { status: 502, body: { detail: 'Fora do ar.' } },
    })
    renderFeed()
    expect(await screen.findByText(/verifiquei agora/)).toBeInTheDocument()

    // Três minutos sem conseguir verificar de novo: a hora da última verificação continua certa.
    await act(() => vi.advanceTimersByTimeAsync(3 * 60_000))

    expect(await screen.findByText('verifiquei há 3 min')).toBeInTheDocument()
    expect(screen.getByText('Não consegui verificar agora. Tento de novo em 1 minuto.')).toBeInTheDocument()
    expect(screen.getByText(/Falta conectar o WhatsApp/)).toBeInTheDocument()
  })

  it('cada aviso é uma linha com o tom para o leitor de tela e uma ação', async () => {
    serverWith([whatsapp, routine])
    renderFeed()

    // O tom vai junto do título para quem usa leitor de tela.
    expect((await screen.findByText('Falta conectar o WhatsApp')).textContent).toBe('Atenção: Falta conectar o WhatsApp')
    expect(screen.getByText('Uma rotina está pausada').textContent).toBe('Para você saber: Uma rotina está pausada')
    expect(screen.getByRole('link', { name: 'Conectar' })).toHaveAttribute('href', '/conexoes')
    expect(screen.getByRole('link', { name: 'Ver rotinas' })).toHaveAttribute('href', '/rotinas')
    expect(screen.getByText(/verifiquei agora/)).toBeInTheDocument()
  })

  it('na ordem do servidor (a do resumo), e só a primeira linha tem o botão escuro', async () => {
    serverWith([whatsapp, tip, routine])
    renderFeed()

    const links = await screen.findAllByRole('link')
    expect(links.map((l) => l.textContent)).toEqual(['Conectar', 'Ver planos', 'Ver rotinas'])
    expect(links[0]).toHaveClass('btn-primary', 'min-h-11')
    for (const link of links.slice(1)) {
      expect(link).toHaveClass('btn-secondary', 'min-h-11')
      expect(link).not.toHaveClass('btn-primary')
    }
  })

  it('o resumo fica no topo do Início; o painel só mostra quando pedem', async () => {
    serverWith([whatsapp, routine])
    renderFeed()
    expect(await screen.findByText(/Falta conectar o WhatsApp/)).toBeInTheDocument()
    expect(screen.queryByText('Separei 2 avisos para você.')).not.toBeInTheDocument()
  })

  it('com showBrief, o resumo aparece no painel (a folha de avisos de outras telas)', async () => {
    serverWith([whatsapp, routine])
    renderFeed({ showBrief: true })
    expect(await screen.findByText('Separei 2 avisos para você.')).toBeInTheDocument()
  })

  it('mostra 3 avisos e depois "Ver mais (N)", que abre o resto e leva o foco ao primeiro novo', async () => {
    const many = [whatsapp, tip, routine, makeNotice({ id: '4', title: 'Quarto aviso' }), makeNotice({ id: '5', title: 'Quinto' })]
    serverWith(many)
    renderFeed()

    expect(await screen.findByText(/Falta conectar o WhatsApp/)).toBeInTheDocument()
    expect(screen.queryByText(/Quarto aviso/)).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Ver mais (2)' }))

    expect(screen.getByText(/Quarto aviso/)).toBeInTheDocument()
    expect(screen.getByText(/Quinto/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Ver mais/ })).not.toBeInTheDocument()
    await waitFor(() => expect(document.activeElement).toHaveAttribute('data-notice', '4'))
  })

  it('dispensar tira o aviso na hora, busca de novo e põe o foco no aviso seguinte', async () => {
    const { api } = serverWith([whatsapp, routine])
    renderFeed()

    await userEvent.click(await screen.findByRole('button', { name: 'Dispensar aviso: Falta conectar o WhatsApp' }))

    await waitFor(() => expect(screen.queryByText(/Falta conectar o WhatsApp/)).not.toBeInTheDocument())
    expect(api.called('POST', '/api/notices/1/dismiss')).toHaveLength(1)
    expect(document.activeElement).toHaveAttribute('data-notice', '2')
    await waitFor(() => expect(api.called('GET', '/api/notices')).toHaveLength(2))
  })

  it('dispensado o último, o foco fica no "Tudo certo por aqui"', async () => {
    serverWith([whatsapp])
    renderFeed()

    await userEvent.click(await screen.findByRole('button', { name: 'Dispensar aviso: Falta conectar o WhatsApp' }))

    expect(await screen.findByText('Tudo certo por aqui.')).toBeInTheDocument()
    await waitFor(() => expect(document.activeElement).toHaveAttribute('data-all-good'))
  })

  it('a ação leva para a tela do aviso', async () => {
    serverWith([whatsapp])
    renderFeed()

    await userEvent.click(await screen.findByRole('link', { name: 'Conectar' }))

    expect(screen.getByRole('heading', { name: 'Tela de Conexões' })).toBeInTheDocument()
  })

  it('sem avisos, uma linha só diz que está tudo certo', async () => {
    serverWith([])
    renderFeed()

    const line = (await screen.findByText('Tudo certo por aqui.')).closest('p')
    expect(line).toHaveTextContent('Tudo certo por aqui. Sigo de olho e te aviso quando algo precisar de você.')
    expect(screen.queryByRole('button', { name: /Dispensar/ })).not.toBeInTheDocument()
  })

  it('os avisos do aprendizado têm ícone próprio e a conferência leva para a conversa da noite', async () => {
    serverWith([
      makeNotice({
        id: '7',
        kind: 'sleep_review',
        severity: 'tip',
        title: 'Enquanto você dormia, organizei 2 coisas para você conferir',
        body: 'São sugestões para o seu Cérebro: nada muda sem o seu ok. Você aprova ou descarta cada uma.',
        actionLabel: 'Conferir',
        actionHref: '/chat/conversa-da-noite',
      }),
      makeNotice({
        id: '8',
        kind: 'weekly_summary',
        severity: 'success',
        title: 'Sua semana com a Luvela',
        body: 'Na semana passada eu aprendi 5 coisas novas.',
        actionLabel: 'Abrir o Cérebro',
        actionHref: '/cerebro',
      }),
    ])
    renderFeed()

    const review = await screen.findByText('Enquanto você dormia, organizei 2 coisas para você conferir')
    expect(review.textContent).toBe('Dica: Enquanto você dormia, organizei 2 coisas para você conferir')
    const row = review.closest('li') as HTMLElement
    expect(row.querySelector('svg.lucide-moon')).not.toBeNull()
    expect(within(row).getByRole('link', { name: 'Conferir' })).toHaveAttribute('href', '/chat/conversa-da-noite')
    const weekly = screen.getByText('Sua semana com a Luvela')
    expect(weekly.textContent).toBe('Boa notícia: Sua semana com a Luvela')
    expect((weekly.closest('li') as HTMLElement).querySelector('svg.lucide-sparkles')).not.toBeNull()
  })

  it('não vira botão quando o endereço da ação não é do app', async () => {
    serverWith([makeNotice({ actionLabel: 'Abrir', actionHref: '//outro-site.com' })])
    renderFeed()

    expect(await screen.findByText(/Falta conectar o WhatsApp/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Abrir' })).not.toBeInTheDocument()
  })
})

describe('NoticeFeed: o aviso de um lembrete', () => {
  /** Sexta, 10h15 em Brasília (só a data é falsa; as esperas do teste seguem normais). */
  function fridayMorning() {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(sp(2026, 11, 13, 10, 15))
  }

  function reminderServer(reminder: Reminder, after: (body: unknown) => Reply, kind: 'done' | 'snooze' = 'done') {
    const notice = reminderNotice(reminder)
    const server = serverWith([notice, whatsapp], {
      [`POST /api/reminders/${reminder.id}/${kind}`]: (body) => {
        const reply = after(body)
        if ((reply.status ?? 200) < 300 || reply.status === 409 || reply.status === 404) server.drop(notice.id)
        return reply
      },
    })
    return server
  }

  it('tem "Feito" (o principal) e "Adiar", e diz se é lembrete ou conta a pagar', async () => {
    fridayMorning()
    serverWith([reminderNotice(), reminderNotice(makeReminder({ id: 'r2', kind: 'payable', title: 'Pagar o aluguel' }))])
    renderFeed()

    expect((await screen.findByText('Pagar o freelancer')).textContent).toBe('Lembrete: Pagar o freelancer')
    expect(screen.getByText('Pagar o aluguel').textContent).toBe('Conta a pagar: Pagar o aluguel')
    expect(screen.getByRole('button', { name: 'Feito: Pagar o freelancer' })).toHaveClass('btn-primary')
    expect(screen.getByRole('button', { name: 'Feito: Pagar o aluguel' })).toHaveClass('btn-secondary')
    expect(screen.getByRole('button', { name: 'Adiar: Pagar o freelancer' })).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('link', { name: 'Ver lembretes' })).not.toBeInTheDocument()
  })

  it('"Feito" conclui a vez que a tela viu, o aviso vira um recibo e o foco vai para ele', async () => {
    fridayMorning()
    const reminder = makeReminder()
    const { api } = reminderServer(reminder, () => ({ body: { reminder: { ...reminder, status: 'done' } } }))
    renderFeed()

    await userEvent.click(await screen.findByRole('button', { name: 'Feito: Pagar o freelancer' }))

    const receipt = await screen.findByText('Feito: “Pagar o freelancer”.')
    expect(api.called('POST', '/api/reminders/r1/done')[0].body).toEqual({ dueAt: reminder.dueAt })
    await waitFor(() => expect(document.activeElement).toBe(receipt.closest('li')))
    expect(screen.queryByRole('button', { name: 'Feito: Pagar o freelancer' })).not.toBeInTheDocument()
    await waitFor(() => expect(api.called('GET', '/api/notices')).toHaveLength(2))
    expect(screen.getByText(/Falta conectar o WhatsApp/)).toBeInTheDocument() // o resto continua
  })

  it('num lembrete que se repete, o recibo diz quando eu lembro de novo', async () => {
    fridayMorning()
    const rent = makeReminder({ title: 'Pagar o aluguel', repeat: 'monthly', repeatDay: 13 })
    const next = iso(sp(2026, 12, 13, 9))
    reminderServer(rent, () => ({ body: { reminder: { ...rent, dueAt: next, remindAt: next } } }))
    renderFeed()

    await userEvent.click(await screen.findByRole('button', { name: 'Feito: Pagar o aluguel' }))

    expect(await screen.findByText('Feito: “Pagar o aluguel”. Te lembro de novo dom., 13 dez às 9h.')).toBeInTheDocument()
  })

  it('"Adiar" abre os horários exatos ali mesmo; "Amanhã às 9h" guarda e vira recibo', async () => {
    fridayMorning()
    const reminder = makeReminder()
    const { api } = reminderServer(
      reminder,
      (body) => ({ body: { reminder: { ...reminder, remindAt: iso(sp(2026, 11, 14, 9)), snoozedUntil: (body as { until: string }).until } } }),
      'snooze',
    )
    renderFeed()

    const toggle = await screen.findByRole('button', { name: 'Adiar: Pagar o freelancer' })
    await userEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    const options = within(screen.getByRole('list', { name: 'Quando eu te lembro de novo de “Pagar o freelancer”' }))
    expect(options.getAllByRole('button').map((b) => b.textContent)).toEqual([
      'Em 1 hora (11h15)',
      'Amanhã às 9h',
      'Segunda às 9h',
      'Escolher…',
    ])
    for (const option of options.getAllByRole('button')) expect(option).toHaveClass('min-h-11')

    await userEvent.click(options.getByRole('button', { name: 'Amanhã às 9h' }))

    const receipt = await screen.findByText('Pronto! Te lembro de “Pagar o freelancer” amanhã às 9h.')
    expect(api.called('POST', '/api/reminders/r1/snooze')[0].body).toEqual({ until: '2026-11-14T09:00:00' })
    await waitFor(() => expect(document.activeElement).toBe(receipt.closest('li')))
  })

  it('"Escolher…" confere o horário antes e manda a hora de Brasília', async () => {
    fridayMorning()
    const reminder = makeReminder()
    const { api } = reminderServer(reminder, () => ({ body: { reminder: { ...reminder, remindAt: iso(sp(2026, 11, 13, 16)) } } }), 'snooze')
    renderFeed()

    await userEvent.click(await screen.findByRole('button', { name: 'Adiar: Pagar o freelancer' }))
    await userEvent.click(screen.getByRole('button', { name: 'Escolher…' }))
    const field = screen.getByLabelText('Dia e horário')
    expect(field).toHaveAttribute('min', '2026-11-13T10:15')
    expect(screen.getByText('Horário de Brasília.')).toBeInTheDocument()

    fireEvent.change(field, { target: { value: '2026-11-13T09:00' } })
    await userEvent.click(screen.getByRole('button', { name: 'Adiar para esse horário' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Esse horário já passou. Escolhe outro?')
    expect(field).toHaveAttribute('aria-invalid', 'true')
    expect(api.called('POST', '/api/reminders/r1/snooze')).toHaveLength(0)

    fireEvent.change(field, { target: { value: '2026-11-13T16:00' } })
    await userEvent.click(screen.getByRole('button', { name: 'Adiar para esse horário' }))
    expect(await screen.findByText('Pronto! Te lembro de “Pagar o freelancer” hoje às 16h.')).toBeInTheDocument()
    expect(api.called('POST', '/api/reminders/r1/snooze')[0].body).toEqual({ until: '2026-11-13T16:00:00' })
  })

  it('se o servidor não guardar, o aviso fica, com o motivo, e dá para tentar de novo', async () => {
    fridayMorning()
    const reminder = makeReminder()
    let attempts = 0
    reminderServer(reminder, () =>
      ++attempts === 1 ? { status: 500, body: { detail: 'Algo deu errado. Tente de novo.' } } : { body: { reminder: { ...reminder, status: 'done' } } },
    )
    renderFeed()

    const done = await screen.findByRole('button', { name: 'Feito: Pagar o freelancer' })
    await userEvent.click(done)
    expect(await screen.findByRole('alert')).toHaveTextContent('Algo deu errado. Tente de novo.')
    expect(done).toBeEnabled()

    await userEvent.click(done)
    expect(await screen.findByText('Feito: “Pagar o freelancer”.')).toBeInTheDocument()
  })

  it('já concluído em outra aba: sai da lista com o motivo do servidor', async () => {
    fridayMorning()
    reminderServer(makeReminder(), () => ({ status: 409, body: { detail: 'Esse lembrete já foi concluído.' } }))
    renderFeed()

    await userEvent.click(await screen.findByRole('button', { name: 'Feito: Pagar o freelancer' }))

    expect(await screen.findByText('Esse lembrete já foi concluído.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Feito: Pagar o freelancer' })).not.toBeInTheDocument()
  })

  it('o mesmo aviso volta quando o lembrete vence de novo (outra data de criação)', async () => {
    fridayMorning()
    const reminder = makeReminder({ repeat: 'daily' })
    const notice = reminderNotice(reminder)
    let open: Notice[] = [notice]
    const next = iso(sp(2026, 11, 14, 9))
    mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': () => ({ body: { brief: '…', checkedAt: new Date().toISOString(), notices: open } }),
      'POST /api/reminders/r1/done': () => {
        open = []
        return { body: { reminder: { ...reminder, dueAt: next, remindAt: next } } }
      },
    })
    renderFeed()

    await userEvent.click(await screen.findByRole('button', { name: 'Feito: Pagar o freelancer' }))
    expect(await screen.findByText('Tudo certo por aqui.')).toBeInTheDocument()

    // No dia seguinte, o servidor manda o mesmo aviso (mesmo id), nascido de novo.
    open = [{ ...notice, createdAt: iso(sp(2026, 11, 14, 9)), reminder: { ...reminder, dueAt: next, remindAt: next } }]
    vi.setSystemTime(sp(2026, 11, 14, 9, 1))
    act(() => {
      document.dispatchEvent(new Event('visibilitychange')) // o app volta para a frente e verifica na hora
    })
    expect(await screen.findByRole('button', { name: 'Feito: Pagar o freelancer' })).toBeInTheDocument()
  })
})
