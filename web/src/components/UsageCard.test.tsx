// "Seu uso deste mês" no topo de Planos: a lua da caixa por extenso (a barra grande do uso do mês, uma barra por parte,
// os carrosséis do Studio à parte e a linha da demonstração), com os números do servidor. Sem "Ver planos".
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ReactNode } from 'react'
import { FORBIDDEN_WORDS } from '../lib/meter'
import { StoreProvider, useStore } from '../lib/store'
import type { Me, UsageMeter } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe, makeMeter, workspaceRoutes } from '../test/fixtures'
import { UsageCard } from './UsageCard'

afterEach(() => {
  vi.unstubAllGlobals()
})

const notices = { body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } }

/** Como no app: a tela de Planos só existe com a conta aberta. */
function SignedIn({ children }: { children: ReactNode }) {
  const { me } = useStore()
  return me ? children : null
}

function renderCard(meterRoute: Reply | (() => Reply | Promise<Reply>), me: Me = makeMe({ plan: 'pro' })) {
  const api = mockApi({ ...workspaceRoutes(me), 'GET /api/notices': notices, 'GET /api/usage/meter': meterRoute })
  render(
    <StoreProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <SignedIn>
          <UsageCard id="uso" />
        </SignedIn>
      </MemoryRouter>
    </StoreProvider>,
  )
  return api
}

const card = () => screen.getByRole('region', { name: 'Seu uso deste mês' })
const items = () => within(card()).getAllByRole('listitem').map((item) => item.textContent)

describe('Seu uso deste mês (Planos)', () => {
  it('quando renova, a barra grande do uso do mês e uma barra fina por parte', async () => {
    renderCard({ body: makeMeter({ percent: 37 }) })

    expect(await within(await screen.findByRole('region', { name: 'Seu uso deste mês' })).findByText('Renova em 1º de dezembro.')).toBeInTheDocument()
    expect(card()).toHaveAttribute('id', 'uso')
    const total = within(card()).getByRole('meter', { name: 'Uso do mês' })
    expect(total).toHaveAttribute('aria-valuenow', '37')
    expect(total).toHaveAttribute('aria-valuemax', '100')
    expect(total).toHaveAttribute('aria-valuetext', '37% do mês usado')
    expect(items()).toEqual(['Pedidos29%', 'Áudios3%', 'Notas fiscais4%', 'Leitura do site1%'])
    expect(within(card()).getByRole('meter', { name: 'Pedidos' })).toHaveAttribute('aria-valuetext', '29% do mês')
    // Já está nos planos: sem "Ver planos".
    expect(within(card()).queryByRole('link')).not.toBeInTheDocument()
    expect(within(card()).queryByText('Contam à parte')).not.toBeInTheDocument()
  })

  it('de 80% em diante, o número em ocre, a linha de estado e a barra cheia de atenção', async () => {
    renderCard({ body: makeMeter({ percent: 82, state: 'warning' }) })
    await screen.findByText('82%')
    expect(screen.getByText('82%')).toHaveClass('text-luvela-atencao-texto')
    expect(screen.getByText('Perto do limite.')).toBeInTheDocument()
    expect(within(card()).getByText(/Se encher antes, eu sigo no modo econômico\./)).toBeInTheDocument()
    const bar = within(card()).getByRole('meter', { name: 'Uso do mês' }).firstElementChild
    expect(bar).toHaveClass('bg-luvela-atencao-grafico')
  })

  it('no econômico: mês cheio, a reserva usada e o que pausa', async () => {
    renderCard({ body: makeMeter({ percent: 100, state: 'economy', economyReserve: 40, paused: ['site'] }) })
    expect(await screen.findByText('Modo econômico até 1º de dezembro.')).toBeInTheDocument()
    expect(within(card()).getByRole('meter', { name: 'Uso do mês' })).toHaveAttribute('aria-valuetext', 'Mês cheio')
    expect(within(card()).getByRole('meter', { name: 'Reserva do modo econômico' })).toHaveAttribute('aria-valuenow', '40')
    expect(within(card()).getByText('40% usada')).toBeInTheDocument()
  })

  it('no Studio, os carrosséis contam à parte', async () => {
    renderCard(
      { body: makeMeter({ plan: 'studio', carousels: { used: 7, limit: 20, premiumUsed: 2, premiumLimit: 5 } }) },
      makeMe({ plan: 'studio' }),
    )
    expect(await screen.findByText('Contam à parte')).toBeInTheDocument()
    expect(items()).toEqual(expect.arrayContaining(['Carrosséis7 de 20', 'Capricho máximo2 de 5']))
    const carousels = within(card()).getByRole('meter', { name: 'Carrosséis' })
    expect(carousels).toHaveAttribute('aria-valuemax', '20')
    expect(carousels).toHaveAttribute('aria-valuenow', '7')
    expect(carousels).toHaveAttribute('aria-valuetext', '7 de 20 carrosséis usados')
  })

  it('no Grátis, o que o plano não inclui diz "No Pro", sem barra', async () => {
    renderCard(
      {
        body: makeMeter({
          plan: 'free',
          percent: 40,
          parts: [
            { key: 'chat', percent: 35, tiny: false },
            { key: 'voice', percent: 5, tiny: false },
            { key: 'documents', percent: null, tiny: false },
            { key: 'site', percent: null, tiny: false },
          ],
        }),
      },
      makeMe({ plan: 'free' }),
    )
    await screen.findByText('Pedidos')
    expect(items()).toEqual(['Pedidos35%', 'Áudios5%', 'Notas fiscaisNo Pro', 'Leitura do siteNo Pro'])
    expect(within(card()).queryByRole('meter', { name: 'Notas fiscais' })).not.toBeInTheDocument()
  })

  it('na demonstração, com a voz ligada, só os áudios contam; sem a voz, nada conta', async () => {
    renderCard({ body: makeMeter({ demo: true }) }, makeMe({ voice: { enabled: true, maxSeconds: 60, provider: 'Deepgram' } }))
    expect(await screen.findByText('No modo demonstração, só os áudios contam no seu mês.')).toBeInTheDocument()
  })

  it('na demonstração sem a voz, nada conta', async () => {
    renderCard({ body: makeMeter({ demo: true }) })
    expect(await screen.findByText('No modo demonstração, nada conta no seu mês.')).toBeInTheDocument()
  })

  it('enquanto carrega diz isso ao leitor de tela; se falhar, oferece tentar de novo', async () => {
    const first = deferred<Reply>()
    let calls = 0
    const api = renderCard(() => (++calls === 1 ? first.promise : { body: makeMeter({ percent: 12 }) }))
    expect(await screen.findByText('Carregando seu uso…')).toBeInTheDocument()
    expect(card()).toHaveAttribute('aria-busy', 'true')
    first.resolve({ status: 500, body: {} })

    const retry = await screen.findByRole('button', { name: 'Tentar de novo' })
    expect(screen.getByText(/Não consegui ver seu uso agora/)).toBeInTheDocument()
    // Calmo: não interrompe quem está em Planos.
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    await userEvent.click(retry)
    expect(await screen.findByText('12%')).toBeInTheDocument()
    expect(api.called('GET', '/api/usage/meter')).toHaveLength(2)
  })

  it('nunca mostra dinheiro nem "pedidos à"', async () => {
    renderCard({ body: makeMeter({ plan: 'studio', percent: 100, state: 'economy', economyReserve: 3, carousels: { used: 1, limit: 20, premiumUsed: 0, premiumLimit: 5 } }) })
    await screen.findByText('Contam à parte')
    const text = card().textContent ?? ''
    for (const word of FORBIDDEN_WORDS) expect(text).not.toMatch(word)
    expect(text).not.toMatch(/pedidos à/i)
  })
})

describe('a mesma lua da caixa', () => {
  it('lê a lua da loja: a que veio com a conta aparece na hora, e a busca ao abrir atualiza', async () => {
    const fresh = deferred<Reply>()
    const me = makeMe({ meter: makeMeter({ percent: 45 }) })
    const api = renderCard(() => fresh.promise, me)
    // A lua que veio com a conta, sem esperar a busca.
    expect(await screen.findByText('45%')).toBeInTheDocument()
    // A busca ao abrir sai num efeito, logo depois de a tela pintar: espera por ela (uma só).
    await waitFor(() => expect(api.called('GET', '/api/usage/meter')).toHaveLength(1))
    const meter: UsageMeter = makeMeter({ percent: 50 })
    fresh.resolve({ body: meter })
    expect(await screen.findByText('50%')).toBeInTheDocument()
  })
})
