// A moldura do app depois da revisão da Fase 1, com a loja de verdade e o servidor de mentira: a troca de tela diz qual
// é a tela nova (título da aba, foco no título ou aviso ao leitor de tela, W5), as áreas da página têm nome (QA6), o
// aviso de versão nova sai da frente do painel (W12) e o balão de primeira vez não tapa uma caixa de mensagem (W11).
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { setAssistantPanelOpen } from '../lib/assistant'
import { StoreProvider } from '../lib/store'
import { markUpdateReady } from '../lib/update'
import { mockApi } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { LocationProbe } from '../test/LocationProbe'
import { HINT_KEY } from './AssistantLauncher'
import { UpdateBanner } from './UpdateBanner'

const routes = () => ({
  ...workspaceRoutes(makeMe()),
  'GET /api/notices': { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } },
  'GET /api/reminders': { body: { reminders: [] } },
})

function renderApp(path: string) {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AppRoutes />
        <LocationProbe />
      </MemoryRouter>
    </StoreProvider>,
  )
}

const SLOW = { timeout: 8000 }
const sidebar = () => screen.getAllByRole('navigation', { name: 'Navegação principal' })[0]
const said = () => screen.getByTestId('screen-said')

beforeEach(() => {
  localStorage.clear()
  localStorage.setItem(HINT_KEY, '1')
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('troca de tela (W5)', () => {
  // A troca de tela espera a tela nova por 4 s (NEW_PAGE_WAIT_MS); no teste, a primeira vez que uma tela sob demanda
  // chega inclui o Vite preparar o arquivo dela, o que passava disso com a máquina carregada (a suíte inteira roda em
  // paralelo). As telas que estes testes abrem ficam prontas antes: o que se testa é o foco e o aviso, não o download.
  beforeAll(async () => {
    await Promise.all([import('../pages/Automations'), import('../pages/Plans')])
  }, 60_000)

  it('o título da aba diz a tela, e o menu que levou até ela continua com o foco (a tela nova é dita)', async () => {
    mockApi(routes())
    renderApp('/')
    await screen.findByRole('heading', { level: 1, name: 'Oi, Luiz! Como posso ajudar?' }, SLOW)
    await waitFor(() => expect(document.title).toBe('Início · Luvela'))

    const link = within(sidebar()).getByRole('link', { name: 'Rotinas' })
    await userEvent.click(link)

    await screen.findByRole('heading', { level: 1, name: 'Rotinas' }, SLOW)
    await waitFor(() => expect(document.title).toBe('Rotinas · Luvela'))
    expect(link).toHaveFocus()
    await waitFor(() => expect(said()).toHaveTextContent('Rotinas'))
  })

  it('o link tocado saiu junto com a tela velha: o foco vai para o título da tela nova, não para o <body>', async () => {
    mockApi(routes())
    renderApp('/rotinas')
    const pro = await screen.findByRole('link', { name: /Rotinas automáticas fazem parte do plano Pro/ }, SLOW)

    await userEvent.click(pro)

    const title = await screen.findByRole('heading', { level: 1, name: 'Planos' }, SLOW)
    await waitFor(() => expect(title).toHaveFocus())
    expect(title).toHaveAttribute('tabindex', '-1')
    await waitFor(() => expect(document.title).toBe('Planos · Luvela'))
  })

  it('a primeira tela, ao abrir o app, não puxa o foco', async () => {
    mockApi(routes())
    renderApp('/rotinas')
    await screen.findByRole('heading', { level: 1, name: 'Rotinas' }, SLOW)
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 50))
    })
    expect(screen.getByRole('heading', { level: 1, name: 'Rotinas' })).not.toHaveFocus()
    expect(said()).toHaveTextContent('')
  })
})

describe('as áreas da página têm nome (QA6)', () => {
  it('o menu lateral é uma área com nome, e a lista de Conversas não é uma segunda área sem nome', async () => {
    mockApi(routes())
    renderApp('/conversas')
    await screen.findByRole('heading', { level: 1, name: 'Conversas' }, SLOW)

    const areas = screen.getAllByRole('complementary')
    expect(areas.map((a) => a.getAttribute('aria-label'))).toEqual(['Menu'])
  })
})

describe('o aviso de versão nova (W12)', () => {
  afterEach(() => setAssistantPanelOpen(false))

  it('no computador, sai da frente enquanto o painel da Luvela está aberto, e volta quando ele fecha', async () => {
    render(<UpdateBanner />)
    act(() => markUpdateReady())
    expect(screen.getByText('Chegou uma versão nova da Luvela.')).toBeInTheDocument()

    act(() => setAssistantPanelOpen(true))
    // A saída é animada: espera ela acabar.
    await waitFor(() => expect(screen.queryByText('Chegou uma versão nova da Luvela.')).not.toBeInTheDocument())

    act(() => setAssistantPanelOpen(false))
    expect(await screen.findByText('Chegou uma versão nova da Luvela.')).toBeInTheDocument()
    // Embaixo, à esquerda da Íris (nunca em cima dela).
    expect(screen.getByRole('status')).toHaveClass('md:right-24')
  })
})

describe('o balão de primeira vez (W11)', () => {
  it('em cima da caixa de mensagem de Rotinas, ele espera escondido (e a Íris não aponta para ele)', async () => {
    localStorage.removeItem(HINT_KEY)
    // O jsdom não mede nada: aqui a caixa da tela e o balão ocupam o mesmo canto, como no celular de 375 px.
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      const corner = { left: 100, right: 360, top: 520, bottom: 680, width: 260, height: 160, x: 100, y: 520 }
      return { ...corner, toJSON: () => corner } as DOMRect
    })
    mockApi(routes())
    renderApp('/rotinas')

    const hint = await screen.findByText(/^Me chame de qualquer tela/, undefined, SLOW)
    await waitFor(() => expect(hint.parentElement).toHaveClass('invisible'))
    expect(hint.parentElement).toHaveAttribute('aria-hidden', 'true')
    expect(screen.getByRole('button', { name: /^Falar com a Luvela/ })).not.toHaveAttribute('aria-describedby')
  })

  it('sem caixa embaixo, o balão aparece', async () => {
    localStorage.removeItem(HINT_KEY)
    mockApi({ ...routes(), 'GET /api/connections': { body: { connectors: [] } } })
    renderApp('/conexoes')

    const hint = await screen.findByText(/^Me chame de qualquer tela/, undefined, SLOW)
    expect(hint.parentElement).not.toHaveClass('invisible')
    expect(screen.getByRole('button', { name: /^Falar com a Luvela/ })).toHaveAttribute('aria-describedby')
  })
})
