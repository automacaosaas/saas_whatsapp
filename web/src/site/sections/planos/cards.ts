/**
 * O texto dos cartões do 07 · Planos (docs/MIRA_SITE.md, seção 4.9), com os números de `data/plans.json` (gerado de
 * app/services/business/plans.py e quota.py): preços, pedidos, atendimentos, carrosséis e se a assinatura já abriu.
 * O que ainda não funciona (segundo `liveMetrics`) leva "Em breve:". Os limites de uso justo (notas, áudio, leituras do
 * site) não aparecem como número, como no app.
 */
import { BRAND, fill } from '../../brand'
import data from '../../data/plans.json'

export type PlanId = 'free' | 'pro' | 'studio'

export interface PlanFeature {
  readonly text: string
  /** "Em breve: …": círculo tracejado e `muted`, nunca ✓. */
  readonly soon: boolean
}

export interface PlanCardCopy {
  readonly id: PlanId
  readonly name: string
  readonly price: string
  /** "/mês" depois do preço (só nos pagos). */
  readonly perMonth: boolean
  readonly annual: string | null
  readonly phrase: string
  readonly features: readonly PlanFeature[]
  /** "Assinatura em breve" nos pagos, enquanto a assinatura não abre. */
  readonly status: string | null
  readonly cta: { readonly label: string; readonly href: string; readonly variant: 'ink' | 'paper' }
}

interface PlanLimits {
  readonly owner_requests?: number
  readonly customer_replies?: number
  readonly carousels?: number
  readonly carousels_premium?: number
}

interface PlanData {
  readonly id: string
  readonly name: string
  readonly monthlyCents: number
  readonly annualCents: number
  readonly limits: PlanLimits
}

export interface PlansCatalog {
  readonly annualMonthsFree: number
  readonly founderMonths: number
  readonly subscriptionOpen: boolean
  readonly liveMetrics: readonly string[]
  readonly plans: readonly PlanData[]
}

export const PLANS_CATALOG: PlansCatalog = data

/** "R$ 97", "R$ 1.970", "R$ 0" (como o `formatPrice` do app). */
export function formatPrice(cents: number): string {
  const reais = cents / 100
  const whole = Number.isInteger(reais)
  return `R$ ${reais.toLocaleString('pt-BR', { minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: 2 })}`
}

const count = (n: number) => n.toLocaleString('pt-BR')

const PHRASES: Record<PlanId, string> = {
  free: 'Para conhecer {a nome}',
  pro: '{A nome} cuidando da sua empresa',
  studio: 'Para aparecer mais nas redes',
}

const live = (catalog: PlansCatalog, metric: string) => catalog.liveMetrics.includes(metric)

function feature(text: string): PlanFeature {
  return { text: fill(text), soon: text.startsWith('Em breve:') }
}

function featuresOf(plan: PlanData, catalog: PlansCatalog): PlanFeature[] {
  const { limits } = plan
  const requests = `${count(limits.owner_requests ?? 0)} pedidos {à nome} por mês`
  const replies = `WhatsApp Business, com ${count(limits.customer_replies ?? 0)} atendimentos por mês`
  const whatsapp = live(catalog, 'customer_replies') ? replies : `Em breve: ${replies}`
  if (plan.id === 'free') {
    return [
      requests,
      'Cérebro montado a partir do seu site',
      'Avisos: {a nome} fica de olho e te conta o que importa',
      'Conversas de exemplo, para ver como vai ser o atendimento',
    ].map(feature)
  }
  if (plan.id === 'pro') {
    return [
      'Tudo do Grátis',
      requests,
      ...(live(catalog, 'documents') ? ['Leitura de notas fiscais e pacote para o contador'] : []),
      whatsapp,
      'Em breve: pagamentos com boletos, Pix e assinaturas',
      'Em breve: rotinas automáticas de cobranças, lembretes e confirmações',
    ].map(feature)
  }
  const premium = limits.carousels_premium ?? 0
  const carousels = `Criar: ${count(limits.carousels ?? 0)} carrosséis por mês, com legenda e hashtags prontas para postar`
  return [
    'Tudo do Pro',
    requests,
    whatsapp,
    live(catalog, 'carousels') ? carousels : `Em breve: ${carousels.replace('Criar: ', 'criar ')}`,
    ...(premium > 0 && live(catalog, 'carousels_premium') ? [`Capricho máximo: a IA mais capaz em até ${count(premium)} deles`] : []),
  ].map(feature)
}

const isPlanId = (id: string): id is PlanId => id === 'free' || id === 'pro' || id === 'studio'

/** Os três cartões, na ordem do catálogo. */
export function planCards(catalog: PlansCatalog = PLANS_CATALOG): PlanCardCopy[] {
  return catalog.plans.filter((plan) => isPlanId(plan.id)).map((plan) => {
    const id = plan.id as PlanId
    const paid = plan.monthlyCents > 0
    const annual =
      paid && catalog.annualMonthsFree > 0
        ? `ou ${formatPrice(plan.annualCents)} por ano (${catalog.annualMonthsFree} meses grátis)`
        : null
    const cta: PlanCardCopy['cta'] = !paid
      ? { label: 'Criar conta grátis', href: BRAND.links.signUp, variant: 'ink' }
      : catalog.subscriptionOpen
        ? { label: `Assinar o ${plan.name}`, href: BRAND.links.signUp, variant: 'paper' }
        : { label: 'Começar no Grátis', href: BRAND.links.signUp, variant: 'paper' }
    return {
      id,
      name: plan.name,
      price: formatPrice(plan.monthlyCents),
      perMonth: paid,
      annual,
      phrase: fill(PHRASES[id]),
      features: featuresOf(plan, catalog),
      status: paid && !catalog.subscriptionOpen ? 'Assinatura em breve' : null,
      cta,
    }
  })
}

/** O sub do 07, com os números do catálogo. */
export function plansSub(catalog: PlansCatalog = PLANS_CATALOG): string {
  const annual = catalog.annualMonthsFree > 0 ? ` No anual, ${catalog.annualMonthsFree} meses grátis.` : ''
  const founder =
    catalog.founderMonths > 0
      ? ` Quando a assinatura abrir, quem assinar primeiro fica com o preço de fundador por ${catalog.founderMonths} meses.`
      : ''
  return `Preços por mês, em reais.${annual}${founder}`
}

export const ALL_PLANS_LINE = 'Em todos os planos: conversa por texto e áudio · lembretes · Cérebro · avisos · app no celular'
export const SUBSCRIPTION_NOTE = 'A assinatura do Pro e do Studio pelo app chega em breve. Hoje, todo mundo começa no Grátis.'
