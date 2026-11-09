import type { Plan } from './types'

const rank: Record<Plan, number> = { free: 0, pro: 1, studio: 2 }

export const planNames: Record<Plan, string> = { free: 'Grátis', pro: 'Pro', studio: 'Studio' }

/** O plano libera o que `required` libera? Studio tem tudo do Pro; sem conta, vale o Grátis. */
export function hasPlan(plan: Plan | null | undefined, required: Plan): boolean {
  return rank[plan ?? 'free'] >= rank[required]
}

/** Um nome de plano que o servidor conhece ("free", "pro" ou "studio"), vindo de um endereço, por exemplo. */
export function isPlan(value: unknown): value is Plan {
  return typeof value === 'string' && Object.hasOwn(rank, value)
}
