import { BRAND, fill } from '../brand'
import { HERO_ID } from '../data/sections'
import { PillLink } from '../sections/kit/parts'
import { HeroStage } from './HeroStage'
import { HERO_COPY } from './phrases'

/**
 * O herói inteiro (docs/MIRA_SITE.md, seção 4.2): o texto à esquerda e o palco à direita a partir de 1024 px; um embaixo
 * do outro, centrados, em 768 e 375. Frente HERO. O texto é HTML do servidor (o H1 é o LCP e nunca começa escondido);
 * o palco ganha vida com o realce `hero` (hero/heroClient.ts), sem React no navegador.
 *
 * `sections/Hero.tsx` só precisa renderizar este componente.
 */
export function HeroSection() {
  const [before, highlight, after] = HERO_COPY.title
  return (
    <section
      id={HERO_ID}
      aria-labelledby={`${HERO_ID}-titulo`}
      className="relative px-4 pb-12 pt-[96px] [overflow-x:clip] md:px-8 md:pb-16 md:pt-[120px] lg:pb-12 lg:pt-[104px] xl:px-10"
    >
      <div className="mx-auto grid w-full max-w-[1200px] items-center gap-10 md:gap-12 lg:min-h-[calc(min(100svh,860px)-104px)] lg:grid-cols-12 lg:gap-x-6 lg:gap-y-0">
        <div className="flex flex-col items-center text-center lg:col-span-6 lg:items-start lg:text-left">
          <p className="m-0 inline-flex items-center gap-2 font-mono text-[12px] uppercase leading-[1.3] tracking-[0.08em] text-[#5E5D56]">
            <span aria-hidden="true" className="h-1.5 w-1.5 shrink-0 rounded-full bg-[#D9481C]" />
            {HERO_COPY.overline}
          </p>
          <h1
            id={`${HERO_ID}-titulo`}
            className="m-0 mt-5 font-serif text-[clamp(40px,5.2vw+20px,84px)] font-normal leading-[1.05] tracking-[-0.02em] text-[#0B1530] [text-wrap:balance] md:leading-[1.03] xl:w-[calc(100%+40px)] xl:max-w-none xl:leading-[1.02]"
          >
            {before}
            <span className="bg-[radial-gradient(circle,#D9481C_1.6px,transparent_1.9px)] bg-[length:8px_6px] bg-[position:1px_100%] bg-repeat-x pb-[0.07em] [box-decoration-break:clone]">
              {highlight}
            </span>{' '}
            {/* "a sua empresa." não se separa: quando o título quebra em três linhas, ela fica inteira na última. */}
            <span className="whitespace-nowrap">{after.trim()}</span>
          </h1>
          <p className="m-0 mt-6 max-w-[44ch] text-[17px] leading-[1.55] text-[#26282E] md:max-w-[40ch] md:text-[18px] lg:max-w-[44ch] xl:text-[19px]">
            {fill(HERO_COPY.sub)}
          </p>
          <div className="mt-8 flex w-full flex-col gap-3 md:w-auto md:flex-row">
            <PillLink href={BRAND.links.signUp} variant="ink" size="lg" handoff="criar-conta" className="w-full md:w-auto">
              {HERO_COPY.primary}
            </PillLink>
            <PillLink href="#como-funciona" variant="paper" size="lg" className="w-full md:w-auto">
              {HERO_COPY.secondary}
            </PillLink>
          </div>
          <p className="m-0 mt-5 max-w-[46ch] font-mono text-[13px] leading-[1.45] text-[#5E5D56] [text-wrap:balance] lg:max-w-none">
            {HERO_COPY.trust.join(' · ')}
          </p>
        </div>
        <div className="w-full lg:col-span-6">
          <HeroStage />
        </div>
      </div>
    </section>
  )
}
