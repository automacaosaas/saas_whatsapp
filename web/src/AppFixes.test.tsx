// O que a revisão da Fase 1 pediu e não tem casa melhor, com a loja de verdade e o servidor de mentira:
// - B2: o aviso de um lembrete não tem o × (dispensar calava um lembrete repetido para sempre);
// - K4: o Início abre já sabendo do cartão "Primeiros passos": os avisos de primeiro uso nunca aparecem para sumir;
// - K6: Conexões, Rotinas, Criar e Planos dizem à Luvela o que está aberto nelas;
// - W3: no modo demonstração com a voz ligada, o app não diz que nada sai daqui nem que nada conta no mês;
// - QA1, QA4, QA5: avatares com contraste, a tela de entrar com <main>, o cabeçalho do painel sem "banner".
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from './App'
import { NoticeFeed } from './components/NoticeFeed'
import { Avatar } from './components/ui'
import { StoreProvider } from './lib/store'
import type { CompanyProfile, Me, Notice } from './lib/types'
import { useMiraContext } from './lib/useMiraScreen'
import { mockApi } from './test/api'
import { makeCarousel, makeMe, makeMeter, makeNotice, workspaceRoutes } from './test/fixtures'
import { makeReminder, reminderNotice } from './test/reminders'

const notices = (list: Notice[]) => ({ body: { brief: 'Separei avisos para você.', checkedAt: new Date().toISOString(), notices: list } })
const SLOW = { timeout: 8000 }

function renderApp(path: string, extra: ReactNode = null) {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AppRoutes />
        {extra}
      </MemoryRouter>
    </StoreProvider>,
  )
}

beforeEach(() => {
  localStorage.clear()
  localStorage.setItem('mira-floating-hint-v1', '1')
})
afterEach(() => vi.unstubAllGlobals())

describe('B2: o aviso de um lembrete', () => {
  it('tem "Feito" e "Adiar", e não tem o × (os outros avisos continuam com ele)', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices([reminderNotice(makeReminder({ repeat: 'monthly', repeatDay: 5 })), makeNotice({ id: '9' })]) })
    render(
      <StoreProvider>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <NoticeFeed />
        </MemoryRouter>
      </StoreProvider>,
    )

    expect(await screen.findByRole('button', { name: 'Feito: Pagar o freelancer' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Adiar: Pagar o freelancer' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Dispensar aviso: Pagar o freelancer' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Dispensar aviso: Falta conectar o WhatsApp' })).toBeInTheDocument()
  })
})

describe('K4: o Início abre já arrumado em volta do cartão', () => {
  const card: CompanyProfile = {
    segment: 'servicos',
    segmentLabel: 'Serviços e autônomos',
    guess: null,
    segments: [],
    firstSteps: {
      segment: 'servicos',
      segmentLabel: 'Serviços e autônomos',
      done: 0,
      total: 1,
      steps: [{ id: 'site', title: 'Me mostrar seu site', detail: 'O link', done: false, active: true, action: { type: 'site' } }],
    },
  }
  const welcome = makeNotice({ id: 'w', kind: 'welcome', severity: 'tip', title: 'Boas-vindas à Luvela', actionLabel: null, actionHref: null })

  it('os avisos de primeiro uso nunca chegam a aparecer (nem por um instante)', async () => {
    mockApi({
      ...workspaceRoutes(),
      'GET /api/company': { body: card },
      'GET /api/notices': notices([welcome, makeNotice({ id: 'p', kind: 'plan_upgrade', severity: 'tip', title: 'Que tal o Pro?' })]),
      'GET /api/usage': { status: 404, body: {} },
    })
    // Tudo o que entra na página passa por aqui: se o aviso de boas-vindas aparecesse e sumisse, ficaria anotado.
    const seen: string[] = []
    const watcher = new MutationObserver(() => {
      if (document.body.textContent?.includes('Boas-vindas à Luvela')) seen.push('apareceu')
    })
    watcher.observe(document.body, { childList: true, subtree: true, characterData: true })
    renderApp('/')

    expect(await screen.findByRole('region', { name: 'Vamos começar, Luiz' }, SLOW)).toBeInTheDocument()
    expect(await screen.findByText('Que tal o Pro?', undefined, SLOW)).toBeInTheDocument()
    watcher.disconnect()
    expect(seen).toEqual([])
  })
})

/** Mostra o que a Luvela sabe da tela (o contexto que vai junto de uma mensagem do painel). */
function Here() {
  const here = useMiraContext()
  return <output data-testid="here">{here ? JSON.stringify(here) : ''}</output>
}

describe('K6: a tela diz à Luvela o que está aberto nela', () => {
  it('Planos com "?plano=pro" diz o plano; um plano que não existe fica só com a tela', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices([]), 'GET /api/plans': { status: 500, body: {} } })
    renderApp('/planos?plano=pro', <Here />)
    await waitFor(() => expect(screen.getByTestId('here')).toHaveTextContent('{"screen":"planos","entityType":"plan","entityId":"pro"}'), SLOW)
  })

  it('Planos com um plano desconhecido no endereço fica só com a tela', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices([]), 'GET /api/plans': { status: 500, body: {} } })
    renderApp('/planos?plano=ouro', <Here />)
    await screen.findByRole('heading', { level: 1, name: 'Planos' }, SLOW)
    await waitFor(() => expect(screen.getByTestId('here')).toHaveTextContent('{"screen":"planos"}'))
  })

  it('Conexões, com a folha de uma ferramenta aberta, diz qual é', async () => {
    const site = { id: 'site', name: 'Site e links', description: '', feeds: 'Identidade', connected: false, permission: 'read', proOnly: false, comingSoon: false }
    mockApi({ ...workspaceRoutes(), 'GET /api/connections': { body: { connectors: [site] } }, 'GET /api/notices': notices([]) })
    renderApp('/conexoes', <Here />)

    await userEvent.click(await screen.findByRole('button', { name: 'Conectar Site e links' }, SLOW))

    await waitFor(() =>
      expect(screen.getByTestId('here')).toHaveTextContent('{"screen":"conexoes","entityType":"connector","entityId":"site"}'),
    )
  })

  it('Criar, com um carrossel aberto ("?c="), diz qual é', async () => {
    const id = '7d3f1c2b-8a9e-4f6d-b5c4-3e2a1f0d9c8b'
    mockApi({
      ...workspaceRoutes(makeMe({ plan: 'studio' })),
      'GET /api/notices': notices([]),
      'GET /api/carousels': { body: { carousels: [] } },
      [`GET /api/carousels/${id}`]: { body: makeCarousel({ id }) },
      'GET /api/usage': { status: 404, body: {} },
    })
    renderApp(`/criar?c=${id}`, <Here />)

    await waitFor(() => expect(screen.getByTestId('here')).toHaveTextContent(`{"screen":"criar","entityType":"carousel","entityId":"${id}"}`), SLOW)
  })

  it('Rotinas, com a folha de um lembrete aberta, diz qual é', async () => {
    const id = '4f0c2a8e-9d1b-4c3a-8e7f-1a2b3c4d5e6f'
    mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': notices([]),
      'GET /api/reminders': { body: { reminders: [makeReminder({ id, dueAt: '2030-01-04T12:00:00+00:00', remindAt: '2030-01-04T12:00:00+00:00' })] } },
    })
    renderApp('/rotinas', <Here />)

    await userEvent.click(await screen.findByRole('button', { name: /^Pagar o freelancer/ }, SLOW))

    await waitFor(() => expect(screen.getByTestId('here')).toHaveTextContent(`{"screen":"rotinas","entityType":"reminder","entityId":"${id}"}`))
  })
})

describe('W3: modo demonstração com a voz ligada', () => {
  const demoMeter = makeMeter({ plan: 'free', percent: 4, demo: true })
  const voiceMe: Me = makeMe({ voice: { enabled: true, maxSeconds: 60, provider: 'Deepgram' } })

  it('"Seu uso deste mês" (Planos) diz que só os áudios contam no mês (sem a voz, nada conta)', async () => {
    mockApi({
      ...workspaceRoutes(makeMe({ ...voiceMe, meter: demoMeter })),
      'GET /api/notices': notices([]),
      'GET /api/usage/meter': { body: demoMeter },
    })
    const { unmount } = renderApp('/planos')
    const usage = await screen.findByRole('region', { name: 'Seu uso deste mês' }, SLOW)
    expect(await within(usage).findByText('No modo demonstração, só os áudios contam no seu mês.')).toBeInTheDocument()
    unmount()
    vi.unstubAllGlobals()

    mockApi({
      ...workspaceRoutes(makeMe({ meter: demoMeter })),
      'GET /api/notices': notices([]),
      'GET /api/usage/meter': { body: demoMeter },
    })
    renderApp('/planos')
    const again = await screen.findByRole('region', { name: 'Seu uso deste mês' }, SLOW)
    expect(await within(again).findByText('No modo demonstração, nada conta no seu mês.')).toBeInTheDocument()
  })

  it('Privacidade não diz que nada sai daqui: os áudios vão para o transcritor', async () => {
    mockApi({ ...workspaceRoutes(voiceMe), 'GET /api/notices': notices([]), 'GET /api/activity': { body: { items: [] } } })
    renderApp('/privacidade')

    expect(
      await screen.findByText(/Estou no modo demonstração: respondo com exemplos\. Só os seus áudios saem daqui, para virar texto na Deepgram\./, undefined, SLOW),
    ).toBeInTheDocument()
    expect(screen.queryByText(/nada vai para um serviço de IA/)).not.toBeInTheDocument()
  })
})

describe('QA1, QA4 e QA5', () => {
  it('os avatares antigos (tom 400, guardados no aparelho) viram o tom 700, que passa no contraste', () => {
    render(<Avatar name="Mariana Souza" color="bg-violet-400" />)
    expect(screen.getByText('MS')).toHaveClass('bg-violet-700')
    expect(screen.getByText('MS')).not.toHaveClass('bg-violet-400')
  })

  it.each(['bg-amber-400', 'bg-amber-700'])('o avatar âmbar guardado no aparelho (%s) vira um verde frio: a luz quente é só a do robô', (stored) => {
    render(<Avatar name="Ana Beatriz" color={stored} />)
    expect(screen.getByText('AB')).toHaveClass('bg-emerald-700')
    expect(screen.getByText('AB').className).not.toMatch(/amber/)
  })

  it('a tela de entrar tem uma área principal (<main>)', async () => {
    mockApi({
      'GET /api/session': { body: { me: null } },
      'GET /api/me': { status: 401, body: { detail: 'Entre de novo.' } },
    })
    renderApp('/')
    const title = await screen.findByRole('heading', { level: 1, name: 'Oi! Eu sou a Luvela, uma IA.' }, SLOW)
    expect(screen.getByRole('main')).toContainElement(title)
    expect(screen.getByRole('main')).toContainElement(screen.getByRole('button', { name: 'Continuar' }))
  })

  it('o cabeçalho do painel da Luvela não é um segundo "banner" da página', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices([]), 'GET /api/reminders': { body: { reminders: [] } } })
    renderApp('/rotinas')
    await userEvent.click(await screen.findByRole('button', { name: /^Falar com a Luvela/ }, SLOW))
    const panel = await screen.findByRole('complementary', { name: 'Luvela' }, SLOW)
    expect(panel.querySelector('header')).toBeNull()
    expect(within(panel).queryAllByRole('banner')).toHaveLength(0)
  })
})
