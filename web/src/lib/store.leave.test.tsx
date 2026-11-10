import { act, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from './api'
import { mockApi } from '../test/api'
import { workspaceRoutes } from '../test/fixtures'
import { StoreProvider, useStore } from './store'

const noNotices = () => ({ body: { brief: '', checkedAt: new Date().toISOString(), notices: [] } })

afterEach(() => {
  vi.unstubAllGlobals()
})

function renderStore(onLeave?: () => void) {
  let current: ReturnType<typeof useStore> | null = null
  function Probe() {
    current = useStore()
    return <p>{current.me ? `Conta de ${current.me.user.name}` : 'Sem conta'}</p>
  }
  render(
    <StoreProvider onLeave={onLeave}>
      <Probe />
    </StoreProvider>,
  )
  return () => current as ReturnType<typeof useStore>
}

describe('sair leva para o site', () => {
  it.each([
    ['signOut', 'POST /api/auth/logout', (s: ReturnType<typeof useStore>) => s.signOut()],
    ['logOutEverywhere', 'POST /api/auth/logout-all', (s: ReturnType<typeof useStore>) => s.logOutEverywhere()],
    ['deleteAccount', 'DELETE /api/account', (s: ReturnType<typeof useStore>) => s.deleteAccount('minha-senha')],
  ])('%s: o servidor encerra, o app limpa e só então vai para "/"', async (_name, route, leave) => {
    const order: string[] = []
    mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': noNotices,
      [route]: () => {
        order.push('servidor')
        return { status: 204 }
      },
    })
    const store = renderStore(() => order.push('site'))
    await screen.findByText('Conta de Luiz Souza')
    await act(() => leave(store()))
    expect(order).toEqual(['servidor', 'site'])
    // A loja já está limpa (a navegação inteira para "/" acontece por cima disso).
    expect(screen.getByText('Sem conta')).toBeInTheDocument()
  })

  it('se o servidor recusa "sair de todos", fica no app (sem navegar)', async () => {
    mockApi({
      ...workspaceRoutes(),
      'GET /api/notices': noNotices,
      'POST /api/auth/logout-all': { status: 500, body: { detail: 'Falhou.' } },
    })
    const onLeave = vi.fn()
    const store = renderStore(onLeave)
    await screen.findByText('Conta de Luiz Souza')
    await act(async () => {
      await expect(store().logOutEverywhere()).rejects.toBeInstanceOf(ApiError)
    })
    expect(onLeave).not.toHaveBeenCalled()
    expect(screen.getByText('Conta de Luiz Souza')).toBeInTheDocument()
  })

  it('sem onLeave (os testes do app), sair só mostra a tela de entrar, como antes', async () => {
    mockApi({ ...workspaceRoutes(), 'GET /api/notices': noNotices, 'POST /api/auth/logout': { status: 204 } })
    const store = renderStore()
    await screen.findByText('Conta de Luiz Souza')
    await act(() => store().signOut())
    expect(screen.getByText('Sem conta')).toBeInTheDocument()
  })
})
