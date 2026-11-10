import { Check } from 'lucide-react'
import { ALL_PLANS_LINE, PLANS_CATALOG, SUBSCRIPTION_NOTE, planCards, plansSub } from './planos/cards'
import type { PlanCardCopy } from './planos/cards'
import { PillLink } from './kit/parts'
import { SectionHeader } from './kit/SectionHeader'
import { CONTAINER, LABEL, NOTE, SECTION } from './kit/tw'

/**
 * 07 · Planos (docs/MIRA_SITE.md, seção 4.9). Estática. Nenhum cartão em destaque: os extras pagos ainda são quase
 * todos "em breve", e destacar venderia mais do que há. Todo botão leva ao cadastro (hoje, todo mundo começa no
 * Grátis); com texto na caixa do chat, leva o texto junto (`data-handoff`).
 */

function PlanCard({ plan }: { plan: PlanCardCopy }) {
  return (
    <li data-reveal="" className="flex flex-col rounded-[20px] border border-[#CFCEC6] bg-[#F2F1EC] p-6 md:p-7">
      <h3 className={LABEL}>{plan.name}</h3>
      <p className="mt-4 flex items-baseline gap-1.5">
        <span className="font-serif text-[56px] leading-none tracking-[-0.02em] text-[#0B1530]">{plan.price}</span>
        {plan.perMonth ? <span className="text-[15px] text-[#5E5D56]">/mês</span> : null}
      </p>
      {plan.annual ? <p className="mt-2 text-[13px] text-[#5E5D56]">{plan.annual}</p> : null}
      <p className="mt-3 text-[15px] font-medium leading-snug text-[#26282E]">{plan.phrase}</p>
      <hr className="my-5 border-0 border-t border-[#CFCEC6]" />
      <ul className="flex-1 space-y-3">
        {plan.features.map((f) => (
          <li key={f.text} className={`flex gap-2.5 text-[15px] leading-snug ${f.soon ? 'text-[#5E5D56]' : 'text-[#26282E]'}`}>
            {f.soon ? (
              <span aria-hidden="true" className="mt-[3px] h-[15px] w-[15px] shrink-0 rounded-full border border-dashed border-[#7A7970]" />
            ) : (
              <Check size={16} aria-hidden="true" className="mt-[2px] shrink-0 text-[#0B1530]" />
            )}
            <span>{f.text}</span>
          </li>
        ))}
      </ul>
      <div className="mt-7">
        {plan.status ? <p className={`${LABEL} mb-3`}>{plan.status}</p> : null}
        <PillLink href={plan.cta.href} variant={plan.cta.variant} size="lg" handoff="criar-conta" className="w-full">
          {plan.cta.label}
        </PillLink>
      </div>
    </li>
  )
}

export function Planos() {
  const cards = planCards()
  return (
    <section id="planos" aria-labelledby="planos-titulo" data-enhance="reveal" className={SECTION}>
      <div className={CONTAINER}>
        <SectionHeader id="planos" title="Comece grátis. Cresça quando quiser." sub={plansSub()} />
        <p className={`${LABEL} mt-10 normal-case tracking-[0.02em] md:mt-12`}>{ALL_PLANS_LINE}</p>
        <ul className="mx-auto mt-5 grid max-w-[560px] gap-4 md:gap-6 xl:max-w-none xl:grid-cols-3">
          {cards.map((plan) => (
            <PlanCard key={plan.id} plan={plan} />
          ))}
        </ul>
        {PLANS_CATALOG.subscriptionOpen ? null : <p className={`${NOTE} mt-6`}>{SUBSCRIPTION_NOTE}</p>}
      </div>
    </section>
  )
}
