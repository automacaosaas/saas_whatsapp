import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockApi } from '../test/api'
import { iso, makeReminder, sp } from '../test/reminders'
import {
  checkChoice,
  clockText,
  completeReminder,
  defaultChoice,
  describeWhen,
  doneReceipt,
  inputValue,
  localTime,
  moneyText,
  onRemindersChanged,
  PICK_A_TIME,
  reminderDetails,
  reminderState,
  repeatText,
  snoozeOptions,
  snoozeReceipt,
  snoozeReminder,
  TIME_PASSED,
  TIME_TOO_FAR,
  whenText,
} from './reminders'

// Os mesmos casos de app/tests/test_reminder_texts.py: a tela e o aviso do servidor falam do mesmo jeito.
const NOW = sp(2026, 11, 13, 10, 15) // sexta, 10h15 em Brasília

afterEach(() => vi.unstubAllGlobals())

describe('horas e dias na hora de Brasília', () => {
  it('lê o relógio de Brasília, não o do aparelho', () => {
    expect(localTime(new Date('2026-11-13T12:05:00Z'))).toEqual({ year: 2026, month: 11, day: 13, hour: 9, minute: 5, weekday: 5 })
    expect(clockText(localTime(sp(2026, 11, 13, 9)))).toBe('9h')
    expect(clockText(localTime(sp(2026, 11, 13, 10, 15)))).toBe('10h15')
    expect(clockText(localTime(sp(2026, 11, 13, 0, 30)))).toBe('0h30')
    expect(clockText(localTime(new Date('2026-11-13T12:05:00Z')))).toBe('9h05')
  })

  it('o recibo diz o dia e a hora sem depender de quando é lido, como o do chat', () => {
    expect(describeWhen(sp(2026, 11, 13, 9), NOW)).toBe('sex., 13 nov, 9h')
    expect(describeWhen(sp(2026, 11, 14, 9), NOW)).toBe('sáb., 14 nov, 9h')
    expect(describeWhen(sp(2027, 2, 1, 14, 30), NOW)).toBe('seg., 1 fev de 2027, 14h30')
  })

  it.each([
    [sp(2026, 11, 13, 9), 'hoje às 9h'],
    [sp(2026, 11, 14, 9), 'amanhã às 9h'],
    [sp(2026, 11, 12, 18, 30), 'ontem às 18h30'],
    [sp(2026, 11, 16, 9), 'seg., 16 nov às 9h'],
    [sp(2026, 11, 14, 1), 'amanhã à 1h'],
    [sp(2026, 11, 14, 0, 30), 'amanhã à 0h30'],
    [sp(2027, 1, 4, 9), 'seg., 4 jan de 2027 às 9h'],
  ])('%s vira "%s"', (moment, expected) => {
    expect(whenText(moment, NOW)).toBe(expected)
  })

  it('"hoje" é o dia de Brasília, mesmo quando em UTC já é amanhã', () => {
    const lateNight = sp(2026, 11, 13, 22)
    expect(whenText(sp(2026, 11, 13, 23), lateNight)).toBe('hoje às 23h')
    expect(whenText(sp(2026, 11, 14, 9), lateNight)).toBe('amanhã às 9h')
  })

  it.each([
    [{ repeat: 'none' as const }, null],
    [{ repeat: 'daily' as const }, 'todo dia'],
    [{ repeat: 'weekly' as const }, 'toda sexta'],
    [{ repeat: 'weekly' as const, dueAt: iso(sp(2026, 11, 14, 9)) }, 'todo sábado'],
    [{ repeat: 'weekly' as const, dueAt: iso(sp(2026, 11, 15, 9)) }, 'todo domingo'],
    [{ repeat: 'monthly' as const, repeatDay: 5 }, 'todo dia 5'],
    [{ repeat: 'monthly' as const, repeatDay: null }, 'todo dia 13'],
    [{ repeat: 'yearly' as const, repeatDay: 29, dueAt: iso(sp(2027, 2, 28, 9)) }, 'todo ano em 29 fev'],
    [{ repeat: 'yearly' as const, repeatDay: null, dueAt: iso(sp(2027, 11, 14, 9)) }, 'todo ano em 14 nov'],
    [{ repeat: 'monthly' as const, repeatDay: 31, dueAt: iso(sp(2027, 2, 28, 9)) }, 'todo dia 31'],
  ])('repetição %o', (fields, expected) => {
    expect(repeatText(makeReminder(fields))).toBe(expected)
  })

  it('valores em reais, com o espaço que não quebra', () => {
    expect(moneyText(80000)).toBe('R$\u00a0800,00')
    expect(moneyText(123456789)).toBe('R$\u00a01.234.567,89')
    expect(moneyText(5)).toBe('R$\u00a00,05')
    expect(moneyText(150050)).toBe('R$\u00a01.500,50')
    expect(moneyText(100000)).toBe('R$\u00a01.000,00')
    expect(reminderDetails(makeReminder({ repeat: 'monthly', repeatDay: 5, amountCents: 120000, payee: 'Maria' }))).toBe(
      'todo dia 5 · R$\u00a01.200,00 · para Maria',
    )
    expect(reminderDetails(makeReminder())).toBe('')
  })
})

describe('o estado de um lembrete, em uma linha', () => {
  it('antes da hora, o dia e a hora', () => {
    expect(reminderState(makeReminder({ dueAt: iso(sp(2026, 11, 16, 9)) }), NOW)).toEqual({
      tone: 'upcoming',
      text: 'Seg., 16 nov às 9h',
      ringing: false,
    })
  })

  it('na hora, e depois de 1 hora, atrasado', () => {
    const due = makeReminder({ dueAt: iso(sp(2026, 11, 13, 9, 30)) })
    expect(reminderState(due, NOW)).toEqual({ tone: 'now', text: 'Chegou a hora: hoje às 9h30', ringing: true })
    const late = makeReminder({ dueAt: iso(sp(2026, 11, 13, 9)) })
    expect(reminderState(late, NOW)).toEqual({ tone: 'late', text: 'Atrasado: era para hoje às 9h', ringing: true })
    const yesterday = makeReminder({ dueAt: iso(sp(2026, 11, 12, 23, 50)) })
    expect(reminderState(yesterday, sp(2026, 11, 13, 0, 10)).text).toBe('Atrasado: era para ontem às 23h50')
  })

  it('adiado: a hora do adiamento; quando ela chega, volta a avisar', () => {
    const snoozed = makeReminder({ dueAt: iso(sp(2026, 11, 13, 9)), remindAt: iso(sp(2026, 11, 14, 9)) })
    expect(reminderState(snoozed, NOW)).toEqual({ tone: 'snoozed', text: 'Adiado para amanhã às 9h', ringing: false })
    expect(reminderState(snoozed, sp(2026, 11, 14, 9)).tone).toBe('late')
  })
})

describe('"Adiar" com horários exatos', () => {
  it('numa sexta: em 1 hora, amanhã e segunda, cada um com a hora', () => {
    expect(snoozeOptions(NOW)).toEqual([
      { id: 'hour', label: 'Em 1 hora (11h15)', until: '2026-11-13T14:15:00.000Z' },
      { id: 'tomorrow', label: 'Amanhã às 9h', until: '2026-11-14T09:00:00' },
      { id: 'monday', label: 'Segunda às 9h', until: '2026-11-16T09:00:00' },
    ])
  })

  it('"em 1 hora" conta do minuto cheio', () => {
    expect(snoozeOptions(new Date(sp(2026, 11, 13, 10, 15).getTime() + 42_000))[0].label).toBe('Em 1 hora (11h15)')
  })

  it('no domingo, segunda é amanhã: não repete', () => {
    expect(snoozeOptions(sp(2026, 11, 15, 20)).map((o) => o.label)).toEqual(['Em 1 hora (21h)', 'Amanhã às 9h'])
  })

  it('na segunda, é a da semana que vem', () => {
    const monday = snoozeOptions(sp(2026, 11, 16, 8))
    expect(monday.at(-1)).toEqual({ id: 'monday', label: 'Segunda que vem às 9h', until: '2026-11-23T09:00:00' })
  })

  it('de noite, "em 1 hora" passa para o outro dia sem errar a data', () => {
    const night = snoozeOptions(sp(2026, 12, 31, 23, 30))
    expect(night[0]).toEqual({ id: 'hour', label: 'Em 1 hora (0h30)', until: '2027-01-01T03:30:00.000Z' })
    expect(night[1].until).toBe('2027-01-01T09:00:00')
  })

  it('"Escolher…" começa em amanhã às 9h e confere o horário antes de enviar', () => {
    expect(defaultChoice(NOW)).toBe('2026-11-14T09:00')
    expect(inputValue(NOW)).toBe('2026-11-13T10:15')
    expect(checkChoice('2026-11-14T08:30', NOW)).toEqual({ until: '2026-11-14T08:30:00' })
    expect(checkChoice('2026-11-13T10:15', NOW)).toEqual({ error: TIME_PASSED })
    expect(checkChoice('2026-11-13T09:00', NOW)).toEqual({ error: TIME_PASSED })
    expect(checkChoice('', NOW)).toEqual({ error: PICK_A_TIME })
    expect(checkChoice('2032-01-01T09:00', NOW)).toEqual({ error: TIME_TOO_FAR })
  })
})

describe('recibos e ações', () => {
  it('o recibo do "Feito" diz quando eu lembro de novo, se ele se repete', () => {
    expect(doneReceipt(makeReminder({ status: 'done' }), NOW)).toBe('Feito: “Pagar o freelancer”.')
    const next = makeReminder({ repeat: 'monthly', repeatDay: 5, dueAt: iso(sp(2026, 12, 5, 9)) })
    expect(doneReceipt(next, NOW)).toBe('Feito: “Pagar o freelancer”. Te lembro de novo sáb., 5 dez às 9h.')
    expect(snoozeReceipt(makeReminder({ remindAt: iso(sp(2026, 11, 14, 9)) }), NOW)).toBe(
      'Pronto! Te lembro de “Pagar o freelancer” amanhã às 9h.',
    )
  })

  it('"Feito" manda a vez que a tela viu, e as listas abertas ficam sabendo', async () => {
    const reminder = makeReminder()
    const api = mockApi({
      'POST /api/reminders/r1/done': () => ({ body: { reminder: { ...reminder, status: 'done' } } }),
      'POST /api/reminders/r1/snooze': (body) => ({
        body: { reminder: { ...reminder, remindAt: (body as { until: string }).until } },
      }),
    })
    const heard = vi.fn()
    const stop = onRemindersChanged(heard)

    expect((await completeReminder(reminder)).status).toBe('done')
    expect(api.called('POST', '/api/reminders/r1/done')[0].body).toEqual({ dueAt: reminder.dueAt })
    await snoozeReminder(reminder, '2026-11-14T09:00:00')
    expect(api.called('POST', '/api/reminders/r1/snooze')[0].body).toEqual({ until: '2026-11-14T09:00:00' })
    expect(heard).toHaveBeenCalledTimes(2)

    stop()
    await completeReminder(reminder)
    expect(heard).toHaveBeenCalledTimes(2)
  })
})
