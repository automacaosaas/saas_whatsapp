import { SITE_MODE } from '../../brand'
import type { SiteMode } from '../../brand'
import { Icon } from '../../ui/Icon'
import { MainCta } from '../../ui/MainCta'
import { PhysicalCard } from '../../ui/PhysicalCard'
import { SectionHeader } from '../../ui/SectionHeader'
import { START_LINE, USAGE_NOTE, planCards, plansSub } from './cards'

/**
 * Planos (spec v2, 2.7): três cartões físicos com os números do catálogo (planos/cards.ts ← data/plans.json).
 *
 * - Os cartões não têm botão. A ação da página é uma só, embaixo dos três, e só no build do app; na vitrine a fileira
 *   some (o `MainCta` não desenha nada ali, e a linha ao lado também não entra).
 * - Cada plano fala do uso por mês em palavras (a lua ao lado da caixa de mensagem): sem contagem de pedidos ou de
 *   atendimentos, sem porcentagem, sem estado de lançamento.
 * - Três colunas a partir de 960 px (em 1024 px as três cabem; empilhadas, a seção ficava com quase 1.900 px de altura
 *   e uma coluna estreita no meio), com a mesma altura; empilhados abaixo disso. Sem luz quente.
 * - A nota embaixo é texto corrido: Plus Jakarta Sans 14 px (a mono de 12 px fica para rótulos de uma linha; como
 *   parágrafo centralizado de cinco linhas no celular, era difícil de ler).
 */
export function Planos({ mode = SITE_MODE }: { mode?: SiteMode }) {
  const cards = planCards()
  return (
    <section id="planos" aria-labelledby="planos-titulo" data-enhance="reveal">
      <div className="wrap secao">
        <SectionHeader id="planos" label="Planos" title={['Comece grátis.', 'Cresça quando quiser.']} sub={plansSub()} align="center" />
        <ul className="m-0 mx-auto mt-12 grid max-w-[480px] list-none gap-5 p-0 min-[960px]:max-w-none min-[960px]:grid-cols-3 min-[960px]:gap-4 min-[1100px]:gap-6">
          {cards.map((card) => (
            <PhysicalCard
              key={card.id}
              as="li"
              material="branco"
              thickness={2}
              elevation={2}
              radius="lg"
              data-reveal=""
              data-plan={card.id}
              className="flex flex-col p-6 md:p-8 min-[960px]:max-[1099.98px]:p-6"
            >
              <h3 className="t-label text-apagado">{card.name}</h3>
              <p className="m-0 mt-5 flex items-baseline gap-1.5 text-noite">
                <span className="t-price">{card.price}</span>
                {card.perMonth ? <span className="text-[15px] text-apagado">/mês</span> : null}
              </p>
              <p className="m-0 mt-2 text-[14px] empty:hidden min-[960px]:min-h-[1.5em] min-[960px]:empty:block leading-[1.5] text-apagado">{card.annual}</p>
              <p className="m-0 mt-4 border-t border-linha/60 pt-4 text-[16px] font-semibold leading-snug text-noite">{card.phrase}</p>
              <ul className="m-0 mt-4 grid list-none gap-2.5 p-0 text-[15px] leading-[1.45] text-texto">
                {card.features.map((feature) => (
                  <li key={feature} className="grid grid-cols-[16px_1fr] gap-2.5">
                    <Icon name="check" strokeWidth={2.25} className="mt-[3px] text-noite" />
                    {feature}
                  </li>
                ))}
              </ul>
            </PhysicalCard>
          ))}
        </ul>
        <p data-reveal="" data-plans-note="" className="m-0 mx-auto mt-8 max-w-[560px] text-center text-[14px] leading-[1.5] text-apagado">
          {USAGE_NOTE}
        </p>
        {mode === 'app' ? (
          <div data-reveal="" data-plans-action="" className="mt-8 flex flex-col items-center gap-3">
            <MainCta place="planos" mode={mode} />
            <p className="m-0 text-center text-[15px] text-apagado">{START_LINE}</p>
          </div>
        ) : null}
      </div>
    </section>
  )
}
