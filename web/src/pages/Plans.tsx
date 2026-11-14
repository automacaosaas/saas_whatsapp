import { Check, Sparkles } from 'lucide-react'
import { motion } from 'motion/react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Stagger } from '../components/Stagger'
import { Alert, PageHeader } from '../components/ui'
import { UsageCard } from '../components/UsageCard'
import { planUsageLine, usageNotes } from '../lib/meter'
import { listItem } from '../lib/motion'
import { hasPlan, isPlan, planNames } from '../lib/plans'
import { useStore } from '../lib/store'
import type { Plan, PlanInfo, PlansCatalog } from '../lib/types'
import { formatCount, formatPrice, usePlansCatalog } from '../lib/usage'
import { useMiraScreen } from '../lib/useMiraScreen'

const taglines: Record<Plan, string> = {
  free: 'Para me conhecer',
  pro: 'Eu cuidando da sua empresa',
  studio: 'Para aparecer mais nas redes',
}

/**
 * O que cada plano libera, com os números do servidor (GET /api/plans). O uso do mês é a lua (sem número de pedidos):
 * cada plano diz o seu em palavras ("Quase o dobro do uso do Pro" vem de `usageVsPrevious`). Os carrosséis do Studio
 * contam à parte. O que ainda não funciona de verdade leva "Em breve:". O WhatsApp vai sem número de atendimentos: a
 * promessa da Fase 2 só ganha número depois de medir o piloto.
 */
function featuresOf(info: PlanInfo, catalog: PlansCatalog): string[] {
  const { limits } = info
  const live = (metric: keyof PlanInfo['limits']) => catalog.liveMetrics.includes(metric)
  const usage = planUsageLine(info)
  const monthly = usage ? [usage] : []
  const whatsapp = live('customer_replies') ? 'WhatsApp Business' : 'Em breve: WhatsApp Business'

  if (info.id === 'free') {
    return [
      ...monthly,
      'Cérebro montado a partir do seu site',
      'Avisos: eu fico de olho e te conto o que importa',
      'Conversas de demonstração',
    ]
  }
  if (info.id === 'pro') {
    return [
      'Tudo do Grátis',
      ...monthly,
      whatsapp,
      'Em breve: pagamentos com boletos, Pix e assinaturas',
      'Em breve: rotinas automáticas de cobranças, lembretes e confirmações',
    ]
  }
  const premium = limits.carousels_premium ?? 0
  return [
    'Tudo do Pro',
    ...monthly,
    whatsapp,
    `Criar: ${formatCount(limits.carousels ?? 0)} carrosséis por mês, com legenda e hashtags prontas para postar`,
    ...(premium > 0 ? [`Capricho máximo: a IA mais capaz em até ${formatCount(premium)} deles`] : []),
  ]
}

export function Plans() {
  const { me, setPlan } = useStore()
  const [params] = useSearchParams()
  // "/planos?plano=pro" (de um aviso ou de um limite): a Luvela sabe de qual plano o dono veio saber.
  const asked = params.get('plano')
  useMiraScreen(isPlan(asked) ? { screen: 'planos', entityType: 'plan', entityId: asked } : 'planos')
  const { data: catalog, failed, refresh } = usePlansCatalog()
  const [error, setError] = useState('')
  const [switching, setSwitching] = useState<Plan | null>(null)
  const current = me?.plan ?? 'free'
  const canSwitch = me?.canSwitchPlan ?? false

  const choose = async (plan: Plan) => {
    setError('')
    setSwitching(plan)
    try {
      await setPlan(plan)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo deu errado.')
    } finally {
      setSwitching(null)
    }
  }

  const label = (plan: Plan) => {
    if (plan === current) return 'Seu plano atual'
    if (switching === plan) return 'Mudando…'
    if (hasPlan(plan, current)) return `Assinar o ${planNames[plan]}`
    return plan === 'free' ? 'Voltar para o Grátis' : `Mudar para o ${planNames[plan]}`
  }

  return (
    <div className="scrollbar-thin h-full overflow-y-auto">
      {/* Espaço embaixo para o fim da tela rolar para cima da Íris, que flutua no canto. */}
      <div className="mx-auto max-w-5xl px-4 pb-28 pt-8 sm:px-5">
        <PageHeader
          title="Planos"
          subtitle="Comece grátis. Para criar carrosséis, o Studio. O WhatsApp e as rotinas do Pro estão chegando."
        />

        {error && <Alert className="mb-4">{error}</Alert>}

        {/* "Seu uso deste mês": a lua da caixa de mensagem, por extenso (o detalhe da lua leva para cá). */}
        <UsageCard id="uso" className="mb-6" />

        {catalog ? (
          <>
            <Stagger className="grid grid-cols-1 gap-4 lg:grid-cols-3">
              {catalog.plans.map((info) => {
                const plan = info.id
                const highlight = plan === 'studio'
                const isCurrent = plan === current
                const paid = info.monthlyCents > 0
                return (
                  <motion.section
                    key={plan}
                    variants={listItem}
                    aria-label={`Plano ${planNames[plan]}`}
                    className={`relative flex flex-col overflow-hidden rounded-3xl p-6 ${
                      highlight
                        ? 'on-dark bg-luvela-anil-noite text-white shadow-float'
                        : `bg-white ${isCurrent ? 'ring-2 ring-mira-ink' : 'ring-1 ring-black/10'}`
                    }`}
                  >
                    {highlight && (
                      <div
                        aria-hidden="true"
                        className="absolute -right-16 -top-16 h-48 w-48 rounded-full bg-luvela-anil opacity-80 blur-3xl"
                      />
                    )}
                    <p className="relative flex flex-wrap items-center gap-2 font-semibold">
                      {planNames[plan]}
                      {highlight && (
                        <span className="flex items-center gap-1 rounded-full bg-white/15 px-2 py-0.5 text-[11px] font-semibold">
                          <Sparkles size={11} aria-hidden="true" /> Mais completo
                        </span>
                      )}
                      {isCurrent && (
                        <span
                          className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                            highlight ? 'bg-emerald-700 text-white' : 'bg-mira-ink/[.06] text-mira-ink'
                          }`}
                        >
                          Seu plano
                        </span>
                      )}
                    </p>
                    {/* O preço na voz da marca (Newsreader); o "/mês" volta para a fonte do texto. */}
                    <p className="relative mt-3 font-serif text-5xl font-normal tabular-nums tracking-tight">
                      {formatPrice(info.monthlyCents)}
                      {paid && (
                        <span className={`font-sans text-base font-normal ${highlight ? 'text-white/70' : 'text-mira-muted'}`}>/mês</span>
                      )}
                    </p>
                    {paid && catalog.annualMonthsFree > 0 && (
                      <p className={`relative mt-1 text-sm ${highlight ? 'text-white/80' : 'text-slate-700'}`}>
                        ou {formatPrice(info.annualCents)} por ano ({catalog.annualMonthsFree} meses grátis)
                      </p>
                    )}
                    <p className={`relative mt-1 text-sm ${highlight ? 'text-white/70' : 'text-mira-muted'}`}>{taglines[plan]}</p>

                    <ul className="relative mt-6 flex-1 space-y-2.5">
                      {featuresOf(info, catalog).map((f) => (
                        <li key={f} className="flex gap-2.5 text-sm">
                          <Check size={17} aria-hidden="true" className={`mt-0.5 shrink-0 ${highlight ? 'text-luvela-escuro-sucesso' : 'text-mira-green'}`} />
                          <span className={highlight ? 'text-white/85' : 'text-slate-700'}>{f}</span>
                        </li>
                      ))}
                    </ul>

                    <button
                      type="button"
                      disabled={isCurrent || !canSwitch || switching !== null}
                      onClick={() => void choose(plan)}
                      className={
                        highlight
                          ? 'relative mt-8 min-h-12 w-full rounded-full bg-white text-sm font-semibold text-mira-ink transition duration-200 ease-mira hover:bg-luvela-luar active:scale-[.98] disabled:pointer-events-none disabled:bg-white/20 disabled:text-white'
                          : 'btn-secondary relative mt-8 min-h-12 w-full text-sm'
                      }
                    >
                      {label(plan)}
                    </button>
                    {!isCurrent && (
                      <p className={`relative mt-3 text-center text-xs ${highlight ? 'text-white/70' : 'text-slate-600'}`}>
                        {canSwitch
                          ? 'Ambiente de teste: o plano muda sem cobrança.'
                          : catalog.subscriptionOpen
                            ? 'A assinatura é feita pelo app.'
                            : 'Assinatura pelo app em breve.'}
                      </p>
                    )}
                  </motion.section>
                )
              })}
            </Stagger>
            <PlanNotes catalog={catalog} />
          </>
        ) : failed ? (
          <Alert>
            Não consegui carregar os planos agora.{' '}
            <button type="button" onClick={refresh} className="inline-flex min-h-11 items-center font-semibold underline">
              Tentar de novo
            </button>
          </Alert>
        ) : (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3" aria-busy="true">
            <span className="sr-only">Carregando os planos…</span>
            {[0, 1, 2].map((n) => (
              <div key={n} aria-hidden="true" className="h-96 rounded-3xl bg-white ring-1 ring-black/5 motion-safe:animate-pulse" />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

/** O que vale para todos os planos, dito uma vez só, embaixo dos cartões. */
function PlanNotes({ catalog }: { catalog: PlansCatalog }) {
  // Os números dos carrosséis vêm do Studio do catálogo (a tela não guarda contagem nenhuma).
  const studio = catalog.plans.find((p) => p.id === 'studio')
  const carousels = studio ? { limit: studio.limits.carousels ?? 0, premium: studio.limits.carousels_premium ?? 0 } : null
  return (
    <ul className="mt-6 space-y-1.5 text-sm text-mira-muted">
      <li>
        Preço de fundador: quando a assinatura abrir, quem assinar primeiro fica com esse preço por {catalog.founderMonths}{' '}
        meses.
      </li>
      {usageNotes(carousels).map((note) => (
        <li key={note}>{note}</li>
      ))}
    </ul>
  )
}
