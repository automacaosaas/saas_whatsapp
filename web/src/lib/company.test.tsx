import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockApi } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { gapLine, gapQuestion, workspaceVersion } from './company'
import { StoreProvider, useStore } from './store'
import type { BrainLayer } from './types'

afterEach(() => vi.unstubAllGlobals())

const layer = (ids: string[], proposals: string[] = []): BrainLayer => ({
  id: 'identity',
  title: 'Identidade',
  description: '',
  facts: ids,
  items: ids.map((id) => ({ id, text: `t${id}`, source: 'owner', createdAt: '2026-11-08T12:00:00+00:00' })),
  proposals: proposals.map((id) => ({ id, text: `p${id}`, source: 'inference', createdAt: '2026-11-08T12:00:00+00:00' })),
})

describe('o que muda os primeiros passos e o que falta', () => {
  it('muda quando muda o Cérebro, o site, o plano, as conexões, as rotinas ou os chats', () => {
    const me = makeMe()
    const base = workspaceVersion({ me, brain: [layer(['1'])] })

    expect(workspaceVersion({ me, brain: [layer(['1'])] })).toBe(base)
    expect(workspaceVersion({ me, brain: [layer(['1', '2'])] })).not.toBe(base)
    expect(workspaceVersion({ me, brain: [layer(['1'], ['3'])] })).not.toBe(base)
    expect(workspaceVersion({ me: makeMe({ company: { name: 'x', site: 'https://a.com/' } }), brain: [layer(['1'])] })).not.toBe(base)
    expect(workspaceVersion({ me: makeMe({ plan: 'pro' }), brain: [layer(['1'])] })).not.toBe(base)
    expect(workspaceVersion({ me, brain: [layer(['1'])], automations: [{ id: 'a' }] })).not.toBe(base)
    expect(workspaceVersion({ me, brain: [layer(['1'])], threads: [{ id: 't' }] })).not.toBe(base)
    expect(workspaceVersion({ me, brain: [layer(['1'])], extra: true })).not.toBe(base)
  })

  it('a linha do que falta usa o rótulo do roteiro ou, sem ele, a pergunta', () => {
    expect(gapLine({ label: 'seus horários', question: 'Quais são os horários?' })).toBe('Ainda não sei seus horários.')
    expect(gapLine({ label: null, question: 'Vocês abrem no domingo?' })).toBe('Vocês abrem no domingo?')
    // A lacuna que a Luvela anotou no chat é só um assunto curto: vira frase.
    expect(gapLine({ label: null, question: 'Taxa de entrega por bairro' })).toBe('Ainda não sei: taxa de entrega por bairro.')
    expect(gapQuestion({ question: 'Taxa de entrega por bairro' })).toBe('Me conte: taxa de entrega por bairro')
    expect(gapQuestion({ question: 'Vocês abrem no domingo?' })).toBe('Vocês abrem no domingo?')
    const menu = 'O que vocês vendem? Pode me mandar o link do cardápio ou os pratos com os preços.'
    expect(gapQuestion({ question: menu })).toBe(menu)
  })
})

function Probe() {
  const { readingSite, readSite, teachFact } = useStore()
  return (
    <>
      <p>{readingSite ? 'lendo' : 'parado'}</p>
      <button type="button" onClick={() => void readSite('sorriso.com.br').catch(() => undefined)}>
        Ler
      </button>
      <button type="button" onClick={() => void teachFact('identity', 'Abre às 9h', { key: 'hours.week' })}>
        Responder
      </button>
    </>
  )
}

describe('a leitura do site na loja', () => {
  it('fica "lendo" enquanto o servidor lê, e volta mesmo quando a leitura falha', async () => {
    const reply = deferred<{ status?: number; body?: unknown }>()
    mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': { body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } },
      'POST /api/brain/site': () => reply.promise,
    })
    render(
      <StoreProvider>
        <Probe />
      </StoreProvider>,
    )

    await userEvent.click(await screen.findByRole('button', { name: 'Ler' }))
    expect(screen.getByText('lendo')).toBeInTheDocument()
    reply.resolve({ status: 502, body: { detail: 'Não consegui ler o site.' } })
    await waitFor(() => expect(screen.getByText('parado')).toBeInTheDocument())
  })

  it('a resposta a uma pergunta minha leva o lugar (key) para o servidor', async () => {
    const api = mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': { body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } },
      'POST /api/brain/facts': { status: 201, body: { layers: [] } },
    })
    render(
      <StoreProvider>
        <Probe />
      </StoreProvider>,
    )

    await userEvent.click(await screen.findByRole('button', { name: 'Responder' }))

    await waitFor(() =>
      expect(api.called('POST', '/api/brain/facts').map((c) => c.body)).toEqual([
        { layer: 'identity', text: 'Abre às 9h', key: 'hours.week' },
      ]),
    )
  })
})
