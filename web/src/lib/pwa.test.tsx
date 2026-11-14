import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { UpdateBanner } from '../components/UpdateBanner'
import { startServiceWorker } from './pwa'

const pwa = vi.hoisted(() => ({ registerSW: vi.fn() }))
vi.mock('virtual:pwa-register', () => pwa)

describe('atualização do app (service worker)', () => {
  it('registra na hora e, quando a versão nova assume, mostra o aviso "Atualizar" em vez de recarregar de surpresa', async () => {
    render(<UpdateBanner />)
    startServiceWorker()

    expect(pwa.registerSW).toHaveBeenCalledOnce()
    const options = pwa.registerSW.mock.calls[0][0] as { immediate: boolean; onNeedReload: () => void }
    expect(options.immediate).toBe(true)
    expect(screen.queryByText('Chegou uma versão nova da Luvela.')).not.toBeInTheDocument()

    act(() => options.onNeedReload())

    expect(screen.getByRole('status').textContent).toContain('Chegou uma versão nova da Luvela.')
    expect(screen.getByRole('button', { name: /Atualizar/ })).toHaveClass('min-h-11')

    await userEvent.click(screen.getByRole('button', { name: 'Fechar aviso de versão nova' }))
    expect(screen.queryByText('Chegou uma versão nova da Luvela.')).not.toBeInTheDocument()
  })
})
