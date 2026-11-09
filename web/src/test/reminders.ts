import type { Notice, Reminder } from '../lib/types'
import { makeNotice } from './fixtures'

/** Um instante dado na hora de Brasília (UTC-3, sem horário de verão desde 2019). */
export function sp(year: number, month: number, day: number, hour = 9, minute = 0): Date {
  return new Date(Date.UTC(year, month - 1, day, hour + 3, minute))
}

const iso = (date: Date) => date.toISOString().replace('.000Z', '+00:00')

/** Um lembrete como o servidor manda (GET /api/reminders e o aviso de lembrete). */
export function makeReminder(overrides: Partial<Reminder> = {}): Reminder {
  const dueAt = overrides.dueAt ?? iso(sp(2026, 11, 13, 9))
  return {
    id: 'r1',
    kind: 'reminder',
    title: 'Pagar o freelancer',
    note: null,
    dueAt,
    remindAt: overrides.remindAt ?? dueAt,
    repeat: 'none',
    repeatDay: null,
    amountCents: null,
    payee: null,
    status: 'open',
    snoozedUntil: null,
    sourceActionId: null,
    createdAt: iso(sp(2026, 11, 9, 14)),
    completedAt: null,
    ...overrides,
  }
}

/** O aviso do vigia para um lembrete que chegou na hora. */
export function reminderNotice(reminder: Reminder = makeReminder(), overrides: Partial<Notice> = {}): Notice {
  return makeNotice({
    id: `n-${reminder.id}`,
    kind: 'reminder',
    severity: 'warning',
    title: reminder.title,
    body: 'Você me pediu para lembrar hoje às 9h.',
    actionLabel: 'Ver lembretes',
    actionHref: '/rotinas#lembretes',
    createdAt: iso(sp(2026, 11, 13, 9)),
    reminder,
    ...overrides,
  })
}

export { iso }
