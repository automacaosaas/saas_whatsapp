import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import type { BrainFact, BrainLayer } from '../lib/types'
import { mockApi } from '../test/api'
import { workspaceRoutes } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Brain } from './Brain'

afterEach(() => vi.unstubAllGlobals())

const today = new Date().toISOString()
const fact = (id: string, text: string, source: string): BrainFact => ({ id, text, source, createdAt: today })

function layers(identity: BrainFact[], finance: BrainFact[]): BrainLayer[] {
  const layer = (id: BrainLayer['id'], title: string, items: BrainFact[]) => ({
    id,
    title,
    description: '',
    facts: items.map((i) => i.text),
    items,
  })
  return [
    layer('identity', 'Identidade', identity),
    layer('channels', 'Canais', []),
    layer('customers', 'Clientes', []),
    layer('finance', 'Financeiro', finance),
    layer('routines', 'Rotinas', []),
  ]
}

describe('Cérebro com o servidor', () => {
  it('corrigir, ensinar e apagar falam com o servidor, e o Cérebro do app acompanha', async () => {
    let identity = [fact('11', 'Atende até 18h', 'site')]
    let finance: BrainFact[] = []
    const reply = (status = 200) => ({ status, body: { layers: layers(identity, finance) } })
    const api = mockApi({
      ...workspaceRoutes(),
      'GET /api/brain': () => reply(),
      'GET /api/notices': () => ({ body: { brief: 'Tudo certo por aqui!', checkedAt: today, notices: [] } }),
      'PATCH /api/brain/facts/11': (body) => {
        identity = [{ ...identity[0], text: (body as { text: string }).text, source: 'owner_edit' }]
        return reply()
      },
      'POST /api/brain/facts': (body) => {
        finance = [...finance, fact('20', (body as { text: string }).text, 'owner')]
        return reply(201)
      },
      'DELETE /api/brain/facts/11': () => {
        identity = []
        return reply()
      },
    })
    renderAt(
      <StoreProvider>
        <Brain />
      </StoreProvider>,
      '/cerebro',
    )

    // Corrigir: a folha passa a mostrar o texto novo e quem disse.
    await userEvent.click(await screen.findByRole('button', { name: 'Atende até 18h' }))
    const sheet = await screen.findByRole('dialog', { name: 'Informação de Identidade' })
    await userEvent.click(within(sheet).getByRole('button', { name: 'Corrigir' }))
    const box = within(sheet).getByRole('textbox', { name: 'Corrigir a informação' })
    await userEvent.clear(box)
    await userEvent.type(box, 'Atende até 19h{Enter}')

    expect(await within(sheet).findByText('Pronto, corrigi. A versão antiga fica no histórico.')).toBeInTheDocument()
    expect(within(sheet).getByText('Atende até 19h')).toBeInTheDocument()
    expect(within(sheet).getByText(/^Você corrigiu · /)).toBeInTheDocument()
    expect(api.called('PATCH', '/api/brain/facts/11').map((c) => c.body)).toEqual([{ text: 'Atende até 19h' }])
    await userEvent.click(within(sheet).getByRole('button', { name: 'Fechar' }))
    expect(await screen.findByRole('button', { name: 'Atende até 19h' })).toBeInTheDocument()

    // Ensinar: a etiqueta nova aparece e eu verifico os avisos de novo ("Ainda sei pouco" depende disso).
    const checks = api.called('GET', '/api/notices').length
    await userEvent.click(screen.getByRole('button', { name: 'Ensinar algo sobre Financeiro' }))
    const teach = await screen.findByRole('dialog', { name: 'Ensinar a Luvela' })
    await userEvent.type(within(teach).getByRole('textbox', { name: 'O que eu devo saber sobre preços e pagamentos?' }), 'Aceitamos Pix{Enter}')

    expect(await within(teach).findByText('Aprendi! Pode me contar mais, se quiser.')).toBeInTheDocument()
    expect(api.called('POST', '/api/brain/facts').map((c) => c.body)).toEqual([{ layer: 'finance', text: 'Aceitamos Pix' }])
    expect(screen.getByRole('button', { name: 'Aceitamos Pix' })).toBeInTheDocument()
    await waitFor(() => expect(api.called('GET', '/api/notices').length).toBeGreaterThan(checks))
    await userEvent.click(within(teach).getByRole('button', { name: 'Fechar' }))

    // Apagar: a etiqueta some do Cérebro.
    await userEvent.click(screen.getByRole('button', { name: 'Atende até 19h' }))
    const again = await screen.findByRole('dialog', { name: 'Informação de Identidade' })
    await userEvent.click(within(again).getByRole('button', { name: 'Apagar' }))
    await userEvent.click(within(within(again).getByRole('group')).getByRole('button', { name: 'Apagar' }))

    await waitFor(() => expect(screen.queryByRole('button', { name: 'Atende até 19h' })).not.toBeInTheDocument())
    expect(api.called('DELETE', '/api/brain/facts/11')).toHaveLength(1)
    expect(screen.getAllByText('Ainda vazio.')).toHaveLength(3) // Identidade, Canais e Clientes
  })
})
