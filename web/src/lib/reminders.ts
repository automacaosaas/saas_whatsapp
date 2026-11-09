// Lembretes e contas a pagar do dono (F1.4): datas na hora de Brasília, os horários do "Adiar" e a lista da tela
// Rotinas. Datas, horas, valores e repetições seguem as regras do servidor, que moram num lugar só
// (app/services/business/phrasing.py, usado pelo recibo do chat e pelo aviso): o mesmo lembrete diz a mesma coisa na
// tela, no aviso e no recibo. Os mesmos casos estão em reminders.test.ts, app/tests/test_reminder_texts.py e
// app/tests/test_fix_data_phrasing.py.
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, OFFLINE_MESSAGE } from './api'
import { useStore } from './store'
import type { Reminder } from './types'

/** O fuso da empresa: tudo de lembrete é pensado na hora de Brasília, como no servidor. */
export const TIME_ZONE = 'America/Sao_Paulo'
const MINUTE = 60_000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR
/** Passada 1 hora do vencimento, o lembrete está atrasado ("Era para…"), como no aviso do servidor. */
export const LATE_AFTER_MS = HOUR
/** O servidor aceita adiar e marcar até 5 anos para a frente. */
const MAX_AHEAD_MS = 5 * 366 * DAY

// Domingo = 0, como em getUTCDay().
const WEEKDAY_SHORT = ['dom.', 'seg.', 'ter.', 'qua.', 'qui.', 'sex.', 'sáb.']
const WEEKDAY_NAMES = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado']
const MONTH_SHORT = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']

/** Um instante lido no relógio de Brasília. `month` vai de 1 a 12; `weekday`, de 0 (domingo) a 6. */
export interface LocalTime {
  year: number
  month: number
  day: number
  hour: number
  minute: number
  weekday: number
}

const partsFormat = new Intl.DateTimeFormat('en-US', {
  timeZone: TIME_ZONE,
  hourCycle: 'h23',
  year: 'numeric',
  month: 'numeric',
  day: 'numeric',
  hour: 'numeric',
  minute: 'numeric',
})

export function localTime(date: Date): LocalTime {
  const value: Record<string, number> = {}
  for (const part of partsFormat.formatToParts(date)) {
    if (part.type !== 'literal') value[part.type] = Number(part.value)
  }
  const { year, month, day } = value
  return {
    year,
    month,
    day,
    hour: value.hour % 24, // alguns navegadores escrevem meia-noite como "24"
    minute: value.minute,
    weekday: new Date(Date.UTC(year, month - 1, day)).getUTCDay(),
  }
}

type CalendarDay = Pick<LocalTime, 'year' | 'month' | 'day'>

/** Quantos dias de calendário (em Brasília) vão de `from` até `to`: amanhã é 1, ontem é -1. */
function daysBetween(to: CalendarDay, from: CalendarDay): number {
  return Math.round((Date.UTC(to.year, to.month - 1, to.day) - Date.UTC(from.year, from.month - 1, from.day)) / DAY)
}

function addDays(t: CalendarDay, days: number): CalendarDay {
  const moved = new Date(Date.UTC(t.year, t.month - 1, t.day + days))
  return { year: moved.getUTCFullYear(), month: moved.getUTCMonth() + 1, day: moved.getUTCDate() }
}

const pad = (n: number) => String(n).padStart(2, '0')

/** A hora em Brasília: "9h", "10h15", "0h30". */
export function clockText(t: LocalTime): string {
  return t.minute === 0 ? `${t.hour}h` : `${t.hour}h${pad(t.minute)}`
}

// "à 1h" e "à 0h30" (uma hora, zero hora); "às" nas outras.
const at = (t: LocalTime) => (t.hour <= 1 ? 'à' : 'às')

/** O dia: "sex., 13 nov", com o ano quando não é o de agora ("seg., 4 jan de 2027"). */
export function dateText(t: LocalTime, now: LocalTime): string {
  const text = `${WEEKDAY_SHORT[t.weekday]}, ${t.day} ${MONTH_SHORT[t.month - 1]}`
  return t.year === now.year ? text : `${text} de ${t.year}`
}

/** Para um recibo, sem depender de quando ele é lido: "sex., 13 nov, 9h" ("seg., 1 fev de 2027, 14h30"). */
export function describeWhen(date: Date, now: Date): string {
  const t = localTime(date)
  return `${dateText(t, localTime(now))}, ${clockText(t)}`
}

/** Para uma frase: "hoje às 9h", "amanhã às 9h", "ontem às 18h30" ou "seg., 16 nov às 9h". */
export function whenText(date: Date, now: Date): string {
  const t = localTime(date)
  const today = localTime(now)
  const diff = daysBetween(t, today)
  const day = diff === 0 ? 'hoje' : diff === 1 ? 'amanhã' : diff === -1 ? 'ontem' : dateText(t, today)
  return `${day} ${at(t)} ${clockText(t)}`
}

export const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)

/** A repetição em palavras, sem a hora: "todo dia", "toda segunda", "todo dia 5", "todo ano em 29 fev". */
export function repeatText(r: Reminder): string | null {
  const due = localTime(new Date(r.dueAt))
  switch (r.repeat) {
    case 'daily':
      return 'todo dia'
    case 'weekly':
      // Sábado e domingo: "todo"; os outros dias: "toda".
      return `${due.weekday === 0 || due.weekday === 6 ? 'todo' : 'toda'} ${WEEKDAY_NAMES[due.weekday]}`
    // O dia combinado vale mesmo quando a vez de agora caiu antes, num mês mais curto ("todo dia 31" em fevereiro).
    case 'monthly':
      return `todo dia ${r.repeatDay || due.day}`
    case 'yearly':
      return `todo ano em ${r.repeatDay || due.day} ${MONTH_SHORT[due.month - 1]}`
    default:
      return null
  }
}

/** O espaço que não quebra a linha depois do "R$" (U+00A0), como no servidor. */
const NO_BREAK_SPACE = String.fromCharCode(160)

/**
 * Reais do jeito brasileiro: "R$ 1.234,56" (o espaço não quebra a linha). Feito à mão, como no servidor: o resultado
 * não depende dos dados de idioma do navegador.
 */
export function moneyText(cents: number): string {
  const total = Math.round(cents)
  const whole = Math.floor(Math.abs(total) / 100)
  const rest = Math.abs(total) % 100
  const grouped = String(whole).replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return `${total < 0 ? '-' : ''}R$${NO_BREAK_SPACE}${grouped},${pad(rest)}`
}

/** O que acompanha o estado na linha: a repetição, o valor e para quem ("todo dia 5 · R$ 1.200,00 · para Maria"). */
export function reminderDetails(r: Reminder): string {
  return [repeatText(r), r.amountCents !== null ? moneyText(r.amountCents) : null, r.payee ? `para ${r.payee}` : null]
    .filter(Boolean)
    .join(' · ')
}

export type ReminderTone = 'late' | 'now' | 'snoozed' | 'upcoming'

export interface ReminderState {
  tone: ReminderTone
  /** Uma linha só: "Atrasado: era para hoje às 9h", "Chegou a hora: hoje às 9h", "Adiado para amanhã às 9h"... */
  text: string
  /** Já está avisando (venceu ou o adiamento acabou): dá para adiar. */
  ringing: boolean
}

/** O estado de um lembrete aberto agora, em uma linha. Nunca inventa: vem do vencimento e do adiamento guardados. */
export function reminderState(r: Reminder, now: Date): ReminderState {
  const due = new Date(r.dueAt)
  const remind = new Date(r.remindAt)
  const ringing = remind.getTime() <= now.getTime()
  if (ringing) {
    const late = daysBetween(localTime(due), localTime(now)) !== 0 || now.getTime() - due.getTime() >= LATE_AFTER_MS
    return late
      ? { tone: 'late', text: `Atrasado: era para ${whenText(due, now)}`, ringing }
      : { tone: 'now', text: `Chegou a hora: ${whenText(due, now)}`, ringing }
  }
  if (remind.getTime() > due.getTime()) return { tone: 'snoozed', text: `Adiado para ${whenText(remind, now)}`, ringing }
  return { tone: 'upcoming', text: capitalize(whenText(due, now)), ringing }
}

// ---------- "Adiar": horários exatos ----------

export interface SnoozeOption {
  id: 'hour' | 'tomorrow' | 'monday'
  /** "Em 1 hora (10h15)", "Amanhã às 9h", "Segunda às 9h". */
  label: string
  /** O que vai para o servidor: ISO em UTC ("Em 1 hora") ou a hora de Brasília sem fuso (os outros). */
  until: string
}

const wallClock = (d: CalendarDay, hour: number, minute = 0) =>
  `${d.year}-${pad(d.month)}-${pad(d.day)}T${pad(hour)}:${pad(minute)}`

/** As opções prontas do "Adiar", cada uma com a hora exata (pesquisa 07, LB2). Domingo não repete a segunda. */
export function snoozeOptions(now: Date): SnoozeOption[] {
  const inAnHour = new Date(Math.floor(now.getTime() / MINUTE) * MINUTE + HOUR)
  const today = localTime(now)
  const options: SnoozeOption[] = [
    { id: 'hour', label: `Em 1 hora (${clockText(localTime(inAnHour))})`, until: inAnHour.toISOString() },
    { id: 'tomorrow', label: 'Amanhã às 9h', until: `${wallClock(addDays(today, 1), 9)}:00` },
  ]
  const toMonday = (8 - today.weekday) % 7 || 7 // hoje é segunda: a da semana que vem
  if (toMonday !== 1) {
    options.push({
      id: 'monday',
      label: toMonday === 7 ? 'Segunda que vem às 9h' : 'Segunda às 9h',
      until: `${wallClock(addDays(today, toMonday), 9)}:00`,
    })
  }
  return options
}

/** "AAAA-MM-DDTHH:mm" na hora de Brasília, o formato do campo de dia e horário. */
export function inputValue(date: Date): string {
  const t = localTime(date)
  return wallClock(t, t.hour, t.minute)
}

/** O valor inicial do "Escolher…": amanhã às 9h. */
export function defaultChoice(now: Date): string {
  return wallClock(addDays(localTime(now), 1), 9)
}

export const PICK_A_TIME = 'Escolha o dia e o horário.'
export const TIME_PASSED = 'Esse horário já passou. Escolhe outro?'
export const TIME_TOO_FAR = 'Essa data está longe demais. Me diz uma até daqui a 5 anos?'

/** O "Escolher…" conferido antes de ir ao servidor (que confere de novo): o `until` ou a frase do que está errado. */
export function checkChoice(value: string, now: Date): { until: string } | { error: string } {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return { error: PICK_A_TIME }
  if (value <= inputValue(now)) return { error: TIME_PASSED }
  if (value > inputValue(new Date(now.getTime() + MAX_AHEAD_MS))) return { error: TIME_TOO_FAR }
  return { until: `${value}:00` }
}

/** O limite do campo: até 5 anos para a frente, como o servidor. */
export const latestChoice = (now: Date) => inputValue(new Date(now.getTime() + MAX_AHEAD_MS))

// ---------- recibos ----------

/** Depois do "Feito": o que aconteceu, e quando eu lembro de novo se ele se repete. */
export function doneReceipt(after: Reminder, now: Date): string {
  const done = `Feito: “${after.title}”.`
  return after.status === 'open' ? `${done} Te lembro de novo ${whenText(new Date(after.remindAt), now)}.` : done
}

/** Depois do "Adiar": "Pronto! Te lembro de “Pagar o freelancer” amanhã às 9h." */
export function snoozeReceipt(after: Reminder, now: Date): string {
  return `Pronto! Te lembro de “${after.title}” ${whenText(new Date(after.remindAt), now)}.`
}

// ---------- ações e a lista ----------

const listeners = new Set<() => void>()

/**
 * Avise aqui quando um lembrete mudar fora destas funções (criado ou desfeito no chat, por exemplo): as listas
 * abertas buscam de novo. As ações abaixo já avisam.
 */
export function remindersChanged(): void {
  for (const listener of [...listeners]) listener()
}

export function onRemindersChanged(listener: () => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

/** "Feito" na vez que a tela mostra (repetir o toque não pula uma vez de um lembrete repetido). */
export async function completeReminder(r: Reminder): Promise<Reminder> {
  const { reminder } = await api.completeReminder(r.id, r.dueAt)
  remindersChanged()
  return reminder
}

export async function snoozeReminder(r: Reminder, until: string): Promise<Reminder> {
  const { reminder } = await api.snoozeReminder(r.id, until)
  remindersChanged()
  return reminder
}

export async function deleteReminder(r: Reminder): Promise<void> {
  await api.deleteReminder(r.id)
  remindersChanged()
}

export const asApiError = (err: unknown) => (err instanceof ApiError ? err : new ApiError(0, OFFLINE_MESSAGE))

/** O lembrete sumiu (apagado em outra aba) ou já foi concluído: a tela só precisa buscar de novo. */
export const isGone = (err: ApiError) => err.status === 404 || err.status === 409

/**
 * Os lembretes abertos, para a tela Rotinas. Busca ao abrir, a cada verificação dos avisos (a cada minuto com a
 * tela à vista, e logo depois das ações que mexem neles) e quando alguém avisa com `remindersChanged()`.
 * `reminders` fica `null` até a primeira resposta.
 */
export function useReminders() {
  const { watch } = useStore()
  const [reminders, setReminders] = useState<Reminder[] | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const run = useRef(0)

  const load = useCallback(async () => {
    const at = ++run.current // só a busca mais recente vale
    try {
      const res = await api.reminders()
      if (at !== run.current) return
      setReminders(res.reminders)
      setError(null)
    } catch (err) {
      if (at === run.current) setError(asApiError(err))
    }
  }, [])

  const checkedAt = watch?.checkedAt.getTime()
  useEffect(() => {
    void load()
  }, [load, checkedAt])
  useEffect(() => onRemindersChanged(() => void load()), [load])

  return { reminders, error, reload: load }
}
