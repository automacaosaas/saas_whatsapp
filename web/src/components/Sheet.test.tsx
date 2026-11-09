// A folha (Sheet) com outra aberta por cima (a confirmação de "Apagar nota" sobre a folha da nota, W2): só a de cima
// ouve o Esc e o Tab. O Esc fecha só ela, o Tab passa pelos botões dela (sem ficar preso no "Fechar") e, fechada, o
// foco volta para quem a abriu, dentro da folha de baixo.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import { Confirm } from './Confirm'
import { Sheet } from './Sheet'

function Nested() {
  const [note, setNote] = useState(true)
  const [ask, setAsk] = useState(false)
  return (
    <div id="root">
      <Sheet open={note} onClose={() => setNote(false)} title="Confira a nota">
        <button type="button" onClick={() => setAsk(true)}>
          Apagar nota
        </button>
      </Sheet>
      <Confirm
        open={ask}
        title="Apagar esta nota?"
        confirmLabel="Apagar"
        busyLabel="Apagando…"
        danger
        onConfirm={() => setAsk(false)}
        onClose={() => setAsk(false)}
      >
        Ela sai do Cérebro e do pacote do contador.
      </Confirm>
    </div>
  )
}

const note = () => screen.queryByRole('dialog', { name: 'Confira a nota' })
const confirm = () => screen.queryByRole('alertdialog', { name: 'Apagar esta nota?' })

describe('uma folha sobre outra', () => {
  it('o Tab passa pelos botões da de cima, e não fica preso no "Fechar"', async () => {
    render(<Nested />)
    await userEvent.click(screen.getByRole('button', { name: 'Apagar nota' }))
    const top = await screen.findByRole('alertdialog', { name: 'Apagar esta nota?' })

    const visited: string[] = []
    for (let i = 0; i < 4; i++) {
      await userEvent.tab()
      visited.push((document.activeElement as HTMLElement).textContent || document.activeElement?.getAttribute('aria-label') || '')
      expect(top).toContainElement(document.activeElement as HTMLElement)
    }
    expect(visited).toEqual(['Fechar', 'Cancelar', 'Apagar', 'Fechar'])
  })

  it('um Esc fecha só a de cima, e o foco volta para quem a abriu, na folha de baixo', async () => {
    render(<Nested />)
    const opener = screen.getByRole('button', { name: 'Apagar nota' })
    await userEvent.click(opener)
    await screen.findByRole('alertdialog', { name: 'Apagar esta nota?' })

    await userEvent.keyboard('{Escape}')

    await waitFor(() => expect(confirm()).not.toBeInTheDocument())
    expect(note()).toBeInTheDocument()
    expect(opener).toHaveFocus()

    // O próximo Esc é da folha de baixo.
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(note()).not.toBeInTheDocument())
  })

  it('com a de cima fechada, a de baixo volta a prender o Tab', async () => {
    render(<Nested />)
    await userEvent.click(screen.getByRole('button', { name: 'Apagar nota' }))
    await screen.findByRole('alertdialog', { name: 'Apagar esta nota?' })
    await userEvent.click(within(confirm() as HTMLElement).getByRole('button', { name: 'Cancelar' }))
    await waitFor(() => expect(confirm()).not.toBeInTheDocument())

    const bottom = note() as HTMLElement
    for (let i = 0; i < 3; i++) {
      await userEvent.tab()
      expect(bottom).toContainElement(document.activeElement as HTMLElement)
    }
  })
})
