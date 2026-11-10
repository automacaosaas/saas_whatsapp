import { Fragment } from 'react'
import { NO_NUMBERS_TEXT, howWeMeasured, numberCards, spokenValue } from '../metrics'
import type { NumberCard } from '../metrics'
import { MiniChart } from './numeros/MiniChart'
import { Brackets } from './kit/parts'
import { SectionHeader } from './kit/SectionHeader'
import { BODY, CONTAINER, LABEL, SECTION } from './kit/tw'

/**
 * 04 · Números (docs/MIRA_SITE.md, seções 4.6 e 10): só o que medimos de verdade, de `metrics.ts`. Cada cartão traz a
 * data, o plano e quantas medições (a nota de rodapé). Número que falta não aparece: sem nenhum, a seção diz que as
 * medições estão sendo refeitas. Estática; a marca dos ~7 s desliza uma vez com o realce `reveal`.
 */

function Card({ card }: { card: NumberCard }) {
  const { metric } = card
  const spoken = spokenValue(metric)
  return (
    <li id={card.anchor} data-reveal="">
      <Brackets className="h-full px-5 py-6 md:grid md:grid-cols-[200px_1fr] md:gap-6 md:px-7 md:py-8 xl:block xl:px-7">
        <div>
          <p className={LABEL}>{metric.label}</p>
          <p className="mt-3 font-serif text-[48px] leading-none tracking-[-0.02em] text-[#0B1530] [font-variant-numeric:tabular-nums] md:text-[56px] xl:text-[72px]">
            {spoken === metric.display ? (
              metric.display
            ) : (
              <>
                <span aria-hidden="true">{metric.display}</span>
                <span className="sr-only">{spoken}</span>
              </>
            )}
          </p>
        </div>
        <div className="mt-4 md:mt-0 xl:mt-4">
          <p className={`${BODY} max-w-[40ch]`}>{metric.description}</p>
          {card.chart ? (
            <div className="mt-5">
              <MiniChart kind={card.chart} metric={metric} />
            </div>
          ) : null}
          <p className="mt-4 border-t border-dashed border-[#C9C8C0] pt-3 font-mono text-[12px] leading-[1.4] text-[#5E5D56] [text-wrap:pretty]">
            {/* Cada pedaço da nota fica inteiro na linha ("1 medição" nunca se separa). */}
            {card.footnote.split(' · ').map((part, i) => (
              <Fragment key={part}>
                {i > 0 ? ' · ' : null}
                <span className="whitespace-nowrap">{part}</span>
              </Fragment>
            ))}
          </p>
        </div>
      </Brackets>
    </li>
  )
}

export function Numeros() {
  const cards = numberCards()
  const how = howWeMeasured()
  return (
    <section id="numeros" aria-labelledby="numeros-titulo" data-enhance="reveal" className={SECTION}>
      <div className={CONTAINER}>
        <SectionHeader
          id="numeros"
          title="Resposta rápida. E a gente mostra como mediu."
          sub="Números dos nossos testes internos com a versão atual. Sem clientes inventados, sem estatística de marketing."
        />
        {cards.length ? (
          <ul className="mt-10 grid gap-4 md:mt-12 md:gap-6 xl:grid-cols-3">
            {cards.map((card) => (
              <Card key={card.metric.id} card={card} />
            ))}
          </ul>
        ) : (
          <p className={`${BODY} mt-10 max-w-[60ch] md:mt-12`}>{NO_NUMBERS_TEXT}</p>
        )}
        {how ? (
          <details className="group mt-8 max-w-[72ch] border-t border-dashed border-[#C9C8C0]">
            <summary
              className={`flex min-h-11 cursor-pointer list-none items-center gap-3 rounded-sm py-2 text-[15px] font-semibold text-[#0B1530] [&::-webkit-details-marker]:hidden`}
            >
              <span aria-hidden="true" className="w-3 font-mono text-[15px] font-normal text-[#5E5D56] group-open:hidden">
                +
              </span>
              <span aria-hidden="true" className="hidden w-3 font-mono text-[15px] font-normal text-[#5E5D56] group-open:inline">
                −
              </span>
              Como medimos
            </summary>
            <p className={`${BODY} pb-2 pl-6`}>{how}</p>
          </details>
        ) : null}
      </div>
    </section>
  )
}
