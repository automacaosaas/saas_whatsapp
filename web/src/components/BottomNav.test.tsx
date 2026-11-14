import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Conversation } from '../lib/types'
import { renderAt } from '../test/utils'
import { BottomNav } from './BottomNav'

const store = vi.hoisted(() => ({
  me: { user: { name: 'Luiz Souza' }, plan: 'pro' },
  conversations: [] as Conversation[],
  signOut: vi.fn(() => Promise.resolve()),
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

beforeEach(() => {
  store.conversations = [
    conversation({ id: 'a' }),
    conversation({ id: 'b' }),
    // A Luvela está cuidando desta, com mensagens que você ainda não leu: não é trabalho seu.
    conversation({ id: 'c', control: 'agent', unread: 4 }),
  ]
})

describe('BottomNav', () => {
  it('mostra as quatro abas e o botão Mais', () => {
    renderAt(<BottomNav />)
    const bar = screen.getByRole('navigation', { name: 'Navegação principal' })

    const links = within(bar).getAllByRole('link')
    expect(links.map((l) => l.getAttribute('href'))).toEqual(['/', '/conversas', '/criar', '/rotinas'])
    expect(within(bar).getByRole('button', { name: 'Mais' })).toBeInTheDocument()
  })

  it('o número de Conversas conta quem espera por você, não as mensagens que a Luvela já respondeu', () => {
    renderAt(<BottomNav />)

    const tab = screen.getByRole('link', { name: 'Conversas, 2 precisam de você' })
    expect(within(tab).getByText('2')).toHaveAttribute('aria-hidden', 'true')
  })

  it('conversas de exemplo não viram número', () => {
    store.conversations = [conversation({ id: 'a', demo: true }), conversation({ id: 'b', demo: true })]
    renderAt(<BottomNav />)

    expect(screen.getByRole('link', { name: 'Conversas' }).textContent).toBe('Conversas')
  })

  it('marca a aba da rota atual', () => {
    renderAt(<BottomNav />, '/rotinas')

    expect(screen.getByRole('link', { name: 'Rotinas' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: 'Início' })).not.toHaveAttribute('aria-current')
  })

  it('"Mais" abre a folha com o resto do menu e o Sair', async () => {
    renderAt(<BottomNav />)
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Mais' }))

    const sheet = screen.getByRole('dialog', { name: 'Mais opções' })
    expect(within(sheet).getAllByRole('link').map((l) => [l.textContent, l.getAttribute('href')])).toEqual([
      ['Cérebro', '/cerebro'],
      ['Conexões', '/conexoes'],
      ['Planos', '/planos'],
      ['Privacidade e segurança', '/privacidade'],
    ])
    expect(within(sheet).getByText(/Plano Pro/)).toBeInTheDocument()

    await userEvent.click(within(sheet).getByRole('button', { name: 'Sair' }))
    expect(store.signOut).toHaveBeenCalledOnce()
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('na folha "Mais", as telas vêm antes de uma divisória fina; depois, a conta (a mesma do computador) e Sair', async () => {
    renderAt(<BottomNav />)
    await userEvent.click(screen.getByRole('button', { name: 'Mais' }))

    const sheet = screen.getByRole('dialog', { name: 'Mais opções' })
    const screens = within(sheet).getByRole('list', { name: 'Telas' })
    const account = within(sheet).getByRole('list', { name: 'Sua conta' })
    expect(within(screens).getAllByRole('link').map((l) => l.textContent)).toEqual(['Cérebro', 'Conexões'])
    expect(within(account).getAllByRole('link').map((l) => l.textContent)).toEqual(['Planos', 'Privacidade e segurança'])
    expect(within(account).getByRole('button', { name: 'Sair' })).toBeInTheDocument()
    expect(screens.nextElementSibling?.tagName).toBe('HR')
  })

  it('"Mais" fica marcado também nas telas da conta', () => {
    renderAt(<BottomNav />, '/planos')

    expect(screen.getByRole('button', { name: 'Mais' })).toHaveClass('text-mira-ink')
  })

  it('a folha fecha com Esc', async () => {
    renderAt(<BottomNav />)
    await userEvent.click(screen.getByRole('button', { name: 'Mais' }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()

    await userEvent.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('com a folha aberta, o Tab fica nela e o app por trás fica inerte', async () => {
    // O app de verdade mora em #root; a folha vai para fora dele (no body).
    const root = document.body.appendChild(Object.assign(document.createElement('div'), { id: 'root' }))
    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <BottomNav />
      </MemoryRouter>,
      { container: root },
    )
    const opener = screen.getByRole('button', { name: 'Mais' })

    await userEvent.click(opener)
    const sheet = screen.getByRole('dialog', { name: 'Mais opções' })
    expect(root).toHaveAttribute('inert')

    for (let i = 0; i < 8; i++) {
      await userEvent.tab()
      expect(sheet).toContainElement(document.activeElement as HTMLElement)
    }
    for (let i = 0; i < 8; i++) {
      await userEvent.tab({ shift: true })
      expect(sheet).toContainElement(document.activeElement as HTMLElement)
    }

    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(root).not.toHaveAttribute('inert')
    expect(opener).toHaveFocus()
  })
})
