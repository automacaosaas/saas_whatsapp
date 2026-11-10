import { fill } from '../brand'
import { Island } from '../Island'
import { SectionHeader } from './kit/SectionHeader'
import { CONTAINER, SECTION } from './kit/tw'

/**
 * 03 · Como funciona (docs/MIRA_SITE.md, seção 4.5). O cabeçalho e os três passos são HTML do servidor; os cinco
 * capítulos com as cenas S1–S5 são a ilha `comoFunciona` (mock/Chapters.tsx), hidratada quando chega perto da tela.
 * O HTML da ilha já vem pronto do servidor (as cenas no estado final): nada pula quando ela hidrata.
 */

export const STEPS = [
  { title: 'Conte', text: 'Escreva ou mande um áudio, em português do dia a dia.' },
  { title: '{Ela} organiza', text: 'Vira lembrete, anotação no Cérebro ou nota guardada para o contador.' },
  { title: 'Você confere', text: 'Tudo vem com recibo e Desfazer. O que é sensível espera o seu ok.' },
] as const

export function ComoFunciona() {
  return (
    <section id="como-funciona" aria-labelledby="como-funciona-titulo" className={SECTION}>
      <div className={CONTAINER}>
        <SectionHeader
          id="como-funciona"
          title="Do seu jeito, por texto ou áudio."
          sub={fill(
            'Veja {a nome} trabalhando na tela do app. Os exemplos usam pessoas e empresas fictícias; o que está marcado como teste interno foi medido de verdade.',
          )}
        />
        <ol aria-label="Três passos" className="relative mt-10 grid gap-6 md:mt-12 md:grid-cols-3 md:gap-6">
          {/* A linha pontilhada que liga os três passos (a partir de 768 px). */}
          <span
            aria-hidden="true"
            className="absolute left-[18px] right-[calc(33.333%-18px)] top-[18px] hidden border-t border-dotted border-[#7A7970] md:block"
          />
          {STEPS.map((step, i) => (
            <li key={step.title} className="relative flex gap-4 md:block">
              <span
                aria-hidden="true"
                className="relative z-[1] flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[#7A7970] bg-[#E8E7E1] font-mono text-[13px] text-[#0B1530]"
              >
                {i + 1}
              </span>
              <div className="md:mt-4">
                <h3 className="text-[17px] font-semibold leading-snug text-[#0B1530]">{fill(step.title)}</h3>
                <p className="mt-1 max-w-[34ch] text-pretty text-[15px] leading-[1.55] text-[#5E5D56]">{step.text}</p>
              </div>
            </li>
          ))}
        </ol>
        <div className="mt-16 md:mt-20 xl:mt-24">
          <Island name="comoFunciona" />
        </div>
      </div>
    </section>
  )
}
