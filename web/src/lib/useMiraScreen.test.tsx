import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { MiraContext } from './screens'
import { useMiraContext, useMiraScreen } from './useMiraScreen'

/** Mostra o contexto que o painel da Luvela veria agora. */
function Probe() {
  const context = useMiraContext()
  return <output data-testid="context">{JSON.stringify(context)}</output>
}

const seen = () => JSON.parse(screen.getByTestId('context').textContent ?? 'null') as MiraContext | null

function Declares({ context }: { context: Parameters<typeof useMiraScreen>[0] }) {
  useMiraScreen(context)
  return null
}

function renderAt(path: string, element: ReactNode = null) {
  return render(
    <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Routes>
        <Route path="*" element={element} />
      </Routes>
      <Probe />
    </MemoryRouter>,
  )
}

describe('de onde o dono chama a Luvela', () => {
  it('sem a tela declarar nada, vale a tela do endereço', () => {
    renderAt('/rotinas')

    expect(seen()).toEqual({ screen: 'rotinas' })
  })

  it('fora das telas do app, nada', () => {
    renderAt('/qualquer-coisa')

    expect(seen()).toBeNull()
  })

  it('a tela pode dizer a coisa aberta nela', () => {
    renderAt('/conexoes', <Declares context={{ screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' }} />)

    expect(seen()).toEqual({ screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' })
  })

  it('só pelo nome também vale', () => {
    renderAt('/cerebro', <Declares context="cerebro" />)

    expect(seen()).toEqual({ screen: 'cerebro' })
  })

  it('o que a tela declarou some quando ela sai', async () => {
    function Page() {
      const [open, setOpen] = useState(true)
      return (
        <>
          {open && <Declares context={{ screen: 'cerebro', entityType: 'layer', entityId: 'finance' }} />}
          <button type="button" onClick={() => setOpen(false)}>
            Fechar
          </button>
        </>
      )
    }
    renderAt('/cerebro', <Page />)
    expect(seen()).toEqual({ screen: 'cerebro', entityType: 'layer', entityId: 'finance' })

    await userEvent.click(screen.getByRole('button', { name: 'Fechar' }))

    expect(seen()).toEqual({ screen: 'cerebro' })
  })

  it('a tela que está saindo (ainda na animação) não vale para o endereço novo', async () => {
    function Page() {
      const navigate = useNavigate()
      return (
        <>
          {/* A tela de Conexões continua montada, mas o endereço já é Rotinas. */}
          <Declares context={{ screen: 'conexoes', entityType: 'connector', entityId: 'site' }} />
          <button type="button" onClick={() => navigate('/rotinas')}>
            Ir
          </button>
        </>
      )
    }
    renderAt('/conexoes', <Page />)
    expect(seen()?.screen).toBe('conexoes')

    await userEvent.click(screen.getByRole('button', { name: 'Ir' }))

    expect(seen()).toEqual({ screen: 'rotinas' })
  })

  it('tipo sem id (ou id sem tipo) vira só a tela', () => {
    // @ts-expect-error: o tipo vem com o id
    renderAt('/conexoes', <Declares context={{ screen: 'conexoes', entityType: 'connector' }} />)

    expect(seen()).toEqual({ screen: 'conexoes' })
  })
})
