import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { sp } from '../test/reminders'
import { SnoozeOptions } from './SnoozeOptions'

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(sp(2026, 11, 13, 10, 15)) // sexta, 10h15 em Brasília
})

afterEach(() => vi.useRealTimers())

describe('SnoozeOptions', () => {
  it('cada opção pronta manda o horário exato que mostra', async () => {
    const onPick = vi.fn()
    render(<SnoozeOptions busy={false} onPick={onPick} />)

    const list = within(screen.getByRole('list', { name: 'Quando eu te lembro de novo' }))
    await userEvent.click(list.getByRole('button', { name: 'Em 1 hora (11h15)' }))
    await userEvent.click(list.getByRole('button', { name: 'Segunda às 9h' }))
    expect(onPick.mock.calls).toEqual([['2026-11-13T14:15:00.000Z'], ['2026-11-16T09:00:00']])
  })

  it('enquanto guarda, nada pode ser tocado de novo', () => {
    render(<SnoozeOptions busy onPick={vi.fn()} />)
    for (const button of screen.getAllByRole('button')) expect(button).toBeDisabled()
  })

  it('"Escolher…" abre o campo de dia e horário de Brasília, com os limites do servidor', async () => {
    const onPick = vi.fn()
    render(<SnoozeOptions busy={false} onPick={onPick} />)

    const choose = screen.getByRole('button', { name: 'Escolher…' })
    expect(choose).toHaveAttribute('aria-expanded', 'false')
    await userEvent.click(choose)
    expect(choose).toHaveAttribute('aria-expanded', 'true')
    const field = screen.getByLabelText('Dia e horário')
    expect(field).toHaveValue('2026-11-14T09:00') // amanhã às 9h, para começar
    expect(field).toHaveAttribute('max', '2031-11-17T10:15')
    expect(field).toHaveAccessibleDescription('Horário de Brasília.')

    fireEvent.change(field, { target: { value: '' } })
    await userEvent.click(screen.getByRole('button', { name: 'Adiar para esse horário' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Escolha o dia e o horário.')
    expect(field).toHaveAccessibleDescription('Horário de Brasília. Escolha o dia e o horário.')

    fireEvent.change(field, { target: { value: '2032-01-01T09:00' } })
    await userEvent.click(screen.getByRole('button', { name: 'Adiar para esse horário' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Essa data está longe demais.')
    expect(onPick).not.toHaveBeenCalled()

    fireEvent.change(field, { target: { value: '2026-11-20T18:30' } })
    expect(screen.queryByRole('alert')).not.toBeInTheDocument() // mudar o campo tira o aviso
    await userEvent.click(screen.getByRole('button', { name: 'Adiar para esse horário' }))
    expect(onPick).toHaveBeenCalledWith('2026-11-20T18:30:00')
  })
})
