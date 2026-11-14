// "Seu uso deste mês": o conteúdo do detalhe da lua, igual no popover e na folha. Cada estado, o Studio com os
// carrosséis à parte, o Grátis com "No Pro", a ação por plano e nada de dinheiro.
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { FORBIDDEN_WORDS } from '../lib/meter'
import type { UsageMeter } from '../lib/types'
import { makeMeter } from '../test/fixtures'
import { UsageDetails, UsageDetailsHeading } from './UsageDetails'

function show(meter: UsageMeter, options: { variant?: 'popover' | 'sheet'; voiceOn?: boolean } = {}) {
  const variant = options.variant ?? 'popover'
  return render(
    <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      {variant === 'sheet' && <UsageDetailsHeading meter={meter} titleId="t" variant="sheet" />}
      <UsageDetails meter={meter} variant={variant} titleId="t" descId="d" voiceOn={options.voiceOn ?? false} />
    </MemoryRouter>,
  )
}

const rows = (container: HTMLElement, title: string) => {
  const heading = within(container).getByText(title)
  const list = heading.nextElementSibling as HTMLElement
  return Array.from(list.querySelectorAll('div')).map((row) => [row.querySelector('dt')?.textContent, row.querySelector('dd')?.textContent])
}

const studioCarousels = { used: 7, limit: 20, premiumUsed: 2, premiumLimit: 5 }

describe('Seu uso deste mês', () => {
  it('ok (Pro, 23%): o número, quando renova, a previsão, as partes, o porquê e o link "Ver planos"', () => {
    const { container } = show(
      makeMeter({
        percent: 23,
        fillsAround: '2026-11-24',
        parts: [
          { key: 'chat', percent: 16, tiny: false },
          { key: 'voice', percent: 4, tiny: false },
          { key: 'documents', percent: 3, tiny: false },
          { key: 'site', percent: 0, tiny: true },
        ],
      }),
    )
    const dialog = screen.getByRole('dialog', { name: 'Seu uso deste mês' })
    expect(within(dialog).getByText('Plano Pro')).toBeInTheDocument()
    expect(within(dialog).getByText('23%')).toBeInTheDocument()
    expect(within(dialog).getByText('do mês usado')).toBeInTheDocument()
    expect(dialog).toHaveAccessibleDescription('Renova em 1º de dezembro. Se continuar assim, enche por volta de 24 de novembro.')
    const meter = within(dialog).getByRole('meter', { name: 'Seu uso deste mês' })
    expect(meter).toHaveAttribute('aria-valuemin', '0')
    expect(meter).toHaveAttribute('aria-valuemax', '100')
    expect(meter).toHaveAttribute('aria-valuenow', '23')
    expect(meter.querySelector('svg')).toHaveAttribute('width', '40')
    expect(rows(container, 'Onde foi o uso')).toEqual([
      ['Pedidos', '16%'],
      ['Áudios', '4%'],
      ['Notas fiscais', '3%'],
      ['Leitura do site', 'menos de 1%'],
    ])
    expect(screen.getByText('Pedidos simples usam pouco. Áudios, notas e leituras do site usam mais.')).toBeInTheDocument()
    const action = screen.getByRole('link', { name: 'Ver planos' })
    expect(action).toHaveAttribute('href', '/planos')
    expect(action).not.toHaveClass('btn-primary')
    expect(screen.queryByText('Contam à parte')).not.toBeInTheDocument()
    expect(screen.queryByText(/Reserva/)).not.toBeInTheDocument()
  })

  it('ínfimo: "menos de 1%" · "do mês usado"', () => {
    show(makeMeter({ percent: 0, tiny: true }))
    expect(screen.getByText('menos de 1%', { selector: 'span' })).toBeInTheDocument()
    expect(screen.getByRole('meter', { name: 'Seu uso deste mês' })).toHaveAttribute('aria-valuetext', 'menos de 1% do mês usado')
  })

  it('warning (Studio, 82%): "Perto do limite." e os carrosséis à parte; no Studio o link é sempre discreto', () => {
    const { container } = show(makeMeter({ plan: 'studio', percent: 82, state: 'warning', carousels: studioCarousels }))
    expect(screen.getByText('Perto do limite.')).toHaveClass('text-luvela-atencao-texto')
    expect(screen.getByRole('dialog')).toHaveAccessibleDescription(
      'Perto do limite. Renova em 1º de dezembro. Se encher antes, eu sigo no modo econômico.',
    )
    expect(rows(container, 'Contam à parte')).toEqual([
      ['Carrosséis', '7 de 20'],
      ['Capricho máximo', '2 de 5'],
    ])
    expect(screen.getByRole('link', { name: 'Ver planos' })).not.toHaveClass('btn-primary')
  })

  it('warning (Pro): o botão forte "Ver planos"', () => {
    show(makeMeter({ percent: 82, state: 'warning' }))
    expect(screen.getByRole('link', { name: 'Ver planos' })).toHaveClass('btn-primary')
  })

  it('economy (Pro): o modo econômico até o dia 1º e a reserva usada, sem o rodapé', () => {
    show(makeMeter({ percent: 100, state: 'economy', economyReserve: 40, paused: ['site'] }))
    expect(screen.getByText('100%')).toBeInTheDocument()
    expect(screen.getByText('mês cheio')).toBeInTheDocument()
    expect(screen.getByRole('dialog')).toHaveAccessibleDescription(
      'Modo econômico até 1º de dezembro. Sigo respondendo, de um jeito mais simples. Ler o site de novo fica para lá.',
    )
    const reserve = screen.getByRole('meter', { name: 'Reserva do modo econômico' })
    expect(reserve).toHaveAttribute('aria-valuenow', '40')
    expect(screen.getByText('40% usada')).toBeInTheDocument()
    expect(screen.queryByText(/Pedidos simples usam pouco/)).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver planos' })).toHaveClass('btn-primary')
  })

  it('economy (Studio): criar carrosséis continua normal', () => {
    show(makeMeter({ plan: 'studio', percent: 100, state: 'economy', economyReserve: 10, carousels: studioCarousels }))
    expect(screen.getByText(/criar carrosséis continua normal\./)).toBeInTheDocument()
  })

  it('paused (Pro): pausei as respostas até o dia 1º; lembretes e avisos continuam', () => {
    show(makeMeter({ percent: 100, state: 'paused', paused: ['chat', 'voice', 'documents', 'site'] }))
    expect(screen.getByRole('dialog')).toHaveAccessibleDescription(
      'Pausei as respostas até 1º de dezembro. Seus lembretes e avisos continuam.',
    )
    expect(screen.getByRole('meter', { name: 'Seu uso deste mês' })).toHaveAttribute('aria-valuetext', 'Mês cheio')
    expect(screen.getByRole('link', { name: 'Ver planos' })).toHaveClass('btn-primary')
  })

  it('Grátis: o que o plano não inclui diz "No Pro"; cheio, "Conhecer o Pro" (forte)', () => {
    const free = makeMeter({
      plan: 'free',
      percent: 100,
      state: 'paused',
      paused: ['chat', 'voice'],
      parts: [
        { key: 'chat', percent: 88, tiny: false },
        { key: 'voice', percent: 12, tiny: false },
        { key: 'documents', percent: null, tiny: false },
        { key: 'site', percent: null, tiny: false },
      ],
      siteRead: { firstIsFree: false, inPlan: false, percent: null },
    })
    const { container } = show(free)
    expect(screen.getByText('Plano Grátis')).toBeInTheDocument()
    expect(screen.getByRole('dialog')).toHaveAccessibleDescription(
      'O uso grátis deste mês acabou. Eu volto em 1º de dezembro. No Pro, o mês tem bem mais espaço.',
    )
    expect(rows(container, 'Onde foi o uso')).toEqual([
      ['Pedidos', '88%'],
      ['Áudios', '12%'],
      ['Notas fiscais', 'No Pro'],
      ['Leitura do site', 'No Pro'],
    ])
    const action = screen.getByRole('link', { name: 'Conhecer o Pro' })
    expect(action).toHaveAttribute('href', '/planos?plano=pro')
    expect(action).toHaveClass('btn-primary')
  })

  it('Grátis em ok: o rodapé mais curto e o link discreto', () => {
    show(makeMeter({ plan: 'free', percent: 30 }))
    expect(screen.getByText('Pedidos simples usam pouco. Áudios usam mais.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver planos' })).not.toHaveClass('btn-primary')
  })

  it('na demonstração, uma linha a mais', () => {
    show(makeMeter({ demo: true }), { voiceOn: true })
    expect(screen.getByText('No modo demonstração, só os áudios contam no seu mês.')).toBeInTheDocument()
  })

  it('na folha: a lua de 48 px e o botão na largura toda; o título e o chip vão no topo da folha', () => {
    show(makeMeter({ percent: 82, state: 'warning' }), { variant: 'sheet' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Seu uso deste mês' })).toBeInTheDocument()
    expect(screen.getByRole('meter', { name: 'Seu uso deste mês' }).querySelector('svg')).toHaveAttribute('width', '48')
    expect(screen.getByRole('link', { name: 'Ver planos' })).toHaveClass('w-full', 'btn-primary')
  })

  it('nunca mostra dinheiro, "token", "crédito" nem "franquia", em nenhum estado', () => {
    for (const state of ['ok', 'warning', 'economy', 'paused'] as const) {
      for (const plan of ['free', 'pro', 'studio'] as const) {
        const { container, unmount } = show(
          makeMeter({ plan, state, percent: state === 'ok' ? 40 : state === 'warning' ? 90 : 100, economyReserve: 5, carousels: plan === 'studio' ? studioCarousels : null, demo: true }),
          { voiceOn: true },
        )
        const text = container.textContent ?? ''
        for (const word of FORBIDDEN_WORDS) expect(text).not.toMatch(word)
        unmount()
      }
    }
  })
})
