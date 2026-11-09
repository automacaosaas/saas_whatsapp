import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import { EditableText } from './EditableText'

function Headline() {
  const [value, setValue] = useState('Sorria sem medo')
  return (
    <>
      <EditableText as="h2" value={value} onChange={setValue} required maxLength={120} label="Título da lâmina 1" />
      <button type="button">Depois</button>
    </>
  )
}

describe('EditableText', () => {
  it('pelo teclado: Enter abre, Enter confirma e o foco volta para o texto (não cai no começo da página)', async () => {
    render(<Headline />)
    const text = screen.getByRole('button', { name: 'Sorria sem medo' })

    text.focus()
    await userEvent.keyboard('{Enter}')
    const field = screen.getByRole('textbox', { name: 'Título da lâmina 1' })
    expect(field).toHaveFocus()

    await userEvent.type(field, '!{Enter}')

    expect(screen.getByRole('button', { name: 'Sorria sem medo!' })).toHaveFocus()
  })

  it('Esc também confirma e devolve o foco', async () => {
    render(<Headline />)
    screen.getByRole('button', { name: 'Sorria sem medo' }).focus()

    await userEvent.keyboard('{Enter}{Escape}')

    expect(screen.getByRole('button', { name: 'Sorria sem medo' })).toHaveFocus()
  })

  it('o contorno de foco segue a cor do texto (contraste em qualquer estilo de lâmina)', () => {
    render(<Headline />)

    expect(screen.getByRole('button', { name: 'Sorria sem medo' })).toHaveClass('focus-visible:outline-current')
  })
})
