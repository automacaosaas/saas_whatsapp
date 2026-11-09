import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../lib/api'
import type { Connector, ConnectorId, PermissionLevel } from '../lib/types'
import { deferred } from '../test/deferred'
import { renderAt } from '../test/utils'
import { ConnectSheet } from './ConnectForm'

type SetConnection = (id: ConnectorId, connected: boolean, permission: PermissionLevel) => Promise<void>

const store = vi.hoisted(() => ({ setConnection: vi.fn<SetConnection>() }))

vi.mock('../lib/store', () => ({ useStore: () => store }))

const tool = (overrides: Partial<Connector>): Connector => ({
  id: 'google_maps',
  name: 'Google Maps',
  description: 'Endereço, horários, fotos e avaliações do seu Perfil da Empresa.',
  feeds: 'Identidade',
  connected: false,
  permission: 'read',
  proOnly: false,
  comingSoon: false,
  ...overrides,
})

const whatsapp = tool({ id: 'whatsapp', name: 'WhatsApp Business', connected: true, permission: 'approve', proOnly: true })

beforeEach(() => {
  store.setConnection.mockReset()
  store.setConnection.mockResolvedValue(undefined)
})

describe('Folha de conectar', () => {
  it('conectar: começa no nível guardado, autoriza o escolhido e diz que hoje só guarda a permissão', async () => {
    const onSaved = vi.fn()
    renderAt(<ConnectSheet open connector={tool({})} onClose={vi.fn()} onSaved={onSaved} />)

    const sheet = screen.getByRole('dialog', { name: 'Conectar Google Maps' })
    expect(within(sheet).getByRole('img', { name: 'Logo do Google Maps' })).toBeInTheDocument()
    expect(within(sheet).getByRole('heading', { name: 'Conectar Google Maps' })).toBeInTheDocument()
    expect(within(sheet).getByRole('radio', { name: /^Só ler/ })).toBeChecked()
    expect(within(sheet).getByText('Por enquanto eu só guardo a permissão. A ligação de verdade com Google Maps vem depois.')).toBeInTheDocument()
    // Quem ainda não conectou não tem o que desconectar.
    expect(within(sheet).queryByRole('button', { name: 'Desconectar' })).not.toBeInTheDocument()

    await userEvent.click(within(sheet).getByRole('radio', { name: /^Sugerir/ }))
    await userEvent.click(within(sheet).getByRole('button', { name: 'Autorizar Google Maps' }))

    expect(store.setConnection).toHaveBeenCalledExactlyOnceWith('google_maps', true, 'suggest')
    expect(onSaved).toHaveBeenCalledExactlyOnceWith({ connector: tool({}), level: 'suggest', connectedNow: true })
  })

  it('site: diz onde eu leio o site de verdade (no Cérebro)', () => {
    renderAt(<ConnectSheet open connector={tool({ id: 'site', name: 'Site e links' })} onClose={vi.fn()} onSaved={vi.fn()} />)

    expect(
      screen.getByText('Por enquanto eu só guardo a permissão. Para eu ler o seu site, me passe o link no Cérebro.'),
    ).toBeInTheDocument()
  })

  it('já conectada: o título fala em permissões e o "Desconectar" discreto fica no fim, sem desligar nada sozinho', async () => {
    const onDisconnect = vi.fn()
    const onSaved = vi.fn()
    renderAt(<ConnectSheet open connector={whatsapp} onClose={vi.fn()} onSaved={onSaved} onDisconnect={onDisconnect} />)

    const sheet = screen.getByRole('dialog', { name: 'WhatsApp Business · Permissões' })
    expect(within(sheet).getByRole('heading', { name: 'WhatsApp Business · Permissões' })).toBeInTheDocument()
    expect(within(sheet).getByRole('radio', { name: /^Agir com aprovação/ })).toBeChecked()
    const buttons = within(sheet).getAllByRole('button').map((b) => b.textContent)
    // O vermelho vem por último, depois do botão principal.
    expect(buttons.slice(-2)).toEqual(['Salvar permissões', 'Desconectar'])
    const off = within(sheet).getByRole('button', { name: 'Desconectar' })
    expect(off).toHaveClass('min-h-11', 'text-red-700')
    expect(off).not.toHaveClass('btn-danger')

    await userEvent.click(off)
    expect(onDisconnect).toHaveBeenCalledOnce()
    expect(store.setConnection).not.toHaveBeenCalled()

    await userEvent.click(within(sheet).getByRole('button', { name: 'Salvar permissões' }))
    expect(store.setConnection).toHaveBeenCalledExactlyOnceWith('whatsapp', true, 'approve')
    expect(onSaved).toHaveBeenCalledWith({ connector: whatsapp, level: 'approve', connectedNow: false })
  })

  it('sem quem confirme o desligar (no chat, por exemplo), não aparece "Desconectar"', () => {
    renderAt(<ConnectSheet open connector={whatsapp} onClose={vi.fn()} onSaved={vi.fn()} />)

    expect(screen.queryByRole('button', { name: 'Desconectar' })).not.toBeInTheDocument()
  })

  it('enquanto salva, o botão diz "Salvando…" e não aceita outro toque', async () => {
    const reply = deferred<void>()
    store.setConnection.mockReturnValue(reply.promise)
    renderAt(<ConnectSheet open connector={tool({})} onClose={vi.fn()} onSaved={vi.fn()} />)

    await userEvent.click(screen.getByRole('button', { name: 'Autorizar Google Maps' }))

    expect(screen.getByRole('button', { name: 'Salvando…' })).toBeDisabled()
    reply.resolve()
  })

  it('o erro do servidor aparece na folha e dá para tentar de novo', async () => {
    store.setConnection.mockRejectedValueOnce(new ApiError(402, 'Essa conexão faz parte do plano Pro.'))
    const onSaved = vi.fn()
    renderAt(
      <ConnectSheet open connector={tool({ id: 'payments', name: 'Pagamentos', proOnly: true })} onClose={vi.fn()} onSaved={onSaved} />,
    )

    await userEvent.click(screen.getByRole('button', { name: 'Autorizar Pagamentos' }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Essa conexão faz parte do plano Pro.')
    expect(within(alert).getByRole('link', { name: 'Ver planos' })).toHaveAttribute('href', '/planos')
    expect(onSaved).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: 'Autorizar Pagamentos' }))
    expect(store.setConnection).toHaveBeenCalledTimes(2)
    expect(onSaved).toHaveBeenCalledOnce()
  })
})
