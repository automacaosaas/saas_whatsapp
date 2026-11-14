import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { AppRoutes } from './App'
import { renderAt } from './test/utils'

vi.mock('./lib/store', () => ({
  useStore: () => ({
    booting: false,
    bootError: null,
    me: {
      user: { name: 'Luiz Souza', email: 'luiz@exemplo.com' },
      company: { name: 'Clínica Sorriso', site: '' },
      plan: 'free',
      agentMode: 'demo',
      canSwitchPlan: true,
    },
    brain: [],
    connectors: [],
    automations: [],
    threadList: [],
    conversations: [],
    watch: null,
    workspaceFailed: false,
    signOut: vi.fn(),
  }),
}))

describe('rotas do app', () => {
  it.each([
    ['/conexoes', 'Conexões'],
    ['/rotinas', 'Rotinas'],
    ['/privacidade', 'Privacidade e segurança'],
    // Endereços antigos levam para os nomes novos.
    ['/conectores', 'Conexões'],
    ['/automacoes', 'Rotinas'],
  ])('%s abre a tela %s', async (path, title) => {
    renderAt(<AppRoutes />, path)

    expect(await screen.findByRole('heading', { level: 1, name: title })).toBeInTheDocument()
  })

  it('/criar mostra o convite do Studio para quem ainda não tem', async () => {
    renderAt(<AppRoutes />, '/criar')

    expect(
      await screen.findByRole('heading', { level: 1, name: 'Crie carrosséis com a Luvela no plano Studio' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Conhecer o Studio/ })).toHaveAttribute('href', '/planos')
  })

  it('a tela inicial cumprimenta pelo primeiro nome', async () => {
    renderAt(<AppRoutes />, '/')

    expect(await screen.findByRole('heading', { level: 1, name: 'Oi, Luiz! Como posso ajudar?' })).toBeInTheDocument()
  })

  it('as sugestões da tela inicial só pedem o que a Luvela consegue guardar hoje, com toque de 44 px', async () => {
    renderAt(<AppRoutes />, '/')

    const chip = await screen.findByRole('button', { name: 'Cobre quem está atrasado todo dia 5' })
    expect(chip).toHaveClass('min-h-11')
    expect(screen.queryByRole('button', { name: /avaliações do Google/ })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Conversas', pressed: true })).toHaveClass('min-h-11')
    expect(screen.getByRole('link', { name: /Ver tudo/ })).toHaveClass('min-h-11')
  })
})
