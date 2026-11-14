// A lua do mês na caixa: o nome de cada estado, o rótulo, a dica, o detalhe (popover no computador, folha no celular),
// o teclado (Enter abre, Esc fecha e devolve o foco, Tab para fora fecha), o toque fora, o aviso falado (uma vez por
// limiar por mês), a lua sem rótulo gravando, o rótulo curto na caixa estreita e o movimento (nenhum, com menos
// movimento). O servidor é de mentira; a lua vem dele como na especificação (seção 6.2).
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import axe from 'axe-core'
import { MotionGlobalConfig } from 'motion/react'
import { useState } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { litPath, threadFraction } from '../lib/moon'
import { StoreProvider, useStore } from '../lib/store'
import type { Me, UsageMeter } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe, makeMeter, workspaceRoutes } from '../test/fixtures'
import gaugeSource from './MoonGauge.tsx?raw'
import moonSource from './Moon.tsx?raw'
import detailsSource from './UsageDetails.tsx?raw'
import { MoonGauge } from './MoonGauge'

// O CSS do app lido do disco (com `css: false`, o vitest entrega os .css vazios). Os testes rodam a partir de web/.
const indexCss = readFileSync(resolve(process.cwd(), 'src/index.css'), 'utf8')

const notices = { body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } }

function Harness({ compact, startHidden = false }: { compact?: boolean; startHidden?: boolean }) {
  const { refreshMeter } = useStore()
  const [active, setActive] = useState(!startHidden)
  return (
    <>
      <div className="relative flex items-center">
        <MoonGauge compact={compact} active={active} />
        <button type="button">Gravar áudio</button>
      </div>
      <button type="button" onClick={() => void refreshMeter()}>
        Buscar a lua
      </button>
      <button type="button" onClick={() => setActive(true)}>
        Mostrar a caixa
      </button>
      <button type="button">Fora</button>
    </>
  )
}

function renderGauge(meter: UsageMeter, options: { compact?: boolean; me?: Partial<Me>; startHidden?: boolean } = {}) {
  let current = meter
  const server = mockApi({
    ...workspaceRoutes(makeMe({ plan: meter.plan, meter, ...options.me })),
    'GET /api/notices': notices,
    'GET /api/usage/meter': () => ({ body: current }),
  })
  const view = render(
    <StoreProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Harness compact={options.compact} startHidden={options.startHidden} />
      </MemoryRouter>
    </StoreProvider>,
  )
  return {
    server,
    view,
    /** A próxima busca da lua traz esta (e já pede a busca). */
    async update(next: UsageMeter) {
      current = next
      await userEvent.click(screen.getByRole('button', { name: 'Buscar a lua' }))
    },
  }
}

/** Troca o `matchMedia` do jsdom (que não tem um) por respostas fixas por media query. */
function stubMedia(matches: (query: string) => boolean) {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({ matches: matches(query), media: query, addEventListener: () => {}, removeEventListener: () => {} })),
  )
}

const moon = (name: string | RegExp) => screen.findByRole('button', { name })
const drawn = (button: HTMLElement) => Number(button.querySelector('svg')?.getAttribute('data-moon'))

const warning = makeMeter({ percent: 82, state: 'warning' })
const economy = makeMeter({ percent: 100, state: 'economy', economyReserve: 40, paused: ['site'] })
const paused = makeMeter({ percent: 100, state: 'paused', paused: ['chat', 'voice', 'documents', 'site'] })

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
  MotionGlobalConfig.skipAnimations = true
  localStorage.clear()
})

describe('a lua na caixa', () => {
  it.each([
    ['ok', makeMeter({ percent: 23 }), 'Uso do mês: 23%', null],
    ['ok, ínfimo', makeMeter({ percent: 0, tiny: true }), 'Uso do mês: menos de 1%', null],
    ['warning', warning, '82% do mês usado, perto do limite', '82%'],
    ['economy', economy, 'Modo econômico: o uso do mês encheu', 'Modo econômico'],
    ['paused', paused, 'Volta dia 1º: o uso do mês encheu', 'Volta dia 1º'],
    ['paused, Grátis', { ...paused, plan: 'free' as const }, 'Volta dia 1º: o uso grátis do mês acabou', 'Volta dia 1º'],
  ])('%s: o nome do botão começa pelo texto visível', async (_, meter, name, label) => {
    renderGauge(meter)
    const button = await moon(name)
    const visible = button.querySelector('.moon-label-long')?.textContent ?? button.textContent
    if (label) {
      expect(visible).toBe(label)
      expect(name.startsWith(visible ?? '')).toBe(true)
    } else {
      expect(button.textContent).toBe('')
    }
    // O rótulo visível fica fora da árvore de acessibilidade: o nome já diz tudo.
    button.querySelectorAll('span').forEach((span) => expect(span.closest('[aria-hidden="true"]')).not.toBeNull())
    expect(button.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
    expect(button).toHaveAttribute('aria-haspopup', 'dialog')
    expect(button).toHaveAttribute('aria-expanded', 'false')
  })

  it('até 79% a lua é cinza e quieta; de 80% em diante, a tinta forte', async () => {
    const { update } = renderGauge(makeMeter({ percent: 61 }))
    const button = await moon('Uso do mês: 61%')
    expect(button.querySelector('.moon-lit')).not.toHaveClass('is-strong')
    expect(drawn(button)).toBeCloseTo(0.61)

    await update(warning)
    const near = await moon('82% do mês usado, perto do limite')
    expect(near.querySelector('.moon-lit')).toHaveClass('is-strong')
    expect(drawn(near)).toBeCloseTo(0.82)
  })

  it('a lua nova é só o contorno; o fio do uso ínfimo é desenhado', async () => {
    const { update } = renderGauge(makeMeter({ percent: 0, parts: makeMeter().parts.map((p) => ({ ...p, percent: 0 })) }))
    const button = await moon('Uso do mês: 0%')
    expect(button.querySelector('.moon-rim')).toBeInTheDocument()
    expect(button.querySelector('.moon-lit')).not.toBeInTheDocument()

    await update(makeMeter({ percent: 0, tiny: true }))
    const tiny = await moon('Uso do mês: menos de 1%')
    expect(drawn(tiny)).toBe(0.004)
    // O fio de 18 px: um crescente que passa do contorno e dá para ver (o de área exata, 0,4%, não acende pixel nenhum).
    expect(tiny.querySelector('.moon-lit')).toHaveAttribute('d', litPath(threadFraction(18)))
  })

  it('gravando um áudio, só a lua (sem o rótulo), com o mesmo nome', async () => {
    renderGauge(warning, { compact: true })
    const button = await moon('82% do mês usado, perto do limite')
    expect(button.textContent).toBe('')
  })

  it('na caixa estreita, "Modo econômico" vira "Econômico" e o nome continua inteiro', async () => {
    renderGauge(economy)
    const button = await moon('Modo econômico: o uso do mês encheu')
    expect(button.querySelector('.moon-label-long')).toHaveTextContent(/^Modo econômico$/)
    expect(button.querySelector('.moon-label-short')).toHaveTextContent(/^Econômico$/)
    // O jsdom não mede: a troca é do CSS, numa consulta de contêiner pela largura de dentro da caixa.
    const css = indexCss.replace(/\s+/g, ' ')
    expect(css).toContain('.moon-label-short { display: none; }')
    expect(css).toMatch(/@container \(max-width: 319px\) \{ \.moon-label-long \{ display: none; \} \.moon-label-short \{ display: inline; \} \}/)
  })

  // Medido no Chrome: a 320 px (264 px por dentro da caixa), "+" · lua com "Econômico" · microfone · enviar somam
  // 272 px, 8 px para fora; gravando, "Cancelar" · lua · microfone · "Enviar" somam 304 px e o "Enviar" saía da caixa.
  it('na caixa muito estreita, só o rótulo que encurta some (fica a lua); "82%" e "Volta dia 1º" ficam', async () => {
    const { update } = renderGauge(economy)
    const button = await moon('Modo econômico: o uso do mês encheu')
    expect(button).toHaveClass('moon-button')
    expect(button.querySelector('.moon-label')).toHaveClass('moon-label-fold')

    await update(warning)
    expect((await moon('82% do mês usado, perto do limite')).querySelector('.moon-label')).not.toHaveClass('moon-label-fold')
    await update(paused)
    expect((await moon('Volta dia 1º: o uso do mês encheu')).querySelector('.moon-label')).not.toHaveClass('moon-label-fold')

    const css = indexCss.replace(/\s+/g, ' ')
    expect(css).toMatch(
      /@container \(max-width: 279px\) \{ \.moon-label-fold \{ display: none; \} \.moon-button:has\(\.moon-label-fold\) \{ padding-inline: 0; \} \}/,
    )
  })

  it('gravando numa caixa com menos de 304 px por dentro, a lua sai (não empurra o "Enviar" para fora)', async () => {
    renderGauge(economy, { compact: true })
    const button = await moon('Modo econômico: o uso do mês encheu')
    expect(button.closest('.moon-slot')).toHaveClass('is-compact')
    const css = indexCss.replace(/\s+/g, ' ')
    expect(css).toMatch(/@container \(max-width: 303px\) \{ \.moon-slot\.is-compact \{ display: none; \} \}/)
    cleanup()

    // Sem gravar, a lua nunca sai por causa da largura.
    renderGauge(economy)
    expect((await moon('Modo econômico: o uso do mês encheu')).closest('.moon-slot')).not.toHaveClass('is-compact')
  })

  it('enquanto a lua não chega (ou se a busca falha), nada aparece', async () => {
    mockApi({ ...workspaceRoutes(makeMe()), 'GET /api/notices': notices, 'GET /api/usage/meter': { status: 500, body: {} } })
    render(
      <StoreProvider>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <Harness />
        </MemoryRouter>
      </StoreProvider>,
    )
    expect(await screen.findByRole('button', { name: 'Gravar áudio' })).toBeInTheDocument()
    await act(() => new Promise((resolve) => setTimeout(resolve, 30)))
    expect(screen.queryByRole('button', { name: /Uso do mês|do mês usado|Modo econômico|Volta dia/ })).not.toBeInTheDocument()
  })

  it('nunca usa o urucum nem a chama (a luz quente da tela é a antena do robô)', () => {
    for (const source of [gaugeSource, moonSource, detailsSource]) expect(source).not.toMatch(/urucum|chama/)
    const moonCss = indexCss.slice(indexCss.indexOf('.moon-disc'))
    expect(moonCss).not.toMatch(/urucum|chama|#D9481C|#F5A23A/i)
  })
})

describe('a dica', () => {
  it('aparece com o mouse depois de um instante, e some quando o ponteiro sai ou com Esc', async () => {
    renderGauge(makeMeter({ percent: 23 }))
    const button = await moon('Uso do mês: 23%')
    await userEvent.hover(button)
    expect(screen.queryByTestId('moon-hint')).not.toBeInTheDocument()
    expect(await screen.findByTestId('moon-hint')).toHaveTextContent('23% do mês usado · renova dia 1º')

    await userEvent.keyboard('{Escape}')
    expect(screen.queryByTestId('moon-hint')).not.toBeInTheDocument()

    await userEvent.unhover(button)
    await userEvent.hover(button)
    expect(await screen.findByTestId('moon-hint')).toBeInTheDocument()
    await userEvent.unhover(button)
    await waitFor(() => expect(screen.queryByTestId('moon-hint')).not.toBeInTheDocument())
  })

  it('aparece no foco pelo teclado e some quando o foco sai', async () => {
    renderGauge(makeMeter({ percent: 23 }))
    await moon('Uso do mês: 23%')
    await userEvent.tab()
    expect(screen.getByRole('button', { name: 'Uso do mês: 23%' })).toHaveFocus()
    expect(await screen.findByTestId('moon-hint')).toHaveTextContent('23% do mês usado · renova dia 1º')
    await userEvent.tab()
    expect(screen.queryByTestId('moon-hint')).not.toBeInTheDocument()
  })

  it('não abre no toque', async () => {
    renderGauge(makeMeter({ percent: 23 }))
    const button = await moon('Uso do mês: 23%')
    fireEvent.pointerOver(button, { pointerType: 'touch' })
    await act(() => new Promise((resolve) => setTimeout(resolve, 500)))
    expect(screen.queryByTestId('moon-hint')).not.toBeInTheDocument()
  })

  it('no mês cheio, diz o modo econômico ou a volta', async () => {
    const { update } = renderGauge(economy)
    await userEvent.hover(await moon(/Modo econômico/))
    expect(await screen.findByTestId('moon-hint')).toHaveTextContent('Mês cheio · modo econômico até dia 1º')
    await update(paused)
    await userEvent.hover(await moon(/Volta dia 1º/))
    await waitFor(() => expect(screen.getByTestId('moon-hint')).toHaveTextContent('Mês cheio · volto dia 1º'))
  })
})

describe('o detalhe no computador (popover)', () => {
  it('abre com um clique, busca o uso de novo, põe o foco no diálogo; Esc fecha e devolve o foco à lua', async () => {
    const { server } = renderGauge(makeMeter({ percent: 23 }))
    const button = await moon('Uso do mês: 23%')
    const before = server.called('GET', '/api/usage/meter').length

    await userEvent.click(button)

    const dialog = screen.getByRole('dialog', { name: 'Seu uso deste mês' })
    expect(dialog).toHaveFocus()
    expect(dialog).toHaveAccessibleDescription('Renova em 1º de dezembro.')
    expect(dialog).not.toHaveAttribute('aria-modal')
    expect(button).toHaveAttribute('aria-expanded', 'true')
    expect(button).toHaveAttribute('aria-controls', dialog.id)
    await waitFor(() => expect(server.called('GET', '/api/usage/meter').length).toBe(before + 1))
    const meter = within(dialog).getByRole('meter', { name: 'Seu uso deste mês' })
    expect(meter).toHaveAttribute('aria-valuenow', '23')
    expect(meter).toHaveAttribute('aria-valuetext', '23% do mês usado')

    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(button).toHaveFocus()
    expect(button).toHaveAttribute('aria-expanded', 'false')
  })

  it('Enter e Espaço abrem; a lua de novo fecha', async () => {
    renderGauge(makeMeter({ percent: 23 }))
    const button = await moon('Uso do mês: 23%')
    button.focus()
    await userEvent.keyboard('{Enter}')
    expect(screen.getByRole('dialog', { name: 'Seu uso deste mês' })).toBeInTheDocument()
    await userEvent.click(button)
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    button.focus()
    await userEvent.keyboard(' ')
    expect(screen.getByRole('dialog', { name: 'Seu uso deste mês' })).toBeInTheDocument()
  })

  it('toque fora fecha, e o foco fica onde a pessoa tocou', async () => {
    renderGauge(makeMeter({ percent: 23 }))
    await userEvent.click(await moon('Uso do mês: 23%'))
    expect(screen.getByRole('dialog')).toBeInTheDocument()

    const outside = screen.getByRole('button', { name: 'Fora' })
    await userEvent.click(outside)
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(outside).toHaveFocus()
  })

  it('a ordem do Tab é lua → detalhe → microfone; sair com Tab fecha', async () => {
    renderGauge(makeMeter({ percent: 23 }))
    const button = await moon('Uso do mês: 23%')
    await userEvent.click(button)
    const dialog = screen.getByRole('dialog')
    expect(dialog).toHaveFocus()

    await userEvent.tab()
    expect(within(dialog).getByRole('link', { name: 'Ver planos' })).toHaveFocus()
    await userEvent.tab()
    expect(screen.getByRole('button', { name: 'Gravar áudio' })).toHaveFocus()
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('voltar com Shift+Tab para a lua não fecha; o Esc é só do detalhe (o painel em volta não fecha junto)', async () => {
    const outer = vi.fn((e: KeyboardEvent) => e.defaultPrevented)
    document.addEventListener('keydown', outer)
    try {
      renderGauge(makeMeter({ percent: 23 }))
      const button = await moon('Uso do mês: 23%')
      await userEvent.click(button)
      await userEvent.tab({ shift: true })
      expect(button).toHaveFocus()
      expect(screen.getByRole('dialog')).toBeInTheDocument()
      await userEvent.click(within(screen.getByRole('dialog')).getByText('Onde foi o uso'))
      await userEvent.keyboard('{Escape}')
      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
      expect(outer.mock.results.at(-1)?.value).toBe(true)
    } finally {
      document.removeEventListener('keydown', outer)
    }
  })

  it('o caminho para os planos fecha o detalhe', async () => {
    renderGauge(warning)
    await userEvent.click(await moon(/82%/))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('link', { name: 'Ver planos' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('sem violações do axe, fechada e aberta, em cada estado', async () => {
    for (const meter of [makeMeter({ percent: 23 }), warning, economy, paused]) {
      const { view } = renderGauge(meter)
      const button = await screen.findByRole('button', { name: /Uso do mês|perto do limite|Modo econômico|Volta dia/ })
      const run = async () => {
        const results = await axe.run(view.container, {
          runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
          rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
        })
        return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)
      }
      expect(await run()).toEqual([])
      await userEvent.click(button)
      expect(await run()).toEqual([])
      view.unmount()
      vi.unstubAllGlobals()
    }
  }, 60_000)
})

describe('o detalhe no celular (folha)', () => {
  it('abaixo de 768 px, abre a folha modal; o "×" fecha e devolve o foco à lua', async () => {
    stubMedia((query) => query !== '(min-width: 768px)' && query !== '(prefers-reduced-motion: reduce)')
    renderGauge(makeMeter({ percent: 23 }))
    const button = await moon('Uso do mês: 23%')
    await userEvent.click(button)

    const sheet = await screen.findByRole('dialog', { name: 'Seu uso deste mês' })
    expect(sheet).toHaveAttribute('aria-modal', 'true')
    expect(sheet).toHaveAccessibleDescription('Renova em 1º de dezembro.')
    // A lua grande da folha tem 48 px; o botão vai de lado a lado.
    expect(within(sheet).getByRole('meter').querySelector('svg')).toHaveAttribute('width', '48')
    expect(within(sheet).getByRole('link', { name: 'Ver planos' })).toHaveClass('w-full')

    await userEvent.click(within(sheet).getByRole('button', { name: 'Fechar' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(button).toHaveFocus()
  })

  it('Esc fecha a folha e devolve o foco à lua', async () => {
    stubMedia((query) => query !== '(min-width: 768px)' && query !== '(prefers-reduced-motion: reduce)')
    renderGauge(warning)
    const button = await moon(/82%/)
    await userEvent.click(button)
    expect(await screen.findByRole('dialog', { name: 'Seu uso deste mês' })).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(button).toHaveFocus()
  })
})

describe('o aviso falado', () => {
  it('uma vez por limiar por mês: 80%, mês cheio e pausado', async () => {
    const { update, view } = renderGauge(makeMeter({ percent: 23 }))
    await moon('Uso do mês: 23%')
    const said = screen.getByTestId('moon-said')
    expect(said).toHaveAttribute('aria-live', 'polite')
    expect(said).toBeEmptyDOMElement()

    await update(warning)
    await waitFor(() => expect(said).toHaveTextContent('Já usamos 82% do mês. Renova em 1º de dezembro.'))

    await update(makeMeter({ percent: 85, state: 'warning' }))
    await moon(/85%/)
    expect(said).toHaveTextContent('Já usamos 82% do mês.')

    await update(economy)
    await waitFor(() => expect(said).toHaveTextContent('O mês encheu. Sigo no modo econômico até 1º de dezembro.'))
    await update(paused)
    await waitFor(() => expect(said).toHaveTextContent('O mês encheu. Volto a responder aqui em 1º de dezembro.'))

    // Outra caixa (outra tela) no mesmo mês: nada se repete.
    view.unmount()
    renderGauge(paused)
    await moon(/Volta dia 1º/)
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(screen.getByTestId('moon-said')).toBeEmptyDOMElement()
  })

  it('a caixa escondida (o painel fechado) não fala: o aviso fica para quando ela aparecer', async () => {
    renderGauge(warning, { startHidden: true })
    await moon(/82%/)
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(screen.getByTestId('moon-said')).toBeEmptyDOMElement()

    await userEvent.click(screen.getByRole('button', { name: 'Mostrar a caixa' }))
    await waitFor(() => expect(screen.getByTestId('moon-said')).toHaveTextContent('Já usamos 82% do mês. Renova em 1º de dezembro.'))
  })
})

describe('o movimento', () => {
  it('com menos movimento, a lua muda na hora', async () => {
    MotionGlobalConfig.skipAnimations = false
    stubMedia((query) => query === '(prefers-reduced-motion: reduce)' || query === '(min-width: 768px)')
    const { update } = renderGauge(makeMeter({ percent: 23 }))
    await moon('Uso do mês: 23%')
    await update(makeMeter({ percent: 61 }))
    const button = await moon('Uso do mês: 61%')
    expect(drawn(button)).toBeCloseTo(0.61)
  })

  it('sem a preferência, a lua anda do valor antigo ao novo (quando muda 1 ponto ou mais)', async () => {
    MotionGlobalConfig.skipAnimations = false
    stubMedia((query) => query === '(min-width: 768px)')
    const { update } = renderGauge(makeMeter({ percent: 23 }))
    await moon('Uso do mês: 23%')
    await update(makeMeter({ percent: 61 }))
    const button = await moon('Uso do mês: 61%')
    expect(drawn(button)).toBeLessThan(0.61)
    await waitFor(() => expect(drawn(button)).toBeCloseTo(0.61, 2))
  })
})
