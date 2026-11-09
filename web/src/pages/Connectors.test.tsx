import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../lib/api'
import type { Connector, ConnectorId, Me, PermissionLevel } from '../lib/types'
import { makeMe } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Connectors } from './Connectors'

type SetConnection = (id: ConnectorId, connected: boolean, permission: PermissionLevel) => Promise<void>

// Loja de mentira com estado: conectar ou desconectar muda a lista e a tela redesenha, como na loja de verdade.
const store = vi.hoisted(() => {
  const listeners = new Set<() => void>()
  return {
    me: null as Me | null,
    connectors: [] as Connector[],
    version: 0,
    setConnection: vi.fn<SetConnection>(),
    subscribe(listener: () => void) {
      listeners.add(listener)
      return () => {
        listeners.delete(listener)
      }
    },
    emit() {
      this.version += 1
      listeners.forEach((listener) => listener())
    },
  }
})

vi.mock('../lib/store', async () => {
  const { useSyncExternalStore } = await import('react')
  return {
    useStore: () => {
      useSyncExternalStore(store.subscribe, () => store.version)
      return { me: store.me, connectors: store.connectors, setConnection: store.setConnection }
    },
  }
})

const tool = (id: ConnectorId, name: string, extra: Partial<Connector> = {}): Connector => ({
  id,
  name,
  description: `Para que serve ${name}.`,
  feeds: 'Identidade',
  connected: false,
  permission: 'read',
  proOnly: false,
  comingSoon: false,
  ...extra,
})

// Fora da ordem do catálogo de propósito: a tela é que agrupa.
const catalog = (connected: Partial<Record<ConnectorId, PermissionLevel>> = {}) =>
  [
    tool('whatsapp', 'WhatsApp Business', { proOnly: true, permission: 'approve', feeds: 'Canais e Clientes' }),
    tool('gmail', 'Gmail', { proOnly: true, comingSoon: true, permission: 'suggest' }),
    tool('site', 'Site e links'),
    tool('payments', 'Pagamentos', { proOnly: true, permission: 'suggest', feeds: 'Financeiro' }),
    tool('instagram', 'Instagram', { proOnly: true, comingSoon: true, permission: 'suggest' }),
    tool('google_maps', 'Google Maps'),
  ].map((c) => (connected[c.id] ? { ...c, connected: true, permission: connected[c.id]! } : c))

const group = (name: 'Conectadas' | 'Para conectar') => screen.getByRole('region', { name })
const names = (region: HTMLElement) => within(region).queryAllByRole('heading', { level: 3 }).map((h) => h.textContent)

function setup({ plan = 'free', connected = {} }: { plan?: Me['plan']; connected?: Partial<Record<ConnectorId, PermissionLevel>> } = {}) {
  store.me = makeMe({ plan })
  store.connectors = catalog(connected)
  renderAt(<Connectors />, '/conexoes')
}

beforeEach(() => {
  store.setConnection.mockReset()
  store.setConnection.mockImplementation(async (id, connected, permission) => {
    store.connectors = store.connectors.map((c) => (c.id === id ? { ...c, connected, permission } : c))
    store.emit()
  })
})

describe('Conexões: dois grupos', () => {
  it('no Grátis sem nada conectado, o primeiro passo é o site; o Pro aparece uma vez só e o "Em breve" por último', () => {
    setup()

    expect(within(group('Conectadas')).getByText('Ainda não estou ligada a nenhuma ferramenta. Comece pelo seu site, logo abaixo.')).toBeInTheDocument()
    const available = group('Para conectar')
    expect(names(available)).toEqual(['Site e links', 'Google Maps', 'WhatsApp Business', 'Pagamentos', 'Gmail', 'Instagram'])

    // Uma ação forte por tela: só a próxima ferramenta leva o botão escuro.
    expect(screen.getByRole('button', { name: 'Conectar Site e links' })).toHaveClass('btn-primary')
    expect(screen.getByRole('button', { name: 'Conectar Google Maps' })).toHaveClass('btn-secondary')
    expect(document.querySelectorAll('.btn-primary')).toHaveLength(1)

    // As do Pro: uma linha e um botão, sem cadeado nem botão em cada cartão.
    expect(within(available).getByText('No Pro, você também conecta WhatsApp Business e Pagamentos.')).toBeInTheDocument()
    const pro = screen.getAllByRole('link', { name: 'Conhecer o Pro' })
    expect(pro).toHaveLength(1)
    expect(pro[0]).toHaveAttribute('href', '/planos?plano=pro')
    expect(screen.queryByRole('button', { name: /Conectar (WhatsApp Business|Pagamentos)/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Pro' })).not.toBeInTheDocument()

    expect(within(available).getAllByText('Em breve')).toHaveLength(2)
    // Os cartões "Em breve" são curtos: sem a linha do que alimentam (Gmail e Instagram também alimentam Identidade aqui).
    expect(within(available).getAllByText('Alimenta: Identidade')).toHaveLength(2)
    expect(screen.queryByRole('button', { name: /Desconectar/ })).not.toBeInTheDocument()
  })

  it('cada serviço mostra a própria marca, com nome para leitores de tela', () => {
    setup({ plan: 'pro' })

    for (const name of ['Logo do WhatsApp', 'Logo do Google Maps', 'Logo do Gmail', 'Logo do Instagram']) {
      expect(screen.getByRole('img', { name })).toBeInTheDocument()
    }
  })

  it('no Pro, as conectadas vêm primeiro, com uma ação só e a permissão em palavras', () => {
    setup({ plan: 'pro', connected: { whatsapp: 'approve', site: 'read' } })

    const linked = group('Conectadas')
    expect(names(linked)).toEqual(['WhatsApp Business', 'Site e links'])
    // Conectar, hoje, só guarda a permissão (a nota da folha diz isso): o selo diz "Autorizado", não "Conectado".
    expect(within(linked).getAllByText('Autorizado')).toHaveLength(2)
    expect(within(linked).getByText('Permissão: Agir com aprovação')).toBeInTheDocument()
    expect(within(linked).getByText('Permissão: Só ler')).toBeInTheDocument()
    expect(within(linked).getAllByRole('button').map((b) => b.textContent)).toEqual([
      'Ajustar WhatsApp Business',
      'Ajustar Site e links',
    ])

    // Desconectar não fica no cartão, e o convite do Pro some para quem já é Pro.
    expect(screen.queryByRole('button', { name: /Desconectar/ })).not.toBeInTheDocument()
    expect(screen.queryByText(/No Pro, você também/)).not.toBeInTheDocument()
    // Dentro de cada grupo vale a ordem que o servidor mandou; o botão escuro vai para a primeira.
    expect(names(group('Para conectar'))).toEqual(['Pagamentos', 'Google Maps', 'Gmail', 'Instagram'])
    expect(screen.getByRole('button', { name: 'Conectar Pagamentos' })).toHaveClass('btn-primary')
    expect(screen.getByRole('button', { name: 'Conectar Google Maps' })).toHaveClass('btn-secondary')
  })

  it('no Studio também não aparece convite para o Pro', () => {
    setup({ plan: 'studio' })

    expect(screen.queryByRole('link', { name: 'Conhecer o Pro' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Conectar WhatsApp Business' })).toBeInTheDocument()
    // O site não é o primeiro desta lista: o vazio não aponta para ele.
    expect(within(group('Conectadas')).getByText('Ainda não estou ligada a nenhuma ferramenta.')).toBeInTheDocument()
  })

  it('sem a lista de conexões (não carregou), a tela não inventa um estado vazio', () => {
    store.me = makeMe()
    store.connectors = []
    renderAt(<Connectors />, '/conexoes')

    expect(screen.getByRole('heading', { level: 1, name: 'Conexões' })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Conectadas' })).not.toBeInTheDocument()
    expect(screen.queryByText(/Ainda não estou ligada/)).not.toBeInTheDocument()
  })
})

describe('Conexões: conectar, ajustar e desconectar', () => {
  it('conectar leva a ferramenta para "Conectadas", com um recibo que recebe o foco', async () => {
    setup()

    await userEvent.click(screen.getByRole('button', { name: 'Conectar Site e links' }))
    const sheet = screen.getByRole('dialog', { name: 'Conectar Site e links' })
    await userEvent.click(within(sheet).getByRole('button', { name: 'Autorizar Site e links' }))

    expect(store.setConnection).toHaveBeenCalledExactlyOnceWith('site', true, 'read')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(names(group('Conectadas'))).toEqual(['Site e links'])
    const receipt = within(group('Conectadas')).getByRole('status')
    expect(receipt).toHaveTextContent('Pronto! Guardei a permissão “Só ler” para Site e links.')
    // O nome do nível não quebra no meio da linha.
    expect(receipt.textContent).toContain('“Só\u00a0ler”')
    expect(receipt).toHaveFocus()
    // O botão escuro passa para a próxima ferramenta.
    expect(screen.getByRole('button', { name: 'Conectar Google Maps' })).toHaveClass('btn-primary')
  })

  it('"Ajustar" abre a folha "<nome> · Permissões"; salvar deixa o recibo no cartão', async () => {
    setup({ plan: 'pro', connected: { whatsapp: 'approve' } })

    await userEvent.click(screen.getByRole('button', { name: 'Ajustar WhatsApp Business' }))
    const sheet = screen.getByRole('dialog', { name: 'WhatsApp Business · Permissões' })
    await userEvent.click(within(sheet).getByRole('radio', { name: /^Sugerir/ }))
    await userEvent.click(within(sheet).getByRole('button', { name: 'Salvar permissões' }))

    expect(store.setConnection).toHaveBeenCalledExactlyOnceWith('whatsapp', true, 'suggest')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    const linked = group('Conectadas')
    expect(within(linked).getByText('Permissão: Sugerir')).toBeInTheDocument()
    expect(within(linked).getByRole('status')).toHaveTextContent('Pronto! Salvei a permissão “Sugerir”.')
    expect(within(linked).getByRole('status')).toHaveFocus()
  })

  it('desconectar fica dentro da folha, só depois de confirmar, e o recibo diz o que aconteceu', async () => {
    setup({ plan: 'pro', connected: { whatsapp: 'approve' } })

    await userEvent.click(screen.getByRole('button', { name: 'Ajustar WhatsApp Business' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Desconectar' }))

    // Uma folha por vez: a das permissões fecha e a confirmação abre, sem nada desligado ainda.
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    const confirm = screen.getByRole('alertdialog', { name: 'Desconectar WhatsApp Business?' })
    expect(confirm).toHaveAccessibleDescription(
      'Eu deixo de contar com essa ferramenta. Você pode conectar de novo quando quiser, e a mudança fica no Histórico.',
    )
    expect(store.setConnection).not.toHaveBeenCalled()

    await userEvent.click(within(confirm).getByRole('button', { name: 'Desconectar' }))

    // A permissão escolhida continua guardada para quando conectar de novo.
    expect(store.setConnection).toHaveBeenCalledExactlyOnceWith('whatsapp', false, 'approve')
    await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument())
    expect(within(group('Conectadas')).getByText(/Ainda não estou ligada a nenhuma ferramenta/)).toBeInTheDocument()
    const available = group('Para conectar')
    const receipt = within(available).getByRole('status')
    expect(receipt).toHaveTextContent('Pronto! Desconectei. Quando quiser, é só conectar de novo.')
    expect(receipt).toHaveFocus()
    expect(within(available).getByRole('button', { name: 'Conectar WhatsApp Business' })).toBeInTheDocument()
  })

  it('cancelar a confirmação não desconecta e devolve o foco para "Ajustar"', async () => {
    setup({ plan: 'pro', connected: { whatsapp: 'approve' } })

    await userEvent.click(screen.getByRole('button', { name: 'Ajustar WhatsApp Business' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Desconectar' }))
    await userEvent.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Cancelar' }))

    expect(store.setConnection).not.toHaveBeenCalled()
    await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument())
    expect(names(group('Conectadas'))).toEqual(['WhatsApp Business'])
    expect(screen.getByRole('button', { name: 'Ajustar WhatsApp Business' })).toHaveFocus()
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('se desconectar falhar, a confirmação mostra o motivo e nada muda', async () => {
    setup({ plan: 'pro', connected: { whatsapp: 'approve' } })
    store.setConnection.mockRejectedValueOnce(new ApiError(0, 'Não consegui me conectar agora. Confira sua internet e tente de novo.'))

    await userEvent.click(screen.getByRole('button', { name: 'Ajustar WhatsApp Business' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Desconectar' }))
    const confirm = screen.getByRole('alertdialog')
    await userEvent.click(within(confirm).getByRole('button', { name: 'Desconectar' }))

    expect(await within(confirm).findByRole('alert')).toHaveTextContent('Não consegui me conectar agora.')
    expect(within(confirm).getByRole('button', { name: 'Desconectar' })).toBeEnabled()
    expect(names(group('Conectadas'))).toEqual(['WhatsApp Business'])
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('os controles têm 44 px de toque e o aviso não promete que tudo fica no histórico', () => {
    setup({ connected: { site: 'read' } })

    expect(screen.getByRole('button', { name: 'Ajustar Site e links' })).toHaveClass('min-h-11')
    expect(screen.getByRole('button', { name: 'Conectar Google Maps' })).toHaveClass('min-h-11')
    expect(screen.getByRole('link', { name: 'Conhecer o Pro' })).toHaveClass('min-h-11')
    expect(screen.getByText(/As mudanças nas conexões e o que eu ativo ficam registrados no histórico/)).toBeInTheDocument()
    expect(screen.queryByText(/Tudo o que eu faço/)).not.toBeInTheDocument()
  })
})
