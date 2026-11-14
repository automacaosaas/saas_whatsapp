import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MotionConfig } from 'motion/react'
import type { ComponentProps } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Me } from '../lib/types'
import { makeMe } from '../test/fixtures'
import { AssistantLauncher, HINT_KEY } from './AssistantLauncher'

type Props = ComponentProps<typeof AssistantLauncher>

function renderAt(path: string, overrides: Partial<Props> = {}) {
  const onOpen = vi.fn()
  const props: Props = {
    me: makeMe(),
    panelOpen: false,
    state: 'idle',
    count: 0,
    label: 'Falar com a Luvela',
    status: '',
    panelId: 'painel',
    onOpen,
    ...overrides,
  }
  const view = render(
    <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <AssistantLauncher {...props} />
    </MemoryRouter>,
  )
  return { ...view, onOpen, props }
}

const iris = () => screen.queryByRole('button', { name: /^Falar com a Luvela/ })

beforeEach(() => {
  // A maioria dos testes já viu o balão de primeira vez.
  localStorage.setItem(HINT_KEY, '1')
})

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
  document.getElementById('root')?.remove()
})

describe('onde a Íris aparece', () => {
  it.each(['/conexoes', '/rotinas', '/cerebro', '/conversas', '/criar', '/planos', '/privacidade'])('em %s', (path) => {
    renderAt(path)

    expect(iris()).toBeInTheDocument()
  })

  it.each(['/', '/chat/novo', '/chat/abc'])('some em %s, que já tem a caixa de mensagem', (path) => {
    renderAt(path)

    expect(iris()).not.toBeInTheDocument()
  })

  it('some com o painel aberto (a Íris passa para o cabeçalho dele)', () => {
    renderAt('/conexoes', { panelOpen: true })

    expect(iris()).not.toBeInTheDocument()
  })

  it('some quando outra parte pede (a folha de avisos, a conversa em tela cheia)', () => {
    renderAt('/conexoes', { hidden: true })

    expect(iris()).not.toBeInTheDocument()
  })

  it('some com uma folha aberta (o app inteiro fica inerte) e volta quando ela fecha', async () => {
    const root = document.body.appendChild(Object.assign(document.createElement('div'), { id: 'root' }))
    renderAt('/conexoes')
    expect(iris()).toBeInTheDocument()

    await act(async () => root.setAttribute('inert', ''))
    expect(iris()).not.toBeInTheDocument()

    await act(async () => root.removeAttribute('inert'))
    expect(iris()).toBeInTheDocument()
  })

  it('some com o teclado do celular aberto', async () => {
    vi.stubGlobal(
      'matchMedia',
      vi.fn((query: string) => ({
        matches: query === '(pointer: coarse)',
        media: query,
        addEventListener: () => {},
        removeEventListener: () => {},
      })),
    )
    const field = document.body.appendChild(document.createElement('textarea'))
    renderAt('/conexoes')
    expect(iris()).toBeInTheDocument()

    await act(async () => field.focus())
    expect(iris()).not.toBeInTheDocument()

    await act(async () => field.blur())
    expect(await screen.findByRole('button', { name: /^Falar com a Luvela/ })).toBeInTheDocument()
    field.remove()
  })
})

describe('o botão', () => {
  it('tem 44 px ou mais, o nome do que faz e aponta para o painel', () => {
    renderAt('/conexoes', { label: 'Falar com a Luvela · 2 avisos', state: 'attention', count: 2 })

    const button = screen.getByRole('button', { name: 'Falar com a Luvela · 2 avisos' })
    expect(button).toHaveAttribute('aria-controls', 'painel')
    expect(button).toHaveAttribute('aria-expanded', 'false')
    // Um círculo de 52 px (56 no computador) com o robô dentro.
    expect(button).toHaveClass('h-[52px]', 'w-[52px]', 'md:h-14', 'md:w-14', 'rounded-full')
    // O robô de 46 px no computador (o jsdom não tem matchMedia, então vale o computador).
    expect(button.querySelector('[data-iris]')).toHaveStyle({ width: '46px', height: '46px' })
    expect(button.querySelector('[data-iris]')).toHaveAttribute('data-iris', 'attention')
  })

  it('no celular, o robô de 42 px no botão de 52', () => {
    vi.stubGlobal(
      'matchMedia',
      vi.fn((query: string) => ({ matches: false, media: query, addEventListener: () => {}, removeEventListener: () => {} })),
    )
    renderAt('/conexoes')

    expect(iris()!.querySelector('[data-iris]')).toHaveStyle({ width: '42px' })
  })

  it('o robô do botão é o vivo da tela (pisca e segue o mouse); é decoração, o nome está no botão', () => {
    renderAt('/conexoes', { label: 'Falar com a Luvela' })

    const robot = iris()!.querySelector('[data-iris]')!
    expect(robot).toHaveAttribute('data-iris-alive', 'true')
    expect(robot).toHaveAttribute('aria-hidden', 'true')
    expect(robot.querySelector('svg[data-robot]')).toHaveAttribute('data-variant', 'solid')
  })

  it('com menos movimento, o robô do botão fica parado', () => {
    render(
      <MotionConfig reducedMotion="always">
        <MemoryRouter initialEntries={['/conexoes']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <AssistantLauncher
            me={makeMe()}
            panelOpen={false}
            state="idle"
            count={0}
            label="Falar com a Luvela"
            status=""
            panelId="painel"
            onOpen={() => {}}
          />
        </MemoryRouter>
      </MotionConfig>,
    )

    const robot = iris()!.querySelector('[data-iris]')!
    expect(robot).not.toHaveAttribute('data-iris-alive')
    expect(robot).toHaveAttribute('data-iris-motion', 'still')
  })

  it('o toque abre a Luvela', async () => {
    const { onOpen } = renderAt('/rotinas')

    await userEvent.click(iris()!)

    expect(onOpen).toHaveBeenCalledOnce()
  })

  it('o que muda e importa vai para a região de status (só onde a Íris flutua)', () => {
    renderAt('/rotinas', { status: 'Não consegui agora. Tento de novo?', state: 'error' })

    expect(screen.getByRole('status')).toHaveTextContent('Não consegui agora. Tento de novo?')
  })

  it('no Início e no Chat não há região de status da Íris', () => {
    renderAt('/', { status: 'Pronto: respondi sua mensagem.' })

    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })
})

describe('a primeira vez', () => {
  beforeEach(() => localStorage.clear())

  it('um balão explica e some com "Entendi" (e não volta)', async () => {
    const first = renderAt('/conexoes')
    const note = screen.getByText('Me chame de qualquer tela. É só escrever o que você precisa.')
    expect(iris()).toHaveAccessibleDescription(note.textContent!)

    await userEvent.click(screen.getByRole('button', { name: 'Entendi' }))

    expect(screen.queryByText(/Me chame de qualquer tela/)).not.toBeInTheDocument()
    expect(localStorage.getItem(HINT_KEY)).toBe('1')
    // O botão tocado sumiu: o foco foi para a Íris, que ficou no lugar.
    expect(iris()).toHaveFocus()
    first.unmount()
    renderAt('/rotinas')
    expect(screen.queryByText(/Me chame de qualquer tela/)).not.toBeInTheDocument()
  })

  it('usar a Íris também conta como visto', async () => {
    renderAt('/conexoes')

    await userEvent.click(iris()!)

    expect(localStorage.getItem(HINT_KEY)).toBe('1')
  })

  it('só fala em áudio quando a voz está ligada', () => {
    const voice = (enabled: boolean): Me => ({
      ...makeMe(),
      voice: { enabled, maxSeconds: 60, provider: enabled ? 'Deepgram' : null },
    })
    const view = renderAt('/conexoes', { me: voice(true) })
    expect(screen.getByText('Me chame de qualquer tela. Pode escrever ou mandar áudio.')).toBeInTheDocument()
    view.unmount()

    renderAt('/conexoes', { me: voice(false) })
    expect(screen.getByText('Me chame de qualquer tela. É só escrever o que você precisa.')).toBeInTheDocument()
  })

  it('não aparece onde a Íris não flutua', () => {
    renderAt('/')

    expect(screen.queryByText(/Me chame de qualquer tela/)).not.toBeInTheDocument()
  })
})
