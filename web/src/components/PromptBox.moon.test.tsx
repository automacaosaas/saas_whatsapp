// A caixa de mensagem com a lua do mês: a lua entra antes do microfone em toda caixa; com o mês cheio (fora da
// demonstração), o campo vira o aviso com a data de volta, o "+" e o microfone saem, o enviar desliga e o rascunho
// fica guardado até a lua esvaziar. Na demonstração, a conversa nunca é pausada pela lua: só o microfone sai.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider, useStore } from '../lib/store'
import type { Me, UsageMeter } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe, makeMeter, workspaceRoutes } from '../test/fixtures'
import { installMedia, removeMedia } from '../test/media'
import { PromptBox } from './PromptBox'

const notices = { body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } }
const voice = { enabled: true, maxSeconds: 60, provider: 'Deepgram' }

function Refresh() {
  const { refreshMeter } = useStore()
  return (
    <button type="button" onClick={() => void refreshMeter()}>
      Buscar a lua
    </button>
  )
}

function renderBox(meter: UsageMeter, options: { me?: Partial<Me>; compact?: boolean; onSubmit?: (text: string) => void } = {}) {
  let current = meter
  const onSubmit = vi.fn(options.onSubmit ?? (() => undefined))
  mockApi({
    ...workspaceRoutes(makeMe({ plan: meter.plan, meter, ...options.me })),
    'GET /api/notices': notices,
    'GET /api/usage/meter': () => ({ body: current }),
  })
  render(
    <StoreProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <PromptBox onSubmit={onSubmit} compact={options.compact} />
        <Refresh />
      </MemoryRouter>
    </StoreProvider>,
  )
  return {
    onSubmit,
    async update(next: UsageMeter) {
      current = next
      await userEvent.click(screen.getByRole('button', { name: 'Buscar a lua' }))
    },
  }
}

const field = () => screen.queryByRole('textbox', { name: 'Mensagem para a Luvela' })
const ok = makeMeter({ percent: 23 })
const paused = (overrides: Partial<UsageMeter> = {}) =>
  makeMeter({ percent: 100, state: 'paused', paused: ['chat', 'voice', 'documents', 'site'], ...overrides })

afterEach(() => {
  removeMedia()
  vi.unstubAllGlobals()
})

describe('a lua na caixa de mensagem', () => {
  it('fica no grupo da direita, antes do microfone e do enviar', async () => {
    installMedia({ permission: 'granted' })
    renderBox(ok, { me: { voice } })
    const moon = await screen.findByRole('button', { name: 'Uso do mês: 23%' })
    const mic = await screen.findByRole('button', { name: 'Gravar áudio' })
    const send = screen.getByRole('button', { name: 'Enviar' })

    expect(moon.compareDocumentPosition(mic) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(mic.compareDocumentPosition(send) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    // Do lado oposto ao "+": o "+" abre o menu à esquerda, a lua o detalhe à direita.
    const add = screen.getByRole('button', { name: 'Adicionar' })
    expect(add.compareDocumentPosition(moon) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(moon.closest('.relative.flex')).toContainElement(send)
    // Alvo de 44 px.
    expect(moon).toHaveClass('h-11', 'min-w-11')
  })

  it('a caixa mede a própria largura (o rótulo encurta numa caixa estreita)', async () => {
    renderBox(ok)
    await screen.findByRole('button', { name: 'Uso do mês: 23%' })
    expect(document.querySelector('[data-composer]')).toHaveClass('[container-type:inline-size]')
  })
})

describe('mês cheio (pausado)', () => {
  it('Pro: o aviso no lugar do campo, sem "+" nem microfone, enviar desligado; o rascunho volta com a lua nova', async () => {
    installMedia({ permission: 'granted' })
    const { update, onSubmit } = renderBox(ok, { me: { voice } })
    await screen.findByRole('button', { name: 'Gravar áudio' })
    await userEvent.type(field()!, 'Cobre quem está atrasado')

    await update(paused())

    await waitFor(() => expect(field()).not.toBeInTheDocument())
    const notice = screen.getByTestId('composer-paused')
    expect(notice).toHaveTextContent(
      'Seu mês encheu. Eu volto a responder aqui em 1º de dezembro. Seus lembretes e avisos continuam. Ver planos',
    )
    expect(within(notice).getByRole('link', { name: 'Ver planos' })).toHaveAttribute('href', '/planos')
    // Texto normal, não erro.
    expect(notice).not.toHaveAttribute('role', 'alert')
    expect(screen.queryByRole('button', { name: 'Adicionar' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Gravar áudio' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Enviar' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Volta dia 1º: o uso do mês encheu' })).toBeInTheDocument()
    // A caixa não muda de altura de repente: o aviso tem a altura do campo.
    expect(notice).toHaveClass('min-h-[58px]')

    await update(makeMeter({ percent: 2, period: '2026-12', resetsOn: '2027-01-01' }))
    expect(await screen.findByRole('textbox', { name: 'Mensagem para a Luvela' })).toHaveValue('Cobre quem está atrasado')
    expect(screen.getByRole('button', { name: 'Adicionar' })).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('Grátis: "Conhecer o Pro"; Studio: sem link (a saída é a data)', async () => {
    const { update } = renderBox(paused({ plan: 'free' }), { compact: true })
    const notice = await screen.findByTestId('composer-paused')
    expect(notice).toHaveTextContent('O uso grátis deste mês acabou. Eu volto em 1º de dezembro. Conhecer o Pro')
    expect(within(notice).getByRole('link', { name: 'Conhecer o Pro' })).toHaveAttribute('href', '/planos?plano=pro')
    // Compacta (Chat, painel, Rotinas): a altura de uma linha do campo.
    expect(notice).toHaveClass('min-h-11')

    await update(paused({ plan: 'studio', carousels: { used: 7, limit: 20, premiumUsed: 2, premiumLimit: 5 } }))
    await waitFor(() =>
      expect(screen.getByTestId('composer-paused')).toHaveTextContent(
        'Seu mês encheu. Eu volto a responder aqui em 1º de dezembro. Seus lembretes, avisos e carrosséis continuam.',
      ),
    )
    expect(within(screen.getByTestId('composer-paused')).queryByRole('link')).not.toBeInTheDocument()
  })

  it('na demonstração, a conversa nunca é pausada pela lua: só o microfone sai', async () => {
    installMedia({ permission: 'granted' })
    const { onSubmit } = renderBox(paused({ demo: true }), { me: { voice, agentMode: 'demo' } })
    await screen.findByRole('button', { name: 'Volta dia 1º: o uso do mês encheu' })

    expect(screen.queryByTestId('composer-paused')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Gravar áudio' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Adicionar' })).toBeInTheDocument()
    await userEvent.type(field()!, 'Oi{Enter}')
    expect(onSubmit).toHaveBeenCalledWith('Oi')
  })

  it('no modo econômico, a caixa segue normal (só o rótulo ao lado da lua muda)', async () => {
    installMedia({ permission: 'granted' })
    renderBox(makeMeter({ percent: 100, state: 'economy', economyReserve: 10, paused: ['site'] }), { me: { voice } })
    await screen.findByRole('button', { name: 'Modo econômico: o uso do mês encheu' })
    expect(field()).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Gravar áudio' })).toBeInTheDocument()
  })
})
