// A moldura do app com a loja de verdade e o servidor de mentira: a Íris em cada tela, o painel da Luvela, a pílula
// "De olho" que leva aos avisos e a conversa em tela cheia no celular.
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { openMira } from '../lib/events'
import { StoreProvider } from '../lib/store'
import type { ChatMessage, MiraAction, Notice, Thread } from '../lib/types'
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
const iris = () => screen.queryByRole('button', { name: /^Falar com a Luvela/ })
// A máquina dos testes às vezes está ocupada: quem espera a moldura do app espera um pouco mais.
const SLOW = { timeout: 8000 }
const findIris = () => screen.findByRole('button', { name: /^Falar com a Luvela/ }, SLOW)
const panel = () => screen.queryByRole('complementary', { name: 'Luvela' })
/** O painel chega sob demanda (como a tela do Chat): espera ele aparecer. */
const findPanel = () => screen.findByRole('complementary', { name: 'Luvela' }, SLOW)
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

    expect(await screen.findByRole('button', { name: 'Falar com a Luvela · 1 aviso' })).toBeInTheDocument()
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

  it('qualquer tela pode chamar a Luvela com o que está aberto nela, e isso vai junto da mensagem', async () => {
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
    await userEvent.type(within(await findPanel()).getByRole('textbox', { name: 'Mensagem para a Luvela' }), 'O que falta?{Enter}')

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
    await userEvent.type(within(await findPanel()).getByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Oi{Enter}')
    await userEvent.click(within(panel()!).getByRole('button', { name: 'Fechar' }))

    expect(await screen.findByRole('button', { name: 'Falar com a Luvela · Preparando um exemplo…' }, SLOW)).toBeInTheDocument()
    expect(iris()!.querySelector('[data-iris]')).toHaveAttribute('data-iris', 'thinking')

    reply.resolve({
      status: 201,
      body: { id: 't1', title: 'Oi', messages: [{ id: 'm1', role: 'assistant', text: 'Oi! Cheguei.', proposal: null }] },
    })
    const waitingForYou = await screen.findByRole('button', { name: 'Falar com a Luvela · tenho uma resposta para você' }, SLOW)
    await waitFor(() => expect(waitingForYou.querySelector('[data-iris]')).toHaveAttribute('data-iris', 'attention'), SLOW)

    await userEvent.click(waitingForYou)
    expect(within(panel()!).getByText('Oi! Cheguei.')).toBeInTheDocument()
    await userEvent.click(within(panel()!).getByRole('button', { name: 'Fechar' }))
    expect(await screen.findByRole('button', { name: 'Falar com a Luvela' }, SLOW)).toBeInTheDocument()
  })

  it('no celular, o painel é a tela inteira: o resto do app fica inerte enquanto ele está aberto', async () => {
    phone()
    mockApi(routes())
    renderApp('/rotinas')

    await userEvent.click(await findIris())

    expect(await screen.findByRole('dialog', { name: 'Luvela' })).toHaveAttribute('aria-modal', 'true')
    expect(document.querySelector('main')).toHaveAttribute('inert')
    await userEvent.click(within(screen.getByRole('dialog', { name: 'Luvela' })).getByRole('button', { name: 'Fechar' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Luvela' })).not.toBeInTheDocument())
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
    await waitFor(() => expect(screen.getByRole('group', { name: 'A Luvela está de olho' })).toHaveFocus())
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

    await waitFor(() => expect(screen.getByRole('group', { name: 'A Luvela está de olho' })).toHaveFocus())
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

describe('o "feito" no robô do botão só vem quando a resposta concluiu uma tarefa', () => {
  /** Uma ação da resposta: por padrão, uma anotação feita pelo servidor (N3, executada). */
  function action(type: string, overrides: Partial<MiraAction> = {}): MiraAction {
    return {
      id: `act-${type}-${overrides.status ?? 'executed'}`,
      type,
      level: 'N3',
      status: 'executed',
      payload: { layer: 'identity', key: null, text: 'Sábado, 9h às 13h' },
      receipt: 'Anotei no Cérebro: Sábado, 9h às 13h',
      error: null,
      result: null,
      canUndo: false,
      threadId: 't1',
      messageId: 'm1',
      createdAt: '2026-11-09T12:00:00+00:00',
      decidedAt: null,
      executedAt: '2026-11-09T12:00:01+00:00',
      undoneAt: null,
      ...overrides,
    }
  }

  /**
   * Todos os estados que o robô do botão mostrou, na ordem (o "feito" dura 600 ms: olhar de vez em quando poderia
   * perdê-lo). Um robô novo (o botão volta quando o painel fecha) também conta.
   */
  function watchLauncher() {
    const seen: string[] = []
    const record = () => {
      for (const el of document.querySelectorAll<HTMLElement>('button[aria-label^="Falar com a Luvela"] [data-iris]')) {
        const state = el.dataset.iris
        if (state && seen.at(-1) !== state) seen.push(state)
      }
    }
    const observer = new MutationObserver(record)
    observer.observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['data-iris'] })
    record()
    return { seen, stop: () => observer.disconnect() }
  }

  /** Manda "Oi" pelo painel, fecha o painel e deixa a resposta chegar com ele fechado. Devolve o que o robô mostrou. */
  async function replyWithPanelClosed(reply: ChatMessage) {
    const answer = deferred<Reply>()
    mockApi({ ...routes(), 'POST /api/threads': () => answer.promise })
    renderApp('/rotinas')
    await userEvent.click(await findIris())
    await userEvent.type(within(await findPanel()).getByRole('textbox', { name: 'Mensagem para a Luvela' }), 'Oi{Enter}')
    await userEvent.click(within(panel()!).getByRole('button', { name: 'Fechar' }))
    await screen.findByRole('button', { name: 'Falar com a Luvela · Preparando um exemplo…' }, SLOW)

    const robot = watchLauncher()
    answer.resolve({
      status: 201,
      body: { id: 't1', title: 'Oi', messages: [{ id: 'u1', role: 'user', text: 'Oi', proposal: null }, reply] },
    })
    // Toda resposta que chega com o painel fechado é dita uma vez, com ou sem o "feito".
    expect(await screen.findByText('Pronto: respondi sua mensagem.', undefined, SLOW)).toBeInTheDocument()
    await screen.findByRole('button', { name: 'Falar com a Luvela · tenho uma resposta para você' }, SLOW)
    // Passado o instante do "Pronto", o robô fica com o ponto de "tem resposta" até o dono abrir.
    await waitFor(() => expect(screen.queryByText('Pronto: respondi sua mensagem.')).not.toBeInTheDocument(), SLOW)
    await waitFor(() => expect(iris()!.querySelector('[data-iris]')).toHaveAttribute('data-iris', 'attention'), SLOW)
    robot.stop()
    return robot.seen
  }

  const assistant = (actions: MiraAction[], extra: Partial<ChatMessage> = {}): ChatMessage => ({
    id: 'm1',
    role: 'assistant',
    text: 'Pronto, anotei.',
    proposal: null,
    actions,
    ...extra,
  })

  it.each([
    [
      'um cartão N2 esperando o ok do dono',
      assistant([
        action('remember_fact'),
        action('correct_fact', { level: 'N2', status: 'pending', receipt: null, executedAt: null }),
      ]),
    ],
    ['uma conta a pagar (dinheiro)', assistant([action('create_reminder'), action('create_payable')])],
    [
      'uma anotação feita no Financeiro (a chave Pix: dinheiro)',
      assistant([
        action('remember_fact', {
          payload: { layer: 'finance', key: 'pix', text: 'Pix: loja@exemplo' },
          receipt: 'Anotei no Cérebro: Pix: loja@exemplo',
          result: { factId: 7, layer: 'finance', outcome: 'created' },
        }),
      ]),
    ],
    ['só texto', assistant([])],
  ])('com %s: diz "Pronto", mas nunca mostra o "feito"', async (_name, reply) => {
    const seen = await replyWithPanelClosed(reply)

    expect(seen).toContain('thinking')
    expect(seen).not.toContain('done')
    expect(seen.at(-1)).toBe('attention')
  })

  it('uma anotação feita (remember_fact): o "feito" por um instante e depois o ponto de "tem resposta"', async () => {
    const seen = await replyWithPanelClosed(assistant([action('remember_fact')]))

    expect(seen).toContain('done')
    expect(seen.indexOf('done')).toBeGreaterThan(seen.indexOf('thinking'))
    expect(seen.at(-1)).toBe('attention')
  })
})
