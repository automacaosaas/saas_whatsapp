// A tela de entrar do lado do site de apresentação: o modo pelo endereço (/entrar, /criar-conta) e o pedido escrito no
// chat do site ("Seu pedido"), que a tela só mostra (quem lê de vez é o app, depois de entrar).
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { HANDOFF_KEY, savePendingPrompt } from '../site/handoff'
import { Auth } from './Auth'

const fake = vi.hoisted(() => ({
  store: {
    signUp: vi.fn(),
    logIn: vi.fn(),
    readSite: vi.fn(),
    sessionEnded: false,
  },
}))

vi.mock('../lib/store', () => ({ useStore: () => fake.store }))

beforeEach(() => {
  sessionStorage.clear()
  fake.store.sessionEnded = false
})

describe('Auth pelo endereço', () => {
  it('abre no modo pedido e avisa quando a pessoa troca de aba', async () => {
    const onModeChange = vi.fn()
    render(<Auth initialMode="login" onModeChange={onModeChange} />)
    expect(screen.getByRole('button', { name: 'Entrar', pressed: true })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Criar conta', pressed: false }))
    expect(onModeChange).toHaveBeenCalledExactlyOnceWith('signup')
    // Clicar na aba que já está aberta não avisa de novo.
    await userEvent.click(screen.getByRole('button', { name: 'Criar conta', pressed: true }))
    expect(onModeChange).toHaveBeenCalledOnce()
  })

  it('o endereço vale mais que o padrão; sem ele, quem perdeu a sessão abre em "Entrar"', () => {
    fake.store.sessionEnded = true
    const { unmount } = render(<Auth initialMode="signup" />)
    expect(screen.getByRole('button', { name: 'Criar conta', pressed: true })).toBeInTheDocument()
    unmount()
    render(<Auth />)
    expect(screen.getByRole('button', { name: 'Entrar', pressed: true })).toBeInTheDocument()
  })
})

describe('"Seu pedido"', () => {
  it('mostra o texto do site como texto (sem virar HTML) e não apaga', () => {
    savePendingPrompt('Anote: <b>fechamos</b> no feriado')
    render(<Auth />)
    const note = screen.getByText('Seu pedido:').closest('p') as HTMLElement
    expect(note).toHaveTextContent('Seu pedido: “Anote: <b>fechamos</b> no feriado” — começamos por ele.')
    expect(note.querySelector('b')).toBeNull()
    expect(sessionStorage.getItem(HANDOFF_KEY)).not.toBeNull()
  })

  it('sem pedido (ou com o armazenamento quebrado), nada aparece', () => {
    render(<Auth />)
    expect(screen.queryByText(/Seu pedido:/)).not.toBeInTheDocument()
  })
})
