import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Connector, ConnectorId, PermissionLevel } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Privacy } from './Privacy'

// O bloco "Conexões e permissões" de Privacidade, com listas de conexões diferentes em cada teste.
const store = vi.hoisted(() => ({
  connectors: [] as Connector[],
  logOutEverywhere: vi.fn(() => Promise.resolve()),
  deleteAccount: vi.fn(() => Promise.resolve()),
}))

vi.mock('../lib/store', () => ({
  useStore: () => ({ me: makeMe({ plan: 'pro' }), brain: [], ...store }),
}))

const tool = (id: ConnectorId, name: string, extra: Partial<Connector> = {}): Connector => ({
  id,
  name,
  description: '',
  feeds: 'Identidade',
  connected: false,
  permission: 'read',
  proOnly: false,
  comingSoon: false,
  ...extra,
})

const catalog = (connected: Partial<Record<ConnectorId, PermissionLevel>>) =>
  [
    tool('site', 'Site e links'),
    tool('google_maps', 'Google Maps'),
    tool('whatsapp', 'WhatsApp Business', { proOnly: true }),
    tool('payments', 'Pagamentos', { proOnly: true }),
    tool('gmail', 'Gmail', { proOnly: true, comingSoon: true }),
    tool('instagram', 'Instagram', { proOnly: true, comingSoon: true }),
  ].map((c) => (connected[c.id] ? { ...c, connected: true, permission: connected[c.id]! } : c))

function open(connected: Partial<Record<ConnectorId, PermissionLevel>>) {
  store.connectors = catalog(connected)
  mockApi({ 'GET /api/activity': { body: { items: [] } } })
  renderAt(<Privacy />, '/privacidade')
  return screen.getByRole('region', { name: 'Conexões e permissões' })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Privacidade: conexões e permissões', () => {
  it('lista só as conectadas, com a logo e o nível, e uma linha para as outras', () => {
    const block = open({ whatsapp: 'approve', site: 'read' })

    const rows = within(block).getAllByRole('listitem')
    // Na ordem das conexões, com o nível de cada uma.
    expect(rows.map((r) => r.textContent)).toEqual(['Site e linksSó ler', 'WhatsApp BusinessAgir com aprovação'])
    expect(within(block).getByRole('img', { name: 'Logo do WhatsApp' })).toBeInTheDocument()
    for (const off of ['Google Maps', 'Pagamentos', 'Gmail', 'Instagram', 'Não conectado']) {
      expect(within(block).queryByText(off)).not.toBeInTheDocument()
    }
    expect(within(block).getByText('As outras ferramentas estão desligadas.')).toBeInTheDocument()
    expect(within(block).getByRole('link', { name: /Mudar em Conexões/ })).toHaveAttribute('href', '/conexoes')
  })

  it('sem nada conectado, diz isso numa linha, sem uma lista de "Não conectado"', () => {
    const block = open({})

    expect(within(block).getByText('Ainda não estou ligada a nenhuma ferramenta.')).toBeInTheDocument()
    expect(within(block).queryByRole('list')).not.toBeInTheDocument()
    expect(within(block).queryByText('Não conectado')).not.toBeInTheDocument()
    expect(within(block).queryByText(/As outras ferramentas/)).not.toBeInTheDocument()
  })

  it('com tudo o que dá para conectar ligado, não sobra linha das outras (as que chegam em breve nem contam)', () => {
    const block = open({ site: 'read', google_maps: 'read', whatsapp: 'approve', payments: 'suggest' })

    expect(within(block).getAllByRole('listitem')).toHaveLength(4)
    expect(within(block).getByText('Sugerir')).toBeInTheDocument()
    expect(within(block).queryByText(/As outras ferramentas/)).not.toBeInTheDocument()
    expect(within(block).queryByText('Gmail')).not.toBeInTheDocument()
  })
})
