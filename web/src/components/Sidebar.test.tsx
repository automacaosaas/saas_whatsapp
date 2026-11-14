import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Conversation, Me, Watch } from '../lib/types'
import { makeMe, makeNotice } from '../test/fixtures'
import { LocationProbe } from '../test/LocationProbe'
import { renderAt } from '../test/utils'
import { Sidebar } from './Sidebar'

const store = vi.hoisted(() => ({
  me: null as Me | null,
  conversations: [] as Conversation[],
  threadList: [],
  watch: null as Watch | null,
  signOut: vi.fn(),
}))
vi.mock('../lib/store', () => ({ useStore: () => store }))

/** Conversa de cliente de verdade; por padrão, com você no controle e o cliente esperando. */
function conversation(overrides: Partial<Conversation> = {}): Conversation {
  return {
    id: 'c',
    name: 'Cliente',
    phone: '',
    color: 'bg-sky-400',
    tag: 'Dúvida',
    control: 'human',
    unread: 1,
    messages: [{ id: 'm1', from: 'customer', text: 'Oi?', time: '10:00' }],
    ...overrides,
  }
}

const account = () => screen.getByRole('button', { name: /^Sua conta:/ })

beforeEach(() => {
  store.me = makeMe()
  store.conversations = []
  store.watch = null
  store.signOut.mockClear()
})

describe('Sidebar', () => {
  it('o menu tem as mesmas telas do celular (abas e "Mais"); a conta fica no rodapé', () => {
    renderAt(<Sidebar />)

    const menu = screen.getByRole('navigation', { name: 'Navegação principal' })
    expect(within(menu).getAllByRole('link').map((l) => l.getAttribute('href'))).toEqual([
      '/',
      '/conversas',
      '/criar',
      '/rotinas',
      '/cerebro',
      '/conexoes',
    ])
  })

  it('no Studio, Planos fica no menu da conta (o caminho para ver ou mudar o plano não some)', async () => {
    store.me = makeMe({ plan: 'studio' })
    renderAt(<Sidebar />)
    expect(account()).toHaveTextContent('Plano Studio')
    expect(account()).toHaveAttribute('aria-expanded', 'false')
    // O cartão de convite é só para o Grátis.
    expect(screen.queryByText('Deixe a Luvela cuidar')).not.toBeInTheDocument()

    await userEvent.click(account())

    expect(account()).toHaveAttribute('aria-expanded', 'true')
    const items = screen.getByRole('list', { name: 'Sua conta' })
    expect(account()).toHaveAttribute('aria-controls', items.parentElement!.id)
    expect(within(items).getAllByRole('link').map((l) => [l.textContent, l.getAttribute('href')])).toEqual([
      ['Planos', '/planos'],
      ['Privacidade e segurança', '/privacidade'],
    ])
    expect(within(items).getByRole('button', { name: 'Sair' })).toBeInTheDocument()
    for (const item of [...within(items).getAllByRole('link'), within(items).getByRole('button', { name: 'Sair' })]) {
      expect(item).toHaveClass('min-h-11')
    }
  })

  it('o botão da conta diz de quem é, com o nome e o plano', () => {
    renderAt(<Sidebar />)

    expect(account()).toHaveAccessibleName('Sua conta: Luiz Souza, Plano Grátis')
    expect(account()).toHaveClass('min-h-12')
  })

  it('o menu da conta fecha com Esc e devolve o foco ao botão', async () => {
    renderAt(<Sidebar />)
    await userEvent.click(account())
    await userEvent.tab()
    expect(within(screen.getByRole('list', { name: 'Sua conta' })).getByRole('link', { name: 'Planos' })).toHaveFocus()

    await userEvent.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('list', { name: 'Sua conta' })).not.toBeInTheDocument())
    expect(account()).toHaveFocus()
    expect(account()).toHaveAttribute('aria-expanded', 'false')
  })

  it('o menu da conta fecha com um toque fora e ao escolher um item; Sair sai', async () => {
    renderAt(
      <>
        <Sidebar />
        <LocationProbe />
      </>,
      '/rotinas',
    )
    await userEvent.click(account())
    await userEvent.click(screen.getByText('Chats recentes'))
    await waitFor(() => expect(screen.queryByRole('list', { name: 'Sua conta' })).not.toBeInTheDocument())

    await userEvent.click(account())
    await userEvent.click(within(screen.getByRole('list', { name: 'Sua conta' })).getByRole('link', { name: 'Privacidade e segurança' }))
    expect(screen.getByTestId('location').textContent).toBe('/privacidade')
    await waitFor(() => expect(screen.queryByRole('list', { name: 'Sua conta' })).not.toBeInTheDocument())

    await userEvent.click(account())
    await userEvent.click(within(screen.getByRole('list', { name: 'Sua conta' })).getByRole('button', { name: 'Sair' }))
    expect(store.signOut).toHaveBeenCalledOnce()
  })

  it('no Grátis, o convite diz que WhatsApp e rotinas ainda estão chegando', () => {
    store.me = makeMe({ plan: 'free' })
    renderAt(<Sidebar />)

    expect(screen.getByText('WhatsApp e rotinas chegando no Pro.')).toBeInTheDocument()
  })

  it('"De olho" é um botão que leva aos avisos do Início', async () => {
    store.watch = { brief: 'Separei 2 avisos para você.', checkedAt: new Date(), notices: [makeNotice(), makeNotice({ id: '2' })] }
    renderAt(
      <>
        <Sidebar />
        <LocationProbe />
      </>,
      '/rotinas',
    )

    const pill = screen.getByRole('button', { name: 'De olho, 2 avisos. Ver avisos' })
    await userEvent.click(pill)

    expect(screen.getByTestId('location').textContent).toBe('/')
  })

  it('conversa de exemplo não vira número', () => {
    store.conversations = [conversation({ unread: 3, demo: true })]
    renderAt(<Sidebar />)

    expect(screen.getByRole('link', { name: 'Conversas' }).textContent).toBe('Conversas')
  })

  it('o número de Conversas conta quem espera por você, não as mensagens que a Luvela já respondeu', () => {
    store.conversations = [
      conversation({ id: 'a' }),
      conversation({ id: 'b', control: 'agent', unread: 4 }),
      conversation({
        id: 'c',
        unread: 2,
        messages: [
          { id: 'm1', from: 'customer', text: 'Oi?', time: '10:00' },
          { id: 'm2', from: 'human', text: 'Oi! Já te ajudo.', time: '10:01' },
        ],
      }),
    ]
    renderAt(<Sidebar />)

    const link = screen.getByRole('link', { name: 'Conversas, 1 precisa de você' })
    expect(within(link).getByText('1')).toHaveAttribute('aria-hidden', 'true')
  })
})
