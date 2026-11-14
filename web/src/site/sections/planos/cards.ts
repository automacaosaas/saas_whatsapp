/**
 * O texto dos cartões de Planos (spec v2, 2.7), com os números de `data/plans.json` (gerado de
 * app/services/business/plans.py por `python scripts/site_metrics.py plans --write`): preços, o anual, os carrosséis e
 * a relação de uso entre os planos (`usageVsPrevious`).
 *
 * Cada plano tem um limite de uso por mês ("um uso por mês" lia como "uma vez por mês"), que o cliente acompanha numa
 * lua ao lado da caixa de mensagem: a página nunca mostra
 * contagem de pedidos nem de atendimentos, nem porcentagem. Tudo no presente, sem estado de lançamento: os cartões não
 * têm botão (a ação da página é uma só, embaixo deles, e só no build do app).
 */
import { fill } from '../../brand'
import data from '../../data/plans.json'

export type PlanId = 'free' | 'pro' | 'studio'

export interface PlanCardCopy {
  readonly id: PlanId
  readonly name: string
  /** "R$ 97". */
  readonly price: string
  /** "/mês" depois do preço (só nos pagos). */
  readonly perMonth: boolean
  /** "ou R$ 970 por ano (2 meses grátis)". */
  readonly annual: string | null
  readonly phrase: string
  readonly features: readonly string[]
}

interface PlanLimits {
  readonly carousels?: number
  readonly carousels_premium?: number
}

interface PlanData {
  readonly id: string
  readonly name: string
  readonly monthlyCents: number
  readonly annualCents: number
  readonly limits: PlanLimits
  /** Quantas vezes o uso do plano anterior (Studio sobre o Pro); nulo quando a comparação não vale. */
  readonly usageVsPrevious: number | null
}

export interface PlansCatalog {
  readonly annualMonthsFree: number
  readonly founderMonths: number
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

/**
 * A relação de uso com o plano anterior, em palavras (a mesma regra do app, `usageVsLine`): 1,95 ou mais é "O dobro",
 * 1,7 ou mais é "Quase o dobro"; abaixo disso, "N× o uso". Nunca uma porcentagem.
 */
export function usageVsLine(ratio: number, previousName: string): string {
  if (ratio >= 1.95) return `O dobro do uso do ${previousName}`
  if (ratio >= 1.7) return `Quase o dobro do uso do ${previousName}`
  return `${ratio.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}× o uso do ${previousName}`
}

const PHRASES: Record<PlanId, string> = {
  free: 'Para conhecer {a nome}',
  pro: '{A nome} cuidando da sua empresa',
  studio: 'Para aparecer mais nas redes',
}

function featuresOf(plan: PlanData, previous: PlanData | undefined): string[] {
  if (plan.id === 'free') {
    return [
      'Conversa por texto e áudio, com um limite de uso por mês para conhecer {a nome}',
      'Cérebro montado a partir do seu site',
      'Lembretes e avisos: ela fica de olho e te conta o que importa',
    ]
  }
  if (plan.id === 'pro') {
    return [
      'Tudo do Grátis',
      'Bem mais uso por mês que no Grátis, com uma IA mais capaz nas conversas',
      'Atendimento aos seus clientes no WhatsApp',
      'Agenda e cobranças no Pix, sempre com o seu ok',
      'Leitura de notas fiscais e pacote para o contador',
    ]
  }
  const carousels = plan.limits.carousels ?? 0
  const premium = plan.limits.carousels_premium ?? 0
  const previousName = previous?.name ?? 'Pro'
  return [
    `Tudo do ${previousName}`,
    ...(plan.usageVsPrevious ? [usageVsLine(plan.usageVsPrevious, previousName)] : []),
    ...(carousels > 0 ? [`Criar: ${count(carousels)} carrosséis por mês, com legenda e hashtags prontas para postar`] : []),
    ...(carousels > 0 && premium > 0 ? [`Capricho máximo: a IA mais capaz em até ${count(premium)} deles`] : []),
    'Seu perfil no Google e no Instagram em dia',
  ]
}

const isPlanId = (id: string): id is PlanId => id === 'free' || id === 'pro' || id === 'studio'

/** Os três cartões, na ordem do catálogo. */
export function planCards(catalog: PlansCatalog = PLANS_CATALOG): PlanCardCopy[] {
  const plans = catalog.plans.filter((plan) => isPlanId(plan.id))
  return plans.map((plan, index) => {
    const id = plan.id as PlanId
    const paid = plan.monthlyCents > 0
    return {
      id,
      name: plan.name,
      price: formatPrice(plan.monthlyCents),
      perMonth: paid,
      annual: paid && catalog.annualMonthsFree > 0 ? `ou ${formatPrice(plan.annualCents)} por ano (${catalog.annualMonthsFree} meses grátis)` : null,
      phrase: fill(PHRASES[id]),
      features: featuresOf(plan, plans[index - 1]).map((text) => fill(text)),
    }
  })
}

/** O subtítulo da seção, com os números do catálogo. */
export function plansSub(catalog: PlansCatalog = PLANS_CATALOG): string {
  const annual = catalog.annualMonthsFree > 0 ? ` No anual, ${catalog.annualMonthsFree} meses grátis.` : ''
  const founder = catalog.founderMonths > 0 ? ` Quem assina primeiro fica com o preço de fundador por ${catalog.founderMonths} meses.` : ''
  return `Preços por mês, em reais.${annual}${founder}`
}

/** A nota embaixo dos cartões: como o uso do mês funciona. */
export const USAGE_NOTE =
  'Cada plano tem um limite de uso por mês, que você acompanha numa lua ao lado da caixa de mensagem. Quando enche, o Pro e o Studio seguem no modo econômico até o dia 1º; o Grátis para até lá.'

/** A linha ao lado do botão (só no build do app). */
export const START_LINE = 'Todo mundo começa no Grátis e muda de plano dentro do app.'

/** Os preços dos planos pagos, para a pergunta "Quanto custa?": `{ pro: 'R$ 97', studio: 'R$ 197' }`. */
export function paidPrices(catalog: PlansCatalog = PLANS_CATALOG): Record<'pro' | 'studio', string> {
  const price = (id: string) => formatPrice(catalog.plans.find((plan) => plan.id === id)?.monthlyCents ?? 0)
  return { pro: price('pro'), studio: price('studio') }
}
