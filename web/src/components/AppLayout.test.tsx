// A moldura do app com a loja de verdade e o servidor de mentira: a Íris em cada tela, o painel da Mira, a pílula
// "De olho" que leva aos avisos e a conversa em tela cheia no celular.
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { openMira } from '../lib/events'
import { StoreProvider } from '../lib/store'
import type { Notice, Thread } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe, makeNotice, workspaceRoutes } from '../test/fixtures'
import { LocationProbe } from '../test/LocationProbe'
import { HINT_KEY } from './AssistantLauncher'

function routes(notices: Notice[] = []) {
  return {
    ...workspaceRoutes(makeMe()),
    'GET /api/notices': {
      body: {
        brief: notices.length ? 'Separei 1 aviso para você. O mais importante: falta conectar o WhatsApp.' : 'Tudo certo por aqui!',
        checkedAt: new Date().toISOString(),
        notices,
      },
    },
  }
}

function renderApp(path = '/') {
  return render(
    <StoreProvider>
      <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AppRoutes />
        <LocationProbe />
      </MemoryRouter>
    </StoreProvider>,
  )
}

const where = () => screen.getByTestId('location').textContent
const iris = () => screen.queryByRole('button', { name: /^Falar com a Mira/ })
// A máquina dos testes às vezes está ocupada: quem espera a moldura do app espera um pouco mais.
const SLOW = { timeout: 8000 }
const findIris = () => screen.findByRole('button', { name: /^Falar com a Mira/ }, SLOW)
const panel = () => screen.queryByRole('complementary', { name: 'Mira' })
/** O painel chega sob demanda (como a tela do Chat): espera ele aparecer. */
const findPanel = () => screen.findByRole('complementary', { name: 'Mira' }, SLOW)
const sidebar = () => screen.getAllByRole('navigation', { name: 'Navegação principal' })[0]
const appBar = () => document.querySelector('main > header')

function phone() {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({ matches: false, media: query, addEventListener: () => {}, removeEventListener: () => {} })),
  )
}

beforeEach(() => {
  localStorage.clear()
  localStorage.setItem(HINT_KEY, '1')
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('a Íris em cada tela', () => {
  it('não flutua no Início (que já tem a caixa); aparece ao ir para Rotinas', async () => {
    mockApi(routes())
    renderApp('/')
    await screen.findByRole('heading', { level: 1, name: 'Oi, Luiz! Como posso ajudar?' })
    expect(iris()).not.toBeInTheDocument()

    await userEvent.click(within(sidebar()).getByRole('link', { name: 'Rotinas' }))

    expect(await findIris()).toBeInTheDocument()
    expect(where()).toBe('/rotinas')
  })

  it('abre o painel, a Íris passa para ele, e Esc devolve o foco para a Íris', async () => {
    mockApi(routes())
    renderApp('/rotinas')

    await userEvent.click(await findIris())

    expect(within(await findPanel()).getByText('Em Rotinas')).toBeInTheDocument()
    expect(iris()).not.toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(panel()).not.toBeInTheDocument())
    expect(await findIris()).toHaveFocus()
  })

  it('o ponto da Íris é o mesmo número da pílula "De olho"', async () => {
    mockApi(routes([makeNotice()]))
    renderApp('/rotinas')

    expect(await screen.findByRole('button', { name: 'Falar com a Mira · 1 aviso' })).toBeInTheDocument()
  })
})

describe('o painel acompanha a tela', () => {
  it('no computador, trocar de tela mantém o painel e a etiqueta acompanha; no Início ele fecha', async () => {
    mockApi(routes())
    renderApp('/rotinas')
    await userEvent.click(await findIris())
    expect(within(await findPanel()).getByText('Em Rotinas')).toBeInTheDocument()

    await userEvent.click(within(sidebar()).getByRole('link', { name: 'Conexões' }))
    expect(await within(panel()!).findByText('Em Conexões')).toBeInTheDocument()

    await userEvent.click(within(sidebar()).getByRole('link', { name: 'Início' }))
    await waitFor(() => expect(panel()).not.toBeInTheDocument())
    expect(where()).toBe('/')
  })

  it('qualquer tela pode chamar a Mira com o que está aberto nela, e isso vai junto da mensagem', async () => {
    const created: Thread = {
      id: 't1',
      title: 'O que falta?',
      messages: [
        { id: 'u1', role: 'user', text: 'O que falta?', proposal: null },
        { id: 'm1', role: 'assistant', text: 'Falta conectar o WhatsApp.', proposal: null },
      ],
    }
    const server = mockApi({ ...routes(), 'POST /api/threads': { status: 201, body: created } })
    renderApp('/conexoes')
    await findIris()

    act(() => {
      expect(openMira({ screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' })).toBe(true)
    })
    await userEvent.type(within(await findPanel()).getByRole('textbox', { name: 'Mensagem para a Mira' }), 'O que falta?{Enter}')

    expect(await within(panel()!).findByText('Falta conectar o WhatsApp.')).toBeInTheDocument()
    expect(server.called('POST', '/api/threads')[0].body).toEqual({
      text: 'O que falta?',
      context: { screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' },
    })
  })

  it('a resposta que chega com o painel fechado: a Íris fica com o ponto até o dono abrir', async () => {
    const reply = deferred<Reply>()
    mockApi({ ...routes(), 'POST /api/threads': () => reply.promise })
    renderApp('/rotinas')
    await userEvent.click(await findIris())
    await userEvent.type(within(await findPanel()).getByRole('textbox', { name: 'Mensagem para a Mira' }), 'Oi{Enter}')
    await userEvent.click(within(panel()!).getByRole('button', { name: 'Fechar' }))

    expect(await screen.findByRole('button', { name: 'Falar com a Mira · Preparando um exemplo…' }, SLOW)).toBeInTheDocument()
    expect(iris()!.querySelector('[data-iris]')).toHaveAttribute('data-iris', 'thinking')

    reply.resolve({
      status: 201,
      body: { id: 't1', title: 'Oi', messages: [{ id: 'm1', role: 'assistant', text: 'Oi! Cheguei.', proposal: null }] },
    })
    const waitingForYou = await screen.findByRole('button', { name: 'Falar com a Mira · tenho uma resposta para você' }, SLOW)
    await waitFor(() => expect(waitingForYou.querySelector('[data-iris]')).toHaveAttribute('data-iris', 'attention'), SLOW)

    await userEvent.click(waitingForYou)
    expect(within(panel()!).getByText('Oi! Cheguei.')).toBeInTheDocument()
    await userEvent.click(within(panel()!).getByRole('button', { name: 'Fechar' }))
    expect(await screen.findByRole('button', { name: 'Falar com a Mira' }, SLOW)).toBeInTheDocument()
  })

  it('no celular, o painel é a tela inteira: o resto do app fica inerte enquanto ele está aberto', async () => {
    phone()
    mockApi(routes())
    renderApp('/rotinas')

    await userEvent.click(await findIris())

    expect(await screen.findByRole('dialog', { name: 'Mira' })).toHaveAttribute('aria-modal', 'true')
    expect(document.querySelector('main')).toHaveAttribute('inert')
    await userEvent.click(within(screen.getByRole('dialog', { name: 'Mira' })).getByRole('button', { name: 'Fechar' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Mira' })).not.toBeInTheDocument())
    expect(document.querySelector('main')).not.toHaveAttribute('inert')
  })
})

describe('"De olho" leva aos avisos', () => {
  /** A pílula de um lugar (a barra lateral ou a barra de cima do celular), já com o número de avisos. */
  async function pill(place: () => Element | null) {
    await waitFor(() => expect(place()).not.toBeNull())
    return within(place() as HTMLElement).findByRole('button', { name: /^De olho, .*1 aviso\. Ver avisos$/ })
  }

  it('na barra lateral: vai ao Início e põe o foco no painel de avisos', async () => {
    mockApi(routes([makeNotice()]))
    renderApp('/rotinas')

    await userEvent.click(await pill(() => document.querySelector('aside')))

    expect(where()).toBe('/')
    await waitFor(() => expect(screen.getByRole('group', { name: 'A Mira está de olho' })).toHaveFocus())
  })

  it('no celular, de outra tela: abre a lista na folha; um aviso que leva a outro lugar fecha a folha', async () => {
    phone()
    mockApi(routes([makeNotice()]))
    renderApp('/rotinas')

    await userEvent.click(await pill(appBar))

    const sheet = screen.getByRole('dialog', { name: 'Avisos' })
    expect(within(sheet).getByText('Falta conectar o WhatsApp')).toBeInTheDocument()
    expect(iris()).not.toBeInTheDocument()
    await userEvent.click(within(sheet).getByRole('link', { name: 'Conectar' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Avisos' })).not.toBeInTheDocument())
    expect(where()).toBe('/conexoes')
  })

  it('no celular, no Início: rola até os avisos (sem abrir outra lista)', async () => {
    phone()
    mockApi(routes([makeNotice()]))
    renderApp('/')

    await userEvent.click(await pill(appBar))

    await waitFor(() => expect(screen.getByRole('group', { name: 'A Mira está de olho' })).toHaveFocus())
    expect(screen.queryByRole('dialog', { name: 'Avisos' })).not.toBeInTheDocument()
  })
})

describe('no celular, a conversa com um cliente em tela cheia', () => {
  it('sem a barra do app em cima e sem a Íris por cima da caixa', async () => {
    phone()
    mockApi(routes())
    renderApp('/conversas')
    await screen.findByRole('heading', { level: 1, name: 'Conversas' })
    expect(appBar()).not.toBeNull()
    expect(await findIris()).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /Ana Beatriz/ }))

    expect(where()).toBe('/conversas?c=c3')
    expect(appBar()).toBeNull()
    expect(iris()).not.toBeInTheDocument()
  })

  it('na tela larga (1280 px ou mais), a Íris continua: a conversa fica no meio da coluna, longe do canto', async () => {
    mockApi(routes())
    renderApp('/conversas?c=c3')

    expect(await findIris()).toBeInTheDocument()
  })

  it('num computador ou tablet mais estreito, a Íris sai enquanto a conversa está aberta (a caixa fica perto do canto)', async () => {
    vi.stubGlobal(
      'matchMedia',
      vi.fn((query: string) => ({
        matches: query === '(min-width: 768px)',
        media: query,
        addEventListener: () => {},
        removeEventListener: () => {},
      })),
    )
    mockApi(routes())
    renderApp('/conversas')
    expect(await findIris()).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /Ana Beatriz/ }))

    await waitFor(() => expect(iris()).not.toBeInTheDocument())
  })
})
