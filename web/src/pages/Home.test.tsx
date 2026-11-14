// O Início com a loja de verdade e o servidor de mentira: o resumo no topo, até 3 itens por aba, nada de cliente de
// exemplo como se fosse real e a pílula "De olho" que traz até os avisos.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { dayLine } from '../lib/home'
import { StoreProvider } from '../lib/store'
import type { Automation, Connector, Conversation, Notice } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe, makeNotice, workspaceRoutes } from '../test/fixtures'
import { Home } from './Home'

// A loja guarda as conversas dos clientes neste aparelho (ainda não vêm do WhatsApp de verdade).
const CONVERSATIONS_KEY = 'mira-demo-conversations-v2'

const notices = (list: Notice[] = [], brief = 'Tudo certo por aqui! Sigo de olho na sua empresa.') => ({
  body: { brief, checkedAt: new Date().toISOString(), notices: list },
})

const tool = (id: Connector['id'], name: string, connected: boolean, extra: Partial<Connector> = {}): Connector => ({
  id,
  name,
  description: '',
  feeds: '',
  connected,
  permission: 'read',
  proOnly: false,
  comingSoon: false,
  ...extra,
})

const routine = (id: string, title: string, active: boolean): Automation => ({
  id,
  title,
  description: '',
  schedule: 'Todo dia 5, às 9h',
  channel: 'WhatsApp',
  active,
})

const customer = (id: string, name: string, overrides: Partial<Conversation> = {}): Conversation => ({
  id,
  name,
  phone: '',
  color: 'bg-sky-400',
  tag: 'Dúvida',
  control: 'agent',
  unread: 0,
  messages: [{ id: `${id}-1`, from: 'customer', text: `Oi, aqui é ${name}`, time: '10:00' }],
  ...overrides,
})

/** Mostra para onde o Início levou e o que ficou no histórico. */
function Where() {
  const location = useLocation()
  return (
    <output data-testid="where">
      {location.pathname}
      {location.state ? ` ${JSON.stringify(location.state)}` : ''}
    </output>
  )
}

function renderHome(entry: string | { pathname: string; state: unknown } = '/') {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={[entry]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="*" element={null} />
        </Routes>
        <Where />
      </MemoryRouter>
    </StoreProvider>,
  )
}

const where = () => screen.getByTestId('where').textContent
const tab = (name: string) => screen.getByRole('button', { name, pressed: false })
const summary = () => screen.getByRole('region', { name: 'Resumo da empresa' })

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('o topo do Início', () => {
  it('o resumo da Luvela vira o subtítulo; enquanto ele não chega, a linha do dia', async () => {
    const answer = deferred<Reply>()
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': () => answer.promise })
    renderHome()

    expect(await screen.findByRole('heading', { level: 1, name: 'Oi, Luiz! Como posso ajudar?' })).toBeInTheDocument()
    expect(screen.getByText(dayLine(new Date()))).toBeInTheDocument()

    answer.resolve(notices([makeNotice()], 'Separei 1 aviso para você. O mais importante: falta conectar o WhatsApp.'))

    const heading = screen.getByRole('heading', { level: 1 })
    await waitFor(() =>
      expect(heading.nextElementSibling).toHaveTextContent('Separei 1 aviso para você. O mais importante: falta conectar o WhatsApp.'),
    )
    expect(screen.queryByText(dayLine(new Date()))).not.toBeInTheDocument()
  })

  it('se a verificação falhar, fica a linha do dia (nada inventado)', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': { status: 502, body: {} } })
    renderHome()

    expect(await screen.findByText('Não consegui verificar agora. Tento de novo em 1 minuto.')).toBeInTheDocument()
    expect(screen.getByText(dayLine(new Date()))).toBeInTheDocument()
  })

  it('a pílula "De olho" traz até aqui: rola até os avisos, põe o foco neles e o pedido sai do histórico', async () => {
    const scrolled = vi.spyOn(Element.prototype, 'scrollIntoView')
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices() })
    renderHome({ pathname: '/', state: { focus: 'avisos' } })

    const panel = await screen.findByRole('group', { name: 'A Luvela está de olho' })

    await waitFor(() => expect(panel).toHaveFocus())
    expect(scrolled.mock.contexts).toContain(panel)
    await waitFor(() => expect(where()).toBe('/'))
  })
})

describe('as abas: pouco e verdadeiro', () => {
  it('Conversas não mostra clientes de exemplo: o vazio explica e oferece conectar o WhatsApp', async () => {
    mockApi({
      ...workspaceRoutes(),
      'GET /api/connections': { body: { connectors: [tool('whatsapp', 'WhatsApp Business', false, { proOnly: true })] } },
      'GET /api/notices': notices(),
    })
    renderHome()

    const area = await screen.findByRole('region', { name: 'Resumo da empresa' })
    expect(
      await within(area).findByText('As conversas com seus clientes aparecem aqui quando o WhatsApp estiver conectado de verdade.'),
    ).toBeInTheDocument()
    // As três conversas de exemplo continuam na tela Conversas, mas não aqui.
    for (const name of ['Mariana Souza', 'Carlos Lima', 'Ana Beatriz']) expect(within(area).queryByText(name)).not.toBeInTheDocument()
    expect(within(area).getByRole('link', { name: 'Conectar o WhatsApp' })).toHaveAttribute('href', '/conexoes')
    expect(within(area).getByRole('link', { name: 'Conectar o WhatsApp' })).toHaveClass('min-h-11')
  })

  it('com o WhatsApp já conectado, o vazio não pede para conectar de novo', async () => {
    mockApi({
      ...workspaceRoutes(),
      'GET /api/connections': { body: { connectors: [tool('whatsapp', 'WhatsApp Business', true)] } },
      'GET /api/notices': notices(),
    })
    renderHome()

    await screen.findByText('As conversas com seus clientes aparecem aqui quando o WhatsApp estiver conectado de verdade.')
    await waitFor(() => expect(within(summary()).queryByRole('link', { name: 'Conectar o WhatsApp' })).not.toBeInTheDocument())
  })

  it('conversas de verdade: no máximo 3, cada uma com o seu estado ("Precisa de você" em destaque)', async () => {
    localStorage.setItem(
      CONVERSATIONS_KEY,
      JSON.stringify([
        customer('a', 'Paula Reis', { control: 'human' }),
        customer('b', 'João Lima'),
        customer('c', 'Rita Alves', {
          control: 'human',
          messages: [
            { id: 'c-1', from: 'customer', text: 'Obrigada!', time: '09:00' },
            { id: 'c-2', from: 'human', text: 'Imagina!', time: '09:01' },
          ],
        }),
        customer('d', 'Carla Dias'),
      ]),
    )
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices() })
    renderHome()

    const area = await screen.findByRole('region', { name: 'Resumo da empresa' })
    const cards = await within(area).findAllByRole('link', { name: /Paula Reis|João Lima|Rita Alves|Carla Dias/ })
    expect(cards.map((c) => c.getAttribute('href'))).toEqual(['/conversas?c=a', '/conversas?c=b', '/conversas?c=c'])
    expect(within(cards[0]).getByText('Precisa de você')).toHaveClass('text-luvela-atencao-texto')
    expect(within(cards[1]).getByText('Luvela cuidando')).toBeInTheDocument()
    expect(within(cards[2]).getByText('Você respondeu')).toBeInTheDocument()
    expect(within(area).queryByText('Carla Dias')).not.toBeInTheDocument()
    expect(within(area).getByRole('link', { name: /Ver tudo/ })).toHaveAttribute('href', '/conversas')
  })

  it('Rotinas vazia: duas ideias prontas, e o toque leva o pedido ao chat', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': notices() })
    renderHome()
    await userEvent.click(await screen.findByRole('button', { name: 'Rotinas', pressed: false }))

    const ideas = within(summary()).getByRole('list', { name: 'Ideias de rotina' })
    const buttons = within(ideas).getAllByRole('button')
    expect(buttons).toHaveLength(2)
    expect(within(summary()).getByText(/eu monto a rotina no chat e só guardo depois do seu ok/)).toBeInTheDocument()

    await userEvent.click(within(ideas).getByRole('button', { name: /Cobrar quem atrasou/ }))

    expect(where()).toBe('/chat/novo {"text":"Cobre quem está atrasado todo dia 5"}')
  })

  it('Rotinas: no máximo 3, as ligadas primeiro', async () => {
    mockApi({
      ...workspaceRoutes(),
      'GET /api/automations': {
        body: {
          automations: [
            routine('1', 'Pausada um', false),
            routine('2', 'Ligada um', true),
            routine('3', 'Pausada dois', false),
            routine('4', 'Ligada dois', true),
          ],
        },
      },
      'GET /api/notices': notices(),
    })
    renderHome()
    await userEvent.click(await screen.findByRole('button', { name: 'Rotinas', pressed: false }))

    const cards = within(summary()).getAllByRole('link', { name: /Ligada|Pausada/ })
    expect(cards.map((c) => c.textContent)).toEqual([
      'Ligada umTodo dia 5, às 9h',
      'Ligada doisTodo dia 5, às 9h',
      'Pausada umTodo dia 5, às 9h · Pausada',
    ])
  })

  it('Conexões: no máximo 3, as conectadas primeiro, sem as que ainda não existem', async () => {
    mockApi({
      ...workspaceRoutes(),
      'GET /api/connections': {
        body: {
          connectors: [
            tool('site', 'Site e links', false),
            tool('google_maps', 'Google Maps', false),
            tool('gmail', 'Gmail', false, { comingSoon: true }),
            tool('whatsapp', 'WhatsApp Business', true),
            tool('payments', 'Pagamentos', false),
          ],
        },
      },
      'GET /api/notices': notices(),
    })
    renderHome()
    await waitFor(() => expect(tab('Conexões')).toBeInTheDocument())
    await userEvent.click(tab('Conexões'))

    const cards = within(summary()).getAllByRole('link', { name: /Autorizado|Não conectado/ })
    expect(cards.map((c) => c.textContent)).toEqual([
      'WhatsApp BusinessAutorizado',
      'Site e linksNão conectado',
      'Google MapsNão conectado',
    ])
  })
})

describe('como antes', () => {
  it('a caixa e as sugestões continuam levando o pedido ao chat, sem tela no pedido', async () => {
    mockApi({ ...workspaceRoutes(makeMe()), 'GET /api/notices': notices() })
    renderHome()

    await userEvent.click(await screen.findByRole('button', { name: 'Cobre quem está atrasado todo dia 5' }))

    expect(where()).toBe('/chat/novo {"text":"Cobre quem está atrasado todo dia 5"}')
  })
})
